"""Bis Fassung 0.62 hieß Rastona „Kniff“. Hier zieht um, was ein Konto unter dem alten Namen gespeichert hat.

Die Ordner bekommen den neuen Namen. An ihrem alten Platz bleibt ein Verweis stehen: Darüber finden sich eine noch laufende
Sitzung von Kniff, Windows-Programme und wer zur alten Fassung zurückkehrt weiter zurecht. Bevor sich ein Inhalt ändert, liegt
eine Kopie in ~/.local/share/rastona/stand-von-kniff. Was dem ganzen Rechner gehört, übernimmt paket/von-kniff.
"""
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ALT, NEU = "kniff", "rastona"
MARKE = ".von-kniff"        # im neuen Ordner der Einstellungen: „neu“, bis die Oberfläche es einmal gesagt hat, danach „gesagt“
PROGRAMME = "dateien|terminal|einstellungen|rundgang|windows|umzug|webseiten|fresser|verschluesseln|handy|fehlersuche|backup|bemalen"
KENNUNG = re.compile(rf"((?:[a-z]+:)?)kniff-((?:{PROGRAMME})(?:\.desktop)?|(?:web|server)-[\w.-]+)")
ORT = re.compile(r"kniff:(start|etikett/.*)", re.S)
SCHLUESSEL = {"kniff.erweitert": "rastona.erweitert", "kniff-widgets": "rastona-widgets"}


def wort(t):
    """Ein gespeicherter Text unter dem neuen Namen. Nur ganze Kennungen ändern sich, nie etwas Selbstgeschriebenes."""
    if m := KENNUNG.fullmatch(t):
        return f"{m[1]}rastona-{m[2]}"
    if m := ORT.fullmatch(t):
        return "rastona:" + m[1]
    return SCHLUESSEL.get(t, t)


def uebersetze(d):
    if isinstance(d, str):
        return wort(d)
    if isinstance(d, list):
        return [uebersetze(x) for x in d]
    if isinstance(d, dict):
        # „sitzung“ nennt eine Sitzung von tmux, die vielleicht noch läuft, auch auf einem Server.
        return {wort(k) if isinstance(k, str) else k: v if k == "sitzung" else uebersetze(v) for k, v in d.items()}
    return d


def grundordner(name, sonst):
    return Path(os.environ.get(name) or Path.home() / sonst)


def ersetze_text(p, tausch):
    """Ändert eine Textdatei; Rechte und Verweise bleiben."""
    with contextlib.suppress(OSError, UnicodeDecodeError):
        alt = p.read_text("utf-8")
        neu = tausch(alt)
        if neu != alt:
            ziel = p.resolve()
            neben = ziel.with_name(ziel.name + ".von-kniff")
            neben.write_text(neu, "utf-8")
            shutil.copymode(ziel, neben)
            os.replace(neben, ziel)


def starter(t):
    """Ein Starter (.desktop), den Kniff angelegt hat"""
    t = re.sub(r"^(Exec=(?:/usr/bin/)?)kniff(?=\s|$)", r"\1rastona", t, flags=re.M)
    t = re.sub(r"^((?:Icon|StartupWMClass)=)kniff-", r"\1rastona-", t, flags=re.M)
    return re.sub(r"^((?:Only|Not)ShowIn=(?:.*;)?)Kniff(?=;|$)", r"\1Rastona", t, flags=re.M).replace("\nX-Kniff-", "\nX-Rastona-")


def eigenes(t):
    """Eigene Zeilen für Openbox, picom und GTK: die Namen der Fenster"""
    return re.sub(rf"(?<=[\"'.])kniff(?=[\"']|-(?:{PROGRAMME}|web|server)\b)", NEU, t)


def zieh_ordner(alt, neu):
    """Benennt um und lässt einen Verweis stehen. Gibt es den neuen schon mit Inhalt, bleibt alles, wie es ist."""
    if not alt.is_dir() or alt.is_symlink() and os.readlink(alt) == neu.name:
        return
    if neu.is_dir() and not neu.is_symlink():
        with contextlib.suppress(OSError):
            neu.rmdir()         # nur wenn leer
    if not os.path.lexists(neu):
        os.rename(alt, neu)
        alt.symlink_to(neu.name)


def kopiere(von, nach):
    if von.exists() and not nach.exists():
        nach.parent.mkdir(parents=True, exist_ok=True)
        if von.is_dir():
            shutil.copytree(von, nach, symlinks=True)
        else:
            shutil.copy2(von, nach)


def noetig():
    c = grundordner("XDG_CONFIG_HOME", ".config")
    return (c / ALT).is_dir() and not (c / NEU / MARKE).exists()


