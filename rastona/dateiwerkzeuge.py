"""Werkzeuge von „Dateien“, die ohne Fenster auskommen: Suchausdrücke, Umbenennen nach Muster, Doppelte, Vergleich, Prüfsummen, Rechte."""
import fnmatch
import functools
import hashlib
import os
import re
import shutil
import stat
import time
from datetime import datetime, timedelta

from .programme import einfach

ARTEN = {"bild": "bild", "foto": "bild", "film": "film", "video": "film", "musik": "musik", "ton": "musik", "pdf": "pdf", "text": "text", "dokument": "dokument", "tabelle": "tabelle",
         "folien": "folien", "praesentation": "folien", "archiv": "archiv", "zip": "archiv", "code": "code", "programm": "programm", "schrift": "schrift", "ordner": "ordner"}
EINHEITEN = {"": 1, "b": 1, "k": 1e3, "kb": 1e3, "m": 1e6, "mb": 1e6, "g": 1e9, "gb": 1e9, "t": 1e12, "tb": 1e12}
SPANNEN = {"t": 1, "tag": 1, "tage": 1, "w": 7, "woche": 7, "wochen": 7, "m": 30, "monat": 30, "monate": 30, "j": 365, "jahr": 365, "jahre": 365}

# Dieselben Wörter in der Sprache der Oberfläche, wenn sie übersetzt ist: „picture=bild since=seit“. Die deutschen gelten immer.
FREMD = "ganz=ganz"
FREMD = {einfach(f): d for f, _, d in (p.partition("=") for p in FREMD.split()) if d}


def zeitpunkt(text, jetzt=None):
    """„7t“, „heute“, „gestern“, „2 wochen“, „2025“, „12.2025“, „24.12.2025“ oder „2025-12-24“ -> Sekunden; None, wenn es kein Datum ist."""
    jetzt = jetzt or datetime.now()
    heute = jetzt.replace(hour=0, minute=0, second=0, microsecond=0)
    text = einfach(text)
    text = FREMD.get(text, text)
    if text in ("heute", "gestern"):
        return (heute - timedelta(days=text == "gestern")).timestamp()
    if (m := re.fullmatch(r"(\d*)\s*([^\W\d_]+)", text)) and (m[2] in SPANNEN or FREMD.get(m[2]) in SPANNEN):
        return (jetzt - timedelta(days=int(m[1] or 1) * SPANNEN[m[2] if m[2] in SPANNEN else FREMD[m[2]]])).timestamp() if len(m[1]) < 5 else None
    for form in ("%Y", "%m.%Y", "%m/%Y", "%d.%m.%Y", "%Y-%m", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, form).timestamp()
        except (ValueError, OverflowError):
            pass
    return None


