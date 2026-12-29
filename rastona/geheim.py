"""Geheimfächer: verschlüsselte Ordner mit gocryptfs. Ohne Oberfläche, damit auch Dateien, Leiste und Sitzung sie benutzen können.

Aufbau eines Fachs „Tagebuch“ in ~/Geheimfächer:
  Tagebuch.geheim/daten         der verschlüsselte Inhalt mit gocryptfs.conf (Schlüssel, geschützt durch das Passwort)
  Tagebuch.geheim/rettung.conf  derselbe Schlüssel, geschützt durch den Rettungsschlüssel
  Tagebuch.geheim/LIES MICH.txt wie es ohne Rastona geht
  Tagebuch/                     der offene Inhalt; diesen Ordner gibt es nur, solange das Fach offen ist
Passwörter gehen nur über Pipes an gocryptfs, nie auf die Befehlszeile und nie in Dateien.
"""
import errno
import filecmp
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from . import einstellungen

ENDUNG = ".geheim"
FALSCH = 12         # gocryptfs: Passwort stimmt nicht
ZEITEN = (0, 10, 30, 60, 240)
VORGABEN = {"zu_nach": 60, "beim_sperren": False, "nurlesen": False, "merken": False}
LIESMICH = """Das hier ist ein Geheimfach: ein verschlüsselter Ordner, angelegt mit Rastona.

Bitte nichts in „daten“ ändern oder löschen, sonst ist der Inhalt verloren.
Zum Sichern oder Umziehen diesen ganzen Ordner kopieren, am besten bei geschlossenem Fach.

Öffnen mit Rastona:   „Verschlüsseln“ starten, dann „Vorhandenes Fach öffnen“.
Öffnen ohne Rastona:  Das freie Programm gocryptfs genügt. Im Terminal, in diesem Ordner:

  mkdir ~/offen
  gocryptfs daten ~/offen                          mit dem Passwort
  gocryptfs -config rettung.conf daten ~/offen     mit dem Schlüssel vom Rettungszettel (große Buchstaben, ohne Striche)
  fusermount -u ~/offen                            wieder schließen
"""


class Fehler(Exception):
    """Der Text ist für den Menschen vor dem Bildschirm."""


class Falsch(Fehler):
    """Das Passwort oder der Schlüssel passt nicht."""


class Belegt(Fehler):
    """Etwas ist noch offen. programme: Namen der Programme."""

    def __init__(self, text, programme=()):
        super().__init__(text)
        self.programme = list(programme)


def geht():
    return shutil.which("gocryptfs") is not None and entmounter() is not None


def entmounter():
    return shutil.which("fusermount3") or shutil.which("fusermount")


def heimat():
    return Path.home() / "Geheimfächer"


def datei():
    return einstellungen.ordner() / "geheim.json"


# ---------------------------------------------------------------- Aufrufe
def rufe(a, *geheimes, frist=180):
    """gocryptfs mit je einer Zeile Eingabe pro Passwort. Gibt (Ergebniszahl, Meldung) zurück."""
    if any("\n" in g or "\r" in g or "\0" in g for g in geheimes):
        raise Fehler("Ein Passwort darf keinen Zeilenumbruch enthalten.")
    # Der Hintergrunddienst von gocryptfs behielte eine Pipe offen; deshalb gehen Meldungen in eine namenlose Datei.
    with tempfile.TemporaryFile() as aus:
        try:
            r = subprocess.run(["gocryptfs", *map(str, a)], input="".join(g + "\n" for g in geheimes).encode(), stdout=aus, stderr=subprocess.STDOUT, timeout=frist,
                               env={**os.environ, "LC_ALL": "C.UTF-8"}, cwd="/")
        except FileNotFoundError:
            raise Fehler("Dafür fehlt der Baustein „gocryptfs“.") from None
        except subprocess.TimeoutExpired:
            raise Fehler("Das hat zu lange gedauert. Versuche es noch einmal.") from None
        aus.seek(0)
        return r.returncode, aus.read().decode("utf-8", "replace").strip()


