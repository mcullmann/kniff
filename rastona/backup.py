"""Backup der eigenen Dateien und der Weg zurück. Ohne Oberfläche, damit alles auch im Terminal und in Prüfungen läuft.

Das Sichern selbst macht restic: verschlüsselt, ohne Doppeltes, jeder Stand vollständig. Rastona wählt aus, prüft und holt zurück.
Regeln:
  - Ein Backup gilt erst als gelungen, wenn sich danach Dateien daraus zurückholen ließen und den Originalen gleichen.
  - Zurückholen überschreibt nichts. Was im Weg liegt, bleibt; auf Wunsch kommt es vorher in den Papierkorb.
  - Alte Stände löscht Rastona nur, wenn der Mensch es ausdrücklich eingeschaltet oder bestätigt hat.
  - Passwörter stehen im Schlüsselbund, nie in Dateien, Befehlszeilen oder Protokollen.
"""
import contextlib
import errno
import fcntl
import filecmp
import getpass
import json
import os
import random
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from . import einstellungen
from .tresor import Tresor, Zu

VORGABEN = {
    "ziele": [], "was": [], "ohne": [], "muell": True, "wann": "hand", "probe": 20, "pruefen": 30, "erinnern": 14, "akku": False,
    "ausduennen": False, "behalten": {"letzte": 3, "tage": 14, "wochen": 8, "monate": 12, "jahre": 5},
    "dichte": "auto", "hoch": 0, "runter": 0, "vorher": "", "nachher": "",
}
WANN = {"hand": 0, "stunde": 3600, "tag": 86400, "woche": 7 * 86400, "monat": 30 * 86400}
WANNTEXT = {"hand": "Nur wenn ich drücke", "stunde": "Jede Stunde", "tag": "Jeden Tag", "woche": "Jede Woche", "monat": "Jeden Monat"}
ARTEN = ("laufwerk", "ordner", "fern")
# Diese beiden stehen in jedem schon angelegten Backup und bleiben deshalb beim früheren Namen von Rastona.
MARKE = "kniff"
ORDNERNAME = "Rastona-Backup"
ZETTELNAME = "rettungszettel"      # so heißt der Schlüssel des Zettels im Backup; jeder Rechner erkennt ihn daran
HOLNAME = ".rastona-holen-"
HEIMVOLL = "Auf deinem Rechner ist kein Platz mehr frei. Ohne ein wenig Platz kann Rastona nicht sichern. Lösche oder verschiebe etwas und versuche es noch einmal."
OFFEN = "kniff"         # Passwort eines Backups, das ausdrücklich ungeschützt sein soll; steht auch im Zettel daneben
# Was sich von selbst neu bildet oder schon anderswo liegt. Die Oberfläche zeigt diese Liste unter „Was fehlt im Backup?“.
MUELL = (("Zwischenspeicher", (".cache", ".var/app/*/cache", ".config/*/Cache", ".config/*/Code Cache", ".config/*/GPUCache", ".config/*/*/Cache", ".config/*/*/Code Cache", ".config/*/*/GPUCache", ".thumbnails", ".npm/_cacache", ".cargo/registry")),
         ("Papierkorb", (".local/share/Trash", ".Trash-*", "*/.Trash-*")),
         ("Heruntergeladene Spiele", (".local/share/Steam/steamapps/common", ".steam/steam/steamapps/common", ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/common")),
         ("Programme aus dem Programmladen", (".local/share/flatpak", "snap/*/*/.cache", ".local/share/containers/storage")),
         ("Laufende Verbindungen", (".gvfs", ".dbus", ".xsession-errors*", ".Xauthority", ".ICEauthority")))
NETZ = {"nfs", "nfs4", "cifs", "smb3", "smbfs", "sshfs", "davfs", "9p", "autofs", "proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "overlay", "squashfs", "iso9660", "udf", "ceph", "afs"}


class Fehler(Exception):
    """Mit einem Text, der so auf dem Bildschirm stehen darf. art: passwort, weg (nicht angesteckt oder nicht erreichbar), platte (da, aber nicht zu gebrauchen), zugang, voll,
    heimvoll (der eigene Rechner ist voll), belegt, kaputt, fehlt, schluesselbund oder leer"""

    def __init__(self, text, art=""):
        super().__init__(text)
        self.art = art


class Abbruch(Exception):
    pass


# ------------------------------------------------------------ Einstellungen und Gedächtnis
def datei():
    return einstellungen.ordner() / "backup.json"


def standdatei():
    return einstellungen.ordner() / "backup-stand.json"


def zwischenordner():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona"


def laufdatei():
    return zwischenordner() / "backup-lauf.json"


def lies_json(p):
    try:
        d = json.loads(Path(p).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def ziel_gueltig(z):
    if not isinstance(z, dict) or z.get("art") not in ARTEN or not re.fullmatch(r"[0-9a-f]{8}", str(z.get("id"))) or not einstellungen.ist_text(z.get("name")):
        return None
    texte = {k: z[k] for k in ("id", "art", "name", "uuid", "ordner", "pfad", "rettung", "repo") if einstellungen.ist_text(z.get(k))}
    if z["art"] == "laufwerk" and not ("uuid" in texte and "ordner" in texte and ".." not in Path(texte["ordner"]).parts and not texte["ordner"].startswith("/")) or z["art"] == "ordner" and not texte.get("pfad", "").startswith("/"):
        return None
    return {**texte, "offen": z.get("offen") is True, "mitzettel": z.get("mitzettel") is True}


def gueltig(d):
    aus = json.loads(json.dumps(VORGABEN))
    for k, vor in VORGABEN.items():
        v = d.get(k)
        if k == "ziele":
            aus[k] = [z for z in map(ziel_gueltig, v if isinstance(v, list) else []) if z]
        elif k == "behalten":
            aus[k].update({n: x for n, x in (v if isinstance(v, dict) else {}).items() if n in vor and type(x) is int and 0 <= x <= 1000})
        elif isinstance(vor, list):
            aus[k] = [t for t in einstellungen.texte(v) if t.strip() and "\n" not in t]
        elif isinstance(vor, bool):
            aus[k] = v if isinstance(v, bool) else vor
        elif isinstance(vor, int):
            aus[k] = v if type(v) is int and 0 <= v <= 10_000_000 else vor
        elif einstellungen.ist_text(v):
            aus[k] = v
    if aus["wann"] not in WANN:
        aus["wann"] = VORGABEN["wann"]
    if aus["dichte"] not in ("auto", "off", "max"):
        aus["dichte"] = "auto"
    if not any(aus["behalten"].values()):       # „nichts behalten“ hieße: alles löschen
        aus["behalten"] = dict(VORGABEN["behalten"])
    return aus


def lies():
    return gueltig(lies_json(datei()))


def aendere(tu):
    """Liest, ändert und schreibt in einem Zug; Fenster, Oberfläche und Terminal kommen sich so nicht in die Quere."""
    with einstellungen.allein(einstellungen.ordner()):
        roh = datei()
        if roh.exists() and not lies_json(roh):
            einstellungen.lege_beiseite(roh)
        e = lies()
        tu(e)
        e = gueltig(e)
        einstellungen.sichere(datei(), e)
    return e


def stand():
    return {k: v for k, v in lies_json(standdatei()).items() if isinstance(v, dict)}


def merke_stand(kennung, **werte):
    with einstellungen.allein(einstellungen.ordner()):
        alle = stand()
        alle[kennung] = {**alle.get(kennung, {}), **werte}
        einstellungen.sichere(standdatei(), alle)


def ziel(kennung=None, e=None):
    e = e or lies()
    z = next((z for z in e["ziele"] if kennung in (None, z["id"], z["name"])), None)
    if not z:
        raise Fehler("Es ist noch kein Backup eingerichtet." if kennung is None else "Dieses Backup kennt Rastona nicht.", "leer")
    return z


def faellig(e=None, st=None, jetzt=None):
    """Die Backups, die von selbst laufen sollen und an der Reihe sind."""
    e, st, jetzt = e or lies(), stand() if st is None else st, jetzt or time.time()
    abstand = WANN[e["wann"]]
    if not abstand:
        return []
    aus = []
    for z in e["ziele"]:
        s = st.get(z["id"], {})
        letztes, versuch = s.get("zeit", 0), s.get("versuch", 0)
        if letztes > jetzt or versuch > jetzt:      # Uhr wurde zurückgestellt
            letztes = versuch = 0
        if jetzt - letztes >= abstand and jetzt - versuch >= min(3600, abstand):     # nach einem Fehler nicht alle fünf Minuten
            aus.append(z)
    return aus


# ------------------------------------------------------------ Laufwerke
def lsblk():
    try:
        r = subprocess.run(["lsblk", "--json", "-b", "-o", "NAME,PATH,UUID,LABEL,SIZE,FSTYPE,MOUNTPOINT,HOTPLUG,TRAN,TYPE,RO,MODEL"], capture_output=True, text=True, timeout=15)
        return json.loads(r.stdout).get("blockdevices", [])
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def einhaengungen(text=None):
    """[(Ordner, Art, Gerät, nur lesen)] in der Reihenfolge des Einhängens"""
    if text is None:
        text = Path("/proc/self/mountinfo").read_text("utf-8", "surrogateescape")
    aus = []
    for zeile in text.splitlines():
        vorn, _, hinten = zeile.partition(" - ")
        v, h = vorn.split(" "), hinten.split(" ")
        if len(v) > 5 and len(h) > 1:
            def klar(t):
                return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), t)
            aus.append((klar(v[4]), h[0], klar(h[1]), "ro" in v[5].split(",")))
    return aus


def geraet_von(pfad, orte=None):
    """Der Eintrag aus einhaengungen(), zu dem ein Pfad gehört"""
    p = os.path.realpath(pfad)
    passend = [o for o in (orte or einhaengungen()) if p == o[0] or p.startswith(o[0].rstrip("/") + "/")]
    return max(reversed(passend), key=lambda o: len(o[0])) if passend else ("/", "", "", False)


def laufwerke(baum=None, orte=None):
    """Alles, worauf ein Backup passen könnte: [{uuid, name, gross, frei, ort, eigene Platte?, geeignet?, warum}]"""
    baum, orte = lsblk() if baum is None else baum, einhaengungen() if orte is None else orte
    heim = {geraet_von(p, orte)[2] for p in ("/", str(Path.home()))}
    aus = []

    def geraete(g):
        yield g
        for k in g.get("children") or []:
            yield from geraete(k)
    for platte in baum:
        alle = list(geraete(platte))
        eigene = any(g.get("path") in heim or g.get("mountpoint") in ("/", "/boot", "/boot/efi", "[SWAP]") for g in alle)
        for g in alle:
            art = g.get("fstype") or ""
            if not g.get("uuid") or g.get("children") or not art or art in ("swap", "squashfs", "iso9660", "udf", "LVM2_member", "linux_raid_member", "zfs_member", "crypto_LUKS", "BitLocker"):
                continue
            if eigene and not (g.get("mountpoint") or "").startswith(("/media", "/mnt", "/run/media")):
                continue
            if (g.get("size") or 0) < 200_000_000:      # Startbereiche
                continue
            frei = None
            if g.get("mountpoint"):
                with contextlib.suppress(OSError):
                    s = os.statvfs(g["mountpoint"])
                    frei = s.f_bavail * s.f_frsize
            aus.append({"uuid": g["uuid"], "name": g.get("label") or (platte.get("model") or "").strip() or "Laufwerk", "gross": g["size"], "frei": frei, "ort": g.get("mountpoint") or "", "pfad": g.get("path"),
                        "art": art, "eigene": eigene, "fest": not platte.get("hotplug"), "nurlesen": bool(g.get("ro"))})
    return aus


def haenge_ein(uuid):
    """Der Ordner eines Laufwerks; hängt es ein, wenn es angesteckt, aber noch nicht geöffnet ist. None = nicht da."""
    l = next((l for l in laufwerke() if l["uuid"] == uuid), None)
    if not l:
        return None
    if l["ort"]:
        return l["ort"]
    if shutil.which("udisksctl"):
        r = subprocess.run(["udisksctl", "mount", "--no-user-interaction", "-b", l["pfad"]], capture_output=True, text=True, timeout=60, env={**os.environ, "LC_ALL": "C"})
        if r.returncode == 0:
            return next((l["ort"] for l in laufwerke() if l["uuid"] == uuid and l["ort"]), None)
    raise Fehler("Die Platte ist angesteckt, lässt sich aber nicht öffnen. Klicke sie einmal in „Dateien“ an.", "platte")


def wirf_aus(z):
    """Meldet die Backup-Platte ab, damit sie sich gefahrlos abziehen lässt. Gibt einen Satz zurück, wenn es nicht geht."""
    l = next((l for l in laufwerke() if l["uuid"] == z.get("uuid")), None)
    if not l or not l["ort"]:
        return ""
    if lauf():
        return "Das Backup läuft noch. Warte bitte, bis es fertig ist."
    r = subprocess.run(["udisksctl", "unmount", "--no-user-interaction", "-b", l["pfad"]], capture_output=True, text=True, timeout=300, env={**os.environ, "LC_ALL": "C"})
    if r.returncode == 0:
        return ""
    return "Die Platte wird noch benutzt. Schließe die Fenster, die sie zeigen, und versuche es noch einmal." if "busy" in r.stderr.lower() else "Die Platte ließ sich nicht auswerfen. Versuche es in „Dateien“."


def ort(z, geheim=None):
    """Wo das Backup liegt, so wie restic es braucht"""
    if z["art"] == "fern":
        adresse = (geheim or {}).get("ort")
        if not adresse:
            raise Fehler("Die Adresse dieses Backups fehlt im Schlüsselbund.", "passwort")
        return adresse
    if z["art"] == "ordner":
        if not os.path.isdir(z["pfad"]):
            raise Fehler(f"Der Ordner für das Backup ist nicht da: {z['pfad']}", "weg")
        return z["pfad"]
    wurzel = haenge_ein(z["uuid"])
    if not wurzel:
        raise Fehler(f"Bitte stecke die Backup-Platte „{z['name']}“ an.", "weg")
    p = os.path.join(wurzel, z["ordner"])
    if not os.path.isdir(p):
        raise Fehler(f"Auf „{z['name']}“ fehlt der Ordner „{z['ordner']}“. Wurde er umbenannt oder gelöscht?", "platte")
    return p


def erreichbar(z):
    """Ohne etwas einzuhängen: Lohnt sich ein Versuch?"""
    if z["art"] == "laufwerk":
        return any(l["uuid"] == z["uuid"] for l in laufwerke())
    if z["art"] == "fern":
        return True
    try:
        return bool(os.listdir(z["pfad"]))      # ein leerer Ordner ist meist ein Laufwerk, das gerade nicht eingehängt ist
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True         # da, aber gestört: Der Versuch bringt die Meldung


# ------------------------------------------------------------ restic
def vorhanden():
    return shutil.which("restic") is not None


def muster(pfad):
    """Ein Pfad als Muster für restic, das nur genau diesen Pfad trifft. U+FFFD steht für ein Zeichen, das kein UTF-8 ist."""
    return re.sub(r"([\\*?\[\]])", r"\\\1", pfad).replace("\ufffd", "?")


MELDUNGEN = tuple((re.compile(muster), satz, art) for muster, satz, art in (
    (r"wrong password|no key found", "Das Passwort passt nicht zu diesem Backup.", "passwort"),
    (r"no space left|disk quota|not enough space", "Die Backup-Platte ist voll.", "voll"),
    (r"already locked", "Das Backup wird gerade an einer anderen Stelle benutzt. Versuche es in ein paar Minuten noch einmal.", "belegt"),
    (r"read-only file system", "Die Backup-Platte lässt sich nur lesen, nicht beschreiben.", "platte"),
    (r"host key verification failed", "Diesen Server kennt dein Rechner noch nicht. Verbinde dich einmal im Terminal mit ihm, dann noch einmal hier.", "zugang"),
    (r"\((401|403)\)|\b(401|403) (unauthorized|forbidden)|access ?denied|invalidaccesskeyid|signaturedoesnotmatch|permission denied \(|authentication failed", "Der Speicherplatz im Netz lässt Rastona nicht hinein. Prüfe die Zugangsdaten.", "zugang"),
    (r"no such host|connection refused|i/o timeout|network is unreachable|dial tcp|\(5\d\d\)", "Der Speicherplatz im Netz ist nicht erreichbar.", "weg"),
    (r"permission denied|operation not permitted", "Rastona darf auf der Backup-Platte nicht lesen oder schreiben.", "platte"),
    (r"input/output error|transport endpoint|no such device", "Die Backup-Platte antwortet nicht richtig. Stecke sie neu an und versuche es noch einmal. Kommt das öfter vor, nimm eine andere Platte.", "platte"),
    (r"ciphertext verification failed|does not match id|invalid data returned|repository contains errors|unexpected eof|\bpack(file)? [0-9a-f]{8}|<(data|index|snapshot|key|config)/", "Teile des Backups sind beschädigt.", "kaputt"),
    (r"unable to open config file|is there a repository", "An dieser Stelle liegt kein Backup mehr.", "platte")))


def erklaere(text):
    """Macht aus einer Meldung von restic einen verständlichen Satz. Was restic selbst als Grund nennt („Fatal“), geht vor."""
    grund = "\n".join(z for z in text.splitlines() if "fatal:" in z.lower())
    for t in (grund.lower(), text.lower()):
        for form, satz, art in MELDUNGEN:
            if form.search(t):
                return satz, art
    letzte = next((z.strip() for z in reversed((grund or text).splitlines()) if z.strip()), "")
    return "Das Backup hat nicht geklappt." + (f" Meldung: {letzte[:200]}" if letzte else ""), ""


def eigener_fehler(f):
    """Aus einem Fehler beim Schreiben auf dem eigenen Rechner"""
    return Fehler(HEIMVOLL, "heimvoll") if f.errno in (errno.ENOSPC, errno.EDQUOT) else Fehler(f"Das Backup hat nicht geklappt. Meldung: {f.strerror or f}")


class Restic:
    def __init__(self, ort, passwort, umgebung=None, e=None, abbruch=None):
        self.ort, self.passwort, self.umgebung = ort, passwort, umgebung or {}
        self.e = e or VORGABEN
        self.abbruch = abbruch or threading.Event()

    def starte(self, a, dazu=None):
        """Das Passwort geht durch ein Rohr: In der Befehlszeile oder Umgebung könnten es andere Programme mitlesen."""
        if not vorhanden():
            raise Fehler("Der Baustein „restic“ fehlt noch.", "fehlt")
        umgebung = {k: v for k, v in os.environ.items() if not k.startswith("RESTIC_")}
        umgebung.update(LC_ALL="C.UTF-8", **{k: str(v) for k, v in self.umgebung.items()})
        rohre, extra = [], []

        def rohr(text):
            lesen, schreiben = os.pipe()
            os.write(schreiben, text.encode())
            os.close(schreiben)
            rohre.append(lesen)
            return f"/dev/fd/{lesen}"
        umgebung["RESTIC_REPOSITORY"] = self.ort
        umgebung["RESTIC_PASSWORD_FILE"] = rohr(self.passwort)
        if dazu is not None:
            extra = ["--new-password-file", rohr(dazu)]
        if self.ort.startswith("sftp:"):
            extra += ["-o", "sftp.args=-o BatchMode=yes -o ConnectTimeout=20"]
        if self.e["hoch"]:
            extra += ["--limit-upload", str(self.e["hoch"])]
        if self.e["runter"]:
            extra += ["--limit-download", str(self.e["runter"])]
        try:
            return subprocess.Popen(["nice", "-n", "10", "restic", *extra, *a], env=umgebung, pass_fds=rohre, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        finally:
            for r in rohre:
                os.close(r)

    def ruf(self, *a, zeile=None, dazu=None):
        """-> (Rückgabewert, Ausgabe, Fehlertext). Mit zeile() geht jede Zeile dorthin, statt sich im Speicher zu sammeln."""
        p = self.starte(a, dazu)
        fehl = []
        leser = threading.Thread(target=lambda: fehl.extend(l.decode("utf-8", "replace") for l in p.stderr), daemon=True)
        leser.start()

        kopf = os.path.join(self.ort, "config") if self.ort.startswith("/") else ""
        kopf = kopf if os.path.isfile(kopf) else ""
        weg = threading.Event()

        def waechter():
            fehlt, naechster = 0, time.monotonic()
            while p.poll() is None:
                if self.abbruch.wait(.2):
                    p.send_signal(signal.SIGINT)        # restic räumt dann selbst auf
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        p.wait(20)
                    if p.poll() is None:
                        p.kill()
                    return
                # Ist die Platte abgezogen, versucht restic es sonst noch eine Viertelstunde lang.
                if kopf and time.monotonic() >= naechster:
                    fehlt = 0 if os.path.isfile(kopf) else fehlt + 1
                    naechster = time.monotonic() + 1.5
                    if fehlt == 3:
                        weg.set()
                        p.kill()
                        return
        threading.Thread(target=waechter, daemon=True).start()
        aus = []
        for l in p.stdout:
            (zeile or aus.append)(l.decode("utf-8", "replace"))
        code = p.wait()
        leser.join(5)
        p.stdout.close()
        if not leser.is_alive():
            p.stderr.close()
        if self.abbruch.is_set():
            raise Abbruch()
        if weg.is_set() or code and kopf and not os.path.isfile(kopf):
            raise Fehler("Die Backup-Platte ist plötzlich weg. Stecke sie wieder an und versuche es noch einmal.", "weg")
        return code, "".join(aus), "".join(fehl)

    def muss(self, *a, **mehr):
        code, aus, fehl = self.ruf(*a, **mehr)
        if code:
            raise self.fehler(fehl or aus)
        return aus

    def fehler(self, text, ziel=""):
        """Bei „kein Platz“ kann die Backup-Platte gemeint sein, der eigene Rechner oder der Ordner, in den etwas zurückkommt."""
        satz, art = erklaere(text)
        if art == "voll":
            zeilen = "\n".join(z for z in text.splitlines() if re.search("no space|quota|not enough space", z.lower()))
            if ziel and ziel in zeilen:
                return Fehler("Dort, wo die Dateien hinsollen, ist kein Platz mehr frei.", "voll")
            if not (self.ort in zeilen or eng(self.ort) if self.ort.startswith("/") else not eng(str(Path.home())) and not eng(tempfile.gettempdir())):
                return Fehler(HEIMVOLL, "heimvoll")
        return Fehler(satz, art)

    def pruefe_passwort(self):
        return json.loads(self.muss("cat", "config", "--no-lock"))["id"]

    def staende(self, *mehr):
        """Alle Stände, der neueste zuerst"""
        roh = json.loads(self.muss("snapshots", "--json", "--no-lock", *mehr) or "null") or []
        aus = []
        for s in roh:
            heim = next((t[5:] for t in s.get("tags") or [] if t.startswith("heim=")), "")
            aus.append({"id": s["id"], "zeit": zeit_aus(s["time"]), "rechner": s.get("hostname", ""), "wer": s.get("username", ""), "heim": unmarke(heim), "pfade": s.get("paths") or [], "rastona": MARKE in (s.get("tags") or [])})
        return sorted(aus, key=lambda s: -s["zeit"])

    def inhalt(self, stand_id, *pfade, alles=False, je=None):
        """Dateien und Ordner in einem Stand; je(Eintrag) bekommt sie einzeln."""
        aus = []

        def zeile(l):
            d = json.loads(l)
            if d.get("struct_type") == "node":
                (je or aus.append)(d)
        self.muss("ls", "--json", "--no-lock", *(["--recursive"] if alles else []), stand_id, *pfade, zeile=zeile)
        return aus


def zeit_aus(t):
    m = re.match(r"(\d+-\d+-\d+T\d+:\d+:\d+)(?:\.\d+)?(Z|[+-]\d+:\d+)", t)
    return datetime.fromisoformat(m[1] + m[2].replace("Z", "+00:00")).timestamp()


def marke(text):
    """restic trennt Marken am Komma."""
    return text.replace("%", "%25").replace(",", "%2C")


def unmarke(text):
    return text.replace("%2C", ",").replace("%25", "%")


# ------------------------------------------------------------ Passwörter
def konto(z):
    return "backup:" + z["id"]


def geheimnis(z, fragen=False):
    if z["offen"] and z["art"] != "fern":
        return {"passwort": OFFEN}
    try:
        d = Tresor(fragen).lies(konto(z))
    except Zu as f:
        raise Fehler(str(f), "schluesselbund") from f
    if not d.get("passwort"):
        raise Fehler("Rastona kennt das Passwort dieses Backups nicht. Gib es bitte einmal ein.", "passwort")
    return d


def merke_geheimnis(z, daten):
    """Schreibt in den Schlüsselbund und liest zur Probe zurück."""
    try:
        t = Tresor(True)
        t.schreibe(konto(z), f"Backup „{z['name']}“", daten)
        if t.lies(konto(z)) != daten:
            raise Fehler("Der Schlüsselbund hat das Passwort nicht richtig gespeichert.", "schluesselbund")
    except Zu as f:
        raise Fehler(str(f), "schluesselbund") from f


def oeffne(z, geheim=None, e=None, abbruch=None, fragen=False):
    geheim = geheim or geheimnis(z, fragen)
    return Restic(ort(z, geheim), geheim["passwort"], geheim.get("umgebung"), e, abbruch)


# ------------------------------------------------------------ Einrichten
ZETTEL = """In diesem Ordner liegt ein Backup von „Rastona“.

Bitte nichts darin ändern, umbenennen oder löschen. Jedes Teil wird gebraucht.

So kommst du wieder an deine Dateien:

1. Mit Rastona: „Backup“ öffnen, „Ich habe schon ein Backup“ wählen und diese Platte aussuchen.

2. Ohne Rastona: Das freie Programm „restic“ (https://restic.net) kann das Backup auf jedem
   Rechner lesen, auch unter Windows und auf dem Mac. Zum Beispiel:

       restic -r "PFAD ZU DIESEM ORDNER" snapshots
       restic -r "PFAD ZU DIESEM ORDNER" restore latest --target "ZIELORDNER"

{schutz}
"""
GESCHUETZT = "Beides fragt nach dem Backup-Passwort. Der Rettungsschlüssel von deinem Zettel geht auch.\nOhne eines von beiden kann niemand das Backup öffnen."
UNGESCHUETZT = f"Dieses Backup ist nicht geschützt. Das Passwort lautet: {OFFEN}"


def suche_backup(wurzel):
    """Ordner mit einem Backup direkt auf einem Laufwerk oder der gewählte Ordner selbst"""
    aus = []
    with contextlib.suppress(OSError):
        for p in [Path(wurzel), *sorted(p for p in Path(wurzel).iterdir() if not p.name.startswith("."))]:
            if (p / "config").is_file() and (p / "keys").is_dir() and (p / "snapshots").is_dir():
                aus.append(str(p))
    return aus


def gleiche_platte(pfad, baum=None, orte=None):
    """Liegt der Ordner auf derselben Platte wie die eigenen Dateien? Dann hilft er nicht, wenn sie kaputtgeht."""
    orte = orte or einhaengungen()
    a, b = geraet_von(pfad, orte)[2], geraet_von(str(Path.home()), orte)[2]
    if a == b:
        return True

    def pfade(g):
        return {g.get("path")}.union(*(pfade(k) for k in g.get("children") or []))
    return any({a, b} <= pfade(g) for g in (lsblk() if baum is None else baum))


def richte_ein(z, passwort, rettung="", geheim=None, e=None):
    """Legt ein neues Backup an. z ohne id; fertig eingerichtet kommt es zurück und steht in den Einstellungen."""
    z = {**z, "id": secrets.token_hex(4), "offen": bool(z.get("offen"))}
    passwort = OFFEN if z["offen"] and z["art"] != "fern" else passwort
    if not passwort:
        raise Fehler("Es fehlt noch ein Passwort.", "passwort")
    geheim = {**(geheim or {}), "passwort": passwort}
    neu = None
    if z["art"] == "laufwerk":
        wurzel = haenge_ein(z["uuid"])
        if not wurzel:
            raise Fehler("Die Platte ist nicht mehr da. Stecke sie bitte wieder an.", "weg")
        neu = freier_name(Path(wurzel) / ORDNERNAME)
        z["ordner"] = neu.name
    elif z["art"] == "ordner":
        neu = Path(z["pfad"])
        if neu.is_dir() and any(neu.iterdir()):
            neu = freier_name(neu / ORDNERNAME)
        z["pfad"] = str(neu)
    try:
        if neu:
            neu.mkdir(parents=True, exist_ok=z["art"] == "ordner")
    except OSError as f:
        raise Fehler(f"Dort darf Rastona nichts speichern: {f.strerror}", "weg") from f
    if passwort != OFFEN or z["art"] == "fern":
        merke_geheimnis(z, geheim)
    r = oeffne(z, geheim, e)
    r.muss("init")
    z["repo"] = r.pruefe_passwort()
    if rettung:
        z["rettung"] = neuer_schluessel(r, rettung, "--user", ZETTELNAME)
    if neu:
        with contextlib.suppress(OSError):
            (neu / "LIES MICH.txt").write_text(ZETTEL.format(schutz=UNGESCHUETZT if passwort == OFFEN else GESCHUETZT), "utf-8")
    aendere(lambda e: e["ziele"].append(z))
    return z


def schluessel(r):
    return {k["id"]: k for k in json.loads(r.muss("key", "list", "--json", "--no-lock"))}


def zettelschluessel(z, alle):
    """Die Kennungen aller Schlüssel, die auf einem Zettel stehen"""
    return {k for k, v in alle.items() if v.get("userName") == ZETTELNAME or k == z.get("rettung")}


def mit_zettel(z, r):
    """Öffnet Rastona das Backup gerade mit dem Rettungsschlüssel?"""
    alle = schluessel(r)
    return any(alle[k].get("current") for k in zettelschluessel(z, alle))


def neuer_schluessel(r, passwort, *mehr):
    """Fügt ein zweites Passwort hinzu, prüft es und gibt seine Kennung zurück."""
    vorher = set(schluessel(r))
    r.muss("key", "add", *mehr, dazu=passwort)
    neu = set(schluessel(r)) - vorher
    Restic(r.ort, passwort, r.umgebung, r.e).pruefe_passwort()
    return next(iter(neu), "")


def verbinde(z, passwort, geheim=None, e=None, zettel=False):
    """Nimmt ein Backup in Betrieb, das es schon gibt, etwa auf einem neuen Rechner. Geht auch mit dem Rettungsschlüssel; zettel=True, wenn es sicher einer ist."""
    bekannt = {b["id"] for b in lies()["ziele"]}
    z = {**z, "id": secrets.token_hex(4), "offen": False}
    geheim = {**(geheim or {}), "passwort": passwort or OFFEN}
    r = oeffne(z, geheim, e)
    try:
        z["repo"] = r.pruefe_passwort()
    except Fehler as f:
        if passwort or f.art != "passwort":
            raise
        raise Fehler("Dieses Backup ist mit einem Passwort geschützt.", "passwort") from f
    schon = next((b for b in lies()["ziele"] if b.get("repo") == z["repo"]), None)
    if schon:
        z["id"] = schon["id"]
    if geheim["passwort"] == OFFEN and z["art"] != "fern":
        z["offen"] = True
    else:
        merke_geheimnis(z, geheim)
    alt = schon or {}
    alle = schluessel(r)
    jetzt = next((k for k, v in alle.items() if v.get("current")), "")
    z["mitzettel"] = zettel or jetzt in zettelschluessel(alt, alle)
    if zettel_ := jetzt if z["mitzettel"] else next(iter(zettelschluessel(alt, alle)), ""):
        z["rettung"] = zettel_

    def tu(e):
        e["ziele"] = [b for b in e["ziele"] if b["id"] != z["id"]] + [{**alt, **z}] if z["id"] in bekannt else e["ziele"] + [z]
    aendere(tu)
    return z


def vergiss(kennung):
    """Rastona benutzt dieses Backup nicht mehr. Die gesicherten Dateien bleiben unberührt auf der Platte liegen."""
    z = ziel(kennung)

    def tu(e):
        e["ziele"] = [b for b in e["ziele"] if b["id"] != z["id"]]
    aendere(tu)
    with contextlib.suppress(Zu):
        Tresor().vergiss(konto(z))


def aendere_ziel(kennung, **werte):
    def tu(e):
        for b in e["ziele"]:
            if b["id"] == kennung:
                b.update(werte)
    aendere(tu)


def aendere_passwort(z, neu, e=None):
    """Das neue gilt erst, wenn es das Backup nachweislich öffnet; dann verschwindet das alte. Der Schlüssel auf dem Zettel bleibt.

    Gibt zurück, ob daneben noch ein anderes Passwort gilt, etwa das vergessene oder das eines zweiten Rechners."""
    geheim = geheimnis(z, True)
    r = oeffne(z, geheim, e)
    alle = schluessel(r)
    alt, zettel = next(k for k, v in alle.items() if v.get("current")), zettelschluessel(z, alle)
    if z.get("mitzettel"):
        zettel.add(alt)
    neuer_schluessel(r, neu)
    merke_geheimnis(z, {**geheim, "passwort": neu})
    if alt not in zettel:
        Restic(r.ort, neu, r.umgebung, r.e).muss("key", "remove", alt)
    aendere_ziel(z["id"], offen=False, mitzettel=False, **({"rettung": alt} if alt in zettel else {}))
    return bool(set(alle) - zettel - {alt})


def neue_rettung(z, rettung, e=None):
    """Gibt zurück, ob der alte Zettel nachweislich nicht mehr gilt."""
    r = oeffne(z, None, e, fragen=True)
    alle = schluessel(r)
    jetzt, zettel = next(k for k, v in alle.items() if v.get("current")), zettelschluessel(z, alle)
    if z.get("mitzettel") or jetzt in zettel:
        raise Fehler("Rastona öffnet dieses Backup gerade mit deinem alten Zettel. Gib ihm zuerst unter „Passwort ändern“ ein neues Passwort, dann kannst du den Zettel erneuern.", "passwort")
    neu = neuer_schluessel(r, rettung, "--user", ZETTELNAME)
    for k in zettel:
        r.muss("key", "remove", k)
    aendere_ziel(z["id"], rettung=neu)
    return not set(alle) - zettel - {jetzt}


# ------------------------------------------------------------ Was kommt hinein?
def quellen(e):
    return [os.path.abspath(os.path.expanduser(p)) for p in e["was"]] or [str(Path.home())]


def in_einem(pfad, ordner):
    return any(pfad == o or pfad.startswith(o.rstrip("/") + "/") for o in ordner)


def verweise(alle, ziel_ort="", orte=None):
    """restic sichert von einer Verknüpfung nur den Verweis. Liegt etwa ~/Bilder in Wahrheit auf einer zweiten Platte, muss der echte Ordner dazu.

    -> ({Verknüpfung: echter Ordner}, [(Verknüpfung, Grund)]). Gefolgt wird den gewählten Ordnern und dem, was direkt darin liegt."""
    orte = einhaengungen() if orte is None else orte
    heim, dazu, gruende = os.path.realpath(Path.home()), {}, []
    kandidaten = [(q, True) for q in alle if os.path.islink(q)]
    for q in alle:
        with contextlib.suppress(OSError), os.scandir(q) as es:
            kandidaten += sorted((e.path, False) for e in es if e.is_symlink() and not e.name.startswith("."))
    for v, gewaehlt in kandidaten:
        echt = os.path.realpath(v)
        if not os.path.isdir(echt) or in_einem(echt, [] if gewaehlt else map(os.path.realpath, alle)) or in_einem(heim, [echt]) or echt in dazu.values():
            continue
        ort_ = geraet_von(echt, orte)
        netz = ort_[0] != geraet_von(heim, orte)[0] and (ort_[1] in NETZ or ort_[1].startswith("fuse") and ort_[1] != "fuseblk")
        if not gewaehlt and netz:
            gruende.append((v, "geheim" if ort_[1].startswith("fuse") and re.search("gocryptfs|cryfs|encfs", ort_[1]) else "netz"))
        elif not gewaehlt and (not eigener(echt) or ziel_ort.startswith("/") and in_einem(os.path.realpath(ziel_ort), [echt])):
            gruende.append((v, "fremd"))
        else:
            dazu[v] = echt
    return dazu, gruende


def eigener(ordner):
    """Ein Ordner, in den nur dieses Konto schreibt, oder wenigstens keiner für alle wie /tmp"""
    try:
        return os.access(ordner, os.W_OK) and not os.stat(ordner).st_mode & 0o1000
    except OSError:
        return False


def ausnahmen(e, ziel_ort="", orte=None, alle=None):
    """-> ([Muster für restic], [(Ordner, Grund)]). Der zweite Teil nennt, was am Dateisystem liegt und nicht an einer Einstellung."""
    heim = str(Path.home())
    aus, gruende = [], []
    if e["muell"]:
        aus += [f"{muster(heim)}/{m}" for _, liste in MUELL for m in liste]
    for m in e["ohne"]:
        m = os.path.expanduser(m)
        aus.append("\\" + m if m.startswith("!") else m)        # „!“ hieße bei restic: doch mitnehmen
    alle = alle or quellen(e)
    for o, art, geraet, _ in einhaengungen() if orte is None else orte:
        if o in alle or not any(o.startswith(q.rstrip("/") + "/") for q in alle):
            continue
        if art in NETZ or art.startswith("fuse") and art != "fuseblk":
            aus.append(muster(o))
            gruende.append((o, "geheim" if "gocryptfs" in art or "cryfs" in art or "encfs" in art else "netz"))
    if ziel_ort.startswith("/"):
        echt = os.path.realpath(ziel_ort)
        for p in {ziel_ort, echt}:
            if any(p == q or p.startswith(q.rstrip("/") + "/") for q in alle):
                aus.append(muster(p))
                gruende.append((p, "ziel"))
    aus += [muster(str(zwischenordner())), HOLNAME + "*", ".kniff-holen-*"]        # nie die eigenen Zwischenstände
    return aus, gruende


# ------------------------------------------------------------ Ein Lauf: immer nur einer auf einmal, von überall zu beobachten
def lebt(pid, start):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19] == start
    except (OSError, IndexError):
        return False


def startzeit(pid):
    return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]


def lauf():
    """Was gerade läuft, oder None"""
    d = lies_json(laufdatei())
    return d if d.get("pid") and lebt(d["pid"], d.get("start")) else None


class Lauf:
    def __init__(self, was, z, still=False):
        self.d = {"pid": os.getpid(), "start": startzeit(os.getpid()), "was": was, "ziel": z["id"], "name": z["name"], "still": still, "schritt": "start", "anteil": -1, "text": "", "seit": time.time()}
        self.zuletzt = 0
        self.abbruch = threading.Event()

    def __enter__(self):
        zwischenordner().mkdir(parents=True, exist_ok=True)
        self.sperre = open(zwischenordner() / "backup.sperre", "w", encoding="utf-8")
        try:
            fcntl.flock(self.sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as f:
            self.sperre.close()
            raise Fehler("Es läuft schon ein Backup.", "belegt") from f
        self.zeige()
        return self

    def __exit__(self, *_):
        with contextlib.suppress(OSError):
            laufdatei().unlink()
        self.sperre.close()

    def zeige(self, **werte):
        neu = werte.get("schritt", self.d["schritt"]) != self.d["schritt"]
        self.d.update(werte)
        if neu or not werte or time.monotonic() - self.zuletzt > .4:
            self.zuletzt = time.monotonic()
            with contextlib.suppress(OSError):
                einstellungen.sichere(laufdatei(), self.d)


def nach_lauf(kennung, code, text, seit):
    """Das Ergebnis eines Vorgangs „rastona backup jetzt“. Konnte er selbst nichts mehr aufschreiben, etwa weil der Rechner voll ist, zählt sein Rückgabewert und nie der Stand von früher."""
    s = stand().get(kennung, {})
    if code in (0, 3) and s.get("zeit", 0) >= seit - 1:
        return s
    if code == 130:
        return {**s, "ergebnis": "abgebrochen", "geschrumpft": []}
    if code == 4:
        return {**s, "ergebnis": "fehler", "art": "belegt", "text": text, "geschrumpft": []}
    if s.get("ergebnis") == "fehler" and s.get("fehlerzeit", 0) >= seit - 1:
        return {**s, "geschrumpft": []}
    return {**s, "ergebnis": "fehler", "art": "", "text": text or "Das Backup wurde unterbrochen. Versuche es noch einmal.", "geschrumpft": []}


def letzte_zeile(datei_):
    """Der Satz, mit dem ein Vorgang geendet hat"""
    datei_.seek(0)
    return next((z.strip() for z in reversed(datei_.read()[-4000:].decode("utf-8", "replace").splitlines()) if z.strip()), "")


def ablage():
    """Eine Datei nur im Arbeitsspeicher, damit sie auch bei voller Platte etwas aufnimmt"""
    return os.fdopen(os.memfd_create("rastona-backup"), "w+b")


def halte_an():
    d = lauf()
    if d:
        with contextlib.suppress(OSError):
            os.kill(d["pid"], signal.SIGINT)
    return bool(d)


def fuehre_aus(befehl):
    """Eigener Befehl vor oder nach dem Backup"""
    try:
        return subprocess.run(["bash", "-c", befehl], cwd=Path.home(), stdin=subprocess.DEVNULL, timeout=6 * 3600).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 1


# ------------------------------------------------------------ Sichern
def sichere(z, e=None, l=None, geheim=None):
    """Ein vollständiges Backup mit Probe. Gibt den neuen Stand zurück; ein Fehler ist auch darin vermerkt, solange sich etwas aufschreiben lässt."""
    e = e or lies()
    try:
        merke_stand(z["id"], versuch=time.time())
        aus = _sichere(z, e, l, geheim)
        merke_stand(z["id"], **aus)
        return aus
    except Abbruch:
        with contextlib.suppress(OSError):
            merke_stand(z["id"], ergebnis="abgebrochen", text="Du hast das Backup angehalten. Beim nächsten Mal geht es dort weiter.")
        raise
    except (Fehler, OSError) as f:
        f = f if isinstance(f, Fehler) else eigener_fehler(f)
        with contextlib.suppress(OSError):
            merke_stand(z["id"], ergebnis="fehler", text=str(f), art=f.art, fehlerzeit=time.time())
        raise f


def _sichere(z, e, l, geheim):
    zeige = l.zeige if l else lambda **_: None
    r = oeffne(z, geheim, e, l.abbruch if l else None)
    r.pruefe_passwort()
    r.ruf("unlock")         # entfernt nur Sperren, deren Vorgang nicht mehr lebt
    alle = quellen(e)
    fehlen = [q for q in alle if not os.path.exists(q)]
    if len(fehlen) == len(alle):
        raise Fehler("Keiner der gewählten Ordner ist da. Ist eine Platte nicht angesteckt?", "weg")
    if e["vorher"] and fuehre_aus(e["vorher"]):
        raise Fehler("Dein eigener Befehl vor dem Backup ist fehlgeschlagen. Es wurde nichts gesichert.")
    vorige = stand().get(z["id"], {})
    dazu, lose = verweise([q for q in alle if q not in fehlen], r.ort)
    # Führte eine Verknüpfung letztes Mal zu einem Ordner und jetzt ins Leere, fehlt vermutlich eine Platte.
    fehlen += [echt for v, echt in (vorige.get("verweise") or {}).items() if os.path.islink(v) and not os.path.exists(v) and echt not in fehlen]
    alle += [echt for echt in dazu.values() if echt not in alle]
    ohne, gruende = ausnahmen(e, r.ort, alle=alle)
    gruende += lose
    unlesbar, summe = [], {}

    def zeile(t):
        try:
            d = json.loads(t)
        except ValueError:
            return
        if d.get("message_type") == "status":
            zeige(schritt="sichern", anteil=round(d.get("percent_done", 0), 4), dateien=d.get("files_done", 0), alle=d.get("total_files", 0), bytes=d.get("bytes_done", 0), allebytes=d.get("total_bytes", 0), rest=d.get("seconds_remaining", 0))
        elif d.get("message_type") == "summary":
            summe.update(d)
    zeige(schritt="sichern", anteil=-1)
    try:
        code, _, fehl = r.ruf("backup", "--json", "--compression", e["dichte"], "--group-by", "host,tags", "--tag", MARKE, "--tag", "heim=" + marke(str(Path.home())),
                              *(f"--exclude={m}" for m in ohne), "--", *(q for q in alle if q not in fehlen), zeile=zeile)
    finally:
        if e["nachher"]:
            fuehre_aus(e["nachher"])
    rest = []
    for t in fehl.splitlines():
        try:
            d = json.loads(t)
        except ValueError:
            rest.append(t)
            continue
        if d.get("message_type") == "error":
            unlesbar.append(d.get("item") or (d.get("error") or {}).get("message", "") if isinstance(d.get("error"), dict) else d.get("item", ""))
        elif d.get("message_type") == "exit_error":
            rest.append(d.get("message", ""))
    if code not in (0, 3) or not summe.get("snapshot_id"):
        raise r.fehler("\n".join(rest) or fehl)
    kennung = summe["snapshot_id"]
    unlesbar = [u for u in dict.fromkeys(unlesbar) if u]
    aus = {"zeit": time.time(), "stand": kennung, "dateien": summe.get("total_files_processed", 0), "groesse": summe.get("total_bytes_processed", 0), "neu": summe.get("data_added", 0),
           "dauer": round(summe.get("total_duration", 0)), "unlesbar": unlesbar[:200], "unlesbarzahl": len(unlesbar), "fehlen": fehlen, "verweise": dazu, "art": "", "text": ""}
    weitere = []
    probe = probiere(r, kennung, e, zeige, weitere)
    bekannt = {*dazu, *(o for o, _ in gruende)}
    gruende += [(v, "verweis") for v in weitere if v not in bekannt and eigener(v) and not in_einem(os.path.realpath(v), [os.path.realpath(q) for q in alle])][:50]
    aus["ausgelassen"] = [list(g) for g in gruende]
    aus["probe"] = probe
    if probe["falsch"]:
        del aus["zeit"]         # das letzte gute Backup bleibt das von vorher
        merke_stand(z["id"], **aus)
        raise Fehler("Bei der Probe kam eine Datei anders zurück, als sie gesichert wurde. Verlass dich nicht auf dieses Backup und nimm eine andere Platte.", "kaputt")
    if z["art"] != "fern" and e["pruefen"] and time.time() - vorige.get("pruefung", 0) > e["pruefen"] * 86400:
        zeige(schritt="pruefen", anteil=-1)
        r.muss("check", "--read-data-subset=2G")
        aus["pruefung"] = time.time()
    # Ein plötzlich viel kleineres Backup deutet auf verlorene Dateien hin. Verglichen wird mit dem letzten vollen Stand, nicht mit dem letzten;
    # bis wieder genug da ist oder der Mensch zustimmt, bleibt jeder alte Stand liegen.
    voll = vorige.get("bestand") or vorige.get("dateien") or (frueherer_bestand(r, kennung) if e["ausduennen"] else 0)
    geschrumpft = voll > 50 and aus["dateien"] < voll * .5
    aus["geschrumpft"] = [voll, aus["dateien"]] if geschrumpft else []
    aus["bestand"] = voll if geschrumpft else aus["dateien"]
    aus["schrumpfzeit"] = (vorige.get("schrumpfzeit") if vorige.get("geschrumpft") else 0) or time.time() if geschrumpft else 0
    if e["ausduennen"] and not geschrumpft and not fehlen and code == 0:
        zeige(schritt="aufraeumen", anteil=-1)
        aus["geloescht"] = len(duenne_aus(r, e)["weg"])
    aus["frei"] = freier_platz(r.ort)
    aus["ergebnis"] = "teil" if unlesbar or fehlen or code == 3 or geschrumpft else "gut"
    return aus


def frueherer_bestand(r, ausser):
    """Wie viele Dateien der vorige Stand dieses Rechners hat; nach dem Neuverbinden kennt Rastona ihn nicht mehr."""
    s = next((s for s in r.staende("--host", socket.gethostname(), "--tag", f"{MARKE},heim={marke(str(Path.home()))}") if s["id"] != ausser and not s["id"].startswith(ausser)), None)
    n = 0

    def zeile(t):
        nonlocal n
        n += '"type":"file"' in t
    if s:
        r.muss("ls", "--json", "--no-lock", "--recursive", s["id"], zeile=zeile)
    return n


def schrumpfen_gewollt(kennung):
    """Der Mensch bestätigt, dass viele Dateien absichtlich fehlen."""
    s = stand().get(kennung, {})
    if s.get("geschrumpft"):
        merke_stand(kennung, geschrumpft=[], schrumpfzeit=0, bestand=s.get("dateien", 0), ergebnis="teil" if s.get("unlesbarzahl") or s.get("fehlen") else s.get("ergebnis") if s.get("ergebnis") == "fehler" else "gut")


def eng(pfad):
    f = freier_platz(str(pfad))
    return bool(f) and f[0] < 64_000_000


def freier_platz(pfad):
    if pfad.startswith("/"):
        with contextlib.suppress(OSError):
            s = os.statvfs(pfad)
            return [s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize]
    return []


def probiere(r, kennung, e, zeige=lambda **_: None, verweise_=None):
    """Holt zufällige Dateien aus dem Backup zurück und vergleicht sie mit den Originalen. verweise_ sammelt Verknüpfungen zu Ordnern."""
    zahl, gross = max(e["probe"], 1), 64_000_000
    zeige(schritt="proben", anteil=-1)
    wahl, n = [], 0

    def zeile(t):       # Zufallsauswahl ohne alles zu merken; bei Hunderttausenden Dateien zählt jede gesparte Zeile
        nonlocal n
        if verweise_ is not None and '"type":"symlink"' in t and "/." not in t and os.path.isdir(p := json.loads(t)["path"]):
            verweise_.append(p)
        if '"type":"file"' not in t:
            return
        n += 1
        if len(wahl) < zahl:
            wahl.append(t)
        elif (i := random.randrange(n)) < zahl:
            wahl[i] = t
    r.muss("ls", "--json", "--no-lock", "--recursive", kennung, zeile=zeile)
    dateien = [d for d in map(json.loads, wahl) if d.get("size", 0) <= gross and "\ufffd" not in d["path"]]
    aus = {"zeit": time.time(), "zahl": 0, "gleich": 0, "falsch": 0, "von": n}
    if not dateien:
        return aus
    zwischenordner().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="probe-", dir=zwischenordner()) as t:
        r.muss("restore", kennung, "--target", t, "--verify", *(f"--include={muster(d['path'])}" for d in dateien))
        for d in dateien:
            da, echt = t + d["path"], d["path"]
            if not os.path.isfile(da) or os.path.getsize(da) != d.get("size", 0):
                aus["falsch"] += 1
                continue
            aus["zahl"] += 1
            try:
                vorher = os.stat(echt)
                if abs(vorher.st_mtime - zeit_aus(d["mtime"])) > 1 or vorher.st_size != d.get("size", 0):
                    continue        # inzwischen geändert; restic hat den Inhalt mit --verify geprüft
                gleich = filecmp.cmp(da, echt, shallow=False)
                nachher = os.stat(echt)
            except OSError:
                continue
            if gleich:
                aus["gleich"] += 1
            elif (vorher.st_mtime_ns, vorher.st_ctime_ns) == (nachher.st_mtime_ns, nachher.st_ctime_ns):
                aus["falsch"] += 1
    return aus


def pruefe_alles(z, e=None, l=None, geheim=None):
    """Liest das ganze Backup und prüft jedes Teil. Dauert so lange, wie das Lesen der Platte dauert."""
    r = oeffne(z, geheim, e, l.abbruch if l else None)
    if l:
        l.zeige(schritt="pruefen", anteil=-1)
    try:
        r.muss("check", "--read-data")
    except Fehler as f:
        if f.art in ("kaputt", ""):
            merke_stand(z["id"], schaden=time.time())
            raise Fehler("Teile des Backups sind beschädigt. Lege bald ein neues Backup auf einer anderen Platte an.", "kaputt") from f
        raise
    merke_stand(z["id"], pruefung=time.time(), vollpruefung=time.time(), schaden=0)


def duenne_aus(r, e, nur_zeigen=False):
    """Löscht alte Stände nach den Regeln in „behalten“, nur die dieses Rechners und dieses Kontos."""
    b = e["behalten"]
    regeln = [f"--keep-{w}={b[k]}" for k, w in (("letzte", "last"), ("tage", "daily"), ("wochen", "weekly"), ("monate", "monthly"), ("jahre", "yearly")) if b[k]]
    aus = r.muss("forget", "--json", "--group-by", "host,tags", "--host", socket.gethostname(), "--tag", f"{MARKE},heim={marke(str(Path.home()))}", *regeln, *(["--dry-run", "--no-lock"] if nur_zeigen else ["--prune"]))
    gruppen = next((json.loads(t) for t in aus.splitlines() if t.startswith("[")), [])
    return {"weg": [zeit_aus(s["time"]) for g in gruppen for s in g.get("remove") or []], "bleibt": [zeit_aus(s["time"]) for g in gruppen for s in g.get("keep") or []]}


# ------------------------------------------------------------ Zurückholen
def freier_name(p, zusatz=""):
    """Ein Name, den es noch nicht gibt: „Bild.jpg“ -> „Bild (Backup 24.12.2026).jpg“ -> „… 2“"""
    p = Path(p)
    stamm, endung = (p.name, "") if p.is_dir() and not p.is_symlink() or p.suffix == p.name else (p.stem, p.suffix)
    if stamm.endswith(".tar"):
        stamm, endung = stamm[:-4], ".tar" + endung
    for n in range(0 if not zusatz else 1, 10_000):
        name = p.name if n == 0 else f"{stamm}{zusatz}{'' if n == 1 and zusatz else ' ' + str(n + 1 - bool(zusatz))}{endung}"
        if not os.path.lexists(p.with_name(name)):
            return p.with_name(name)
    raise Fehler("Es gibt schon zu viele Dateien mit diesem Namen.")


def verlege(quelle, ziel):
    """Verschiebt, ohne je etwas Vorhandenes zu ersetzen. FileExistsError, wenn dort schon etwas liegt."""
    if os.path.lexists(ziel):
        raise FileExistsError(errno.EEXIST, "schon da", ziel)
    s = os.lstat(quelle)
    ordner = os.path.isdir(quelle) and not os.path.islink(quelle)
    if ordner and s.st_mode & 0o200 == 0:        # ein schreibgeschützter Ordner lässt sich sonst nicht umhängen
        os.chmod(quelle, s.st_mode | 0o700)
    try:
        if ordner:
            os.rename(quelle, ziel)     # scheitert von selbst an einem nicht leeren Ordner
        else:
            try:
                os.link(quelle, ziel, follow_symlinks=False)
                os.unlink(quelle)
            except FileExistsError:
                raise
            except OSError:         # FAT kennt keine zweiten Namen
                os.rename(quelle, ziel)
    except OSError as f:
        if f.errno != errno.EXDEV:
            raise
        shutil.move(quelle, ziel)
    if ordner and s.st_mode & 0o200 == 0:
        os.chmod(ziel, s.st_mode & 0o7777)


def gleich(a, b):
    if os.path.islink(a) or os.path.islink(b):
        return os.path.islink(a) and os.path.islink(b) and os.readlink(a) == os.readlink(b)
    return os.path.isfile(a) and os.path.isfile(b) and filecmp.cmp(a, b, shallow=False)


def in_papierkorb(pfad):
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    try:
        return bool(Gio.File.new_for_path(pfad).trash(None))
    except GLib.Error:
        return False


def fuege_ein(quelle, ziel, bei, zusatz, z):
    """Legt den Inhalt von quelle nach ziel. bei: beide, ersetzen oder fehlende. z zählt mit."""
    if not os.path.lexists(ziel):
        try:
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            verlege(quelle, ziel)
            z["neu"] += 1
            return
        except FileExistsError:
            pass
    if os.path.isdir(quelle) and not os.path.islink(quelle) and os.path.isdir(ziel):
        os.chmod(quelle, os.stat(quelle).st_mode | 0o700)
        for n in sorted(os.listdir(quelle)):
            fuege_ein(os.path.join(quelle, n), os.path.join(ziel, n), bei, zusatz, z)
        return
    if gleich(quelle, ziel):
        z["schonda"] += 1
        return
    if bei == "fehlende":
        z["gelassen"] += 1
        return
    if bei == "ersetzen" and in_papierkorb(ziel):
        verlege(quelle, ziel)
        z["ersetzt"] += 1
        return
    verlege(quelle, str(freier_name(ziel, zusatz)))
    z["daneben"] += 1


def heimwaerts(pfad, altes_heim, heim=None):
    """Auf einem neuen Rechner heißt der eigene Ordner vielleicht anders."""
    heim = heim or str(Path.home())
    if altes_heim and altes_heim != heim and (pfad == altes_heim or pfad.startswith(altes_heim.rstrip("/") + "/")):
        return heim + pfad[len(altes_heim.rstrip("/")):]
    return pfad


def wirkliche(wurzel, pfad):
    """Die Pfade unter wurzel, die pfad meint. Nur bei Namen, die kein UTF-8 sind (U+FFFD), muss dafür nachgesehen werden."""
    if "\ufffd" not in pfad:
        return [pfad] if os.path.lexists(wurzel + pfad) else []
    aus = [""]
    for teil in pfad.strip("/").split("/"):
        form = re.compile(b".".join(re.escape(t.encode()) for t in teil.split("\ufffd")), re.S)
        aus = [f"{a}/{n}" for a in aus if os.path.isdir(f"{wurzel}{a}") for n in os.listdir(f"{wurzel}{a}") if form.fullmatch(os.fsencode(n))]
    return aus


def gemeinsamer(pfade):
    """Der Ordner, in dem alle gewählten Dinge liegen"""
    eltern = [os.path.dirname(p) or "/" for p in pfade]
    return os.path.commonpath(eltern)


def raeume_weg(ordner):
    """Entfernt den eigenen Zwischenordner, auch wenn schreibgeschützte Ordner darin liegen."""
    for w, _, _ in os.walk(ordner):
        with contextlib.suppress(OSError):
            os.chmod(w, 0o700)
    shutil.rmtree(ordner, ignore_errors=True)


def merkort():
    return zwischenordner() / "backup-zwischen.json"


def berge():
    """Wurde ein Zurückholen abgeschossen, liegt sein Zwischenordner noch unsichtbar herum. Er bekommt einen Namen, den man findet."""
    d = lies_json(merkort())
    p = Path(str(d.get("ordner") or "/"))
    if p.name.startswith((HOLNAME, ".kniff-holen-")) and p.is_dir() and not p.is_symlink():
        os.rename(p, freier_name(p.with_name("Zurückgeholt (unvollständig)")))
    if d:
        merkort().unlink(missing_ok=True)


def hole(z, kennung, pfade, wohin="", bei="beide", e=None, l=None, geheim=None):
    """Holt pfade aus einem Stand zurück: in einen neuen Ordner unter wohin, oder mit wohin="" an den alten Platz."""
    zeige = l.zeige if l else lambda **_: None
    r = oeffne(z, geheim, e, l.abbruch if l else None)
    s = next((s for s in r.staende() if s["id"].startswith(kennung) or kennung == "latest"), None)
    if not s:
        raise Fehler("Diesen Stand gibt es nicht mehr.")
    pfade = [p.rstrip("/") or "/" for p in pfade] or list(s["pfade"])
    pfade = [p for p in pfade if not any(p != q and (q == "/" or p.startswith(q + "/")) for q in pfade)]
    zeige(schritt="nachsehen", anteil=-1)
    soll = {"zahl": 0, "bytes": 0, "gefunden": set()}
    lose = []

    def je(d):
        dazu = [p for p in pfade if p == "/" or d["path"] == p or d["path"].startswith(p + "/")]
        soll["gefunden"].update(dazu)
        if dazu and d["type"] != "dir":
            soll["zahl"] += 1
            soll["bytes"] += d.get("size", 0)
            if d["type"] == "symlink" and (d["path"] in pfade or os.path.dirname(d["path"]) in s["pfade"]):
                lose.append(d["path"])

    def zaehle_soll():
        r.inhalt(s["id"], *dict.fromkeys(p if "\ufffd" not in p else p[:p.index("\ufffd")].rpartition("/")[0] or "/" for p in pfade if p != "/"), alles=True, je=je)
    zaehle_soll()
    if lose and (echte := verknuepfte(r, s, lose, pfade)):         # die echten Ordner hinter den Verknüpfungen gehören dazu
        pfade += echte
        soll.update(zahl=0, bytes=0)
        zaehle_soll()
    if not soll["gefunden"]:
        raise Fehler("Das ist in diesem Stand nicht enthalten.")
    alt = not wohin
    basis = gemeinsamer(pfade) if pfade != ["/"] else "/"
    platz = Path(heimwaerts(basis, s["heim"])) if alt else Path(wohin).expanduser().absolute()
    while not platz.is_dir() or not os.access(platz, os.W_OK):       # den nächsten Ordner nehmen, in dem Rastona schreiben darf
        if platz == platz.parent or not alt:
            platz = Path.home()
            break
        platz = platz.parent
    frei = os.statvfs(platz)
    if soll["bytes"] * 1.02 + 50_000_000 > frei.f_bavail * frei.f_frsize:
        raise Fehler("Dafür ist nicht genug Platz frei. Hole weniger auf einmal zurück oder wähle eine andere Platte.", "voll")
    berge()
    zwischen = tempfile.mkdtemp(prefix=HOLNAME, dir=platz)
    with contextlib.suppress(OSError):
        zwischenordner().mkdir(parents=True, exist_ok=True)
        einstellungen.sichere(merkort(), {"ordner": zwischen})
    vom = time.strftime("%d.%m.%Y %H-%M", time.localtime(s["zeit"]))
    fertig = threading.Event()

    def zaehle():       # restic 0.16 sagt beim Zurückholen nicht, wie weit es ist
        while not fertig.wait(1):
            n = 0
            for w, _, ds in os.walk(zwischen):
                for d in ds:
                    with contextlib.suppress(OSError):
                        n += os.lstat(os.path.join(w, d)).st_blocks * 512
            zeige(anteil=min(.99, n / soll["bytes"]) if soll["bytes"] else -1)
    zeige(schritt="holen", anteil=0, alle=soll["zahl"], allebytes=soll["bytes"])
    threading.Thread(target=zaehle, daemon=True).start()
    aufheben = False
    aus = {"dateien": 0, "soll": soll["zahl"], "ort": "", "neu": 0, "schonda": 0, "gelassen": 0, "ersetzt": 0, "daneben": 0, "unvollstaendig": False, "text": ""}
    try:
        try:
            code, _, fehl = r.ruf("restore", s["id"], "--target", zwischen, "--verify", *(f"--include={muster(p)}" for p in pfade if p != "/"))
        finally:
            fertig.set()
        aus["dateien"] = sum(len(ds) + sum(os.path.islink(os.path.join(w, o)) for o in os_) for w, os_, ds in os.walk(zwischen))
        if code or aus["dateien"] < soll["zahl"]:
            if not aus["dateien"]:
                raise r.fehler(fehl, zwischen)
            # Lieber einen Teil als nichts; aber nicht zwischen die guten Dateien mischen.
            aus.update(unvollstaendig=True, text=str(r.fehler(fehl, zwischen)) if code else "", grund=fehl[-2000:])
            alt = False
        inhalt = Path(zwischen + basis)
        zeige(schritt="einsortieren", anteil=-1)
        if alt:
            aufheben = True         # ab hier könnte ein Fehler noch nicht einsortierte Dateien zurücklassen
            for p in sorted(pfade, key=lambda p: not in_einem(p, [s["heim"]] if s["heim"] else ["/"])):      # was außerhalb des eigenen Ordners liegt, zuletzt
                for echt in wirkliche(zwischen, p):
                    fuege_ein(zwischen + echt if echt != "/" else zwischen, heimwaerts(echt, s["heim"]), bei, f" (Backup {vom})", aus)
            aufheben = False
            aus["ort"] = heimwaerts(basis, s["heim"])
        else:
            ordner = freier_name(platz / (f"Zurückgeholt {vom}" + (" (unvollständig)" if aus["unvollstaendig"] else "")))
            verlege(str(inhalt), str(ordner))
            os.chmod(ordner, 0o700)
            aus["ort"] = str(ordner)
    except OSError as f:
        if aufheben:
            ordner = freier_name(platz / f"Zurückgeholt {vom} (Rest)")
            os.rename(zwischen, ordner)
            raise Fehler(f"Nicht alles ließ sich einsortieren ({f.strerror}). Der Rest liegt in „{ordner}“.") from f
        raise Fehler(f"Das ließ sich nicht zurückholen: {f.strerror}", "voll" if f.errno in (errno.ENOSPC, errno.EDQUOT) else "") from f
    finally:
        if os.path.isdir(zwischen):
            raeume_weg(zwischen)
        with contextlib.suppress(OSError):
            merkort().unlink(missing_ok=True)
    return aus


def verknuepfte(r, s, lose, pfade):
    """Welche mitgesicherten Ordner hinter den Verknüpfungen in lose stecken. Wohin eine zeigt, verrät restic erst beim Zurückholen."""
    offen = [q for q in s["pfade"] if not in_einem(q, pfade)]
    if not offen:
        return []
    aus = []
    with contextlib.suppress(OSError):
        zwischenordner().mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="verweise-", dir=zwischenordner()) as t:
            r.muss("restore", s["id"], "--target", t, *(f"--include={muster(p)}" for p in lose))
            for p in lose:
                if os.path.islink(t + p):
                    echt = os.path.normpath(os.path.join(os.path.dirname(p), os.readlink(t + p)))
                    aus += [q for q in offen if q in (echt, os.path.realpath(echt)) and q not in aus]
    return aus


