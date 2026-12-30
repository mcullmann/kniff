"""Was braucht am meisten Speicherplatz, Arbeitsspeicher und Prozessor? Messen und als Kacheln anordnen, ohne Oberfläche.

Größen von Dateien sind der belegte Platz (wie bei `du`), nicht ihre Länge. Verweisen wird nicht gefolgt, harte Verknüpfungen
zählen einmal, andere Laufwerke gar nicht. Gelesen werden nur Namen und Angaben, nie der Inhalt von Dateien.
"""
import heapq
import mimetypes
import os
import re
import time
from pathlib import Path


# ------------------------------------------------------------ Kacheln
def kacheln(werte, x, y, b, h):
    """Teilt ein Rechteck so auf, dass jede Fläche ihrem Wert entspricht und möglichst quadratisch ist (squarified treemap).

    werte: absteigend geordnet, alle größer als 0. Gibt je Wert (x, y, Breite, Höhe) zurück.
    """
    aus, summe, i = [], sum(werte), 0
    if not summe or b <= 0 or h <= 0:
        return [(x, y, 0, 0)] * len(werte)
    mass = b * h / summe
    while i < len(werte):
        kurz = min(b, h)
        reihe, flaeche, bestes = 0, 0, float("inf")
        while i + reihe < len(werte):       # die Reihe wächst, solange ihre schmalste Kachel dadurch besser wird
            neu = flaeche + werte[i + reihe] * mass
            dick = neu / kurz
            schlecht = max(max(dick * dick / (w * mass), w * mass / (dick * dick)) for w in (werte[i], werte[i + reihe]))
            if reihe and schlecht > bestes:
                break
            reihe, flaeche, bestes = reihe + 1, neu, schlecht
        dick = flaeche / kurz
        platz = y if b >= h else x
        for w in werte[i:i + reihe]:
            lang = w * mass / dick
            aus.append((x, platz, dick, lang) if b >= h else (platz, y, lang, dick))
            platz += lang
        if b >= h:
            x, b = x + dick, max(b - dick, 1e-9)
        else:
            y, h = y + dick, max(h - dick, 1e-9)
        i += reihe
    return aus


def ruhig_geordnet(neu, vorher, spiel=1.2):
    """Ordnet {Schlüssel: Wert} absteigend, behält aber die alte Folge, solange sich zwei Nachbarn kaum unterscheiden."""
    folge = [k for k in vorher if k in neu]
    folge += sorted((k for k in neu if k not in set(folge)), key=lambda k: -neu[k])
    for i in range(1, len(folge)):
        j = i
        while j and neu[folge[j]] > neu[folge[j - 1]] * spiel:
            folge[j - 1], folge[j] = folge[j], folge[j - 1]
            j -= 1
    return folge


# ------------------------------------------------------------ Festplatte
ARTEN = ("sonst", "bild", "film", "musik", "dokument", "archiv", "code", "programm")
_ENDUNGEN = {**dict.fromkeys(("zip", "gz", "xz", "bz2", "zst", "7z", "rar", "tar", "tgz", "deb", "rpm", "iso", "img", "qcow2", "vdi", "vmdk", "pack", "jar", "whl", "crate"), "archiv"),
             **dict.fromkeys(("py", "js", "ts", "c", "h", "cpp", "rs", "go", "java", "json", "xml", "html", "css", "qml", "sh", "php", "map", "sqlite", "db"), "code"),
             **dict.fromkeys(("so", "a", "o", "bin", "exe", "dll", "appimage", "msi", "rlib", "pyc", "snap", "flatpak"), "programm"),
             **dict.fromkeys(("pdf", "doc", "docx", "odt", "ods", "odp", "xls", "xlsx", "ppt", "pptx", "epub", "txt", "md"), "dokument"),
             **dict.fromkeys(("mkv", "mp4", "webm", "avi", "mov", "m4v", "ts"), "film"), **dict.fromkeys(("heic", "avif", "cr2", "cr3", "nef", "arw", "dng", "xcf", "psd"), "bild"),
             **dict.fromkeys(("flac", "opus", "m4a"), "musik")}
