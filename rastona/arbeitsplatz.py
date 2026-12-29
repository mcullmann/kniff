"""Arbeitsplätze von „Terminal“: eine benannte Aufteilung mit einem Ziel je Feld, die sich mit einem Klick wieder öffnet.

Sie stehen in ~/.config/rastona/arbeitsplaetze.json. Ein Arbeitsplatz hat Reiter, jeder Reiter ist ein Baum:
{"teil": "rechts" oder "unten", "bei": Anteil des ersten Teils, "a": Baum, "b": Baum} oder ein Feld mit seiner Art, etwa
{"art": "terminal", "ordner": …} oder {"art": "server", "server": Kennung, "adresse": …}. Hier steht nichts, was einen Bildschirm braucht.
"""
import json
import os
import re
import secrets
import shlex
import sys

from . import einstellungen, server

VORNE = "platz--"      # server.kennung() macht nie zwei Striche hintereinander, also verwechselt niemand Server und Arbeitsplatz
KENNUNG = re.compile(r"platz--[a-z0-9-]{1,40}")
FARBE = "#4a6fa5"
TIEFE, REITER = 5, 20


def datei():
    return einstellungen.ordner() / "arbeitsplaetze.json"


def _text(v, grenze=1000):
    return v.strip() if isinstance(v, str) and len(v) < grenze and v.isprintable() else ""


def pruefe_feld(f):
    """Ein Feld mit gültigen Werten, oder None bei einer Art, die diese Fassung nicht kennt."""
    if not isinstance(f, dict):
        return None
    aus = {"art": f.get("art"), "befehl": _text(f.get("befehl")), "weiter": f.get("weiter") is True,
           "sitzung": f["sitzung"] if isinstance(f.get("sitzung"), str) and re.fullmatch(r"[a-z0-9-]{1,60}", f["sitzung"]) else ""}
    if aus["art"] == "terminal":
        return {**aus, "ordner": _text(f.get("ordner"), 4096)}
    if aus["art"] == "server":
        try:
            adresse = server.adresse(server.pruefe_adresse(_text(f.get("adresse"))))
        except ValueError:
            return None
        return {**aus, "server": _text(f.get("server"), 60), "adresse": adresse, "name": _text(f.get("name"), 200) or adresse}
    return None


def pruefe_baum(b, tiefe=0, feld=pruefe_feld):
    """Der Baum ohne alles, was nicht passt; der Nachbar bekommt den Platz. „feld“ prüft ein Blatt."""
    if not isinstance(b, dict) or tiefe > TIEFE:
        return None
    if "teil" not in b:
        return feld(b)
    a, c = pruefe_baum(b.get("a"), tiefe + 1, feld), pruefe_baum(b.get("b"), tiefe + 1, feld)
    if not a or not c or b["teil"] not in ("rechts", "unten"):
        return a or c
    bei = b.get("bei")
    return {"teil": b["teil"], "bei": min(.95, max(.05, float(bei))) if isinstance(bei, (int, float)) and bei == bei else .5, "a": a, "b": c}


def pruefe_platz(p):
    if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not KENNUNG.fullmatch(p["id"]):
        return None
    reiter = [b for b in map(pruefe_baum, p["reiter"][:REITER] if isinstance(p.get("reiter"), list) else []) if b]
    return {"id": p["id"], "name": server.klar(_text(p.get("name"), 200)) or "Arbeitsplatz", "reiter": reiter} if reiter else None


def liste():
    try:
        d = json.loads(datei().read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError) as f:
        print(f"rastona: {datei()} ist nicht lesbar: {f}", file=sys.stderr)
        einstellungen.lege_beiseite(datei())
        return []
    aus = {p["id"]: p for p in map(pruefe_platz, d if isinstance(d, list) else []) if p}
    return list(aus.values())


def finde(text):
    alle = liste()
    return next((p for p in alle if p["id"] == text), None) or next((p for p in alle if p["name"].casefold() == text.casefold()), None)


def felder(baum):
    return felder(baum["a"]) + felder(baum["b"]) if "teil" in baum else [baum]


