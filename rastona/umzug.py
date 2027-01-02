"""Umzugshelfer: holt Dateien und Lesezeichen von einer Windows-Platte. Ein Assistent, der immer nur eine Sache fragt.

Suchen und Kopieren steht in umzugsgut.py, die Lesezeichen in lesezeichen.py, das Öffnen der Platten in platten.py.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import einstellungen, lesezeichen, platten, umzugsgut
from .auskunft import groesse


def ziele():
    from gi.repository import GLib
    heim = str(Path.home())
    aus = {"heim": heim}
    for id, name, _, _, _, art in umzugsgut.ORDNER:
        p = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + art))
        aus[id] = p if p and p.rstrip("/") != heim else str(Path(heim) / name)       # ohne eigenen Ordner nennt GLib den persönlichen
    return aus


def berichtsordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/umzug"


def restzeit(sekunden):
    m = round(sekunden / 60)
    return "noch weniger als eine Minute" if m < 1 else "noch etwa eine Minute" if m == 1 else f"noch etwa {m} Minuten" if m < 90 else f"noch etwa {round(m / 60)} Stunden"


def helfer_klasse():
    from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

    from . import dateiverwalter, design, programme, skins, webseiten

    class Helfer(QObject):
        """Die Schritte: platten, schluessel, oeffnen, wer, auswahl, laeuft, fertig; dazu fehler."""
        geaendert = pyqtSignal()
        punkteGeaendert = pyqtSignal()
        schluss = pyqtSignal()
        _ruf = pyqtSignal(object)

        def __init__(self, ordner=""):
            super().__init__()
            self._ruf.connect(lambda f: f())
            self.werte_ = {"stand": "platten", "sucht": True, "platten": [], "text": "", "zeile": "", "name": "", "konten": [], "fremd": [], "browser": [], "ziel": "", "marken": 0, "markenAn": True,
                           "markenDefekt": "", "misst": False, "summe": "", "frei": "", "fehlt": "", "prozent": 0, "datei": "", "rest": "", "kopiert": 0, "schon": 0, "umbenannt": 0, "luecken": [], "lueckenzahl": 0,
                           "bericht": "", "markenStand": "", "markenText": "", "eigener": False, "kram": False, "leer": False, "bricht": False, "abgebrochen": False, "wolke": 0, "verwiesen": 0, "markenAus": ""}
            self.schrift = design.schriftart()
            self.farben_ = self.lies_skin()
            self.punkte_, self.groessen, self.lauf = [], {}, 0
            self.ort, self.konto, self.funde, self.umzug = None, None, [], None
            self.offen = []                 # was Rastona selbst geöffnet hat und am Ende wieder schließt: (Art, Laufwerk)
            self.alle_browser = []
            self.bus = platten.beobachte(self.lies_platten)
            if ordner:
                self.nimm_ordner(ordner)
            else:
                self.lies_platten()

        def rufe(self, f):
            self._ruf.emit(f)

        def setze(self, **neu):
            self.werte_ = {**self.werte_, **neu}
            self.geaendert.emit()

        def lies_skin(self):
            e = einstellungen.Einstellungen()
            alle = skins.alle_skins()
            grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
            try:
                s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
            except (ValueError, TypeError, KeyError):
                s = skins.fertig(grund, {}, skins.stark(e))
            self.bastler = e["system"].get("rastona.erweitert") is True
            f = dateiverwalter.farben(s)
            return {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": skins.tempo(s, e), "schrift": self.schrift, "ordner": f["akzent"]}

        farben = pyqtProperty("QVariant", lambda s: s.farben_, constant=True)
        w = pyqtProperty("QVariant", lambda s: s.werte_, notify=geaendert)
        punkte = pyqtProperty(str, lambda s: json.dumps(s.punkte_), notify=punkteGeaendert)
        erweitert = pyqtProperty(bool, lambda s: s.bastler, constant=True)

        # ---- Welche Platte?
        def lies_platten(self):
            if self.werte_["stand"] != "platten":
                return

            def arbeit():
                try:
                    liste, text = platten.liste(), ""
                except platten.Fehler as f:
                    liste, text = [], str(f)

                def da():
                    if self.werte_["stand"] == "platten":
                        self.setze(platten=[{**p, "masse": groesse(p["groesse"])} for p in liste], sucht=False, text=text)
                self.rufe(da)
            threading.Thread(target=arbeit, daemon=True).start()

        @pyqtSlot()
        def zurPlatte(self):
            self.lauf += 1
            self.setze(stand="platten", sucht=not self.werte_["platten"], text="", zeile="")
            self.lies_platten()

        @pyqtSlot(str)
        def nimmPlatte(self, id):
            p = next((p for p in self.werte_["platten"] if p["id"] == id), None)
            if not p:
                return
            self.platte = p
            if p["zu"]:
                self.setze(stand="schluessel", name=p["name"], zeile="")
            else:
                self.oeffne(id)

        @pyqtSlot(str)
        def schluessel(self, text):
            k, hinweis = platten.pruefe_schluessel(text)
            if hinweis:
                self.setze(zeile=hinweis)
                return
            self.oeffne(self.platte["id"], k)

        def oeffne(self, id, k=""):
            self.lauf += 1
            lauf = self.lauf
            self.setze(stand="oeffnen", zeile="", text="")

            def arbeit():
                try:
                    innen = id
                    if k:
                        innen = platten.schliesse_auf(id, k)
                        self.offen.append(("schloss", id))
                    ort, selbst = platten.oeffne(innen)
                    if selbst:
                        self.offen.append(("ort", innen))
                except platten.Fehler as f:
                    text, art = str(f), f.art
                    self.rufe(lambda: lauf == self.lauf and (self.setze(stand="schluessel", zeile=text) if k and art == "schluessel" else self.setze(stand="fehler", text=text)))
                    return
                self.suche_konten(ort, lauf)
            threading.Thread(target=arbeit, daemon=True).start()

        @pyqtSlot()
        def waehleOrdner(self):
            def arbeit():
                try:
                    r = subprocess.run(["zenity", "--file-selection", "--directory", "--title=Ordner von Windows aussuchen"], capture_output=True, text=True)
                except OSError:
                    self.rufe(lambda: self.setze(zeile="Es fehlt das Programm „zenity“ zum Aussuchen."))
                    return
                p = r.stdout.rstrip("\n")
                if r.returncode == 0 and p:
                    self.rufe(lambda: self.nimm_ordner(p))
            threading.Thread(target=arbeit, daemon=True).start()

        def nimm_ordner(self, p):
            self.lauf += 1
            self.platte = {"name": Path(p).name}
            self.setze(stand="oeffnen", zeile="", text="")
            threading.Thread(target=self.suche_konten, args=(str(Path(p).absolute()), self.lauf), daemon=True).start()

        # ---- Wessen Dateien?
        def suche_konten(self, ort, lauf):
            alle = umzugsgut.konten(ort)

            def da():
                if lauf != self.lauf:
                    return
                self.ort = ort
                self.konten_ = alle
                self.setze(name=self.platte["name"], konten=[{"name": k["name"], "alt": k["alt"]} for k in alle])
                if len(alle) > 1:
                    self.setze(stand="wer")
                else:
                    self.nimm_konto(alle[0] if alle else None)
            self.rufe(da)

        @pyqtSlot(int)
        def nimmKonto(self, n):
            if 0 <= n < len(self.konten_):
                self.nimm_konto(self.konten_[n])

        @pyqtSlot()
        def zurueck(self):
            """Einen Schritt zurück."""
            if self.werte_["stand"] == "auswahl" and len(self.werte_["konten"]) > 1:
                self.lauf += 1
                self.setze(stand="wer", zeile="")
            else:
                self.zurPlatte()

        def nimm_konto(self, konto):
            self.lauf += 1
            lauf, eigener, kram = self.lauf, self.werte_["eigener"], self.werte_["kram"]
            self.konto = konto
            self.setze(stand="oeffnen", zeile="", text="")

            def arbeit():
                z = ziele()
                if konto:
                    punkte, fremd = umzugsgut.auswahl(konto, z, eigener)
                    funde = lesezeichen.sammle(konto["pfad"])
                else:
                    punkte, fremd, funde = umzugsgut.platteninhalt(self.ort, Path(z["heim"]) / umzugsgut.SCHUBLADE / (Path(self.ort).name or "Platte")), [], []
                if not self.bastler:
                    punkte = [p for p in punkte if not p["bastler"]]
                browser = webseiten.browser() if funde else []
                self.rufe(lambda: lauf == self.lauf and self.zeige_auswahl(punkte, fremd, funde, browser, kram))
            threading.Thread(target=arbeit, daemon=True).start()

        def zeige_auswahl(self, punkte, fremd, funde, browser, kram):
            gut = [f for f in funde if f.get("baum")]
            if not punkte and not gut:
                self.setze(stand="fehler", text="Hier liegen keine Dateien von dir. Vielleicht ist es eine andere Platte.")
                return
            heim = str(Path.home())
            self.stuecke = {p["id"]: p for p in punkte}
            self.gesperrt = umzugsgut.sperre(punkte)
            self.groessen, self.funde, self.alle_browser = {}, gut, browser
            self.punkte_ = [{"id": p["id"], "name": p["name"], "an": p["an"], "bastler": p["bastler"], "wohin": "~" + p["ziel"][len(heim):] if p["ziel"].startswith(heim + "/") else p["ziel"], "masse": "", "hinweis": ""} for p in punkte]
            self.punkteGeaendert.emit()
            self.setze(stand="auswahl", fremd=fremd, marken=sum(f["zahl"] for f in gut), markenAn=True, markenAus=", ".join(f["name"] for f in gut), markenDefekt=", ".join(f["name"] for f in funde if f.get("fehler")),
                       browser=[{"id": b["id"], "name": b["name"]} for b in browser], ziel=browser[0]["id"] if browser else "", misst=True)
            self.rechne()
            threading.Thread(target=self.miss, args=(self.lauf, punkte, kram), daemon=True).start()

        def miss(self, lauf, punkte, kram):
            for p in punkte:
                try:
                    g = umzugsgut.miss(p, self.gesperrt, lambda: lauf != self.lauf, kram)
                except umzugsgut.Halt:
                    return
                except OSError:
                    self.rufe(lambda: lauf == self.lauf and self.setze(stand="fehler", text="Die Platte ist nicht mehr da. Stecke sie wieder an und versuche es noch einmal."))
                    return
                self.rufe(lambda p=p, g=g: lauf == self.lauf and self.gemessen(p["id"], g))
            self.rufe(lambda: lauf == self.lauf and (self.setze(misst=False), self.rechne()))

        def gemessen(self, id, g):
            self.groessen[id] = g
            for p in self.punkte_:
                if p["id"] == id:
                    p["masse"] = f"{g['dateien']} {'Datei' if g['dateien'] == 1 else 'Dateien'}, {groesse(g['bytes'])}" if g["dateien"] else "keine Dateien"
                    p["hinweis"] = f"{g['wolke']} {'liegt' if g['wolke'] == 1 else 'liegen'} nur im Internet bei OneDrive" if g["wolke"] else ""
            self.punkteGeaendert.emit()
            self.rechne()

        def gewaehlt(self):
            return [self.stuecke[p["id"]] for p in self.punkte_ if p["an"]]

        def rechne(self):
            wahl = self.gewaehlt()
            summe = sum(self.groessen.get(p["id"], {}).get("bytes", 0) for p in wahl)
            fehlt = umzugsgut.fehlender_platz(wahl, self.groessen)
            v = os.statvfs(Path.home())
            self.setze(summe=groesse(summe), frei=groesse(v.f_bavail * v.f_frsize), fehlt=groesse(fehlt) if fehlt else "", leer=not wahl and not (self.werte_["marken"] and self.werte_["markenAn"]))

        @pyqtSlot(str)
        def schalte(self, id):
            for p in self.punkte_:
                if p["id"] == id:
                    p["an"] = not p["an"]
            self.punkteGeaendert.emit()
            self.rechne()

        @pyqtSlot(str, "QVariant")
        def stelle(self, was, wert):
            """markenAn und ziel für die Lesezeichen; eigener und kram für Experten"""
            if was in ("markenAn", "ziel"):
                self.setze(**{was: wert})
                self.rechne()
            elif was in ("eigener", "kram") and self.werte_["stand"] == "auswahl":
                self.setze(**{was: bool(wert)})
                self.nimm_konto(self.konto)

        # ---- Kopieren
        @pyqtSlot()
        def los(self):
            if self.werte_["stand"] != "auswahl" or self.werte_["misst"] or self.werte_["fehlt"] or self.werte_["leer"]:
                return
            wahl = self.gewaehlt()
            self.gesamt = sum(self.groessen[p["id"]]["bytes"] for p in wahl)
            self.start = time.monotonic()
            self.setze(stand="laeuft", prozent=0, datei="", rest="", zeile="", bricht=False)
            self.umzug = umzugsgut.Umzug(wahl, self.gesperrt, self.gesamt, self.werte_["kram"], melde=lambda u: self.rufe(lambda: self.fortschritt(u)), fertig=lambda u: self.rufe(lambda: self.kopiert(u)),
                                          anderswo=[f["pfad"] for f in self.werte_["fremd"]], sperrdatei=self.sperrdatei())
            self.umzug.start()

        def sperrdatei(self):
            try:
                berichtsordner().mkdir(parents=True, exist_ok=True)
            except OSError:
                pass                # den Fehler meldet der Umzug selbst
            return berichtsordner() / "laeuft"

        def fortschritt(self, u):
            if u is not self.umzug or self.werte_["stand"] != "laeuft":
                return
            seit, anteil = time.monotonic() - self.start, u.geschafft / self.gesamt if self.gesamt else 0
            self.setze(prozent=min(int(anteil * 100), 100), datei=u.name, rest=restzeit(seit * (1 - anteil) / anteil) if seit > 5 and anteil > .01 else "")

        @pyqtSlot()
        def brichAb(self):
            if self.umzug:
                self.umzug.brich_ab()
                self.setze(bricht=True)

        def kopiert(self, u):
            text = ""
            try:
                berichtsordner().mkdir(parents=True, exist_ok=True)
                p = berichtsordner() / time.strftime("umzug-%Y-%m-%d-%H%M%S.txt")
                p.write_text(umzugsgut.bericht(u, umzugsgut.lesbar_pfad(self.ort)), "utf-8")
                text = str(p)
            except OSError as f:
                print("rastona:", f, file=sys.stderr)
            luecken = [{"name": umzugsgut.lesbar(p.replace("\\", "/").rstrip("/").rpartition("/")[2]), "grund": umzugsgut.GRUENDE[g]} for g, p in u.fehlt[:6]]
            self.setze(stand="fertig", abgebrochen=u.abgebrochen, text=u.fehler, kopiert=u.kopiert, schon=u.schon, umbenannt=len(u.umbenannt), luecken=luecken, lueckenzahl=len(u.fehlt),
                       wolke=sum(g == "wolke" for g, _ in u.fehlt), verwiesen=sum(g in ("verweis", "anderswo") for g, _ in u.fehlt), bericht=text, markenStand="")
            if self.werte_["marken"] and self.werte_["markenAn"] and not u.abgebrochen and not u.fehler:
                self.lesezeichen()

        # ---- Lesezeichen
        @pyqtSlot()
        def lesezeichen(self):
            b = next((b for b in self.alle_browser if b["id"] == self.werte_["ziel"]), None)
            baum = lesezeichen.zusammen(self.funde)
            self.setze(markenStand="laeuft", markenText="")

            def arbeit():
                name = b["name"] if b else ""
                try:
                    if not b:
                        raise lesezeichen.GehtNicht
                    n = lesezeichen.lege_an(b, baum)
                    stand, text = "da", (f"{n} Lesezeichen sind jetzt in {name}. Sie stecken im Ordner „{lesezeichen.ORDNERNAME}“ in der Lesezeichenleiste." if n > 1 else
                                         f"Ein Lesezeichen ist jetzt in {name}, im Ordner „{lesezeichen.ORDNERNAME}“ in der Lesezeichenleiste." if n else f"Alle Lesezeichen waren schon in {name}.")
                except lesezeichen.Besetzt:
                    stand, text = "besetzt", f"{name} ist noch offen. Schließe alle Fenster von {name} und klicke dann auf „Noch einmal“."
                except lesezeichen.GehtNicht:
                    try:
                        p = self.als_datei(baum)
                        stand, text = "datei", f"Deine Lesezeichen liegen in der Datei „{p.name}“ im Ordner „{p.parent.name}“."
                    except OSError as f:
                        stand, text = "fehler", f"Die Lesezeichen ließen sich nicht speichern: {f.strerror}"
                self.rufe(lambda: self.setze(markenStand=stand, markenText=text))
            threading.Thread(target=arbeit, daemon=True).start()

        def als_datei(self, baum):
            o = Path(ziele()["dokumente"])
            o.mkdir(parents=True, exist_ok=True)
            inhalt = lesezeichen.als_html(baum)
            for n in range(1, 1000):
                p = o / (f"Lesezeichen von Windows{f' ({n})' if n > 1 else ''}.html")
                try:
                    with open(p, "x", encoding="utf-8") as d:
                        d.write(inhalt)
                    return p
                except FileExistsError:
                    if p.is_file() and p.read_text("utf-8", "replace") == inhalt:
                        return p
            raise OSError(17, "Kein freier Name")

        @pyqtSlot()
        def markenAlsDatei(self):
            try:
                p = self.als_datei(lesezeichen.zusammen(self.funde))
                self.setze(zeile=f"Gespeichert: {p}")
            except OSError as f:
                self.setze(zeile=f"Das ließ sich nicht speichern: {f.strerror}")

        @pyqtSlot()
        def oeffneBrowser(self):
            b = next((b for b in self.alle_browser if b["id"] == self.werte_["ziel"]), None)
            if b:
                subprocess.Popen(b["befehl"], cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

        # ---- Danach
        @pyqtSlot()
        def zeigeDateien(self):
            programme.oeffne(Path.home())

        @pyqtSlot()
        def zeigeBericht(self):
            if self.werte_["bericht"]:
                programme.oeffne(self.werte_["bericht"])

        def raeume_auf(self):
            """Meldet ab, was Rastona selbst geöffnet hat, damit sich die Platte gefahrlos abziehen lässt."""
            self.lauf += 1
            if self.umzug and self.umzug.is_alive():
                self.umzug.brich_ab()
                self.umzug.join(20)
            for art, id in reversed(self.offen):
                try:
                    (platten.melde_ab if art == "ort" else platten.schliesse_zu)(id)
                except platten.Fehler as f:
                    print("rastona:", f, file=sys.stderr)
            self.offen = []
    return Helfer


def main(a):
    ordner = next((x for x in a if not x.startswith("--")), "")
    if ordner and not Path(ordner).is_dir():
        print(f"Diesen Ordner gibt es nicht: {ordner}", file=sys.stderr)
        return 1
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder, design
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-umzug"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-umzug")
    app.setDesktopFileName("rastona-umzug")
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-umzug.svg"), Path(__file__).parent.parent / "paket/rastona-umzug.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    h = helfer_klasse()(ordner)
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    from . import gleiten
    gleiten.klinge_aus(app)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    h.schluss.connect(app.quit)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/umzug/Umzug.qml")))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    h.raeume_auf()
    del maschine        # vor dem Helfer, auf den die Oberfläche zugreift
    return code
