"""Übersetzungen: Der übersetzte Baum muss dasselbe Programm sein, nur mit anderen Texten. Fehlende Übersetzungen sind kein Fehler."""
import ast
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HIER))

_lader = importlib.machinery.SourceFileLoader("sprachwerkzeug", str(HIER / "paket/sprachen"))
_schreibt, sys.dont_write_bytecode = sys.dont_write_bytecode, True      # keine paket/__pycache__
W = importlib.util.module_from_spec(importlib.util.spec_from_loader("sprachwerkzeug", _lader))
_lader.exec_module(W)
sys.dont_write_bytecode = _schreibt

VERTRAG = re.compile(r'setContextProperty\([^)]*\)|qmlRegisterType\([^)]*\)|\("\w+", k\.[\w.]+\)|objectName: "[^"]*"|@pyqt(?:Slot|Property)\([^)]*\)|^\s*(?:def|class|signal|function|id:) ?\w+', re.M)


class Baum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ablage = tempfile.TemporaryDirectory()
        cls.ziel = Path(cls.ablage.name)
        for s in W.sprachen():
            W.baue(cls.ziel / "sprachen", s)

    @classmethod
    def tearDownClass(cls):
        cls.ablage.cleanup()

    def baeume(self):
        for s in W.sprachen():
            yield s, self.ziel / "sprachen" / s / "rastona"

    def test_alles_ist_da_und_lesbar(self):
        for s, b in self.baeume():
            for p, d in W.quelldateien(HIER):
                with self.subTest(sprache=s, datei=d):
                    neu = b.parent / d
                    self.assertTrue(neu.exists())
                    if p.suffix == ".py":
                        ast.parse(neu.read_text("utf-8"))
                    elif p.suffix == ".json":
                        json.loads(neu.read_text("utf-8"))

    def test_nur_texte_sind_anders(self):
        """Namen, über die Python und Oberfläche sich verständigen, bleiben deutsch; „Spiel“ hieß im Englischen einmal „Game“, und die Leiste fand es nicht."""
        for s, b in self.baeume():
            for p, d in W.quelldateien(HIER):
                if p.suffix in (".py", ".qml", ".js"):
                    with self.subTest(sprache=s, datei=d):
                        self.assertEqual(VERTRAG.findall(p.read_text("utf-8")), VERTRAG.findall((b.parent / d).read_text("utf-8")))

    def test_gleiche_felder_in_den_listen(self):
        def form(x):
            return {k: form(v) for k, v in x.items()} if isinstance(x, dict) else [form(v) for v in x] if isinstance(x, list) else type(x).__name__
        for s, b in self.baeume():
            for p, d in W.quelldateien(HIER):
                if p.suffix == ".json":
                    with self.subTest(sprache=s, datei=d):
                        self.assertEqual(form(json.loads(p.read_text("utf-8"))), form(json.loads((b.parent / d).read_text("utf-8"))))

    def test_kennungen_in_den_listen(self):
        for s, b in self.baeume():
            for name in ("system.json", "optionen.json", "anfang.json", "widgets.json"):
                with self.subTest(sprache=s, datei=name):
                    ids = [re.findall(r'"(?:id|werte)": "[^"]*"', (o / "daten" / name).read_text("utf-8")) for o in (HIER / "rastona", b)]
                    self.assertEqual(*ids)

    def test_uebungen_bleiben_loesbar(self):
        """Tippwörter liegen auf der Tastatur des Landes, und das Wort zum Markieren steht im Satz."""
        for s, b in self.baeume():
            brett = (b / "qml/anfang/Tastenbild.qml").read_text("utf-8")
            tasten = set("".join(re.findall(r'reihe\(\[.*?\]\], "((?:[^"\\]|\\.)*)"', brett))) | {" ", "\n", "@"}
            self.assertGreater(len(tasten), 40)
            for k in json.loads((b / "daten/anfang.json").read_text("utf-8"))["kapitel"]:
                for x in k["seiten"]:
                    with self.subTest(sprache=s, kapitel=k["id"], seite=x["titel"]):
                        if x.get("uebung") in ("Finger", "Schreiben"):
                            gross = {"İ" if z == "i" and s == "tr" else z.upper() for z in x["wort"]}
                            self.assertLessEqual(gross, tasten)
                        for a in x.get("auftraege", []) if x.get("uebung") == "Text" else []:
                            if a["was"] == "markieren":
                                self.assertIn(a["ziel"], x["blatt"][0].split())
                                self.assertIn(a["ziel"], a["text"])
                            elif a["was"] == "zeile":
                                self.assertIn(x["blatt"][0], a["text"])

    def start(self, **umgebung):
        """Richtet eine Kopie des Programms mit Übersetzungen ein und fragt, welche Sprache sie nimmt."""
        ort = self.ziel / "rastona"
        if not ort.exists():
            ort.mkdir()
            (ort / "__init__.py").write_text((HIER / "rastona/__init__.py").read_text("utf-8"), "utf-8")
        with tempfile.TemporaryDirectory() as heim:
            if wahl := umgebung.pop("wahl", None):
                (Path(heim) / "rastona").mkdir()
                (Path(heim) / "rastona/einstellungen.json").write_text(json.dumps({"system": {"rastona.sprache": wahl}}), "utf-8")
            fort = ("LANG", "LANGUAGE", "RASTONA_SPRACHE", "PYTHONPATH")
            env = {k: v for k, v in os.environ.items() if not k.startswith("LC_") and k not in fort}
            env |= {"PYTHONPATH": str(self.ziel), "XDG_CONFIG_HOME": heim, "PYTHONDONTWRITEBYTECODE": "1"} | umgebung
            return subprocess.run([sys.executable, "-c", "import rastona; print(rastona.sprache())"], env=env, cwd=self.ziel, capture_output=True, text=True, check=True).stdout.strip()

    def test_wahl_der_sprache(self):
        for soll, umgebung in (
                ("de", {}), ("de", {"LANG": "C"}), ("de", {"LANG": "C.UTF-8"}), ("de", {"LANG": "de_AT.UTF-8"}),
                ("en", {"LANG": "en_GB.UTF-8"}), ("en", {"LANG": "nl_NL.UTF-8"}),                      # ohne Übersetzung: Englisch
                ("de", {"LANG": "en_US.UTF-8", "LANGUAGE": "de:en"}), ("en", {"LANG": "de_DE.UTF-8", "LC_ALL": "en_US.UTF-8"}),
                ("en", {"LANG": "de_DE.UTF-8", "wahl": "en"}), ("de", {"LANG": "en_US.UTF-8", "wahl": "de"}),
                ("en", {"LANG": "de_DE.UTF-8", "wahl": "de", "RASTONA_SPRACHE": "en"}),
                ("en", {"LANG": "de_DE.UTF-8", "wahl": "../../x"})):                                   # Unsinn führt nirgendwohin
            with self.subTest(**umgebung):
                self.assertEqual(self.start(**umgebung), soll)


