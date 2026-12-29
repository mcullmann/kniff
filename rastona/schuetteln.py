"""Schüttelt man die Maus, wird der Zeiger kurz riesig. So findet man ihn wieder, und beim Vorführen sehen ihn alle.

Der große Zeiger ist ein eigenes, für Klicks durchlässiges Fenster (Zeiger.qml), der echte wird solange ausgeblendet. Den blendet der
Grafikserver von selbst wieder ein, wenn diese Verbindung endet, also auch nach einem Absturz.
"""
import math
import time
from collections import deque

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtProperty, pyqtSignal
from Xlib import display as xdisplay
from Xlib.ext import xinput

ROH_BEWEGUNG = 17       # XI_RawMotion
DAUER = .7              # Sekunden, über die der Weg zusammenzählt
KLEINSTE = 110          # Bildpunkte: so weit muss die Maus mindestens ausholen
SINN = {"leicht": 3.0, "mittel": 4.0, "schwer": 6.0}     # wie oft der Weg die Strecke hin und her messen muss


class Erkenner:
    """Hin und her heißt: Der Weg ist viel länger als das Feld, in dem er liegt."""

    def __init__(self, sinn=4.0, groesse=1.0):
        self.sinn, self.kleinste, self.orte = sinn, KLEINSTE * groesse, deque()

    def leere(self):
        self.orte.clear()

    def neu(self, x, y, t):
        o = self.orte
        while o and t - o[0][2] > DAUER:
            o.popleft()
        o.append((x, y, t))
        if len(o) < 4:
            return False
        xs, ys = [p[0] for p in o], [p[1] for p in o]
        feld = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        if feld < self.kleinste:
            return False
        liste = list(o)
        weg = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(liste, liste[1:]))
        return weg / feld > self.sinn


class Schuetteln(QObject):
    geaendert = pyqtSignal()
    ortGeaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.d = self.horcher = None
        self.erkenner = Erkenner()
        self.an, self.versteckt, self.x, self.y, self.zuletzt = False, False, 0, 0, 0.0
        # Schnelle Mäuse melden sich tausendmal je Sekunde; hinsehen genügt alle paar Millisekunden.
        self.pause = QTimer(self, singleShot=True, interval=15)
        self.pause.timeout.connect(lambda: self.horcher and self.horcher.setEnabled(True))
        self.endeuhr = QTimer(self, singleShot=True, interval=450)
        self.endeuhr.timeout.connect(lambda: self.zeige(False))
        self.wegzeit = QTimer(self, singleShot=True, interval=220)      # so lange schrumpft er noch
        self.wegzeit.timeout.connect(self.blende_ein)

    def richte_ein(self):
        self.erkenner = Erkenner(SINN.get(self.r("maus.schuettelsinn"), 4.0), self.k.faktor)
        an = self.r("maus.schuetteln")
        if an and not self.d:
            try:
                self.d = xdisplay.Display()
                self.d.set_error_handler(lambda *a: None)
                self.d.xinput_query_version()
                self.kann_verstecken = self.d.has_extension("XFIXES") and hasattr(self.d.screen().root, "xfixes_hide_cursor")
                if self.kann_verstecken:
                    self.d.xfixes_query_version()
                self.d.screen().root.xinput_select_events([(xinput.AllMasterDevices, 1 << ROH_BEWEGUNG)])
                self.d.flush()
                self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
                self.horcher.activated.connect(self.bewegt)
            except Exception as e:      # noqa: BLE001  python-xlib meldet hier viele verschiedene Fehler
                print("rastona: Zeiger beim Schütteln:", e)
                self.d = self.horcher = None
        elif not an and self.d:
            self.an = self.versteckt = False
            if self.horcher:
                self.horcher.setEnabled(False)
                self.horcher.deleteLater()
            self.d.close()
            self.d = self.horcher = None
            self.geaendert.emit()

    def bewegt(self):
        if not self.d:
            return
        gab = False
        while self.d.pending_events():
            gab = getattr(self.d.next_event(), "evtype", 0) == ROH_BEWEGUNG or gab
        if gab:
            p = self.d.screen().root.query_pointer()
            if self.an or self.versteckt:
                self.x, self.y = p.root_x, p.root_y
                self.ortGeaendert.emit()
            if p.mask & 0x1F00:         # beim Ziehen und Malen ist das Hin und Her gewollt
                self.erkenner.leere()
            elif self.erkenner.neu(p.root_x, p.root_y, time.monotonic()) and self.darf():
                self.x, self.y = p.root_x, p.root_y
                self.zeige(True)
        self.horcher.setEnabled(False)
        self.pause.start()

    def darf(self):
        return self.k.durchsichtig and not self.k.gesperrt and not self.k.spiel.an and not self.k.x.vollbild()

    def zeige(self, an):
        if an:
            self.endeuhr.start()
            self.wegzeit.stop()
            if not self.versteckt and self.kann_verstecken:
                self.d.screen().root.xfixes_hide_cursor()
                self.d.flush()
            self.versteckt = True
        else:
            self.erkenner.leere()
            self.wegzeit.start()
        if an != self.an:
            self.an = an
            self.ortGeaendert.emit()
            self.geaendert.emit()

    def blende_ein(self):
        if self.d and self.versteckt and self.kann_verstecken:
            self.d.screen().root.xfixes_show_cursor()
            self.d.flush()
        self.versteckt = False
        self.geaendert.emit()

    @pyqtProperty("QVariant", notify=geaendert)
    def stand(self):
        return {"an": self.an, "da": self.versteckt, "groesse": self.r("maus.schuettelgross")}

    @pyqtProperty("QVariant", notify=ortGeaendert)
    def ort(self):
        """Wo die Spitze liegt, in den Maßen von QML"""
        r = self.k.rechteck((self.x, self.y, 1, 1))
        return {"x": r["x"], "y": r["y"]}
