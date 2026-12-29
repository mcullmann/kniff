import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
try:
    from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from rastona import bemalen, malen, schirmmalen
    from rastona.schuetteln import Erkenner
    app = QGuiApplication.instance() or QGuiApplication([])
except ImportError:
    malen = None


def blatt(b=400, h=300, farbe="white"):
    q = QImage(b, h, QImage.Format.Format_RGB32)
    q.fill(QColor(farbe))
    return q


def anders(a, b):
    """Rechteck aller Bildpunkte, in denen sich zwei Bilder unterscheiden"""
    orte = [(x, y) for y in range(a.height()) for x in range(a.width()) if a.pixel(x, y) != b.pixel(x, y)]
    return orte and (min(x for x, _ in orte), min(y for _, y in orte), max(x for x, _ in orte), max(y for _, y in orte))


@unittest.skipIf(malen is None, "PyQt6 fehlt")
class Malen(unittest.TestCase):
    def test_jede_form_malt_nur_dort_wo_sie_liegt(self):
        leer = blatt()
        for art in malen.ARTEN:
            for mehr in ({}, {"fuellen": True, "doppelt": True, "kasten": True, "deckung": .5}):
                punkte = [(120, 100)] if art in malen.PUNKT else [(120, 100), (180, 130), (240, 160)]
                f = malen.form(art, punkte, text="Hallo\nWelt", nr=7, **mehr)
                r = anders(leer, malen.bemalt(leer, (f,)))
                self.assertTrue(r, art)
                k = malen.flaeche(f).boundingRect().adjusted(-8, -8, 8, 8)
                self.assertTrue(k.contains(r[0], r[1]) and k.contains(r[2], r[3]), (art, r, k))
                self.assertTrue(malen.trifft(f, *{"text": (130, 110), "kreis": (240, 130)}.get(art, punkte[0]), 6), art)
                self.assertFalse(malen.trifft(f, 380, 20, 6), art)

    def test_das_foto_selbst_bleibt_unveraendert(self):
        q = blatt()
        malen.bemalt(q, (malen.form("verdecken", [(10, 10), (90, 60)]), malen.form("stift", [(0, 0), (50, 50), (90, 20)])))
        self.assertFalse(anders(q, blatt()))

    def test_verdecktes_verraet_nichts(self):
        """Zwei Fotos, die sich nur unter der verdeckten Stelle unterscheiden, sehen danach gleich aus."""
        a, b = blatt(), blatt()
        m = QPainter(b)
        m.fillRect(100, 100, 60, 20, QColor("black"))
        m.setPen(QColor("red"))
        m.drawText(105, 95, "geheim")
        m.end()
        f = (malen.form("verdecken", [(95.4, 80.6), (170.5, 125.2)]),)
        self.assertTrue(anders(a, b))
        self.assertFalse(anders(malen.bemalt(a, f), malen.bemalt(b, f)))
        ganz = (malen.form("verdecken", [(-20, -20), (500, 400)]),)
        self.assertFalse(anders(malen.bemalt(a, ganz), malen.bemalt(b, ganz)))

    def test_textmarker_laesst_text_lesbar(self):
        for grund, schrift in (("white", "black"), ("#20242c", "white")):
            q = blatt(farbe=grund)
            m = QPainter(q)
            m.fillRect(100, 95, 40, 10, QColor(schrift))
            m.end()
            for farbe in bemalen.FARBEN[:6]:
                p = malen.bemalt(q, (malen.form("marker", [(50, 100), (300, 100)], farbe=farbe),))
                wort, daneben = p.pixelColor(120, 100), p.pixelColor(200, 100)
                self.assertGreater(abs(malen.helligkeit(wort.name()) - malen.helligkeit(daneben.name())), .3, (grund, farbe))
                self.assertNotEqual(daneben.name(), QColor(grund).name(), farbe)

    def test_marker_wird_gerade(self):
        self.assertEqual(malen.begradigt([(10, 10), (60, 14), (100, 12)], 20), [(10, 12), (100, 12)])
        schraeg = [(10, 10), (60, 60)]
        self.assertEqual(malen.begradigt(schraeg, 20), schraeg)

    def test_griffe(self):
        f = malen.form("rahmen", [(10, 20), (110, 80)])
        for i, ecke in enumerate(malen.griffe(f)):
            neu = malen.am_griff(f, i, ecke[0] + 5, ecke[1] + 5)
            self.assertIn((ecke[0] + 5, ecke[1] + 5), malen.griffe(neu))
            self.assertIn(malen.griffe(f)[(i + 2) % 4], malen.griffe(neu))
        p = malen.form("pfeil", [(0, 0), (50, 50)])
        self.assertEqual(malen.am_griff(p, 0, 9, 8)["punkte"], ((9, 8), (50, 50)))

    def test_rasten(self):
        x, y = malen.gerastet("pfeil", (0, 0), (100, 4))
        self.assertAlmostEqual(y, 0)
        self.assertEqual(malen.gerastet("rahmen", (0, 0), (30, -50)), (50, -50))

    def test_schnitt(self):
        self.assertIsNone(malen.gueltiger_schnitt((0, 0, 400, 300), 400, 300))
        self.assertIsNone(malen.gueltiger_schnitt((10, 10, 2, 50), 400, 300))
        self.assertEqual(malen.gueltiger_schnitt((-5, 10.4, 100, 500), 400, 300), (0, 10, 95, 290))

    def test_unbekanntes(self):
        with self.assertRaises(ValueError):
            malen.form("herz", [(0, 0)])


