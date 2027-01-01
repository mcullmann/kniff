import json
import math
import os
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import klickziele, sprachbefehle, sprachdienst, tasten  # noqa: E402

WURZEL = Path(__file__).resolve().parent.parent
BEISPIELE = {"„Öffne Firefox“": "oeffne", "„Klick auf Speichern“": "klick", "„Zeig Nummern“": "eigenes", "„Schreibe Hallo Oma“": "schreibe", "„Fenster nach links“": "aktion", "„Was steht hier?“": "aktion"}
SPRACHEN = ("de", "en", "fr", "es", "it", "pl", "tr")
V = sprachbefehle.verstehe


class Saetze(unittest.TestCase):
    def test_deutsch(self):
        for satz, soll in {
            "Öffne Firefox": ("oeffne", "Firefox"), "Öffne bitte Firefox.": ("oeffne", "Firefox"), "Öffne den Ordner Briefe": ("oeffne", "Briefe"),
            "Klick auf Speichern": ("klick", "Speichern"), "Klicke bitte auf Speichern.": ("klick", "Speichern"), "Klick auf 3": ("klick", 3), "Zwölf": ("nummer", 12), "Nummer fünf": ("nummer", 5),
            "Zeig Nummern": ("eigenes", "nummern"), "Zeignummern": ("eigenes", "nummern"), "Lauter": ("aktion", "lauter"), "Fenster nach links.": ("aktion", "links"),
            "Was steht hier?": ("aktion", "ki-einfach"), "Kopieren": ("kombi", "ctrl+c"), "Drück Strg S": ("taste", "ctrl+s"), "Ja, bitte.": ("eigenes", "ja"), "Nein": ("eigenes", "nein"),
            "Schreibe Hallo Oma, wie geht's?": ("schreibe", "Hallo Oma, wie geht's?"), "Warum ist der Himmel blau?": None, "Brumsel": None}.items():
            with self.subTest(satz):
                self.assertEqual(V(satz, "de"), soll)

    def test_kurzes_klingt_englisch(self):
        self.assertEqual(V("Yeah.", "de"), ("eigenes", "ja"))
        self.assertEqual(V("Twelve.", "de"), ("nummer", 12))
        self.assertIsNone(V("Show", "de"))

    def test_keine_sprache_widerspricht_sich(self):
        """Jeder Satz aus der Datei führt genau dorthin, wo er steht; jede Aktion gibt es."""
        alle = json.loads(sprachbefehle.DATEI.read_text("utf-8"))
        self.assertEqual(set(alle), set(SPRACHEN))
        for k, d in alle.items():
            self.assertEqual(set(d), set(alle["de"]), k)
            self.assertEqual(set(d["aktionen"]), set(alle["de"]["aktionen"]), k)
            self.assertLessEqual(set(d["aktionen"]), set(tasten.NAMEN), k)
            self.assertFalse(set(d["aktionen"]) & sprachbefehle.NIE, k)
            self.assertEqual(len(d["zahlen"]), 21, k)
            for quelle, art in (("aktionen", "aktion"), ("eigenes", "eigenes"), ("kombis", "kombi")):
                for wert, saetze in d[quelle].items():
                    for s in saetze:
                        with self.subTest(sprache=k, satz=s):
                            self.assertEqual(V(s, k), (art, wert))

    def test_gezeigte_beispiele_werden_verstanden(self):
        """Was Rastona zum Nachsprechen zeigt, muss in jeder Sprache auch gehen."""
        seite = (sprachbefehle.DATEI.parent.parent / "qml/Sprachbeispiele.qml").read_text("utf-8")
        for k in SPRACHEN[1:]:
            po = (WURZEL / f"sprachen/{k}.po").read_text("utf-8")
            for text, art in BEISPIELE.items():
                self.assertIn(text, seite)
                satz = re.search(f'^msgid "{re.escape(text)}"\nmsgstr "(.*)"', po, re.M)[1]
                with self.subTest(k, satz=satz):
                    self.assertEqual(V(satz.strip("„“”«» \xa0\u202f"), k)[0], art)

    def test_gefaehrliches_geht_nicht_mit_der_stimme(self):
        for k in sprachbefehle.NIE:
            self.assertNotEqual(V(tasten.NAMEN[k], "de", tasten.NAMEN), ("aktion", k))
        for s in ("Erlaube der KI alles", "KI darf alles", "Freigabe alles"):        # die Stufe ist keine Aktion
            self.assertIsNone(V(s, "de", tasten.NAMEN))

    def test_aufrufwort(self):
        a = sprachbefehle.angesprochen
        self.assertEqual(a("Computer. Öffne Firefox.", "", "de"), "Öffne Firefox.")
        self.assertEqual(a("Computer!", "", "de"), "")
        self.assertEqual(a("Hallo Rastona, lauter", "Rastona", "de"), "lauter")
        for s in ("Mein Computer ist langsam", "Öffne Firefox", "", "Kommst du heute?"):
            self.assertIsNone(a(s, "", "de"))

    def test_treffer(self):
        ziele = [{"name": n} for n in ("Speichern", "Speichern unter …", "Abbrechen")]
        self.assertEqual(sprachbefehle.treffer("speichern", ziele), ziele[:1])
        self.assertEqual(sprachbefehle.treffer("Abrechen", ziele), ziele[2:])
        self.assertEqual(sprachbefehle.treffer("Drucken", ziele), [])
        self.assertEqual(len(sprachbefehle.treffer("Bilder", [{"name": "Bilder"}, {"name": "Bilder"}])), 2)


