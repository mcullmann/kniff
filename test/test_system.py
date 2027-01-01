"""Prüft Erkennung der Distribution, Bausteinliste und Wege zu Programmen ohne Bildschirm."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import system  # noqa: E402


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
        for z in (WURZEL / "rastona/daten/bausteine.txt").read_text("utf-8").splitlines():
            if z and not z.startswith("#"):
                self.assertEqual(len(z.split("|")), 4 + len(system.FAMILIEN), z)
        for b in system.bausteine():
            self.assertIn(b["rang"], ("muss", "gut"))

    def test_skript_liest_dasselbe(self):
        for f in system.FAMILIEN:
            aus = subprocess.run(["sh", str(WURZEL / "paket/bausteine"), f], capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(aus, list(dict.fromkeys(p for b in system.bausteine() for p in b["pakete"][f])))

    def test_debian_paket_nennt_alles(self):
        """Nötiges steht fest in deb-bauen, alles Übrige übernimmt das Skript aus der Tabelle."""
        bau = (WURZEL / "paket/deb-bauen").read_text("utf-8")
        for b in system.bausteine():
            for p in b["pakete"]["debian"] if b["rang"] == "muss" else ():
                self.assertRegex(bau, rf"[ ,=]{re.escape(p)}[ ,\n]")
        self.assertIn('bausteine" debian gut', bau)

    def test_funktionen(self):
        """Jede Funktion bringt Pakete mit, nichts Nötiges ist abwählbar, und Abgewähltes fehlt in der Paketliste."""
        kennungen = {z["id"] for z in system.funktionen()}
        self.assertEqual(kennungen - {"updates"}, {b["funktion"] for b in system.bausteine()} - {"kern"})
        for b in system.bausteine():
            if b["funktion"] != "kern":
                self.assertEqual(b["rang"], "gut", b["probe"])
        for f in system.FAMILIEN:
            aus = subprocess.run(["sh", str(WURZEL / "paket/bausteine"), f], capture_output=True, text=True, check=True, env={**os.environ, "RASTONA_OHNE": " ".join(kennungen)}).stdout.split()
            self.assertEqual(aus, list(dict.fromkeys(p for b in system.bausteine() if b["funktion"] == "kern" for p in b["pakete"][f])))

    def test_assistent_empfiehlt_passend_zum_rechner(self):
        """Ein nachgemachtes df gibt den freien Platz vor."""
        skript = (WURZEL / "paket/assistent").read_text("utf-8").replace('hier=$(cd "$(dirname "$0")" && pwd)', f"hier={WURZEL}/paket")
        self.assertIn(f"hier={WURZEL}/paket", skript)
        zeilen = [[t.strip() for t in z.split("|")] for z in (WURZEL / "rastona/daten/funktionen.txt").read_text("utf-8").splitlines() if z and z[0] != "#"]
        for frei in (1, 1000):
            with self.subTest(frei=frei), tempfile.TemporaryDirectory() as o:
                (Path(o) / "assistent").write_text(skript, "utf-8")
                (Path(o) / "df").write_text(f"#!/bin/sh\necho Kopf\necho a 1 1 {frei * 1048576} 1% /\n")
                (Path(o) / "df").chmod(0o755)
                subprocess.run(["sh", f"{o}/assistent", "debian", f"{o}/aus", "--empfehlung"], check=True,
                               env={"PATH": f"{o}:{os.environ['PATH']}", "RASTONA_OHNE": "terminal", "RASTONA_DIKTAT": "whisper"})
                aus = (Path(o) / "aus").read_text().split()
                if frei > 1:        # auf Alpine läuft keine Spracherkennung, dort fehlt „diktat“ auch bei viel Platz
                    aus = [k for k in aus if k != "diktat"]
                self.assertEqual(aus, [z[0] for z in zeilen if int(z[6]) > frei])
                self.assertFalse((Path(o) / "aus.diktat").exists(), "die Empfehlung legt sich beim Modell nicht fest")

    def test_assistent_im_fenster(self):
        """Ein nachgemachtes zenity wählt alles an und dann eine Spracherkennung. Das Fenster hat eigenen Namen und eigenes Symbol."""
        for wahl in ("keins", "whisper"):
            with self.subTest(wahl=wahl), tempfile.TemporaryDirectory() as o:
                (Path(o) / "zenity").write_text(f"""#!/bin/sh
