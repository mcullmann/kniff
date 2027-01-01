"""KI-Helfer starten, je nach Freigabestufe abgeschottet. Ohne Qt; läuft als „rastona ki“ in einem Terminal.

  rastona ki                 startet den gewählten Helfer
  rastona ki stufe           zeigt die Freigabestufe
  rastona ki stufe NAME      ändert sie: aus, reden, ordner, programme, alles
  rastona ki helfer          zeigt alle Helfer und welche schon da sind
  rastona ki einrichten NAME installiert einen Helfer und meldet ihn an, Schritt für Schritt
  rastona ki ordner          zeigt die freigegebenen Ordner; mit dazu PFAD oder weg PFAD ändert es sie
  rastona ki ordner nurlesen PFAD   den Ordner nur ansehen lassen; schreiben PFAD erlaubt Änderungen wieder
  rastona ki frage DATEI …   zeigt in einer Klappe, was in den Dateien steht, und lässt dich die KI dazu fragen; - nimmt Text von der Eingabe
  rastona ki protokoll       zeigt das Protokoll; mit wichtig nur das Wichtigste
  rastona ki mitschnitt      zeigt die Mitschnitte; mit NUMMER spielt es einen ab, mit NUMMER schnell ohne Pausen
  rastona ki grenze          zeigt die höchste Stufe auf diesem Rechner; mit STUFE [KONTO] legt sie die Verwaltung fest (sudo)
  rastona ki aus             Not-Aus: beendet alle Helfer und schaltet die KI ab
  rastona ki pruefen         sagt, ob die Abschottung auf diesem Rechner funktioniert

Bis auf „alles“ läuft der Helfer in einem eigenen Namensraum (bubblewrap): Er sieht weder die Dateien der Person noch ihren
Bildschirm, ihren Sitzungsbus oder das Heimnetz. Was fehlt, wird nie stillschweigend weggelassen: Ohne Abschottung startet er nicht.
"""
import base64
import codecs
import concurrent.futures
import contextlib
import ctypes
import errno
import fcntl
import hashlib
import json
import os
import pty
import pwd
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

from . import kiheim, start
from .grundlage import kasten_geht, ohne_verschachteln, suchpfad
from .sichtbar import sichtbar

