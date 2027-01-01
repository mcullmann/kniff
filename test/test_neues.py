"""Neuerungen nach einem Update: wann die Karte erscheint und ob die Einträge passen."""
import json
import re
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

DATEN = WURZEL / "rastona/daten"
LISTE = json.loads((DATEN / "neues.json").read_text("utf-8"))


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
    def ziel(self, tun):
        """Führt der Knopf genau dorthin, wo das Neue steckt?"""
        if not isinstance(tun, str):
            return
        art, _, rest = tun.partition(":")
        self.assertNotIn(tun, ("zeit", "erste-schritte", "skins", "einstellungen"), "zu ungenau: widgets, kurs:…, skin:… oder einstellungen:SEITE:OPTION")
        if art == "einstellungen":
            seite, _, option = rest.partition(":")
            seiten = {s["id"]: {o["id"] for t in s["teile"] for o in t.get("optionen", [])} for s in json.loads((DATEN / "system.json").read_text("utf-8"))}
            self.assertIn(seite, seiten)
            self.assertTrue(option == "" or option in seiten[seite], option)
        elif art == "kurs":
            self.assertIn(rest, ("neu", "netz", "ki", "erfolge", "anleitungen"))
        elif art == "skin":
            self.assertTrue(list((DATEN / "skins").glob(f"*-{rest}.json")))
        elif art == "widgets":
            self.assertEqual(rest, "verwalten")
        elif neues:
            self.assertTrue(Kern.kennt(tun), tun)

    def test_form(self):
        zeichen = (WURZEL / "rastona/bilder.py").read_text("utf-8")
        kennungen = {z.split("|")[0].strip() for z in (WURZEL / "rastona/daten/funktionen.txt").read_text("utf-8").splitlines() if z.strip() and z[0] != "#"}
        arten = {a["art"] for a in json.loads((DATEN / "widgets.json").read_text("utf-8"))}
        anleitungen = {a["id"] for a in json.loads((DATEN / "anleitungen.json").read_text("utf-8"))["anleitungen"]}
        for n in LISTE:
            with self.subTest(n["name"]):
                self.assertLessEqual(set(n), {"fassung", "name", "bild", "kurz", "lang", "tun", "widgets", "anleitung", "funktion"})
                self.assertTrue(1 <= len(n["lang"]) <= 3, "„lang“ erklärt in ein bis drei Zeilen, was genau neu ist")
                for s in n["lang"]:
                    self.assertLessEqual(len(s.split()), 20, s)
                    self.assertRegex(s, r"[.!?:]$")
                    for a in re.findall(r"\{t:([\w-]+)\}", s):
                        self.assertIn(a, tasten.NAMEN)
                self.assertLessEqual(set(n.get("widgets", [])), arten)
                if "anleitung" in n:
                    self.assertIn(n["anleitung"], anleitungen)
                self.ziel(n.get("tun"))
                self.assertRegex(n["fassung"], r"^\d+\.\d+\.\d+$")
                self.assertIn(f'"{n["bild"]}": \'', zeichen)
                self.assertLessEqual(len(n["name"]), 40)
                self.assertLessEqual(len(n["kurz"].split()), 18)
                self.assertRegex(n["kurz"], r"[.!?]$")
                if "funktion" in n:
                    self.assertIn(n["funktion"], kennungen)

    def test_namen_sind_eindeutig(self):
        """Der Knopf findet seinen Eintrag über den Namen."""
        self.assertEqual(len({n["name"] for n in LISTE}), len(LISTE))

    @unittest.skipUnless(neues, "PyQt6 fehlt")
    def test_knopf_fuehrt_ans_ziel(self):
        """Jede Form von „tun“ ruft genau das auf, was sie verspricht."""
        k = mock.Mock()
        n = mock.Mock(k=k, skin_="")
        for tun, erwartet in (("einstellungen:ki:ki.stufe", mock.call.oeffne_einstellungen("ki", "ki.stufe")), ("einstellungen:hilfe:", mock.call.oeffne_einstellungen("hilfe", "")),
                              ("kurs:netz", mock.call.anfang.fuehre("netz")), ("skin:klarsicht", mock.call.tue("skins")), ("sprache", mock.call.tue("sprache")), (["bildtext"], mock.call.starte_rastona("bildtext"))):
            with self.subTest(tun):
                k.reset_mock()
                n.alle_ = [{"name": "x", "tun": tun}]
                neues.Neues.probiere(n, "x")
                self.assertIn(erwartet, k.mock_calls)
        self.assertEqual(n.skin_, "klarsicht")

    def test_keine_fassung_aus_der_zukunft(self):
        jetzt = tuple(map(int, (WURZEL / "paket/fassung").read_text("utf-8").strip().split(".")))
        for n in LISTE:
            self.assertLessEqual(tuple(map(int, n["fassung"].split("."))), jetzt, f"{n['name']}: paket/fassung ist noch niedriger")

    def test_liste_laesst_sich_oeffnen(self):
        self.assertIn("neues", tasten.NAMEN)


if __name__ == "__main__":
    unittest.main()