case " $* " in
    *" --version "*) echo 4.0.1 ;;
    *" --question "*) echo "Selbst auswählen"; exit 1 ;;
    *" --checklist "*) echo "$*" | grep -o 'terminal\\|diktat' | sort -u | tr '\\n' ' ' ;;
    *" --radiolist "*) echo {wahl}; echo "$*" > {o}/angebot
        test -s "${{XDG_DATA_DIRS%%:*}}/icons/hicolor/scalable/apps/rastona-einrichten.svg" && echo "$0" > {o}/fenster ;;
esac
""", "utf-8")
                (Path(o) / "zenity").chmod(0o755)
                # Ein Python, das nichts beantwortet: Dann gilt die ganze Liste der Modelle, auch auf Alpine.
                skript = (WURZEL / "paket/assistent").read_text("utf-8").replace('hier=$(cd "$(dirname "$0")" && pwd)', f"hier={WURZEL}/paket").replace("ls /lib/ld-musl-*", "false")
                (Path(o) / "assistent").write_text(skript.replace("/usr/bin/python3", "false"), "utf-8")
                subprocess.run(["sh", f"{o}/assistent", "debian", f"{o}/aus"], check=True, env={"PATH": f"{o}:{os.environ['PATH']}", "DISPLAY": ":99"})
                ohne = (Path(o) / "aus").read_text().split()
                self.assertNotIn("terminal", ohne)
                self.assertEqual("diktat" in ohne, wahl == "keins")
                self.assertEqual((Path(o) / "aus.diktat").exists(), wahl != "keins")
                self.assertIn("Gar keine Spracherkennung", (Path(o) / "angebot").read_text())
                self.assertIn("/rastona-einrichten\n", (Path(o) / "fenster").read_text())

    def test_diktatmodelle(self):
        """Der Assistent nimmt die erste Zeile, deren Grenze der Rechner erreicht; die letzte muss deshalb überall passen."""
        m = [[t.strip() for t in z.split("|")] for z in (WURZEL / "rastona/daten/diktatmodelle.txt").read_text("utf-8").splitlines() if z and z[0] != "#"]
        self.assertTrue(all(len(z) == 6 for z in m))
        grenzen = [int(z[5]) for z in m]
        self.assertEqual(grenzen, sorted(grenzen, reverse=True))
        self.assertEqual(grenzen[-1], 0)

    def umgelenkt(self, name, o, **ersatz):
        """Eine Kopie eines Skripts aus paket/, die unter o statt in den echten Ordnern des Systems schreibt."""
        s = (WURZEL / "paket" / name).read_text("utf-8")
        for ort in ("/etc/", "/usr/local/", "/var/"):
            s = s.replace(ort, f"{o}{ort}")
        for a, b in ersatz.items():
            self.assertIn(a, s)
            s = s.replace(a, b)
        z = Path(o) / "usr/share/rastona" / name
        z.parent.mkdir(parents=True, exist_ok=True)
        z.write_text(s, "utf-8")
        return z

    def test_auswahl_gilt_ausserhalb_des_pakets(self):
        """Die Starter abgewählter Funktionen verschwinden, Eigenes bleibt, und --weg hinterlässt nichts."""
        with tempfile.TemporaryDirectory() as o:
            s = self.umgelenkt("auswahl-merken", o)
            (s.parent / "rastona").mkdir()
            (s.parent / "rastona/daten").symlink_to(WURZEL / "rastona/daten")
            merke = lambda *was: subprocess.run(["sh", str(s), *was], check=True)       # noqa: E731
            starter, wahl = Path(o) / "usr/local/share/applications", Path(o) / "etc/rastona"
            starter.mkdir(parents=True)
            (starter / "rastona-backup.desktop").write_text("[Desktop Entry]\nName=Meins\n")
            merke("terminal ki backup updates", "whisper")
            merke()         # so ruft es jede neue Fassung auf
            self.assertEqual((wahl / "abgewaehlt").read_text().split(), ["terminal", "ki", "backup", "updates"])
            self.assertEqual((wahl / "diktatmodell").read_text().strip(), "whisper")
            self.assertIn("Hidden=true", (starter / "rastona-terminal.desktop").read_text())
            self.assertIn("Meins", (starter / "rastona-backup.desktop").read_text())
            merke("", "")
            self.assertEqual([d.name for d in starter.iterdir()], ["rastona-backup.desktop"])
            merke("terminal")
            merke("--weg")
            self.assertEqual([d.name for d in starter.iterdir()], ["rastona-backup.desktop"])
            self.assertFalse(wahl.exists())

    def test_paketquelle(self):
        """Ein- und Austragen; pacman.conf ist danach Zeichen für Zeichen wie vorher, und ein „aus“ bleibt gemerkt."""
        arten = {"debian": ("ID=debian", "apt-get", "etc/apt/sources.list.d/rastona.list"), "fedora": ("ID=fedora", "dnf", "etc/yum.repos.d/rastona.repo"),
                 "suse": ("ID=opensuse-leap\nID_LIKE='suse opensuse'", "zypper", "etc/zypp/repos.d/rastona.repo"), "arch": ("ID=arch", "pacman", "etc/pacman.d/rastona.conf")}
        for art, (kennung, verwaltung, ort) in arten.items():
            with self.subTest(art=art), tempfile.TemporaryDirectory() as o:
                befehle = Path(o) / "befehle"
                befehle.mkdir()
                for b in (verwaltung, "rpm", "pacman-key"):
                    (befehle / b).write_text("#!/bin/sh\n")
                    (befehle / b).chmod(0o755)
                (befehle / "gpg").write_text("#!/bin/sh\nprintf 'pub:x\\nfpr:::::::::AB12:\\npub:x\\nfpr:::::::::CD34:\\n'\n")
                (befehle / "gpg").chmod(0o755)
                (befehle / "pacman-key").write_text(f'#!/bin/sh\necho "$@" >> {o}/schluesselbund\n')
                q = self.umgelenkt("paketquelle", o, **{"PATH=/usr/sbin": f"PATH={befehle}:/usr/sbin"})
                self.umgelenkt("auswahl-merken", o)
                (q.parent / "rastona").mkdir()
                (q.parent / "rastona/daten").symlink_to(WURZEL / "rastona/daten")
                (Path(o) / "etc/pacman.d/gnupg").mkdir(parents=True)
                (Path(o) / "etc/os-release").write_text(kennung + "\n")
                conf = "[options]\nX = 1\n\n\n[core]\nInclude = /etc/pacman.d/mirrorlist\n\n"
                (Path(o) / "etc/pacman.conf").write_text(conf)
                tue = lambda was: subprocess.run(["sh", str(q), was], capture_output=True, env={k: w for k, w in os.environ.items() if k != "RASTONA_PAKETQUELLE"}).returncode       # noqa: E731,B023
                merk = Path(o) / "etc/rastona/abgewaehlt"
                self.assertEqual(tue("stand"), 3, "ohne Schlüssel gibt es die Quelle nicht")
                (q.parent / "paketquelle.asc").write_text("Schlüssel")
                self.assertEqual(tue("stand"), 1)
                self.assertEqual([tue("an"), tue("an"), tue("stand")], [0, 0, 0])
                self.assertIn("/pakete/", (Path(o) / ort).read_text())
                self.assertEqual((Path(o) / "etc/pacman.conf").read_text().count("Include = "), 2 if art == "arch" else 1)
                if art == "debian":
                    self.assertRegex((Path(o) / "etc/apt/preferences.d/rastona").read_text(), r"(?s)Package: \*\nPin: release o=Rastona\nPin-Priority: -1\n.*Package: rastona\n.*Pin-Priority: 500")
                orte = {"debian": "etc/apt/keyrings/rastona.asc", "fedora": "etc/pki/rpm-gpg/RPM-GPG-KEY-rastona", "suse": "etc/pki/rpm-gpg/RPM-GPG-KEY-rastona"}
                (q.parent / "paketquelle.asc").write_text("Neuer Schlüssel")
                self.assertEqual(tue("schluessel"), 0)
                if art == "arch":
                    self.assertEqual((Path(o) / "schluesselbund").read_text().splitlines()[-2:], ["--lsign-key AB12", "--lsign-key CD34"], "beim Wechsel zählen beide")
                else:
                    self.assertEqual((Path(o) / orte[art]).read_text(), "Neuer Schlüssel")
                self.assertEqual([tue("aus"), tue("stand")], [0, 1])
                self.assertEqual(tue("schluessel"), 0)
                self.assertEqual(tue("stand"), 1, "ein Update schaltet nichts wieder ein")
                self.assertEqual(merk.read_text().split(), ["updates"])
                self.assertEqual((Path(o) / "etc/pacman.conf").read_text(), conf)
                self.assertEqual(tue("an"), 0)
                self.assertFalse(merk.exists())
                self.assertEqual(tue("weg"), 0)
                self.assertEqual([d for d in (Path(o) / "etc").rglob("*rastona*")], [])

    def test_handbuch_nennt_jedes_paket(self):
        """docs/installation.md erklärt alles, was dazukommt, und seine Tabellen stimmen mit den Daten überein."""
        text = (WURZEL / "docs/installation.md").read_text("utf-8")
        for b in system.bausteine():
            for p in b["pakete"]["debian"]:
                self.assertIn(f"`{p}`", text)
        tabelle = subprocess.run([sys.executable, str(WURZEL / "paket/handbuchtabelle")], capture_output=True, text=True, check=True).stdout
        self.assertIn(tabelle, text, "Tabelle neu einsetzen: python3 paket/handbuchtabelle --einsetzen")

    def test_fremdes_python(self):
        """Ein Modul, das da ist, aber nicht zum Python passt, ist kein fehlendes Paket."""
        with tempfile.TemporaryDirectory() as o:
            (Path(o) / "rastonaprobe").mkdir()
            (Path(o) / "rastonaprobe/__init__.py").write_text("")
            (Path(o) / "rastonaprobe/kern.py").write_text("import rastonaprobe.sip")
            sys.path.insert(0, o)
            try:
                self.assertIn("rastonaprobe.sip", system.ladefehler("rastonaprobe.kern"))
                self.assertEqual(system.ladefehler("rastonaprobe.gibtsnicht"), "")
                self.assertEqual(system.ladefehler("rastonagibtsnicht"), "")
                self.assertFalse(system.vorhanden("py:rastonaprobe.kern"))
                b = {"probe": "py:rastonaprobe.kern", "rang": "muss"}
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
        bilder = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        for w in json.loads((WURZEL / "rastona/daten/software.json").read_text("utf-8")):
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


class Einrichten(unittest.TestCase):
    def test_shell_liest_das_skript_ganz_ein(self):
        """Ohne die Klammer verschluckte apt bei „wget … | sh -s -- --ja“ den Rest des Skripts, und das Einrichten brach mittendrin ab."""
        s = (WURZEL / "installieren").read_text("utf-8")
        self.assertRegex(s, r"(?m)^set -e\n\{ ")
        self.assertTrue(s.endswith("\nexit 0\n}\n"))

    def test_paketverwaltung_fragt_am_terminal(self):
        """Bei „wget … | sh“ ist die Eingabe das Skript selbst. Fragt die Paketverwaltung dort nach, bricht sie ab."""
        for nr, z in enumerate((WURZEL / "installieren").read_text("utf-8").splitlines(), 1):
            for ruf in re.findall(r"(\S+ )?mit_rechten (?:apt-get|dnf|zypper|pacman) [^;]*(?:install|remove|-S|-U|-R)\b", z):
                self.assertTrue(ruf == "mit_eingabe " or "</dev/null" in z, f"installieren:{nr}")


class Zustand(unittest.TestCase):
    """paket/zustand mit nachgemachten Programmen von Debian: Was war vor Rastona da, was kam dazu?"""
    LOG = """
