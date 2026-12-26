"""Tasten, Fensterregeln, Automatik und Sichern, soweit es ohne Bildschirm geht."""
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from kniff import design, einstellungen, regeln, skins, tasten  # noqa: E402

try:
    from kniff import fenster, regelung, werkstatt
except ImportError:
    fenster = regelung = werkstatt = None
SKIN = skins.fertig(skins.lade_skins()[-1], {})
KATALOG = json.loads((WURZEL / "kniff/daten/system.json").read_text("utf-8"))
OPTIONEN = {o["id"]: o for s in KATALOG for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o}


class Tasten(unittest.TestCase):
    def test_schreibweise(self):
        self.assertEqual(tasten.pruefe_kombi("Umschalt+Win+K"), "Win+Umschalt+k")
        self.assertEqual(tasten.pruefe_kombi("F8"), "F8")
        for k in ("k", "Umschalt+k", "Win", "Win+Win+k", "Alt+F4", "Alt+Tab", "", "Win+", "Win+a b", None, 3):
            with self.assertRaises(ValueError, msg=k):
                tasten.pruefe_kombi(k)

    def test_vorgabe_ist_gueltig(self):
        self.assertEqual(tasten.gueltige(tasten.VORGABE), tasten.VORGABE)

    def test_plan_und_abweichung_heben_sich_auf(self):
        eigen = {"Win+Left": "", "Win+b": "befehl:true", "Win+j": "links"}
        plan = tasten.plan(eigen)
        self.assertNotIn("Win+Left", plan)
        self.assertEqual(plan["Win+j"], "links")
        self.assertEqual(tasten.abweichung(plan), eigen)
        self.assertEqual(tasten.abweichung(tasten.plan({})), {})

    def test_kaputtes_faellt_weg(self):
        self.assertEqual(tasten.gueltige({"Win+b": "gibt-es-nicht", "x": "links", "Win+c": "befehl: ", "Win+d": "befehl:a\nb", "Win+f": 5}), {})

    def test_programmkennung_mit_und_ohne_endung(self):
        self.assertEqual(tasten.pruefe_aktion("start:firefox.desktop"), "start:firefox")

    def test_tipps_folgen_der_belegung(self):
        self.assertEqual(tasten.tipptasten(tasten.plan({"Win+Left": "", "Win+j": "links"}))["links"], ["Win", "J"])


class Regeln(unittest.TestCase):
    def test_pruefung(self):
        self.assertEqual(regeln.regel({"klasse": "x"}), regeln.VORGABE | {"klasse": "x"})
        for r in ({}, None, {"klasse": "x", "lage": "dach"}, {"klasse": "x", "deckkraft": 5}, {"klasse": "x", "rahmen": 1}, {"klasse": "x\n"}, {"klasse": "x", "flaeche": 12}):
            self.assertIsNone(regeln.regel(r), r)

    def test_platzhalter(self):
        r = regeln.regel({"klasse": "Fire*", "titel": "a?c (1)"})
        self.assertTrue(regeln.passt(r, "firefox", "ABC (1)"))
        self.assertFalse(regeln.passt(r, "firefox", "ABC 1"))

    def test_openbox_bleibt_lesbar(self):
        boese = regeln.regel({"klasse": 'a"><b>&', "titel": "<x>", "rahmen": False, "flaeche": 3, "ebene": "vorn", "lage": "voll"})
        b = ET.fromstring(regeln.openbox([boese]))
        self.assertEqual((b.get("class"), b.get("title"), b.findtext("desktop"), b.findtext("layer")), ('a"><b>&', "<x>", "3", "above"))

    def test_picom_trifft_dieselben_fenster(self):
        """Sonderzeichen im Titel dürfen eine Regel nie auf mehr Programme ausdehnen."""
        titel = 'a"b\\c (1) [x]+*'
        regel = regeln.picom([regeln.regel({"klasse": "XTerm", "titel": titel, "deckkraft": 50})])[0]
        klasse, name = re.findall(r"~\?= '([^']*)'", regel)
        self.assertRegex('a"b\\c (1) [x]+ und mehr', name)
        self.assertNotRegex("a.b.c 1", name)
        self.assertTrue(regel.startswith("50:class_g"))

    def test_automatik(self):
        self.assertEqual(regeln.automatik({"wann": "uhrzeit", "um": "23:59", "was": "links", "nach": 5}), {"wann": "uhrzeit", "um": "23:59", "was": "links", "nach": 5, "an": True})
        for a in ({}, {"wann": "nie"}, {"wann": "uhrzeit", "um": "24:00"}, {"wann": "sperren", "was": "quatsch"}):
            self.assertIsNone(regeln.automatik(a), a)

    def test_jedes_ereignis_wird_ausgeloest(self):
        code = "".join((WURZEL / f"kniff/{d}.py").read_text("utf-8") for d in ("shell", "regelung", "werkstatt"))
        for e in regeln.EREIGNISSE:
            self.assertRegex(code, rf'"{e}"', e)


