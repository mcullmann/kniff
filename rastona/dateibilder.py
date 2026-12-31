"""Bilder für den Dateimanager: Ordner, Blätter, Zeichen und Vorschaubilder."""
import hashlib
import os
import re
import shlex
import tempfile
from configparser import ConfigParser, Error
from html import escape
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QIcon, QImage, QImageReader
from PyQt6.QtQuick import QQuickImageProvider

from . import NAME, bilder, bildkasten, grundlage, holen
from .skins import helligkeit, misch

ZEICHEN = {
    **bilder.ZEICHEN,
    "schere": '<circle cx="6.500" cy="17.500" r="2.800"/><circle cx="17.500" cy="17.500" r="2.800"/><path d="M8 15L16.500 3.500M16 15L7.500 3.500"/>',
    "kopieren": '<rect x="8" y="8" width="12" height="12.500" rx="2"/><path d="M16 8V5.500a2 2 0 00-2-2H6a2 2 0 00-2 2V14a2 2 0 002 2h2"/>',
    "umbenennen": '<path d="M9 6H4.500A1.500 1.500 0 003 7.500v9A1.500 1.500 0 004.500 18H9M15 6h4.500A1.500 1.500 0 0121 7.500v9a1.500 1.500 0 01-1.500 1.500H15M12 3.500v17M10 3.500h4M10 20.500h4"/>',
    "sortieren": '<path d="M7.500 5v14M4 15.500L7.500 19l3.500-3.500M13.500 6.500H21M13.500 11.500h5M13.500 16.500h2.500"/>',
    "kacheln": '<rect x="4" y="4" width="6.500" height="6.500" rx="1.500"/><rect x="13.500" y="4" width="6.500" height="6.500" rx="1.500"/><rect x="4" y="13.500" width="6.500" height="6.500" rx="1.500"/><rect x="13.500" y="13.500" width="6.500" height="6.500" rx="1.500"/>',
    "galerie": '<rect x="3" y="4" width="18" height="11.500" rx="2"/><path d="M4 19.500h2.500M9 19.500h2.500M14 19.500h2.500M19 19.500h1M3.500 13l4.500-4 3.500 3 3-2.500 5.500 4"/>',
    "seitenblick": '<rect x="3" y="4.500" width="18" height="15" rx="2"/><path d="M14.500 4.500v15M17 9h1.500M17 12h1.500"/>',
    "geteilt": '<path d="M4 5h16v14H4zM12 5v14"/>',
    "mehr": '<path stroke-width="2.600" d="M5.500 12h.01M12 12h.01M18.500 12h.01"/>',
    "klein": '<path d="M6 12.500h12"/>', "gross": '<rect x="6" y="6" width="12" height="12" rx="1.500"/>',
    "normal": '<rect x="5" y="8.500" width="10.500" height="10.500" rx="1.500"/><path d="M8.500 8V6.500A1.500 1.500 0 0110 5h7.500A1.500 1.500 0 0119 6.500V14a1.500 1.500 0 01-1.500 1.500H16"/>',
    "auswerfen": '<path d="M12 5l7 8.500H5zM5 18.500h14"/>', "heim": '<path d="M3.500 11.500L12 4l8.500 7.500M6 9.500V20h12V9.500M10 20v-5.500h4V20"/>',
    "neuordner": '<path d="M12 18.500H3v-13h6l2 2.500h10v4M18 14.500v7M14.500 18h7"/>', "neublatt": '<path d="M12 20.500H6v-17h8l4 4V11M14 3.500v4h4M18 14.500v7M14.500 18h7"/>',
    "neureiter": '<path d="M12 6v12M6 12h12"/>', "aufwaerts": '<path d="M12 19.500V5M5.500 11.500L12 5l6.500 6.500"/>', "links": '<path d="M19.500 12H5M11.500 5.500L5 12l6.500 6.500"/>',
    "rechts": '<path d="M4.500 12H19M12.500 5.500L19 12l-6.500 6.500"/>', "stick": '<rect x="7" y="9" width="10" height="12" rx="2"/><path d="M9 9V3.500h6V9M11 6h.01M13 6h.01"/>',
    "archiv": '<path d="M4 8.500h16V19a1.500 1.500 0 01-1.500 1.500h-13A1.500 1.500 0 014 19zM3 4.500h18v4H3zM10 12.500h4"/>', "code": '<path d="M8.500 7.500L4 12l4.500 4.500M15.500 7.500L20 12l-4.500 4.500M13.500 5l-3 14"/>',
    "tabelle": '<rect x="3.500" y="4.500" width="17" height="15" rx="1.500"/><path d="M3.500 9.500h17M3.500 14.500h17M9.500 4.500v15"/>', "tafel": '<rect x="3" y="4.500" width="18" height="11.500" rx="1.500"/><path d="M12 16v3.500M8 20.500l4-3 4 3M8 12.500V10M12 12.500V7.500M16 12.500V9"/>',
    "zeiger": '<path d="M6 3.500l12.500 8.200-5.600 1.300 3.300 6-2.600 1.400-3.200-6-4.400 3.700z"/>', "pfeil": '<path d="M4.500 19.500L19 5M10.500 4.500H19.500V13.500"/>',
    "marker": '<path d="M9 14.500L17 3.500l4 3-8 11zM9 14.500l-2.500 3.500 1.500 1 5-1.500M3.500 21.500h10"/>', "rahmen": '<rect x="4" y="5.500" width="16" height="13" rx="1.500"/>', "kreis": '<circle cx="12" cy="12" r="8"/>',
    "verdecken": '<path d="M4 5.500h16v13H4zM9.300 5.500v13M14.700 5.500v13M4 12h16"/><path fill="FARBE" stroke="none" d="M4 5.500h5.300V12H4zM9.300 12h5.400v6.500H9.300zM14.700 5.500H20V12h-5.300z"/>',
    "zuschneiden": '<path d="M7 2.500V17h14.500M2.500 7H17v14.500"/>', "nummer": '<circle cx="12" cy="12" r="8.500"/><path d="M10 9.500L12.500 8v8"/>',
    "sichern": '<path d="M4.500 4.500h12l3 3v12h-15zM8 4.500v5h7v-5M7.500 19.500V13.500h9v6"/>', "wiederholen": '<path d="M15.500 5l4 4-4 4M19.500 9H10a5 5 0 000 10h6"/>',
    "schriftart": '<path d="M5 19L11 5h1.500L19 19M7.500 14h9M3.500 19h4M15.500 19h5"/>', "zeilen": '<path d="M6.500 7h11M6.500 11h11M6.500 15h7"/>', "teilen": '<circle cx="6" cy="12" r="2.500"/><circle cx="17.500" cy="5.500" r="2.500"/><circle cx="17.500" cy="18.500" r="2.500"/><path d="M8.200 10.800l7-4M8.200 13.200l7 4"/>',
}
# Gruppe -> (Farbe, Zeichen, Bezeichnung)
GRUPPEN = {
    "bild": ("#e0559a", "bild", "Bild"), "film": ("#8a5cf0", "film", "Video"), "musik": ("#f0872c", "note", "Musik"), "pdf": ("#e0393e", "zeilen", "PDF-Dokument"),
    "text": ("#5b7fa8", "zeilen", "Text"), "dokument": ("#2f74e0", "zeilen", "Textdokument"), "tabelle": ("#1f9d61", "tabelle", "Tabelle"), "folien": ("#e2622b", "tafel", "Präsentation"),
    "archiv": ("#c9982a", "archiv", "Gepackte Dateien"), "code": ("#15929e", "code", "Programmtext"), "programm": ("#6b7280", "zahnrad", "Programm"),
    "schrift": ("#7a6652", "schriftart", "Schriftart"), "ordner": ("#3b82f6", "ordner", "Ordner"), "sonst": ("#8391a1", "", "Datei"),
}
CODE = ("python", "javascript", "json", "xml", "x-c", "java", "shellscript", "html", "css", "php", "ruby", "perl", "rust", "go", "typescript", "yaml", "toml", "sql", "qml", "makefile", "cmake", "diff")
ARCHIV = ("zip", "tar", "compress", "7z", "rar", "gzip", "bzip", "xz", "zstd", "archive", "cd-image", "debian", "rpm", "jar")


