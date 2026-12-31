"""Prüft den Umzugshelfer ohne Bildschirm und ohne echte Platte: Konten finden, Registrierung lesen, kopieren, Lesezeichen, Laufwerke."""
import errno
import fcntl
import json
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import lesezeichen, platten, umzugsgut  # noqa: E402

SHELL = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


def regf(weg, werte):
    """Baut eine kleine Registrierungsdatei mit einem Schlüssel und Textwerten."""
    block = bytearray(b"hbin" + struct.pack("<II", 0, 0) + b"\0" * 20)

    def zelle(inhalt):
        n = (len(inhalt) + 4 + 7) // 8 * 8
        ort = len(block)
        block.extend(struct.pack("<i", -n) + inhalt + b"\0" * (n - 4 - len(inhalt)))
        return ort

    def nk(name, kinder=0xFFFFFFFF, zahl=0, werte=0xFFFFFFFF, wzahl=0, flags=0x20):
        return zelle(struct.pack("<2sHQIIIIIIIIIIIIIIIHH", b"nk", flags, 0, 0, 0xFFFFFFFF, zahl, 0, kinder, 0xFFFFFFFF, wzahl, werte, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0, 0, 0, 0, len(name), 0) + name.encode("latin-1"))
    vks = []
    for name, text in werte.items():
        roh = text.encode("utf-16-le") + b"\0\0"
        d = zelle(roh)
        vks.append(zelle(struct.pack("<2sHIIIHH", b"vk", len(name), len(roh), d, 2, 1, 0) + name.encode("latin-1")))
    liste = zelle(b"".join(struct.pack("<I", v) for v in vks))
    teile = weg.split("\\")
    k = nk(teile[-1], werte=liste, wzahl=len(vks))
    for t in [*reversed(teile[:-1]), "ROOT"]:
        k = nk(t, kinder=zelle(b"lh" + struct.pack("<HII", 1, k, 0)), zahl=1, flags=0x2C if t == "ROOT" else 0x20)
    rest = -len(block) % 4096
    if rest:
        block.extend(struct.pack("<i", rest) + b"\0" * (rest - 4))
    struct.pack_into("<II", block, 4, 0, len(block))
    kopf = bytearray(4096)
    struct.pack_into("<4sIIQIIIIIII", kopf, 0, b"regf", 1, 1, 0, 1, 5, 0, 1, k, len(block), 1)
    summe = 0
    for (x,) in struct.iter_unpack("<I", kopf[:508]):
        summe ^= x
    struct.pack_into("<I", kopf, 508, summe)
    return bytes(kopf) + bytes(block)


