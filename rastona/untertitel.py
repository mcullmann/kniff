"""Live-Untertitel: Was der Rechner abspielt (oder das Mikrofon hört), steht als Text auf dem Bildschirm.

Die Spracherkennung ist dieselbe wie beim Diktieren (diktat.py bleibe) und läuft nur auf diesem Rechner. Ton und Text stehen nur im
Arbeitsspeicher und verschwinden nach wenigen Sekunden; gespeichert wird nichts.
"""
import html
import json
import os
import struct
import sys
import time
from array import array

from PyQt6.QtCore import QProcess, QTimer, pyqtProperty, pyqtSignal

from . import diktat, einstellungen
from .hilfsfenster import Helfer

RATE = 16000
HAPPEN = RATE // 10 * 2         # Bytes für eine Zehntelsekunde
PAUSE = 6                       # Zehntelsekunden Stille beenden einen Satz
LEISE = .004                    # darunter ist Stille, auch wenn sonst nichts zu hören war
# Spracherkennung -> (Sekunden bis zum nächsten vorläufigen Text, längstes Stück). Whisper rechnet auch mit „schnell“ mindestens eine Sekunde.
TEMPO = {"parakeet": (.9, 12.0), "whisper": (2.5, 8.0)}
GROESSEN = {"klein": 22, "mittel": 30, "gross": 42, "riesig": 58}
STEHT = 7                       # Sekunden, die der letzte Satz noch zu lesen ist


