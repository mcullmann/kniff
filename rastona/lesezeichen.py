"""Lesezeichen aus Windows lesen und in den Browser unter Linux legen. Kommt ohne Oberfläche aus.

Gelesen werden Firefox, die Browser auf Grundlage von Chromium und die Favoriten des Internet Explorers. Im Ziel entsteht
ein Ordner „Von Windows“; Vorhandenes bleibt, was schon da ist, kommt nicht doppelt. Vor der Änderung entsteht eine Kopie.
Ein Lesezeichen ist {"name", "url"}, ein Ordner {"name", "kinder"}.
"""
import configparser
import fcntl
import json
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import time
import uuid
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from .umzugsgut import eintraege, finde

LOKAL, ROAMING = ("AppData", "Local"), ("AppData", "Roaming")
CHROMARTIG = (("Chrome", (*LOKAL, "Google", "Chrome", "User Data")), ("Edge", (*LOKAL, "Microsoft", "Edge", "User Data")), ("Brave", (*LOKAL, "BraveSoftware", "Brave-Browser", "User Data")),
              ("Vivaldi", (*LOKAL, "Vivaldi", "User Data")), ("Chromium", (*LOKAL, "Chromium", "User Data")), ("Opera", (*ROAMING, "Opera Software", "Opera Stable")), ("Opera GX", (*ROAMING, "Opera Software", "Opera GX Stable")))
ORDNERNAME = "Von Windows"
SICHERUNG = ".vor-umzug"
GRENZE, DATENBANK = 200 << 20, 2 << 30        # In der Datenbank von Firefox liegt auch der ganze Verlauf.
TIEFE = 60
NETZ = re.compile(r"(https?|ftp):.", re.I)       # Alles andere ist innerbrowserlich oder startet Skripte (javascript:, data:)


class Besetzt(Exception):
    """Der Browser läuft und würde die Änderung überschreiben."""


class GehtNicht(Exception):
    """Dieser Browser lässt sich nicht unmittelbar füllen; es bleibt der Weg über eine Datei."""


def brauchbar(url):
    return isinstance(url, str) and 0 < len(url) < 65536 and bool(NETZ.match(url)) and url.isprintable()


def normal(url):
    """„http://seite.de“ -> „http://seite.de/“, wie jeder Browser sie speichert."""
    return re.sub(r"^(https?://[^/?#]+)(?=$|[?#])", r"\1/", url, flags=re.I)


def zahl(baum):
    return sum(zahl(k["kinder"]) if "kinder" in k else 1 for k in baum)


def adressen(baum):
    for k in baum:
        if "kinder" in k:
            yield from adressen(k["kinder"])
        else:
            yield k["url"]


def ohne(baum, bekannt):
    """Lässt weg, was schon da ist, und danach leere Ordner."""
    aus = []
    for k in baum:
        if "kinder" in k:
            innen = ohne(k["kinder"], bekannt)
            if innen:
                aus.append({"name": k["name"], "kinder": innen})
        elif k["url"] not in bekannt:
            aus.append(k)
    return aus


def titel(t, sonst=""):
    t = re.sub(r"[\x00-\x1f\x7f\ud800-\udfff]+", " ", t).strip() if isinstance(t, str) else ""
    return t[:1000] or sonst


# ------------------------------------------------------------ Lesen
def aus_chromium(datei):
    if os.stat(datei).st_size > GRENZE:
        raise ValueError("zu groß")
    wurzeln = json.loads(Path(datei).read_text("utf-8", "replace"))["roots"]

    def nimm(k, tief):
        aus = []
        for x in k if isinstance(k, list) and tief < TIEFE else ():
            if not isinstance(x, dict):
                continue
            if x.get("type") == "folder":
                innen = nimm(x.get("children"), tief + 1)
                if innen:
                    aus.append({"name": titel(x.get("name"), "Ordner"), "kinder": innen})
            elif brauchbar(x.get("url")):
                aus.append({"name": titel(x.get("name"), x["url"]), "url": x["url"]})
        return aus
    aus = []
    for w in ("bookmark_bar", "other", "synced"):
        if isinstance(wurzeln.get(w), dict):
            aus += nimm(wurzeln[w].get("children"), 0)
    return aus


