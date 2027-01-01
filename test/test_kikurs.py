"""Kurs „KI und Betrug“: dieselben Prüfungen wie beim Kurs „Internet“, angewandt auf kikurs.json, dazu das, was nur hier gilt."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import lernstand  # noqa: E402

# Eine eigene Ausfertigung der Prüfungen: Sie lesen den Kurs aus ihren Modulwerten.
_form = importlib.util.spec_from_file_location("kurspruefung", WURZEL / "test/test_internetkurs.py")
netz = importlib.util.module_from_spec(_form)
_form.loader.exec_module(netz)
INTERNET = netz.KURS
netz.ROH = (WURZEL / "rastona/daten/kikurs.json").read_text("utf-8")
netz.KURS = KURS = json.loads(netz.ROH)
netz.SEITEN = SEITEN = [(k["id"], s) for k in KURS["kapitel"] for s in k["seiten"]]
netz.UEBUNGEN = ("Wahl", "Fundstellen", "Einordnen", "Ablauf")


class Form(netz.Form):
    def test_kopf(self):
        self.assertEqual((KURS["kurs"]["id"], KURS["kurs"]["zugabe"]), ("ki", True))
        self.assertLessEqual(set(KURS["kurs"]), {"id", "name", "bild", "kurz", "urkunde", "zugabe"})

    def test_kennungen(self):
        kapitel = [k["id"] for k in KURS["kapitel"]]
        self.assertEqual(len(set(kapitel)), len(kapitel))
        self.assertTrue(all(k.startswith("ki-") for k in kapitel))
        neu = [b["id"] for b in KURS["begriffe"]]
        self.assertEqual(len(set(neu)), len(neu))
        self.assertEqual(set(neu) & {b["id"] for b in netz.ANFANG["begriffe"] + INTERNET["begriffe"]}, set())
        self.assertLessEqual({b["gruppe"] for b in KURS["begriffe"]}, {g["id"] for g in netz.ANFANG["gruppen"]})

    def test_ablauf(self):
        for kapitel, s in SEITEN:
            if s.get("uebung") == "Ablauf":
                self.assertGreaterEqual(len(s["schritte"]), 4, kapitel)


class Fragen(netz.Fragen):
    def test_auch_echtes_kommt_vor(self):
        """Wer nur Fallen sieht, lernt Misstrauen statt Nachprüfen."""
        ziele = {k["ziel"] for i, s in SEITEN if i == "ki-echt" for k in s.get("karten", [])}
        self.assertEqual(ziele, {"ok", "pruef", "falle"})

    def test_gute_antwort_ist_nicht_an_der_laenge_zu_erkennen(self):
        laengste = [max(f["antworten"], key=lambda a: len(a["text"])).get("gut") is True for _, s in SEITEN for f in s.get("faelle", [])]
        self.assertLess(sum(laengste) / len(laengste), .6)


class NurUebung(netz.NurUebung):
    pass


class Stufen(unittest.TestCase):
    def test_zugabe_nimmt_niemandem_eine_stufe(self):
        """Wer die beiden ersten Kurse vollständig hat, bleibt auf der höchsten Stufe, auch ohne diesen Kurs."""
        alles = lernstand.kurse()
        lohn = json.loads((WURZEL / "rastona/daten/abzeichen.json").read_text("utf-8"))
        alt = [k for k in alles["kapitel"] if k["kurs"] != "ki"]
        stand = {"fertig": [k["id"] for k in alt], "quiz": [k["id"] for k in alt], "geloest": [s["kennung"] for k in alt for s in k["seiten"] if "kennung" in s], "gefeiert": []}
        b = lernstand.bilanz(alles, stand, lohn)
        self.assertEqual((b["stufe"], b["bis"]), (len(lohn["stufen"]) - 1, 0))
        self.assertEqual(b["sterne"], 3 * len(alt))
        self.assertNotIn("ki", b["abzeichen"])


if __name__ == "__main__":
    unittest.main()
