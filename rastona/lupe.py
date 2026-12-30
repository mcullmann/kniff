"""Lupe und Leselineal. Die Lupe liest den Ausschnitt um die Maus oder die Schreibmarke vom Bildschirm und malt ihn groß.

Damit sie sich nie selbst vergrößert, liegt ihr Fenster immer außerhalb des Ausschnitts: als Streifen am Rand, dessen Fläche der
Ausschnitt meidet, oder als kleines Fenster neben der Maus.
"""
import time

import gi
from PyQt6.QtCore import QPointF, QRectF, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt6.QtQml import qmlRegisterType
from PyQt6.QtQuick import QQuickPaintedItem
from Xlib import X, error

from .hilfsfenster import Helfer

TAKT = 33                       # Millisekunden zwischen zwei Bildern
KLEIN = (520, 300)              # Größe neben der Maus, in vergrößerten Punkten
PFEIL = ((0, 0), (0, 17), (4, 13.2), (6.7, 19.4), (9.4, 18.2), (6.7, 12.2), (12, 12))


def ausschnitt(ziel, groesse, grenzen):
    """Das Rechteck um einen Punkt, verschoben, bis es ganz in den Grenzen liegt."""
    (x, y), (b, h), (gx, gy, gb, gh) = ziel, groesse, grenzen
    b, h = min(b, gb), min(h, gh)
    return max(gx, min(gx + gb - b, x - b // 2)), max(gy, min(gy + gh - h, y - h // 2)), b, h


def neben(ziel, ausschnitt_, groesse, schirm, luft=24):
    """Wo das kleine Fenster hinkommt: rechts unten, sonst dort, wo Platz ist, und nie über dem Ausschnitt."""
    x, y, b, h = ausschnitt_
    gb, gh = groesse
    sx, sy, sb, sh = schirm
    rein = lambda v, von, lang, eigen: max(von, min(v, von + lang - eigen))        # noqa: E731
    orte = [(rein(x, sx, sb, gb), y + h + luft), (rein(x, sx, sb, gb), y - luft - gh), (x + b + luft, rein(y, sy, sh, gh)), (x - luft - gb, rein(y, sy, sh, gh))]
    return next(((ox, oy) for ox, oy in orte if sx <= ox and ox + gb <= sx + sb and sy <= oy and oy + gh <= sy + sh), orte[0])


class Glas(QQuickPaintedItem):
    """Die Fläche, auf der das vergrößerte Bild liegt."""
    herr = None

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setFillColor(QColor("#000000"))
        Glas.herr.glas = self

    def paint(self, m):
        Glas.herr.zeichne(m, self.width(), self.height())


class Lupe(Helfer):
    vorgaben = {"lupenform": "streifen", "lupenkraft": 250, "lupenhoehe": 30, "lupefolgt": True}

    def __init__(self, hand):
        super().__init__(hand)
        self.glas = self.bild = None
        self.quelle, self.rohes, self.form = (0, 0, 1, 1), b"", ""
        self.zeiger, self.ziel = (0, 0), (0, 0)
        self.streifen = (0, 0, 0, 0)
        Glas.herr = self
        qmlRegisterType(Glas, "Rastona.Hilfen", 1, 0, "Glas")
        self.uhr = QTimer(self, interval=TAKT)
        self.uhr.timeout.connect(self.takt)
        self.randuhr = QTimer(self, interval=2000)
        self.randuhr.timeout.connect(self.richte)

    formGeaendert = pyqtSignal()
    alsStreifen = pyqtProperty(bool, lambda s: s.w["lupenform"] != "maus", notify=formGeaendert)

    def beginne(self):
        self.nummer = int(self.fenster.winId())
        self.zeiger = self.ziel = self.hand.maus()[:2]
        self.folge()
        self.richte()
        self.takt()
        self.fenster.show()
        self.uhr.start()
        self.randuhr.start()

    def richte(self):
        """Platz des Streifens: oben, bei einer Leiste dort darunter."""
        self.kraft = max(1.5, min(8, self.w["lupenkraft"] / 100))
        if self.w["lupenform"] != self.form:
            if self.form:       # Angedocktes und Freies verträgt sich nicht in einem Fenster; hilfen.py startet neu
                from PyQt6.QtGui import QGuiApplication
                QGuiApplication.exit(5)
                return
            self.form = self.w["lupenform"]
            self.formGeaendert.emit()
        s = self.schirm()
        if self.form == "maus":
            self.masse = tuple(round(v * self.dichte) for v in KLEIN)
            self.hand.durchlaessig(self.nummer)
            return
        oben, _ = self.hand.raender(s, self.nummer, hilfen=False)
        h = round(s[3] * self.w["lupenhoehe"] / 100)
        neu = (s[0], s[1] + oben, s[2], h)
        if neu != self.streifen:
            self.streifen, self.masse = neu, neu[2:]
            self.lege(self.fenster, *neu)
            self.hand.docke_an(self.nummer, s, oben=oben + h)

    # ------------------------------------------------------------ Der Schreibmarke folgen
    def folge(self):
        """Programme melden über AT-SPI, wo die Schreibmarke steht. Fehlt das, folgt die Lupe nur der Maus."""
        try:
            gi.require_version("Atspi", "2.0")
            from gi.repository import Atspi
            Atspi.init()
            Atspi.set_timeout(150, 150)     # ein hängendes Programm soll die Lupe nicht anhalten
            self.atspi = Atspi
            self.horcher = Atspi.EventListener.new(self.marke)
            self.horcher.register("object:text-caret-moved")
        except Exception as f:      # noqa: BLE001  je nach Fassung verschiedene Fehler
            print("rastona: Lupe folgt dem Text hier nicht:", f)

    def marke(self, e):
        if not self.w["lupefolgt"]:
            return
        try:
            t = e.source.get_text_iface()
            zahl = t.get_character_count()
            r = t.get_character_extents(max(0, min(e.detail1, zahl - 1)), self.atspi.CoordType.SCREEN)
            if r.height > 0 and r.x >= 0 and r.y >= 0 and (r.x or r.y):
                self.ziel = (r.x + (r.width if e.detail1 >= zahl else 0), r.y + r.height // 2)
        except Exception:       # noqa: BLE001  das Fenster kann schon wieder weg sein
            pass

    # ------------------------------------------------------------ Bild
    def takt(self):
        x, y, _ = self.hand.maus()
        if abs(x - self.zeiger[0]) + abs(y - self.zeiger[1]) > 3:
            self.ziel = (x, y)
        zeigt = (x, y) != self.zeiger
        self.zeiger = (x, y)
        b, h = self.hand.groesse()
        groesse = tuple(max(8, round(v / self.kraft)) for v in self.masse)
        grenzen = (0, 0, b, h)
        if self.form == "streifen":     # die eigene Fläche meiden, wenn das Ziel auf demselben Bildschirm liegt
            sx, sy, sb, sh = self.schirm()
            if sx <= self.ziel[0] < sx + sb and sy <= self.ziel[1] < sy + sh:
                unten = self.streifen[1] + self.streifen[3]
                grenzen = (sx, unten, sb, sy + sh - unten)
        r = ausschnitt(self.ziel, groesse, grenzen)
        if self.form == "maus":
            ort = neben(self.ziel, r, self.masse, self.schirm_von(self.ziel))
            if (ort, self.masse) != getattr(self, "ort", None):
                self.ort = ort, self.masse
                self.lege(self.fenster, *ort, *self.masse)
        try:
            p = self.hand.wurzel.get_image(r[0], r[1], r[2], r[3], X.ZPixmap, 0xFFFFFFFF)
        except error.XError:        # die Auflösung ändert sich gerade
            return
        if p is None or len(p.data) < r[2] * r[3] * 4:
            return
        if p.data != self.rohes or r != self.quelle or zeigt:
            self.rohes, self.quelle = p.data, r
            self.bild = QImage(p.data, r[2], r[3], r[2] * 4, QImage.Format.Format_RGB32).copy()
            if self.glas:
                self.glas.update()

    def schirm_von(self, punkt):
        from PyQt6.QtGui import QGuiApplication
        for s in QGuiApplication.screens():
            g = s.geometry()
            r = g.x(), g.y(), round(g.width() * self.dichte), round(g.height() * self.dichte)
            if r[0] <= punkt[0] < r[0] + r[2] and r[1] <= punkt[1] < r[1] + r[3]:
                return r
        return self.schirm()

    def zeichne(self, m, b, h):
        if not self.bild:
            return
        x, y, qb, qh = self.quelle
        s = b / qb
        m.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        m.drawImage(QRectF(0, 0, b, h), self.bild)
        zx, zy = (self.zeiger[0] - x + .5) * s, (self.zeiger[1] - y + .5) * h / qh
        if 0 <= zx <= b and 0 <= zy <= h:
            g = max(1.4, s * .9)
            m.setRenderHint(QPainter.RenderHint.Antialiasing)
            m.setPen(QPen(QColor("#000000"), 2))
            m.setBrush(QColor("#ffe100"))
            m.drawPolygon(QPolygonF([QPointF(zx + px * g, zy + py * g) for px, py in PFEIL]))


class Lineal(Helfer):
    """Leselineal: ein heller Streifen um die Maus, alles andere ist abgedunkelt. Klicks gehen hindurch."""
    vorgaben = {"linealhoehe": 90, "linealdunkel": 60}
    ortGeaendert = pyqtSignal()

    def __init__(self, hand):
        super().__init__(hand)
        self.y, self.klar, self.platz = 0.0, hand.durchsichtig(), None
        self.uhr = QTimer(self, interval=16)
        self.uhr.timeout.connect(self.takt)
        self.gehoben = 0.0

    ort = pyqtProperty(float, lambda s: s.y, notify=ortGeaendert)
    kann = pyqtProperty(bool, lambda s: s.klar, constant=True)       # ohne Durchsichtigkeit bleiben zwei Linien

    def beginne(self):
        self.hand.durchlaessig(int(self.fenster.winId()))
        self.richte()
        self.takt()
        self.fenster.show()
        self.uhr.start()

    def richte(self):
        """Überall, nur nicht über Lupe und Bildschirmtastatur: Die sollen hell bleiben."""
        b, h = self.hand.groesse()
        oben, unten = self.hand.raender(self.schirm(), 0, hilfen=None)
        neu = (0, oben, b, h - oben - unten)
        if neu != self.platz:
            self.platz = neu
            self.lege(self.fenster, *neu)

    def takt(self):
        y = max(0, min(self.platz[3], self.hand.maus()[1] - self.platz[1])) / self.dichte
        if y != self.y:
            self.y = y
            self.ortGeaendert.emit()
        if time.monotonic() - self.gehoben > 1:       # neue Fenster legen sich sonst darüber
            self.gehoben = time.monotonic()
            self.richte()
            self.fenster.raise_()