def pruefe_ergebnis(r, was):
    code, text = r
    if code == FALSCH:
        raise Falsch("Das passt nicht. Achte auf große und kleine Buchstaben.")
    if code:
        letzte = re.sub(r"\x1b\[[0-9;]*m", "", text.splitlines()[-1]) if text else f"Fehler {code}"
        raise Fehler(f"{was} ({letzte})")


# ---------------------------------------------------------------- Welche Fächer gibt es?
def mounts(text=None):
    """Offene Fächer: offener Ordner -> verschlüsselter Ordner"""
    if text is None:
        try:
            text = Path("/proc/self/mounts").read_text("utf-8", "surrogateescape")
        except OSError:
            return {}
    aus = {}
    for z in text.splitlines():
        t = z.split(" ")
        if len(t) > 2 and t[2] == "fuse.gocryptfs":
            quelle, ort = (re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), x) for x in t[:2])
            aus[ort] = quelle
    return aus


def im_fach(pfad, offene=None):
    """Der offene Ordner des Fachs, in dem pfad liegt, sonst leer."""
    p = str(pfad)
    return next((o for o in (mounts() if offene is None else offene) if p == o or p.startswith(o + "/")), "")


def daten(ort):
    """Der Ordner mit gocryptfs.conf: ort/daten bei eigenen Fächern, ort selbst bei fremden; None, wenn es kein Fach ist."""
    for d in (Path(ort) / "daten", Path(ort)):
        if (d / "gocryptfs.conf").is_file():
            return d
    return None


def ist_fach(ort):
    return daten(ort) is not None


def lies():
    try:
        roh = json.loads(datei().read_text("utf-8"))["faecher"]
        return [{**VORGABEN, **{k: v for k, v in f.items() if k in VORGABEN and type(v) is type(VORGABEN[k])}, "ort": f["ort"], "name": f["name"]}
                for f in roh if isinstance(f, dict) and isinstance(f.get("ort"), str) and f["ort"].startswith("/") and gueltiger_name(f.get("name"))]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def schreibe(faecher):
    datei().parent.mkdir(parents=True, exist_ok=True)
    einstellungen.sichere(datei(), {"faecher": faecher})


def gueltiger_name(n):
    return isinstance(n, str) and 0 < len(n) <= 60 and n == n.strip() and not re.search(r"[/\x00-\x1f]", n) and n[0] != "." and not n.endswith(ENDUNG)


def liste():
    """Alle bekannten Fächer. Was neu in ~/Geheimfächer liegt (etwa aus einem Backup), kommt von selbst dazu."""
    alle = lies()
    da = {f["ort"] for f in alle}
    try:
        for p in sorted(heimat().iterdir()):
            if p.name.endswith(ENDUNG) and str(p) not in da and ist_fach(p):
                alle.append({**VORGABEN, "ort": str(p), "name": p.name[:-len(ENDUNG)]})
    except OSError:
        pass
    offene = mounts()
    for f in alle:
        d = daten(f["ort"])
        f["da"] = d is not None
        namen = {x.replace(",", "_") for x in (str(d), os.path.realpath(d))} if d else ()       # so nennt gocryptfs die Quelle
        f["offen"] = next((o for o, q in offene.items() if q.replace(",", "_") in namen and "/rastona-fach-" not in o), "")
        f["zettel"] = d is not None and (Path(f["ort"]) / "rettung.conf").is_file()
    return alle


def finde(ort):
    ort = os.path.abspath(ort)
    return next((f for f in liste() if f["ort"] == ort or f["name"] == Path(ort).name and not ist_fach(ort)), None)


def merke(ort, **werte):
    alle = lies()
    f = next((f for f in alle if f["ort"] == ort), None)
    if not f:
        f = {**VORGABEN, "ort": ort, "name": Path(ort).name.removesuffix(ENDUNG)}
        alle.append(f)
    f.update(werte)
    schreibe(alle)


