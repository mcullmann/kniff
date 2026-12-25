"""Prüft Bildschirme, Regelung und Katalog der Einstellungen ohne Bildschirm und ohne Geräte."""
import copy
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from kniff import schirme  # noqa: E402

try:
    from kniff import auskunft, regelung
except ImportError:
    auskunft = regelung = None
QML = WURZEL / "kniff/qml"
SEITEN = json.loads((WURZEL / "kniff/daten/system.json").read_text("utf-8"))
OPTIONEN = [o for s in SEITEN for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o]

XRANDR = """Screen 0: minimum 320 x 200, current 3840 x 1080, maximum 16384 x 16384
eDP-1 connected primary 1920x1080+0+0 (0x46) normal (normal left inverted right x axis y axis) 344mm x 194mm
\tIdentifier: 0x42
\tTransform:  1.000000 0.000000 0.000000
\t            0.000000 1.000000 0.000000
\tmax bpc: 12 
\t\trange: (6, 12)
\tBroadcast RGB: Automatic 
\t\tsupported: Automatic, Full, Limited 16:235
  1920x1080 (0x46) 138.500MHz +HSync -VSync *current +preferred
        h: width  1920 start 1968 end 2000 total 2080 skew    0 clock  66.59KHz
        v: height 1080 start 1083 end 1088 total 1111           clock  59.93Hz
  1920x1080 (0x47) 110.000MHz +HSync -VSync
        h: width  1920 start 1968 end 2000 total 2080 skew    0 clock  52.00KHz
        v: height 1080 start 1083 end 1088 total 1111           clock  48.00Hz
  1280x720 (0x48) 74.500MHz +HSync -VSync
        h: width  1280 start 1344 end 1472 total 1664 skew    0 clock  44.77KHz
        v: height  720 start  723 end  728 total  748           clock  59.86Hz
HDMI-1 connected 1080x1920+1920+0 (0x50) left (normal left inverted right x axis y axis) 527mm x 296mm
\tTransform:  1.000000 0.000000 0.000000
  1920x1080 (0x50) 148.500MHz +HSync +VSync *current +preferred
        h: width  1920 start 2008 end 2052 total 2200 skew    0 clock  67.50KHz
        v: height 1080 start 1084 end 1089 total 1125           clock  60.00Hz
  1920x1080i (0x51) 74.250MHz +HSync +VSync Interlace
        h: width  1920 start 2008 end 2052 total 2200 skew    0 clock  33.75KHz
        v: height 1080 start 1084 end 1094 total 1125           clock  60.00Hz
DP-1 disconnected (normal left inverted right x axis y axis)
"""