DATEN = Path(__file__).resolve().parent / "daten/ki"
GRENZE = Path("/etc/rastona/ki.json")     # höchste Stufe, von der Verwaltung des Rechners festgelegt
PROTOKOLL = ("grob", "normal", "genau", "alles")
STUFEN = {"aus": "Aus", "reden": "Nur reden", "ordner": "Bestimmte Ordner", "programme": "Bestimmte Programme", "alles": "Alles"}
# befehl: Programm; still: Argumente für eine einzelne Frage, die Frage selbst folgt; kasten: Argumente, wenn schon Rastona abschottet;
# anleitung: wo der Helfer im Heimordner nachliest; schluessel: Umgebungsvariablen, die er braucht; seite: wo es ihn gibt.
# still: Argumente für eine einzelne Frage. Sie kommt über die Standardeingabe; steht {datei} darin, liest er sie dort, bei {text} geht es nur auf der Befehlszeile.
# auftrag: wie er mit einer ersten Aufgabe startet, {satz} ist ein fester Satz; fehlt es, muss die Person sie selbst einfügen.
# bild: was zu still dazukommt, damit er ein Bild ansieht, {bild} ist die Datei; fehlt es, kann er hier keine Bilder ansehen.
# Für die Einrichtung (kiholen.py): von: Anbieter; text, konto: Erklärungen; skript: Installationsprogramm des Herstellers; anmelden: Argumente
# für die Anmeldung ohne Browser im Kasten (leer: Er fragt beim ersten Start selbst); ausweis: Datei, die nach der Anmeldung da ist, soweit
# bekannt; netz: Rechnernamen des Anbieters samt allem darunter, für „Nur der Anbieter der KI“; tipp: was beim ersten Start zu tun ist, wenn anmelden leer ist; orte: Programmdateien neben dem Befehl; fein: nur für Experten.
HELFER = {
    "claude": {"name": "Claude Code", "befehl": "claude", "still": ["--tools", "", "--no-session-persistence", "-p"], "kasten": [],
               "auftrag": ["{satz}"], "bild": ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
               "anleitung": ".claude/CLAUDE.md", "schluessel": ["ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"], "seite": "https://code.claude.com/docs/en/setup",
               "von": "Anthropic", "text": "Gut im Erklären, Schreiben und Programmieren.", "konto": "Braucht ein Claude-Konto, das Geld kostet. Das kostenlose reicht nicht.",
               "skript": "https://claude.ai/install.sh", "anmelden": ["auth", "login"], "ausweis": ".claude/.credentials.json",
               "netz": ["api.anthropic.com", "platform.claude.com", "claude.ai", "claude.com"]},
    "codex": {"name": "Codex", "befehl": "codex", "still": ["exec", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox", "-"], "kasten": ["--sandbox", "danger-full-access"],
              "auftrag": ["{satz}"], "bild": ["--image={bild}"],
              "anleitung": ".codex/AGENTS.md", "schluessel": ["OPENAI_API_KEY", "CODEX_API_KEY"], "seite": "https://learn.chatgpt.com/docs/codex/cli",
              "von": "OpenAI", "text": "Der Helfer von ChatGPT.", "konto": "Braucht ein ChatGPT-Konto. Mit dem kostenlosen ist früher Schluss.",
              "skript": "https://chatgpt.com/codex/install.sh", "anmelden": ["login", "--device-auth"], "ausweis": ".codex/auth.json",
              "netz": ["chatgpt.com", "openai.com"]},
    "copilot": {"name": "GitHub Copilot", "befehl": "copilot", "still": ["-s", "--no-auto-update"], "kasten": ["--no-auto-update"],
                "auftrag": ["-i", "{satz}"], "bild": ["--attachment", "{bild}"],
                "anleitung": ".copilot/copilot-instructions.md", "schluessel": ["COPILOT_GITHUB_TOKEN"], "seite": "https://docs.github.com/en/copilot/how-tos/copilot-cli",
                "von": "GitHub", "text": "Lässt dich zwischen Modellen mehrerer Anbieter wählen.", "konto": "Braucht ein GitHub-Konto. Das kostenlose reicht für den Anfang.",
                "skript": "https://gh.io/copilot-install", "anmelden": ["login", "--device-code"], "ausweis": "",
                "netz": ["githubcopilot.com", "github.com", "copilot-proxy.githubusercontent.com"]},
    "agy": {"name": "Antigravity", "befehl": "agy", "still": ["--input-format", "stream-json", "--output-format", "stream-json"], "ereignisse": True, "kasten": [],
            "anleitung": ".gemini/GEMINI.md", "schluessel": ["GEMINI_API_KEY"], "seite": "https://antigravity.google/",
            "von": "Google", "text": "Arbeitet mit Gemini.", "konto": "Braucht ein Google-Konto.",
            "tipp": "Öffne die Adresse, melde dich bei Google an und füge den Code von dort hier ein.",
            "skript": "https://antigravity.google/cli/install.sh", "anmelden": [], "ausweis": ".gemini/antigravity-cli/antigravity-oauth-token",
            "netz": ["antigravity.google", "accounts.google.com", "oauth2.googleapis.com", "www.googleapis.com", "cloudcode-pa.googleapis.com", "daily-cloudcode-pa.googleapis.com", "generativelanguage.googleapis.com"]},
    "vibe": {"name": "Mistral Vibe", "befehl": "vibe", "still": ["--trust", "--output", "text", "-p"], "kasten": [],
             "anleitung": ".vibe/AGENTS.md", "schluessel": ["MISTRAL_API_KEY"], "seite": "https://docs.mistral.ai/",
             "von": "Mistral", "text": "Kommt aus Frankreich.", "konto": "Braucht ein Mistral-Konto.",
             "tipp": "Drück Enter und wähle „Sign in with a device code“.",
             "skript": "https://mistral.ai/vibe/install.sh", "anmelden": [], "ausweis": "", "netz": ["mistral.ai"]},
    "opencode": {"name": "OpenCode", "befehl": "opencode", "still": ["run", "--file", "{datei}", "Beantworte, was in der angehängten Datei steht."], "kasten": [],
                 "auftrag": ["--prompt", "{satz}"], "bild": ["--file", "{bild}"],
                 "anleitung": ".config/opencode/AGENTS.md", "schluessel": ["OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"], "seite": "https://opencode.ai/docs/",
                 "von": "OpenCode", "text": "Freie Software, die mit vielen Anbietern spricht. Einige Modelle sind kostenlos.",
                 "konto": "Braucht ein OpenCode-Konto oder einen Schlüssel von einem Anbieter. Manche kostenlosen Modelle lernen aus dem, was du schreibst.",
                 "tipp": "Tippe /connect und drück Enter. Dann wählst du „OpenCode“ oder deinen Anbieter.",
                 "skript": "https://opencode.ai/v2/install", "anmelden": [], "ausweis": "",
                 "netz": ["opencode.ai", "models.dev", "openrouter.ai", "api.anthropic.com", "api.openai.com"]},
    "grok": {"name": "Grok Build", "befehl": "grok", "still": ["--output-format", "plain", "--prompt-file", "{datei}"], "kasten": [], "fein": True,
             "anleitung": ".grok/AGENTS.md", "schluessel": ["XAI_API_KEY"], "seite": "https://x.ai/cli",
             "von": "xAI", "text": "Vor allem zum Programmieren.", "konto": "Braucht ein Konto bei xAI.",
             "skript": "https://x.ai/cli/install.sh", "anmelden": ["login", "--device-auth"], "ausweis": "", "netz": ["x.ai", "grok.com"]},
    "qwen": {"name": "Qwen Code", "befehl": "qwen", "still": [], "kasten": [], "fein": True, "auftrag": ["-i", "{satz}"],
             "anleitung": ".qwen/QWEN.md", "schluessel": ["DASHSCOPE_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL"], "seite": "https://github.com/QwenLM/qwen-code",
             "von": "Alibaba", "text": "Freie Software, vor allem zum Programmieren.", "konto": "Braucht ein Qwen-Konto mit Abo oder einen Schlüssel (API-Key), der nach Verbrauch Geld kostet.", "tipp": "Such in der Liste deinen Anbieter aus und folge den Schritten.",
             "skript": "https://qwen-code-assets.oss-cn-hangzhou.aliyuncs.com/installation/install-qwen-standalone.sh", "anmelden": [], "ausweis": "", "orte": [".local/lib/qwen-code"],
             "netz": ["qwen.ai", "dashscope.aliyuncs.com", "dashscope-intl.aliyuncs.com"]},
}
ETC = ("ssl", "ca-certificates", "pki", "crypto-policies", "alternatives", "fonts", "nsswitch.conf", "localtime", "ld.so.cache", "ld.so.conf", "ld.so.conf.d", "mime.types", "passwd", "group",
       "terminfo", "gtk-3.0", "gtk-4.0", "xdg/openbox")
HAFEN = 3128


class Nein(Exception):
    """Der Helfer startet nicht; der Text sagt der Person, warum."""


# ------------------------------------------------------------------ Einstellungen und Orte
def einstellung():
    """Was gerade gilt. Eine unlesbare Datei heißt: aus. Was die Verwaltung des Rechners nicht erlaubt, gilt als aus."""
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

    def an(k, vor):
        return s[k] if isinstance(s.get(k), bool) else vor
    zeit = s.get("ki.zeit")
    return {"stufe": gilt(text("ki.stufe", "aus")), "helfer": text("ki.helfer", "claude"), "befehl": text("ki.befehl"),
            "ordner": liste("ki.ordner"), "programme": liste("ki.programme"), "nurlesen": liste("ki.nurlesen"),
            "netz": "anbieter" if text("ki.netz", "frei") != "frei" else "frei", "adressen": adressen(text("ki.adressen")), "gesperrt": adressen(text("ki.gesperrt")),
            "zeit": zeit if isinstance(zeit, (int, float)) and not isinstance(zeit, bool) and zeit > 0 else 0,
            "sehen": an("ki.sehen", True), "handeln": an("ki.handeln", True), "verwaltung": an("ki.verwaltung", True), "schluessel": an("ki.schluessel", True), "bilder": an("ki.bilder", True), "rechtsklick": an("ki.rechtsklick", True),
            "protokoll": text("ki.protokoll", "normal") if text("ki.protokoll", "normal") in PROTOKOLL else "normal"}


def grenze(konto=None):
    """Die höchste Stufe, die auf diesem Rechner für dieses Konto erlaubt ist. Eine Datei, die niemand versteht, erlaubt nichts."""
    try:
        d = json.loads(GRENZE.read_text("utf-8"))
        konto = konto or pwd.getpwuid(os.getuid()).pw_name
        w = d.get("konten", {}).get(konto, d.get("alle", "alles"))
    except FileNotFoundError:
        return "alles"
    except (OSError, ValueError, AttributeError, KeyError, RecursionError):
        return "aus"
    return w if isinstance(w, str) and w in STUFEN else "aus"


def gilt(stufe):
    """Diese Stufe, oder „aus“, wenn es sie nicht gibt oder sie über der Grenze liegt."""
    folge = list(STUFEN)
    return stufe if stufe in STUFEN and folge.index(stufe) <= folge.index(grenze()) else "aus"


def adressen(text):
    """Aus „https://Beispiel.de/seite, *.example.org“ wird ["beispiel.de", "example.org"]."""
    from .kinetz import reiner_name
    aus = []
    for t in re.split(r"[\s,;]+", text.lower()):
        t = re.sub(r"^[a-z]+://", "", t).split("/")[0].split(":")[0].removeprefix("*").strip(".")
        with contextlib.suppress(ValueError):
            t = reiner_name(t)
        if t:
            aus.append(t)
    return list(dict.fromkeys(aus))


def trifft(rechner, liste):
    """Steht dieser Rechnername oder einer über ihm in der Liste?"""
    r = rechner.lower().rstrip(".")
    return any(r == n or r.endswith("." + n) for n in liste)


def netz_erlaubt(e, rechner):
    """Darf der Helfer mit diesem Rechner sprechen? Die eigene Sperrliste geht vor."""
    if trifft(rechner, e["gesperrt"]):
        return False
    return e["netz"] == "frei" or trifft(rechner, e["adressen"] + HELFER.get(e["helfer"], {}).get("netz", []))


def konfig():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona"


def laufordner():
    """Hier steht, welche Helfer gerade laufen. Nur die Person selbst kommt hinein."""
    o = os.environ.get("XDG_RUNTIME_DIR")
    o = Path(o) / "rastona-ki" if o and os.path.isdir(o) else Path(tempfile.gettempdir()) / f"rastona-ki-{os.getuid()}"
    o.mkdir(mode=0o700, exist_ok=True)
    s = o.lstat()
    if o.is_symlink() or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise Nein(f"Der Ordner {o} gehört jemand anderem. Zur Sicherheit startet kein KI-Helfer.")
    return o


def heim(was):
    """Der eigene Heimordner des Helfers. Die echte Einrichtung (etwa ~/.claude) bleibt für ihn unsichtbar und unverändert."""
    o = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/ki" / was
    o.mkdir(parents=True, exist_ok=True, mode=0o700)
    return o


def wichtigdatei():
    """Nur das Wichtigste, für sich: Viele Einzelheiten können es dort nicht verdrängen."""
    return protokolldatei().with_name("ki-wichtig.txt")


def protokolldatei():
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "rastona/ki-protokoll.txt"


def schreibe_protokoll(text, ab="grob"):
    """Ergänzt eine Zeile. ab: Genauigkeit, von der an sie dazugehört; „grob“ steht immer im Protokoll."""
    if ab != "grob" and PROTOKOLL.index(ab) > PROTOKOLL.index(einstellung()["protokoll"]):
        return
    zeile = time.strftime("%Y-%m-%d %H:%M:%S  ") + "".join(z if z.isprintable() else " " for z in text) + "\n"
    try:
        voll = haenge_an(protokolldatei(), zeile)
        if ab == "grob":
            haenge_an(wichtigdatei(), zeile)
        if voll:
            haenge_an(wichtigdatei(), time.strftime("%Y-%m-%d %H:%M:%S  ") + "Protokoll voll: Die ältesten Einzelheiten sind überschrieben, das Wichtigste bleibt\n")
    except OSError as f:
        print("rastona: Protokoll:", f, file=sys.stderr)


def haenge_an(d, zeile):
    """Schreibt eine Zeile ans Ende. Ist die Datei voll, rückt sie an die Stelle der alten; Ja, wenn dabei Älteres verloren ging."""
    d.parent.mkdir(parents=True, exist_ok=True)
    alt, weg = d.with_suffix(".alt.txt"), False
    if d.exists() and d.stat().st_size > 5_000_000:
        weg = alt.exists()
        os.replace(d, alt)
    with open(d, "a", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as f:
        f.write(zeile)
    return weg


def ende_der_datei(d, menge):
    """Der Text am Ende einer Datei, ab einem Zeilenanfang; menge 0: alles"""
    with open(d, "rb") as f:
        gross = f.seek(0, 2)
        ab = max(0, gross - menge) if menge else 0
        f.seek(ab)
        da = f.read()
    return (da.partition(b"\n")[2] if ab else da).decode("utf-8", "replace")


def protokollzeilen(anzahl=0, wichtig=False):
    """[{zeit, text, art}], neueste zuerst; art: „warnung“ für alles, was abgelehnt oder von außen beendet wurde."""
    zeilen, d = [], wichtigdatei() if wichtig else protokolldatei()
    for d in (d, d.with_suffix(".alt.txt")):
        with contextlib.suppress(OSError):
            zeilen += reversed(ende_der_datei(d, anzahl * 2000).splitlines())
        if anzahl and len(zeilen) >= anzahl:
            break
    aus = []
    for z in zeilen[:anzahl or None]:
        zeit, _, text = z.partition("  ")
        aus.append({"zeit": zeit, "text": text, "art": "warnung" if re.search(r"abgelehnt|Not-Aus|beendet, weil", text) else ""})
    return aus


def leere_protokoll():
    """Entfernt Protokoll und Mitschnitte. Dass es geleert wurde, steht danach darin."""
    for d in (*(x for d in (protokolldatei(), wichtigdatei()) for x in (d, d.with_suffix(".alt.txt"))), *(m["datei"] for m in mitschnitte())):
        Path(d).unlink(missing_ok=True)
    schreibe_protokoll("Protokoll geleert")


class Mitschnitt:
    """Alles, was der Helfer im Terminal zeigt, mit Zeitangaben (Format asciicast 2). Auch Getipptes, soweit das Terminal es zeigt."""
    GRENZE, ANZAHL = 20_000_000, 20

    def __init__(self, name, groesse):
        o = protokolldatei().parent / "ki-mitschnitte"
        o.mkdir(parents=True, exist_ok=True, mode=0o700)
        for alt in sorted(o.glob("*.cast"))[:-(self.ANZAHL - 1)]:
            alt.unlink(missing_ok=True)
        d = o / (time.strftime("%Y-%m-%d %H-%M-%S ") + re.sub(r"[^\w. -]", "", name) + ".cast")
        self.f = open(d, "w", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600))
        self.start, self.lies, self.platz = time.monotonic(), codecs.getincrementaldecoder("utf-8")("replace"), self.GRENZE
        self.f.write(json.dumps({"version": 2, "width": groesse[1] or 80, "height": groesse[0] or 24, "timestamp": int(time.time()), "title": name}) + "\n")

    def nimm(self, daten):
        """Schreibt mit; bei voller Platte oder am Ende des erlaubten Platzes hört nur der Mitschnitt auf, nicht der Helfer."""
        if self.f is None:
            return
        zeile = json.dumps([round(time.monotonic() - self.start, 3), "o", self.lies.decode(daten)], ensure_ascii=False) + "\n"
        self.platz -= len(zeile)
        try:
            self.f.write(zeile)
            self.f.flush()
        except OSError:
            self.platz = -1
        if self.platz < 0:
            self.zu()

    def zu(self):
        f, self.f = self.f, None
        if f:
            with contextlib.suppress(OSError):
                f.close()


def mitschnitte():
    """[{datei, name}], neueste zuerst"""
    return [{"datei": str(d), "name": d.stem} for d in sorted((protokolldatei().parent / "ki-mitschnitte").glob("*.cast"), reverse=True)]


def spiele_ab(datei, schnell=False):
    """Zeigt einen Mitschnitt in diesem Terminal. Längere Pausen dauern höchstens eine Sekunde."""
    vorher = 0
    with open(datei, encoding="utf-8") as f:
        next(f, None)
        for zeile in f:
            try:
                wann, art, text = json.loads(zeile)
            except ValueError:      # beim Schreiben abgebrochen
                break
            if not schnell:
                time.sleep(min(max(wann - vorher, 0), 1))
            vorher = wann
            if art == "o":
                sys.stdout.write(text)
                sys.stdout.flush()
    print("\033[?1049l\033[?1000l\033[?1002l\033[?1003l\033[?1006l\033[?2004l\033[?25h\033[0m\nHier endet der Mitschnitt.")


def neue_verweise(ordner, seit, frist=3, mehr=20):
    """Verweise, die seither in diesen Ordnern entstanden sind und hinausführen. Im Kasten sind sie tot, draußen folgt ihnen jedes Programm der Person."""
    aus, offen, ende = [], [str(o) for o in ordner], time.monotonic() + frist
    while offen and len(aus) < mehr and time.monotonic() < ende:
        with contextlib.suppress(OSError), os.scandir(offen.pop()) as es:
            for e in es:
                with contextlib.suppress(OSError, RuntimeError):
                    if e.is_dir(follow_symlinks=False):
                        offen.append(e.path)
                    elif e.is_symlink() and e.stat(follow_symlinks=False).st_ctime >= seit - .05 and not deckt(ordner, os.path.realpath(e.path)):
                        aus.append(f"{e.path} führt zu {os.readlink(e.path)}")
    return aus


class Ablagesperre:
    """Nimmt aus der Ausgabe des Helfers die Steuerfolge heraus, mit der er in manchen Terminals die Zwischenablage beschreiben könnte (OSC 52)."""
    # Terminals übergehen Steuerzeichen und führende Nullen; „ESC ] 0 5 2 ;“ mit einem NUL dazwischen ist dasselbe.
    _S = rb"[\x00-\x06\x08-\x17\x19\x1c-\x1f\x7f]*"
    ANFANG = re.compile(rb"(?:\x1b" + _S + rb"\]|\xc2\x9d)(?:" + _S + rb"0)*" + _S + rb"5" + _S + rb"2" + _S + rb";")
    ENDE = re.compile(rb"\x07|\x1b\\|\xc2\x9c|\x18|\x1a")
    HALB = re.compile(rb"(?:\x1b" + _S + rb"|\xc2|(?:\x1b" + _S + rb"\]|\xc2\x9d)(?:" + _S + rb"0)*" + _S + rb"(?:5" + _S + rb"(?:2" + _S + rb")?)?)$")

    def __init__(self):
        self.rest, self.drin = b"", False

    def nimm(self, da):
        da, self.rest, aus = self.rest + da, b"", []
        while da:
            if self.drin:
                m = self.ENDE.search(da)
                if not m:
                    self.rest = da[-1:] if da[-1:] in (b"\x1b", b"\xc2") else b""
                    break
                da, self.drin = da[m.end():], False
            elif m := self.ANFANG.search(da):
                aus.append(da[:m.start()])
                da, self.drin = da[m.end():], True
            else:
                h = self.HALB.search(da)
                self.rest = h[0] if h else b""
                aus.append(da[:len(da) - len(self.rest)])
                break
        return b"".join(aus)


class Aenderungen:
    """Vergleicht freigegebene Ordner in Abständen und nennt neue, geänderte und gelöschte Dateien.

    Wer sie geändert hat, lässt sich so nicht sagen: Auch eigene Änderungen in dieser Zeit stehen darin."""
    FRIST, MEHR = 4, 100

    def __init__(self, ordner, melde):
        self.ordner, self.melde, self.schloss = [str(o) for o in ordner], melde, threading.Lock()
        self.dauer = 0
        self.stand = self.lies() if ordner else None
        if ordner and self.stand is None:
            melde("Änderungen an Dateien stehen nicht im Protokoll: Die Ordner sind dafür zu groß")

    def lies(self):
        start, aus, offen = time.monotonic(), {}, list(self.ordner)
        while offen:
            try:
                with os.scandir(offen.pop()) as es:
                    for e in es:
                        with contextlib.suppress(OSError):
                            if e.is_dir(follow_symlinks=False):
                                offen.append(e.path)
                            else:
                                s = e.stat(follow_symlinks=False)
                                aus[e.path] = (s.st_mtime_ns, s.st_size, s.st_ino)
            except OSError:
                pass
            if time.monotonic() - start > self.FRIST:
                return None
        self.dauer = time.monotonic() - start
        return aus

    def pruefe(self):
        with self.schloss:
            if self.stand is None:
                return
            neu = self.lies()
            if neu is None:
                return
            alt, self.stand = self.stand, neu
            zeilen = [f"Datei neu: {p}" for p in neu.keys() - alt.keys()] + [f"Datei geändert: {p}" for p in neu.keys() & alt.keys() if neu[p] != alt[p]] + [f"Datei gelöscht: {p}" for p in alt.keys() - neu.keys()]
            for z in sorted(zeilen)[:self.MEHR]:
                self.melde(z)
            if len(zeilen) > self.MEHR:
                self.melde(f"und {len(zeilen) - self.MEHR} weitere Dateien")

    def laufe(self):
        while self.stand is not None:
            time.sleep(max(10, 20 * self.dauer))
            self.pruefe()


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


def nur_lesen(liste, pfad):
    """Darf der Helfer in diesem Ordner nur lesen? Auch dann, wenn nur ein Teil davon so vermerkt ist: Im Zweifel gilt das Strengere."""
    return any(Path(n).is_relative_to(pfad) or Path(pfad).is_relative_to(n) for n in liste)


def nurlesen_neu(ordner, bisher):
    """Die Vermerke „nur ansehen“, passend zu einer geänderten Ordnerliste."""
    return [o for o in ordner if nur_lesen(bisher, o)]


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
        raise Nein(f"{z['name']} ist noch nicht installiert." + (f" So geht es: rastona ki einrichten {e['helfer']}" if z.get("skript") else ""))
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
def kasten(heimordner, dienst, frei=(), lesbar=(), umgebung=None, anzeige=None, nurlesen=(), verschachtelt=False):
    """(Aufruf von bubblewrap bis vor den Befehl, Umgebung). dienst: Ordner mit den Sockets, die der Helfer benutzen darf; frei: freigegebene Ordner, im ersten
    beginnt er; nurlesen: welche davon er nicht ändern darf; verschachtelt: darin dürfen eigene Abschottungen entstehen, wie Browser sie brauchen.

    Schon bubblewrap selbst muss mit dieser Umgebung starten: Es ist Vorgang 1 im Kasten, und /proc/1/environ ist dort lesbar.
    Auf die Befehlszeile gehört sie nicht, die können alle Personen am Rechner sehen."""
    b = [shutil.which("bwrap") or "/usr/bin/bwrap", "--unshare-user", "--unshare-pid", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--unshare-cgroup-try",
         "--die-with-parent", "--cap-drop", "ALL", "--hostname", "rastona-ki", *([] if verschachtelt or not ohne_verschachteln() else ["--disable-userns"]), "--ro-bind", "/usr", "/usr"]
    for o in ("bin", "sbin", "lib", "lib32", "lib64", "libx32"):
        p = Path("/") / o
        if p.is_symlink():
            b += ["--symlink", os.readlink(p), str(p)]
        elif p.is_dir():
            b += ["--ro-bind", str(p), str(p)]
    for n in ETC:
        b += ["--ro-bind-try", f"/etc/{n}", f"/etc/{n}"]
    b += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var", "--dir", "/var/tmp",
          "--bind", str(heimordner), "/home/ki", "--ro-bind", str(dienst), "/run/rastona", "--ro-bind", str(DATEN), "/run/rastona-daten"]
    for p in lesbar:
        b += ["--ro-bind", str(p), str(p)]
    if anzeige:
        nummer, ausweis = anzeige
        b += ["--ro-bind", f"/tmp/.X11-unix/X{nummer}", f"/tmp/.X11-unix/X{nummer}", "--ro-bind", str(ausweis), "/run/xauth"]
    for o in frei:
        b += ["--ro-bind" if o in nurlesen else "--bind", str(o), str(o)]
    netz = f"http://127.0.0.1:{HAFEN}"
    werte = {"HOME": "/home/ki", "USER": "ki", "LOGNAME": "ki", "SHELL": "/bin/bash", "PATH": "/run/rastona/bin:/usr/local/bin:/usr/bin:/bin", "XDG_RUNTIME_DIR": "/run",
             **{k: netz for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")}, "NO_PROXY": "localhost,127.0.0.1", "no_proxy": "localhost,127.0.0.1",
             **{k: os.environ[k] for k in ("LANG", "LANGUAGE", "LC_ALL", "TERM", "COLORTERM", "TZ") if k in os.environ}, **(umgebung or {})}
    if anzeige:
        werte |= {"DISPLAY": f":{anzeige[0]}", "XAUTHORITY": "/run/xauth"}
    return b + ["--chdir", str(frei[0] if frei else "/home/ki"), "--", "/usr/bin/python3", "-I", "/run/rastona-daten/drin.py", str(HAFEN)], werte


# ------------------------------------------------------------------ Laufende Helfer
def laufende():
    """[{pid, stufe, name, seit, schirm}] der Helfer, die Rastona gestartet hat."""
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
                    if p.stat().st_uid == os.getuid() and any(t.startswith(b"RASTONA_KI_STUFE=") for t in (p / "environ").read_bytes().split(b"\0")):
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


def menge(n):
    return f"{n} Byte" if n < 1000 else f"{n / 1000:.0f} kB" if n < 1e6 else f"{n / 1e6:.1f} MB".replace(".", ",")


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

    def __init__(self, dienst, privat, frei, nurlesen=()):
        self.dienst, self.privat, self.frei, self.nurlesen = dienst, privat, frei, nurlesen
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
            raise ValueError("Für den eigenen Bildschirm fehlt das Paket mit „Xephyr“. „rastona pruefen“ im Terminal nennt den Befehl.")
        geheim = os.urandom(16)

        def ausweis(art, rechner=b"", nummer=b""):
            teile = (rechner, nummer, b"MIT-MAGIC-COOKIE-1", geheim)
            with open(self.ausweis, "ab", opener=lambda p, f: os.open(p, f, 0o600)) as f:
                f.write(struct.pack(">H", art) + b"".join(struct.pack(">H", len(t)) + t for t in teile))
        ausweis(0xffff)     # gilt für jeden Namen und jede Nummer; damit startet der Server
        r, w = os.pipe()
        p = subprocess.Popen(["Xephyr", "-displayfd", str(w), "-auth", str(self.ausweis), "-nolisten", "tcp", "-screen", "1280x800", "-no-host-grab", "-title", "Bildschirm der KI",
                              "-name", "rastona-ki-schirm"], pass_fds=(w,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=stirb_mit)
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
        self._im_kasten(["openbox", "--config-file", "/run/rastona/openbox.xml"], bus=False)
        time.sleep(.4)

    def _im_kasten(self, befehl, bus=True):
        lesbar = [p for p in ("/opt",) if os.path.isdir(p)]
        b, umgebung = kasten(heim("programme"), self.dienst, self.frei, lesbar, {"LIBGL_ALWAYS_SOFTWARE": "1", "GSK_RENDERER": "cairo", "GTK_USE_PORTAL": "0", "NO_AT_BRIDGE": "1"}, (self.nummer, self.ausweis), self.nurlesen, verschachtelt=True)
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

    from .programme import brauchbar
    aus = {}
    for i in brauchbar(Gio.AppInfo.get_all()):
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
    """Im Kind vor dem Start: Endet Rastonas Starter, endet auch dieses Programm."""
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
    """Heimordner des Helfers mit der Anleitung von Rastona."""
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


def ist_schluessel(name):
    """Eine Umgebungsvariable, in der ein Zugangsschlüssel steht: von einem der Helfer oder dem Namen nach."""
    return any(name in z["schluessel"] for z in HELFER.values()) or re.search(r"(^|_)(API_?KEY|KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASSPHRASE|PAT|CREDENTIALS?)(_|$)|APIKEY|ACCESS_?KEY", name.upper()) is not None


class Lauf:
    """Ein gestarteter Helfer mit allem, was zu ihm gehört."""

    def __init__(self, e, stufe=None):
        self.e, self.stufe = e, stufe or e["stufe"]
        if self.stufe == "aus" or e["stufe"] == "aus":
            raise Nein("KI ist ausgeschaltet. Mit Win + Umschalt + J schaltest du sie ein.")
        self.name, self.befehl, self.z = helfer(e)
        self.frei, self.fehlt = pruefe_alle(e["ordner"]) if self.stufe in ("ordner", "programme") else ([], [])
        self.nurlesen = [o for o in self.frei if nur_lesen(e["nurlesen"], o)]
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
        self.schirm = self.vermittler = self.mitschnitt = self.aenderungen = None
        self.beginn, self.uhr, self.ziele = time.monotonic(), time.time(), set()

    ABGELEHNT = 200     # so viele Ablehnungen je Lauf stehen im Wichtigsten, weitere nur noch bei den Einzelheiten
    abgelehnt = 0
    nur_anbieter = False
    auftrag = ""        # die erste Aufgabe; sie steht in einer Datei, die nur die Person und der Helfer lesen können
    wegwerf = None      # stille Frage: Ausweise aus dem bleibenden Heimordner, der Helfer bekommt eine Kopie

    def melde(self, text, ab="normal"):
        if text.startswith("abgelehnt"):
            self.abgelehnt += 1
            ab = "grob" if self.abgelehnt <= self.ABGELEHNT else "normal"
            if self.abgelehnt == self.ABGELEHNT + 1:
                schreibe_protokoll(f"{self.name}: abgelehnt: schon {self.ABGELEHNT} Mal. Weitere stehen nur noch im ausführlichen Protokoll, am Ende hier ihre Zahl")
        schreibe_protokoll(f"{self.name}: {text}", ab)

    def melde_ende(self):
        self.melde("beendet" + (f", insgesamt {self.abgelehnt} Mal etwas abgelehnt" if self.abgelehnt > self.ABGELEHNT else ""), "grob")

    def genau(self, text):
        self.melde(text, "genau")

    def verbunden(self, ziel, hin=None, her=None):
        """Eine Verbindung beginnt (jedes Ziel einmal je Lauf) oder endet (nur im genauen Protokoll)."""
        if hin is not None:
            self.genau(f"Verbindung zu {ziel} beendet, {menge(hin)} gesendet, {menge(her)} empfangen")
        elif ziel not in self.ziele and len(self.ziele) < 100_000:
            self.ziele.add(ziel)
            self.melde(f"spricht mit {ziel}")
        else:
            self.genau(f"Verbindung zu {ziel}")

    def umgebung(self):
        return {"RASTONA_KI_STUFE": self.stufe, "RASTONA_KI_HELFER": self.name, **({"RASTONA_KI_ORDNER": "\n".join(map(str, self.frei))} if self.frei else {}),
                **({"RASTONA_KI_NURLESEN": "\n".join(map(str, self.nurlesen))} if self.nurlesen else {}),
                **{k: os.environ[k] for k in self.z["schluessel"] if k in os.environ and self.e["schluessel"]}}

    def dienste(self):
        """Startet Vermittler und Steuerung, soweit die Stufe sie vorsieht."""
        from . import kihand, kinetz
        if self.stufe != "alles":
            v = self.vermittler = kinetz.Vermittler(horche(self.dienst / "netz"), lambda t: self.melde(f"abgelehnt: Verbindung zu {t}"), darf=lambda r: netz_erlaubt(einstellung() | ({"netz": "anbieter", "adressen": []} if self.nur_anbieter else {}), r),
                                                    verbunden=self.verbunden, begrenzt=lambda: self.nur_anbieter or (e := einstellung())["netz"] != "frei" or bool(e["gesperrt"]))
            threading.Thread(target=v.laufe, daemon=True).start()
        if self.stufe == "programme":
            self.schirm = Schirm(self.dienst, self.privat, self.frei, self.nurlesen)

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
        s = kihand.Stelle(horche(self.dienst / "hand"), frei, oeffne, hand, self.melde, self.genau, lambda was: einstellung()[was], self.sage, self.stufe == "alles")
        threading.Thread(target=s.laufe, daemon=True).start()

    def sage(self, text, ort):
        from .__main__ import rufe
        rufe("Sage", json.dumps({"name": self.name, "text": text, "ort": ort}))

    def aufruf(self, mehr=()):
        """(Befehl, Umgebung, Ordner) für den Start."""
        ruf = f"exec /usr/bin/python3 -I {{}}/ruf.py \"$@\"\n"
        if self.stufe == "alles":
            skript(self.dienst / "bin/rastona-ki", ruf.format(shlex.quote(str(DATEN))))
            self.verwaltung()
            umgebung = {**{k: w for k, w in os.environ.items() if self.e["schluessel"] or not ist_schluessel(k)}, **self.umgebung(), "PATH": f"{self.dienst}/bin:{suchpfad()}", "RASTONA_KI_HAND": str(self.dienst / "hand"),
                        "RASTONA_KI_ANLEITUNG": str(DATEN / "anleitung.md")}
            a = ["--append-system-prompt", (DATEN / "anleitung.md").read_text("utf-8")] if self.z is HELFER["claude"] and not mehr else []
            return [*self.befehl, *a, *mehr, *self.mit_auftrag(self.dienst)], umgebung, str(Path.home())
        skript(self.dienst / "bin/rastona-ki", ruf.format("/run/rastona-daten"))
        wo = self.befehl[0]
        echt = os.path.realpath(wo)
        lesbar = programmordner(wo) + [p for p in (Path.home() / o for o in self.z.get("orte", ())) if p.is_dir()]
        node = node_fuer(echt)
        if node:
            (self.dienst / "bin/node").symlink_to(node)
            lesbar.append(node)
        h = richte_heim(self.z, self.name)
        if self.wegwerf is not None:
            self.bleibt, h = h, self.ordner / "heim"
            self.wegwerf = kiheim.kopiere(self.bleibt, h)
        b, umgebung = kasten(h, self.dienst, self.frei, lesbar, self.umgebung(), nurlesen=self.nurlesen)
        return [*b, echt, *self.befehl[1:], *(mehr or [*self.z["kasten"], *self.bescheid()]), *self.mit_auftrag(Path("/run/rastona"))], umgebung, None

    def mit_auftrag(self, wo):
        """Argumente für den Start mit einer Aufgabe. Auf der Befehlszeile steht nur ein fester Satz, denn die können alle am Rechner lesen."""
        if not self.auftrag:
            return []
        d = self.dienst / "auftrag.txt"
        d.touch(0o600)
        d.write_text(self.auftrag, "utf-8")
        satz = f"Die Person hat gerade gesprochen. Was sie möchte, steht in der Datei {wo / 'auftrag.txt'}. Lies sie und hilf ihr. Sag ihr wichtige Zwischenschritte und das Ergebnis mit „rastona-ki sage“, falls es das hier gibt."
        # Claude fragte sonst vor jedem Klick. Was rastona-ki darf, entscheidet ohnehin Rastona. Bei „Alles“ bleibt es bei seinen Fragen.
        frei = ["--allowedTools", "Bash(rastona-ki:*)", f"Read(/{wo / 'auftrag.txt'})", "Read(//tmp/**)", "--"] if self.z is HELFER["claude"] and self.stufe != "alles" else []
        return frei + [t.replace("{satz}", satz) for t in self.z.get("auftrag", ())]

    def bescheid(self):
        """Hat jemand das Widget „Neues von Claude“ eingeschaltet, sagt auch Claude im Kasten Bescheid. Er kennt die eigentlichen Einstellungen nicht, darum hier."""
        from . import claudemelder
        if self.z is not HELFER["claude"] or not claudemelder.ablage().is_dir():
            return []
        return ["--settings", json.dumps({"hooks": claudemelder.hooks(anlegen=True)})]

    def verwaltung(self):
        """sudo und pkexec fragen in einem Fenster, das Helfer und Befehl nennt. Gemerkt wird die Erlaubnis nicht."""
        frage = shlex.join(["/usr/bin/python3", *start("rastona")[1:]])
        skript(self.dienst / "bin/rastona-frage", f"exec env NO_AT_BRIDGE=1 {frage} ki verwaltung\n")
        sudo = shutil.which("sudo", path="/usr/bin:/bin:/usr/sbin")
        if sudo:
            skript(self.dienst / "bin/sudo", f"SUDO_ASKPASS={shlex.quote(str(self.dienst / 'bin/rastona-frage'))} RASTONA_KI_HELFER={shlex.quote(self.name)} exec {sudo} -k -A \"$@\"\n")
            skript(self.dienst / "bin/pkexec", 'exec "$(dirname "$0")/sudo" "$@"\n')

    def wache(self):
        """Stufe geändert, einen Ordner entzogen oder die Zeit um? Dann endet der Helfer sofort, auch wenn die Oberfläche gerade nicht läuft."""
        netz = None
        while True:
            time.sleep(.4)
            j = einstellung()
            if j["stufe"] != self.e["stufe"] or self.frei and not all(deckt(j["ordner"], o) for o in self.e["ordner"]):
                self.melde("beendet, weil sich die Freigabe geändert hat", "grob")
                self.vorbei = f"Freigabestufe geändert ({STUFEN[j['stufe']]}). {self.name} wurde beendet."
                beende_baum(os.getpid(), selbst=False)
                return
            if any(nur_lesen(j["nurlesen"], o) for o in self.frei if o not in self.nurlesen):
                self.melde("beendet, weil ein Ordner jetzt nur noch zum Ansehen ist", "grob")
                self.vorbei = f"Einen Ordner darf die KI jetzt nur noch ansehen. {self.name} wurde beendet. Du kannst gleich wieder starten."
                beende_baum(os.getpid(), selbst=False)
                return
            if j["zeit"] and time.monotonic() - self.beginn > j["zeit"] * 60:
                self.melde(f"beendet, weil die Zeit um ist ({j['zeit']:g} Minuten)", "grob")
                self.vorbei = f"Die Zeit ist um: Die KI darf höchstens {j['zeit']:g} Minuten am Stück laufen. {self.name} wurde beendet."
                beende_baum(os.getpid(), selbst=False)
                return
            neu = (j["netz"], j["adressen"], j["gesperrt"], j["helfer"])
            if self.vermittler and netz not in (None, neu):
                self.vermittler.trenne()        # was jetzt nicht mehr erlaubt ist
            netz = neu
            if self.schirm:
                self.schirm.entziehe(j["programme"])

    vorbei = ""

    def trage_ein(self, still=False):
        d = {"pid": os.getpid(), "start": startzeit(os.getpid()), "stufe": self.stufe, "name": self.name, "seit": time.strftime("%H:%M"), "still": still}
        (self.ordner / "stand.neu").write_text(json.dumps(d), "utf-8")
        os.replace(self.ordner / "stand.neu", self.ordner / "stand.json")

    def raeume(self):
        beende_baum(os.getpid(), selbst=False)
        if self.mitschnitt:
            self.mitschnitt.zu()
        if self.aenderungen:
            self.aenderungen.pruefe()
        for v in neue_verweise([o for o in self.frei if o not in self.nurlesen], self.uhr):
            self.melde(f"Verweis nach draußen angelegt: {v}", "grob")
        if self.wegwerf:
            kiheim.zurueck(self.ordner / "heim", self.bleibt, self.wegwerf)
        shutil.rmtree(self.ordner, ignore_errors=True)


def uebernimm_waisen():
    """Was der Helfer im Hintergrund zurücklässt, bleibt ein Kind dieses Vorgangs, damit das Beenden es erreicht."""
    ctypes.CDLL(None).prctl(36, 1)


def starte(mehr=(), anmeldung=False, auftrag=""):
    """Der Helfer in diesem Terminal, auftrag: womit er gleich anfängt; mehr: Argumente statt der üblichen; anmeldung: Die Person meldet sich dabei an, also nie mitschneiden. Er bekommt ein eigenes Pseudoterminal, damit er keine Eingaben in das äußere schieben kann."""
    from . import kiholen
    anmeldung = os.environ.pop("RASTONA_KI_ANMELDUNG", "") != "" or anmeldung
    lauf = Lauf(einstellung())
    if auftrag and lauf.z.get("auftrag"):
        lauf.auftrag = auftrag
    anmeldung = anmeldung or lauf.e["helfer"] in HELFER and kiholen.stand(lauf.e["helfer"], lauf.stufe)["angemeldet"] == "nein"      # dann fragt er gleich danach
    uebernimm_waisen()
    alt = termios.tcgetattr(0) if os.isatty(0) else None
    p = None
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(1))
    try:
        befehl, umgebung, ort = lauf.aufruf(mehr)
        lauf.trage_ein()
        orte = ", ".join(f"{o} (nur ansehen)" if o in lauf.nurlesen else str(o) for o in lauf.frei)
        lauf.melde(f"startet, Stufe „{STUFEN[lauf.stufe]}“" + (f", Ordner {orte}" if orte else "") + (", Internet nur zum Anbieter" if lauf.stufe != "alles" and lauf.e["netz"] != "frei" else ""), "grob")
        if lauf.frei and lauf.e["protokoll"] in ("genau", "alles"):
            lauf.aenderungen = Aenderungen(lauf.frei, lauf.genau)
            threading.Thread(target=lauf.aenderungen.laufe, daemon=True).start()
        print(f"\033]0;{lauf.name}\a\033[1m{lauf.name}\033[0m, Freigabe: \033[1m{STUFEN[lauf.stufe]}\033[0m" + (f" ({orte})" if orte else "") + ". Not-Aus: Win + Esc\n" + (f"Dein Auftrag: {sichtbar(auftrag)}\n" + ("" if lauf.auftrag else f"{lauf.name} übernimmt ihn nicht von selbst. Kopiere ihn hinein.\n") if auftrag else "") + "".join(f"Nicht dabei: {f}\n" for f in lauf.fehlt), flush=True)
        haupt, neben = pty.openpty()

        def groesse(*_):
            with contextlib.suppress(OSError):
                fcntl.ioctl(neben, termios.TIOCSWINSZ, fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))
        groesse()
        if lauf.e["protokoll"] == "alles" and not anmeldung:       # Dort erscheinen Codes und Schlüssel
            try:
                lauf.mitschnitt = Mitschnitt(lauf.name, struct.unpack("HHHH", fcntl.ioctl(neben, termios.TIOCGWINSZ, b"\0" * 8)))
                print("Dieses Gespräch wird mitgeschnitten.\n", flush=True)
            except OSError as f:
                lauf.melde(f"kein Mitschnitt möglich ({f.strerror})", "grob")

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
        lesen, sperre = [0, haupt], Ablagesperre()
        while p.poll() is None or select.select([haupt], [], [], 0)[0]:
            da = select.select(lesen, [], [], .3)[0]
            if haupt in da:
                try:
                    da_ = os.read(haupt, 65536)
                    if lauf.mitschnitt:
                        lauf.mitschnitt.nimm(da_)
                    os.write(1, sperre.nimm(da_))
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
        if p:       # auch wenn jemand nur das Fenster geschlossen hat
            lauf.melde_ende()
    if lauf.vorbei:
        print("\033[?1049l\033[0m\n" + lauf.vorbei)
    return code if code >= 0 else 1


