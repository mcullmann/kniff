"""Auf welchem Linux läuft Rastona, was fehlt dort, und wie kommen Programme darauf?

Braucht nur die Standardbibliothek, damit „rastona pruefen“ auch dann noch antwortet, wenn Bausteine fehlen.
"""
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

HANDBUCH = "https://github.com/mcullmann/rastona/blob/main/docs/installation.md"
AENDERN = "wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh -s -- --auswahl"
JA = ("j", "ja", "y", "yes", "o", "oui", "s", "si", "sí", "sì", "t", "tak", "e", "evet")        # Antworten auf eine Frage im Terminal
ANLEITUNG = "https://github.com/mcullmann/rastona/blob/main/docs/software-installieren.md"
DATEN = Path(__file__).resolve().parent / "daten"
AUSWAHL = Path("/etc/rastona/abgewaehlt")
QUELLE = DATEN.parent.parent / "paketquelle"
FAMILIEN = ("debian", "fedora", "arch", "suse", "void", "alpine")
# Womit die Familie erkannt wird, wenn /etc/os-release nichts sagt
WERKZEUG = {"debian": "apt-get", "fedora": "dnf", "arch": "pacman", "suse": "zypper", "void": "xbps-install", "alpine": "apk"}
HOLEN = {"debian": "sudo apt install", "fedora": "sudo dnf install", "arch": "sudo pacman -S --needed", "suse": "sudo zypper install",
         "void": "sudo xbps-install -S", "alpine": "doas apk add"}
RECHTEFRAGE = ("/usr/bin/lxpolkit", "/usr/libexec/polkit-mate-authentication-agent-1",
               "/usr/lib/x86_64-linux-gnu/polkit-mate/polkit-mate-authentication-agent-1", "/usr/lib/mate-polkit/polkit-mate-authentication-agent-1",
               "/usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1", "/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1",
               "/usr/libexec/polkit-gnome-authentication-agent-1", "/usr/lib/polkit-gnome-authentication-agent-1",
               "/usr/libexec/lxqt-policykit-agent", "/usr/bin/lxqt-policykit-agent", "/usr/libexec/xfce-polkit", "/usr/lib/xfce-polkit/xfce-polkit")


def fassung():
    for p in (DATEN.parent / "fassung", DATEN.parent.parent / "paket/fassung"):
        if p.exists():
            return p.read_text("utf-8").strip()
    return "unbekannt"


def lies_os(text=None):
    if text is None:
        text = next((Path(p).read_text("utf-8", "replace") for p in ("/etc/os-release", "/usr/lib/os-release") if Path(p).exists()), "")
    return {k: v.strip().strip("\"'") for k, _, v in (z.partition("=") for z in text.splitlines()) if v and not k.startswith("#")}


# Mesa (je nach Distribution an anderer Stelle) oder der Treiber von Nvidia
GRAFIKTREIBER = [f"{ort}/{was}" for ort in ("lib64", "lib", "lib/*-linux-gnu") for was in ("dri/*_dri.so", "xorg/modules/dri/*_dri.so", "libGLX_nvidia.so.*")]


def familie(info=None, hat=shutil.which):
    """Eine aus FAMILIEN oder "" – auch für Abkömmlinge wie Mint, Nobara, Manjaro oder CachyOS."""
    info = lies_os() if info is None else info
    namen = [info.get("ID", ""), *info.get("ID_LIKE", "").split()]
    for n in namen:
        for f, worte in (("debian", ("debian", "ubuntu", "linuxmint")), ("fedora", ("fedora", "rhel", "centos")), ("arch", ("arch", "archlinux", "manjaro")),
                         ("suse", ("suse", "opensuse", "sles")), ("void", ("void",)), ("alpine", ("alpine", "postmarketos"))):
            if n in worte or n.startswith("opensuse") and f == "suse":
                return f
    return next((f for f in FAMILIEN if hat(WERKZEUG[f])), "")


def unveraenderlich():
    """Systeme wie Silverblue, Bazzite oder SteamOS, deren Grundsystem nur als Ganzes getauscht wird."""
    if Path("/run/ostree-booted").exists() or shutil.which("transactional-update") and not os.access("/usr", os.W_OK) and nur_lesbar():
        return True
    return lies_os().get("ID") in ("steamos", "nixos")


def nur_lesbar(ort="/usr"):
    try:
        return bool(os.statvfs(ort).f_flag & os.ST_RDONLY)
    except OSError:
        return False


def name():
    i = lies_os()
    return i.get("PRETTY_NAME") or i.get("NAME") or platform.system()


