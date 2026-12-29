"""Auf dem Bildschirm malen: eine durchsichtige Fläche über allem, zum Erklären und Zeigen.

Die Programme darunter laufen weiter. Mit „Bedienen“ gehen Mausklicks durch die Fläche hindurch, und das Gemalte bleibt stehen.
Werkzeuge, Formen und Rückgängig stammen aus bemalen.py; in QML heißt das Objekt deshalb ebenfalls „D“.
"""
import os
import signal
import sys
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QRect, QRectF, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QCursor, QGuiApplication, QImage
from PyQt6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PyQt6.QtQuick import QQuickWindow
from Xlib import X, display, error
from Xlib.ext import shape

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import bemalen, bilder, dateibilder, design, einstellungen, malen  # noqa: E402

BUSNAME, BUSPFAD = "io.github.mcullmann.Rastona.Malen", "/io/github/mcullmann/Rastona/Malen"
BUSXML = f'<node><interface name="{BUSNAME}"><method name="Taste"/></interface></node>'
TAFELN = ("", "#ffffff", "#1d2b26")     # durchsichtig, weiße Tafel, dunkle Tafel


class Fensterhand:
    """Was Qt nicht kann: Tasten für ein Fenster ohne Rahmen holen und Klicks nur an manchen Stellen annehmen."""

    def __init__(self):
        self.d = display.Display()
        self.d.set_error_handler(lambda *a: None)
        self.vorher = self.d.get_input_focus().focus

    def durchsichtig(self):
        return self.d.get_selection_owner(self.d.intern_atom(f"_NET_WM_CM_S{self.d.get_default_screen()}")) != X.NONE

    def nimm_klicks(self, nummer, r=None):
        """r: nur dieses Rechteck (echte Bildpunkte im Fenster) nimmt Klicks an, alles andere geht hindurch."""
        w = self.d.create_resource_object("window", nummer)
        if r is None:
            w.shape_mask(shape.SO.Set, shape.SK.Input, 0, 0, X.NONE)
        else:
            w.shape_rectangles(shape.SO.Set, shape.SK.Input, 0, 0, 0, [r])
        self.d.sync()

    def nimm_tasten(self, nummer):
        try:
            self.d.create_resource_object("window", nummer).set_input_focus(X.RevertToPointerRoot, X.CurrentTime)
            self.d.sync()
        except error.XError:
            pass

    def gib_tasten(self):
        try:
            if isinstance(self.vorher, int):
                self.d.set_input_focus(X.PointerRoot, X.RevertToPointerRoot, X.CurrentTime)
            else:
                self.vorher.set_input_focus(X.RevertToPointerRoot, X.CurrentTime)
            self.d.sync()
        except error.XError:
            pass


