"""KI-Helfer starten, je nach Freigabestufe abgeschottet. Ohne Qt; läuft als „kniff ki“ in einem Terminal.

  kniff ki                 startet den gewählten Helfer
  kniff ki stufe           zeigt die Freigabestufe
  kniff ki stufe NAME      ändert sie: aus, reden, ordner, programme, alles
  kniff ki helfer          zeigt alle Helfer und welche schon da sind
  kniff ki einrichten NAME installiert einen Helfer und meldet ihn an, Schritt für Schritt
  kniff ki ordner          zeigt die freigegebenen Ordner; mit dazu PFAD oder weg PFAD ändert es sie
  kniff ki aus             Not-Aus: beendet alle Helfer und schaltet die KI ab
  kniff ki pruefen         sagt, ob die Abschottung auf diesem Rechner funktioniert

Bis auf „alles“ läuft der Helfer in einem eigenen Namensraum (bubblewrap): Er sieht weder die Dateien der Person noch ihren
Bildschirm, ihren Sitzungsbus oder das Heimnetz. Was fehlt, wird nie stillschweigend weggelassen: Ohne Abschottung startet er nicht.
"""
import concurrent.futures
import contextlib
import ctypes
import errno
import fcntl
import json
import os
import pty
import re
import select
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import tty
from pathlib import Path