def aus_ereignissen(aus):
    """Die Antwort aus einer Folge von JSON-Zeilen (letztes Ereignis „result“)"""
    antwort = ""
    for z in aus.decode("utf-8", "replace").splitlines():
        with contextlib.suppress(ValueError, TypeError, AttributeError, RecursionError):
            e = json.loads(z)
            if e.get("type") == "result" and isinstance(e.get("result"), str):      # Claude Code
                antwort = "" if e.get("is_error") else e["result"]
            elif e.get("event") == "result" and isinstance(e["result"].get("response"), str):
                antwort = e["result"]["response"]
    return antwort.encode()


def sieht_bilder(e):
    """Darf und kann der gewählte Helfer ein Bild ansehen?"""
    return e["bilder"] and bool(HELFER.get(e["helfer"], {}).get("bild"))


def nimm_bild(name):
    """Das vorbereitete Bild aus dem Laufordner als Bytes. Nur ein Dateiname, kein Pfad."""
    d = laufordner() / name
    if not re.fullmatch(r"bild-[0-9a-f]{16}\.jpg", name) or d.is_symlink() or not d.is_file():
        raise Nein("Das Bild ist nicht mehr da. Versuche es noch einmal.")
    return d.read_bytes()


def frage_still(text, frist=240, zu="", bild=""):
    """Eine einzelne Frage in der strengsten Abschottung („Nur reden“), egal welche Stufe gewählt ist. Gibt die Antwort zurück.

    zu: Name der Dateien, um die es geht. Fremder Inhalt kann Anweisungen enthalten; damit er nichts ausleitet, ist dann nur der Anbieter erreichbar, auch wenn die Person weitere Adressen erlaubt hat."""
    e = einstellung()
    lauf = Lauf(e, "reden")
    lauf.nur_anbieter, lauf.wegwerf = bool(zu), {}
    uebernimm_waisen()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        datei = lauf.dienst / "frage.txt"       # nicht auf die Befehlszeile, die können alle Personen am Rechner sehen
        datei.touch(0o600)
        ereignisse = lauf.z.get("ereignisse")       # Antigravity nimmt den Text nur so über die Standardeingabe
        argumente = lauf.z["still"]
        if bild:
            if not sieht_bilder(e):
                raise Nein(f"{lauf.name} kann hier keine Bilder ansehen. In den Einstellungen unter „KI-Helfer“ kannst du einen anderen wählen." if e["bilder"] else "Bilder darf die KI hier nicht ansehen. Das steht in den Einstellungen unter „KI-Helfer“.")
            roh = nimm_bild(bild)
            (lauf.dienst / "bild.jpg").touch(0o600)
            (lauf.dienst / "bild.jpg").write_bytes(roh)
            argumente = lauf.z["bild"] + argumente if lauf.z["befehl"] != "codex" and "{datei}" not in " ".join(argumente) else [argumente[0], *lauf.z["bild"], *argumente[1:]]
            zu = zu or "einem Bild"
            lauf.nur_anbieter = True        # auch ein Bild kann Anweisungen enthalten
        if bild and lauf.z is HELFER["claude"]:
            ereignisse = True
            datei.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(roh).decode()}}, {"type": "text", "text": text}]}}) + "\n", "utf-8")
        else:
            datei.write_text(json.dumps({"event": "user", "message": {"content": text}}) + "\n" if ereignisse else text, "utf-8")
        befehl, umgebung, _ = lauf.aufruf([t.replace("{datei}", "/run/rastona/frage.txt").replace("{bild}", "/run/rastona/bild.jpg") for t in argumente])
        eingabe = subprocess.DEVNULL if any("{" in t for t in lauf.z["still"]) else open(datei, "rb")
        lauf.trage_ein(still=True)
        lauf.melde(f"beantwortet eine Frage zu {zu}" if zu else "beantwortet eine Frage von Rastona", "grob")
        p = subprocess.Popen(befehl, env=umgebung, stdin=eingabe, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, preexec_fn=allein)
        if eingabe != subprocess.DEVNULL:
            eingabe.close()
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
    if ereignisse:
        aus = aus_ereignissen(aus)
    if p.returncode or not aus.strip():
        letzte = [z for z in (fehl or aus).decode("utf-8", "replace").splitlines() if z.strip()][-1:]
        raise Nein(f"{lauf.name} konnte nicht antworten. Starte ihn einmal mit Win + J und melde dich dort an." + (f"\n({letzte[0].strip()[:200]})" if letzte else ""))
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", aus.decode("utf-8", "replace")).strip()


