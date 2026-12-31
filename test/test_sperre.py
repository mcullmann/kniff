"""Der Wächter des Sperrbilds: Er gibt nicht auf, stellt ein verschwundenes Bild wieder hin und sperrt auch ohne die Oberfläche."""
import contextlib
import json
import os
import re
import shutil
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
from rastona import sperre  # noqa: E402

# Ein nachgebautes i3lock: arbeitet die Zeilen einer Datei ab, je Aufruf eine. „zu“: Tastatur belegt. „steht N“: Bild steht, Ende mit N.
FALSCH = """#!/usr/bin/python3 -I
import os, sys, time
ort = os.path.dirname(os.path.abspath(sys.argv[0]))
zeilen = open(ort + "/plan").read().splitlines()
open(ort + "/plan", "w").write("\\n".join(zeilen[1:]))
open(ort + "/aufrufe", "a").write(" ".join(sys.argv[1:]) + "\\n")
was = zeilen[0].split() if zeilen else ["steht", "0"]
if was[0] == "zu":
    time.sleep(float(was[1]))
    sys.exit(1)
os.close(int(os.environ["XSS_SLEEP_LOCK_FD"]))
time.sleep(float((was + [".4"])[2]))
sys.exit(int(was[1]))
"""


def warte(f, frist=10):
    ende = time.monotonic() + frist
    while time.monotonic() < ende:
        if f():
            return True
        time.sleep(.05)
    return False