def merke(name, reiter, id=""):
    """Sichert einen Arbeitsplatz; mit id ersetzt er den alten."""
    name = server.klar(name)
    if not name:
        raise ValueError("Der Arbeitsplatz braucht einen Namen")
    alle = liste()
    if any(p["name"].casefold() == name.casefold() and p["id"] != id for p in alle):
        raise ValueError("Diesen Namen gibt es schon")
    if not any(p["id"] == id for p in alle):
        id = VORNE + server.kennung(name, {p["id"].removeprefix(VORNE) for p in alle})
    neu = pruefe_platz({"id": id, "name": name, "reiter": reiter})
    if not neu:
        raise ValueError("Hier ist noch nichts, was sich speichern lässt")
    vergeben = set()
    for b in neu["reiter"]:
        for f in felder(b):
            # Jedes Feld hat seine eigene Sitzung von tmux. Der Name bleibt, auch wenn das Feld wandert.
            if f["weiter"] and (not f["sitzung"] or f["sitzung"] in vergeben):
                f["sitzung"] = f"rastona-{id.removeprefix(VORNE)[:30]}-{secrets.token_hex(3)}"
            vergeben.add(f["sitzung"])
    einstellungen.sichere(datei(), [neu if p["id"] == id else p for p in alle] if any(p["id"] == id for p in alle) else [*alle, neu])
    return id


def entferne(id):
    einstellungen.sichere(datei(), [p for p in liste() if p["id"] != id])


def server_von(feld, alle):
    """Der Server eines Feldes. Steht er nicht mehr in der Liste, genügt die gemerkte Adresse."""
    s = next((s for s in alle if s["id"] == feld["server"]), None)
    if s:
        return s
    a = server.pruefe_adresse(feld["adresse"])
    return next((s for s in alle if all(s[k] == v for k, v in a.items())), None) or \
        {"id": server.kennung(feld["name"]), "name": feld["name"], **a, "befehl": "", "farbe": server.FARBEN[len(feld["name"]) % len(server.FARBEN)], "quelle": "platz", "zusatz": feld["adresse"]}


def skript(befehl, weiter, sitzung):
    """Was beim Öffnen eines Feldes läuft, hier oder auf dem Server. Danach bleibt immer eine Shell stehen."""
    danach = 'exec "${SHELL:-/bin/sh}" -l'
    innen = f"{befehl}\n{danach}" if befehl else danach
    if not weiter:
        return innen
    # Ohne die Zeile von tmux, und das Mausrad blättert zurück; beides gilt nur für diese Sitzung.
    ruf = f"exec tmux new-session -A -s {sitzung}" + (" " + shlex.quote(innen) if befehl else "") + r" \; set-option status off \; set-option mouse on"
    return f"if command -v tmux >/dev/null 2>&1; then {ruf}; fi\nprintf 'Hier fehlt das Programm tmux. Ohne tmux enden laufende Programme beim Schließen.\\n\\n'\n{innen}"


def aufruf(befehl, weiter, sitzung):
    return ["sh", "-c", skript(befehl, weiter, sitzung)]


def fernbefehl(s, start):
    """Der Befehl für ssh: Dort liest ihn erst die Shell der Person, deshalb steckt er ganz in Anführungszeichen."""
    befehl = start.get("befehl") or s["befehl"]
    if not start.get("weiter") and not start.get("befehl"):
        return s["befehl"]
    return shlex.join(aufruf(befehl, start.get("weiter"), start.get("sitzung") or "kniff"))      # so heißt die Sitzung auf dem Server seit jeher; dort läuft vielleicht noch etwas


# ---------------------------------------------------------------- Arbeitsplätze als Programme: Startmenü, Leiste, Suche
def bild(p):
    n = len(felder(p["reiter"][0]))
    kaesten = {1: ((24, 28, 48, 40),), 2: ((24, 28, 22, 40), (50, 28, 22, 40)), 3: ((24, 28, 22, 40), (50, 28, 22, 18), (50, 50, 22, 18))}.get(
        n, ((24, 28, 22, 18), (50, 28, 22, 18), (24, 50, 22, 18), (50, 50, 22, 18)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><rect x="8" y="12" width="80" height="72" rx="13" fill="{FARBE}"/>'
            f'<rect x="8" y="12" width="80" height="72" rx="13" fill="none" stroke="#ffffff" stroke-opacity=".28" stroke-width="2"/>'
            + "".join(f'<rect x="{x}" y="{y}" width="{b}" height="{h}" rx="3" fill="#ffffff"/>' for x, y, b, h in kaesten) + "</svg>")


def starter(p, bildpfad):
    name = p["name"].replace("\\", "\\\\")
    return (f"[Desktop Entry]\nType=Application\nName={name}\nGenericName=Arbeitsplatz\nComment=Arbeitsplatz im Terminal\nExec=/usr/bin/rastona terminal --arbeitsplatz {p['id']}\n"
            f"Icon={os.fspath(bildpfad)}\nCategories=Network;\nKeywords=Arbeitsplatz;Server;SSH;Terminal;\nOnlyShowIn=Rastona;\nStartupWMClass={server.VORNE}{p['id']}\n")