def aus_firefox(datei):
    """Die Datenbank kommt erst in einen eigenen Ordner: SQLite möchte daneben schreiben, und die Platte ist nur lesbar."""
    with tempfile.TemporaryDirectory(prefix="rastona-lesezeichen-") as t:
        ziel = Path(t) / "places.sqlite"
        for endung in ("", "-wal"):
            q = Path(str(datei) + endung)
            if q.is_file() and not q.is_symlink():
                if q.stat().st_size > DATENBANK:
                    raise ValueError("zu groß")
                shutil.copyfile(q, str(ziel) + endung)
        db = sqlite3.connect(ziel)
        try:
            db.execute("PRAGMA trusted_schema = OFF")       # Die Datei kommt von einem fremden Datenträger.
            db.execute("PRAGMA query_only = ON")
            zeilen = db.execute("SELECT b.id, b.parent, b.type, b.title, b.guid, p.url FROM moz_bookmarks b LEFT JOIN moz_places p ON p.id = b.fk ORDER BY b.parent, b.position").fetchall()
        finally:
            db.close()
    kinder, wurzeln = {}, {}
    for id, oben, art, name, guid, url in zeilen:
        kinder.setdefault(oben, []).append((id, art, name, url))
        wurzeln[guid] = id

    def nimm(oben, tief):
        aus = []
        for id, art, name, url in kinder.get(oben, ()) if tief < TIEFE else ():
            if art == 2:
                innen = nimm(id, tief + 1)
                if innen:
                    aus.append({"name": titel(name, "Ordner"), "kinder": innen})
            elif art == 1 and brauchbar(url):
                aus.append({"name": titel(name, url), "url": url})
        return aus
    return [k for g in ("toolbar_____", "menu________", "unfiled_____", "mobile______") if g in wurzeln for k in nimm(wurzeln[g], 0)]


