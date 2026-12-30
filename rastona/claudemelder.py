"""Neues von Claude Code auf diesem Rechner. Braucht nur die Standardbibliothek und lädt nichts von Rastona, damit es schnell startet.

Claude Code ruft diese Datei bei jedem Ereignis auf, sobald sie als Hook in seinen Einstellungen steht (https://code.claude.com/docs/en/hooks).
Sie legt je Ereignis einen Zettel in einen Ordner, das Widget „Neues von Claude“ liest ihn. Fehlt der Ordner, gibt es kein Widget, und nichts wird geschrieben.
Als Hook gibt sie nie etwas aus und endet immer mit 0: Beides könnte Claude sonst beeinflussen.
"""
import json
import os
import re
import stat
import sys
import tempfile
import time
from pathlib import Path

EREIGNISSE = ("Stop", "PermissionRequest", "Notification", "UserPromptSubmit", "SessionEnd")
WARTET = ("permission_prompt", "elicitation_dialog", "elicitation_url_dialog", "agent_needs_input")
KENNUNG = "rastona/claudemelder.py"     # daran erkennt Rastona seine eigenen Hooks
ZETTEL = re.compile(r"\d{1,20}-\d{1,10}\.json")
VIELE, GROSS, LANG = 50, 65536, 600
UNTER = (".cache", "rastona", "claude")


class Nein(Exception):
    """Der Text ist für den Menschen vor dem Bildschirm."""


# ---------------------------------------------------------------- als Hook
def ablage():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache", *UNTER[1:])