def zieh_um():
    """Einmal je Konto, beim ersten Befehl von Rastona. Mehrfach begonnen schadet nicht."""
    if not noetig() or Path.home().stat().st_uid != os.geteuid():      # „sudo rastona“ soll niemandem Dateien von root unterschieben
        return False
    c, d = grundordner("XDG_CONFIG_HOME", ".config"), grundordner("XDG_DATA_HOME", ".local/share")
    fd = os.open(c, os.O_RDONLY)
    try:
        with contextlib.suppress(OSError):
            fcntl.flock(fd, fcntl.LOCK_EX)
        if not noetig():
            return False
        ganz = c / ALT
        for o in (d, grundordner("XDG_STATE_HOME", ".local/state"), grundordner("XDG_CACHE_HOME", ".cache")):
            zieh_ordner(o / ALT, o / NEU)
        kopie = d / NEU / "stand-von-kniff"
        kopiere(ganz, kopie / "einstellungen")
        zieh_ordner(ganz, c / NEU)
        if not (c / NEU).is_dir():
            return False
        neu = c / NEU
        for p in [*neu.glob("*.json"), *(neu / "skins").glob("*.json")]:
            def tausch(t):
                try:
                    alt = json.loads(t)
                except (ValueError, RecursionError):
                    return t        # unlesbar: Damit geht jeder Teil selbst um.
                frisch = uebersetze(alt)
                return t if frisch == alt else json.dumps(frisch, ensure_ascii=False, indent=1)
            ersetze_text(p, tausch)
        for p in (neu / "eigenes").glob("*"):
            if p.is_file():
                ersetze_text(p, eigenes)
        # Was in der Sitzung eingestellt wurde (dconf) und welches Programm was öffnet. Die alten Dateien bleiben.
        kopiere(c / "dconf" / ALT, c / "dconf" / NEU)
        kopiere(c / "kniff-mimeapps.list", c / "rastona-mimeapps.list")
        ersetze_text(c / "rastona-mimeapps.list", lambda t: re.sub(r"(?<=[=;])kniff-(?=[\w.-]+\.desktop)", "rastona-", t))
        for o in (d / "applications", c / "autostart", schreibtisch(c)):
            for p in o.glob("*.desktop") if o.is_dir() else ():
                with contextlib.suppress(OSError, UnicodeDecodeError):
                    if p.is_file() and p.stat().st_size < 65536 and (alt := p.read_text("utf-8")) != starter(alt):
                        kopiere(p, kopie / o.name / p.name)
                        ersetze_text(p, starter)
        # Marken, an denen sich fertig Eingerichtetes erkennt
        kopiere(d / NEU / "windows/kniff-fertig", d / NEU / "windows/rastona-fertig")
        kopiere(d / NEU / "windows/kniff-schriften.reg", d / NEU / "windows/rastona-schriften.reg")
        zieh_ordner(d / "fonts/kniff-office", d / "fonts/rastona-office")
        for p in [*Path.home().glob(".var/app/*/kniff-webseiten"), *Path.home().glob("snap/*/common/kniff-webseiten")]:
            zieh_ordner(p, p.with_name("rastona-webseiten"))
        for p in (grundordner("XDG_CACHE_HOME", ".cache") / NEU / "daten/applications").glob("kniff-*.desktop"):
            p.unlink(missing_ok=True)       # entstehen beim Anmelden neu
        (neu / MARKE).write_text("neu", "utf-8")
        return True
    except OSError as f:
        print("rastona: Die Einstellungen von Kniff ließen sich nicht ganz übernehmen:", f, file=sys.stderr)
        return False
    finally:
        os.close(fd)


def schreibtisch(c):
    with contextlib.suppress(OSError, UnicodeDecodeError):
        if m := re.search(r'^XDG_DESKTOP_DIR="(?:\$HOME/)?([^"]+)"', (c / "user-dirs.dirs").read_text("utf-8"), re.M):
            return Path.home() / m[1]
    return Path.home() / "Desktop"


def anmeldung():
    """Beim nächsten Anmelden soll „Rastona“ schon gewählt sein, und der eigene Hotspot behält Namen und Passwort."""
    def still(*b):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(b, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    still("busctl", "--system", "--timeout=3", "call", "org.freedesktop.Accounts", f"/org/freedesktop/Accounts/User{os.getuid()}", "org.freedesktop.Accounts.User", "SetXSession", "s", NEU)
    still("nmcli", "--wait", "3", "connection", "modify", "id", "Kniff-Hotspot", "connection.id", "Rastona-Hotspot")


def frisch(gesagt=False):
    """Ist dieses Konto gerade erst umgezogen? gesagt=True: Die Oberfläche hat es gemeldet, ab jetzt nicht mehr."""
    p = grundordner("XDG_CONFIG_HOME", ".config") / NEU / MARKE
    try:
        if p.read_text("utf-8") != "neu":
            return False
        if gesagt:
            p.write_text("gesagt", "utf-8")
        return True
    except OSError:
        return False
