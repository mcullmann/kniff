"""„Leichter bedienen“: Rechenwege von Lupe, Verweilklick und Bildschirmtastatur, Karten und starker Kontrast."""
import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
try:
    from rastona import bildtastatur, eintaste, geraete, hilfen, hilfsfenster, knoepfe, lupe, ruhighand, untertitel, verweilen
    from Xlib import XK
except ImportError as f:
    raise unittest.SkipTest(f"fehlt hier: {f}") from None
from rastona import design, skins, sperre, tasten  # noqa: E402
from rastona.regelung import OPTIONEN  # noqa: E402


def K(name):
    return name if isinstance(name, int) else XK.string_to_keysym(name)


class Lupe(unittest.TestCase):
    def test_ausschnitt_bleibt_im_erlaubten(self):
        grenzen = (0, 300, 1600, 600)
        for ziel in ((0, 0), (1599, 899), (800, 600), (5000, -20)):
            x, y, b, h = lupe.ausschnitt(ziel, (640, 120), grenzen)
            self.assertEqual((b, h), (640, 120))
            self.assertTrue(0 <= x and x + b <= 1600 and 300 <= y and y + h <= 900, (ziel, x, y))

    def test_kleines_fenster_verdeckt_nie_seinen_ausschnitt(self):
        """Sonst vergrößerte die Lupe sich selbst."""
        schirm, groesse = (0, 0, 1366, 768), (520, 300)
        for x in range(0, 1366, 61):
            for y in range(0, 768, 47):
                a = lupe.ausschnitt((x, y), (208, 120), schirm)
                ox, oy = lupe.neben((x, y), a, groesse, schirm)
                self.assertTrue(ox >= a[0] + a[2] or ox + 520 <= a[0] or oy >= a[1] + a[3] or oy + 300 <= a[1], (x, y))
                self.assertTrue(0 <= ox and ox + 520 <= 1366 and 0 <= oy and oy + 300 <= 768, (x, y))


class Verweilen(unittest.TestCase):
    def test_klickt_einmal_und_erst_nach_bewegung_wieder(self):
        u = verweilen.Uhrwerk(1, 10)
        self.assertEqual([u.neu(5, 5, t) for t in (0, 1, 5)], [0, 0, 0], "ohne Bewegung darf nichts geschehen")
        self.assertEqual(u.neu(100, 5, 6), 0)
        self.assertAlmostEqual(u.neu(104, 8, 6.5), .5)       # Zittern zählt nicht
        self.assertEqual(u.neu(100, 5, 7.1), 1)
        self.assertEqual([u.neu(101, 5, t) for t in (7.2, 9)], [0, 0])
        u.neu(200, 5, 10)
        self.assertEqual(u.neu(200, 5, 11), 1)

    def test_eigener_klick_setzt_zurueck(self):
        u = verweilen.Uhrwerk(1, 10)
        u.neu(0, 0, 0)
        u.neu(50, 0, 1)
        u.von_vorn(50, 0, 1.5)
        self.assertEqual(u.neu(50, 0, 9), 0)


class Tastatur(unittest.TestCase):
    def test_zeichen(self):
        for name, soll in (("a", "a"), ("adiaeresis", "ä"), (0x20ac, "€"), (0xfe51, "´"), ("Shift_L", ""), ("space", "")):
            self.assertEqual(bildtastatur.zeichen(K(name)), soll, name)
        self.assertEqual(bildtastatur.zeichen(0), "")

    def test_ebenen(self):
        e = [K("e"), K("E"), K("e"), K("E"), 0x20ac, 0x20ac]
        self.assertEqual(bildtastatur.ebenen(e), ("e", "E", "€"))
        zwei = [K("z"), K("Z"), K("y"), K("Y")]
        self.assertEqual([bildtastatur.ebenen(zwei, g)[:2] for g in (0, 1)], [("z", "Z"), ("y", "Y")])
        self.assertEqual(bildtastatur.ebenen([]), ("", "", ""))

    def test_reihen_sind_gleich_breit(self):
        breiten = [sum(b for _, b in r) for r in bildtastatur.REIHEN]
        self.assertLessEqual(max(breiten) - min(breiten), 1.01, breiten)

    def test_halter(self):
        h = bildtastatur.Halter()
        h.tippe("umschalt")
        self.assertEqual(h.gedrueckt(), ["umschalt"])
        h.danach()
        self.assertEqual(h.gedrueckt(), [])
        h.tippe("strg"), h.tippe("strg")
        h.danach()
        self.assertEqual(h.gedrueckt(), ["strg"], "zweimal angetippt bleibt")
        h.tippe("strg")
        self.assertEqual(h.gedrueckt(), [])


