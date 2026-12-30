"""Jede QML-Datei lässt sich übersetzen. Ein Fehler in einer einzigen verhindert sonst den Start der ganzen Oberfläche."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
try:
    from PyQt6 import QtQuick  # noqa: F401
except ImportError:
    QtQuick = None

PROBE = """
import sys
from pathlib import Path
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlComponent, QQmlEngine
a = QGuiApplication([])
e = QQmlEngine()
for d in sorted(Path(sys.argv[1]).rglob("*.qml")):
    k = QQmlComponent(e, QUrl.fromLocalFile(str(d)))
    fehler = [f.toString() for f in k.errors() if not any(m in f.toString() for m in ("Rastona.Bemalen", "Rastona.Hilfen"))]       # diese Module melden erst bemalen.py und lupe.py an
    if fehler:
        print(d.name + ":", *fehler)
"""


@unittest.skipIf(QtQuick is None, "PyQt6 mit QtQuick fehlt")
class Uebersetzen(unittest.TestCase):
    def test_alle_dateien(self):
        r = subprocess.run([sys.executable, "-c", PROBE, str(WURZEL / "rastona/qml")], capture_output=True, text=True, timeout=120,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_CONTROLS_STYLE": "Basic", "QML_DISABLE_DISK_CACHE": "1"})
        self.assertEqual((r.stdout, r.returncode), ("", 0), r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