def fassungen(r, pfad):
    """Alle verschiedenen früheren Fassungen einer Datei oder eines Ordners, die neueste zuerst: [{stand, zeit, pfad, groesse, geaendert, ordner}]"""
    aus, letzte = [], None
    roh = json.loads(r.muss("find", "--json", "--no-lock", "--", muster(os.path.basename(pfad))) or "[]")
    staende = {s["id"]: s for s in r.staende()}
    treffer = {}
    for t in roh:
        s = staende.get(t["snapshot"])
        for m in t.get("matches") or []:
            if s and heimwaerts(m["path"], s["heim"]) in (pfad, os.path.realpath(pfad)):
                treffer[s["id"]] = m
    for k in sorted(treffer, key=lambda k: staende[k]["zeit"]):
        m = treffer[k]
        jetzt = (m.get("size", 0), m["mtime"], m["type"])
        if jetzt != letzte or m["type"] == "dir":
            aus.append({"stand": k, "zeit": staende[k]["zeit"], "pfad": m["path"], "groesse": m.get("size", 0), "geaendert": zeit_aus(m["mtime"]), "ordner": m["type"] == "dir"})
        letzte = jetzt
    return aus[::-1]


def finde(r, wort, stand_id=""):
    """Dateien und Ordner, in deren Namen das Wort vorkommt; je Pfad nur der neueste Stand."""
    roh = json.loads(r.muss("find", "--json", "--no-lock", "--ignore-case", *(["--snapshot", stand_id] if stand_id else []), f"*{muster(wort)}*") or "[]")
    staende, aus = {s["id"]: s for s in r.staende()}, {}
    for t in sorted((t for t in roh if t["snapshot"] in staende), key=lambda t: -staende[t["snapshot"]]["zeit"]):
        for m in t.get("matches") or []:
            aus.setdefault(m["path"], {"stand": t["snapshot"], "zeit": staende[t["snapshot"]]["zeit"], "pfad": m["path"], "groesse": m.get("size", 0), "geaendert": zeit_aus(m["mtime"]), "ordner": m["type"] == "dir"})
    return list(aus.values())