def vergiss(ort):
    """Nimmt ein Fach aus der Liste. Der verschlüsselte Ordner bleibt, wo er ist."""
    schreibe([f for f in lies() if f["ort"] != ort])


# ---------------------------------------------------------------- Anlegen
def freier_ort(name, wo=None):
    if not gueltiger_name(name):
        raise Fehler("Dieser Name geht nicht. Er darf keinen Schrägstrich enthalten und nicht mit einem Punkt anfangen.")
    ort = Path(wo or heimat()) / (name + ENDUNG)
    if ort.exists() or not wo and (heimat() / name).exists():
        raise Fehler(f"„{name}“ gibt es schon. Nimm einen anderen Namen.")
    return ort


def lege_an(name, passwort, rettungsschluessel="", wo=None, **bastler):
    """Legt ein Fach an und gibt seinen Ordner zurück. Schlägt etwas fehl, bleibt nichts Halbes liegen."""
    ort = freier_ort(name, wo)
    eigene_heimat = not wo
    if eigene_heimat:
        heimat().mkdir(mode=0o700, exist_ok=True)
    elif not ort.parent.is_dir():
        raise Fehler("Den gewählten Ordner gibt es nicht.")
    n = int(bastler.get("scryptn", 16))
    if not 14 <= n <= 24:
        raise Fehler("Die Rechenstufe muss zwischen 14 und 24 liegen.")
    a = ["-init", "-q", "-scryptn", str(n)]
    a += [s for k, s in (("xchacha", "-xchacha"), ("aessiv", "-aessiv"), ("klarnamen", "-plaintextnames")) if bastler.get(k)]
    if bastler.get("xchacha") and bastler.get("aessiv"):
        raise Fehler("XChaCha20 und AES-SIV gehen nicht zugleich.")
    bau = Path(tempfile.mkdtemp(prefix=".rastona-", dir=ort.parent))
    try:
        d = bau / "daten"
        d.mkdir(mode=0o700)
        pruefe_ergebnis(rufe([*a, "--", d], passwort), "Das Geheimfach ließ sich nicht anlegen.")
        if rettungsschluessel:
            mache_rettung(bau, passwort, rettungsschluessel)
        (bau / "LIES MICH.txt").write_text(LIESMICH, "utf-8")
        pruefe_schluessel(d, d / "gocryptfs.conf", passwort)
        try:
            os.rename(bau, ort)
        except OSError as f:
            raise Fehler(f"Das Geheimfach ließ sich nicht anlegen. ({grund(f)})") from None
    except BaseException:
        shutil.rmtree(bau, ignore_errors=True)
        raise
    merke(str(ort), name=name)
    return str(ort)


def neue_conf(d, quelle, alt, neu):
    """Eine Schlüsseldatei, die sich mit „neu“ statt „alt“ öffnen lässt, geprüft und auf der Platte. Gibt ihren Pfad zurück."""
    fd, name = tempfile.mkstemp(prefix=".rastona-", suffix=".conf", dir=Path(d).parent)
    neuer = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(Path(quelle).read_bytes())
        pruefe_ergebnis(rufe(["-passwd", "-q", "-config", neuer, "--", d], alt, neu), "Das Passwort ließ sich nicht ändern.")
        pruefe_schluessel(d, neuer, neu)
        with open(neuer, "rb") as f:
            os.fsync(f.fileno())
        return neuer
    except BaseException:
        neuer.unlink(missing_ok=True)
        raise


def pruefe_schluessel(d, conf, passwort):
    """Öffnet das Fach probeweise zum Lesen an einer Stelle, die sonst niemand sieht."""
    basis = os.environ.get("XDG_RUNTIME_DIR")
    with tempfile.TemporaryDirectory(prefix="rastona-fach-", dir=basis if basis and os.path.isdir(basis) else None) as t:
        pruefe_ergebnis(rufe(["-q", "-nosyslog", "-ro", "-config", conf, "--", d, t], passwort), "Die Probe ist gescheitert.")
        for _ in range(20):
            if not subprocess.run([entmounter(), "-u", t], capture_output=True).returncode:
                break
            time.sleep(.1)


