import contextlib
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))
from rastona import ki, kifrage  # noqa: E402


class Text(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name).resolve()
        p = mock.patch.dict(os.environ, {"HOME": str(self.o)})
        p.start()
        self.addCleanup(p.stop)

    def datei(self, name, inhalt):
        p = self.o / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(inhalt if isinstance(inhalt, bytes) else inhalt.encode())
        return p

    def archiv(self, name, **teile):
        with zipfile.ZipFile(self.o / name, "w", zipfile.ZIP_DEFLATED) as z:
            for n, t in teile["teile"].items():
                z.writestr(n, t)
        return self.o / name

    def test_text(self):
        self.assertEqual(kifrage.lies(self.datei("a.txt", "Grüße\r\n\n\n\n\n\nEnde")), "Grüße\n\n\nEnde")
        self.assertEqual(kifrage.lies(self.datei("b.txt", "Grüße".encode("cp1252"))), "Grüße")
        self.assertEqual(kifrage.lies(self.datei("c.txt", "Grüße".encode("utf-16"))), "Grüße")
        self.assertEqual(kifrage.lies(self.datei("d.txt", "gut\u202e\u200b\x1b[31m")), "gut[31m")

    def test_dokumente(self):
        w = self.archiv("a.docx", teile={"word/document.xml": "<w:p><w:t>Liebe Oma &amp; Opa</w:t></w:p><w:p><w:t>Danke</w:t><w:tab/><w:t>!</w:t></w:p>", "word/styles.xml": "<x>nicht</x>"})
        self.assertEqual(kifrage.lies(w), "Liebe Oma & Opa\nDanke\t!")
        self.assertEqual(kifrage.lies(self.archiv("a.odt", teile={"content.xml": "<text:h>Titel</text:h><text:p>Inhalt</text:p>"})), "Titel\nInhalt")
        folien = {f"ppt/slides/slide{i}.xml": f"<a:p>Folie {i}</a:p>" for i in (10, 2, 1)}
        self.assertEqual(kifrage.lies(self.archiv("a.pptx", teile=folien)).split("\n\n"), ["Folie 1", "Folie 2", "Folie 10"])

    def test_riesiges_archiv_bleibt_klein(self):
        with mock.patch.object(kifrage, "AUSGEPACKT", 1000):
            self.assertLessEqual(len(kifrage.lies(self.archiv("a.odt", teile={"content.xml": "x" * 5_000_000}))), 1000)

    def test_praeparierte_dokumente_bremsen_nicht(self):
        beginn = time.monotonic()
        for n, t in (("a.docx", {"word/document.xml": "<" * 2_000_000}), ("a.epub", {"a.html": "<style>" * 300_000}), ("b.odt", {"content.xml": "<text:tab " * 200_000}), ("c.epub", {"9" * 5000 + ".html": "x", "²3.html": "y", "a1.html": "z"})):
            with contextlib.suppress(ki.Nein):
                kifrage.lies(self.archiv(n, teile=t))
        self.assertLess(time.monotonic() - beginn, 5)
        self.assertEqual(sorted(kifrage.lies(self.o / "c.epub").split()), ["x", "y", "z"])
        self.assertEqual(kifrage.ohne_marken("<head><title>x</title></head><p>a<br/>b &lt;c&gt;</p><style>p{}</style><p>d</p>"), "a\nb <c>\nd")

    def test_schluessel_und_passwoerter(self):
        for i, t in enumerate(("PuTTY-User-Key-File-3: x", "[Interface]\nPrivateKey = abc=", "# x\nAGE-SECRET-KEY-1QQ", "-----BEGIN\rRSA PRIVATE KEY-----", "url,username,password\na,b,c", '"name";"Passwort"\n1;2')):
            with self.assertRaises(ki.Nein, msg=t):
                kifrage.lies(self.datei(f"{i}.csv", t))
        self.assertEqual(kifrage.lies(self.datei("ok.txt", "Mein Passwort, das vergesse ich oft, steht nicht hier.")), "Mein Passwort, das vergesse ich oft, steht nicht hier.")
        d = kifrage.auswahl("-----BEGIN OPENSSH PRIVATE KEY-----\nabc")
        self.assertEqual(d["text"], "")
        self.assertIn("Schlüssel", d["fehler"])

    def test_frist_gilt_fuer_alle_dateien_zusammen(self):
        pfade = [str(self.datei(f"{i}.txt", f"Text {i}")) for i in range(5)]
        echt = kifrage.sauber

        def langsam(text):
            if text.startswith("Text") and text != "Text 0":
                time.sleep(3)
            return echt(text)
        beginn = time.monotonic()
        with mock.patch.object(kifrage, "sauber", langsam):
            d = kifrage.sammle(pfade, 1)
        self.assertLess(time.monotonic() - beginn, 2)
        self.assertEqual(d["namen"], ["0.txt"])
        self.assertIn("Text 0", d["text"])
        self.assertIn("zu lange", d["fehler"])

    def test_verstecktes_auf_einem_stick(self):
        p = self.datei("stick/.ssh/config", "Host geheim")
        with mock.patch.dict(os.environ, {"HOME": str(self.o / "anderswo")}), self.assertRaises(ki.Nein):
            kifrage.lies(p)

    def test_namen_aus_dem_geheimfach_bleiben_geheim(self):
        p = self.datei("fach/Scheidung.txt", "abc")
        with mock.patch("rastona.geheim.mounts", return_value={str(self.o / "fach"): "x"}):
            self.assertEqual(kifrage.protokollname(kifrage.sammle([str(p)])), "Dateien aus einem Geheimfach")
        with mock.patch("rastona.geheim.mounts", return_value={}):
            self.assertEqual(kifrage.protokollname(kifrage.sammle([str(p)])), "Scheidung.txt")

    def test_was_die_ki_nie_bekommt(self):
        (self.o / "zeiger.txt").symlink_to(self.datei(".ssh/id_rsa", "geheim"))
        os.mkfifo(self.o / "rohr")
        for p in (self.o / ".ssh/id_rsa", self.o / "zeiger.txt", self.datei("x.kdbx", "abc"), self.datei("k.txt", "-----BEGIN OPENSSH PRIVATE KEY-----\nabc"), self.o, self.o / "rohr", self.o / "fehlt",
                  self.datei("leer.txt", ""), self.datei("p.bin", b"ab\0cd"), self.datei("kaputt.docx", "kein Archiv")):
            with self.assertRaises(ki.Nein, msg=p):
                kifrage.lies(p)

    def test_mehrere_und_gekuerzt(self):
        a, b = self.datei("a.txt", "eins"), self.datei("b.bin", b"\0")
        d = kifrage.sammle([str(a), str(b)])
        self.assertEqual((d["namen"], d["text"], d["gekuerzt"]), (["a.txt"], "Datei „a.txt“:\neins", False))
        self.assertIn("b.bin", d["fehler"])
        d = kifrage.sammle([str(self.datei("lang.txt", "ä" * kifrage.BYTES))])
        self.assertTrue(d["gekuerzt"])
        self.assertLessEqual(len(d["text"].encode()), kifrage.BYTES)
        self.assertIn("höchstens", kifrage.sammle([str(a)] * 11)["fehler"])

    def test_bitte(self):
        t = kifrage.bitte("Was heißt das?", kifrage.auswahl("hallo"), [{"frage": "f1", "antwort": "a1"}], "MARKE")
        self.assertIn("MARKE\nhallo\nMARKE", t)
        self.assertLess(t.index("f1"), t.index("Was heißt das?"))
        self.assertNotIn("MARKE", kifrage.bitte("x", kifrage.auswahl(""), [], "MARKE"))

    def test_nur_bei_eingeschalteter_ki(self):
        e = {"stufe": "reden", "helfer": "claude", "rechtsklick": True}
        self.assertTrue(kifrage.moeglich(e))
        for d in ({"stufe": "aus"}, {"helfer": "eigener"}, {"rechtsklick": False}):
            self.assertFalse(kifrage.moeglich(e | d))
        with mock.patch.object(ki, "einstellung", return_value=e | {"stufe": "aus"}), self.assertRaises(ki.Nein):
            kifrage.main([str(self.datei("a.txt", "eins"))])


if __name__ == "__main__":
    unittest.main()
