"""Weiches Überblenden ohne Aufblitzen: „transparent“ ist durchsichtiges Schwarz, die Zwischenstufen wären dunkler als Anfang und Ende."""
import re
import unittest
from pathlib import Path

QML = Path(__file__).resolve().parent.parent / "rastona/qml"


class Ueberblenden(unittest.TestCase):
    def test_kein_durchsichtiges_schwarz(self):
        """Wo eine Farbe weich wechselt, endet sie in ihrer eigenen durchsichtigen Fassung: Qt.alpha(farbe, 0)."""
        gefunden = 0
        for d in sorted(QML.rglob("*.qml")):
            zeilen = d.read_text("utf-8").split("\n")
            for i, z in enumerate(zeilen):
                if not re.match(r"\s*Behavior on color\b", z):
                    continue
                einzug = len(z) - len(z.lstrip())
                for j in range(i - 1, -1, -1):      # die Farbe desselben Elements steht darüber, gleich weit eingerückt
                    tiefe = len(zeilen[j]) - len(zeilen[j].lstrip())
                    if zeilen[j].strip() and tiefe < einzug:
                        break
                    if tiefe == einzug and re.match(r"\s*color:", zeilen[j]):
                        gefunden += 1
                        self.assertNotIn('"transparent"', zeilen[j], f"{d.name}, Zeile {j + 1}")
                        break
        self.assertGreater(gefunden, 3)


if __name__ == "__main__":
    unittest.main()
