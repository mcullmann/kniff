"""Kurs „Internet“: Stimmen Form und Länge der Texte, hat jede Frage genau eine gute Antwort, und bleibt jede Übung erkennbar eine Übung?"""
import json
import re
import sys
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

ROH = (WURZEL / "rastona/daten/internetkurs.json").read_text("utf-8")
KURS = json.loads(ROH)
ANFANG = json.loads((WURZEL / "rastona/daten/anfang.json").read_text("utf-8"))
QML = WURZEL / "rastona/qml/anfang"
SEITEN = [(k["id"], s) for k in KURS["kapitel"] for s in k["seiten"]]
UEBUNGEN = ("Wahl", "Fundstellen", "Einordnen", "Passwort", "Klickfalle")
# Echte Namen haben in nachgemachten Nachrichten und Seiten nichts verloren.
ECHTE = ("google", "whatsapp", "tiktok", "instagram", "snapchat", "roblox", "minecraft", "fortnite", "youtube", "amazon", "paypal", "dhl", "sparkasse", "facebook", "discord")


def saetze(text):
    return [s for s in re.split(r"(?<=[.!?:])\s+", text) if s]


def texte():
    """Alles, was ein Kind am Stück liest."""
    for b in KURS["begriffe"]:
        yield b["ist"]
        yield b["tut"]
    for _, s in SEITEN:
        if "text" in s:
            yield s["text"]
        for z in s.get("zeilen", []):
            yield z["text"]
        for f in s.get("faelle", []):
            yield f["frage"]
            yield f.get("sagt", "")
            yield f.get("lage", "")
            for a in f["antworten"]:
                yield a["text"]
                yield a["weil"]
        for t in s.get("post", {}).get("teile", []):
            yield t["weil"]
        for k in s.get("karten", []):
            yield k["weil"]


class Form(unittest.TestCase):
    def test_kopf(self):
        self.assertEqual(KURS["kurs"]["id"], "netz")
        self.assertLessEqual(set(KURS["kurs"]), {"id", "name", "bild", "kurz", "urkunde"})

    def test_kennungen(self):
        kapitel = [k["id"] for k in KURS["kapitel"]]
        self.assertEqual(len(set(kapitel)), len(kapitel))
        self.assertTrue(all(k.startswith("netz-") for k in kapitel))
        neu, alt = [b["id"] for b in KURS["begriffe"]], {b["id"] for b in ANFANG["begriffe"]}
        self.assertEqual(len(set(neu)), len(neu))
        self.assertEqual(set(neu) & alt, set(), "Begriff steht schon im Kurs „Computer“")
        gruppen = {g["id"] for g in ANFANG["gruppen"] + KURS["gruppen"]}
        self.assertLessEqual({b["gruppe"] for b in KURS["begriffe"]}, gruppen)

    def test_alles_genannte_gibt_es(self):
        begriffe = {b["id"] for b in ANFANG["begriffe"] + KURS["begriffe"]}
        benutzt = set()
        for kapitel, s in SEITEN:
            with self.subTest(kapitel, seite=s["titel"]):
                self.assertIn(s["art"], ("dinge", "uebung", "regeln"))
                self.assertLessEqual(set(s.get("dinge", [])), begriffe)
                benutzt |= set(s.get("dinge", []))
                if s["art"] == "uebung":
                    self.assertIn(s["uebung"], UEBUNGEN)
                    self.assertTrue((QML / f"U{s['uebung']}.qml").exists())
        self.assertLessEqual({b["id"] for b in KURS["begriffe"]}, benutzt, "Begriff wird nirgends gezeigt")

    def test_bilder(self):
        zeichen = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        namen = {KURS["kurs"]["bild"]} | {b["bild"] for b in KURS["begriffe"]} | {k["bild"] for k in KURS["kapitel"]}
        for _, s in SEITEN:
            namen |= {z["bild"] for z in s.get("zeilen", [])} | {k["bild"] for k in s.get("kaesten", [])} | {k["bild"] for k in s.get("karten", []) if "bild" in k}
        for n in namen:
            self.assertIn(f'"{n}": \'', zeichen)

    def test_namen_passen_auf_die_lernkarte(self):
        """Höchstens zwei Zeilen zu je etwa 18 Zeichen."""
        for k in KURS["kapitel"]:
            with self.subTest(k["id"]):
                zeilen, zeile = 1, ""
                for wort in k["name"].split():
                    if zeile and len(zeile) + 1 + len(wort) > 18:
                        zeilen, zeile = zeilen + 1, wort
                    else:
                        zeile = (zeile + " " + wort).strip()
                    self.assertLessEqual(len(wort), 18)
                self.assertLessEqual(zeilen, 2)

    def test_kurze_saetze(self):
        """Vorausgesetzt wird nur Lesen: kurze Sätze, wenige auf einmal."""
        for t in texte():
            with self.subTest(t):
                self.assertLessEqual(len(saetze(t)), 4)
                for satz in saetze(t):
                    self.assertLessEqual(len(satz.split()), 18)

    def test_keine_platzhalter(self):
        self.assertEqual(re.findall(r"\{\w+\}", ROH), [])