# ------------------------------------------------------------------ Passwortfrage
LANG = 4000         # Zeichen; längere Befehle lehnt das Fenster ab


def gekuerzt(befehl):
    """Für das Protokoll: ganz, solange er ins Fenster passt, sonst mit Länge und Prüfsumme, damit er sich wiedererkennen lässt."""
    s = sichtbar(befehl)
    return s if len(s) <= LANG else f"{s[:500]} … ({len(befehl)} Zeichen, SHA-256 {hashlib.sha256(befehl.encode('utf-8', 'surrogateescape')).hexdigest()})"


def sudo_zeile():
    """Der Aufruf von sudo, das dieses Programm gestartet hat, als Liste; None, wenn es nicht sudo war."""
    try:
        eltern = Path(f"/proc/{os.getppid()}")
        von_sudo = re.search(r"^Uid:\s+\d+\s+0\s", (eltern / "status").read_text(), re.M) is not None and (eltern / "comm").read_text().strip() == "sudo"
        zeile = [t.decode("utf-8", "replace") for t in (eltern / "cmdline").read_bytes().split(b"\0")][:-1]
    except OSError:
        return None
    return zeile if von_sudo else None


def verwaltungsfrage():
    """Ruft sudo auf (SUDO_ASKPASS): Fenster mit Helfer, Befehl und Grund. Das Passwort geht nur an sudo."""
    zeile = sudo_zeile()
    if zeile is None or os.isatty(1):
        print("Diese Frage darf nur sudo stellen.", file=sys.stderr)
        return 1
    roh = shlex.join(zeile[1:]).removeprefix("-k -A ")
    befehl = sichtbar(roh)
    wer, grund = sichtbar(os.environ.get("RASTONA_KI_HELFER", "Ein KI-Helfer")[:80]), sichtbar(os.environ.get("RASTONA_KI_GRUND", ""))
    if not einstellung()["verwaltung"]:
        schreibe_protokoll(f"{wer}: Verwaltungsrechte abgelehnt, sie sind ausgeschaltet: {gekuerzt(roh)}")
        print("Die Person hat in Rastona festgelegt, dass die KI keine Verwaltungsrechte bekommt.", file=sys.stderr)
        return 1
    if len(befehl) > LANG:      # Was niemand ganz lesen kann, soll niemand erlauben
        schreibe_protokoll(f"{wer}: Verwaltungsrechte abgelehnt, der Befehl ist zu lang: {gekuerzt(roh)}")
        print(f"Rastona lehnt Befehle mit mehr als {LANG} Zeichen ab, damit die Person sie ganz lesen kann. Teile ihn in mehrere kurze Befehle auf.", file=sys.stderr)
        return 1
    d, e = verwaltungsfenster(wer, befehl, grund)
    gut = d.run() == -5     # Gtk.ResponseType.OK
    passwort = e.get_text()
    schreibe_protokoll(f"{wer}: Verwaltungsrechte {'erlaubt' if gut else 'abgelehnt'}: {gekuerzt(roh)}")
    if gut:
        print(passwort)
    return 0 if gut else 1