DATEN = Path(__file__).resolve().parent / "daten/ki"
STUFEN = {"aus": "Aus", "reden": "Nur reden", "ordner": "Bestimmte Ordner", "programme": "Bestimmte Programme", "alles": "Alles"}
# befehl: Programm; still: Argumente für eine einzelne Frage, die Frage selbst folgt; kasten: Argumente, wenn schon Kniff abschottet;
# anleitung: wo der Helfer im Heimordner nachliest; schluessel: Umgebungsvariablen, die er braucht; seite: wo es ihn gibt.
# Für die Einrichtung (kiholen.py): von: Anbieter; text, konto: Erklärungen; skript: Installationsprogramm des Herstellers; anmelden: Argumente
# für die Anmeldung ohne Browser im Kasten (leer: Er fragt beim ersten Start selbst); ausweis: Datei, die nach der Anmeldung da ist, soweit
# bekannt; tipp: was beim ersten Start zu tun ist, wenn anmelden leer ist; orte: Programmdateien neben dem Befehl; fein: nur für Experten.
HELFER = {
    "claude": {"name": "Claude Code", "befehl": "claude", "still": ["--tools", "", "--no-session-persistence", "-p"], "kasten": [],
               "anleitung": ".claude/CLAUDE.md", "schluessel": ["ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"], "seite": "https://code.claude.com/docs/en/setup",
               "von": "Anthropic", "text": "Gut im Erklären, Schreiben und Programmieren.", "konto": "Braucht ein Claude-Konto, das Geld kostet. Das kostenlose reicht nicht.",
               "skript": "https://claude.ai/install.sh", "anmelden": ["auth", "login"], "ausweis": ".claude/.credentials.json"},
    "codex": {"name": "Codex", "befehl": "codex", "still": ["exec", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox"], "kasten": ["--sandbox", "danger-full-access"],
              "anleitung": ".codex/AGENTS.md", "schluessel": ["OPENAI_API_KEY", "CODEX_API_KEY"], "seite": "https://learn.chatgpt.com/docs/codex/cli",
              "von": "OpenAI", "text": "Der Helfer von ChatGPT.", "konto": "Braucht ein ChatGPT-Konto. Mit dem kostenlosen ist früher Schluss.",
              "skript": "https://chatgpt.com/codex/install.sh", "anmelden": ["login", "--device-auth"], "ausweis": ".codex/auth.json"},
    "copilot": {"name": "GitHub Copilot", "befehl": "copilot", "still": ["-s", "--no-auto-update", "-p"], "kasten": ["--no-auto-update"],
                "anleitung": ".copilot/copilot-instructions.md", "schluessel": ["COPILOT_GITHUB_TOKEN"], "seite": "https://docs.github.com/en/copilot/how-tos/copilot-cli",
                "von": "GitHub", "text": "Lässt dich zwischen Modellen mehrerer Anbieter wählen.", "konto": "Braucht ein GitHub-Konto. Das kostenlose reicht für den Anfang.",
                "skript": "https://gh.io/copilot-install", "anmelden": ["login", "--device-code"], "ausweis": ""},
    "agy": {"name": "Antigravity", "befehl": "agy", "still": ["-p"], "kasten": [],
            "anleitung": ".gemini/GEMINI.md", "schluessel": ["GEMINI_API_KEY"], "seite": "https://antigravity.google/",
            "von": "Google", "text": "Arbeitet mit Gemini.", "konto": "Braucht ein Google-Konto.",
            "tipp": "Öffne die Adresse, melde dich bei Google an und füge den Code von dort hier ein.",
            "skript": "https://antigravity.google/cli/install.sh", "anmelden": [], "ausweis": ".gemini/antigravity-cli/antigravity-oauth-token"},
    "vibe": {"name": "Mistral Vibe", "befehl": "vibe", "still": ["--trust", "--output", "text", "-p"], "kasten": [],
             "anleitung": ".vibe/AGENTS.md", "schluessel": ["MISTRAL_API_KEY"], "seite": "https://docs.mistral.ai/",
             "von": "Mistral", "text": "Kommt aus Frankreich.", "konto": "Braucht ein Mistral-Konto.",
             "tipp": "Drück Enter und wähle „Sign in with a device code“.",
             "skript": "https://mistral.ai/vibe/install.sh", "anmelden": [], "ausweis": ""},
    "opencode": {"name": "OpenCode", "befehl": "opencode", "still": ["run"], "kasten": [],
                 "anleitung": ".config/opencode/AGENTS.md", "schluessel": ["OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"], "seite": "https://opencode.ai/docs/",
                 "von": "OpenCode", "text": "Freie Software, die mit vielen Anbietern spricht. Einige Modelle sind kostenlos.",
                 "konto": "Braucht ein OpenCode-Konto oder einen Schlüssel von einem Anbieter. Manche kostenlosen Modelle lernen aus dem, was du schreibst.",
                 "tipp": "Tippe /connect und drück Enter. Dann wählst du „OpenCode“ oder deinen Anbieter.",
                 "skript": "https://opencode.ai/v2/install", "anmelden": [], "ausweis": ""},
    "grok": {"name": "Grok Build", "befehl": "grok", "still": ["--output-format", "plain", "-p"], "kasten": [], "fein": True,
             "anleitung": ".grok/AGENTS.md", "schluessel": ["XAI_API_KEY"], "seite": "https://x.ai/cli",
             "von": "xAI", "text": "Vor allem zum Programmieren.", "konto": "Braucht ein Konto bei xAI.",
             "skript": "https://x.ai/cli/install.sh", "anmelden": ["login", "--device-auth"], "ausweis": ""},
    "qwen": {"name": "Qwen Code", "befehl": "qwen", "still": [], "kasten": [], "fein": True,
             "anleitung": ".qwen/QWEN.md", "schluessel": ["DASHSCOPE_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL"], "seite": "https://github.com/QwenLM/qwen-code",
             "von": "Alibaba", "text": "Freie Software, vor allem zum Programmieren.", "konto": "Braucht ein Qwen-Konto mit Abo oder einen Schlüssel (API-Key), der nach Verbrauch Geld kostet.", "tipp": "Such in der Liste deinen Anbieter aus und folge den Schritten.",
             "skript": "https://qwen-code-assets.oss-cn-hangzhou.aliyuncs.com/installation/install-qwen-standalone.sh", "anmelden": [], "ausweis": "", "orte": [".local/lib/qwen-code"]},
}
ETC = ("ssl", "ca-certificates", "pki", "crypto-policies", "alternatives", "fonts", "nsswitch.conf", "localtime", "ld.so.cache", "ld.so.conf", "ld.so.conf.d", "mime.types", "passwd", "group",
       "terminfo", "gtk-3.0", "gtk-4.0", "xdg/openbox")
HAFEN = 3128


class Nein(Exception):
    """Der Helfer startet nicht; der Text sagt der Person, warum."""


# ------------------------------------------------------------------ Einstellungen und Orte
def einstellung():
    """Was gerade gilt: stufe, helfer, befehl, ordner, programme. Eine unlesbare Datei heißt: aus."""
    try:
        s = json.loads((konfig() / "einstellungen.json").read_text("utf-8")).get("system")
    except (OSError, ValueError, AttributeError, RecursionError):
        s = None
    s = s if isinstance(s, dict) else {}

    def text(k, vor=""):
        return s[k] if isinstance(s.get(k), str) else vor

    def liste(k):
        v = [s[k]] if isinstance(s.get(k), str) and s[k] else s.get(k)      # bis 0.37 gab es nur einen Ordner, als Text
        return [t for t in v if isinstance(t, str)] if isinstance(v, list) else []
    return {"stufe": text("ki.stufe", "aus") if text("ki.stufe", "aus") in STUFEN else "aus", "helfer": text("ki.helfer", "claude"), "befehl": text("ki.befehl"),
            "ordner": liste("ki.ordner"), "programme": liste("ki.programme")}


def konfig():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kniff"


def laufordner():
    """Hier steht, welche Helfer gerade laufen. Nur die Person selbst kommt hinein."""
    o = os.environ.get("XDG_RUNTIME_DIR")
    o = Path(o) / "kniff-ki" if o and os.path.isdir(o) else Path(tempfile.gettempdir()) / f"kniff-ki-{os.getuid()}"
    o.mkdir(mode=0o700, exist_ok=True)
    s = o.lstat()
    if o.is_symlink() or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise Nein(f"Der Ordner {o} gehört jemand anderem. Zur Sicherheit startet kein KI-Helfer.")
    return o


def heim(was):
    """Der eigene Heimordner des Helfers. Die echte Einrichtung (etwa ~/.claude) bleibt für ihn unsichtbar und unverändert."""
    o = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "kniff/ki" / was
    o.mkdir(parents=True, exist_ok=True, mode=0o700)
    return o


def protokolldatei():
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "kniff/ki-protokoll.txt"


def schreibe_protokoll(text):
    d = protokolldatei()
    try:
        d.parent.mkdir(parents=True, exist_ok=True)
        if d.exists() and d.stat().st_size > 2_000_000:
            os.replace(d, d.with_suffix(".alt.txt"))
        with open(d, "a", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + "".join(z if z.isprintable() else " " for z in text) + "\n")
    except OSError as f:
        print("kniff: Protokoll:", f, file=sys.stderr)


def pruefe_ordner(pfad):
    """Der freigegebene Ordner, aufgelöst; Nein bei allem, womit der Helfer aus der Abschottung heraus wirken könnte."""
    if not pfad:
        raise Nein("Es ist noch kein Ordner gewählt. Drück Win + Umschalt + J und such einen aus.")
    try:
        p, h = Path(pfad).expanduser().resolve(), Path.home().resolve()
        da = p.is_dir() and os.access(p, os.R_OK | os.X_OK)
    except (OSError, RuntimeError, ValueError):
        da = False
    if not da:
        raise Nein(f"Diesen Ordner gibt es nicht, oder du darfst ihn nicht öffnen: {pfad}")
    if p == h or p in h.parents:
        raise Nein("Das sind alle deine Dateien. Bitte wähle einen einzelnen Ordner darin.")
    if p.is_relative_to(h):
        if any(t.startswith(".") for t in p.relative_to(h).parts):
            raise Nein("In versteckten Ordnern liegen Einstellungen und Schlüssel. Bitte wähle einen anderen.")
        if p.is_relative_to(h / "snap"):
            raise Nein("Hier speichern Programme ihre Einstellungen und Anmeldungen. Bitte wähle einen anderen Ordner.")
    elif not p.is_relative_to("/media") and not p.is_relative_to("/mnt") and not p.is_relative_to("/run/media") and not p.is_relative_to("/srv") and not (p.is_relative_to("/home") and len(p.parts) > 3):
        raise Nein("Dieser Ordner gehört zum System. Bitte wähle einen von deinen.")
    for o in {*suchpfad().split(":"), str(h / "go/bin")}:
        o = Path(os.path.realpath(o))
        if p.is_relative_to(o) or o.is_relative_to(p):
            raise Nein("Aus diesem Ordner startet dein Rechner Programme. Bitte wähle einen anderen.")
    for n in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        o = os.path.realpath(os.environ.get(n) or h / ".config")
        if p.is_relative_to(o) or Path(o).is_relative_to(p):
            raise Nein("Hier liegen Einstellungen von Programmen. Bitte wähle einen anderen Ordner.")
    return p


def pruefe_gemerkt(pfad):
    """Wie pruefe_ordner, für einen früher freigegebenen Ordner. Er muss noch derselbe sein: Ein Helfer kann in seinen Ordnern
    einen Verweis anlegen, damit ein gemerkter Pfad beim nächsten Start woandershin führt."""
    p = pruefe_ordner(pfad)
    if str(p) != pfad:
        raise Nein(f"Dieser Ordner führt jetzt woandershin: {pfad}. Nimm ihn heraus und füg ihn neu hinzu, wenn du das willst.")
    return p


def deckt(liste, pfad):
    """Der Ordner aus der Liste, der diesen schon enthält (auch er selbst), sonst None"""
    return next((o for o in liste if Path(pfad).is_relative_to(o)), None)


def ordner_dazu(liste, pfad):
    """Die Liste mit einem weiteren Ordner. Was in einem freigegebenen liegt, steht nie einzeln darin."""
    p = str(pruefe_ordner(pfad))
    if o := deckt(liste, p):
        raise Nein("Dieser Ordner ist schon dabei." if o == p else f"Dieser Ordner ist schon dabei, denn er liegt in {o}.")
    return [o for o in liste if not deckt([p], o)] + [p]


def pruefe_alle(pfade):
    """([freigegebene Ordner], [Gründe für die übrigen]). Einer, den es gerade nicht gibt (etwa auf einem Stick), hält die anderen nicht auf.

    Ordner in einem anderen der Liste fallen weg, ihr Inhalt gehört schon dazu. Einzeln eingebunden könnte ein laufender Helfer den Weg
    dorthin zwischen Prüfung und Start austauschen."""
    gut, falsch = [], []
    for p in dict.fromkeys(pfade):
        if deckt([o for o in pfade if o != p], p):
            continue
        try:
            gut.append(pruefe_gemerkt(p))
        except Nein as f:
            falsch.append(str(f))
    return gut, falsch


# ------------------------------------------------------------------ Helfer finden
def suchpfad():
    h = str(Path.home())
    return ":".join(dict.fromkeys([t for t in os.environ.get("PATH", "/usr/bin:/bin").split(":") if t.startswith("/")]
                                  + [h + "/.local/bin", h + "/bin", h + "/.npm-global/bin", h + "/.opencode/bin", h + "/.grok/bin", h + "/.bun/bin", "/usr/local/bin", "/usr/bin", "/bin"]))


def helfer(e):
    """(Name, Aufruf als Liste, Eintrag aus HELFER) des gewählten Helfers; Nein, wenn es ihn nicht gibt."""
    if e["helfer"] == "eigener":
        try:
            a = shlex.split(e["befehl"])
        except ValueError:
            a = []
        if not a:
            raise Nein("Für den eigenen Helfer fehlt der Befehl. Er steht in den Einstellungen unter „KI-Helfer“.")
        z = {"name": Path(a[0]).name, "still": [], "kasten": [], "anleitung": "", "schluessel": [], "seite": ""}
    else:
        z = HELFER.get(e["helfer"], HELFER["claude"])
        a = [z["befehl"]]
    wo = shutil.which(a[0], path=suchpfad())
    if not wo:
        raise Nein(f"{z['name']} ist noch nicht installiert." + (f" So geht es: kniff ki einrichten {e['helfer']}" if z.get("skript") else ""))
    return z["name"], [wo, *a[1:]], z


def programmordner(wo):
    """Was der Helfer an eigenen Dateien braucht, um zu starten: [Pfade], nur lesbar. Aus dem Heimordner kommt so wenig wie möglich mit."""
    aus = []
    for p in (Path(os.path.abspath(wo)), Path(wo).resolve()):
        if p.is_relative_to("/usr"):
            continue
        teile = p.parts
        if "node_modules" in teile:     # ganzer Paketbaum (nvm, npm-global)
            i = teile.index("node_modules")
            aus.append(Path(*teile[:i + 1]))
        elif p.is_relative_to("/opt") and len(teile) > 3:
            aus.append(Path(*teile[:3]))
        elif "/standalone/releases/" in str(p.parent):      # Codex: ~/.codex/packages/standalone/releases/FASSUNG/bin/codex
            aus.append(Path(*teile[:teile.index("releases") + 2]))
        elif (p.parent.parent / "pyvenv.cfg").is_file() and not Path.home().is_relative_to(p.parent.parent):        # Python-Umgebung (uv, pipx), dazu das Python, auf dem sie aufbaut
            aus.append(p.parent.parent)
            try:
                m = re.search(r"^home\s*=\s*(/.+)$", (p.parent.parent / "pyvenv.cfg").read_text("utf-8"), re.M)
            except (OSError, ValueError):
                m = None
            if m and "python" in Path(m[1].strip()).parent.name:
                aus += [Path(m[1].strip()).parent, Path(m[1].strip()).parent.resolve()]
        elif not p.is_symlink():
            aus.append(p)
    return list(dict.fromkeys(p for p in aus if not p.is_relative_to("/usr")))


def node_fuer(echt):
    """Viele Helfer sind Skripte für Node. Liegt Node nicht unter /usr, braucht der Helfer genau diese eine Datei dazu."""
    try:
        with open(echt, "rb") as f:
            if not re.match(rb"#!.*\bnode\b", f.readline(200)):
                return None
    except OSError:
        return None
    teile, orte = Path(echt).parts, suchpfad()
    if "node_modules" in teile:     # zuerst das Node aus demselben Baum
        orte = f"{Path(*teile[:teile.index('node_modules')]).parent / 'bin'}:{orte}"
    n = shutil.which("node", path=orte)
    n = Path(n).resolve() if n else None
    return n if n and not n.is_relative_to("/usr") else None


# ------------------------------------------------------------------ Abschottung
def kasten(heimordner, dienst, frei=(), lesbar=(), umgebung=None, anzeige=None):
    """(Aufruf von bubblewrap bis vor den Befehl, Umgebung). dienst: Ordner mit den Sockets, die der Helfer benutzen darf; frei: Ordner zum Lesen und Schreiben, im ersten beginnt er.

    Schon bubblewrap selbst muss mit dieser Umgebung starten: Es ist Vorgang 1 im Kasten, und /proc/1/environ ist dort lesbar.
    Auf die Befehlszeile gehört sie nicht, die können alle Personen am Rechner sehen."""
    b = [shutil.which("bwrap") or "/usr/bin/bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--unshare-cgroup-try",
         "--die-with-parent", "--cap-drop", "ALL", "--hostname", "kniff-ki", "--ro-bind", "/usr", "/usr"]
    for o in ("bin", "sbin", "lib", "lib32", "lib64", "libx32"):
        p = Path("/") / o
        if p.is_symlink():
            b += ["--symlink", os.readlink(p), str(p)]
        elif p.is_dir():
            b += ["--ro-bind", str(p), str(p)]
    for n in ETC:
        b += ["--ro-bind-try", f"/etc/{n}", f"/etc/{n}"]
    b += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var", "--dir", "/var/tmp",
          "--bind", str(heimordner), "/home/ki", "--ro-bind", str(dienst), "/run/kniff", "--ro-bind", str(DATEN), "/run/kniff-daten"]
    for p in lesbar:
        b += ["--ro-bind", str(p), str(p)]
    if anzeige:
        nummer, ausweis = anzeige
        b += ["--ro-bind", f"/tmp/.X11-unix/X{nummer}", f"/tmp/.X11-unix/X{nummer}", "--ro-bind", str(ausweis), "/run/xauth"]
    for o in frei:
        b += ["--bind", str(o), str(o)]
    netz = f"http://127.0.0.1:{HAFEN}"
    werte = {"HOME": "/home/ki", "USER": "ki", "LOGNAME": "ki", "SHELL": "/bin/bash", "PATH": "/run/kniff/bin:/usr/local/bin:/usr/bin:/bin", "XDG_RUNTIME_DIR": "/run",
             **{k: netz for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")}, "NO_PROXY": "localhost,127.0.0.1", "no_proxy": "localhost,127.0.0.1",
             **{k: os.environ[k] for k in ("LANG", "LANGUAGE", "LC_ALL", "TERM", "COLORTERM", "TZ") if k in os.environ}, **(umgebung or {})}
    if anzeige:
        werte |= {"DISPLAY": f":{anzeige[0]}", "XAUTHORITY": "/run/xauth"}
    return b + ["--chdir", str(frei[0] if frei else "/home/ki"), "--", "/usr/bin/python3", "-I", "/run/kniff-daten/drin.py", str(HAFEN)], werte


def kasten_geht():
    """Leer, wenn die Abschottung funktioniert, sonst der Grund in einfachen Worten."""
    if not shutil.which("bwrap"):
        return "Für die Abschottung fehlt das Paket „bubblewrap“. „kniff pruefen“ im Terminal nennt den Befehl, der es holt."
    try:
        r = subprocess.run(["bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev", "true"],
                           capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return "Die Abschottung (bubblewrap) lässt sich nicht starten."
    if r.returncode:
        return "Dieser Rechner erlaubt die Abschottung nicht" + (f" ({r.stderr.strip().splitlines()[-1][:160]})" if r.stderr.strip() else "") + ". Auf Ubuntu verhindert das oft AppArmor."
    return ""


# ------------------------------------------------------------------ Laufende Helfer
def laufende():
    """[{pid, stufe, name, seit, schirm}] der Helfer, die Kniff gestartet hat."""
    aus = []
    try:
        dateien = sorted(laufordner().glob("*/stand.json"))
    except Nein:
        return aus
    for d in dateien:
        try:
            z = json.loads(d.read_text("utf-8"))
            if startzeit(z["pid"]) == z["start"]:
                aus.append(z)
            else:       # abgestürzt; der Ordner blieb liegen
                shutil.rmtree(d.parent, ignore_errors=True)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return aus


def startzeit(pid):
    """Unterscheidet einen Vorgang von einem späteren mit derselben Nummer."""
    try:
        return int(Path(f"/proc/{int(pid)}/stat").read_text().rpartition(")")[2].split()[19])
    except (OSError, ValueError, IndexError):
        return 0


def nachkommen(pid):
    kinder = {}
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                kinder.setdefault(int((p / "stat").read_text().rpartition(")")[2].split()[1]), []).append(int(p.name))
            except (OSError, ValueError, IndexError):
                pass
    aus, offen = [], [pid]
    while offen:
        neu = kinder.get(offen.pop(), [])
        aus += neu
        offen += neu
    return aus


def beende_baum(pid, selbst=True):
    """Beendet einen Vorgang mit allem, was er gestartet hat. Angehalten kann keiner von ihnen noch schnell etwas Neues starten."""
    fertig = set()
    if selbst:
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGSTOP)
    for _ in range(20):
        neu = [p for p in nachkommen(pid) if p not in fertig]
        if not neu:
            break
        for s in (signal.SIGSTOP, signal.SIGKILL):
            for p in neu:
                with contextlib.suppress(OSError):
                    os.kill(p, s)
        fertig |= set(neu)
    if selbst:
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGKILL)


