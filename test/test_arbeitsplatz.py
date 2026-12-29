"""Prüft die Arbeitsplätze von „Terminal“: speichern, lesen, beschädigte Dateien, der Aufruf je Feld, Einträge im Startmenü."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import arbeitsplatz, server  # noqa: E402


def feld(art="terminal", **mehr):
    return {"art": art, "befehl": "", "weiter": False, "sitzung": "", **({"ordner": "/tmp"} if art == "terminal" else {"server": "web", "adresse": "ich@web", "name": "Web"}), **mehr}


def paar(teil, a, b, bei=.5):
    return {"teil": teil, "bei": bei, "a": a, "b": b}


class Fall(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        p = mock.patch.dict(os.environ, {"HOME": str(self.o), "XDG_CONFIG_HOME": str(self.o / "c"), "XDG_CACHE_HOME": str(self.o / "k"), "XDG_RUNTIME_DIR": str(self.o)})
        p.start()
        self.addCleanup(p.stop)

    def test_hin_und_zurueck(self):
        vier = paar("unten", paar("rechts", feld(), feld("server")), paar("rechts", feld("server", befehl="htop"), feld()), .4)
        k = arbeitsplatz.merke("Alle Server", [vier, feld()])
        self.assertEqual(k, "platz--alle-server")
        p = arbeitsplatz.finde("alle server")
        self.assertEqual(p["reiter"], [vier, feld()])
        self.assertEqual(len(arbeitsplatz.felder(p["reiter"][0])), 4)
        self.assertEqual(arbeitsplatz.merke("Neu", [feld()], k), k)
        self.assertEqual([q["name"] for q in arbeitsplatz.liste()], ["Neu"])
        arbeitsplatz.entferne(k)
        self.assertEqual(arbeitsplatz.liste(), [])

    def test_namen(self):
        arbeitsplatz.merke("Eins", [feld()])
        for name in ("", "  ", "eins"):
            with self.assertRaises(ValueError):
                arbeitsplatz.merke(name, [feld()])
        with self.assertRaises(ValueError):
            arbeitsplatz.merke("Leer", [])
        self.assertNotEqual(arbeitsplatz.merke("Eins!", [feld()]), "platz--eins")

    def test_beschaedigt(self):
        d = arbeitsplatz.datei()
        d.parent.mkdir(parents=True)
        tief = feld()
        for _ in range(40):
            tief = paar("rechts", tief, feld())
        for v in (None, 3, {}, [1], [{"id": "../x", "reiter": [feld()]}], [{"id": "platz--a", "reiter": [{"art": "zukunft"}]}], [{"id": "platz--a", "reiter": [feld("server", adresse="-oProxyCommand=x")]}]):
            d.write_text(json.dumps(v), "utf-8")
            self.assertEqual(arbeitsplatz.liste(), [], v)
        d.write_text(json.dumps([{"id": "platz--a", "name": "A", "reiter": [paar("rechts", {"art": "zukunft"}, feld(), "x"), tief]}]), "utf-8")
        self.assertEqual(arbeitsplatz.liste()[0]["reiter"][0], feld())
        d.write_text("{kaputt", "utf-8")
        self.assertEqual(arbeitsplatz.liste(), [])

    def test_sitzungen(self):
        k = arbeitsplatz.merke("Büro", [paar("rechts", feld(weiter=True), feld("server", weiter=True))])
        a, b = arbeitsplatz.felder(arbeitsplatz.finde(k)["reiter"][0])
        self.assertTrue(a["sitzung"] and b["sitzung"] and a["sitzung"] != b["sitzung"])
        arbeitsplatz.merke("Büro", [paar("unten", dict(b), dict(a))], k)
        self.assertEqual([f["sitzung"] for f in arbeitsplatz.felder(arbeitsplatz.finde(k)["reiter"][0])], [b["sitzung"], a["sitzung"]])

    def test_server_ohne_eintrag(self):
        s = arbeitsplatz.server_von(feld("server"), [])
        self.assertEqual(server.befehl(s, teilen=False), ["ssh", "--", "ich@web"])

    def test_aufruf(self):
        """Die Shell auf dem Server bekommt eine Zeile; der Befehl darin kommt unverändert an."""
        s = {"benutzer": "", "rechner": "web", "port": 0, "befehl": "uptime"}
        self.assertEqual(arbeitsplatz.fernbefehl(s, {}), "uptime")
        boese = """echo 'a  b' "$((1+2))" ; echo "it's\""""
        zeile = arbeitsplatz.fernbefehl(s, {"befehl": boese, "weiter": False, "sitzung": ""})
        umgebung = {**os.environ, "SHELL": "/bin/true"}
        self.assertEqual(subprocess.run(["sh", "-c", zeile], env=umgebung, capture_output=True, text=True).stdout, "a  b 3\nit's\n")
        ruf = self.o / "tmux"
        ruf.write_text('#!/bin/sh\nfor a; do printf "<%s>" "$a"; done\n')
        ruf.chmod(0o700)
        zeile = arbeitsplatz.fernbefehl(s, {"befehl": boese, "weiter": True, "sitzung": "rastona-x-1"})
        aus = subprocess.run(["sh", "-c", zeile], env={**umgebung, "PATH": f"{self.o}:{os.environ['PATH']}"}, capture_output=True, text=True).stdout
        self.assertTrue(aus.startswith(f"<new-session><-A><-s><rastona-x-1><{boese}\nexec "), aus)

    def test_startmenue(self):
        k = arbeitsplatz.merke("Alle Server", [paar("rechts", feld(), feld())])
        server.schreibe_starter()
        d = self.o / "k/rastona/daten/applications" / f"rastona-server-{k}.desktop"
        self.assertIn(f"--arbeitsplatz {k}\n", d.read_text("utf-8"))
        arbeitsplatz.entferne(k)
        server.schreibe_starter()
        self.assertFalse(d.exists())


if __name__ == "__main__":
    unittest.main()
