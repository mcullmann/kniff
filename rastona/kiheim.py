"""Der Heimordner eines KI-Helfers für eine einzelne stille Frage: eine Kopie, die danach verschwindet.

Bei „KI dazu fragen“ liest der Helfer fremde Texte. Steht darin eine versteckte Anweisung, könnte er sonst in seinem Heimordner Einstellungen oder Befehle
hinterlegen, die beim nächsten Gespräch gelten, auch in einer Stufe mit mehr Rechten. Zurück kommt deshalb nur die Anmeldung, wenn der Helfer sie
erneuert hat: Manche Anbieter geben dabei einen neuen Ausweis aus, und der alte gilt nicht mehr.
"""
import contextlib
import json
import os
import re
import stat

GROSS, INSGESAMT, ANZAHL = 1_000_000, 64_000_000, 5000      # Byte je Datei, Byte für alles, Dateien
OHNE = re.compile(r"(?i)(caches?|logs?|sessions?|projects|history.*|node_modules|tmp|temp|telemetry|shell-snapshots|file-history|todos|transcripts?|conversations?)$")
AUSWEIS = re.compile(r"(?i)[\w.-]*(auth|credential|token)[\w.-]*$")
WECHSELT = re.compile(r"(?i)token|expir|refresh|issued|last|time")      # Felder, die sich beim Erneuern ändern dürfen


def lies(ordner, name, grenze):
    """Inhalt einer gewöhnlichen Datei; None bei Verweisen, Geräten, Röhren und Übergroßem. ordner: offener Griff, damit unterwegs niemand den Weg austauscht."""
    try:
        f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=ordner)
    except OSError:
        return None
    with os.fdopen(f, "rb") as d:
        s = os.fstat(f)
        return d.read(grenze) if stat.S_ISREG(s.st_mode) and s.st_size <= grenze else None


def kopiere(quelle, ziel):
    """Kopiert, was der Helfer zum Antworten braucht. Gibt {Pfad: Inhalt} der Ausweisdateien zurück."""
    ausweise, menge, zahl = {}, 0, 0
    ziel.mkdir(mode=0o700, parents=True, exist_ok=True)
    for weg, ordner, dateien, griff in os.fwalk(quelle, follow_symlinks=False):
        ordner[:] = [o for o in ordner if not OHNE.match(o)]
        rel = os.path.relpath(weg, quelle)
        for name in dateien:
            if zahl >= ANZAHL or menge >= INSGESAMT:
                return ausweise
            da = None if OHNE.match(name) else lies(griff, name, GROSS)
            if da is None:
                continue
            o = ziel / rel
            o.mkdir(mode=0o700, parents=True, exist_ok=True)
            (o / name).write_bytes(da)
            if os.fstat(griff).st_uid == os.getuid() and os.stat(name, dir_fd=griff, follow_symlinks=False).st_mode & 0o100:
                (o / name).chmod(0o700)
            menge, zahl = menge + len(da), zahl + 1
            if AUSWEIS.match(name):
                ausweise[os.path.normpath(os.path.join(rel, name))] = da
    return ausweise


def erneuert(alt, neu):
    """Ist das derselbe Ausweis mit frischen Marken? Aufbau und alles, was zum Konto gehört, müssen gleich geblieben sein."""
    try:
        a, n = json.loads(alt), json.loads(neu)
    except (ValueError, RecursionError):
        return False

    def gleich(a, n, name=""):
        if isinstance(a, dict) and isinstance(n, dict):
            return a.keys() == n.keys() and all(gleich(a[k], n[k], k) for k in a)
        if isinstance(a, list) and isinstance(n, list):
            return a == n
        return a == n or bool(WECHSELT.search(name)) and type(a) is type(n) and not isinstance(a, (dict, list))
    return isinstance(a, dict) and a != n and gleich(a, n)


def zurueck(kopie, heim, ausweise):
    """Übernimmt erneuerte Ausweise in den bleibenden Heimordner. Gibt ihre Pfade zurück."""
    aus = []
    for rel, alt in ausweise.items():
        with contextlib.suppress(OSError):
            griffe = []
            try:
                for o in (kopie, heim):
                    g = os.open(o, os.O_RDONLY | os.O_DIRECTORY)
                    griffe.append(g)
                    for t in os.path.dirname(rel).split("/") if os.path.dirname(rel) else ():
                        g = os.open(t, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=g)
                        griffe.append(g)
                    if o == kopie:
                        neu = lies(g, os.path.basename(rel), GROSS)
                name = os.path.basename(rel)
                if neu is None or lies(g, name, GROSS) != alt or not erneuert(alt, neu):       # inzwischen neu angemeldet: Das Neuere bleibt
                    continue
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(name + ".neu", dir_fd=g)
                f = os.open(name + ".neu", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=g)
                with os.fdopen(f, "wb") as d:
                    d.write(neu)
                os.replace(name + ".neu", name, src_dir_fd=g, dst_dir_fd=g)
                aus.append(rel)
            finally:
                for x in griffe:
                    os.close(x)
    return aus
