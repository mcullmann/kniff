"""Handy als Bildschirm, Webcam und Mikrofon: was sich ohne Handy prüfen lässt."""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import handybild as h  # noqa: E402

AUFTRAG = {"art": "webcam", "geraet": "R5", "seite": "front", "mikro": True, "drehung": 0, "pin": "", "titel": "Webcam"}


class Nachsehen(unittest.TestCase):
    def test_liste(self):
        t = ("* daemon not running; starting now at tcp:5037\nList of devices attached\nR5CT  device usb:1-1 product:a54 model:SM_A546B device:a54x transport_id:1\n"
             "AB12\tunauthorized usb:1-2 transport_id:2\nCD34 no permissions (missing udev rules?); see [http://developer.android.com]\n\n")
        self.assertEqual([(g["id"], g["zustand"], g["name"]) for g in h.lies_liste(t)], [("R5CT", "device", "SM A546B"), ("AB12", "unauthorized", ""), ("CD34", "no permissions", "")])
        self.assertEqual(h.lies_liste("List of devices attached\n\n"), [])

    def test_lage(self):
        g = lambda z: [{"id": "a", "zustand": z, "name": ""}]
        android, apfel = [{"apfel": False}], [{"apfel": True}]
        self.assertEqual([h.lage(g(z), android) for z in ("device", "unauthorized", "no permissions", "offline")], ["da", "frage", "rechte", "warte"])
        self.assertEqual([h.lage([], u) for u in (android, apfel, [])], ["aus", "apfel", "kein"])

    def test_fassung(self):
        self.assertEqual([h.neu_genug(t) for t in ("scrcpy 1.25 <https://…>", "scrcpy 2.1", "scrcpy 2.2", "scrcpy v5.2", "")], [False, False, True, True, False])

    def test_kamera(self):
        with tempfile.TemporaryDirectory() as o:
            def neu(name, wort, schleife):
                (Path(o) / name).mkdir()
                (Path(o) / name / "name").write_text(wort + "\n")
                if schleife:
                    (Path(o) / name / "max_openers").write_text("10\n")
            neu("video0", "Integrated Camera", False)
            self.assertEqual(h.kamera(o), "")
            neu("video2", "OBS Virtual Camera", True)
            self.assertEqual(h.kamera(o), "/dev/video2")
            neu("video7", h.KAMERANAME, True)
            self.assertEqual(h.kamera(o), "/dev/video7")

    def test_kameraname_passt_zum_skript(self):
        self.assertIn(f'card_label="{h.KAMERANAME}"', (WURZEL / "paket/handybild-holen").read_text("utf-8"))
        qml = (WURZEL / "rastona/qml/handy/Handy.qml").read_text("utf-8")
        for n in (h.KAMERANAME, h.MIKRONAME):
            self.assertIn(f"„{n}“", qml)

    def test_anschluss_liegt_in_der_freigabe(self):
        self.assertTrue(1714 <= h.PORT and h.PORT + 2 <= 1764)
        self.assertIn("1714:1764", (WURZEL / "paket/handy-firewall").read_text("utf-8"))


class Befehle(unittest.TestCase):
    def test_webcam(self):
        b = h.befehl(AUFTRAG, "scrcpy", "/dev/video7")
        self.assertIn("--v4l2-sink=/dev/video7", b)
        self.assertIn("--audio-source=mic", b)
        self.assertFalse([x for x in b if "orientation" in x])
        b = h.befehl({**AUFTRAG, "mikro": False, "drehung": 90, "seite": "back"}, "scrcpy", "/dev/video7")
        self.assertTrue({"--no-audio", "--capture-orientation=90", "--camera-facing=back"} <= set(b))

    def test_schirm_ohne_kamera(self):
        self.assertFalse([x for x in h.befehl({**AUFTRAG, "art": "schirm"}, "scrcpy", "/dev/video7") if "camera" in x or "v4l2" in x])

    def test_iphone_nur_mit_code(self):
        b = h.befehl({**AUFTRAG, "art": "iphone", "pin": "4711", "titel": "PC"})
        self.assertNotIn("4711", " ".join(b))       # Befehlszeilen sind für alle Konten lesbar
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": o}):
            p = h.startdatei("4711")
            self.assertEqual((p.read_text(), p.stat().st_mode & 0o777), ("pin 4711\n", 0o600))
        self.assertEqual(b[b.index("-p") + 1], str(h.PORT))

    def test_erklaerungen(self):
        self.assertEqual(h.erklaere("egal", 0), "")
        for text, wort in (("ERROR: Camera mirroring is not supported before Android 12", "Android 12"), ("[server] ERROR: Camera error: in use", "besetzt"), ("WARN: Device disconnected", "Kabel"),
                           ("ERROR: Failed to open output device: /dev/video7", "virtuelle Kamera"), ("sonst was", "Kabel")):
            self.assertIn(wort, h.erklaere(text, 1), text)
        self.assertNotIn("Kabel", h.erklaere("sonst was", 1, "iphone"))
        self.assertIn("avahi-daemon", h.erklaere("*** ERROR: No DNS-SD Server found (DNSServiceRegister call returned kDNSServiceErr_Unknown)", 0, "iphone"))