class Schirmmalen(bemalen.Bemalen):
    lageGeaendert = pyqtSignal()
    reihe = ("stift", "marker", "pfeil", "rahmen", "text", "linie", "kreis", "nummer")

    def __init__(self, app, hand):
        self.tafel_, self.bedient_, self.versteckt_ = 0, False, False
        self.grund, self.leistenort = None, (0, 0, 1, 1)
        self.alter = {}                 # Form -> seit wann sie dort steht
        self.verblassen = 0
        super().__init__(app)
        self.hand, self.fenster = hand, None
        self.schirm = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.klar = hand.durchsichtig()
        self.dichte = self.schirm.devicePixelRatio()
        if not self.klar:               # Ohne Compositor gibt es nichts Durchsichtiges: Dann malt man auf ein Standbild.
            self.grund = self.knipse()
        g = self.schirm.geometry()
        flaeche = QImage(round(g.width() * self.dichte), round(g.height() * self.dichte), QImage.Format.Format_ARGB32_Premultiplied)
        flaeche.fill(0)
        self.setze_bild(flaeche)
        if self.werkzeug not in self.reihe:
            self.werkzeug = "stift"
        self.uhr = QTimer(self, interval=250)
        self.uhr.timeout.connect(self.raeume_auf)
        self.standGeaendert.connect(self.merke_alter)

    def lies_skin(self):
        super().lies_skin()
        v = einstellungen.Einstellungen()["system"].get("malen.weg", 0)
        self.verblassen = v if type(v) is int and 0 <= v <= 60 else 0

    # ------------------------------------------------------------ Anders als beim Foto
    def ansicht(self):
        return 1 / self.dichte, 0.0, 0.0

    @pyqtSlot(float, float, float)
    def lege(self, b, h, dichte):
        self.b, self.h = b, h

    @pyqtSlot(float, float, float)
    def vergroessere(self, um, x, y):
        pass

    def zeichne(self, m):
        if not self.bild:
            return
        s = 1 / self.dichte
        ganz = QRectF(0, 0, self.bild.width() * s, self.bild.height() * s)
        if self.tafel_:
            m.fillRect(ganz, QColor(TAFELN[self.tafel_]))
        elif self.grund:
            m.drawImage(ganz, self.grund)
        if self.fertig is None:
            self.fertig = malen.bemalt(self.bild, self.formen, self.schrift)
        if self.formen:
            m.drawImage(ganz, self.fertig)
        if self.jetzt:
            m.scale(s, s)
            malen.male(m, self.jetzt, self.bild, self.schrift)

    @pyqtSlot(float, float)
    def druecke(self, x, y):
        if not self.fenster.isActive():     # ein neues Fenster hat sich inzwischen die Tasten geholt
            self.hand.nimm_tasten(int(self.fenster.winId()))
        super().druecke(x, y)

    # ------------------------------------------------------------ Verschwindet von selbst
    def merke_alter(self):
        jetzt = time.monotonic()
        self.alter = {id(f): self.alter.get(id(f), jetzt) for f in self.formen}
        an = bool(self.verblassen and self.formen)
        if an != self.uhr.isActive():
            (self.uhr.start if an else self.uhr.stop)()

    def raeume_auf(self):
        frist = time.monotonic() - self.verblassen
        bleibt = tuple(f for f in self.formen if self.alter.get(id(f), 1e18) > frist)
        if len(bleibt) != len(self.formen):
            self.formen = bleibt
            self.verlauf, self.stelle, self.letzter_zug = [(bleibt, None)], 0, None     # Verschwundenes kommt auch mit Rückgängig nicht wieder
            self.zeige()

    # ------------------------------------------------------------ Leiste
    @pyqtProperty("QVariant", notify=lageGeaendert)
    def lage(self):
        return {"bedient": self.bedient_, "tafel": self.tafel_, "versteckt": self.versteckt_, "klar": self.klar}

    @pyqtProperty(QRect, constant=True)
    def flaeche(self):
        return self.schirm.geometry()

    @pyqtSlot(float, float, float, float)
    def leisteLiegt(self, x, y, b, h):
        self.leistenort = tuple(round(v * self.dichte) for v in (x, y, b, h))
        if self.bedient_:
            self.stelle_klicks()

    def stelle_klicks(self):
        if self.fenster:
            self.hand.nimm_klicks(int(self.fenster.winId()), self.leistenort if self.bedient_ else None)

    @pyqtSlot(bool)
    def bediene(self, an):
        """An: Klicks gehen an die Programme darunter. Eine Tafel oder ein Standbild verdeckt sie, dann hätte das keinen Sinn."""
        if an == self.bedient_ or an and not self.klar:
            return
        self.schreibeFertig(True)
        self.beende_zug()
        self.bedient_ = an
        if an:
            self.tafel_ = 0
        self.stelle_klicks()
        self.hand.gib_tasten() if an else self.hand.nimm_tasten(int(self.fenster.winId()))
        self.lageGeaendert.emit()
        self.neuZeichnen.emit()

    @pyqtSlot(str)
    def nimmWerkzeug(self, w):
        self.bediene(False)
        super().nimmWerkzeug(w)

    @pyqtSlot()
    def wechsleTafel(self):
        self.bediene(False)
        self.tafel_ = (self.tafel_ + 1) % len(TAFELN)
        self.lageGeaendert.emit()
        self.neuZeichnen.emit()

    @pyqtSlot()
    def leere(self):
        self.schreibeFertig(False)
        self.tue(())

    def knipse(self):
        g = self.schirm.geometry()
        p = QGuiApplication.primaryScreen()
        bild = p.grabWindow(0).toImage()
        bild.setDevicePixelRatio(1)
        return bild.copy(QRect(g.topLeft(), g.size() * self.dichte))      # die Ecke steht schon in echten Bildpunkten da

    @pyqtSlot()
    def fotografiere(self):
        """Der Bildschirm mit allem Gemalten, ohne die Werkzeugleiste"""
        self.schreibeFertig(True)
        self.versteckt_ = True
        self.lageGeaendert.emit()

        def jetzt():
            bild = self.knipse()
            self.versteckt_ = False
            self.lageGeaendert.emit()
            neu = None
            try:
                ort = bilder.fotoordner(self.fotoordner)
                ort.mkdir(parents=True, exist_ok=True)
                neu = bemalen.freier_name(ort, time.strftime("Foto %Y-%m-%d %H-%M-%S"), "png")
                bemalen.schreibe(bild, neu)
            except OSError as f:
                if neu:
                    neu.unlink(missing_ok=True)
                self.meldung.emit(f"Das Foto ließ sich nicht speichern: {f.strerror or f}", False)
                return
            self.meldung.emit(f"Foto gespeichert in „{ort.name}“.", False)
        QTimer.singleShot(250, jetzt)

    @pyqtSlot()
    def ende(self):
        self.hand.gib_tasten()
        if self.speicheruhr.isActive():
            self.speichere_werte()
        self.app.exit(0)

    def taste(self):
        """Dieselbe Tastenkombination noch einmal: weitermalen oder aufhören"""
        self.bediene(False) if self.bedient_ else self.ende()