class Waechter(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)
        p = self.ort / "i3lock"
        p.write_text(FALSCH)
        p.chmod(0o755)
        self.lagen = []

    def halte(self, plan, schirm=None, bild=""):
        (self.ort / "plan").write_text(plan)
        self.schirm = schirm or mock.Mock(**{"frei.return_value": False})
        w = sperre.Waechter(bild, [str(self.ort / "i3lock")], schirm=lambda: self.schirm, melde=self.lagen.append, pause=.05)
        return w.halte()

    def test_gibt_nicht_auf(self):
        """Solange ein Menü Tastatur und Maus hält, endet i3lock mit einem Fehler. Der Wächter versucht es weiter und sagt es."""
        self.assertEqual(self.halte("zu 0\n" * 4 + "steht 0"), 0)
        self.assertEqual(self.lagen, ["versucht", "versucht", "versucht", "offen", "offen", "steht", "auf"])

    def test_abgestuerzt_heisst_nicht_entsperrt(self):
        self.assertEqual(self.halte("steht 1\nsteht 1\nsteht 0"), 0)
        self.assertEqual(self.lagen, ["versucht", "steht", "versucht", "steht", "versucht", "steht", "auf"])

    def test_ohne_bild_wenn_das_bild_nicht_taugt(self):
        bild = self.ort / "bild.png"
        bild.write_text("")
        self.halte("zu 0\nsteht 0", bild=str(bild))
        self.assertEqual([("--image" in z) for z in (self.ort / "aufrufe").read_text().splitlines()], [True, False])

    def test_menue_schliessen_dann_fenster_weg(self):
        s = mock.Mock()
        s.belegt.return_value, s.frei.return_value = True, False
        self.halte("zu .8\nsteht 0", s)
        self.assertEqual([c[0] for c in s.method_calls if c[0] not in ("belegt", "frei", "nimm_erlaubnis")], ["schliesse_menue", "zeige_schreibtisch", "loese_griff", "zeige_schreibtisch"])
        self.assertEqual([c.args for c in s.zeige_schreibtisch.call_args_list], [(True,), (False,)])

    def test_niemand_haelt_etwas_fest(self):
        """Ohne belegte Tastatur bekommt kein Fenster ein Escape ab."""
        s = mock.Mock()
        s.belegt.return_value = s.frei.return_value = False
        self.halte("zu .5\nsteht 0", s)
        s.schliesse_menue.assert_not_called()

    def test_eigener_griff_bleibt(self):
        """Der X-Server löst jeden Griff, gleich wem er gehört. Solange ein Sperrbild läuft, darf der Wächter das nie auslösen, wie lange es auch braucht."""
        s = mock.Mock(**{"belegt.return_value": True, "frei.return_value": False})
        lief = []
        s.loese_griff.side_effect = lambda: lief.append(w.p.poll() is None)
        (self.ort / "plan").write_text("zu 1\nzu 1\nsteht 0")
        w = sperre.Waechter("", [str(self.ort / "i3lock")], schirm=lambda: s, melde=self.lagen.append, pause=.05)
        w.halte()
        self.assertEqual(lief, [False, False])
        with mock.patch.object(sperre, "sperrbild_da", return_value=1):     # eines, das nicht von diesem Wächter ist
            w.loese_fremde()
        self.assertEqual(len(lief), 2)

    def test_bild_ohne_tastatur_zaehlt_nicht(self):
        """Ein Sperrbild, dem die Tastatur nicht gehört, sieht nur gesperrt aus. Es kommt neu, gleich zu Anfang und auch später."""
        s = mock.Mock(**{"belegt.return_value": False})
        s.frei.side_effect = [True, True, False]
        self.halte("steht 0 5\nsteht 0", s)
        self.assertEqual(self.lagen, ["versucht", "versucht", "steht", "auf"])
        self.lagen.clear()
        with mock.patch.object(sperre, "NACHSEHEN", .02):
            s.frei.side_effect = [False, True, True] + [False] * 99
            self.halte("steht 0 5\nsteht 0", s)
        self.assertEqual(self.lagen, ["versucht", "steht", "versucht", "steht", "auf"])

    def test_richtiges_passwort_ist_kein_verlust(self):
        """Kurz bevor i3lock endet, ist die Tastatur schon frei."""
        s = mock.Mock(**{"belegt.return_value": False})
        s.frei.side_effect = [False] + [True] * 9
        with mock.patch.object(sperre, "NACHSEHEN", .3):
            self.halte("steht 0", s)
        self.assertEqual(self.lagen, ["versucht", "steht", "auf"])

    def test_i3lock_fehlt(self):
        w = sperre.Waechter("", ["/gibt/es/nicht/i3lock"], schirm=mock.Mock(), melde=self.lagen.append)
        self.assertEqual((w.halte(), self.lagen), (127, ["versucht", "fehlt"]))

    def test_eine_verweigerte_verbindung_ist_keine_abmeldung(self):
        """Stürzt das Sperrbild ab und nimmt der X-Server gerade keine Verbindung an, kommt es trotzdem wieder."""
        (self.ort / "plan").write_text("steht 1\nsteht 0")
        gut = mock.Mock(**{"belegt.return_value": False, "frei.return_value": False})
        nein = [1, 1]
        w = sperre.Waechter("", [str(self.ort / "i3lock")], schirm=lambda: nein.pop() and None if nein and w.p and w.p.poll() is not None else gut, melde=self.lagen.append, pause=.05)
        self.assertEqual((w.halte(), self.lagen), (0, ["versucht", "steht", "versucht", "steht", "auf"]))

    def test_abgemeldet(self):
        (self.ort / "plan").write_text("steht 1\n" * 5)
        w = sperre.Waechter("", [str(self.ort / "i3lock")], schirm=lambda: None, melde=self.lagen.append, pause=.05)
        self.assertEqual((w.halte(), self.lagen[-1]), (0, "auf"))