def bausteine():
    aus = []
    for z in (DATEN / "bausteine.txt").read_text("utf-8").splitlines():
        if z and not z.startswith("#"):
            rang, probe, funktion, wozu, *pakete = [t.strip() for t in z.split("|")]
            aus.append({"rang": rang, "probe": probe, "funktion": funktion, "wozu": wozu, "pakete": {f: [p for p in t.split() if p not in "-!"] for f, t in zip(FAMILIEN, pakete)},
                        "nirgends": [f for f, t in zip(FAMILIEN, pakete) if t == "!"]})
    return aus


def abgewaehlt():
    """Kennungen der Funktionen, die beim Einrichten abgewählt wurden."""
    try:
        return set(AUSWAHL.read_text("utf-8").split())
    except OSError:
        return set()


def paketquelle():
    """Kommt Rastona mit den Linux-Updates? True, False oder None, wenn es das für dieses System nicht gibt."""
    try:
        return {0: True, 1: False}.get(subprocess.run(["sh", str(QUELLE), "stand"], capture_output=True, timeout=10).returncode)
    except (OSError, subprocess.SubprocessError):
        return None


def funktionen():
    """Was sich beim Einrichten abwählen lässt, mit Stand: „da“, „weg“ (abgewählt), „rest“ (abgewählt, Pakete aber noch vorhanden) oder „fehlt“."""
    ohne, aus = abgewaehlt(), []
    for z in (DATEN / "funktionen.txt").read_text("utf-8").splitlines():
        if z and not z.startswith("#"):
            k, titel, wozu, fehlt, mb, _fuer, _ab, _starter = [t.strip() for t in z.split("|")]
            teile = [b for b in bausteine() if b["funktion"] == k]
            da = all(vorhanden(b["probe"]) or familie() in b["nirgends"] for b in teile)
            if k == "updates":      # kein Paket, sondern ein Eintrag in der Paketverwaltung, der sich auch später umschalten lässt
                an = paketquelle()
                if an is None:
                    continue
                aus.append({"id": k, "name": titel, "wozu": wozu, "ohne": fehlt, "mb": 0, "teile": [], "stand": "da" if an else "weg"})
                continue
            aus.append({"id": k, "name": titel, "wozu": wozu, "ohne": fehlt, "mb": int(mb), "teile": teile, "stand": ("rest" if da else "weg") if k in ohne else "da" if da else "fehlt"})
    return aus


def zeige_funktionen():
    """Für „rastona funktionen“."""
    f = familie()
    for z in funktionen():
        print(f"{ {'da': '✓', 'weg': '–', 'rest': '–', 'fehlt': '✗'}[z['stand']]} {z['name']}" + {"da": "", "weg": "  (abgewählt)", "rest": "  (abgewählt, die Pakete sind noch da)", "fehlt": "  (es fehlt etwas)"}[z["stand"]])
        print(f"    {z['wozu']}.")
        if z["stand"] in ("weg", "fehlt"):
            print(f"    {z['ohne']}")
        if z["teile"]:
            print(f"    Pakete: {', '.join(p for b in z['teile'] for p in b['pakete'].get(f, [])) or 'unbekannt'}")
    print(f"\nAuswahl ändern, im Terminal:\n  {AENDERN}\n\nHandbuch zu jedem Paket: {HANDBUCH}")
    return 0


def qt_ort(was):
    try:
        from PyQt6.QtCore import QLibraryInfo
        return Path(QLibraryInfo.path(getattr(QLibraryInfo.LibraryPath, was)))
    except (ImportError, AttributeError):
        return None


def ladefehler(modul):
    """Warum sich ein eingerichtetes Modul nicht laden lässt; "" wenn es geht oder gar nicht da ist.

    Zeigt /usr/bin/python3 auf ein anderes Python als das der Distribution, liegen die Module da, passen aber nicht dazu.
    """
    try:
        importlib.import_module(modul)
    except Exception as f:
        try:
            da = importlib.util.find_spec(modul.partition(".")[0]) is not None
        except (ImportError, ValueError):
            da = False
        # Fehlt das Modul selbst oder ein anderer Baustein (QtQuick braucht QtGui, auf Void ein eigenes Paket), fehlt nur ein Paket.
        eigene = [modul] + [b["probe"][3:] for b in bausteine() if b["probe"].startswith("py:")]
        return f"{type(f).__name__}: {f}" if da and getattr(f, "name", None) not in eigene else ""
    return ""


