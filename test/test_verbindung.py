"""Prüft die Regeln, nach denen Rastona KDE Connect zum Neuverbinden anstößt. Ohne Bildschirm, Dienst und Netz."""
import json
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import verbindung as v  # noqa: E402


class Regeln(unittest.TestCase):
    def ablauf(self, r, von, bis, adressen=("10.0.0.2",), schlaf=0, fehlt=False, tot=False):
        """[(Zeit, Grund)] bei einem Blick je fünf Sekunden"""
        aus = []
        for t in range(von, bis, 5):
            r.netz(t, list(adressen), schlaf)
            if w := r.noetig(t, fehlt, tot):
                aus.append((t, w))
        return aus

    def test_ruhe_wenn_alles_da_ist(self):
        self.assertEqual(self.ablauf(v.Regler(), 0, 3600), [])

    def test_nach_wechsel_und_schlaf(self):
        r = v.Regler()
        self.ablauf(r, 0, 100)
        self.assertEqual(self.ablauf(r, 100, 300, ["10.0.0.9"]), [(105, "wechsel")])        # einmal genügt, wenn danach alles da ist
        self.assertEqual(self.ablauf(r, 300, 500, ["10.0.0.9"], schlaf=200), [(305, "wechsel")])
        self.assertEqual([t for t, _ in self.ablauf(r, 500, 535, ["10.0.0.7"], schlaf=200, fehlt=True)], [500, 505, 510, 530])

    def test_kurz_ohne_netz(self):
        r = v.Regler()
        self.ablauf(r, 0, 50)
        self.assertEqual(self.ablauf(r, 50, 80, []), [])
        self.assertEqual(self.ablauf(r, 80, 200), [])
        self.ablauf(r, 200, 230, [])
        self.assertEqual(self.ablauf(r, 230, 300, ["10.0.0.3"]), [(235, "wechsel")])

    def test_wird_geduldiger(self):
        zeiten = [t for t, _ in self.ablauf(v.Regler(), 0, 4000, fehlt=True)]
        abstaende = [b - a for a, b in zip(zeiten, zeiten[1:])]
        self.assertEqual(abstaende[:5], [60, 120, 300, 900, 900])       # ein Handy, das unterwegs ist, soll die anderen nicht stören

    def test_stillstand(self):
        r = v.Regler()
        self.assertEqual([t for t, _ in self.ablauf(r, 0, 100, tot=True)], [0, 60])
        self.assertEqual(r.noetig(100, True, False, kopiert=True), "fehlt")     # wer gerade kopiert, wartet darauf
        self.assertEqual(r.noetig(110, True, False, kopiert=True), "")
        self.assertEqual(r.noetig(140, False, False, kopiert=True), "")