class OhneOberflaeche(unittest.TestCase):
    """xss-lock ruft „selbst“: Das endet erst, wenn das Bild steht, und braucht die Oberfläche nicht."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)
        u = mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": t.name, "XDG_CONFIG_HOME": t.name, "XDG_CACHE_HOME": t.name, "DISPLAY": ":nirgends"})
        u.start()
        self.addCleanup(u.stop)

    def mit(self, antwort, lagen):
        lauf = mock.Mock(side_effect=antwort) if isinstance(antwort, Exception) else mock.Mock(return_value=mock.Mock(returncode=antwort))
        with mock.patch.object(sperre.subprocess, "run", lauf), mock.patch.object(sperre, "starte") as starte, mock.patch.object(sperre, "lage", side_effect=lagen), mock.patch.object(sperre.time, "sleep"):
            code = sperre.selbst()
        return code, starte.called, lauf.called

    def test_oberflaeche_antwortet_nicht(self):
        self.assertEqual(self.mit(subprocess.TimeoutExpired("x", 2), ["", "versucht", "steht"]), (0, True, True))
        self.assertEqual(self.mit(1, ["", "versucht", "steht"]), (0, True, True))

    def test_oberflaeche_sperrt(self):
        self.assertEqual(self.mit(0, ["", "versucht", "versucht", "steht"]), (0, False, True))

    def test_steht_schon(self):
        self.assertEqual(self.mit(0, ["steht"]), (0, False, False))

    def test_wer_nicht_gesperrt_werden_will(self):
        (self.ort / "rastona").mkdir()
        (self.ort / "rastona/einstellungen.json").write_text(json.dumps({"system": {"hilfe.bildtastatur": True, "hilfe.ohnesperre": True}}))
        self.assertEqual(self.mit(0, []), (0, False, False))
        (self.ort / "rastona/einstellungen.json").write_text(json.dumps({"system": {"hilfe.ohnesperre": True}}))
        self.assertFalse(sperre.ohne_sperre())

    def test_lage(self):
        self.assertEqual(sperre.lage(), "")
        for was, soll in (("steht", "weg"), ("auf", "auf"), ("fehlt", "fehlt")):
            sperre.schreibe(was)            # Dieser Vorgang ist kein Wächter
            self.assertEqual(sperre.lage(), soll)

    def test_xss_lock_wartet_auf_das_bild(self):
        text = (WURZEL / "rastona/sitzung.py").read_text("utf-8")
        self.assertRegex(text, r'"xss-lock", "--transfer-sleep-lock", "--", \*rastona\.start\("rastona\.sperre", "selbst"\)')


@unittest.skipUnless(shutil.which("Xvfb") and shutil.which("i3lock"), "braucht Xvfb und i3lock")
class Echt(unittest.TestCase):
    """Mit echtem i3lock auf einem eigenen Bildschirm, den ein anderes Programm festhält"""

    @contextlib.contextmanager
    def bildschirm(self):
        """Ein eigener Bildschirm: gibt die Verbindung und seine Nummer"""
        try:
            from Xlib import display, error
        except ImportError:
            self.skipTest("fehlt hier: python-xlib")
        lesen, schreiben = os.pipe()
        xv = subprocess.Popen(["Xvfb", "-displayfd", str(schreiben), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=(schreiben,), stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (xv.terminate(), xv.wait()))
        os.close(schreiben)
        nr = os.read(lesen, 20).decode().strip()
        os.close(lesen)
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"DISPLAY": f":{nr}", "XDG_RUNTIME_DIR": t}):
            os.environ.pop("XAUTHORITY", None)
            for versuch in range(10):       # Neben anderen Bildschirmen, die gerade erst starten, nimmt Xvfb nicht immer sofort an.
                try:
                    d = display.Display()
                    break
                except (error.DisplayConnectionError, error.ConnectionClosedError):
                    time.sleep(.3)
            else:
                self.skipTest("Xvfb startet hier nicht")
            try:
                yield d, nr
            finally:
                with contextlib.suppress(OSError):
                    sperre.oeffne()
                d.close()

    def test_belegte_tastatur(self):
        """Ein Programm lässt die Tastatur nie los. Gesperrt wird trotzdem, und die Belegung ist danach samt eigener Änderungen die alte."""
        with self.bildschirm() as (d, nr):
            from Xlib import X
            self.assertEqual(d.screen().root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime), X.GrabSuccess)
            d.sync()
            subprocess.run(["setxkbmap", "de", "-option", "caps:none"], check=True)

            def belegung():
                fragen, inhalt = (subprocess.run(b, capture_output=True, text=True, check=True).stdout for b in (["setxkbmap", "-query"], ["xkbcomp", "-w0", f":{nr}", "-"]))
                return fragen, re.sub(r'(?m)^\s*map\[.*\]= Level1;\n', "", re.sub(r'(?m)^(xkb_\w+) ".*" \{', r"\1 {", inhalt))        # ohne Namen und ohne Angaben, die ohnehin gelten
            vorher = belegung()
            sperre.starte()
            self.assertTrue(warte(lambda: sperre.lage() == "steht"), sperre.lage())
            self.assertTrue(belegung() == vorher, "Die Tastaturbelegung ist verändert")
            erstes = sperre.sperrbild_da(f":{nr}")
            os.kill(erstes, signal.SIGKILL)
            self.assertTrue(warte(lambda: sperre.lage() == "steht" and sperre.sperrbild_da(f":{nr}") not in (None, erstes)), "nach einem Absturz bleibt der Bildschirm offen")
            sperre.oeffne()
            self.assertTrue(warte(lambda: sperre.lage() == "auf"))
            self.assertIsNone(sperre.sperrbild_da(f":{nr}"))

    def test_sperrbild_verliert_die_tastatur(self):
        """Nimmt jemand dem stehenden Sperrbild den Griff, kommt es neu und hält ihn wieder."""
        with self.bildschirm() as (_d, nr):
            sperre.starte()
            self.assertTrue(warte(lambda: sperre.lage() == "steht"), sperre.lage())
            erstes, b = sperre.sperrbild_da(f":{nr}"), sperre.Bildschirm()
            self.addCleanup(b.d.close)
            self.assertFalse(b.frei())
            b.loese_griff()
            self.assertTrue(b.frei())
            self.assertTrue(warte(lambda: sperre.sperrbild_da(f":{nr}") not in (None, erstes) and sperre.lage() == "steht" and not b.frei()), "sieht nur gesperrt aus")      # i3lock hat einen zweiten Vorgang gleichen Namens

    def test_erlaubnis_ist_beim_sperren_weg(self):
        """Hat jemand das Lösen per Tastendruck eingeschaltet, gilt es ab dem Sperren nicht mehr. Alles andere an der Belegung bleibt."""
        with self.bildschirm() as (_d, nr):
            subprocess.run(["setxkbmap", "de", "-option", "caps:none", "-option", "grab:break_actions"], check=True)
            subprocess.run(["xkbcomp", "-w0", "-", f":{nr}"], input=subprocess.run(["xkbcomp", "-w0", f":{nr}", "-"], capture_output=True, check=True).stdout.replace(b"ssharp", b"section"), capture_output=True, check=True)
            sperre.starte()
            self.assertTrue(warte(lambda: sperre.lage() == "steht"), sperre.lage())
            jetzt = subprocess.run(["xkbcomp", "-w0", f":{nr}", "-"], capture_output=True, check=True).stdout
            self.assertFalse(sperre.LOEST.search(jetzt) or b"ssharp" in jetzt)
            self.assertEqual(subprocess.run(["setxkbmap", "-query"], capture_output=True, text=True, check=True).stdout.split()[-3:], ["de", "options:", "caps:none"])

    def test_erlaubnis_bleibt_nie(self):
        """Nimmt der X-Server die gemerkte Belegung nicht an, richtet setxkbmap sie neu ein. Die Erlaubnis zum Lösen ist in jedem Fall wieder weg."""
        with self.bildschirm() as (_d, nr):
            abzug = lambda: subprocess.run(["xkbcomp", "-w0", f":{nr}", "-"], capture_output=True, check=True).stdout
            subprocess.run(["setxkbmap", "-layout", "de,us", "-variant", "nodeadkeys,", "-option", "caps:none", "-option", "grab:break_actions"], check=True)
            self.assertTrue(sperre.LOEST.search(abzug()))
            sperre.Bildschirm.belegung_zurueck(f":{nr}", b"unbrauchbar", b"evdev\0pc105\0de,us\0nodeadkeys,\0caps:none,grab:break_actions\0")
            self.assertFalse(sperre.LOEST.search(abzug()))
            fragen = subprocess.run(["setxkbmap", "-query"], capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual([fragen[fragen.index(f"{k}:") + 1] for k in ("layout", "variant", "options")], ["de,us", "nodeadkeys,", "caps:none"])


if __name__ == "__main__":
    unittest.main()