def notaus():
    """Beendet alle laufenden Helfer sofort. Gibt ihre Zahl zurück."""
    alle = laufende()
    for z in alle:
        beende_baum(z["pid"])
        shutil.rmtree(laufordner() / str(z["pid"]), ignore_errors=True)
    if verwaiste := beende_verwaiste():
        alle.append({"name": f"{verwaiste} verwaiste Vorgänge"})
    if alle:
        schreibe_protokoll("Not-Aus: beendet " + ", ".join(z["name"] for z in alle))
    return len(alle)


def beende_verwaiste():
    """In „Alles“ kann ein Helfer seinen Starter beenden. Seine Vorgänge tragen dann noch die Kennzeichnung in ihrer Umgebung."""
    eigene, fertig = {os.getpid(), os.getppid()}, set()
    for _ in range(20):
        neu = []
        for p in Path("/proc").iterdir():
            if p.name.isdigit() and int(p.name) not in eigene | fertig:
                try:
                    if p.stat().st_uid == os.getuid() and any(t.startswith(b"KNIFF_KI_STUFE=") for t in (p / "environ").read_bytes().split(b"\0")):
                        neu.append(int(p.name))
                except OSError:
                    pass
        if not neu:
            break
        for s in (signal.SIGSTOP, signal.SIGKILL):
            for p in neu:
                with contextlib.suppress(OSError):
                    os.kill(p, s)
        fertig |= set(neu)
    return len(fertig)


