"""Webseiten als eigene Programme: eigenes Fenster ohne Adresszeile, eigenes Bild, eigener Platz in Leiste und Startmenü.

Gezeigt wird die Seite von dem Browser, der ohnehin da ist:
  Chromium und Verwandte   mit --app im gewohnten Profil; wer dort angemeldet ist, bleibt es. Auf Wunsch mit eigenem Profil.
  Firefox und Verwandte    kennt unter Linux keine solchen Fenster. Jede Seite bekommt deshalb ein eigenes Profil, das Reiter und Adresszeile ausblendet.

Die Liste steht in ~/.config/rastona/webseiten.json, Bilder und Profile unter ~/.local/share/rastona/webseiten.
Der obere Teil braucht keinen Bildschirm.
"""
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import design, einstellungen, holen, server  # noqa: E402

DATEN = Path(__file__).resolve().parent / "daten"
VORNE = "rastona-web-"
KENNUNG = re.compile(r"[a-z0-9-]{1,40}")
BILDNAME = re.compile(r"[a-z0-9-]{1,60}\.png")
FUCHS = re.compile(r"firefox|librewolf|waterfox|floorp", re.I)
CHROM = re.compile(r"chrom|brave|vivaldi|microsoft-edge|microsoft\.edge|msedge|thorium", re.I)
KOPF = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Rastona", "Accept-Language": "de,en;q=0.7"}
# Rechnername mit Punkt, eine IP-Adresse oder localhost; dahinter Anschluss und Pfad
NACKT = re.compile(r"(localhost|\d{1,3}(\.\d{1,3}){3}|([\w-]+\.)+[^\W\d_]{2,})(:\d{1,5})?([/?#]\S*)?", re.I)


# ------------------------------------------------------------ Liste
def datei():
    return einstellungen.ordner() / "webseiten.json"


def ablage():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/webseiten"


def ist_adresse(text):
    """Sieht das nach der Adresse einer Webseite aus?"""
    t = text.strip()
    if re.match(r"https?://", t, re.I):
        try:
            pruefe(t)
            return True
        except ValueError:
            return False
    return bool(NACKT.fullmatch(t))


def pruefe(text):
    """Ergänzt https:// und weist alles ab, was keine Webseite ist. Anmeldedaten in der Adresse würden offen in der Liste stehen."""
    if not text.strip():
        raise ValueError("Bitte die Adresse der Webseite eintragen, zum Beispiel: wikipedia.org")
    if not text.strip().isprintable():
        raise ValueError("Diese Adresse stimmt nicht.")
    try:
        a = holen.pruefe_adresse(text)
        t = urllib.parse.urlsplit(a)
    except (holen.Fehler, ValueError):
        raise ValueError("Diese Adresse stimmt nicht. Zum Beispiel: wikipedia.org") from None
    if "@" in t.netloc:
        raise ValueError("Bitte die Adresse ohne Namen und Passwort eintragen. Anmelden kannst du dich danach auf der Seite.")
    return urllib.parse.urlunsplit((t.scheme.lower(), t.netloc.lower(), urllib.parse.quote(t.path or "/", safe="/%:@!$&'()*+,;=~-._"),
                                    urllib.parse.quote(t.query, safe="/%:@!$&'()*+,;=~-._?"), urllib.parse.quote(t.fragment, safe="/%:@!$&'()*+,;=~-._?")))


def eintrag(v):
    """Ein Eintrag aus der Datei, oder None."""
    if not isinstance(v, dict) or not all(isinstance(v.get(k, ""), str) for k in ("id", "name", "adresse", "bild", "browser")) or not KENNUNG.fullmatch(v.get("id", "")):
        return None
    try:
        a = pruefe(v.get("adresse", ""))
    except ValueError:
        return None
    return {"id": v["id"], "name": server.klar(v.get("name", ""))[:60] or rechner(a), "adresse": a, "bild": v["bild"] if BILDNAME.fullmatch(v.get("bild", "")) else "",
            "browser": v.get("browser", "") if v.get("browser", "").isprintable() else "", "getrennt": v.get("getrennt") is True}


def liste():
    try:
        d = json.loads(datei().read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError) as f:
        print(f"rastona: {datei()} ist nicht lesbar: {f}", file=sys.stderr)
        einstellungen.lege_beiseite(datei())
        return []
    d = d.get("seiten") if isinstance(d, dict) else None
    return list({e["id"]: e for e in map(eintrag, d if isinstance(d, list) else []) if e}.values())


