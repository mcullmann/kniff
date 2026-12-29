"""Die Server von „Terminal“: aus ~/.ssh/config gelesen und selbst eingetragen.

Eigene Einträge stehen in ~/.config/rastona/server.json, nie ein Passwort. Wer einen Ordner dafür wählt, hat jeden Server als Datei darin; dann gilt nur
noch, was dort liegt. Hier steht nichts, was einen Bildschirm braucht.
"""
import glob
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path

from . import design, einstellungen

FARBEN = ("#3b7ff0", "#2f9e62", "#f0872c", "#8a5cf0", "#e0559a", "#17a2a8", "#e5484d", "#c99a16")
RECHNER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*|\[[0-9A-Fa-f:.]+(%[A-Za-z0-9_.-]+)?\]")
NAME = re.compile(r"[A-Za-z0-9_.\\][A-Za-z0-9_.@\\$-]*")
KEIN_RECHNER = ("github.com", "gitlab.com", "bitbucket.org", "codeberg.org", "ssh.github.com")     # dort gibt es nur Git, kein Terminal
VORNE = "rastona-server-"


def datei():
    return einstellungen.ordner() / "server.json"


def klar(text):
    return " ".join("".join(z if z.isprintable() else " " for z in text).split())


def pruefe_adresse(text):
    """„name@rechner“, „rechner:2222“ oder ein ganzer Aufruf „ssh -p 2222 name@rechner“ -> {benutzer, rechner, port}"""
    try:
        teile = shlex.split(text.strip())
    except ValueError:
        teile = []
    if teile[:1] == ["ssh"]:
        teile = teile[1:]
    port, name, ziel = 0, "", ""
    while teile:
        t = teile.pop(0)
        if re.fullmatch(r"-p\d*", t) and (len(t) > 2 or teile):
            port = t[2:] or teile.pop(0)
        elif t == "-l" and teile:
            name = teile.pop(0)
        elif t.startswith("-"):
            raise ValueError("Zusätze wie „" + klar(t)[:20] + "“ gehören in die Datei ~/.ssh/config. Von dort kommt der Server von selbst hierher.")
        elif ziel:
            raise ValueError("Bitte nur eine Adresse eintragen, zum Beispiel: name@rechner")
        else:
            ziel = t.removeprefix("ssh://").rstrip("/")
    if "@" in ziel:
        name, _, ziel = ziel.rpartition("@")
    m = re.fullmatch(r"(\[[^\]]+\]|[^:]+):(\d+)", ziel)
    if m:
        ziel, port = m.groups()
    if ziel.count(":") > 1 and not ziel.startswith("["):       # IPv6 ohne Klammern
        ziel = f"[{ziel}]"
    if not ziel or not RECHNER.fullmatch(ziel) or name and not NAME.fullmatch(name):
        raise ValueError("Diese Adresse versteht Rastona nicht. Zum Beispiel: name@rechner")
    if port and not (str(port).isascii() and str(port).isdigit() and 0 < int(port) < 65536):
        raise ValueError("Der Anschluss ist eine Zahl von 1 bis 65535")
    return {"benutzer": name, "rechner": ziel, "port": int(port or 0)}


def adresse(s):
    """So steht der Server im Eingabefeld."""
    return (s["benutzer"] + "@" if s["benutzer"] else "") + s["rechner"] + (f":{s['port']}" if s["port"] else "")


def kennung(name, vergeben=()):
    k = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:30] or "server"
    return next(x for x in (k, *(f"{k}-{i}" for i in range(2, 10000))) if x not in vergeben)


def eintrag(v):
    """Ein eigener Eintrag aus der Datei, oder None."""
    if not isinstance(v, dict) or not all(isinstance(v.get(k, ""), str) for k in ("id", "name", "adresse", "befehl", "farbe")):
        return None
    try:
        a = pruefe_adresse(v.get("adresse", ""))
    except ValueError:
        return None
    if not re.fullmatch(r"[a-z0-9-]{1,40}", v.get("id", "")):
        return None
    farbe = v.get("farbe", "")
    return {"id": v["id"], "name": klar(v.get("name", "")) or a["rechner"], **a, "befehl": v.get("befehl", "").strip() if v.get("befehl", "").isprintable() else "",
            "farbe": farbe if re.fullmatch(r"#[0-9a-fA-F]{6}", farbe) else "", "quelle": "eigen"}


