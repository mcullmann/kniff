"""Die Fenster von „Leichter bedienen“: Lupe, Leselineal, Verweilklick, Bildschirmtastatur, ruhige Hand, Eine-Taste-Modus und Live-Untertitel. Jedes ist ein eigener Vorgang.

hilfen.py startet und beendet sie. Ihre Werte lesen sie aus einstellungen.json und bemerken jede Änderung. Alle Maße in diesem Teil sind
echte Bildpunkte, wenn nichts anderes dabeisteht.
"""
import os
import signal
import sys
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from Xlib import X, Xatom, display, error
from Xlib.ext import shape, xtest

gi.require_version("Gio", "2.0")
from gi.repository import Gio  # noqa: E402

from . import design, einstellungen, skins  # noqa: E402

QML = {"lupe": "Lupe", "lineal": "Lineal", "verweilen": "Verweilen", "bildtastatur": "Bildtastatur", "ruhigehand": "Ruhigehand",
       "eintaste": "Eintaste", "untertitel": "Untertitel"}


class Xhand:
    """Was Qt nicht kann: Maus abfragen, Tasten und Klicks auslösen, einen Rand freihalten."""

    def __init__(self):
        self.d = display.Display()
        self.d.set_error_handler(lambda *a: None)
        self.wurzel = self.d.screen().root

    def a(self, name):
        return self.d.intern_atom(name)

    def maus(self):
        """(x, y, gedrückte Knöpfe)"""
        p = self.wurzel.query_pointer()
        return p.root_x, p.root_y, p.mask & 0x1F00

    def groesse(self):
        g = self.wurzel.get_geometry()
        return g.width, g.height

    def bewege(self, x, y):
        xtest.fake_input(self.d, X.MotionNotify, 0, x=x, y=y)
        self.d.sync()

    def knopf(self, nr, unten):
        xtest.fake_input(self.d, X.ButtonPress if unten else X.ButtonRelease, nr)
        self.d.sync()

    def taste(self, code, unten):
        xtest.fake_input(self.d, X.KeyPress if unten else X.KeyRelease, code)
        self.d.sync()

    def raender(self, schirm, eigenes, hilfen=True):
        """(oben, unten): so viel davon belegen Leisten und Angedocktes. schirm: x, y, Breite, Höhe.
        hilfen: False ohne andere Fenster von hier, None nur diese. Wichen Lupe und Tastatur einander aus, wanderten beide immer weiter."""
        x, y, b, h = schirm
        ganz, oben, unten = self.groesse()[1], 0, 0
        p = self.wurzel.get_full_property(self.a("_NET_CLIENT_LIST"), X.AnyPropertyType)
        for n in p.value if p else ():
            if n == eigenes:
                continue
            w = self.d.create_resource_object("window", n)
            try:
                v = next((q.value for q in (w.get_full_property(self.a(name), Xatom.CARDINAL) for name in ("_RASTONA_RAND", "_NET_WM_STRUT_PARTIAL")) if q and len(q.value) >= 12), None)
            except error.XError:
                continue
            if not v or hilfen is not True and bool(w.get_full_property(self.a("_RASTONA_HILFE"), Xatom.CARDINAL)) != (hilfen is None):
                continue
            if v[2] and y < v[2] <= y + h and v[8] < x + b and v[9] >= x:
                oben = max(oben, v[2] - y)
            if v[3] and y <= ganz - v[3] < y + h and v[10] < x + b and v[11] >= x:
                unten = max(unten, y + h - (ganz - v[3]))
        return oben, unten

    def docke_an(self, nummer, schirm, oben=0, unten=0):
        """Wie eine Leiste: über den Fenstern, auf allen Arbeitsflächen, und große Fenster lassen den Platz frei. oben und unten: ab dem Rand des Bildschirms"""
        x, y, b, h = schirm
        w = self.d.create_resource_object("window", nummer)
        rand = [0] * 12
        if oben:
            rand[2], rand[8], rand[9] = y + oben, x, x + b - 1
        if unten:
            rand[3], rand[10], rand[11] = self.groesse()[1] - (y + h) + unten, x, x + b - 1
        w.change_property(self.a("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [self.a("_NET_WM_WINDOW_TYPE_DOCK")])
        w.change_property(self.a("_RASTONA_HILFE"), Xatom.CARDINAL, 32, [1])
        w.change_property(self.a("_NET_WM_DESKTOP"), Xatom.CARDINAL, 32, [0xFFFFFFFF])
        w.change_property(self.a("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32, rand)
        w.change_property(self.a("_NET_WM_STRUT"), Xatom.CARDINAL, 32, rand[:4])
        self.d.sync()

    def durchlaessig(self, nummer):
        self.d.create_resource_object("window", nummer).shape_rectangles(shape.SO.Set, shape.SK.Input, 0, 0, 0, [])
        self.d.sync()

    def durchsichtig(self):
        return self.d.get_selection_owner(self.a(f"_NET_WM_CM_S{self.d.get_default_screen()}")) != X.NONE


class Helfer(QObject):
    """Grundlage: Farben des Skins, Werte aus den Einstellungen, ein Fenster. In QML „D“"""
    farbenGeaendert = pyqtSignal()
    vorgaben = {}

    def __init__(self, hand):
        super().__init__()
        self.hand, self.fenster = hand, None
        self.schrift = design.schriftart()
        self.w, self.farben_ = dict(self.vorgaben), {}
        self.lies()
        self.leseuhr = QTimer(self, singleShot=True, interval=100)
        self.leseuhr.timeout.connect(self.neu_lesen)
        self.wache = Gio.File.new_for_path(str(einstellungen.ordner())).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.wache.connect("changed", lambda _m, f, g, *_: any(x and x.get_basename() == "einstellungen.json" for x in (f, g)) and self.leseuhr.start())
        s = QGuiApplication.primaryScreen()
        self.dichte = s.devicePixelRatio()

    def lies(self):
        e = einstellungen.Einstellungen()
        self.w = {k: v if type(v := e["system"].get("hilfe." + k, vor)) is type(vor) else vor for k, vor in self.vorgaben.items()}
        alle = skins.alle_skins()
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        k = s["klappe"]
        self.farben_ = {n: k[n] for n in ("grund", "feld", "text", "neben", "akzent", "akzenttext")} | {"schrift": self.schrift, "ecke": min(s["symbole"]["radius"], 9)}

    def neu_lesen(self):
        self.lies()
        self.farbenGeaendert.emit()
        self.richte()

    farben = pyqtProperty("QVariant", lambda s: s.farben_, notify=farbenGeaendert)
    werte = pyqtProperty("QVariant", lambda s: s.w, notify=farbenGeaendert)

    def schirm(self):
        """Der Hauptbildschirm. Qt nennt seine Ecke in echten, seine Größe in vergrößerten Punkten."""
        g = QGuiApplication.primaryScreen().geometry()
        return g.x(), g.y(), round(g.width() * self.dichte), round(g.height() * self.dichte)

    def lege(self, fenster, x, y, b, h):
        """Setzt ein Fenster nach echten Bildpunkten."""
        ex, ey = self.schirm()[:2]
        fenster.setGeometry(round(ex + (x - ex) / self.dichte), round(ey + (y - ey) / self.dichte), round(b / self.dichte), round(h / self.dichte))

    def beginne(self):
        """Das Fenster steht bereit und ist noch unsichtbar."""

    def richte(self):
        """Werte oder Bildschirm haben sich geändert."""

    def ende(self):
        """Vor dem Schließen: loslassen, was gedrückt ist."""


def baue(art, hand):
    if art == "bildtastatur":
        from .bildtastatur import Bildtastatur
        return Bildtastatur(hand)
    if art == "verweilen":
        from .verweilen import Verweilen
        return Verweilen(hand)
    if art == "ruhigehand":
        from .ruhighand import Ruhigehand
        return Ruhigehand(hand)
    if art == "eintaste":
        from .eintaste import Eintaste
        return Eintaste(hand)
    if art == "untertitel":
        from .untertitel import Untertitel
        return Untertitel(hand)
    from . import lupe
    return (lupe.Lupe if art == "lupe" else lupe.Lineal)(hand)


def main(a):
    if len(a) != 1 or a[0] not in QML:
        print("Das startet Rastona selbst: Einstellungen, „Leichter bedienen“.", file=sys.stderr)
        return 1
    from PyQt6.QtQml import QQmlApplicationEngine
    from PyQt6.QtQuick import QQuickWindow

    from . import bilder, dateibilder
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    os.environ["QSG_RENDER_LOOP"] = "basic"
    hand = Xhand()
    QQuickWindow.setDefaultAlphaBuffer(True)
    app = QGuiApplication([sys.argv[0], "-name", "rastona"])      # unter diesem Namen zeichnet picom keinen Schatten darum
    bilder.ohne_grafikkarte()
    app.setApplicationName("rastona")
    app.setQuitOnLastWindowClosed(False)
    eltern = os.getppid()
    puls = QTimer(interval=300)     # damit Python Signale auch bearbeitet, wenn sonst nichts geschieht
    puls.timeout.connect(lambda: os.getppid() != eltern and app.exit(0))     # ohne Oberfläche hat das Fenster keinen Sinn mehr; Waisen bekommt oft systemd, nicht Vorgang 1
    puls.start()
    h = baue(a[0], hand)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.exit(0))
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / f"qml/hilfen/{QML[a[0]]}.qml")))
    if not maschine.rootObjects():
        return 3
    h.fenster = maschine.rootObjects()[0]
    h.beginne()
    QGuiApplication.primaryScreen().geometryChanged.connect(lambda *_: QTimer.singleShot(300, h.richte))
    app.primaryScreenChanged.connect(lambda *_: QTimer.singleShot(300, h.richte))
    code = app.exec()
    h.ende()
    del maschine
    return code