class Einrichtung(unittest.TestCase):
    """Jede Wahl unter „Fenster“ muss gültige Dateien für Openbox und picom ergeben."""
    def tearDown(self):
        design.waehle({}, [])

    def test_alle_werte(self):
        s = SKIN
        schalter = [(k, w) for k, o in OPTIONEN.items() if k.startswith(("fenster.", "schrift.", "flaeche.", "bild."))
                    for w in ([True, False] if o["art"] == "schalter" else [o["von"], o["bis"]] if o["art"] == "regler" else [w[0] for w in o["werte"]] if isinstance(o.get("werte"), list) else ['<&"\'>'])]
        self.assertGreater(len(schalter), 60)
        for k, w in schalter:
            design.waehle({k: w}, [])
            ET.fromstring(design.openbox_regeln("Ubuntu"))
            for glx in (True, False):
                self.pruefe_picom(design.picom(s, 1, glx), (k, w))

    def pruefe_picom(self, text, was):
        self.assertEqual(text.count("["), text.count("]"), was)
        for z in filter(None, text.splitlines()):
            self.assertTrue(re.match(r"[\w-]+ = .*;$|\w+:$|\w+ = $|[{}\s]", z), (was, z))

    def test_sperrbildschirm_scheint_nie_durch(self):
        """Weder „Deckkraft dahinter“ noch eine Fensterregel noch das Einblenden darf Fenster hinter der Sperre zeigen."""
        s = skins.fertig(skins.lade_skins()[-1], {"ruhedeckkraft": 50, "ruhedunkel": 30, "blende": 300})
        design.waehle({}, [regeln.regel({"klasse": "*", "deckkraft": 40})])
        text = design.picom(s)
        self.assertIn("i3lock", re.search("focus-exclude = (.*);", text)[1])
        self.assertIn("i3lock", re.search("fade-exclude = (.*);", text)[1])
        self.assertTrue(re.search(r'opacity-rule = \[ "(.*?)"', text)[1].startswith("100:class_g = 'i3lock'"))


class Sichern(unittest.TestCase):
    def test_hin_und_zurueck(self):
        with tempfile.TemporaryDirectory() as o:
            e = einstellungen.Einstellungen(f"{o}/einstellungen.json")
            e["tasten"] = {"Win+b": "links"}
            einstellungen.sichere(Path(o) / "kopie.json", e)
            e["tasten"], e["skin"] = {}, "papier"
            e.lade_sicherung(f"{o}/kopie.json")
            self.assertEqual((e["tasten"], e["skin"]), ({"Win+b": "links"}, "lichtkante"))
            self.assertEqual(json.loads(Path(o, "einstellungen.vorher.json").read_text())["skin"], "papier")

    def test_fremde_dateien_aendern_nichts(self):
        with tempfile.TemporaryDirectory() as o:
            e = einstellungen.Einstellungen(f"{o}/einstellungen.json")
            e["skin"] = "papier"
            for inhalt in ("{}", "[]", "3", "kaputt", '{"name": 1}'):
                Path(o, "x.json").write_text(inhalt)
                with self.assertRaises(ValueError, msg=inhalt):
                    e.lade_sicherung(f"{o}/x.json")
            self.assertEqual(e["skin"], "papier")
            self.assertFalse(Path(o, "einstellungen.vorher.json").exists())


class Einfach(unittest.TestCase):
    def test_grundansicht_bleibt_klein(self):
        """Was dazukommt, gehört in der Regel unter „Erweitert“ (Merkmal „fein“)."""
        for s in KATALOG:
            if not s.get("fein"):
                sichtbar = [o for t in s["teile"] if not t.get("fein") for o in t.get("optionen", []) if not o.get("fein") and "wenn" not in o]
                self.assertLessEqual(len(sichtbar), 11, s["id"])

    def test_bastlerseiten_stehen_hinten(self):
        fein = [bool(s.get("fein")) for s in KATALOG]
        self.assertEqual(fein, sorted(fein))


@unittest.skipUnless(werkstatt, "PyQt6 oder python-xlib fehlt")
class Werkstatt(unittest.TestCase):
    def test_uhrzeit_auch_ueber_mitternacht(self):
        self.assertTrue(werkstatt.dazwischen(1439, 1, 0))
        self.assertTrue(werkstatt.dazwischen(479, 480, 480))
        self.assertFalse(werkstatt.dazwischen(480, 481, 480))
        self.assertFalse(werkstatt.dazwischen(480, 480, 480))

    def test_umgebung(self):
        self.assertEqual(werkstatt.lies_umgebung('A=1\nexport B="x y"\n# C=1\nDISPLAY=:9\nLD_PRELOAD=x\nD=a=b\nkaputt'), {"A": "1", "B": "x y", "D": "a=b"})

    def test_luecke_und_teilung(self):
        alt = fenster.luecke[0], fenster.MASSE["teilung"]
        try:
            fenster.luecke[0], fenster.MASSE["teilung"] = 20, 60
            l, r = fenster.platz_in("links", (0, 0, 1000, 800)), fenster.platz_in("rechts", (0, 0, 1000, 800))
            self.assertEqual(r[0] - l[0] - l[2], 20)
            self.assertGreater(l[2], r[2])
            self.assertEqual(l[0], 1000 - r[0] - r[2])
        finally:
            fenster.luecke[0], fenster.MASSE["teilung"] = alt


if __name__ == "__main__":
    unittest.main()
