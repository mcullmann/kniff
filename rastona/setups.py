"""Setups: Welche Programme offen sind, was sie zeigen und wo sie liegen, unter einem Namen gemerkt und mit einem Klick wieder da.

Sie stehen in ~/.config/rastona/setups.json, die zuletzt benutzte Sitzung daneben in sitzung.json. Ein Setup hat Fenster von unten nach oben:
{"marke", "art": "programm", "terminal" oder "dateien", "prog", "name", "klasse", "titel", "flaeche", "schirm", "lage", "zustand", …}
„lage“ ist ein Name aus fenster.PLAETZE oder ein Anteil der freien Fläche [x, y, Breite, Höhe]; so passt sie auch auf einen anderen Bildschirm.
Reiter von „Terminal“ und „Dateien“ sind Bäume wie bei den Arbeitsplätzen (arbeitsplatz.py). Hier steht nichts, was einen Bildschirm braucht.
"""
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import sqlite3
import struct
import sys
import tempfile
import time
from html import unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

from . import arbeitsplatz, design, einstellungen, server

VORNE = "setup--"
LETZTE = "setup--"          # Kennung der von selbst gemerkten Sitzung: ohne Namen, also nie die eines gespeicherten Setups
ROLLE = "rastona-setup:"      # WM_WINDOW_ROLE eines Fensters, das „Terminal“ oder „Dateien“ für ein Setup öffnet; dahinter steht die Marke
OHNE_ORT = "rastona-ohne-ort"    # WM_WINDOW_ROLE eines Fensters von „Dateien“, dessen Platz niemand bestimmt hat (fensterplatz.py)
KENNUNG = re.compile(r"setup--[a-z0-9-]{1,40}")
ZUSTAENDE = ("", "gross", "voll", "klein")
ANDERE = {"klein": "In die Leiste legen", "lassen": "Stehen lassen", "zu": "Schließen"}
FARBE = "#3f8f7a"
VIELE, GANZE = 60, 60       # Fenster je Setup, Setups
UEBERALL = -1               # Arbeitsfläche eines Fensters, das auf allen zu sehen ist

# Was außer den Fenstern noch dazugehören kann: Kennung -> (Name, Zeichen, nur für Experten)
DAZU = {
    "skin": ("Skin", "pinsel", False),
    "grund": ("Hintergrundbild", "bild", False),
    "leiste": ("Programme in Leiste und Startmenü", "nadel", False),
    "still": ("Nicht stören", "glocke", False),
    "ton": ("Lautstärke", "ton", False),
    "tongeraet": ("Lautsprecher oder Kopfhörer", "kopfhoerer", True),
    "nacht": ("Nachtlicht", "schlaf", True),
    "anordnung": ("Anordnung der Bildschirme", "monitor", True),
    "namen": ("Namen der Arbeitsflächen", "stapel", True),
    "ordnen": ("Fenster ordnen sich selbst", "gitter", True),
    "spiel": ("Spielmodus", "spielgeraet", True),
    "ki": ("KI ausschalten", "ki", False),
}


def datei():
    return einstellungen.ordner() / "setups.json"


def sitzungsdatei():
    return einstellungen.ordner() / "sitzung.json"


def _text(v, grenze=1000):
    return v if isinstance(v, str) and len(v) < grenze and v.isprintable() else ""


# ---------------------------------------------------------------- Was nie gespeichert wird
GEHEIM = re.compile(r"(?i)pass(w|$|[-_:=])|passphrase|kennwort|pwd|secret|token|api[-_]?key|credential|^[-/]p(:|=|$)|^-p.|://[^/@\s]*:[^/@\s]*@")
GEHEIME_ANGABE = re.compile(r"(?i)(^|[?&#;_-])(code|token|\w*token|key|\w*key|auth|\w*secret|sig|signature|session\w*|sid|pass\w*|pwd|otp|state|nonce|ticket|jwt)=")


def harmlos(argumente):
    """Enthält ein Aufruf etwas, das nach einem Passwort aussieht? Dann merkt sich Rastona lieber gar nichts davon."""
    return not any(GEHEIM.search(a) for a in argumente)


def saubere_adresse(u):
    """Eine Webadresse ohne Zugangsdaten und ohne Teile, mit denen sich jemand anmelden könnte; sonst leer."""
    if not isinstance(u, str) or len(u) > 4000 or not u.isprintable() or " " in u:
        return ""
    try:
        t = urlsplit(u)
        wo = t.hostname
    except ValueError:
        return ""
    if t.scheme not in ("http", "https") or not wo:
        return ""
    netz = t.netloc.rpartition("@")[2]
    return urlunsplit((t.scheme, netz, t.path, "" if GEHEIME_ANGABE.search(t.query) else t.query, "" if GEHEIME_ANGABE.search(t.fragment) else t.fragment))


