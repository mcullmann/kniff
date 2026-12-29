"""Farben aus dem Hintergrundbild: Finden, Übernehmen und vor allem die Lesbarkeit."""
import itertools
import random
import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import skins  # noqa: E402

try:
    from PyQt6.QtGui import QColor, QImage

    from rastona import bildfarben as bf
except ImportError:
    bf = None
SKINS = skins.lade_skins()


def bild(*teile):
    """[(Farbe, Anteil in Prozent)] als Bildpunkte"""
    return [tuple(int(f[i:i + 2], 16) for i in (1, 3, 5)) for f, n in teile for _ in range(n * 10)]


@unittest.skipIf(bf is None, "PyQt6 fehlt")
class Bildfarben(unittest.TestCase):
    def test_farbraum_hin_und_zurueck(self):
        for r, g, b in itertools.product((0, 51, 128, 200, 255), repeat=3):
            f = f"#{r:02x}{g:02x}{b:02x}"
            zurueck = bf.aus_oklch(*bf.zerlegt(f))
            self.assertLessEqual(max(abs(int(f[i:i + 2], 16) - int(zurueck[i:i + 2], 16)) for i in (1, 3, 5)), 2, (f, zurueck))
        self.assertRegex(bf.aus_oklch(.9, .4, 260), "^#[0-9a-f]{6}$")     # gibt es auf keinem Bildschirm

    def test_findet_die_farben(self):
        gruen, blau = "#2f7d3c", "#7fc4ee"
        gefunden = bf.toene(bild((gruen, 60), (blau, 30), ("#808080", 10)))
        self.assertEqual(len(gefunden), 2)
        for f, soll in zip(gefunden, (gruen, blau)):
            self.assertLess(bf.abstand(bf.zerlegt(f)[2], bf.zerlegt(soll)[2]), 12)
        # Eine kräftige Blüte steht vor einer blassen Wand.
        self.assertLess(bf.abstand(bf.zerlegt(bf.toene(bild(("#d8d2c4", 85), ("#e0218a", 15)))[0])[2], bf.zerlegt("#e0218a")[2]), 12)

    def test_ohne_farbe(self):
        for grau in ([("#ffffff", 100)], [("#000000", 100)], [("#222222", 50), ("#c8c8c8", 50)], [("#c8c6c4", 100)]):
            self.assertEqual(bf.toene(bild(*grau)), [], grau)
        self.assertEqual(bf.toene([]), [])
        self.assertEqual(bf.lies("/gibt/es/nicht"), ([], []))

    def test_liest_dateien(self):
        with tempfile.TemporaryDirectory() as t:
            b = QImage(3000, 7, QImage.Format.Format_ARGB32)        # ein sehr schmales Bild
            b.fill(QColor("#c02040"))
            b.save(t + "/schmal.png")
            farben, punkte = bf.lies(t + "/schmal.png")
            self.assertEqual((len(farben), punkte[0]), (1, (0xc0, 0x20, 0x40)))
            b.fill(0)
            b.save(t + "/leer.png")
            self.assertEqual(bf.lies(t + "/leer.png"), ([], []))
        for s in SKINS:
            self.assertTrue(bf.lies(skins.DATEN / f"skins/hintergrund/{s['id']}.svg")[1], s["id"])

    def test_alles_bleibt_lesbar(self):
        """Jeder Skin, Farben rund um den Farbkreis, dahinter vom schwarzen bis zum weißen Foto, blass bis übertrieben kräftig."""
        bilder = [bild((bf.aus_oklch(h, c, w), 70), (rest, 30)) for w in range(0, 360, 45) for h, c in ((.35, .1), (.65, .2), (.88, .09)) for rest in ("#ffffff", "#000000")]
        bilder += [bild(("#ffffff", 100)), bild(("#000000", 100)), bild(("#ffffff", 50), ("#000000", 50))]
        for b in bilder:
            gelesen = bf.toene(b), b
            enden = min(b, key=sum), max(b, key=sum)
            for s, (wie, kraft) in itertools.product(SKINS, (("alles", 100), ("alles", 200), ("akzent", 100))):
                w = bf.werte(s, {}, gelesen, wie, kraft)
                for k, v in w.items():
                    self.assertEqual(skins.pruefe(k, v, SKINS), v)
                f = skins.fertig(s, w)
                l, k, t, r, p = f["leiste"], f["klappe"], f["tipp"], f["fenster"], f["farben"]
                wo = (s["id"], wie, kraft, gelesen[0], w)
                for hinten in enden:
                    for hoehe in bf.ZEILEN:
                        self.assertGreaterEqual(round(skins.kontrast(skins.misch("#%02x%02x%02x" % hinten, *bf.auf_hoehe(l["fuellung"], hoehe)), l["text"]), 2), 4.5, wo)
                    if l["unschaerfe"]:
                        self.assertGreaterEqual(round(skins.kontrast(skins.misch(k["grund"], "#%02x%02x%02x" % hinten, .14), k["text"]), 2), 3, wo)
                for name, a, c, m in (("Klappe", k["grund"], k["text"], 4.5), ("Nebentext", k["grund"], k["neben"], 3), ("Knopf", k["akzent"], k["akzenttext"], 4.5),
                                      ("Tipp", t["flaeche"], t["text"], 4.5), ("Tippknopf", t["knopf"], t["knopftext"], 4.5), ("Titel", r["titelAktiv"], r["titelTextAktiv"], 4.5),
                                      ("Auswahl", p["auswahl"], p["text"], 4.5), ("Akzent im Fenster", p["fenster"], p["akzent"], 3), ("Knopf im Fenster", p["akzent"], p["akzenttext"], 4.5)):
                    self.assertGreaterEqual(round(skins.kontrast(a, c), 2), m, (name, *wo))

    def test_lesbar_ueber_jedem_bildpunkt(self):
        """Durchscheinende Leiste über bunten Bildern: Der dunkelste Bildpunkt ist hinter Glas nicht immer der ungünstigste."""
        z = random.Random(5)
        for _ in range(150):
            b = [tuple(z.randrange(256) for _ in range(3)) for _ in range(40)]
            for s, wie, dicht in itertools.product(SKINS, ("alles", "akzent"), (20, 60)):
                eigene = {"deckkraft": dicht}
                w = bf.werte(s, eigene, (bf.toene(b), b), wie, z.choice((20, 100, 200)))
                l = skins.anwenden(s, {**eigene, **w})["leiste"]
                schlecht = min(skins.kontrast(skins.misch("#%02x%02x%02x" % p, *bf.auf_hoehe(l["fuellung"], t)), l["text"]) for p in b[:12] for t in bf.ZEILEN)
                self.assertGreaterEqual(round(schlecht, 2), 4.5, (s["id"], wie, dicht, w))

    def test_heller_skin_bleibt_hell(self):
        gelesen = bf.toene(bild(("#1c5fb0", 100))), bild(("#1c5fb0", 100))
        for s in SKINS:
            w = bf.werte(s, {}, gelesen)
            vorher, nachher = (bf.zerlegt(f)[0] for f in (skins.standard(s)["leistenfarbe"], w["leistenfarbe"]))
            self.assertLess(abs(vorher - nachher), .06, s["id"])
        self.assertEqual(set(bf.werte(SKINS[0], {}, gelesen, "akzent")), {"akzent"})
        self.assertEqual(bf.werte(SKINS[0], {}, gelesen, "aus"), {})
        self.assertEqual(set(bf.werte(SKINS[0], {}, gelesen)), set(bf.FARBEN))

    def test_farbe_waehlen(self):
        b = bild(("#2f7d3c", 60), ("#d83a3a", 40))
        eins, zwei, drei = (bf.werte(SKINS[0], {}, (bf.toene(b), b), wahl=n)["akzent"] for n in (1, 2, 3))
        self.assertNotEqual(eins, zwei)
        self.assertEqual(eins, drei, "Hat ein neues Bild weniger Farben, gilt wieder die erste")

    def test_eigene_wahl_geht_vor(self):
        e = {"skin": "glas", "system": {"grund.farben": "alles"}, "anpassungen": {"glas": {"akzent": "#111111", "hoehe": 60}, "bild": {"akzent": "#aa3311", "leistenfarbe": "#fff0ee", "deckkraft": 95}}}
        self.assertEqual(skins.eigene(e["anpassungen"], "glas")["akzent"], "#aa3311")
        self.assertFalse(skins.selbst_gewaehlt(e, ["hoehe", "deckkraft"]), "Andere Optionen lassen die Farben in Ruhe")
        self.assertTrue(skins.selbst_gewaehlt(e, ["akzent"]))
        self.assertEqual(e, {"skin": "glas", "system": {}, "anpassungen": {"glas": {"akzent": "#aa3311", "leistenfarbe": "#fff0ee", "deckkraft": 95, "hoehe": 60}}})


if __name__ == "__main__":
    unittest.main()
