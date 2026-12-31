"""Prüft das Lesen von .exe-Dateien, die Vorschläge und das Skript für Wine, ohne Bildschirm und ohne Wine."""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import system, windows, windowsdatei  # noqa: E402


def version(**werte):
    aus = b""
    for k, v in werte.items():
        schluessel, wert = k.encode("utf-16-le") + b"\0\0", v.encode("utf-16-le") + b"\0\0"
        s = struct.pack("<3H", 0, len(wert) // 2, 1) + schluessel
        s += b"\0" * (-len(s) % 4) + wert
        aus += s + b"\0" * (-len(s) % 4)
    return aus


def exe(maschine=0x8664, untersystem=2, netz=False, werte=None, manifest=b""):
    """Eine winzige, aber gültig aufgebaute .exe mit Versionsangaben. Sie enthält kein Programm."""
    adresse = 0x1000
    stuecke = [(16, version(**(werte or {}))), (24, manifest)]
    kopf = struct.pack("<12x2H", 0, len(stuecke))
    mitte, blaetter, daten = b"", b"", b""
    ab_mitte = 16 + 8 * len(stuecke)
    ab_blatt = ab_mitte + 48 * len(stuecke)
    ab_daten = ab_blatt + 16 * len(stuecke)
    for i, (art, roh) in enumerate(stuecke):
        kopf += struct.pack("<2I", art, 1 << 31 | ab_mitte + 48 * i)
        mitte += struct.pack("<12x2H2I", 0, 1, 1, 1 << 31 | ab_mitte + 48 * i + 24) + struct.pack("<12x2H2I", 0, 1, 1033, ab_blatt + 16 * i)
        blaetter += struct.pack("<4I", adresse + ab_daten + len(daten), len(roh), 0, 0)
        daten += roh + b"\0" * (-len(roh) % 4)
    res = kopf + mitte + blaetter + daten
    weit = maschine == 0x8664
    optional = bytearray(240 if weit else 224)
    struct.pack_into("<H", optional, 0, 0x20B if weit else 0x10B)
    struct.pack_into("<H", optional, 68, untersystem)
    tabellen = 112 if weit else 96
    struct.pack_into("<2I", optional, tabellen + 16, adresse, len(res))
    if netz:
        struct.pack_into("<2I", optional, tabellen + 14 * 8, 0x5000, 72)
    pe = b"PE\0\0" + struct.pack("<2H12x2H", maschine, 1, len(optional), 2) + bytes(optional)
    abschnitt = struct.pack("<8s4I16x", b".rsrc", len(res), adresse, len(res), 512)
    return (b"MZ".ljust(0x3C, b"\0") + struct.pack("<I", 0x40) + pe + abschnitt).ljust(512, b"\0") + res


class Datei(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)

    def lies(self, roh, name="probe.exe"):
        (self.o / name).write_bytes(roh)
        return windowsdatei.lies(self.o / name)

    def test_angaben(self):
        i = self.lies(exe(werte={"CompanyName": "Muster GmbH", "FileDescription": "Malprogramm", "ProductName": "Malen Setup"}))
        self.assertEqual((i["art"], i["bits"], i["produkt"], i["hersteller"], i["netz"], i["treiber"]), ("exe", 64, "Malen Setup", "Muster GmbH", False, False))
        self.assertEqual(windowsdatei.name(i), "Malen")
        self.assertFalse(i["einrichter"])

    def test_arten(self):
        self.assertEqual(self.lies(exe(0x14C))["bits"], 32)
        self.assertEqual(self.lies(exe(0xAA64))["bits"], "arm")
        self.assertTrue(self.lies(exe(netz=True))["netz"])
        self.assertTrue(self.lies(exe(untersystem=1))["treiber"])
        self.assertTrue(self.lies(exe(manifest=b'<assemblyIdentity name="Nullsoft.NSIS.exehead"/>'))["einrichter"])
        self.assertTrue(self.lies(exe(), "Spiel-Setup-1.2.exe")["einrichter"])
        self.assertEqual(self.lies(b"MZ" + b"\0" * 200)["art"], "dos")
        self.assertEqual(self.lies(b"#!/bin/sh\n")["art"], "kein")
        self.assertEqual(self.lies(b"")["art"], "kein")
        ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600
        self.assertEqual((self.lies(ole, "a.MSI")["art"], self.lies(ole, "brief.doc")["art"]), ("msi", "kein"))

    def test_kaputte_dateien(self):
        """Falsche Längen und Adressen dürfen weder abstürzen noch viel Speicher holen."""
        ganz = exe(werte={"ProductName": "Malen", "CompanyName": "Muster"}, manifest=b"x" * 40)
        for ab in range(0x3C, len(ganz), 3):
            for w in (b"\xff\xff\xff\xff", b"\0\0\0\0", b"\x01\0\0\x80"):
                self.lies(ganz[:ab] + w + ganz[ab + 4:])
        for n in range(0, len(ganz), 17):
            self.lies(ganz[:n])

    def test_verschachtelte_tabellen(self):
        """Tabellen, die 512-fach auf dieselbe Untertabelle zeigen, dürfen die Oberfläche nicht aufhalten."""
        roh = bytearray(exe().ljust(48 << 10, b"\0"))
        a, tief = 512, 1 << 31

        def tabelle(wo, eintraege):
            struct.pack_into("<12x2H", roh, a + wo, 0, len(eintraege))
            for i, (kennung, ziel) in enumerate(eintraege):
                struct.pack_into("<2I", roh, a + wo + 16 + 8 * i, kennung, ziel)
        tabelle(0, [((16, 24, 14, 3)[i % 4], tief | 0x1100) for i in range(512)])
        tabelle(0x1100, [(i, tief | 0x2200) for i in range(512)])
        tabelle(0x2200, [(1, 0x3300)] * 512)
        struct.pack_into("<2I", roh, a + 0x3300, 0x1000, 100)
        ab = time.process_time()
        self.assertEqual(self.lies(bytes(roh))["art"], "exe")
        self.assertLess(time.process_time() - ab, 1)
        with mock.patch.object(windowsdatei, "lies", side_effect=AssertionError("zu teuer für den Hauptfaden")):
            self.assertTrue(windows.ist_fertig_geladen(self.o / "probe.exe"))

    def test_namen_ohne_steuerzeichen(self):
        i = self.lies(exe(werte={"ProductName": "Gut\n\u202eexe.b\u00f6se" + "x" * 300}))
        self.assertLessEqual(len(i["produkt"]), 80)
        self.assertTrue(i["produkt"].isprintable())


class Vorschlaege(unittest.TestCase):
    def finde(self, datei, produkt=""):
        z = windows.linuxfassung({"produkt": produkt, "text": ""}, datei)
        return z and z["name"]

    def test_liste(self):
        for z in json.loads((WURZEL / "rastona/daten/windows.json").read_text("utf-8")):
            re.compile(z["muster"])
            self.assertTrue(z.get("text") or z.get("flathub"), z["name"])
            self.assertLessEqual(set(z), {"muster", "name", "da", "flathub", "netz", "web", "text", "geht"})
            self.assertFalse({"web", "netz"} <= set(z) or "flathub" in z and {"web", "netz"} & set(z), f"{z['name']}: nur ein Ziel")
            for ort in (z.get("web"), z.get("netz")):
                self.assertTrue(ort is None or ort.startswith("https://"), z["name"])
            if "flathub" in z:
                self.assertRegex(z["flathub"], r"^[A-Za-z]\w*(\.[\w-]+){2,}$")

    def test_treffer(self):
        for datei, name in (("Firefox Installer.exe", "Firefox"), ("ChromeSetup.exe", "Chrome"), ("vlc-3.0.21-win64.exe", "VLC"), ("DiscordSetup.exe", "Discord"), ("SteamSetup.exe", "Steam"),
                            ("7z2409-x64.exe", "Dateien"), ("npp.8.6.9.Installer.exe", None), ("OfficeSetup.exe", "Office"), ("RobloxPlayerInstaller.exe", "Sober"), ("ZoomInstallerFull.exe", "Zoom"),
                            ("ZoomIt.exe", None), ("Mein Spiel.exe", None), ("Screwdriver.exe", None), ("Opera_GX_Setup.exe", None), ("OperaSetup.exe", "Opera"), ("Phantom of the Opera.exe", None), ("deluge-2.1.1-win64-setup.exe", "Deluge"),
                            ("audacity-win-3.7.exe", "Audacity"), ("paint.net.5.1.install.x64.exe", "Pinta"), ("rufus-4.6.exe", "USB-Stick"), ("iTunes64Setup.exe", "iTunes"), ("ccsetup.exe", None),
                            ("PowerToysUserSetup-0.88-x64.exe", "Tasten"), ("imager_1.9.0.exe", "Raspberry Pi Imager"), ("jre-8u431-windows-x64.exe", "Java"), ("wireguard-installer.exe", "VPN"),
                            ("Marble Game.exe", None), ("Everything Is Fine.exe", None), ("Slacker.exe", None), ("Java-Kurs.exe", None), ("elsterformular.exe", "ELSTER"), ("Origin of Species.exe", None),
                            ("steampunk-tower.exe", None)):
            self.assertEqual(self.finde(datei), name, datei)
        self.assertEqual(self.finde("npp.8.6.9.Installer.exe", "Notepad++"), "Texteditor")


class Ablauf(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        m = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.o / "c"), "XDG_DATA_HOME": str(self.o / "d")})
        m.start()
        self.addCleanup(m.stop)

    def test_bereit(self):
        ja, nein = (lambda _b: "/usr/bin/wine"), (lambda _b: None)
        self.assertFalse(windows.bereit(64, nein, {32, 64}))
        self.assertTrue(windows.bereit(64, ja, {64}))
        self.assertFalse(windows.bereit(32, ja, {64}), "Debian ohne wine32")
        self.assertFalse(windows.bereit(0, ja, {32}), "Debian ohne wine64")
        self.assertTrue(windows.bereit(32, ja, set()), "selbst gebautes Wine")

    def test_wine_erkennen(self):
        for d in ("lib64/wine/x86_64-unix", "lib/wine/i386-windows"):
            (self.o / d).mkdir(parents=True)
        self.assertEqual(windows.kann((self.o / "lib64", self.o / "lib")), {64})
        (self.o / "lib/wine/i386-windows/ntdll.dll").touch()
        (self.o / "lib/wine/i386-unix").mkdir()
        self.assertEqual(windows.kann((self.o / "lib64", self.o / "lib")), {32, 64})

    def test_befehl(self):
        self.assertEqual(windows.startbefehl(Path("/tmp/a b/$(x).exe"), "exe"), ["wine", "/tmp/a b/$(x).exe"])
        self.assertEqual(windows.startbefehl(Path("/tmp/a b/x.msi"), "msi"), ["wine", "msiexec", "/i", "Z:\\tmp\\a b\\x.msi"])

    def test_umgebung(self):
        with mock.patch.dict(os.environ, {"WINEPREFIX": "/fremd", "PYTHONPATH": "/x", "QT_SCALE_FACTOR": "2"}):
            u = windows.umgebung()
        self.assertEqual(u["WINEPREFIX"], str(self.o / "d/rastona/windows"))
        self.assertFalse({"PYTHONPATH", "QT_SCALE_FACTOR"} & set(u))

    def test_vertraut(self):
        p = self.o / "a.exe"
        p.write_bytes(exe())
        v = windows.Vertraut()
        v.merke(v.kennung(p), "A")
        self.assertIn(v.kennung(p), windows.Vertraut().alle)
        p.write_bytes(exe() + b"!")
        self.assertNotIn(v.kennung(p), windows.Vertraut().alle)
        v.merke(v.kennung(p), "A")
        (self.o / "liesmich.txt").write_text("x")
        self.assertIn(v.kennung(p), v.alle)
        (self.o / "Version.DLL").write_bytes(b"x")
        self.assertNotIn(v.kennung(p), v.alle, "ein neuer Baustein daneben fragt wieder")
        v.datei.write_text('{"vertraut": [1]}')
        self.assertEqual(windows.Vertraut().alle, {})

    def test_neue_starter(self):
        o = windows.starterordner() / "Programs/Malen"
        o.mkdir(parents=True)
        (o / "Alt.desktop").write_text("[Desktop Entry]\nName=Alt\n")
        vorher = windows.starterliste()
        for n in ("Malen", "Uninstall Malen", "Malen Help"):
            (o / f"{n}.desktop").write_text(f"[Desktop Entry]\nName={n}\n")
        self.assertEqual([z["name"] for z in windows.neue_starter(vorher)], ["Malen"])

    def test_fertig_geladen(self):
        p = self.o / "Malen.EXE"
        p.write_bytes(b"")
        self.assertFalse(windows.ist_fertig_geladen(p), "leerer Platzhalter des Browsers")
        p.write_bytes(exe(werte={"ProductName": "Malen"}))
        self.assertTrue(windows.ist_fertig_geladen(p))
        self.assertFalse(windows.ist_fertig_geladen(p, time.time() + 999), "liegt schon länger da")
        (self.o / "Malen.EXE.part").touch()
        self.assertFalse(windows.ist_fertig_geladen(p))
        (self.o / "b.exe").write_text("kein Windows-Programm" * 50)
        self.assertFalse(windows.ist_fertig_geladen(self.o / "b.exe"))