def glatt(text):
    """Ohne die Auszeichnungen von Markdown."""
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.S)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^[ \t]*(#+|[-*+]|\d+[.)]|>)\s+", "", text, flags=re.M)
    return re.sub(r"\*\*|__|`", "", text)


def kern(text):
    """(art, Text): Endet die Antwort mit einer Frage, zählt diese, samt dem Satz davor, wenn beides kurz ist; sonst der erste Absatz."""
    teile = [re.sub(r"\s+", " ", t).strip() for t in re.split(r"\n\s*\n", glatt(text))]
    teile = [t for t in teile if re.search(r"\w", t)]
    if not teile:
        return "fertig", ""
    if not teile[-1].endswith(("?", "？")):
        return "fertig", teile[0][:LANG]
    mit = " ".join(teile[-2:])      # „Soll ich sie löschen?“ sagt allein zu wenig
    return "frage", mit if len(mit) <= 160 else teile[-1][-LANG:]


def projekt(ordner):
    """Name des Projekts: der Ordner mit .git, sonst der, in dem Claude arbeitet. Leer im persönlichen Ordner."""
    o = Path(ordner or "/")
    if o == Path.home():
        return ""
    for p in (o, *o.parents):
        if p == Path.home() or p == Path("/"):
            break
        if (p / ".git").exists():
            return p.name
    return o.name


def kette():
    """Nummern der Vorgänge über diesem. Einer davon ist das Fenster, in dem Claude läuft."""
    aus, p = [], os.getppid()
    while p > 1 and len(aus) < 30:
        aus.append(p)
        try:
            p = int(Path(f"/proc/{p}/stat").read_text("utf-8", "replace").rpartition(")")[2].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return aus


def aus_hook(d):
    """Was ein Ereignis für das Widget bedeutet; None: nichts."""
    was = d.get("hook_event_name")
    aus = {"sitzung": str(d.get("session_id") or ""), "projekt": projekt(d.get("cwd")), "verlauf": str(d.get("transcript_path") or ""), "text": "", "werkzeug": ""}
    if was == "Stop":
        art, text = kern(str(d.get("last_assistant_message") or ""))
        return {**aus, "was": art, "text": text}
    if was == "PermissionRequest":
        a = d.get("tool_input") if isinstance(d.get("tool_input"), dict) else {}
        fragen = a.get("questions")
        if isinstance(fragen, list) and fragen and isinstance(fragen[0], dict):
            return {**aus, "was": "erlaubnis", "text": str(fragen[0].get("question") or "")[:LANG]}
        text = a.get("description") or a.get("command") or a.get("file_path") or a.get("url") or ""
        return {**aus, "was": "erlaubnis", "text": str(text)[:LANG], "werkzeug": str(d.get("tool_name") or "")[:80]}
    if was == "Notification" and d.get("notification_type") in WARTET:
        return {**aus, "was": "wartet"}
    if was in ("UserPromptSubmit", "SessionEnd"):
        return {**aus, "was": "weiter" if was == "UserPromptSubmit" else "ende"}
    return None


def melde(eingabe, anlegen=False):
    jetzt = time.time_ns()
    ziel = ablage()
    if anlegen:
        ziel.mkdir(parents=True, exist_ok=True, mode=0o700)
    # „claude -p“ läuft in Skripten, oft im Sekundentakt. Da wartet niemand auf eine Meldung.
    if not ziel.is_dir() or os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "sdk-cli":
        return
    z = aus_hook(json.loads(eingabe))
    if not z:
        return
    z |= {"ns": jetzt, "kette": kette()}
    neu = ziel / f".{jetzt}-{os.getpid()}"
    neu.write_text(json.dumps(z, ensure_ascii=False), "utf-8")
    neu.chmod(0o600)
    neu.rename(ziel / f"{jetzt}-{os.getpid()}.json")
    for alt in sorted(p for p in ziel.iterdir() if ZETTEL.fullmatch(p.name))[:-VIELE]:      # niemand holt sie ab
        alt.unlink(missing_ok=True)


# ---------------------------------------------------------------- für das Widget
def lies(wurzel, unter=UNTER):
    """Nimmt alle Zettel aus wurzel/unter. Einem Verweis folgt es dabei nie: In den Heimordner des Helfers schreibt eine KI."""
    offen, aus = [], []
    try:
        offen.append(os.open(wurzel, os.O_RDONLY | os.O_DIRECTORY))
        for u in unter:
            offen.append(os.open(u, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=offen[-1]))
        o = offen[-1]
        for name in sorted(n for n in os.listdir(o) if ZETTEL.fullmatch(n))[:VIELE * 4]:
            try:
                f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=o)
                try:
                    if stat.S_ISREG(os.fstat(f).st_mode):
                        z = geprueft(json.loads(os.read(f, GROSS).decode("utf-8", "replace")))
                        aus += [z] if z else []
                finally:
                    os.close(f)
            except (OSError, ValueError, RecursionError):
                pass
            try:
                os.unlink(name, dir_fd=o)
            except OSError:
                pass
    except OSError:
        pass
    finally:
        for f in offen:
            os.close(f)
    return sorted(aus, key=lambda z: z["ns"])


def geprueft(z):
    if not isinstance(z, dict) or type(z.get("ns")) is not int or not 0 < z["ns"] < 2 ** 63 or z.get("was") not in ("frage", "fertig", "erlaubnis", "wartet", "weiter", "ende"):
        return None
    texte = {k: z[k][:LANG * 2] if isinstance(z.get(k), str) else "" for k in ("sitzung", "projekt", "verlauf", "text", "werkzeug")}
    kette = z.get("kette") if isinstance(z.get("kette"), list) else []
    return {**texte, "was": z["was"], "ns": z["ns"], "kette": [n for n in kette[:30] if type(n) is int]} if texte["sitzung"] else None


# ---------------------------------------------------------------- Ein- und Ausschalten in den Einstellungen von Claude Code
def einstellungsdatei():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"


def befehl(anlegen=False):
    """Fehlt Rastona einmal, tut der Hook einfach nichts."""
    datei = "'" + str(Path(__file__).resolve()).replace("'", "'\\''") + "'"
    return f"[ ! -f {datei} ] || /usr/bin/python3 -I -S {datei}{' --anlegen' if anlegen else ''}"


def hooks(anlegen=False):
    return {e: [{"hooks": [{"type": "command", "command": befehl(anlegen), "timeout": 10, "async": True}]}] for e in EREIGNISSE}


def lade():
    try:
        text = einstellungsdatei().read_text("utf-8")
        d = json.loads(text) if text.strip() else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        d = None
    h = d.get("hooks", {}) if isinstance(d, dict) else None
    if not isinstance(h, dict) or not all(isinstance(g, list) for g in h.values()):
        raise Nein("Die Einstellungen von Claude Code sind nicht lesbar. Rastona ändert daran lieber nichts.")
    return d


def eigener(hook):
    return isinstance(hook, dict) and KENNUNG in str(hook.get("command"))


def ohne_eigene(d):
    neu = {}
    for ereignis, gruppen in d.get("hooks", {}).items():
        behalten = []
        for g in gruppen:
            if isinstance(g, dict) and isinstance(g.get("hooks"), list) and any(map(eigener, g["hooks"])):
                g = {**g, "hooks": [h for h in g["hooks"] if not eigener(h)]}
                if not g["hooks"]:
                    continue
            behalten.append(g)
        if behalten or not gruppen:
            neu[ereignis] = behalten
    aus = {k: v for k, v in d.items() if k != "hooks"}
    return {**aus, "hooks": neu} if neu else aus


def an():
    try:
        d = lade()
    except Nein:
        return False
    return d.get("disableAllHooks") is not True and all(
        any(eigener(h) for g in d.get("hooks", {}).get(e, []) if isinstance(g, dict) for h in g.get("hooks") or []) for e in EREIGNISSE)


def schalte(ein):
    """Trägt die Hooks ein oder nimmt genau sie wieder heraus. Alles andere bleibt, und vom ersten Stand liegt eine Kopie daneben."""
    alt = lade()
    if ein and alt.get("disableAllHooks") is True:
        raise Nein("In Claude Code sind alle Hooks ausgeschaltet („disableAllHooks“). Ohne sie kann Claude nicht Bescheid sagen.")
    neu = ohne_eigene(alt)
    if ein:
        h = neu.get("hooks", {})
        neu = {**neu, "hooks": {**h, **{e: h.get(e, []) + g for e, g in hooks().items()}}}
    if neu == alt:
        return
    datei = Path(os.path.realpath(einstellungsdatei()))     # manche verwalten sie an einem anderen Ort und verweisen nur darauf
    try:
        datei.parent.mkdir(parents=True, exist_ok=True)
        recht = 0o600
        if datei.exists():
            recht = stat.S_IMODE(datei.stat().st_mode)
            kopie = datei.with_name("settings.vor-rastona.json")
            if not kopie.exists():
                kopie.write_bytes(datei.read_bytes())
                kopie.chmod(recht)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=datei.parent, delete=False) as t:
            json.dump(neu, t, ensure_ascii=False, indent=2)
            t.write("\n")
        os.chmod(t.name, recht)
        os.replace(t.name, datei)
    except OSError as e:
        raise Nein(f"Das Speichern hat nicht geklappt: {e.strerror}") from e


if __name__ == "__main__":
    try:
        melde(sys.stdin.read(), "--anlegen" in sys.argv)
    except Exception:       # noqa: BLE001  Claude soll davon nie etwas merken.
        pass
    sys.exit(0)
