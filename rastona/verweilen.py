"""Klicken durch Stillhalten: Bleibt die Maus eine Weile fast ruhig, klickt Rastona. Eine kleine Leiste am Rand wählt, welcher Klick als
Nächstes kommt; danach gilt wieder der einfache.
"""
import json
import math
import time

from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from .hilfsfenster import Helfer

ARTEN = (("links", "Klick", "maus"), ("doppelt", "Doppelklick", "doppelt"), ("rechts", "Rechtsklick", "rechts"), ("ziehen", "Ziehen", "ziehen"), ("pause", "Pause", "pause"))
STILL = .25         # so viel der Zeit vergeht, bevor sich der Ring zeigt; sonst blinkte er bei jedem Halt


class Uhrwerk:
    """Entscheidet, wann geklickt wird. Rechnet nur, damit es sich ohne Bildschirm prüfen lässt."""

    def __init__(self, dauer=1.2, ruhe=12):
        self.dauer, self.ruhe = dauer, ruhe
        self.anker, self.seit, self.scharf = None, 0.0, False      # scharf: seit dem letzten Klick bewegt

    def neu(self, x, y, t):
        """Gibt den Fortschritt von 0 bis 1 zurück; bei 1 ist der Klick fällig, und erst nach einer Bewegung beginnt es von vorn."""
        if self.anker is None:
            self.anker, self.seit = (x, y), t
        elif math.hypot(x - self.anker[0], y - self.anker[1]) > self.ruhe:
            self.anker, self.seit, self.scharf = (x, y), t, True
        if not self.scharf:
            return 0.0
        teil = min(1.0, (t - self.seit) / self.dauer)
        if teil >= 1:
            self.scharf = False
        return teil

    def von_vorn(self, x, y, t):
        """Jemand hat selbst geklickt oder etwas gedrückt."""
        self.anker, self.seit, self.scharf = (x, y), t, False


class Verweilen(Helfer):
    vorgaben = {"verweilzeit": 1200, "verweilruhe": 12}
    standGeaendert = pyqtSignal()

    def __init__(self, hand):
        super().__init__(hand)
        self.art, self.teil, self.maus, self.gezogen = "links", 0.0, (0, 0), False
        self.werk = Uhrwerk()
        self.uhr = QTimer(self, interval=30)
        self.uhr.timeout.connect(self.takt)
        self.gehoben, self.platz = 0.0, None

    @pyqtProperty(str, constant=True)
    def arten(self):
        return json.dumps([{"id": k, "name": n, "zeichen": z} for k, n, z in ARTEN])

    @pyqtProperty("QVariant", notify=standGeaendert)
    def stand(self):
        ex, ey = self.schirm()[:2]
        return {"art": self.art, "teil": self.teil, "haelt": self.gezogen, "x": ex + (self.maus[0] - ex) / self.dichte, "y": ey + (self.maus[1] - ey) / self.dichte}

    def beginne(self):
        self.richte()
        self.fenster.show()
        self.uhr.start()

    def richte(self):
        self.werk.dauer, self.werk.ruhe = max(300, self.w["verweilzeit"]) / 1000, max(2, self.w["verweilruhe"]) * self.dichte
        s = self.schirm()
        b, h = round(self.fenster.width() * self.dichte), round(self.fenster.height() * self.dichte)
        oben, unten = self.hand.raender(s, 0)
        neu = (s[0] + s[2] - b, s[1] + oben + max(0, s[3] - oben - unten - h) // 2, b, h)
        if neu != self.platz:
            self.platz = neu
            self.lege(self.fenster, *neu)

    @pyqtSlot(str)
    def waehle(self, art):
        self.lasse_los()
        self.art = "links" if self.art == art else art
        self.standGeaendert.emit()

    def ueber_leiste(self, x, y):
        s, g = self.schirm(), self.fenster.geometry()
        lx, ly = s[0] + (g.x() - s[0]) * self.dichte, s[1] + (g.y() - s[1]) * self.dichte
        return lx <= x < lx + g.width() * self.dichte and ly <= y < ly + g.height() * self.dichte

    def takt(self):
        x, y, knoepfe = self.hand.maus()
        jetzt = time.monotonic()
        if knoepfe and not self.gezogen:        # jemand drückt selbst
            self.werk.von_vorn(x, y, jetzt)
            teil = 0.0
        else:
            teil = self.werk.neu(x, y, jetzt)
        leiste = self.ueber_leiste(x, y)
        if self.art == "pause" and not leiste:
            teil = 0.0
        if teil >= 1:
            self.klicke(leiste)
            teil = 0.0
        zeigt = 0.0 if teil < STILL else (teil - STILL) / (1 - STILL)
        if zeigt != self.teil or zeigt and (x, y) != self.maus:
            self.teil, self.maus = zeigt, (x, y)
            self.standGeaendert.emit()
        if jetzt - self.gehoben > 1:            # neue Fenster legen sich sonst darüber
            self.gehoben = jetzt
            self.richte()
            self.fenster.raise_()

    def klicke(self, leiste):
        art = "links" if leiste else self.art
        if art == "ziehen":
            self.gezogen = not self.gezogen
            self.hand.knopf(1, self.gezogen)
            if not self.gezogen:
                self.art = "links"
        else:
            nr = 3 if art == "rechts" else 1
            for _ in range(2 if art == "doppelt" else 1):
                self.hand.knopf(nr, True)
                self.hand.knopf(nr, False)
            if not leiste:
                self.art = "links"
        self.standGeaendert.emit()

    def lasse_los(self):
        if self.gezogen:
            self.gezogen = False
            self.hand.knopf(1, False)

    ende = lasse_los
