"""Rückweg vor Updates: das Hilfsprogramm paket/rueckweg und die Meldungen der Sitzung. Mit echtem Timeshift geprüft wird nur von Hand in einer VM."""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.dont_write_bytecode = True
lader = SourceFileLoader("rueckweg", str(WURZEL / "paket/rueckweg"))
rueckweg = importlib.util.module_from_spec(importlib.util.spec_from_loader("rueckweg", lader))
lader.exec_module(rueckweg)

try:
    from rastona import backup, backupwache
except ImportError:
    backupwache = None

LISTE = """Mounted '/dev/vda1' at '/run/timeshift/1/backup'
Device : /dev/vda1
UUID   : 0000
Path   : /run/timeshift/1/backup
Mode   : RSYNC
Status : OK
4 snapshots, 5.0 GB free

Num     Name                 Tags  Description
------------------------------------------------------------------------------
0    >  2026-12-20_10-00-00  O     Rastona: der erste Punkt
1    >  2026-12-21_10-00-00  O     Rastona: vor Updates
2    >  2026-12-22_10-00-00  D    
3    >  2026-12-23_10-00-00  O D  Von mir
"""


class Punkte:
    """Ein Timeshift zum Üben"""
    def __init__(self, *namen, geht=True):
        self.liste, self.geht, self.rufe = list(namen), geht, []

    def __call__(self, *a, **_):
        self.rufe.append(a)
        aus, code = "", 0
        if a[:2] == ("timeshift", "--list"):
            aus = "".join(f"{i}    >  {n}  O     {t}\n" for i, (n, t) in enumerate(self.liste))
        elif a[:2] == ("timeshift", "--create"):
            if self.geht:
                self.liste.append((f"2027-01-01_00-00-{len(self.rufe) % 60:02}", a[a.index("--comments") + 1]))
            else:
                aus, code = "E: Kein Platz\n", 1
        elif a[:2] == ("timeshift", "--delete"):
            self.liste = [p for p in self.liste if p[0] != a[a.index("--snapshot") + 1]]
        elif a[0] == "findmnt":
            aus = "ext4\n"
        elif a[0] == "du":
            aus = "1000\t/\n"
        return SimpleNamespace(stdout=aus, stderr="", returncode=code)


