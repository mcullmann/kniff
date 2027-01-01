"""Home Assistant im Widget „Mein Zuhause“ und dieser Rechner als Gerät in Home Assistant. Als „Haus“ in QML.

Die Verbindung hält ein eigener Vorgang (hausdienst.py), hier steht nur, was die Oberfläche davon sieht. In ~/.config/rastona/haus.json stehen
Adresse, erlaubte Netze und die Schalter für die Daten dieses Rechners; der Zugang selbst liegt im Schlüsselbund.
Umfangreiches geht als JSON-Text an QML, siehe CLAUDE.md. Jedes Gerät ist ein eigenes Objekt, damit eine Lampe nicht alle Kacheln neu zeichnet.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from Xlib.ext import screensaver

from gi.repository import Gio

from . import fuehler, grundlage, sprache, start

FUEHLER = json.loads((Path(__file__).parent / "daten/hausfuehler.json").read_text("utf-8"))
NACH_ID = {f["id"]: f for f in FUEHLER}
RUHIG = 300                             # Sekunden ohne Eingabe, nach denen niemand mehr am Rechner sitzt
STILL = {"id": "", "lage": "", "redet": False, "pegel": 0, "text": ""}      # kein Gespräch
# Zum Sprechen durch eine Kamera: GStreamer mit WebRTC. Holt Rastona erst, wenn es jemand benutzen will (docs/installation.md, Abschnitt 4).
SPRECHPAKETE = {"apt-get": ("gir1.2-gst-plugins-bad-1.0", "gstreamer1.0-plugins-base", "gstreamer1.0-plugins-good", "gstreamer1.0-plugins-bad", "gstreamer1.0-nice"),
                "dnf": ("gstreamer1-plugins-base", "gstreamer1-plugins-good", "gstreamer1-plugins-bad-free", "libnice-gstreamer1"),
                "pacman": ("gst-plugins-base", "gst-plugins-good", "gst-plugins-bad", "libnice"),
                "zypper": ("gstreamer-plugins-base", "gstreamer-plugins-good", "gstreamer-plugins-bad", "gstreamer-libnice", "typelib-1_0-GstWebRTC-1_0")}
LEER = {"adresse": "", "name": "", "netze": [], "rechner": False, "meldungen": False, "fuehler": {}, "geraet": ""}


def lies(datei):
    """Die Einstellungen, soweit sie brauchbar sind"""
    try:
        d = json.loads(datei.read_text("utf-8"))
    except (OSError, ValueError, RecursionError):
        d = {}
    d = d if isinstance(d, dict) else {}
    e = {k: d[k] if type(d.get(k)) is type(v) else type(v)(v) for k, v in LEER.items()}
    e["netze"] = [n for n in e["netze"] if isinstance(n, str) and n][-40:]
    e["fuehler"] = {k: v for k, v in e["fuehler"].items() if k in NACH_ID and isinstance(v, bool)}
    return e


def kamera_an(proc="/proc"):
    """Hat ein Programm dieses Kontos eine Kamera geöffnet?"""
    for p in Path(proc).glob("[0-9]*/fd"):
        try:
            for f in os.scandir(p):
                if os.readlink(f.path).startswith("/dev/video"):
                    return True
        except OSError:
            continue
    return False


def mikrofon_an(quellen, aufnahmen):
    """Nimmt ein Programm vom Mikrofon auf? Beides sind Ausgaben von „pactl list short“; wer nur den Ton des Rechners mithört, zählt nicht."""
    mithoerer = {z.split("\t")[0] for z in quellen.splitlines() if ".monitor" in z}
    zeilen = [z.split("\t") for z in aufnahmen.splitlines() if z.strip()]
    return any(len(z) > 1 and z[1] not in mithoerer for z in zeilen)


def prozessor(vorher, proc="/proc"):
    """(Auslastung in Prozent oder None, Zählerstand) seit dem letzten Aufruf"""
    w = [int(x) for x in fuehler.lies(f"{proc}/stat").split("\n")[0].split()[1:9]] if Path(proc, "stat").exists() else []
    if len(w) < 5:
        return None, None
    neu = (sum(w), w[3] + w[4])
    if not vorher or neu[0] <= vorher[0]:
        return None, neu
    return round(100 * (1 - (neu[1] - vorher[1]) / (neu[0] - vorher[0]))), neu


def speicher(proc="/proc"):
    w = dict(re.findall(r"^(MemTotal|MemAvailable):\s+(\d+)", fuehler.lies(f"{proc}/meminfo"), re.M))
    return round(100 * (1 - int(w["MemAvailable"]) / int(w["MemTotal"]))) if len(w) == 2 and int(w["MemTotal"]) else None


def pactl(*a):
    try:
        return subprocess.run(["pactl", *a], capture_output=True, text=True, timeout=4, env={**os.environ, "LC_ALL": "C"}, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def ueber_rechner():
    """Hersteller und Modell, wie sie auf dem Gerät stehen; die Seriennummer liest es nicht."""
    ort = Path("/sys/class/dmi/id")
    def sauber(t):
        return "" if re.search(r"o\.?e\.?m|default|system (product|manufacturer)|to be filled|not specified", t, re.I) else t.strip()[:80]
    try:
        system = Path("/etc/os-release").read_text("utf-8")
    except OSError:
        system = ""
    name = re.search(r'^PRETTY_NAME="?([^"\n]*)', system, re.M)
    return {"hersteller": sauber(fuehler.lies(ort / "sys_vendor")), "modell": sauber(fuehler.lies(ort / "product_name")), "system": name[1][:80] if name else "Linux", "name": socket.gethostname()[:60] or "Linux"}


class Ding(QObject):
    """Ein Gerät. Alles darüber steht in einem JSON-Text."""
    geaendert = pyqtSignal()

    def __init__(self, eltern, kennung, text=""):
        super().__init__(eltern)
        self.kennung, self.text, self.livebild = kennung, text, ""

    @pyqtProperty(str, constant=True)
    def id(self):
        return self.kennung

    @pyqtProperty(str, notify=geaendert)
    def json(self):
        return self.text

    # Getrennt vom Rest: Zehnmal in der Sekunde soll nicht alles neu gelesen werden.
    liveGeaendert = pyqtSignal()

    @pyqtProperty(str, notify=liveGeaendert)
    def live(self):
        """Datei mit dem neuesten Bild einer laufenden Kamera; leer: gerade nur Standbilder"""
        return self.livebild

    def setze_live(self, datei):
        if datei != self.livebild:
            self.livebild = datei
            self.liveGeaendert.emit()

    def setze(self, d):
        t = json.dumps(d, ensure_ascii=False)
        if t != self.text:
            self.text = t
            self.geaendert.emit()


class Haus(QObject):
    geaendert = pyqtSignal()
    listeGeaendert = pyqtSignal()
    raeumeGeaendert = pyqtSignal()
    rechnerGeaendert = pyqtSignal()
    zeichenGeaendert = pyqtSignal()
    getan = pyqtSignal(str, str)                # Gerät, Fehlertext (leer: hat geklappt)
    verlaufDa = pyqtSignal(str, str)            # Gerät, JSON
    angemeldet = pyqtSignal(str)                # Fehlertext (leer: hat geklappt)
    redeGeaendert = pyqtSignal()
    grossGeaendert = pyqtSignal()
    _gemessen = pyqtSignal(object)

    def __init__(self, k):
        super().__init__(k)
        self.k = k
        self.datei = grundlage.ordner() / "haus.json"
        self.e = lies(self.datei)
        self.zustand = {"lage": "aus" if self.e["adresse"] else "neu", "text": "", "funde": [], "sucht": False, "meldet": False, "anmeldeseite": ""}
        self.dinge, self.gesehen, self.eilig, self.live = {}, {}, {}, {}
        self.liste_, self.raeume_ = "[]", "{}"
        self.p = self.nebenbei = None
        self.rest = b""
        self.neustarts = 0
        self.stand = 0
        self.zeichendatei = grundlage.lager() / "haus-zeichen.json"
        self.merke_zeichen(self.lies_zeichen())
        self.schau_uhr = QTimer(self, singleShot=True, interval=60)
        self.schau_uhr.timeout.connect(self.sag_gesehenes)
        self.rede_, self.gespraech, self.grossbild = dict(STILL), None, {"id": "", "schirm": ""}
        self.redeuhr = QTimer(self, singleShot=True, interval=700)      # Beim Wechsel ins Vollbild sieht kurz niemand hin.
        self.redeuhr.timeout.connect(self.hoert_noch_jemand)
        self.sprechuhr = QTimer(self, singleShot=True, interval=180_000)        # Ein vergessenes Mikrofon geht von allein aus.
        self.sprechuhr.timeout.connect(lambda: self.sprich(self.rede_["id"], False))
        self.haltuhr = QTimer(self, singleShot=True, interval=1500)
        self.haltuhr.timeout.connect(self.stelle)
        self.messuhr = QTimer(self, interval=10_000)
        self.messuhr.timeout.connect(self.miss)
        self.eil_uhr = QTimer(self, singleShot=True, interval=400)
        self.eil_uhr.timeout.connect(self.miss)
        self.misst, self.cpu, self.langsam, self.werte = False, None, 0, {}
        self.rechnerlage = {"lage": "", "text": ""}
        self.nachrichten = {}           # Marke -> Nummer der Meldung
        self._gemessen.connect(self.gemessen)
        k.widgets.aufbauGeaendert.connect(self.haltuhr.start)
        for s in (k.systemGeaendert, k.widgets.musikGeaendert, k.spiel.geaendert, k.lageGeaendert):
            s.connect(lambda: self.messuhr.isActive() and self.eil_uhr.start())
        if k.system_.dbus:
            k.system_.dbus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep", None, None, Gio.DBusSignalFlags.NONE, lambda *a: self.schlaf(a[-1].unpack()[0] if len(a) > 5 else False))
        k.app.aboutToQuit.connect(self.schluss)
        k.app.aboutToQuit.connect(self.halt_an)
        QTimer.singleShot(3000, self.stelle)

    # ------------------------------------------------------------ Vorgang
    def noetig(self):
        return bool(self.e["adresse"]) and (self.e["rechner"] or self.k.widgets.gibtEs("haus") or any(self.gesehen.values()))

    def stelle(self):
        """Startet oder beendet den Dienst, je nachdem ob ihn jemand braucht."""
        if self.noetig() and not self.p:
            self.starte()
        elif not self.noetig() and self.p:
            self.halt_an()
            self.setze(lage="aus" if self.e["adresse"] else "neu", text="")
        self.messuhr.start() if self.e["rechner"] and self.e["adresse"] else self.messuhr.stop()

    def starte(self, **mehr):
        self.halt_an()
        p = self.p = QProcess(self)
        self.rest = b""
        p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        p.readyReadStandardOutput.connect(lambda: self.lies_dienst(p))
        p.finished.connect(lambda *_: self.dienst_weg(p))
        befehl = start("rastona.hausdienst")
        p.start(befehl[0], befehl[1:])
        self.sag(tu="an", sprache=sprache(), netze=self.e["netze"], zeichen=list(self.k.bilder.mdi), **mehr)
        self.sag_gesehenes()
        if self.e["rechner"]:
            self.miss()

    def halt_an(self):
        p, self.p = self.p, None
        if p:
            p.closeWriteChannel()       # daraufhin meldet er in Home Assistant „aus“ und endet
            if not p.waitForFinished(2500 if self.e["rechner"] else 500):
                p.kill()
            p.deleteLater()

    def dienst_weg(self, p):
        if p is not self.p:
            return
        self.p = None
        p.deleteLater()
        self.neustarts += 1
        self.setze(lage="aus", text="Die Verbindung ist abgerissen.")
        if self.neustarts < 6:
            QTimer.singleShot(5000 * self.neustarts, self.stelle)

    def sag(self, **b):
        if self.p:
            self.p.write((json.dumps(b, ensure_ascii=False) + "\n").encode())

    def lies_dienst(self, p):
        self.rest += bytes(p.readAllStandardOutput())
        *zeilen, self.rest = self.rest.split(b"\n")
        for z in filter(None, zeilen):
            try:
                a = json.loads(z)
            except ValueError:
                continue
            getattr(self, "da_" + a.pop("art"), lambda **_: None)(**a)

    def da_stand(self, lage, text):
        if lage == "an":
            self.neustarts = 0
        self.setze(lage=lage, text=text)

    def da_name(self, name):
        if name != self.e["name"]:
            self.e["name"] = name
            self.sichere()
        self.geaendert.emit()

    def da_netz(self, netz):
        if netz not in self.e["netze"]:
            self.e["netze"].append(netz)
            self.sichere()

    def da_dinge(self, dinge):
        for k, d in dinge.items():
            self.ding(k).setze(d)

    def da_bild(self, id, datei):
        if (g := self.dinge.get(id)) and g.text:
            g.setze({**json.loads(g.text), "bild": datei})

    def da_live(self, id, datei):
        if g := self.dinge.get(id):
            g.setze_live(datei)

    def da_liste(self, liste):
        self.liste_ = json.dumps(liste, ensure_ascii=False)
        self.listeGeaendert.emit()

    def da_raeume(self, raeume):
        self.raeume_ = json.dumps(raeume, ensure_ascii=False)
        self.raeumeGeaendert.emit()

    def da_zeichen(self, zeichen):
        alle = {**self.k.bilder.mdi, **zeichen}
        self.merke_zeichen(alle)
        try:
            grundlage.sichere(self.zeichendatei, alle)
        except OSError:
            pass

    def da_getan(self, id):
        self.getan.emit(id, "")

    def da_fehler(self, id, text):
        self.getan.emit(id, text or "Das hat nicht geklappt.")

    def da_verlauf(self, id, **mehr):
        self.verlaufDa.emit(id, json.dumps(mehr))

    def da_rechner(self, lage, text):
        if lage == "weg":
            self.e["rechner"] = self.e["meldungen"] = False
            self.sichere()
            self.stelle()
        self.rechnerlage = {"lage": lage, "text": text}
        self.rechnerGeaendert.emit()

    def lies_zeichen(self):
        try:
            d = json.loads(self.zeichendatei.read_text("utf-8"))
            return {k: v for k, v in d.items() if re.fullmatch(r"[a-z0-9-]+", k) and isinstance(v, str) and re.fullmatch(r"[\sa-zA-Z0-9.,-]+", v)}
        except (OSError, ValueError, AttributeError):
            return {}

    def merke_zeichen(self, z):
        self.k.bilder.mdi = z
        self.stand += 1
        self.zeichenGeaendert.emit()

    def sichere(self):
        grundlage.sichere(self.datei, self.e)

    def setze(self, **neu):
        if any(self.zustand[k] != v for k, v in neu.items()):
            self.zustand.update(neu)
            self.geaendert.emit()

    # ------------------------------------------------------------ Für QML
    @pyqtProperty(str, notify=geaendert)
    def lage(self):
        return json.dumps({**self.zustand, "adresse": self.e["adresse"], "name": self.e["name"]}, ensure_ascii=False)

    @pyqtProperty(str, notify=listeGeaendert)
    def liste(self):
        return self.liste_

    @pyqtProperty(str, notify=raeumeGeaendert)
    def raeume(self):
        return self.raeume_

    @pyqtProperty(int, notify=zeichenGeaendert)
    def zeichenstand(self):
        return self.stand

    @pyqtSlot(str, result=QObject)
    def ding(self, kennung):
        if kennung not in self.dinge:
            self.dinge[kennung] = Ding(self, kennung)
        return self.dinge[kennung]

    @pyqtSlot(str, str, str, str)
    def schaue(self, wer, ids, eilig, live):
        """Welche Geräte ein Widget gerade zeigt (JSON). Nur sie hält der Dienst aktuell. live: Kameras mit bewegtem Bild."""
        self.gesehen[wer], self.eilig[wer], self.live[wer] = json.loads(ids), json.loads(eilig), json.loads(live)
        if not self.gesehen[wer]:
            del self.gesehen[wer], self.eilig[wer], self.live[wer]
        self.schau_uhr.start()
        self.redeuhr.start()

    def sag_gesehenes(self):
        self.sag(tu="schau", ids=sorted({i for l in self.gesehen.values() for i in l}), eilig=sorted({i for l in self.eilig.values() for i in l}),
                 live=list(dict.fromkeys(i for l in reversed(self.live.values()) for i in l)))

    @pyqtSlot()
    def jetzt(self):
        """Jemand sieht hin: nicht erst den nächsten Versuch abwarten."""
        if self.p:
            self.sag(tu="jetzt")
        else:
            self.neustarts = 0
            self.stelle()

    @pyqtSlot(str, str, str, str)
    def ruf(self, kennung, bereich, dienst, daten):
        self.sag(tu="ruf", ziel=kennung, bereich=bereich, dienst=dienst, daten=json.loads(daten))

    @pyqtSlot(str, str, str)
    def rufRaum(self, raum, bereich, dienst):
        self.sag(tu="ruf", raum=raum, bereich=bereich, dienst=dienst, daten={})

    @pyqtSlot(str, int)
    def holeVerlauf(self, kennung, stunden):
        self.sag(tu="verlauf", id=kennung, stunden=stunden)

    @pyqtSlot(str)
    def oeffne(self, weg):
        """Eine Seite von Home Assistant im Browser"""
        if self.e["adresse"] and weg.startswith("/"):
            self.k.widgets.oeffne("", self.e["adresse"] + weg)

    # ------------------------------------------------------------ Kamera im Vollbild
    @pyqtProperty(str, notify=grossGeaendert)
    def gross(self):
        """Kennung der Kamera, die den ganzen Bildschirm füllt"""
        return self.grossbild["id"]

    @pyqtProperty(str, notify=grossGeaendert)
    def grossSchirm(self):
        return self.grossbild["schirm"]

    @pyqtSlot(str, str)
    def zeigeGross(self, kennung, schirm):
        neu = {"id": kennung if kennung.startswith("camera.") else "", "schirm": schirm or self.grossbild["schirm"]}
        if neu != self.grossbild:
            self.grossbild = neu
            self.grossGeaendert.emit()

    def schluss(self):
        self.auflegen()
        self.zeigeGross("", "")

    # ------------------------------------------------------------ Sprechen
    @pyqtProperty(str, notify=redeGeaendert)
    def rede(self):
        """Das Gespräch über eine Kamera: id, lage (verbindet, an, fehlt, richtet, fehler), redet, pegel, text"""
        return json.dumps(self.rede_, ensure_ascii=False)

    def setze_rede(self, **neu):
        if any(self.rede_[k] != v for k, v in neu.items()):
            if neu.get("redet", self.rede_["redet"]) != self.rede_["redet"]:
                self.sprechuhr.start() if neu["redet"] else self.sprechuhr.stop()
            self.rede_.update(neu)
            self.redeGeaendert.emit()

    @pyqtSlot(str, bool)
    def sprich(self, kennung, an):
        """Mikrofon an oder aus. Das erste Mal baut die Verbindung auf."""
        if self.rede_["id"] == kennung and self.gespraech:
            self.setze_rede(redet=an, **({} if an else {"pegel": 0}))
            self.sag_rede(tu="reden", an=an)
        elif an and self.p and not self.k.gesperrt and self.rede_["lage"] != "richtet":
            self.auflegen()
            self.setze_rede(id=kennung, lage="verbindet", redet=True)
            p = self.gespraech = QProcess(self)
            rest = [b""]

            def lies():
                rest[0] += bytes(p.readAllStandardOutput())
                *zeilen, rest[0] = rest[0].split(b"\n")
                for z in filter(None, zeilen):
                    if self.gespraech is p:
                        self.aus_gespraech(json.loads(z))

            def ende(*_):
                if self.gespraech is p:
                    self.rede_aus("Das Gespräch ist abgebrochen.")
                p.deleteLater()
            p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
            p.readyReadStandardOutput.connect(lies)
            p.finished.connect(ende)
            befehl = start("rastona.hausrede")
            p.start(befehl[0], befehl[1:])

    def sag_rede(self, **b):
        if self.gespraech:
            self.gespraech.write((json.dumps(b) + "\n").encode())

    def aus_gespraech(self, a):
        was = a["was"]
        if was == "bereit":
            self.sag(tu="rede", id=self.rede_["id"])
        elif was == "angebot":
            self.sag(tu="rede_angebot", sdp=a["sdp"])
        elif was == "kandidat":
            self.sag(tu="rede_kandidat", candidate=a["candidate"], sdpMLineIndex=a["sdpMLineIndex"])
        elif was == "steht":
            self.setze_rede(lage="an")
        elif was == "pegel":
            self.setze_rede(pegel=a["wert"] if self.rede_["redet"] else 0)
        elif was == "fehlt":
            self.lege_auf()
            self.setze_rede(lage="fehlt", redet=False, text="")
        elif was == "mikrofon":
            self.rede_aus("Rastona findet kein Mikrofon. Ist eins angeschlossen und eingeschaltet?")
        elif was == "weg":
            self.rede_aus("Die Kamera hat das Gespräch nicht angenommen." if self.rede_["lage"] == "verbindet" else "Das Gespräch ist abgebrochen.")

    def da_rede(self, was, **mehr):
        """Antworten von Home Assistant, durchgereicht an das Gespräch"""
        if not self.gespraech:
            return
        if was == "netz":
            self.sag_rede(tu="an", **mehr)
            self.sag_rede(tu="reden", an=self.rede_["redet"])
        elif was in ("antwort", "kandidat"):
            self.sag_rede(tu=was, **mehr)
        elif was == "fehler":
            self.rede_aus("Die Kamera hat das Gespräch nicht angenommen.")
        else:
            self.rede_aus("Die Verbindung ist abgerissen.")

    def lege_auf(self):
        p, self.gespraech = self.gespraech, None
        if p:
            p.closeWriteChannel()       # daraufhin gibt es das Mikrofon frei und endet
            QTimer(p, singleShot=True, interval=1500, timeout=p.kill).start()
            self.sag(tu="rede_aus")

    def rede_aus(self, text):
        self.lege_auf()
        self.setze_rede(lage="fehler", redet=False, pegel=0, text=text)

    @pyqtSlot()
    def auflegen(self):
        self.lege_auf()
        if self.rede_["lage"] != "richtet":
            self.setze_rede(**STILL)

    def hoert_noch_jemand(self):
        """Ist die Kamera nirgends mehr zu sehen, endet auch das Gespräch. Sonst bliebe ein Mikrofon offen, das niemand bemerkt."""
        k = self.rede_["id"]
        if k and self.rede_["lage"] != "richtet" and not any(k in l for l in self.eilig.values()):
            self.auflegen()

    @pyqtSlot()
    def richteSprechenEin(self):
        """Holt GStreamer mit WebRTC aus den Paketquellen; das System fragt vorher nach dem Passwort."""
        from .widgets import einrichter
        if self.rede_["lage"] == "richtet":
            return
        wahl = next(((b, p) for b, p in SPRECHPAKETE.items() if shutil.which(b)), None)
        aufruf = einrichter((wahl[0],)) if wahl else None
        if not aufruf or not shutil.which("pkexec"):
            return self.setze_rede(lage="fehler", text="Das geht hier nicht von allein. Bitte hol dir über die Programmverwaltung: GStreamer mit WebRTC")

        def da(code, _a, _f):
            self.setze_rede(**(STILL if not code else {"lage": "fehler", "text": "Das hat nicht geklappt."}))
        self.setze_rede(lage="richtet", text="")
        self.k.befehle.los(["pkexec", *aufruf, *wahl[1]], da)

    # ------------------------------------------------------------ Verbinden
    def auftrag(self, was, auftrag, da):
        """Einmalige Arbeit des Dienstes. Eine neue bricht die alte ab."""
        self.brichAb()
        p = self.nebenbei = QProcess(self)
        puffer = [b""]

        def lies():
            puffer[0] += bytes(p.readAllStandardOutput())
            *zeilen, puffer[0] = puffer[0].split(b"\n")
            for z in filter(None, zeilen):
                a = json.loads(z)
                if self.nebenbei is p:
                    if "oeffne" in a:
                        self.setze(anmeldeseite=a["oeffne"])
                        self.k.widgets.oeffne("", a["oeffne"])
                    else:
                        self.nebenbei = None
                        da(a)

        def ende(*_):
            if self.nebenbei is p:
                self.nebenbei = None
                da({"fehler": "Das hat nicht geklappt."})
            p.deleteLater()
        p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        p.readyReadStandardOutput.connect(lies)
        p.finished.connect(ende)
        befehl = start("rastona.hausdienst", was)
        p.start(befehl[0], befehl[1:])
        p.write((json.dumps(auftrag) + "\n").encode())

    @pyqtSlot()
    def brichAb(self):
        p, self.nebenbei = self.nebenbei, None
        if p:
            p.kill()
        self.setze(meldet=False, sucht=False, anmeldeseite="")

    @pyqtSlot()
    def suche(self):
        def da(a):
            self.setze(sucht=False, funde=a.get("fertig") or [])
        if not self.nebenbei:
            self.auftrag("suche", {}, da)
            self.setze(sucht=True)

    @pyqtSlot(str, str)
    def verbinde(self, adresse, token):
        """Ohne Token geht es über die Anmeldeseite von Home Assistant im Browser."""
        def da(a):
            self.setze(meldet=False, anmeldeseite="")
            if "fertig" in a:
                f = a["fertig"]
                if f["adresse"] != self.e["adresse"]:       # anderes Haus, andere Netze
                    self.e["netze"] = []
                    self.dinge_vergessen()
                self.e.update(adresse=f["adresse"], name=f["name"])
                if f["netz"] and f["netz"] not in self.e["netze"]:
                    self.e["netze"].append(f["netz"])
                self.e["geraet"] = self.e["geraet"] or uuid.uuid4().hex
                self.sichere()
                self.neustarts = 0
                self.starte()
                self.stelle()
            self.angemeldet.emit(a.get("fehler", ""))
        self.auftrag("token" if token else "anmelden", {"adresse": adresse, "token": token}, da)
        self.setze(meldet=True)

    @pyqtSlot()
    def hierAuch(self):
        """Dieses Netz ist in Ordnung, auch unverschlüsselt."""
        self.starte(einmal=True)

    @pyqtSlot()
    def schliesseAuf(self):
        self.starte(fragen=True)

    @pyqtSlot()
    def trenne(self):
        """Meldet diesen Rechner in Home Assistant ab und vergisst den Zugang."""
        def da(a):
            f = a.get("fertig") or {}
            text = a.get("fehler") or ("Getrennt. Das Token gilt in Home Assistant noch, dort kannst du es unter deinem Profil löschen." if f.get("token") else
                                       "Getrennt." if f.get("zurueck") else "Getrennt. Home Assistant war dabei nicht erreichbar. Lösche den Zugang dort unter deinem Profil.")
            self.k.selbstmeldung("Home Assistant", text)
        netze = self.e["netze"]
        self.halt_an()
        self.e = {**LEER, "netze": [], "fuehler": self.e["fuehler"], "geraet": self.e["geraet"]}
        self.sichere()
        self.dinge_vergessen()
        self.rechnerlage = {"lage": "", "text": ""}
        self.setze(lage="neu", text="", funde=[])
        self.stelle()
        self.geaendert.emit()
        self.rechnerGeaendert.emit()
        self.auftrag("abmelden", {"netze": netze}, da)

    def dinge_vergessen(self):
        for d in self.dinge.values():
            d.text = ""
            d.geaendert.emit()
        self.da_liste([])
        self.da_raeume({})

    # ------------------------------------------------------------ Dieser Rechner in Home Assistant
    def moegliche(self):
        akku = self.k.system_.werte["akku"] >= 0
        return [f for f in FUEHLER if f.get("nur") != "akku" or akku]

    def gewaehlt(self, f):
        return self.e["fuehler"].get(f["id"], f["vorgabe"])

    @pyqtProperty(str, notify=rechnerGeaendert)
    def rechner(self):
        return json.dumps({"an": self.e["rechner"], "meldungen": self.e["meldungen"], **self.rechnerlage, "name": socket.gethostname(),
                           "fuehler": [{**{k: f.get(k, "") for k in ("id", "name", "hilfe")}, "fein": bool(f.get("fein")), "an": self.gewaehlt(f), "wert": self.in_worten(f)} for f in self.moegliche()]}, ensure_ascii=False)

    def in_worten(self, f):
        w = self.werte.get(f["id"])
        if w is None or f.get("klasse") == "timestamp":
            return ""
        return ("ja" if w else "nein") if isinstance(w, bool) else f"{w}\u202f{f['einheit']}" if f.get("einheit") else str(w)

    @pyqtSlot(str, bool)
    def rechnerSetzen(self, was, an):
        """was: „rechner“ und „meldungen“ schalten das Ganze, sonst die Kennung eines Werts."""
        if was in ("rechner", "meldungen"):
            self.e[was] = an
            if was == "meldungen" and an:
                self.e["rechner"] = True        # Nachrichten kommen nur bei einem Rechner an, den Home Assistant kennt.
            if was == "rechner" and not an:
                self.e["meldungen"] = False
            self.rechnerlage = {"lage": "wartet" if self.e["rechner"] else "", "text": ""}
        elif was in NACH_ID:
            self.e["fuehler"][was] = an
        self.sichere()
        self.stelle()
        if self.e["rechner"]:
            self.langsam = 0
            self.miss()
        else:
            self.sag(tu="rechner", werte=None)
        self.rechnerGeaendert.emit()

    def miss(self):
        """Was gerade am Rechner los ist. Was dauern kann, liest ein eigener Faden."""
        if self.misst or not self.e["rechner"]:
            return
        self.misst, k, s = True, self.k, self.k.system_.werte
        will = {f["id"] for f in self.moegliche() if self.gewaehlt(f)}
        try:
            ruht = screensaver.query_info(k.regelung.d.screen().root).idle / 1000
        except Exception:       # noqa: BLE001  Ohne die Erweiterung des Bildschirms ist immer jemand da
            ruht = 0
        fenster = k.x.liste.get(k.x.aktiv) if "programm" in will else None
        hier = {"an": True, "benutzt": ruht < RUHIG and not k.gesperrt, "gesperrt": bool(k.gesperrt), "akku": s["akku"], "laedt": bool(s["laedt"]), "musik": bool(k.widgets.musik_.get("spielt")),
                "spiel": bool(k.spiel.an), "bildschirme": len(k.lage["tisch"]), "wlan": s["netz"] if s["netzart"] == "wlan" else "",
                "programm": k.programme.zeile(p)["name"] if fenster and (p := k.programme.zu_fenster(fenster)) in k.programme.alle else ""}
        langsam = time.monotonic() - self.langsam > 55
        if langsam:
            self.langsam = time.monotonic()
        cpu = self.cpu

        def lies():
            w, neu = {}, cpu
            try:
                if "kamera" in will:
                    w["kamera"] = kamera_an()
                if "mikrofon" in will and shutil.which("pactl"):
                    w["mikrofon"] = mikrofon_an(pactl("list", "short", "sources"), pactl("list", "short", "source-outputs"))
                if langsam:
                    w["cpu"], neu = prozessor(cpu)
                    w["ram"], w["grad"] = speicher(), fuehler.grad_prozessor() if "grad" in will else None
                    d = shutil.disk_usage("/")
                    w["platte"] = round(100 * d.used / d.total)
                    if m := re.search(r"^btime (\d+)", fuehler.lies("/proc/stat"), re.M):
                        w["start"] = datetime.fromtimestamp(int(m[1]), timezone.utc).isoformat()
            except (OSError, ValueError, ZeroDivisionError) as f:
                print("rastona: Werte für Home Assistant:", f, file=sys.stderr)
            self._gemessen.emit(({**hier, **{a: b for a, b in w.items() if b is not None}}, neu))
        threading.Thread(target=lies, daemon=True).start()

    def gemessen(self, ergebnis):
        self.misst = False
        neu, self.cpu = ergebnis
        vorher, self.werte = self.werte, {**self.werte, **neu}
        if self.e["rechner"]:
            self.sag(tu="rechner", werte=self.meldung())
        if vorher != self.werte:
            self.rechnerGeaendert.emit()

    def meldung(self):
        aus = []
        for f in self.moegliche():
            an = self.gewaehlt(f)
            if not an and f["id"] not in self.e["fuehler"]:
                continue                # nie gewünscht: Home Assistant erfährt nicht einmal, dass es das gäbe
            s = {"unique_id": f["id"], "type": f["typ"], "name": f["name"], "icon": "mdi:" + f["zeichen"], "state": self.werte.get(f["id"]) if an else None}
            s |= {ziel: f[von] for von, ziel in (("klasse", "device_class"), ("einheit", "unit_of_measurement"), ("art", "state_class")) if f.get(von)}
            aus.append({**s, "disabled": not an})
        return {"ich": {**ueber_rechner(), "kennung": self.e["geraet"], "fassung": str(self.k.fassung)}, "meldungen": self.e["meldungen"], "fuehler": aus}

    def schlaf(self, geht):
        """Der Rechner schläft ein oder wacht auf. Beim Einschlafen bleibt wenig Zeit, darum kommt „aus“ sofort dran."""
        if self.e["rechner"] and self.p:
            if geht:
                self.werte["an"] = False
                self.sag(tu="rechner", werte=self.meldung())
            else:
                self.miss()
        if not geht:
            self.jetzt()

    def da_meldung(self, titel, text, marke, knoepfe, weg, wichtig):
        if not self.e["meldungen"]:
            return
        if text == "clear_notification":
            if (n := self.nachrichten.pop(marke, None)) is not None:
                self.k.meldungen_.schliesse(n, 3)
            return

        def tue(b):
            if b["weg"]:
                self.k.widgets.oeffne("", b["weg"])
            else:
                self.sag(tu="antwort", aktion=b["tun"], marke=marke)
        liste = [(b["name"], lambda b=b: tue(b)) for b in knoepfe]
        if weg:
            liste.insert(0, ("Öffnen", lambda: self.k.widgets.oeffne("", weg)))
        name = self.e["name"] or "Home Assistant"
        n = self.k.handymeldung(self.nachrichten.get(marke) if marke else None, "Home Assistant", titel or name, text, liste, False, wichtig, "rastona-haus")
        if marke:
            self.nachrichten[marke] = n