def lies():
    """Was in server.json steht: eigene Server, ihre Reihenfolge und die ausgeblendeten."""
    try:
        d = json.loads(datei().read_text("utf-8"))
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError, RecursionError) as f:
        print(f"rastona: {datei()} ist nicht lesbar: {f}", file=sys.stderr)
        einstellungen.lege_beiseite(datei())
        d = {}
    d = d if isinstance(d, dict) else {}
    eigene = {e["id"]: e for e in map(eintrag, d.get("eigene") if isinstance(d.get("eigene"), list) else []) if e}
    o = d.get("ordner")
    return {"eigene": list(eigene.values()), "reihe": einstellungen.texte(d.get("reihe")), "weg": einstellungen.texte(d.get("weg")),
            "ordner": o if isinstance(o, str) and os.path.isabs(o) and "\0" not in o else "",
            # Was Rastona selbst in den Ordner geschrieben oder der Mensch bestätigt hat, je Kennung. None: Die Datei stammt aus einer Fassung vor 0.45.
            "vertraut": {k: {f: v[f] if isinstance(v.get(f), str) else "" for f in ("adresse", "befehl", "name")} for k, v in d["vertraut"].items() if isinstance(v, dict)}
            if isinstance(d.get("vertraut"), dict) else None}


def schreibe(d):
    d = {**d, "eigene": [{"id": e["id"], "name": e["name"], "adresse": adresse(e), "befehl": e["befehl"], "farbe": e["farbe"]} for e in d["eigene"]]}
    einstellungen.sichere(datei(), d)


# ---------------------------------------------------------------- Server als Dateien in einem eigenen Ordner
def ordner():
    """Der gewählte Ordner für die Server, oder None: Dann sammelt Rastona sie selbst."""
    o = lies()["ordner"]
    return Path(o) if o else None


def lies_datei(p, vertraut=None):
    """Eine Verknüpfung als Server, oder None. Der Dateiname ist der Name; fremde Starter zählen, wenn sie ssh oder eine Adresse ssh:// aufrufen.

    Auf diesem Rechner wird nie ausgeführt, was in der Datei steht: Rastona liest nur die Adresse heraus und ruft ssh selbst auf. Ein Befehl für den
    Server gilt als „ungefragt“, bis der Mensch ihn gesehen hat. Eine Kennung gilt nur zusammen mit der Adresse, die Rastona sich dazu gemerkt hat:
    Sonst bekäme eine fremde Datei Platz und Ziffer eines anderen Servers. vertraut=None nimmt jede Kennung hin."""
    try:
        if not p.is_file() or p.stat().st_size > 65536:
            return None
        text = p.read_text("utf-8", "replace")
    except OSError:
        return None
    w, drin = {}, False
    for z in text.splitlines():
        if z.startswith("["):
            drin = z.strip() == "[Desktop Entry]"
        elif drin and "=" in z:
            k, _, v = z.partition("=")
            w.setdefault(k.strip(), v.strip())
    for k in [k for k in w if k.startswith("X-Kniff-")]:       # Dateien bis 0.62
        w.setdefault("X-Rastona-" + k[8:], w[k])
    adresse_ = w.get("X-Rastona-Adresse", "")
    if not adresse_ and w.get("URL", "").startswith("ssh://"):
        adresse_ = w["URL"]
    if not adresse_:
        try:
            teile = shlex.split(w.get("Exec", ""))
        except ValueError:
            return None
        i = next((i for i, t in enumerate(teile) if os.path.basename(t) == "ssh"), None)     # auch „xterm -e ssh …“
        if i is None:
            return None
        adresse_ = shlex.join(["ssh", *teile[i + 1:]])
    farbe, k = w.get("X-Rastona-Farbe", ""), w.get("X-Rastona-Kennung", "")
    s = eintrag({"id": "datei", "name": p.stem, "adresse": adresse_, "befehl": w.get("X-Rastona-Befehl", ""), "farbe": farbe})
    if not s:
        return None
    s["id"] = "datei-" + hashlib.sha256(f"{p.name}\n{adresse(s)}".encode("utf-8", "replace")).hexdigest()[:10]
    if re.fullmatch(r"[a-z0-9-]{1,40}", k) and (vertraut is None or vertraut.get(k, {}).get("adresse") == adresse(s)):
        s["id"] = k
    bekannt = (vertraut or {}).get(s["id"], {})
    return {**s, "quelle": "datei", "datei": str(p), "ungefragt": bool(s["befehl"]) and (bekannt.get("adresse"), bekannt.get("befehl")) != (adresse(s), s["befehl"])}