def finde(id):
    return next((s for s in liste() if s["id"] == id), None)


def merke(name, adresse, bild="", browser="", getrennt=False, id=""):
    """Legt eine Seite an oder ändert sie; gibt ihre Kennung zurück."""
    neu = {"name": server.klar(name)[:60], "adresse": pruefe(adresse), "bild": bild, "browser": browser, "getrennt": getrennt}
    neu["name"] = neu["name"] or rechner(neu["adresse"])
    with einstellungen.allein(datei().parent):
        alle = liste()
        alt = next((s for s in alle if s["id"] == id), None)
        if alt:
            alt.update(neu)
        else:
            # Ein liegen gebliebenes Profil einer früheren Seite soll nicht zu einer neuen gehören.
            vergeben = {s["id"] for s in alle} | {p.name for p in ablage().glob("*") if p.is_dir()}
            id = server.kennung(neu["name"], vergeben)
            alle.append({"id": id, **neu})
        einstellungen.sichere(datei(), {"seiten": alle})
    schreibe_starter()
    return id


def entferne(id):
    """Nimmt die Seite aus der Liste. Ihr eigenes Profil mit der Anmeldung kommt in den Papierkorb. Gibt zurück, ob alles gelang."""
    with einstellungen.allein(datei().parent):
        einstellungen.sichere(datei(), {"seiten": [s for s in liste() if s["id"] != id]})
    schreibe_starter()
    gut = True
    for o in profile(id):
        try:
            Gio.File.new_for_path(str(o)).trash(None)
        except GLib.Error as f:
            print("rastona:", f.message, file=sys.stderr)
            gut = False
    return gut


# ------------------------------------------------------------ Browser
def befehl(zeile):
    """Exec-Zeile ohne die Platzhalter für Dateien -> Liste"""
    try:
        teile = shlex.split(zeile or "")
    except ValueError:
        return []
    return [t.replace("%%", "%") for t in teile if not re.fullmatch(r"%[a-zA-Z]|@@u?", t) and t != "--file-forwarding"]


def art(kennung, teile):
    """fuchs, chrom oder leer für Browser, die keine eigenen Fenster für Seiten können"""
    text = kennung + " " + " ".join(teile)
    return "fuchs" if FUCHS.search(text) else "chrom" if CHROM.search(text) else ""


def heimat(kennung, teile):
    """In diesen Ordner darf der Browser schreiben; Flatpak und Snap sehen sonst nichts vom persönlichen Ordner."""
    if teile and Path(teile[0]).name == "flatpak":
        app = next((t for t in teile[1:] if re.fullmatch(r"[A-Za-z_][\w-]*(\.[\w-]+){2,}", t)), kennung)
        return Path.home() / ".var/app" / app / "rastona-webseiten"
    wo = " ".join(t for t in teile if t.startswith("/snap/") or t.startswith("/var/lib/snapd/"))
    m = re.search(r"/snap/bin/([\w-]+)|/snap/([\w-]+)/", wo)
    if m or teile and im_snap(teile[0]):
        return Path.home() / "snap" / ((m[1] or m[2]) if m else Path(teile[0]).name) / "common/rastona-webseiten"
    return ablage()


def im_snap(programm):
    """Ubuntu legt für Firefox und Chromium kleine Skripte nach /usr/bin, die das Snap starten."""
    p = Path(programm if programm.startswith("/") else GLib.find_program_in_path(programm) or "/")
    try:
        if p.is_symlink() and p.resolve().name == "snap":
            return True
        with open(p, "rb") as d:
            anfang = d.read(4096)
        return anfang.startswith(b"#!") and b"/snap/bin/" in anfang
    except OSError:
        return False


def browser():
    """Alle Browser, die Seiten als eigenes Fenster zeigen können; der gewohnte steht vorn. [{id, name, art, befehl}]"""
    aus = []
    for i in Gio.AppInfo.get_all():
        k = (i.get_id() or "").removesuffix(".desktop")
        if i.get_nodisplay() or "WebBrowser" not in (i.get_categories() or "").split(";"):
            continue
        teile = befehl(i.get_commandline())
        if teile and art(k, teile):
            aus.append({"id": k, "name": i.get_display_name(), "art": art(k, teile), "befehl": teile})
    vorn = ""
    for typ in ("x-scheme-handler/https", "x-scheme-handler/http", "text/html"):
        i = Gio.AppInfo.get_default_for_type(typ, False)
        vorn = vorn or (i.get_id() or "").removesuffix(".desktop") if i else vorn
    return sorted(aus, key=lambda b: (b["id"] != vorn, b["name"].casefold()))


