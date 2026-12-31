"""Kurse, Sterne, Abzeichen, Klasse: ohne Bildschirm."""
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import lernstand  # noqa: E402
from rastona.einstellungen import Einstellungen, gueltig  # noqa: E402

ALLES = lernstand.kurse()
LOHN = json.loads((WURZEL / "rastona/daten/abzeichen.json").read_text("utf-8"))


def stand(kapitel=(), geloest=None, quiz=()):
    k = [k for k in ALLES["kapitel"] if k["id"] in kapitel]
    return {**lernstand.LEER, "fertig": [x["id"] for x in k], "quiz": list(quiz),
            "geloest": [s["kennung"] for x in k for s in x["seiten"] if "kennung" in s] if geloest is None else geloest}


class Kurse(unittest.TestCase):
    def test_kennungen(self):
        for was in ("kapitel", "begriffe", "gruppen", "kurse"):
            ids = [x["id"] for x in ALLES[was]]
            self.assertEqual(len(ids), len(set(ids)), was)
        uebungen = [s["kennung"] for k in ALLES["kapitel"] for s in k["seiten"] if "kennung" in s]
        self.assertEqual(len(uebungen), len(set(uebungen)))

    def test_jedes_kapitel_endet_mit_einem_quiz(self):
        for k in ALLES["kapitel"]:
            with self.subTest(k["id"]):
                self.assertTrue(k["seiten"][-1].get("quiz"))
                self.assertEqual(sum(bool(s.get("quiz")) for s in k["seiten"]), 1)
                for f in k["seiten"][-1]["faelle"]:
                    self.assertEqual(sum(a.get("gut") is True for a in f["antworten"]), 1, f["frage"])
                    self.assertEqual(len({a["text"] for a in f["antworten"]}), len(f["antworten"]))
                    self.assertTrue(f.get("weil") or all(a.get("weil") for a in f["antworten"]))

    def test_labyrinthe_sind_loesbar(self):
        """Kürzester Weg höchstens so lang, wie Felder da sind; mit Schleife über alle kurzen Befehlsfolgen."""
        import itertools
        richtung = {"h": (0, -1), "r": (0, 1), "z": (-1, 0), "v": (1, 0)}
        for s in (s for k in ALLES["kapitel"] for s in k["seiten"] if s.get("uebung") == "Labyrinth"):
            karte = s["karte"]
            orte = {z: (x, y) for y, r in enumerate(karte) for x, z in enumerate(r) if z in "KF"}
            self.assertEqual({len(r) for r in karte}, {len(karte[0])})

            def geh(ort, b):
                x, y = ort[0] + richtung[b][0], ort[1] + richtung[b][1]
                return (x, y) if 0 <= y < len(karte) and 0 <= x < len(karte[0]) and karte[y][x] != "#" else None
            weit, rand = {orte["K"]: 0}, [orte["K"]]
            while rand:
                o = rand.pop(0)
                for b in richtung:
                    if (n := geh(o, b)) and n not in weit:
                        weit[n] = weit[o] + 1
                        rand.append(n)
            self.assertIn(orte["F"], weit)
            if not s.get("schleife"):
                self.assertLessEqual(weit[orte["F"]], s["hoechstens"])
                continue
            self.assertGreater(weit[orte["F"]], s["hoechstens"], "geht auch ohne Wiederholung")

            def klappt(folge):
                o = orte["K"]
                for _ in range(12):
                    for b in folge:
                        o = geh(o, b)
                        if o is None or o == orte["F"]:
                            return o is not None
                return False
            self.assertTrue(any(klappt(f) for n in range(1, s["hoechstens"]) for f in itertools.product(richtung, repeat=n)))

    def test_textuebung_passt_zum_text(self):
        for s in (s for k in ALLES["kapitel"] for s in k["seiten"] if s.get("uebung") == "Text"):
            for a in s["auftraege"]:
                self.assertIn(a["was"], ("markieren", "zeile", "fett", "gross", "mitte"))
                if a["was"] == "markieren":
                    self.assertIn(a["ziel"], s["blatt"][0].split())