Start-Date: 2026-12-20  10:00:00
Commandline: apt install vlc
Install: vlc:amd64 (3.0), libvlc5:amd64 (3.0, automatic)
End-Date: 2026-12-20  10:00:09

Start-Date: 2026-12-25  10:00:00
Commandline: apt-get install -y /tmp/x/rastona_0.83.0_all.deb nemo-python
Install: rastona:amd64 (0.83.0), openbox:amd64 (3.6, automatic), ffmpeg:amd64 (6.1, automatic), nemo-python:amd64 (6.0)
Remove: python-nemo:amd64 (6.4), nemo-emblems:amd64 (6.4)
End-Date: 2026-12-25  10:01:00

Start-Date: 2026-12-26  10:00:00
Commandline: apt-get install -y -q -o DPkg::Lock::Timeout=300 kdeconnect sshfs
Install: kdeconnect:amd64 (23), libqt5:amd64 (5, automatic)
End-Date: 2026-12-26  10:00:09

Start-Date: 2026-12-27  10:00:00
Commandline: apt install sl
Install: sl:amd64 (5)
End-Date: 2026-12-27  10:00:09
"""

    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        s = (WURZEL / "paket/zustand").read_text("utf-8")
        for a, b in (("PATH=/usr/sbin", f"PATH={self.o}/bin:/usr/sbin"), ("/var/", f"{self.o}/var/"), ("/etc/os-release", f"{self.o}/os-release"),
                     ("/usr/share/", f"{self.o}/usr/share/")):
            self.assertIn(a, s)
            s = s.replace(a, b)
        self.skript = self.o / "zustand"
        self.skript.write_text(s, "utf-8")
        for d in ("bin", "var/lib", "var/log/apt"):
            (self.o / d).mkdir(parents=True)
        (self.o / "os-release").write_text("ID=linuxmint\nID_LIKE='ubuntu debian'\n")
        for name, inhalt in (("dpkg", 'case $1 in --print-architecture) echo amd64 ;; esac'), ("apt-get", ""),
                             ("dpkg-query", f'sed "s/^/installed /; s/$/:amd64/" {self.o}/da'), ("apt-mark", f'[ "$1" = showmanual ] && cat {self.o}/hand; echo "$@" >> {self.o}/vermerke')):
            (self.o / "bin" / name).write_text(f"#!/bin/sh\n{inhalt}\n")
            (self.o / "bin" / name).chmod(0o755)

    def pakete(self, da, hand):
        for n, w in (("da", da), ("hand", hand)):
            (self.o / n).write_text("".join(f"{p}\n" for p in sorted(w.split())))

    def ruf(self, *a):
        return subprocess.run(["sh", str(self.skript), *a], capture_output=True, text=True, check=True).stdout.split()

    def liste(self, name):
        return (self.o / "var/lib/rastona-vorher" / name).read_text().split()

    def test_aufzeichnung(self):
        self.pakete("bash vlc python-nemo", "bash vlc")
        self.ruf("merken")
        self.pakete("bash vlc rastona openbox nemo-python", "bash vlc rastona nemo-python")
        self.ruf("gebracht")
        self.assertEqual(self.liste("pakete"), ["bash", "python-nemo", "vlc"])
        self.assertEqual(self.liste("geholt"), ["nemo-python", "openbox", "rastona"])
        self.assertEqual(self.liste("verlangt"), ["nemo-python", "rastona"])
        self.assertEqual(self.liste("gewichen"), ["python-nemo"])
        self.assertEqual(self.ruf("liste"), ["nemo-python", "openbox"])
        # Ein zweites Einrichten hält nichts für „vorher da“, was mit dem ersten kam.
        (self.o / "usr/share/rastona/rastona").mkdir(parents=True)
        self.ruf("merken")
        self.ruf("gebracht")
        self.assertEqual(self.liste("pakete"), ["bash", "python-nemo", "vlc"])

    def test_holen_merkt_sich_und_gibt_den_rueckgabewert_weiter(self):
        self.pakete("bash", "bash")
        self.ruf("merken")
        self.ruf("gebracht")
        r = subprocess.run(["sh", str(self.skript), "holen", "sh", "-c", f"echo restic >> {self.o}/da; echo fortschritt 5; exit 4"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (4, "fortschritt 5\n"))
        self.assertEqual(self.liste("geholt"), ["restic"])

    def test_aus_dem_protokoll(self):
        """Rechner mit einer Fassung ohne Aufzeichnung: Selbst Eingerichtetes zählt nicht zu Rastona."""
        (self.o / "var/log/apt/history.log").write_text(self.LOG)
        (self.o / "usr/share/rastona/rastona").mkdir(parents=True)
        self.pakete("bash vlc libvlc5 rastona openbox ffmpeg nemo-python kdeconnect libqt5 sl", "bash vlc rastona ffmpeg nemo-python kdeconnect sl")
        self.ruf("merken")
        self.assertEqual(self.liste("pakete"), ["bash", "libvlc5", "vlc"])
        self.assertEqual(self.liste("geholt"), ["ffmpeg", "kdeconnect", "libqt5", "nemo-python", "openbox", "rastona"])
        self.assertEqual(self.liste("verlangt"), ["kdeconnect", "nemo-python", "rastona"])      # ffmpeg kam als Zubehör; wer es danach selbst verlangt, behält es
        self.assertEqual(self.liste("gewichen"), ["nemo-emblems", "python-nemo"])

    def test_ohne_protokoll_wird_nichts_geraten(self):
        (self.o / "usr/share/rastona/rastona").mkdir(parents=True)
        self.pakete("bash rastona openbox", "bash rastona")
        self.ruf("merken")
        self.assertFalse((self.o / "var/lib/rastona-vorher/pakete").exists())

    def test_helfer_laufen_darueber(self):
        for n in ("handy-holen", "handybild-holen", "windows-holen", "backup-holen"):
            self.assertIn('exec sh /usr/share/rastona/zustand holen sh "$0" "$@"', (WURZEL / "paket" / n).read_text("utf-8"), n)


if __name__ == "__main__":
    unittest.main()
