"""Rettungsschlüssel, Zettel und Passwortvorschläge."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import rettung  # noqa: E402


class Schluessel(unittest.TestCase):
    def test_hin_und_zurueck(self):
        for _ in range(200):
            s = rettung.neuer_schluessel()
            self.assertRegex(s, r"^[A-HJ-NP-X2-9]{32}$")
            self.assertEqual(rettung.lies(rettung.schoen(s)), s)
            self.assertEqual(rettung.lies(" " + rettung.schoen(s).lower().replace("-", " – ") + "\n"), s)

    def test_jeder_einzelne_tippfehler_faellt_auf(self):
        s = rettung.neuer_schluessel()
        for i in range(32):
            for c in rettung.ZEICHEN:
                if c != s[i]:
                    t, grund = rettung.pruefe(s[:i] + c + s[i + 1:])
                    self.assertEqual(t, "")
                    self.assertIn(f"Gruppe {i // 4 + 1} ", grund)

    def test_vertauschte_gruppen(self):
        s = rettung.neuer_schluessel()
        while s[:4] == s[4:8]:
            s = rettung.neuer_schluessel()
        self.assertIsNone(rettung.lies(s[4:8] + s[:4] + s[8:]))

    def test_unvollstaendig(self):
        s = rettung.neuer_schluessel()
        for t in ("", s[:-1], s[:28], s + "AAAA", "O" + s[1:], "0" + s[1:]):
            self.assertIsNone(rettung.lies(t), t)
            self.assertTrue(rettung.pruefe(t)[1])


class Passwoerter(unittest.TestCase):
    def test_woerter(self):
        w = rettung.woerter()
        self.assertGreater(len(w), 700)
        self.assertEqual(len(w), len(set(w)))
        for x in w:
            self.assertTrue(re.fullmatch(r"[a-x]{4,9}", x), x)      # liegt auf deutschen und englischen Tastaturen gleich

    def test_vorschlag_ist_gut(self):
        for _ in range(50):
            p = rettung.passwortvorschlag()
            self.assertEqual(len(set(p.split())), rettung.WORTE)
            self.assertEqual(rettung.guete(p)[0], 3)

    def test_schlechte(self):
        for p in ("", "kurz", "12345678", "passwort1", "aaaaaaaaaaaaaaaa", "Geheim123", "abcdefghij", "abababababababababababab"):
            self.assertEqual(rettung.guete(p)[0], 0, p)
        self.assertEqual(rettung.guete("Kx7#mq2!Lp9w")[0], 2)


class Zettel(unittest.TestCase):
    def test_pdf_bleibt_auch_beim_ueberschreiben_geheim(self):
        import os
        import tempfile
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PyQt6.QtGui import QGuiApplication
        except ImportError:
            self.skipTest("PyQt6 fehlt")
        _app = QGuiApplication.instance() or QGuiApplication([])
        with tempfile.TemporaryDirectory() as o:
            for vorher in (None, 0o644):
                p = Path(o, "zettel.pdf")
                if vorher:
                    p.write_text("alt" * 100000)
                    p.chmod(vorher)
                rettung.als_pdf("<p>x</p>", p)
                self.assertEqual((p.stat().st_mode & 0o777, p.read_bytes()[:5]), (0o600, b"%PDF-"))
                p.unlink()

    def test_inhalt(self):
        s = rettung.neuer_schluessel()
        for art in rettung.ARTEN:
            z = rettung.zettel("<b>Fach & Co</b>", s, art)
            self.assertIn("&lt;b&gt;Fach &amp; Co", z)
            for g in rettung.gruppen(s):
                self.assertIn(g, z)


if __name__ == "__main__":
    unittest.main()
