import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rastona import design, fensterplatz, holen
from rastona.gleiten import stand, weich
from rastona.programme import enthaelt


class Bewegung(unittest.TestCase):
    def test_sanfter_anfang_und_schluss(self):
        self.assertEqual((weich(-1), weich(0), weich(1), weich(2)), (0, 0, 1, 1))
        werte = [weich(i / 50) for i in range(51)]
        self.assertEqual(werte, sorted(werte), "nie zurück, also kein Nachfedern")
        self.assertLess(werte[1], .001)
        self.assertGreater(werte[49], .999)

    def test_nie_ein_loch(self):
        for i in range(101):
            _, bild, fenster = stand(i / 100, (0, 0), (100, 50))
            self.assertGreater(1 - (1 - bild) * (1 - fenster), .95, "sonst schiene der Schreibtisch durch")
        self.assertEqual(stand(0, (0, 0), (100, 50))[0], (0, 0))
        self.assertEqual(stand(1, (0, 0), (100, 50)), ((100, 50), 0, 1))


class LetzterPlatz(unittest.TestCase):
    def test_nur_gewaehlte_lagen(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.object(design, "ordner", lambda: Path(o)), mock.patch.dict(design.WAHL, {"fenster.wo": "zuletzt"}):
            self.assertIsNone(fensterplatz.letzter("rastona-dateien"))
            (Path(o) / "fensterplaetze.json").write_text(json.dumps({
                "rastona-dateien": {"r": [10, 20, 900, 600], "platz": "", "eigen": False}, "x": {"r": [10, 20, 900, 600], "platz": "", "eigen": True}}))
            self.assertEqual(list(fensterplatz.letzter("rastona-dateien")), [10, 20, 900, 600])
            self.assertIsNone(fensterplatz.letzter("x"))
            with mock.patch.dict(design.WAHL, {"fenster.wo": "mitte"}):
                self.assertIsNone(fensterplatz.letzter("rastona-dateien"))


class Suche(unittest.TestCase):
    def test_kurze_woerter_nur_am_wortanfang(self):
        self.assertFalse(enthaelt("automatik", "oma"))
        self.assertTrue(enthaelt("arbeitsspeicher (ram)", "ram"))
        self.assertTrue(enthaelt("rastona-terminal", "ter"))
        self.assertTrue(enthaelt("bildschirmfoto", "foto"))

    def test_orte(self):
        d = {"results": [dict(name="Kassel", admin1=a, country=b, country_code=c, latitude=1, longitude=2) for a, b, c in
                         (("Gauteng", "Südafrika", "ZA"), ("Hessen", "Deutschland", "DE"), ("Hessen", "Deutschland", "DE"))]}
        with mock.patch.object(holen, "json_von", return_value=d), mock.patch.dict(os.environ, {"LC_ALL": "", "LANG": "de_DE.UTF-8"}):
            self.assertEqual([o["wo"] for o in holen.orte({"name": "Kassel"})["orte"]], ["Hessen, Deutschland", "Gauteng, Südafrika"])


if __name__ == "__main__":
    unittest.main()
