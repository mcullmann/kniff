"""Was gelernt ist: Kurse, Sterne, Stufen, Abzeichen und die Klasse. Ohne Qt, damit es sich ohne Bildschirm prüfen lässt.

Sterne je Kapitel: einer fürs Durchlesen, einer, wenn jede Übung gelöst statt ausgelassen ist, einer für das Quiz ohne Fehler. Nichts davon hängt von der Zeit ab, und nichts geht wieder verloren.

Lernen mehrere an einem Rechner, liegt je Schüler eine Datei im Klassenordner. Der darf auf einem Netzlaufwerk liegen, dann gilt derselbe Stand an jedem Rechner.
"""
import contextlib
import csv
import datetime
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import stat
import unicodedata
from pathlib import Path

from .einstellungen import ist_text, sichere, texte

DATEN = Path(__file__).parent / "daten"
DATEIEN = ("anfang.json", "internetkurs.json", "kikurs.json")
VORGABE = Path("/etc/rastona/schule.json")       # Damit richtet eine Verwaltung viele Rechner auf einmal ein (docs/schule.md).
TIERE = ("fuchs", "hase", "baer", "katze", "hund", "eule", "frosch", "panda", "maus", "loewe", "pinguin", "schwein")
LEER = {"fertig": [], "geloest": [], "quiz": [], "gefeiert": [], "kapitel": "", "seite": 0, "gross": False}
GRENZE = 64 * 1024      # Größer ist keine echte Datei eines Schülers.
HOECHSTENS = 400        # Schüler in einem Klassenordner
NAMENLAENGE = 24


# ---------------------------------------------------------------- Kurse
def kurse(ordner=DATEN):
    """Alle Kurse als ein Ganzes. Jedes Kapitel kennt seinen Kurs, jede Übung ihre Kennung."""
    aus = {"gruppen": [], "begriffe": [], "kurse": [], "kapitel": []}
    for name in DATEIEN:
        if not (ordner / name).exists():
            continue
        d = json.loads((ordner / name).read_text("utf-8"))
        aus["gruppen"] += [g for g in d.get("gruppen", []) if g["id"] not in {x["id"] for x in aus["gruppen"]}]
        aus["begriffe"] += d.get("begriffe", [])
        aus["kurse"].append(d["kurs"])
        aus["kapitel"] += [{**k, "kurs": d["kurs"]["id"], "seiten": mit_kennung(k)} for k in d["kapitel"]]
    return aus


def mit_kennung(kapitel):
    """Jede Übung bekommt eine Kennung aus Kapitel, Art und laufender Nummer. So bleibt sie gültig, wenn davor eine Seite dazukommt."""
    wie_oft, aus = {}, []
    for s in kapitel["seiten"]:
        if s["art"] == "uebung":
            art = "Quiz" if s.get("quiz") else s["uebung"]
            n = wie_oft[art] = wie_oft.get(art, 0) + 1
            s = {**s, "kennung": f"{kapitel['id']}/{art}{n if n > 1 else ''}"}
        aus.append(s)
    return aus


# ---------------------------------------------------------------- Sterne, Stufen, Abzeichen
def sterne(kapitel, stand):
    if kapitel["id"] not in stand["fertig"]:
        return 0
    geloest = set(stand["geloest"])
    return 1 + all(s["kennung"] in geloest for s in kapitel["seiten"] if "kennung" in s) + (kapitel["id"] in stand["quiz"])


