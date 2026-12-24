"""Prüft die Anpassungen: jede Option wirkt, jeder Randwert lässt sich bauen, Schrift bleibt lesbar."""
import random
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
import anpassen  # noqa: E402
import bauen  # noqa: E402

SKINS = bauen.lade_skins()
FARBEN = ("#ffffff", "#000000", "#ff0000", "#ffff00", "#0a64c2", "#808080")


def randwerte(o):
    return {"regler": [o.get("von"), o.get("bis")], "farbe": FARBEN, "schalter": [True, False],
            "wahl": list(o.get("werte", {}))}[o["art"]]


class Anpassen(unittest.TestCase):
    def test_standard_ist_vollstaendig_und_erlaubt(self):
        for s in SKINS:
            werte = anpassen.standard(s)
            self.assertEqual(set(werte), set(anpassen.OPTIONEN))
            for k, v in werte.items():
                with self.subTest(skin=s["id"], option=k):
                    self.assertEqual(anpassen.pruefe(k, v, SKINS), v)

    def test_ohne_anpassung_bleibt_der_skin_wie_entworfen(self):
        for s in SKINS:
            neu = anpassen.anwenden(s, {})
            for teil in ("farben", "ablage", "tipp", "fenster", "startknopf"):
                self.assertEqual(neu[teil], s[teil])
            self.assertEqual({k: neu["leiste"][k] for k in s["leiste"]}, s["leiste"])

    def test_jede_option_wirkt(self):
        licht = {"lichtkante": 50}  # Ohne Lichtkante hat ihre Farbe nichts zu färben.
        for s in SKINS:
            grund = anpassen.anwenden(s, licht)
            for k, o in anpassen.OPTIONEN.items():
                andere = [v for v in randwerte(o) if v != anpassen.standard(s)[k]]
                with self.subTest(skin=s["id"], option=k):
                    self.assertTrue(any(anpassen.anwenden(s, {**licht, k: v}) != grund for v in andere))

    def test_jeder_randwert_laesst_sich_bauen(self):
        zufall = random.Random(7)
        with tempfile.TemporaryDirectory() as t:
            for s in SKINS:
                faelle = [{k: v} for k, o in anpassen.OPTIONEN.items() for v in randwerte(o)]
                faelle += [{k: zufall.choice(randwerte(o)) for k, o in anpassen.OPTIONEN.items()} for _ in range(40)]
                for werte in faelle:
                    with self.subTest(skin=s["id"], werte=werte):
                        neu = anpassen.anwenden(s, werte)
                        for teil in bauen.TEILE:
                            bauen.baue_teil(t, teil, neu, "eigen-test")
                        for b in (Path(t) / "plasma/desktoptheme/kniff-eigen-test/widgets/panel-background.svg",
                                  Path(t) / "aurorae/themes/kniff-eigen-test/decoration.svg"):
                            ET.parse(b)

    def test_schrift_bleibt_bei_jeder_farbe_lesbar(self):
        for s in SKINS:
            for leiste in FARBEN:
                for akzent in FARBEN:
                    n = anpassen.anwenden(s, {"leistenfarbe": leiste, "akzent": akzent, "titelfarbe": leiste})
                    with self.subTest(skin=s["id"], leiste=leiste, akzent=akzent):
                        k = anpassen.kontrast
                        self.assertGreaterEqual(k(n["leiste"]["text"], leiste), 4.5)
                        self.assertGreaterEqual(k(n["tipp"]["text"], n["tipp"]["flaeche"]), 4.5)
                        self.assertGreaterEqual(k(n["tipp"]["knopf"], n["tipp"]["knopftext"]), 4.5)
                        self.assertGreaterEqual(k(n["farben"]["akzent"], n["farben"]["akzenttext"]), 4.5)
                        self.assertGreaterEqual(k(n["fenster"]["titelTextAktiv"], n["fenster"]["titelAktiv"]), 4.5)
                        self.assertGreaterEqual(k(n["farben"]["text"], n["farben"]["auswahl"]), 4.5)

    def test_ungueltige_werte_werden_abgelehnt(self):
        for k, v in (("hoehe", "999"), ("hoehe", "nan"), ("hoehe", "x"), ("akzent", "#ffffff;rm"), ("akzent", "#80ffffff"),
                     ("seite", "mitte"), ("schwebend", "vielleicht"), ("gibtsnicht", "1")):
            with self.subTest(option=k, wert=v), self.assertRaises(ValueError):
                anpassen.pruefe(k, v, SKINS)


if __name__ == "__main__":
    unittest.main()