def gruppe(mime):
    """In welche der gut unterscheidbaren Gruppen ein Dateityp gehört."""
    m = mime or ""
    haupt, _, unter = m.partition("/")
    if m == "inode/directory":
        return "ordner"
    if m in ("application/pdf", "application/postscript", "application/epub+zip"):
        return "pdf"
    for wort, g in (("spreadsheet", "tabelle"), ("excel", "tabelle"), ("csv", "tabelle"), ("presentation", "folien"), ("powerpoint", "folien"),
                    ("wordprocessing", "dokument"), ("msword", "dokument"), ("opendocument.text", "dokument"), ("rtf", "dokument")):
        if wort in unter:
            return g
    if haupt in ("image", "video", "audio", "font"):
        return {"image": "bild", "video": "film", "audio": "musik", "font": "schrift"}[haupt]
    if "font" in unter:
        return "schrift"
    if any(w in unter for w in ("executable", "sharedlib", "x-desktop", "appimage", "x-ms-dos", "msi")):
        return "programm"
    if haupt == "application" and any(w in unter for w in ARCHIV):        # vor dem Programmtext: „x-c“ steckt auch in „x-compressed-tar“ und „x-cd-image“
        return "archiv"
    if any(w in unter for w in CODE):
        return "code"
    return "text" if haupt == "text" else "sonst"


