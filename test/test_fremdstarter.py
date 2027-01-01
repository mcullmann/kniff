"""Prüft, dass fremde Starter (.desktop) erst nach einer Zustimmung laufen und eigene ohne Frage."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import fremdstarter, server  # noqa: E402
from rastona.sichtbar import sichtbar  # noqa: E402

FREMD = "[Desktop Entry]\nType=Application\nName=Rechnung Dezember.pdf\nIcon=application-pdf\nExec=sh -c \"true\"\n"


class Fremd(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        self.tisch = self.o / "Schreibtisch"
        self.tisch.mkdir()
        u = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.o / "config")})
        u.start()
        self.addCleanup(u.stop)
        for n, w in (("get_user_data_dir", lambda: str(self.o / "daten")), ("get_system_data_dirs", lambda: [str(self.o / "system")])):
            m = mock.patch.object(fremdstarter.GLib, n, w)
            m.start()
            self.addCleanup(m.stop)
        self.menue = []
        m = mock.patch.object(fremdstarter, "menue", lambda: self.menue)
        m.start()
        self.addCleanup(m.stop)
        self.gerufen = []
        m = mock.patch.object(fremdstarter.subprocess, "Popen", lambda b, **_: self.gerufen.append(b))
        m.start()
        self.addCleanup(m.stop)
        self.gestartet = []
        m = mock.patch.object(fremdstarter.Starter, "starte", lambda s: self.gestartet.append(s.info.get_commandline()))
        m.start()
        self.addCleanup(m.stop)

    def lege(self, text=FREMD, name="rechnung.desktop", modus=0o755):
        p = self.tisch / name
        p.write_text(text, "utf-8")
        p.chmod(modus)
        return p

    def test_ausfuehrbar_allein_genuegt_nicht(self):
        p = self.lege()
        self.assertTrue(fremdstarter.oeffne(p))
        self.assertEqual(self.gestartet, [])
        self.assertEqual(self.gerufen[0][-2:], ["starter", str(p)])
        self.assertEqual(fremdstarter.ansicht(p), ("rechnung.desktop", fremdstarter.NEUTRAL))

    def test_nicht_ausfuehrbar_bleibt_gesperrt(self):
        self.assertFalse(fremdstarter.oeffne(self.lege(modus=0o644)))
        self.assertFalse(fremdstarter.oeffne(self.lege("kein Starter", "x.desktop")))
        self.assertEqual((self.gestartet, self.gerufen), ([], []))

    def test_erlaubt_bis_sich_der_inhalt_aendert(self):
        p = self.lege()
        fremdstarter.Starter(p).merke()
        fremdstarter.oeffne(p)
        self.assertEqual((len(self.gestartet), self.gerufen), (1, []))
        self.assertEqual(fremdstarter.ansicht(p), ("Rechnung Dezember.pdf", "application-pdf"))
        self.assertTrue(fremdstarter.Starter(p.rename(self.tisch / "anders.desktop")).bekannt())
        p = self.lege(FREMD.replace("true", "false"))
        fremdstarter.oeffne(p)
        self.assertEqual((len(self.gestartet), len(self.gerufen)), (1, 1))

    def test_wie_im_startmenue_ohne_frage(self):
        p = self.lege()
        (self.o / "system/applications/wine").mkdir(parents=True)
        da = self.o / "system/applications/wine/rechnung.desktop"
        da.write_text(FREMD + "X=1\n", "utf-8")
        self.assertFalse(fremdstarter.Starter(p).bekannt())
        da.write_text(FREMD, "utf-8")
        self.assertTrue(fremdstarter.Starter(p).bekannt())

    def eingerichtet(self, befehl, name="Firefox", bild="firefox", mehr=""):
        k = fremdstarter.GLib.KeyFile()
        t = f"[Desktop Entry]\nType=Application\nName={name}\nIcon={bild}\nExec={befehl}\n{mehr}"
        k.load_from_data(t, len(t.encode()), fremdstarter.GLib.KeyFileFlags.NONE)
        i = fremdstarter.Gio.DesktopAppInfo.new_from_keyfile(k)
        self.menue.append(i)
        return i

    def test_nach_einem_update_bleibt_das_symbol(self):
        """Ändert ein Update den Eintrag im Startmenü, gleicht die Kopie auf dem Schreibtisch ihm nicht mehr aufs Byte, startet aber dasselbe."""
        p = self.lege(FREMD.replace('sh -c "true"', "ls --neu %u"))
        self.assertEqual(fremdstarter.ansicht(p), ("rechnung.desktop", fremdstarter.NEUTRAL))
        i = self.eingerichtet("ls --neu %U")
        # Name und Bild kommen aus dem Startmenü, nicht aus der Datei.
        self.assertEqual(fremdstarter.ansicht(p), ("Firefox", "firefox"))
        s = fremdstarter.Starter(p)
        self.assertTrue(s.bekannt())
        self.assertFalse(s.vertraut())
        self.assertIs(s.eintrag()[0], i)

    def test_gleiches_programm_zeigt_sein_symbol_und_fragt(self):
        self.eingerichtet("ls --writer %U", "Writer", "writer")
        self.eingerichtet("ls --calc %U", "Calc", "calc")
        p = self.lege(FREMD.replace('sh -c "true"', "ls --calc /tmp/x"))
        self.assertEqual(fremdstarter.ansicht(p), ("rechnung.desktop", "calc"))
        fremdstarter.oeffne(p)
        self.assertEqual((self.gestartet, len(self.gerufen)), ([], 1))

    def test_huellen_verraten_kein_programm(self):
        self.eingerichtet('sh -c "ls"')
        self.assertEqual(fremdstarter.ansicht(self.lege()), ("rechnung.desktop", fremdstarter.NEUTRAL))
        for befehl, soll in (("env A=1 B=2 ls -l", fremdstarter.shutil.which("ls")), ("env python3 x.py", ""), ("/gibt/es/nicht/ls", ""), ("'offen", ""),
                             ("flatpak run --branch=stable --command=x org.test.App @@u %U @@", "flatpak:org.test.App"), ("flatpak install x", "")):
            self.assertEqual(fremdstarter.programm(fremdstarter.aufruf(befehl)), soll, befehl)

    def test_startet_den_gezeigten_inhalt(self):
        p = self.lege()
        s = fremdstarter.Starter(p)
        p.write_text(FREMD.replace("true", "false"), "utf-8")
        self.assertIn("true", s.info.get_commandline())

    def test_ort_im_befehl(self):
        ort = FREMD.replace("true", "sh %k")
        s = fremdstarter.Starter(self.lege(ort, "a b.desktop"))
        self.assertIn(f"'{self.tisch}/a b.desktop'", s.info.get_commandline())
        s.merke()
        self.assertTrue(s.bekannt())
        (self.o / "woanders").mkdir()
        self.assertFalse(fremdstarter.Starter((self.tisch / "a b.desktop").rename(self.o / "woanders/a b.desktop")).bekannt())

    def test_eigene_server(self):
        with mock.patch.object(server, "liste", lambda *_: []):
            s = server.eintrag({"id": "nas", "name": "NAS", "adresse": "ich@nas.test", "befehl": "", "farbe": ""})
            p = server.schreibe_datei(self.tisch, s)
            self.assertFalse(fremdstarter.Starter(p).bekannt())
            d = server.lies()
            server.vertraue(d, s)
            server.schreibe(d)
            self.assertTrue(fremdstarter.Starter(p).bekannt())
            p.write_text(p.read_text("utf-8").replace("Exec=/usr/bin/rastona terminal --server %k", "Exec=sh -c true"), "utf-8")
            self.assertFalse(fremdstarter.Starter(p).bekannt())

    def test_kaputte_datei_stoert_niemanden(self):
        """Ein Name in alter Zeichenkodierung, eine Pipe, ein Verweis ins Leere: alles steht da, nichts wirft einen Fehler oder hält an."""
        ort = FREMD.replace("true", "sh %k").encode()
        schlecht = os.fsencode(self.tisch) + b"/gr\xfc\xdfe.desktop"
        with open(schlecht, "wb") as f:
            f.write(ort)
        os.chmod(schlecht, 0o755)
        os.mkfifo(self.tisch / "pipe.desktop")
        (self.tisch / "leer.desktop").symlink_to("/gibt/es/nicht")
        (self.tisch / "ordner.desktop").mkdir()
        (self.tisch / "roh.desktop").write_bytes(b"[Desktop Entry]\nType=Application\nName=\xff\xfe\nExec=\xff %k\n\0")
        signal.alarm(10)
        self.addCleanup(signal.alarm, 0)
        for n in os.listdir(self.tisch):
            p = os.path.join(self.tisch, n)
            self.assertEqual(fremdstarter.ansicht(p)[0], n)
            self.assertFalse(fremdstarter.oeffne(p), ascii(n))
        with open(schlecht, "wb") as f:        # ohne %k geht auch dieser Name, und Erlauben klappt
            f.write(FREMD.encode())
        s = fremdstarter.Starter(os.fsdecode(schlecht))
        s.merke()
        self.assertTrue(s.bekannt())
        with mock.patch.object(fremdstarter, "Starter", side_effect=RuntimeError):
            self.assertEqual(fremdstarter.ansicht("/x/y.desktop"), ("y.desktop", "text-x-generic"))

    def test_kopie_mit_ortsangabe_ist_fremd(self):
        ort = FREMD.replace("true", "sh %k")
        (self.o / "system/applications").mkdir(parents=True)
        (self.o / "system/applications/rechnung.desktop").write_text(ort, "utf-8")
        self.assertFalse(fremdstarter.Starter(self.lege(ort)).bekannt())

    def test_unsichtbares_wird_sichtbar(self):
        s = sichtbar("a" + " " * 500 + "b\nc\u202ed")
        self.assertNotIn(" " * 9, s)
        self.assertTrue(all(z.isprintable() for z in s))
        self.assertIn("500", s)


class Startmenue(unittest.TestCase):
    def test_startmenue_mit_kaputtem_eintrag(self):
        """Ein Dateiname in alter Zeichenkodierung im Ordner des Startmenüs: Das Menü geht auf, nur ohne diesen Eintrag."""
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        o = Path(t.name)
        ort = o / "daten/applications"
        ort.mkdir(parents=True)
        for n in (b"gut.desktop", b"gr\xfc\xdfe.desktop"):
            with open(os.path.join(os.fsencode(ort), n), "wb") as f:
                f.write(FREMD.encode())
        (ort / "tief").mkdir()
        for p in (ort / "rohr.desktop", ort / "tief/rohr.desktop", o / "rohr.desktop"):
            os.mkfifo(p)
        (ort / "verweis.desktop").symlink_to(o / "rohr.desktop")
        zeile = "import sys; sys.path.insert(0, sys.argv[1])\nfrom rastona import programme\nprint('da:', sorted(programme.Programme().alle), programme.starter(sys.argv[2]), programme.starter(sys.argv[3]))"
        r = subprocess.run([sys.executable, "-c", zeile, str(WURZEL), os.path.join(os.fsencode(ort), b"gr\xfc\xdfe.desktop"), str(o / "rohr.desktop")], timeout=20, capture_output=True, text=True, check=False,
                           env={**os.environ, "XDG_DATA_HOME": str(o / "daten"), "XDG_DATA_DIRS": str(o / "leer")})
        self.assertIn("da: ['gut']", r.stdout, r.stderr)


class Autostart(unittest.TestCase):
    def test_was_nicht_mitstartet(self):
        from rastona import programme
        with tempfile.TemporaryDirectory() as t:
            o = Path(t, "autostart")
            o.mkdir()
            for name, mehr in (("eins", ""), ("picom", ""), ("nur", "OnlyShowIn=X-Cinnamon;\n"), ("nicht", "NotShowIn=Rastona;\n")):
                (o / f"{name}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\n{mehr}")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": t, "XDG_CONFIG_DIRS": t}):
                self.assertEqual([n for n, _ in programme.autostartliste()], ["eins.desktop"])

    def test_begruessung_von_mint_ruht(self):
        from types import SimpleNamespace as N
        from rastona import auskunft, fremdstarter, programme
        self.assertIn("mintwelcome.desktop", fremdstarter.RUHT)
        with tempfile.TemporaryDirectory() as t:
            o = Path(t, "autostart")
            o.mkdir()
            for name in ("eins", "mintwelcome"):
                (o / f"{name}.desktop").write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec=touch {t}/{name}\n")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": t, "XDG_CONFIG_DIRS": t}):
                programme.autostart(fremdstarter.RUHT)
                ich = N(r=N(gemerkt={}), start_dazu=[], kern=N(gesten=N(da=False), programme=N(alle={})))
                zeilen = []
                auskunft.Auskunft.l_autostart(ich, zeilen.extend)
            for _ in range(50):
                if Path(t, "eins").exists():
                    break
                time.sleep(0.1)
            self.assertTrue(Path(t, "eins").exists())
            self.assertFalse(Path(t, "mintwelcome").exists())
            self.assertIn("eins.desktop", [z.get("id") for z in zeilen])
            self.assertNotIn("mintwelcome.desktop", [z.get("id") for z in zeilen])


if __name__ == "__main__":
    unittest.main()