class Karten(unittest.TestCase):
    def test_werte_gibt_es(self):
        for z in hilfen.KARTEN:
            for k, v in z["werte"].items():
                o = OPTIONEN[k]
                self.assertIs(type(v), type(o["vor"]), k)
                self.assertNotEqual(v, o["vor"], f"{z['id']}: {k} ist schon die Vorgabe")
                if o["art"] == "regler":
                    self.assertTrue(o["von"] <= v <= o["bis"], k)
                elif o["art"] == "wahl" and isinstance(o.get("werte"), list):
                    self.assertIn(v, [w[0] if isinstance(w, list) else w.get("id") for w in o["werte"]], k)

    def test_karten_vertragen_sich(self):
        werte = {k: o.get("vor") for k, o in OPTIONEN.items()}
        r = mock.Mock(side_effect=lambda k: werte[k])
        r.setze.side_effect = werte.__setitem__
        r.zuruecksetzen.side_effect = lambda k: werte.__setitem__(k, OPTIONEN[k].get("vor"))
        h = mock.Mock(r=r)
        skin = h.k.skin_ = {"werte": {"textgroesse": 100}}
        h.k.anpassen.side_effect = skin["werte"].__setitem__
        h.k.zuruecksetzen.side_effect = lambda k: skin["werte"].__setitem__(k, 100)
        waehle = lambda k: hilfen.Hilfen.waehle(h, k)       # noqa: E731
        vorher = dict(werte)
        for k in ("sehen", "lesen"):
            waehle(k)
        self.assertEqual(werte["schrift.groesse"], 150, "„Lesen“ darf die Schrift nicht wieder verkleinern")
        waehle("sehen")
        self.assertGreaterEqual(werte["schrift.groesse"], 120, "die andere Karte braucht sie noch")
        self.assertFalse(werte["hilfe.lupe"])
        self.assertEqual(skin["werte"]["textgroesse"], 110)
        werte["schrift.groesse"] = 120
        waehle("lesen")
        self.assertEqual(werte, vorher)
        self.assertEqual(skin["werte"]["textgroesse"], 100)

    def test_jedes_fenster_hat_einstellung_und_datei(self):
        self.assertEqual(set(hilfen.FENSTER.values()), set(hilfsfenster.QML))
        for k, art in hilfen.FENSTER.items():
            self.assertIs(OPTIONEN[k]["vor"], False)
            self.assertTrue((WURZEL / f"rastona/qml/hilfen/{hilfsfenster.QML[art]}.qml").exists())
        for klasse in (lupe.Lupe, lupe.Lineal, verweilen.Verweilen, bildtastatur.Bildtastatur, ruhighand.Ruhigehand, eintaste.Eintaste, untertitel.Untertitel):
            for k, v in klasse.vorgaben.items():
                self.assertEqual(OPTIONEN["hilfe." + k]["vor"], v, k)

    def test_tasten(self):
        for k, a in (("Win+plus", "lupe"), ("Win+minus", "lupe-kleiner"), ("Win+Umschalt+h", "vorlesen"), ("Win+Strg+l", "untertitel")):
            self.assertEqual(tasten.VORGABE[k], a)


