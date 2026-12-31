"""Alles, was sich Rastona merkt: eine JSON-Datei unter ~/.config/rastona."""
import contextlib
import fcntl
import functools
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

from . import regeln, skins, tasten, vonkniff
from .sichtbar import sichtbar

VORGABEN = {
    "skin": "lichtkante",
    "anpassungen": {},      # Skin -> {Option: Wert}
    "eigenesBild": "",      # Hintergrundbild, wenn "Mein eigenes Bild behalten" gewählt ist
    "erweitert": False,     # nur noch für alte Dateien; heute system["rastona.erweitert"]
    "tippsAn": True,
    "gelernt": [],
    "leiste": None,         # angeheftete Programme (Kennungen der .desktop-Dateien); None: noch nie festgelegt
    "kacheln": None,
    "schublade": "",        # Programm, das Win+^ öffnet
    "rundgang": "",         # rundgang.py: offen, bis ihn jemand beendet; leer, wer Rastona schon vorher hatte
    "anfang": {"fertig": [], "kapitel": "", "seite": 0, "gross": False, "start": False, "gelesen": []},     # „Erste Schritte“: geschaffte Kapitel, letzter Ort, große Schrift, nach dem Anmelden zeigen, gelesene Anleitungen
    "dateien": False,       # „Dateien“ ist einmal als Programm für Ordner eingetragen worden
    "terminal": False,      # dasselbe für „Terminal“
    "mitgenommen": False,   # Die angehefteten Programme der bisherigen Oberfläche sind schon in der Leiste (mitnehmen.py)
    "lichtfrage": False,    # Der Hinweis auf eine Tastatur, die mit Rastona leuchten kann, kam schon (leuchttasten.py)
    "tasten": {},           # eigene Belegung, soweit sie von tasten.VORGABE abweicht
    "regeln": [],           # Fensterregeln (regeln.py)
    "automatik": [],        # Wenn etwas passiert, tut Rastona etwas (regeln.py)
    "system": {},           # Systemeinstellungen, soweit sie von der Vorgabe abweichen (daten/system.json)
    "bildschirme": {},      # lagen: Anordnung je Zusammenstellung, dazu farben, werte, eigene, profile, namen
}
# Was außer den Einstellungen aus daten/system.json unter "system" steht und kein einfacher Wert ist
SYSTEMLISTEN = ("meldung.stumm", "handy.stumm", "tastatur.mehr", "autostart.aus", "autostart.dazu", "ki.programme", "spiel.programme", "ki.ordner", "ki.nurlesen")
# Grenzen für die KI: Eine geladene Datei oder ein Profil ändert sie nie, sonst ließe sich damit unbemerkt etwas lockern.
KIGRENZEN = ("ki.ordner", "ki.programme", "ki.nurlesen", "ki.netz", "ki.adressen", "ki.gesperrt", "ki.zeit", "ki.abmelden", "ki.sehen", "ki.handeln", "ki.verwaltung", "ki.schluessel", "ki.protokoll")
# Wer das ändert, kann den Verkehr mitlesen, die Sperre abschalten, etwas mitstarten oder den KI-Helfer austauschen: Rastona zeigt es vor dem Laden.
SCHUTZ = ("proxy.art", "proxy.url", "proxy.rechner", "proxy.ohne", "sperre.nach", "hilfe.ohnesperre", "autostart.dazu", "autostart.aus", "ki.helfer", "film.geraet")
SCHUTZNAMEN = {"autostart.dazu": "Startet beim Anmelden mit", "autostart.aus": "Startet beim Anmelden nicht mehr"}
AUSFUEHREN = ("befehl:", "start:datei:", "start:webseite:")
SYSTEMTEXTE = ("terminal", "sprache", "rastona.sprache", "formate", "tastatur.belegung")
LAGE = {"name": str, "an": bool, "haupt": bool, "x": (int, float), "y": (int, float), "modus": str, "rate": (int, float), "drehung": str, "spiegel": str,
        "groesse": (int, float), "gleich": bool}


def ordner():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona"


def sichere(datei, daten):
    """Schreibt erst daneben und tauscht dann aus, damit nie eine halbe Datei liegen bleibt. Nur der Mensch selbst darf sie lesen."""
    datei.parent.mkdir(parents=True, exist_ok=True)
    t = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=datei.parent, delete=False)
    try:
        with t:
            json.dump(daten, t, ensure_ascii=False, indent=1)
        os.replace(t.name, datei)
    except BaseException:       # etwa volle Platte: keine Reste liegen lassen
        Path(t.name).unlink(missing_ok=True)
        raise


