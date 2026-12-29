"""Bilder der Symbole älterer Programme und Einfügen je nach Fensterklasse."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import ablage, altsymbole  # noqa: E402


class Bild(unittest.TestCase):
    def bild(self, seite, voll):
        return b"".join(b"\x10\x20\x30\xff" if voll(x, y) else bytes(4) for y in range(seite) for x in range(seite))

    def test_grund_wird_durchsichtig(self):
        aus = altsymbole.ohne_grund(struct.pack("=2I", altsymbole.GRUND, 0xFF3300))
        self.assertEqual(struct.unpack("=2I", aus), (0, 0xFFFF3300))

    def test_deckkraft_herausgerechnet(self):
        self.assertEqual(altsymbole.ungerechnet(bytes((64, 0, 128, 128))), bytes((127, 0, 255, 128)))
        self.assertEqual(altsymbole.ungerechnet(bytes((1, 2, 3, 255)) + bytes(4)), bytes((1, 2, 3, 255)) + bytes(4))

    def test_leerer_rand_faellt_weg(self):
        seite, daten = altsymbole.beschnitten(self.bild(32, lambda x, y: 8 <= x < 24 and 8 <= y < 24), 32)
        self.assertEqual((seite, daten), (16, b"\x10\x20\x30\xff" * 256))

    def test_grosses_leeres_und_winziges_bild(self):
        for voll in (lambda x, y: True, lambda x, y: False, lambda x, y: 2 <= x < 30):
            b = self.bild(32, voll)
            self.assertEqual(altsymbole.beschnitten(b, 32), (32, b))
        seite, daten = altsymbole.beschnitten(self.bild(32, lambda x, y: x == y == 16), 32)      # ein Punkt wird nicht riesig
        self.assertEqual((seite, len(daten)), (8, 256))


class Einfuegen(unittest.TestCase):
    def test_terminals(self):
        for k in ("konsole", "yakuake", "Guake", "Tilda", "kgx", "Xfce4-terminal", "Gnome-terminal", "org.wezfurlong.wezterm", "st-256color"):
            self.assertEqual(ablage.einfuegetasten(k), ("Control_L", "Shift_L", "v"), k)
        for k in ("XTerm", "UXTerm", "URxvt"):
            self.assertEqual(ablage.einfuegetasten(k), ablage.AUSWAHLTASTEN, k)
        for k in ("firefox", "Steam", "rastona-dateien", ""):
            self.assertEqual(ablage.einfuegetasten(k), ("Control_L", "v"), k)


if __name__ == "__main__":
    unittest.main()