class Hinweis(unittest.TestCase):
    def test_nach_dem_herunterladen(self):
        """Eine Meldung je fertiger Datei, keine für halbe und keine für alles andere."""
        from PyQt6.QtCore import QCoreApplication, QObject
        from rastona import downloads
        app = QCoreApplication.instance() or QCoreApplication([])
        self.assertIsNotNone(app)

        class Kern(QObject):
            an, gemeldet, gestartet = True, [], []

            def regelung(self, _k):
                return self.an

            def selbstmeldung(self, titel, text, knopf, tun, bild):
                self.gemeldet.append((text, tun))

            def starte_rastona(self, *a):
                self.gestartet.append(a)
        with tempfile.TemporaryDirectory() as o, mock.patch.object(downloads.GLib, "get_user_special_dir", return_value=o):
            k = Kern()
            d = downloads.Downloads(k)
            p = Path(o) / "Malen.exe"

            def ereignis(pfad):
                d.neu(None, downloads.Gio.File.new_for_path(str(pfad)), None, downloads.Gio.FileMonitorEvent.CREATED)
            p.write_bytes(b"")
            ereignis(p)
            d.sieh_nach()
            d.sieh_nach()
            self.assertEqual(k.gemeldet, [])
            p.write_bytes(exe())
            ereignis(p)
            ereignis(p)
            ereignis(Path(o) / "bild.png")
            d.sieh_nach()
            self.assertEqual(k.gemeldet, [], "noch nicht zweimal gleich groß")
            d.sieh_nach()
            ereignis(p)
            d.sieh_nach()
            d.sieh_nach()
            self.assertEqual(len(k.gemeldet), 1)
            self.assertFalse(d.uhr.isActive())
            k.gemeldet[0][1]()
            self.assertEqual(k.gestartet, [("windows", str(p))])
            k.an = False
            q = Path(o) / "Zwei.exe"
            q.write_bytes(exe())
            ereignis(q)
            self.assertEqual(d.wartet, {})


