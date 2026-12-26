"""Prüft Suchausdrücke, Umbenennen nach Muster, Doppelte, Vergleich und Rechte."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kniff import dateiwerkzeuge as w  # noqa: E402


def z(name, byte=1000, sek=None, gruppe="text", ordner=False):
    return {"name": name, "byte": byte, "sek": time.time() if sek is None else sek, "gruppe": gruppe, "ordner": ordner}


class Suche(unittest.TestCase):
    def test_woerter_und_muster(self):
        self.assertTrue(w.Suche("brief opa").zeile(z("Brief an Opa.odt")))
        self.assertFalse(w.Suche("brief oma").zeile(z("Brief an Opa.odt")))
        self.assertTrue(w.Suche("*.JPG").zeile(z("Meer.jpg")))
        self.assertFalse(w.Suche("*.jpg").zeile(z("Meer.jpg.txt")))
        self.assertTrue(w.Suche(r"re:^bild\s\d+").zeile(z("Bild 12.png")))
        self.assertTrue(w.Suche("re:[").fehler)
        self.assertFalse(w.Suche("re:[").zeile(z("[")))
        self.assertTrue(w.Suche("  ").leer)

    def test_groesse_art_und_zeit(self):
        self.assertTrue(w.Suche("größe:>1,5mb").zeile(z("a", 1_600_000)))
        self.assertFalse(w.Suche("größe:>1.5mb").zeile(z("a", 1_400_000)))
        self.assertTrue(w.Suche("größe:<1kb").zeile(z("a", 10)))
        self.assertTrue(w.Suche("typ:foto").zeile(z("a", gruppe="bild")))
        self.assertTrue(w.Suche("endung:pdf,odt").zeile(z("x.ODT")))
        self.assertTrue(w.Suche("seit:7t").zeile(z("a")))
        self.assertFalse(w.Suche("seit:7t").zeile(z("a", sek=time.time() - 8 * 86400)))
        self.assertTrue(w.Suche("vor:2025").zeile(z("a", sek=datetime(2024, 12, 31).timestamp())))
        # Unfertig Getipptes darf nie abbrechen.
        for text in ("größe:", "größe:>", "größe:1,,2", "seit:", "seit:99999999999j", "typ:", 'inhalt:"', "re:", ":", "*", '"'):
            w.Suche(text).zeile(z("a"))

    def test_inhalt(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.txt"
            p.write_text("Der Vulkan ÄTNA")
            self.assertTrue(w.Suche('inhalt:"vulkan ätna"').text(p))
            self.assertFalse(w.Suche("inhalt:meer").text(p))
            p.write_bytes(b"vulkan\0")
            self.assertFalse(w.Suche("inhalt:vulkan").text(p))


class Umbenennen(unittest.TestCase):
    e = [("IMG_1", ".JPG", datetime(2025, 8, 1, 9, 30).timestamp(), "Urlaub"), ("IMG_2", ".JPG", datetime(2025, 8, 2).timestamp(), "Urlaub")]

    def test_muster(self):
        self.assertEqual(w.neue_namen(self.e, {"form": "{ordner} {nr}", "stellen": 3, "endungklein": True}), ["Urlaub 001.jpg", "Urlaub 002.jpg"])
        self.assertEqual(w.neue_namen(self.e, {"form": "{datum}_{name}"})[0], "2025-08-01_IMG_1.JPG")
        self.assertEqual(w.neue_namen(self.e, {"suchen": r"IMG_(\d)", "ersetzen": r"Foto \1", "regex": True}), ["Foto 1.JPG", "Foto 2.JPG"])
        self.assertEqual(w.neue_namen(self.e, {"suchen": "img_", "ersetzen": r"\1"})[0], r"\11.JPG")
        for o in ({"suchen": "(", "regex": True}, {"suchen": "I", "ersetzen": r"\3", "regex": True}):
            self.assertIsInstance(w.neue_namen(self.e, o), str)


class Ordner(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)

    def test_doppelte(self):
        (self.o / "u").mkdir()
        for n, text, alter in (("eins", "gleich", 5), ("u/zwei", "gleich", 50), ("drei", "anders", 0), ("leer1", "", 0), ("leer2", "", 0)):
            (self.o / n).write_text(text)
            os.utime(self.o / n, (0, time.time() - alter))
        os.link(self.o / "drei", self.o / "drei-fest")
        self.assertEqual(w.doppelte(str(self.o)), [[str(self.o / "u/zwei"), str(self.o / "eins")]])

    def test_vergleich(self):
        a, b = self.o / "a", self.o / "b"
        a.mkdir(), b.mkdir()
        for o, n, text, t in ((a, "nur", "", 100), (a, "neuer", "1", 200), (b, "neuer", "1", 100), (a, "gleich", "1", 100), (b, "gleich", "1", 100), (a, "alt", "1", 100), (b, "alt", "1", 200)):
            (o / n).write_text(text)
            os.utime(o / n, (t, t))
        self.assertEqual(sorted(w.unterschiede(a, b)), ["neuer", "nur"])
        self.assertEqual(w.unterschiede(b, a), ["alt"])

    def test_rechte_machen_dateien_nicht_startbar(self):
        (self.o / "x/y").mkdir(parents=True)
        (self.o / "x/y/d").write_text("")
        os.chmod(self.o / "x/y/d", 0o600)
        w.setze_rechte(str(self.o / "x"), 0o755, True)
        self.assertEqual([oct((self.o / p).stat().st_mode & 0o777) for p in ("x/y", "x/y/d")], ["0o755", "0o644"])

    def test_befehl_schuetzt_namen(self):
        boese = str(self.o / "a; touch gehackt 'x'")
        aus = subprocess.run(["bash", "-c", w.befehl("printf '%%s|' %F", [boese, "b"], "/")], capture_output=True, text=True).stdout
        self.assertEqual(aus, boese + "|b|")

    def test_pruefsummen(self):
        (self.o / "p").write_text("abc")
        self.assertEqual(w.pruefsummen(str(self.o / "p"))["md5"], "900150983cd24fb0d6963f7d28e17f72")


if __name__ == "__main__":
    unittest.main()