SCHNAPPSCHUESSE = (".snapshots", "timeshift-btrfs")     # Sicherungen auf Btrfs teilen sich den Platz mit den Originalen
GRUENDE = {"korb": "Liegt im Papierkorb. Der Platz wird erst frei, wenn du ihn leerst.",
           "zwischen": "Zwischenspeicher. Programme legen ihn bei Bedarf neu an.",
           "bausteine": "Bausteine fürs Programmieren. Sie lassen sich wieder herunterladen oder neu bauen."}


VERSTAENDLICH = {".cache": "Zwischenspeicher", ".config": "Einstellungen", ".local": "Programmdaten", ".local/share": "Daten der Programme", ".local/state": "Merkzettel der Programme", ".local/share/Trash": "Papierkorb", ".var": "Flatpak-Programme"}


def art_von(name):
    e = name.rsplit(".", 1)[-1].lower() if "." in name[1:] else ""
    if e not in _ENDUNGEN:
        haupt = (mimetypes.types_map.get("." + e) or "").split("/")[0]
        _ENDUNGEN[e] = {"image": "bild", "video": "film", "audio": "musik", "text": "code"}.get(haupt, "sonst")
        if len(_ENDUNGEN) > 5000:       # manche Programme hängen fortlaufende Nummern an
            _ENDUNGEN.pop(e)
            return "sonst"
    return _ENDUNGEN[e]


class Knoten:
    __slots__ = ("name", "eltern", "groesse", "laenge", "anzahl", "zeit", "art", "ordner", "kinder", "rest", "grund", "nr", "zu", "ausweis")

    def __init__(self, name, eltern=None, ordner=False, groesse=0, laenge=0, zeit=0, art="sonst"):
        self.name, self.eltern, self.ordner, self.groesse, self.laenge, self.zeit, self.art = name, eltern, ordner, groesse, laenge, zeit, art
        self.anzahl = 0 if ordner else 1    # Dateien darin
        self.kinder = []
        self.rest = [0, 0, 0]               # Platz, Länge und Zahl der kleinen Dinge, die keine eigene Kachel lohnen
        self.grund = ""                     # warum das meist entbehrlich ist, siehe GRUENDE
        self.nr = 0
        self.zu = False                     # durfte nicht gelesen werden
        self.ausweis = None                 # Laufwerk und Nummer darauf: Ist es beim Wegwerfen noch dasselbe?

    def pfad(self):
        teile, k = [], self
        while k:
            teile.append(k.name)
            k = k.eltern
        return os.path.join(*reversed(teile))

    def wert(self, was="groesse"):
        return getattr(self, was)

    def zaehle(self, groesse, laenge, anzahl):
        k = self
        while k:
            k.groesse += groesse
            k.laenge += laenge
            k.anzahl += anzahl
            k = k.eltern


def einhaengungen(text=None):
    """Einhängepunkt -> (Gerät, Ordner auf diesem Gerät)"""
    if text is None:
        try:
            text = Path("/proc/self/mountinfo").read_text("utf-8", "surrogateescape")
        except OSError:
            return {}
    aus = {}
    for z in text.splitlines():
        t = z.split(" ")
        if len(t) > 5:
            wurzel, ort = (re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), x) for x in t[3:5])
            aus[ort] = (t[2], wurzel)
    return aus


def heimat(ort, punkte):
    """Der Einhängepunkt, unter dem ein Ordner liegt."""
    while ort not in punkte and ort != "/":
        ort = os.path.dirname(ort)
    return ort