# ------------------------------------------------------------ Terminal
HILFE = """rastona backup – Backup deiner Dateien

  rastona backup                         öffnet das Fenster
  rastona backup jetzt [NAME]            sichert sofort, danach kommt die Probe
  rastona backup stand                   wann zuletzt gesichert wurde und ob die Probe stimmte
  rastona backup liste [NAME]            alle gesicherten Stände
  rastona backup holen STAND [PFAD ...] --nach ORDNER
                                       holt in einen neuen Ordner zurück; „latest“ ist der neueste Stand
  rastona backup holen STAND [PFAD ...] --alter-platz [--fehlende | --ersetzen]
                                       an den alten Platz; ohne Zusatz bleiben bei Unterschieden beide Fassungen,
                                       mit --ersetzen kommt die jetzige in den Papierkorb
  rastona backup pruefen [NAME]          liest das ganze Backup und prüft jedes Teil
  rastona backup fassungen DATEI         zeigt frühere Fassungen im Fenster
  rastona backup restic [NAME] -- ...    ruft restic mit Adresse und Passwort dieses Backups auf

Rückgabewert: 0 gut, 1 Fehler, 3 gesichert, aber einige Dateien fehlen, 4 es läuft schon eines, 130 angehalten.
"""


def groesse(n):
    for e in ("B", "kB", "MB", "GB", "TB"):
        if n < 1000 or e == "TB":
            return f"{n:.0f} {e}" if n >= 100 or e == "B" else f"{n:.1f} {e}".replace(".", ",")
        n /= 1000


