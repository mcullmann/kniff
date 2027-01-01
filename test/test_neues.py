"""Neuerungen nach einem Update: wann die Karte erscheint und ob die Einträge passen."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import tasten  # noqa: E402

try:
    from rastona import neues
    from rastona.shell import Kern
except ImportError:
    neues = None

LISTE = json.loads((WURZEL / "rastona/daten/neues.json").read_text("utf-8"))


@unittest.skipIf(neues is None, "PyQt6 fehlt")
class Karte(unittest.TestCase):
    ALLE = [{"fassung": f, "name": f} for f in ("0.10.0", "0.9.1", "0.9.0", "0.8.0")]

    def namen(self, gesehen):
        return [n["name"] for n in neues.ungesehen(self.ALLE, gesehen)]

    def test_alles_seit_der_letzten_fassung(self):
        self.assertEqual(self.namen("0.9.0"), ["0.10.0", "0.9.1"])      # 10 ist mehr als 9

    def test_nichts_neues(self):
        self.assertEqual(self.namen("0.10.0"), [])
        self.assertEqual(self.namen("0.11.0"), [])      # nach einem Rückweg

    def test_vorher_ohne_diese_karte(self):
        for kaputt in ("", "unbekannt", "0..1"):
            self.assertEqual(self.namen(kaputt), ["0.10.0", "0.9.1", "0.9.0", "0.8.0"][:neues.KARTE])

    def test_leere_liste(self):
        self.assertEqual(neues.ungesehen([], ""), [])

    def test_neueste_zuerst_und_nichts_abgewaehltes(self):
        alle = neues.lies_neues(ohne=set())
        zahlen = [neues.zahl(n["fassung"]) for n in alle]
        self.assertEqual(zahlen, sorted(zahlen, reverse=True))
        with mock.patch.object(neues.json, "loads", return_value=[{"fassung": "1.0", "funktion": "film"}, {"fassung": "1.1"}]):
            self.assertEqual(neues.lies_neues(ohne={"film"}), [{"fassung": "1.1"}])


class Eintraege(unittest.TestCase):
    def test_form(self):
        zeichen = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        kennungen = {z.split("|")[0].strip() for z in (WURZEL / "rastona/daten/funktionen.txt").read_text("utf-8").splitlines() if z.strip() and z[0] != "#"}
        for n in LISTE:
            with self.subTest(n["name"]):
                self.assertLessEqual(set(n), {"fassung", "name", "bild", "kurz", "tun", "funktion"})
                self.assertRegex(n["fassung"], r"^\d+\.\d+\.\d+$")
                self.assertIn(f'"{n["bild"]}": \'', zeichen)
                self.assertLessEqual(len(n["name"]), 40)
                self.assertLessEqual(len(n["kurz"].split()), 18)
                self.assertRegex(n["kurz"], r"[.!?]$")
                if "funktion" in n:
                    self.assertIn(n["funktion"], kennungen)
                if neues and isinstance(n.get("tun"), str):
                    self.assertTrue(Kern.kennt(n["tun"]), n["tun"])

    def test_namen_sind_eindeutig(self):
        """Der Knopf findet seinen Eintrag über den Namen."""
        self.assertEqual(len({n["name"] for n in LISTE}), len(LISTE))

    def test_keine_fassung_aus_der_zukunft(self):
        jetzt = tuple(map(int, (WURZEL / "paket/fassung").read_text("utf-8").strip().split(".")))
        for n in LISTE:
            self.assertLessEqual(tuple(map(int, n["fassung"].split("."))), jetzt, f"{n['name']}: paket/fassung ist noch niedriger")

    def test_liste_laesst_sich_oeffnen(self):
        self.assertIn("neues", tasten.NAMEN)


if __name__ == "__main__":
    unittest.main()