def waehle(s, alle):
    """Der Browser für diese Seite: der ausgesuchte, sonst der gewohnte."""
    return next((b for b in alle if b["id"] == s["browser"]), alle[0] if alle else None)


def profile(id):
    """Alle Ordner, die Profile dieser Seite sein können."""
    h = Path.home()
    orte = [ablage(), *h.glob(".var/app/*/rastona-webseiten"), *h.glob("snap/*/common/rastona-webseiten")]
    return [o / id for o in orte if (o / id).is_dir()]


def fensterinstanz(adresse):
    """So nennt Chromium das Fenster einer Seite, die im gewohnten Profil läuft (WM_CLASS, erster Teil)."""
    t = urllib.parse.urlsplit(adresse)
    return re.sub(r'[\x00-\x1f"*/:<>?\\|~]', "_", (t.hostname or "") + "_" + t.path).strip("_")


FUCHSWERTE = {
    "toolkit.legacyUserProfileCustomizations.stylesheets": True,    # sonst gilt userChrome.css nicht
    "browser.tabs.inTitlebar": 0,                       # der Fensterrahmen kommt von Rastona
    "browser.link.open_newwindow": 3,                   # Links in neue Reiter; dann erscheint die Reiterreihe
    "browser.shell.checkDefaultBrowser": False,
    "browser.startup.page": 0,
    "browser.aboutwelcome.enabled": False,
    "browser.preonboarding.enabled": False,             # keine Begrüßung vor der eigentlichen Seite
    "datareporting.policy.dataSubmissionEnabled": False,
    "browser.sessionstore.resume_from_crash": False,
    "intl.locale.requested": "",                        # Sprache des Rechners
}
FUCHSBILD = """/* Von Rastona: Diese Webseite ist ein eigenes Programm. Reiter erscheinen erst, wenn es mehr als einen gibt. */
#nav-bar, #PersonalToolbar { visibility: collapse !important; }
#TabsToolbar:not(:has(.tabbrowser-tab ~ .tabbrowser-tab)) { visibility: collapse !important; }
"""


def richte_fuchs_ein(ordner):
    ordner.mkdir(parents=True, exist_ok=True)
    ordner.chmod(0o700)
    design.schreibe(ordner / "user.js", "// Von Rastona angelegt, wird bei jedem Start neu geschrieben.\n"
                    + "".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in FUCHSWERTE.items()))
    (ordner / "chrome").mkdir(exist_ok=True)
    design.schreibe(ordner / "chrome/userChrome.css", FUCHSBILD)


def startbefehl(s, b):
    """Der Aufruf des Browsers für diese Seite. Braucht sie ein eigenes Profil, steht sein Ordner dabei: (Befehl, Ordner oder None)"""
    o = heimat(b["id"], b["befehl"]) / s["id"]
    if b["art"] == "fuchs":
        return [*b["befehl"], "--profile", str(o), "--class", VORNE + s["id"], "--name", VORNE + s["id"], "--new-window", s["adresse"]], o
    if s["getrennt"]:
        return [*b["befehl"], f"--user-data-dir={o}", f"--class={VORNE}{s['id']}", "--no-first-run", "--no-default-browser-check", f"--app={s['adresse']}"], o
    return [*b["befehl"], f"--app={s['adresse']}"], None


