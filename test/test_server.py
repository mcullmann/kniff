"""Prüft die Server von „Terminal“: Adressen, ~/.ssh/config, eigene Einträge, Aufruf von ssh, Einträge im Startmenü."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kniff import server  # noqa: E402

SSH = """
# Kommentar
Host keller
    HostName 192.0.2.10
    User kind
Host=dach garten   # zwei Namen
  HostName = 192.0.2.11
Host *.beispiel !nein gast?
  User egal
Host github.com
  User git
Host ablage
  HostName git.beispiel
  User git
Host -oProxyCommand=boese "a b"
  HostName x
Match host foo
  User niemand
Include mehr.d/*
Host *
  User alle
"""


class Fall(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        (self.o / ".ssh/mehr.d").mkdir(parents=True)
        (self.o / ".ssh/config").write_text(SSH, "utf-8")
        (self.o / ".ssh/mehr.d/eins").write_text("Host schuppen\n HostName 192.0.2.12\n", "utf-8")
        p = mock.patch.dict(os.environ, {"HOME": str(self.o), "XDG_CONFIG_HOME": str(self.o / "c"), "XDG_CACHE_HOME": str(self.o / "k"), "XDG_RUNTIME_DIR": str(self.o)})
        p.start()
        self.addCleanup(p.stop)

    def namen(self):
        return [s["name"] for s in server.liste()]


class Adressen(unittest.TestCase):
    def test_gute(self):
        for t, soll in (("web", ("", "web", 0)), ("ich@web.beispiel", ("ich", "web.beispiel", 0)), (" ich@192.0.2.1:2222 ", ("ich", "192.0.2.1", 2222)),
                        ("ssh -p 22 ich@web", ("ich", "web", 22)), ("ssh ich@web -p2200", ("ich", "web", 2200)), ("ssh -l ich web", ("ich", "web", 0)),
                        ("ssh://ich@web:23/", ("ich", "web", 23)), ("ich@[2001:db8::1]:24", ("ich", "[2001:db8::1]", 24)), ("2001:db8::1", ("", "[2001:db8::1]", 0))):
            a = server.pruefe_adresse(t)
            self.assertEqual((a["benutzer"], a["rechner"], a["port"]), soll, t)
            self.assertEqual(server.pruefe_adresse(server.adresse(a)), a, t)

    def test_schlechte(self):
        for t in ("", "  ", "a b", "-oProxyCommand=x", "ich@-oProxyCommand=x", "-x@web", "ssh -o ProxyCommand=x web", "web;ls", "web`ls`", "$(ls)@web", "web:0", "web:99999", "web:x", "'", "ssh", "a\nb", "ssh -p"):
            with self.assertRaises(ValueError, msg=t):
                server.pruefe_adresse(t)


class Liste(Fall):
    def test_ssh_config(self):
        self.assertEqual(self.namen(), ["keller", "dach", "garten", "schuppen"])
        self.assertEqual(server.liste()[0]["zusatz"], "kind@192.0.2.10")

    def test_include_im_kreis(self):
        (self.o / ".ssh/mehr.d/eins").write_text("Include config\nHost schuppen\n", "utf-8")
        self.assertEqual(set(self.namen()), {"keller", "dach", "garten", "schuppen"})

    def test_eintragen_aendern_entfernen(self):
        vorher = self.namen()
        k = server.merke("", "ich@web:2222")
        self.assertEqual(self.namen(), vorher + ["web"])       # die Ziffern der anderen bleiben
        self.assertEqual(server.merke("Küche & Co", "ich@web", "tmux attach", k), k)
        s = server.finde("5")
        self.assertEqual((s["name"], s["port"], s["befehl"]), ("Küche & Co", 0, "tmux attach"))
        self.assertNotEqual(server.merke("web", "web2"), k)
        server.verschiebe(k, -4)
        self.assertEqual(self.namen()[0], "Küche & Co")
        server.entferne(k)
        self.assertNotIn("Küche & Co", self.namen())
        self.assertEqual(server.datei().stat().st_mode & 0o77, 0)

    def test_ausblenden_laesst_ssh_config_in_ruhe(self):
        server.entferne(server.finde("keller")["id"])
        self.assertNotIn("keller", self.namen())
        self.assertEqual((self.o / ".ssh/config").read_text("utf-8"), SSH)
        server.zeige_alle()
        self.assertIn("keller", self.namen())

    def test_kaputte_dateien(self):
        server.datei().parent.mkdir(parents=True)
        for t in ("{", "[]", "null", '{"eigene": 5, "reihe": 3, "weg": {}}', '{"eigene": [1, {"id": "../x", "adresse": "web"}, {"id": "a", "adresse": "-oX"}, {"id": "b", "name": 5, "adresse": "w"}]}'):
            server.datei().write_text(t, "utf-8")
            self.assertEqual(len(self.namen()), 4, t)

    def test_farben_verschieden(self):
        self.assertEqual(len({s["farbe"] for s in server.liste()}), 4)


class Aufruf(Fall):
    def test_befehl(self):
        k = server.merke("w", "ich@web:2222", "htop; ls")
        b = server.befehl(server.finde(k))
        self.assertEqual(b[-4:], ["-t", "--", "ich@web", "htop; ls"])
        self.assertIn("2222", b)
        b = server.befehl(server.finde("keller"), teilen=False)
        self.assertEqual(b, ["ssh", "--", "keller"])

    def test_ipv6_ohne_klammern(self):
        self.assertEqual(server.befehl({"benutzer": "", "rechner": "[2001:db8::1]", "port": 0, "befehl": ""}, False)[-1], "2001:db8::1")


class Starter(Fall):
    def test_schreiben_und_aufraeumen(self):
        k = server.merke("Zeile\nExec=boese \\n", "web")
        server.schreibe_starter()
        o = self.o / "k/kniff/daten/applications"
        self.assertEqual(len(list(o.glob("*.desktop"))), 5)
        t = (o / f"{server.VORNE}{k}.desktop").read_text("utf-8")
        self.assertEqual([z for z in t.splitlines() if z.startswith("Exec")], [f"Exec=/usr/bin/kniff terminal --server {k}"])
        self.assertIn(f"StartupWMClass={server.VORNE}{k}", t)
        server.entferne(k)
        server.schreibe_starter()
        self.assertEqual(len(list(o.glob("*.desktop"))), 4)
        self.assertEqual(len(list((self.o / "k/kniff/server").glob("*.svg"))), 4)

    def test_keine_zugangsdaten(self):
        server.merke("w", "ich@web")
        self.assertEqual(set(json.loads(server.datei().read_text("utf-8"))["eigene"][0]), {"id", "name", "adresse", "befehl", "farbe"})


if __name__ == "__main__":
    unittest.main()