class Suche:
    """Ein Suchausdruck. Wörter müssen im Namen vorkommen; dazu gibt es *.jpg, typ:, endung:, größe:, seit:, vor:, inhalt: und re:"""

    def __init__(self, text):
        self.worte, self.muster, self.regeln, self.inhalt, self.fehler = [], [], [], "", ""
        teile = [(m[1] or "", m[2] if m[2] is not None else m[3]) for m in re.finditer(r'(\w+:)?(?:"([^"]*)"?|(\S+))', text)]
        for schluessel, wert in teile:
            k = einfach(schluessel)
            k = FREMD.get(k[:-1], k[:-1]) + ":" if k else k
            if k == "re:":
                try:
                    self.muster.append(re.compile(wert, re.I).search)
                except re.error:
                    self.fehler = "Dieses Muster ist unvollständig."
            elif k in ("typ:", "art:"):
                g = ARTEN.get(einfach(wert)) or ARTEN.get(FREMD.get(einfach(wert)))
                self.regeln.append(lambda z, g=g: z["gruppe"] == g)
            elif k in ("endung:", "ext:"):
                self.regeln.append(lambda z, e=tuple("." + x.strip(".").lower() for x in wert.split(",") if x): not z["ordner"] and z["name"].lower().endswith(e))
            elif k in ("große:", "grosse:", "size:") and (m := re.fullmatch(r"([<>]?)=?([\d.,]+)([a-z]*)", wert.lower())) and m[3] in EINHEITEN and re.fullmatch(r"\d+([.,]\d+)?", m[2]):
                n = float(m[2].replace(",", ".")) * EINHEITEN[m[3]]
                self.regeln.append((lambda z, n=n: not z["ordner"] and z["byte"] < n) if m[1] == "<" else lambda z, n=n: not z["ordner"] and z["byte"] >= n)
            elif k in ("seit:", "vor:") and (t := zeitpunkt(wert)) is not None:
                self.regeln.append((lambda z, t=t: z["sek"] >= t) if k == "seit:" else lambda z, t=t: z["sek"] < t)
            elif k == "inhalt:":
                self.inhalt = wert
            elif "*" in wert or "?" in wert:
                self.muster.append(re.compile(fnmatch.translate(einfach(schluessel + wert))).match)
            elif schluessel + wert:
                self.worte.append(einfach(schluessel + wert))
        self.leer = not (self.worte or self.muster or self.regeln or self.inhalt)

    def name(self, name):
        n = einfach(name)
        return not self.fehler and all(w in n for w in self.worte) and all(m(n) for m in self.muster)

    def zeile(self, z):
        return self.name(z["name"]) and all(r(z) for r in self.regeln)

    def neben(self, z):
        """Passt alles außer den Wörtern? Für Bilder, auf denen die Wörter stehen."""
        return not self.fehler and all(m(einfach(z["name"])) for m in self.muster) and all(r(z) for r in self.regeln)

    def text(self, pfad, grenze=20_000_000):
        """Steht das gesuchte Wort in der Datei? Sehr große und binäre Dateien bleiben außen vor."""
        if not self.inhalt:
            return True
        try:
            if not stat.S_ISREG(os.lstat(pfad).st_mode) or os.path.getsize(pfad) > grenze:
                return False
            with open(pfad, "rb") as d:
                roh = d.read()
        except OSError:
            return False
        return b"\0" not in roh[:4096] and einfach(self.inhalt) in einfach(roh.decode("utf-8", "replace"))


# ---------------------------------------------------------------- Umbenennen nach Muster
def neue_namen(eintraege, o):
    """eintraege: [(Stamm, Endung, Sekunden, Ordnername)]. Gibt [(neuer Name)] oder einen Satz mit dem Fehler zurück."""
    suche = o.get("suchen", "")
    if suche:
        try:
            muster = re.compile(suche if o.get("regex") else re.escape(suche), 0 if o.get("genau") else re.I)
            ersatz = o.get("ersetzen", "") if o.get("regex") else o.get("ersetzen", "").replace("\\", r"\\")
            muster.sub(ersatz, "")
        except (re.error, IndexError) as e:
            return f"Das Muster stimmt nicht: {e}"
    form = o.get("form") or "{name}"
    ab, schritt = int(o.get("ab", 1)), int(o.get("schritt", 1))
    stellen = int(o.get("stellen", 0)) or len(str(ab + schritt * (len(eintraege) - 1)))
    aus = []
    for k, (stamm, endung, sek, ordner) in enumerate(eintraege):
        if suche:
            try:
                stamm = muster.sub(ersatz, stamm)
            except (re.error, IndexError) as e:
                return f"Das Muster stimmt nicht: {e}"
        d = datetime.fromtimestamp(sek)
        werte = {"name": stamm, "nr": f"{ab + k * schritt:0{stellen}}", "datum": f"{d:%Y-%m-%d}", "zeit": f"{d:%H-%M}", "ordner": ordner}
        n = re.sub(r"\{(\w+)\}", lambda m: str(werte.get(m[1], m[0])), form)
        gross = o.get("gross", "")
        n = n.lower() if gross == "klein" else n.upper() if gross == "gross" else n[:1].upper() + n[1:].lower() if gross == "satz" else n
        aus.append(n.strip() + (endung.lower() if o.get("endungklein") else endung))
    return aus