def mache_rettung(ort, passwort, schluessel):
    d = daten(ort)
    if d == Path(ort):
        raise Fehler("Dieses Fach stammt nicht von Rastona. Ein Rettungszettel geht hier nicht.")
    os.replace(neue_conf(d, d / "gocryptfs.conf", passwort, schluessel), Path(ort) / "rettung.conf")


def aendere_passwort(ort, alt, neu, mit_zettel=False):
    """mit_zettel: „alt“ ist der Rettungsschlüssel. Der Zettel bleibt in beiden Fällen gültig."""
    d = daten(ort)
    if not d:
        raise Fehler("Das Geheimfach ist nicht zu finden.")
    quelle = Path(ort) / "rettung.conf" if mit_zettel else d / "gocryptfs.conf"
    if not quelle.is_file():
        raise Fehler("Zu diesem Fach gibt es keinen Rettungszettel.")
    neuer = neue_conf(d, quelle, alt, neu)
    os.chmod(neuer, 0o400)
    os.replace(neuer, d / "gocryptfs.conf")


# ---------------------------------------------------------------- Öffnen und schließen
def oeffne(f, passwort, mit_zettel=False, ziel=None):
    """Öffnet ein Fach und gibt den offenen Ordner zurück. Lag dort schon etwas Unverschlüsseltes, steht dessen neuer Ort in f["beiseite"]."""
    d = daten(f["ort"])
    if not d:
        raise Fehler("Der verschlüsselte Ordner ist gerade nicht da. Liegt er auf einem Laufwerk, das nicht angesteckt ist?")
    schon = next((x["offen"] for x in liste() if x["ort"] == f["ort"]), "")
    if schon:
        return schon
    ziel = Path(ziel or heimat() / f["name"])
    ziel.parent.mkdir(mode=0o700, exist_ok=True)
    raeume(ziel)
    if os.path.lexists(ziel):       # hier hat jemand ohne Fach etwas abgelegt: nicht darüberlegen, sonst wäre es unsichtbar
        n = 1
        while os.path.lexists(weg := ziel.with_name(f"{ziel.name} (nicht verschlüsselt{f' {n}' if n > 1 else ''})")):
            n += 1
        os.rename(ziel, weg)
        f["beiseite"] = str(weg)
    ziel.mkdir(mode=0o700)
    fd = os.open(ziel, os.O_RDONLY | os.O_DIRECTORY)
    try:
        a = ["-q", "-nosyslog"] + (["-ro"] if f.get("nurlesen") else []) + (["-idle", f"{f['zu_nach']}m"] if f.get("zu_nach") else [])
        a += ["-config", Path(f["ort"]) / "rettung.conf"] if mit_zettel else []
        pruefe_ergebnis(rufe([*a, "--", d, ziel], passwort), "Das Geheimfach ging nicht auf.")
        # Der leere Ordner darunter wird schreibgeschützt: Schließt sich das Fach von selbst, landet nichts unverschlüsselt an seiner Stelle.
        os.fchmod(fd, 0o500)
    except BaseException:
        os.close(fd)
        fd = -1
        raeume(ziel)
        raise
    finally:
        if fd >= 0:
            os.close(fd)
    return str(ziel)


def raeume(ziel):
    """Entfernt den leeren Ordner eines geschlossenen Fachs. Ein voller bleibt."""
    if str(ziel) not in mounts():
        try:
            os.rmdir(ziel)
        except OSError:
            pass


def raeume_alle():
    for f in liste():
        if not f["offen"]:
            raeume(heimat() / f["name"])


