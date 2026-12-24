"""Prüft die Skins ohne laufenden Desktop: python3 -m unittest discover test"""
import configparser
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
import bauen  # noqa: E402

GRUPPEN = ["Window", "View", "Button", "Selection", "Tooltip", "Complementary", "Header", "Header][Inactive"]


def kontrast(a, b):
    a, b = sorted((bauen.helligkeit(a), bauen.helligkeit(b)))
    return (b + .05) / (a + .05)


def lies_farben(datei):
    c = configparser.ConfigParser(interpolation=None, strict=False)
    c.optionxform = str
    # "[Colors:Header][Inactive]" ist kein gewöhnlicher INI-Abschnitt.
    c.read_string(datei.read_text("utf-8").replace("Header][Inactive]", "Header-Inaktiv]"))
    return c


class Skins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.TemporaryDirectory()
        cls.ziel = Path(cls.ordner.name)
        cls.skins = bauen.bauen(cls.ziel)

    @classmethod
    def tearDownClass(cls):
        cls.ordner.cleanup()

    def test_elf_skins_mit_eigenen_nummern(self):
        self.assertEqual([s["nummer"] for s in self.skins], list(range(1, 12)))
        self.assertEqual(len({s["id"] for s in self.skins}), 11)

    def test_jeder_skin_ist_vollstaendig(self):
        for s in self.skins:
            n = f"kniff-{s['id']}"
            for teil in (f"color-schemes/{n}.colors", f"plasma/desktoptheme/{n}/metadata.json", f"plasma/desktoptheme/{n}/colors",
                         f"plasma/desktoptheme/{n}/widgets/panel-background.svg", f"plasma/desktoptheme/{n}/dialogs/background.svg",
                         f"aurorae/themes/{n}/decoration.svg", f"aurorae/themes/{n}/{n}rc",
                         f"kniff/hintergrund/{s['id']}.svg", f"kniff/start/{s['id']}.svg"):
                self.assertTrue((self.ziel / teil).is_file(), teil)

    def test_alle_bilder_sind_gueltiges_svg(self):
        bilder = list(self.ziel.rglob("*.svg"))
        self.assertGreater(len(bilder), 100)
        for b in bilder:
            self.assertTrue(ET.parse(b).getroot().tag.endswith("svg"), b)

    def test_schrift_ist_lesbar(self):
        """Mindestens 4,5:1 nach WCAG 2.2 (AA) für normalen Text, 3:1 für Nebentext."""
        for s in self.skins:
            for datei in (self.ziel / f"color-schemes/kniff-{s['id']}.colors", self.ziel / f"plasma/desktoptheme/kniff-{s['id']}/colors"):
                c = lies_farben(datei)
                for g in GRUPPEN:
                    satz = c["Colors:" + g.replace("][Inactive", "-Inaktiv")]
                    def hexa(k): return "#%02x%02x%02x" % tuple(map(int, satz[k].split(",")))
                    grund = hexa("BackgroundNormal")
                    grenze = 3 if "Inactive" in g else 4.5
                    for k, m in (("ForegroundNormal", grenze), ("ForegroundInactive", 3)):
                        with self.subTest(skin=s["id"], datei=datei.name, gruppe=g, farbe=k):
                            self.assertGreaterEqual(kontrast(grund, hexa(k)), m)
            t = s["tipp"]
            with self.subTest(skin=s["id"], teil="Tipp"):
                self.assertGreaterEqual(kontrast(t["knopf"], t["knopftext"]), 4.5)

    def test_falsche_farbe_wird_abgelehnt(self):
        for falsch in ("rot", "#12", '#ffffff"/><script>'):
            with self.assertRaises(ValueError):
                bauen.farbe(falsch)


class Tasten(unittest.TestCase):
    def test_tipps_nennen_nur_belegte_tasten(self):
        tipps = (WURZEL / "leiste/contents/ui/Tipps.js").read_text("utf-8")
        genannt = set(re.findall(r'tasten: \["Win", "([A-Z]|Leertaste)"\]', tipps))
        skript = (WURZEL / "kwin/contents/code/main.js").read_text("utf-8")
        eigene = set(re.findall(r'\["([A-Z]|Space)", "', skript)) | set(re.findall(r'"Meta\+([A-Z])"', skript))
        eigene = {"Leertaste" if t == "Space" else t for t in eigene}
        self.assertEqual(genannt - eigene, {"D", "Y"})  # D: Plasma ab Werk, Y: setzt bin/kniff an der Leiste
        self.assertEqual(eigene - genannt, set())
        self.assertIn("Meta+Y", (WURZEL / "bin/kniff").read_text("utf-8"))

    def test_jede_eigene_taste_wird_bei_der_einrichtung_belegt(self):
        skript = (WURZEL / "kwin/contents/code/main.js").read_text("utf-8")
        belegt = re.search(r"TASTEN = \{(.*?)\}", (WURZEL / "installieren").read_text("utf-8"), re.S).group(1)
        for bereich in re.findall(r'\["\w+", "([a-z]+)", "', skript):
            self.assertIn(f'"kniff-{bereich}"', belegt)

    def test_keine_eigenschaft_verweist_auf_sich_selbst(self):
        """'aufgaben: aufgaben' meint in QML die eigene, noch leere Eigenschaft; Klicks bleiben dann ohne Wirkung."""
        for datei in WURZEL.glob("*/contents/ui/*.qml"):
            self.assertEqual(re.findall(r"^\s+(\w+): \1$", datei.read_text("utf-8"), re.M), [], datei.name)

    def test_pakete_haben_gueltige_beschreibung(self):
        for teil in ("leiste", "kwin", "start"):
            m = json.loads((WURZEL / teil / "metadata.json").read_text("utf-8"))
            self.assertEqual(m["KPlugin"]["License"], "GPL-3.0-or-later")


if __name__ == "__main__":
    unittest.main()