class System(unittest.TestCase):
    KOPF = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"

    def zeile(self, hier, dort, zustand, mal, uid=None):
        return f"   0: {hier} {dort} {zustand} 00000001:00000000 01:00000018 {mal:08X} {os.getuid() if uid is None else uid:5d}        0 1 1 0\n"

    @unittest.skipUnless(sys.byteorder == "little", "die Muster sind für diese Bauart")
    def test_leitungen(self):
        t = self.KOPF + self.zeile("01004D0A:B100", "02004D0A:06B4", "01", 6) + self.zeile("01004D0A:B101", "03004D0A:06B4", "02", 2) + self.zeile("01004D0A:B102", "04004D0A:01BB", "01", 9)
        t += self.zeile("01004D0A:B100", "05004D0A:06B4", "02", 9, uid=os.getuid() + 1)
        l = v.leitungen([t, self.KOPF + self.zeile("0000000000000000FFFF000001004D0A:06B4", "0000000000000000FFFF000006004D0A:C000", "01", 0)])
        self.assertEqual([(z, a) for z, a, *_ in l], [("steht", "10.77.0.2"), ("ruft", "10.77.0.3"), ("steht", "10.77.0.6")])
        self.assertTrue(v.tot(l))
        self.assertFalse(v.tot(l[1:]))
        self.assertEqual(v.ausgesperrt(l), {"10.77.0.3"})

    def test_ausweis(self):
        gut = {"id": 1, "type": "kdeconnect.identity", "body": {"deviceId": "_a-b_", "deviceName": "PC\n\x1b[1m", "deviceType": "desktop", "tcpPort": 1716}}
        self.assertEqual(v.ausweis(json.dumps(gut).encode()), {"id": "_a_b_", "name": "PC[1m", "art": "desktop"})
        for schlecht in (b"", b"\xff", b"[]", b"{}", b"[" * 60000, json.dumps(gut | {"type": "x"}).encode(), json.dumps(gut | {"body": {"deviceId": "../x"}}).encode(), json.dumps(gut | {"body": []}).encode()):
            self.assertIsNone(v.ausweis(schlecht), schlecht[:20])

    def test_nur_aus_dem_eigenen_netz(self):
        """Gefälschte Absender dürfen den Rechner nicht dazu bringen, ins Internet zu rufen."""
        r = lambda ziel, weiter, maske: "\t".join(("eth0", *(f"{int.from_bytes(socket.inet_aton(a), sys.byteorder):08X}" for a in (ziel, weiter)), "0001", "0", "0", "0", f"{int.from_bytes(socket.inet_aton(maske), sys.byteorder):08X}", "0"))
        t = "\n".join(("Iface Destination", r("0.0.0.0", "192.168.7.1", "0.0.0.0"), r("192.168.7.0", "0.0.0.0", "255.255.255.0"), r("10.9.0.0", "192.168.7.2", "255.255.0.0")))
        self.assertEqual([v.im_eigenen_netz(a, t) for a in ("192.168.7.44", "203.0.113.9", "10.9.0.4", "quatsch")], [True, False, False, False])

    def test_geraeteliste_bleibt_wie_sie_war(self):
        from rastona import handy
        for bleibt, danach in ((False, ["10.0.0.9"]), (True, ["10.0.0.9", "10.0.0.2"])):
            liste, rufe = ["10.0.0.9"], []

            def rufe_nach(_b, _p, _s, was, werte=None, _f=0):
                rufe.append((was, list(liste)))
                if was == "Set":
                    liste[:] = werte.unpack()[2]
            with mock.patch.object(handy, "rufe", rufe_nach), mock.patch.object(handy, "alles", lambda *_: {"customDevices": list(liste)}):
                v.stosse_an(None, ["10.0.0.2", "10.0.0.9"], bleibt, lambda _s: None)
            self.assertIn(("forceOnNetworkChange", ["10.0.0.9", "10.0.0.2"]), rufe)
            self.assertEqual(liste, danach)     # selbst Eingetragenes überlebt immer

    def test_dateien(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": o, "XDG_CACHE_HOME": o}):
            self.assertEqual((v.gekoppelte(), v.adressbuch()), (set(), {}))
            (Path(o) / "kdeconnect").mkdir()
            (Path(o) / "kdeconnect/trusted_devices").write_text('[_abc_]\ncertificate="-----BEGIN"\nname=PC\n\n[_d_]\nname=[x]\n')
            self.assertEqual(v.gekoppelte(), {"_abc_", "_d_"})
            h = v.Halter()
            h.notiere({"_abc_": "10.0.0.2", "_fremd_": "10.0.0.3"})
            self.assertEqual(v.adressbuch(), {"_abc_": "10.0.0.2"})     # nur Gekoppeltes
            h.notiere({"_abc_": "10.0.0.4"})
            self.assertEqual(v.adressbuch(), {"_abc_": "10.0.0.4"})
            self.assertTrue(v.teilt_von_selbst("_abc_"))
            (Path(o) / "kdeconnect/_abc_/kdeconnect_clipboard").mkdir(parents=True)
            (Path(o) / "kdeconnect/_abc_/kdeconnect_clipboard/config").write_text("[General]\nautoShare=false\nsendPassword=false\n")
            self.assertFalse(v.teilt_von_selbst("_abc_"))
            v.merkliste().write_text("[kaputt")
            self.assertEqual(v.adressbuch(), {})


if __name__ == "__main__":
    unittest.main()