class Werkzeug(unittest.TestCase):
    def test_kataloge(self):
        for s in W.sprachen():
            katalog, kopf = W.lies_po(W.PO / f"{s}.po")
            self.assertTrue(kopf.get("X-Gebiet") and kopf.get("X-Komma"), s)
            for (d, von), nach in katalog.items():
                if nach:
                    with self.subTest(sprache=s, text=von):
                        self.assertFalse(W.pruefe(von, nach))

    def test_ohne_uebersetzung_bleibt_alles_gleich(self):
        """Zerlegen und Zusammensetzen verändert nichts. Ausnahme: Texte über mehrere Zeilen werden dabei zu einem, darum zählt bei Python die Bedeutung;
        zusammengesetzte Texte der Oberfläche bekommen Klammern."""
        for p, d in W.quelldateien(HIER):
            if p.suffix in (".py", ".qml", ".js", ".json", ".html", ".md", ".txt"):
                t = p.read_text("utf-8")
                funde = W.stellen(d, t)
                if funde is not None:
                    with self.subTest(datei=d):
                        neu = W.uebersetze(t, funde, lambda s: None)
                        self.assertEqual(*(ast.dump(ast.parse(x)) if p.suffix == ".py" else re.sub(r"[()\s\\]", "", x).replace("'", '"') for x in (neu, t)))

    def test_luecken(self):
        self.assertFalse(W.pruefe("{0} von {1}", "{1}: {0}"))
        self.assertTrue(W.pruefe("{0} von {1}", "{0} of {2}"))
        self.assertTrue(W.pruefe("Kopiert: ", "Copied:x"))


if __name__ == "__main__":
    unittest.main()