class Bildschirme(unittest.TestCase):
    def setUp(self):
        self.alle = schirme.lies(XRANDR)
        self.da = [s for s in self.alle if s["da"]]

    def test_xrandr_wird_gelesen(self):
        a, b = self.da
        self.assertEqual((a["name"], a["haupt"], a["innen"], a["modus"], a["rate"]), ("eDP-1", True, True, "1920x1080", 59.93))
        self.assertEqual(a["modi"], [("1920x1080", 59.93), ("1920x1080", 48.0), ("1280x720", 59.86)])
        self.assertEqual({e["name"]: e["werte"] for e in a["eigen"]},
                         {"max bpc": ["6", "8", "10", "12"], "Broadcast RGB": ["Automatic", "Full", "Limited 16:235"]})
        self.assertEqual((b["drehung"], b["x"], schirme.flaeche(b)), ("left", 1920, (1080, 1920)))
        self.assertEqual(len(b["modi"]), 1, "Halbbilder werden nicht angeboten")
        self.assertEqual([s["name"] for s in self.alle if not s["da"]], ["DP-1"])

    def test_verschobene_schirme_haften_ohne_luecke(self):
        for x, y in ((3000, 100), (-4000, 50), (100, 5000), (200, -5000), (10, 10), (1000, 500)):
            liste = schirme.lege(copy.deepcopy(self.da), "HDMI-1", x, y)
            a, b = liste
            self.assertFalse(schirme.ueberlappt(a, b), (x, y))
            (ab, ah), (bb, bh) = schirme.flaeche(a), schirme.flaeche(b)
            quer = b["x"] in (a["x"] + ab, a["x"] - bb) and a["y"] < b["y"] + bh and b["y"] < a["y"] + ah
            hoch = b["y"] in (a["y"] + ah, a["y"] - bh) and a["x"] < b["x"] + bb and b["x"] < a["x"] + ab
            self.assertTrue(quer or hoch, (x, y, a["x"], a["y"], b["x"], b["y"]))
            self.assertEqual((min(a["x"], b["x"]), min(a["y"], b["y"])), (0, 0))

    def test_anordnen(self):
        for art, an, gleich in (("weiter", [True, True], [False, False]), ("gleich", [True, True], [False, True]),
                                ("innen", [True, False], [False, False]), ("aussen", [False, True], [False, False])):
            liste = schirme.ordne(copy.deepcopy(self.da), art)
            self.assertEqual(([s["an"] for s in liste], [s["gleich"] for s in liste]), (an, gleich), art)
            self.assertEqual(sum(s["haupt"] for s in liste), 1, art)
            self.assertTrue(next(s for s in liste if s["haupt"])["an"], art)

    def test_ein_schirm_bleibt_immer_an(self):
        for s in self.da:
            s["an"] = False
        self.assertTrue(any(s["an"] for s in schirme.raeume_auf(self.da)))
        self.assertTrue(schirme.ordne(copy.deepcopy(self.da[:1]), "aussen")[0]["an"])

    def test_aufruf_von_xrandr(self):
        liste = copy.deepcopy(self.da)
        self.assertNotIn("--scale", schirme.befehl(liste, self.alle), "Ohne Bedarf keine Skalierung, manche Treiber lehnen sie ab")
        liste[0]["groesse"] = 125
        b = schirme.befehl(schirme.schliesse_luecken(liste), self.alle)
        self.assertEqual(b[b.index("--scale") + 1], "0.8000")
        self.assertIn("1536x0", b, "Der zweite Schirm rückt nach")
        b = schirme.befehl(schirme.ordne(copy.deepcopy(self.da), "innen"), self.alle)
        self.assertEqual(b[-3:], ["--output", "HDMI-1", "--off"])

    def test_gemerkte_anordnung(self):
        lagen = {schirme.zusammenstellung(self.alle): schirme.kern(self.da)}
        lagen = json.loads(json.dumps(lagen))
        self.assertEqual(schirme.kern(schirme.gemerkt(self.alle, lagen)), schirme.kern(self.da))
        self.assertIsNone(schirme.gemerkt(self.alle[:1], lagen), "Andere Bildschirme, andere Anordnung")
        for feld, wert in (("modus", "9999x9999"), ("drehung", "schief"), ("groesse", 9), ("x", "weit")):
            kaputt = copy.deepcopy(lagen)
            next(iter(kaputt.values()))[0][feld] = wert
            self.assertIsNone(schirme.gemerkt(self.alle, kaputt), feld)
        for unsinn in ({}, None, {schirme.zusammenstellung(self.alle): 5}):
            self.assertIsNone(schirme.gemerkt(self.alle, unsinn))

    def test_nachtlicht(self):
        r, g, b = schirme.lichtfarbe(6500)
        self.assertGreater(min(r, g, b), .98)
        r, g, b = schirme.lichtfarbe(3000)
        self.assertTrue(r > g > b)
        kurve = schirme.rampe(256)
        self.assertEqual({len(k) for k in kurve}, {256})
        self.assertTrue(all(k[0] == 0 and k[-1] == 65535 and list(k) == sorted(k) for k in kurve))
        self.assertTrue(schirme.in_spanne(23 * 60, 20 * 60, 7 * 60) and schirme.in_spanne(60, 20 * 60, 7 * 60))
        self.assertFalse(schirme.in_spanne(12 * 60, 20 * 60, 7 * 60))
        self.assertEqual(schirme.nachtanteil(12 * 60, 20 * 60, 7 * 60), 0)
        self.assertEqual(schirme.nachtanteil(60, 20 * 60, 7 * 60), 1)

    def test_sonne(self):
        """Tag und Nacht sind zur Tagundnachtgleiche etwa gleich lang; im Sommer ist der Tag länger als im Winter."""
        def laenge(monat):
            auf, unter = schirme.sonne(52.5, 13.4, datetime.date(2026, monat, 21), 60)
            return unter - auf
        self.assertAlmostEqual(laenge(3), 730, delta=15)
        self.assertGreater(laenge(6), 960)
        self.assertLess(laenge(12), 480)


