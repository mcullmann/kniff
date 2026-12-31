"""Fremde Bilder liest nur ein abgeschotteter Vorgang; ohne Schutz gibt es kein Bild."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
try:
    from PyQt6.QtGui import QColor, QImage

    from rastona import bildkasten, dateibilder, webseiten
except ImportError as f:
    raise unittest.SkipTest(f"fehlt hier: {f}") from None

# Läuft statt eines Vorschauprogramms und bringt als Bildpunkte heraus, was es von außen sieht
SPION = r'''#!/usr/bin/python3 -I
import os, struct, sys, zlib
def lies(p):
    try:
        return open(p).read()
    except OSError as f:
        return type(f).__name__
try:
    open(ORT + "/neu", "w")
except OSError:
    pass
t = "|".join([lies(ORT + "/geheim.txt"), str(os.path.exists(ORT)), "netz=" + str(lies("/proc/net/dev").count(":") - 1), "bus=" + os.environ.get("DBUS_SESSION_BUS_ADDRESS", ""),
              "anzeige=" + os.environ.get("DISPLAY", ""), "vorgaenge=" + str(sum(n.isdigit() for n in os.listdir("/proc")) < 15), ""]).encode()
t += b" " * (-len(t) % 3)
def s(a, d):
    return struct.pack(">I", len(d)) + a + d + struct.pack(">I", zlib.crc32(a + d))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + s(b"IHDR", struct.pack(">IIBBBBB", len(t) // 3, 1, 8, 2, 0, 0, 0)) + s(b"IDAT", zlib.compress(b"\0" + t)) + s(b"IEND", b""))
'''
VERSUCHE = '''
import sys, socket, subprocess
sys.path.insert(0, sys.argv[1])
from rastona import bildkasten as b
assert b.verriegle()
for f in (lambda: open(sys.argv[2]).read(), lambda: open(sys.argv[2] + "x", "w"), lambda: socket.socket(), lambda: subprocess.run(["/usr/bin/true"])):
    try:
        f()
        print("geht")
    except PermissionError:
        print("nein")
'''


class Netzbild(unittest.TestCase):
    def test_huelle_vom_musikprogramm(self):
        """Mit netz=True nur https und nie ins Heimnetz; gelesen wird auch das im Kasten."""
        from PyQt6.QtCore import QSize
        gerufen, gelesen = [], []

        def abruf(a, **o):
            gerufen.append((a, o.get("nur_draussen")))
            return b"bild", a

        def lies(pfad, n):
            gelesen.append(Path(pfad).read_bytes())
            return QImage(1, 1, QImage.Format.Format_RGB32)
        with mock.patch.object(dateibilder.holen, "abruf", abruf), mock.patch.object(dateibilder.bildkasten, "lies", lies):
            self.assertFalse(dateibilder.Fremdbilder(netz=True).requestImage("https%3A%2F%2Fx.example%2Fa.jpg", QSize(144, 144))[0].isNull())
            self.assertTrue(dateibilder.Fremdbilder(netz=True).requestImage("http://x.example/a.jpg", QSize())[0].isNull())
            self.assertTrue(dateibilder.Fremdbilder().requestImage("https://x.example/a.jpg", QSize())[0].isNull())
        self.assertEqual((gerufen, gelesen), ([("https://x.example/a.jpg", True)], [b"bild"]))


class Kasten(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)
        b = QImage(1000, 500, QImage.Format.Format_RGB32)
        b.fill(QColor("#ff0000"))
        b.save(str(self.ort / "rot.png"))
        for l in bildkasten.LESER:
            self.addCleanup(l.ruhe)

    def ohne_bwrap(self):
        for l in bildkasten.LESER:
            l.ruhe()
        for p in (mock.patch.object(bildkasten, "_kasten", [True, None]), mock.patch.object(bildkasten, "_geht", [None])):
            p.start()
            self.addCleanup(p.stop)

    @unittest.skipUnless(bildkasten.geht(), "Abschottung geht hier nicht")
    def test_liest(self):
        for grenze, soll in ((512, (512, 256)), (2400, (1000, 500))):
            b = bildkasten.lies(self.ort / "rot.png", grenze)
            self.assertEqual((b.width(), b.height(), b.pixelColor(5, 5).name()), (*soll, "#ff0000"))
        self.assertEqual(bildkasten.masse(self.ort / "rot.png"), (1000, 500))
        (self.ort / "kaputt.png").write_bytes((self.ort / "rot.png").read_bytes()[:60])
        self.assertTrue(bildkasten.lies(self.ort / "kaputt.png").isNull())
        self.assertTrue(bildkasten.lies(self.ort / "fehlt.png").isNull())

    @unittest.skipUnless(bildkasten.geht(), "Abschottung geht hier nicht")
    def test_viele_faeden(self):
        aus = []
        faeden = [threading.Thread(target=lambda: aus.append(bildkasten.lies(self.ort / "rot.png", 64).width())) for _ in range(12)]
        for f in faeden:
            f.start()
        for f in faeden:
            f.join(30)
        self.assertEqual(aus, [64] * 12)

    @unittest.skipUnless(bildkasten.geht(), "Abschottung geht hier nicht")
    def test_niemand_liest_im_eigenen_vorgang(self):
        """Weder Vorschau noch Seitensymbole öffnen fremde Bilder mit dem Bildleser dieses Vorgangs."""
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.ort / "lager")}), mock.patch.object(dateibilder, "QImageReader", side_effect=AssertionError("im eigenen Vorgang")):
            v = dateibilder.vorschau("file:///x/rot.png", str(self.ort / "rot.png"), 5, "image/png")
        self.assertTrue(v.endswith(".png"))
        self.assertEqual(QImage(v).width(), 512)
        with mock.patch("PyQt6.QtGui.QImageReader", side_effect=AssertionError("im eigenen Vorgang")):
            self.assertEqual(webseiten.male((self.ort / "rot.png").read_bytes()).width(), 192)

    @unittest.skipUnless(bildkasten.box(), "braucht bubblewrap")
    def test_vorschauprogramm_sieht_nichts(self):
        (self.ort / "geheim.txt").write_text("streng geheim")
        p = self.ort / "spion"
        p.write_text(SPION.replace("ORT", repr(str(self.ort))))
        p.chmod(0o755)
        lager = {"XDG_CACHE_HOME": str(self.ort / "lager"), "DBUS_SESSION_BUS_ADDRESS": "unix:x", "DISPLAY": ":7"}
        with mock.patch.dict(os.environ, lager), mock.patch.object(dateibilder, "BEFEHLE", {"probe/x": [str(p), "%o"]}):
            v = dateibilder.vorschau("file:///x/a.probe", str(self.ort / "rot.png"), 5, "probe/x")
        b = QImage(v)
        self.assertFalse(b.isNull())
        text = b"".join(bytes((q.red(), q.green(), q.blue())) for q in (b.pixelColor(x, 0) for x in range(b.width()))).decode()
        self.assertEqual(text.strip().split("|"), ["FileNotFoundError", "False", "netz=0", "bus=", "anzeige=", "vorgaenge=True", ""])
        self.assertFalse((self.ort / "neu").exists())

    def test_ohne_bubblewrap_verriegelt(self):
        self.ohne_bwrap()
        if not bildkasten.geht():
            self.skipTest("Landlock geht hier nicht")
        self.assertEqual(bildkasten.lies(self.ort / "rot.png").width(), 512)
        self.assertTrue(bildkasten.fremdes(["/usr/bin/cp", "%i", "%o"], self.ort / "rot.png").isNull(), "ein fremdes Programm liefe ungeschützt")
        r = subprocess.run([sys.executable, "-c", VERSUCHE, str(WURZEL), str(self.ort / "rot.png")], capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["nein"] * 4, r.stderr)

    def test_ohne_jeden_schutz_kein_bild(self):
        self.ohne_bwrap()
        kopf = "def landlock(lesen, schreiben=(), starten=()):\n"
        (self.ort / "bildkasten.py").write_text((WURZEL / "rastona/bildkasten.py").read_text("utf-8").replace(kopf, kopf + "    return False\n"))
        with mock.patch.object(bildkasten, "__file__", str(self.ort / "bildkasten.py")), mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.ort / "lager")}):
            self.assertFalse(bildkasten.geht())
            self.assertTrue(bildkasten.lies(self.ort / "rot.png").isNull())
            self.assertEqual(dateibilder.vorschau("file:///x/rot.png", str(self.ort / "rot.png"), 5, "image/png"), "")
            self.assertFalse((self.ort / "lager").exists(), "nicht als „geht nie“ merken")

    def test_antwort_ist_nicht_zu_trauen(self):
        g = os.memfd_create("x")
        self.addCleanup(os.close, g)
        os.write(g, b"x" * 400)
        for a in ({"b": 10, "h": 11}, {"b": -1, "h": 5}, {"b": 99999, "h": 1}, {"b": 1.5, "h": 1}, {"b": True, "h": 1}, [], "x"):
            self.assertEqual(bildkasten.pruefe(json.dumps(a).encode(), g)[1], b"", a)
        self.assertEqual(len(bildkasten.pruefe(b'{"b": 10, "h": 10}', g)[1]), 400)
        self.assertEqual(bildkasten.pruefe(b"unsinn", g), ({}, b""))


if __name__ == "__main__":
    unittest.main()