def vertraue(d, s):
    """Merkt sich in d, dass dieser Server so gewollt ist."""
    d["vertraut"] = {**(d["vertraut"] or {}), s["id"]: {"adresse": adresse(s), "befehl": s["befehl"], "name": s["name"]}}


def erlaube(s):
    """Der Mensch hat den Befehl aus der Datei gelesen und will ihn."""
    d = lies()
    uebernimm_alte(d)
    vertraue(d, s)
    schreibe(d)


def uebernimm_alte(d):
    """Bis 0.44 merkte sich Rastona keine Adressen. Was beim Umstieg im Ordner liegt, behält seine Kennung; nach Befehlen fragt Rastona trotzdem."""
    if d["ordner"] and d["vertraut"] is None and Path(d["ordner"]).is_dir():
        for s in aus_ordner(d["ordner"], None):
            vertraue(d, {**s, "befehl": ""})
        d["vertraut"] = d["vertraut"] or {}
        return True
    return False


def aus_ordner(o, vertraut=None):
    try:
        dateien = sorted((p for p in Path(o).iterdir() if p.suffix == ".desktop" and not p.name.startswith(".")), key=lambda p: p.name.casefold())[:500]
    except OSError:
        return []
    alle, gesehen = [s for s in (lies_datei(p, vertraut) for p in dateien) if s], set()
    # Mehrere Dateien mit einer Kennung: Es gilt die mit dem gemerkten Namen, sonst die mit dem kürzesten: „web Kopie“ ist die Kopie.
    for s in sorted(alle, key=lambda s: ((vertraut or {}).get(s["id"], {}).get("name") != s["name"], len(s["name"]))):
        if s["id"] in gesehen:
            s["id"] = "datei-" + hashlib.sha256(s["datei"].encode("utf-8", "replace")).hexdigest()[:10]
        gesehen.add(s["id"])
    return alle


def schreibe_datei(o, s, alt=None):
    """Legt die Datei zu einem Server an; alt: ihre bisherige Datei. Eine fremde Datei gleichen Namens bleibt unberührt."""
    stamm = s["name"].replace("/", "-").strip(". ")[:80] or "Server"
    p = next(p for p in (Path(o) / f"{stamm}{n}.desktop" for n in ("", *(f" {i}" for i in range(2, 10000)))) if p == alt or not os.path.lexists(p))

    def text(t):
        return klar(t).replace("\\", "\\\\")
    # %k ist der Weg zu dieser Datei: So öffnet auch eine Kopie auf dem Schreibtisch den richtigen Server.
    inhalt = (f"[Desktop Entry]\nType=Application\nName={text(s['name'])}\nComment=Server {text(adresse(s))}\nExec=/usr/bin/rastona terminal --server %k\nIcon=rastona-terminal\n"
              f"X-Rastona-Adresse={adresse(s)}\nX-Rastona-Kennung={s['id']}\nX-Rastona-Farbe={s['farbe']}\n" + (f"X-Rastona-Befehl={s['befehl']}\n" if s["befehl"] else ""))
    nr, neben = tempfile.mkstemp(prefix=".rastona-", dir=o)      # ein Name, den niemand vorher mit einem Verweis belegen kann
    try:
        with open(nr, "w", encoding="utf-8") as f:
            f.write(inhalt)
            os.fchmod(f.fileno(), 0o700)      # nur Ausführbares startet mit einem Doppelklick
        os.replace(neben, p)
    except BaseException:
        Path(neben).unlink(missing_ok=True)
        raise
    if alt and alt != p:
        alt.unlink(missing_ok=True)
    return p


def fehlende():
    """Was Rastona selbst gesammelt hat, im gewählten Ordner aber nicht liegt."""
    d = lies()
    da = {adresse(s) for s in aus_ordner(d["ordner"], d["vertraut"])} if d["ordner"] else set()
    return [s for s in gesammelte(d) if adresse(s) not in da and s["id"] not in d["weg"]]