def oeffne(id):
    """Öffnet die Seite in ihrem Fenster. Meldet einen ValueError, wenn das nicht geht."""
    s = finde(id)
    if not s:
        raise ValueError("Diese Webseite gibt es nicht mehr.")
    b = waehle(s, browser())
    if not b:
        raise ValueError("Dafür fehlt ein passender Browser, zum Beispiel Firefox, Chromium, Brave oder Vivaldi.")
    c, o = startbefehl(s, b)
    try:
        if b["art"] == "fuchs":
            richte_fuchs_ein(o)
        elif o:
            o.mkdir(parents=True, exist_ok=True)
            o.chmod(0o700)
        subprocess.Popen(c, cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as f:
        raise ValueError(f"{b['name']} startet nicht: {f.strerror}") from None


# ------------------------------------------------------------ Name und Bild einer Seite
def rechner(adresse):
    """„https://www.beispiel.de/x“ -> „Beispiel“; Adressen aus Zahlen bleiben, wie sie sind."""
    n = urllib.parse.urlsplit(adresse).hostname or adresse
    teile = n.removeprefix("www.").split(".")
    if len(teile) < 2 or re.fullmatch(r"[\d.:]+|.*:.*", n):
        return n
    return (teile[-3] if len(teile) > 2 and len(teile[-2]) <= 3 else teile[-2]).capitalize()


class Kopfleser(HTMLParser):
    """Sammelt aus dem Anfang einer Seite Titel, Namen und Bilder."""
    def __init__(self):
        super().__init__()
        self.titel, self.name, self.bilder, self.manifest, self.basis, self.im_titel = "", "", [], "", "", False

    def handle_starttag(self, tag, werte):
        w = {k: v or "" for k, v in werte}
        if tag == "title":
            self.im_titel = not self.titel
        elif tag == "base":
            self.basis = self.basis or w.get("href", "")
        elif tag == "meta" and (w.get("property") == "og:site_name" or w.get("name", "").lower() in ("application-name", "apple-mobile-web-app-title")):
            self.name = self.name or w.get("content", "")
        elif tag == "link" and w.get("href"):
            rel = w.get("rel", "").lower().split()
            if "manifest" in rel:
                self.manifest = self.manifest or w["href"]
            elif "icon" in rel or "apple-touch-icon" in rel or "apple-touch-icon-precomposed" in rel:
                self.bilder.append((groesse(w.get("sizes", ""), w["href"], 180 if "icon" not in rel else 32), w["href"]))

    def handle_endtag(self, tag):
        if tag == "title":
            self.im_titel = False

    def handle_data(self, text):
        if self.im_titel:
            self.titel += text


def groesse(angabe, adresse, sonst):
    """Wie gut taugt ein Bild? Gefragt sind etwa 192 Punkte; ein Vektorbild passt immer."""
    if angabe.lower() == "any" or urllib.parse.urlsplit(adresse).path.lower().endswith(".svg"):
        return 192
    n = max((int(z) for z in re.findall(r"(\d{1,5})x\d", angabe.lower())), default=sonst)
    return n if n <= 512 else 100


def kurzer_name(kopf, adresse, woanders=False):
    """Der Name der Seite, möglichst kurz: „Startseite - Beispiel“ -> „Beispiel“. woanders: Der Titel gehört zu einer Anmeldeseite."""
    if server.klar(kopf.name):
        return server.klar(kopf.name)[:40]
    r = rechner(adresse)
    teile = [t for t in (server.klar(t) for t in re.split(r"\s[-–—|·•]\s|:\s", kopf.titel)) if t]
    passend = [t for t in teile if re.sub(r"\W", "", r.casefold()) in re.sub(r"\W", "", t.casefold())]
    name = min(passend, key=len) if passend else teile[0] if len(teile) == 1 and not woanders else r
    return name if len(name) <= 30 else r


def zusammen(basis, adresse):
    try:
        return urllib.parse.urljoin(basis, adresse.strip())
    except ValueError:
        return ""


def erkunde(text, abruf=None):
    """Sieht sich die Seite an: {adresse, name, bilder: [Adressen, das beste zuerst], da}. Antwortet sie nicht, gibt es sie trotzdem."""
    abruf = abruf or holen.abruf
    adresse = pruefe(text)
    wege = [adresse]
    if "://" not in text and holen.daheim(urllib.parse.urlsplit(adresse).hostname):     # im Heimnetz ist https nicht selbstverständlich
        wege.append("http" + adresse[5:])
    for a in wege:
        try:
            daten, ende = abruf(a, KOPF, frist=10)
            break
        except holen.Fehler:
            pass
    else:
        return {"adresse": adresse, "name": rechner(adresse), "bilder": [], "da": False}
    alt, neu, woanders = urllib.parse.urlsplit(a), urllib.parse.urlsplit(ende), True
    # Führt die Seite nur von beispiel.de nach www.beispiel.de, gilt gleich das Ziel. Andere Umwege, etwa zur Anmeldung, bleiben Sache der Seite.
    if (alt.path or "/", alt.query) == (neu.path or "/", neu.query) and (alt.hostname or "").removeprefix("www.") == (neu.hostname or "").removeprefix("www."):
        a = urllib.parse.urlunsplit((neu.scheme, neu.netloc, neu.path or "/", neu.query, alt.fragment))
        woanders = False
    k = Kopfleser()
    kopf = daten[:600_000]
    zeichen = re.search(rb"charset=[\"']?([\w-]+)", kopf[:4096], re.I)
    try:
        k.feed(kopf.decode(zeichen[1].decode() if zeichen else "utf-8", "replace"))
    except LookupError:
        k.feed(kopf.decode("utf-8", "replace"))
    basis = zusammen(ende, k.basis) or ende
    bilder = [(g, zusammen(basis, b)) for g, b in k.bilder]
    if k.manifest and max((g for g, _ in bilder), default=0) < 128:
        bilder += aus_manifest(zusammen(basis, k.manifest), abruf)
    bilder.sort(key=lambda b: -b[0])
    alle = dict.fromkeys([b for _, b in bilder] + [zusammen(ende, "/favicon.ico")])
    return {"adresse": pruefe(a), "name": kurzer_name(k, a, woanders), "bilder": [b for b in alle if re.match(r"https?://|data:image/", b, re.I)], "da": True}


def aus_manifest(adresse, abruf):
    try:
        m = json.loads(abruf(adresse, KOPF, frist=8)[0].decode("utf-8-sig", "replace"))
    except (holen.Fehler, ValueError, RecursionError):
        return []
    aus = []
    for i in m.get("icons") if isinstance(m, dict) and isinstance(m.get("icons"), list) else []:
        if isinstance(i, dict) and isinstance(i.get("src"), str) and "monochrome" not in str(i.get("purpose", "")):
            g = groesse(str(i.get("sizes", "")), i["src"], 48)
            aus.append((g - 1 if str(i.get("purpose", "any")) == "maskable" else g, zusammen(adresse, i["src"])))
    return aus


def bilddaten(adresse):
    if adresse.lower().startswith("data:"):
        kopf, _, rest = adresse.partition(",")
        roh = urllib.parse.unquote_to_bytes(rest)
        if kopf.lower().endswith(";base64"):
            import base64
            roh = base64.b64decode(roh + b"=" * (-len(roh) % 4))
        return roh
    return holen.abruf(adresse, KOPF, frist=8)[0]


# ------------------------------------------------------------ Seiten als Programme: Startmenü, Leiste, Suche
def ersatzbild(s):
    farbe = server.FARBEN[sum(s["id"].encode()) % len(server.FARBEN)]
    b = next((z for z in s["name"] if z.isalnum()), "W").upper()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><rect x="8" y="8" width="80" height="80" rx="18" fill="{farbe}"/>'
            f'<text x="48" y="65" text-anchor="middle" font-family="sans-serif" font-weight="bold" font-size="48" fill="#ffffff">{b}</text></svg>')


