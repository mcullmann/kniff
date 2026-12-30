"""Akkus von Maus, Tastatur und Kopfhörern (zubehoer.py): was angezeigt wird und wann gewarnt wird."""
import json
import os
import sys
import tempfile
import time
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

    def test_erfundene_prozente(self):
        """Genau so gemeldet von UPower 1.90.3: eine MX Vertical am Kabel, ihr Empfänger steckt noch. „50 %“ ist beide Male erfunden."""
        maus = {"Type": 5, "Model": "MX Vertical", "Percentage": 50.0, "BatteryLevel": 0}
        zeilen = [zubehoer.aus_upower(P + "battery_hidpp_battery_0", geraet(**maus, State=0)), zubehoer.aus_upower(P + "battery_hidpp_battery_1", geraet(**maus, State=1))]
        self.assertIsNone(zeilen[0])
        z, = zubehoer.zusammen(zeilen[1:], [], 60)
        self.assertEqual((z["text"], z["bekannt"], z["niedrig"], z["kritisch"], z["laedt"]), ("wird geladen", False, False, False, True))
        self.assertIsNone(zubehoer.aus_upower(P + "a", geraet(**maus, State=2)))
        l = zubehoer.zusammen([*zeilen[1:], zubehoer.aus_upower(P + "b", geraet(Percentage=90.0))], [], 20)
        self.assertEqual([z["bekannt"] for z in l], [True, False], "Wer etwas verrät, steht vorn")

    def test_headsetcontrol(self):
        def lies(**akku):
            return zubehoer.aus_headsetcontrol(json.dumps({"devices": [{"device": "Logitech G733", "id_vendor": "0x046d", "id_product": "0x0ab5", "battery": akku}]}))
        z, = lies(status="BATTERY_AVAILABLE", level=42)
        self.assertEqual((z["name"], z["prozent"], z["laedt"], z["zeichen"]), ("Logitech G733", 42, False, "kopfhoerer"))
        z, = lies(status="BATTERY_CHARGING", level=-1)
        self.assertEqual((z["bekannt"], z["laedt"]), (False, True))
        self.assertEqual(lies(status="BATTERY_UNAVAILABLE", level=-1), [])
        for text in ("", "Found Logitech G733!", "[]", '{"devices": [{"device": "x"}]}', '{"devices": null}', '{"devices": [1]}'):
            self.assertEqual(zubehoer.aus_headsetcontrol(text), [])

    def test_headset_nicht_doppelt(self):
        headset = zubehoer.zeile("headset-1", "Logitech G733", "kopfhoerer", "Kopfhörer", 42)
        kern = zubehoer.aus_upower(P + "a", geraet(Type=17, Model="G733 Gaming Headset"))
        self.assertEqual([z["name"] for z in zubehoer.zusammen([kern], [], 20, [headset])], ["G733 Gaming Headset"])
        self.assertEqual(len(zubehoer.zusammen([zubehoer.aus_upower(P + "a", geraet(Model="Maus G733"))], [], 20, [headset])), 2)

    def test_razer(self):
        z = zubehoer.aus_razer("XX1", "Razer Viper Ultimate (Wireless)", "mouse", 40.4, False)
        self.assertEqual((z["zeichen"], z["prozent"]), ("maus", 40))
        for stand in (0.0, -1.0, None):
            self.assertIsNone(zubehoer.aus_razer("XX1", "Maus", "mouse", stand, False))
        self.assertFalse(zubehoer.aus_razer("XX1", "Maus", "mouse", 0.0, True)["bekannt"])

    def test_stummer_funkstecker(self):
        with tempfile.TemporaryDirectory() as o:
            for n, kennung in (("hidraw0", "0003:00003434:0000D030"), ("hidraw1", "0003:00003434:0000D030"), ("hidraw2", "0003:0000046D:0000C52B")):
                p = Path(o, "sys/class/hidraw", n, "device")
                p.mkdir(parents=True)
                (p / "uevent").write_text(f"DRIVER=hid-generic\nHID_ID={kennung}\nHID_NAME=Keychron Keychron Link\n")
            self.assertEqual(zubehoer.stumme(o), ["Keychron Link"])
            self.assertEqual(zubehoer.stumme(o + "/leer"), [])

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

    def test_tastatur_am_stummen_stecker(self):
        self.z.stumm_ = ["Keychron Link"]
        self.stand(50)
        self.assertEqual(self.z.stumm, "Keychron Link")
        self.stand(50, zeichen="tastatur")
        self.assertEqual(self.z.stumm, "", "Über Bluetooth steht sie in der Liste")

    def test_fragt_headsetcontrol(self):
        with tempfile.TemporaryDirectory() as o:
            p, alt = Path(o, "headsetcontrol"), os.environ["PATH"]
            p.write_text("""#!/bin/sh\necho '{"devices": [{"device": "Arctis 7", "battery": {"status": "BATTERY_AVAILABLE", "level": 9}}]}'\n""")
            p.chmod(0o755)
            try:
                os.environ["PATH"] = o + ":" + alt
                self.z.frage_headset()
                ende = time.monotonic() + 5
                while self.z.lauf and time.monotonic() < ende:
                    self.app.processEvents()
            finally:
                os.environ["PATH"] = alt
        self.assertEqual(self.gesagt, ["„Arctis 7“ hat noch 9 %. Bitte bald laden."])
        self.z.frage_headset()      # wieder entfernt
        self.assertEqual(self.z.liste, [])

    def test_grenze_gilt_sofort(self):
        self.stand(30)
        self.assertFalse(self.z.liste[0]["niedrig"])
        self.werte["strom.zubehoer_ab"] = 35
        self.k.werteGeaendert.emit()
        self.assertTrue(self.z.liste[0]["niedrig"])


if __name__ == "__main__":
    unittest.main()