def horche(pfad):
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(pfad))
    os.chmod(pfad, 0o600)
    s.listen(64)
    return s


def skript(pfad, text):
    pfad.write_text("#!/bin/sh\n" + text, "utf-8")
    pfad.chmod(0o700)


# ------------------------------------------------------------------ Eigener Bildschirm
class Schirm:
    """Ein Fenster (Xephyr) mit eigenem X-Server. Nur dort laufen die Programme, die der Helfer bedient."""

    def __init__(self, dienst, privat, frei):
        self.dienst, self.privat, self.frei = dienst, privat, frei
        self.ausweis = privat / "xauth"
        self.nummer, self.hand_, self.vorgaenge = None, None, []
        self.offen = []         # (Kennung, Vorgang) der geöffneten Programme
        # Alles startet aus einem Faden, der bleibt: Das Ende seines Elternfadens beendet ein Kind (PR_SET_PDEATHSIG), nicht erst das des Vorgangs.
        self.faden = concurrent.futures.ThreadPoolExecutor(1)

    def starte(self):
        self.faden.submit(self._starte).result()

    def _starte(self):
        if self.nummer is not None:
            return
        if not shutil.which("Xephyr"):
            raise ValueError("Für den eigenen Bildschirm fehlt das Paket mit „Xephyr“. „kniff pruefen“ im Terminal nennt den Befehl.")
        geheim = os.urandom(16)

        def ausweis(art, rechner=b"", nummer=b""):
            teile = (rechner, nummer, b"MIT-MAGIC-COOKIE-1", geheim)
            with open(self.ausweis, "ab", opener=lambda p, f: os.open(p, f, 0o600)) as f:
                f.write(struct.pack(">H", art) + b"".join(struct.pack(">H", len(t)) + t for t in teile))
        ausweis(0xffff)     # gilt für jeden Namen und jede Nummer; damit startet der Server
        r, w = os.pipe()
        p = subprocess.Popen(["Xephyr", "-displayfd", str(w), "-auth", str(self.ausweis), "-nolisten", "tcp", "-screen", "1280x800", "-no-host-grab", "-title", "Bildschirm der KI",
                              "-name", "kniff-ki-schirm"], pass_fds=(w,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=stirb_mit)
        os.close(w)
        da = b""
        while not da.endswith(b"\n") and select.select([r], [], [], 10)[0]:
            neu = os.read(r, 20)
            if not neu:
                break
            da += neu
        os.close(r)
        if not da.strip().isdigit():
            p.kill()
            raise ValueError("Der Bildschirm für die KI ließ sich nicht öffnen.")
        self.nummer = int(da)
        ausweis(256, socket.gethostname().encode(), str(self.nummer).encode())      # python-xlib versteht nur Einträge mit Namen
        self.vorgaenge.append(p)
        (self.dienst / "openbox.xml").write_text('<?xml version="1.0"?><openbox_config xmlns="http://openbox.org/3.4/rc"><placement><policy>Smart</policy></placement>'
                                                 '<desktops><number>1</number></desktops><keyboard/><mouse><context name="Client"><mousebind button="Left" action="Press"><action name="Focus"/>'
                                                 '<action name="Raise"/></mousebind></context><context name="Titlebar"><mousebind button="Left" action="Drag"><action name="Move"/></mousebind></context>'
                                                 '<context name="Close"><mousebind button="Left" action="Click"><action name="Close"/></mousebind></context></mouse></openbox_config>', "utf-8")
        self._im_kasten(["openbox", "--config-file", "/run/kniff/openbox.xml"], bus=False)
        time.sleep(.4)

    def _im_kasten(self, befehl, bus=True):
        lesbar = [p for p in ("/opt",) if os.path.isdir(p)]
        b, umgebung = kasten(heim("programme"), self.dienst, self.frei, lesbar, {"LIBGL_ALWAYS_SOFTWARE": "1", "GSK_RENDERER": "cairo", "GTK_USE_PORTAL": "0", "NO_AT_BRIDGE": "1"}, (self.nummer, self.ausweis))
        if bus and shutil.which("dbus-run-session"):
            b += ["dbus-run-session", "--"]
        p = subprocess.Popen(b + befehl, env=umgebung, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, preexec_fn=allein)
        self.vorgaenge.append(p)
        return p

    def oeffne(self, kennung, befehl):
        self.starte()
        self.offen.append((kennung, self.faden.submit(self._im_kasten, befehl).result()))

    def entziehe(self, erlaubt):
        """Schließt Programme, die nicht mehr freigegeben sind."""
        for k, p in list(self.offen):
            if p.poll() is not None or k not in erlaubt:
                self.offen.remove((k, p))
                p.kill()        # mit bubblewrap endet alles in diesem Kasten

    def hand(self):
        from .kihand import Hand
        self.starte()
        if self.hand_ is None:
            alt = os.environ.get("XAUTHORITY")
            os.environ["XAUTHORITY"] = str(self.ausweis)
            try:
                self.hand_ = Hand(f":{self.nummer}")
                self.hand_.w.change_attributes(background_pixel=0x3a5068)       # damit sich schwarze Fenster abheben
                self.hand_.w.clear_area(0, 0, 0, 0)
                self.hand_.d.sync()
            finally:
                if alt is None:
                    del os.environ["XAUTHORITY"]
                else:
                    os.environ["XAUTHORITY"] = alt
        return self.hand_


def programmliste(erlaubt):
    """{Kennung: (Name, Aufruf)} der installierten Programme; erlaubt: nur diese Kennungen, None heißt alle."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    aus = {}
    for i in Gio.AppInfo.get_all():
        k = i.get_id()
        if k and i.get_commandline() and (i.should_show() if erlaubt is None else k in erlaubt):
            aus[k] = (i.get_display_name(), i.get_commandline(), i)
    return aus


def aufruf(zeile, datei):
    """Die Exec-Zeile eines Starters als Liste, mit der Datei an der vorgesehenen Stelle."""
    aus, untergebracht = [], not datei
    for t in shlex.split(zeile):
        if t in ("%f", "%F", "%u", "%U"):
            if datei:
                aus.append(datei)
                untergebracht = True
        elif not re.fullmatch(r"%[a-zA-Z]", t):
            aus.append(t.replace("%%", "%"))
    return aus if untergebracht else aus + [datei]


# ------------------------------------------------------------------ Start
def stirb_mit():
    """Im Kind vor dem Start: Endet Kniffs Starter, endet auch dieses Programm."""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)


def allein():
    """Wie stirb_mit, dazu ein leerer Schlüsselbund des Kernels: Im bisherigen können Schlüssel der Person liegen."""
    stirb_mit()
    nummer = {"x86_64": 250, "aarch64": 219, "riscv64": 219, "loongarch64": 219, "i686": 288, "armv7l": 311, "ppc64le": 271, "s390x": 280}.get(os.uname().machine)
    if struct.calcsize("P") == 4 and os.uname().machine in ("x86_64", "aarch64"):       # 32-Bit-Python auf 64-Bit-Kern
        nummer = {"x86_64": 288, "aarch64": 311}[os.uname().machine]
    if nummer and ctypes.CDLL(None, use_errno=True).syscall(nummer, 1, None) < 0 and ctypes.get_errno() != errno.ENOSYS:
        raise OSError(ctypes.get_errno(), "neuer Schlüsselbund")


def richte_heim(z, name):
    """Heimordner des Helfers mit der Anleitung von Kniff."""
    h = heim(re.sub(r"[^a-z0-9]+", "-", name.lower()))
    if z["anleitung"]:
        d = h / z["anleitung"]
        if d.is_symlink() or any(p.is_symlink() for p in d.parents if p.is_relative_to(h)):
            raise Nein(f"Im Ordner {h} stimmt etwas nicht. Leg ihn in den Papierkorb und versuche es noch einmal.")
        d.parent.mkdir(parents=True, exist_ok=True)
        text = (DATEN / "anleitung.md").read_text("utf-8")
        if not d.exists() or d.read_text("utf-8", "replace") != text:
            d.unlink(missing_ok=True)
            d.write_text(text, "utf-8")
    return h


class Lauf:
    """Ein gestarteter Helfer mit allem, was zu ihm gehört."""

    def __init__(self, e, stufe=None):
        self.e, self.stufe = e, stufe or e["stufe"]
        if self.stufe == "aus" or e["stufe"] == "aus":
            raise Nein("KI ist ausgeschaltet. Mit Win + Umschalt + J schaltest du sie ein.")
        self.name, self.befehl, self.z = helfer(e)
        self.frei, self.fehlt = pruefe_alle(e["ordner"]) if self.stufe in ("ordner", "programme") else ([], [])
        if self.stufe == "ordner" and not self.frei:
            raise Nein(self.fehlt[0] if self.fehlt else "Es ist noch kein Ordner gewählt. Drück Win + Umschalt + J und füg einen hinzu.")
        if self.stufe != "alles":
            grund = kasten_geht()
            if grund:
                raise Nein(grund + " Ohne sie startet der Helfer in dieser Stufe nicht.")
        self.ordner = laufordner() / str(os.getpid())
        shutil.rmtree(self.ordner, ignore_errors=True)
        self.dienst, self.privat = self.ordner / "dienst", self.ordner / "privat"
        for o in (self.ordner, self.dienst, self.privat, self.dienst / "bin"):
            o.mkdir(mode=0o700)
        self.schirm = None

    def melde(self, text):
        schreibe_protokoll(f"{self.name}: {text}")

    def umgebung(self):
        return {"KNIFF_KI_STUFE": self.stufe, "KNIFF_KI_HELFER": self.name, **({"KNIFF_KI_ORDNER": "\n".join(map(str, self.frei))} if self.frei else {}),
                **{k: os.environ[k] for k in self.z["schluessel"] if k in os.environ}}

    def dienste(self):
        """Startet Vermittler und Steuerung, soweit die Stufe sie vorsieht."""
        from . import kihand, kinetz
        if self.stufe != "alles":
            v = kinetz.Vermittler(horche(self.dienst / "netz"), lambda t: self.melde(f"abgelehnt: Verbindung zu {t}"))
            threading.Thread(target=v.laufe, daemon=True).start()
        if self.stufe == "programme":
            self.schirm = Schirm(self.dienst, self.privat, self.frei)

            def frei():
                j = einstellung()
                return {k: n for k, (n, _, _) in programmliste(j["programme"]).items()} if j["stufe"] == "programme" else {}

            def oeffne(k, datei):
                b = aufruf(programmliste([k])[k][1], datei)
                wo = shutil.which(b[0])
                if not wo or not os.path.realpath(wo).startswith(("/usr/", "/opt/")) or Path(b[0]).name in ("flatpak", "snap") or "/snap/" in wo:
                    raise ValueError("Dieses Programm (etwa aus Flatpak oder Snap) läuft nicht im abgeschotteten Bildschirm.")
                self.schirm.oeffne(k, [wo, *b[1:]])
            hand = self.schirm.hand
        elif self.stufe == "alles" and os.environ.get("DISPLAY"):
            da = []

            def frei():
                return {k: n for k, (n, _, _) in programmliste(None).items()}

            def oeffne(k, datei):
                from gi.repository import Gio
                programmliste([k])[k][2].launch([Gio.File.new_for_path(datei)] if datei else [], None)

            def hand():
                if not da:
                    da.append(kihand.Hand(os.environ["DISPLAY"]))
                return da[0]
        else:
            return
        s = kihand.Stelle(horche(self.dienst / "hand"), frei, oeffne, hand, self.melde)
        threading.Thread(target=s.laufe, daemon=True).start()

    def aufruf(self, mehr=()):
        """(Befehl, Umgebung, Ordner) für den Start."""
        ruf = f"exec /usr/bin/python3 -I {{}}/ruf.py \"$@\"\n"
        if self.stufe == "alles":
            skript(self.dienst / "bin/kniff-ki", ruf.format(shlex.quote(str(DATEN))))
            self.verwaltung()
            umgebung = {**os.environ, **self.umgebung(), "PATH": f"{self.dienst}/bin:{suchpfad()}", "KNIFF_KI_HAND": str(self.dienst / "hand"),
                        "KNIFF_KI_ANLEITUNG": str(DATEN / "anleitung.md")}
            a = ["--append-system-prompt", (DATEN / "anleitung.md").read_text("utf-8")] if self.z is HELFER["claude"] and not mehr else []
            return [*self.befehl, *a, *mehr], umgebung, str(Path.home())
        skript(self.dienst / "bin/kniff-ki", ruf.format("/run/kniff-daten"))
        wo = self.befehl[0]
        echt = os.path.realpath(wo)
        lesbar = programmordner(wo) + [p for p in (Path.home() / o for o in self.z.get("orte", ())) if p.is_dir()]
        node = node_fuer(echt)
        if node:
            (self.dienst / "bin/node").symlink_to(node)
            lesbar.append(node)
        b, umgebung = kasten(richte_heim(self.z, self.name), self.dienst, self.frei, lesbar, self.umgebung())
        return [*b, echt, *self.befehl[1:], *(mehr or self.z["kasten"])], umgebung, None

    def verwaltung(self):
        """sudo und pkexec fragen in einem Fenster, das Helfer und Befehl nennt. Gemerkt wird die Erlaubnis nicht."""
        frage = f"PYTHONPATH={shlex.quote(str(DATEN.parent.parent.parent))} PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m kniff"
        skript(self.dienst / "bin/kniff-frage", f"exec env NO_AT_BRIDGE=1 {frage} ki verwaltung\n")
        sudo = shutil.which("sudo", path="/usr/bin:/bin:/usr/sbin")
        if sudo:
            skript(self.dienst / "bin/sudo", f"SUDO_ASKPASS={shlex.quote(str(self.dienst / 'bin/kniff-frage'))} KNIFF_KI_HELFER={shlex.quote(self.name)} exec {sudo} -k -A \"$@\"\n")
            skript(self.dienst / "bin/pkexec", 'exec "$(dirname "$0")/sudo" "$@"\n')

    def wache(self):
        """Stufe geändert oder einen Ordner entzogen? Dann endet der Helfer sofort, auch wenn die Oberfläche gerade nicht läuft."""
        while True:
            time.sleep(.4)
            j = einstellung()
            if j["stufe"] != self.e["stufe"] or self.frei and not all(deckt(j["ordner"], o) for o in self.e["ordner"]):
                self.melde("beendet, weil sich die Freigabe geändert hat")
                self.vorbei = f"Freigabestufe geändert ({STUFEN[j['stufe']]}). {self.name} wurde beendet."
                beende_baum(os.getpid(), selbst=False)
                return
            if self.schirm:
                self.schirm.entziehe(j["programme"])

    vorbei = ""

    def trage_ein(self, still=False):
        d = {"pid": os.getpid(), "start": startzeit(os.getpid()), "stufe": self.stufe, "name": self.name, "seit": time.strftime("%H:%M"), "still": still}
        (self.ordner / "stand.neu").write_text(json.dumps(d), "utf-8")
        os.replace(self.ordner / "stand.neu", self.ordner / "stand.json")

    def raeume(self):
        beende_baum(os.getpid(), selbst=False)
        shutil.rmtree(self.ordner, ignore_errors=True)


def uebernimm_waisen():
    """Was der Helfer im Hintergrund zurücklässt, bleibt ein Kind dieses Vorgangs, damit das Beenden es erreicht."""
    ctypes.CDLL(None).prctl(36, 1)


def starte(mehr=()):
    """Der Helfer in diesem Terminal, mehr: Argumente statt der üblichen. Er bekommt ein eigenes Pseudoterminal, damit er keine Eingaben in das äußere schieben kann."""
    lauf = Lauf(einstellung())
    uebernimm_waisen()
    alt = termios.tcgetattr(0) if os.isatty(0) else None
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(1))
    try:
        befehl, umgebung, ort = lauf.aufruf(mehr)
        lauf.trage_ein()
        orte = ", ".join(map(str, lauf.frei))
        lauf.melde(f"startet, Stufe „{STUFEN[lauf.stufe]}“" + (f", Ordner {orte}" if orte else ""))
        print(f"\033]0;{lauf.name}\a\033[1m{lauf.name}\033[0m, Freigabe: \033[1m{STUFEN[lauf.stufe]}\033[0m" + (f" ({orte})" if orte else "") + ". Not-Aus: Win + Esc\n" + "".join(f"Nicht dabei: {f}\n" for f in lauf.fehlt), flush=True)
        haupt, neben = pty.openpty()

        def groesse(*_):
            with contextlib.suppress(OSError):
                fcntl.ioctl(neben, termios.TIOCSWINSZ, fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))
        groesse()

        def vorher():
            stirb_mit() if lauf.stufe == "alles" else allein()
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        p = subprocess.Popen(befehl, stdin=neben, stdout=neben, stderr=neben, env=umgebung, cwd=ort, preexec_fn=vorher)
        signal.signal(signal.SIGWINCH, groesse)
        lauf.dienste()
        threading.Thread(target=lauf.wache, daemon=True).start()
        if alt:
            tty.setraw(0)
        lesen = [0, haupt]
        while p.poll() is None or select.select([haupt], [], [], 0)[0]:
            da = select.select(lesen, [], [], .3)[0]
            if haupt in da:
                try:
                    os.write(1, os.read(haupt, 65536))
                except OSError:
                    break
            if 0 in da:
                eingabe = os.read(0, 65536)
                if eingabe:
                    os.write(haupt, eingabe)
                else:
                    lesen.remove(0)
        code = p.wait()
    finally:
        with contextlib.suppress(OSError, termios.error):       # das Terminalfenster kann schon zu sein
            if alt:
                termios.tcsetattr(0, termios.TCSAFLUSH, alt)
        lauf.raeume()
    lauf.melde("beendet")
    if lauf.vorbei:
        print("\033[?1049l\033[0m\n" + lauf.vorbei)
    return code if code >= 0 else 1


def frage_still(text, frist=240):
    """Eine einzelne Frage in der strengsten Abschottung („Nur reden“), egal welche Stufe gewählt ist. Gibt die Antwort zurück."""
    lauf = Lauf(einstellung(), "reden")
    uebernimm_waisen()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        befehl, umgebung, _ = lauf.aufruf([*lauf.z["still"], text])
        lauf.trage_ein(still=True)
        lauf.melde("beantwortet eine Frage von Kniff")
        p = subprocess.Popen(befehl, env=umgebung, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, preexec_fn=allein)
        lauf.dienste()
        threading.Thread(target=lauf.wache, daemon=True).start()
        try:
            aus, fehl = p.communicate(timeout=frist)
        except subprocess.TimeoutExpired:
            raise Nein(f"{lauf.name} hat nicht rechtzeitig geantwortet.") from None
    finally:
        lauf.raeume()
    if lauf.vorbei:
        raise Nein(lauf.vorbei)
    if p.returncode or not aus.strip():
        letzte = [z for z in (fehl or aus).decode("utf-8", "replace").splitlines() if z.strip()][-1:]
        raise Nein(f"{lauf.name} konnte nicht antworten. Starte ihn einmal mit Win + J und melde dich dort an." + (f"\n({letzte[0].strip()[:200]})" if letzte else ""))
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", aus.decode("utf-8", "replace")).strip()


# ------------------------------------------------------------------ Passwortfrage
def verwaltungsfrage():
    """Ruft sudo auf (SUDO_ASKPASS): Fenster mit Helfer, Befehl und Grund. Das Passwort geht nur an sudo."""
    try:
        eltern = Path(f"/proc/{os.getppid()}")
        von_sudo = re.search(r"^Uid:\s+\d+\s+0\s", (eltern / "status").read_text(), re.M) is not None and (eltern / "comm").read_text().strip() == "sudo"
        zeile = [t.decode("utf-8", "replace") for t in (eltern / "cmdline").read_bytes().split(b"\0")][:-1]
    except OSError:
        von_sudo, zeile = False, []
    if not von_sudo or os.isatty(1):
        print("Diese Frage darf nur sudo stellen.", file=sys.stderr)
        return 1
    befehl = shlex.join(zeile[1:]).removeprefix("-k -A ")
    wer, grund = os.environ.get("KNIFF_KI_HELFER", "Ein KI-Helfer"), os.environ.get("KNIFF_KI_GRUND", "")
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, Pango
    d = Gtk.Dialog(title="Verwaltungsrechte für die KI")
    d.set_keep_above(True)
    d.set_position(Gtk.WindowPosition.CENTER)
    k = d.get_content_area()
    k.set_spacing(12)
    k.set_border_width(18)

    def schrift(text, groesse=None, fest=False):
        l = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=60, selectable=fest)
        l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        a = Pango.AttrList()
        if groesse:
            a.insert(Pango.attr_scale_new(groesse))
            a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
        if fest:
            a.insert(Pango.attr_family_new("monospace"))
        l.set_attributes(a)
        k.pack_start(l, False, False, 0)
    schrift(f"{wer} (KI) möchte etwas am System ändern", 1.25)
    schrift(befehl[:1500] + (" …" if len(befehl) > 1500 else ""), fest=True)
    if grund:
        schrift(f"Angegebener Grund: {grund[:300]}")
    schrift("Verstehst du nicht, was das tut? Dann klick auf „Nein“.")
    e = Gtk.Entry(visibility=False, placeholder_text="Dein Passwort", activates_default=True, input_purpose=Gtk.InputPurpose.PASSWORD)
    k.pack_start(e, False, False, 0)
    d.add_button("Nein", Gtk.ResponseType.CANCEL)
    ja = d.add_button("Erlauben", Gtk.ResponseType.OK)
    ja.set_can_default(True)
    d.set_default(ja)
    d.show_all()
    e.grab_focus()
    gut = d.run() == Gtk.ResponseType.OK
    passwort = e.get_text()
    schreibe_protokoll(f"{wer}: Verwaltungsrechte {'erlaubt' if gut else 'abgelehnt'}: {befehl[:500]}")
    if gut:
        print(passwort)
    return 0 if gut else 1


def setze(name, wert, vorgabe):
    """Ändert eine Einstellung und sagt der Oberfläche Bescheid."""
    from .__main__ import rufe
    from .einstellungen import Einstellungen
    e = Einstellungen()
    if wert == vorgabe:
        e["system"].pop(name, None)
    else:
        e["system"][name] = wert
    e.speichern()
    rufe("NeuLesen")


def ordner(a):
    """kniff ki ordner: zeigt, ergänzt oder entfernt freigegebene Ordner."""
    da = einstellung()["ordner"]
    if len(a) == 2 and a[0] in ("dazu", "weg"):
        p = os.path.abspath(os.path.expanduser(a[1]))
        neu = ordner_dazu(da, p) if a[0] == "dazu" else [o for o in da if o not in (a[1], p, os.path.realpath(p))]
        if neu == da:
            raise Nein(f"Dieser Ordner ist nicht freigegeben: {a[1]}")
        setze("ki.ordner", neu, [])
    elif a:
        raise Nein("So geht es: kniff ki ordner, kniff ki ordner dazu PFAD, kniff ki ordner weg PFAD")
    else:
        print("\n".join(da) or "Kein Ordner ist freigegeben.")
    return 0


def main(a):
    try:
        if not a:
            return starte()
        if a == ["still"]:
            print(frage_still(sys.stdin.read()))
            return 0
        if a == ["verwaltung"]:
            return verwaltungsfrage()
        if a == ["pruefen"]:
            grund = kasten_geht()
            print(grund or "Die Abschottung funktioniert auf diesem Rechner.")
            return 1 if grund else 0
        if a == ["stufe"]:
            print(einstellung()["stufe"])
            return 0
        if a == ["aus"] or len(a) == 2 and a[0] == "stufe" and a[1] in STUFEN:
            if a[-1] == "aus":      # erst beenden: Eine volle Platte darf den Not-Aus nicht aufhalten
                notaus()
            try:
                setze("ki.stufe", a[-1], "aus")
            except OSError as f:
                raise Nein(f"Die Freigabestufe ließ sich nicht speichern ({f.strerror})." + (" Laufende Helfer sind beendet, aber die KI ist nach der nächsten Anmeldung wieder an." if a[-1] == "aus" else "")) from None
            finally:
                if a[-1] == "aus":
                    notaus()        # was dazwischen noch gestartet ist
            return 0
        if a[0] == "ordner":
            return ordner(a[1:])
        if a[0] in ("helfer", "einrichten", "anmelden"):
            from . import kiholen
            return kiholen.main(a)
    except Nein as f:
        print(f, file=sys.stderr)
        if not a and os.isatty(0) and os.environ.get("KNIFF_KI_WARTE"):
            input("\nEingabe drücken, um das Fenster zu schließen. ")
        return 1
    print(__doc__)
    return 1
