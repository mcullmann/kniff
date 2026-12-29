"""Prüft das Verzeichnis der Texte in Bildern: Abgleich, Suche, Aussortieren und das Lesen selbst."""
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import bildtext  # noqa: E402

LESER = shutil.which("tesseract") and "deu" in subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()


def pdf(text=""):
    """Eine kleinste PDF-Datei mit einer Seite."""
    inhalt = f"BT /F1 24 Tf 72 700 Td ({text}) Tj ET".encode()
    teile = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(inhalt), inhalt), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    aus, orte = b"%PDF-1.4\n", []
    for n, t in enumerate(teile, 1):
        orte.append(len(aus))
        aus += b"%d 0 obj%s endobj\n" % (n, t)
    return aus + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in orte) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(aus)


class Verzeichnis(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.heim = Path(self.t.name)
        self.bilder = self.heim / "Bilder"
        self.bilder.mkdir()
        self.um = mock.patch.dict(os.environ, {"HOME": str(self.heim), "XDG_CACHE_HOME": str(self.heim / ".cache")})
        self.um.start()

    def tearDown(self):
        self.um.stop()
        self.t.cleanup()

    def datei(self, name, text=None, inhalt=b"x"):
        p = self.bilder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(inhalt)
        if text is not None:
            d = bildtext.oeffne()
            s = p.stat()
            d.execute("INSERT INTO bild VALUES (?, ?, ?, 0, NULL, NULL)", (str(p), s.st_size, s.st_mtime_ns))
            bildtext.ablegen(d, str(p), text)
            d.close()
        return str(p)

    def gleiche_ab(self, wurzel=None):
        d = bildtext.oeffne()
        w = [str(wurzel or self.bilder)]
        offen = bildtext.gleiche_ab(d, bildtext.sammle(w), w)
        d.close()
        return offen

    def test_findet_woerter(self):
        p = self.datei("scan.jpg", "Stadtwerke Musterstadt\nStromrech-\nnung Nr. 4711 für\nÜberweisung")
        for worte in (["stromrechnung"], ["RECHNUNG"], ["uberweisung"], ["Überweisung", "4711"], ["scan", "4711"], ["nr. 4711"]):
            self.assertEqual([f[0] for f in bildtext.finde(worte)], [p], worte)
        for worte in (["wasser"], ["4711", "wasser"], ["scan"], ["4711 nr."], [], ["%"], ["'"]):
            self.assertEqual(bildtext.finde(worte), [], worte)
        self.assertEqual(bildtext.finde(["uberweisung"])[0][1], "4711 für Überweisung")
        self.assertEqual(bildtext.finde(["rechnung"])[0][1], "Stromrechnung Nr. 4711 für Überweisung")

    def test_nur_im_gewaehlten_ordner(self):
        a, b = self.datei("a/eins.png", "Hallo"), self.datei("ab/zwei.png", "Hallo")
        self.assertEqual([f[0] for f in bildtext.finde(["hallo"], str(self.bilder / "a"))], [a])
        self.assertEqual({f[0] for f in bildtext.finde(["hallo"], "/")}, {a, b})

    def test_geloeschtes_verschwindet_sofort(self):
        os.unlink(self.datei("a.png", "geheim"))
        self.assertEqual(bildtext.finde(["geheim"]), [])
        self.gleiche_ab()
        self.assertNotIn(b"geheim", (bildtext.ordner() / "texte.db").read_bytes())

    def test_verschobenes_wird_nicht_neu_gelesen(self):
        p = self.datei("a.png", "Hallo")
        neu = str(self.bilder / "b.png")
        os.rename(p, neu)
        self.assertEqual(self.gleiche_ab(), [])
        self.assertEqual([f[0] for f in bildtext.finde(["hallo"])], [neu])

    def test_geaendertes_wird_neu_gelesen(self):
        p = self.datei("a.png", "Hallo")
        self.assertEqual(self.gleiche_ab(), [])
        Path(p).write_bytes(b"anders")
        self.assertEqual(self.gleiche_ab(), [p])

    def test_fehlender_ordner_vergisst_nichts(self):
        self.datei("a.png", "Hallo")
        self.bilder.rename(self.heim / "weg")
        self.gleiche_ab(self.bilder)
        (self.heim / "weg").rename(self.bilder)
        self.assertEqual(self.gleiche_ab(), [])

    def test_absturz_wird_nicht_ewig_wiederholt(self):
        p = self.datei("a.png")
        self.assertEqual(self.gleiche_ab(), [p])
        d = bildtext.oeffne()
        d.execute("UPDATE bild SET versuche = ?", (bildtext.VERSUCHE,))
        d.close()
        self.assertEqual(self.gleiche_ab(), [])

    def test_ausnahmen(self):
        for n in ("a.png", "Privat/b.png", "Arzt/c.png", ".versteckt/d.png", ".e.png", "f.txt", "g.PDF"):
            self.datei(n)
        os.symlink(self.bilder / "a.png", self.bilder / "h.png")
        funde = bildtext.sammle([str(self.heim)], bildtext.ausgelassen("privat, Bilder/Arzt"))
        self.assertEqual({os.path.basename(p) for p in funde}, {"a.png", "g.PDF"})

    def test_beschaedigt_entsteht_neu(self):
        self.datei("a.png", "Hallo")
        (bildtext.ordner() / "texte.db").write_bytes(b"kaputt" * 1000)
        self.assertEqual(bildtext.finde(["hallo"]), [])
        self.assertEqual(len(self.gleiche_ab()), 1)

    def test_nur_fuer_mich_lesbar(self):
        self.datei("a.png", "Hallo")
        self.assertEqual(stat.S_IMODE(bildtext.ordner().stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((bildtext.ordner() / "texte.db").stat().st_mode), 0o600)

    def test_unsicheres_faellt_weg(self):
        kopf = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        zeilen = [("1", 96, "Rechnung"), ("1", 30, "Grashalm"), ("1", 90, "—="), ("2", 91, "Nr."), ("2", 60, "er"), ("2", 88, "4711")]
        tsv = kopf + "".join(f"5\t1\t1\t1\t{z}\t1\t0\t0\t9\t9\t{c}\t{w}\n" for z, c, w in zeilen)
        self.assertEqual(bildtext.aus_tsv(tsv), "Rechnung\nNr. 4711")

    @unittest.skipUnless(LESER, "Tesseract mit Deutsch fehlt")
    def test_liest_wirklich(self):
        from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
        with mock.patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            app = QGuiApplication.instance() or QGuiApplication([])     # noqa: F841
        for name, grund, schrift in (("hell.png", "white", "black"), ("dunkel.jpg", "#202020", "#dddddd"), ("durchsichtig.png", "transparent", "black")):
            b = QImage(900, 300, QImage.Format.Format_ARGB32)
            b.fill(QColor(grund))
            m = QPainter(b)
            m.setPen(QColor(schrift))
            m.setFont(QFont("DejaVu Sans", 24))
            m.drawText(40, 150, "Schlüssel liegt im Gartenhaus")
            m.end()
            b.save(str(self.bilder / name))
        self.datei("kaputt.png", inhalt=b"kein Bild")
        (self.bilder / "text.pdf").write_bytes(pdf("Mietvertrag vom Gartenhaus und mehr"))
        with mock.patch.object(bildtext, "orte", lambda _wo: [str(self.bilder)]):
            self.assertEqual(bildtext.lies(zuegig=True), 0)
        erwartet = {"hell.png", "dunkel.jpg", "durchsichtig.png"} | ({"text.pdf"} if shutil.which("pdftotext") else set())
        self.assertEqual({os.path.basename(f[0]) for f in bildtext.finde(["gartenhaus"])}, erwartet)
        self.assertEqual({os.path.basename(f[0]) for f in bildtext.finde(["schlussel"])}, {"hell.png", "dunkel.jpg", "durchsichtig.png"})
        s = bildtext.stand()
        self.assertEqual((s["gelesen"], s["unlesbar"], s["warten"]), (len(erwartet), 1, 0))

    def test_stand_ohne_verzeichnis(self):
        self.assertIsNone(bildtext.stand())
        self.assertEqual(bildtext.finde(["x"]), [])

    def test_gesperrte_datenbank_haelt_die_suche_nicht_auf(self):
        self.datei("a.png", "Hallo")
        d = sqlite3.connect(bildtext.ordner() / "texte.db", isolation_level=None)
        d.execute("BEGIN EXCLUSIVE")
        self.assertEqual(bildtext.finde(["hallo"]), [])
        d.execute("COMMIT")
        d.close()


class Wann(unittest.TestCase):
    """Wann die Oberfläche liest: nicht im Akkubetrieb, nicht beim Spielen."""

    def test_akku_und_spiel(self):
        from PyQt6.QtCore import QCoreApplication, QObject, pyqtSignal

        class Regeln(QObject):
            werteGeaendert = pyqtSignal()
            akkubetrieb = False
            werte = {"bildtext.an": True, "bildtext.wo": "ordner", "bildtext.ohne": "", "bildtext.akku": False}

            def __call__(self, k):
                return self.werte[k]

        class Spiel(QObject):
            geaendert = pyqtSignal()
            an = False

        class Kern(QObject):
            pass
        app = QCoreApplication.instance() or QCoreApplication([])     # noqa: F841
        k = Kern()
        k.regelung, k.spiel = Regeln(k), Spiel(k)
        w = bildtext.Wache(k)
        self.assertGreater(w.uhr.remainingTime(), 100_000)
        halt = mock.Mock()
        w.vorgang, w.halte = object(), halt
        k.regelung.akkubetrieb = True
        w.richte()
        halt.assert_called_once()
        w.vorgang = None
        self.assertFalse(w.darf())
        k.regelung.werteGeaendert.emit()
        self.assertGreater(w.uhr.remainingTime(), 100_000)      # solange der Akku speist, geschieht nichts
        k.regelung.akkubetrieb = False
        w.richte()
        self.assertLessEqual(w.uhr.remainingTime(), 70_000)     # am Ladekabel geht es bald weiter
        k.spiel.an = w.gewollt = True
        self.assertFalse(w.darf())
        k.spiel.an, k.regelung.akkubetrieb = False, True
        self.assertTrue(w.darf())       # „Jetzt lesen“ gilt auch ohne Ladekabel
        w.uhr.stop()


if __name__ == "__main__":
    unittest.main()