def vorhanden(probe):
    art, _, was = probe.partition(":")
    if art == "py":
        try:
            importlib.import_module(was)
            return True
        except Exception:       # auch ein Modul, das für ein anderes Python gebaut ist, nützt nichts
            return False
    if art == "bef":
        orte = os.environ.get("PATH", "") + ":/usr/bin:/usr/sbin:/usr/libexec:/usr/lib/xorg"
        return any(shutil.which(w, path=orte) for w in was.split("/"))
    if art == "gir":
        try:
            import gi
            gi.require_version(*was.rsplit("-", 1))
            return True
        except (ImportError, ValueError):
            return False
    if art == "rechtefrage":
        return any(os.access(p, os.X_OK) for p in RECHTEFRAGE)
    if art == "schrift":
        try:
            arten = subprocess.run(["fc-list", ":scalable=true", "family"], capture_output=True, text=True, timeout=10).stdout.lower().splitlines()
            return any(was in z if was else "emoji" not in z for z in arten)
        except (OSError, subprocess.SubprocessError):
            return False
    if art == "thema":
        return any(Path(o, was).is_dir() for o in ("/usr/share/themes", "/usr/local/share/themes"))
    if art == "dienst":
        return Path(f"/usr/share/dbus-1/services/{was}.service").exists()
    if art == "gvfs":       # sftp steht für die Zusatzteile, die manche Distributionen getrennt ausliefern
        return any(Path(o, "gvfsd-sftp").exists() for o in ("/usr/libexec", "/usr/libexec/gvfs", "/usr/lib/gvfs", "/usr/lib", "/usr/lib64/gvfs"))
    if art == "gl":
        return any(True for ort in GRAFIKTREIBER for _ in Path("/usr").glob(ort))
    ort = qt_ort("QmlImportsPath" if art == "qml" else "PluginsPath")
    if not ort:
        return False
    return (ort / was / "qmldir").exists() if art == "qml" else (ort / "imageformats/libqsvg.so").exists()


def fehlende(rang=None):
    return [b for b in bausteine() if rang in (None, b["rang"]) and not vorhanden(b["probe"])]


def falsches_python(fehlt):
    """Der Grund, wenn nötige Module zwar da sind, dieses Python sie aber nicht laden kann. Pakete nachzuholen hülfe dann nicht."""
    for b in fehlt:
        art, _, was = b["probe"].partition(":")
        grund = ladefehler(was) if art == "py" and b["rang"] == "muss" else ""
        if grund:
            return (f"{was} ist eingerichtet, lässt sich mit diesem Python aber nicht laden ({grund}).\n"
                    f"Rastona braucht das Python deines Systems. {sys.executable} ist hier Python {platform.python_version()}, vermutlich ein anderes.")
    return ""


def befehl_fuer(fehlt, f=None):
    """Der Befehl, der die fehlenden Bausteine holt, oder "" auf unbekannten Systemen."""
    f = familie() if f is None else f
    pakete = list(dict.fromkeys(p for b in fehlt for p in b["pakete"].get(f, [])))
    return f"{HOLEN[f]} {' '.join(pakete)}" if f and pakete else ""


def kurzname(probe):
    art, _, was = probe.partition(":")
    return {"svg": "Qt-SVG", "gvfs": "gvfs", "dienst": "Dateiauswahl", "thema": f"Aussehen {was}", "rechtefrage": "Rechteabfrage", "gl": "Grafiktreiber", "schrift": "Smiley-Schrift" if was == "emoji" else f"Schrift {was.title()}".strip()}.get(art) or was.split("/")[0 if art == "bef" else -1]


def pruefen():
    """Für „rastona pruefen“: Rückgabe 0 = vollständig, 1 = es fehlt etwas Nötiges, 2 = nur einzelne Funktionen fehlen."""
    f = familie()
    print(f"Rastona {fassung()} auf {name()} (Python {platform.python_version()}, {sys.executable})")
    alle, ohne = bausteine(), abgewaehlt()
    fremd = falsches_python(alle)
    fehlt = []
    for b in alle:
        if fremd and b["probe"].startswith(("py:", "qml:", "svg:")) and not vorhanden(b["probe"]):
            print(f"  ? {kurzname(b['probe']):24} {b['wozu']}  – lässt sich mit diesem Python nicht prüfen")
            continue
        da = vorhanden(b["probe"])
        gibts = f not in b["nirgends"]
        was = kurzname(b["probe"])
        if not da and b["funktion"] in ohne:
            print(f"  – {was:24} {b['wozu']}  – abgewählt")
            continue
        if not da and gibts:
            fehlt.append(b)
        print(f"  {'✓' if da else '✗' if gibts else '–'} {was:24} {b['wozu']}" + ("" if da else "  – gibt es für dieses System nicht" if not gibts else "  – fehlt" + (", nötig" if b["rang"] == "muss" else "")))
    if not f:
        print("Diese Paketverwaltung kennt Rastona nicht. Fehlendes bitte unter ähnlichem Namen suchen.")
    if fremd:
        print(fremd)
    if fehlt:
        b = befehl_fuer(fehlt, f)
        print(f"Es fehlen {len(fehlt)} Bausteine." if len(fehlt) > 1 else "Ein Baustein fehlt." , f"Im Terminal nachholen:\n  {b}" if b else "")
        return 1 if fremd or any(b["rang"] == "muss" for b in fehlt) else 2
    if fremd:
        return 1
    print("Alles da." if not ohne else "Alles da, was du haben wolltest. Die ganze Auswahl zeigt: rastona funktionen")
    return 0


