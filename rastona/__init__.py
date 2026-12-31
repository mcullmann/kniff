import json
import os
import re
import sys
from pathlib import Path

# Bis 0.62 hieß Rastona „Kniff“. Startet sich eine Oberfläche von damals nach dem Update neu, bringt sie ihre Umgebung noch unter dem alten Namen mit.
for _k in [k for k in os.environ if k.startswith("KNIFF_")]:
    os.environ.setdefault("RASTONA_" + _k[6:], os.environ[_k])


# Unter diesem Namen speichert sich alles, siehe grundlage.py
NAME = "rastona"

# Rastona ist auf Deutsch geschrieben. Für andere Sprachen legt paket/sprachen beim Packen eine übersetzte Kopie dieses Ordners an
# (sprachen/en/rastona …). Hier wird die passende ausgesucht, bevor irgendetwas anderes geladen ist. Siehe docs/sprachen.md
def _kuerzel(wert):
    return wert.split(".")[0].split("@")[0].split("_")[0].lower()


def _gewuenscht():
    """Kürzel der Reihe nach: eigene Wahl in Rastona, dann die Sprache der Anmeldung. Leer: keine Angabe."""
    if os.environ.get("RASTONA_SPRACHE"):
        return [_kuerzel(os.environ["RASTONA_SPRACHE"])]
    try:
        ordner = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona"
        eigene = json.loads((ordner / "einstellungen.json").read_text("utf-8"))["system"]["rastona.sprache"]
        if isinstance(eigene, str) and eigene:
            return [_kuerzel(eigene)]
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        pass
    ort = next((os.environ[v] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "")
    if _kuerzel(ort) in ("", "c", "posix"):
        return []
    return [_kuerzel(s) for s in [*os.environ.get("LANGUAGE", "").split(":"), ort] if s]


def _waehle(hier):
    """(Kürzel, Ordner mit den Bausteinen, Ordner über dem deutschen Original)"""
    if (hier / "sprache").exists():         # wir sind selbst eine Übersetzung
        return (hier / "sprache").read_text("utf-8").strip(), hier, hier.parents[2]
    gewuenscht = _gewuenscht()
    for s in [*gewuenscht, "en"] if gewuenscht else []:
        if s == "de":
            break
        if s.isalpha() and (hier.parent / "sprachen" / s / "rastona/sprache").exists():
            return s, hier.parent / "sprachen" / s / "rastona", hier.parent
    return "de", hier, hier.parent


_sprache, _ordner, WURZEL = _waehle(Path(__file__).resolve().parent)
__path__ = [str(_ordner)]


def start(modul, *angaben):
    """Aufruf, der ein Modul von Rastona in einem eigenen Vorgang startet. Nie „-m“: Das lädt Code aus dem aktuellen Ordner, siehe start.py"""
    return [sys.executable, "-I", "-B", str(WURZEL / "rastona/start.py"), modul, *angaben]


def sprache():
    """In welcher Sprache Rastona gerade spricht: „de“, „en“ …"""
    return _sprache


def sprachen():
    """Kürzel aller Sprachen, die eingerichtet sind"""
    return ["de", *sorted(p.parent.parent.name for p in WURZEL.glob("sprachen/*/rastona/sprache"))]


def meldung(text):
    """Übersetzt, was ein Hilfsprogramm mit Verwaltungsrechten meldet. Diese Programme liegen außerhalb dieses Ordners und sprechen immer Deutsch."""
    global _meldungen
    if _meldungen is None:
        try:
            liste = json.loads((_ordner / "daten/meldungen.json").read_text("utf-8"))
        except (OSError, ValueError):
            liste = {}
        _meldungen = [(re.compile("(.+?)".join(map(re.escape, re.split(r"\{\d\}", von))), re.S), nach) for von, nach in sorted(liste.items(), key=lambda z: -len(z[0]))]
    for von, nach in _meldungen:
        if m := von.fullmatch(text):
            return re.sub(r"\{(\d)\}", lambda k: m[int(k[1]) + 1], nach)
        if not von.groups and (m := von.match(text)):           # „… ließ sich nicht anlegen. Meldung: …“
            return nach + text[m.end():]
    return text


_meldungen = None
