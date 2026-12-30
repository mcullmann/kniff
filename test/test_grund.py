"""Skin nach Tageszeit und bewegte Hintergründe, soweit es ohne Bildschirm geht."""
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import skins  # noqa: E402

try:
    from PyQt6.QtGui import QColor, QImage

    from rastona import bewegung, grund
except ImportError:
    bewegung = grund = None
SZENEN = json.loads((WURZEL / "rastona/daten/bewegung.json").read_text("utf-8"))


class Szenen(unittest.TestCase):
    def test_jeder_skin_bewegt_sich(self):
        self.assertEqual(set(SZENEN), {s["id"] for s in skins.lade_skins()})

    def test_ebenen_passen_zum_bild(self):
        """Jedes Element liegt in höchstens einer Ebene, und die Ebenen liegen so übereinander wie im Bild."""
        for skin, szene in SZENEN.items():
            wurzel = ET.parse(skins.DATEN / f"skins/hintergrund/{skin}.svg").getroot()
            alle = [t for e in szene["ebenen"] for t in e["teile"]]
            self.assertEqual(len(alle), len(set(alle)), skin)
            self.assertLess(max(alle), len(wurzel), skin)
            for t in alle:
                self.assertNotIn(wurzel[t].tag.split("}")[1], ("defs", "linearGradient", "radialGradient"), (skin, t))
            for e in szene["ebenen"]:
                self.assertEqual(len(e["kasten"]), 4)
                self.assertTrue(e.get("dauer") or not (e.get("weg") or e.get("puls") or e.get("wippen")), (skin, e))
                x, _, b, _ = e["kasten"]
                if e.get("weg") and b >= 1440:      # Sonst wäre am Rand eine Lücke zu sehen.
                    self.assertEqual((x, b), (0, 1440), skin)

    def test_motive_gibt_es(self):
        katalog = json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8"))
        werte = next([w for w, _ in o["werte"]] for s in katalog for t in s["teile"] for o in t.get("optionen", []) if o["id"] == "grund.bewegt")
        qml = (WURZEL / "rastona/qml/Bewegt.qml").read_text("utf-8")
        gebaut = set(re.findall(r"id: (\w+)\n        Item", qml))
        self.assertEqual(set(werte) - {"aus", "bild"}, gebaut)
        self.assertLessEqual({s["motiv"] for s in SZENEN.values() if "motiv" in s}, gebaut)
        seite = (WURZEL / "rastona/qml/einstellungen/Bewegung.qml").read_text("utf-8")
        self.assertEqual(re.findall(r'\["(\w+)", "[^"]+", "\w+"\]', seite), werte)