def klar(titel):
    """Ein Fenstertitel in einer Zeile. Firefox und Chromium setzen auf Deutsch geschützte Leerzeichen hinein, die sonst als unlesbar gälten."""
    return " ".join("".join(c if c.isprintable() else " " for c in titel).split())[:380] if isinstance(titel, str) else ""


BROWSER = re.compile(r"(?i)firefox|librewolf|waterfox|floorp|navigator|mullvad|tor.browser|^zen|chrom|brave|vivaldi|edge|opera|epiphany|falkon")


def im_fach(pfad, faecher):
    """Liegt dieser Ordner oder diese Datei in einem offenen Geheimfach? Auch über einen Verweis dorthin."""
    p = unquote(pfad[7:]) if pfad.startswith("file://") else pfad
    return p.startswith("/") and any(q == f or q.startswith(f + "/") for f in faecher for q in (os.path.normpath(p), os.path.realpath(p)))


def ohne_faecher(f, faecher):
    """Das Fenster ohne alles, was in einem offenen Geheimfach liegt: Auch Namen von dort sollen nirgends sonst stehen."""
    faecher = {q for o in faecher for q in (os.path.normpath(o), os.path.realpath(o))}
    if not faecher:
        return f

    def lauf(b):
        if "teil" in b:
            return {**b, "a": lauf(b["a"]), "b": lauf(b["b"])}
        if b["art"] == "konsole":
            return {**b, "baum": lauf(b["baum"])}
        if b["art"] == "ordner" and im_fach(b["uri"], faecher):
            return {**b, "uri": "rastona:start"}
        if b["art"] == "terminal" and im_fach(b["ordner"], faecher):
            return {**b, "ordner": ""}
        return b
    if f["art"] != "programm":
        return {**f, "reiter": [lauf(b) for b in f["reiter"]]}
    dateien = [d for d in f["dateien"] if not im_fach(d, faecher)]
    # Ob ein Titel eine Datei aus dem Fach nennt, ist nicht sicher zu erkennen. Er bleibt nur, wenn er eine von woanders zeigt.
    return {**f, "dateien": dateien, "titel": f["titel"] if dateien else "", "aufruf": [] if any(im_fach(a, faecher) for a in f["aufruf"]) else f["aufruf"]}


# ---------------------------------------------------------------- Prüfen
def pruefe_blatt(f):
    """Ein Feld in „Dateien“: Ordner, Browser oder ein Terminal, das selbst wieder geteilt sein kann."""
    if not isinstance(f, dict):
        return None
    if f.get("art") == "ordner":
        return {"art": "ordner", "uri": _text(f.get("uri"), 8000) or "rastona:start"}
    if f.get("art") == "browser":
        return {"art": "browser", "adressen": adressen(f.get("adressen"))}
    if f.get("art") == "konsole":
        b = arbeitsplatz.pruefe_baum(f.get("baum"))
        return {"art": "konsole", "baum": b} if b else None
    return None


def adressen(v):
    return [a for a in map(saubere_adresse, v[:60] if isinstance(v, list) else []) if a]


def zahl(v, von, bis, sonst):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and von <= v <= bis else sonst


def pruefe_lage(v):
    if isinstance(v, str) and re.fullmatch(r"[a-z-]{1,24}", v):
        return v
    if isinstance(v, list) and len(v) == 4 and all(zahl(a, -2, 3, None) is not None for a in v) and v[2] > .01 and v[3] > .01:
        return [round(float(a), 4) for a in v]
    return ""


def pruefe_fenster(f):
    """Ein Fenster mit gültigen Werten oder None."""
    if not isinstance(f, dict) or f.get("art") not in ("programm", "terminal", "dateien"):
        return None
    marke = f.get("marke")
    aus = {"marke": marke if isinstance(marke, str) and re.fullmatch(r"[0-9a-f]{8}", marke) else secrets.token_hex(4), "art": f["art"],
           **{k: _text(f.get(k), 400) for k in ("prog", "name", "klasse")}, "titel": klar(f.get("titel")) if f["art"] == "programm" else "",
           "flaeche": int(zahl(f.get("flaeche"), UEBERALL, 31, 0)), "schirm": int(zahl(f.get("schirm"), 0, 15, 0)), "lage": pruefe_lage(f.get("lage")),
           "zustand": f["zustand"] if f.get("zustand") in ZUSTAENDE else "", "stapel": int(zahl(f.get("stapel"), 0, 999, 0)), "paar": int(zahl(f.get("paar"), 0, 999, 0))}
    if f["art"] == "programm":
        if not aus["prog"] and not aus["klasse"]:
            return None
        aus["dateien"] = [d for d in f["dateien"][:20] if _text(d, 4096).startswith("/")] if isinstance(f.get("dateien"), list) else []
        aus["adressen"] = adressen(f.get("adressen"))
        aufruf = f.get("aufruf")
        aus["aufruf"] = aufruf if isinstance(aufruf, list) and 0 < len(aufruf) < 60 and all(isinstance(a, str) and len(a) < 4096 and "\0" not in a for a in aufruf) and startbar(aufruf) else []
        return aus
    blatt = arbeitsplatz.pruefe_feld if f["art"] == "terminal" else pruefe_blatt
    aus["reiter"] = [b for b in (arbeitsplatz.pruefe_baum(b, 0, blatt) for b in (f["reiter"][:40] if isinstance(f.get("reiter"), list) else [])) if b]
    aus["aktuell"] = int(zahl(f.get("aktuell"), 0, max(0, len(aus["reiter"]) - 1), 0))
    return aus if aus["reiter"] else None