class Laden(unittest.TestCase):
    def paket(self, o):
        d = io.BytesIO()
        with tarfile.open(fileobj=d, mode="w:gz") as t:
            i = tarfile.TarInfo(f"scrcpy-linux-x86_64-v{h.FASSUNG}/scrcpy")
            i.size, i.mode = 2, 0o755
            t.addfile(i, io.BytesIO(b"ok"))
        p = Path(o) / "p.tar.gz"
        p.write_bytes(d.getvalue())
        return p

    def test_nur_mit_richtiger_summe(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_DATA_HOME": o}):
            p = self.paket(o)
            with mock.patch.object(h, "QUELLE", p.as_uri()):
                with self.assertRaises(ValueError):
                    h.lade(lambda _n: None)
                self.assertIsNone(h.eigenes())
                self.assertEqual(list(h.ordner().iterdir()), [])
                with mock.patch.object(h, "SUMME", hashlib.sha256(p.read_bytes()).hexdigest()):
                    h.lade(lambda _n: None)
            self.assertTrue(os.access(h.eigenes(), os.X_OK))


class Stand(unittest.TestCase):
    def test_vergangenes_zaehlt_nicht(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": o}):
            self.assertEqual(h.stand(), {})
            h.merke_stand("schirm", "laeuft")       # dieser Vorgang heißt nicht handybild
            d = Path(o) / "rastona-handybild.json"
            d.write_text(json.dumps({"pid": 1 << 22, "art": "schirm", "stand": "laeuft", "text": ""}))
            self.assertEqual(h.stand(), {})
            h.merke_stand("webcam", "fehler", "Weg")
            self.assertEqual(h.stand()["text"], "Weg")      # ein Fehler bleibt stehen, bis ihn jemand gesehen hat
            h.beende()
            self.assertEqual(h.stand(), {})
            d.write_text("[")
            self.assertEqual(h.stand(), {})

    def test_begleiter_raeumt_auf(self):
        """Ein nachgebautes scrcpy: „läuft“ erscheint sofort, nach dem Beenden bleibt nichts übrig."""
        with tempfile.TemporaryDirectory() as o:
            for n, t in (("scrcpy", 'if [ "$1" = --version ]; then echo "scrcpy 5.2"; exit; fi\necho "INFO: Texture: 540x1170"; exec sleep 30'), ("adb", "exit 0")):
                (Path(o) / n).write_text("#!/bin/sh\n" + t + "\n")
                (Path(o) / n).chmod(0o755)
            with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": o, "XDG_DATA_HOME": o, "PATH": o + ":" + os.environ["PATH"]}):
                h.starte({**AUFTRAG, "art": "schirm"})
                import time
                ende = time.monotonic() + 10
                while h.stand().get("stand") != "laeuft" and time.monotonic() < ende:
                    time.sleep(.05)
                self.assertEqual(h.stand().get("stand"), "laeuft")
                h.beende()
                self.assertEqual(h.stand(), {})
                self.assertNotEqual(subprocess.run(["pgrep", "-f", "serial=R5"], capture_output=True).returncode, 0)


class Einrichten(unittest.TestCase):
    def test_skript(self):
        s = WURZEL / "paket/handybild-holen"
        self.assertEqual(subprocess.run(["sh", "-n", s]).returncode, 0)
        self.assertEqual(subprocess.run(["sh", s, "quatsch"], capture_output=True).returncode, 2)

    def test_skripte_bleiben_ausfuehrbar(self):
        """deb-bauen nimmt allen Dateien das Recht zum Ausführen, außer den dort genannten."""
        import fnmatch
        ohne = re.findall(r"! -name '?([^' ]+)'?", next(z for z in (WURZEL / "paket/deb-bauen").read_text("utf-8").splitlines() if "chmod 644" in z))
        alle = re.findall(r'install -m 755 \S+ "\$z/usr/share/rastona/([^"/]+)"', (WURZEL / "paket/dateien.sh").read_text("utf-8"))
        self.assertIn("handybild-holen", alle)
        self.assertEqual([n for n in alle if not any(fnmatch.fnmatch(n, m) for m in ohne)], ["picom-nur-hier"])       # ruft das Paket mit sh auf

    def test_kommt_ins_paket(self):
        with tempfile.TemporaryDirectory() as o:
            subprocess.run(["sh", WURZEL / "paket/dateien.sh", WURZEL, o], check=True)
            self.assertTrue(os.access(Path(o) / "usr/share/rastona/handybild-holen", os.X_OK))
            regel = (Path(o) / "usr/lib/udev/rules.d/70-rastona-handy.rules").read_text("utf-8")
            self.assertRegex(regel, re.compile(r'^ACTION!="remove".*TAG\+="uaccess"$', re.M))


if __name__ == "__main__":
    unittest.main()
