"""Plätze der Zwischenablage: feste Texte behalten ihre Ziffer, Kopiertes füllt den Rest."""
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import ablage  # noqa: E402


def kopiert(*texte):
    return [{"id": str(i), "text": t, "bild": ""} for i, t in enumerate(texte, 1)]


class Plaetze(unittest.TestCase):
    def test_festes_behaelt_seine_ziffer(self):
        fest = ablage.gueltige([{"platz": 5, "text": "fünf"}, {"platz": 2, "text": "zwei", "name": "Zwei"}])
        for anzahl in (0, 1, 3, 20):
            z = {a["platz"]: a["text"] for a in ablage.anordnen(fest, kopiert(*"abcdefghijklmnopqrst"[:anzahl])) if a["platz"]}
            self.assertEqual((z[2], z[5]), ("zwei", "fünf"))
        self.assertEqual([z[p] for p in (1, 3, 4, 6, 7, 8, 9)], list("abcdefg"))

    def test_alles_bleibt_erreichbar_und_eindeutig(self):
        zeilen = ablage.anordnen(ablage.gueltige([{"platz": p, "text": "x"} for p in range(1, 10)]), kopiert("a", "b"))
        self.assertEqual([z["platz"] for z in zeilen], [*range(1, 10), 0, 0])
        self.assertEqual(len({z["id"] for z in zeilen}), 11)
        self.assertEqual([z["text"] for z in zeilen[-2:]], ["a", "b"], "Reihenfolge des Kopierten bleibt")

    def test_unsinn_faellt_weg(self):
        for v in (None, 5, {}, {"platz": 0, "text": "a"}, {"platz": 10, "text": "a"}, {"platz": True, "text": "a"}, {"platz": "1", "text": "a"}, {"platz": 1, "text": " \n"},
                  {"platz": 1, "text": 7}, {"platz": 1, "text": "a", "name": 3}, {"platz": 1, "text": "a" * (ablage.LAENGE + 1)}, {"platz": 1, "text": "\ud800"}):
            self.assertIsNone(ablage.eintrag(v), str(v)[:40])
        self.assertEqual(ablage.eintrag({"platz": 1, "text": " a\n b ", "name": " x\ny "}), {"platz": 1, "text": " a\n b ", "name": "x y"})
        self.assertEqual([e["text"] for e in ablage.gueltige([{"platz": 1, "text": "a"}, {"platz": 1, "text": "b"}])], ["a"])

    def test_suche_und_kurzfassung(self):
        z = ablage.anordnen(ablage.gueltige([{"platz": 1, "text": "Hauptstraße 1", "name": "Adresse"}]), kopiert("Hallo Welt", "x" * 5000 + " Ende"))
        self.assertEqual([a["platz"] for a in ablage.finde(z, "ADRESSE haupt")], [1])
        self.assertEqual([a["platz"] for a in ablage.finde(z, "ende")], [3], "gesucht wird im ganzen Text")
        self.assertEqual(len(ablage.finde(z, "  ")), 3)
        self.assertLessEqual(len(ablage.kurz(z[2])["text"]), ablage.SICHTBAR + 1)
        self.assertEqual(len(z[2]["text"]), 5005, "das Original bleibt ganz")


class Datei(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": t.name})
        p.start()
        self.addCleanup(p.stop)

    def test_hin_und_zurueck(self):
        self.assertEqual(ablage.lies(), [])
        fest = ablage.gueltige([{"platz": 3, "name": "Gruß", "text": "Viele Grüße\n\tM."}])
        ablage.schreibe(fest)
        self.assertEqual(ablage.lies(), fest)
        self.assertEqual(stat.S_IMODE(ablage.datei().stat().st_mode), 0o600, "nur für einen selbst lesbar")

    def test_kaputte_datei_bleibt_erhalten(self):
        ablage.datei().parent.mkdir(parents=True)
        ablage.datei().write_text("{kaputt")
        self.assertEqual(ablage.lies(), [])
        self.assertEqual([p.read_text() for p in ablage.datei().parent.glob("*defekt*")], ["{kaputt"])
        for d in ([], {"fest": 5}, {"fest": [1, {"platz": 2}]}):
            ablage.datei().write_text(json.dumps(d))
            self.assertEqual(ablage.lies(), [])


if __name__ == "__main__":
    unittest.main()
