"""Versteht gesprochene Befehle ohne KI und ohne Internet: Aus „Öffne bitte Firefox.“ wird ("oeffne", "Firefox"). Ohne Qt.

Die Sätze stehen je Sprache in daten/sprachbefehle.json. {x} steht für das, was die Person meint; davor und danach passt Wort für Wort.
Was hier nicht passt, bleibt None: Erst die Oberfläche entscheidet, ob sie danach die KI fragen darf.
"""
import difflib
import functools
import json
import re
from pathlib import Path

from .programme import einfach

DATEI = Path(__file__).resolve().parent / "daten/sprachbefehle.json"
# Reihenfolge zählt: „Drück auf Speichern“ ist ein Klick, „Drück Enter“ eine Taste.
ARTEN = ("doppelklick", "rechtsklick", "klick", "schreibe", "nummer", "taste", "oeffne", "suche")
GRUSS = {"hallo", "hey", "hi", "okay", "ok", "salut", "hola", "ciao", "hej", "merhaba", "hello"}
ZIELE = ("klick", "doppelklick", "rechtsklick")
NIE = {"fenster-abschiessen", "neustart", "netztaste", "diktieren", "sprachsteuerung", "zuhoeren"}      # nicht nach bloßem Hören


def wort(t):
    return re.sub(r"[\W_]", "", einfach(t))


def worte(text):
    """[(Wort zum Vergleichen, Wort, wie es dastand)]. Ein Bindestrich trennt wie eine Lücke, außer es entstünde nichts."""
    return [(n, t) for t in text.replace("\u00a0", " ").split() if (n := wort(t))]


def flach(text):
    return " ".join(n for n, _ in worte(text.replace("-", " ").replace("'", " ").replace("’", " ")))


@functools.lru_cache
def _alle():
    return json.loads(DATEI.read_text("utf-8"))


@functools.lru_cache
def sprache(kennung):
    """Die Sätze einer Sprache, zum Vergleichen vorbereitet."""
    d = _alle().get(kennung) or _alle()["de"]
    fest = {}
    for quelle, art in (("aktionen", "aktion"), ("eigenes", "eigenes"), ("kombis", "kombi")):
        for k, saetze in d[quelle].items():
            for s in saetze:
                fest.setdefault(flach(s), (art, k))
    muster = [(a, *(flach(t).split() for t in s.split("{x}"))) for a in ARTEN for s in d[a]]
    muster.sort(key=lambda m: (-len(m[1]) - len(m[2]), ARTEN.index(m[0])))      # „klick auf {x}“ vor „klick {x}“
    return {"wort": d["wort"], "fest": fest, "muster": muster, "mitten": {flach(f) for f in d["fuell"][:3]}, "fuell": sorted((flach(f).split() for f in d["fuell"]), key=len, reverse=True),
            "artikel": {flach(a) for a in d["artikel"]}, "tasten": {flach(k): v for k, v in d["tasten"].items()},
            "zahlen": {flach(z): i for i, z in enumerate(d["zahlen"])}}


def zerlege(text):
    """Wie worte(), aber „Mozilla-Firefox“ und „l'ordinateur“ sind je zwei."""
    return worte(re.sub(r"(?<=\w)[-'’](?=\w)", " ", text))


def ohne_fuell(w, s, hinten=True):
    weiter = True
    while weiter:
        weiter = False
        for f in s["fuell"]:
            n = len(f)
            if len(w) > n and [a for a, _ in w[:n]] == f:
                w, weiter = w[n:], True
            if hinten and len(w) > n and [a for a, _ in w[-n:]] == f:
                w, weiter = w[:-n], True
    return w


def zahl(text, kennung):
    """Eine gesprochene Zahl, als Ziffern oder als Wort; None, wenn es keine ist."""
    t = flach(text)
    if re.fullmatch(r"[0-9]{1,3}", t):
        return int(t)
    return sprache(kennung)["zahlen"].get(t)


def angesprochen(text, aufwort, kennung):
    """Was nach dem Aufrufwort kommt, oder None, wenn niemand den Rechner meint. „Computer“ allein gibt einen leeren Text."""
    w = zerlege(text)
    ruf = [n for n, _ in zerlege(aufwort)] or [n for n, _ in zerlege(sprache(kennung)["wort"])]
    w = ohne_fuell(w, sprache(kennung), hinten=False)
    if len(w) > 1 and w[0][0] in GRUSS:
        w = w[1:]
    n = len(ruf)
    if len(w) < n or difflib.SequenceMatcher(None, " ".join(a for a, _ in w[:n]), " ".join(ruf)).ratio() < .84:
        return None
    return " ".join(t for _, t in w[n:])