def wann_text(t):
    return time.strftime("%d.%m.%Y um %H:%M", time.localtime(t)) if t else "noch nie"


def probentext(p):
    return "keine Datei zum Vergleichen" if not p.get("zahl") else f"{p['zahl']} zufällige Dateien zurückgeholt und geprüft"


def main(a):
    """Der Teil ohne Fenster. None heißt: Das Fenster soll aufgehen."""
    if not a or a[0] in ("fassungen", "rueckweg", "--fenster"):
        return None
    if a[0] in ("-h", "--help", "hilfe"):
        print(HILFE)
        return 0
    was, still = a[0], "--still" in a
    geheim = json.loads(sys.stdin.readline()) if "--geheim" in a else None       # vom Fenster, wenn es keinen Schlüsselbund gibt
    a = [x for x in a[1:] if x not in ("--still", "--geheim")]
    try:
        e = lies()
        if was == "stand":
            for z in e["ziele"]:
                s = stand().get(z["id"], {})
                print(f"{z['name']}: zuletzt {wann_text(s.get('zeit'))}" + (f", Probe: {probentext(s['probe'])}" if s.get("probe") else "") + (f"\n  {s['text']}" if s.get("text") else ""))
            if not e["ziele"]:
                print("Es ist noch kein Backup eingerichtet. Mit „rastona backup“ geht es los.")
            return 0
        if was == "restic":
            name, mehr = (a[:a.index("--")], a[a.index("--") + 1:]) if "--" in a else ([], a)
            r = oeffne(ziel(name[0] if name else None, e), geheim, e, fragen=True)
            p = r.starte(mehr)
            leser = threading.Thread(target=lambda: shutil.copyfileobj(p.stderr, sys.stderr.buffer))
            leser.start()
            shutil.copyfileobj(p.stdout, sys.stdout.buffer)
            leser.join()
            return p.wait()
        if was not in ("jetzt", "liste", "pruefen", "holen"):
            print(HILFE, file=sys.stderr)
            return 1
        if was == "liste":
            for s in oeffne(ziel(a[0] if a else None, e), geheim, e, fragen=True).staende():
                print(s["id"][:8], wann_text(s["zeit"]), s["rechner"], *s["pfade"], sep="  ")
            return 0
        if was == "holen":
            wahl = {k: (a.pop(i + 1), a.pop(i))[0] for k in ("--nach", "--ziel") if k in a and (i := a.index(k)) + 1 < len(a)}
            marken = {x for x in a if x in ("--alter-platz", "--fehlende", "--ersetzen")}
            rest = [x for x in a if x not in marken]
            if not rest or any(x.startswith("--") for x in rest) or ("--nach" in wahl) == ("--alter-platz" in marken):
                print(HILFE, file=sys.stderr)
                return 1
            z = ziel(wahl.get("--ziel"), e)
        else:
            z = ziel(a[0] if a else None, e)
        with Lauf(was, z, still) as l:
            for s in (signal.SIGINT, signal.SIGTERM):
                signal.signal(s, lambda *_: l.abbruch.set())
            if was == "pruefen":
                pruefe_alles(z, e, l, geheim)
                print("Das ganze Backup ist in Ordnung.")
                return 0
            if was == "holen":
                aus = hole(z, rest[0], [os.path.abspath(p) for p in rest[1:]], os.path.abspath(wahl["--nach"]) if "--nach" in wahl else "",
                           "ersetzen" if "--ersetzen" in marken else "fehlende" if "--fehlende" in marken else "beide", e, l, geheim)
                with contextlib.suppress(OSError):
                    einstellungen.sichere(zwischenordner() / "backup-geholt.json", {**aus, "zeit": time.time(), "pid": os.getpid()})
                print(("Unvollständig: " if aus["unvollstaendig"] else "") + f"{aus['dateien']} von {aus['soll']} Dateien zurückgeholt nach {aus['ort']}")
                return 3 if aus["unvollstaendig"] else 0
            aus = sichere(z, e, l, geheim)
            print(f"Gesichert: {aus['dateien']} Dateien, {groesse(aus['groesse'])}, davon neu {groesse(aus['neu'])}. Probe: {probentext(aus['probe'])}.")
            for u in aus["unlesbar"]:
                print("  nicht lesbar:", u, file=sys.stderr)
            for f in aus["fehlen"]:
                print("  nicht da:", f, file=sys.stderr)
            return 0 if aus["ergebnis"] == "gut" else 3
    except Abbruch:
        print("Angehalten.", file=sys.stderr)
        return 130
    except (Fehler, OSError) as f:
        f = f if isinstance(f, Fehler) else eigener_fehler(f)
        if was == "holen":
            with contextlib.suppress(OSError):
                einstellungen.sichere(zwischenordner() / "backup-geholt.json", {"fehler": str(f), "art": f.art, "zeit": time.time(), "pid": os.getpid()})
        print(f, file=sys.stderr)
        return 4 if f.art == "belegt" else 1


def nutzer():
    return getpass.getuser()