class MitFoto:
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.ort = Path(self.t.name)
        alt = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.ort / "c")
        self.addCleanup(lambda: os.environ.pop("XDG_CONFIG_HOME") if alt is None else os.environ.__setitem__("XDG_CONFIG_HOME", alt))
        self.foto = self.ort / "Foto.png"
        blatt().save(str(self.foto))
        self.d = bemalen.Bemalen(app)
        self.d.lege(800, 600, 1)
        self.worte = []
        self.d.meldung.connect(lambda t, _z: self.worte.append(t))
        self.d.oeffne(str(self.foto))

    def zieh(self, a, b, gerade=False):
        """Von einem Bildpunkt des Fotos zum anderen"""
        s, x, y = self.d.ansicht()
        self.d.druecke(x + a[0] * s, y + a[1] * s)
        self.d.ziehe(x + (a[0] + b[0]) / 2 * s, y + (a[1] + b[1]) / 2 * s, gerade)
        self.d.ziehe(x + b[0] * s, y + b[1] * s, gerade)
        self.d.lasse()


@unittest.skipIf(malen is None, "PyQt6 fehlt")
class Fenster(MitFoto, unittest.TestCase):
    def test_malen_zuruecknehmen_und_wiederholen(self):
        d = self.d
        d.nimmWerkzeug("pfeil")
        self.zieh((50, 50), (150, 90))
        d.nimmWerkzeug("rahmen")
        self.zieh((60, 60), (160, 100))
        self.assertEqual([f["art"] for f in d.formen], ["pfeil", "rahmen"])
        self.assertTrue(d.geaendert())
        d.nimmZurueck()
        d.nimmZurueck()
        d.nimmZurueck()
        self.assertEqual((d.formen, d.geaendert()), ((), False))
        d.wiederhole()
        self.assertEqual([f["art"] for f in d.formen], ["pfeil"])

    def test_auswaehlen_verschieben_loeschen(self):
        d = self.d
        d.nimmWerkzeug("pfeil")
        self.zieh((50, 50), (150, 50))
        d.nimmWerkzeug("wahl")
        self.zieh((100, 50), (100, 90))
        self.assertAlmostEqual(d.formen[0]["punkte"][0][1], 90)
        self.zieh((150, 90), (200, 120))        # am Griff der Spitze
        self.assertAlmostEqual(d.formen[0]["punkte"][1][0], 200)
        self.assertAlmostEqual(d.formen[0]["punkte"][0][0], 50)
        d.setze("farbe", "#2478e8")
        self.assertEqual(d.formen[0]["farbe"], "#2478e8")
        vorher = d.stelle
        for w in (6, 7, 8, 9):                  # ein Zug am Regler ist ein Schritt
            d.setze("staerke", w)
        self.assertEqual(d.stelle, vorher + 1)
        d.loesche()
        self.assertEqual(d.formen, ())

    def test_text(self):
        d = self.d
        d.nimmWerkzeug("text")
        self.zieh((50, 50), (50, 50))
        self.assertTrue(d.tippt)
        d.tippe("Hallo  \n\n")
        d.nimmWerkzeug("wahl")                  # auch ein anderes Werkzeug übernimmt den Text
        self.assertEqual(d.formen[0]["text"], "Hallo")
        s, x, y = d.ansicht()
        d.druecke(x + 60 * s, y + 50 * s)
        d.doppelt(x + 60 * s, y + 50 * s)
        self.assertEqual(d.tippt["text"], "Hallo")
        d.tippe("  ")
        d.schreibeFertig(True)
        self.assertEqual(d.formen, ())
        d.nimmZurueck()
        self.assertEqual(d.formen[0]["text"], "Hallo")

    def test_zuschneiden_und_speichern(self):
        d = self.d
        vorher = self.foto.read_bytes()
        d.nimmWerkzeug("schnitt")
        self.zieh((100, 50), (300, 250))
        self.assertTrue(d.speichere())          # schneidet dabei zu
        ziel = self.ort / "Foto bemalt.png"
        q = QImage(str(ziel))
        self.assertEqual((q.width(), q.height()), (200, 200))
        self.assertEqual(self.foto.read_bytes(), vorher)
        self.assertEqual(stat.S_IMODE(ziel.stat().st_mode), stat.S_IMODE(self.foto.stat().st_mode))
        self.assertFalse(d.geaendert())
        d.nimmZurueck()
        self.assertTrue(d.geaendert())
        self.assertTrue(d.speichere())          # erneuert dieselbe Datei
        self.assertEqual(QImage(str(ziel)).width(), 400)
        ziel.write_bytes(b"fremd")              # inzwischen von jemand anderem geändert
        self.assertTrue(d.speichere())
        self.assertEqual(ziel.read_bytes(), b"fremd")
        self.assertEqual(sorted(p.name for p in self.ort.iterdir() if p.is_file()), ["Foto bemalt 2.png", "Foto bemalt.png", "Foto.png"])

    def test_ungespeichertes_wird_nicht_ersetzt(self):
        self.d.nimmWerkzeug("stift")
        self.zieh((10, 10), (90, 90))
        self.d.oeffne(str(self.foto))
        self.assertEqual(len(self.d.formen), 1)

    def test_kein_bild(self):
        p = self.ort / "x.png"
        p.write_text("kein Bild")
        self.assertIsNone(bemalen.lade(p)[0])
        self.assertTrue(bemalen.lade(p)[1])

    def test_jpg_ohne_schwarz(self):
        q = QImage(20, 20, QImage.Format.Format_ARGB32)
        q.fill(0)
        bemalen.schreibe(q, self.ort / "a.jpg")
        self.assertGreater(QImage(str(self.ort / "a.jpg")).pixelColor(5, 5).red(), 240)

    def test_vergroessern_haelt_den_punkt(self):
        d = self.d
        vorher = d.ins_bild(400, 300)
        d.vergroessere(3, 400, 300)
        nachher = d.ins_bild(400, 300)
        self.assertAlmostEqual(vorher[0], nachher[0])
        self.assertAlmostEqual(vorher[1], nachher[1])

    def test_kaputte_einstellungen(self):
        for roh in (None, [], {"farbe": "rot", "staerke": 900, "werkzeug": "schnitt", "fenster": [1]}, {"staerke": "5"}):
            e = bemalen.gueltige_werte(roh)
            self.assertEqual((e["farbe"], e["werkzeug"], e["fenster"]), (bemalen.VORGABEN["farbe"], "pfeil", bemalen.VORGABEN["fenster"]))
            self.assertTrue(1 <= e["staerke"] <= 40)


