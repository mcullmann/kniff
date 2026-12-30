"""Akkus von Maus, Tastatur und Kopfhörern (zubehoer.py): was angezeigt wird und wann gewarnt wird."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from PyQt6.QtCore import QCoreApplication, QObject, pyqtSignal
    from rastona import zubehoer
except ImportError:
    zubehoer = None

P = "/org/freedesktop/UPower/devices/"


def geraet(**w):
    return {"Type": 5, "State": 2, "IsPresent": True, "PowerSupply": False, "Percentage": 50.0, "BatteryLevel": 1, "Model": "Funkmaus", "Serial": "", "NativePath": "hidpp_battery_0"} | w


def funk(**w):
    return {"pfad": "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_01", "adresse": "AA:BB:CC:DD:EE:01", "name": "Kopfhörer", "zeichen": "kopfhoerer", "art": "Kopfhörer", "verbunden": True, "akku": 60} | w


@unittest.skipUnless(zubehoer, "PyQt6 oder PyGObject fehlt")
class Lesen(unittest.TestCase):
    def test_nur_zubehoer(self):
        self.assertIsNone(zubehoer.aus_upower(P + "BAT0", geraet(Type=2, PowerSupply=True)), "Akku des Rechners")
        self.assertIsNone(zubehoer.aus_upower(P + "AC", geraet(Type=1)))
        self.assertIsNone(zubehoer.aus_upower(P + "usv", geraet(Type=3)))
        self.assertIsNone(zubehoer.aus_upower(P + "weg", geraet(IsPresent=False)))
        self.assertIsNone(zubehoer.aus_upower(P + "maus", geraet(State=0, Percentage=0.0)), "schläft noch")
        self.assertIsNone(zubehoer.aus_upower(P + "maus", {}))
        self.assertEqual(zubehoer.aus_upower(P + "maus", geraet(State=2, Percentage=0.0))["prozent"], 0)
        z = zubehoer.aus_upower(P + "x", geraet(Type=99, Model=""))
        self.assertEqual((z["name"], z["zeichen"]), ("Gerät", "akku"))

    def test_adresse(self):
        self.assertEqual(zubehoer.adresse("", "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_01"), "AA:BB:CC:DD:EE:01")
        self.assertEqual(zubehoer.adresse("aa:bb:cc:dd:ee:01", None), "AA:BB:CC:DD:EE:01")
        self.assertEqual(zubehoer.adresse("4082-c2-5a-1b-7f", "hidpp_battery_0"), "")

    def test_doppeltes_nur_einmal(self):
        u = [zubehoer.aus_upower(P + "a", geraet(Type=17, Model="WH-1000", Percentage=61.0, State=1, Serial="aa:bb:cc:dd:ee:01")), zubehoer.aus_upower(P + "b", geraet(Percentage=8.0))]
        l = zubehoer.zusammen(u, zubehoer.aus_bluez([funk(), funk(pfad="/2", adresse="AA:BB:CC:DD:EE:02", verbunden=False), funk(pfad="/3", adresse="AA:BB:CC:DD:EE:03", akku=-1)]), 20)
        self.assertEqual([(z["name"], z["text"], z["niedrig"], z["laedt"]) for z in l], [("Funkmaus", "8 %", True, False), ("Kopfhörer", "60 %", False, True)])

    def test_grobe_stufen(self):
        zeilen = [zubehoer.aus_upower(P + str(s), geraet(BatteryLevel=s, Percentage=5.0)) for s in (3, 4, 6)]
        self.assertEqual([(z["text"], z["niedrig"], z["kritisch"]) for z in zubehoer.zusammen(zeilen, [], 20)], [("so gut wie leer", True, True), ("fast leer", True, False), ("gut gefüllt", False, False)])

    def test_wer_laedt_ist_nicht_leer(self):
        for zustand in (1, 4):
            z, = zubehoer.zusammen([zubehoer.aus_upower(P + "a", geraet(State=zustand, Percentage=3.0))], [], 20)
            self.assertFalse(z["niedrig"] or z["kritisch"])


@unittest.skipUnless(zubehoer, "PyQt6 oder PyGObject fehlt")
class Warnen(unittest.TestCase):
    def setUp(self):
        self.app = QCoreApplication.instance() or QCoreApplication([])

        class Kern(QObject):
            geaendert = pyqtSignal()
            werteGeaendert = pyqtSignal()
        self.k = k = Kern()
        self.werte, self.gesagt = {"strom.zubehoer": True, "strom.zubehoer_ab": 20}, []
        k.system_, k.funk = SimpleNamespace(dbus=None), SimpleNamespace(geaendert=k.geaendert, geraete=[])

        class Regelung:
            werteGeaendert = k.werteGeaendert
            __call__ = staticmethod(self.werte.get)
        k.regelung = Regelung()
        k.selbstmeldung = lambda titel, text: self.gesagt.append(text)
        self.z = zubehoer.Zubehoer(k)

    def stand(self, prozent, **w):
        self.k.funk.geraete = [] if prozent is None else [funk(akku=prozent, **w)]
        self.k.geaendert.emit()

    def test_zweimal_je_entladung(self):
        for p in (40, 21, 20, 19, None, 18, 21, 19, 5, 4, 3):       # aus und wieder an oder ein Schwanken um die Grenze zählt nicht neu
            self.stand(p)
        self.assertEqual(self.gesagt, ["„Kopfhörer“ hat noch 20 %. Bitte bald laden.", "„Kopfhörer“ hat noch 5 %. Bitte bald laden."])
        self.stand(80)
        self.stand(15)
        self.assertEqual(len(self.gesagt), 3)

    def test_abschaltbar(self):
        self.werte["strom.zubehoer"] = False
        self.stand(3)
        self.assertEqual(self.gesagt, [])
        self.assertTrue(self.z.liste[0]["niedrig"], "Die Anzeige bleibt")

    def test_iphone_warnt_selbst(self):
        self.k.iphone = SimpleNamespace(sitzungen={funk()["pfad"]: None})
        self.stand(3)
        self.assertEqual(self.gesagt, [])

    def test_grenze_gilt_sofort(self):
        self.stand(30)
        self.assertFalse(self.z.liste[0]["niedrig"])
        self.werte["strom.zubehoer_ab"] = 35
        self.k.werteGeaendert.emit()
        self.assertTrue(self.z.liste[0]["niedrig"])


if __name__ == "__main__":
    unittest.main()