def fremd(pfad, start, punkte):
    """Gehört dieser Einhängepunkt nicht zum selben Laufwerk, oder zeigt er etwas, das schon an anderer Stelle zählt?"""
    if pfad not in punkte or start not in punkte:
        return pfad in punkte
    (geraet, ordner), (hier, wurzel) = punkte[pfad], punkte[start]
    if geraet != hier:
        return True
    if ordner == wurzel:
        return True
    if wurzel == "/" or ordner.startswith(wurzel + "/"):    # derselbe Ordner liegt auch unter dem Start
        return os.path.normpath(os.path.join(start, os.path.relpath(ordner, wurzel))) != pfad
    return False                                            # Btrfs: ein eigener Bereich auf demselben Laufwerk, etwa /home


def entbehrlich(name, eltern, pfad, heim):
    """Schlüssel aus GRUENDE für Ordner, die sich meist gefahrlos leeren lassen; nur im eigenen Bereich."""
    if MUELL.match(name):
        return "korb"
    if not pfad.startswith(heim + "/"):
        return ""
    if pfad == heim + "/.local/share/Trash":
        return "korb"
    if name in ("node_modules", "__pycache__") or name == "registry" and eltern == ".cargo" or pfad in (heim + "/.npm", heim + "/.gradle/caches", heim + "/.m2/repository"):
        return "bausteine"
    if eltern == ".cache" or name in ("Cache", "CacheStorage", "Code Cache", "GPUCache", "CachedData"):
        return "zwischen"
    return ""