class Katalog(unittest.TestCase):
    def test_eindeutig_und_vollstaendig(self):
        self.assertEqual(len({s["id"] for s in SEITEN}), len(SEITEN))
        self.assertEqual(len({o["id"] for o in OPTIONEN}), len(OPTIONEN))
        for v in (o["wie"] for s in SEITEN for t in s["teile"] for o in t.get("optionen", []) if "wie" in o):
            self.assertIn(v, {o["id"] for o in OPTIONEN}, "Verweis ins Leere")
        for s in SEITEN:
            self.assertTrue(s["name"] and s["text"] and s["worte"] and s["teile"], s["id"])
            for t in s["teile"]:
                if "block" in t:
                    self.assertTrue((QML / f"einstellungen/{t['block']}.qml").is_file(), t["block"])

    def test_zeichen_gibt_es(self):
        zeichen = set(re.findall(r'"(\w+)": \'', (WURZEL / "kniff/bilder.py").read_text("utf-8")))
        code = "".join((WURZEL / f"kniff/{n}.py").read_text("utf-8") for n in ("auskunft", "funk"))
        genannt = {s["bild"] for s in SEITEN} | set(re.findall(r'"bild": "(\w+)"', code))
        genannt |= {t[0] for t in re.findall(r'"(?:input|audio|phone|computer|camera|printer)[\w-]*": \("(\w+)"()', code)}
        self.assertEqual(genannt - zeichen, set())

    def test_abhaengigkeiten_gibt_es(self):
        namen = {o["id"]: o for o in OPTIONEN}
        for o in OPTIONEN:
            for teil in filter(None, re.split(r"[&|,]", o.get("wenn", ""))):
                k, _, wert = teil.strip().lstrip("!").partition("=")
                self.assertIn(k.rstrip("!"), namen, o["id"])


@unittest.skipIf(regelung is None, "PyQt6 fehlt")
class Regeln(unittest.TestCase):
    werte = {o["id"]: o["vor"] for o in OPTIONEN}

    def test_vorgaben_sind_erlaubt(self):
        for o in OPTIONEN:
            self.assertEqual(regelung.pruefe(o["id"], o["vor"]), o["vor"], o["id"])

    def test_unsinn_wird_abgelehnt(self):
        for k, v in (("gibt.es.nicht", 1), ("nacht.an", "vielleicht"), ("nacht.staerke", 1000), ("nacht.von", "25:00"), ("nacht.zeit", "nie"),
                     ("design.programme", '"/><x>'), ("nacht.staerke", True)):
            with self.assertRaises(ValueError, msg=k):
                regelung.pruefe(k, v)
        self.assertEqual(regelung.gueltige({"nacht.an": True, "fremd": 1, "nacht.von": 5}), {"nacht.an": True})
        self.assertIs(regelung.aus_text("nacht.an", "an"), True)

    def test_zeiger_nur_was_geaendert_wurde(self):
        maus = "\tlibinput Accel Speed (300):\t0.0\n\tlibinput Natural Scrolling Enabled (301):\t0\n\tlibinput Accel Profile Enabled (302):\t1, 0, 0\n"
        pad = maus + "\tlibinput Tapping Enabled (310):\t0\n\tlibinput Send Events Mode Enabled (311):\t0, 0\n"
        self.assertEqual(regelung.zeigerbefehle(9, maus, self.werte, set()), [])
        w = {**self.werte, "maus.tempo": 50, "pad.tempo": -20, "maus.profil": False, "pad.an": False}
        self.assertEqual(regelung.zeigerbefehle(9, maus, w, {"maus.tempo", "maus.profil", "pad.tempo"}),
                         [["xinput", "set-prop", "9", "libinput Accel Speed", "0.50"], ["xinput", "set-prop", "9", "libinput Accel Profile Enabled", "0", "1", "0"]])
        self.assertEqual(regelung.zeigerbefehle(8, pad, w, {"maus.tempo", "pad.tempo", "pad.an"}),
                         [["xinput", "set-prop", "8", "libinput Accel Speed", "-0.20"], ["xinput", "set-prop", "8", "libinput Send Events Mode Enabled", "1", "0"]])

    def test_tastatur(self):
        self.assertEqual(regelung.tastaturbefehle(self.werte, set(), ""), [], "Ohne Änderung bleibt die Tastatur, wie das System sie einrichtet")
        b = regelung.tastaturbefehle(self.werte, set(), "de, us(intl), ;rm -rf")
        self.assertEqual(b[0], ["setxkbmap", "-layout", "de,us", "-variant", ",intl"])
        self.assertEqual(b[-1][:3], ["xset", "r", "rate"])

    def test_strom(self):
        self.assertEqual(regelung.strombefehle(10, 10, True), [["xset", "s", "off"], ["xset", "-dpms"]])
        self.assertEqual(regelung.strombefehle(0, 0, False), [["xset", "s", "off"], ["xset", "-dpms"]])
        self.assertEqual(regelung.strombefehle(10, 10, False)[-1], ["xset", "dpms", "630", "630", "630"], "Erst das Sperrbild, dann dunkel")


if __name__ == "__main__":
    unittest.main()
