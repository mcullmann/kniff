"""Was sich von einer Windows-Platte mitnehmen lässt: Konten, Ordner und Dateien finden, messen und kopieren. Kommt ohne Oberfläche aus.

Die Platte wird nur gelesen. Verweise werden nie verfolgt, denn sie könnten aus der Platte hinausführen.
Im eigenen Ordner wird nichts ersetzt: Gleiches bleibt liegen, bei gleichem Namen mit anderem Inhalt entsteht „Bild (2).png“.
"""
import errno
import fcntl
import mmap
import os
import re
import secrets
import stat
import struct
import threading
import time
from pathlib import Path

from .dateiarbeit import teile

# Kennung, Name in der Oberfläche, Eintrag in der Registrierung, Ordnername, Namen innerhalb von OneDrive, Ordner in Linux (GLib.UserDirectory)
ORDNER = (
    ("schreibtisch", "Schreibtisch", "Desktop", "Desktop", ("Desktop",), "DESKTOP"),
    ("dokumente", "Dokumente", "Personal", "Documents", ("Dokumente", "Documents", "Documentos", "Documenti", "Dokumenty", "Belgeler"), "DOCUMENTS"),
    ("bilder", "Bilder", "My Pictures", "Pictures", ("Bilder", "Pictures", "Images", "Imágenes", "Immagini", "Obrazy", "Resimler"), "PICTURES"),
    ("musik", "Musik", "My Music", "Music", ("Musik", "Music", "Musique", "Música", "Musica", "Muzyka", "Müzik"), "MUSIC"),
    ("videos", "Videos", "My Video", "Videos", ("Videos",), "VIDEOS"),
    ("downloads", "Downloads", "{374DE290-123F-4565-9164-39C4925E467B}", "Downloads", (), "DOWNLOAD"),
)
KEINE_KONTEN = {"public", "default", "default user", "all users", "defaultuser0", "wdagutilityaccount"}
SYSTEMORDNER = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "$winreagent", "system volume information", "recovery", "users", "perflogs", "boot", "efi", "msocache",
                "documents and settings", "windows.old", "$windows.~bt", "$windows.~ws", "$sysreset", "config.msi", "onedrivetemp", "found.000", "swsetup"}
NEBENORDNER = {"appdata", "links", "searches", "favorites", "microsoftedgebackups", "intelgraphicsprofiles"}
KRAM = re.compile(r"desktop\.ini|thumbs\.db|ehthumbs(_vista)?\.db|\.ds_store|~\$.*|.*\.lnk", re.I)
SCHUBLADE = "Von Windows"
REPARSE_NUR_ONLINE = 0x1000 | 0x400000         # FILE_ATTRIBUTE_OFFLINE, FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
# Verzweigungen, die Windows selbst anlegt („Eigene Bilder“ in „Dokumente“, „Anwendungsdaten“ im Konto): Ihr Ziel kommt ohnehin mit oder gehört zum System.
GEWOHNT = re.compile(r"(^|.*/)Users/[^/]+/(Documents|Music|Pictures|Videos)/?", re.I)
GEWOHNT_IM_KONTO = re.compile(r"(^|.*/)Users/[^/]+/(AppData/(Local|Roaming)(/Microsoft/Windows/.+)?/?|Documents/?)", re.I)
GEWOHNT_AUF_PLATTE = re.compile(r"(^|.*/)(Users|ProgramData)/?", re.I)
ZWISCHENDATEI = ".rastona-umzug-"
WEG = (errno.ENOTCONN, errno.ENODEV, errno.ENXIO, errno.ESTALE, errno.ESHUTDOWN)


def lesbar(name):
    """Ein Dateiname für die Anzeige. Windows erlaubt Zeichen, die sich nicht darstellen lassen."""
    return "".join(z if z.isprintable() else "\ufffd" for z in os.fsencode(name).decode("utf-8", "replace"))


# ------------------------------------------------------------ Wege auf der Platte
def eintraege(ordner):
    try:
        with os.scandir(ordner) as e:
            return sorted(e, key=lambda x: x.name.casefold())
    except OSError:
        return []


