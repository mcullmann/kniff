"""Verschlüsselte Dateien zum Verschicken und das Deuten der Laufwerke. Echte Laufwerke fasst hier nichts an, siehe laufwerke_in_maschine."""
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import geheim, laufwerke, verschluesseln  # noqa: E402

P = "Grüne Bären „tanzen“ -4x"


def teil(pfad, art="part", fs=None, ort=None, label=None, **mehr):
    return {"path": pfad, "name": pfad.rsplit("/", 1)[-1], "type": art, "fstype": fs, "size": 10 ** 9, "label": label, "mountpoints": [ort], **mehr}


def platte(pfad, *teile, **mehr):
    return {**teil(pfad, "disk"), "children": list(teile), **mehr}


class Deuten(unittest.TestCase):
    def eins(self, k):
        return laufwerke.deute([k])[0]

    def test_systemplatte_ist_nie_waehlbar(self):
        for ort in ("/", "/home", "/boot/efi", "[SWAP]", "/srv/daten", "/mntfoo"):
            k = self.eins(platte("/dev/sda", teil("/dev/sda1", fs="ext4", ort=ort), rm=True, tran="usb"))
            self.assertTrue(k["system"] and not k["waehlbar"], ort)

    def test_stick(self):
        k = self.eins(platte("/dev/sdb", teil("/dev/sdb1", fs="vfat", ort="/media/kind/URLAUB", label="URLAUB"), tran="usb", vendor="SanDisk ", model="Ultra_Fit"))
        self.assertTrue(k["waehlbar"] and k["wechsel"])
        self.assertEqual((k["name"], k["inhalt"][0]["name"]), ("SanDisk Ultra Fit", "URLAUB"))

    def test_verbund_und_schreibschutz(self):
        self.assertFalse(self.eins(platte("/dev/sdb", teil("/dev/sdb1", fs="LVM2_member")))["waehlbar"])
        self.assertFalse(self.eins(platte("/dev/sdb", teil("/dev/md0", "raid1")))["waehlbar"])
        self.assertFalse(self.eins(platte("/dev/sdb", ro=True))["waehlbar"])

    def test_verschluesselt(self):
        innen = teil("/dev/mapper/x", "crypt", "ext4", "/media/kind/Fotos", "Fotos")
        s = self.eins(platte("/dev/sdb", teil("/dev/sdb1", fs="crypto_LUKS", children=[innen])))["schloesser"]
        self.assertEqual([(x["teil"], x["offen"], x["ort"], x["name"]) for x in s], [("/dev/sdb1", True, "/media/kind/Fotos", "Fotos")])
        self.assertEqual(self.eins(platte("/dev/sdb", teil("/dev/sdb1", fs="BitLocker")))["schloesser"][0]["art"], "BitLocker")


class Vertauscht(unittest.TestCase):
    """Zwischen Auswahl und Löschen darf niemand unbemerkt den Datenträger wechseln, auch nicht im Kartenleser ohne Seriennummern."""
    def setUp(self):
        l = importlib.machinery.SourceFileLoader("schloss", str(Path(__file__).resolve().parent.parent / "paket/laufwerk-schloss"))
        self.m = importlib.util.module_from_spec(importlib.util.spec_from_loader("schloss", l))
        l.exec_module(self.m)

    def test_kennung_ist_ueberall_dieselbe(self):
        k = platte("/dev/rastonax", teil("/dev/rastonax1", fs="vfat", uuid="A-1", children=[teil("/dev/mapper/x", "crypt", "ext4")]), ptuuid="p")
        self.assertEqual(laufwerke.kennung(k), self.m.kennung(k))
        zu = platte("/dev/rastonax", teil("/dev/rastonax1", fs="vfat", uuid="A-1"), ptuuid="p")
        self.assertEqual(self.m.kennung(k), self.m.kennung(zu))     # Öffnen und Schließen zählt nicht als Wechsel
        self.assertNotEqual(self.m.kennung(k), self.m.kennung(platte("/dev/rastonax", teil("/dev/rastonax1", fs="vfat", uuid="B-2"), ptuuid="p")))

    def test_anderes_medium_wird_abgelehnt(self):
        alt = platte("/dev/rastonax", teil("/dev/rastonax1", fs="vfat", uuid="A-1"), serial="", ro=False)
        neu = platte("/dev/rastonax", teil("/dev/rastonax1", fs="vfat", uuid="B-2"), serial="", ro=False)
        self.m.baum = lambda p: neu
        with self.assertRaisesRegex(self.m.Fehler, "nicht mehr dasselbe"):
            self.m.pruefe_ziel("/dev/rastonax", 10 ** 9, "", self.m.kennung(alt))


