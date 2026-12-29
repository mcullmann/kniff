"""Spielmodus: Was er überlagert, wie er an- und ausgeht und dass danach alles ist wie vorher."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import design, skins  # noqa: E402

try:
    from PyQt6.QtCore import QCoreApplication, QObject, pyqtSignal
    from rastona import spielmodus
except ImportError:
    spielmodus = None
SKIN = skins.fertig(next(s for s in skins.lade_skins() if s["id"] == "lichtkante"), {"ruhedeckkraft": 60, "fensterunschaerfe": True, "blende": 200})


class Zeichnen(unittest.TestCase):
    def test_schlicht_und_zurueck(self):
        vorher = design.picom(SKIN)
        schlicht = design.picom(SKIN, 1, True, True, True)
        for z in ("shadow = false;", "corner-radius = 0;", "fading = false;", "inactive-opacity = 1.00;", "unredir-if-possible = true;", "vsync = false;"):
            self.assertIn(z, schlicht)
            self.assertNotIn(z, vorher)
        self.assertNotIn("blur-method", schlicht)
        self.assertIn("vsync = true;", design.picom(SKIN, 1, True, True))
        self.assertEqual(design.picom(SKIN), vorher)


class Farben(unittest.TestCase):
    def test_eigene_farbe_waehrend_ein_anderer_skin_zu_sehen_ist(self):
        """Die Farben vom Hintergrundbild gehen auf beide Skins über, jede auf ihren."""
        e = {"skin": "papier", "anpassungen": {"bild": {"akzent": "#111111"}}, "system": {"grund.farben": "an"}}
        self.assertFalse(skins.selbst_gewaehlt(e, ["hoehe"], {"glas": {"akzent": "#222222"}}))
        self.assertTrue(skins.selbst_gewaehlt(e, ["akzent"], {"glas": {"akzent": "#222222"}}))
        self.assertEqual(e, {"skin": "papier", "anpassungen": {"papier": {"akzent": "#111111"}, "glas": {"akzent": "#222222"}}, "system": {}})


@unittest.skipIf(spielmodus is None, "ohne PyQt6")
class Ablauf(unittest.TestCase):
    def setUp(self):
        self.app = QCoreApplication.instance() or QCoreApplication([])

        class Signale(QObject):
            werteGeaendert, geaendert, gefangen = pyqtSignal(), pyqtSignal(), pyqtSignal(str)
        self.werte = {"spiel.leistung": True, "spiel.effekte": True, "spiel.meldungen": True, "spiel.wach": True, "spiel.selbst": False, "spiel.wintaste": False, "spiel.takt": False,
                      "spiel.skin": "", "spiel.pause": 0, "spiel.nacht": False, "spiel.maus": False, "spiel.pad": False, "spiel.auch": "", "spiel.warten": 3,
                      "spiel.start_selbst": False, "spiel.zu": False}
        self.zeit = 100.0
        k = QObject()
        self.signale = Signale()
        r = mock.Mock(side_effect=self.werte.__getitem__, werteGeaendert=self.signale.werteGeaendert, gemerkt={})
        self.x = N(geaendert=self.signale.geaendert, gefangen=self.signale.gefangen, liste={}, aktiv=0, faengt=False, normal=lambda f: True)
        self.x.vollbild = lambda: bool(self.x.liste.get(self.x.aktiv, {}).get("voll"))
        k.regelung, k.x, k.gesperrt = r, self.x, False
        k.system_, k.auftragen, k.einblendung, k.werk = N(dbus=mock.Mock()), mock.Mock(), mock.Mock(), mock.Mock()
        def programm(name, kategorien):
            return N(get_categories=lambda: kategorien, get_display_name=lambda: name)
        k.programme = N(alle={"tux": programm("Tux", "Game;ArcadeGame;"), "steam": programm("Steam", "Network;"), "mc": programm("Minecraft Launcher", "")}, zu_fenster=lambda f: f["klasse"])
        self.x.programme = lambda: [{"nr": n, **f} for n, f in self.x.liste.items()]
        self.x.schliesse = mock.Mock()
        k.e, k.skins = {"skin": "papier"}, [{"id": "papier"}, {"id": "graphit"}, {"id": "glas"}]
        k.zeige_skin, k.starte, k.speichern, k.anzeige, k.selbstmeldung = mock.Mock(), mock.Mock(), mock.Mock(), mock.Mock(), mock.Mock()
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        umgebung = mock.patch.dict("os.environ", XDG_RUNTIME_DIR=ordner.name)
        umgebung.start()
        self.addCleanup(umgebung.stop)
        self.k, self.s = k, spielmodus.Spielmodus(k)
        self.rufe = []
        self.s.rufe = lambda was, werte, da: self.rufe.append((was, werte.unpack(), da))
        uhr = mock.patch.object(spielmodus.time, "monotonic", lambda: self.zeit)
        uhr.start()
        self.addCleanup(uhr.stop)

    def fenster(self, **alle):
        self.x.liste = {int(n[1:]): {"klasse": f[0], "voll": f[1]} for n, f in alle.items()}
        self.x.aktiv = max(self.x.liste, default=0)
        self.signale.geaendert.emit()

    def test_leihen_und_zurueckgeben(self):
        self.s.setze(True)
        self.assertEqual(self.rufe[0][:2], ("HoldProfile", ("performance", "Spielmodus", "io.github.mcullmann.Rastona")))
        self.rufe.pop()[2]((7,))
        self.assertEqual((self.s.leihe, self.s.leistung), (7, "an"))
        self.s.setze(False)
        self.assertEqual(self.rufe.pop()[:2], ("ReleaseProfile", (7,)))
        self.assertEqual((self.s.leihe, self.s.zeichnung, self.s.wach), (0, (False, False), False))

    def test_schnell_wieder_aus(self):
        """Kommt die Zusage erst nach dem Ausschalten, geht die Leistungsstufe trotzdem zurück; es wird nie doppelt gefragt."""
        self.s.setze(True)
        self.s.setze(False)
        self.s.setze(True)
        self.s.setze(False)
        self.assertEqual(len(self.rufe), 1)
        self.rufe.pop()[2]((8,))
        self.assertEqual(self.rufe.pop()[:2], ("ReleaseProfile", (8,)))
        self.assertEqual(self.s.leihe, 0)

    def test_ohne_leistungsstufen(self):
        self.s.setze(True)
        self.rufe.pop()[2](None)
        self.assertEqual((self.s.leistung, self.s.an, self.rufe), ("fehlt", True, []))

    def test_eigene_wahl_geht_vor(self):
        self.s.setze(True)
        self.rufe.pop()[2]((9,))
        self.s.zurueckgenommen(None, "", "", "", "", N(unpack=lambda: (9,)))
        self.signale.werteGeaendert.emit()
        self.assertEqual((self.s.leistung, self.rufe), ("von-hand", []))

    def test_taste_zaehlt_einmal(self):
        self.s.taste()
        self.s.taste(True)
        for _ in range(30):         # gehalten
            self.zeit += .5
            self.s.taste()
        self.assertTrue(self.s.an)
        self.zeit += 2
        self.s.taste(True)          # das Spiel hat die Tastatur für sich
        self.assertFalse(self.s.an)

    def test_mitgehoert_nicht_am_sperrbild_und_beim_belegen(self):
        self.k.gesperrt = True
        self.s.taste(True)
        self.k.gesperrt, self.x.faengt = False, True
        self.s.taste(True)
        self.x.faengt = False
        self.signale.gefangen.emit("Win+f")
        self.s.taste(True)
        self.assertFalse(self.s.an)

    def test_meldungen(self):
        m = {"programm": "Post", "wichtig": False, "bleibt": False}
        self.assertFalse(self.s.stoert(m))
        self.s.setze(True)
        self.assertTrue(self.s.stoert(m))
        self.assertFalse(self.s.stoert({**m, "wichtig": True}))
        self.assertFalse(self.s.stoert({**m, "programm": "Rastona"}))
        self.assertTrue(self.s.stoert({**m, "programm": "Rastona", "bleibt": True}))

    def test_gesperrt_darf_der_bildschirm_ausgehen(self):
        self.s.setze(True)
        self.assertTrue(self.s.wach)
        self.k.gesperrt = True
        self.assertFalse(self.s.wach)

    def test_von_selbst(self):
        self.fenster(f1=("tux", True))
        self.assertFalse(self.s.an, "ab Werk geht nichts von selbst an")
        self.werte["spiel.selbst"] = True
        self.fenster(f1=("Firefox", True))
        self.fenster(f1=("tux", False))
        self.assertFalse(self.s.an)
        self.fenster(f1=("tux", True))
        self.assertTrue(self.s.an)
        self.fenster()
        self.assertTrue(self.s.endeuhr.isActive())
        self.fenster(f2=("tux", True))      # das Spiel hat sein Fenster nur neu geöffnet
        self.s.spiel_zu_ende()
        self.assertTrue(self.s.an)
        self.fenster()
        self.s.spiel_zu_ende()
        self.assertFalse(self.s.an)

    def test_von_hand_ausgeschaltet_bleibt_aus(self):
        self.werte["spiel.selbst"] = True
        self.fenster(f1=("tux", True))
        self.s.setze(False)
        self.fenster(f1=("tux", True))
        self.assertFalse(self.s.an)
        self.fenster()
        self.fenster(f2=("tux", True))
        self.assertTrue(self.s.an)

    def test_zweiter_start_mit_derselben_fensternummer(self):
        self.werte["spiel.selbst"] = True
        for beenden in (self.s.spiel_zu_ende, lambda: self.s.setze(False), self.s.spiel_zu_ende):
            self.fenster(f1=("tux", True))
            self.assertTrue(self.s.an)
            self.fenster()
            beenden()                   # danach meldet sich nichts mehr, bis das nächste Spiel aufgeht
            self.assertFalse(self.s.an)

    def test_von_hand_eingeschaltet_bleibt_an(self):
        self.werte["spiel.selbst"] = True
        self.s.setze(True)
        self.fenster(f1=("tux", True))
        self.fenster()
        self.s.spiel_zu_ende()
        self.assertTrue(self.s.an)

    def test_eigener_skin_und_zurueck(self):
        self.werte["spiel.skin"] = "graphit"
        self.signale.werteGeaendert.emit()
        self.assertEqual(self.s.ueberzogen, "", "ohne Spielmodus ändert sich nichts")
        self.s.setze(True)
        self.assertEqual((self.s.ueberzogen, self.k.e["skin"]), ("graphit", "papier"))
        self.k.zeige_skin.assert_called_once_with(False)    # False: nichts davon in die Datei
        self.werte["spiel.skin"] = "glas"
        self.signale.werteGeaendert.emit()
        self.assertEqual(self.s.ueberzogen, "glas")
        self.s.setze(False)
        self.assertEqual((self.s.ueberzogen, self.k.e["skin"], self.k.zeige_skin.call_count), ("", "papier", 3))

    def test_ein_geloeschter_skin_stoert_nicht(self):
        self.werte["spiel.skin"] = "eigen-weg"
        self.s.setze(True)
        self.assertEqual(self.s.ueberzogen, "")
        self.k.zeige_skin.assert_not_called()

    def test_selbst_gewaehlter_skin_geht_vor(self):
        self.werte["spiel.skin"] = "graphit"
        self.s.setze(True)
        self.k.e["skin"] = "glas"           # wie „rastona setze skin=glas“
        self.s.skin_gewechselt()
        self.signale.werteGeaendert.emit()
        self.assertEqual(self.s.ueberzogen, "")
        self.s.setze(False)
        self.assertEqual(self.k.e["skin"], "glas")
        self.s.setze(True)
        self.assertEqual(self.s.ueberzogen, "graphit", "beim nächsten Mal gilt er wieder")

    def test_programme_starten_mit(self):
        self.s.merke(["steam", "tux", "steam", "gibtsnicht"])
        self.assertEqual(self.s.programme, ["steam", "tux", "gibtsnicht"])
        self.fenster(f1=("tux", False))
        self.s.setze(True)
        self.k.starte.assert_called_once_with("steam")      # das andere ist schon offen
        self.s.setze(False)
        self.s.setze(True)
        self.k.starte.assert_called_once()                  # Steam hat nur noch kein Fenster
        self.zeit += 60
        self.s.setze(False)
        self.s.setze(True)
        self.assertEqual(self.k.starte.call_count, 2)
        self.x.schliesse.assert_not_called()

    def test_schliesst_nur_was_er_gestartet_hat(self):
        self.werte["spiel.zu"] = True
        self.s.merke(["steam", "tux"])
        self.fenster(f1=("tux", False))
        self.s.setze(True)
        self.fenster(f1=("tux", False), f2=("steam", False), f3=("Firefox", False))
        self.s.setze(False)
        self.x.schliesse.assert_called_once_with(2)

    def test_von_selbst_startet_nichts_mit(self):
        self.werte["spiel.selbst"] = True
        self.s.merke(["steam"])
        self.fenster(f1=("tux", True))
        self.assertTrue(self.s.an)
        self.k.starte.assert_not_called()
        self.fenster()
        self.s.spiel_zu_ende()
        self.werte["spiel.start_selbst"] = True
        self.fenster(f2=("tux", True))
        self.k.starte.assert_called_once_with("steam")

    def test_maus_und_touchpad(self):
        self.werte.update({"spiel.maus": True, "spiel.pad": True})
        self.s.setze(True)
        self.assertEqual(self.s.zeiger, {"maus.profil": False, "pad.an": False})
        self.k.regelung.eingabe.assert_called_with({"maus.profil", "pad.an"})
        self.assertTrue(spielmodus.zettel().exists())
        self.s.setze(False)
        self.assertEqual((self.s.zeiger, spielmodus.zettel().exists()), ({}, False))
        self.k.regelung.eingabe.assert_called_with({"maus.profil", "pad.an"})
        self.assertEqual(self.k.regelung.eingabe.call_count, 2)

    def test_so_kommt_es_bei_der_maus_an(self):
        """Hat jemand nichts eingestellt, wird trotzdem umgestellt und am Ende zurückgestellt; eine eigene Wahl kehrt wieder."""
        from rastona import regelung
        maus = "libinput Accel Profile Enabled (300):\t1, 0\n"
        vor = {k: o["vor"] for k, o in regelung.OPTIONEN.items()}
        for eigene, danach in (({}, ["1", "0"]), ({"maus.profil": False}, ["0", "1"])):
            befehle, kern = [], N(spiel=self.s)
            r = N(alle=vor | eigene, eigene=eigene, kern=kern, fuehre_aus=befehle.extend)
            kern.befehle = N(los=lambda b, da: da(0, "7" if b[1] == "list" else maus, ""))
            for an in (True, False):
                self.s.zeiger = {"maus.profil": False} if an else {}
                regelung.Regelung.eingabe(r, {"maus.profil"})
            self.assertEqual([b[-2:] for b in befehle], [["0", "1"], danach])
        self.s.zeiger = {}

    def test_nach_einem_absturz(self):
        self.werte["spiel.maus"] = True
        self.s.setze(True)
        self.assertEqual(self.s.liegengeblieben(), {"maus.profil"})
        self.assertEqual(self.s.liegengeblieben(), set())
        spielmodus.zettel().write_bytes(b"\xff\x00")
        self.assertEqual(self.s.liegengeblieben(), set())

    def test_nachtlicht(self):
        self.werte["spiel.nacht"] = True
        self.s.setze(True)
        self.s.setze(False)
        self.assertEqual(self.k.anzeige.farben.call_count, 2)

    def test_pausen(self):
        self.werte["spiel.pause"] = 60
        self.s.setze(True)
        self.assertEqual((self.s.pausenuhr.isActive(), self.s.pausenuhr.interval()), (True, 3600000))
        self.zeit += 3601
        self.s.pause()
        self.assertIn("seit einer Stunde.", self.k.selbstmeldung.call_args[0][1])
        self.k.gesperrt = True
        self.s.pause()
        self.assertEqual(self.k.selbstmeldung.call_count, 1)
        self.s.setze(False)
        self.assertFalse(self.s.pausenuhr.isActive())
        self.assertEqual([spielmodus.dauer(m * 60) for m in (1, 30, 60, 90, 120, 150, 240)],
                         ["einer halben Stunde", "einer halben Stunde", "einer Stunde", "eineinhalb Stunden", "2 Stunden", "2½ Stunden", "4 Stunden"])

    def test_vorschlaege(self):
        liste = self.s.vorschlaege()
        self.assertEqual((liste[0]["name"], liste[0]["da"]), ("Steam", "steam"))
        self.assertFalse(any(v["da"] for v in liste[1:]))
        for v in liste:
            self.assertRegex(v["flathub"], r"^[A-Za-z][\w-]*(\.[\w-]+){2,}$")
            self.assertTrue(v["text"].endswith("."), v["name"])
            self.assertLess(len(v["text"]), 90, v["name"])

    def test_eigene_liste_von_spielen(self):
        self.werte.update({"spiel.selbst": True, "spiel.auch": "minecraft launcher, Emulator"})
        self.fenster(f1=("mc", True))
        self.assertTrue(self.s.an)
        self.assertTrue(spielmodus.ist_spiel("emulator", auch="Emulator"))
        self.assertFalse(spielmodus.ist_spiel("", auch=" , "))

    def test_was_ein_spiel_ist(self):
        for k, g in (("steam_app_620", ""), ("gamescope", ""), ("Witcher3.exe", ""), ("x", "Game;Sports;")):
            self.assertTrue(spielmodus.ist_spiel(k, g), k)
        for k, g in (("steam", "Network;"), ("Firefox", "Network;WebBrowser;"), ("", ""), ("mpv", None)):
            self.assertFalse(spielmodus.ist_spiel(k, g), k)


if __name__ == "__main__":
    unittest.main()
