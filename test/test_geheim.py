"""Geheimfächer: anlegen, öffnen, Passwort vergessen, hineinlegen, schließen. Braucht gocryptfs und /dev/fuse, sonst fallen die Proben aus."""
import errno
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import geheim, rettung  # noqa: E402

KANN = geheim.geht() and os.access("/dev/fuse", os.R_OK | os.W_OK)
SCHNELL = {"scryptn": 14}


class Ohne(unittest.TestCase):
    def test_fehler_in_einfachen_worten(self):
        self.assertEqual(geheim.grund(OSError(errno.ENOSPC, "No space left on device")), "Der Speicher ist voll")
        self.assertEqual(geheim.grund(OSError(errno.EXDEV, "Etwas anderes")), "Etwas anderes")

    def test_gleich_merkt_spaetere_aenderungen(self):
        """Auch wenn Größe und Zeit gleich bleiben und schon einmal verglichen wurde."""
        with tempfile.TemporaryDirectory() as t:
            for o in "ab":
                (Path(t) / o / "tief").mkdir(parents=True)
                (Path(t) / o / "tief/x.txt").write_text("eins")
            a, b = Path(t) / "a", Path(t) / "b"
            self.assertTrue(geheim.gleich(a, b))
            zeit = (a / "tief/x.txt").stat()
            (a / "tief/x.txt").write_text("zwei")
            os.utime(a / "tief/x.txt", ns=(zeit.st_atime_ns, zeit.st_mtime_ns))
            self.assertFalse(geheim.gleich(a, b))
            (a / "tief/x.txt").write_text("eins")
            (a / "neu.txt").write_text("")
            self.assertFalse(geheim.gleich(a, b))

    def test_mounts(self):
        t = "/home/a/x\\040y/daten /home/a/Geheimfächer/x\\040y fuse.gocryptfs rw 0 0\n/dev/sda1 / ext4 rw 0 0\n"
        self.assertEqual(geheim.mounts(t), {"/home/a/Geheimfächer/x y": "/home/a/x y/daten"})
        self.assertEqual(geheim.im_fach("/home/a/Geheimfächer/x y/z.txt", geheim.mounts(t)), "/home/a/Geheimfächer/x y")
        self.assertEqual(geheim.im_fach("/home/a/Geheimfächer/x yz", geheim.mounts(t)), "")

    def test_namen(self):
        for n in ("Tagebuch", "Opas Fotos, 2024", "ä"):
            self.assertTrue(geheim.gueltiger_name(n), n)
        for n in ("", " a", "a/b", ".x", "a\nb", "x.geheim", "x" * 61, None, 3):
            self.assertFalse(geheim.gueltiger_name(n), n)