class Platte(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.c, self.heim = self.t / "c", self.t / "heim"
        self.heim.mkdir()
        self.erna = self.c / "Users/Erna"
        self.ziele = {"heim": str(self.heim), **{o[0]: str(self.heim / o[1]) for o in umzugsgut.ORDNER}}

    def lege(self, weg, inhalt="x", zeit=1500000000):
        p = self.c / weg
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(inhalt if isinstance(inhalt, bytes) else inhalt.encode())
        os.utime(p, (zeit, zeit))
        return p

    def konto(self, name="Erna"):
        return next(k for k in umzugsgut.konten(self.c) if k["name"] == name)

    def wahl(self, **mehr):
        aus, self.fremd = umzugsgut.auswahl(self.konto(), self.ziele, **mehr)
        return {s["id"]: s for s in aus}

    def ziehe_um(self, *stuecke, alle=None, **mehr):
        u = umzugsgut.Umzug(list(stuecke), umzugsgut.sperre(alle or stuecke), **mehr)
        u.run()
        return u


class Konten(Platte):
    def test_nur_echte_konten(self):
        for n in ("Erna", "Max", "Default", "Public"):
            self.lege(f"Users/{n}/NTUSER.DAT")
        self.lege("Users/desktop.ini")
        self.lege("Windows.old/Users/Erna/NTUSER.DAT")
        self.assertEqual([(k["name"], k["alt"]) for k in umzugsgut.konten(self.c)], [("Erna", False), ("Max", False), ("Erna", True)])

    def test_kopie_eines_kontos_oder_von_users(self):
        self.lege("Users/Erna/Documents/a")
        self.lege("Users/Erna/Pictures/a")
        self.lege("Users/Erna/NTUSER.DAT")
        self.assertEqual([k["name"] for k in umzugsgut.konten(self.erna)], ["Erna"])
        self.assertEqual([k["name"] for k in umzugsgut.konten(self.c / "Users")], ["Erna"])

    def test_gross_und_klein_egal(self):
        self.lege("USERS/Erna/ntuser.dat")
        self.lege("USERS/Erna/documents/a.txt")
        self.assertEqual(self.wahl()["dokumente"]["quellen"], [str(self.c / "USERS/Erna/documents")])

    def test_platte_ohne_windows(self):
        self.lege("Fotos/a.jpg")
        self.lege("$RECYCLE.BIN/b")
        self.lege("System Volume Information/c")
        self.lege("liste.txt")
        self.assertEqual(umzugsgut.konten(self.c), [])
        self.assertEqual([s["name"] for s in umzugsgut.platteninhalt(self.c, self.heim)], ["Fotos", "Einzelne Dateien"])


class Auswahl(Platte):
    def test_onedrive_und_eigene_ordner(self):
        for w in ("NTUSER.DAT", "Documents/a.txt", "OneDrive/Dokumente/b.txt", "OneDrive/Rezepte/c.txt", "Projekte/d.py", ".vscode/e", "AppData/Roaming/Thunderbird/f", "liste.txt", "Music/desktop.ini"):
            self.lege("Users/Erna/" + w)
        self.lege("Werkstatt/g")
        w = self.wahl()
        self.assertEqual(len(w["dokumente"]["quellen"]), 2)
        self.assertNotIn("musik", w, "leerer Ordner")
        self.assertTrue(w["wolke:OneDrive"]["an"] and w["ordner:Projekte"]["an"] and w["einzeln"]["an"])
        for k in ("ordner:.vscode", "programm:Thunderbird mit E-Mails", "platte:Werkstatt"):
            self.assertTrue(w[k]["bastler"] and not w[k]["an"], k)
        self.assertNotIn("ordner:AppData", w)
        self.ziehe_um(w["wolke:OneDrive"], alle=w.values())
        self.assertEqual(sorted(p.name for p in self.heim.rglob("*") if p.is_file()), ["c.txt"], "Dokumente kämen doppelt")

    def test_verschobene_ordner_aus_der_registrierung(self):
        self.lege("Users/Erna/NTUSER.DAT", regf(SHELL, {"Personal": r"C:\Daten\Texte", "My Pictures": r"D:\Bilder", "My Music": r"%USERPROFILE%\Klang", "My Video": "C:\\", "Desktop": r"C:\Users\..\Users\Erna"}))
        self.lege("daten/texte/a.txt")
        self.lege("Users/Erna/Klang/b.mp3")
        self.lege("Users/Erna/Videos/c.mp4")
        w = self.wahl()
        self.assertEqual(w["dokumente"]["quellen"], [str(self.c / "daten/texte")])
        self.assertEqual(w["musik"]["quellen"], [str(self.erna / "Klang")])
        self.assertEqual(w["videos"]["quellen"], [str(self.erna / "Videos")], "die ganze Platte ist kein Videoordner")
        self.assertNotIn("schreibtisch", w)
        self.assertEqual(self.fremd, [{"name": "Bilder", "wo": "auf Laufwerk D", "pfad": "D:\\Bilder"}])

    def test_registrierung_beschaedigt(self):
        gut = regf(SHELL, {"Personal": r"C:\Daten"})
        self.assertEqual(umzugsgut.umgeleitet(self.lege("Users/Erna/NTUSER.DAT", gut).parent), {"Personal": r"C:\Daten"})
        import random
        r = random.Random(4)
        for _ in range(1500):
            kaputt = bytearray(gut)
            for _ in range(r.randint(1, 12)):
                kaputt[r.randrange(0, len(gut))] = r.choice((0, 255, r.randrange(256)))
            self.lege("Users/Erna/NTUSER.DAT", bytes(kaputt[:r.choice((len(gut), len(gut), r.randrange(len(gut))))]))
            self.assertIsInstance(umzugsgut.umgeleitet(self.erna), dict)


class Kopieren(Platte):
    def stueck(self, *weg, ziel="Dokumente", nur=False):
        return {"id": "x", "quellen": [str(self.c / w) for w in weg], "ziel": str(self.heim / ziel), "nur": nur}

    def test_nichts_wird_ersetzt_und_zweimal_ist_wie_einmal(self):
        self.lege("d/brief.tar.gz", "neu von Windows")
        self.lege("d/gleich.txt", "gleich")
        self.lege("d/unter/tief.txt", "tief")
        z = self.heim / "Dokumente"
        z.mkdir()
        (z / "brief.tar.gz").write_text("meins, unersetzlich")
        (z / "gleich.txt").write_text("gleich")
        (z / "unter").write_text("hier liegt eine Datei")
        u = self.ziehe_um(self.stueck("d"))
        self.assertEqual((u.kopiert, u.schon, u.fehlt, u.fehler), (2, 1, [], ""))
        self.assertEqual((z / "brief.tar.gz").read_text(), "meins, unersetzlich")
        self.assertEqual((z / "brief (2).tar.gz").read_text(), "neu von Windows")
        self.assertEqual((z / "unter (2)/tief.txt").read_text(), "tief")
        self.assertEqual((z / "unter (2)/tief.txt").stat().st_mtime, 1500000000)
        vorher = sorted(z.rglob("*"))
        u = self.ziehe_um(self.stueck("d"))
        self.assertEqual((u.kopiert, u.schon), (0, 3))
        self.assertEqual(sorted(z.rglob("*")), vorher)

    def test_gleiche_laenge_fast_gleiche_zeit_anderer_inhalt(self):
        q = self.lege("d/a.txt", "neu")
        z = self.heim / "Dokumente"
        z.mkdir()
        (z / "a.txt").write_text("alt")
        for zeit in (1500000000, 1500000001):
            os.utime(z / "a.txt", (zeit, zeit))
            u = self.ziehe_um(self.stueck("d"))
            self.assertEqual((z / "a (2).txt").read_text(), "neu")
            self.assertEqual(len(u.umbenannt) + u.schon, 1)
        self.assertEqual(q.read_text(), "neu")

    def test_verweise_fuehren_nicht_hinaus(self):
        geheim = self.t / "geheim"
        geheim.mkdir()
        (geheim / "a").write_text("g")
        self.lege("d/ok.txt")
        os.symlink(geheim, self.c / "d/Eigene Bilder")
        os.symlink(geheim / "a", self.c / "d/b.txt")
        os.symlink("unsupported reparse tag 0x9000701a", self.c / "d/Cloud")
        os.symlink("unsupported reparse tag 0x80000017", self.c / "d/gepackt")
        u = self.ziehe_um(self.stueck("d"))
        self.assertEqual([p.name for p in (self.heim / "Dokumente").iterdir()], ["ok.txt"])
        self.assertEqual(sorted((g, os.path.basename(p)) for g, p in u.fehlt), [("unlesbar", "gepackt"), ("verweis", "Eigene Bilder"), ("verweis", "b.txt"), ("wolke", "Cloud")])

    def test_verweise_von_windows_fehlen_nicht(self):
        self.lege("Users/Erna/NTUSER.DAT", regf(SHELL, {"Personal": r"\\nas\home\Dokumente", "My Music": r"C:\Weg\Musik", "My Video": r"C:\Users\Erna\Videos"}))
        self.lege("Users/Erna/Pictures/a.jpg")
        (self.c / "Users/Erna/Documents").mkdir()
        for name, ziel in (("Documents/Eigene Bilder", self.erna / "Pictures"), ("Anwendungsdaten", self.erna / "AppData/Roaming"), ("Recent", self.erna / "AppData/Roaming/Microsoft/Windows/Recent"),
                           ("Pictures/Urlaub", "/media/x/.NTFS-3G/D:/Fotos"), ("Pictures/Minecraft", self.erna / "AppData/Roaming/.minecraft"), ("Downloads", "D:\\Downloads")):
            os.symlink(ziel, self.erna / name)
        os.symlink(self.c / "Users", self.c / "Dokumente und Einstellungen")
        w = self.wahl()
        self.assertEqual([(f["name"], f["wo"]) for f in self.fremd], [("Dokumente", "auf dem Server nas"), ("Musik", r"an einer anderen Stelle: C:\Weg\Musik"), ("Downloads", "an einer anderen Stelle: D:/Downloads")])
        u = self.ziehe_um(*w.values(), anderswo=[f["pfad"] for f in self.fremd])
        self.assertEqual([g for g, _ in u.fehlt], ["anderswo"] * 3 + ["verweis"] * 2)
        self.assertIn("Urlaub -> D:/Fotos", umzugsgut.bericht(u, "C"))

    def test_tresor_mit_gleicher_laenge_und_zeit(self):
        for o, b in (("a", b"A"), ("b", b"B")):
            os.utime(self.lege(f"{o}/tresor.hc", b * 5000), ns=(1700000000123456700,) * 2)
        u = self.ziehe_um(self.stueck("a", "b"))
        self.assertEqual((u.kopiert, u.schon), (2, 0))

    def test_nur_ein_umzug_zugleich(self):
        self.lege("d/a.txt")
        s = self.t / "sperre"
        with open(s, "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            u = self.ziehe_um(self.stueck("d"), sperrdatei=s)
            self.assertIn("anderen Fenster", u.fehler)
        z = self.heim / "Dokumente"
        z.mkdir()
        (z / (umzugsgut.ZWISCHENDATEI + "0" * 16)).write_text("Rest nach Absturz")
        self.assertEqual(self.ziehe_um(self.stueck("d"), sperrdatei=s).kopiert, 1)
        self.assertEqual([p.name for p in z.iterdir()], ["a.txt"])

    def test_keine_leere_datei_wenn_die_zwischendatei_verschwindet(self):
        with self.assertRaises(FileNotFoundError):
            umzugsgut.Umzug.benenne(self.t / "weg", self.t / "film.mp4")
        with mock.patch("os.link", side_effect=OSError(errno.EPERM, "x")), self.assertRaises(FileNotFoundError):
            umzugsgut.Umzug.benenne(self.t / "weg", self.t / "film.mp4")
        self.assertFalse((self.t / "film.mp4").exists())

    def test_nur_online_wird_nicht_als_leere_datei_kopiert(self):
        p = self.lege("d/online.docx", b"\0" * 5000)
        self.lege("d/da.docx")
        with mock.patch("os.getxattr", lambda q, n, **_: struct.pack("=I", 0x401620 if q == str(p) else 0x20)):
            s = self.stueck("d")
            self.assertEqual(umzugsgut.miss(s, set()), {"bytes": 1, "dateien": 1, "wolke": 1, "unlesbar": 0})
            u = self.ziehe_um(s)
        self.assertEqual(u.fehlt, [("wolke", str(p))])
        self.assertIn("Liegt nur im Internet", umzugsgut.bericht(u, "C"))

    def test_kram_bleibt_da_ausser_man_will_ihn(self):
        for n in ("desktop.ini", "Thumbs.db", "Spiel.lnk", "~$brief.docx", "echt.txt"):
            self.lege("d/" + n)
        self.assertEqual(self.ziehe_um(self.stueck("d")).kopiert, 1)
        self.assertEqual(self.ziehe_um(self.stueck("d"), kram=True).kopiert, 4)

    def test_lange_namen(self):
        self.lege("d/" + "я" * 120 + ".txt")
        with mock.patch.object(umzugsgut, "gehe_durch", lambda *a: iter([("ordner", str(self.c / "d"), "", os.stat(self.c / "d")), ("datei", str(self.c / "d" / ("я" * 120 + ".txt")), "я" * 200 + ".txt", os.stat(self.c / "d" / ("я" * 120 + ".txt")))])):
            u = self.ziehe_um(self.stueck("d"))
        self.assertEqual((u.kopiert, len(u.umbenannt), u.fehlt), (1, 1, []))
        self.assertTrue(next((self.heim / "Dokumente").iterdir()).name.endswith("я.txt"))

    def test_abbruch_und_fehler_lassen_nichts_halbes_liegen(self):
        self.lege("d/a.bin", b"a" * 3_000_000)
        u = umzugsgut.Umzug([self.stueck("d")], set(), melde=lambda u: u.brich_ab() if u.geschafft else None)
        u._zuletzt = -1e9
        u.zeige = lambda: u.melde(u)
        u.run()
        self.assertEqual((u.kopiert, list((self.heim / "Dokumente").iterdir())), (0, []))
        for nr, satz in ((errno.ENOSPC, "voll"), (errno.ENOTCONN, "nicht mehr da")):
            with mock.patch.object(umzugsgut.Umzug, "schreibe", side_effect=OSError(nr, "x")):
                self.assertIn(satz, self.ziehe_um(self.stueck("d")).fehler)
        with mock.patch.object(umzugsgut.Umzug, "schreibe", side_effect=OSError(errno.EIO, "x")):
            u = self.ziehe_um(self.stueck("d"))
            self.assertEqual((u.fehler, len(u.fehlt)), ("", 1), "ein kaputter Sektor hält den Rest nicht auf")

    def test_ziel_ohne_feste_verknuepfungen(self):
        self.lege("d/a.txt", "a")
        with mock.patch("os.link", side_effect=OSError(errno.EPERM, "x")):
            self.assertEqual(self.ziehe_um(self.stueck("d")).kopiert, 1)
        self.assertEqual([p.read_text() for p in (self.heim / "Dokumente").iterdir()], ["a"])

    def test_platz(self):
        s = self.stueck("d")
        self.assertEqual(umzugsgut.fehlender_platz([s], {"x": {"bytes": 1}}, 0), 0)
        self.assertGreater(umzugsgut.fehlender_platz([s], {"x": {"bytes": 1 << 60}}), 1 << 59)


BAUM = [{"name": "Zeitung", "url": "https://zeitung.example/"}, {"name": "Kochen", "kinder": [{"name": "Kuchen <3", "url": "https://kuchen.example/a?b=1&c=2"}]}]


def fuchsdatenbank(ziel):
    db = sqlite3.connect(ziel)
    db.executescript("""
        CREATE TABLE moz_origins (id INTEGER PRIMARY KEY, prefix TEXT NOT NULL, host TEXT NOT NULL, frecency INTEGER NOT NULL, UNIQUE (prefix, host));
        CREATE TABLE moz_places (id INTEGER PRIMARY KEY, url LONGVARCHAR, title LONGVARCHAR, rev_host LONGVARCHAR, visit_count INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0 NOT NULL, typed INTEGER DEFAULT 0 NOT NULL,
            frecency INTEGER DEFAULT -1 NOT NULL, guid TEXT, foreign_count INTEGER DEFAULT 0 NOT NULL, url_hash INTEGER DEFAULT 0 NOT NULL, origin_id INTEGER, recalc_frecency INTEGER NOT NULL DEFAULT 0);
        CREATE UNIQUE INDEX g ON moz_places (guid);
        CREATE TABLE moz_bookmarks (id INTEGER PRIMARY KEY, type INTEGER, fk INTEGER DEFAULT NULL, parent INTEGER, position INTEGER, title LONGVARCHAR, keyword_id INTEGER, folder_type TEXT, dateAdded INTEGER,
            lastModified INTEGER, guid TEXT, syncStatus INTEGER NOT NULL DEFAULT 0, syncChangeCounter INTEGER NOT NULL DEFAULT 1);
        INSERT INTO moz_bookmarks (id, type, parent, position, title, guid) VALUES (1,2,0,0,'','root________'),(2,2,1,0,'menu','menu________'),(3,2,1,1,'toolbar','toolbar_____');""")
    db.commit()
    db.close()


class Lesezeichen(Platte):
    def test_lesen_und_html(self):
        def f(n, *k):
            return {"type": "folder", "name": n, "children": list(k)}
        d = {"roots": {"bookmark_bar": f("", {"type": "url", "name": "Zeitung", "url": "https://zeitung.example/"}, f("Kochen", {"type": "url", "name": "Kuchen <3", "url": "https://kuchen.example/a?b=1&c=2"}), f("leer")),
                       "other": f("", {"type": "url", "name": "x", "url": "edge://settings"}, 5, {"type": "url", "url": 7})}}
        self.lege("Users/Erna/AppData/Local/Google/Chrome/User Data/Default/Bookmarks", json.dumps(d))
        self.lege("Users/Erna/AppData/Local/Microsoft/Edge/User Data/Default/Bookmarks", "{kaputt")
        self.lege("Users/Erna/Favorites/Wetter.url", "[InternetShortcut]\r\nURL=http://wetter.example\r\n")
        funde = lesezeichen.sammle(self.erna)
        self.assertEqual([(f["name"], f.get("zahl"), f.get("fehler")) for f in funde], [("Chrome", 2, None), ("Edge", None, True), ("Internet Explorer", 1, None)])
        self.assertEqual(funde[0]["baum"], BAUM)
        self.assertEqual(funde[2]["baum"], [{"name": "Wetter", "url": "http://wetter.example/"}])
        self.assertEqual([k["name"] for k in lesezeichen.zusammen(funde)], ["Chrome", "Internet Explorer"])
        h = lesezeichen.als_html(BAUM)
        self.assertIn('<A HREF="https://kuchen.example/a?b=1&amp;c=2">Kuchen &lt;3</A>', h)

    def test_firefox_hin_und_zurueck(self):
        p = self.heim / ".mozilla/firefox/abc.default"
        p.mkdir(parents=True)
        (p.parent / "profiles.ini").write_text("[Install1]\nDefault=abc.default\n[Profile0]\nName=x\nPath=alt\nDefault=1\n")
        fuchsdatenbank(p / "places.sqlite")
        b = {"id": "firefox", "befehl": ["firefox"], "art": "fuchs"}
        self.assertEqual(lesezeichen.lege_an(b, BAUM, self.heim), 2)
        self.assertEqual(lesezeichen.aus_firefox(p / "places.sqlite"), [{"name": "Von Windows", "kinder": BAUM}])
        self.assertEqual(lesezeichen.lege_an(b, BAUM, self.heim), 0, "nichts doppelt")
        self.assertEqual(lesezeichen.lege_an(b, [*BAUM, {"name": "Neu", "url": "https://neu.example/"}], self.heim), 1)
        self.assertEqual(lesezeichen.aus_firefox(p / "places.sqlite")[0]["kinder"][-1]["name"], "Neu")
        db = sqlite3.connect(p / "places.sqlite")
        self.assertEqual(db.execute("SELECT COUNT(*), SUM(foreign_count), COUNT(DISTINCT origin_id) FROM moz_places").fetchone(), (3, 3, 3))
        self.assertEqual(db.execute("SELECT rev_host FROM moz_places WHERE title = 'Neu'").fetchone()[0], "elpmaxe.uen.")
        db.close()
        self.assertEqual(lesezeichen.aus_firefox(p / ("places.sqlite" + lesezeichen.SICHERUNG)), [])

    def test_fremde_datenbank(self):
        p = self.heim / "places.sqlite"
        fuchsdatenbank(p)
        befehle = []

        class Merker(sqlite3.Connection):
            def execute(self, text, *a):
                befehle.append(text)
                return super().execute(text, *a)
        with mock.patch.object(lesezeichen.sqlite3, "connect", lambda z: sqlite3.dbapi2.connect(z, factory=Merker)):
            lesezeichen.aus_firefox(p)
        self.assertEqual(befehle[:2], ["PRAGMA trusted_schema = OFF", "PRAGMA query_only = ON"])
        with mock.patch.object(lesezeichen, "DATENBANK", 100), self.assertRaises(ValueError):
            lesezeichen.aus_firefox(p)

    def test_firefox_laeuft_oder_ist_unbekannt(self):
        p = self.heim / "p"
        p.mkdir()
        fuchsdatenbank(p / "places.sqlite")
        with open(p / ".parentlock", "w") as s:
            fcntl.lockf(s, fcntl.LOCK_EX)
            kind = os.fork()
            if not kind:            # die Sperre gilt je Vorgang
                try:
                    lesezeichen.nach_firefox(p, BAUM)
                    os._exit(1)
                except lesezeichen.Besetzt:
                    os._exit(0)
                except BaseException:
                    os._exit(2)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(kind, 0)[1]), 0)
        db = sqlite3.connect(p / "places.sqlite")
        db.execute("ALTER TABLE moz_places RENAME COLUMN url_hash TO anders")
        db.close()
        with self.assertRaises(lesezeichen.GehtNicht):
            lesezeichen.nach_firefox(p, BAUM)
        with self.assertRaises(lesezeichen.GehtNicht):
            lesezeichen.lege_an({"id": "firefox", "befehl": ["firefox"], "art": "fuchs"}, BAUM, self.heim)

    def test_chromium(self):
        p = self.heim / ".config/chromium/Default"
        p.mkdir(parents=True)
        (p / "Preferences").write_text("{}")
        b = {"id": "chromium", "befehl": ["chromium"], "art": "chrom"}
        self.assertEqual(lesezeichen.lege_an(b, BAUM, self.heim), 2)
        self.assertEqual(lesezeichen.lege_an(b, BAUM, self.heim), 0)
        self.assertEqual(lesezeichen.aus_chromium(p / "Bookmarks"), [{"name": "Von Windows", "kinder": BAUM}])
        os.symlink(f"{os.uname().nodename}-{os.getpid()}", p.parent / "SingletonLock")
        with self.assertRaises(lesezeichen.Besetzt):
            lesezeichen.lege_an(b, BAUM, self.heim)

    def test_adressen(self):
        for u, ja in (("https://a.example/", True), ("http://b.example", True), ("ftp://c.example/", True), ("javascript:alert(1)", False), ("data:text/html,x", False), ("file:///etc/passwd", False), ("vbscript:x", False), ("place:sort=8", False), ("chrome://x", False), ("a\nb:c", False), ("", False), (None, False)):
            self.assertEqual(lesezeichen.brauchbar(u), ja, u)


