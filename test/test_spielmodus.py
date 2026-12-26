"""Spielmodus: Was er überlagert, wie er an- und ausgeht und dass danach alles ist wie vorher."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from kniff import design, skins  # noqa: E402

try:
    from PyQt6.QtCore import QCoreApplication, QObject, pyqtSignal
    from kniff import spielmodus
except ImportError:
    spielmodus = None
SKIN = skins.fertig(skins.lade_skins()[-1], {"ruhedeckkraft": 60, "fensterunschaerfe": True, "blende": 200})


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


@unittest.skipIf(spielmodus is None, "ohne PyQt6")
class Ablauf(unittest.TestCase):
    def setUp(self):
        self.app = QCoreApplication.instance() or QCoreApplication([])

        class Signale(QObject):
            werteGeaendert, geaendert, gefangen = pyqtSignal(), pyqtSignal(), pyqtSignal(str)
        self.werte = {"spiel.leistung": True, "spiel.effekte": True, "spiel.meldungen": True, "spiel.wach": True, "spiel.selbst": False, "spiel.wintaste": False, "spiel.takt": False}
        self.zeit = 100.0
        k = QObject()
        self.signale = Signale()
        r = mock.Mock(side_effect=self.werte.__getitem__, werteGeaendert=self.signale.werteGeaendert)
        self.x = N(geaendert=self.signale.geaendert, gefangen=self.signale.gefangen, liste={}, aktiv=0, faengt=False, normal=lambda f: True)
        self.x.vollbild = lambda: bool(self.x.liste.get(self.x.aktiv, {}).get("voll"))
        k.regelung, k.x, k.gesperrt = r, self.x, False
        k.system_, k.auftragen, k.einblendung, k.werk = N(dbus=mock.Mock()), mock.Mock(), mock.Mock(), mock.Mock()
        k.programme = N(alle={"tux": N(get_categories=lambda: "Game;ArcadeGame;")}, zu_fenster=lambda f: f["klasse"])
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
        self.assertEqual(self.rufe[0][:2], ("HoldProfile", ("performance", "Spielmodus", "io.github.mcullmann.Kniff")))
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
        self.assertFalse(self.s.stoert({**m, "programm": "Kniff"}))
        self.assertTrue(self.s.stoert({**m, "programm": "Kniff", "bleibt": True}))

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

    def test_von_hand_eingeschaltet_bleibt_an(self):
        self.werte["spiel.selbst"] = True
        self.s.setze(True)
        self.fenster(f1=("tux", True))
        self.fenster()
        self.s.spiel_zu_ende()
        self.assertTrue(self.s.an)

    def test_was_ein_spiel_ist(self):
        for k, g in (("steam_app_620", ""), ("gamescope", ""), ("Witcher3.exe", ""), ("x", "Game;Sports;")):
            self.assertTrue(spielmodus.ist_spiel(k, g), k)
        for k, g in (("steam", "Network;"), ("Firefox", "Network;WebBrowser;"), ("", ""), ("mpv", None)):
            self.assertFalse(spielmodus.ist_spiel(k, g), k)


if __name__ == "__main__":
    unittest.main()