class Messung:
    """Misst einen Ordner. Während lies() in einem Hintergrundfaden läuft, darf die Oberfläche den Baum schon lesen."""

    def __init__(self, ort, heim=None):
        self.ort = os.path.abspath(ort)
        self.heim = os.path.abspath(heim or Path.home())
        self.wurzel = Knoten(self.ort, ordner=True)
        self.jetzt = self.ort
        self.halt = self.fertig = False
        self.gesperrt = 0
        self.funde, self.grosse = [], []        # Entbehrliches; die größten Dateien
        self.schritte = 0
        self.geraete = {}                       # jede Laufwerksnummer nur einmal im Speicher

    def lies(self):
        punkte = einhaengungen()
        start = heimat(self.ort, punkte)
        gesehen = set()                 # harte Verknüpfungen
        stapel = [(self.wurzel, self.ort, None, {})]
        while stapel and not self.halt:
            knoten, pfad, offen, arten = stapel[-1]
            if offen is None:
                self.jetzt = pfad
                offen = self.ordner(knoten, pfad, arten, gesehen, start, punkte)
                stapel[-1] = (knoten, pfad, offen, arten)
            if offen:
                k = offen.pop()
                stapel.append((k, os.path.join(pfad, k.name), None, {}))
                continue
            stapel.pop()
            self.schliesse(knoten, pfad, arten)
            if stapel:
                oben = stapel[-1][3]
                for a, n in arten.items():
                    oben[a] = oben.get(a, 0) + n
                stapel[-1][0].zeit = max(stapel[-1][0].zeit, knoten.zeit)
        self.fertig = not self.halt
        return self

    def ordner(self, knoten, pfad, arten, gesehen, start, punkte):
        """Liest einen Ordner und gibt die Ordner darin zurück."""
        unter, summe, laenge, zahl, geraete = [], 0, 0, 0, self.geraete
        try:
            with os.scandir(pfad) as eintraege:
                for e in eintraege:
                    try:
                        s = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            p = os.path.join(pfad, e.name)
                            if p in punkte and fremd(p, start, punkte) or e.name in SCHNAPPSCHUESSE:
                                continue
                            k = Knoten(e.name, knoten, True, s.st_blocks * 512, 0, 0)
                            k.ausweis = (geraete.setdefault(s.st_dev, s.st_dev), s.st_ino)
                            k.grund = "" if knoten.grund else entbehrlich(e.name, os.path.basename(pfad), p, self.heim)
                            unter.append(k)
                            summe += k.groesse
                            continue
                    except OSError:
                        continue
                    platz = s.st_blocks * 512
                    if s.st_nlink > 1:
                        if (s.st_dev, s.st_ino) in gesehen:
                            continue
                        gesehen.add((s.st_dev, s.st_ino))
                    a = art_von(e.name)
                    arten[a] = arten.get(a, 0) + platz
                    k = Knoten(e.name, knoten, False, platz, s.st_size, s.st_mtime, a)
                    k.ausweis = (geraete.setdefault(s.st_dev, s.st_dev), s.st_ino)
                    knoten.kinder.append(k)
                    knoten.zeit = max(knoten.zeit, s.st_mtime)
                    if platz >= 50_000_000:
                        heapq.heappush(self.grosse, (platz, id(k), k))
                        if len(self.grosse) > 60:
                            heapq.heappop(self.grosse)
                    summe, laenge, zahl = summe + platz, laenge + s.st_size, zahl + 1
        except (FileNotFoundError, NotADirectoryError):     # inzwischen gelöscht oder weggeworfen
            pass
        except OSError:
            knoten.zu = True
            self.gesperrt += 1
        knoten.kinder += unter
        knoten.zaehle(summe, laenge, zahl)
        return list(unter)

    def schliesse(self, knoten, pfad, arten):
        """Ein Ordner ist fertig gemessen: Winziges zusammenfassen, damit der Baum in den Speicher passt."""
        knoten.art = max(arten, key=arten.get) if arten else "sonst"
        if knoten.grund and knoten.groesse >= 5_000_000:
            self.funde.append(knoten)
        grenze = knoten.groesse / 2000
        ganz = knoten.eltern and knoten.groesse < 1_000_000     # so kleine Ordner bekommen keine Kacheln im Inneren
        if ganz or any(k.groesse < grenze for k in knoten.kinder):
            bleibt = []
            for k in knoten.kinder:
                if k.groesse >= grenze and not ganz:
                    bleibt.append(k)
                else:
                    knoten.rest[0] += k.groesse
                    knoten.rest[1] += k.laenge
                    knoten.rest[2] += k.anzahl
            knoten.kinder = bleibt

    def vorschlaege(self, zahl=8):
        """Was einen Blick wert ist: Entbehrliches und die größten Dateien, das Größte zuerst."""
        alle = [k for k in list(self.funde)] + [k for _, _, k in list(self.grosse) if not self.im_fund(k)]
        return heapq.nlargest(zahl, (k for k in alle if self.haengt(k)), key=lambda k: k.groesse)

    @staticmethod
    def im_fund(k):
        while k := k.eltern:
            if k.grund:
                return True
        return False

    def haengt(self, k):
        """Gehört der Knoten noch zum Baum, oder wurde er oder ein Ordner darüber weggeworfen?"""
        while k.eltern:
            if k.zu is None:
                return False
            k = k.eltern
        return k is self.wurzel

    @staticmethod
    def nimm_weg(k):
        k.zu = None
        k.eltern.kinder = [x for x in k.eltern.kinder if x is not k]
        k.eltern.zaehle(-k.groesse, -k.laenge, -k.anzahl)

    @staticmethod
    def lege_zurueck(k):
        k.zu = False
        k.eltern.kinder = k.eltern.kinder + [k]
        k.eltern.zaehle(k.groesse, k.laenge, k.anzahl)


MUELL = re.compile(r"\.Trash(-\d+)?$")      # so heißt der Papierkorb auf Datenträgern
ABLAGEN = (".config", ".local", ".local/share", ".local/state", ".local/bin", ".cache", ".mozilla", ".mozilla/firefox", ".thunderbird", ".var", ".var/app", "snap", ".config/rastona", ".config/dconf",
           ".bashrc", ".profile", ".bash_profile", ".zshrc", ".xprofile", ".xsessionrc", ".pam_environment")