# ---------------------------------------------------------------- Doppelte, Vergleich, Größe
def _summe(pfad, grenze=None):
    h = hashlib.sha256()
    with open(pfad, "rb") as d:
        while block := d.read(min(1 << 20, grenze or 1 << 20)):
            h.update(block)
            if grenze:
                break
    return h.digest()


def doppelte(pfad, weiter=lambda: True, versteckte=False):
    """Gruppen inhaltsgleicher Dateien, die älteste zuerst. Leere Dateien und feste Verweise auf dieselbe Datei zählen nicht."""
    nach = {}
    geraet = os.stat(pfad).st_dev
    for wo, ordner, dateien in os.walk(pfad):
        if not weiter():
            return []
        ordner[:] = [o for o in ordner if (versteckte or o[0] != ".") and os.lstat(os.path.join(wo, o)).st_dev == geraet]
        for n in dateien:
            if versteckte or n[0] != ".":
                p = os.path.join(wo, n)
                try:
                    s = os.lstat(p)
                except OSError:
                    continue
                if stat.S_ISREG(s.st_mode) and s.st_size:
                    nach.setdefault(s.st_size, {}).setdefault(s.st_ino, (s.st_mtime, p))
    gruppen = [list(g.values()) for g in nach.values() if len(g) > 1]
    for grenze in (65536, None):
        neu = []
        for g in gruppen:
            gleich = {}
            for t, p in g:
                if not weiter():
                    return []
                try:
                    gleich.setdefault(_summe(p, grenze), []).append((t, p))
                except OSError:
                    continue
            neu += [x for x in gleich.values() if len(x) > 1]
        gruppen = neu
    return sorted(([p for _, p in sorted(g)] for g in gruppen), key=lambda g: -os.path.getsize(g[0]) * (len(g) - 1))


def unterschiede(a, b):
    """Namen in Ordner a, die in b fehlen, dort älter sind oder bei gleichem Datum eine andere Größe haben."""
    def lies(o):
        return {e.name: e for e in os.scandir(o)}
    dort, aus = lies(b), []
    for n, e in lies(a).items():
        if n not in dort:
            aus.append(n)
        elif e.is_file() and dort[n].is_file():
            s, t = e.stat(), dort[n].stat()
            if s.st_mtime > t.st_mtime + 2 or abs(s.st_mtime - t.st_mtime) <= 2 and s.st_size != t.st_size:
                aus.append(n)
    return aus


def ordnergroesse(pfad, weiter=lambda: True, frist=60):
    n = 0
    ende = time.monotonic() + frist
    for wo, _o, dateien in os.walk(pfad):
        if not weiter() or time.monotonic() > ende:
            return None
        for d in dateien:
            try:
                n += os.lstat(os.path.join(wo, d)).st_size
            except OSError:
                pass
    return n


def pruefsummen(pfad, weiter=lambda: True):
    hs = {n: hashlib.new(n) for n in ("md5", "sha1", "sha256", "sha512")}
    with open(pfad, "rb") as d:
        while block := d.read(1 << 20):
            if not weiter():
                return None
            for h in hs.values():
                h.update(block)
    return {n: h.hexdigest() for n, h in hs.items()}


# ---------------------------------------------------------------- Rechte und Befehle
def setze_rechte(pfad, modus, rekursiv=False):
    """Bei Ordnern mit Inhalt bekommt nur, wer lesen darf, auch das Recht zum Betreten; Dateien werden dadurch nie ausführbar."""
    def ordnermodus(m):
        return m | (m & 0o444) >> 2
    if not rekursiv or os.path.islink(pfad) or not os.path.isdir(pfad):
        os.chmod(pfad, modus)
        return
    # Ordner bleiben offen, bis ihr Inhalt fertig ist; sonst sperrt etwa 600 den Weg nach unten zu.
    fertig = [pfad]
    try:
        os.chmod(pfad, ordnermodus(modus) | 0o700)
        for wo, ordner, dateien in os.walk(pfad):
            for n in ordner:
                p = os.path.join(wo, n)
                if not os.path.islink(p):
                    fertig.append(p)
                    os.chmod(p, ordnermodus(modus) | 0o700)
            for n in dateien:
                p = os.path.join(wo, n)
                if not os.path.islink(p):
                    os.chmod(p, modus & ~0o111 | os.stat(p).st_mode & 0o111)
    finally:
        for p in reversed(fertig):
            os.chmod(p, ordnermodus(modus))


