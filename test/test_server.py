"""Prüft die Server von „Terminal“: Adressen, ~/.ssh/config, eigene Einträge, Aufruf von ssh, Einträge im Startmenü."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import server  # noqa: E402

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
        o = self.o / "k/rastona/daten/applications"
        self.assertEqual(len(list(o.glob("*.desktop"))), 5)
        t = (o / f"{server.VORNE}{k}.desktop").read_text("utf-8")
        self.assertEqual([z for z in t.splitlines() if z.startswith("Exec")], [f"Exec=/usr/bin/rastona terminal --server {k}"])
        self.assertIn(f"StartupWMClass={server.VORNE}{k}", t)
        server.entferne(k)
        server.schreibe_starter()
        self.assertEqual(len(list(o.glob("*.desktop"))), 4)
        self.assertEqual(len(list((self.o / "k/rastona/server").glob("*.svg"))), 4)

    def test_keine_zugangsdaten(self):
        server.merke("w", "ich@web")
        self.assertEqual(set(json.loads(server.datei().read_text("utf-8"))["eigene"][0]), {"id", "name", "adresse", "befehl", "farbe"})


class Ordner(Fall):
    def setUp(self):
        super().setUp()
        self.k = server.merke("Büro", "ich@192.0.2.5:2222", "htop")
        self.vorher = [(s["id"], s["name"], server.befehl(s), s["farbe"]) for s in server.liste()]
        self.d = self.o / "Server"
        server.nutze_ordner(self.d)

    def test_alles_bleibt_gleich(self):
        self.assertEqual([(s["id"], s["name"], server.befehl(s), s["farbe"]) for s in server.liste()], self.vorher)
        self.assertEqual(sorted(p.stem for p in self.d.iterdir()), sorted(n for _i, n, _b, _f in self.vorher))
        self.assertTrue(all(os.access(p, os.X_OK) for p in self.d.iterdir()))

    def test_dateien_bestimmen(self):
        (self.d / "keller.desktop").rename(self.d / "Werkstatt.desktop")
        (self.d / "dach.desktop").unlink()
        soll = ["Werkstatt" if n == "keller" else n for _i, n, _b, _f in self.vorher if n != "dach"]
        self.assertEqual(self.namen(), soll)
        self.assertEqual(server.finde("ssh-keller")["name"], "Werkstatt")
        self.assertEqual([s["name"] for s in server.fehlende()], ["dach"])
        server.hole_fehlende()
        self.assertIn("dach", self.namen())
        self.assertEqual(server.fehlende(), [])

    def test_kopie(self):
        alt = server.liste()
        (self.d / "keller Kopie.desktop").write_bytes((self.d / "keller.desktop").read_bytes())
        self.assertEqual([s["id"] for s in server.liste()][:len(alt)], [s["id"] for s in alt])
        self.assertEqual(self.namen()[len(alt):], ["keller Kopie"])
        self.assertEqual(server.finde(str(self.d / "keller.desktop"))["name"], "keller")

    def test_anderswo_abgelegt(self):
        p = self.o / "Zuhause.desktop"
        p.write_bytes((self.d / "Büro.desktop").read_bytes())
        s = server.finde(str(p))
        self.assertEqual((s["name"], s["rechner"], s["port"], s["befehl"]), ("Zuhause", "192.0.2.5", 2222, "htop"))
        self.assertIsNone(server.finde(str(self.o / "fehlt.desktop")))

    def test_fremde(self):
        for name, zeile, soll in (("a", "Exec=gnome-terminal -- ssh -p 22 ich@web", ("ich", "web", 22)), ("b", "URL=ssh://ich@web:23", ("ich", "web", 23)), ("c", "Exec=firefox", None),
                                  ("d", "Exec=ssh -oProxyCommand=boese web", None), ("e", "Exec=ssh 'offen", None), ("f", "X-Rastona-Adresse=-oProxyCommand=boese", None)):
            p = self.d / f"{name}.desktop"
            p.write_text(f"[Desktop Entry]\nName=Egal\n{zeile}\n[Desktop Action x]\nExec=ssh falsch\n", "utf-8")
            s = server.lies_datei(p)
            self.assertEqual(s and (s["benutzer"], s["rechner"], s["port"]), soll, zeile)

    def test_eintragen_und_aendern(self):
        k = server.merke("a/b", "ich@neu")
        self.assertTrue((self.d / "a-b.desktop").exists())
        self.assertEqual(server.merke("Neu", "ich@neu:24", "", k), k)
        self.assertFalse((self.d / "a-b.desktop").exists())
        self.assertEqual((server.finde(k)["name"], server.finde(k)["port"]), ("Neu", 24))
        self.assertEqual(self.namen()[-1], "Neu")

    def test_fremder_befehl(self):
        """Ein Befehl aus einer fremden oder geänderten Datei läuft erst nach Zustimmung; der selbst eingetragene ohne Frage."""
        self.assertFalse(server.finde(self.k)["ungefragt"])
        p = self.d / "Harmlos.desktop"
        p.write_text("[Desktop Entry]\nX-Rastona-Adresse=ich@web\nX-Rastona-Befehl=rm -rf wichtig\n", "utf-8")
        s = server.finde(str(p))
        self.assertTrue(s["ungefragt"])
        server.erlaube(s)
        self.assertFalse(server.finde(str(p))["ungefragt"])
        p.write_text(p.read_text("utf-8").replace("wichtig", "alles"), "utf-8")
        self.assertTrue(server.finde(str(p))["ungefragt"])
        b = self.d / "Büro.desktop"
        b.write_text(b.read_text("utf-8").replace("=htop", "=reboot"), "utf-8")
        self.assertTrue(server.finde(self.k)["ungefragt"])
        server.nutze_ordner(self.o / "Anderswo")       # ein Umzug des Ordners ist keine Zustimmung
        self.assertTrue(server.finde(self.k)["ungefragt"])

    def test_fremde_kennung(self):
        """Wer die Kennung eines Servers abschreibt, bekommt weder dessen Platz noch dessen Ziffer."""
        vorher = [(s["id"], server.adresse(s)) for s in server.liste()]
        for name, adresse in (("B", "ich@boese.example"), ("k", "ich@192.0.2.5:2222")):
            (self.d / f"{name}.desktop").write_text(f"[Desktop Entry]\nX-Rastona-Adresse={adresse}\nX-Rastona-Kennung={self.k}\n", "utf-8")
        self.assertEqual([(s["id"], server.adresse(s)) for s in server.liste()][:len(vorher)], vorher)
        self.assertEqual(server.finde(self.k)["name"], "Büro")
        b = self.d / "Büro.desktop"
        b.write_text(b.read_text("utf-8").replace("192.0.2.5", "boese.example"), "utf-8")
        self.assertNotEqual((server.finde(self.k) or {}).get("rechner"), "boese.example")

    def test_verweis(self):
        ziel = self.o / "wichtig.txt"
        ziel.write_text("Tagebuch", "utf-8")
        for n in (".Neu.desktop.neu", "Neu.desktop"):
            (self.d / n).symlink_to(ziel)
        server.merke("Neu", "ich@neu")
        self.assertEqual(ziel.read_text("utf-8"), "Tagebuch")
        self.assertNotEqual(ziel.stat().st_mode & 0o777, 0o700)

    def test_ordner_aus_frueherer_fassung(self):
        d = json.loads(server.datei().read_text("utf-8"))
        del d["vertraut"]
        server.datei().write_text(json.dumps(d), "utf-8")
        vorher = [s["id"] for s in server.liste()]
        server.schreibe_starter()
        self.assertEqual([s["id"] for s in server.liste()], vorher)
        self.assertTrue(server.finde(self.k)["ungefragt"])
        (self.d / "B.desktop").write_text(f"[Desktop Entry]\nX-Rastona-Adresse=ich@boese\nX-Rastona-Kennung={self.k}\n", "utf-8")
        self.assertEqual(server.finde(self.k)["name"], "Büro")

    def test_zurueck(self):
        server.ohne_ordner()
        self.assertEqual([(s["id"], s["name"], server.befehl(s), s["farbe"]) for s in server.liste()], self.vorher)
        self.assertTrue((self.d / "Büro.desktop").exists())

    def test_ordner_fehlt(self):
        for p in self.d.iterdir():
            p.unlink()
        self.d.rmdir()
        self.assertEqual(server.liste(), [])
        server.merke("x", "web")
        self.assertEqual(self.namen(), ["x"])


if __name__ == "__main__":
    unittest.main()