SCHLUESSEL = (".ssh", ".gnupg", ".password-store", ".pki", ".local/share/keyrings", ".local/share/kwalletd", ".local/share/gnupg", ".local/share/pki")
SURFER = re.compile(r"(\.mozilla/|\.thunderbird/|\.config/(google-chrome|chromium|BraveSoftware|microsoft-edge|vivaldi|opera|Signal|Element)|\.var/app/[^/]*(firefox|chrom|brave|edge|vivaldi|opera|thunderbird|signal)|"
                    r"snap/(firefox|chromium|brave|thunderbird|opera))", re.I)
DATEN = re.compile(r"(\.config|\.local/share|\.var/app|snap)/.")


def ort_von(pfad):
    """Der wirkliche Ort: Verweise auf dem Weg dorthin sind aufgelöst, ein Verweis am Ende bleibt er selbst."""
    pfad = os.path.abspath(pfad)
    return os.path.join(os.path.realpath(os.path.dirname(pfad)), os.path.basename(pfad)) if pfad != "/" else pfad


def in_(pfad, ordner):
    return pfad == ordner or pfad.startswith(ordner.rstrip("/") + "/")


def gesperrt(pfad, ordner=(), heim=None, punkte=None):
    """Warum Rastona das nicht wegwirft, oder "" wenn es geht. ordner: die besonderen Ordner wie „Dokumente“."""
    heim = str(heim or Path.home())
    pfad = ort_von(pfad)
    punkte = einhaengungen() if punkte is None else punkte

    def orte(liste):        # der Eintrag selbst und, falls er ein Verweis ist, sein Ziel
        return {f(o) for o in liste for f in (ort_von, os.path.realpath)}
    if any(in_(h, pfad) for h in orte([heim])):
        return "Darin liegt dein persönlicher Ordner."
    if any(in_(p, pfad) for p in punkte):
        return "Das ist ein Laufwerk oder enthält eins."
    if any(MUELL.match(t) for t in pfad.split("/")) or any(in_(pfad, o) for o in orte([os.path.join(heim, ".local/share/Trash")])):
        return "Das liegt schon im Papierkorb. Leere ihn, dann wird der Platz frei."
    schluessel = orte(os.path.join(heim, a) for a in SCHLUESSEL)
    if any(in_(pfad, o) for o in schluessel):
        return "Das sind deine Schlüssel und Passwörter. Ohne sie kommst du an manches nicht mehr heran."
    besondere = orte(ordner)
    if pfad in besondere:
        return "Diesen Ordner braucht dein Rechner. Sieh lieber hinein."
    ablagen = orte(os.path.join(heim, a) for a in ABLAGEN)
    if pfad in ablagen:
        return "Darin merken sich Programme wichtige Dinge."
    if any(in_(o, pfad) for o in schluessel | besondere | ablagen):     # etwa der Ordner auf der Datenplatte, in dem „Dokumente“ wirklich liegt
        return "Darin liegen Ordner, die dein Rechner braucht. Sieh lieber hinein."
    if in_(pfad, os.path.realpath(heim)) or pfad.split("/")[1] in ("media", "mnt") or pfad.startswith("/run/media/"):
        return ""
    return "Das gehört zum System. Ohne diese Dateien startet dein Rechner vielleicht nicht mehr."


def warnung(pfad, heim=None):
    """Was mit verloren ginge, wenn hier ein Programm seine Daten ablegt; sonst ""."""
    pfad, heim = ort_von(pfad), os.path.realpath(heim or Path.home())
    innen = pfad[len(heim) + 1:] if pfad.startswith(heim + "/") else ""
    if SURFER.match(innen):
        return "Hier liegen Lesezeichen, Passwörter und Nachrichten von einem Programm. Wirfst du das weg, sind sie dort verschwunden."
    return "Hier merkt sich ein Programm deine Daten. Wirfst du das weg, fängt es von vorn an." if DATEN.match(innen) else ""


