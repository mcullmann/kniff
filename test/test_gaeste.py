"""Prüft die gemischten Reiter ohne Bildschirm: Titel, Startaktion des Browsers und dass beide Seiten dieselben Worte kennen."""
import re
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import gaeste  # noqa: E402


class Titel(unittest.TestCase):
    def test_browsername_faellt_weg(self):
        for titel, namen, soll in (("Wetter — Mozilla Firefox", ["firefox"], "Wetter"), ("Rad - Bahn - Google Chrome", ["google-chrome", "google chrome"], "Rad - Bahn"),
                                   ("Mozilla Firefox", ["firefox"], ""), ("Kuchen - Rezepte", ["firefox"], "Kuchen - Rezepte"), ("", ["firefox"], ""), ("E-Mail", ["firefox"], "E-Mail")):
            self.assertEqual(gaeste.kurzer_titel(titel, namen), soll, titel)

    def test_neues_fenster(self):
        self.assertEqual(gaeste.neues_fenster_aktion(["new-private-window", "new-window"]), "new-window")
        self.assertEqual(gaeste.neues_fenster_aktion(["NewWindow"]), "NewWindow")
        self.assertIsNone(gaeste.neues_fenster_aktion(["new-private-window"]))


class Worte(unittest.TestCase):
    """Terminal und „Dateien“ rufen einander mit Worten; ein Tippfehler fiele sonst erst in der Sitzung auf."""

    def test_beide_seiten_verstehen_sich(self):
        g, t = ((WURZEL / "rastona" / n).read_text("utf-8") for n in ("gaeste.py", "terminal.py"))
        an_terminal = set(re.findall(r'ruf_terminal\("(\w+)"', g))
        an_dateien = set(re.findall(r'ruf_dateien\("(\w+)"', t))
        self.assertTrue(an_terminal and an_dateien)
        hoert_terminal = t[t.index("    def tue(self, was, w):"):t.index("    def ohne_wirt")]
        hoert_dateien = g[g.index("    def ruf(self, was, w):"):]
        for wort in an_terminal:
            self.assertIn(f'"{wort}"', hoert_terminal)
        for wort in an_dateien:
            self.assertIn(f'"{wort}"', hoert_dateien)


if __name__ == "__main__":
    unittest.main()
