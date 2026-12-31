"""Was mehrere Teile brauchen und was selbst nichts anderes braucht: Orte, sicheres Schreiben, Abschottung.

Dieses Modul gehört auch zum eigenständigen Paket rastona-widgets (docs/widgets-paket.md). Unter welchem Namen gespeichert wird,
sagt NAME im jeweiligen __init__.py. Hier nichts laden, was Qt oder die übrige Oberfläche braucht.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import NAME


def ordner():
    """Einstellungen"""
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / NAME


def lager():
    """Was sich neu holen oder berechnen lässt"""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / NAME


def sichere(datei, daten):
    """Schreibt erst daneben und tauscht dann aus, damit nie eine halbe Datei liegen bleibt. Nur der Mensch selbst darf sie lesen."""
    datei.parent.mkdir(parents=True, exist_ok=True)
    t = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=datei.parent, delete=False)
    try:
        with t:
            json.dump(daten, t, ensure_ascii=False, indent=1)
        os.replace(t.name, datei)
    except BaseException:       # etwa volle Platte: keine Reste liegen lassen
        Path(t.name).unlink(missing_ok=True)
        raise


def ist_text(v):
    """Ein Text, der sich auch als Dateiname und in UTF-8 schreiben lässt."""
    return isinstance(v, str) and "\0" not in v and not re.search("[\ud800-\udfff]", v)


def lege_beiseite(datei):
    """Benennt eine unbrauchbare Datei um, ohne eine frühere zu überschreiben. Gibt den neuen Ort zurück."""
    ziel = next(z for z in (datei.with_name(f"{datei.stem}.defekt{n}") for n in ["", *(f"-{i}" for i in range(2, 1000))]) if not z.exists())
    try:
        datei.replace(ziel)
        return ziel
    except OSError:
        return None


def teile(name, ordner=False):
    """„Bild.tar.gz“ -> („Bild“, „.tar.gz“)"""
    if ordner:
        return name, ""
    m = re.fullmatch(r"(.+?)((?:\.tar)?\.[A-Za-z0-9]{1,8})", name)
    return (m[1], m[2]) if m else (name, "")


def suchpfad():
    h = str(Path.home())
    return ":".join(dict.fromkeys([t for t in os.environ.get("PATH", "/usr/bin:/bin").split(":") if t.startswith("/")]
                                  + [h + "/.local/bin", h + "/bin", h + "/.npm-global/bin", h + "/.opencode/bin", h + "/.grok/bin", h + "/.bun/bin", "/usr/local/bin", "/usr/bin", "/bin"]))


@functools.lru_cache(1)
def ohne_verschachteln():
    """Kann bubblewrap dem Helfer verbieten, selbst weitere Namensräume anzulegen (ab Fassung 0.8)? Das hält Teile des Kerns von ihm fern."""
    try:
        return subprocess.run(["bwrap", "--unshare-user", "--unshare-pid", "--disable-userns", "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev", "true"], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def kasten_geht():
    """Leer, wenn die Abschottung funktioniert, sonst der Grund in einfachen Worten."""
    if not shutil.which("bwrap"):
        return "Für die Abschottung fehlt das Paket „bubblewrap“. „rastona pruefen“ im Terminal nennt den Befehl, der es holt."
    try:
        r = subprocess.run(["bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev", "true"],
                           capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return "Die Abschottung (bubblewrap) lässt sich nicht starten."
    if r.returncode:
        return "Dieser Rechner erlaubt die Abschottung nicht" + (f" ({r.stderr.strip().splitlines()[-1][:160]})" if r.stderr.strip() else "") + ". Auf Ubuntu verhindert das oft AppArmor."
    return ""


def strut(l, faktor, wurzel):
    """Der Rand, den Fenster frei lassen sollen, nach _NET_WM_STRUT_PARTIAL: gemessen vom Rand aller Bildschirme zusammen.

    wurzel: Breite und Höhe der ganzen Fläche in echten Bildpunkten. Die Ecke eines Bildschirms steht schon in echten da.
    """
    s, aus = l["schirm"], [0] * 12
    x, y, b, h = s["x"], s["y"], s["width"] * faktor, s["height"] * faktor
    i = ("links", "rechts", "oben", "unten").index(l["seite"])
    aus[i] = l["dicke"] * faktor + (x, wurzel[0] - x - b, y, wurzel[1] - y - h)[i]
    anfang, laenge = (y, h) if i < 2 else (x, b)
    aus[4 + 2 * i], aus[5 + 2 * i] = anfang, anfang + laenge - 1
    return aus


def ragt_hinein(rand, faktor, schirm, schirme):
    """Schneidet der Rand einer Leiste in einen anderen Bildschirm?

    Er zählt vom Rand der ganzen Fläche. Liegt dort noch ein Bildschirm, hielte Openbox dessen ganze Fläche für belegt.
    """
    x, y, b, h = schirm["x"], schirm["y"], schirm["width"] * faktor, schirm["height"] * faktor
    i = next((i for i in range(4) if rand[i]), None)
    for s in schirme:
        sx, sy, sb, sh = s["x"], s["y"], s["width"] * faktor, s["height"] * faktor
        davor = (sx + sb <= x, sx >= x + b, sy + sh <= y, sy >= y + h)
        neben = sy < y + h and sy + sh > y if i in (0, 1) else sx < x + b and sx + sb > x
        if i is not None and davor[i] and neben:
            return True
    return False