ALLEIN = re.compile(r"""(?<![^\s"'])%[fFnd](?![^\s"';|&)])""")


# Programme, die einen Text als Befehl lesen, und der Schalter, hinter dem er steht. Leer: Alles hinter dem Namen ist Befehlstext.
_KURZ_C, _KURZ_E = re.compile(r"-[A-Za-z]*c|--command"), re.compile(r"-[A-Za-z]*[eEpx]|--eval|--print|--command|--execute")
LIEST = {**dict.fromkeys(("sh", "bash", "dash", "zsh", "ksh", "mksh", "fish", "busybox", "su", "runuser", "script", "flock", "python", "python3"), _KURZ_C),
         **dict.fromkeys(("perl", "ruby", "node", "xterm", "x-terminal-emulator", "xfce4-terminal", "mate-terminal", "konsole", "gnome-terminal", "lxterminal", "terminator", "tilix"), _KURZ_E),
         "php": re.compile(r"-r"), **dict.fromkeys(("eval", "ssh", "watch", "parallel", "tmux", "screen"))}
SCHALEN = ("sh", "bash", "dash", "zsh", "ksh", "mksh", "fish")
# Was diese Programme ausgeben, enthält den Namen selbst; „cat %f | sh“ dagegen liest die Datei, und das ist Absicht.
NENNEN = ("echo", "printf", "ls", "find", "realpath", "readlink", "basename", "dirname", "stat", "file", "du")
AWK = ("awk", "gawk", "mawk", "nawk")
_PLATZ = "\ue000"


def _befehlsworte(text):
    """Zerlegt einen Befehlstext grob in einzelne Befehle und diese in Worte ohne Anführungszeichen, auch in „$(…)“.

    Ein Befehl, der seine Eingabe vom vorigen bekommt („|“), beginnt mit dem Wort „|“."""
    fertig, stapel = [], [["", [], None]]        # je Ebene: offenes Anführungszeichen, Worte, angefangenes Wort

    def wort(e):
        if e[2] is not None:
            e[1].append(e[2])
            e[2] = None

    def schluss(e):
        wort(e)
        if e[1]:
            fertig.append(e[1])
        e[1] = []
    i = 0
    while i < len(text):
        c, e = text[i], stapel[-1]
        if c == "\\" and e[0] != "'":
            e[2] = (e[2] or "") + text[i + 1:i + 2]
            i += 1
        elif text[i:i + 2] == "$(" and e[0] != "'":
            stapel.append(["", [], None])
            i += 1
        elif c in "'\"" and e[0] in ("", c):
            e[0], e[2] = "" if e[0] else c, e[2] or ""
        elif e[0]:
            e[2] = (e[2] or "") + c
        elif c == "|" and text[i:i + 2] != "||" and text[i - 1:i] != "|":
            schluss(e)
            e[1] = ["|"]
            i += text[i + 1:i + 2] == "&"
        elif text[i:i + 3] == "<<<":
            wort(e)
            e[2], i = "<<<", i + 2
        elif text[i:i + 2] == "<(":         # Die Ausgabe des einen Befehls liest der andere wie eine Datei
            wort(e)
            e[1].append("<(")
            schluss(e)
            i += 1
        elif c in ";|&\n(`":
            schluss(e)
        elif c == ")":
            schluss(e)
            if len(stapel) > 1:
                stapel.pop()
        elif c in " \t":
            wort(e)
        else:
            e[2] = (e[2] or "") + c
        i += 1
    while stapel:
        schluss(stapel.pop())
    return fertig


def _awktext(worte):
    """Steht der Dateiname im Programm für awk? Von dort kommt er mit system() in eine Shell."""
    i = 0
    while i < len(worte):
        x = worte[i]
        if x in ("-F", "-v", "-f"):
            if x == "-f":
                return False
            i += 2
        elif x.startswith("-"):
            i += 1
        else:
            return _PLATZ in x
    return False


