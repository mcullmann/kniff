"""Prüft Bildschirme, Regelung und Katalog der Einstellungen ohne Bildschirm und ohne Geräte."""
import copy
import datetime
import json
import re
import struct
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import schirme  # noqa: E402

try:
    from rastona import auskunft, regelung
except ImportError:
    auskunft = regelung = None
QML = WURZEL / "rastona/qml"
SEITEN = json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8"))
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

    def test_hoehenunterschied_ist_frei(self):
        """Ohne Einrasten bleibt jeder Punkt erhalten; mit Einrasten zieht nur die nahe Kante an."""
        self.da[1]["drehung"] = "normal"
        for y in (-900, -133, -7, 0, 7, 500, 1000):
            liste = schirme.lege(copy.deepcopy(self.da), "HDMI-1", 1930, y)
            self.assertEqual(liste[1]["y"] - liste[0]["y"], y)
            self.assertEqual(schirme.nachbar(liste, "HDMI-1")[1:], ("rechts", y))
            self.assertEqual(schirme.nachbar(liste, "eDP-1")[1:], ("links", -y))
        self.assertEqual(schirme.nachbar(schirme.lege(copy.deepcopy(self.da), "HDMI-1", 1930, 7, 60), "HDMI-1")[2], 0)

    def test_seite_und_versatz(self):
        for seite in schirme.SEITEN:
            for versatz in (-300, 0, 55, 99999):
                liste = schirme.stelle(copy.deepcopy(self.da), "HDMI-1", "eDP-1", seite, versatz)
                a, wo, v = schirme.nachbar(liste, "HDMI-1")
                self.assertEqual((a["name"], wo), ("eDP-1", seite))
                self.assertTrue(v == versatz or versatz == 99999 and v < 1920)

    def test_versatz_ueberlebt_neue_aufloesung(self):
        liste = schirme.stelle(copy.deepcopy(self.da), "HDMI-1", "eDP-1", "links", 120)
        vorher = schirme.beziehungen(liste)
        liste[0]["modus"], liste[1]["groesse"] = "1280x720", 150
        self.assertEqual(schirme.nachbar(schirme.nach_aenderung(liste, vorher), "HDMI-1")[1:], ("links", 120))

    def test_dritter_schirm_macht_platz(self):
        drei = copy.deepcopy(self.da) + [{**copy.deepcopy(self.da[1]), "name": "DP-1", "nr": 3, "drehung": "normal", "x": 3000}]
        schirme.fuege(drei)
        for name in ("HDMI-1", "DP-1", "eDP-1"):
            for bezug in {"HDMI-1", "DP-1", "eDP-1"} - {name}:
                for seite in schirme.SEITEN:
                    liste = schirme.stelle(copy.deepcopy(drei), name, bezug, seite, 40)
                    self.assertFalse(any(schirme.ueberlappt(a, b) for a in liste for b in liste if a is not b), (name, bezug, seite))
                    self.assertEqual(len(schirme.beziehungen(liste)), 2, "Alle hängen zusammen")
                    self.assertTrue(schirme.kante(*(next(s for s in liste if s["name"] == n) for n in (bezug, name)))[0] == seite)

    def test_vergroesserte_schirme_erst_zuruecksetzen(self):
        self.assertEqual(len(schirme.befehle(self.da, self.alle)), 1)
        self.alle[0]["faktor"] = .8
        vor, ziel = schirme.befehle(self.da, self.alle)
        self.assertEqual(vor, ["xrandr", "--output", "eDP-1", "--scale", "1"])
        self.assertNotIn("--scale", ziel)

    def test_maus_kommt_ueber_versetzte_kanten(self):
        links, rechts = (0, 133, 1600, 900), (1600, 0, 1920, 1080)
        self.assertEqual(schirme.sprung([links, rechts], 1600, 60, -9, 0), (1599, 133))
        self.assertEqual(schirme.sprung([links, rechts], 1600, 1070, -9, 2), (1599, 1032))
        for ort in ((1600, 500, -9, 0), (1600, 60, 9, 0), (1600, 60, -1, 9), (1700, 60, -9, 0), (3519, 60, 9, 0), (0, 200, -9, 0)):
            self.assertIsNone(schirme.sprung([links, rechts], *ort), ort)
        self.assertEqual(schirme.sprung([(0, 0, 800, 600), (200, 600, 800, 600)], 10, 599, 0, 5), (200, 600))

    def test_empfohlene_groesse(self):
        self.assertEqual(schirme.empfohlene_groesse({"breite_mm": 527, "hoehe_mm": 296, "modus": "1920x1080"}), 100)
        self.assertEqual(schirme.empfohlene_groesse({"breite_mm": 597, "hoehe_mm": 336, "modus": "3840x2160"}), 150)
        self.assertEqual(schirme.empfohlene_groesse({"breite_mm": 0, "hoehe_mm": 0, "modus": "1920x1080"}), 0)

    def test_farbprofil(self):
        kurve = [min(65535, i * 300) for i in range(256)]
        vcgt = b"vcgt" + bytes(4) + struct.pack(">IHHH", 0, 1, 256, 2) + struct.pack(">256H", *kurve)
        name = b"desc" + bytes(4) + struct.pack(">I", 5) + b"Test\0"
        kopf = bytes(36) + b"acsp" + bytes(88) + struct.pack(">I", 2)
        kopf += struct.pack(">4sII", b"desc", 156, len(name)) + struct.pack(">4sII", b"vcgt", 156 + len(name), len(vcgt))
        titel, kurven = schirme.profil(kopf + name + vcgt)
        self.assertEqual((titel, len(kurven)), ("Test", 3))
        self.assertEqual(schirme.durch_kurve(schirme.rampe(256), kurven)[0], kurve)
        for unsinn in (b"", b"x" * 200, (kopf + name + vcgt)[:140]):
            with self.assertRaises((ValueError, struct.error, IndexError)):
                schirme.profil(unsinn)

    def test_anordnen(self):
        for art, an, gleich in (("weiter", [True, True], [False, False]), ("gleich", [True, True], [False, True]),
                                ("innen", [True, False], [False, False]), ("aussen", [False, True], [False, False])):
            liste = schirme.ordne(copy.deepcopy(self.da), art)
            self.assertEqual(([s["an"] for s in liste], [s["gleich"] for s in liste]), (an, gleich), art)
            self.assertEqual(sum(s["haupt"] for s in liste), 1, art)
            self.assertTrue(next(s for s in liste if s["haupt"])["an"], art)

    def test_erweitern_laesst_die_anordnung_in_ruhe(self):
        liste = schirme.stelle(copy.deepcopy(self.da), "HDMI-1", "eDP-1", "links", 120)
        neu = {**copy.deepcopy(self.da[1]), "name": "DP-1", "nr": 3, "an": False, "x": 0, "y": 0}
        liste = schirme.ordne(liste + [neu], "weiter")
        self.assertEqual(schirme.nachbar(liste, "HDMI-1")[1:], ("links", 120))
        self.assertEqual(schirme.nachbar(liste, "DP-1")[1:], ("rechts", 0))

    def test_ein_schirm_bleibt_immer_an(self):
        for s in self.da:
            s["an"] = False
        self.assertTrue(any(s["an"] for s in schirme.raeume_auf(self.da)))
        self.assertTrue(schirme.ordne(copy.deepcopy(self.da[:1]), "aussen")[0]["an"])

    def test_aufruf_von_xrandr(self):
        liste = copy.deepcopy(self.da)
        self.assertNotIn("--scale", schirme.befehl(liste, self.alle), "Ohne Bedarf keine Skalierung, manche Treiber lehnen sie ab")
        vorher = schirme.beziehungen(liste)
        liste[0]["groesse"] = 125
        b = schirme.befehl(schirme.nach_aenderung(liste, vorher), self.alle)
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
        for s in self.alle:
            s["kennung"] = "" if s["name"] == "HDMI-1" else s["kennung"]
        self.assertIsNotNone(schirme.gemerkt(self.alle, {"eDP-1:x HDMI-1:y": schirme.kern(self.da)}), "Ohne Kennung zählt der Anschluss")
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
        zeichen = set(re.findall(r'"(\w+)": \'', (WURZEL / "rastona/bilder.py").read_text("utf-8")))
        code = "".join((WURZEL / f"rastona/{n}.py").read_text("utf-8") for n in ("auskunft", "funk"))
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

    def test_kein_umbau_loest_das_sperrbild(self):
        """Mit „grab:…“ nimmt ein Tastendruck dem Sperrbild Tastatur und Maus. Rastona setzt das nie, auch nicht aus alten Einstellungen, und bietet es nicht an."""
        b = regelung.tastaturbefehle(self.werte, set(), "", ["grab:break_actions", "ctrl:swapcaps", "GRAB:debug", 5])
        self.assertEqual(b[0], ["setxkbmap", "-option", "", "-option", "ctrl:swapcaps"])
        self.assertFalse([u for u in auskunft.umbauten() if u[0].startswith("grab:")])

    def test_strom(self):
        self.assertEqual(regelung.strombefehle(10, 10, True), [["xset", "s", "off"], ["xset", "-dpms"]])
        self.assertEqual(regelung.strombefehle(0, 0, False), [["xset", "s", "off"], ["xset", "-dpms"]])
        self.assertEqual(regelung.strombefehle(10, 10, False)[-1], ["xset", "dpms", "630", "630", "630"], "Erst das Sperrbild, dann dunkel")

    def test_strom_nur_eine_reihe_auf_einmal(self):
        """Meldet sich ein Video ab und gleich wieder an, gilt am Ende die letzte Meldung."""
        laufend, getan = [], []

        class Kern:
            class befehle:
                @staticmethod
                def los(b, fertig):
                    laufend.append((b, fertig))

        class R:
            kern, stromliste, stromdanach = Kern, None, None
            stelle_strom = regelung.Regelung.stelle_strom

        r, an, aus = R(), regelung.strombefehle(10, 10, False), regelung.strombefehle(10, 10, True)
        for liste in (an, aus, an, aus):
            r.stelle_strom(liste)
            self.assertEqual(len(laufend), 1)
        while laufend:
            b, fertig = laufend.pop(0)
            getan.append(b)
            fertig(0, "", "")
            self.assertLessEqual(len(laufend), 1)
        self.assertEqual(getan, an + aus)
        r.stelle_strom(an)
        self.assertEqual(len(laufend), 1, "Danach geht es ganz normal weiter")


if __name__ == "__main__":
    unittest.main()