@unittest.skipUnless(shutil.which("7z") or shutil.which("7zz"), "7z fehlt")
class Verschicken(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        (self.o / "-Brief & $(x).txt").write_text("streng geheim")
        (self.o / "Fotos").mkdir()
        (self.o / "Fotos/ä.jpg").write_bytes(os.urandom(5000))
        self.was = [str(self.o / "-Brief & $(x).txt"), str(self.o / "Fotos")]

    def test_hin_und_zurueck(self):
        for art, p in (("7z", P), ("zip", "Baeren tanzen -4x")):
            z = verschluesseln.verpacke(self.was, p, art)
            self.assertNotIn(b"geheim", Path(z).read_bytes())
            self.assertEqual(Path(z).stat().st_mode & 0o777, 0o600)
            with self.assertRaises(geheim.Falsch):
                verschluesseln.packe_aus(z, "falsch")
            aus = Path(verschluesseln.packe_aus(z, p))
            self.assertEqual((aus / "-Brief & $(x).txt").read_text(), "streng geheim")
            self.assertEqual((aus / "Fotos/ä.jpg").read_bytes(), (self.o / "Fotos/ä.jpg").read_bytes())
        self.assertFalse([p for p in self.o.iterdir() if p.name.startswith(".")], "Reste liegen herum")

    def test_zip_ohne_umlaute(self):
        with self.assertRaisesRegex(geheim.Fehler, "ZIP"):
            verschluesseln.verpacke(self.was, P, "zip")

    def test_7z_verbirgt_die_namen(self):
        self.assertNotIn("Brief".encode("utf-16-le"), Path(verschluesseln.verpacke(self.was, P)).read_bytes())

    def test_sternchen_im_namen_sind_keine_platzhalter(self):
        for n in ("Liste*.txt", "Liste geheim.txt", "Was?.txt", "Was1.txt", "@Post.txt", "a[1].txt", "a1.txt"):
            (self.o / n).write_text(n)
        for art in ("7z", "zip"):
            for n in ("Liste*.txt", "Was?.txt", "@Post.txt", "a[1].txt"):
                z = verschluesseln.verpacke([str(self.o / n)], "Baeren tanzen", art)
                aus = Path(verschluesseln.packe_aus(z, "Baeren tanzen"))
                self.assertEqual([p.name for p in aus.iterdir()], [n], art)

    def test_ungewoehnliche_namen(self):
        for n in ("Zeile\nzwei.txt", "schräg\\strich", "„Zitat“ 😀.txt", "a\tb"):
            (self.o / n).write_text("x")
            self.assertTrue(Path(verschluesseln.verpacke([str(self.o / n)], P)).exists(), n)

    def test_fremdes_im_archiv_faellt_auf(self):
        echt = verschluesseln.inhalt
        self.addCleanup(setattr, verschluesseln, "inhalt", echt)
        verschluesseln.inhalt = lambda *a: echt(*a) | {"fremd.txt"}
        vorher = set(self.o.iterdir())
        with self.assertRaisesRegex(geheim.Fehler, "nicht genau"):
            verschluesseln.verpacke(self.was, P)
        self.assertEqual(set(self.o.iterdir()), vorher)

    def test_ersetzt_nichts(self):
        self.assertNotEqual(verschluesseln.verpacke(self.was, P), verschluesseln.verpacke(self.was, P))


if __name__ == "__main__":
    unittest.main()