def stufe(zahl, moeglich, stufen):
    """(Nummer, Sterne bis zur nächsten Stufe, 0 auf der letzten). Die Stufen stehen mit ihrem Anteil in abzeichen.json."""
    ab = [-(-s["ab"] * moeglich // 100) for s in stufen]
    nr = max(i for i, a in enumerate(ab) if zahl >= a)
    return nr, ab[nr + 1] - zahl if nr + 1 < len(ab) else 0


def verdient(regel, je, kurs_von):
    """Ist die Bedingung eines Abzeichens erfüllt? je: {Kapitel: Sterne}"""
    if "kapitel" in regel:
        return all(je.get(k, 0) >= regel["sterne"] for k in regel["kapitel"])
    if "kurs" in regel:
        return all(n >= regel["sterne"] for k, n in je.items() if kurs_von[k] == regel["kurs"])
    if "fertige" in regel:
        return sum(n > 0 for n in je.values()) >= regel["fertige"]
    return sum(je.values()) >= regel["summe"]


def bilanz(alles, stand, belohnungen):
    """Alles, was sich aus einem Stand ergibt. Gespeichert wird davon nichts, daher widerspricht es ihm nie."""
    je = {k["id"]: sterne(k, stand) for k in alles["kapitel"]}
    kurs_von = {k["id"]: k["kurs"] for k in alles["kapitel"]}
    summe, moeglich = sum(je.values()), 3 * len(je)
    zugabe = {k["id"] for k in alles["kurse"] if k.get("zugabe")}      # Ihre Sterne zählen mit, heben aber keine Stufe an: Sonst verlöre jemand eine, sobald ein Kurs dazukommt.
    nr, bis = stufe(summe, 3 * sum(k not in zugabe for k in kurs_von.values()), belohnungen["stufen"])
    kursteile = {}
    for k in alles["kurse"]:
        eigene = [n for i, n in je.items() if kurs_von[i] == k["id"]]
        kursteile[k["id"]] = {"sterne": sum(eigene), "moeglich": 3 * len(eigene), "fertig": sum(n > 0 for n in eigene), "kapitel": len(eigene)}
    da = {b["id"] for b in alles["kapitel"]} | {k["id"] for k in alles["kurse"]}
    abzeichen = [a["id"] for a in belohnungen["abzeichen"]
                 if {*a["wenn"].get("kapitel", []), *([a["wenn"]["kurs"]] if "kurs" in a["wenn"] else [])} <= da and verdient(a["wenn"], je, kurs_von)]
    return {"je": je, "sterne": summe, "moeglich": moeglich, "stufe": nr, "bis": bis, "kurse": kursteile, "abzeichen": abzeichen,
            "urkunden": [k["id"] for k in alles["kurse"] if all(n >= 2 for i, n in je.items() if kurs_von[i] == k["id"])]}


def gueltiger_stand(v):
    """Ein Stand aus einer Datei, die auch andere schreiben können."""
    v = v if isinstance(v, dict) else {}
    aus = {k: list(dict.fromkeys(texte(v.get(k))))[:500] for k in ("fertig", "geloest", "quiz", "gefeiert")}
    return {**aus, "kapitel": v["kapitel"] if ist_text(v.get("kapitel")) else "", "seite": v["seite"] if type(v.get("seite")) is int and 0 <= v["seite"] < 1000 else 0, "gross": v.get("gross") is True}


# ---------------------------------------------------------------- Die Klasse
def sauberer_name(name):
    return " ".join("".join(z for z in str(name) if z.isprintable()).split())[:NAMENLAENGE].strip()


def lies(datei):
    """Eine kleine JSON-Datei, die auch jemand anderes hingelegt haben kann: keine Verweise, keine Geräte, nichts Riesiges."""
    nr = os.open(datei, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(nr, "rb") as d:
        if not stat.S_ISREG(os.fstat(nr).st_mode):
            raise ValueError("keine Datei")
        roh = d.read(GRENZE + 1)
    if len(roh) > GRENZE:
        raise ValueError("zu groß")
    v = json.loads(roh)
    if not isinstance(v, dict):
        raise ValueError("kein Verzeichnis")
    return v


def geheimzahl(zahl, salz=None):
    salz = salz or secrets.token_hex(16)
    return salz + "$" + hashlib.scrypt(zahl.encode(), salt=salz.encode(), n=2 ** 14, r=8, p=1, dklen=32).hex()


class Klasse:
    """Ein Ordner: klasse.json mit den Regeln der Lehrkraft, daneben je Schüler eine Datei. Kein Name steht im Dateinamen."""
    FORM = re.compile(r"schueler-[0-9a-f]{12}\.json")

    def __init__(self, ordner):
        self.ordner = Path(ordner)

    # Regeln: offene Kapitel (None: alle), ob es Sterne gibt, Geheimzahl der Lehrkraft
    def regeln(self):
        """Eine unlesbare Datei gilt nicht als „keine Regeln“: Sonst fiele mit ihr auch die Geheimzahl weg."""
        try:
            v = lies(self.ordner / "klasse.json")
        except FileNotFoundError:
            v = {}
        return {"offen": texte(v["offen"]) if isinstance(v.get("offen"), list) else None, "spiel": v.get("spiel") is not False,
                "pin": v["pin"] if ist_text(v.get("pin")) else "", "name": sauberer_name(v["name"]) if ist_text(v.get("name")) else ""}

    def setze(self, **neu):
        self.ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
        r = {**self.regeln(), **neu}
        self.schreibe("klasse.json", r)
        return r

    def schreibe(self, name, daten):
        """sichere() macht die Datei nur für ein Konto lesbar. In einem gemeinsamen Ordner sollen es alle können, die in den Ordner dürfen."""
        sichere(self.ordner / name, daten)
        offen = stat.S_IMODE(self.ordner.stat().st_mode) & 0o066
        if offen:
            with contextlib.suppress(OSError):
                os.chmod(self.ordner / name, 0o600 | offen)

    def stimmt(self, zahl):
        pin = self.regeln()["pin"]
        return not pin or hmac.compare_digest(geheimzahl(zahl, pin.partition("$")[0]), pin)

    def schueler(self):
        aus = []
        try:
            namen = sorted(n for n in os.listdir(self.ordner) if self.FORM.fullmatch(n))[:HOECHSTENS]
        except FileNotFoundError:
            return []
        for n in namen:
            with contextlib.suppress(OSError, ValueError, RecursionError):
                aus.append(self.form(n[9:-5], lies(self.ordner / n)))
        return sorted(aus, key=lambda s: (unicodedata.normalize("NFKD", s["name"].casefold()), s["id"]))      # Ç bei C, nicht hinter Z

    @staticmethod
    def form(kennung, v):
        return {"id": kennung, "name": sauberer_name(v["name"]) if ist_text(v.get("name")) and sauberer_name(v["name"]) else "Ohne Namen", "tier": v["tier"] if v.get("tier") in TIERE else TIERE[0],
                "zuletzt": v["zuletzt"] if isinstance(v.get("zuletzt"), str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v["zuletzt"]) else "", "stand": gueltiger_stand(v.get("stand"))}

    def datei(self, kennung):
        name = f"schueler-{kennung}.json"
        if not self.FORM.fullmatch(name):
            raise ValueError("falsche Kennung")
        return self.ordner / name

    def neu(self, name, tier):
        name = sauberer_name(name)
        if not name:
            raise ValueError("Schreib deinen Namen in das Feld.")
        alle = self.schueler()
        if any(s["name"].casefold() == name.casefold() for s in alle):
            raise ValueError("Diesen Namen gibt es schon. Häng den ersten Buchstaben vom Nachnamen an.")
        if len(alle) >= HOECHSTENS:
            raise ValueError("Die Klasse ist voll.")
        self.ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
        s = self.form(secrets.token_hex(6), {"name": name, "tier": tier})
        self.speichere(s)
        return s

    def merke(self, s):
        """Der neue Stand, ergänzt um das, was derselbe Schüler inzwischen an einem anderen Rechner geschafft hat. Wen die Lehrkraft gelöscht hat, der entsteht nicht neu."""
        da = self.form(s["id"], lies(self.datei(s["id"])))["stand"]
        s = {**s, "stand": {**s["stand"], **{k: list(dict.fromkeys([*da[k], *s["stand"][k]])) for k in ("fertig", "geloest", "quiz", "gefeiert")}}}
        self.speichere(s)
        return s

    def speichere(self, s):
        self.schreibe(self.datei(s["id"]).name, {"name": s["name"], "tier": s["tier"], "zuletzt": datetime.date.today().isoformat(), "stand": s["stand"]})

    def loesche(self, kennung):
        self.datei(kennung).unlink(missing_ok=True)

    def liste(self, alles, belohnungen):
        """Für die Übersicht der Lehrkraft"""
        return [{k: s[k] for k in ("id", "name", "tier", "zuletzt")} | {"bilanz": bilanz(alles, s["stand"], belohnungen)} for s in self.schueler()]


def tabelle(liste, alles):
    """Die Übersicht als CSV, mit Strichpunkt und Kopfzeile, wie sie LibreOffice und Excel ohne Nachfrage lesen."""
    def zelle(t):
        t = str(t)
        return "'" + t if t[:1] in ("=", "+", "-", "@", "\t") else t      # sonst hielte die Tabelle einen Namen für eine Formel
    aus = io.StringIO()
    w = csv.writer(aus, delimiter=";", lineterminator="\r\n")
    w.writerow(["Name", "Zuletzt gelernt", "Sterne gesamt", *(k["name"] for k in alles["kapitel"])])
    for s in liste:
        w.writerow([zelle(s["name"]), s["zuletzt"], s["bilanz"]["sterne"], *(s["bilanz"]["je"][k["id"]] for k in alles["kapitel"])])
    return "\ufeff" + aus.getvalue()


def vorgabe():
    """Der Klassenordner, den eine Verwaltung für alle Konten festgelegt hat, oder leer."""
    try:
        v = lies(VORGABE).get("ordner")
    except (OSError, ValueError, RecursionError):
        return ""
    return v if ist_text(v) and v.startswith("/") else ""
