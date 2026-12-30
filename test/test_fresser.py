"""Prüft Messen, Kachelbild und Schutzregeln von „Fresser“ ohne Bildschirm."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import messen  # noqa: E402


class Kacheln(unittest.TestCase):
    def test_flaechen_stimmen_und_fuellen_alles(self):
        werte = [600, 300, 120, 60, 60, 24, 12, 1]
        for b, h in ((800, 500), (120, 900), (33, 33)):
            aus = messen.kacheln(werte, 10, 20, b, h)
            for w, (x, y, kb, kh) in zip(werte, aus):
                self.assertAlmostEqual(kb * kh / (b * h), w / sum(werte), places=6)
                self.assertTrue(x >= 10 - 1e-6 and y >= 20 - 1e-6 and x + kb <= 10 + b + 1e-6 and y + kh <= 20 + h + 1e-6)
            for i, (x, y, kb, kh) in enumerate(aus):
                for x2, y2, b2, h2 in aus[i + 1:]:
                    self.assertFalse(x + kb > x2 + 1e-6 and x2 + b2 > x + 1e-6 and y + kh > y2 + 1e-6 and y2 + h2 > y + 1e-6, "Kacheln überlappen")

    def test_eher_quadratisch_als_streifen(self):
        aus = messen.kacheln([1] * 12, 0, 0, 400, 300)
        self.assertLess(max(max(b / h, h / b) for _, _, b, h in aus), 2)

    def test_raender(self):
        self.assertEqual(messen.kacheln([], 0, 0, 10, 10), [])
        self.assertEqual(messen.kacheln([5], 0, 0, 0, 10), [(0, 0, 0, 0)])

    def test_ruhige_ordnung(self):
        self.assertEqual(messen.ruhig_geordnet({"a": 100, "b": 105}, ["a", "b"]), ["a", "b"], "kleine Schwankung tauscht nichts")
        self.assertEqual(messen.ruhig_geordnet({"a": 100, "b": 200}, ["a", "b"]), ["b", "a"])
        self.assertEqual(messen.ruhig_geordnet({"b": 5, "neu": 50}, ["a", "b"]), ["neu", "b"])


class Platte(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name).resolve()

    def lege(self, pfad, bytes_):
        p = self.ort / pfad
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as f:
            os.posix_fallocate(f.fileno(), 0, bytes_)
        return p

    def test_wie_du(self):
        for i in range(30):
            self.lege(f"a/{i % 3}/{i}.jpg", 10_000 * (i + 1))
        gross = self.lege("b/film.mkv", 3_000_000)
        os.link(gross, self.ort / "b/nochmal.mkv")
        os.symlink("/usr", self.ort / "b/verweis")
        with open(self.ort / "loch.img", "wb") as f:        # belegt nichts, ist aber lang
            f.truncate(50_000_000)
        m = messen.Messung(self.ort).lies()
        lauf = subprocess.run(["du", "-s", "--block-size=1", str(self.ort)], capture_output=True, text=True)
        if lauf.returncode:
            self.skipTest("dieses du kennt --block-size nicht (BusyBox)")
        du = int(lauf.stdout.split()[0])
        eigen = os.stat(self.ort).st_blocks * 512           # du zählt den Startordner selbst mit
        self.assertEqual(m.wurzel.groesse, du - eigen)
        self.assertTrue(m.fertig)
        namen = {k.name: k for k in m.wurzel.kinder}
        self.assertEqual((namen["a"].art, namen["b"].art), ("bild", "film"))
        self.assertGreater(m.wurzel.laenge, 50_000_000)

    def test_kleinkram_geht_nicht_verloren(self):
        self.lege("gross.iso", 40_000_000)
        for i in range(200):
            self.lege(f"klein/{i}.txt", 4096)
        m = messen.Messung(self.ort).lies()
        for k in (m.wurzel, *m.wurzel.kinder):
            if k.ordner:
                self.assertEqual(k.anzahl, sum(x.anzahl for x in k.kinder) + k.rest[2])
                self.assertLessEqual(sum(x.groesse for x in k.kinder) + k.rest[0], k.groesse)
        self.assertEqual(m.wurzel.anzahl, 201)

    def test_vorschlaege(self):
        self.lege(".cache/mozilla/x", 30_000_000)
        self.lege(".local/share/Trash/files/alt.iso", 70_000_000)
        self.lege("Filme/film.mkv", 90_000_000)
        self.lege("Filme/kurz.mkv", 1_000_000)
        m = messen.Messung(self.ort, heim=self.ort).lies()
        self.assertEqual([(k.name, k.grund) for k in m.vorschlaege()], [("film.mkv", ""), ("Trash", "korb"), ("mozilla", "zwischen")], "der Papierkorb zählt nur einmal")

    def test_wegnehmen_und_zuruecklegen(self):
        self.lege("a/b/film.mkv", 60_000_000)
        self.lege("a/c.txt", 2_000_000)
        m = messen.Messung(self.ort).lies()
        vorher = m.wurzel.groesse, m.wurzel.anzahl
        film = m.wurzel.kinder[0].kinder[-1].kinder[0]
        self.assertEqual(film.pfad(), str(self.ort / "a/b/film.mkv"))
        m.nimm_weg(film)
        self.assertEqual((m.wurzel.groesse, m.wurzel.anzahl), (vorher[0] - film.groesse, vorher[1] - 1))
        self.assertEqual(m.vorschlaege(), [])
        m.lege_zurueck(film)
        self.assertEqual((m.wurzel.groesse, m.wurzel.anzahl), vorher)
        self.assertEqual(m.vorschlaege(), [film])

    def test_seltsame_namen_und_gesperrtes(self):
        with open(os.fsencode(self.ort) + b"/kaputt\xff.txt", "wb") as f:
            f.write(b"x" * 9000)
        m = messen.Messung(self.ort).lies()
        k = m.wurzel.kinder[0]
        self.assertTrue(os.path.exists(k.pfad()))
        messen.zeigbar(k.name).encode("utf-8")
        with mock.patch("os.scandir", side_effect=PermissionError):
            self.assertEqual(messen.Messung(self.ort).lies().gesperrt, 1)

    def test_tiefe_ordner(self):
        p = "/".join(["x"] * 1500)
        jetzt = os.getcwd()
        try:
            os.chdir(self.ort)
            for _ in range(1500):
                os.mkdir("x")
                os.chdir("x")
        finally:
            os.chdir(jetzt)
        m = messen.Messung(self.ort).lies()       # zu lange Pfade dürfen fehlen, abstürzen darf nichts
        self.assertTrue(m.fertig and len(p) > 0)
        subprocess.run(["rm", "-rf", str(self.ort / "x")], check=True)

    def test_ueberblick_fuer_das_widget(self):
        for i in range(20):
            self.lege(f"ordner{i:02}/x", 1_000_000 + i * 100_000)
        a = messen.ueberblick(str(self.ort), zahl=5)
        self.assertEqual([z["name"] for z in a["liste"]], [f"ordner{i}" for i in (19, 18, 17, 16, 15)])
        self.assertAlmostEqual(a["summe"], a["rest"] + sum(z["wert"] for z in a["liste"]))


class Laufwerke(unittest.TestCase):
    BTRFS = """22 1 0:30 /@ / rw - btrfs /dev/sda2 rw