class Sterne(unittest.TestCase):
    def test_sterne(self):
        maus = ALLES["kapitel"][0]
        self.assertEqual(lernstand.sterne(maus, stand()), 0)
        self.assertEqual(lernstand.sterne(maus, stand(["maus"], [])), 1)
        self.assertEqual(lernstand.sterne(maus, stand(["maus"])), 2)
        self.assertEqual(lernstand.sterne(maus, stand(["maus"], [], ["maus"])), 2)
        self.assertEqual(lernstand.sterne(maus, stand(["maus"], None, ["maus"])), 3)

    def test_stufen_steigen(self):
        ab = [s["ab"] for s in LOHN["stufen"]]
        self.assertEqual((ab[0], ab[-1]), (0, 100))
        self.assertEqual(ab, sorted(set(ab)))
        moeglich = 3 * len(ALLES["kapitel"])
        self.assertEqual(lernstand.stufe(0, moeglich, LOHN["stufen"])[0], 0)
        self.assertEqual(lernstand.stufe(moeglich - 1, moeglich, LOHN["stufen"]), (len(ab) - 2, 1))
        self.assertEqual(lernstand.stufe(moeglich, moeglich, LOHN["stufen"]), (len(ab) - 1, 0))

    def test_alles_gibt_alles(self):
        alle = [k["id"] for k in ALLES["kapitel"]]
        b = lernstand.bilanz(ALLES, stand(alle, None, alle), LOHN)
        self.assertEqual(b["abzeichen"], [a["id"] for a in LOHN["abzeichen"]])
        self.assertEqual(b["urkunden"], [k["id"] for k in ALLES["kurse"]])
        self.assertEqual(b["sterne"], b["moeglich"])
        leer = lernstand.bilanz(ALLES, stand(), LOHN)
        self.assertEqual((leer["abzeichen"], leer["urkunden"], leer["sterne"]), ([], [], 0))

    def test_urkunde_nur_mit_allen_uebungen(self):
        eigene = [k["id"] for k in ALLES["kapitel"] if k["kurs"] == "computer"]
        s = stand(eigene)
        self.assertEqual(lernstand.bilanz(ALLES, s, LOHN)["urkunden"], ["computer"])
        s["geloest"].pop()
        self.assertEqual(lernstand.bilanz(ALLES, s, LOHN)["urkunden"], [])

    def test_abzeichen_nennen_vorhandenes(self):
        da = {k["id"] for k in ALLES["kapitel"]}
        zeichen = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        for a in LOHN["abzeichen"]:
            self.assertLessEqual(set(a["wenn"].get("kapitel", [])), da, a["id"])
        for a in LOHN["abzeichen"] + LOHN["stufen"]:
            self.assertIn(f'"{a["bild"]}": \'', zeichen)

    def test_alter_stand_bleibt(self):
        """Wer den Lehrgang vor den Sternen begonnen hat, behält seine Kapitel."""
        e = gueltig({"anfang": {"fertig": ["maus", "hilfe"]}})["anfang"]
        self.assertEqual(lernstand.bilanz(ALLES, e, LOHN)["sterne"], 2)


