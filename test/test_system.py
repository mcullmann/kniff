"""Prüft Erkennung der Distribution, Bausteinliste und Wege zu Programmen ohne Bildschirm."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from kniff import system  # noqa: E402


class Erkennung(unittest.TestCase):
    def test_abkoemmlinge(self):
        for text, f in (('ID=linuxmint\nID_LIKE="ubuntu debian"', "debian"), ("ID=ubuntu\nID_LIKE=debian", "debian"), ("ID=debian", "debian"), ("ID=fedora", "fedora"),
                        ('ID=nobara\nID_LIKE="rhel centos fedora"', "fedora"), ("ID=arch", "arch"), ("ID=cachyos\nID_LIKE=arch", "arch"), ("ID=manjaro\nID_LIKE=arch", "arch"),
                        ('ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"', "suse"), ('ID="opensuse-leap"\nID_LIKE="suse opensuse"', "suse"), ('ID="void"', "void"), ("ID=alpine", "alpine")):
            self.assertEqual(system.familie(system.lies_os(text), hat=lambda _b: None), f, text)

    def test_unbekannt(self):
        self.assertEqual(system.familie(system.lies_os("ID=fremd"), hat=lambda _b: None), "")
        self.assertEqual(system.familie(system.lies_os("ID=fremd"), hat=lambda b: b == "pacman" or None), "arch")


class Bausteine(unittest.TestCase):
    def test_tabelle(self):
        for z in (WURZEL / "kniff/daten/bausteine.txt").read_text("utf-8").splitlines():
            if z and not z.startswith("#"):
                self.assertEqual(len(z.split("|")), 3 + len(system.FAMILIEN), z)
        for b in system.bausteine():
            self.assertIn(b["rang"], ("muss", "gut"))

    def test_skript_liest_dasselbe(self):
        for f in system.FAMILIEN:
            aus = subprocess.run(["sh", str(WURZEL / "paket/bausteine"), f], capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(aus, list(dict.fromkeys(p for b in system.bausteine() for p in b["pakete"][f])))

    def test_debian_paket_nennt_alles(self):
        bau = (WURZEL / "paket/deb-bauen").read_text("utf-8")
        for b in system.bausteine():
            for p in b["pakete"]["debian"]:
                self.assertRegex(bau, rf"[ ,]{re.escape(p)}[ ,\n]")

    def test_fremdes_python(self):
        """Ein Modul, das da ist, aber nicht zum Python passt, ist kein fehlendes Paket."""
        with tempfile.TemporaryDirectory() as o:
            (Path(o) / "kniffprobe").mkdir()
            (Path(o) / "kniffprobe/__init__.py").write_text("")
            (Path(o) / "kniffprobe/kern.py").write_text("import kniffprobe.sip")
            sys.path.insert(0, o)
            try:
                self.assertIn("kniffprobe.sip", system.ladefehler("kniffprobe.kern"))
                self.assertEqual(system.ladefehler("kniffprobe.gibtsnicht"), "")
                self.assertEqual(system.ladefehler("kniffgibtsnicht"), "")
                self.assertFalse(system.vorhanden("py:kniffprobe.kern"))
                b = {"probe": "py:kniffprobe.kern", "rang": "muss"}
                self.assertIn("mit diesem Python", system.falsches_python([b]))
            finally:
                sys.path.remove(o)

    def test_befehl(self):
        b = [x for x in system.bausteine() if x["probe"] == "bef:picom"]
        self.assertEqual(system.befehl_fuer(b, "arch"), "sudo pacman -S --needed picom")
        self.assertEqual(system.befehl_fuer(b, ""), "")


class Wege(unittest.TestCase):
    def test_jede_familie(self):
        for f in system.FAMILIEN:
            for da in (None, "/usr/bin/x"):
                for w in system.wege(f, hat=lambda _b, da=da: da):
                    self.assertTrue(w["hilfe"], (f, w["id"]))
                    for k in ("befehl", "einrichten"):
                        if k in w:
                            self.assertTrue(w[k], (f, w["id"], k))
        self.assertNotIn("datei", [w["id"] for w in system.wege("arch")])

    def test_zeichen_gibt_es(self):
        bilder = (WURZEL / "kniff/bilder.py").read_text("utf-8")
        for w in json.loads((WURZEL / "kniff/daten/software.json").read_text("utf-8")):
            self.assertIn(f'    "{w["bild"]}":', bilder)

    def test_updates_zaehlen(self):
        z = system.zaehle_updates
        self.assertEqual(z("debian", 0, "Listing...\nvlc/noble 3.1 amd64 [upgradable from: 3.0]\n"), 1)
        self.assertEqual(z("fedora", 100, "\nvlc.x86_64      1:3.0.21-1.fc45     updates\nbash.x86_64  5.3-1.fc45  updates\nObsoleting packages\nalt.noarch 1 x\n"), 2)
        self.assertEqual(z("fedora", 0, ""), 0)
        self.assertIsNone(z("fedora", 1, "Fehler"))
        self.assertEqual(z("arch", 1, ""), 0)
        self.assertEqual(z("arch", 0, "vlc 3.0-1 -> 3.1-1\nfest 1-1 -> 2-1 [ignored]\n"), 1)
        self.assertEqual(z("suse", 0, "S | Repository | Name\n--+--+--\nv | oss | vlc | 1 | 2 | x86_64\n"), 1)
        self.assertEqual(z("alpine", 0, "Installed:   Available:\nvlc-3.0-r0  < 3.1-r0\n"), 1)


if __name__ == "__main__":
    unittest.main()
