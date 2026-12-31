"""Das Widget „Passwörter“: sucht in der Datenbank von KeePassXC und kopiert Nutzername, Passwort oder Einmalcode.

Jedes aufgeschlossene Widget hat einen eigenen Vorgang (kdbx.py), der die Einträge im Speicher hält. Hierher kommen nur Namen; ein Passwort
geht erst auf Knopfdruck durch, als geheim gekennzeichnet und direkt in die Zwischenablage (Kern.kopiere_geheim).
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QSettings, QTimer, pyqtSignal, pyqtSlot

from . import holen, kdbx

ENDUNG = ".kdbx"


def einstellungsdateien():
    """Wo KeePassXC sich die zuletzt geöffneten Datenbanken merkt, die neueste Datei zuerst."""
    heim = Path.home()
    cache = Path(os.environ.get("XDG_CACHE_HOME") or heim / ".cache")
    konfig = Path(os.environ.get("XDG_CONFIG_HOME") or heim / ".config")
    orte = [cache, konfig, heim / ".var/app" / kdbx.FLATPAK / "cache", heim / ".var/app" / kdbx.FLATPAK / "config", heim / "snap/keepassxc/current/.cache", heim / "snap/keepassxc/current/.config"]
    da = [d for d in (o / "keepassxc/keepassxc.ini" for o in orte) if d.is_file()]
    return sorted(da, key=lambda d: -d.stat().st_mtime)


def zuletzt_benutzt():
    """Die Datenbanken, die KeePassXC kennt und die es noch gibt."""
    aus = []
    for d in einstellungsdateien():
        s = QSettings(str(d), QSettings.Format.IniFormat)
        for k in ("LastActiveDatabase", "LastOpenedDatabases", "LastDatabases"):
            v = s.value("General/" + k) or s.value(k) or []
            aus += [p for p in ([v] if isinstance(v, str) else v) if isinstance(p, str) and p and os.path.isfile(p)]
    return list(dict.fromkeys(aus))


def gemerktes(datei):
    """Schlüsseldatei und Sicherheitsstick, die KeePassXC für diese Datenbank beim letzten Öffnen benutzt hat und von selbst wieder einsetzt."""
    schluessel = stick = ""
    ziel = os.path.realpath(datei)
    for d in einstellungsdateien():
        s = QSettings(str(d), QSettings.Format.IniFormat)
        for k in ("LastKeyFiles", "LastChallengeResponse"):
            v = s.value(k)
            for pfad, wert in v.items() if isinstance(v, dict) else []:
                if not isinstance(wert, str) or os.path.realpath(pfad) != ziel:
                    continue
                if k == "LastKeyFiles":
                    schluessel = schluessel or (wert if os.path.isfile(wert) else "")
                elif re.fullmatch(r"\d+:[12]", wert) and not stick:      # dort Seriennummer:Steckplatz, auf der Befehlszeile umgekehrt
                    nummer, platz = wert.split(":")
                    stick = platz + ":" + nummer
    return schluessel, stick


def gefundene():
    """Datenbanken dort, wo man sie ablegt: persönlicher Ordner, Dokumente, Schreibtisch, Downloads und abgeglichene Ordner. Nicht tiefer."""
    orte = [str(Path.home()), *(holen.ordner_namens(n) for n in ("DOCUMENTS", "DESKTOP", "DOWNLOAD")), *(q["pfad"] for q in holen.gefundene_ordner() if q.get("pfad"))]
    aus = []
    for o in dict.fromkeys(filter(None, orte)):
        try:
            with os.scandir(o) as inhalt:
                aus += sorted(e.path for e in inhalt if e.name.endswith(ENDUNG) and not e.name.startswith(".") and e.is_file())
        except OSError:
            pass
    return aus


class Passwoerter(QObject):
    geaendert = pyqtSignal(str)             # Kennung des Widgets, leer: alle

    def __init__(self, widgets):
        super().__init__(widgets)
        self.w, self.k = widgets, widgets.k
        self.offene, self.fehler, self.kopiert = {}, {}, {}
        self.falsch = set()                         # Widgets, bei denen das Aufschließen nicht geklappt hat
        self.uhr = QTimer(self, interval=5000)      # vergleicht mit der Uhrzeit: Nach dem Aufwachen aus dem Schlaf ist die Frist um
        self.uhr.timeout.connect(self.sieh_nach)
        widgets.aufbauGeaendert.connect(self.sieh_nach)

    def optionen(self, kennung):
        w = self.w.finde(kennung)[2]
        return w["o"] if w and w["art"] == "passwort" else None

    def ki_am_steuer(self):
        """Ein KI-Helfer mit Freigabe „alles“ sieht den Bildschirm und die Zwischenablage."""
        return self.k.ki.stufe() == "alles" and bool(self.k.ki.laeuft)

    def datei(self, o):
        return o["datei"] or next(iter(zuletzt_benutzt()), "")

    def dazu(self, o, datei):
        """Schlüsseldatei und Stick: die eigene Wahl, sonst das, was KeePassXC sich gemerkt hat."""
        schluessel, stick = gemerktes(datei) if datei else ("", "")
        return o["schluessel"] or schluessel, o["stick"].strip() or stick

    # ------------------------------------------------------------ Was das Widget zeigt
    @pyqtSlot(str, result=str)
    def stand(self, kennung):
        o = self.optionen(kennung)
        if o is None:
            return "{}"
        z = self.offene.get(kennung)
        datei = z["datei"] if z else self.datei(o)
        schluessel, stick = self.dazu(o, datei)
        aus = {"da": bool(kdbx.werkzeug()), "datei": datei, "name": os.path.basename(datei).removesuffix(ENDUNG), "gibts": bool(datei) and os.path.isfile(datei), "ordner": os.path.basename(os.path.dirname(datei)), "schluessel": os.path.basename(schluessel), "eigener": bool(o["schluessel"]), "stick": stick,
               "falsch": kennung in self.falsch,
               "stand": z["stand"] if z else "zu", "fehler": self.fehler.get(kennung, ""), "kopiert": self.kopiert.get(kennung, {}), "ki": self.ki_am_steuer() and not o["trotzki"],
               "liste": z["liste"] if z else [], "zahl": z["zahl"] if z else 0, "alle": z["alle"] if z else 0}
        return json.dumps(aus)

    @pyqtSlot(result=str)
    def funde(self):
        return json.dumps([{"pfad": p, "name": os.path.basename(p), "ordner": os.path.basename(os.path.dirname(p))} for p in dict.fromkeys(zuletzt_benutzt() + gefundene())][:5])

    def melde(self, kennung, fehler=""):
        self.fehler[kennung] = fehler
        self.geaendert.emit(kennung)

    # ------------------------------------------------------------ Auf und zu
    @pyqtSlot(str, str)
    def schliesse_auf(self, kennung, passwort):
        o = self.optionen(kennung)
        if o is None or kennung in self.offene:
            return
        if self.ki_am_steuer() and not o["trotzki"]:
            self.melde(kennung)
            return
        datei = self.datei(o)
        schluessel, stick = self.dazu(o, datei)
        if not passwort and not schluessel and not stick:
            self.melde(kennung, "Bitte tippe dein Passwort ein.")
            return
        versuche = [{"schluessel": schluessel, "stick": stick}]
        if passwort:        # vielleicht braucht es den Stick nicht, und eine nur gemerkte Schlüsseldatei auch nicht mehr
            versuche += [{"schluessel": s, "stick": ""} for s in dict.fromkeys((schluessel, o["schluessel"])) if (s, "") != (schluessel, stick)]
        self.falsch.discard(kennung)
        p = QProcess(self)
        z = {"p": p, "datei": datei, "stand": "geht auf", "liste": [], "zahl": 0, "alle": 0, "text": "", "rest": b"", "bis": 0}
        self.offene[kennung] = z
        p.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        p.setStandardErrorFile(QProcess.nullDevice())
        p.readyReadStandardOutput.connect(lambda: self.lies(kennung, z))
        p.finished.connect(lambda *_: self.zu_ende(kennung, z))
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and self.zu_ende(kennung, z))
        p.start(sys.executable, ["-I", "-B", kdbx.__file__])
        self.schicke(z, was="auf", datei=datei, passwort=passwort, versuche=versuche)
        self.beruehre(kennung, z)
        self.uhr.start()
        self.melde(kennung)

    def schicke(self, z, **auftrag):
        z["p"].write(json.dumps(auftrag).encode() + b"\n")

    def beruehre(self, kennung, z):
        """Wer das Widget benutzt, verschiebt das selbsttätige Sperren."""
        o = self.optionen(kennung)
        if o:
            z["bis"] = time.time() + max(o["sperren"] * 60, 150 if z["stand"] == "geht auf" else 0)

    def zu_ende(self, kennung, z):
        """Der Vorgang hat aufgehört. Was er noch gesagt hat, etwa „falsches Passwort“, steht schon da."""
        z["p"].deleteLater()
        if self.offene.get(kennung) is z:
            del self.offene[kennung]
            self.melde(kennung, self.fehler.get(kennung) or "Das hat nicht geklappt. Bitte noch einmal aufschließen.")

    @pyqtSlot(str)
    def sperre(self, kennung):
        z = self.offene.pop(kennung, None)
        self.kopiert.pop(kennung, None)
        if z:
            z["p"].kill()           # mit dem Vorgang verschwinden alle Einträge aus dem Speicher
            o = self.optionen(kennung)
            if o and o["mitsperren"]:
                self.sperre_programm()
        if not self.offene:
            self.uhr.stop()
        self.melde(kennung)

    def sperre_alle(self):
        for kennung in list(self.offene):
            self.sperre(kennung)

    def sperre_programm(self):
        """Bittet ein laufendes KeePassXC, alle Datenbanken zu schließen; ein Programm, das nicht läuft, wird dafür nicht gestartet."""
        from gi.repository import Gio
        n = "org.keepassxc.KeePassXC.MainWindow"
        self.k.bus.call(n, "/keepassxc", n, "lockAllDatabases", None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, lambda b, r: b.call_finish(r) if not r.had_error() else None)

    def sieh_nach(self):
        """Sperrt nach der eingestellten Zeit, wenn das Widget weg ist, eine andere Datei zeigt oder eine KI den Rechner bedient."""
        for kennung, z in list(self.offene.items()):
            o = self.optionen(kennung)
            if o is None or time.time() >= z["bis"] or o["datei"] and o["datei"] != z["datei"] or self.ki_am_steuer() and not o["trotzki"]:
                self.sperre(kennung)

    def ki_geaendert(self):
        self.sieh_nach()
        if self.ki_am_steuer() and not any(w["o"]["trotzki"] for w in self.w.alle() if w["art"] == "passwort"):
            self.k.raeume_geheimes()        # auch was schon kopiert war
        self.geaendert.emit("")

    # ------------------------------------------------------------ Suchen und kopieren
    @pyqtSlot(str, str)
    def suche(self, kennung, text):
        z, o = self.offene.get(kennung), self.optionen(kennung)
        if z and o and z["stand"] == "offen":
            z["text"] = text
            self.beruehre(kennung, z)
            self.schicke(z, was="suche", text=text, zahl=o["anzahl"])

    @pyqtSlot(str, str, str)
    def gib(self, kennung, nr, feld):
        """feld: nutzer, passwort, code oder seite."""
        z = self.offene.get(kennung)
        if z and z["stand"] == "offen" and feld in ("nutzer", "passwort", "code", "seite"):
            self.beruehre(kennung, z)
            self.schicke(z, was="gib", nr=nr, feld=feld)

    def lies(self, kennung, z):
        z["rest"] += bytes(z["p"].readAllStandardOutput())
        *zeilen, z["rest"] = z["rest"].split(b"\n")
        for zeile in zeilen:
            if self.offene.get(kennung) is z:       # nach dem Sperren zählt keine Antwort mehr
                self.antwort(kennung, z, json.loads(zeile))

    def antwort(self, kennung, z, a):
        if a.get("fehler"):
            if a["was"] == "auf":
                self.falsch.add(kennung)
            self.melde(kennung, a["fehler"])
            return
        if a["was"] == "auf":
            z["stand"] = "offen"
            self.beruehre(kennung, z)
            if self.optionen(kennung)["stick"] and not a["stick"]:
                self.w.setze(kennung, "stick", "")      # es ging ohne: Der Stick war ein Irrtum
            self.suche(kennung, "")
            return
        if a["was"] == "suche":
            z.update(liste=a["liste"], zahl=a["zahl"], alle=a["alle"])
        elif a["feld"] == "seite":
            self.w.oeffne("", a["text"])
        else:
            o = self.optionen(kennung)
            nr, feld = a["nr"], a["feld"]
            self.k.kopiere_geheim(a["text"], o["weg"])
            self.kopiert = {kennung: {"nr": nr, "feld": feld, "bis": round((time.time() + o["weg"]) * 1000), "rest": a["rest"]}}
        self.melde(kennung)

    # ------------------------------------------------------------ Einrichten
    @pyqtSlot(str, str)
    def waehle(self, kennung, was):
        """Die Datenbank („datei“) oder ihre Schlüsseldatei („schluessel“) über den Dialog des Systems."""
        def da(code, aus, _f):
            pfad = aus.strip("\n")
            if code == 0 and os.path.isfile(pfad):
                self.nimm(kennung, was, pfad)
            if not self.w.offen and not (self.optionen(kennung) or {}).get("immer"):
                self.k.zeige("zeit")
        filter_ = ["--title=Passwortdatei wählen", "--file-filter=KeePassXC | *.kdbx", "--file-filter=Alle Dateien | *"] if was == "datei" else ["--title=Schlüsseldatei wählen"]
        self.k.befehle.los(["zenity", "--file-selection", *filter_], da)

    @pyqtSlot(str, str, str)
    def nimm(self, kennung, was, pfad):
        if was in ("datei", "schluessel") and self.optionen(kennung) is not None:
            self.sperre(kennung)
            self.falsch.discard(kennung)
            self.w.setze(kennung, was, pfad)
            self.melde(kennung)

    @pyqtSlot(str)
    def programm(self, kennung):
        """Öffnet KeePassXC selbst, zum Anlegen, Ändern und Aufräumen."""
        o = self.optionen(kennung)
        befehl = next(([n] for n in ("keepassxc",) if shutil.which(n)), ["flatpak", "run", kdbx.FLATPAK] if kdbx.flatpak_da() else [])
        if o is None or not befehl:
            return
        datei = self.datei(o)
        self.k.klappe_zu()
        QProcess.startDetached(befehl[0], befehl[1:] + ([datei] if datei and os.path.isfile(datei) else []), str(Path.home()))
