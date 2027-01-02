"""Gemeinsames für Fenster, die in einem eigenen Vorgang laufen: Farben des Skins, Arbeit im Hintergrund, Start."""
import os
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import GLib  # noqa: E402

from . import design, einstellungen, gleiten  # noqa: E402


def starte(*a):
    """Ruft einen Befehl von Rastona in einem eigenen Vorgang."""
    subprocess.Popen([shutil.which("rastona") or "/usr/bin/rastona", *a], cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def grundklasse():
    from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal

    from . import dateiverwalter, skins

    class Grund(QObject):
        """Hält die Werte der Oberfläche in werte_ und meldet Änderungen."""
        geaendert = pyqtSignal()
        _ruf = pyqtSignal(object)

        def __init__(self):
            super().__init__()
            self._ruf.connect(lambda f: f())
            self.schrift = design.schriftart()
            self.farben_ = self.lies_skin()
            self.werte_ = {}

        def rufe(self, f):
            """Aus einem Hintergrundfaden: f() hier ausführen."""
            self._ruf.emit(f)

        def hinten(self, arbeit, danach=None):
            """Führt arbeit() in einem Hintergrundfaden aus und danach(Ergebnis) wieder hier."""
            def los():
                try:
                    e = arbeit()
                except GLib.Error as f:
                    print("rastona:", f.message, file=sys.stderr)
                    e = None
                if danach:
                    self.rufe(lambda: danach(e))
            threading.Thread(target=los, daemon=True).start()

        def setze(self, **neu):
            if any(self.werte_.get(k) != v for k, v in neu.items()):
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
        erweitert = pyqtProperty(bool, lambda s: s.bastler, constant=True)

    return Grund


def zeige(kennung, qml, baue):
    """Zeigt qml/QML mit dem Objekt aus baue() als „D“ und wartet, bis das Fenster zu ist. kennung ist Name, Symbol und Starter, etwa „rastona-handy“."""
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", kennung])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):
        os.environ.pop(v, None)
    app.setApplicationName(kennung)
    app.setDesktopFileName(kennung)
    symbol = next((p for p in (Path(f"/usr/share/icons/hicolor/scalable/apps/{kennung}.svg"), Path(__file__).parent.parent / f"paket/{kennung}.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    gleiten.klinge_aus(app)
    h = baue()
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / qml)))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    h.ende()
    del maschine        # vor dem Helfer, auf den die Oberfläche zugreift
    return code
