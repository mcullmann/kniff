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
time.sleep(.4)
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
        self.schirm = schirm or mock.Mock()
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
        s.belegt.return_value = True
        self.halte("zu .8\nsteht 0", s)
        self.assertEqual([c[0] for c in s.method_calls if c[0] != "belegt"], ["schliesse_menue", "zeige_schreibtisch", "loese_griff", "zeige_schreibtisch"])
        self.assertEqual([c.args for c in s.zeige_schreibtisch.call_args_list], [(True,), (False,)])

    def test_niemand_haelt_etwas_fest(self):
        """Ohne belegte Tastatur bekommt kein Fenster ein Escape ab."""
        s = mock.Mock()
        s.belegt.return_value = False
        self.halte("zu .5\nsteht 0", s)
        s.schliesse_menue.assert_not_called()

    def test_i3lock_fehlt(self):
        w = sperre.Waechter("", ["/gibt/es/nicht/i3lock"], schirm=mock.Mock(), melde=self.lagen.append)
        self.assertEqual((w.halte(), self.lagen), (127, ["versucht", "fehlt"]))

    def test_abgemeldet(self):
        (self.ort / "plan").write_text("steht 1\n" * 5)
        w = sperre.Waechter("", [str(self.ort / "i3lock")], schirm=lambda: None, melde=self.lagen.append)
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

    def test_belegte_tastatur(self):
        """Ein Programm lässt die Tastatur nie los. Gesperrt wird trotzdem, und die Belegung ist danach samt eigener Änderungen die alte."""
        try:
            from Xlib import X, display, error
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
                except error.DisplayConnectionError:
                    time.sleep(.3)
            else:
                self.skipTest("Xvfb startet hier nicht")
            self.assertEqual(d.screen().root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime), X.GrabSuccess)
            d.sync()
            subprocess.run(["setxkbmap", "de", "-option", "caps:none"], check=True)

            def belegung():
                fragen, inhalt = (subprocess.run(b, capture_output=True, text=True, check=True).stdout for b in (["setxkbmap", "-query"], ["xkbcomp", "-w0", f":{nr}", "-"]))
                return fragen, re.sub(r'(?m)^\s*map\[.*\]= Level1;\n', "", re.sub(r'(?m)^(xkb_\w+) ".*" \{', r"\1 {", inhalt))        # ohne Namen und ohne Angaben, die ohnehin gelten
            vorher = belegung()
            sperre.starte()
            try:
                self.assertTrue(warte(lambda: sperre.lage() == "steht"), sperre.lage())
                self.assertTrue(belegung() == vorher, "Die Tastaturbelegung ist verändert")
                erstes = sperre.sperrbild_da(f":{nr}")
                os.kill(erstes, signal.SIGKILL)
                self.assertTrue(warte(lambda: sperre.lage() == "steht" and sperre.sperrbild_da(f":{nr}") not in (None, erstes)), "nach einem Absturz bleibt der Bildschirm offen")
                sperre.oeffne()
                self.assertTrue(warte(lambda: sperre.lage() == "auf"))
                self.assertIsNone(sperre.sperrbild_da(f":{nr}"))
            finally:
                with contextlib.suppress(OSError):
                    sperre.oeffne()
                d.close()


if __name__ == "__main__":
    unittest.main()