# ------------------------------------------------------------ Programme
_TAKT = os.sysconf("SC_CLK_TCK")
_SEITE = os.sysconf("SC_PAGE_SIZE")
DEUTER = re.compile(r"(python[\d.]*|node|nodejs|perl|ruby[\d.]*|gjs(-console)?|php[\d.]*|java|mono|bash|sh|dash|zsh|electron\d*)$")
HELFER = re.compile(r"(WebKit\w*Process|bwrap|xdg-dbus-proxy|\S*crash\S*handler|glycin-\S+)$")
# Ohne diese Vorgänge gäbe es keinen Bildschirm, keinen Ton oder keine Anmeldung.
SYSTEM = re.compile(r"(systemd\S*|\(sd-pam\)|init|dbus-\S+|Xorg|Xwayland|openbox|picom|xsettingsd|xss-lock|i3lock|pipewire\S*|wireplumber|pulseaudio|gvfs\S*|at-spi\S*|"
                    r"ibus-(daemon|x11|portal|dconf|memconf|ui-gtk3|extension-gtk3|engine-\S+)|fcitx5?|nm-applet|blueman-(applet|tray)|obexd|mpris-proxy|goa-\S+|evolution-(source-registry|addressbook-factory|calendar-factory|alarm-notify)|"
                    r"dunst|Xsession|Xephyr|tracker-(miner|extract)\S*|localsearch\S*|gcr-\S+|"
                    # andere Oberflächen, falls „Fresser“ dort läuft
                    r"cinnamon(-session\S*|-launcher|-screensaver\S*|-killer-daemon)?|[cg]sd-\S+|gnome-(shell|session)\S*|mutter\S*|muffin|metacity|plasmashell|plasma_session|startplasma\S*|kwin\S*|ksmserver|kded\d|"
                    r"kglobalaccel\S*|xembedsniproxy|kwalletd\d|xfce4-(session|panel)|xfwm4|xfdesktop|xfsettingsd|mate-(session|panel|settings-daemon)|marco|lxqt-(session|panel)|lxsession|nemo-desktop|"
                    r"dconf-service|gnome-keyring\S*|ssh-agent|gpg-agent|xdg-\S*portal\S*|xdg-document-portal|xdg-permission-store|lxpolkit|\S*polkit\S*|lightdm(-session|-gtk-greeter)?|gdm\S*|sddm\S*|login|rastona)$")
KERN = "linux"
TEILE = ("dateien", "terminal", "windows", "fresser", "bemalen")       # eigene Fenster von Rastona, die einzeln zählen


def deute(comm, exe, argumente):
    """Welches Programm steckt hinter einem Vorgang? Bei Python, Node und anderen zählt das Skript, nicht der Deuter."""
    a = [x for x in argumente if x]
    if comm.lower().endswith(".exe") or a and a[0].lower().endswith(".exe"):        # Wine
        return re.split(r"[\\/]", a[0])[-1] if a and a[0].lower().endswith(".exe") else comm
    name = os.path.basename(exe.removesuffix(" (deleted)")) if exe else os.path.basename(a[0]) if a and a[0].startswith("/") and " " not in a[0] else comm
    if not DEUTER.match(name):
        return re.sub(r"([.-](bin|real|wrapped))$", "", name)
    for i, w in enumerate(a[1:], 1):
        if w in ("-m", "-jar") and i + 1 < len(a):
            return re.sub(r"\.jar$", "", os.path.basename(a[i + 1]))
        if w.endswith("/rastona/start.py") and i + 1 < len(a):
            teil = a[i + 2] if a[i + 1] == "rastona" and i + 2 < len(a) else ""
            return "rastona-" + teil if teil in TEILE else "rastona"
        if w in ("-c", "-e"):
            break
        if not w.startswith("-") and (w.startswith(("/", ".")) or "." in w or "/" in w):
            skript = re.sub(r"\.(py|js|mjs|pl|rb|sh)$", "", os.path.basename(w))
            return skript if skript not in ("main", "index", "cli", "app", "__main__", "server", "run", "start") else os.path.basename(os.path.dirname(os.path.abspath(w))) or skript
    return name