def ist_text(v):
    """Ein Text, der sich auch als Dateiname und in UTF-8 schreiben lässt."""
    return isinstance(v, str) and "\0" not in v and not re.search("[\ud800-\udfff]", v)


def ist_zahl(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e6


def texte(v):
    return [t for t in v if ist_text(t)] if isinstance(v, list) else []


def buch(v, form):
    """Ein Verzeichnis {Text: Wert}, ohne die Einträge, für die form() nichts liefert."""
    return {k: w for k, w in ((k, form(w)) for k, w in v.items() if ist_text(k)) if w is not None} if isinstance(v, dict) else {}


def lage(v):
    def passt(g):
        return isinstance(g, dict) and "name" in g and all(ist_zahl(w) if LAGE[k] == (int, float) else ist_text(w) if LAGE[k] is str else isinstance(w, bool) for k, w in g.items() if k in LAGE)
    return [{k: w for k, w in g.items() if k in LAGE} for g in v] if isinstance(v, list) and v and all(map(passt, v)) else None


def gueltig(gelesen):
    """Die Vorgaben, ergänzt um alles Brauchbare aus einer gelesenen Datei. Eine von Hand veränderte Datei darf die Anmeldung nie verhindern."""
    aus = json.loads(json.dumps(VORGABEN))
    gelesen = vonkniff.uebersetze(gelesen) if isinstance(gelesen, dict) else {}
    for k, vor in VORGABEN.items():
        v = gelesen.get(k, vor)
        if isinstance(vor, bool):
            aus[k] = v if isinstance(v, bool) else vor
        elif isinstance(vor, str):
            aus[k] = v if ist_text(v) else vor
    aus["gelernt"] = texte(gelesen.get("gelernt"))
    for k in ("leiste", "kacheln"):
        if isinstance(gelesen.get(k), list):
            aus[k] = texte(gelesen[k])
    a = gelesen.get("anfang") if isinstance(gelesen.get("anfang"), dict) else {}
    aus["anfang"] = {"fertig": texte(a.get("fertig")), "kapitel": a["kapitel"] if ist_text(a.get("kapitel")) else "",
                     "seite": a["seite"] if type(a.get("seite")) is int and 0 <= a["seite"] < 1000 else 0, "gross": a.get("gross") is True,
                     "start": a.get("start") is True, "gelesen": texte(a.get("gelesen"))}
    alle = skins.lade_skins()

    def option(k, v):
        try:
            return skins.pruefe(k, v, alle)
        except ValueError as f:
            print("rastona:", f, file=sys.stderr)
    aus["anpassungen"] = buch(gelesen.get("anpassungen"), lambda w: {k: x for k, x in ((k, option(k, v)) for k, v in w.items()) if x is not None} if isinstance(w, dict) else None)
    aus["tasten"] = buch(gelesen.get("tasten"), lambda w: w if ist_text(w) else None)
    aus["regeln"] = regeln.gueltige(gelesen.get("regeln"), regeln.regel)
    aus["automatik"] = regeln.gueltige(gelesen.get("automatik"), regeln.automatik)
    system = gelesen.get("system") if isinstance(gelesen.get("system"), dict) else {}
    for k, v in system.items():     # die Einstellungen aus system.json prüft regelung.gueltige() noch genauer
        if k == "ki.ordner" and isinstance(v, str):     # bis 0.37 nur einer, als Text
            v = [v] if v else []
        if k == "ki.knopf" and isinstance(v, bool):     # bis 0.47 nur ein Schalter
            v = "immer" if v else "an"
        if k in SYSTEMLISTEN:
            if isinstance(v, list):
                aus["system"][k] = texte(v)
        elif ist_text(v) or k not in SYSTEMTEXTE and (isinstance(v, bool) or ist_zahl(v)):
            aus["system"][k] = v
    schirme = gelesen.get("bildschirme") if isinstance(gelesen.get("bildschirme"), dict) else {}
    formen = {"lagen": lage, "farben": lambda w: buch(w, lambda z: int(z) if ist_zahl(z) and 0 <= z <= 400 else None),
              "werte": lambda w: buch(w, lambda t: t if ist_text(t) else None),
              "namen": lambda w: {"fuer": w["fuer"], "lage": l} if isinstance(w, dict) and ist_text(w.get("fuer")) and (l := lage(w.get("lage"))) else None, "profile": lambda t: t if ist_text(t) else None}
    aus["bildschirme"] = {k: b for k, b in ((k, buch(schirme.get(k), f)) for k, f in formen.items()) if b}
    eigene = [e for e in schirme.get("eigene", []) if isinstance(e, list) and len(e) == 4 and ist_text(e[0]) and all(type(z) is int for z in e[1:])] if isinstance(schirme.get("eigene"), list) else []
    if eigene:
        aus["bildschirme"]["eigene"] = eigene
    return aus


@functools.lru_cache(None)
def katalog():
    """{Kennung: (Seite, Option)} aller Systemeinstellungen, für ihre Namen"""
    return {o["id"]: (s["name"], o) for s in json.loads((Path(__file__).resolve().parent / "daten/system.json").read_text("utf-8")) for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o}


def fuehrt_aus(a):
    """Startet diese Aktion etwas, das die Person nicht kennen muss: einen Befehl, eine Datei oder eine Webseite?"""
    return isinstance(a, str) and a.startswith(AUSFUEHREN)


def befehle(daten):
    """Alles, was mit diesen Einstellungen einmal laufen würde: [(wann, Befehl)]"""
    namen = katalog()
    stellen = [(" + ".join(tasten.zeige(k)), a) for k, a in tasten.gueltige(daten["tasten"]).items()]
    stellen += [(regeln.EREIGNISSE[a["wann"]], a["was"]) for a in daten["automatik"]]
    # Nicht nach dem Namen der Einstellung fragen, sondern nach ihrem Wert: Sonst fehlte hier jede neue Einstellung, die Befehle annimmt.
    stellen += [(f"{namen[k][0]}, {namen[k][1]['name']}" if k in namen else k, a) for k, a in daten["system"].items()]
    stellen += [("KI-Helfer", "befehl:" + daten["system"]["ki.befehl"])] if isinstance(daten["system"].get("ki.befehl"), str) else []
    return [(wo, a.removeprefix("befehl:").removeprefix("start:")) for wo, a in stellen if fuehrt_aus(a)]


def vorgabe(k):
    return [] if k in SYSTEMLISTEN else katalog()[k][1]["vor"] if k in katalog() else None


def in_worten(k, wert):
    """Ein Wert, wie ihn die Einstellungen zeigen"""
    o = katalog().get(k, ("", {}))[1]
    if isinstance(wert, list):
        return ", ".join(wert) or "nichts"
    if isinstance(wert, bool):
        return "An" if wert else "Aus"
    if o.get("art") == "minuten":
        return f"{wert:g} Minuten" if isinstance(wert, (int, float)) and wert else "Nie"
    if isinstance(o.get("werte"), list):
        return next((n for w, n in o["werte"] if w == wert), str(wert))
    return str(wert) if wert not in ("", None) else "nichts"


def schutzwerte(neu, alt):
    """Einstellungen, die den Rechner schützen und in „neu“ anders sind als in „alt“: [(Kennung, Name, was sich ändert)]"""
    namen, aus = katalog(), []
    for k in SCHUTZ:
        n, a = neu["system"].get(k, vorgabe(k)), alt["system"].get(k, vorgabe(k))
        if n != a:
            name = SCHUTZNAMEN[k] if k in SCHUTZNAMEN else f"{namen[k][0]}, {namen[k][1]['name']}"
            aus.append((k, name, f"neu: {in_worten(k, n)}, bisher: {in_worten(k, a)}"))
    return aus


def heikles(neu, alt):
    """Was die Person sehen muss, bevor eine fremde Datei gilt: neue Befehle und geänderter Schutz. [(wo, was)], in lesbarer Form"""
    da = set(befehle(alt))
    return [(sichtbar(wo), sichtbar(was)) for wo, was in [z for z in befehle(neu) if z not in da] + [z[1:] for z in schutzwerte(neu, alt)]]


def ohne_heikles(neu, alt):
    """„neu“ ohne alles, was heikles() nennt. An diesen Stellen bleibt der bisherige Stand."""
    aus = kopie(neu)
    for k, a in list(aus["tasten"].items()):
        if fuehrt_aus(a) and alt["tasten"].get(k) != a:
            del aus["tasten"][k]
            if k in alt["tasten"]:
                aus["tasten"][k] = alt["tasten"][k]
    aus["automatik"] = [a for a in aus["automatik"] if not fuehrt_aus(a["was"]) or any((a["wann"], a["was"]) == (b["wann"], b["was"]) for b in alt["automatik"])]
    weg = [k for k, a in aus["system"].items() if (fuehrt_aus(a) or k == "ki.befehl") and alt["system"].get(k) != a] + [k for k, *_ in schutzwerte(neu, alt)]
    for k in weg:
        aus["system"].pop(k, None)
        if k in alt["system"]:
            aus["system"][k] = kopie(alt["system"][k])
    return aus


def lies_sicherung(datei):
    """Liest eine gesicherte Datei, ohne etwas zu ändern."""
    try:
        gelesen = json.loads(Path(datei).read_text("utf-8"))
    except RecursionError:
        gelesen = None
    if not isinstance(gelesen, dict) or not set(gelesen) & {"skin", "system", "anpassungen"}:
        raise ValueError("In dieser Datei stehen keine Einstellungen von Rastona.")
    aus = gueltig(gelesen)
    aus["system"].pop("ki.stufe", None)       # was die KI darf, entscheidet nur die Person selbst, keine Datei
    return aus


def lege_beiseite(datei):
    """Benennt eine unbrauchbare Datei um, ohne eine frühere zu überschreiben. Gibt den neuen Ort zurück."""
    ziel = next(z for z in (datei.with_name(f"{datei.stem}.defekt{n}") for n in ["", *(f"-{i}" for i in range(2, 1000))]) if not z.exists())
    try:
        datei.replace(ziel)
        return ziel
    except OSError:
        return None


@contextlib.contextmanager
def allein(ordner):
    """Oberfläche, Terminal und „Dateien“ schreiben dieselbe Datei; hier kommt immer nur einer dran."""
    ordner.mkdir(parents=True, exist_ok=True)
    fd = os.open(ordner, os.O_RDONLY)
    try:
        with contextlib.suppress(OSError):      # manche Netzlaufwerke können das nicht
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def fuehre_zusammen(eigen, basis, fremd):
    """Übernimmt in „eigen“, was andere seit „basis“ geändert haben. Hat man selbst dieselbe Stelle geändert, gilt die eigene Fassung."""
    fehlt = object()
    for k in {*eigen, *basis, *fremd}:
        e, b, f = eigen.get(k, fehlt), basis.get(k, fehlt), fremd.get(k, fehlt)
        if isinstance(e, dict) and isinstance(f, dict):
            fuehre_zusammen(e, b if isinstance(b, dict) else {}, f)
        elif e is b or e == b:
            if f is fehlt:
                eigen.pop(k, None)
            else:
                eigen[k] = f


def kopie(daten):
    return json.loads(json.dumps(daten))


class Einstellungen(dict):
    def __init__(self, datei=None):
        self.datei = Path(datei) if datei else ordner() / "einstellungen.json"
        gelesen = {}
        try:
            gelesen = json.loads(self.datei.read_text("utf-8"))
            if not isinstance(gelesen, dict):
                raise ValueError("kein Verzeichnis")
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError) as e:
            print(f"rastona: {self.datei} ist nicht lesbar, es gelten die Vorgaben: {e}", file=sys.stderr)
            lege_beiseite(self.datei)
            gelesen = {}
        super().__init__(gueltig(gelesen))
        self.basis = kopie(self)        # zuletzt gelesener oder geschriebener Stand

    def speichern(self):
        """Schreibt die eigenen Änderungen. Was andere inzwischen geändert haben, bleibt erhalten und gilt danach auch hier."""
        with allein(self.datei.parent):
            try:
                gelesen = json.loads(self.datei.read_text("utf-8"))
            except (OSError, ValueError, RecursionError):
                gelesen = None
            if isinstance(gelesen, dict):
                fuehre_zusammen(self, self.basis, gueltig(gelesen))
            sichere(self.datei, self)
        self.basis = kopie(self)

    def uebernimm(self, neu, grenzen=False):
        """Ersetzt alles durch einen geprüften Stand. Der bisherige liegt danach daneben. grenzen: auch die Grenzen für die KI übernehmen."""
        if not grenzen:
            neu = kopie(neu)
            neu["system"] = {k: w for k, w in neu["system"].items() if k not in KIGRENZEN} | {k: w for k, w in self["system"].items() if k in KIGRENZEN}
        sichere(self.datei.with_name("einstellungen.vorher.json"), self)
        self.clear()
        self.update(kopie(neu))
        with allein(self.datei.parent):
            sichere(self.datei, self)
        self.basis = kopie(self)

    def lade_sicherung(self, datei):
        self.uebernimm(lies_sicherung(datei))