def zweimal_gelesen(vorlage, nur_allein=False):
    """Bekommt ein weiteres Programm den Dateinamen als Teil eines Befehlstextes, etwa in „sh -c 'cat %f'“? Dann könnte der Name selbst etwas starten.

    Erkannt wird, was sich dem Text ansehen lässt; Umwege über eigene Skripte oder Variablen bleiben unbemerkt."""
    aus, i = [], 0
    while i < len(vorlage):
        zwei = vorlage[i:i + 2]
        platz = len(zwei) == 2 and zwei[0] == "%" and zwei[1] in "fFnd" and (not nur_allein or ALLEIN.match(vorlage, i))
        aus.append(_PLATZ if platz else zwei if zwei == "%%" else vorlage[i])
        i += 2 if platz or zwei == "%%" else 1
    genannt = False         # Steht der Name in dem, was der nächste Befehl zu lesen bekommt?
    rohr = in_schale = False
    for w in _befehlsworte("".join(aus)):
        gelesen, w = rohr or w[:1] == ["|"], w[1:] if w[:1] == ["|"] else w
        rohr = gelesen and not w        # „… | (sh)“
        if not w or w == ["}"]:
            continue
        namen = [os.path.basename(x) for x in w]
        genannt = genannt and gelesen or any(n in NENNEN for n in namen) and any(_PLATZ in x for x in w)
        if in_schale and genannt:       # „sh <(echo %f)“
            return True
        schale = next((i for i, n in enumerate(namen) if n in SCHALEN), None)
        in_schale = schale is not None and w[-1] == "<("
        if schale is not None:
            ein = next((i for i, x in enumerate(w) if "<<<" in x), None)
            if ein is not None and any(_PLATZ in x for x in w[ein:]):
                return True
            rest = w[schale + 1:]
            if gelesen and genannt and (all(x.startswith("-") for x in rest) or any(re.fullmatch("-[a-z]*s", x) for x in rest)):
                return True
        if (a := next((i for i, n in enumerate(namen) if n in AWK), None)) is not None and _awktext(w[a + 1:]):
            return True
        reihum = [w[i + 1] for i, x in enumerate(w[:-1]) if x == "-I"] + [x[2:] for x in w if re.match("-I.", x)] + ["{}"] if {"xargs", "-exec", "-execdir", "-ok"} & {os.path.basename(x) for x in w} else []
        for i, x in enumerate(w):
            name = re.sub(r"[\d.]+$", "", os.path.basename(x)) or x
            if name not in LIEST:
                continue
            schalter, rest = LIEST[name], w[i + 1:]
            if schalter is None:
                if any(_PLATZ in y and not (name == "ssh" and rest[j - 1:j] and rest[j - 1] in ("-i", "-F", "-E", "-S")) for j, y in enumerate(rest)):
                    return True
                continue
            for j, y in enumerate(rest):
                if schalter.fullmatch(y):
                    code = next((z for z in rest[j + 1:] if not z.startswith("-")), "")
                    if _PLATZ in code or any(r and r in code for r in reihum):
                        return True
                    break
                if y.startswith("-") and _PLATZ in y and schalter.match(y):       # -c'…' und --command='…'
                    return True
    return False


