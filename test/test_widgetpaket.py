"""Die Dateien, die Rastona mit rastona-widgets teilt (docs/widgets-paket.md)"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parent.parent


class Geteilt(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.TemporaryDirectory()
        self.addCleanup(self.o.cleanup)
        self.hier, self.dort = Path(self.o.name) / "hier", Path(self.o.name) / "dort"
        for w in (self.hier, self.dort):
            (w / "paket").mkdir(parents=True)
            (w / "a.py").write_text("alt")
            (w / "b.py").write_text("alt")
        shutil.copy(HIER / "paket/widgets", self.hier / "paket/widgets")
        (self.dort / "gemeinsam.txt").write_text("# Liste\na.py\nb.py\n")
        self.assertEqual(self.tue("holen").returncode, 0)

    def tue(self, was):
        return subprocess.run([sys.executable, str(self.hier / "paket/widgets"), was, *([str(self.dort)] if was != "pruefen" else [])], capture_output=True, text=True, encoding="utf-8", env={"PYTHONUTF8": "1"})

    def texte(self):
        return [(w / d).read_text() for w in (self.hier, self.dort) for d in ("a.py", "b.py")]

    def test_stand_stimmt(self):
        """Wer hier eine gemeinsame Datei ändert, trägt sie auch dort ein: paket/widgets bringen ORDNER"""
        r = subprocess.run([sys.executable, str(HIER / "paket/widgets"), "pruefen"], capture_output=True, text=True, encoding="utf-8", env={"PYTHONUTF8": "1"})
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertGreater(len(json.loads((HIER / "paket/widgets.json").read_text("utf-8"))), 100)

    def test_jede_seite_aendert_etwas_anderes(self):
        (self.hier / "a.py").write_text("neu hier")
        (self.dort / "b.py").write_text("neu dort")
        self.assertEqual(self.tue("pruefen").returncode, 1)
        r = self.tue("holen")
        self.assertIn("a.py", r.stdout)
        self.assertEqual(self.texte(), ["neu hier", "neu dort", "alt", "neu dort"])
        self.assertEqual(self.tue("pruefen").returncode, 1, "a.py fehlt dort noch")
        self.assertEqual(self.tue("bringen").returncode, 0)
        self.assertEqual(self.texte(), ["neu hier", "neu dort"] * 2)
        self.assertEqual(self.tue("pruefen").returncode, 0)

    def test_streit_aendert_nichts(self):
        (self.hier / "a.py").write_text("neu hier")
        (self.dort / "a.py").write_text("neu dort")
        (self.dort / "b.py").write_text("neu dort")
        for was in ("holen", "bringen"):
            self.assertEqual(self.tue(was).returncode, 1)
        self.assertEqual(self.texte(), ["neu hier", "alt", "neu dort", "neu dort"])


if __name__ == "__main__":
    unittest.main()
