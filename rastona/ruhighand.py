"""Ruhige Hand: glättet Zittern der Maus, hält den Zeiger beim Klicken fest und überhört doppelte Klicks.

Rastona nimmt die Maus dafür zu sich (geraete.py) und gibt an die Programme nur die geglättete Bewegung weiter.
"""
import math
import time

from PyQt6.QtCore import QTimer

from .geraete import Fang, Wachhund
from .hilfsfenster import Helfer

TAKT = 8                # Millisekunden zwischen zwei Schritten
# Stärke -> (Grenzfrequenz in Ruhe in Hertz, wie schnell sie mit dem Tempo steigt, Bildpunkte, ab denen ein Klick als Ziehen gilt)
STAERKEN = {"leicht": (1.6, .009, 10), "mittel": (.9, .007, 18), "stark": (.5, .005, 30)}


class Glaetter:
    """Langsame Bewegungen glättet er kräftig, schnelle kaum: So verschwindet das Zittern, und der Zeiger hängt trotzdem nicht nach.

    Das Tempo bestimmt er aus der Bewegung mit Vorzeichen. Hin und Her hebt sich darin auf, ein Weg in eine Richtung nicht.
    """

    def __init__(self, ruhe=.9, folgt=.007, tempoglatt=.8):
        self.ruhe, self.folgt, self.tempoglatt = ruhe, folgt, tempoglatt
        self.setze(0, 0)

    def setze(self, x, y):
        self.mitte, self.aus, self.tempo, self.vorher = [x, y], [x, y], [0.0, 0.0], [x, y]

    def neu(self, x, y, dt):
        teil = lambda grenze: 1 - math.exp(-2 * math.pi * grenze * dt)        # noqa: E731
        t = teil(self.tempoglatt)
        for i, v in enumerate((x, y)):
            self.tempo[i] += t * ((v - self.vorher[i]) / dt - self.tempo[i])
            self.vorher[i] = v
        a = teil(self.ruhe + self.folgt * math.hypot(*self.tempo))
        for i, v in enumerate((x, y)):      # zweimal hintereinander: Das dämpft Zittern viel stärker als einmal
            self.mitte[i] += a * (v - self.mitte[i])
            self.aus[i] += a * (self.mitte[i] - self.aus[i])
        return self.aus


class Klicks:
    """Welche Klicks zählen: Ein zweiter, der zu schnell auf das Loslassen folgt, war keiner."""

    def __init__(self, pause=.15):
        self.pause, self.los, self.weg = pause, {}, set()

    def drueck(self, nr, t):
        if t - self.los.get(nr, -9) < self.pause:
            self.weg.add(nr)
            return False
        return True

    def lass(self, nr, t):
        """Gehört dieses Loslassen zu einem Klick, der zählt?"""
        self.los[nr] = t
        if nr in self.weg:
            self.weg.discard(nr)
            return False
        return True


class Ruhigehand(Helfer):
    vorgaben = {"ruhigstaerke": "mittel", "klickpause": 150, "eintaste": False, "eintastetaste": "leer"}

    def __init__(self, hand):
        super().__init__(hand)
        self.glatt, self.klicks = Glaetter(), Klicks()
        self.ziel, self.fest, self.unten = [0.0, 0.0], None, set()       # fest: wo der Zeiger beim Klicken stehen bleibt
        self.zuletzt = self.gesetzt = None
        self.fang = Fang(self, {"maus"}, self.maus)
        self.uhr = QTimer(self, interval=TAKT)
        self.uhr.timeout.connect(self.takt)
        self.folger = QTimer(self, interval=250)
        self.folger.timeout.connect(self.folge)
        self.folger.start()
        self.uhr.setTimerType(self.uhr.timerType().PreciseTimer)

    def beginne(self):
        self.richte()
        self.hund = Wachhund(self)

    def richte(self):
        ruhe, folgt, self.schwelle = STAERKEN.get(self.w["ruhigstaerke"], STAERKEN["mittel"])
        self.schwelle *= self.dichte
        self.glatt.ruhe, self.glatt.folgt = ruhe, folgt / self.dichte
        self.klicks.pause = self.w["klickpause"] / 1000
        # Dient eine Maustaste als die eine Taste, gehört die Maus dem Eine-Taste-Modus.
        (self.fang.lass if self.w["eintaste"] and self.w["eintastetaste"] == "maus" else self.fang.halte)()

    def grenzen(self, x, y):
        b, h = self.hand.groesse()
        return max(0, min(b - 1, x)), max(0, min(h - 1, y))

    # ------------------------------------------------------------ Was die Hand tut
    def maus(self, art, e):
        if art == "weg":
            if not self.uhr.isActive():         # nach einer Pause: dort anfangen, wo der Zeiger jetzt wirklich ist
                ort = self.hand.maus()[:2]
                self.ziel, self.gesetzt = list(ort), ort
                self.glatt.setze(*ort)
                self.zuletzt = None
                self.uhr.start()
            self.ziel = list(self.grenzen(self.ziel[0] + e[0], self.ziel[1] + e[1]))
            if self.fest and math.hypot(self.ziel[0] - self.fest[0], self.ziel[1] - self.fest[1]) > self.schwelle:
                self.fest = None                # kein Klick mehr, sondern Ziehen
                self.glatt.setze(*self.hand.maus()[:2])
                self.ziel = list(self.hand.maus()[:2])
            return
        nr, t = e, time.monotonic()
        if nr > 3:                              # Mausrad und Zusatztasten unverändert
            self.hand.knopf(nr, art == "unten")
        elif art == "unten":
            if self.klicks.drueck(nr, t):
                self.fest = list(self.hand.maus()[:2])
                self.ziel = list(self.fest)
                self.glatt.setze(*self.fest)
                self.unten.add(nr)
                self.hand.knopf(nr, True)
        elif self.klicks.lass(nr, t) and nr in self.unten:
            self.unten.discard(nr)
            self.hand.knopf(nr, False)
            if self.fest:                       # was beim Klicken verrutscht ist, zählt nicht
                self.ziel = list(self.fest)
                self.glatt.setze(*self.fest)
                self.fest = None

    def takt(self):
        jetzt = time.monotonic()
        dt = min(.05, jetzt - self.zuletzt) if self.zuletzt else TAKT / 1000
        self.zuletzt = jetzt
        if self.fest:
            return
        ort = self.hand.maus()[:2]
        if self.gesetzt and ort != self.gesetzt:    # ein Programm hat ihn versetzt, oder dort ist kein Bildschirm: von da aus weiter
            self.ziel = list(ort)
            self.glatt.setze(*ort)
        x, y = self.glatt.neu(*self.ziel, max(dt, .001))
        neu = round(x), round(y)
        if neu != ort or neu != self.gesetzt:
            self.gesetzt = neu
            self.hand.bewege(*neu)
        if math.hypot(x - self.ziel[0], y - self.ziel[1]) < .6 and math.hypot(*self.glatt.tempo) < 2 and self.fang.ruht():
            self.fang.gleiche_an(*neu)
            self.uhr.stop()

    def folge(self):
        """In Ruhe: Hat etwas anderes den Zeiger versetzt, zieht das gegriffene Gerät nach; sonst stieße es zu früh an den Rand."""
        if not self.uhr.isActive() and not self.fest:
            ort = self.hand.maus()[:2]
            if ort != self.gesetzt:
                self.gesetzt = ort
                self.fang.gleiche_an(*ort)

    def ende(self):
        self.fang.lass()
        for nr in self.unten:
            self.hand.knopf(nr, False)