def main(a):
    if a:
        print("Aufruf: rastona schirmmalen", file=sys.stderr)
        return 1
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    try:
        bus.call_sync(BUSNAME, BUSPFAD, BUSNAME, "Taste", None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000)
        return 0
    except GLib.Error:
        pass
    # Eins genügt, auch wenn die Taste schnell zweimal kommt. 1: der Name gehört jetzt uns
    if bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", (BUSNAME, 4)), None, 0, 3000).unpack()[0] != 1:
        return 0
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    os.environ["QSG_RENDER_LOOP"] = "basic"
    hand = Fensterhand()
    QQuickWindow.setDefaultAlphaBuffer(True)
    app = QGuiApplication([sys.argv[0], "-name", "rastona"])      # unter diesem Namen zeichnet picom keinen Schatten darum
    bilder.ohne_grafikkarte()
    app.setApplicationName("rastona")
    puls = QTimer(interval=500)     # damit Python Signale auch bearbeitet, wenn sonst nichts geschieht
    puls.timeout.connect(lambda: None)
    puls.start()
    d = Schirmmalen(app, hand)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: d.ende())
    schrift = app.font()
    schrift.setFamily(d.schrift)
    app.setFont(schrift)
    bemalen.Blatt.herr = d
    qmlRegisterType(bemalen.Blatt, "Rastona.Bemalen", 1, 0, "Blatt")
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", d)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/bemalen/Schirm.qml")))
    if not maschine.rootObjects():
        return 3
    d.fenster = maschine.rootObjects()[0]

    def ruf(_b, _s, _o, _i, _name, _werte, antwort):
        antwort.return_value(None)
        QTimer.singleShot(0, d.taste)
    bus.register_object(BUSPFAD, Gio.DBusNodeInfo.new_for_xml(BUSXML).interfaces[0], ruf, None, None)
    for ms in (0, 150):         # manchmal ist das Fenster beim ersten Mal noch nicht zu sehen und darf keine Tasten bekommen
        QTimer.singleShot(ms, lambda: d.bedient_ or hand.nimm_tasten(int(d.fenster.winId())))
    code = app.exec()
    del maschine
    sys.stdout.flush()
    return code