def verstehe(text, kennung, aktionsnamen=None, programme=()):
    """(Art, Wert) oder None. Arten: aktion, eigenes, kombi, taste, nummer, oeffne, suche, schreibe, klick, doppelklick, rechtsklick.

    aktionsnamen: {Kennung: Name}, was sich sonst noch beim Namen nennen lässt; programme: Namen, die allein schon „öffnen“ heißen."""
    s = sprache(kennung)
    ganz = ohne_fuell(zerlege(text), s, hinten=False)
    w = ohne_fuell(ganz, s)
    w = [t for t in w if t[0] not in s["mitten"] or len(w) < 3] or w       # „Öffne bitte mal Firefox“
    if not w:
        return None
    for teile in (zerlege(text), ganz, w):
        satz = " ".join(n for n, _ in teile)
        if satz in s["fest"]:
            return s["fest"][satz]
    if (z := zahl(satz, kennung)) is not None:
        return ("nummer", z)
    for art, vor, nach in s["muster"]:
        q = ganz if art == "schreibe" else w
        n = [a for a, _ in q]
        if len(n) <= len(vor) + len(nach) or n[:len(vor)] != vor or nach and n[-len(nach):] != nach:
            continue
        rest = q[len(vor):len(q) - len(nach)]
        x = " ".join(t for _, t in rest)
        if art == "schreibe":
            return (art, aus_dem_original(text, x))
        if art == "nummer":
            if (z := zahl(x, kennung)) is None:
                continue
            return (art, z)
        if art == "taste":
            k = tastenkombi(rest, s)
            if not k:
                continue
            return (art, k)
        while len(rest) > 1 and rest[0][0] in s["artikel"]:
            rest = rest[1:]
        while len(rest) > 1 and rest[-1][0] in s["artikel"]:
            rest = rest[:-1]
        x = " ".join(t for _, t in rest).strip(" .,;:!?„“”\"")
        if art in ZIELE and (z := zahl(x, kennung)) is not None:
            return (art, z)
        return (art, x)
    eng = {k.replace(" ", ""): v for k, v in s["fest"].items()}         # „Zeignummern“
    if (z := eng.get(satz.replace(" ", ""))):
        return z
    if len(w) == 1 and kennung != "en" and (z := als_englisch(satz)):
        return z
    namen = {flach(n): ("aktion", k) for k, n in (aktionsnamen or {}).items() if k not in NIE}
    if satz in namen:
        return namen[satz]
    if satz in {flach(p) for p in programme}:
        return ("oeffne", " ".join(t for _, t in w).strip(" .,;:!?"))
    if len(satz) >= 8:      # kleine Hörfehler
        aehnlich = sorted(((difflib.SequenceMatcher(None, satz, k).ratio(), k) for k in s["fest"] if abs(len(k) - len(satz)) < 4), reverse=True)[:2]
        if aehnlich and aehnlich[0][0] >= .9 and (len(aehnlich) < 2 or s["fest"][aehnlich[1][1]] == s["fest"][aehnlich[0][1]] or aehnlich[0][0] - aehnlich[1][0] > .05):
            return s["fest"][aehnlich[0][1]]
    return None


def als_englisch(wort):
    """Ein einzelnes kurzes Wort hält die Spracherkennung oft für Englisch: aus „Ja“ wird „Yeah“, aus „Zwölf“ „Twelve“."""
    if wort in ("yeah", "yep", "ya", "yah"):
        return ("eigenes", "ja")
    if (z := zahl(wort, "en")) is not None:
        return ("nummer", z)
    z = sprache("en")["fest"].get(wort)
    return z if z in (("eigenes", "ja"), ("eigenes", "nein")) else None


def aus_dem_original(text, x):
    """Derselbe Text, aber mit Satzzeichen, Bindestrichen und Zeilen, wie die Spracherkennung ihn lieferte."""
    teile = [re.escape(t) for t in x.split()]
    m = re.search(r"[\s'’-]+(?:[^\w\s]+\s+)?".join(teile) + r"\s*\Z", text.strip()) if teile else None
    return m[0].strip() if m else x


def tastenkombi(rest, s):
    """„Strg S“, „Alt F4“, „Pfeil runter“ als Kombination für kihand.Hand.taste(), leer, wenn es keine Taste ist."""
    zusatz = {"strg": "ctrl", "steuerung": "ctrl", "ctrl": "ctrl", "control": "ctrl", "alt": "alt", "umschalt": "shift", "shift": "shift", "maj": "shift"}
    n, mods = [a for a, _ in rest], []
    while len(n) > 1 and n[0] in zusatz:
        mods.append(zusatz[n.pop(0)])
        if len(n) > 1 and n[0] == "plus":
            n.pop(0)
    t = s["tasten"].get(" ".join(n)) or (n[0].upper() if len(n) == 1 and re.fullmatch(r"f([1-9]|1[0-2])", n[0]) else n[0] if mods and len(n) == 1 and re.fullmatch(r"[a-z0-9]", n[0]) else "")
    return "+".join([*mods, t]) if t else ""


def guete(gesucht, name):
    """Wie gut ein Name zu dem passt, was jemand gesagt hat: 1 genau, 0 gar nicht."""
    g, n = flach(gesucht), flach(name)
    if not g or not n:
        return 0
    if g == n:
        return 1
    if (" " + n + " ").startswith(f" {g} "):
        return .95
    if f" {g} " in f" {n} ":
        return .9
    if g.replace(" ", "") == n.replace(" ", ""):
        return .97
    r = difflib.SequenceMatcher(None, g, n).ratio()
    return r * .9 if r >= .78 else 0


def treffer(gesucht, ziele):
    """Die Ziele, die gleich gut am besten passen; ziele: [{"name": …, …}]. Mehrere heißt: nachfragen."""
    wert = [(guete(gesucht, z["name"]), i) for i, z in enumerate(ziele)]
    bestes = max((g for g, _ in wert), default=0)
    return [ziele[i] for g, i in wert if g and g >= bestes - .001]