def glyphe(name, farbe, strich=1.7):
    return (f'<g fill="none" stroke="{farbe}" stroke-width="{strich}" stroke-linecap="round" stroke-linejoin="round">'
            f'{ZEICHEN.get(name, "").replace("FARBE", farbe)}</g>')


def ordner_svg(teil, farbe, zeichen=""):
    """Ein Ordner in zwei Lagen, damit Bilder zwischen Rückwand und Vorderseite stecken können. 96 x 96."""
    dunkel, tief, hell, licht = misch(farbe, "#000000", .3), misch(farbe, "#000000", .12), misch(farbe, "#ffffff", .22), misch(farbe, "#ffffff", .62)
    hinten = (f'<defs><linearGradient id="h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{misch(farbe, "#000000", .16)}"/><stop offset="1" stop-color="{dunkel}"/></linearGradient></defs>'
              '<path d="M7 24a7 7 0 017-7h20c2.300 0 4.300 1 5.800 2.700L44 25h38a7 7 0 017 7v42a7 7 0 01-7 7H14a7 7 0 01-7-7z" fill="url(#h)"/>')
    vorn = (f'<defs><linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{hell}"/><stop offset=".55" stop-color="{farbe}"/><stop offset="1" stop-color="{tief}"/></linearGradient>'
            f'<linearGradient id="k" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{licht}"/><stop offset=".12" stop-color="{licht}" stop-opacity="0"/></linearGradient></defs>'
            '<rect x="5" y="37" width="86" height="46" rx="8" fill="#000000" fill-opacity=".13"/>'
            '<rect x="5" y="35" width="86" height="47" rx="8" fill="url(#v)"/>'
            '<rect x="5.600" y="35.600" width="84.800" height="45.800" rx="7.500" fill="none" stroke="url(#k)" stroke-width="1.300"/>')
    if zeichen:
        vorn += f'<g transform="translate(35.500 46) scale(1.050)" opacity=".92">{glyphe(zeichen, "#ffffff" if helligkeit(farbe) < .45 else misch(farbe, "#000000", .68), 1.9)}</g>'
    return {"hinten": hinten, "vorn": vorn, "ganz": hinten + '<rect x="14" y="28" width="68" height="30" rx="3" fill="#ffffff" fill-opacity=".85"/>' + vorn}[teil]