class Vorgaenge:
    """Fragt /proc ab und fasst Vorgänge zu Programmen zusammen. Prozessoranteile entstehen aus zwei Messungen."""

    def __init__(self, wurzel="/proc"):
        self.wurzel = wurzel
        self.ich = os.getuid()
        self.bekannt = {}       # Nummer -> gemerkte Angaben; gilt nur zusammen mit der Startzeit
        self.gesamt = 0
        self.zahlen = {}

    def _lies(self, *teile):
        with open(os.path.join(self.wurzel, *teile), "rb") as f:
            return f.read()

    def miss(self, genau=True):
        """Liste von Programmen, unsortiert. genau: gemeinsam genutzten Speicher anteilig zählen (PSS) statt grob abzuziehen."""
        zeiten = [int(x) for x in self._lies("stat").split(b"\n", 1)[0].split()[1:9]]
        gesamt = sum(zeiten)
        vergangen = gesamt - self.gesamt if self.gesamt else 0
        self.gesamt = gesamt
        neu = {}
        for p in os.listdir(self.wurzel):
            if not p.isdigit():
                continue
            try:
                roh = self._lies(p, "stat").decode("utf-8", "replace")
                w = roh[roh.rindex(")") + 2:].split()
                if w[0] in ("Z", "X", "x"):     # schon zu Ende, nur noch nicht abgeholt: belegt nichts
                    continue
                start, zeit = int(w[19]), int(w[11]) + int(w[12])
                v = self.bekannt.get(int(p))
                name = roh[roh.index("(") + 1:roh.rindex(")")]
                if v is None or v["start"] != start or v["comm"] != name:     # neu, oder ein exec hat ihn verwandelt
                    v = self._kennenlernen(int(p), name, start, int(w[1]))
                    v["last"] = 0.0
                elif vergangen > 0:
                    v["last"] = 100 * max(0, zeit - v["zeit"]) / vergangen
                v["zeit"], v["eltern"] = zeit, int(w[1])
                if not v["kern"]:
                    self._speicher(p, v, genau)
                neu[int(p)] = v
            except (OSError, ValueError, IndexError):       # inzwischen zu Ende
                continue
        self.bekannt = neu
        m = {k: int(v.split()[0]) * 1024 for k, v in (z.split(":", 1) for z in self._lies("meminfo").decode().splitlines() if ":" in z)}
        frei = m.get("MemAvailable", m.get("MemFree", 0))
        ruhe = zeiten[3] + zeiten[4]
        self.zahlen = {"ram": m.get("MemTotal", 0), "frei": frei, "last": round(100 * (1 - (ruhe - self.ruhe) / vergangen), 1) if vergangen > 0 else 0.0}
        self.ruhe = ruhe
        return self.programme()

    def _kennenlernen(self, nr, comm, start, eltern):
        p = str(nr)
        v = {"nr": nr, "start": start, "comm": comm, "kern": nr == 2 or eltern == 2, "ram": 0, "rss": -1, "eltern": eltern}
        v["meins"] = os.stat(os.path.join(self.wurzel, p)).st_uid == self.ich
        try:
            exe = os.readlink(os.path.join(self.wurzel, p, "exe"))
        except OSError:
            exe = ""
        try:
            argumente = self._lies(p, "cmdline").decode("utf-8", "replace").split("\0")
        except OSError:
            argumente = []
        v["programm"] = KERN if v["kern"] else deute(comm, exe, argumente)
        v["zeile"] = " ".join(argumente).strip()[:300]
        return v

    def _speicher(self, p, v, genau):
        t = self._lies(p, "statm").split()
        rss = int(t[1]) * _SEITE
        if abs(rss - v["rss"]) <= max(v["rss"], 0) * .02:       # kaum verändert: Die genaue Rechnung kostet Zeit
            return
        v["rss"], v["ram"] = rss, rss - int(t[2]) * _SEITE
        if genau and v["meins"]:
            try:
                m = re.search(rb"^Pss:\s+(\d+)", self._lies(p, "smaps_rollup"), re.M)
                if m:
                    v["ram"] = int(m[1]) * 1024
            except OSError:
                pass

    def zugehoerig(self, v):
        """Hilfsvorgänge zählen zu dem Programm, das sie gestartet hat."""
        for _ in range(20):
            oben = self.bekannt.get(v["eltern"])
            if not HELFER.match(v["programm"]) or not oben or oben["nr"] == 1:
                break
            v = oben
        return v["programm"]

    def programme(self):
        aus = {}
        for v in self.bekannt.values():
            k = self.zugehoerig(v)
            system = v["kern"] or not v["meins"] or bool(SYSTEM.match(k))
            g = aus.setdefault((k, system), {"id": k + ("|system" if system else ""), "programm": k, "system": system, "ram": 0, "last": 0.0, "teile": []})
            g["ram"] += v["ram"]
            g["last"] += v["last"]
            g["teile"].append({"nr": v["nr"], "start": v["start"], "ram": v["ram"], "last": v["last"], "zeile": v["zeile"] or v["comm"], "meins": v["meins"]})
        for g in aus.values():
            g["teile"].sort(key=lambda t: (-t["ram"], t["nr"]))
        return list(aus.values())

    ruhe = 0