class Laufwerke(unittest.TestCase):
    def test_schluessel(self):
        gut = "-".join(["135795", "000011", "720885", "111111", "222222", "333333", "444444", "555555"])
        self.assertEqual(platten.pruefe_schluessel(gut), (gut, ""))
        self.assertEqual(platten.pruefe_schluessel(" " + gut.replace("-", " ") + "\n"), (gut, ""))
        self.assertIn("Block 2 ", platten.pruefe_schluessel(gut.replace("000011", "000012"))[1])
        self.assertIn("hier stehen 47", platten.pruefe_schluessel(gut[:-1])[1])
        self.assertEqual(platten.pruefe_schluessel("Mein Passwort 1"), ("Mein Passwort 1", ""))
        self.assertTrue(platten.pruefe_schluessel("  ")[1])

    def test_meldungen(self):
        Gio = platten.Gio

        def art(name, text):
            return platten.uebersetze(Gio.DBusError.new_for_dbus_error(name, text)).art
        u = platten.DIENST + ".Error."
        self.assertEqual(art(u + "Failed", "Error unlocking /dev/sdb3: Failed to activate device: Incorrect passphrase."), "schluessel")
        self.assertEqual(art(u + "NotAuthorizedDismissed", "x"), "abgebrochen")
        self.assertEqual(art("org.freedesktop.DBus.Error.ServiceUnknown", "x"), "dienst")
        f = platten.uebersetze(Gio.DBusError.new_for_dbus_error(u + "Failed", "Seltsam"))
        self.assertEqual((f.art, str(f)), ("sonst", "Die Platte lässt sich nicht öffnen: Seltsam"))

    def test_liste(self):
        B, F, S, T, L = platten.BLOCK, platten.DATEISYSTEM, platten.SCHLOSS, platten.TEIL, platten.LAUFWERK
        def block(typ, name="", **m):
            return {"IdType": typ, "IdLabel": name, "Size": 9, "Device": b"/dev/x\0", "Drive": "/l", **m}
        alle = {"/l": {L: {"Vendor": "ACME", "Model": "Platte", "ConnectionBus": "usb"}}, "/c": {B: block("ntfs", "Windows"), F: {"MountPoints": [b"/media/w\0"]}}, "/r": {B: block("ntfs", "Recovery"), F: {}},
                "/w": {B: block("ntfs"), F: {}, T: {"Type": platten.WIEDERHERSTELLUNG}}, "/e": {B: block("ext4"), F: {}}, "/z": {B: block("BitLocker"), S: {"CleartextDevice": "/"}},
                "/y": {B: block("BitLocker"), S: {"CleartextDevice": "/k"}}, "/k": {B: block("ntfs", "Daten", CryptoBackingDevice="/y", Drive="/"), F: {"MountPoints": []}}, "/h": {B: block("ntfs", HintIgnore=True), F: {}}}
        aus = {p["id"]: p for p in platten.liste(alle)}
        self.assertEqual(set(aus), {"/c", "/z", "/k"})
        self.assertEqual((aus["/c"]["ort"], aus["/c"]["platte"], aus["/c"]["aussen"]), ("/media/w", "ACME Platte", True))
        self.assertEqual((aus["/z"]["zu"], aus["/k"]["zu"], aus["/k"]["platte"]), (True, False, "ACME Platte"))


class Paket(unittest.TestCase):
    def test_dateien(self):
        s = (WURZEL / "paket/dateien.sh").read_text("utf-8")
        for d in ("rastona-umzug.desktop", "rastona-umzug.svg"):
            self.assertTrue((WURZEL / "paket" / d).exists())
            self.assertIn("paket/" + d, s)


if __name__ == "__main__":
    unittest.main()
