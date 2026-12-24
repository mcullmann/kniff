"""Bilder dürfen sich nicht gegenseitig blockieren, wenn mehrere Fäden zugleich laden."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
PROBE = """
import threading
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtCore import QSize
app = QGuiApplication([])
from kniff.bilder import Bilder, ZEICHEN
b = Bilder()
def lade(art):
    for i in range(400):
        n = list(ZEICHEN)[i % len(ZEICHEN)]
        b.vorschau.clear()
        assert not b.requestImage("vorschau/glas" if art else f"zeichen/{n}/ffffff", QSize(24, 24))[0].isNull(), n
f = [threading.Thread(target=lade, args=(i % 2,), daemon=True) for i in range(4)]
[t.start() for t in f]
[t.join() for t in f]
print("fertig")
"""


class Bilder(unittest.TestCase):
    def test_gleichzeitiges_laden(self):
        try:
            import PyQt6.QtQuick  # noqa: F401
        except ImportError:
            self.skipTest("PyQt6 fehlt")
        r = subprocess.run([sys.executable, "-c", PROBE], env={**os.environ, "PYTHONPATH": str(WURZEL), "QT_QPA_PLATFORM": "offscreen"},
                           capture_output=True, text=True, timeout=50)
        self.assertIn("fertig", r.stdout, r.stderr[-800:])


if __name__ == "__main__":
    unittest.main()