def blatt_svg(g, endung=""):
    farbe, zeichen, _ = GRUPPEN.get(g, GRUPPEN["sonst"])
    aus = (f'<defs><linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="{misch("#eef2f6", farbe, .1)}"/></linearGradient>'
           f'<linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{misch(farbe, "#ffffff", .2)}"/><stop offset="1" stop-color="{farbe}"/></linearGradient></defs>'
           '<path d="M19 13a7 7 0 017-7h30l22 22v56a7 7 0 01-7 7H26a7 7 0 01-7-7z" fill="#000000" fill-opacity=".14"/>'
           '<path d="M19 11a7 7 0 017-7h30l22 22v56a7 7 0 01-7 7H26a7 7 0 01-7-7z" fill="url(#b)" stroke="#000000" stroke-opacity=".12" stroke-width=".8"/>'
           f'<path d="M56 4l22 22H63a7 7 0 01-7-7z" fill="{misch(farbe, "#ffffff", .45)}"/>')
    if zeichen:
        aus += f'<g transform="translate(31 27) scale(1.450)">{glyphe(zeichen, farbe, 1.6)}</g>'
    if endung:
        breite = max(30, 11 + 7.6 * len(endung))
        aus += (f'<rect x="12" y="66" width="{breite}" height="17" rx="5" fill="url(#f)"/>'
                f'<text x="{12 + breite / 2}" y="78.700" font-family="Ubuntu, Noto Sans, DejaVu Sans, sans-serif" font-size="11.500" font-weight="bold" fill="#ffffff" text-anchor="middle">{escape(endung)}</text>')
    return aus


def programmbild(name):
    """Adresse einer Bilddatei zum Symbol eines Programms. name: Name aus dem Symboldesign, Pfad oder Text eines GIcon."""
    for n in name.split(" "):
        if n in (".", "GThemedIcon", ""):
            continue
        if n.startswith("/"):
            return QUrl.fromLocalFile(n).toString()
        i = QIcon.fromTheme(n)
        if not i.isNull():
            ziel = grundlage.lager() / "programmsymbole" / (re.sub(r"[^\w.-]", "_", f"{QIcon.themeName()}-{n}") + ".png")
            if not ziel.exists():
                ziel.parent.mkdir(parents=True, exist_ok=True)
                i.pixmap(48, 48).save(str(ziel))
            return QUrl.fromLocalFile(str(ziel)).toString()
    return ""


class Dateibilder(QQuickImageProvider):
    """image://datei/ART/..."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.grund = QImage()

    def requestImage(self, kennung, groesse):
        t = kennung.split("/")
        g = max(groesse.width(), groesse.height(), 0) or 96
        if t[0] == "ordner":
            bild = bilder.aus_svg(ordner_svg(t[1], "#" + t[2], t[3] if len(t) > 3 else ""), g, g, "0 0 96 96")
        elif t[0] == "blatt":
            bild = bilder.aus_svg(blatt_svg(t[1], t[2] if len(t) > 2 else ""), g, g, "0 0 96 96")
        elif t[0] == "zeichen":
            bild = bilder.aus_svg(glyphe(t[1], "#" + t[2], t[3] if len(t) > 3 else 1.7), g, g)
        elif t[0] == "schraffur":
            bild = bilder.aus_svg(f'<path d="M-2 2L2 -2M0 12L12 0M10 14L14 10" stroke="#{t[1]}" stroke-width="2"/>', 12, 12, "0 0 12 12")
        elif t[0] == "grund":
            bild = self.grund
        else:
            bild = QImage()
        return bild, bild.size()


class Fremdbilder(QQuickImageProvider):
    """image://fremd/ADRESSE: ein Bild von außen, gelesen im Kasten (bildkasten.py). Aus dem Netz (https) kommt es nur mit netz=True und nie aus dem Heimnetz."""

    def __init__(self, netz=False):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.netz = netz

    def requestImage(self, kennung, groesse):
        adresse = QUrl.fromPercentEncoding(kennung.encode())
        pfad, n = QUrl(adresse).toLocalFile(), max(groesse.width(), groesse.height(), 64) if groesse.isValid() else 2400
        bild = QImage()
        if pfad:
            bild = bildkasten.lies(pfad, n)
        elif self.netz and adresse.startswith("https://"):
            try:
                with tempfile.NamedTemporaryFile(prefix="rastona-bild-") as d:
                    d.write(holen.abruf(adresse, frist=8, nur_draussen=True)[0])
                    d.flush()
                    bild = bildkasten.lies(d.name, n)
            except (holen.Fehler, OSError):
                pass
        return bild, bild.size()


# ---------------------------------------------------------------- Vorschaubilder nach dem freedesktop-Standard
def vorschauordner():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "thumbnails"


