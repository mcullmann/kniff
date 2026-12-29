"""Prüft die Auswahl der Aufteilungen ohne Bildschirm."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import platzwahl  # noqa: E402

try:
    from rastona.fenster import PLAETZE
except ImportError:
    PLAETZE = None


@unittest.skipIf(PLAETZE is None, "PyQt6 oder python-xlib fehlt")
class Auswahl(unittest.TestCase):
    def test_jedes_feld_ist_zu_treffen(self):
        for frei in ((0, 0, 1920, 1040), (1920, 30, 1366, 700), (0, 0, 800, 560), (0, 0, 1080, 1880), (0, 0, 3840, 2100)):
            for mass in (1, 2):
                w = platzwahl.auswahl(frei, PLAETZE, mass)
                x, y, b, h = w["lage"]
                self.assertTrue(frei[0] <= x and x + b <= frei[0] + frei[2] and y > frei[1], (frei, mass))
                for i, (_, felder) in enumerate(w["karten"]):
                    for j, (name, (fx, fy, fb, fh)) in enumerate(felder):
                        self.assertIn(name, PLAETZE)
                        self.assertEqual(platzwahl.treffer(w, fx + fb // 2, fy + fh // 2), (i, j))
                    self.assertEqual(sum(f[2] * f[3] for _, f in felder), platzwahl.BREITE * platzwahl.HOEHE * mass * mass, "lückenlos")
        self.assertIsNone(platzwahl.treffer(w, 0, 0))

    def test_erscheint_nur_beim_ziehen_nach_oben(self):
        self.assertTrue(platzwahl.erscheint(0, 0, 0))
        self.assertTrue(platzwahl.erscheint(30, 400, 0))
        self.assertFalse(platzwahl.erscheint(15, 14, 0), "seitlich gezogen")
        self.assertFalse(platzwahl.erscheint(100, 400, 0))


if __name__ == "__main__":
    unittest.main()