def starter(s, bildpfad):
    def text(t):
        return server.klar(t).replace("\\", "\\\\")
    return (f"[Desktop Entry]\nType=Application\nName={text(s['name'])}\nGenericName=Webseite\nComment=Webseite {text(urllib.parse.urlsplit(s['adresse']).hostname or '')}\n"
            f"Exec=/usr/bin/rastona webseite --oeffne {s['id']}\nIcon={text(str(bildpfad))}\nCategories=Network;\nKeywords=Webseite;Internet;\nOnlyShowIn=Rastona;\n"
            f"StartupWMClass={VORNE}{s['id']}\n" + ("" if s["getrennt"] else f"X-Rastona-Instanz={text(fensterinstanz(s['adresse']))}\n"))


def schreibe_starter():
    """Legt jede Seite als Programm an. Der Ordner gilt nur in Rastona-Sitzungen (siehe sitzung.py)."""
    o, b = design.ordner() / "daten/applications", design.ordner() / "webseiten"
    o.mkdir(parents=True, exist_ok=True)
    soll = set()
    for s in liste():
        p = ablage() / s["bild"]
        if not s["bild"] or not p.is_file():
            p = b / f"{s['id']}-{hashlib.sha256(s['name'].encode()).hexdigest()[:6]}.svg"
            design.schreibe(p, ersatzbild(s))
        design.schreibe(o / f"{VORNE}{s['id']}.desktop", starter(s, p))
        soll |= {p, o / f"{VORNE}{s['id']}.desktop"}
    for alt in [*o.glob(VORNE + "*.desktop"), *b.glob("*.svg")]:
        if alt not in soll:
            alt.unlink(missing_ok=True)