def pruefe_ordnung(k, marken, tiefe=0):
    """Die Aufteilung der selbstordnenden Fenster: ein Baum, dessen Blätter Marken sind."""
    if isinstance(k, str):
        return k if k in marken else None
    if not isinstance(k, dict) or tiefe > 20:
        return None
    a, b = pruefe_ordnung(k.get("a"), marken, tiefe + 1), pruefe_ordnung(k.get("b"), marken, tiefe + 1)
    return {"quer": k.get("quer") is True, "anteil": float(zahl(k.get("anteil"), .05, .95, .5)), "a": a, "b": b} if a and b else a or b


def pruefe_dazu(d):
    """Nur, was Rastona kennt, und jeder Wert in der richtigen Form."""
    d = d if isinstance(d, dict) else {}
    texte = lambda v: [t for t in v if einstellungen.ist_text(t)][:200] if isinstance(v, list) else None      # noqa: E731
    form = {"skin": lambda v: v if isinstance(v, str) and re.fullmatch(r"[\w-]{1,80}", v) else None,
            "grund": lambda v: {"wahl": v["wahl"], "bild": _text(v.get("bild"), 4096)} if isinstance(v, dict) and _text(v.get("wahl"), 80) else None,
            "leiste": lambda v: {"leiste": texte(v.get("leiste")), "kacheln": texte(v.get("kacheln"))} if isinstance(v, dict) and texte(v.get("leiste")) is not None and texte(v.get("kacheln")) is not None else None,
            "ton": lambda v: int(v) if zahl(v, 0, 150, None) is not None else None,
            "tongeraet": lambda v: v if isinstance(v, str) and re.fullmatch(r"[\w.:-]{1,300}", v) else None,
            "anordnung": lambda v: _text(v, 41) or None, "namen": lambda v: v if isinstance(v, str) and len(v) < 400 and v.isprintable() else None,
            "ki": lambda v: "aus" if v == "aus" else None}
    ob = lambda v: v if isinstance(v, bool) else None      # noqa: E731
    return {k: w for k in DAZU if k in d and (w := form.get(k, ob)(d[k])) is not None}


def pruefe_setup(s, letzte=False):
    if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not (KENNUNG.fullmatch(s["id"]) or letzte):
        return None
    return {"id": s["id"], "name": server.klar(_text(s.get("name"), 200)).strip() or "Setup", **pruefe_inhalt(s),
            "vorher": pruefe_inhalt(s["vorher"]) if isinstance(s.get("vorher"), dict) else None,
            "andere": s["andere"] if s.get("andere") in ANDERE else "klein", "hier": s.get("hier") is True, "netz": _text(s.get("netz"), 200), "dazu": pruefe_dazu(s.get("dazu"))}


def pruefe_inhalt(s):
    """Der Teil, den „jetzigen Stand übernehmen“ austauscht."""
    fenster = [f for f in map(pruefe_fenster, s["fenster"][:VIELE] if isinstance(s.get("fenster"), list) else []) if f]
    marken = {f["marke"] for f in fenster}
    flaechen = sorted({int(f) for f in s["flaechen"] if zahl(f, 0, 31, None) is not None}) if isinstance(s.get("flaechen"), list) else []
    ordnung = {k: b for k, b in ((k, pruefe_ordnung(v, marken)) for k, v in s["ordnung"].items() if re.fullmatch(r"\d{1,2}/\d{1,2}", k)) if b} if isinstance(s.get("ordnung"), dict) else {}
    return {"fenster": fenster, "flaechen": flaechen, "vorn": int(zahl(s.get("vorn"), 0, 31, 0)), "ordnung": ordnung, "zeit": int(zahl(s.get("zeit"), 0, 1e11, 0))}