class Sperrbild(unittest.TestCase):
    """Das Sperrbild verdeckt die Bildschirmtastatur: Niemand soll ausgesperrt werden, und nichts soll still den Schutz schwächen."""

    def hilfen(self, **werte):
        w = {"hilfe.bildtastatur": True, "hilfe.ohnesperre": False} | {"hilfe." + k: v for k, v in werte.items()}
        h = mock.Mock(r=mock.Mock(side_effect=lambda k: w.get(k, False)), sprecher=None)
        h.frist.isActive.return_value = h.k.gesperrt = False
        h.zettel = {}
        return h

    def test_ohne_sperre_nur_mit_tastatur_und_zustimmung(self):
        f = hilfen.Hilfen.ohne_sperre
        self.assertFalse(f(self.hilfen()))
        self.assertTrue(f(self.hilfen(ohnesperre=True)))
        self.assertFalse(f(self.hilfen(ohnesperre=True, bildtastatur=False)), "ohne Tastatur gilt die Sperre wieder")
        self.assertTrue(f(self.hilfen(ohnesperre=True, bildtastatur=False, eintaste=True)))

    def test_startmedium_sperrt_nie(self):
        """Vom USB-Stick aus gibt es kein Passwort; das Sperrbild ließe sich nicht mehr öffnen, auch nicht mitten in der Installation."""
        with tempfile.TemporaryDirectory() as t:
            z = Path(t, "cmdline")
            for zeile, da in (("BOOT_IMAGE=/casper/vmlinuz boot=casper quiet --\n", True), ("boot=live components", True), ("root=UUID=1 ro quiet splash", False)):
                z.write_text(zeile)
                self.assertIs(sperre.startmedium(z), da, zeile)
            self.assertFalse(sperre.startmedium(Path(t, "fehlt")))
        with mock.patch.object(sperre, "startmedium", return_value=True):
            h = self.hilfen(bildtastatur=False)
            self.assertTrue(hilfen.Hilfen.ohne_sperre(h))
            hilfen.Hilfen.sperre_gleich(h)
            h.k.sperre.assert_not_called()
            h.k.selbstmeldung.assert_called_once()
            self.assertEqual(sperre.selbst(), 0)

    def test_frage_schaltet_nichts_still_um(self):
        h = self.hilfen()
        hilfen.Hilfen.frage_nach_sperre(h)
        h.r.setze.assert_not_called()
        self.assertIs(h.k.selbstmeldung.call_args.kwargs["ueberall"], False, "ein Klick neben den Knopf darf die Sperre nicht abschalten")
        h.k.selbstmeldung.call_args.args[3]()
        h.r.setze.assert_called_once_with("hilfe.ohnesperre", True)
        for ruhig in (self.hilfen(ohnesperre=True), self.hilfen(bildtastatur=False)):
            hilfen.Hilfen.frage_nach_sperre(ruhig)
            ruhig.k.selbstmeldung.assert_not_called()

    def test_selbst_sperren(self):
        h = self.hilfen()
        hilfen.Hilfen.sperre_gleich(h)
        h.k.sperre.assert_not_called()
        h.frist.start.assert_called_once()
        h.frist.isActive.return_value = True
        hilfen.Hilfen.sperre_gleich(h)
        h.k.sperre.assert_called_once()
        h = self.hilfen(bildtastatur=False)
        hilfen.Hilfen.sperre_gleich(h)
        h.k.sperre.assert_called_once()

    def test_sperrbild_nach_absturz(self):
        """Die Oberfläche startet neu, während i3lock noch läuft."""
        with tempfile.TemporaryDirectory() as t:
            for nr, name, zustand, anzeige in (("5", "i3lock", "S", ":1"), ("6", "i3lock", "Z", ":0"), ("7", "bash", "S", ":0"), ("8", "i3lock", "S", ":0")):
                p = Path(t, nr)
                p.mkdir()
                (p / "stat").write_text(f"{nr} ({name}) {zustand} 1 1")
                (p / "environ").write_bytes(f"HOME=/x\0DISPLAY={anzeige}\0".encode())
            self.assertEqual(sperre.sperrbild_da(":0", Path(t)), 8)
            self.assertEqual(sperre.sperrbild_da(":1", Path(t)), 5)
            self.assertIsNone(sperre.sperrbild_da(":2", Path(t)))
            self.assertFalse(sperre.laeuft_noch(9, "i3lock", Path(t)))

    def test_meldungen_stapeln_sich_nicht(self):
        h = self.hilfen()
        h.k.selbstmeldung.return_value = 7
        hilfen.Hilfen.sperre_gleich(h)
        self.assertEqual(h.zettel, {"gleich": 7})
        hilfen.Hilfen.raeume(h, "gleich")
        hilfen.Hilfen.raeume(h, "gleich")
        h.k.meldungen_.schliesse.assert_called_once_with(7)

    def test_platz_neben_der_tastatur(self):
        h = self.hilfen()
        h.laeuft, h.rand_ = {"hilfe.bildtastatur": None}, {}
        h.k.lage, h.k.faktor = {"schirm": {"x": 0, "y": 0, "width": 800, "height": 450}}, 2
        h.k.x.schirm_von.return_value, h.k.x.schirme.return_value, h.k.x.frei.return_value = 0, [(0, 0, 1600, 900)], (0, 0, 1600, 551)
        hilfen.Hilfen.miss_rand(h)
        self.assertEqual(h.rand_, {"x": 0, "y": 0, "oben": 0, "unten": 175}, "aufgerundet, sonst ragt etwas auf die Tastatur")
        h.laeuft = {}
        hilfen.Hilfen.miss_rand(h)
        self.assertEqual(h.rand_, {})
        h.randuhr.stop.assert_called_once()

    def test_nichts_liegt_ueber_dem_sperrbild(self):
        h = self.hilfen(lineal=True)
        hilfen.Hilfen.sperrbild(h, True)
        self.assertEqual({a.args[0] for a in h.schliesse.call_args_list}, hilfen.FREI)
        hilfen.Hilfen.sperrbild(h, False)
        h.oeffne.assert_called_once_with("hilfe.lineal")
        h = self.hilfen()
        h.k.gesperrt, h.laeuft = True, {}
        hilfen.Hilfen.oeffne(h, "hilfe.lineal")
        self.assertEqual(h.laeuft, {})