def aus_favoriten(ordner, tief=0):
    aus = []
    for e in eintraege(ordner) if tief < TIEFE else ():
        if e.is_dir(follow_symlinks=False):
            innen = aus_favoriten(e.path, tief + 1)
            if innen:
                aus.append({"name": titel(e.name), "kinder": innen})
        elif e.name.lower().endswith(".url") and e.is_file(follow_symlinks=False) and e.stat().st_size < 1 << 20:
            roh = Path(e.path).read_bytes()
            text = roh.decode("utf-16" if roh[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1252", "replace")
            m = re.search(r"^URL=(.+?)\s*$", text, re.M | re.I)
            if m and brauchbar(m[1]):
                aus.append({"name": titel(e.name[:-4], m[1]), "url": normal(m[1])})
    return aus


def sammle(konto):
    """Alle Lesezeichen eines Kontos: [{name, baum, zahl}] je Browser und Profil. Was sich nicht lesen lässt, kommt als {name, fehler}."""
    aus = []

    def versuche(name, lies, *werte):
        try:
            baum = lies(*werte)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, sqlite3.Error):
            aus.append({"name": name, "fehler": True})
            return
        if baum:
            aus.append({"name": name, "baum": baum, "zahl": zahl(baum)})
    fuchs = finde(konto, *ROAMING, "Mozilla", "Firefox", "Profiles")
    funde = [d for e in (eintraege(fuchs) if fuchs else ()) if e.is_dir(follow_symlinks=False) and (d := finde(e.path, "places.sqlite", art="datei"))]
    for n, d in enumerate(funde, 1):
        versuche("Firefox" if len(funde) == 1 else f"Firefox {n}", aus_firefox, d)
    for name, weg in CHROMARTIG:
        o = finde(konto, *weg)
        if not o:
            continue
        funde = [d for p in (o, *(Path(e.path) for e in eintraege(o) if e.is_dir(follow_symlinks=False) and re.fullmatch(r"Default|Profile \d+", e.name, re.I))) for n in ("Bookmarks", "AccountBookmarks") if (d := finde(p, n, art="datei"))]       # Angemeldete haben in Chrome zwei Dateien
        for n, d in enumerate(funde, 1):
            versuche(name if len(funde) == 1 else f"{name} {n}", aus_chromium, d)
    f = finde(konto, "Favorites")
    if f:
        versuche("Internet Explorer", aus_favoriten, f)
    return aus


def zusammen(funde):
    """Ein Baum für alle Browser. Bei mehreren bekommt jeder seinen Ordner."""
    gut = [f for f in funde if f.get("baum")]
    return gut[0]["baum"] if len(gut) == 1 else [{"name": f["name"], "kinder": f["baum"]} for f in gut]


def als_html(baum):
    """Das Austauschformat, das jeder Browser einliest."""
    z = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>', '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">', "<TITLE>Bookmarks</TITLE>", "<H1>Bookmarks</H1>", "<DL><p>"]

    def schreibe(k, tief):
        for x in k:
            if "kinder" in x:
                z.append("    " * tief + f"<DT><H3>{escape(x['name'])}</H3>")
                z.append("    " * tief + "<DL><p>")
                schreibe(x["kinder"], tief + 1)
                z.append("    " * tief + "</DL><p>")
            else:
                z.append("    " * tief + f'<DT><A HREF="{escape(x["url"])}">{escape(x["name"])}</A>')
    schreibe([{"name": ORDNERNAME, "kinder": baum}], 1)
    return "\n".join([*z, "</DL><p>", ""])


# ------------------------------------------------------------ Schreiben: Firefox
def fuchsprofil(basen):
    """Das Profil, das Firefox beim Start nimmt, oder None, wenn Firefox noch nie lief."""
    for b in basen:
        ini = configparser.RawConfigParser(strict=False)
        try:
            ini.read(b / "profiles.ini", "utf-8")
        except (OSError, configparser.Error, UnicodeDecodeError):
            continue
        weg = [ini[s]["Default"] for s in ini.sections() if s.startswith("Install") and "Default" in ini[s]]
        weg += [ini[s]["Path"] for s in ini.sections() if s.startswith("Profile") and ini[s].get("Default") == "1" and "Path" in ini[s]]
        weg += [ini[s]["Path"] for s in ini.sections() if s.startswith("Profile") and "Path" in ini[s]]
        for w in weg:
            p = b / w           # ein vollständiger Pfad ersetzt b
            if (p / "places.sqlite").is_file():
                return p
    return None


def urlzahl(url):
    """Prüfzahl einer Adresse, wie Firefox sie in moz_places.url_hash erwartet."""
    def h(b):
        n = 0
        for x in b:
            n = 0x9E3779B9 * ((n << 5 | n >> 27) & 0xFFFFFFFF ^ x) & 0xFFFFFFFF
        return n
    roh = url.encode()
    vorn = roh[:50].find(b":")
    return ((h(roh[:vorn]) & 0xFFFF) << 32 if vorn >= 0 else 0) + h(roh[:1500])


def nach_firefox(profil, baum):
    """Legt den Baum in die Lesezeichen-Symbolleiste. Gibt zurück, wie viele neu sind.

    Alles geschieht in einem Vorgang der Datenbank: ganz oder gar nicht. Solange hält Rastona dieselbe Sperre wie Firefox selbst.
    """
    with open(profil / ".parentlock", "a+b") as sperre:
        try:
            fcntl.lockf(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Besetzt from None
        datei = profil / "places.sqlite"
        db = sqlite3.connect(datei, timeout=3, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys=OFF")
            spalten = {t: {z[1] for z in db.execute(f"PRAGMA table_info({t})")} for t in ("moz_places", "moz_bookmarks", "moz_origins")}
            if not (spalten["moz_places"] >= {"url", "title", "rev_host", "frecency", "guid", "foreign_count", "url_hash", "origin_id", "hidden", "typed"} and spalten["moz_origins"] >= {"prefix", "host", "frecency"}
                    and spalten["moz_bookmarks"] >= {"type", "fk", "parent", "position", "title", "dateAdded", "lastModified", "guid", "syncStatus", "syncChangeCounter"}):
                raise GehtNicht
            leiste = db.execute("SELECT id FROM moz_bookmarks WHERE guid = 'toolbar_____'").fetchone()
            if not leiste:
                raise GehtNicht
            neu = ohne(baum, {u for u, in db.execute("SELECT p.url FROM moz_bookmarks b JOIN moz_places p ON p.id = b.fk")})
            if not neu:
                return 0
            sichere_datenbank(db, Path(str(datei) + SICHERUNG))
            db.execute("BEGIN IMMEDIATE")
            jetzt = int(time.time() * 1000) * 1000

            def guid():
                return secrets.token_urlsafe(9)

            def zeile(art, fk, oben, platz, name):
                return db.execute("INSERT INTO moz_bookmarks (type, fk, parent, position, title, dateAdded, lastModified, guid, syncStatus, syncChangeCounter) VALUES (?,?,?,?,?,?,?,?,1,1)",
                                  (art, fk, oben, platz, name, jetzt, jetzt, guid())).lastrowid

            def seite(url, name):
                h = urlzahl(url)
                da = db.execute("SELECT id FROM moz_places WHERE url_hash = ? AND url = ?", (h, url)).fetchone()
                if da:
                    return da[0]
                try:
                    t = urlsplit(url)
                    netz = t.netloc.rpartition("@")[2].lower()
                    wirt = (t.hostname or "").lower()
                except ValueError:
                    netz = wirt = ""
                vorn = url[:url.index(":") + 1].lower() + ("//" if url[url.index(":") + 1:].startswith("//") else "")
                db.execute("INSERT OR IGNORE INTO moz_origins (prefix, host, frecency) VALUES (?,?,1)", (vorn, netz))
                quelle = db.execute("SELECT id FROM moz_origins WHERE prefix = ? AND host = ?", (vorn, netz)).fetchone()[0]
                werte = {"url": url, "title": name, "rev_host": wirt[::-1] + ".", "hidden": 0, "typed": 0, "frecency": -1, "guid": guid(), "foreign_count": 0, "url_hash": h, "origin_id": quelle}
                if "recalc_frecency" in spalten["moz_places"]:
                    werte["recalc_frecency"] = 1
                return db.execute(f"INSERT INTO moz_places ({','.join(werte)}) VALUES ({','.join('?' * len(werte))})", tuple(werte.values())).lastrowid

            def lege(kinder, oben, ab=0):
                for n, k in enumerate(kinder, ab):
                    if "kinder" in k:
                        lege(k["kinder"], zeile(2, None, oben, n, k["name"]))
                    else:
                        p = seite(k["url"], k["name"])
                        zeile(1, p, oben, n, k["name"])
                        db.execute("UPDATE moz_places SET foreign_count = foreign_count + 1 WHERE id = ?", (p,))
            try:
                alt = db.execute("SELECT id FROM moz_bookmarks WHERE type = 2 AND parent = ? AND title = ?", (leiste[0], ORDNERNAME)).fetchone()

                def ende(oben):
                    return db.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM moz_bookmarks WHERE parent = ?", (oben,)).fetchone()[0]
                ziel = alt[0] if alt else zeile(2, None, leiste[0], ende(leiste[0]), ORDNERNAME)
                lege(neu, ziel, ende(ziel))
                db.execute("UPDATE moz_bookmarks SET lastModified = ?, syncChangeCounter = syncChangeCounter + 1 WHERE id IN (?, ?)", (jetzt, leiste[0], ziel))
                if db.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                    raise GehtNicht
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
            return zahl(neu)
        except sqlite3.OperationalError as f:
            if "locked" in str(f):
                raise Besetzt from None
            raise GehtNicht from None
        except sqlite3.Error:
            raise GehtNicht from None
        finally:
            db.close()


def sichere_datenbank(db, ziel):
    if ziel.exists():           # Die erste Kopie zeigt den Stand vor dem Umzug, sie bleibt.
        return
    ziel.touch(0o600)
    neu = sqlite3.connect(ziel)
    try:
        db.backup(neu)
    finally:
        neu.close()


# ------------------------------------------------------------ Schreiben: Chromium und Verwandte
def chromprofil(basen):
    for b in basen:
        try:
            letztes = json.loads((b / "Local State").read_text("utf-8"))["profile"].get("last_used") or "Default"
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            letztes = "Default"
        for p in (b / str(letztes), b / "Default"):
            if p.parent == b and (p / "Preferences").is_file():
                return p
    return None


def chrom_laeuft(profil):
    """Der Browser legt neben seine Profile einen Verweis „Rechner-Vorgangsnummer“."""
    try:
        rechner, _, nr = os.readlink(profil.parent / "SingletonLock").rpartition("-")
    except OSError:
        return False
    if rechner != os.uname().nodename or not nr.isdigit() or any(t in profil.parts for t in (".var", "snap")):
        return True         # in Flatpak und Snap gelten andere Nummern
    try:
        os.kill(int(nr), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def nach_chromium(profil, baum):
    if chrom_laeuft(profil):
        raise Besetzt
    datei = profil / "Bookmarks"
    try:
        d = json.loads(datei.read_text("utf-8"))
        leiste = d["roots"]["bookmark_bar"]
        if not isinstance(leiste["children"], list):
            raise GehtNicht
    except FileNotFoundError:
        def wurzel(id, name, guid):
            return {"children": [], "date_added": "0", "date_last_used": "0", "date_modified": "0", "guid": guid, "id": id, "name": name, "type": "folder"}
        d = {"roots": {"bookmark_bar": wurzel("1", "Lesezeichenleiste", "0bc5d13f-2cba-5d74-951f-3f233fe6c908"), "other": wurzel("2", "Weitere Lesezeichen", "82b081ec-3dd3-529c-8475-ab6c344590dd"),
                       "synced": wurzel("3", "Mobile Lesezeichen", "4cf2e351-0e85-532b-bb37-df045d8f8d0f")}, "version": 1}
        leiste = d["roots"]["bookmark_bar"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        raise GehtNicht from None
    bekannt, nummern = set(), [0]

    def sieh(k, tief=0):
        if isinstance(k, dict) and tief < 200:
            if isinstance(k.get("url"), str):
                bekannt.add(k["url"])
            if str(k.get("id", "")).isdigit():
                nummern.append(int(k["id"]))
            for x in k.get("children") or ():
                sieh(x, tief + 1)
    for w in d["roots"].values():
        sieh(w)
    neu = ohne(baum, bekannt)
    if not neu:
        return 0
    naechste, zeit = max(nummern) + 1, str(int((time.time() + 11644473600) * 1e6))

    def knoten(name, **mehr):
        nonlocal naechste
        naechste += 1
        return {"date_added": zeit, "date_last_used": "0", "guid": str(uuid.uuid4()), "id": str(naechste - 1), "name": name, **mehr}

    def baue(kinder):
        return [knoten(k["name"], type="folder", date_modified=zeit, children=baue(k["kinder"])) if "kinder" in k else knoten(k["name"], type="url", url=k["url"]) for k in kinder]
    alt = next((k for k in leiste["children"] if isinstance(k, dict) and k.get("type") == "folder" and k.get("name") == ORDNERNAME and isinstance(k.get("children"), list)), None)
    if alt:
        alt["children"] += baue(neu)
    else:
        leiste["children"].append(knoten(ORDNERNAME, type="folder", date_modified=zeit, children=baue(neu)))
    d.pop("checksum", None)     # Der Browser rechnet sie neu aus.
    sicher = profil / ("Bookmarks" + SICHERUNG)
    if datei.exists() and not sicher.exists():
        shutil.copy2(datei, sicher)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=profil, delete=False) as t:
        json.dump(d, t, ensure_ascii=False, indent=3)
    os.replace(t.name, datei)
    return zahl(neu)


# ------------------------------------------------------------ Welcher Browser?
def basen(kennung, befehl, art, heim=None):
    """Ordner, in denen dieser Browser seine Profile haben kann; Flatpak und Snap haben eigene."""
    h = Path(heim or Path.home())
    app = next((t for t in befehl[1:] if re.fullmatch(r"[A-Za-z_][\w-]*(\.[\w-]+){2,}", t)), kennung) if befehl and Path(befehl[0]).name == "flatpak" else ""
    if art == "fuchs":
        if "firefox" not in " ".join((kennung, *befehl)).lower():       # LibreWolf und andere: eigener, wechselnder Ort
            return []
        if app:
            return [h / ".var/app" / app / ".mozilla/firefox", h / ".var/app" / app / "config/mozilla/firefox"]
        return [h / ".mozilla/firefox", h / ".config/mozilla/firefox", h / "snap/firefox/common/.mozilla/firefox"]
    namen = {"chromium": "chromium", "google-chrome": "chrome", "microsoft-edge": "edge", "BraveSoftware/Brave-Browser": "brave", "vivaldi": "vivaldi"}
    # Die Kennung zählt mehr als der Befehl: Auch Chromium kann in einem Programm namens „chrome“ stecken.
    weg = next((w for text in (kennung, Path(befehl[0]).name if befehl else "") for w, wort in namen.items() if wort in text.lower()), "")
    if not weg:
        return []
    if app:
        return [h / ".var/app" / app / "config" / weg]
    return [h / ".config" / weg, *([h / "snap/chromium/common/chromium"] if weg == "chromium" else [])]


def lege_an(browser, baum, heim=None):
    """Bringt den Baum in einen Browser aus webseiten.browser(). Gibt die Zahl der neuen Lesezeichen zurück; wirft Besetzt oder GehtNicht."""
    wo = basen(browser["id"], browser["befehl"], browser["art"], heim)
    p = (fuchsprofil if browser["art"] == "fuchs" else chromprofil)(wo)
    if p is None:
        raise GehtNicht
    try:
        return (nach_firefox if browser["art"] == "fuchs" else nach_chromium)(p, baum)
    except OSError:
        raise GehtNicht from None