def hole_fehlende():
    d = lies()
    if d["ordner"]:
        uebernimm_alte(d)
        for s in fehlende():
            schreibe_datei(d["ordner"], s)
            vertraue(d, s)
        schreibe(d)


def nutze_ordner(o):
    """Ab jetzt gilt, was in diesem Ordner liegt. Alle Server von bisher kommen als Dateien hinein, in derselben Reihenfolge."""
    o = Path(o)
    o.mkdir(parents=True, exist_ok=True)
    d, alle = lies(), liste()
    uebernimm_alte(d)
    d["vertraut"] = d["vertraut"] or {}
    da = {adresse(s): s["id"] for s in aus_ordner(o, d["vertraut"])}
    for s in alle:
        if adresse(s) not in da:
            schreibe_datei(o, s)
            vertraue(d, {**s, "befehl": ""} if s.get("ungefragt") else s)
    d["ordner"], d["reihe"] = str(o.resolve()), [da.get(adresse(s), s["id"]) for s in alle]
    schreibe(d)


def ohne_ordner():
    """Zurück zur eigenen Sammlung. Die Dateien bleiben liegen."""
    d = lies()
    d["ordner"] = ""
    schreibe(d)


def ssh_ordner():
    return Path.home() / ".ssh"


def aus_ssh(pfad=None, tiefe=0):
    """Die Namen aus ~/.ssh/config, die für genau einen Rechner stehen. [(Name, Rechner, Benutzer)]"""
    pfad = pfad or ssh_ordner() / "config"
    try:
        zeilen = Path(pfad).read_text("utf-8", "replace").splitlines()
    except OSError:
        return []
    aus, jetzt = [], []
    for z in zeilen:
        m = re.match(r"\s*([A-Za-z]+)(?:\s*=\s*|\s+)(.*?)\s*$", z)
        if not m:
            continue
        wort, wert = m[1].casefold(), m[2]
        try:
            werte = shlex.split(wert, comments=True)
        except ValueError:
            continue
        if wort == "include" and tiefe < 5:
            for w in werte:
                for p in sorted(glob.glob(os.path.expanduser(w) if w[:1] in "~/" else str(ssh_ordner() / w))):
                    aus += [list(e) for e in aus_ssh(p, tiefe + 1)]
        elif wort in ("host", "match"):
            jetzt = [[w, "", ""] for w in werte if wort == "host" and RECHNER.fullmatch(w)]
            aus += jetzt
        elif wort in ("hostname", "user") and werte:
            for e in jetzt:
                e[1 if wort == "hostname" else 2] = e[1 if wort == "hostname" else 2] or werte[0]
    gesehen = {}
    for name, rechner, benutzer in aus:
        if benutzer != "git" and name not in KEIN_RECHNER and rechner not in KEIN_RECHNER:
            gesehen.setdefault(name, (name, rechner, benutzer))
    return list(gesehen.values())


def ssh_kennung(name):
    k = "ssh-" + kennung(name)
    return k if k == "ssh-" + name else f"{k}-{hashlib.sha256(name.encode()).hexdigest()[:5]}"


def gesammelte(d):
    return d["eigene"] + [{"id": ssh_kennung(n), "name": n, "benutzer": "", "rechner": n, "port": 0, "befehl": "", "farbe": "", "quelle": "ssh",
                           "zusatz": (b + "@" if b else "") + (r or n)} for n, r, b in aus_ssh()]


def liste(alle=False):
    """Alle Server in der gewählten Reihenfolge. alle: auch die ausgeblendeten."""
    d = lies()
    aus = aus_ordner(d["ordner"], d["vertraut"]) if d["ordner"] else gesammelte(d)
    platz = {k: i for i, k in enumerate(d["reihe"])}
    aus.sort(key=lambda s: platz.get(s["id"], len(platz)))
    belegt = {s["farbe"] for s in aus}
    for s in sorted(aus, key=lambda s: s["id"]):        # nach Kennung: Umsortieren ändert keine Farbe
        if not s["farbe"]:
            i = sum(s["id"].encode())
            s["farbe"] = next((f for f in (FARBEN[(i + n) % len(FARBEN)] for n in range(len(FARBEN))) if f not in belegt), FARBEN[i % len(FARBEN)])
            belegt.add(s["farbe"])
    for s in aus:
        s.setdefault("zusatz", adresse(s))
    return [s for s in aus if alle or d["ordner"] or s["id"] not in d["weg"]]