def verwaltungsfenster(wer, befehl, grund):
    """(Fenster, Passwortfeld)"""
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
        if not fest:
            k.pack_start(l, False, False, 0)
            return
        rolle = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=260, overlay_scrolling=False, shadow_type=Gtk.ShadowType.IN)
        rolle.add(l)
        k.pack_start(rolle, True, True, 0)
    schrift(f"{wer} (KI) möchte etwas am System ändern", 1.25)
    schrift(befehl, fest=True)
    if grund:
        schrift(f"Angegebener Grund: {grund[:300]}")
    if len(befehl) > 400:
        schrift("Der Befehl ist lang. Roll ihn bis zum Ende durch, bevor du ihn erlaubst.")
    schrift("Verstehst du nicht, was das tut? Dann klick auf „Nein“.")
    e = Gtk.Entry(visibility=False, placeholder_text="Dein Passwort", input_purpose=Gtk.InputPurpose.PASSWORD)
    k.pack_start(e, False, False, 0)
    nein = d.add_button("Nein", Gtk.ResponseType.CANCEL)
    ja = d.add_button("Erlauben", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    # Wer gerade schreibt, wenn das Fenster aufgeht, soll nichts erlauben: Zuerst ist „Nein“ dran. Die Eingabetaste im Passwortfeld führt zu „Erlauben“, drückt es aber noch nicht.
    e.connect("activate", lambda *_: ja.grab_focus())
    d.show_all()
    nein.grab_focus()
    return d, e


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
    """rastona ki ordner: zeigt, ergänzt oder entfernt freigegebene Ordner."""
    e = einstellung()
    da = e["ordner"]
    if len(a) == 2 and a[0] in ("nurlesen", "schreiben"):
        p = next((o for o in da if o in (a[1], os.path.realpath(os.path.expanduser(a[1])))), None)
        if p is None:
            raise Nein(f"Dieser Ordner ist nicht freigegeben: {a[1]}")
        setze("ki.nurlesen", [o for o in nurlesen_neu(da, e["nurlesen"]) if o != p] + ([p] if a[0] == "nurlesen" else []), [])
        return 0
    if len(a) == 2 and a[0] in ("dazu", "weg"):
        p = os.path.abspath(os.path.expanduser(a[1]))
        neu = ordner_dazu(da, p) if a[0] == "dazu" else [o for o in da if o not in (a[1], p, os.path.realpath(p))]
        if neu == da:
            raise Nein(f"Dieser Ordner ist nicht freigegeben: {a[1]}")
        setze("ki.nurlesen", nurlesen_neu(neu, e["nurlesen"]), [])
        setze("ki.ordner", neu, [])
    elif a:
        raise Nein("So geht es: rastona ki ordner, rastona ki ordner dazu PFAD, rastona ki ordner weg PFAD, rastona ki ordner nurlesen PFAD, rastona ki ordner schreiben PFAD")
    else:
        print("\n".join(o + ("  (nur ansehen)" if nur_lesen(e["nurlesen"], o) else "") for o in da) or "Kein Ordner ist freigegeben.")
    return 0


def setze_grenze(a):
    """rastona ki grenze: höchste Stufe für alle Konten oder eines. Ändern kann sie nur die Verwaltung des Rechners."""
    if not a:
        g = grenze()
        print(STUFEN[g] if g != "aus" else "Die KI ist auf diesem Rechner nicht erlaubt.")
        return 0
    if len(a) > 2 or a[0] not in STUFEN:
        raise Nein("So geht es: sudo rastona ki grenze STUFE [KONTO]. Stufen: " + ", ".join(STUFEN))
    if len(a) == 2:
        try:
            pwd.getpwnam(a[1])
        except KeyError:
            raise Nein(f"Dieses Konto gibt es nicht: {a[1]}") from None
    if os.geteuid():
        raise Nein("Das darf nur die Verwaltung des Rechners: sudo rastona ki grenze " + shlex.join(a))
    try:
        d = json.loads(GRENZE.read_text("utf-8"))
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError, RecursionError):
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("konten", {}), dict):    # neu geschrieben gälte für die anderen Konten plötzlich keine Grenze mehr
        raise Nein(f"Die Datei {GRENZE} ist beschädigt. Solange bleibt die KI für alle aus. Sieh sie an und verbessere sie, oder entferne sie und leg die Grenzen neu fest.")
    if len(a) == 2:
        d["konten"] = {**d.get("konten", {}), a[1]: a[0]}
    else:
        d["alle"] = a[0]
    GRENZE.parent.mkdir(mode=0o755, exist_ok=True)
    neu = GRENZE.with_suffix(".neu")
    neu.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8")
    neu.chmod(0o644)
    os.replace(neu, GRENZE)
    print("Gespeichert. Laufende Helfer über der Grenze enden sofort.")
    return 0