def benutzer(ort, wurzel="/proc"):
    """Namen der eigenen Programme, die in diesem Ordner etwas offen haben."""
    aus = set()
    for p in Path(wurzel).iterdir():
        if not p.name.isdigit() or int(p.name) == os.getpid():
            continue
        try:
            ziele = [os.readlink(p / "cwd")] + [os.readlink(x) for x in (p / "fd").iterdir()]
            if any(z == ort or z.startswith(ort + "/") for z in ziele):
                aus.add((p / "comm").read_text().strip())
        except OSError:
            continue
    return sorted(aus)


def vorschauen():
    """Vorschaubilder aus offenen Fächern liegen hier im Arbeitsspeicher, nicht auf der Festplatte. Leer, wenn es dafür keinen Ort gibt."""
    o = os.environ.get("XDG_RUNTIME_DIR", "")
    return os.path.join(o, "rastona-vorschau") if os.path.isdir(o) else ""


def schliesse(offen, trotzdem=False):
    """Schließt ein offenes Fach. trotzdem: auch wenn ein Programm noch etwas darin offen hat."""
    for versuch in range(4):
        r = subprocess.run([entmounter(), "-u", "-z", offen] if trotzdem else [entmounter(), "-u", offen], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8"}, cwd="/")
        if not r.returncode or offen not in mounts():
            break
        time.sleep(.25)     # Vorschauen und Ordnerüberwachung lassen meist gleich los
    if offen in mounts():
        p = benutzer(offen)
        raise Belegt("Das Fach ist noch in Benutzung" + (f": {', '.join(p)}." if p else ".") + " Speichere und schließe dort alles.", p)
    raeume(offen)
    shutil.rmtree(vorschauen(), ignore_errors=True)


def schliesse_alle(nur_sperren=False, trotzdem=False):
    """Gibt die Namen der Fächer zurück, die offen geblieben sind."""
    rest = []
    for f in liste():
        if f["offen"] and (f["beim_sperren"] or not nur_sperren):
            try:
                schliesse(f["offen"], trotzdem)
            except (Fehler, OSError):
                rest.append(f["name"])
    return rest


# ---------------------------------------------------------------- Hineinlegen
class Abbruch(Exception):
    pass


def grund(f):
    """Ein Fehler des Systems in einfachen Worten, ohne Punkt am Ende."""
    return {errno.ENOSPC: "Der Speicher ist voll", errno.EDQUOT: "Der Speicher ist voll", errno.EACCES: "Das darfst du hier nicht", errno.EPERM: "Das darfst du hier nicht",
            errno.EROFS: "Hier lässt sich nichts speichern, nur lesen", errno.EIO: "Das Laufwerk antwortet nicht richtig. Vielleicht ist es kaputt",
            errno.ENOENT: "Das gibt es nicht mehr", errno.EEXIST: "Diese Datei gibt es schon", errno.EFBIG: "Die Datei ist zu groß für dieses Laufwerk"}.get(f.errno) or f.strerror or type(f).__name__


def umfang(pfade):
    n = summe = 0
    for p in pfade:
        for q in [Path(p)] if not os.path.isdir(p) or os.path.islink(p) else [Path(o) / d for o, _, ds in os.walk(p) for d in ds]:
            try:
                s = os.lstat(q)
            except OSError:
                continue
            n, summe = n + 1, summe + (s.st_size if stat.S_ISREG(s.st_mode) else 0)
    return n, summe


def gleich(q, z, zeige=lambda n: None):
    """Stimmen zwei Dateien oder Ordner Byte für Byte überein?"""
    q, z = Path(q), Path(z)
    s, t = os.lstat(q), os.lstat(z)
    if stat.S_IFMT(s.st_mode) != stat.S_IFMT(t.st_mode):
        return False
    if stat.S_ISLNK(s.st_mode):
        return os.readlink(q) == os.readlink(z)
    if stat.S_ISDIR(s.st_mode):
        namen = sorted(os.listdir(q))
        return namen == sorted(os.listdir(z)) and all(gleich(q / e, z / e, zeige) for e in namen)
    filecmp.clear_cache()       # sonst zählte ein früherer Vergleich
    selbe = s.st_size == t.st_size and filecmp.cmp(q, z, shallow=False)
    zeige(s.st_size)
    return selbe


def lege_hinein(pfade, offen, melde=lambda anteil: None, halt=lambda: False):
    """Kopiert Dateien und Ordner in ein offenes Fach und vergleicht danach jedes Byte. Die Originale bleiben liegen.

    Gibt die neuen Pfade zurück. Bei einem Fehler oder Abbruch verschwinden die Kopien wieder."""
    offen = Path(offen)
    pfade = [Path(os.path.abspath(p)) for p in pfade]
    for p in pfade:
        if not os.path.lexists(p):
            raise Fehler(f"„{p.name}“ gibt es nicht mehr.")
        if str(offen) == str(p) or str(offen).startswith(f"{p}/"):
            raise Fehler(f"„{p.name}“ enthält das Geheimfach selbst. Das geht nicht.")
        if im_fach(p, [str(offen)]):
            raise Fehler(f"„{p.name}“ liegt schon in diesem Fach.")
        if any(o == str(p) or o.startswith(f"{p}/") for o in mounts()) or os.path.ismount(p):
            raise Fehler(f"In „{p.name}“ ist ein anderes Laufwerk oder Fach geöffnet. Schließe es zuerst.")
    _, ganz = umfang(pfade)
    if ganz * 1.02 + 20_000_000 > shutil.disk_usage(offen).free:
        raise Fehler("Dafür reicht der freie Platz nicht. Rastona kopiert zuerst alles, bevor das Original wegdarf.")
    neue, fertig = [], 0

    def zeige(n):
        nonlocal fertig
        fertig += n
        melde(min(1, fertig / (2 * ganz)) if ganz else 1)
        if halt():
            raise Abbruch

    def kopiere(q, z):
        s = os.lstat(q)
        if stat.S_ISLNK(s.st_mode):
            os.symlink(os.readlink(q), z)
        elif stat.S_ISDIR(s.st_mode):
            os.mkdir(z, 0o700)
            for e in sorted(os.listdir(q)):
                kopiere(q / e, z / e)
            shutil.copystat(q, z, follow_symlinks=False)
        elif stat.S_ISREG(s.st_mode):
            with open(q, "rb") as a, open(z, "xb") as b:
                while block := a.read(1 << 20):
                    b.write(block)
                    zeige(len(block))
                b.flush()
                os.fsync(b.fileno())
            shutil.copystat(q, z)
        else:
            raise Fehler(f"„{q.name}“ ist keine gewöhnliche Datei und lässt sich nicht verschlüsseln.")

    try:
        for p in pfade:
            z, n = offen / p.name, 2
            while os.path.lexists(z):
                z = offen / f"{p.stem} ({n}){p.suffix}"
                n += 1
            neue.append(z)
            kopiere(p, z)
        for p, z in zip(pfade, neue):
            if not gleich(p, z, zeige):
                raise Fehler(f"„{p.name}“ hat sich beim Kopieren verändert. Schließe Programme, die darin schreiben, und versuche es noch einmal.")
    except BaseException as f:
        filecmp.clear_cache()
        for z in neue:
            if os.path.islink(z) or not os.path.isdir(z):
                z.unlink(missing_ok=True)
            else:
                for o, ds, _ in os.walk(z):     # schreibgeschützte Ordner ließen sich sonst nicht wieder entfernen
                    os.chmod(o, 0o700)
                shutil.rmtree(z, ignore_errors=True)
        if isinstance(f, OSError):
            wo = f"„{Path(os.fsdecode(f.filename)).name}“: " if f.filename else ""
            raise Fehler(f"{wo}{grund(f)}. Es wurde nichts verändert.") from None
        raise
    filecmp.clear_cache()
    return [str(z) for z in neue]