def finde(text):
    """Nach Kennung, Name, Nummer (1 bis 9) oder dem Weg zu einer Verknüpfung."""
    alle = liste()
    if os.path.isabs(text):
        return next((s for s in alle if s.get("datei") and os.path.realpath(s["datei"]) == os.path.realpath(text)), None) or fremde_datei(text)
    return next((s for s in liste(True) if s["id"] == text), None) or next((s for s in alle if s["name"].casefold() == text.casefold()), None) \
        or (alle[int(text) - 1] if re.fullmatch("[1-9]", text) and int(text) <= len(alle) else None)


def fremde_datei(weg):
    """Eine Verknüpfung, die woanders liegt, etwa auf dem Schreibtisch."""
    s = lies_datei(Path(weg), lies()["vertraut"] or {}) if weg.endswith(".desktop") else None
    return s and {**s, "farbe": s["farbe"] or FARBEN[sum(s["id"].encode()) % len(FARBEN)], "zusatz": adresse(s)}


def merke(name, text, befehl="", id=""):
    """Trägt einen Server ein oder ändert ihn. Meldet einen ValueError, wenn die Adresse nicht passt."""
    a, d = pruefe_adresse(text), lies()
    if not befehl.isprintable():
        raise ValueError("Der Befehl muss in eine Zeile passen")
    alt = next((e for e in (liste() if d["ordner"] else d["eigene"]) if e["id"] == id), None)
    neu = {"id": id if alt else kennung(name or a["rechner"], {s["id"] for s in liste(True)}), "name": klar(name) or a["rechner"], **a, "befehl": befehl.strip(),
           "farbe": alt["farbe"] if alt else "", "quelle": "eigen"}
    if not alt:     # Neues kommt ans Ende: Win+Strg+Ziffer soll morgen noch zum selben Server führen
        d["reihe"] = [s["id"] for s in liste()] + [neu["id"]]
    if d["ordner"]:
        Path(d["ordner"]).mkdir(parents=True, exist_ok=True)
        uebernimm_alte(d)
        neu["name"] = schreibe_datei(d["ordner"], neu, Path(alt["datei"]) if alt else None).stem
        vertraue(d, neu)
    else:
        d["eigene"] = [neu if e is alt else e for e in d["eigene"]] if alt else d["eigene"] + [neu]
    schreibe(d)
    return neu["id"]


def entferne(id):
    """Ein eigener Eintrag wird gelöscht, einer aus ~/.ssh/config nur ausgeblendet; dessen Datei fasst Rastona nie an. Aus dem Ordner geht die Datei in den Papierkorb."""
    d = lies()
    if d["ordner"]:
        s = next((s for s in liste() if s["id"] == id), None)
        if s:
            in_den_papierkorb(s["datei"])
        return
    if any(e["id"] == id for e in d["eigene"]):
        d["eigene"] = [e for e in d["eigene"] if e["id"] != id]
        d["reihe"] = [k for k in d["reihe"] if k != id]
    elif id not in d["weg"]:
        d["weg"].append(id)
    schreibe(d)


def in_den_papierkorb(weg):
    from gi.repository import Gio, GLib
    try:
        Gio.File.new_for_path(weg).trash(None)
    except GLib.Error as f:
        raise OSError(f.message) from None


def zeige_alle():
    d = lies()
    d["weg"] = []
    schreibe(d)


def verschiebe(id, um):
    alle, d = [s["id"] for s in liste()], lies()
    if id in alle:
        i = alle.index(id)
        alle.insert(max(0, i + um), alle.pop(i))
        d["reihe"] = alle
        schreibe(d)


def ziel(s):
    return (s["benutzer"] + "@" if s["benutzer"] else "") + s["rechner"].strip("[]")


def befehl(s, teilen=True):
    """Der Aufruf von ssh als Liste, ohne Umweg über eine Shell. „--“ sorgt dafür, dass nichts davon als Schalter gilt."""
    b = ["ssh"]
    lauf = os.environ.get("XDG_RUNTIME_DIR")
    if teilen and lauf and os.access(lauf, os.W_OK):
        # Ein zweites Terminal zum selben Server nutzt die offene Verbindung mit und fragt nicht noch einmal nach dem Passwort.
        b += ["-o", "ControlMaster=auto", "-o", f"ControlPath={lauf}/rastona-ssh-%C", "-o", "ControlPersist=5"]
    if s["port"]:
        b += ["-p", str(s["port"])]
    if s["befehl"]:
        return b + ["-t", "--", ziel(s), s["befehl"]]
    return b + ["--", ziel(s)]