@unittest.skipIf(bewegung is None, "PyQt6 fehlt")
class Zeichnungen(unittest.TestCase):
    def test_ebenen_ergeben_das_bild(self):
        """Alle Ebenen übereinander sehen aus wie das ganze Bild: Nichts fehlt, nichts ist doppelt."""
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPainter
        for skin, szene in SZENEN.items():
            ganz = QImage.fromData((skins.DATEN / f"skins/hintergrund/{skin}.svg").read_bytes(), "SVG").scaled(360, 225)
            bild = QImage(360, 225, QImage.Format.Format_ARGB32_Premultiplied)
            bild.fill(QColor("magenta"))
            p = QPainter(bild)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            for nr in range(-1, len(szene["ebenen"])):
                x, y, b, h = szene["ebenen"][nr]["kasten"] if nr >= 0 else (0, 0, 1440, 900)
                p.drawImage(QRectF(x / 4, y / 4, b / 4, h / 4), bewegung.ebene(skin, nr, 1440))
            p.end()
            falsch = 0
            for x in range(3, 360, 9):
                for y in range(3, 225, 9):
                    a, b = ganz.pixelColor(x, y), bild.pixelColor(x, y)
                    falsch += max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue())) > 40
            self.assertLess(falsch, 25, skin)     # Kanten dürfen um einen Bildpunkt abweichen

    def test_was_faellt_schliesst_an(self):
        """Ein endlos fallendes Teil füllt das ganze Bild und passt unten an oben: Kein Zeichen wird an der Kante zerschnitten."""
        for skin, szene in SZENEN.items():
            for nr, e in enumerate(szene["ebenen"]):
                if e.get("fall"):
                    self.assertEqual(e["kasten"], [0, 0, 1440, 900], skin)
                    b = bewegung.ebene(skin, nr, 1440)
                    rand = max(abs(b.pixelColor(x, 0).alpha() - b.pixelColor(x, b.height() - 1).alpha()) for x in range(0, 1440, 3))
                    self.assertLess(rand, 90, (skin, nr))

    def test_eingebettete_bilder_bleiben_in_den_ebenen(self):
        """„Arena“ enthält ein berechnetes Bild; ohne das Kürzel xlink ließe Qt es stillschweigend weg."""
        self.assertGreater(bewegung.ebene("arena", -1, 480).pixelColor(400, 40).alpha(), 250)

    def test_zeichnungen(self):
        for name in bewegung.ZEICHNUNGEN:
            self.assertFalse(bewegung.bild([name, "ff8040", "1"][:3 if name in ("welle", "schleier") else 2]).isNull(), name)
        for unsinn in (["blatt", "rot"], ["nix", "ffffff"], ["ebene", "../../x", "0", "100"], ["ebene", "glas", "99", "100"]):
            self.assertTrue(bewegung.bild(unsinn).isNull(), unsinn)

    def test_wellen_schliessen_an(self):
        """Links und rechts passen zusammen, sonst wäre beim Wandern eine Naht zu sehen."""
        for name in ("welle", "schleier"):
            for nr in "012":
                b = bewegung.bild([name, "3080f0", nr])
                for y in range(0, b.height(), 8):
                    self.assertLess(abs(b.pixelColor(0, y).alpha() - b.pixelColor(b.width() - 1, y).alpha()), 45, (name, nr, y))


@unittest.skipIf(grund is None, "PyQt6 fehlt")
class Tageszeit(unittest.TestCase):
    def test_tagsueber(self):
        sonne = (8 * 60, 16 * 60)
        for jetzt, tag in ((7 * 60, False), (8 * 60, True), (12 * 60, True), (16 * 60, False), (23 * 60, False)):
            self.assertEqual(grund.tagsueber(jetzt, "sonne", sonne, 0, 0), tag, jetzt)
        self.assertTrue(grund.tagsueber(60, "uhr", sonne, 22 * 60, 6 * 60), "Wer nachts arbeitet, darf es umdrehen")
        self.assertTrue(grund.tagsueber(720, "sonne", (0, 1440), 0, 0), "Polartag")
        self.assertFalse(grund.tagsueber(720, "sonne", (720, 720), 0, 0), "Polarnacht")

    def test_vorgaben_gibt_es(self):
        alle = skins.lade_skins()
        self.assertEqual((grund.passender("", alle, False), grund.passender("weg", alle, True), grund.passender("glas", alle, True)), (grund.HELL, grund.DUNKEL, "glas"))
        art = {s["id"]: s["dunkel"] for s in alle}
        self.assertEqual((art[grund.HELL], art[grund.DUNKEL]), (False, True))

    def test_bedeckt(self):
        punkte = grund.raster(0, 0, 1600, 900)
        self.assertTrue(grund.bedeckt(punkte, [(0, 0, 796, 900), (804, 0, 796, 900)]), "zwei Hälften mit Lücke")
        self.assertFalse(grund.bedeckt(punkte, [(0, 0, 796, 900)]))
        self.assertFalse(grund.bedeckt(punkte, []))

    def test_ist_bewegt(self):
        with tempfile.TemporaryDirectory() as o:
            foto = Path(o, "foto.png")
            b = QImage(4, 4, QImage.Format.Format_RGB32)
            b.fill(QColor("red"))
            b.save(str(foto))
            self.assertFalse(grund.ist_bewegt(str(foto)))
            film = Path(o, "film.gif")
            einzel = b"\x21\xf9\x04\x00\x0a\x00\x00\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00"
            film.write_bytes(b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff" + einzel * 3 + b"\x3b")
            self.assertTrue(grund.ist_bewegt(str(film)))
        self.assertFalse(grund.ist_bewegt("") or grund.ist_bewegt("/gibt/es/nicht"))


if __name__ == "__main__":
    unittest.main()