class Paket(unittest.TestCase):
    def test_skript(self):
        subprocess.run(["sh", "-n", str(WURZEL / "paket/windows-holen")], check=True)
        skript = (WURZEL / "paket/windows-holen").read_text("utf-8")
        for w in system.WERKZEUG.values():
            self.assertIn(f"hat {w}", skript)

    def test_zuordnung(self):
        starter = (WURZEL / "paket/rastona-windows.desktop").read_text("utf-8")
        arten = re.search(r"^MimeType=(.*);$", starter, re.M)[1].split(";")
        liste = (WURZEL / "paket/rastona-mimeapps.list").read_text("utf-8")
        for a in arten:
            self.assertIn(f"{a}=rastona-windows.desktop;", liste)

    def test_rechtefrage_nennt_das_skript(self):
        self.assertIn(f">{windows.HOLEN}<", (WURZEL / "paket/io.github.mcullmann.rastona.policy").read_text("utf-8"))

    def test_mono_passend_zu_wine(self):
        with tempfile.TemporaryDirectory() as o:
            self.assertEqual(windows.monodatei((o,)), "")
            datei = Path(o) / "i386-windows/appwiz.cpl"
            datei.parent.mkdir()
            datei.write_bytes(b"MZ\x01" + "wine-mono-8.1.0-x86.msi".encode("utf-16-le") + b"\0\0\x01")
            self.assertEqual(windows.monodatei((o,)), "wine-mono-8.1.0-x86.msi")


if __name__ == "__main__":
    unittest.main()
