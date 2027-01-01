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


class ReinerText(unittest.TestCase):
    def test_namen_werden_nicht_als_html_gedeutet(self):
        """Fensternamen, Dateinamen und Meldungen kommen von außen. Ohne feste Angabe deutet Qt sie als HTML und lädt sogar Bilder daraus."""
        import re
        eigene = {"Kurzhinweis.qml", "Erklaerung.qml"}      # dort steht der reine Text schon drin
        for d in sorted((WURZEL / "rastona/qml").rglob("*.qml")):
            t = d.read_text("utf-8")
            for m in re.finditer(r"(?<![\w.])(Text|Label|TextEdit|TextArea|ToolTip) \{", t):
                tief, i = 0, m.end() - 1
                while True:
                    tief += (t[i] == "{") - (t[i] == "}")
                    i += 1
                    if not tief:
                        break
                stelle = f"{d.name}:{t.count(chr(10), 0, m.start()) + 1}"
                if m[1] == "ToolTip":
                    self.assertIn(d.name, eigene, stelle + ": bitte Kurzhinweis nehmen")
                elif m[1] in ("TextEdit", "TextArea"):       # deren Vorgabe ist schon reiner Text
                    self.assertNotRegex(t[m.end():i], r"textFormat:\s*\w+\.(Auto|Rich|Styled|Markdown)Text", stelle)
                elif d.name == "Untertitel.qml":             # zwei Helligkeiten in einem Satz; Gesprochenes wird vorher entschärft
                    self.assertEqual((WURZEL / "rastona/untertitel.py").read_text("utf-8").count("html.escape("), 2)
                else:
                    self.assertRegex(t[m.end():i], r"textFormat:\s*Text\.PlainText", stelle)
            self.assertNotRegex(t, r"ToolTip\.text", d.name)
        for n in ("Schrift.qml", "dateien/T.qml"):
            self.assertIn("Text.PlainText", (WURZEL / "rastona/qml" / n).read_text("utf-8"))


@unittest.skipIf(QtQuick is None, "PyQt6 mit QtQuick fehlt")
class Uebersetzen(unittest.TestCase):
    def test_alle_dateien(self):
        r = subprocess.run([sys.executable, "-c", PROBE, str(WURZEL / "rastona/qml")], capture_output=True, text=True, timeout=120,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_CONTROLS_STYLE": "Basic", "QML_DISABLE_DISK_CACHE": "1"})
        self.assertEqual((r.stdout, r.returncode), ("", 0), r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