def mitschnitt(a):
    """rastona ki mitschnitt: Liste oder Wiedergabe."""
    da = mitschnitte()
    if not a:
        print("\n".join(f"{i:>3}  {m['name']}" for i, m in enumerate(da, 1)) or "Es gibt noch keinen Mitschnitt. Er entsteht mit: rastona einstellen ki.protokoll=alles")
        return 0
    m = next((m for i, m in enumerate(da, 1) if a[0] in (str(i), m["name"])), None)
    if m is None or a[1:] not in ([], ["schnell"]):
        raise Nein("Diesen Mitschnitt gibt es nicht. „rastona ki mitschnitt“ zeigt alle.")
    with contextlib.suppress(KeyboardInterrupt):
        spiele_ab(m["datei"], bool(a[1:]))
    if os.isatty(0) and os.environ.get("RASTONA_KI_WARTE"):
        input("Eingabe drücken, um das Fenster zu schließen. ")
    return 0


def main(a):
    try:
        if not a:
            return starte()
        if a == ["still"]:
            print(frage_still(sys.stdin.read(), zu=os.environ.pop("RASTONA_KI_ZU", "")[:300], bild=os.environ.pop("RASTONA_KI_BILD", "")))
            return 0
        if a == ["auftrag"]:        # Sprachsteuerung: Die Aufgabe steht im Laufordner oder auf der Eingabe
            d = laufordner() / "auftrag.txt"
            text = sys.stdin.read(4000) if not os.isatty(0) else d.read_text("utf-8")[:4000] if d.is_file() and not d.is_symlink() else ""
            d.unlink(missing_ok=True)
            if not text.strip():
                raise Nein("Es gibt keinen Auftrag.")
            return starte(auftrag=text.strip())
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
            if gilt(a[-1]) != a[-1]:
                raise Nein(f"Auf diesem Rechner ist für die KI höchstens erlaubt: {STUFEN[grenze()]}. Festgelegt hat das die Verwaltung.")
            try:
                setze("ki.stufe", a[-1], "aus")
            except OSError as f:
                raise Nein(f"Die Freigabestufe ließ sich nicht speichern ({f.strerror})." + (" Laufende Helfer sind beendet, aber die KI ist nach der nächsten Anmeldung wieder an." if a[-1] == "aus" else "")) from None
            finally:
                if a[-1] == "aus":
                    notaus()        # was dazwischen noch gestartet ist
            return 0
        if a[0] == "frage":
            from . import kifrage
            return kifrage.main(a[1:])
        if a[0] == "ordner":
            return ordner(a[1:])
        if a[0] == "grenze":
            return setze_grenze(a[1:])
        if a[0] == "mitschnitt":
            return mitschnitt(a[1:])
        if a in (["protokoll"], ["protokoll", "wichtig"]):
            print("\n".join(f"{z['zeit']}  {z['text']}" for z in reversed(protokollzeilen(wichtig=len(a) > 1))) or "Im Protokoll steht noch nichts.")
            return 0
        if a[0] in ("helfer", "einrichten", "anmelden"):
            from . import kiholen
            return kiholen.main(a)
    except Nein as f:
        print(f, file=sys.stderr)
        if not a and os.isatty(0) and os.environ.get("RASTONA_KI_WARTE"):
            input("\nEingabe drücken, um das Fenster zu schließen. ")
        return 1
    print(__doc__)
    return 1
