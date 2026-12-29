"""Platz und Form der Leisten."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import leisten, skins  # noqa: E402

EINER = [{"x": 0, "y": 0, "width": 1600, "height": 900}]
ZWEI = EINER + [{"x": 1600, "y": 0, "width": 1280, "height": 700}]


def plan(schirme=EINER, haupt=0, laengen=None, **werte):
    s = skins.fertig(next(s for s in skins.lade_skins() if s["id"] == "lichtkante"), werte)
    return leisten.plane(schirme, haupt, s["leiste"], s["werte"], laengen, 24)


def innerhalb(l):
    k, f = l["kasten"], l["fenster"]
    return k["x"] >= 0 and k["y"] >= 0 and k["x"] + k["width"] <= f["width"] and k["y"] + k["height"] <= f["height"]


class Platz(unittest.TestCase):
    def test_ohne_anpassung_fuellt_die_leiste_die_untere_kante(self):
        (l,), (frei,) = plan(hoehe=72)
        self.assertEqual(l["fenster"], {"x": 0, "y": 900 - 96, "width": 1600, "height": 96})
        self.assertEqual(l["kasten"], {"x": 0, "y": 24, "width": 1600, "height": 72})
        self.assertEqual((set(l["rand"]), l["teilweise"]), (set("ulr"), False))
        self.assertEqual(frei, {"x": 0, "y": 0, "width": 1600, "height": 828})

    def test_jede_kante_jede_form(self):
        """Keine Zusammenstellung ragt aus ihrem Fenster oder Bildschirm, und jede Klickfläche reicht bis an die eigene Kante."""
        kanten = ("unten", "oben", "links", "rechts")
        for seite in kanten:
            for zweit in ("aus", *kanten):
                for art in ("voll", "inhalt", "anteil"):
                    for ort in ("anfang", "mitte", "ende"):
                        for schwebt in (False, True):
                            for versatz in (-1000, 0, 35, 1000):
                                w = dict(seite=seite, zweitleiste=zweit, leistenlaenge=art, leistenort=ort, schwebend=schwebt, leistenversatz=versatz)
                                with self.subTest(**w):
                                    ls, frei = plan(ZWEI, laengen={0: 400, 1: 9999, 2: 9999}, leistenschirme="alle", **w)
                                    self.assertEqual(len(ls), 2 if zweit == "aus" else 4)
                                    self.assertEqual([l["nr"] for l in ls], list(range(len(ls))))
                                    for l in ls:
                                        self.assertTrue(innerhalb(l), l)
                                        f, s, k = l["fenster"], l["schirm"], l["klick"]
                                        self.assertTrue(s["x"] <= f["x"] and f["x"] + f["width"] <= s["x"] + s["width"], l)
                                        self.assertTrue(s["y"] <= f["y"] and f["y"] + f["height"] <= s["y"] + s["height"], l)
                                        bis = {"unten": k["y"] + k["height"] == f["height"], "oben": k["y"] == 0, "links": k["x"] == 0, "rechts": k["x"] + k["width"] == f["width"]}
                                        self.assertTrue(bis[l["seite"]], l)
                                    for f in frei:
                                        self.assertTrue(f["width"] > 0 and f["height"] > 0)

    def test_stelle_an_der_kante(self):
        k = lambda **w: plan(laengen={0: 400}, leistenlaenge="inhalt", **w)[0][0]["kasten"]["x"]
        self.assertEqual([k(leistenort=o) for o in ("anfang", "mitte", "ende")], [0, 600, 1200])
        self.assertEqual(k(leistenversatz=-100), 500)
        self.assertEqual(k(leistenversatz=1000), 1200)
        self.assertEqual(k(leistenort="anfang", schwebend=True, leistenabstand=20), 20)

    def test_anliegende_enden(self):
        """Nur wo die Leiste anliegt, bleibt sie gerade."""
        r = lambda **w: set(plan(laengen={0: 400}, leistenlaenge="inhalt", **w)[0][0]["rand"])
        self.assertEqual(r(), set("u"))
        self.assertEqual(r(leistenort="anfang"), set("ul"))
        self.assertEqual(r(leistenort="ende", seite="links"), set("lu"))
        self.assertEqual(r(leistenort="anfang", seite="links", zweitleiste="oben"), set("lo"))

    def test_zweite_leiste_macht_der_ersten_platz(self):
        (a, b), (frei,) = plan(seite="links", hoehe=60, zweitleiste="oben", zweithoehe=30)
        self.assertEqual((a["kasten"]["y"], a["kasten"]["height"]), (30, 870))
        self.assertEqual(b["fenster"]["width"], 1600)
        self.assertEqual(frei, {"x": 60, "y": 30, "width": 1540, "height": 870})
        (a, b), (frei,) = plan(seite="unten", hoehe=60, zweitleiste="unten", zweithoehe=30)      # an derselben Kante übereinander
        self.assertEqual(b["fenster"]["y"] + b["fenster"]["height"], 840)
        self.assertEqual(frei["height"], 810)

    def test_bildschirme(self):
        auf = lambda wahl, s=ZWEI, haupt=0: [l["schirmnr"] for l in plan(s, haupt, leistenschirme=wahl)[0]]
        self.assertEqual((auf("haupt"), auf("alle"), auf("neben")), ([0], [0, 1], [1]))
        self.assertEqual(auf("alle", haupt=1), [1, 0])
        self.assertEqual(auf("neben", EINER), [0])        # ohne zweiten Bildschirm darf die Leiste nicht verschwinden


class Raender(unittest.TestCase):
    def rand(self, nr, **w):
        l = plan(ZWEI, leistenschirme="alle", hoehe=70, **w)[0][nr]
        s = leisten.strut(l, 1, (2880, 900))
        return s, leisten.ragt_hinein(s, 1, l["schirm"], ZWEI)

    def test_rand_zaehlt_von_der_ganzen_flaeche(self):
        self.assertEqual(self.rand(0), ([0, 0, 0, 70, 0, 0, 0, 0, 0, 0, 0, 1599], False))
        self.assertEqual(self.rand(1), ([0, 0, 0, 270, 0, 0, 0, 0, 0, 0, 1600, 2879], False))

    def test_zwischen_zwei_bildschirmen(self):
        self.assertEqual(self.rand(1, seite="links"), ([1670, 0, 0, 0, 0, 699, 0, 0, 0, 0, 0, 0], True))
        self.assertFalse(self.rand(0, seite="links")[1])
        self.assertTrue(self.rand(0, seite="rechts")[1])

    def test_doppelte_groesse(self):
        l = plan([{"x": 0, "y": 0, "width": 1920, "height": 1080}], hoehe=70)[0][0]
        self.assertEqual(leisten.strut(l, 2, (3840, 2160))[3:], [140, 0, 0, 0, 0, 0, 0, 0, 3839])

    def test_ablegen_mit_der_maus(self):
        s = ZWEI[1]
        self.assertEqual(leisten.ablegen(s, 1610, 60), ("links", "anfang"))
        self.assertEqual(leisten.ablegen(s, 2240, 690), ("unten", "mitte"))
        self.assertEqual(leisten.ablegen(s, 2870, 600), ("rechts", "ende"))


class Hervorholen(unittest.TestCase):
    ALT = (0, 0, 1366, 696)

    def test_nur_was_die_leiste_neu_verdeckt(self):
        oben, links, unten = (0, 30, 1366, 666), (72, 0, 1294, 768), (0, 0, 1366, 600)
        for fenster, neu, soll in (
                ((0, 0, 500, 300), oben, (0, 30)), ((0, 10, 500, 10), oben, (0, 30)), ((200, 100, 500, 300), oben, (200, 100)),
                ((0, 0, 500, 300), links, (72, 0)), ((-100, 50, 500, 300), links, (-100, 50)),
                ((100, 396, 500, 300), unten, (100, 300)), ((100, 20, 500, 676), unten, (100, 0)),
                ((100, 650, 500, 300), unten, (100, 560)), ((100, 500, 500, 300), unten, (100, 500)),
                ((0, 0, 500, 300), self.ALT, (0, 0))):
            self.assertEqual(leisten.hinein(fenster, self.ALT, neu), soll + fenster[2:], (fenster, neu))


class Vergroesserung(unittest.TestCase):
    """Bei doppelter Größe darf die Punktdichte aus xsettings die Verdopplung nicht ein zweites Mal bringen."""

    def test_eigene_programme(self):
        from unittest import mock
        from rastona import design
        with mock.patch.dict("os.environ", {"GDK_SCALE": "2"}), mock.patch("rastona.einstellungen.Einstellungen", lambda: {"system": {"schrift.groesse": 150}}):
            self.assertEqual(design.qt_masse(), {"QT_SCALE_FACTOR": "2", "QT_FONT_DPI": "144"})
        with mock.patch.dict("os.environ", {"GDK_SCALE": "1"}):
            self.assertEqual(design.qt_masse(), {})


if __name__ == "__main__":
    unittest.main()