def lautstaerke(happen):
    """Mittlere Lautstärke von 0 bis 1. Ohne numpy, denn für eine Zehntelsekunde lohnt es nicht."""
    werte = array("h", happen[:len(happen) // 2 * 2])[::8]
    return (sum(w * w for w in werte) / len(werte)) ** .5 / 32768 if werte else 0.0


class Schnitt:
    """Teilt einen endlosen Ton in Stücke: an Pausen, notfalls an der leisesten Stelle. Rechnet nur, damit es sich ohne Ton prüfen lässt."""

    def __init__(self, vorlaeufig=.9, laengstes=12.0):
        self.vorlaeufig, self.laengstes = vorlaeufig, laengstes
        self.rest = b""
        self.spitze = 0.0           # wie laut es zuletzt war; Stille ist im Verhältnis dazu still
        self.leere()

    def leere(self):
        self.ton, self.laut, self.stille, self.spricht, self.gefragt = bytearray(), [], 0, False, 0

    def dazu(self, daten):
        daten = self.rest + daten
        ganz = len(daten) // HAPPEN * HAPPEN
        self.rest = daten[ganz:]
        for i in range(0, ganz, HAPPEN):
            h = daten[i:i + HAPPEN]
            l = lautstaerke(h)
            self.spitze = max(l, self.spitze * .985)
            still = l < max(LEISE, self.spitze * .08)
            self.stille = self.stille + 1 if still else 0
            self.spricht = self.spricht or not still
            self.ton += h
            self.laut.append(l)
            if not self.spricht and len(self.laut) > 3:       # Stille vor dem Satz braucht niemand
                del self.ton[:HAPPEN], self.laut[0]

    def nimm(self):
        """("fest", Ton), wenn ein Satz zu Ende ist, ("vorlaeufig", Ton), wenn es genug Neues gibt, sonst None"""
        if not self.spricht:
            return None
        n = len(self.laut)
        if self.stille >= PAUSE:
            ton = bytes(self.ton)
            self.leere()
            return "fest", ton
        if n >= self.laengstes * 10:
            ab = n // 2         # in der zweiten Hälfte, sonst würden die Stücke zu kurz
            ort = min(range(ab, n), key=lambda i: self.laut[i]) + 1
            ton = bytes(self.ton[:ort * HAPPEN])
            del self.ton[:ort * HAPPEN], self.laut[:ort]
            self.gefragt = -self.vorlaeufig * 10        # den Rest gleich wieder zeigen
            return "fest", ton
        if self.vorlaeufig and n - self.gefragt >= self.vorlaeufig * 10:
            self.gefragt = n
            return "vorlaeufig", bytes(self.ton)
        return None


class Untertitel(Helfer):
    vorgaben = {"untertitelquelle": "rechner", "untertitelgroesse": "mittel", "untertitelort": "unten"}
    textGeaendert = pyqtSignal()
    groesseGeaendert = pyqtSignal()

    def __init__(self, hand):
        super().__init__(hand)
        self.modell = diktat.wahl(einstellungen.Einstellungen()["system"].get("diktat.modell") or "")
        self.schnitt = Schnitt(*TEMPO.get(self.modell, TEMPO["whisper"]))
        self.sichere, self.neues, self.auftrag, self.hinweis = [], "", None, ""       # auftrag: was die Spracherkennung gerade rechnet
        self.platz, self.quelle, self.ohr, self.ziel = None, None, None, ""
        self.wegzeit = QTimer(self, singleShot=True, interval=STEHT * 1000)
        self.wegzeit.timeout.connect(self.vergiss)
        self.hebuhr = QTimer(self, interval=1000)
        self.hebuhr.timeout.connect(self.hebe)
        self.zieluhr = QTimer(self, interval=3000)
        self.zieluhr.timeout.connect(self.frage_ziel)

    # ------------------------------------------------------------ Für QML
    @pyqtProperty(str, notify=textGeaendert)
    def text(self):
        fertig = html.escape(" ".join(self.sichere))
        neu = f"<font color='#bdbdbd'>{html.escape(self.neues)}</font>" if self.neues else ""
        return self.hinweis or " ".join(t for t in (fertig, neu) if t)

    @pyqtProperty(int, notify=groesseGeaendert)
    def groesse(self):
        return GROESSEN.get(self.w["untertitelgroesse"], 30)

    # ------------------------------------------------------------ Fenster
    def beginne(self):
        self.hand.durchlaessig(int(self.fenster.winId()))
        sprache = next((os.environ[v][:2] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "de")
        p = self.hirn = QProcess(self)
        p.setStandardErrorFile(QProcess.nullDevice())       # whisper.cpp schreibt dort bei jedem Satz mit
        p.readyReadStandardOutput.connect(self.erkannt)
        p.finished.connect(self.hirn_weg)
        p.start(sys.executable, ["-I", diktat.__file__, "bleibe", sprache if sprache.isalpha() and sprache.islower() else "de", self.modell, "schnell"])
        self.hinweis = "Ich höre zu. Gleich steht hier, was gesprochen wird."
        self.richte()
        self.wegzeit.start()
        self.hebuhr.start()
        self.zieluhr.start()
        self.textGeaendert.emit()

    def richte(self):
        self.groesseGeaendert.emit()
        if self.quelle != self.w["untertitelquelle"]:
            self.quelle = self.w["untertitelquelle"]
            self.hoere()
        s = self.schirm()
        oben, unten = self.hand.raender(s, 0)
        b, h = round(s[2] * .76), round(self.fenster.height() * self.dichte)
        luft = round(14 * self.dichte)
        neu = s[0] + (s[2] - b) // 2, s[1] + oben + luft if self.w["untertitelort"] == "oben" else s[1] + s[3] - unten - h - luft, b, h
        if neu != self.platz:
            self.platz = neu
            self.lege(self.fenster, *neu)

    def hebe(self):
        self.richte()
        self.fenster.raise_()
        self.hand.durchlaessig(int(self.fenster.winId()))

    # ------------------------------------------------------------ Ton
    def hoere(self):
        alt, self.ohr = self.ohr, None
        if alt:
            alt.kill()
        self.schnitt.leere()
        p = self.ohr = QProcess(self)
        p.readyReadStandardOutput.connect(lambda: self.gehoert(p))
        p.finished.connect(lambda *_: self.ohr_weg(p))
        geraet = "@DEFAULT_SOURCE@" if self.quelle == "mikrofon" else "@DEFAULT_MONITOR@"
        p.start(diktat.AUFNAHME[0], [*diktat.AUFNAHME[1:-1], "--latency-msec=100", "-d", geraet])

    def ohr_weg(self, p):
        p.deleteLater()
        if self.ohr is p:           # der Tondienst ist weg oder startet neu
            self.ohr = None
            self.hinweis = "Ich bekomme gerade keinen Ton."
            self.wegzeit.start()
            self.textGeaendert.emit()
            QTimer.singleShot(2000, lambda: self.ohr or self.hoere())

    def frage_ziel(self):
        """Kopfhörer angesteckt: Die Aufnahme bliebe sonst am alten Ausgang hängen."""
        p = QProcess(self)
        e = p.processEnvironment().systemEnvironment()
        e.insert("LC_ALL", "C")
        p.setProcessEnvironment(e)
        was = "Default Source:" if self.quelle == "mikrofon" else "Default Sink:"

        def da(*_):
            ziel = next((z for z in bytes(p.readAllStandardOutput()).decode("utf-8", "replace").splitlines() if z.startswith(was)), "")
            p.deleteLater()
            if ziel and self.ziel and ziel != self.ziel:
                self.hoere()
            self.ziel = ziel or self.ziel
        p.finished.connect(da)
        p.start("pactl", ["info"])

    def gehoert(self, p):
        if p is not self.ohr:
            return
        self.schnitt.dazu(bytes(p.readAllStandardOutput()))
        self.rechne()

    # ------------------------------------------------------------ Text
    def rechne(self):
        """Immer nur ein Auftrag: Kommt der Rechner nicht nach, fallen vorläufige Texte weg, nicht Sätze."""
        if self.auftrag:
            return
        n = self.schnitt.nimm()
        if n:
            self.auftrag = n[0]
            self.seit = time.monotonic()
            self.hirn.write(struct.pack("<I", len(n[1])) + n[1])

    def erkannt(self):
        while self.hirn.canReadLine():
            try:
                t = json.loads(bytes(self.hirn.readLine()).decode("utf-8", "replace")).get("text", "")
            except ValueError:
                continue
            art, self.auftrag = self.auftrag, None
            if t:
                self.hinweis = ""
                if art == "fest":
                    self.sichere = [*self.sichere, t][-3:]
                    self.neues = ""
                else:
                    self.neues = t
                self.wegzeit.start()
            elif art == "fest":
                self.neues = ""
            self.textGeaendert.emit()
            self.rechne()

    def vergiss(self):
        self.sichere, self.neues, self.hinweis = [], "", ""
        self.textGeaendert.emit()

    def hirn_weg(self, *_):
        """Ohne Spracherkennung geht es nicht weiter; hilfen.py versucht es neu und gibt nach drei Malen auf."""
        from PyQt6.QtGui import QGuiApplication
        QGuiApplication.exit(4)

    def ende(self):
        for p in (self.ohr, self.hirn):
            if p:
                p.finished.disconnect()
                p.kill()
                p.waitForFinished(1000)