class Fragen(unittest.TestCase):
    def test_jedes_kapitel_endet_mit_einem_quiz(self):
        for k in KURS["kapitel"]:
            with self.subTest(k["id"]):
                letzte = k["seiten"][-1]
                self.assertEqual((letzte["art"], letzte.get("uebung"), letzte.get("quiz")), ("uebung", "Wahl", True))
                self.assertEqual([s for s in k["seiten"][:-1] if s.get("quiz")], [])
                n = len(letzte["faelle"])
                self.assertTrue(n == 10 if letzte.get("pruefung") else 3 <= n <= 4, n)

    def test_genau_eine_gute_antwort_und_immer_ein_grund(self):
        for kapitel, s in SEITEN:
            for f in s.get("faelle", []):
                with self.subTest(kapitel, frage=f["frage"]):
                    self.assertLessEqual(set(f), {"frage", "lage", "von", "sagt", "schrift", "weil", "antworten"})
                    self.assertEqual("von" in f, "sagt" in f)
                    self.assertIn(len(f["antworten"]), (2, 3))
                    self.assertEqual(sum(a.get("gut") is True for a in f["antworten"]), 1)
                    self.assertEqual(len({a["text"] for a in f["antworten"]}), len(f["antworten"]))
                    for a in f["antworten"]:
                        self.assertLessEqual(set(a), {"text", "gut", "weil"})
                        self.assertTrue(a["weil"].strip())

    def test_einordnen(self):
        for kapitel, s in SEITEN:
            if s.get("uebung") != "Einordnen":
                continue
            with self.subTest(kapitel):
                kaesten = [k["id"] for k in s["kaesten"]]
                self.assertIn(len(kaesten), (2, 3))
                self.assertEqual({k["ziel"] for k in s["karten"]}, set(kaesten), "jeder Kasten bekommt etwas")
                self.assertGreaterEqual(len(s["karten"]), 4)

    def test_passwortbausteine_reichen(self):
        for _, s in SEITEN:
            if s.get("uebung") == "Passwort":
                self.assertGreaterEqual(len(s["woerter"]), 5)
                self.assertTrue(s["zahlen"] and s["zeichen"])
                self.assertGreaterEqual(sum(sorted(map(len, s["woerter"]))[:3]), 10, "drei Wörter, Zahl und Zeichen ergeben immer zwölf Zeichen")


class NurUebung(unittest.TestCase):
    """Nachgemachte Nachrichten und Seiten bleiben im Programm, sind als Übung beschriftet, nennen nur Erfundenes und fragen nichts Echtes ab."""

    def test_fundstellen(self):
        for kapitel, s in SEITEN:
            if s.get("uebung") != "Fundstellen":
                continue
            with self.subTest(kapitel, seite=s["titel"]):
                teile = s["post"]["teile"]
                self.assertIn(s["post"]["art"], ("mail", "chat", "seite"))
                self.assertGreaterEqual(sum(bool(t.get("faul")) for t in teile), 3)
                self.assertGreaterEqual(sum(not t.get("faul") for t in teile), 1, "auch Harmloses gehört dazu, sonst klickt man blind alles an")
                for t in teile:
                    self.assertIn(t["form"], ("absender", "betreff", "zeile", "knopf", "treffer"))
                    self.assertTrue(t["weil"].strip())
                    self.assertTrue(t.get("text") or t.get("titel"))
                    if t["form"] in ("knopf", "treffer"):
                        self.assertTrue(t["ort"].split("/")[0].endswith(".beispiel"))

    def test_nur_erfundene_adressen(self):
        """Jede Adresse endet auf „.beispiel“; diese Endung gibt es im Internet nicht."""
        quellen = [ROH] + [(QML / f"U{u}.qml").read_text("utf-8") for u in UEBUNGEN]
        for q in quellen:
            for adresse in re.findall(r"\b[\w-]+(?:\.[\w-]+)*\.(?:de|com|net|org|io|info|app|example|test|beispiel)\b", q):
                self.assertTrue(adresse.endswith(".beispiel"), adresse)
            self.assertFalse("://" in q, "eine echte Adresse in einer Übung")

    def test_keine_echten_namen(self):
        klein = ROH.lower() + "".join((QML / f"U{u}.qml").read_text("utf-8").lower() for u in UEBUNGEN)
        for name in ECHTE:
            self.assertNotIn(name, klein)

    def test_schild_und_kein_eingabefeld(self):
        for u in ("Fundstellen", "Klickfalle"):
            self.assertIn('"Übung, nicht echt"', (QML / f"U{u}.qml").read_text("utf-8"))
        for u in UEBUNGEN:
            q = (QML / f"U{u}.qml").read_text("utf-8")
            with self.subTest(u):
                self.assertIsNone(re.search(r"\b(TextInput|TextField|TextEdit|Eingabe)\s*\{", q), "in diesen Übungen wird nichts getippt, also auch kein echtes Passwort")
                self.assertIsNone(re.search(r"Qt\.openUrlExternally|XMLHttpRequest|WebView|WebEngine", q))
                self.assertIn("Accessible.name", q)

    def test_schild_an_erfundenen_gespraechen(self):
        for kapitel, s in SEITEN:
            if any("sagt" in f for f in s.get("faelle", [])):
                self.assertTrue(s.get("schild"), f"{kapitel}: {s['titel']}")


class Uebersetzung(unittest.TestCase):
    def test_felder_werden_gefunden(self):
        """Wer ein neues Textfeld einführt, trägt es in paket/sprachen ein, sonst bleibt es deutsch."""
        zeile = next(z for z in (WURZEL / "paket/sprachen").read_text("utf-8").splitlines() if "/internetkurs.json" in z)
        for feld in ("ist", "tut", "auch", "von", "sagt", "weil", "frage", "lage", "schild", "marke", "kopf", "urkunde", "woerter"):
            self.assertIn(f'"{feld}"', zeile)


if __name__ == "__main__":
    unittest.main()
