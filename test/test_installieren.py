"""Prüft die Hinweise des Installers für Systeme ohne Plasma 6."""
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

PFAD = str(Path(__file__).resolve().parent.parent / "installieren")
lader = importlib.machinery.SourceFileLoader("installieren", PFAD)
installieren = importlib.util.module_from_spec(importlib.util.spec_from_loader("installieren", lader))
lader.exec_module(installieren)


class Rat(unittest.TestCase):
    def test_zu_altes_ubuntu_und_mint_bekommen_keinen_installationsbefehl(self):
        for o in ({"ID": "ubuntu", "PRETTY_NAME": "Ubuntu 24.04 LTS"}, {"ID": "linuxmint", "ID_LIKE": "ubuntu debian", "PRETTY_NAME": "Linux Mint 22"}):
            text = installieren.rat(o, lambda p: 5 if p == "plasma-desktop" else 0)
            self.assertIn("nur Plasma 5", text)
            self.assertNotIn("sudo", text)

    def test_neues_ubuntu_bekommt_nur_pakete_die_es_gibt(self):
        text = installieren.rat({"ID": "ubuntu"}, lambda p: 6)
        self.assertIn("apt install kde-plasma-desktop kwin-style-aurorae plasma-session-wayland", text)
        text = installieren.rat({"ID": "debian"}, lambda p: 6 if p == "plasma-desktop" else 0)
        self.assertNotIn("aurorae", text)

    def test_andere_systeme(self):
        for art, wort in (("fedora", "dnf"), ("arch", "pacman"), ("opensuse", "zypper"), ("unbekannt", "Bitte auf")):
            self.assertIn(wort, installieren.rat({"ID": art}, lambda p: 0))


if __name__ == "__main__":
    unittest.main()
