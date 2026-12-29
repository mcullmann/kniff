"""Freie Schriften mit denselben Maßen wie die von Word und Windows, damit Dokumente nicht verrutschen.

Die häufigsten kommen mit Rastona oder aus der Distribution. Weitere lädt `hole` auf Wunsch in den eigenen Ordner des Kontos;
Fassung und Prüfsummen stehen fest in daten/schriften.json. Welche Schrift welche vertritt, regelt paket/30-rastona-schriften.conf.
"""
import hashlib
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATEN = json.loads((Path(__file__).resolve().parent / "daten/schriften.json").read_text("utf-8"))
MB = round(sum(d[1] for d in DATEN["dateien"]) / 1e6)


def ordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "fonts/rastona-office"


def halb():
    """Hier sammelt `hole`, bis alles da und geprüft ist; der Punkt am Anfang verbirgt es vor den Programmen."""
    return ordner().with_name(".rastona-office")


def familien():
    try:
        aus = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {t.strip().replace("\\", "").lower() for z in aus.splitlines() for t in z.split(",")}


def stand(da=None):
    """[(Schrift von Word, Ersatz, "echt" | "ersatz" | "fehlt")]"""
    da = familien() if da is None else da
    return [(a, b, "echt" if a.lower() in da else "ersatz" if b.lower() in da else "fehlt") for a, b in DATEN["gleich"] + DATEN["mehr"]]


def geholt():
    return all((ordner() / name).is_file() for name, _, _ in DATEN["dateien"])


def fortschritt():
    """Wie viel Prozent der Schriften schon geladen sind."""
    return sum(gross for name, gross, _ in DATEN["dateien"] if (halb() / name).is_file()) * 100 // sum(d[1] for d in DATEN["dateien"])


def lade(eintrag):
    name, gross, summe = eintrag
    ziel = halb() / name
    if ziel.is_file():      # von einem abgebrochenen Versuch
        return
    with urllib.request.urlopen(DATEN["quelle"] + name, timeout=30) as r:
        roh = r.read(gross + 1)
    if hashlib.sha256(roh).hexdigest() != summe:
        raise OSError(f"{name} ist beschädigt angekommen")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=ziel.parent, delete=False) as d:
        d.write(roh)
    os.chmod(d.name, 0o644)
    os.replace(d.name, ziel)


def merke_neu():
    if shutil.which("fc-cache"):
        subprocess.run(["fc-cache", str(ordner().parent)], check=False)


def hole():
    halb().mkdir(parents=True, exist_ok=True)
    try:
        with ThreadPoolExecutor(4) as f:
            list(f.map(lade, DATEN["dateien"]))
    except http.client.HTTPException as f:
        raise OSError(f"Die Übertragung brach ab: {f!r}") from f
    entferne()
    if ordner().exists():       # darin liegt noch etwas Eigenes
        shutil.copytree(halb(), ordner(), dirs_exist_ok=True)
        shutil.rmtree(halb())
    else:
        halb().replace(ordner())
    merke_neu()


def entferne():
    """Löscht nur, was Rastona geladen hat; eigene Dateien in dem Ordner bleiben."""
    for name, _, _ in DATEN["dateien"]:
        (ordner() / name).unlink(missing_ok=True)
    for o in [*{(ordner() / name).parent for name, _, _ in DATEN["dateien"]}, ordner()]:
        try:
            o.rmdir()
        except OSError:
            pass


def main(a):
    if a == ["holen"]:
        try:
            hole()
        except OSError as f:
            print(f"Die Schriften ließen sich nicht laden. Hast du Internet? ({f})", file=sys.stderr)
            return 1
    elif a == ["entfernen"]:
        entferne()
        merke_neu()
    elif a:
        print("Aufruf: rastona schriften [holen | entfernen]", file=sys.stderr)
        return 2
    for name, ersatz, wie in stand():
        print(f"  {'✗' if wie == 'fehlt' else '✓'} {name:28} {'ist da' if wie == 'echt' else ersatz if wie == 'ersatz' else 'fehlt'}")
    return 0
