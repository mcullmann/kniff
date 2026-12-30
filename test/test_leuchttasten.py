"""Leuchttasten: Erkennen der Tastatur, Bilder, Schutz und Wiederherstellen an einer nachgebauten Firmware."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
try:
    from rastona import leuchttasten as L
    from Xlib import X
except (ImportError, ValueError) as f:
    raise unittest.SkipTest(f"fehlt hier: {f}") from None
from rastona import skins, tasten  # noqa: E402

ZAHL = 108


class Nachbau:
    """Der Teil der Firmware, den Rastona anspricht, samt ihrer Eigenheiten. Unbekannte und schreibende Befehle lässt er auffliegen."""

    def __init__(self, neu=True, via=12, spalten=20):
        self.neu, self.via, self.spalten = neu, via, spalten
        self.licht = {1: [130], 2: [5], 3: [127], 4: [10, 200]}
        self.weise, self.arten = 1, [[3 + g, 1, 2, 3, 0, 0, 0, 0] + [0] * 16 if not a else [0] * 16 for g in (0, 1) for a in (0, 3)]
        self.farben = [b for i in range(ZAHL) for b in (i, 255 - i, 200)]
        self.bereiche = [i % 2 for i in range(ZAHL)]
        self.fragen = 0

    def bild(self):
        """Was man sieht: {Lämpchen: (Farbton, Sättigung)}; Bereich 0 ist dunkel."""
        assert self.licht[2] == [L.GEMISCHT] and self.arten == L.Tastatur.eigene_arten() and self.weise == 0
        return {i: tuple(self.farben[3 * i:3 * i + 2]) for i in range(ZAHL) if self.bereiche[i]}

    def alles(self):
        return json.dumps([self.licht, self.weise, self.arten, self.farben, self.bereiche])

    def frage(self, *b, kopf=2):
        self.fragen += 1
        assert len(b) <= 32 and all(0 <= x < 256 for x in b), b
        if b[0] == 1:
            a = [1, self.via >> 8, self.via & 255]
        elif b[0] in (7, 8) and b[1] == 3:
            if b[0] == 7:
                self.licht[b[2]] = list(b[3:3 + len(self.licht[b[2]])])
            a = [*b[:3], *self.licht[b[2]]]
        elif not self.neu:
            a = [0xFF, *b[1:]]
        elif b[0] == 0xA2:
            a = [0xA2, 0, 0x80]
        elif b[0] == 0xA3:
            a = [0xA3, 2]
        elif b[0] == 0x12:
            ab, n = b[1] << 8 | b[2], b[3]
            assert n <= 28
            a = [*b[:4], *self.belegung()[ab:ab + n]]
        elif b[0] == 0xA8:
            a = [0xA8, b[1], 0, *self.rgb(b[1], b[2:])]
        else:
            raise AssertionError(f"unbekannter Befehl {b}")
        return bytes(a).ljust(32, b"\0")

    def belegung(self):
        """Ebene 2: Buchstaben a bis t in der ersten Zeile, F1 bis F12 in der zweiten, sonst nichts."""
        codes = [*range(4, 24), *[0] * (self.spalten - 20), *range(0x3A, 0x46)]
        groesse = 6 * self.spalten
        return bytes(groesse * 4) + b"".join(c.to_bytes(2, "big") for c in codes + [0] * (groesse - len(codes)))

    def rgb(self, was, b):
        def teil(liste, je, hoechstens):
            assert b[0] + b[1] <= ZAHL and 1 <= b[1] <= hoechstens, "Nummern außerhalb: Die echte Tastatur überschriebe fremden Speicher"
            return slice(je * b[0], je * (b[0] + b[1])), b[2:2 + je * b[1]]
        if was == 5:
            return [ZAHL]
        if was == 6:
            assert int.from_bytes(bytes(b[1:4]), "little") == (1 << self.spalten) - 1
            return [i if (i := b[0] * self.spalten + s) < ZAHL else 255 for s in range(self.spalten)]
        if was == 7:
            return [self.weise]
        if was == 8:
            self.weise = b[0]
        elif was in (9, 10):
            wo, neu = teil(self.farben, 3, 9)
            if was == 9:
                return self.farben[wo]
            self.farben[wo] = neu
        elif was in (12, 13):
            wo, neu = teil(self.bereiche, 1, 28)
            if was == 12:
                return self.bereiche[wo]
            self.bereiche[wo] = neu
        elif was in (14, 15):
            i = b[0] * 2 + b[1] // 3
            assert (b[1], b[2]) in ((0, 3), (3, 2))
            if was == 14:
                return self.arten[i]
            self.arten[i] = list(b[3:3 + 8 * b[2]])
        else:
            raise AssertionError(f"Unterbefehl {was} schreibt in den festen Speicher oder ist unbekannt")
        return []


class Erkennen(unittest.TestCase):
    def geraet(self, w, name, kennung, beschreibung=L.ROHSEITE + b"\x09\x61"):
        o = Path(w, "sys/class/hidraw", name, "device")
        o.mkdir(parents=True)
        (o / "uevent").write_text(f"DRIVER=hid-generic\nHID_ID={kennung}\nHID_NAME=Test\n")
        (o / "report_descriptor").write_bytes(beschreibung)

    def test_nur_die_richtige_schnittstelle(self):
        with tempfile.TemporaryDirectory() as w:
            self.assertIsNone(L.finde(w))
            self.geraet(w, "hidraw0", "0003:00003434:00000163", b"\x05\x01\x09\x06")     # die Schnittstelle mit den Tastendrücken
            self.geraet(w, "hidraw1", "0003:0000046D:0000C33F")
            self.geraet(w, "hidraw2", "0003:00003434:00000999")
            self.geraet(w, "hidraw3", "0005:00003434:00000163")
            self.assertIsNone(L.finde(w))
            self.geraet(w, "hidraw7", "0003:00003434:00000163")
            self.assertEqual(L.finde(w), str(Path(w, "dev/hidraw7")))

    def test_neu_angesteckt_faellt_auf(self):
        with tempfile.TemporaryDirectory() as w:
            p = Path(w, "hidraw7")
            self.assertEqual(L.ort(str(p))[1], None)
            p.touch()
            alt = L.ort(str(p))
            self.assertEqual(L.ort(str(p)), alt)
            Path(w, "neu").touch()
            Path(w, "neu").rename(p)
            self.assertNotEqual(L.ort(str(p)), alt)

    def test_recht_nur_fuer_diese_modelle(self):
        r = (WURZEL / "paket/70-rastona-tastatur.rules").read_text("utf-8")
        self.assertIn("paket/70-rastona-tastatur.rules", (WURZEL / "paket/dateien.sh").read_text("utf-8"))
        self.assertIn('ENV{ID_USB_INTERFACE_NUM}=="01"', r)
        import fnmatch
        muster = r.split('ENV{ID_MODEL_ID}=="')[1].split('"')[0].split("|")
        self.assertEqual({m for m in range(0x10000) if any(fnmatch.fnmatchcase(f"{m:04x}", x) for x in muster)}, set(L.MODELLE))


class Sprechen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.zettel = Path(t.name, "licht.json")

    def test_nur_gewuenschtes_leuchtet_und_alles_kommt_zurueck(self):
        for art in (5, L.EINZELN, L.GEMISCHT):
            for hell in (20, 200):
                with self.subTest(art=art, hell=hell):
                    n = Nachbau()
                    n.licht[2], n.licht[1] = [art], [hell]
                    vorher = n.alles()
                    t = L.Tastatur(n, self.zettel)
                    self.assertEqual(n.alles(), vorher, "Das Kennenlernen ändert nichts")
                    t.zeige({3: (150, 255), 77: (0, 0)})
                    self.assertEqual(n.bild(), {3: (150, 255), 77: (0, 0)})
                    self.assertGreaterEqual(n.licht[1][0], 90, "Auch bei gedimmter Tastatur ist etwas zu sehen")
                    t.zeige({3: (150, 255), 4: (20, 255)})
                    self.assertEqual(n.bild(), {3: (150, 255), 4: (20, 255)})
                    t.zurueck()
                    if art != L.GEMISCHT:       # beim Umschalten holt die echte Firmware ihre Helligkeit selbst zurück
                        n.licht[1] = [hell]
                    self.assertEqual(n.alles(), vorher)

    def test_kleine_aenderung_bleibt_klein(self):
        n = Nachbau()
        t = L.Tastatur(n, self.zettel)
        voll = {i: (150, 255) for i in range(ZAHL)}
        t.zeige(voll)
        davor = n.fragen
        t.zeige(voll)
        self.assertLessEqual(n.fragen - davor, 1)
        davor = n.fragen
        t.zeige(voll | {50: (0, 255)})
        self.assertLessEqual(n.fragen - davor, 2)
        self.assertEqual(n.bild()[50], (0, 255))

    def test_belegung_der_eingestellten_ebene(self):
        t = L.Tastatur(Nachbau(), self.zettel)
        self.assertEqual(t.orte[38], [0])           # A
        self.assertEqual([t.orte[c] for c in L.F_REIHE], [[i] for i in range(20, 32)])

    def test_q6_he_hat_eine_spalte_mehr(self):
        """Sonst wäre ab der zweiten Zeile jede Taste verschoben."""
        self.assertEqual({m: n for m, n in L.MODELLE.items() if n != 20}, dict.fromkeys((0x0B60, 0x0B61, 0x0B62), 21))
        t = L.Tastatur(Nachbau(spalten=21), self.zettel, 21)
        self.assertEqual([t.orte[c] for c in (38, *L.F_REIHE)], [[0]] + [[i] for i in range(21, 33)])

    def test_nummern_ausserhalb_erreichen_die_tastatur_nie(self):
        n = Nachbau()
        t = L.Tastatur(n, self.zettel)
        t.zeige({-1: (1, 1), 107: (2, 2), 108: (3, 3), 255: (4, 4)})
        self.assertEqual(n.bild(), {107: (2, 2)})

    def test_wahl_an_der_tastatur_gilt(self):
        n = Nachbau()
        t = L.Tastatur(n, self.zettel)
        t.zeige({1: (1, 1)})
        n.licht[2] = [2]
        t.zurueck()
        self.assertEqual(n.licht[2], [2])

    def test_nach_absturz_gilt_der_zettel(self):
        n = Nachbau()
        vorher = n.alles()
        L.Tastatur(n, self.zettel).zeige({1: (1, 1)})
        t = L.Tastatur(n, self.zettel)
        t.zeige({2: (1, 1)})
        t.zurueck()
        n.licht[1] = [130]
        self.assertEqual(n.alles(), vorher)

    def test_kaputter_zettel(self):
        for unsinn in ("", "[]", "{}", '{"art": 900}', "null", '{"art": 5, "hell": 1, "tempo": 1, "weise": 0, "farbe": [1, 2], "farben": 3, "bereiche": [], "arten": [1, 2, 3, 4]}'):
            with self.subTest(unsinn):
                n = Nachbau()
                L.Tastatur(n, self.zettel).zeige({1: (1, 1)})
                self.zettel.write_text(unsinn)
                t = L.Tastatur(n, self.zettel)
                t.zeige({2: (1, 1)})
                t.zurueck()
                self.assertEqual(n.licht[2], [L.EINFARBIG])

    def test_alte_firmware(self):
        n = Nachbau(neu=False)
        t = L.Tastatur(n, self.zettel)
        self.assertTrue(t.lenkbar and not t.einzeln)
        vorher = n.alles()
        t.zeige_farbe((150, 255))
        self.assertEqual((n.licht[2], n.licht[4]), ([L.EINFARBIG], [150, 255]))
        t.zurueck()
        self.assertEqual(n.alles(), vorher)
        self.assertFalse(L.Tastatur(Nachbau(neu=False, via=9), self.zettel).lenkbar)


class Bilder(unittest.TestCase):
    WIN = X.Mod4Mask

    def test_nur_was_etwas_tut(self):
        belegt = {(24, self.WIN): "obenlinks", (10, self.WIN): "programm-1", (16, self.WIN): "programm-7", (39, self.WIN | X.ShiftMask): "ausschnitt"}
        b = L.tastenbild(belegt, self.WIN, lambda a: a != "programm-7")
        self.assertEqual(b[24], L.FARBEN["Fenster ordnen"])
        self.assertIn(10, b)
        self.assertNotIn(16, b)
        self.assertNotIn(39, b)
        self.assertEqual({b[c] for c in (50, 62, *L.WIN)}, {L.WEISS})     # Umschalt führt weiter
        self.assertNotIn(37, b)                                          # Strg nicht
        self.assertEqual(L.tastenbild(belegt, self.WIN | X.ShiftMask)[39], L.FARBEN["Aufnehmen"])

    def test_jede_gruppe_hat_eine_eigene_farbe(self):
        self.assertEqual(set(L.FARBEN), {g for g, _ in tasten.AKTIONEN})
        self.assertEqual(len(set(L.FARBEN.values())), len(L.FARBEN))

    def test_balken(self):
        self.assertEqual([len(L.balken(p)) for p in (1, 8, 9, 50, 100, 150)], [1, 1, 2, 6, 12, 12])
        for leer in (L.balken(0), L.balken(60, True)):
            self.assertEqual(leer, {L.F_REIHE[0]: (0, 255)})

    def test_welle_laeuft_von_links_nach_rechts(self):
        spalte = {i: i % 20 for i in range(ZAHL)}
        alt, neu = {i: (1, 1) for i in spalte}, {i: (9, 9) for i in spalte}
        bilder = list(L.welle(alt, neu, spalte))
        self.assertEqual({i % 20 for i, f in bilder[-1].items() if f != (9, 9)}, {19})      # danach zeigt der Aufrufer das fertige Bild
        self.assertEqual(set(bilder[5].values()), {(1, 1), L.WEISS, (9, 9)})

    def test_farbe_jedes_skins(self):
        self.assertEqual((L.farbton("#ff0000"), L.farbton("#888888")), ((0, 255), (0, 0)))
        for s in skins.lade_skins():
            with self.subTest(s["name"]):
                h, st = L.farbton(s["farben"]["akzent"])
                self.assertTrue(0 <= h < 256 and 0 <= st < 256)


if __name__ == "__main__":
    unittest.main()
