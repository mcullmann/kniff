"""Prüft Kopieren, Verschieben, Löschen und Zurücknehmen an echten Dateien in einem Wegwerfordner."""
import os
import random
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gi.repository import Gio, GLib  # noqa: E402

from rastona import dateiarbeit as da  # noqa: E402


class Arbeit(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.o = Path(self.t.name)
        for p, text in (("a/eins.txt", "1"), ("a/tief/zwei.txt", "22"), ("a/tief/leer/.versteckt", ""), ("b/eins.txt", "alt"), ("ä ü%20#.txt", "u")):
            (self.o / p).parent.mkdir(parents=True, exist_ok=True)
            (self.o / p).write_text(text)
        os.symlink("gibt-es-nicht", self.o / "a/verweis")
        self.fragen = []

    def uri(self, p):
        return Gio.File.new_for_path(str(self.o / p)).get_uri()

    def tu(self, was, quellen, ziel=None, antwort="abbrechen", alle=False):
        def frage(a, d):
            self.fragen.append(d["art"])
            w = antwort(d) if callable(antwort) else antwort
            a.brich_ab() if w == "abbrechen" else a.antworte(w, alle)
        a = da.Auftrag(was, [self.uri(q) for q in quellen], self.uri(ziel) if ziel else None, frage=frage)
        a.start()
        a.join(20)
        self.assertFalse(a.is_alive(), "Der Auftrag hängt")
        return a

    def baum(self, p="."):
        w = self.o / p
        return {str(x.relative_to(w)): (os.readlink(x) if x.is_symlink() else x.read_text() if x.is_file() else None) for x in w.rglob("*")}

    def test_kopieren_behaelt_alles(self):
        vorher = self.baum("a")
        a = self.tu("kopieren", ["a", "ä ü%20#.txt"], "b")
        self.assertEqual((a.fehler, self.fragen), ("", []))
        self.assertEqual(self.baum("b/a"), vorher)
        self.assertEqual(self.baum("a"), vorher)
        self.assertEqual((self.o / "b/ä ü%20#.txt").read_text(), "u")
        self.assertEqual(a.geschafft, a.gesamt)

    def test_kopie_am_selben_ort(self):
        for name in ("eins (Kopie).txt", "eins (Kopie 2).txt"):
            self.tu("kopieren", ["a/eins.txt"], "a")
            self.assertEqual((self.o / "a" / name).read_text(), "1")

    def test_doppelter_name(self):
        for antwort, b, dazu in (("ueberspringen", "alt", None), ("beide", "alt", "1"), ("ersetzen", "1", "1")):
            self.tu("kopieren", ["a/eins.txt"], "b", antwort)
            self.assertEqual((self.o / "b/eins.txt").read_text(), b, antwort)
            zwei = self.o / "b/eins (2).txt"
            self.assertEqual(zwei.read_text() if zwei.exists() else None, dazu)
        self.assertEqual(self.fragen, ["doppelt"] * 3)
        self.assertEqual({p.name for p in (self.o / "b").iterdir()}, {"eins.txt", "eins (2).txt"}, "Es bleibt kein halber Rest")

    def test_ordner_zusammenfuehren_und_uebersprungenes_bleibt(self):
        (self.o / "b/a").mkdir()
        (self.o / "b/a/eins.txt").write_text("bleibt")
        self.tu("verschieben", ["a"], "b", lambda d: "ersetzen" if d["art"] == "ordner" else "ueberspringen")
        self.assertEqual((self.o / "b/a/eins.txt").read_text(), "bleibt")
        self.assertEqual((self.o / "a/eins.txt").read_text(), "1", "Übersprungenes darf beim Verschieben nicht verloren gehen")
        self.assertEqual((self.o / "b/a/tief/zwei.txt").read_text(), "22")
        self.assertFalse((self.o / "a/tief").exists())

    def test_abbruch_verliert_nichts(self):
        self.tu("verschieben", ["a/eins.txt"], "b", "abbrechen")
        self.assertEqual(((self.o / "a/eins.txt").read_text(), (self.o / "b/eins.txt").read_text()), ("1", "alt"))

    def test_nicht_in_sich_selbst(self):
        vorher = self.baum()
        for was in ("kopieren", "verschieben"):
            self.assertIn("in sich selbst", self.tu(was, ["a"], "a/tief").fehler)
            self.assertIn("in sich selbst", self.tu(was, ["a"], "a").fehler)
        self.assertEqual(self.baum(), vorher)

    def test_datei_ersetzt_keinen_ordner(self):
        (self.o / "b/tief").write_text("Datei")
        self.tu("kopieren", ["a/tief"], "b", "ersetzen")
        self.assertEqual((self.fragen, (self.o / "b/tief").read_text()), (["verschieden"], "Datei"))

    def test_verschieben_auf_anderes_laufwerk(self):
        if not os.path.isdir("/dev/shm") or os.stat("/dev/shm").st_dev == os.stat(self.o).st_dev:
            self.skipTest("kein zweites Laufwerk")
        with tempfile.TemporaryDirectory(dir="/dev/shm") as fern:
            vorher = self.baum("a")
            a = da.Auftrag("verschieben", [self.uri("a")], Gio.File.new_for_path(fern).get_uri())
            a.start()
            a.join(20)
            self.assertFalse((self.o / "a").exists())
            z = da.Zuruecknehmen(a.zurueck)
            z.start()
            z.join(20)
            self.assertEqual((z.fehler, self.baum("a"), os.listdir(fern)), ("", vorher, []))

    def test_verschieben_zuruecknehmen(self):
        vorher = self.baum()
        a = self.tu("verschieben", ["a/tief", "ä ü%20#.txt"], "b")
        self.assertNotEqual(self.baum(), vorher)
        z = da.Zuruecknehmen(a.zurueck)
        z.start()
        z.join(20)
        self.assertEqual((z.fehler, self.baum()), ("", vorher))

    def test_loeschen_folgt_keinem_verweis(self):
        os.symlink(self.o / "b", self.o / "a/zu-b")
        self.tu("loeschen", ["a"])
        self.assertFalse((self.o / "a").exists())
        self.assertEqual((self.o / "b/eins.txt").read_text(), "alt")

    def test_neuere_nehmen(self):
        for alter, soll in ((100, "alt"), (10**9 * 3, "neu")):
            q, z = self.o / f"q{alter}", self.o / f"z{alter}"
            q.mkdir(), z.mkdir()
            (q / "a").write_text("neu"), (z / "a").write_text("alt")
            os.utime(q / "a", (alter, alter))
            self.tu("kopieren", [f"q{alter}/a"], f"z{alter}", "neuere")
            self.assertEqual((z / "a").read_text(), soll)

    def test_fehler_in_klaren_worten(self):
        def fehler(text, k):
            return da.klartext(GLib.Error.new_literal(Gio.io_error_quark(), text, k))
        verboten = fehler("x", Gio.IOErrorEnum.PERMISSION_DENIED)
        self.assertIn("gehört jemand anderem", verboten)
        self.assertEqual(fehler(f"Unable to trash file /a: {os.strerror(13)}", Gio.IOErrorEnum.FAILED), verboten)
        self.assertEqual(fehler("Unbekanntes", Gio.IOErrorEnum.FAILED), "Unbekanntes")

    def test_namen(self):
        self.assertEqual(da.teile("Bild.tar.gz"), ("Bild", ".tar.gz"))
        self.assertEqual(da.teile(".bashrc"), (".bashrc", ""))
        for n in ("", " ", "a/b", "..", "ä" * 200):
            self.assertTrue(da.name_erlaubt(n), n)
        self.assertEqual(da.umbenennen(self.uri("a/eins.txt"), "tief")[1], "Diesen Namen gibt es hier schon.")
        neu, fehler = da.umbenennen(self.uri("a/eins.txt"), "Ü 100%.txt")
        self.assertEqual((fehler, Gio.File.new_for_uri(neu).get_path()), ("", str(self.o / "a/Ü 100%.txt")))


class Anzeige(unittest.TestCase):
    def liste(self):
        from rastona import dateien

        class Blick:
            fokus_ = -1
        l = dateien.Liste.__new__(dateien.Liste)
        dateien.QAbstractListModel.__init__(l)
        l.blick, l.zeilen, l.auswahl = Blick(), [], set()
        return l

    def test_liste_folgt_jedem_neuen_stand(self):
        """Eingefügte, entfernte und umsortierte Zeilen kommen richtig an, egal auf welchem Weg."""
        l, w = self.liste(), random.Random(7)
        for _ in range(200):
            soll = [{"uri": str(n)} for n in w.sample(range(40), w.randint(0, 40))]
            l.neu([dict(z) for z in soll])
            self.assertEqual(l.zeilen, soll)

    def test_zahlen_in_namen_sortieren_wie_menschen(self):
        from rastona import dateien
        self.assertEqual(sorted(["Bild 10", "bild 2", "Äpfel", "Birne", "1"], key=dateien.ordnung), ["1", "Äpfel", "bild 2", "Bild 10", "Birne"])

    def test_adressen_von_der_befehlszeile(self):
        from rastona import dateien
        with tempfile.TemporaryDirectory() as t:
            datei = Path(t) / "a b.txt"
            datei.touch()
            self.assertEqual(dateien.adressen([t, str(datei), "trash:///"]), ([Path(t).as_uri(), "trash:///"], [datei.as_uri()]))
            self.assertEqual(dateien.adressen(["--zeige", Path(t).as_uri()]), ([], [Path(t).as_uri()]))

    def test_uebernahme_achtet_die_eigene_wahl(self):
        from rastona import programme
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, XDG_CONFIG_HOME=t), mock.patch.object(programme, "oeffnet_ordner", return_value="nemo.desktop"):
            e = {"dateien": False, "leiste": ["firefox", "nemo"], "kacheln": None}
            self.assertTrue(programme.uebernimm_dateien(e, {"rastona-dateien": None}))
            self.assertEqual(e, {"dateien": True, "leiste": ["firefox", "rastona-dateien"], "kacheln": None})
            self.assertEqual(programme.zuordnung()[1].get_string("Default Applications", "inode/directory"), "rastona-dateien.desktop")
            programme.merke_standard("nemo.desktop", ["inode/directory"])
            e["dateien"] = False
            programme.uebernimm_dateien(e, {"rastona-dateien": None})
            self.assertEqual(programme.zuordnung()[1].get_string("Default Applications", "inode/directory"), "nemo.desktop")


if __name__ == "__main__":
    unittest.main()