def lebt(nr, start, wurzel="/proc"):
    """Läuft noch genau dieser Vorgang? Nummern werden wiederverwendet, die Startzeit gehört deshalb dazu."""
    try:
        with open(f"{wurzel}/{nr}/stat", "rb") as f:
            w = f.read().rsplit(b")", 1)[1].split()
        return int(w[19]) == start and w[0] != b"Z"
    except (OSError, ValueError, IndexError):
        return False


def benenner(alle, zuordnung):
    """Aus dem Namen eines Vorgangs den Namen und das Bild machen, die im Startmenü stehen."""
    gemerkt = {"rastona": ("Rastona", ""), KERN: ("Linux-Kern", "")}      # „rastona“ heißt auch der Befehl hinter jedem eigenen Programm

    def nenne(k):
        if k not in gemerkt:
            p = zuordnung.get(k.casefold()) or next((zuordnung[t] for t in (re.sub(r"[-_]?(stable|browser|esr|bin)$", "", k.casefold()), k.casefold() + "-stable") if t in zuordnung), None)
            i = alle.get(p)
            bild = i.get_icon() if i else None
            gemerkt[k] = (i.get_display_name() if i else k, bild.to_string() if bild else "")
        return gemerkt[k]
    return nenne


# ------------------------------------------------------------ für das Widget
def ueberblick(ort, zahl=12, sekunden=200):
    """Die größten Dinge in einem Ordner, für holen.py."""
    import threading
    try:
        os.nice(15)
    except OSError:
        pass
    m = Messung(ort)
    wecker = threading.Timer(sekunden, lambda: setattr(m, "halt", True))
    wecker.daemon = True
    wecker.start()
    m.lies()
    wecker.cancel()
    s = os.statvfs(m.ort)
    kinder = sorted(m.wurzel.kinder, key=lambda k: -k.groesse)
    rest = m.wurzel.groesse - sum(k.groesse for k in kinder[:zahl])
    return {"liste": [{"name": VERSTAENDLICH.get(os.path.relpath(k.pfad(), m.heim)) or zeigbar(k.name), "wert": k.groesse, "ordner": k.ordner} for k in kinder[:zahl] if k.groesse], "rest": rest, "summe": m.wurzel.groesse,
            "frei": s.f_bavail * s.f_frsize, "gemessen": int(time.time()), "ganz": m.fertig}


def zeigbar(name):
    """Namen dürfen auf Linux beliebige Bytes enthalten; was kein Text ist, wird zum Fragezeichen."""
    return name.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