def befehl(vorlage, pfade, ordner, nur_allein=False):
    """Der Aufruf für einen Befehl mit Platzhaltern: %f erste Datei, %F alle, %n Name, %d Ordner, %% Prozentzeichen.

    Dateinamen stehen nie im Text, den bash liest, sondern kommen als Argumente an ($1 Pfad, $2 Name, $3 Ordner, $4 Name am
    Wortanfang, ab $5 alle). Deshalb kann ein Name wie „$(befehl).txt“ in dieser bash nichts starten, gleich welche
    Anführungszeichen jemand um den Platzhalter setzt. Das gilt nur für diese eine bash: Reicht der Befehl den Namen als Teil
    eines Programmtextes an ein weiteres Programm (sh -c, eval, ssh …), liest dieses ihn neu. Solche Vorlagen erkennt
    zweimal_gelesen(), soweit das am Text zu sehen ist; der Aufrufer lehnt sie ab.
    nur_allein lässt „date +%F“ in Ruhe und ersetzt nur Platzhalter, die ein ganzes Wort sind.
    """
    aus, lage, i = [], [""], 0         # lage: offene Anführungszeichen, je Klammerebene eines
    while i < len(vorlage):
        c, zwei = vorlage[i], vorlage[i:i + 2]
        offen = lage[-1]
        if offen != "'" and c == "\\":
            aus.append(zwei)
            i += 2
        elif offen != "'" and zwei == "$(":
            lage.append("")
            aus.append(zwei)
            i += 2
        elif not offen and c == "(":
            lage.append("")
            aus.append(c)
            i += 1
        elif not offen and c == ")" and len(lage) > 1:
            lage.pop()
            aus.append(c)
            i += 1
        elif c in "'\"" and offen in ("", c):
            lage[-1] = "" if offen else c
            aus.append(c)
            i += 1
        elif len(zwei) == 2 and c == "%" and zwei[1] in "fFnd" and (not nur_allein or ALLEIN.match(vorlage, i)):
            anfang = not re.search(r"""[^\s"']$""", vorlage[:i])       # hier wäre „-rf“ ein Schalter, „./-rf“ ist keiner
            nr = {"f": "1", "n": "4" if anfang else "2", "d": "3", "F": "@:5"}[zwei[1]]
            wert = "${" + nr + "}"
            if not offen:
                wert = f'"{wert}"' if nr == "@:5" else f'${{{nr}:+"{wert}"}}'
            elif offen == "'":
                wert = f"'\"{wert}\"'"
            aus.append(wert)
            i += 2
        elif zwei == "%%" and not nur_allein:
            aus.append("%")
            i += 2
        else:
            aus.append(c)
            i += 1
    name = os.path.basename(pfade[0]) if pfade else ""
    return ["bash", "-c", "".join(aus), "rastona", pfade[0] if pfade else "", name, ordner, "./" + name if name[:1] == "-" else name, *pfade]


@functools.cache
def _bwrap():
    from . import ki
    return "" if ki.kasten_geht() else shutil.which("bwrap")


def git_kasten(wurzel):
    """(Vorspann, Umgebung), damit git und alles, was die Ablage starten lässt, nur lesen kann: ohne Internet, ohne die übrigen Dateien."""
    if not _bwrap():
        return [], None
    b = [_bwrap(), "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL", "--ro-bind", "/usr", "/usr"]
    for o in ("bin", "sbin", "lib", "lib32", "lib64"):
        if os.path.islink("/" + o):
            b += ["--symlink", os.readlink("/" + o), "/" + o]
        elif os.path.isdir("/" + o):
            b += ["--ro-bind", "/" + o, "/" + o]
    for p in ("/etc/gitconfig", "/etc/passwd", "/etc/alternatives", os.path.expanduser("~/.gitconfig"), os.path.expanduser("~/.config/git")):
        b += ["--ro-bind-try", p, p]
    b += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    try:        # Zweitordner einer Ablage („git worktree“): Die Daten liegen in der Ablage selbst
        with open(os.path.join(wurzel, ".git"), encoding="utf-8") as f:
            ziel = os.path.realpath(os.path.join(wurzel, f.read(5000).removeprefix("gitdir:").strip()))
        if "/.git/" in ziel:
            ablage = ziel[:ziel.index("/.git/") + 5]
            b += ["--ro-bind", ablage, ablage]
    except (OSError, ValueError):
        pass
    return [*b, "--ro-bind", wurzel, wurzel, "--"], {"HOME": os.path.expanduser("~"), "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"}


def git_wurzel(pfad):
    """Der nächste Ordner darüber mit einer Ablage von Git, ohne git selbst zu starten."""
    p = os.path.realpath(pfad)
    while not os.path.lexists(os.path.join(p, ".git")):
        if p == os.path.dirname(p):
            return ""
        p = os.path.dirname(p)
    return p