class Handattrappe:
    """Merkt sich, was an den Grafikserver ginge"""

    def __init__(self, klar=True):
        self.klar, self.tasten, self.klicks = klar, None, None

    def durchsichtig(self):
        return self.klar

    def nimm_klicks(self, _nummer, r=None):
        self.klicks = r

    def nimm_tasten(self, _nummer):
        self.tasten = True

    def gib_tasten(self):
        self.tasten = False


class Fensterattrappe:
    def winId(self):
        return 1

    def isActive(self):
        return False


@unittest.skipIf(malen is None, "PyQt6 fehlt")
class Schirm(MitFoto, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.hand = Handattrappe()
        self.d = schirmmalen.Schirmmalen(app, self.hand)
        self.d.fenster = Fensterattrappe()

    def test_bedienen_laesst_klicks_durch_und_behaelt_das_gemalte(self):
        d = self.d
        d.leisteLiegt(10, 20, 300, 50)
        d.nimmWerkzeug("pfeil")
        self.zieh((50, 50), (150, 90))
        d.bediene(True)
        self.assertEqual((self.hand.klicks, self.hand.tasten), ((10, 20, 300, 50), False))
        d.nimmWerkzeug("stift")
        self.assertEqual((self.hand.klicks, self.hand.tasten, d.lage["bedient"]), (None, True, False))
        self.assertEqual([f["art"] for f in d.formen], ["pfeil"])

    def test_ohne_compositor_kein_bedienen(self):
        d = schirmmalen.Schirmmalen(app, Handattrappe(False))
        d.fenster = Fensterattrappe()
        d.bediene(True)
        self.assertFalse(d.lage["bedient"])
        self.assertIsNotNone(d.grund)

    def test_tafel_und_wegwischen(self):
        d = self.d
        self.zieh((50, 50), (150, 90))
        d.wechsleTafel()
        self.assertEqual((d.lage["tafel"], len(d.formen)), (1, 1))
        d.leere()
        self.assertEqual(d.formen, ())
        d.nimmZurueck()
        self.assertEqual(len(d.formen), 1)
        d.bediene(True)         # unter einer Tafel gäbe es nichts zu bedienen
        self.assertEqual(d.lage["tafel"], 0)

    def test_misslungenes_foto_hinterlaesst_keine_leere_datei(self):
        d, ziel = self.d, self.ort / "fotos"
        d.fotoordner = str(ziel)
        worte = []
        d.meldung.connect(lambda t, _z: worte.append(t))

        def mache():
            worte.clear()
            d.fotografiere()
            ende = time.monotonic() + 5
            while not worte and time.monotonic() < ende:
                app.processEvents()
                time.sleep(.01)
        with mock.patch.object(schirmmalen.bemalen, "schreibe", side_effect=OSError(28, "Kein Platz")):
            mache()
        self.assertIn("Kein Platz", worte[0])
        self.assertEqual(list(ziel.iterdir()), [])
        mache()
        self.assertEqual([p.stat().st_size > 0 for p in ziel.iterdir()], [True])

    def test_gemaltes_verschwindet_nach_seiner_zeit(self):
        d = self.d
        d.verblassen = 3
        self.zieh((50, 50), (150, 90))
        self.zieh((50, 150), (150, 190))
        self.assertTrue(d.uhr.isActive())
        d.alter[id(d.formen[0])] -= 5
        zweite = d.formen[1]
        d.raeume_auf()
        self.assertEqual(d.formen, (zweite,))
        d.nimmZurueck()
        self.assertEqual(d.formen, (zweite,))


@unittest.skipIf(malen is None, "PyQt6 fehlt")
class Schuetteln(unittest.TestCase):
    def gab(self, orte, abstand=.016, **k):
        e = Erkenner(**k)
        return any([e.neu(x, y, i * abstand) for i, (x, y) in enumerate(orte)])

    def hin_und_her(self, weite, schritte=6, mal=8):
        eins = [i * weite / schritte for i in range(schritte)]
        return [(500 + x, 300) for _ in range(mal // 2) for x in eins + [weite - y for y in eins]]

    def test_schuetteln(self):
        self.assertTrue(self.gab(self.hin_und_her(300)))
        self.assertFalse(self.gab(self.hin_und_her(300), abstand=.06), "langsames Hin und Her")
        self.assertFalse(self.gab(self.hin_und_her(40)), "Zittern")
        self.assertFalse(self.gab(self.hin_und_her(150), groesse=2.0), "kleine Bewegung auf vergrößerter Anzeige")

    def test_gewoehnliche_wege(self):
        self.assertFalse(self.gab([(i * 60, i * 20) for i in range(30)]))
        self.assertFalse(self.gab(self.hin_und_her(400, mal=2)), "einmal hin und zurück")

    def test_empfindlichkeit(self):
        weg = self.hin_und_her(300, mal=4)
        self.assertTrue(self.gab(weg, sinn=3.0))
        self.assertFalse(self.gab(weg, sinn=6.0))


class Paket(unittest.TestCase):
    def test_dateien(self):
        s = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for d in ("rastona-bemalen.desktop", "rastona-bemalen.svg"):
            self.assertTrue((WURZEL / "paket" / d).exists())
            self.assertIn("paket/" + d, s)


if __name__ == "__main__":
    unittest.main()