class InDerKlasse(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.ordner = Path(self.t.name) / "klasse"
        self.k = lernstand.Klasse(self.ordner)

    def test_anlegen_und_weitermachen(self):
        s = self.k.neu("  Mia\n ", "eule")
        self.assertEqual((s["name"], s["tier"]), ("Mia", "eule"))
        self.assertNotIn("Mia", " ".join(os.listdir(self.ordner)))
        s["stand"]["fertig"] = ["maus"]
        self.k.merke(s)
        self.assertEqual(self.k.schueler()[0]["stand"]["fertig"], ["maus"])
        with self.assertRaises(ValueError):
            self.k.neu("mia", "hund")
        with self.assertRaises(ValueError):
            self.k.neu(" \n", "hund")

    def test_zwei_rechner_verlieren_nichts(self):
        a = self.k.neu("Ben", "hase")
        b = json.loads(json.dumps(a))
        a["stand"]["fertig"], b["stand"]["fertig"] = ["maus"], ["tastatur"]
        self.k.merke(a)
        self.k.merke(b)
        self.assertEqual(set(self.k.schueler()[0]["stand"]["fertig"]), {"maus", "tastatur"})

    def test_geloeschtes_entsteht_nicht_neu(self):
        s = self.k.neu("Ben", "hase")
        self.k.loesche(s["id"])
        with self.assertRaises(FileNotFoundError):
            self.k.merke(s)
        self.assertEqual(self.k.schueler(), [])

    def test_kennung_fuehrt_nicht_hinaus(self):
        for k in ("../klasse", "", "abc", "../../../../etc/x", "0" * 12 + "\n"):
            with self.assertRaises(ValueError):
                self.k.loesche(k)

    def test_fremde_dateien(self):
        """Der Ordner kann vielen gehören: Verweise, Unsinn, Riesiges und Röhren dürfen weder stören noch hängen bleiben."""
        self.k.neu("Ben", "hase")
        geheim = Path(self.t.name) / "geheim.json"
        geheim.write_text('{"name": "Geheim"}')
        o = self.ordner
        (o / "schueler-000000000001.json").symlink_to(geheim)
        os.mkfifo(o / "schueler-000000000002.json")
        (o / "schueler-000000000003.json").write_text("[" * 60000)
        (o / "schueler-000000000004.json").write_text('{"name": "x"}' + " " * lernstand.GRENZE)
        (o / "schueler-000000000005.json").write_text('{"name": 5, "tier": "../../x", "zuletzt": "<b>", "stand": {"fertig": "maus", "seite": -3}}')
        da = {s["id"][-1] if s["id"].startswith("0000") else "ben": s for s in self.k.schueler()}
        self.assertEqual(set(da), {"ben", "5"})
        self.assertEqual((da["5"]["name"], da["5"]["tier"], da["5"]["zuletzt"], da["5"]["stand"]), ("Ohne Namen", "fuchs", "", lernstand.LEER))

    def test_geheimzahl(self):
        self.k.setze()
        self.assertTrue(self.k.stimmt(""))
        self.k.setze(pin=lernstand.geheimzahl("4711"))
        self.assertNotIn("4711", (self.ordner / "klasse.json").read_text())
        self.assertTrue(self.k.stimmt("4711"))
        self.assertFalse(self.k.stimmt(""))
        self.assertFalse(self.k.stimmt("4712"))
        (self.ordner / "klasse.json").write_text("kaputt")
        with self.assertRaises(ValueError):
            self.k.stimmt("")

    def test_rechte(self):
        """Im eigenen Konto liest niemand sonst mit. In einem gemeinsamen Ordner müssen alle Rechner schreiben können."""
        self.k.neu("Ben", "hase")
        self.assertEqual(stat.S_IMODE(self.ordner.stat().st_mode), 0o700)
        self.assertEqual({stat.S_IMODE(p.stat().st_mode) for p in self.ordner.iterdir()}, {0o600})
        os.chmod(self.ordner, 0o770)
        self.k.neu("Mia", "hund")
        self.assertIn(0o660, {stat.S_IMODE(p.stat().st_mode) for p in self.ordner.iterdir()})

    def test_tabelle(self):
        self.k.neu("=1+1", "hase")
        t = lernstand.tabelle(self.k.liste(ALLES, LOHN), ALLES)
        self.assertIn("'=1+1;", t)
        self.assertEqual({z.count(";") for z in t.strip().split("\r\n")}, {len(ALLES["kapitel"]) + 2})

    def test_vorgabe_der_verwaltung(self):
        v = Path(self.t.name) / "schule.json"
        with mock.patch.object(lernstand, "VORGABE", v):
            self.assertEqual(lernstand.vorgabe(), "")
            for text, soll in (('{"ordner": "/srv/klasse"}', "/srv/klasse"), ('{"ordner": "klasse"}', ""), ("[]", ""), ("x", "")):
                v.write_text(text)
                self.assertEqual(lernstand.vorgabe(), soll)

    def test_fremde_einstellungen_verlegen_den_ordner_nicht(self):
        e = Einstellungen(Path(self.t.name) / "einstellungen.json")
        e["anfang"] = {**e["anfang"], "klasse": "/srv/klasse"}
        e.uebernimm(gueltig({"anfang": {"klasse": "/etc", "fertig": ["maus"]}}))
        self.assertEqual((e["anfang"]["klasse"], e["anfang"]["fertig"]), ("/srv/klasse", ["maus"]))


class Bilder(unittest.TestCase):
    def test_tiere(self):
        self.assertEqual({p.stem for p in (WURZEL / "rastona/daten/tiere").glob("*.svg")}, set(lernstand.TIERE))


if __name__ == "__main__":
    unittest.main()
