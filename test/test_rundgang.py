"""Rundgang beim ersten Start: wann er erscheint und ob seine Karten passen."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import einstellungen  # noqa: E402

try:
    from rastona import rundgang
except ImportError:
    rundgang = None


@unittest.skipIf(rundgang is None, "PyQt6 fehlt")
class ErsterStart(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.datei = Path(ordner.name) / "einstellungen.json"

    def frage(self, **mehr):
        return rundgang.erster_start(einstellungen.Einstellungen(self.datei), **mehr)

    def test_neues_konto(self):
        self.assertTrue(self.frage())

    def test_vorher_nur_im_terminal_eingestellt(self):
        e = einstellungen.Einstellungen(self.datei)
        e["skin"] = "papier"
        e.speichern()
        self.assertTrue(self.frage())

    def test_wer_rastona_schon_nutzt_wird_nicht_gestoert(self):
        self.datei.write_text('{"skin": "glas", "leiste": [], "willkommen": false}')
        self.assertFalse(self.frage())

    def test_defekte_einstellungen_sind_kein_erster_start(self):
        self.datei.write_text("{kaputt")
        self.assertFalse(self.frage())
        self.assertFalse(self.frage())      # auch beim nächsten Mal nicht, die Datei liegt jetzt daneben

    def test_notstart(self):
        self.assertFalse(self.frage(notstart=True))

    def test_stand_uebersteht_das_speichern(self):
        e = einstellungen.Einstellungen(self.datei)
        e["rundgang"] = rundgang.OFFEN
        e.speichern()
        self.assertEqual(einstellungen.Einstellungen(self.datei)["rundgang"], rundgang.OFFEN)


class Karten(unittest.TestCase):
    karten = json.loads((WURZEL / "rastona/daten/rundgang.json").read_text("utf-8"))["karten"]

    def test_form_und_laenge(self):
        bilder = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        befehle = (WURZEL / "rastona/__main__.py").read_text("utf-8")
        for k in self.karten:
            with self.subTest(k.get("id")):
                self.assertEqual(set(k) - {"funktion"}, {"id", "zeichen", "titel", "text", "knopf", "befehl"})
                self.assertLessEqual(len(k["titel"]), 40)
                self.assertLessEqual(len(k["text"]), 180)
                self.assertLessEqual(len(re.findall(r"[.!?](?:\s|$)", k["text"])), 2, "höchstens zwei Sätze")
                self.assertLessEqual(len(k["knopf"]), 16)
                self.assertIn(f'"{k["zeichen"]}": \'', bilder)
                self.assertIn(f'a[0] == "{k["befehl"][0]}"', befehle, "diesen Befehl kennt rastona nicht")
        self.assertEqual(len({k["id"] for k in self.karten}), len(self.karten))

    @unittest.skipIf(rundgang is None, "PyQt6 fehlt")
    def test_abgewaehltes_wird_nicht_vorgestellt(self):
        with mock.patch.object(rundgang.system, "abgewaehlt", return_value={"backup"}):
            da = {k["id"] for k in rundgang.lies_karten()}
        self.assertEqual({k["id"] for k in self.karten} - da, {"backup"})

    def test_paket(self):
        s = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for d in ("rastona-rundgang.desktop", "rastona-rundgang.svg"):
            self.assertTrue((WURZEL / "paket" / d).exists())
            self.assertIn("paket/" + d, s)


if __name__ == "__main__":
    unittest.main()