def finde(ordner, *weg, art="ordner"):
    """Folgt den Namen Stück für Stück ohne Rücksicht auf Groß- und Kleinschreibung. Verweise zählen nicht."""
    ort = Path(ordner)
    for n, name in enumerate(weg):
        letzter = n == len(weg) - 1
        for e in eintraege(ort):
            if e.name.casefold() == name.casefold() and (e.is_file(follow_symlinks=False) if letzter and art == "datei" else e.is_dir(follow_symlinks=False)):
                ort = Path(e.path)
                break
        else:
            return None
    return ort


def nummer(pfad):
    s = os.stat(pfad, follow_symlinks=False)
    return s.st_dev, s.st_ino


# ------------------------------------------------------------ Registrierung (Dateien im Format „regf“)
class Registrierung:
    """Liest einzelne Werte aus einer Datei wie NTUSER.DAT. Jeder Zugriff prüft seine Grenzen: Die Datei kann beschädigt sein."""

    def __init__(self, pfad):
        with open(pfad, "rb") as d:
            if not 0x1000 < os.fstat(d.fileno()).st_size < 1 << 29:
                raise ValueError("Größe passt nicht")
            self.d = mmap.mmap(d.fileno(), 0, access=mmap.ACCESS_READ)
        if self.d[:4] != b"regf":
            raise ValueError("keine Registrierung")
        self.wurzel = self.zahl(0x24)

    def lies(self, ort, laenge):
        if ort < 0 or laenge < 0 or ort + laenge > len(self.d):
            raise ValueError("beschädigt")
        return self.d[ort:ort + laenge]

    def zahl(self, ort, form="<I"):
        return struct.unpack(form, self.lies(ort, struct.calcsize(form)))[0]

    def zelle(self, versatz, zeichen=b""):
        ort = 0x1000 + versatz + 4
        if zeichen and self.lies(ort, 2) != zeichen:
            raise ValueError("beschädigt")
        return ort

    @staticmethod
    def text(roh, kurz):
        return roh.decode("latin-1" if kurz else "utf-16-le", "replace")

    def kinder(self, liste, tief=0):
        ort = self.zelle(liste)
        art, zahl = self.lies(ort, 2), self.zahl(ort + 2, "<H")
        if art == b"ri" and tief < 2:
            for i in range(zahl):
                yield from self.kinder(self.zahl(ort + 4 + 4 * i), tief + 1)
        elif art in (b"lf", b"lh", b"li"):
            for i in range(zahl):
                yield self.zahl(ort + 4 + (4 if art == b"li" else 8) * i)

    def schluessel(self, weg):
        k = self.wurzel
        for name in weg.split("\\"):
            ort = self.zelle(k, b"nk")
            if not self.zahl(ort + 0x14):
                return None
            for kind in self.kinder(self.zahl(ort + 0x1C)):
                o = self.zelle(kind, b"nk")
                if self.text(self.lies(o + 0x4C, self.zahl(o + 0x48, "<H")), self.zahl(o + 2, "<H") & 0x20).casefold() == name.casefold():
                    k = kind
                    break
            else:
                return None
        return k

    def werte(self, weg):
        """{Name: Text} aller Textwerte eines Schlüssels"""
        k = self.schluessel(weg)
        if k is None:
            return {}
        ort = self.zelle(k, b"nk")
        zahl, aus = min(self.zahl(ort + 0x24), 4096), {}
        liste = self.zelle(self.zahl(ort + 0x28)) if zahl else 0
        for i in range(zahl):
            v = self.zelle(self.zahl(liste + 4 * i), b"vk")
            laenge, art = self.zahl(v + 4), self.zahl(v + 0xC)
            if art not in (1, 2) or laenge & 0x80000000 or laenge > 16344:      # REG_SZ, REG_EXPAND_SZ; kein Pfad ist länger
                continue
            name = self.text(self.lies(v + 0x14, self.zahl(v + 2, "<H")), self.zahl(v + 0x10, "<H") & 1)
            aus[name] = self.text(self.lies(self.zelle(self.zahl(v + 8)), laenge & ~1), False).split("\0")[0]
        return aus