23 22 0:30 /@home /home rw - btrfs /dev/sda2 rw
24 22 0:5 / /proc rw - proc proc rw
25 22 8:17 / /media/mit\\040Leerzeichen rw - ext4 /dev/sdb1 rw"""
    EXT4 = """22 1 8:2 / / rw - ext4 /dev/sda2 rw
26 22 8:2 /srv/daten /mnt/nochmal rw - ext4 /dev/sda2 rw
27 22 8:2 /srv/daten /srv/daten rw - ext4 /dev/sda2 rw"""

    def test_grenzen(self):
        p = messen.einhaengungen(self.BTRFS)
        self.assertFalse(messen.fremd("/home", "/", p), "/home liegt bei Btrfs auf demselben Laufwerk")
        self.assertTrue(messen.fremd("/proc", "/", p))
        self.assertTrue(messen.fremd("/media/mit Leerzeichen", "/", p))
        p = messen.einhaengungen(self.EXT4)
        self.assertTrue(messen.fremd("/mnt/nochmal", "/", p), "derselbe Ordner zählt nur an seinem eigentlichen Platz")
        self.assertFalse(messen.fremd("/srv/daten", "/", p))
        self.assertEqual(messen.heimat("/srv/daten/x/y", p), "/srv/daten")


class Schutz(unittest.TestCase):
    def test_was_bleibt(self):
        punkte = {"/": ("8:2", "/"), "/home": ("8:3", "/"), "/media/ich/Stick": ("8:17", "/")}

        def g(p):
            return messen.gesperrt(p, ordner=["/home/ich/Dokumente", "/home/ich"], heim="/home/ich", punkte=punkte)
        for p in ("/", "/home", "/home/ich", "/usr", "/usr/share/x", "/etc/fstab", "/var/lib/dpkg", "/boot", "/home/andere/x", "/home/ich/Dokumente", "/home/ich/Dokumente/..", "/home/ich/.config",
                  "/home/ich/.local/share", "/home/ich/.cache", "/home/ich/.ssh", "/home/ich/.local/share/Trash/files/x", "/media", "/media/ich", "/media/ich/Stick", "/opt/x", "/tmp/x"):
            self.assertTrue(g(p), p)
        for p in ("/home/ich/Dokumente/alt.pdf", "/home/ich/Filme", "/home/ich/.cache/mozilla", "/home/ich/Projekt/node_modules", "/media/ich/Stick/alt.iso"):
            self.assertEqual(g(p), "", p)


    def test_schluessel_und_papierkorb(self):
        def g(p):
            return messen.gesperrt(p, heim="/home/ich", punkte={"/": ("8:2", "/"), "/media/ich/Stick": ("8:17", "/")})
        for p in (".ssh/id_ed25519", ".gnupg/private-keys-v1.d", ".password-store", ".password-store/bank.gpg", ".local/share/keyrings", ".local/share/keyrings/login.keyring"):
            self.assertIn("Schlüssel", g("/home/ich/" + p), p)
        for p in ("/media/ich/Stick/.Trash-1000", "/media/ich/Stick/.Trash-1000/files/x", "/media/ich/Stick/.Trash/1000", "/home/ich/.local/share/Trash"):
            self.assertIn("Papierkorb", g(p), p)
        for p in (".config/dconf", ".bashrc", ".mozilla/firefox"):
            self.assertTrue(g("/home/ich/" + p), p)
        self.assertEqual(g("/media/ich/Stick/.Trashcan"), "")
        self.assertEqual(messen.entbehrlich(".Trash-1000", "Stick", "/media/ich/Stick/.Trash-1000", "/home/ich"), "korb")

    def test_warnung(self):
        for p in (".config/google-chrome/Default", ".mozilla/firefox/x.default", ".thunderbird/x", ".var/app/org.mozilla.firefox", "snap/firefox/common"):
            self.assertIn("Lesezeichen", messen.warnung("/home/ich/" + p, "/home/ich"), p)
        for p in (".var/app/org.gimp.GIMP", ".local/share/Steam", ".config/gimp"):
            self.assertIn("von vorn", messen.warnung("/home/ich/" + p, "/home/ich"), p)
        for p in ("Filme/x", ".cache/mozilla", "Projekt/.config/x"):
            self.assertEqual(messen.warnung("/home/ich/" + p, "/home/ich"), "", p)

    def test_verweise_umgehen_den_schutz_nicht(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            heim, platte = t / "ich", t / "platte"
            for p in (heim / ".config/x", heim / ".ssh", heim / "Filme", platte / "mein/Dokumente/a", platte / "einstellungen"):
                p.mkdir(parents=True)
            (heim / "Dokumente").symlink_to(platte / "mein/Dokumente")
            (heim / ".local").symlink_to(platte / "einstellungen")
            (t / "weg").symlink_to(heim)

            def g(p):
                return messen.gesperrt(p, ordner=[str(heim / "Dokumente")], heim=str(heim), punkte={})
            for p in (t / "weg/.config", t / "weg/.ssh", t / "weg/Dokumente", heim / "Dokumente", platte / "mein/Dokumente", platte / "mein", platte / "einstellungen", platte):
                self.assertTrue(g(p), p)
                self.assertNotIn("gehört zum System", g(p), p)
            self.assertEqual(g(t / "weg/Filme"), "")
            self.assertEqual(messen.gesperrt(t / "weg/Filme", heim=str(t / "weg"), punkte={}), "", "das Heim selbst ist ein Verweis")

    def test_weggeworfenes_zaehlt_nicht_als_unlesbar(self):
        with tempfile.TemporaryDirectory() as t:
            m = messen.Messung(t)
            m.ordner(m.wurzel, t + "/fort", {}, set(), "/", {})
            self.assertEqual(m.gesperrt, 0)


class Zurueckholen(unittest.TestCase):
    def test_namen_die_kein_text_sind(self):
        from unittest import mock

        from rastona import dateiarbeit
        for text, roh in ((r"/t/b\xff\x0a<b>x", b"/t/b\xff\n<b>x"), (r"/t/Gr\xc3\xb6\xc3\x9fe", "/t/Größe".encode()), (r"/t/a\x5cx41 b", b"/t/a\\x41 b"), (None, b"")):
            i = mock.Mock(**{"get_attribute_as_string.return_value": text})
            self.assertEqual(dateiarbeit.alter_platz(i), os.fsdecode(roh))

    def test_zuruecknehmen_ohne_gvfs(self):
        """In einem eigenen Vorgang, weil GIO sich beim ersten Zugriff festlegt."""
        with tempfile.TemporaryDirectory(dir=Path.home()) as t:
            code = """if 1:
                import os, sys
                from rastona import dateiarbeit as d
                t = os.fsencode(sys.argv[1])
                for roh in (b"b\\xff %41<b>x", "Größe".encode(), b"ordner"):
                    p = os.path.join(t, roh)
                    if roh == b"ordner":
                        os.mkdir(p)
                        open(p + b"/x", "w").close()
                    else:
                        open(p, "wb").write(roh)
                    a = d.Auftrag("papierkorb", [d.Gio.File.new_for_path(os.fsdecode(p))])
                    a.run()
                    assert a.zurueck and not os.path.lexists(p), a.fehler
                    fehler = []
                    b = d.Zuruecknehmen(a.zurueck, frage=lambda a, w: (fehler.append(w), a.antworte("nein")))
                    b.run()
                    assert os.path.lexists(p) and not fehler and not b.fehler, (fehler, b.fehler)
                korb = os.path.join(os.environ["XDG_DATA_HOME"], "Trash")
                assert os.listdir(korb + "/files") == os.listdir(korb + "/info") == []
            """
            wurzel = str(Path(__file__).resolve().parent.parent)
            r = subprocess.run([sys.executable, "-c", code, t], cwd=wurzel, env={**os.environ, "GIO_USE_VFS": "local", "XDG_DATA_HOME": t + "/daten"}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_ausgetauscht_wird_nicht_weggeworfen(self):
        from rastona import fresser
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a"
            p.mkdir()
            (p / "x").write_bytes(b"x" * 9000)
            m = messen.Messung(t).lies()
            k = next(k for k in m.wurzel.kinder)
            p.rename(Path(t) / "b")
            p.mkdir()
            probleme = []

            def frage(a, daten):
                probleme.append(daten["text"])
                a.antworte("nein")
            a = fresser.Wegwerfen({k.pfad(): k}, frage=frage)
            a.run()
            self.assertTrue(p.exists())
            self.assertEqual(a.zurueck, [])
            self.assertIn("inzwischen etwas anderes", probleme[0])

    def test_belegter_platz_wird_genannt(self):
        from rastona import dateiarbeit
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "korb").mkdir()
            (Path(t) / "korb/profil").write_text("alt")
            (Path(t) / "profil").write_text("neu")
            g = dateiarbeit.Gio.File.new_for_path
            a = dateiarbeit.Zuruecknehmen([("bewegen", g(t + "/korb/profil"), g(t + "/profil"))])
            a.run()
            self.assertEqual((Path(t) / "profil").read_text(), "neu")
            self.assertIn(a.daneben[0], dateiarbeit.daneben(a))
            self.assertEqual((Path(t) / a.daneben[0]).read_text(), "alt")


class Programme(unittest.TestCase):
    def test_deuten(self):
        for (comm, exe, zeile), soll in {
                ("firefox-bin", "/usr/lib/firefox/firefox-bin", ("/usr/lib/firefox/firefox-bin",)): "firefox",
                ("Isolated Web Co", "/usr/lib/firefox/firefox-bin", ("/usr/lib/firefox/firefox-bin", "-contentproc")): "firefox",
                ("python3", "/usr/bin/python3.12", ("/usr/bin/python3", "-I", "-B", "/usr/share/rastona/rastona/start.py", "rastona", "dateien")): "rastona-dateien",
                ("python3", "/usr/bin/python3.12", ("/usr/bin/python3", "-I", "-B", "/usr/share/rastona/rastona/start.py", "rastona.shell")): "rastona",
                ("python3", "/usr/bin/python3.12", ("/usr/bin/python3", "-I", "-B", "/usr/share/rastona/rastona/start.py", "rastona", "sitzung")): "rastona",
                ("mintinstall", "/usr/bin/python3.12", ("/usr/bin/python3", "/usr/lib/linuxmint/mintinstall/mintinstall.py")): "mintinstall",
                ("node", "/usr/bin/node", ("node", "/opt/werkzeug/index.js")): "werkzeug",
                ("java", "/usr/bin/java", ("java", "-Xmx2G", "-jar", "/spiele/minecraft.jar")): "minecraft",
                ("bash", "/usr/bin/bash", ("bash",)): "bash",
                ("steam.exe", "/usr/lib/wine/wine64-preloader", ("C:\\Program Files\\Steam\\steam.exe",)): "steam.exe",
                ("alt", "/opt/alt/alt (deleted)", ("/opt/alt/alt",)): "alt",
                ("cupsd", "", ("/usr/sbin/cupsd", "-l")): "cupsd"}.items():
            self.assertEqual(messen.deute(comm, exe, zeile), soll)

    def test_messen(self):
        v = messen.Vorgaenge()
        with subprocess.Popen([sys.executable, "-c", "x=bytearray(60_000_000)\nprint(1, flush=True)\nwhile 1: pass"], stdout=subprocess.PIPE) as p:
            try:
                p.stdout.readline()
                v.miss()
                time.sleep(.6)
                aus = v.miss()
                g = next(g for g in aus if any(t["nr"] == p.pid for t in g["teile"]))
                t = next(t for t in g["teile"] if t["nr"] == p.pid)
                self.assertGreater(t["ram"], 58_000_000)
                self.assertLess(t["ram"], 90_000_000)
                self.assertGreater(t["last"], 30 / os.cpu_count())
                self.assertLessEqual(t["last"], 130 / os.cpu_count())
                self.assertTrue(messen.lebt(p.pid, t["start"]))
                self.assertFalse(messen.lebt(p.pid, t["start"] + 1), "Nummer neu vergeben")
            finally:
                p.kill()
        self.assertFalse(messen.lebt(p.pid, t["start"]))
        self.assertTrue(0 < v.zahlen["frei"] <= v.zahlen["ram"])

    def test_beendete_zaehlen_nicht_mehr(self):
        """Ein beendeter Vorgang steht in /proc, bis sein Elternvorgang ihn abholt; er belegt aber nichts mehr."""
        with subprocess.Popen(["sleep", "60"]) as p:
            p.kill()
            for _ in range(100):
                if not messen.lebt(p.pid, int(Path(f"/proc/{p.pid}/stat").read_text().rsplit(")", 1)[1].split()[19])):
                    break
                time.sleep(.02)
            self.assertNotIn(p.pid, [t["nr"] for g in messen.Vorgaenge().miss() for t in g["teile"]])

    def test_system_wird_nicht_beendet(self):
        for n in ("openbox", "Xorg", "picom", "systemd-logind", "pipewire-pulse", "rastona", "gvfsd-trash", "xdg-desktop-portal-gtk", "ibus-daemon", "fcitx5", "nm-applet", "blueman-applet", "obexd", "goa-daemon",
                  "evolution-source-registry", "dunst", "lightdm-session", "Xsession", "cinnamon", "cinnamon-session-binary", "gnome-shell", "plasmashell", "kwin_x11", "csd-power"):
            self.assertTrue(messen.SYSTEM.match(n), n)
        for n in ("firefox", "rastona-dateien", "rastona-terminal", "loginator", "initiative", "cinnamon-settings", "fcitx5-configtool", "blueman-manager", "gnome-terminal-server", "evolution"):
            self.assertFalse(messen.SYSTEM.match(n), n)


class Paket(unittest.TestCase):
    def test_dateien(self):
        s = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for d in ("rastona-fresser.desktop", "rastona-fresser.svg"):
            self.assertTrue((WURZEL / "paket" / d).exists())
            self.assertIn("paket/" + d, s)


if __name__ == "__main__":
    unittest.main()