@unittest.skipUnless(KANN, "gocryptfs oder /dev/fuse fehlt")
class Fach(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.heim = Path(t.name)
        for m in (mock.patch.dict(os.environ, {"HOME": t.name, "XDG_CONFIG_HOME": t.name + "/.config"}),):
            m.start()
            self.addCleanup(m.stop)
        self.addCleanup(lambda: geheim.schliesse_alle(trotzdem=True))
        self.zettel = rettung.neuer_schluessel()

    def neu(self, name="Opas Fotos, ä", **mehr):
        ort = geheim.lege_an(name, "altes wort -x", self.zettel, **SCHNELL, **mehr)
        return next(f for f in geheim.liste() if f["ort"] == ort)

    def test_rundreise(self):
        f = self.neu()
        self.assertTrue(f["zettel"] and f["da"] and not f["offen"])
        o = Path(geheim.oeffne(f, "altes wort -x"))
        self.assertEqual(geheim.finde(f["ort"])["offen"], str(o))
        (o / "brief.txt").write_text("streng geheim")
        geheim.schliesse(str(o))
        self.assertFalse(o.exists())
        for p in Path(f["ort"]).rglob("*"):
            if p.is_file():
                self.assertNotIn(b"streng geheim", p.read_bytes())
                self.assertNotIn("brief", p.name)
        o = Path(geheim.oeffne(f, "altes wort -x"))
        self.assertEqual((o / "brief.txt").read_text(), "streng geheim")

    def test_falsches_passwort_laesst_nichts_liegen(self):
        f = self.neu()
        with self.assertRaises(geheim.Falsch):
            geheim.oeffne(f, "falsch")
        self.assertFalse((geheim.heimat() / f["name"]).exists())
        self.assertFalse(geheim.mounts())

    def test_passwort_vergessen(self):
        f = self.neu()
        o = Path(geheim.oeffne(f, "altes wort -x"))
        (o / "a").write_text("1")
        geheim.schliesse(str(o))
        vorher = (Path(f["ort"]) / "daten/gocryptfs.conf").read_bytes()
        with self.assertRaises(geheim.Falsch):
            geheim.aendere_passwort(f["ort"], rettung.neuer_schluessel(), "neues wort", mit_zettel=True)
        self.assertEqual((Path(f["ort"]) / "daten/gocryptfs.conf").read_bytes(), vorher)
        geheim.aendere_passwort(f["ort"], self.zettel, "neues wort", mit_zettel=True)
        with self.assertRaises(geheim.Falsch):
            geheim.oeffne(f, "altes wort -x")
        o = Path(geheim.oeffne(f, "neues wort"))
        self.assertEqual((o / "a").read_text(), "1")
        geheim.schliesse(str(o))
        geheim.aendere_passwort(f["ort"], "neues wort", "drittes wort")     # der Zettel gilt weiter
        o = geheim.oeffne(f, self.zettel, mit_zettel=True)
        geheim.schliesse(o)
        self.assertEqual([p.name for p in Path(f["ort"]).iterdir() if p.name.startswith(".")], [])

    def test_neuer_zettel_entwertet_den_alten(self):
        f, neu = self.neu(), rettung.neuer_schluessel()
        with self.assertRaises(geheim.Falsch):
            geheim.mache_rettung(f["ort"], "falsch", neu)
        geheim.mache_rettung(f["ort"], "altes wort -x", neu)
        with self.assertRaises(geheim.Falsch):
            geheim.oeffne(f, self.zettel, mit_zettel=True)
        geheim.schliesse(geheim.oeffne(f, neu, mit_zettel=True))

    @unittest.skipIf(os.getuid() == 0, "root darf immer schreiben")
    def test_geschlossen_landet_nichts_daneben(self):
        f = self.neu()
        o = Path(geheim.oeffne(f, "altes wort -x"))
        subprocess.run([geheim.entmounter(), "-u", str(o)], check=True)     # wie beim Schließen von selbst
        with self.assertRaises(PermissionError):
            (o / "klartext.txt").write_text("x")
        geheim.raeume_alle()
        self.assertFalse(o.exists())

    def test_unverschluesseltes_wird_nicht_verdeckt(self):
        f = self.neu()
        o = geheim.heimat() / f["name"]
        o.mkdir()
        (o / "x").write_text("x")
        geheim.oeffne(f, "altes wort -x")
        self.assertEqual((Path(f["beiseite"]) / "x").read_text(), "x")
        self.assertEqual(list(o.iterdir()), [])

    def test_belegt(self):
        f = self.neu()
        o = Path(geheim.oeffne(f, "altes wort -x"))
        (o / "a").write_text("1")
        p = subprocess.Popen(["sleep", "60"], cwd=o)
        try:
            with self.assertRaises(geheim.Belegt) as g:
                geheim.schliesse(str(o))
            self.assertIn("sleep", g.exception.programme)
            self.assertTrue((o / "a").exists())
            self.assertEqual(geheim.schliesse_alle(), [f["name"]])
        finally:
            p.kill()
            p.wait()
        self.assertEqual(geheim.schliesse_alle(), [])

    def test_nur_wer_soll_schliesst_beim_sperren(self):
        a, b = self.neu("a"), self.neu("b")
        geheim.merke(a["ort"], beim_sperren=True)
        geheim.oeffne(a, "altes wort -x")
        geheim.oeffne(b, "altes wort -x")
        geheim.schliesse_alle(nur_sperren=True)
        self.assertEqual([bool(f["offen"]) for f in geheim.liste()], [False, True])

    def test_nurlesen_und_bastler(self):
        f = self.neu("fest", xchacha=True, klarnamen=True)
        self.assertIn("XChaCha20Poly1305", json.loads((Path(f["ort"]) / "daten/gocryptfs.conf").read_text())["FeatureFlags"])
        with self.assertRaises(OSError):
            (Path(geheim.oeffne({**f, "nurlesen": True}, "altes wort -x")) / "a").write_text("1")

    def test_wiedergefunden(self):
        f = self.neu()
        geheim.datei().unlink()         # wie auf einem neuen Rechner, nur die Fächer sind da
        self.assertEqual([g["ort"] for g in geheim.liste()], [f["ort"]])
        geheim.datei().write_text('{"faecher": [3, {"ort": "relativ", "name": "x"}, {"ort": "/x", "name": "a/b"}]}')
        self.assertEqual([g["ort"] for g in geheim.liste()], [f["ort"]])

    def test_doppelter_name(self):
        self.neu()
        with self.assertRaises(geheim.Fehler):
            self.neu()

    def test_hineinlegen(self):
        q = self.heim / "Fotos"
        (q / "tief/leer").mkdir(parents=True)
        (q / "tief/a.bin").write_bytes(os.urandom(3_000_000))
        (q / ".versteckt").write_text("")
        (q / "verweis").symlink_to("tief/a.bin")
        os.chmod(q / "tief/a.bin", 0o440)
        o = Path(geheim.oeffne(self.neu(), "altes wort -x"))
        stand = []
        neu, = geheim.lege_hinein([q], o, stand.append)
        self.assertEqual(stand[-1], 1)
        self.assertEqual(stand, sorted(stand))
        self.assertEqual((Path(neu) / "tief/a.bin").read_bytes(), (q / "tief/a.bin").read_bytes())
        self.assertEqual(os.readlink(Path(neu) / "verweis"), "tief/a.bin")
        self.assertTrue((Path(neu) / "tief/leer").is_dir())
        zweites, = geheim.lege_hinein([q], o)
        self.assertEqual(Path(zweites).name, "Fotos (2)")

    def test_abbruch_raeumt_auf(self):
        q = self.heim / "Fotos"
        q.mkdir()
        (q / "a.bin").write_bytes(os.urandom(5_000_000))
        o = Path(geheim.oeffne(self.neu(), "altes wort -x"))
        with self.assertRaises(geheim.Abbruch):
            geheim.lege_hinein([q], o, halt=lambda: True)
        self.assertEqual(list(o.iterdir()), [])
        self.assertTrue((q / "a.bin").exists())

    def test_voller_speicher(self):
        q = self.heim / "a.txt"
        q.write_text("wichtig")
        o = Path(geheim.oeffne(self.neu(), "altes wort -x"))
        with mock.patch("os.fsync", side_effect=OSError(errno.ENOSPC, "No space left on device")), self.assertRaises(geheim.Fehler) as f:
            geheim.lege_hinein([q], o)
        self.assertEqual(str(f.exception), "Der Speicher ist voll. Es wurde nichts verändert.")
        self.assertEqual(list(o.iterdir()), [])
        self.assertEqual(q.read_text(), "wichtig")

    def test_nicht_in_sich_selbst(self):
        o = Path(geheim.oeffne(self.neu(), "altes wort -x"))
        for p in (geheim.heimat(), self.heim, o):
            with self.assertRaises(geheim.Fehler):
                geheim.lege_hinein([p], o)


if __name__ == "__main__":
    unittest.main()