# ---------------------------------------------------------------- Lesen und schreiben
def liste():
    try:
        d = json.loads(datei().read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError) as f:
        print(f"rastona: {datei()} ist nicht lesbar: {f}", file=sys.stderr)
        einstellungen.lege_beiseite(datei())
        return []
    aus = {s["id"]: s for s in map(pruefe_setup, d if isinstance(d, list) else []) if s}
    return list(aus.values())


def letzte():
    """Die von selbst gemerkte Sitzung oder None."""
    try:
        s = json.loads(sitzungsdatei().read_text("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    s = pruefe_setup({**s, "id": LETZTE, "name": "Letztes Mal"} if isinstance(s, dict) else None, True)
    return s if s and s["fenster"] else None


def finde(text):
    if text == LETZTE:
        return letzte()
    alle = liste()
    return next((s for s in alle if s["id"] == text), None) or next((s for s in alle if s["name"].casefold() == text.strip().casefold()), None)


def eintrag(id, marke):
    """Ein einzelnes Fenster; so fragen „Terminal“ und „Dateien“ danach."""
    s = finde(id)
    return next((f for f in s["fenster"] if f["marke"] == marke), None) if s else None


def schreibe(alle):
    einstellungen.sichere(datei(), alle)


def freier_name(name):
    """Einen Namen, den es schon gibt, ergänzt eine Zahl."""
    name = server.klar(name).strip()[:40].strip()
    if not name:
        raise ValueError("Das Setup braucht einen Namen")
    da = {s["name"].casefold() for s in liste()}
    return next(n for n in [name, *(f"{name} {i}" for i in range(2, 1000))] if n.casefold() not in da)


def merke(name, inhalt):
    """Ein neues Setup; gibt es zurück."""
    alle = liste()
    if len(alle) >= GANZE:
        raise ValueError("Das sind schon sehr viele Setups. Bitte erst eins löschen.")
    name = freier_name(name)
    neu = pruefe_setup({"id": VORNE + server.kennung(name, {s["id"].removeprefix(VORNE) for s in alle})[:40], "name": name, **inhalt})
    if not neu or not neu["fenster"]:
        raise ValueError("Es ist noch kein Programm offen, das sich merken lässt")
    schreibe([*alle, neu])
    return neu


def aendere(id, **werte):
    """Ändert einzelne Angaben. Gibt das Setup zurück, None, wenn es fehlt."""
    alle, aus = liste(), None
    for i, s in enumerate(alle):
        if s["id"] == id:
            aus = alle[i] = pruefe_setup({**s, **werte})
    if aus:
        schreibe(alle)
    return aus


def uebernimm(id, inhalt):
    """Tauscht den Inhalt aus und behält den alten, falls das ein Versehen war."""
    s = finde(id)
    return aendere(id, **inhalt, vorher={k: s[k] for k in ("fenster", "flaechen", "vorn", "ordnung", "zeit")}) if s and inhalt.get("fenster") else None


def alter_stand(id):
    """Der Stand vor dem letzten Übernehmen; noch einmal aufgerufen, kommt der neuere zurück."""
    s = finde(id)
    return uebernimm(id, s["vorher"]) if s and s["vorher"] and s["vorher"]["fenster"] else None


def benenne(id, name):
    s = finde(id)
    name = server.klar(name).strip()[:40].strip()
    if s and name and name != s["name"]:
        aendere(id, name=name if name.casefold() == s["name"].casefold() else freier_name(name))


def entferne(id):
    schreibe([s for s in liste() if s["id"] != id])


def merke_sitzung(inhalt):
    einstellungen.sichere(sitzungsdatei(), inhalt)


# ---------------------------------------------------------------- Was in einem Terminal läuft
WERKZEUGE = {"htop", "btop", "top", "nvtop", "glances", "mc", "ranger", "yazi", "tmux"}
SSH_MIT_WERT = "BbcDEeFIiJLlmOopQRSWw"


def wiederholbar(argumente):
    """Der Befehl, der sich beim Wiederherstellen gefahrlos noch einmal starten lässt, sonst leer.

    Nur Anmeldungen auf anderen Rechnern und reine Anzeigen; ein Kopieren oder Löschen darf nie von selbst noch einmal laufen."""
    if not argumente or not harmlos([a for a in argumente[1:] if not re.fullmatch(r"-p\d{0,5}", a)]):
        return ""
    name = os.path.basename(argumente[0])
    if name == "tmux":
        # Zurück in dieselbe Sitzung; gibt es sie nicht mehr, beginnt sie leer. Ein Befehl dahinter kommt nie mit.
        ziel = next((b for a, b in zip(argumente[2:], argumente[3:]) if a in ("-s", "-t")), "") if argumente[1:2] and argumente[1] in ("a", "attach", "attach-session", "new", "new-session") else ""
        return f"tmux new -A -s {ziel}" if re.fullmatch(r"\w[\w-]{0,60}", ziel) else "tmux"
    if name in WERKZEUGE:
        return name
    if name not in ("ssh", "mosh") or any(re.search(r"(?i)(remote|local)command", a) for a in argumente[1:]):
        return ""
    ziele, i = 0, 1
    while i < len(argumente):
        a = argumente[i]
        if a.startswith("-") and len(a) > 1 and not ziele:
            # „-p 22“ braucht noch das nächste Wort, „-p22“ nicht
            stelle = next((j for j, b in enumerate(a[1:]) if b in SSH_MIT_WERT), None) if name == "ssh" else None
            i += 1 + (stelle == len(a) - 2 if stelle is not None else 0)
            continue
        ziele += 1
        i += 1
    return shlex.join([name, *argumente[1:]]) if ziele == 1 else ""      # mit einem Befehl dahinter liefe der noch einmal


# ---------------------------------------------------------------- Was ein Programm zeigt
FERNE = {"remmina", "org.remmina.remmina", "virt-viewer", "remote-viewer", "virt-manager", "vncviewer", "xtigervncviewer", "xfreerdp", "xfreerdp3", "sdl-freerdp", "sdl-freerdp3", "rdesktop", "spicy", "gvncviewer",
         "krdc", "virtualboxvm", "vmplayer", "vmware", "vmware-view", "moonlight", "x2goclient", "nxplayer"}


def startbar(aufruf):
    """Darf Rastona diesen Aufruf von selbst wiederholen? Nur das bloße Programm oder eine Verbindung: Was Angaben bewirken, weiß niemand."""
    return len(aufruf) == 1 or os.path.basename(aufruf[0]).casefold() in FERNE and harmlos(aufruf[1:])


def lies_aufruf(pid):
    try:
        aus = [a.decode("utf-8", "replace") for a in Path(f"/proc/{int(pid)}/cmdline").read_bytes().rstrip(b"\0").split(b"\0")] if pid else []
    except (OSError, ValueError):
        return []
    # Manche Programme (Chromium) schreiben sich in eine einzige Zeile um. Wo ein Name mit Leerzeichen endet, steht dann nicht mehr da.
    return aus if len(aus) != 1 or " " not in aus[0] or os.path.exists(aus[0]) else []


def fernaufruf(aufruf, titel, heim=None):
    """Programme, die einen anderen Rechner oder eine VM zeigen, beginnen sonst mit einer leeren Auswahl. Ohne alles, was nach Passwort aussieht."""
    if not aufruf:
        return []
    name = os.path.basename(aufruf[0]).casefold()
    if name not in FERNE:
        return []
    if "remmina" in name:       # ein Vorgang für alle Verbindungen; der Titel nennt die Verbindung
        for p in sorted((Path(heim or Path.home()) / ".local/share/remmina").glob("*.remmina")):
            try:
                m = re.search(r"^name=(.+)$", p.read_text("utf-8", "replace"), re.M)
            except OSError:
                continue
            if m and (m[1].strip() == titel.strip() or titel.startswith(m[1].strip() + " ")):
                return ["remmina", "-c", str(p)]
        return []
    if name == "virt-manager":
        m = re.fullmatch(r"(.+) (?:on|auf|an) .*", titel)
        return ["virt-manager", "--connect", "qemu:///system", "--show-domain-console", m[1]] if m and "/" not in m[1] else []
    return aufruf if len(aufruf) > 1 and harmlos(aufruf[1:]) else []


def steht_im_titel(name, titel):
    """Ganz, nicht als Teil eines längeren Namens."""
    return len(name) > 2 and re.search(r"(?<![\w.-])" + re.escape(name) + r"(?!\w)", titel) is not None


def dokumente(titel, aufruf, xbel=None):
    """Welche Datei zeigt dieses Fenster? Aus dem Aufruf des Programms und der Liste „zuletzt benutzt“ des Systems, soweit der Titel sie nennt."""
    if not titel:
        return []
    for a in aufruf[1:]:
        p = unquote(a[7:]) if a.startswith("file:///") else a
        if p.startswith("/") and steht_im_titel(os.path.basename(p), titel) and os.path.isfile(p):
            return [p]
    treffer = [(zeit, p) for zeit, p in zuletzt_benutzt(xbel) if steht_im_titel(os.path.basename(p), titel)]
    return next(([p] for _, p in sorted(treffer, reverse=True) if os.path.isfile(p)), [])


_xbel = {}


def zuletzt_benutzt(pfad=None):
    """[(Zeit, Pfad)] aus recently-used.xbel; gemerkt, bis sich die Datei ändert."""
    p = Path(pfad or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "recently-used.xbel")
    try:
        stand = str(p), p.stat().st_mtime_ns
        if _xbel.get("stand") != stand:
            text = p.read_text("utf-8", "replace") if p.stat().st_size < 30_000_000 else ""
            _xbel.update(stand=stand, liste=[(m[2], unquote(unescape(m[1]))) for m in re.finditer(r'<bookmark href="file://(/[^"]+)"[^>]*? modified="([^"]*)"', text)])
        return _xbel["liste"]
    except OSError:
        return []


# ---------------------------------------------------------------- Welche Seiten ein Browserfenster zeigt
def lz4(roh):
    """Entpackt das Format „mozLz40“, in dem Firefox seine Sitzung ablegt."""
    if roh[:8] != b"mozLz40\0":
        raise ValueError("kein mozLz40")
    soll = struct.unpack("<I", roh[8:12])[0]
    if soll > 200_000_000:
        raise ValueError("zu groß")
    aus, i, n = bytearray(), 12, len(roh)

    def laenge(l, i):
        while l >= 15:
            b = roh[i]
            i += 1
            l += b
            if b < 255:
                break
        return l, i
    try:
        while i < n:
            kopf = roh[i]
            l, i = laenge(kopf >> 4, i + 1)
            aus += roh[i:i + l]
            i += l
            if i >= n:
                break
            weit = roh[i] | roh[i + 1] << 8
            l, i = laenge(kopf & 15, i + 2)
            l += 4
            ab = len(aus) - weit
            if weit == 0 or ab < 0 or len(aus) + l > soll:
                raise ValueError("beschädigt")
            if weit >= l:
                aus += aus[ab:ab + l]
            else:
                aus += (bytes(aus[ab:]) * (l // weit + 1))[:l]
    except IndexError:
        raise ValueError("beschädigt") from None
    if len(aus) != soll:
        raise ValueError("unvollständig")
    return bytes(aus)


def fuchsfenster(profile):
    """[{titel, adressen}] aller offenen Fenster; private stehen dort nie."""
    aus = []
    for p in profile:
        try:
            d = json.loads(lz4((Path(p) / "sessionstore-backups/recovery.jsonlz4").read_bytes()))
            for w in d["windows"]:
                seiten = [t["entries"][min(max(1, t.get("index", 1)), len(t["entries"])) - 1] for t in w["tabs"] if t.get("entries")]
                vorn = w["tabs"][min(max(1, w.get("selected", 1)), len(w["tabs"])) - 1] if w["tabs"] else {}
                titel = vorn["entries"][min(max(1, vorn.get("index", 1)), len(vorn["entries"])) - 1].get("title", "") if vorn.get("entries") else ""
                aus.append({"titel": titel, "adressen": adressen([s.get("url") for s in seiten])})
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError):
            continue
    return aus


def chromsitzung(roh):
    """Dasselbe aus der Sitzungsdatei von Chromium und Verwandten: eine Folge kurzer Befehle (SNSS)."""
    if roh[:4] != b"SNSS":
        return []
    reiter, vorn, zu = {}, {}, set()

    def r(k):
        return reiter.setdefault(k, {"fenster": 0, "platz": 0, "jetzt": 0, "seiten": {}})

    def wort(p, i, breit=1):
        l = struct.unpack_from("<i", p, i)[0]
        if not 0 <= l < 100_000 or i + 4 + l * breit > len(p):
            raise ValueError
        return p[i + 4:i + 4 + l * breit].decode("utf-8" if breit == 1 else "utf-16-le", "replace"), i + 4 + (l * breit + 3) // 4 * 4
    i = 8
    while i + 3 <= len(roh):
        gross, art = struct.unpack_from("<HB", roh, i)
        p = roh[i + 3:i + 2 + gross]
        i += 2 + gross
        try:
            if art == 0:
                f, k = struct.unpack_from("<ii", p)
                r(k)["fenster"] = f
            elif art == 2:
                k, wo = struct.unpack_from("<ii", p)
                r(k)["platz"] = wo
            elif art == 6:
                k, nr = struct.unpack_from("<ii", p, 4)
                url, j = wort(p, 12)
                r(k)["seiten"][nr] = url, wort(p, j, 2)[0]
            elif art == 7:
                k, nr = struct.unpack_from("<ii", p)
                r(k)["jetzt"] = nr
            elif art == 8:
                f, nr = struct.unpack_from("<ii", p)
                vorn[f] = nr
            elif art == 16:
                reiter.pop(struct.unpack_from("<i", p)[0], None)
            elif art == 17:
                zu.add(struct.unpack_from("<i", p)[0])
        except (struct.error, ValueError):
            continue
    fenster = {}
    for t in reiter.values():
        if t["seiten"] and t["fenster"] not in zu:
            fenster.setdefault(t["fenster"], []).append(t)
    aus = []
    for f, ts in fenster.items():
        ts.sort(key=lambda t: t["platz"])
        seiten = [t["seiten"].get(t["jetzt"]) or t["seiten"][max(t["seiten"])] for t in ts]
        url, titel = seiten[min(max(0, vorn.get(f, 0)), len(seiten) - 1)]
        aus.append({"titel": titel, "vorn": url, "adressen": adressen([s[0] for s in seiten])})
    return aus


TITEL = {}      # Adresse -> Titel, damit der Verlauf nicht bei jedem Merken neu zu lesen ist


def titel_aus_verlauf(datei, urls):
    """Die Titel dieser Adressen aus dem Verlauf. Der Browser hält ihn gesperrt, deshalb liest Rastona eine Kopie, die gleich wieder verschwindet."""
    neu = [u for u in urls if u not in TITEL]
    datei = Path(datei)
    try:
        if neu and datei.stat().st_size < 300_000_000:
            with tempfile.TemporaryDirectory(dir=os.environ.get("XDG_RUNTIME_DIR") or None) as o:
                for endung in ("", "-wal"):
                    if (q := datei.with_name(datei.name + endung)).exists():
                        shutil.copyfile(q, Path(o) / ("verlauf" + endung))
                d = sqlite3.connect(Path(o) / "verlauf")
                try:
                    TITEL.update((u, t) for u, t in d.execute(f"SELECT url, title FROM urls WHERE url IN ({','.join('?' * len(neu))})", neu) if t)
                finally:
                    d.close()
    except (sqlite3.Error, OSError):
        pass
    return {u: TITEL[u] for u in urls if u in TITEL}


def chromfenster(basen):
    """Je Profil die jüngste Sitzungsdatei. Ältere gehören zu früheren Starts."""
    aus = []
    for b in basen:
        for o in Path(b).glob("*/Sessions"):
            try:
                neueste = max(o.glob("Session_*"), key=lambda p: p.stat().st_mtime, default=None)
                if neueste and neueste.stat().st_size < 50_000_000:
                    neu = chromsitzung(neueste.read_bytes())
                    ohne = [f["vorn"] for f in neu if not f["titel"]][:VIELE]       # den Titel trägt die Sitzungsdatei oft erst spät nach
                    titel = titel_aus_verlauf(o.parent / "History", ohne) if ohne else {}
                    aus += [f | {"titel": f["titel"] or titel.get(f["vorn"], "")} for f in neu]
            except OSError:
                continue
    return aus


def seiten_von(titel, fenster):
    """Die Seiten zu einem Fenstertitel; ein Fund wird verbraucht, damit zwei gleiche Fenster nicht dieselben bekommen."""
    passend = [f for f in fenster if f["titel"] and titel.startswith(f["titel"][:120])]
    if not passend:
        return []
    f = max(passend, key=lambda f: len(f["titel"]))
    fenster.remove(f)
    return f["adressen"]


def browseraufruf(befehl, art, seiten):
    """Startet ein eigenes Fenster mit genau diesen Seiten."""
    if art == "fuchs":
        return [*befehl, "--new-window", seiten[0], *(a for s in seiten[1:] for a in ("--new-tab", s))]
    return [*befehl, "--new-window", *seiten]


# ---------------------------------------------------------------- Wiedererkennen
def blaetter(baum):
    return arbeitsplatz.felder(baum)


def konsolen(eintrag):
    """Alle Terminals in einem Fenster von „Dateien“, in Leserichtung; ihre Stelle hier ist ihre Nummer im Auftrag."""
    return [f["baum"] for b in eintrag["reiter"] for f in blaetter(b) if f["art"] == "konsole"]


def abdruck(eintrag):
    """Worin sich zwei Fenster von „Terminal“ oder „Dateien“ unterscheiden: ihre Ziele, nicht ihre Aufteilung."""
    def blatt(f):
        if f["art"] == "ordner":
            return "o", f["uri"].rstrip("/")
        if f["art"] == "browser":
            return ("b",)
        if f["art"] == "konsole":
            return tuple(sorted(map(blatt, blaetter(f["baum"]))))
        return ("s", f["adresse"]) if f["art"] == "server" else ("t", f["ordner"], f["befehl"])
    return sorted((repr(blatt(f)) for b in eintrag["reiter"] for f in blaetter(b)))


def verschmelze(stand, terminals, browser):
    """Setzt in den Reitern von „Dateien“ für jeden Gast ein, was er zeigt. terminals: Fensternummer -> Stand; browser(titel) -> Adressen"""
    def lauf(b):
        if "teil" in b:
            return {**b, "a": lauf(b["a"]), "b": lauf(b["b"])}
        if b.get("art") != "gast":
            return b
        if b.get("was") == "browser":
            return {"art": "browser", "adressen": browser(b.get("titel", ""))}
        t = terminals.get(str(b.get("nr")), {}).get("reiter")
        return {"art": "konsole", "baum": t[0]} if t else {"art": "ordner", "uri": "rastona:start"}
    return [lauf(b) for b in stand["reiter"]]


# ---------------------------------------------------------------- Beschreiben: Karten, Bild, Eintrag im Startmenü
def zaehle(s):
    n = len(s["fenster"])
    f = len({w["flaeche"] for w in s["fenster"] if w["flaeche"] != UEBERALL})
    return f"{n} Fenster" + (f" auf {f} Arbeitsflächen" if f > 1 else "")


def anteile(f, plaetze):
    """Die Lage als Anteile, auch wenn sie einen Namen hat."""
    if f["zustand"] in ("gross", "voll") or f["lage"] == "ganz":
        return [0, 0, 1, 1]
    if isinstance(f["lage"], list):
        return f["lage"]
    return list(plaetze.get(f["lage"], (.2, .15, .6, .7)))


def bild(s, plaetze):
    """Der Bildschirm im Kleinen: die vordere Arbeitsfläche mit ihren Fenstern."""
    da = [f for f in s["fenster"] if f["flaeche"] in (s["vorn"], UEBERALL) and f["zustand"] != "klein" and f["schirm"] == 0] or s["fenster"][:4]
    kaesten = ""
    for f in da[-6:]:
        x, y, b, h = anteile(f, plaetze)
        x0, y0, x1, y1 = (min(1, max(0, v)) for v in (x, y, x + b, y + h))
        kaesten += (f'<rect x="{17 + 62 * x0 + 1:.1f}" y="{21 + 42 * y0 + 1:.1f}" width="{max(4, 62 * (x1 - x0) - 2):.1f}" height="{max(4, 42 * (y1 - y0) - 2):.1f}" rx="3" '
                    f'fill="#ffffff" stroke="{FARBE}" stroke-width="1.5"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><rect x="8" y="12" width="80" height="60" rx="10" fill="{FARBE}"/>'
            f'<rect x="8" y="12" width="80" height="60" rx="10" fill="none" stroke="#ffffff" stroke-opacity=".3" stroke-width="2"/>{kaesten}'
            f'<rect x="38" y="72" width="20" height="7" fill="{FARBE}"/><rect x="28" y="78" width="40" height="7" rx="3.500" fill="{FARBE}"/></svg>')


def starter(s, bildpfad):
    name = s["name"].replace("\\", "\\\\")
    return (f"[Desktop Entry]\nType=Application\nName={name}\nGenericName=Setup\nComment=Setup: {zaehle(s)}\nExec=/usr/bin/rastona setup {s['id']}\n"
            f"Icon={os.fspath(bildpfad)}\nCategories=Utility;\nKeywords=Setup;Sitzung;Profil;Arbeitsfläche;\nStartupNotify=false\nOnlyShowIn=Rastona;\n")


def schreibe_starter(plaetze):
    """Jedes Setup steht als Programm bereit: im Startmenü, in der Suche, für Leiste, Tasten und Automatik."""
    o, b = design.ordner() / "daten/applications", design.ordner() / "setups"
    o.mkdir(parents=True, exist_ok=True)
    soll = set()
    for s in liste():
        svg = bild(s, plaetze)
        p = b / f"{s['id']}-{hashlib.sha256(svg.encode()).hexdigest()[:6]}.svg"
        design.schreibe(p, svg)
        design.schreibe(o / f"{s['id']}.desktop", starter(s, p))
        soll |= {p, o / f"{s['id']}.desktop"}
    for alt in [*o.glob(VORNE + "*.desktop"), *b.glob("*.svg")]:
        if alt not in soll:
            alt.unlink(missing_ok=True)


def main(a):
    """rastona setup [NAME | --merke NAME | --zurueck | --liste]"""
    if a[:1] == ["--liste"] or not a:
        alle = liste()
        for s in alle:
            print(f"{s['name']}: {zaehle(s)}" + (time.strftime(", Stand %d.%m.%Y %H:%M", time.localtime(s["zeit"])) if s["zeit"] else ""))
        if not alle:
            print("Noch kein Setup gemerkt. Fenster zurechtlegen, dann: rastona setup --merke NAME")
        return 0
    from .__main__ import main as rastona
    if a[0] == "--zurueck":
        return rastona(["tue", "setup-zurueck"])
    if a[0] == "--merke":
        if len(a) < 2:
            print("So geht es: rastona setup --merke NAME", file=sys.stderr)
            return 2
        return rastona(["tue", "setup-merke:" + " ".join(a[1:])])
    s = finde(" ".join(a))
    if not s:
        print(f"Dieses Setup gibt es nicht: {' '.join(a)}", file=sys.stderr)
        return 1
    return rastona(["tue", "setup:" + s["id"]])
