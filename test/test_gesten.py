"""Gesten auf dem Touchpad: Deutung und Vorgaben, ohne Bildschirm."""
import json
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import programme, tasten  # noqa: E402

try:
    from rastona import gesten
except ImportError:
    gesten = None
OPTIONEN = {o["id"]: o for s in json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8")) for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o}


@unittest.skipIf(gesten is None, "PyQt6 oder python-xlib fehlt")
class Gesten(unittest.TestCase):
    def wische(self, *schritte, dauer=1000, abgebrochen=False, start=1000):
        w = gesten.Wisch(3, start, 250)
        aus = [w.weiter(*s) for s in schritte] + [w.ende((start + dauer) % 2 ** 32, abgebrochen)]
        return [a for a in aus if a]

    def test_vier_richtungen_je_einmal(self):
        for s, r in (((-100, 5), "links"), ((100, -5), "rechts"), ((3, -100), "hoch"), ((3, 100), "runter")):
            self.assertEqual(self.wische(*[s] * 12), [r])

    def test_schraeg_wartet_auf_eine_klare_richtung(self):
        self.assertEqual(self.wische((-300, 290)), [])
        self.assertEqual(self.wische((-300, 290), (-300, 0)), ["links"])

    def test_schwung(self):
        self.assertEqual(self.wische((-150, 0), dauer=100), ["links"])
        self.assertEqual(self.wische((-150, 0), dauer=100, start=2 ** 32 - 50), ["links"])      # die Uhr des Servers läuft über
        self.assertEqual(self.wische((-150, 0), dauer=900), [])
        self.assertEqual(self.wische((-150, 0), dauer=100, abgebrochen=True), [])
        self.assertEqual(self.wische((-20, 0), dauer=100), [])

    def test_meldung_lesen(self):
        roh = struct.pack("=HIIIII4i4iHH4I4BI", 2, 77, 4, 1, 1, 0, 0, 0, 0, 0, 1 << 16, 2 << 16, -3 << 15, 5 << 16, 9, 0, *[0] * 8, 1)
        self.assertEqual(gesten.lies(roh), (4, 77, -1.5, 5.0, 1))

    def test_jede_geste_hat_eine_gueltige_vorgabe(self):
        for k in gesten.WISCHER.values():
            self.assertIn(OPTIONEN[k]["vor"], tasten.NAMEN, k)


class Nachbarn(unittest.TestCase):
    def test_touchegg_erkannt(self):
        for e, ja in (("/usr/bin/touchegg", True), ("touchegg", True), ("/usr/bin/touche", False), (None, False)):
            self.assertEqual(programme.macht_gesten(SimpleNamespace(get_executable=lambda e=e: e)), ja)


if __name__ == "__main__":
    unittest.main()