def ton(sekunden, laut):
    return b"".join(struct.pack("<h", round(laut * math.sin(i / 6))) for i in range(int(16000 * sekunden)))


class Hoeren(unittest.TestCase):
    def saetze(self, *teile):
        o, aus, alles = sprachdienst.Ohr(), [], b"".join(ton(*t) for t in teile)
        for i in range(0, len(alles), 777):     # wie es aus der Leitung kommt, in krummen Stücken
            aus += o.nimm(alles[i:i + 777])
        return aus

    def test_zwei_saetze(self):
        aus = self.saetze((1, 20), (.8, 5000), (1.2, 20), (1.1, 5000), (1, 20))
        self.assertEqual(len(aus), 2)
        self.assertAlmostEqual(len(aus[0]) / 32000, .8 + .4 + .7, delta=.2)

    def test_stille_und_knacken_sind_kein_satz(self):
        self.assertEqual(self.saetze((3, 30)), [])
        self.assertEqual(self.saetze((1, 20), (.05, 9000), (2, 20)), [])

    def test_gleichmaessiges_rauschen_endet(self):
        """Ein Lüfter geht an: Höchstens ein Satz kommt heraus, danach gilt er als Hintergrund oder die Länge begrenzt ihn."""
        self.assertLessEqual(len(self.saetze((1, 20), (30, 900))), 3)

    def test_kurzes_wort_mit_kurzer_pause_bleibt_ein_satz(self):
        self.assertEqual(len(self.saetze((1, 20), (.3, 5000), (.3, 20), (.5, 5000), (1, 20))), 1)


class Ziele(unittest.TestCase):
    def test_zusammengelegt(self):
        a, b, c = {"x": 10, "y": 10, "b": 80, "h": 20}, {"x": 12, "y": 12, "b": 74, "h": 14}, {"x": 200, "y": 10, "b": 80, "h": 20}
        self.assertEqual(sprachdienst.zusammengelegt([a, b, c]), [a, c])

    def test_orte(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"HOME": t}), mock.patch.object(klickziele.Path, "home", return_value=Path(t)):
            (Path(t) / "Briefe").mkdir()
            (Path(t) / ".Briefe").mkdir()
            (Path(t) / "Briefe an Oma.odt").touch()
            self.assertEqual(klickziele.orte("briefe"), [{"id": f"datei:{t}/Briefe", "name": "Briefe"}])
            self.assertEqual(klickziele.orte("Brief an Opa und Tante"), [])

    def test_doppelt(self):
        bild = bytes(range(16))     # 2 x 2 Punkte
        gross = klickziele.doppelt(2, 2, bild)
        self.assertEqual(len(gross), 64)
        self.assertEqual(gross[:16], bild[:4] * 2 + bild[4:8] * 2)
        self.assertEqual(gross[16:32], gross[:16])


if __name__ == "__main__":
    unittest.main()