class Helfer(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.ort = Path(o.name)
        haken = {"/bin/sh": (str(self.ort / "etc/haken"), "Inhalt\n")}
        for name, wert in (("ORT", o.name), ("STAND", o.name + "/stand.json"), ("HAKEN", haken)):
            p = mock.patch.object(rueckweg, name, wert)
            p.start()
            self.addCleanup(p.stop)

    def ruf(self, punkte, *a):
        with mock.patch.object(rueckweg, "lauf", punkte), mock.patch.object(rueckweg.os, "geteuid", lambda: 0), mock.patch.object(rueckweg, "genug_platz", lambda _: (True, 0)), \
                mock.patch.object(rueckweg.shutil, "which", lambda n: "/usr/bin/" + n), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return rueckweg.main(list(a))

    def test_liste(self):
        with mock.patch.object(rueckweg, "lauf", lambda *_: SimpleNamespace(stdout=LISTE)):
            self.assertEqual([(p["name"], p["text"]) for p in rueckweg.punkte()], [("2026-12-20_10-00-00", "Rastona: der erste Punkt"), ("2026-12-21_10-00-00", "Rastona: vor Updates"), ("2026-12-22_10-00-00", ""), ("2026-12-23_10-00-00", "Von mir")], "ein Punkt ohne Text verschluckt den nächsten nicht")

    def test_einrichten(self):
        t = Punkte()
        self.assertEqual(self.ruf(t, "einrichten"), 0)
        self.assertEqual(len(t.liste), 1)
        self.assertTrue(rueckweg.lies()["an"])
        self.assertTrue((self.ort / "etc/haken").exists())
        self.assertEqual(self.ruf(t, "aus"), 0)
        self.assertFalse((self.ort / "etc/haken").exists())

    def test_einrichten_ohne_platz_bleibt_aus(self):
        self.assertEqual(self.ruf(Punkte(geht=False), "einrichten"), 1)
        self.assertFalse(rueckweg.lies()["an"])
        self.assertFalse((self.ort / "etc/haken").exists())

    def test_nur_eigene_alte_punkte_verschwinden(self):
        t = Punkte(("2026-01-01_00-00-00", "Mein eigener"), *((f"2026-02-0{i}_00-00-00", rueckweg.VORUPDATE) for i in range(1, 5)))
        self.assertEqual(self.ruf(t, "an"), 0)
        self.assertEqual(self.ruf(t, "vorher"), 0)
        self.assertEqual([n for n, _ in t.liste][:3], ["2026-01-01_00-00-00", "2026-02-03_00-00-00", "2026-02-04_00-00-00"])
        self.assertEqual(len(t.liste), 4)
        n = len(t.liste)
        self.assertEqual(self.ruf(t, "vorher"), 0)      # innerhalb der Pause kein zweiter
        self.assertEqual(len(t.liste), n)

    def test_update_laeuft_auch_ohne_punkt(self):
        t = Punkte(geht=False)
        self.ruf(t, "an")
        self.assertEqual(self.ruf(t, "vorher"), 0)
        self.assertFalse(rueckweg.lies()["letzter"]["gut"])

    def test_falsche_angaben(self):
        t = Punkte(("2026-01-01_00-00-00", ""))
        for a in (("loesche", "../../etc"), ("loesche",), ("zurueck", "--yes"), ("behalten", "0"), ("behalten", "31"), ("pause", "x"), ("pause", "169")):
            self.assertEqual(self.ruf(t, *a), 1, a)
        self.assertEqual(self.ruf(t, "unbekannt"), 2)
        self.assertEqual(len(t.liste), 1)

    def punkt(self):
        """Ein Punkt und das System von heute, beide als Ordner"""
        damals, jetzt = self.ort / "punkt/localhost", self.ort / "jetzt"
        for w in (damals, jetzt):
            for o in ("etc", "srv/web", "opt/paket", "home/ich", "daten", "data", "usr/bin"):
                (w / o).mkdir(parents=True)
            (w / "etc/passwd").write_text("root:x:0:0::/root:/bin/sh\nich:x:1000:1000::/home/ich:/bin/sh\ndienst:x:120:1::/:/bin/false\n")
            (w / "etc/shadow").write_text("root:!:1::::::\nich:$alt:1::::::\n")
            for d in ("srv/web/index.html", "daten/a.txt", "home/ich/brief"):
                (w / d).write_text("alt")
                rueckweg.os.utime(w / d, (1e9, 1e9))
        (damals.parent / "exclude.list").write_text("/data/*\n/home/*/**\n")

        @contextlib.contextmanager
        def ordner(_):
            yield str(damals.parent)
        p = mock.patch.object(rueckweg, "punktordner", ordner)
        p.start()
        self.addCleanup(p.stop)
        return jetzt

    def test_verluste(self):
        jetzt = self.punkt()
        nichts = {"konten": [], "passwoerter": [], "orte": [], "unklar": False}
        self.assertEqual(rueckweg.verluste("x", str(jetzt)), nichts)
        (jetzt / "usr/bin/neues-programm").write_text("x")
        (jetzt / "home/ich/neu.txt").write_text("x")
        (jetzt / "data/neu").write_text("x")
        (jetzt / "srv/web/index.html").unlink()
        self.assertEqual(rueckweg.verluste("x", str(jetzt)), nichts, "Programme, persönliche Ordner, Ausgenommenes und Gelöschtes zählen nicht")
        (jetzt / "daten/a.txt").write_text("neu")
        (jetzt / "meins/tief").mkdir(parents=True)
        (jetzt / "meins/tief/b").write_text("b")
        (jetzt / "srv/c").write_text("c")
        (jetzt / "home/lose.txt").write_text("d")
        (jetzt / "etc/passwd").write_text((jetzt / "etc/passwd").read_text() + "kind:x:1001:1001::/home/kind:/bin/sh\nneudienst:x:121:1::/:/bin/false\n")
        (jetzt / "etc/shadow").write_text("root:!:1::::::\nich:$neu:1::::::\nkind:$k:1::::::\n")
        v = rueckweg.verluste("x", str(jetzt))
        self.assertEqual(v, {"konten": ["kind"], "passwoerter": ["ich"], "orte": [["/daten", 1], ["/meins", 1], ["/srv", 1], ["/home", 1]], "unklar": False})
        self.assertNotIn("$", rueckweg.verlusttext(v) + rueckweg.json.dumps(v), "Prüfwerte von Passwörtern bleiben im Programm")

    def test_platz_zaehlt_auf_der_platte_der_punkte(self):
        gefragt = []

        def platte(wo):
            @contextlib.contextmanager
            def f():
                yield wo
            return f

        def statvfs(o):
            gefragt.append(o)
            return SimpleNamespace(f_bavail=10**8, f_blocks=10**8, f_frsize=4096)
        with mock.patch.object(rueckweg.os, "statvfs", statvfs):
            for wo in ("", "/andere"):
                with mock.patch.object(rueckweg, "punktplatte", platte(wo)):
                    self.assertTrue(rueckweg.genug_platz(False)[0])
            with mock.patch.object(rueckweg, "punktplatte", platte(None)):
                self.assertTrue(rueckweg.genug_platz(False)[0])
        self.assertEqual(gefragt, ["/", "/andere"])

    def test_zurueck_fragt_erst(self):
        n = "2026-01-01_00-00-00"
        for v, mehr, code, los in (({"konten": ["kind"]}, (), 5, False), ({"konten": []}, (), 1, True), ({"konten": ["kind"]}, ("--trotzdem",), 1, True), ({}, ("--egal",), 1, False)):
            t = Punkte((n, ""))
            with mock.patch.object(rueckweg, "verluste", lambda *_, v=v: v), mock.patch.object(rueckweg, "einfacher_aufbau", lambda: ("/dev/x1", "/dev/x")):
                self.assertEqual(self.ruf(t, "zurueck", n, *mehr), code)
            self.assertEqual((any("--restore" in r for r in t.rufe), any("--create" in r for r in t.rufe)), (los, los), (v, mehr))

    def test_text_wird_gesaeubert(self):
        t = Punkte()
        self.ruf(t, "punkt", "vor $(rm -rf) `x`; \"Spiel\"\n")
        self.assertRegex(t.liste[0][1], r"^Rastona: [\w .,:()!?-]+$")

    def test_ohne_verwaltungsrechte(self):
        with mock.patch.object(rueckweg.os, "geteuid", lambda: 1000), redirect_stderr(io.StringIO()):
            self.assertEqual(rueckweg.main(["einrichten"]), 1)


class Dateien(unittest.TestCase):
    def test_skript_und_rechte(self):
        subprocess.run(["sh", "-n", str(WURZEL / "paket/backup-holen")], check=True)
        baum = ET.parse(WURZEL / "paket/io.github.mcullmann.rastona.policy")
        pfade = {a.findtext("annotate") for a in baum.iter("action")}
        self.assertLessEqual({"/usr/share/rastona/backup-holen", "/usr/share/rastona/rueckweg"}, pfade)
        for a in baum.iter("action"):
            # Einzige Ausnahme ist der Schalter der Fernhilfe: ein Klick, aber nur für den, der gerade am Rechner angemeldet ist (docs/fernhilfe.md).
            klick = a.get("id") == "io.github.mcullmann.rastona.fernhilfe-schalter"
            self.assertEqual([d.text for d in a.find("defaults")], ["auth_admin", "auth_admin", "yes" if klick else "auth_admin"], a.get("id"))
        verteilt = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for p in ("backup-holen", "rueckweg"):
            self.assertIn(f'install -m 755 "$q/paket/{p}"', verteilt)


@unittest.skipIf(backupwache is None, "PyQt6 fehlt")
class Wache(unittest.TestCase):
    def test_erinnerung(self):
        jetzt = time.time()
        e = {**backup.VORGABEN, "ziele": [{"id": "a", "name": "Platte", "art": "laufwerk"}, {"id": "b", "name": "Zwei", "art": "ordner"}]}
        frage = lambda st, gemerkt=0, **mehr: backupwache.erinnerung({**e, **mehr}, st, gemerkt, jetzt)     # noqa: E731
        self.assertIsNone(frage({"a": {"zeit": jetzt - 13 * 86400}}))
        self.assertIn("20 Tage", frage({"a": {"zeit": jetzt - 20 * 86400}}))
        self.assertIsNone(frage({"a": {"zeit": jetzt - 20 * 86400}, "b": {"zeit": jetzt}}))
        self.assertIsNone(frage({"a": {"zeit": jetzt - 20 * 86400}}, jetzt - 86400))
        self.assertIsNone(frage({}, erinnern=0))
        self.assertIsNone(frage({}, ziele=[]))
        self.assertIn("noch nie", frage({}))
        self.assertIn("nur lesen", frage({"a": {"zeit": jetzt - 20 * 86400, "ergebnis": "fehler", "art": "platte", "text": "Die Platte lässt sich nur lesen."}}), "angesteckt, aber unbrauchbar: nicht zum Anstecken auffordern")

    def test_zweites_backup_ist_alt(self):
        jetzt = time.time()
        e = {**backup.VORGABEN, "ziele": [{"id": "a", "name": "Platte", "art": "laufwerk"}, {"id": "b", "name": "Zwei", "art": "ordner"}]}
        st = {"a": {"zeit": jetzt - 30 * 86400}, "b": {"zeit": jetzt}}
        self.assertEqual(backupwache.zweites(e, st, {}, jetzt)[0], "a")
        self.assertIsNone(backupwache.zweites(e, st, {"zweites:a": jetzt - 86400}, jetzt))
        self.assertIsNone(backupwache.zweites(e, {**st, "a": {"zeit": jetzt - 20 * 86400}}, {}, jetzt))

    def test_ergebnis(self):
        jetzt = time.time()
        z = {"id": "a", "name": "Platte", "art": "laufwerk"}
        frage = lambda s, neu=False, gemeldet=0: (backupwache.ergebnis(z, s, neu, gemeldet, jetzt) or [None])[0]     # noqa: E731
        self.assertIsNone(frage({"ergebnis": "gut"}))
        self.assertEqual(frage({"ergebnis": "gut"}, True), "gut")
        self.assertIsNone(frage({"ergebnis": "fehler", "art": "weg"}))
        self.assertEqual(frage({"ergebnis": "fehler", "art": "voll"}), "fehler")
        self.assertIsNone(frage({"ergebnis": "fehler", "art": "voll"}, gemeldet=jetzt - 60))
        self.assertEqual(frage({"ergebnis": "fehler", "art": "platte"}), "fehler", "angesteckt, aber unbrauchbar")
        self.assertEqual(frage({"ergebnis": "teil", "geschrumpft": [100, 3], "schrumpfzeit": jetzt}, gemeldet=jetzt - 60), "schrumpf")
        self.assertIsNone(frage({"ergebnis": "teil", "geschrumpft": [100, 3], "schrumpfzeit": jetzt - 90}, gemeldet=jetzt - 60), "nicht nach jedem Lauf")


if __name__ == "__main__":
    unittest.main()