def thumbnailer():
    """Programme, die Vorschaubilder erzeugen, etwa für PDF und Videos: Dateityp -> Befehl."""
    aus = {}
    orte = [Path.home() / ".local/share"] + [Path(o) for o in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]
    for ort in reversed(orte):
        try:
            dateien = sorted((ort / "thumbnailers").glob("*.thumbnailer"))
        except OSError:
            continue
        for p in dateien:
            c = ConfigParser(interpolation=None)
            try:
                c.read(p, "utf-8")
                e = c["Thumbnailer Entry"]
                for m in e["MimeType"].split(";"):
                    if m:
                        aus[m] = shlex.split(e["Exec"])
            except (Error, KeyError, ValueError, OSError):
                continue
    return aus


BEFEHLE = None
SELBST = {bytes(f).decode() for f in QImageReader.supportedMimeTypes()}


def vorschau(uri, pfad, zeit, mime):
    """Pfad eines Vorschaubilds (höchstens 512 Punkte) oder "". Läuft in einem Hintergrundfaden."""
    global BEFEHLE
    if str(pfad).startswith(str(vorschauordner())):
        return str(pfad)
    geheim = None
    if NAME == "rastona":           # rastona-widgets hat keine Geheimfächer. Fehlt das Modul in Rastona, soll es hier scheitern statt Geheimes abzulegen.
        from . import geheim
    lager = vorschauordner()
    if geheim and geheim.im_fach(pfad):        # sonst läge ein lesbares Abbild auf der Festplatte; dieser Ordner lebt nur im Arbeitsspeicher
        if not geheim.vorschauen():
            return ""
        lager = Path(geheim.vorschauen())
    name = hashlib.md5(uri.encode()).hexdigest() + ".png"
    ziel = lager / "x-large" / name
    for alt in (ziel, lager / "large" / name) if not mime.startswith("image/") else (ziel,):
        if alt.exists() and QImageReader(str(alt)).text("Thumb::MTime") == str(zeit):
            return str(alt)
    if (lager / "fail/rastona" / name).exists() and QImageReader(str(lager / "fail/rastona" / name)).text("Thumb::MTime") == str(zeit):
        return ""
    bild = QImage()
    if mime in SELBST:
        bild = bildkasten.lies(pfad)
    if bild.isNull():
        if BEFEHLE is None:
            BEFEHLE = thumbnailer()
        befehl = BEFEHLE.get(mime)
        if befehl:
            bild = bildkasten.fremdes(befehl, pfad)
    gut = not bild.isNull()
    if not gut:
        if not bildkasten.geht() or mime not in SELBST and not bildkasten.box():        # liegt nicht an der Datei: später noch einmal versuchen
            return ""
        ziel = lager / "fail/rastona" / name
        bild = QImage(1, 1, QImage.Format.Format_ARGB32)
        bild.fill(0)
    bild.setText("Thumb::URI", uri)
    bild.setText("Thumb::MTime", str(zeit))
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        zwischen = ziel.with_name(f".{name}.{os.getpid()}")
        if bild.save(str(zwischen), "PNG", 80 if gut else -1):
            os.chmod(zwischen, 0o600)
            os.replace(zwischen, ziel)
    except OSError:
        return ""
    return str(ziel) if gut else ""


def ordnerinhalt(pfad):
    """Bis zu zwei Bilder aus einem Ordner; sie schauen oben aus ihm heraus."""
    from gi.repository import Gio
    fund = []
    try:
        with os.scandir(pfad) as e:
            for n, k in enumerate(e):
                if n > 300 or len(fund) > 40:
                    break
                if k.name[0] != "." and k.is_file() and (Gio.content_type_guess(k.name, None)[0] or "") in SELBST:
                    fund.append((k.name.casefold(), k.path, int(k.stat().st_mtime)))
    except OSError:
        return []
    aus = []
    for _, p, zeit in sorted(fund)[:4]:
        v = vorschau(Gio.File.new_for_path(p).get_uri(), p, zeit, Gio.content_type_guess(p, None)[0])
        if v:
            aus.append(v)
        if len(aus) == 2:
            break
    return aus