def umgeleitet(konto):
    """Wohin Windows die Ordner dieses Kontos gelegt hat: {Eintrag: Pfad in Windows}. Leer, wenn es sich nicht lesen lässt."""
    d = finde(konto, "NTUSER.DAT", art="datei")
    try:
        return Registrierung(d).werte(r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") if d else {}
    except (OSError, ValueError, struct.error):
        return {}


def auf_platte(wurzel, konto, pfad):
    """Pfad in Windows -> (Ordner auf dieser Platte oder None, wo er sonst liegt oder leer)"""
    p = re.sub(r"^%USERPROFILE%", lambda _: "\\".join(("C:", *Path(konto).relative_to(wurzel).parts)), pfad.strip(), flags=re.I)
    p = re.sub(r"^%(SystemDrive|HOMEDRIVE)%", "C:", p, flags=re.I)
    if m := re.match(r"\\\\([^\\?.][^\\]*)\\", p):
        return None, f"auf dem Server {lesbar(m[1])}"
    m = re.fullmatch(r"([A-Za-z]):\\+(.+)", p)
    if not m:
        return None, ""
    if m[1].upper() != "C":
        return None, f"auf Laufwerk {m[1].upper()}"
    weg = [t for t in m[2].split("\\") if t]
    if not weg or any(t in (".", "..") for t in weg):
        return None, ""
    da = finde(wurzel, *weg)
    im_konto = len(weg) > 2 and weg[0].casefold() == "users" and (Path(konto) == Path(wurzel) or weg[1].casefold() == Path(konto).name.casefold())
    if da is None and im_konto:         # eine Kopie des Kontos ohne den Ordner „Users“ darüber
        da = finde(konto, *weg[2:])
    # Fehlt nur der gewohnte Ordner im Konto, gab es ihn nicht. Alles andere hat jemand bewusst verlegt.
    return da, "" if da or im_konto and len(weg) == 3 else f"an einer anderen Stelle: {lesbar(p)}"


# ------------------------------------------------------------ Konten und Auswahl
def ist_konto(ordner):
    return finde(ordner, "NTUSER.DAT", art="datei") is not None or sum(finde(ordner, o[3]) is not None for o in ORDNER) >= 2


def konten(wurzel):
    """Alle Konten auf dieser Platte: [{name, pfad, wurzel, alt}]. Es geht auch mit einer Kopie des Ordners „Users“ oder eines einzelnen Kontos."""
    wurzel = Path(wurzel)
    aus = []
    for basis, alt in ((wurzel, False), (finde(wurzel, "Windows.old"), True)):
        benutzer = basis and finde(basis, "Users")
        for e in eintraege(benutzer) if benutzer else ():
            if e.is_dir(follow_symlinks=False) and e.name.casefold() not in KEINE_KONTEN and ist_konto(e.path):
                aus.append({"name": lesbar(e.name), "pfad": e.path, "wurzel": str(basis), "alt": alt})
    if not aus and ist_konto(wurzel):
        aus.append({"name": lesbar(wurzel.name), "pfad": str(wurzel), "wurzel": str(wurzel), "alt": False})
    if not aus:
        aus = [{"name": lesbar(e.name), "pfad": e.path, "wurzel": str(wurzel), "alt": False} for e in eintraege(wurzel)
               if e.is_dir(follow_symlinks=False) and e.name.casefold() not in KEINE_KONTEN and finde(e.path, "NTUSER.DAT", art="datei")]
    return aus


def leer(ordner):
    return not any(e.name.casefold() != "desktop.ini" for e in eintraege(ordner))


def auswahl(konto, ziele, eigener=False):
    """Was sich aus einem Konto mitnehmen lässt.

    ziele: {Kennung aus ORDNER: Ordner in Linux, "heim": persönlicher Ordner}; eigener: alles in „Von Windows“ statt in die gewohnten Ordner.
    Gibt ([{id, name, ziel, quellen, an, bastler, nur}], [{name, wo, pfad}]) zurück; das zweite liegt woanders und kommt nicht mit. nur = einzelne Dateien statt des ganzen Ordners.
    """
    wurzel, ort = Path(konto["wurzel"]), Path(konto["pfad"])
    lade = Path(ziele["heim"]) / SCHUBLADE
    eintrag, aus, fremd, vergeben = umgeleitet(ort), [], [], set()
    wolken = [Path(e.path) for e in eintraege(ort) if e.is_dir(follow_symlinks=False) and e.name.casefold().startswith("onedrive")]

    def dazu(id, name, ziel, quellen, an=True, bastler=False, nur=False):
        neu = []
        for q in quellen:
            try:
                n = nummer(q)
            except (OSError, TypeError):
                continue
            # Ein verbogener Eintrag darf nicht das ganze Konto oder die ganze Platte zum „Dokumente“-Ordner machen.
            if n in vergeben and not nur or not nur and (Path(q) == wurzel or Path(q) in ort.parents or Path(q) == ort) or leer(q):
                continue
            vergeben.add(n)
            neu.append(str(q))
        if neu:
            aus.append({"id": id, "name": name, "ziel": str(ziel), "quellen": neu, "an": an, "bastler": bastler, "nur": nur})

    for id, name, schluessel, ordner, wolkennamen, _ in ORDNER:
        quellen = [finde(ort, ordner)]
        if schluessel in eintrag:
            q, wo = auf_platte(wurzel, ort, eintrag[schluessel])
            quellen.append(q)
            if wo:
                fremd.append({"name": name, "wo": wo, "pfad": eintrag[schluessel]})
        quellen += [finde(w, n) for w in wolken for n in wolkennamen]
        dazu(id, name, lade / name if eigener else ziele[id], [q for q in quellen if q])
    for w in wolken:
        dazu("wolke:" + w.name, lesbar(w.name), lade / w.name, [w])
    bekannt = {o[3].casefold() for o in ORDNER} | {w.name.casefold() for w in wolken}
    for e in eintraege(ort):
        n = e.name.casefold()
        if e.is_dir(follow_symlinks=False) and n not in bekannt | NEBENORDNER:
            technik = n.startswith(".")
            deutsch = {"saved games": "Spielstände", "contacts": "Kontakte", "3d objects": "3D-Objekte"}.get(n)
            dazu("ordner:" + e.name, deutsch or lesbar(e.name), lade / (deutsch or e.name), [e.path], an=not technik, bastler=technik)
    einzeln = [e.path for e in eintraege(ort) if e.is_file(follow_symlinks=False) and not e.name.casefold().startswith("ntuser.") and not KRAM.fullmatch(e.name)]
    if einzeln:
        aus.append({"id": "einzeln", "name": "Einzelne Dateien im Konto", "ziel": str(lade), "quellen": einzeln, "an": True, "bastler": False, "nur": True})
    alle = finde(wurzel, "Users", "Public")
    if alle:
        dazu("alle", "Öffentliche Ordner", lade / "Öffentlich", [e.path for e in eintraege(alle) if e.is_dir(follow_symlinks=False) and e.name.casefold() not in ("desktop", "libraries", "accountpictures")])
    for name, weg in (("Thunderbird mit E-Mails", ("AppData", "Roaming", "Thunderbird")), ("Firefox mit Passwörtern", ("AppData", "Roaming", "Mozilla", "Firefox"))):
        q = finde(ort, *weg)
        if q:
            dazu("programm:" + name, name, lade / name, [q], an=False, bastler=True)
    fremd += [f for w in (ort, *wolken) for f in verlegt(w, GEWOHNT_IM_KONTO)]
    if ort != wurzel:
        aus += platteninhalt(wurzel, lade / "Laufwerk", bastler=True)
        fremd += verlegt(wurzel, GEWOHNT_AUF_PLATTE)
    return aus, fremd


def verlegt(ordner, gewohnt):
    """Verweise unmittelbar in diesem Ordner, die jemand selbst angelegt hat, etwa „Dokumente“ nach D:."""
    return [{"name": lesbar(e.name), "wo": f"an einer anderen Stelle: {lesbar_pfad(ziel)}" if (ziel := verweisziel(e.path)) else "an einer anderen Stelle", "pfad": e.path}
            for e in eintraege(ordner) if e.is_symlink() and verweis(e.path, gewohnt) == "verweis"]


def platteninhalt(wurzel, ziel, bastler=False):
    """Alle eigenen Ordner einer Platte ohne Windows, etwa „D:“."""
    aus = [{"id": "platte:" + e.name, "name": lesbar(e.name), "ziel": str(Path(ziel) / e.name), "quellen": [e.path], "an": not bastler, "bastler": bastler, "nur": False}
           for e in eintraege(wurzel) if e.is_dir(follow_symlinks=False) and e.name.casefold() not in SYSTEMORDNER and not e.name.startswith("$") and not leer(e.path)]
    lose = [e.path for e in eintraege(wurzel) if e.is_file(follow_symlinks=False) and e.name.casefold() not in ("pagefile.sys", "hiberfil.sys", "swapfile.sys", "bootmgr", "bootnxt", "bootsect.bak", "dumpstack.log", "dumpstack.log.tmp") and not KRAM.fullmatch(e.name)]
    if lose:
        aus.append({"id": "platte-einzeln", "name": "Einzelne Dateien", "ziel": str(ziel), "quellen": lose, "an": not bastler, "bastler": bastler, "nur": True})
    return aus


# ------------------------------------------------------------ Durchgehen und Messen
class Halt(Exception):
    pass


def nur_online(pfad):
    """OneDrive zeigt Dateien an, deren Inhalt nur im Internet liegt. Gelesen ergäben sie lauter Nullen."""
    for name, form in (("system.ntfs_attrib", "=I"), ("system.ntfs_attrib_be", ">I")):
        try:
            return bool(struct.unpack(form, os.getxattr(pfad, name, follow_symlinks=False))[0] & REPARSE_NUR_ONLINE)
        except (OSError, struct.error):
            pass
    return False


def verweisziel(pfad):
    try:
        return re.sub(r"^.*/\.NTFS-3G/(?=[A-Za-z]:)", "", os.readlink(pfad).replace("\\", "/"))        # so zeigt ntfs-3g andere Laufwerke
    except OSError:
        return ""


def verweis(pfad, gewohnt=GEWOHNT):
    """Warum dieser Verweis nicht mitkommt: wolke, unlesbar, verweis; leer, wenn Windows ihn selbst angelegt hat und nichts fehlt."""
    ziel = verweisziel(pfad)
    m = re.match(r"unsupported reparse (?:tag|point)(?: 0x([0-9a-f]+))?", ziel)
    if m:
        return "wolke" if m[1] and int(m[1], 16) & 0xFFFF0FFF == 0x9000001A else "unlesbar"
    return "" if gewohnt.fullmatch(ziel) else "verweis"


def gehe_durch(stueck, sperre, halt, kram=False):
    """Liefert (art, Pfad, Teilweg, stat) für alles, was mitkommt: ordner, datei; und mit Grund, was fehlt: wolke, unlesbar, verweis, kram, gewohnt.

    sperre: Nummern der Ordner, die ein eigener Punkt der Auswahl sind; sie kämen sonst doppelt.
    """
    if stueck["nur"]:
        for q in stueck["quellen"]:
            yield from pruefe_datei(q, os.path.basename(q))
        return
    offen = [(q, "") for q in reversed(stueck["quellen"])]
    while offen:
        if halt():
            raise Halt
        ordner, weg = offen.pop()
        try:
            with os.scandir(ordner) as e:
                inhalt = sorted(e, key=lambda x: x.name)
            s = os.stat(ordner, follow_symlinks=False)
        except OSError as f:
            if f.errno in WEG:
                raise
            yield "unlesbar", ordner, weg, None
            continue
        yield "ordner", ordner, weg, s
        for x in inhalt:
            if halt():
                raise Halt
            teil = os.path.join(weg, x.name)
            try:
                if x.is_symlink():
                    yield verweis(x.path) or "gewohnt", x.path, teil, None
                elif x.is_dir(follow_symlinks=False):
                    if nummer(x.path) not in sperre and x.name.casefold() not in ("$recycle.bin", "system volume information"):
                        offen.append((x.path, teil))
                elif KRAM.fullmatch(x.name) and not kram:
                    yield "kram", x.path, teil, None
                else:
                    yield from pruefe_datei(x.path, teil)
            except OSError as f:
                if f.errno in WEG:
                    raise
                yield "unlesbar", x.path, teil, None


def pruefe_datei(pfad, weg):
    try:
        s = os.stat(pfad, follow_symlinks=False)
    except OSError as f:
        if f.errno in WEG:
            raise
        yield "unlesbar", pfad, weg, None
        return
    if stat.S_ISREG(s.st_mode):
        yield ("wolke" if nur_online(pfad) else "datei"), pfad, weg, s


def sperre(stuecke):
    aus = set()
    for s in stuecke:
        for q in s["quellen"]:
            try:
                aus.add(nummer(q))
            except OSError:
                pass
    return aus


def miss(stueck, gesperrt, halt=lambda: False, kram=False):
    """{bytes, dateien, wolke, unlesbar} eines Punktes der Auswahl"""
    aus = {"bytes": 0, "dateien": 0, "wolke": 0, "unlesbar": 0}
    for art, _, _, s in gehe_durch(stueck, gesperrt, halt, kram):
        if art == "datei":
            aus["bytes"] += s.st_size
            aus["dateien"] += 1
        elif art in aus:
            aus[art] += 1
    return aus


def vorhanden(ordner):
    """Der nächste Ordner nach oben, den es schon gibt; für die Frage nach dem freien Platz."""
    p = Path(ordner)
    while not p.is_dir() and p != p.parent:
        p = p.parent
    return p


def fehlender_platz(stuecke, groessen, reserve=1 << 30):
    """Wie viele Bytes am engsten Ziel fehlen; 0, wenn alles passt. Ein Gigabyte bleibt frei, damit Linux weiter arbeiten kann."""
    je = {}
    for s in stuecke:
        p = vorhanden(s["ziel"])
        g = je.setdefault(os.stat(p).st_dev, [p, 0])
        g[1] += groessen.get(s["id"], {}).get("bytes", 0)
    fehlt = 0
    for p, menge in je.values():
        v = os.statvfs(p)
        fehlt = max(fehlt, menge + reserve - v.f_bavail * v.f_frsize) if menge else fehlt
    return max(0, fehlt)


# ------------------------------------------------------------ Kopieren
def kuerze(name):
    """Windows zählt Zeichen, Linux Bytes: Lange Namen etwa in Kyrillisch passen nicht und werden vorn gekürzt."""
    if len(os.fsencode(name)) <= 240:       # lässt Platz für „ (12)“
        return name
    stamm, endung = teile(name)
    platz = 240 - len(os.fsencode(endung))
    return os.fsencode(stamm)[:platz].decode("utf-8", "ignore").rstrip() + endung


class Umzug(threading.Thread):
    """Kopiert die gewählten Punkte. melde(self) kommt bei Fortschritt, fertig(self) am Ende; beide laufen im Hintergrundfaden."""

    def __init__(self, stuecke, gesperrt, gesamt=0, kram=False, melde=None, fertig=None, anderswo=(), sperrdatei=None):
        super().__init__(daemon=True)
        self.sperrdatei = sperrdatei
        self.stuecke, self.gesperrt, self.gesamt, self.kram = stuecke, gesperrt, gesamt, kram
        self.melde, self.fertig = melde or (lambda *_: None), fertig or (lambda *_: None)
        self.geschafft = self.kopiert = self.schon = self.anders = 0
        self.fehlt = [("anderswo", p) for p in anderswo]        # (Grund, Pfad)
        self.umbenannt = []         # (Pfad auf der Platte, neuer Name)
        self.fehler, self.name, self.abgebrochen = "", "", False
        self.zeiten, self.geraeumt = [], set()
        self._zuletzt = 0

    def brich_ab(self):
        self.abgebrochen = True

    def zeige(self):
        if time.monotonic() - self._zuletzt > .1:
            self._zuletzt = time.monotonic()
            self.melde(self)

    def run(self):
        """Es läuft immer nur ein Umzug: Zwei nebeneinander kopierten dasselbe doppelt."""
        try:
            with open(self.sperrdatei or os.devnull, "w") as s:
                if self.sperrdatei:
                    fcntl.flock(s, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.ziehe_um()
        except BlockingIOError:
            self.fehler = "In einem anderen Fenster läuft schon ein Umzug. Warte, bis er fertig ist, und versuche es dann noch einmal."
        except OSError as f:
            self.fehler = f"Der Umzug kann nicht starten: {f.strerror}"
        self.fertig(self)

    def ziehe_um(self):
        try:
            for s in self.stuecke:
                self.stueck(s)
        except Halt:
            pass
        except OSError as f:
            self.fehler = ("Dein Speicher ist voll. Lösche etwas, das du nicht brauchst, und starte den Umzug noch einmal. Was schon da ist, wird nicht doppelt kopiert." if f.errno in (errno.ENOSPC, errno.EDQUOT)
                           else "Die Windows-Platte ist nicht mehr da. Stecke sie wieder an und starte den Umzug noch einmal. Was schon da ist, wird nicht doppelt kopiert." if f.errno in WEG
                           else f"Der Umzug musste anhalten: {f.strerror}")
        except Exception as f:      # nie still enden
            self.fehler = f"Der Umzug musste anhalten: {f}"
        for ziel, zeit in reversed(self.zeiten):        # erst jetzt, sonst ändert der Inhalt sie wieder
            try:
                os.utime(ziel, ns=(zeit, zeit))
            except OSError:
                pass
        if self.kopiert:
            os.sync()               # Danach löscht vielleicht jemand die Windows-Platte: Alles muss wirklich geschrieben sein.

    def stueck(self, s):
        """Ordner kommen vor ihrem Inhalt; „wohin“ merkt sich, wo jeder von ihnen gelandet ist."""
        wohin = {}
        for art, pfad, weg, st in gehe_durch(s, self.gesperrt, lambda: self.abgebrochen, self.kram):
            self.name = lesbar(os.path.basename(pfad))
            oben, name = os.path.split(weg)
            if art == "ordner":
                try:
                    wohin[weg] = self.ordner(s["ziel"] if not weg else os.path.join(wohin[oben], name), st) if not weg or wohin.get(oben) else None
                except OSError as f:
                    self.schwer(f)
                    wohin[weg] = None
                if not wohin[weg]:
                    self.fehlt.append(("schreiben", pfad))
            elif art == "datei":
                ziel = wohin.get(oben) if not s["nur"] else self.ordner(s["ziel"], None)
                vorher = self.geschafft
                try:
                    if ziel:
                        self.datei(pfad, ziel, name, st)
                    else:
                        self.fehlt.append(("schreiben", pfad))
                except OSError as f:
                    self.schwer(f)
                    self.fehlt.append(("unlesbar", pfad))
                self.geschafft = vorher + st.st_size
            elif art in ("wolke", "unlesbar", "verweis"):
                self.fehlt.append((art, pfad))
            self.zeige()

    @staticmethod
    def schwer(f):
        if f.errno in WEG or f.errno in (errno.ENOSPC, errno.EDQUOT):
            raise f

    def ordner(self, ziel, st):
        """Legt einen Ordner an oder nimmt den vorhandenen. Liegt dort eine Datei mit diesem Namen, bekommt der Ordner eine Nummer."""
        oben, name = os.path.split(str(ziel))
        name = kuerze(name)
        for n in range(1, 10000):
            p = os.path.join(oben, name if n == 1 else f"{name} ({n})")
            if os.path.isdir(p):
                if p not in self.geraeumt:
                    self.geraeumt.add(p)
                    self.raeume(p)
                return p
            if not os.path.lexists(p):
                os.makedirs(p)
                if st:
                    self.zeiten.append((p, st.st_mtime_ns))
                return p
        raise OSError(errno.EEXIST, "Kein freier Name")

    def raeume(self, ordner):
        """Entfernt halbe Dateien eines abgestürzten Umzugs. Nur mit der Sperre ist sicher, dass sie niemandem mehr gehören."""
        for e in eintraege(ordner) if self.sperrdatei else ():
            if re.fullmatch(re.escape(ZWISCHENDATEI) + "[0-9a-f]{16}", e.name) and e.is_file(follow_symlinks=False):
                os.unlink(e.path)

    def datei(self, pfad, ordner, name, st):
        kurz = kuerze(name)
        stamm, endung = teile(kurz)
        n, frei = 1, None
        while frei is None:
            ziel = os.path.join(ordner, kurz if n == 1 else f"{stamm} ({n}){endung}")
            if not os.path.lexists(ziel):
                frei = ziel
            elif self.gleich(pfad, st, ziel):
                self.schon += 1
                return
            n += 1
        halb = os.path.join(ordner, ZWISCHENDATEI + secrets.token_hex(8))
        try:
            self.schreibe(pfad, halb, st)
            while True:
                try:
                    self.benenne(halb, frei)
                    break
                except FileExistsError:         # Inzwischen hat jemand anderes hier etwas abgelegt.
                    frei = os.path.join(ordner, f"{stamm} ({n}){endung}")
                    n += 1
        except BaseException:
            try:
                os.unlink(halb)
            except OSError:
                pass
            raise
        self.kopiert += 1
        if os.path.basename(frei) != name:
            self.umbenannt.append((pfad, frei))

    @staticmethod
    def benenne(halb, ziel):
        """Gibt der fertigen Datei ihren Namen, ohne je etwas zu ersetzen."""
        try:
            os.link(halb, ziel, follow_symlinks=False)
        except OSError as f:
            if f.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS, errno.EINVAL, errno.EMLINK, errno.EACCES):
                raise
            # Speicher ohne feste Verknüpfungen, etwa ein Stick
            os.close(os.open(ziel, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666))
            try:
                os.replace(halb, ziel)      # ersetzt nur die eben selbst angelegte leere Datei
            except OSError:
                os.unlink(ziel)
                raise
            return
        os.unlink(halb)

    def schreibe(self, pfad, halb, st):
        vorher = self.geschafft
        with open(os.open(pfad, os.O_RDONLY | os.O_NOFOLLOW), "rb", buffering=0) as q, open(os.open(halb, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666), "wb", buffering=0) as z:
            da = 0
            while stueck := q.read(1 << 20):
                rest = memoryview(stueck)
                while rest:
                    rest = rest[z.write(rest):]
                da += len(stueck)
                self.geschafft = vorher + da
                self.zeige()
                if self.abgebrochen:
                    raise Halt
            if da != st.st_size:
                raise OSError(errno.EIO, "unvollständig gelesen")
            os.utime(z.fileno(), ns=(st.st_mtime_ns, st.st_mtime_ns))

    def gleich(self, pfad, st, ziel):
        """Liegt dieselbe Datei schon da? Das entscheidet allein der Inhalt: Tresore etwa von VeraCrypt behalten beim Ändern Länge und Zeit."""
        z = os.stat(ziel, follow_symlinks=False)
        if not stat.S_ISREG(z.st_mode) or z.st_size != st.st_size:
            return False
        vorher, da = self.geschafft, 0
        try:
            with open(os.open(pfad, os.O_RDONLY | os.O_NOFOLLOW), "rb") as a, open(ziel, "rb") as b:
                while True:
                    if self.abgebrochen:
                        raise Halt
                    x, y = a.read(1 << 20), b.read(1 << 20)
                    if x != y:
                        return False
                    if not x:
                        return da == st.st_size
                    da += len(x)
                    self.geschafft = vorher + da
                    self.zeige()
        finally:
            self.geschafft = vorher


GRUENDE = {"anderswo": "Lag bei Windows an einer anderen Stelle", "verweis": "Ist nur ein Verweis auf eine andere Stelle", "wolke": "Liegt nur im Internet bei OneDrive", "unlesbar": "Ließ sich nicht lesen", "schreiben": "Ließ sich hier nicht anlegen"}


def bericht(u, quelle):
    """Der Bericht als Text: was fehlt und was einen neuen Namen bekam."""
    z = [f"Umzug von Windows, {time.strftime('%d.%m.%Y %H:%M')}", f"Quelle: {quelle}", "", f"Kopiert: {u.kopiert}", f"War schon da: {u.schon}", f"Fehlt: {len(u.fehlt)}", ""]
    for grund, satz in GRUENDE.items():
        if liste := [lesbar_pfad(p) + (f" -> {lesbar_pfad(verweisziel(p))}" if verweisziel(p) else "") for g, p in u.fehlt if g == grund]:
            z += [satz + ":", *("  " + p for p in liste), ""]
    if u.umbenannt:
        z += ["Unter neuem Namen angekommen:", *(f"  {lesbar_pfad(a)} -> {lesbar_pfad(b)}" for a, b in u.umbenannt), ""]
    if u.fehler:
        z += [u.fehler, ""]
    return "\n".join(z)


def lesbar_pfad(p):
    return "/".join(lesbar(t) for t in str(p).split("/"))
