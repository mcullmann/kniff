"""Die Plätze der Zwischenablage: feste Texte (dauerhaft in ~/.config/rastona/ablage.json) und zuletzt Kopiertes (nur im Arbeitsspeicher).

Ein fester Text behält seine Ziffer; Kopiertes füllt der Reihe nach die übrigen. Hier steht nichts, was Bildschirm oder Qt braucht.
"""
import json
import sys

from . import einstellungen

PLAETZE = 9
LAENGE = 100_000        # Zeichen je festem Text
NAMENSLAENGE = 40
SICHTBAR = 400          # so viel von einem Text geht an die Oberfläche; mehr macht sie bei großen Texten nur langsam


def datei():
    return einstellungen.ordner() / "ablage.json"


def klar(name):
    return " ".join("".join(z if z.isprintable() else " " for z in name).split())[:NAMENSLAENGE]


def eintrag(v):
    """Ein fester Text aus der Datei oder der Oberfläche, oder None."""
    if not isinstance(v, dict) or type(v.get("platz")) is not int or not 1 <= v["platz"] <= PLAETZE:
        return None
    text, name = v.get("text"), v.get("name", "")
    if not einstellungen.ist_text(text) or not text.strip() or len(text) > LAENGE or not einstellungen.ist_text(name):
        return None
    return {"platz": v["platz"], "name": klar(name), "text": text}


def gueltige(liste):
    """Je Platz höchstens ein Text, nach Plätzen geordnet."""
    aus = {}
    for e in filter(None, map(eintrag, liste if isinstance(liste, list) else [])):
        aus.setdefault(e["platz"], e)
    return [aus[p] for p in sorted(aus)]


def lies():
    try:
        d = json.loads(datei().read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError) as f:
        print(f"rastona: {datei()} ist nicht lesbar: {f}", file=sys.stderr)
        einstellungen.lege_beiseite(datei())
        return []
    return gueltige(d.get("fest") if isinstance(d, dict) else None)


def schreibe(fest):
    einstellungen.sichere(datei(), {"fest": fest})


def freie(fest):
    belegt = {e["platz"] for e in fest}
    return [p for p in range(1, PLAETZE + 1) if p not in belegt]


def anordnen(fest, verlauf):
    """Alle Zeilen in der Reihenfolge ihrer Ziffern; was keine mehr abbekommt, hat platz 0 und steht dahinter."""
    zeilen = [{"id": f"fest-{e['platz']}", "text": e["text"], "bild": "", "name": e["name"], "fest": True, "platz": e["platz"]} for e in fest]
    frei = freie(fest)
    for i, z in enumerate(verlauf):
        zeilen.append({"id": z["id"], "text": z["text"], "bild": z["bild"], "name": z.get("name", ""), "fest": False, "platz": frei[i] if i < len(frei) else 0})
    return sorted(zeilen, key=lambda z: z["platz"] or PLAETZE + 1)


def kurz(z):
    """Dieselbe Zeile für die Oberfläche, mit höchstens SICHTBAR Zeichen Text."""
    text = z["text"].strip()
    return {**z, "text": text[:SICHTBAR] + ("…" if len(text) > SICHTBAR else "")}


def finde(zeilen, wort):
    """Zeilen, in denen jedes gesuchte Wort vorkommt."""
    worte = wort.casefold().split()
    if not worte:
        return zeilen
    return [z for z in zeilen if all(w in (z["name"] + "\n" + (z["text"] or "bild")).casefold() for w in worte)]


# ---------------------------------------------------------------- Einfügen
# Fensterklassen von Terminals ohne „terminal“ im Namen, klein geschrieben. Dort bedeutet Strg+V etwas anderes.
TERMINALS = {"konsole", "yakuake", "guake", "tilda", "tilix", "terminator", "kitty", "alacritty", "ghostty", "com.mitchellh.ghostty",
             "wezterm", "org.wezfurlong.wezterm", "kgx", "org.gnome.console", "org.gnome.ptyxis", "cool-retro-term", "terminology",
             "sakura", "termite", "roxterm", "st", "st-256color"}
ALTE_TERMINALS = {"xterm", "uxterm", "urxvt", "rxvt", "rxvt-unicode"}
AUSWAHLTASTEN = ("Shift_L", "Insert")


def einfuegetasten(klasse):
    """Womit das Programm eines Fensters einfügt, je nach Fensterklasse."""
    k = klasse.casefold()
    if k in ALTE_TERMINALS:
        return AUSWAHLTASTEN
    return ("Control_L", "Shift_L", "v") if k in TERMINALS or "terminal" in k else ("Control_L", "v")
