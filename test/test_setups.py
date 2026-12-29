"""Setups: Speicherformat, was nie gespeichert wird, und das Lesen dessen, was Programme zeigen."""
import json
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import setups  # noqa: E402

PLAETZE = {"links": (0, 0, .5, 1), "rechts": (.5, 0, .5, 1)}


def programm(**mehr):
    return {"marke": "0a0a0a0a", "art": "programm", "prog": "rechner", "name": "Rechner", "klasse": "Rechner", "titel": "Rechner", "flaeche": 0, "schirm": 0, "lage": "links", "zustand": "", **mehr}


def ordner(uri, marke="0b0b0b0b"):
    return {"marke": marke, "art": "dateien", "prog": "rastona-dateien", "name": "Dateien", "klasse": "rastona-dateien", "titel": "", "flaeche": 1, "schirm": 0, "lage": [.1, .1, .5, .5], "zustand": "",
            "reiter": [{"art": "ordner", "uri": uri}], "aktuell": 0}


class Eigen(unittest.TestCase):
    """Jeder Test mit eigenem, leerem Heimordner."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)
        p = unittest.mock.patch.dict(os.environ, {"HOME": t.name, "XDG_CONFIG_HOME": t.name + "/c", "XDG_CACHE_HOME": t.name + "/k", "XDG_DATA_HOME": t.name + "/d", "XDG_RUNTIME_DIR": t.name})
        p.start()
        self.addCleanup(p.stop)


class Speichern(Eigen):
    def test_merken_finden_aendern(self):
        s = setups.merke(" Arbeit ", {"fenster": [programm(), ordner("file:///tmp")], "vorn": 1})
        self.assertEqual((s["name"], len(s["fenster"]), s["vorn"], s["andere"]), ("Arbeit", 2, 1, "klein"))
        self.assertTrue(setups.KENNUNG.fullmatch(s["id"]))
        self.assertEqual(setups.finde("arbeit"), s)
        self.assertEqual(setups.eintrag(s["id"], "0b0b0b0b")["reiter"], [{"art": "ordner", "uri": "file:///tmp"}])
        self.assertEqual(setups.merke("Arbeit", {"fenster": [programm()]})["name"], "Arbeit 2")
        setups.benenne(s["id"], "Büro")
        self.assertEqual([x["name"] for x in setups.liste()], ["Büro", "Arbeit 2"])
        setups.entferne(s["id"])
        self.assertIsNone(setups.finde("Büro"))

    def test_nichts_offen_wird_nicht_gemerkt(self):
        with self.assertRaises(ValueError):
            setups.merke("Leer", {"fenster": []})
        with self.assertRaises(ValueError):
            setups.merke("  ", {"fenster": [programm()]})
        self.assertEqual(setups.liste(), [])

    def test_uebernehmen_behaelt_den_alten_stand(self):
        s = setups.merke("Arbeit", {"fenster": [programm()]})
        self.assertIsNone(setups.uebernimm(s["id"], {"fenster": []}), "ein leerer Schreibtisch darf nichts überschreiben")
        setups.uebernimm(s["id"], {"fenster": [ordner("file:///tmp")]})
        self.assertEqual(setups.finde("Arbeit")["fenster"][0]["art"], "dateien")
        setups.alter_stand(s["id"])
        self.assertEqual(setups.finde("Arbeit")["fenster"][0]["art"], "programm")
        setups.alter_stand(s["id"])
        self.assertEqual(setups.finde("Arbeit")["fenster"][0]["art"], "dateien")

    def test_kaputte_werte(self):
        for v in (None, 3, [], "x", {"art": "programm"}, {"art": "dateien", "reiter": []}, {"art": "terminal", "reiter": [{"teil": "x"}]}):
            self.assertIsNone(setups.pruefe_fenster(v), v)
        f = setups.pruefe_fenster(programm(flaeche=99, schirm=True, lage=[1, 2, "a", 4], zustand="schief", stapel=-3, dateien=["rel", "/a"], aufruf="rm"))
        self.assertEqual((f["flaeche"], f["schirm"], f["lage"], f["zustand"], f["stapel"], f["dateien"], f["aufruf"]), (0, 0, "", "", 0, ["/a"], []))
        d = setups.pruefe_dazu({"skin": "../x", "ton": 900, "still": "ja", "ki": "alles", "spiel": True, "unbekannt": 1, "leiste": {"leiste": 3}})
        self.assertEqual(d, {"spiel": True}, "ein Setup darf der KI nie mehr erlauben")
        setups.datei().parent.mkdir(parents=True)
        setups.datei().write_text("{kaputt")
        with unittest.mock.patch("sys.stderr"):
            self.assertEqual(setups.liste(), [])

    def test_ordnung_nur_mit_bekannten_fenstern(self):
        k = {"quer": True, "anteil": .4, "a": "0a0a0a0a", "b": {"quer": False, "anteil": .5, "a": "0b0b0b0b", "b": "ffffffff"}}
        self.assertEqual(setups.pruefe_ordnung(k, {"0a0a0a0a", "0b0b0b0b"}), {"quer": True, "anteil": .4, "a": "0a0a0a0a", "b": "0b0b0b0b"})

    def test_starter(self):
        s = setups.merke("Arbeit; rm\\n", {"fenster": [programm(), programm(marke="0c0c0c0c", lage="rechts")]})
        setups.schreibe_starter(PLAETZE)
        o = list((self.ort).rglob(s["id"] + ".desktop"))
        self.assertEqual(len(o), 1)
        text = o[0].read_text("utf-8")
        self.assertIn(f"Exec=/usr/bin/rastona setup {s['id']}\n", text)
        self.assertEqual(text.count("\nName="), 1)
        setups.entferne(s["id"])
        setups.schreibe_starter(PLAETZE)
        self.assertEqual(list(self.ort.rglob("setup--*")), [])


class Geheimes(unittest.TestCase):
    def test_adressen(self):
        for u, soll in (("https://ada:geheim@beispiel.de/a?x=1", "https://beispiel.de/a?x=1"), ("https://beispiel.de/login?token=abc&x=1", "https://beispiel.de/login"),
                        ("https://beispiel.de/#access_token=abc", "https://beispiel.de/"), ("https://beispiel.de/?reset_key=a", "https://beispiel.de/"),
                        ("https://beispiel.de/suche?q=apfel", "https://beispiel.de/suche?q=apfel"), ("javascript:alert(1)", ""), ("file:///etc/passwd", ""), ("https://a b", ""), (None, "")):
            self.assertEqual(setups.saubere_adresse(u), soll, u)

    def test_aufrufe_mit_passwort(self):
        for a in (["/p:geheim"], ["--password", "x"], ["-p", "x"], ["-pgeheim"], ["https://a:b@c"], ["--api-key=x"]):
            self.assertFalse(setups.harmlos(a), a)
            self.assertEqual(setups.fernaufruf(["xfreerdp", "/v:foto", *a], "foto"), [])
            self.assertEqual(setups.pruefe_fenster(programm(aufruf=["x", *a]))["aufruf"], [])
        self.assertEqual(setups.fernaufruf(["/usr/bin/xfreerdp", "/v:foto", "/u:ada"], "foto"), ["/usr/bin/xfreerdp", "/v:foto", "/u:ada"])

    def test_nur_ungefaehrliches_laeuft_noch_einmal(self):
        for a, soll in ((["ssh", "werkstatt"], "ssh werkstatt"), (["ssh", "-p", "2222", "-A", "ada@foto"], "ssh -p 2222 -A ada@foto"), (["ssh", "-p2222", "foto"], "ssh -p2222 foto"),
                        (["ssh", "foto", "rm", "-r", "x"], ""), (["rm", "-r", "x"], ""), (["bash"], ""), (["sshpass", "-pgeheim", "ssh", "foto"], ""), (["/usr/bin/htop"], "htop"), ([], ""),
                        (["ranger", "--cmd=shell rm x"], "ranger"), (["ssh", "-o", "RemoteCommand=rm x", "foto"], ""), (["tmux"], "tmux"), (["tmux", "new", "-s", "x", "rsync -a --delete a b"], "tmux new -A -s x"),
                        (["tmux", "new-session", "sh", "loesche.sh"], "tmux"), (["tmux", "a", "-t", "x", ";", "run-shell", "rm y"], "tmux new -A -s x"), (["tmux", "new", "-s", "x;rm y"], "tmux")):
            self.assertEqual(setups.wiederholbar(a), soll, a)


    def test_programme_mit_angaben_starten_nie_von_selbst(self):
        for a in (["python3", "werkzeug.py", "--loesche", "alles"], ["/opt/x/app", "--loeschen"]):
            self.assertEqual(setups.pruefe_fenster(programm(aufruf=a))["aufruf"], [], "auch nicht aus einer Datei von 0.53.0")
        for a in (["/opt/x/app"], ["virt-viewer", "foto"]):
            self.assertEqual(setups.pruefe_fenster(programm(aufruf=a))["aufruf"], a)

    def test_titel(self):
        self.assertEqual(setups.pruefe_fenster(programm(titel="Wetter\u00a0– Mozilla\u00a0Firefox\n"))["titel"], "Wetter – Mozilla Firefox")
        self.assertEqual(setups.pruefe_fenster({**ordner("file:///x"), "titel": "Geheim"})["titel"], "")

    def test_offenes_geheimfach(self):
        with tempfile.TemporaryDirectory() as t:
            fach = os.path.join(t, "Mein Fach")
            os.mkdir(fach)
            os.symlink(fach, os.path.join(t, "abkuerzung"))
            uri = Path(fach).as_uri()
            konsole = {"art": "terminal", "befehl": "", "weiter": False, "sitzung": "", "ordner": fach + "/Scheidung"}
            f = {**ordner(uri), "reiter": [{"teil": "rechts", "bei": .5, "a": {"art": "ordner", "uri": uri + "/Scheidung"}, "b": {"art": "konsole", "baum": konsole}}, {"art": "ordner", "uri": uri},
                                           {"art": "ordner", "uri": Path(t, "abkuerzung/Scheidung").as_uri()}, {"art": "ordner", "uri": "file:///usr"}]}
            aus = json.dumps(setups.ohne_faecher(setups.pruefe_fenster(f), [fach]))
            self.assertNotIn("Scheidung", aus)
            self.assertNotIn("Fach", aus)
            self.assertIn("file:///usr", aus)
            p = setups.pruefe_fenster(programm(titel="Kuendigung.txt - Editor", dateien=[fach + "/Kuendigung.txt"], aufruf=["virt-viewer", fach + "/a.vv"]))
            aus = setups.ohne_faecher(p, [fach])
            self.assertEqual((aus["titel"], aus["dateien"], aus["aufruf"]), ("", [], []))
            self.assertEqual(setups.ohne_faecher(p, []), p)
            self.assertEqual(setups.ohne_faecher(setups.pruefe_fenster(programm(titel="a.txt", dateien=["/usr/a.txt"])), [fach])["titel"], "a.txt")


class Zeigen(Eigen):
    def test_dokument_aus_aufruf_und_liste(self):
        a, b = self.ort / "Brief.odt", self.ort / "Mein Brief.odt"
        a.touch()
        b.touch()
        self.assertEqual(setups.dokumente("Brief.odt - Writer", ["writer", str(a)]), [str(a)])
        self.assertEqual(setups.dokumente("Rechnung.odt - Writer", ["writer", str(a)]), [])
        x = self.ort / "x.xbel"
        x.write_text(f'<xbel><bookmark href="{b.as_uri()}" added="1" modified="2026-01-02" visited="1"></bookmark></xbel>')
        self.assertEqual(setups.dokumente("Mein Brief.odt - Writer", ["writer"], x), [str(b)])
        b.unlink()
        self.assertEqual(setups.dokumente("Mein Brief.odt - Writer", ["writer"], x), [])

    def test_firefox(self):
        p = self.ort / "profil"
        (p / "sessionstore-backups").mkdir(parents=True)
        d = json.dumps({"windows": [{"selected": 2, "tabs": [{"index": 1, "entries": [{"url": "https://a.de/", "title": "A"}]}, {"index": 2, "entries": [{"url": "https://x.de/", "title": "X"}, {"url": "https://b.de/", "title": "B"}]}]}]}).encode()
        kopf = bytes([0xf0]) + b"\xff" * ((len(d) - 15) // 255) + bytes([(len(d) - 15) % 255])
        (p / "sessionstore-backups/recovery.jsonlz4").write_bytes(b"mozLz40\0" + struct.pack("<I", len(d)) + kopf + d)
        f = setups.fuchsfenster([p])
        self.assertEqual(f, [{"titel": "B", "adressen": ["https://a.de/", "https://b.de/"]}])
        self.assertEqual(setups.seiten_von("B — Mozilla Firefox", f), ["https://a.de/", "https://b.de/"])
        self.assertEqual(setups.seiten_von("B — Mozilla Firefox", f), [], "zweimal vergeben")
        self.assertEqual(setups.lz4(b"mozLz40\0" + struct.pack("<I", 9) + bytes([0x32]) + b"abc" + b"\3\0"), b"abcabcabc")
        for kaputt in (b"", b"mozLz40\0", b"mozLz40\0\xff\xff\xff\xff", b"mozLz40\0" + struct.pack("<I", 9) + b"\x32a", b"mozLz40\0" + struct.pack("<I", 9) + bytes([0x02, 9, 0])):
            with self.subTest(kaputt), self.assertRaises((ValueError, struct.error)):
                if not setups.lz4(kaputt):
                    raise ValueError

    def test_chromium(self):
        def befehl(art, p):
            return struct.pack("<HB", len(p) + 1, art) + p

        def seite(reiter, nr, url, titel=""):
            u, t = url.encode(), titel.encode("utf-16-le")
            p = struct.pack("<iii", reiter, nr, len(u)) + u + b"\0" * (-len(u) % 4) + struct.pack("<i", len(titel)) + t + b"\0" * (-len(t) % 4)
            return befehl(6, struct.pack("<I", len(p)) + p)
        roh = (b"SNSS" + struct.pack("<i", 3) + befehl(0, struct.pack("<ii", 1, 10)) + befehl(0, struct.pack("<ii", 1, 11)) + befehl(2, struct.pack("<ii", 10, 1)) + befehl(2, struct.pack("<ii", 11, 0))
               + seite(10, 0, "https://a.de/", "A") + seite(11, 0, "https://alt.de/", "Alt") + seite(11, 1, "https://b.de/") + befehl(7, struct.pack("<ii", 11, 1)) + befehl(8, struct.pack("<ii", 1, 0))
               + befehl(0, struct.pack("<ii", 2, 12)) + seite(12, 0, "https://zu.de/", "Zu") + befehl(17, struct.pack("<iiq", 2, 0, 0)))
        o = self.ort / "chromium/Default/Sessions"
        o.mkdir(parents=True)
        (o / "Session_1").write_bytes(roh)
        d = sqlite3.connect(o.parent / "History")
        d.execute("CREATE TABLE urls (url, title)")
        d.execute("INSERT INTO urls VALUES ('https://b.de/', 'B aus dem Verlauf')")
        d.commit()
        d.close()
        self.assertEqual(setups.chromfenster([self.ort / "chromium"]), [{"titel": "B aus dem Verlauf", "vorn": "https://b.de/", "adressen": ["https://b.de/", "https://a.de/"]}])
        for ende in range(len(roh)):      # mitten im Schreiben gelesen
            setups.chromsitzung(roh[:ende])
        self.assertFalse([p for p in self.ort.iterdir() if p.name.startswith("tmp")], "die Kopie des Verlaufs bleibt liegen")

    def test_bild_und_anteile(self):
        s = setups.merke("Arbeit", {"fenster": [programm(), programm(marke="0c0c0c0c", lage="rechts", flaeche=1)]})
        self.assertEqual(setups.zaehle(s), "2 Fenster auf 2 Arbeitsflächen")
        self.assertEqual(setups.anteile(s["fenster"][1], PLAETZE), [.5, 0, .5, 1])
        self.assertIn("<svg", setups.bild(s, PLAETZE))


if __name__ == "__main__":
    unittest.main()
