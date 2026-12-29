"""Regeln für bestimmte Fenster und Automatik: geprüft, was von Hand in der Datei stehen könnte. Ohne Qt und Bildschirm."""
import re
from xml.sax.saxutils import escape

from . import tasten

LAGEN = {"": "Wie immer", "gross": "Ganz groß", "voll": "Vollbild", "links": "Links", "rechts": "Rechts", "oben": "Obere Hälfte", "unten": "Untere Hälfte",
         "obenlinks": "Oben links", "obenrechts": "Oben rechts", "untenlinks": "Unten links", "untenrechts": "Unten rechts",
         "drittel-links": "Linkes Drittel", "drittel-mitte": "Mittleres Drittel", "drittel-rechts": "Rechtes Drittel",
         "zweidrittel-links": "Zwei Drittel links", "zweidrittel-rechts": "Zwei Drittel rechts", "mitte": "In der Mitte"}
EBENEN = {"": "Normal", "vorn": "Immer vorn", "hinten": "Immer hinten"}
VORGABE = {"klasse": "", "titel": "", "lage": "", "flaeche": 0, "schirm": 0, "ebene": "", "rahmen": True, "leiste": True, "fokus": True, "deckkraft": 100}
EREIGNISSE = {"anmelden": "Beim Anmelden", "sperren": "Beim Sperren", "entsperren": "Nach dem Entsperren", "akku": "Ladekabel ab", "netz": "Ladekabel dran",
              "schirme": "Bildschirm an- oder abgesteckt", "uhrzeit": "Um eine Uhrzeit", "sonnenaufgang": "Bei Sonnenaufgang", "sonnenuntergang": "Bei Sonnenuntergang",
              "spiel-an": "Spielmodus geht an", "spiel-aus": "Spielmodus geht aus"}


def regel(r):
    """Eine Fensterregel mit allen Feldern oder None."""
    if not isinstance(r, dict):
        return None
    aus = dict(VORGABE)
    for k, v in VORGABE.items():
        w = r.get(k, v)
        if type(w) is float and w.is_integer():
            w = int(w)
        if type(w) is not type(v):
            return None
        aus[k] = w
    if not (aus["klasse"] or aus["titel"]) or not all(len(aus[k]) < 200 and aus[k].isprintable() for k in ("klasse", "titel")):
        return None
    if aus["lage"] not in LAGEN or aus["ebene"] not in EBENEN or not (0 <= aus["flaeche"] <= 9 and 0 <= aus["schirm"] <= 9 and 20 <= aus["deckkraft"] <= 100):
        return None
    return aus


def automatik(a):
    """Eine Automatik {wann, um, was, nach (Sekunden Wartezeit), an} oder None."""
    if not isinstance(a, dict) or not isinstance(a.get("wann"), str) or a["wann"] not in EREIGNISSE:
        return None
    um = a.get("um") or "08:00"
    try:
        was = tasten.pruefe_aktion(a.get("was", ""))
    except ValueError:
        return None
    nach = a.get("nach", 0)
    nach = int(nach) if isinstance(nach, (int, float)) and not isinstance(nach, bool) and 0 <= nach <= 600 else 0
    if not isinstance(um, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", um):
        return None
    return {"wann": a["wann"], "um": um, "was": was, "nach": nach, "an": a.get("an") is not False}


def gueltige(liste, form):
    return [r for r in map(form, liste if isinstance(liste, list) else []) if r]


def passt(r, klasse, titel):
    """Openbox kennt dieselben Platzhalter * und ?; Groß und klein zählen hier wie dort nicht."""
    def wie(muster, text):
        return not muster or re.fullmatch("".join({"*": ".*", "?": "."}.get(z) or re.escape(z) for z in muster), text, re.I | re.S) is not None
    return wie(r["klasse"], klasse) and wie(r["titel"], titel)


def openbox(liste):
    """Die Regeln für die Einrichtung von Openbox. Um Lage und Bildschirm kümmert sich Rastona, weil nur es seine Plätze kennt."""
    aus = []
    for r in liste:
        kopf = "".join(f' {k}="{escape(r[f], {chr(34): "&quot;"})}"' for k, f in (("class", "klasse"), ("title", "titel")) if r[f])
        z = ["<decor>no</decor>"] if not r["rahmen"] else []
        z += ["<skip_taskbar>yes</skip_taskbar>"] if not r["leiste"] else []
        z += ["<focus>no</focus>"] if not r["fokus"] else []
        z += [f"<desktop>{r['flaeche']}</desktop>"] if r["flaeche"] else []
        z += [f"<layer>{'above' if r['ebene'] == 'vorn' else 'below'}</layer>"] if r["ebene"] else []
        z += ["<maximized>yes</maximized>"] if r["lage"] == "gross" else []
        z += ["<fullscreen>yes</fullscreen>"] if r["lage"] == "voll" else []
        if z:
            aus.append(f"<application{kopf}>{''.join(z)}</application>")
    return "\n".join(aus)


def picom(liste):
    """Durchsichtige Fenster: Regeln für picom. Dort zählen reguläre Ausdrücke; für Anführungszeichen und \\ steht der Punkt (beliebiges Zeichen)."""
    def muster(t):
        return "^" + "".join({"*": ".*", "?": "."}.get(z) or ("." if z in "'\"\\" else re.sub(r"([.^$|()\[\]{}+/])", r"\\\1", z)) for z in t) + "$"
    aus = []
    for r in liste:
        if r["deckkraft"] < 100:
            teile = [f"{was} ~?= '{muster(r[f])}'" for was, f in (("class_g", "klasse"), ("name", "titel")) if r[f]]
            if teile:
                aus.append(f"{r['deckkraft']}:" + " && ".join(teile))
    return aus
