"""Prüft Backup und Zurückholen mit echtem restic in einem Wegwerfordner. Ohne restic laufen nur die Teile ohne Backup."""
import json
import os
import shutil
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from rastona import backup


class Suche(unittest.TestCase):
    def test_name_wie_ein_schalter(self):
        gerufen = []

        class R:
            def muss(self, *a):
                gerufen.append(a)
                return "[]"

            def staende(self):
                return []
        self.assertEqual(backup.fassungen(R(), "/home/a/--ordner"), [])
        self.assertLess(gerufen[0].index("--"), gerufen[0].index("--ordner"), "sonst hielte restic den Namen für einen Schalter")


class Bund:
    """Schlüsselbund im Arbeitsspeicher"""
    da = {}

    def __init__(self, fragen=False):
        pass

    def lies(self, k):
        return dict(self.da.get(k, {}))

    def schreibe(self, k, _name, daten):
        self.da[k] = dict(daten)

    def vergiss(self, k):
        self.da.pop(k, None)


class Umgebung(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(backup.raeume_weg, self.t)
        self.heim, self.platte = self.t / "heim", self.t / "platte"
        self.heim.mkdir()
        self.platte.mkdir()
        Bund.da = {}
        for p in (mock.patch.dict(os.environ, {"HOME": str(self.heim), "XDG_CONFIG_HOME": str(self.heim / ".config"), "XDG_CACHE_HOME": str(self.heim / ".cache"), "XDG_DATA_HOME": str(self.heim / ".local/share")}),
                  mock.patch.object(backup, "Tresor", Bund)):
            p.start()
            self.addCleanup(p.stop)

    def schreibe(self, name, text="Inhalt"):
        p = self.heim / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")
        return p


class OhneRestic(Umgebung):
    def test_kaputte_einstellungen(self):
        g = backup.gueltig({"ziele": [{"art": "laufwerk", "id": "0011aabb", "name": "x", "uuid": "u", "ordner": "../../etc"}, 7, {"art": "ordner", "id": "0011aabb", "name": "x", "pfad": "/a"}],
                            "wann": "dauernd", "behalten": {"letzte": 0, "tage": 0, "wochen": 0, "monate": 0, "jahre": 0}, "probe": -4, "was": ["/a", 3, ""]})
        self.assertEqual([z["pfad"] for z in g["ziele"]], ["/a"])
        self.assertEqual((g["wann"], g["probe"], g["was"]), ("hand", 20, ["/a"]))
        self.assertEqual(g["behalten"], backup.VORGABEN["behalten"], "„nichts behalten“ darf nie gelten")

    def test_ab_werk_startet_nichts(self):
        self.assertEqual(backup.lies()["ziele"], [])
        self.assertFalse(backup.lies()["ausduennen"])
        z = {"id": "0011aabb", "art": "ordner", "pfad": "/a", "name": "x", "offen": False}
        self.assertEqual(backup.faellig({**backup.VORGABEN, "ziele": [z]}, {}), [])

    def test_faellig(self):
        z = {"id": "0011aabb", "art": "ordner", "pfad": "/a", "name": "x", "offen": False}
        e = {**backup.VORGABEN, "ziele": [z], "wann": "tag"}
        t = 1_800_000_000
        self.assertTrue(backup.faellig(e, {}, t))
        self.assertFalse(backup.faellig(e, {z["id"]: {"zeit": t - 3600}}, t))
        self.assertTrue(backup.faellig(e, {z["id"]: {"zeit": t - 90000}}, t))
        self.assertFalse(backup.faellig(e, {z["id"]: {"zeit": t - 90000, "versuch": t - 60}}, t), "nach einem Fehler nicht sofort wieder")
        self.assertTrue(backup.faellig(e, {z["id"]: {"zeit": t + 9e6}}, t), "zurückgestellte Uhr")

    def test_muster(self):
        self.assertEqual(backup.muster("/a/we[ird] *?\\x"), r"/a/we\[ird\] \*\?\\x")

    def test_ausnahmen(self):
        heim = str(self.heim)
        orte = [("/", "ext4", "/dev/a", False), (heim + "/Tresor", "fuse.gocryptfs", "x", False), (heim + "/Drive", "fuse.rclone", "x", False), (heim + "/Daten", "ext4", "/dev/b", False),
                (heim + "/NTFS", "fuseblk", "/dev/c", False), ("/run/x", "tmpfs", "x", False)]
        muster, gruende = backup.ausnahmen(backup.gueltig({"ohne": ["~/Videos", "!wichtig"]}), heim + "/Backup", orte)
        self.assertEqual(dict(gruende), {heim + "/Tresor": "geheim", heim + "/Drive": "netz", heim + "/Backup": "ziel"})
        self.assertIn(heim + "/Videos", muster)
        self.assertIn("\\!wichtig", muster)
        self.assertNotIn(heim + "/Daten", muster)
        self.assertNotIn(heim + "/NTFS", muster)
        self.assertFalse([m for m in muster if "gocryptfs.conf" in m or m in ("*", heim)])

    def test_laufwerke(self):
        baum = [{"path": "/dev/sda", "model": "SSD", "children": [{"path": "/dev/sda1", "uuid": "1", "fstype": "vfat", "size": 5e8, "mountpoint": "/boot/efi"}, {"path": "/dev/sda2", "uuid": "2", "fstype": "ext4", "size": 5e11, "mountpoint": "/"},
                                                                  {"path": "/dev/sda3", "uuid": "3", "fstype": "ext4", "size": 5e11, "mountpoint": None}]},
                {"path": "/dev/sdb", "model": "Stick", "hotplug": True, "children": [{"path": "/dev/sdb1", "uuid": "4", "label": "URLAUB", "fstype": "exfat", "size": 6e10, "mountpoint": None}]},
                {"path": "/dev/sdc", "children": [{"path": "/dev/sdc1", "uuid": "5", "fstype": "crypto_LUKS", "size": 6e10, "children": [{"path": "/dev/mapper/x", "uuid": "6", "fstype": "ext4", "size": 6e10, "mountpoint": None}]}]}]
        orte = [("/", "ext4", "/dev/sda2", False)]
        da = {l["uuid"]: l["name"] for l in backup.laufwerke(baum, orte)}
        self.assertEqual(da, {"4": "URLAUB", "6": "Laufwerk"}, "nur fremde Platten, Verschlüsseltes erst aufgeschlossen")

    def test_nichts_wird_ersetzt(self):
        a, b = self.schreibe("a.txt", "neu"), self.schreibe("b.txt", "alt")
        with self.assertRaises(FileExistsError):
            backup.verlege(str(a), str(b))
        self.assertEqual((a.read_text(), b.read_text()), ("neu", "alt"))
        self.assertEqual(backup.freier_name(a, " (Backup)").name, "a (Backup).txt")
        self.schreibe("a (Backup).txt")
        self.assertEqual(backup.freier_name(a, " (Backup)").name, "a (Backup) 2.txt")
        self.assertEqual(backup.freier_name(a).name, "a 2.txt")
        self.assertEqual(backup.freier_name(self.schreibe("x.tar.gz")).name, "x 2.tar.gz")

    def test_anderer_name_auf_neuem_rechner(self):
        self.assertEqual(backup.heimwaerts("/home/alt/Bilder/a", "/home/alt", "/home/neu"), "/home/neu/Bilder/a")
        self.assertEqual(backup.heimwaerts("/home/altes/Bilder", "/home/alt", "/home/neu"), "/home/altes/Bilder")

    def test_klartext(self):
        self.assertEqual(backup.erklaere("Fatal: wrong password or no key found")[1], "passwort")
        self.assertEqual(backup.erklaere("write: no space left on device")[1], "voll")
        self.assertNotEqual(backup.erklaere("ignoring error for /home/x/package.json: open: file name too long")[1], "kaputt")
        self.assertEqual(backup.erklaere("Fatal: unable to open config file: unexpected HTTP response (401): 401 Unauthorized")[1], "zugang")
        self.assertEqual(backup.erklaere("Fatal: unable to open config file: stat /a/config: no such file or directory\nIs there a repository at the following location?")[1], "platte")
        self.assertEqual(backup.erklaere("Fatal: unable to create lock in backend: open /a/locks/x: permission denied")[1], "platte")
        self.assertEqual(backup.erklaere("Fatal: unable to create lock in backend: repository is already locked by PID 7")[1], "belegt")
        self.assertEqual(backup.erklaere("pack 0a1b2c3d4e: not found\nFatal: repository contains errors")[1], "kaputt")

    def test_welche_platte_ist_voll(self):
        r = backup.Restic("/platte", "x")
        with mock.patch.object(backup, "eng", lambda p: False):
            self.assertEqual(r.fehler("write /platte/data/00/tmp: no space left on device").art, "voll")
            self.assertEqual(r.fehler("write /tmp/restic-temp-pack-1: no space left on device").art, "heimvoll")
            self.assertIn("hinsollen", str(r.fehler("write /ziel/.rastona-holen-x/a: no space left on device", "/ziel/.rastona-holen-x")))
            self.assertEqual(backup.Restic("s3:x/y", "x").fehler("no space left on device").art, "voll")

    def test_eigener_rechner_voll(self):
        """Lässt sich nichts mehr aufschreiben, darf kein früherer Erfolg als neuer gelten."""
        z = {"id": "0011aabb", "art": "ordner", "pfad": "/a", "name": "x", "offen": False}
        backup.merke_stand(z["id"], zeit=time.time() - 9000, ergebnis="gut")
        seit = time.time()
        with mock.patch.object(backup.einstellungen, "sichere", side_effect=OSError(28, "voll")), self.assertRaises(backup.Fehler) as f:
            backup.sichere(z)
        self.assertEqual(f.exception.art, "heimvoll")
        s = backup.nach_lauf(z["id"], 1, str(f.exception), seit)
        self.assertEqual((s["ergebnis"], s["text"]), ("fehler", str(f.exception)))
        self.assertEqual(backup.nach_lauf(z["id"], -9, "", seit)["ergebnis"], "fehler", "abgeschossen")
        self.assertEqual(backup.nach_lauf(z["id"], 130, "", seit)["ergebnis"], "abgebrochen")
        self.assertEqual(backup.nach_lauf(z["id"], 4, "", seit)["art"], "belegt")
        with mock.patch.object(json, "dump", side_effect=OSError(28, "voll")), self.assertRaises(OSError):
            backup.einstellungen.sichere(backup.standdatei(), {})
        self.assertEqual([p.name for p in backup.standdatei().parent.iterdir() if p.name.startswith("tmp")], [], "keine Reste")

    def test_verknuepfte_ordner(self):
        fremd = self.t / "zweite"
        for n in ("Bilder", "Netz", "Offen"):
            (fremd / n).mkdir(parents=True)
        (fremd / "Offen").chmod(0o1777)
        self.schreibe("Dokumente/a.txt")
        for n, z in (("Bilder", fremd / "Bilder"), ("Netz", fremd / "Netz"), ("Offen", fremd / "Offen"), ("Doppelt", self.heim / "Dokumente"), ("Oben", self.t), ("tot", fremd / "weg"), (".versteckt", fremd / "Netz")):
            (self.heim / n).symlink_to(z)
        orte = [("/", "ext4", "/dev/a", False), (str(fremd / "Netz"), "cifs", "x", False)]
        dazu, gruende = backup.verweise([str(self.heim)], "", orte)
        self.assertEqual(dazu, {str(self.heim / "Bilder"): str(fremd / "Bilder")})
        self.assertEqual(dict(gruende), {str(self.heim / "Netz"): "netz", str(self.heim / "Offen"): "fremd"})
        self.assertEqual(list(backup.verweise([str(self.heim / "Netz")], "", orte)[0].values()), [str(fremd / "Netz")], "ausdrücklich gewählt")

    def test_erreichbar(self):
        z = {"art": "ordner", "pfad": str(self.platte)}
        self.assertFalse(backup.erreichbar(z), "leer: nicht eingehängt")
        (self.platte / "data").mkdir()
        self.assertTrue(backup.erreichbar(z), "da, aber ohne Kopf: Das muss sich melden")
        self.assertFalse(backup.erreichbar({**z, "pfad": "/gibt/es/nicht"}))


GANZ = unittest.skipUnless(os.environ.get("RASTONA_GANZ"), "dauert Minuten; mit RASTONA_GANZ=1")     # restic rechnet absichtlich lange an jedem Passwort


@unittest.skipUnless(shutil.which("restic"), "restic fehlt")
class MitRestic(Umgebung):
    def setUp(self):
        super().setUp()
        self.schreibe("Dokumente/brief.txt", "Hallo")
        self.schreibe("Dokumente/we[ird] *?.txt", "Sterne")
        self.schreibe("Bilder/Urlaub, 2026/a.jpg", "Bild")
        self.schreibe(".cache/muell", "weg damit")
        os.symlink("brief.txt", self.heim / "Dokumente/verweis")
        self.z = backup.richte_ein({"art": "ordner", "name": "Platte", "pfad": str(self.platte)}, "geheim", "RETTUNG")

    def sichere(self):
        return backup.sichere(self.z)

    def r(self):
        return backup.oeffne(self.z)

    def inhalt(self, ordner):
        return {str(p.relative_to(ordner)): os.readlink(p) if p.is_symlink() else p.read_text("utf-8") for p in Path(ordner).rglob("*")
                if (p.is_symlink() or p.is_file()) and ".cache/restic" not in str(p)}

    def test_rundweg_neuer_ordner(self):
        s = self.sichere()
        self.assertEqual((s["ergebnis"], s["probe"]["falsch"]), ("gut", 0))
        self.assertGreaterEqual(s["probe"]["gleich"], 3)
        vorher = self.inhalt(self.heim)
        a = backup.hole(self.z, "latest", [str(self.heim / "Dokumente")], str(self.t))
        self.assertEqual(self.inhalt(a["ort"]), {"Dokumente/brief.txt": "Hallo", "Dokumente/we[ird] *?.txt": "Sterne", "Dokumente/verweis": "brief.txt"})
        nachher = self.inhalt(self.heim)
        self.assertEqual({k: v for k, v in vorher.items() if not k.startswith(".c")}, {k: v for k, v in nachher.items() if not k.startswith(".c")})
        alles = backup.hole(self.z, "latest", [], str(self.t))
        self.assertNotIn("heim/.cache/muell", self.inhalt(alles["ort"]))
        self.assertNotEqual(a["ort"], alles["ort"])

    def test_alter_platz(self):
        self.sichere()
        (self.heim / "Dokumente/brief.txt").write_text("geändert", "utf-8")
        shutil.rmtree(self.heim / "Bilder")
        a = backup.hole(self.z, "latest", [str(self.heim / "Dokumente"), str(self.heim / "Bilder")])
        da = self.inhalt(self.heim)
        self.assertEqual(da["Dokumente/brief.txt"], "geändert", "das Jetzige bleibt")
        self.assertEqual([v for k, v in da.items() if k.startswith("Dokumente/brief (Backup ")], ["Hallo"])
        self.assertEqual(da["Bilder/Urlaub, 2026/a.jpg"], "Bild")
        self.assertEqual((a["neu"], a["daneben"], a["schonda"]), (1, 1, 2))
        self.assertFalse(list(self.heim.glob(".rastona-holen-*")))

    @GANZ
    def test_alter_platz_nur_fehlende_und_ersetzen(self):
        self.sichere()
        b = self.heim / "Dokumente/brief.txt"
        b.write_text("geändert", "utf-8")
        self.assertEqual(backup.hole(self.z, "latest", [str(b)], bei="fehlende")["gelassen"], 1)
        self.assertEqual(b.read_text(), "geändert")
        korb = []
        with mock.patch.object(backup, "in_papierkorb", lambda p: (korb.append(Path(p).read_text()), os.unlink(p))):
            backup.hole(self.z, "latest", [str(b)], bei="ersetzen")      # Papierkorb meldet None = misslungen, das Original ist aber fort
        self.assertEqual(korb, ["geändert"])
        with mock.patch.object(backup, "in_papierkorb", lambda p: False):
            b.write_text("noch neuer", "utf-8")
            backup.hole(self.z, "latest", [str(b)], bei="ersetzen")
        self.assertEqual(b.read_text(), "noch neuer", "ohne Papierkorb wird nichts ersetzt")

    @GANZ
    def test_schreibgeschuetzter_ordner(self):
        o = self.heim / "Dokumente/fest"
        o.mkdir()
        (o / "x").write_text("x")
        o.chmod(0o555)
        self.sichere()
        a = backup.hole(self.z, "latest", [str(o)], str(self.t))
        self.assertEqual(self.inhalt(a["ort"]), {"fest/x": "x"})
        o.chmod(0o755)
        shutil.rmtree(o)
        backup.hole(self.z, "latest", [str(o)])
        self.assertEqual(stat.S_IMODE(o.stat().st_mode), 0o555)

    @GANZ
    def test_fassungen_und_suche(self):
        b = self.heim / "Dokumente/brief.txt"
        self.sichere()
        self.sichere()
        b.write_text("zweite Fassung", "utf-8")
        os.utime(b, (time.time() + 5, time.time() + 5))
        self.sichere()
        f = backup.fassungen(self.r(), str(b))
        self.assertEqual([x["groesse"] for x in f], [14, 5])
        self.assertEqual([Path(x["pfad"]).name for x in backup.finde(self.r(), "BRIEF")], ["brief.txt"])

    @GANZ
    def test_rettungsschluessel_und_passwort(self):
        self.sichere()
        Bund.da = {}
        with self.assertRaises(backup.Fehler) as f:
            self.sichere()
        self.assertEqual(f.exception.art, "passwort")
        ort = {"art": "ordner", "name": "Platte", "pfad": self.z["pfad"]}
        with self.assertRaises(backup.Fehler):
            backup.verbinde(ort, "falsch")
        z = backup.verbinde(ort, "RETTUNG")
        self.assertEqual((z["id"], len(backup.lies()["ziele"])), (self.z["id"], 1), "dasselbe Backup kommt nicht doppelt in die Liste")
        backup.aendere_passwort(backup.ziel(), "neues")
        self.assertEqual(Bund.da[backup.konto(z)]["passwort"], "neues")
        for p, geht in (("neues", True), ("RETTUNG", True)):
            backup.Restic(self.z["pfad"], p).pruefe_passwort()
        backup.neue_rettung(backup.ziel(), "RETTUNG2")
        backup.Restic(self.z["pfad"], "RETTUNG2").pruefe_passwort()
        with self.assertRaises(backup.Fehler):
            backup.Restic(self.z["pfad"], "RETTUNG").pruefe_passwort()

    @GANZ
    def test_passwort_nirgends_lesbar(self):
        self.sichere()
        for p in [*(self.heim / ".config").rglob("*"), *(self.heim / ".cache/rastona").rglob("*"), *self.platte.rglob("*")]:
            if p.is_file():
                self.assertNotIn(b"geheim", p.read_bytes(), p)

    def test_beschaedigtes_backup(self):
        self.sichere()
        for p in (self.platte / "data").rglob("*"):
            if p.is_file():
                p.chmod(0o600)
                b = bytearray(p.read_bytes())
                b[len(b) // 3] ^= 0xFF
                b[5] ^= 0xFF
                p.write_bytes(b)
        shutil.rmtree(self.heim / ".cache/restic", ignore_errors=True)
        with self.assertRaises(backup.Fehler) as f:
            backup.pruefe_alles(self.z)
        self.assertEqual(f.exception.art, "kaputt")
        self.assertTrue(backup.stand()[self.z["id"]]["schaden"])
        with self.assertRaises(backup.Fehler):
            self.sichere()
        self.assertEqual(backup.stand()[self.z["id"]]["ergebnis"], "fehler")
        try:
            a = backup.hole(self.z, "latest", [], str(self.t))
            self.assertTrue(a["unvollstaendig"])
        except backup.Fehler:
            pass
        self.assertEqual((self.heim / "Dokumente/brief.txt").read_text(), "Hallo")

    @GANZ
    def test_geschrumpft_loescht_nichts(self):
        for i in range(80):
            self.schreibe(f"Viele/{i}.txt", str(i))
        backup.aendere(lambda e: e.update(ausduennen=True, behalten={"letzte": 1, "tage": 0, "wochen": 0, "monate": 0, "jahre": 0}))
        self.sichere()
        self.sichere()
        self.assertEqual(len(self.r().staende()), 1, "ausgedünnt")
        shutil.rmtree(self.heim / "Viele")
        s = self.sichere()
        self.assertEqual(s["ergebnis"], "teil")
        self.assertEqual(len(self.r().staende()), 2, "der alte Stand muss bleiben")

    @GANZ
    def test_geschrumpft_schuetzt_dauerhaft(self):
        for i in range(80):
            self.schreibe(f"Viele/{i}.txt", str(i))
        backup.aendere(lambda e: e.update(ausduennen=True, behalten={"letzte": 1, "tage": 0, "wochen": 0, "monate": 0, "jahre": 0}))
        voll = self.sichere()["stand"]
        shutil.rmtree(self.heim / "Viele")
        for _ in range(2):
            self.assertTrue(self.sichere()["geschrumpft"])
        self.assertIn(voll, [s["id"] for s in self.r().staende()])
        backup.standdatei().unlink()        # neu verbunden: Rastona weiß nichts mehr von früher
        self.r().muss("forget", *[s["id"] for s in self.r().staende() if s["id"] != voll])
        self.assertTrue(self.sichere()["geschrumpft"])
        backup.schrumpfen_gewollt(self.z["id"])
        self.assertEqual(backup.stand()[self.z["id"]]["ergebnis"], "gut")
        self.assertFalse(self.sichere()["geschrumpft"])
        self.assertEqual(len(self.r().staende()), 1)

    @GANZ
    def test_verknuepfter_ordner_kommt_mit_und_zurueck(self):
        fremd = self.t / "zweite/Fotos"
        fremd.mkdir(parents=True)
        (fremd / "a.jpg").write_text("Foto")
        (self.heim / "Fotos").symlink_to(fremd)
        (self.heim / "Dokumente/tief").mkdir()
        (self.t / "dritte").mkdir()
        (self.heim / "Dokumente/tief/v").symlink_to(self.t / "dritte")
        s = self.sichere()
        self.assertEqual(s["ausgelassen"], [[str(self.heim / "Dokumente/tief/v"), "verweis"]])
        a = backup.hole(self.z, "latest", [str(self.heim / "Fotos")], str(self.t))
        self.assertEqual([p.read_text() for p in Path(a["ort"]).rglob("a.jpg")], ["Foto"])
        self.assertEqual(len(backup.fassungen(self.r(), str(self.heim / "Fotos/a.jpg"))), 1)
        (fremd / "a.jpg").unlink()
        backup.hole(self.z, "latest", [], "")
        self.assertEqual((fremd / "a.jpg").read_text(), "Foto")
        self.assertTrue((self.heim / "Fotos").is_symlink())
        fremd.rename(self.t / "abgezogen")
        s = self.sichere()
        self.assertEqual((s["ergebnis"], s["fehlen"]), ("teil", [str(fremd)]))
        (self.t / "abgezogen").rename(fremd)
        backup.aendere(lambda e: e.update(was=[str(self.heim / "Fotos")]))
        self.assertEqual(self.sichere()["dateien"], 1)

    @GANZ
    def test_zettel_auf_neuem_rechner(self):
        ort = {"art": "ordner", "name": "Platte", "pfad": self.z["pfad"]}

        def oeffnet(p):
            try:
                return bool(backup.Restic(self.z["pfad"], p).pruefe_passwort())
            except backup.Fehler:
                return False
        backup.datei().unlink()
        z = backup.verbinde(ort, "RETTUNG")
        self.assertTrue(z["mitzettel"])
        with self.assertRaises(backup.Fehler):
            backup.neue_rettung(backup.ziel(), "RETTUNG2")
        self.assertTrue(backup.aendere_passwort(backup.ziel(), "neues"), "das vergessene Passwort gilt noch, und das sagt Rastona")
        self.assertFalse(backup.ziel()["mitzettel"])
        self.assertEqual([oeffnet(p) for p in ("neues", "RETTUNG", "geheim")], [True, True, True])
        backup.neue_rettung(backup.ziel(), "RETTUNG2")
        self.assertEqual([oeffnet(p) for p in ("RETTUNG", "RETTUNG2")], [False, True])
        backup.datei().unlink()
        self.assertFalse(backup.verbinde(ort, "neues")["mitzettel"])
        self.assertTrue(backup.neue_rettung(backup.ziel(), "RETTUNG3") is False and not oeffnet("RETTUNG2"), "auch mit dem Passwort verbunden kennt Rastona den alten Zettel")

    @GANZ
    def test_abgeschossenes_zurueckholen(self):
        self.sichere()
        rest = self.heim / ".rastona-holen-abc"
        rest.mkdir()
        (rest / "x.txt").write_text("x")
        s = self.sichere()
        self.assertFalse([d for d in self.r().inhalt(s["stand"], alles=True) if "rastona-holen" in d["path"]])
        backup.einstellungen.sichere(backup.merkort(), {"ordner": str(rest)})
        backup.hole(self.z, "latest", [], str(self.t))
        self.assertFalse(rest.exists())
        self.assertEqual((self.heim / "Zurückgeholt (unvollständig)/x.txt").read_text(), "x")
        self.assertFalse(backup.merkort().exists())

    @GANZ
    def test_ohne_ausduennen_bleibt_alles(self):
        for _ in range(3):
            self.sichere()
        self.assertEqual(len(self.r().staende()), 3)
        self.assertEqual(len(backup.duenne_aus(self.r(), {**backup.lies(), "behalten": {**backup.VORGABEN["behalten"], "letzte": 1}}, True)["weg"]), 1, "der neueste und der älteste Stand bleiben")
        self.assertEqual(len(self.r().staende()), 3, "Nachsehen löscht nichts")

    @GANZ
    def test_fremder_ordner_bleibt(self):
        voll = self.t / "voll"
        voll.mkdir()
        (voll / "meins.txt").write_text("meins")
        z = backup.richte_ein({"art": "ordner", "name": "Zwei", "pfad": str(voll)}, "geheim")
        self.assertEqual(Path(z["pfad"]).name, "Rastona-Backup")
        z = backup.richte_ein({"art": "ordner", "name": "Drei", "pfad": str(voll)}, "geheim")
        self.assertEqual(Path(z["pfad"]).name, "Rastona-Backup 2")
        self.assertEqual((voll / "meins.txt").read_text(), "meins")
        self.assertEqual(len(backup.suche_backup(voll)), 2)

    @GANZ
    def test_vergessen_laesst_dateien_liegen(self):
        self.sichere()
        backup.vergiss(self.z["id"])
        self.assertEqual(backup.lies()["ziele"], [])
        self.assertTrue(backup.suche_backup(self.platte))
        self.assertEqual(Bund.da, {})

    @GANZ
    def test_ungeschuetzt(self):
        z = backup.richte_ein({"art": "ordner", "name": "Offen", "pfad": str(self.t / "offen"), "offen": True}, "")
        backup.sichere(z)
        self.assertIn("nicht geschützt", (self.t / "offen/LIES MICH.txt").read_text("utf-8"))
        backup.vergiss(z["id"])
        self.assertTrue(backup.verbinde({"art": "ordner", "name": "Offen", "pfad": str(self.t / "offen")}, "")["offen"])

    @GANZ
    def test_ordner_fehlt(self):
        backup.aendere(lambda e: e.update(was=[str(self.heim / "Dokumente"), str(self.heim / "gibtsnicht")]))
        s = self.sichere()
        self.assertEqual((s["ergebnis"], s["fehlen"]), ("teil", [str(self.heim / "gibtsnicht")]))
        backup.aendere(lambda e: e.update(was=[str(self.heim / "gibtsnicht")]))
        with self.assertRaises(backup.Fehler):
            self.sichere()

    @GANZ
    def test_platte_abgezogen(self):
        """Verschwindet das Ziel mitten in der Arbeit, endet der Lauf bald mit einem klaren Satz, und danach geht es weiter."""
        (self.heim / "gross.bin").write_bytes(os.urandom(40_000_000))
        backup.aendere(lambda e: e.update(hoch=2000))
        fehler, woanders = [], self.platte.with_name("abgezogen")

        def arbeite():
            try:
                self.sichere()
            except backup.Fehler as f:
                fehler.append(f.art)
        f = threading.Thread(target=arbeite)
        f.start()
        time.sleep(5)
        self.platte.rename(woanders)
        f.join(30)
        self.assertEqual(fehler, ["weg"])
        woanders.rename(self.platte)
        backup.aendere(lambda e: e.update(hoch=0))
        self.assertEqual(self.sichere()["ergebnis"], "gut")

    @GANZ
    def test_nur_ein_lauf(self):
        with backup.Lauf("jetzt", self.z):
            self.assertEqual(backup.lauf()["name"], "Platte")
            with self.assertRaises(backup.Fehler):
                backup.Lauf("jetzt", self.z).__enter__()
        self.assertIsNone(backup.lauf())

    @GANZ
    def test_anhalten(self):
        with backup.Lauf("jetzt", self.z) as l:
            l.abbruch.set()
            with self.assertRaises(backup.Abbruch):
                backup.sichere(self.z, l=l)
        self.assertEqual(self.sichere()["ergebnis"], "gut", "danach geht es normal weiter")

    @GANZ
    def test_kein_utf8(self):
        os.close(os.open(os.fsencode(self.heim) + b"/Dokumente/\xff\xfe.txt", os.O_CREAT | os.O_WRONLY))
        self.assertEqual(self.sichere()["ergebnis"], "gut")
        pfad = next(d["path"] for d in self.r().inhalt("latest", str(self.heim / "Dokumente")) if "\ufffd" in d["path"])
        a = backup.hole(self.z, "latest", [pfad], str(self.t))
        self.assertIn(b"\xff\xfe.txt", os.listdir(os.fsencode(a["ort"])))
        os.unlink(os.fsencode(self.heim) + b"/Dokumente/\xff\xfe.txt")
        self.assertEqual(backup.hole(self.z, "latest", [pfad])["neu"], 1)
        self.assertIn(b"\xff\xfe.txt", os.listdir(os.fsencode(self.heim / "Dokumente")))

    @GANZ
    def test_terminal(self):
        self.assertEqual(backup.main(["jetzt"]), 0)
        self.assertEqual(backup.main(["holen", "latest", str(self.heim / "Dokumente"), "--nach", str(self.t)]), 0)
        self.assertEqual(backup.main(["holen", "latest"]), 1, "ohne Ziel wird nichts geholt")
        self.assertEqual(json.loads((self.heim / ".cache/rastona/backup-geholt.json").read_text())["dateien"], 3)
        self.assertIsNone(backup.main([]))


if __name__ == "__main__":
    unittest.main()