def raeume_bilder():
    """Bilder, die zu keiner Seite mehr gehören. Rastona hat sie selbst erzeugt."""
    behalten = {s["bild"] for s in liste()}
    for p in ablage().glob("*.png"):
        if p.name not in behalten and BILDNAME.fullmatch(p.name):
            p.unlink(missing_ok=True)


# ------------------------------------------------------------ Mit Fenster
def male(roh):
    """Macht aus den Bilddaten einer Seite ein Symbol von 192 Punkten; None, wenn sie kein lesbares Bild sind."""
    from PyQt6.QtCore import QRectF, QSize, Qt
    from PyQt6.QtGui import QColor, QImage, QImageReader, QPainter, QPainterPath
    G = 192
    with tempfile.NamedTemporaryFile() as t:        # über eine Datei: siehe CLAUDE.md zu QBuffer
        t.write(roh)
        t.flush()
        leser = QImageReader(t.name)
        leser.setDecideFormatFromContent(True)
        if bytes(leser.format()) in (b"svg", b"svgz"):
            leser.setScaledSize(leser.size().scaled(QSize(G, G), Qt.AspectRatioMode.KeepAspectRatio) if leser.size().isValid() else QSize(G, G))
        bestes = QImage()
        for i in range(max(1, min(leser.imageCount(), 20))):        # .ico enthält mehrere Größen
            if i and not leser.jumpToImage(i):
                break
            b = leser.read()
            if b.width() > bestes.width():
                bestes = b
    if bestes.isNull() or min(bestes.width(), bestes.height()) < 8:
        return None
    b = bestes.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    aus = QImage(G, G, QImage.Format.Format_ARGB32_Premultiplied)
    aus.fill(Qt.GlobalColor.transparent)
    p = QPainter(aus)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    klein = max(b.width(), b.height()) < 64
    ecken = [(1, 1), (b.width() - 2, 1), (1, b.height() - 2), (b.width() - 2, b.height() - 2)]
    voll = all(b.pixelColor(x, y).alpha() > 250 for x, y in ecken)
    if klein or voll:       # ganz gefüllte Bilder bekommen runde Ecken, winzige einen weißen Grund statt grober Klötze
        form = QPainterPath()
        form.addRoundedRect(QRectF(8, 8, G - 16, G - 16), 34, 34)
        if klein:
            p.fillPath(form, QColor("#ffffff"))
        p.setClipPath(form)
    feld = 96 if klein else G - 16 if voll else G
    b = b.scaled(feld, feld, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p.drawImage((G - b.width()) // 2, (G - b.height()) // 2, b)
    p.end()
    return aus


def helfer_klasse():
    from PyQt6.QtCore import QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
    from PyQt6.QtGui import QGuiApplication

    from . import dateiverwalter, skins

    class Helfer(QObject):
        """Die Schritte: start, suche, frage, fertig, weg."""
        geaendert = pyqtSignal()
        schluss = pyqtSignal()
        _ruf = pyqtSignal(object)

        def __init__(self, adresse="", aendern=""):
            super().__init__()
            self._ruf.connect(lambda f: f())
            self.schrift = design.schriftart()
            self.farben_ = self.lies_skin()
            self.browser_ = browser()
            self.lauf, self.bild = 0, None
            self.werte_ = {"stand": "start", "id": "", "adresse": "", "name": "", "bild": "", "browser": "", "getrennt": False, "da": True, "zeile": "", "ohne": not self.browser_}
            if s := finde(aendern) if aendern else None:
                self.zeige(s)
            elif adresse:
                self.setze(adresse=adresse)
                self.suche(adresse)
            else:
                t = QGuiApplication.clipboard().text()[:2000].strip()
                if re.match(r"https?://", t, re.I) and ist_adresse(t):
                    self.setze(adresse=t)

        def setze(self, **neu):
            self.werte_ = {**self.werte_, **neu}
            self.geaendert.emit()

        def lies_skin(self):
            e = einstellungen.Einstellungen()
            alle = skins.alle_skins()
            grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
            try:
                s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
            except (ValueError, TypeError, KeyError):
                s = skins.fertig(grund, {}, skins.stark(e))
            self.bastler = e["system"].get("rastona.erweitert") is True
            f = dateiverwalter.farben(s)
            return {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": s["werte"]["tempo"], "schrift": self.schrift, "ordner": f["akzent"]}

        farben = pyqtProperty("QVariant", lambda s: s.farben_, constant=True)
        w = pyqtProperty("QVariant", lambda s: s.werte_, notify=geaendert)
        erweitert = pyqtProperty(bool, lambda s: s.bastler, constant=True)
        vorschlaege = pyqtProperty(str, lambda s: (DATEN / "webseiten.json").read_text("utf-8"), constant=True)

        @pyqtProperty(str, constant=True)
        def alleBrowser(self):
            return json.dumps([{k: b[k] for k in ("id", "name", "art")} for b in self.browser_])

        @pyqtProperty("QVariant", notify=geaendert)
        def seiten(self):
            return [{"id": s["id"], "name": s["name"], "wo": urllib.parse.urlsplit(s["adresse"]).hostname, "bild": self.symbol(s)} for s in liste()]

        @staticmethod
        def symbol(s):
            p = ablage() / s["bild"]
            if not s["bild"] or not p.is_file():
                p = next((design.ordner() / "webseiten").glob(f"{s['id']}-??????.svg"), None)
            return QUrl.fromLocalFile(str(p)).toString() if p else ""

        # ---- Anlegen
        @pyqtSlot(str)
        def suche(self, text):
            try:
                pruefe(text)
            except ValueError as f:
                self.setze(stand="start", adresse=text, zeile=str(f))
                return
            self.lauf += 1
            nr, self.bild = self.lauf, None
            self.setze(stand="suche", adresse=text, zeile="", id="", bild="", browser="", getrennt=False)

            def arbeit():
                try:
                    e = erkunde(text)
                except ValueError as f:
                    self._ruf.emit(lambda t=str(f): nr == self.lauf and self.setze(stand="start", zeile=t))
                    return
                bild = self.hole_bild(e["bilder"])

                def da():
                    if nr == self.lauf:
                        self.nimm_bild(bild)
                        doppelt = next((s["name"] for s in liste() if s["adresse"] == e["adresse"]), "")
                        self.setze(stand="frage", adresse=e["adresse"], name=e["name"], da=e["da"], getrennt=bool(doppelt),
                                   zeile=f"„{doppelt}“ gibt es schon. Legst du die Seite noch einmal an, hat sie ihre eigene Anmeldung, zum Beispiel für ein zweites Konto." if doppelt else "")
                self._ruf.emit(da)
            threading.Thread(target=arbeit, daemon=True).start()

        @staticmethod
        def hole_bild(adressen):
            for a in adressen[:5]:
                try:
                    if b := male(bilddaten(a)):
                        return b
                except (holen.Fehler, ValueError, OSError):
                    pass
            return None

        def nimm_bild(self, bild):
            """Zeigt ein neues Bild. In die Ablage kommt es erst beim Anlegen."""
            self.bild = bild
            if bild is not None:
                self.vorschau = getattr(self, "vorschau", None) or tempfile.TemporaryDirectory(prefix="rastona-web-")
                self.nummer = getattr(self, "nummer", 0) + 1        # neuer Name, sonst zeigt die Oberfläche das alte Bild
                p = Path(self.vorschau.name) / f"{self.nummer}.png"
                bild.save(str(p))
                self.setze(bild=QUrl.fromLocalFile(str(p)).toString())

        @pyqtSlot()
        def waehleBild(self):
            def arbeit():
                o = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or str(Path.home())
                try:
                    r = subprocess.run(["zenity", "--file-selection", "--title=Bild aussuchen", f"--filename={o}/", "--file-filter=Bilder | *.png *.jpg *.jpeg *.svg *.ico *.webp"],
                                       capture_output=True, text=True)
                    p = r.stdout.rstrip("\n")
                    if r.returncode or not p:
                        return
                    b = male(Path(p).read_bytes())
                except OSError:
                    b = None
                self._ruf.emit(lambda: self.nimm_bild(b) if b else self.setze(zeile="Dieses Bild kann Rastona nicht anzeigen."))
            threading.Thread(target=arbeit, daemon=True).start()

        @pyqtSlot(str, str, str, bool, bool)
        def lege_an(self, name, adresse, browser_, getrennt, leiste):
            neu, alt = not self.werte_["id"], finde(self.werte_["id"]) if self.werte_["id"] else None
            datei = alt["bild"] if alt else ""
            try:
                pruefe(adresse)
                if self.bild is not None:
                    ablage().mkdir(parents=True, exist_ok=True)
                    datei = f"{server.kennung(name)}-{os.urandom(4).hex()}.png"
                    if not self.bild.save(str(ablage() / datei)):
                        raise OSError(0, "Das Bild ließ sich nicht speichern")
                id = merke(name, adresse, datei, browser_, getrennt, self.werte_["id"])
                raeume_bilder()
            except ValueError as f:
                self.setze(zeile=str(f))
                return
            except OSError as f:
                self.setze(zeile=f"Das hat nicht geklappt: {f.strerror}")
                return
            if leiste and neu:
                hefte(id, True)
            self.setze(stand="fertig", id=id, neu=neu, leiste=leiste and neu, name=finde(id)["name"], zeile="")

        # ---- Vorhandene Seiten
        def zeige(self, s):
            self.bild = None
            self.setze(stand="frage", id=s["id"], adresse=s["adresse"], name=s["name"], bild=self.symbol(s), browser=s["browser"], getrennt=s["getrennt"], da=True, zeile="")

        @pyqtSlot(str)
        def aendere(self, id):
            if s := finde(id):
                self.zeige(s)

        @pyqtSlot(str)
        def frageWeg(self, id):
            if s := finde(id):
                self.setze(stand="weg", id=id, name=s["name"], bild=self.symbol(s), profil=bool(profile(id)), zeile="")

        @pyqtSlot()
        def entferne(self):
            id = self.werte_["id"]
            hefte(id, False)
            try:
                gut = entferne(id)
                raeume_bilder()
            except OSError as f:
                self.setze(zeile=f"Das hat nicht geklappt: {f.strerror}")
                return
            self.setze(stand="start", id="", adresse="", zeile="" if gut else "Die Seite ist weg. Ihre gespeicherte Anmeldung ließ sich nicht in den Papierkorb legen.")

        @pyqtSlot()
        def zurueck(self):
            self.lauf += 1
            self.setze(stand="start", id="", zeile="")

        @pyqtSlot(str)
        def oeffne(self, id):
            try:
                oeffne(id)
                self.schluss.emit()
            except ValueError as f:
                self.setze(zeile=str(f))
    return Helfer


def hefte(id, an):
    """Sagt der Oberfläche, dass die Seite in die Leiste soll oder aus Leiste und Kacheln verschwindet."""
    from .__main__ import rufe
    if rufe("Tue", f"web{'an' if an else 'ab'}-{id}") is None:       # Rastona läuft gerade nicht
        e, k = einstellungen.Einstellungen(), VORNE + id
        for wo in ("leiste", "kacheln"):
            if e[wo] is not None:
                e[wo] = [x for x in e[wo] if x != k] + ([k] if an and wo == "leiste" else [])
        e.speichern()


def main(a):
    if a[:1] == ["--oeffne"] and len(a) == 2:
        try:
            oeffne(a[1])
            return 0
        except ValueError as f:
            print(f, file=sys.stderr)
            melde(str(f))
            return 1
    aendern = a[1] if a[:1] == ["--aendern"] and len(a) == 2 else ""
    adresse = "" if aendern else next((x for x in a if not x.startswith("--")), "")
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-webseiten"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-webseiten")
    app.setDesktopFileName("rastona-webseiten")
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-webseiten.svg"), Path(__file__).parent.parent / "paket/rastona-webseiten.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    h = helfer_klasse()(adresse, aendern)
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    h.schluss.connect(app.quit)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/webseiten/Webseiten.qml")))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    del maschine        # vor dem Helfer, auf den die Oberfläche zugreift
    return code


def melde(text):
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", ("Rastona", 0, "rastona-webseiten", "Webseite", text, [], {}, -1)), None, Gio.DBusCallFlags.NONE, 3000)
    except GLib.Error:
        pass