SCHLUESSEL = r'''
printf '\033]0;%s\007' "$1"
printf '\nDamit meldet sich dieser Rechner bei %s ohne Passwort an.\n' "$1"
if ! ls "$HOME"/.ssh/id_*.pub >/dev/null 2>&1; then
    printf 'Dazu entsteht jetzt ein Schlüssel. Ein Kennwort für ihn ist möglich, aber nicht nötig: Eingabe überspringt es.\n\n'
    mkdir -p -m 700 "$HOME/.ssh" && ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519" || exit 1
fi
printf '\nJetzt fragt der Server ein letztes Mal nach dem Passwort. Beim Tippen ist nichts zu sehen, das gehört so.\n\n'
shift
if ssh-copy-id "$@"; then printf '\nFertig. Ab jetzt geht es ohne Passwort, hier gleich zum ersten Mal:\n\n'; exec ssh "$@"; fi
printf '\nDas hat nicht geklappt.\n'; exit 1
'''


def schluesselbefehl(s):
    return ["sh", "-c", SCHLUESSEL, "sh", klar(s["name"]), *(["-p", str(s["port"])] if s["port"] else []), ziel(s)]


# ---------------------------------------------------------------- Server als Programme: Startmenü, Leiste, Suche
def bild(s):
    kuerzel = "".join(w[0] for w in re.findall(r"\w+", s["name"])[:2]).upper() or "S"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><rect x="8" y="12" width="80" height="72" rx="13" fill="{s["farbe"]}"/>'
            f'<rect x="8" y="12" width="80" height="72" rx="13" fill="none" stroke="#ffffff" stroke-opacity=".28" stroke-width="2"/>'
            f'<text x="48" y="{61 if len(kuerzel) == 1 else 59}" text-anchor="middle" font-family="sans-serif" font-weight="bold" font-size="{40 if len(kuerzel) == 1 else 33}" fill="#ffffff">{kuerzel}</text></svg>')


def starter(s, bildpfad):
    def text(t):
        return klar(t).replace("\\", "\\\\")
    return (f"[Desktop Entry]\nType=Application\nName={text(s['name'])}\nGenericName=Server\nComment=Server {text(s['zusatz'])}\nExec=/usr/bin/rastona terminal --server {s['id']}\n"
            f"Icon={text(str(bildpfad))}\nCategories=Network;\nKeywords=Server;SSH;Terminal;\nOnlyShowIn=Rastona;\nStartupWMClass={VORNE}{s['id']}\n")


def schreibe_starter():
    """Legt jeden Server und jeden Arbeitsplatz als Programm an. Der Ordner gilt nur in Rastona-Sitzungen (siehe sitzung.py)."""
    o, b = design.ordner() / "daten/applications", design.ordner() / "server"
    o.mkdir(parents=True, exist_ok=True)
    d = lies()
    if uebernimm_alte(d):
        schreibe(d)
    soll = set()
    for s in liste():
        p = b / f"{s['id']}-{s['farbe'][1:]}-{hashlib.sha256(s['name'].encode()).hexdigest()[:6]}.svg"      # neuer Name, neues Bild: sonst zeigt die Leiste das alte
        design.schreibe(p, bild(s))
        design.schreibe(o / f"{VORNE}{s['id']}.desktop", starter(s, p))
        soll |= {p, o / f"{VORNE}{s['id']}.desktop"}
    from . import arbeitsplatz
    for a in arbeitsplatz.liste():
        svg = arbeitsplatz.bild(a)
        p = b / f"{a['id']}-{hashlib.sha256(svg.encode()).hexdigest()[:6]}.svg"
        design.schreibe(p, svg)
        design.schreibe(o / f"{VORNE}{a['id']}.desktop", arbeitsplatz.starter(a, p))
        soll |= {p, o / f"{VORNE}{a['id']}.desktop"}
    for alt in [*o.glob(VORNE + "*.desktop"), *b.glob("*.svg")]:
        if alt not in soll:
            alt.unlink(missing_ok=True)
