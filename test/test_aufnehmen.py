"""Bildschirmaufnahme, soweit es ohne Bildschirm geht."""
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
try:
    from rastona import aufnehmen
except ImportError:
    aufnehmen = None


@unittest.skipUnless(aufnehmen, "PyQt6 oder gi fehlt")
class Aufnehmen(unittest.TestCase):
    def test_zeit(self):
        self.assertEqual([aufnehmen.zeit(s) for s in (0, 9, 75, 3661)], ["0:00", "0:09", "1:15", "1:01:01"])

    def test_bereich(self):
        """H.264 kann nur gerade Maße, und außerhalb des Bildschirms gibt es nichts aufzunehmen."""
        self.assertEqual(aufnehmen.schnitt((-10, 5, 101, 51), (0, 0, 1280, 1024)), (0, 5, 90, 50))
        self.assertEqual(aufnehmen.schnitt((2000, 0, 50, 50), (0, 0, 1280, 1024))[2], 0)

    def test_tonquellen(self):
        nur_mitschnitt = "1\talsa_output.pci.monitor\tmodule\ts16le 2ch\tSUSPENDED\n"
        self.assertEqual(aufnehmen.tonquellen(nur_mitschnitt), (True, False))
        self.assertEqual(aufnehmen.tonquellen(nur_mitschnitt + "2\talsa_input.usb\tmodule\ts16le\tIDLE\n"), (True, True))
        self.assertEqual(aufnehmen.tonquellen(""), (False, False))

    def test_kameras(self):
        with tempfile.TemporaryDirectory() as o:
            for nr, index, name in ((10, 0, "Zweite"), (0, 0, "Erste"), (1, 1, "Erste, Begleitdaten")):
                g = Path(o) / f"video{nr}"
                g.mkdir()
                (g / "index").write_text(f"{index}\n")
                (g / "name").write_text(name + "\n")
            self.assertEqual(aufnehmen.kameras(Path(o)), [["/dev/video0", "Erste"], ["/dev/video10", "Zweite"]])

    def test_befehle(self):
        b = aufnehmen.aufnahmebefehl("/x.mkv", ":0", (10, 20, 640, 480), "libx264", ton=True, mikrofon=True)
        self.assertIn(":0+10,20", b)
        self.assertEqual(b.count("pulse"), 2)
        self.assertIn("[a]", b)
        self.assertNotIn("pulse", aufnehmen.aufnahmebefehl("/x.mkv", ":0", (0, 0, 640, 480), "libvpx"))
        self.assertIn("v4l2", aufnehmen.kamerabefehl("/dev/video0", 100, 100))
        self.assertNotIn("v4l2", aufnehmen.kamerabefehl("http://handy:8080/video", 100, 100))

    def test_endet_mit_dem_auftraggeber(self):
        """Stirbt der Auftraggeber mit mehreren Fäden, kommt beim Befehl genau ein Ende-Signal an, und er darf zu Ende schreiben."""
        with tempfile.TemporaryDirectory() as o:
            kind = ("import signal, sys, time; n = []; signal.signal(signal.SIGTERM, lambda *_: n.append(1)); open(sys.argv[1] + '/da', 'w').close()\n"
                    "while not n: time.sleep(.02)\n"
                    "time.sleep(.3); f = open(sys.argv[1] + '/zahl.neu', 'w'); f.write(str(len(n))); f.close(); import os; os.rename(f.name, sys.argv[1] + '/zahl')")
            eltern = ("import os, subprocess, sys, threading, time\nfor _ in range(6): threading.Thread(target=time.sleep, args=(60,), daemon=True).start()\n"
                      "subprocess.Popen(sys.argv[2:])\nwhile not os.path.exists(sys.argv[1] + '/da'): time.sleep(.02)\nos.kill(os.getpid(), 9)")
            subprocess.run([sys.executable, "-c", eltern, o, *aufnehmen.gebunden([sys.executable, "-c", kind, o])], timeout=20)
            frist = time.monotonic() + 8
            while not (Path(o) / "zahl").exists() and time.monotonic() < frist:
                time.sleep(.05)
            self.assertEqual((Path(o) / "zahl").read_text(), "1")

    def test_zweites_signal_mitten_im_ersten(self):
        """Trifft ein weiteres Signal ein, während das erste gerade weitergegeben wird, bleibt es bei einem."""
        from rastona import mitgehen
        gezaehlt = []

        class Lauf:
            def terminate(self):
                gezaehlt.append(1)
                if len(gezaehlt) < 5:
                    signal.raise_signal(signal.SIGTERM)
        vorher = signal.signal(signal.SIGTERM, mitgehen.schluss)
        try:
            with unittest.mock.patch.object(mitgehen, "lauf", Lauf()):
                signal.raise_signal(signal.SIGTERM)
        finally:
            signal.signal(signal.SIGTERM, vorher)
        self.assertEqual(len(gezaehlt), 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_kamerabild_hat_die_richtige_groesse(self):
        with tempfile.TemporaryDirectory() as o:
            film = f"{o}/a.mkv"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=0.2", "-c:v", "ffv1", film], check=True)
            b = aufnehmen.kamerabefehl(film, 100, 100)
            i = b.index("-stream_loop")
            aus = subprocess.run(b[:i - 1] + b[i + 2:], capture_output=True, check=True).stdout
            self.assertTrue(aus)
            self.assertEqual(len(aus) % (100 * 100 * 4), 0)


if __name__ == "__main__":
    unittest.main()