class Vorlesen(unittest.TestCase):
    def test_text_steht_nie_im_befehl(self):
        with mock.patch("shutil.which", lambda n: "/usr/bin/" + n):
            self.assertIn("--stdin", hilfen.stimme(100, "de"))
        with mock.patch("shutil.which", lambda n: n == "spd-say" and n):
            self.assertIn("-e", hilfen.stimme(300, "de"))
        with mock.patch("shutil.which", lambda n: None):
            self.assertIsNone(hilfen.stimme(100, "de"))

    def test_ohne_wunsch_bleibt_alles_aus(self):
        with mock.patch.object(hilfen, "melde_bereitschaft") as m:
            hilfen.vor_dem_start({})
            m.assert_not_called()


class RuhigeHand(unittest.TestCase):
    def lauf(self, staerke, weg, sekunden=4):
        """Fährt weg(t) mit 125 Schritten je Sekunde ab und liefert die geglätteten Orte der zweiten Hälfte."""
        g = ruhighand.Glaetter(*ruhighand.STAERKEN[staerke][:2])
        g.setze(*weg(0))
        orte = [tuple(g.neu(*weg(i / 125), 1 / 125)) for i in range(round(sekunden * 125))]
        return orte[len(orte) // 2:]

    def test_zittern_verschwindet(self):
        for staerke, rest in (("leicht", .4), ("mittel", .15), ("stark", .06)):
            orte = self.lauf(staerke, lambda t: (20 * math.sin(2 * math.pi * 5 * t), 0))
            self.assertLess(max(x for x, _ in orte) - min(x for x, _ in orte), 40 * rest, staerke)

    def test_weg_kommt_an(self):
        for staerke in ruhighand.STAERKEN:
            x, y = self.lauf(staerke, lambda t: (min(1, t / .4) * 900, min(1, t / .4) * 300))[-1]
            self.assertAlmostEqual(x, 900, delta=1)
            self.assertAlmostEqual(y, 300, delta=1)

    def test_doppelter_klick_zaehlt_einmal(self):
        k = ruhighand.Klicks(.15)
        self.assertTrue(k.drueck(1, 1))
        self.assertTrue(k.lass(1, 1.1))
        self.assertFalse(k.drueck(1, 1.15))
        self.assertTrue(k.drueck(3, 1.16), "eine andere Taste zählt")
        self.assertFalse(k.lass(1, 1.2), "sonst käme ein Loslassen ohne Druck an")
        self.assertFalse(k.drueck(1, 1.3), "auch der dritte ist zu schnell")
        k.lass(1, 1.35)
        self.assertTrue(k.drueck(1, 1.6))

    def geraet(self, name="Maus", use=3, achsen=(0, 0), extra=()):
        teile = [mock.Mock(type=1)] + [mock.Mock(type=2, number=i, mode=m) for i, m in enumerate(achsen)] + list(extra)
        g = mock.Mock(enabled=True, use=use, classes=teile)
        g.name = name
        return g

    def test_nimmt_nur_maeuse(self):
        self.assertEqual(geraete.taugt(self.geraet(), {"maus"}), "maus")
        self.assertIsNone(geraete.taugt(self.geraet(), {"tasten"}))
        self.assertIsNone(geraete.taugt(self.geraet("Virtual core XTEST pointer"), {"maus"}), "sonst finge Rastona sich selbst")
        self.assertIsNone(geraete.taugt(self.geraet(achsen=(1, 1)), {"maus"}), "ein Stift zeigt auf einen Ort")
        self.assertIsNone(geraete.taugt(self.geraet(extra=[mock.Mock(type=8, mode=1)]), {"maus"}), "ein Touchscreen auch")
        self.assertEqual(geraete.taugt(mock.Mock(enabled=True, use=4, classes=[mock.Mock(type=0)]), {"tasten"}), "tasten")


class EineTaste(unittest.TestCase):
    def test_teile(self):
        self.assertEqual(eintaste.teile([1, 2, 3]), [[1], [2], [3]])
        for n in range(1, 400):
            t = eintaste.teile(list(range(n)))
            self.assertEqual([z for s in t for z in s], list(range(n)))
            self.assertLessEqual(len(t), eintaste.GRUPPE)
            self.assertTrue(n == 1 or all(len(s) < n for s in t), "sonst käme man nie an")

    def test_drittel_lassen_nichts_aus(self):
        for quer in (True, False):
            r = eintaste.drittel((10, 20, 100, 50), quer)
            self.assertEqual(eintaste.huelle(r), (10, 20, 100, 50))
            self.assertEqual(sum(b * h for _, _, b, h in r), 5000)

    def test_rahmen_ruht_und_wacht_auf(self):
        w = eintaste.Wanderer()
        w.setze(3)
        for _ in range(4):
            w.weiter()
        self.assertEqual(w.druck(), 1)
        for _ in range(3 * eintaste.RUNDEN):
            w.weiter()
        self.assertTrue(w.ruht)
        self.assertIsNone(w.druck(), "der erste Druck weckt nur")
        self.assertEqual(w.druck(), 0)
        w.setze(0)
        self.assertIsNone(w.druck())

    def test_druck(self):
        m = eintaste.Druckmesser()
        self.assertEqual([m.zaehlt(t) for t in (1, 1.1, 1.3, 2)], [True, False, False, True])
        d = eintaste.Dreimal()
        self.assertEqual([d.neu(t) for t in (1, 5, 5.5, 6)], [False, False, False, True])

    def test_alle_buchstaben(self):
        self.assertEqual(set("abcdefghijklmnopqrstuvwxyzäöüß"), set(eintaste.HAEUFIG))
        for z in (eintaste.HAEUFIG, eintaste.ZEICHEN):
            self.assertEqual(len(set(z)), len(z))

    def test_sichtbare_knoepfe(self):
        s = knoepfe.sichte([("B", "knopf", 300, 102, 50, 30), ("A", "knopf", 100, 100, 50, 30), ("", "knopf", 100, 200, 50, 30), ("Name", "text", 100, 200, 50, 30),
                            ("weg", "knopf", 900, 100, 50, 30), ("alles", "text", 0, 0, 800, 590), ("Rand", "knopf", 780, 300, 50, 30)], (0, 0, 800, 600))
        self.assertEqual([k["name"] for k in s], ["A", "B", "Name", "Rand"])
        self.assertEqual(s[-1]["b"], 20, "nur der sichtbare Teil zählt")


class LiveUntertitel(unittest.TestCase):
    LAUT, STILL = (b"\x00\x20\x00\xe0" * 800), bytes(3200)       # je eine Zehntelsekunde

    def test_satz_endet_mit_der_pause(self):
        s = untertitel.Schnitt(.9, 12)
        s.dazu(self.STILL * 30)
        self.assertIsNone(s.nimm(), "Stille ist kein Satz")
        s.dazu(self.LAUT * 10)
        self.assertEqual(s.nimm()[0], "vorlaeufig")
        self.assertIsNone(s.nimm(), "nichts Neues")
        s.dazu(self.LAUT * 5 + self.STILL * untertitel.PAUSE)
        art, ton = s.nimm()
        self.assertEqual(art, "fest")
        self.assertIn(self.LAUT * 15, ton)
        self.assertLess(len(ton), 3200 * 26, "die Stille davor fehlt")
        self.assertIsNone(s.nimm())

    def test_lange_rede_geht_nicht_verloren(self):
        s, aus = untertitel.Schnitt(0, 5), b""
        rede = b"".join(bytes([i % 250 + 1, 32]) * 1600 for i in range(200))
        for i in range(0, len(rede), 1000):        # krumme Stücke, wie sie aus dem Rohr kommen
            s.dazu(rede[i:i + 1000])
            if n := s.nimm():
                self.assertEqual(n[0], "fest")
                self.assertLessEqual(len(n[1]), 3200 * 51)
                aus += n[1]
        self.assertEqual(aus + bytes(s.ton), rede)


def helligkeit(f):
    w = [int(f[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    w = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in w]
    return .2126 * w[0] + .7152 * w[1] + .0722 * w[2]


def verhaeltnis(a, b):
    a, b = sorted((helligkeit(a), helligkeit(b)))
    return (b + .05) / (a + .05)


class Kontrast(unittest.TestCase):
    def test_jeder_skin_erreicht_sieben_zu_eins(self):
        """7 : 1 verlangt die Stufe AAA der Richtlinien für barrierefreie Webinhalte (WCAG 2.2, 1.4.6)."""
        for s in skins.alle_skins():
            k = skins.fertig(s, {}, True)["klappe"]
            for vorn, hinten in (("text", "grund"), ("text", "feld"), ("neben", "grund"), ("akzenttext", "akzent")):
                v, h = (skins.farbe(k[n])[0] for n in (vorn, hinten))
                self.assertGreaterEqual(verhaeltnis(v, h), 7, f"{s['id']}: {vorn} auf {hinten}")

    def test_ohne_wunsch_unveraendert(self):
        s = skins.alle_skins()[0]
        self.assertEqual(skins.fertig(s, {}), skins.fertig(s, {}, False))

    def test_programme(self):
        with mock.patch.dict(design.WAHL, {"hilfe.kontrast": True}, clear=True):
            for dunkel, name in ((True, "HighContrastInverse"), (False, "HighContrast")):
                s = next(s for s in map(skins.fertig, skins.alle_skins(), [{}] * 99) if bool(s["dunkel"]) is dunkel)
                self.assertEqual(design.programmdesign(s)[0], name)


class Texte(unittest.TestCase):
    def test_keine_heikle_ansage(self):
        """Hinweise, dass etwas laut vorgelesen wird, stehen dort, wo es geschieht; Kennwortfelder sagt niemand an."""
        for p in (WURZEL / "rastona/qml").rglob("*.qml"):
            t = p.read_text("utf-8")
            if "Password" in t:
                self.assertIsNone(re.search(r"\bAnsage \{", t), p.name)

    def test_karten_sind_kurz(self):
        for z in json.loads((WURZEL / "rastona/daten/hilfen.json").read_text("utf-8")):
            self.assertLessEqual(len(z["name"]), 26, z["id"])
            self.assertLessEqual(len(z["text"]), 70, z["id"])


if __name__ == "__main__":
    unittest.main()
