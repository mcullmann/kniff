"""„Erste Schritte“: Passen Texte, Übungen und Bilder zusammen, und zählt die Übung am Fenster richtig?"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import einstellungen, tasten  # noqa: E402

try:
    from rastona import anfang, bilder
except ImportError:
    anfang = bilder = None

DATEN = json.loads((WURZEL / "rastona/daten/anfang.json").read_text("utf-8"))
HEFTE = json.loads((WURZEL / "rastona/daten/anleitungen.json").read_text("utf-8"))
SEITEN = [(k["id"], s) for k in DATEN["kapitel"] for s in k["seiten"]]


def saetze(text):
    return [s for s in re.split(r"(?<=[.!?:])\s+", text) if s]


class Inhalt(unittest.TestCase):
    def setUp(self):
        self.begriffe = {b["id"]: b for b in DATEN["begriffe"]}

    def test_kennungen_sind_eindeutig(self):
        self.assertEqual(len(self.begriffe), len(DATEN["begriffe"]))
        self.assertEqual(len({k["id"] for k in DATEN["kapitel"]}), len(DATEN["kapitel"]))
        self.assertEqual({b["gruppe"] for b in DATEN["begriffe"]}, {g["id"] for g in DATEN["gruppen"]})

    def test_alles_genannte_gibt_es(self):
        for kapitel, s in SEITEN:
            with self.subTest(kapitel, seite=s["titel"]):
                self.assertIn(s["art"], ("dinge", "uebung", "knoepfe", "beispiele", "regeln"))
                for d in s.get("dinge", []):
                    self.assertIn(d, self.begriffe)
                if s["art"] == "uebung":
                    self.assertTrue((WURZEL / f"rastona/qml/anfang/U{s['uebung']}.qml").exists())
                self.assertIn(s.get("zeige", "start"), ("leiste", "start", "zeit"))

    def test_bilder(self):
        zeichen = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        namen = {b["bild"] for b in DATEN["begriffe"]} | {k["bild"] for k in DATEN["kapitel"]} | {z["bild"] for _, s in SEITEN for z in s.get("zeilen", [])}
        for n in namen:
            self.assertIn(f'"{n}": \'', zeichen)

    def test_kurze_saetze(self):
        """Vorausgesetzt wird nur Lesen: kurze Sätze, wenige auf einmal."""
        texte = [b[k] for b in DATEN["begriffe"] for k in ("ist", "tut")] + [s["text"] for _, s in SEITEN if "text" in s] + [z["text"] for _, s in SEITEN for z in s.get("zeilen", [])]
        for t in texte:
            with self.subTest(t):
                self.assertLessEqual(len(saetze(t)), 4)
                for satz in saetze(t):
                    self.assertLessEqual(len(satz.split()), 18)

    def test_platzhalter(self):
        self.assertLessEqual(set(re.findall(r"\{(\w+)\}", json.dumps(DATEN, ensure_ascii=False).replace('": {', ""))), {"ecke", "leiste"})

    def test_paket(self):
        s = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for d in ("rastona-anfang.desktop", "rastona-anfang.svg", "rastona-uebung.svg"):
            self.assertTrue((WURZEL / "paket" / d).exists())
            self.assertIn("paket/" + d, s)


class Anleitungen(unittest.TestCase):
    liste = HEFTE["anleitungen"]

    def test_form(self):
        self.assertEqual(len({a["id"] for a in self.liste}), len(self.liste))
        reihe = [a["gruppe"] for a in self.liste]
        self.assertEqual(list(dict.fromkeys(reihe)), [g["id"] for g in HEFTE["gruppen"]])
        self.assertEqual(reihe, sorted(reihe, key=[g["id"] for g in HEFTE["gruppen"]].index), "Anleitungen einer Gruppe stehen zusammen")
        for a in self.liste:
            with self.subTest(a["id"]):
                self.assertLessEqual(set(a), {"id", "gruppe", "name", "bild", "kurz", "schritte", "tasten", "tipp", "tun", "knopf", "funktion", "braucht"})
                self.assertLessEqual(len(a["name"]), 45)
                self.assertLessEqual(len(a["schritte"]), 4)
                self.assertEqual("tun" in a, "knopf" in a)
                for t in [a["kurz"], a.get("tipp", "x."), *a["schritte"]]:
                    self.assertLessEqual(len(saetze(t)), 3)
                    for satz in saetze(t):
                        self.assertLessEqual(len(satz.split()), 18, satz)

    @unittest.skipIf(bilder is None, "PyQt6 fehlt")
    def test_bilder(self):
        self.assertEqual({x["bild"] for x in self.liste + HEFTE["gruppen"]} - set(bilder.ZEICHEN), set())

    def test_tasten_und_knoepfe(self):
        """Jede genannte Aktion gibt es, jede Taste ist ab Werk belegt, und ohne eigene Tasten bleibt immer noch etwas zu lesen."""
        befehle = (WURZEL / "rastona/__main__.py").read_text("utf-8")
        system = {s["id"] for s in json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8"))}
        funktionen = {z.split("|")[0].strip() for z in (WURZEL / "rastona/daten/funktionen.txt").read_text("utf-8").splitlines() if z and z[0] != "#"}
        belegt = set(tasten.VORGABE.values())
        for a in self.liste:
            with self.subTest(a["id"]):
                genannt = re.findall(r"\{t:([\w-]+)\}", " ".join(a["schritte"]))
                self.assertLessEqual(set(genannt), belegt)
                self.assertNotIn("{", re.sub(r"\{t:[\w-]+\}", "", json.dumps(a["schritte"])) + a["kurz"] + a.get("tipp", ""))
                self.assertLessEqual(set(a.get("tasten", [])), set(tasten.NAMEN))
                self.assertTrue([s for s in a["schritte"] if "{" not in s])
                self.assertIn(a.get("funktion", "ki"), funktionen)
                tun = a.get("tun", "start")
                if isinstance(tun, list):
                    self.assertIn(f'a[0] == "{tun[0]}"', befehle)
                elif tun.startswith("einstellungen-"):
                    self.assertIn(tun.partition("-")[2], system)
                else:
                    self.assertIn(tun, tasten.NAMEN)

    @unittest.skipIf(anfang is None, "PyQt6 fehlt")
    def test_abgewaehltes_wird_nicht_erklaert(self):
        with mock.patch.object(anfang.system, "abgewaehlt", return_value={"backup", "ki"}):
            da = {a["id"] for a in anfang.lies_anleitungen()["anleitungen"]}
        self.assertEqual({a["id"] for a in self.liste} - da, {"backup", "rueckweg"})


class Stand(unittest.TestCase):
    def test_uebersteht_unsinn(self):
        for unsinn in (None, 3, [], {"fertig": "maus", "seite": -1, "gross": "ja", "kapitel": 5}, {"seite": True}, {"start": 1, "gelesen": "alles"}, {"quiz": {}, "spiel": None, "klasse": "wo/anders"}):
            self.assertEqual(einstellungen.gueltig({"anfang": unsinn})["anfang"], einstellungen.VORGABEN["anfang"])

    def test_uebersteht_das_speichern(self):
        with tempfile.TemporaryDirectory() as t:
            e = einstellungen.Einstellungen(Path(t) / "einstellungen.json")
            e["anfang"] = {"fertig": ["maus"], "kapitel": "tastatur", "seite": 3, "gross": True, "start": True, "gelesen": ["ablage"],
                           "geloest": ["maus/Zeigen"], "quiz": ["maus"], "gefeiert": ["anfang"], "spiel": False, "klasse": "/srv/klasse"}
            e.speichern()
            self.assertEqual(einstellungen.Einstellungen(e.datei)["anfang"], e["anfang"])


@unittest.skipIf(anfang is None, "PyQt6 fehlt")
class AmFenster(unittest.TestCase):
    def test_der_reihe_nach(self):
        a, b = (100, 100, 500, 300), (180, 130, 500, 300)
        stand = 0
        for gross, klein, ort, soll in ((False, False, a, 0), (True, False, b, 0), (False, False, b, 1), (False, True, b, 1), (True, False, b, 2),
                                        (True, True, b, 2), (False, False, b, 3), (False, True, b, 4), (False, False, b, 5), (False, False, b, 5)):
            stand = anfang.naechster(stand, gross, klein, a, ort)
            self.assertEqual(stand, soll)


if __name__ == "__main__":
    unittest.main()