def melde_ersatz(probe):
    """Ein einzelner Baustein fehlt: sagt, welcher Befehl ihn holt, und zeigt es auch auf dem Bildschirm."""
    fehlt = [b for b in bausteine() if b["probe"] == probe]
    text = f"Dafür fehlt noch ein Baustein ({fehlt[0]['wozu']}). Dieser Befehl holt ihn:\n\n{befehl_fuer(fehlt)}"
    print(text, file=sys.stderr)
    if os.environ.get("DISPLAY") and shutil.which("zenity"):
        subprocess.run(["zenity", "--error", "--no-markup", "--title=Rastona", "--text=" + text], check=False)
    return 1


def melde_fehlende(grund=""):
    """Sagt im Anmeldebild gestarteten Leuten, warum Rastona nicht aufgeht, statt sie wortlos zurückzuwerfen."""
    fehlt = fehlende("muss")
    fremd = falsches_python(fehlt)
    if fremd:
        fehlt, grund = [], fremd
    b = befehl_fuer(fehlt)
    text = ("Rastona kann nicht starten, weil etwas fehlt:\n\n" if fehlt else "Rastona kann nicht starten:\n\n") + ("\n".join(f"• {kurzname(x['probe'])} ({x['wozu']})" for x in fehlt) or grund)
    text += "\n\nWähle im Anmeldebild deine andere Oberfläche und öffne dort ein Terminal." + (f"\nDieser Befehl holt alles nach:\n\n{b}" if b else "")
    if grund in text:
        grund = ""
    print(text + (f"\n\n{grund}" if grund else ""), file=sys.stderr)
    ort = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona"
    try:
        ort.mkdir(parents=True, exist_ok=True)
        (ort / "sitzung.log").write_text(text + "\n" + grund + "\n", "utf-8")
    except OSError:
        pass
    if os.environ.get("DISPLAY"):
        for befehl in (["zenity", "--error", "--no-markup", "--title=Rastona", "--width=520", "--text=" + text], ["kdialog", "--error", text],
                       ["xmessage", "-center", text], ["xterm", "-e", "sh", "-c", 'printf "%s\\n" "$1"; read x', "sh", text]):
            if shutil.which(befehl[0]):
                subprocess.run(befehl, check=False)
                break
    return 1


# ------------------------------------------------------------ Wege zu Programmen
def wege(f=None, hat=shutil.which):
    """Die Wege aus software.json, die es auf diesem System gibt, mit eingesetztem Befehl und Stand."""
    f = familie() if f is None else f
    fest = unveraenderlich()
    aus = []
    for w in json.loads((DATEN / "software.json").read_text("utf-8")):
        fuer = w.get("fuer")
        if fuer and f not in fuer or fest and w.get("grundsystem"):
            continue
        z = dict(w)
        for k in ("befehl", "hilfe", "einrichten"):
            if isinstance(z.get(k), dict):
                z[k] = z[k].get(f, z[k].get("sonst", ""))
        if z.get("befehl") == "sudo zypper update" and "tumbleweed" in lies_os().get("ID", ""):
            z["befehl"] = "sudo zypper dup"
        z["da"] = not w.get("braucht") or hat(w["braucht"]) is not None
        aus.append(z)
    return aus


def zaehle_updates(f, code, aus):
    """Wie viele Pakete warten? None, wenn die Auskunft nichts taugt. `dnf check-upgrade` meldet Funde mit 100."""
    if f == "fedora":
        return len(re.findall(r"^\S+\.(?:noarch|x86_64|i686|aarch64)\s+\S+\s+\S+\s*$", aus.split("Obsoleting")[0], re.M)) if code in (0, 100) else None
    if f == "arch":     # ohne Funde endet pacman -Qu mit 1
        return len([z for z in aus.splitlines() if " -> " in z and "[ignored]" not in z]) if code in (0, 1) else None
    if code:
        return None
    if f == "debian":
        return len([z for z in aus.splitlines() if "/" in z])
    if f == "suse":
        return len(re.findall(r"^v\s*\|", aus, re.M))
    if f == "alpine":
        return len([z for z in aus.splitlines() if " < " in z])
    return len(aus.splitlines())


# Alle lesen nur den Stand der letzten Suche und brauchen keine Verwaltungsrechte.
UPDATES = {"debian": ["apt", "list", "--upgradable"], "fedora": ["dnf", "-q", "-C", "check-upgrade"], "arch": ["pacman", "-Qu"],
           "suse": ["zypper", "--no-refresh", "-q", "list-updates"], "void": ["xbps-install", "-nuM"], "alpine": ["apk", "version", "-l", "<"]}
