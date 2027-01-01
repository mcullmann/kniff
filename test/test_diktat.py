"""Diktieren: Auswahl der Spracherkennung, Laden, Teilen langer Aufnahmen und das Gespräch mit dem Helfer. Ohne Modell und ohne Internet."""
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import diktat  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None


class Diktat(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)
        for p in (mock.patch.dict(os.environ, {"XDG_DATA_HOME": t.name}), mock.patch.object(diktat, "VORSCHLAG", self.o / "vorschlag"),
                  mock.patch.object(diktat, "geht", lambda m: m in self.laeuft), mock.patch.object(diktat, "arbeitsspeicher", lambda: self.ram)):
            p.start()
            self.addCleanup(p.stop)
        self.laeuft, self.ram = ("parakeet", "whisper"), 15900

    def geladen(self, modell):
        motor, m = diktat.orte(modell)
        motor.mkdir(parents=True)
        for d in [m / n for n in diktat.TEILE] if modell == "parakeet" else [m]:
            d.parent.mkdir(parents=True, exist_ok=True)
            d.touch()

    def test_liste(self):
        zeilen = [z for z in diktat.LISTE.read_text("utf-8").splitlines() if z and not z.startswith("#")]
        self.assertEqual([m["id"] for m in diktat.modelle()], ["parakeet", "whisper"])
        self.assertEqual(len(zeilen), 2)
        self.assertEqual(diktat.modelle()[-1]["ab"], 0, "Das letzte Modell muss für jeden Rechner taugen")
        for m in diktat.modelle():
            gross = sum(g for _, g in diktat.TEILE.values()) + diktat.MOTORGROESSE if m["id"] == "parakeet" else diktat.MODELL[2] + diktat.RADGROESSE
            self.assertAlmostEqual(m["mb"], gross / 1e6, delta=5)

    def test_empfehlung(self):
        for ram, gut in ((1900, "whisper"), (3800, "whisper"), (5700, "parakeet"), (7600, "parakeet"), (15900, "parakeet"), (0, "whisper")):
            self.assertEqual(diktat.empfehlung(ram), gut, ram)
        self.laeuft = ("whisper",)
        self.assertEqual(diktat.empfehlung(15900), "whisper")
        self.laeuft = ()
        self.assertEqual((diktat.modelle(), diktat.empfehlung()), ([], "whisper"))

    def test_wahl(self):
        self.assertEqual(diktat.wahl(), "parakeet")
        self.geladen("whisper")
        self.assertEqual(diktat.wahl(), "whisper", "Wer Whisper schon hat, diktiert ohne Nachladen weiter")
        self.geladen("parakeet")
        self.assertEqual(diktat.wahl(), "parakeet")
        diktat.VORSCHLAG.write_text("whisper\n")
        self.assertEqual(diktat.wahl(), "whisper")
        self.assertEqual(diktat.wahl("parakeet"), "parakeet", "Die eigene Einstellung geht vor")
        diktat.VORSCHLAG.write_bytes(b"\xff\xfe quatsch")
        self.assertEqual(diktat.wahl("quatsch"), "parakeet")
        self.laeuft = ("whisper",)
        self.assertEqual(diktat.wahl("parakeet"), "whisper", "Was hier nicht läuft, gilt nicht")

    def test_loeschen(self):
        self.geladen("whisper")
        self.geladen("parakeet")
        diktat.loesche("parakeet")
        self.assertEqual([diktat.bereit(m) for m in ("parakeet", "whisper")], [False, True])
        diktat.loesche("whisper")
        for m in ("parakeet", "whisper"):       # auch von abgebrochenen Downloads bleibt nichts
            for rest in (f"{m}.whl", f"{m}.teil", "modell.teil"):
                (diktat.ordner() / rest).write_text("halb")
            (Path(f"{diktat.orte(m)[0]}.neu")).mkdir()
            diktat.loesche(m)
        self.assertEqual(list(diktat.ordner().iterdir()), [])

    @unittest.skipUnless(np, "numpy fehlt")
    def test_laden_und_fortsetzen(self):
        rad = io.BytesIO()
        with zipfile.ZipFile(rad, "w") as z:
            z.writestr("onnxruntime/__init__.py", "")
        netz = {n: n.encode() * 50 for n in diktat.TEILE}
        geholt = []

        def oeffne(adresse, timeout):
            name = adresse.rsplit("/", 1)[1]
            geholt.append(name)
            return io.BytesIO(rad.getvalue() if name.endswith(".whl") else netz[name])
        h = lambda b: hashlib.sha256(b).hexdigest()      # noqa: E731
        teile = {n: (h(b), len(b)) for n, b in netz.items()}
        netz["vocab.txt"] = b"verfaelscht"
        with mock.patch.object(diktat, "TEILE", teile), mock.patch.object(diktat, "rad", lambda m: ("a/b", h(rad.getvalue()))), \
                mock.patch("urllib.request.urlopen", oeffne), mock.patch("sys.stdout", io.StringIO()) as aus:
            with self.assertRaises(ValueError):
                diktat.laden("parakeet")
            self.assertFalse(diktat.bereit("parakeet"))
            netz["vocab.txt"] = b"vocab.txt" * 50
            geholt.clear()
            diktat.laden("parakeet")
            self.assertEqual(geholt, ["vocab.txt"], "Der zweite Versuch holt nur, was fehlt")
            self.assertTrue(diktat.bereit("parakeet"))
            self.assertTrue(aus.getvalue().endswith("100\n"))
            self.assertEqual([p for p in diktat.ordner().rglob("*") if p.suffix in (".teil", ".whl", ".neu")], [])

    @unittest.skipUnless(np, "numpy fehlt")
    def test_volle_platte(self):
        with mock.patch("shutil.disk_usage", lambda _: mock.Mock(free=100_000_000)), self.assertRaisesRegex(ValueError, "zu wenig Platz"):
            diktat.laden("whisper")

    @unittest.skipUnless(np, "numpy fehlt")
    def test_stuecke(self):
        ton = np.full(75 * 16000, .3, np.float32)
        ton[25 * 16000:25 * 16000 + 4000] = 0
        teile = list(diktat.stuecke(ton))
        self.assertEqual(sum(map(len, teile)), len(ton))
        self.assertTrue(25 * 16000 < len(teile[0]) < 25 * 16000 + 4000, "Geschnitten wird in der Pause")
        self.assertTrue(all(0 < len(t) <= diktat.STUECK * 16000 for t in teile))
        self.assertEqual([len(t) for t in diktat.stuecke(ton[:16000])], [16000])

    @unittest.skipUnless(np, "numpy fehlt")
    def test_bleibe(self):
        def lies(ton):
            if len(ton) == 6000:
                raise RuntimeError("kaputt")
            return f"Größe {len(ton)}"
        ton = lambda n: np.full(n, 9000, np.int16).tobytes()     # noqa: E731
        stumm = bytes(20000)
        ein = b"".join(struct.pack("<I", len(b)) + b for b in (ton(5000), ton(6000), stumm, ton(7000))) + b"\x01"
        aus = io.StringIO()
        with mock.patch.object(diktat, "whisper", lambda s, schnell=False: lies):
            diktat.bleibe("de", "whisper", io.BytesIO(ein), aus)
        self.assertEqual([json.loads(z) for z in aus.getvalue().splitlines()], [{"text": "Größe 5000"}, {"fehler": "kaputt"}, {"text": ""}, {"text": "Größe 7000"}])

    def test_aufruf_ohne_rastona(self):
        """Der Assistent beim Einrichten ruft die Datei direkt auf, bevor Rastona da ist."""
        aus = subprocess.run([sys.executable, "-I", diktat.__file__, "empfehlung"], capture_output=True, text=True, check=True).stdout
        self.assertIn(aus.strip(), ("parakeet", "whisper"))
        self.assertEqual(subprocess.run([sys.executable, "-I", diktat.__file__, "quatsch"], capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
