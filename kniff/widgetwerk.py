"""Rechenregeln einzelner Widgets, die auch ohne sichtbare Oberfläche gelten: Listen säubern, Erinnerungen, Lernzeit, Stempeluhr. Ohne Qt."""
import csv
import io
from datetime import date, datetime, timedelta

VIELE = 3000            # so viele Einträge behält eine Liste höchstens
LANG = 20_000           # Zeichen je Eintrag
GROSS = 2 ** 40


def reine_liste(liste, felder):
    """Nur Einträge mit den vorgesehenen Feldern in der richtigen Art. Ohne ihr erstes Feld fallen sie weg."""
    erstes = next(iter(felder))
    aus = []
    for x in liste if isinstance(liste, list) else []:
        if not isinstance(x, dict):
            continue
        neu = {}
        for k, vorgabe in felder.items():
            v = x.get(k)
            if type(vorgabe) is int and type(v) is float and v.is_integer():       # QML kennt nur eine Art von Zahlen
                v = int(v)
            if type(v) is not type(vorgabe):
                v = vorgabe
            neu[k] = v[:LANG] if isinstance(v, str) else [t for t in v if isinstance(t, str)][-VIELE:] if isinstance(v, list) else \
                min(max(v, -GROSS), GROSS) if type(v) is int else v
        if neu[erstes] or not isinstance(neu[erstes], str):
            aus.append(neu)
    return aus[-VIELE:]


def tag_von(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- Erinnerungen
def tonnen_am(liste, tag):
    """Welche Tonnen an einem Tag geleert werden."""
    aus = []
    for t in liste:
        erster = tag_von(t["tag"])
        if erster and (tag - erster).days >= 0 and (tag - erster).days % (7 * min(max(t["wochen"], 1), 52)) == 0:
            aus.append(t["text"])
    return aus


def geburtstage_am(liste, tag):
    """(Name, Alter oder 0) aller, die an diesem Tag Geburtstag haben. Wer am 29. Februar geboren ist, feiert sonst am 1. März."""
    aus = []
    for g in liste:
        t = tag_von(f"2000-{g['tag']}")
        if not t:
            continue
        try:
            t = t.replace(year=tag.year)
        except ValueError:
            t = date(tag.year, 3, 1)
        if t == tag:
            aus.append((g["text"], tag.year - g["jahr"] if 0 < g["jahr"] < tag.year else 0))
    return aus


def und(namen):
    return namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " und " + namen[-1]


def erinnerungen(widget, jetzt):
    """Was ein Widget jetzt melden will: Liste aus (Titel, Text). Höchstens einmal je Tag, auch wenn der Rechner erst später angeht."""
    o, heute = widget["o"], jetzt.date()
    if widget["art"] not in ("muell", "geburtstage") or not o["erinnern"] or o["gemeldet"] == str(heute):
        return []
    if widget["art"] == "muell":
        if jetzt.hour < o["stunde"]:
            return []
        morgen = tonnen_am(o["liste"], heute + timedelta(days=1))
        aus = [("Müllabfuhr", f"Morgen wird abgeholt: {und(morgen)}. Heute Abend rausstellen.")] if morgen else []
    else:
        if jetzt.hour < 8:
            return []
        aus = [(f"{n} hat heute Geburtstag", f"Alles Gute zum {a}." if a else "Zeit zum Gratulieren.") for n, a in geburtstage_am(o["liste"], heute)]
        if o["vorher"]:
            bald = heute + timedelta(days=o["vorher"])
            aus += [(f"Bald hat {n} Geburtstag", f"Am {bald.day}.{bald.month}." + (f", es ist der {a}. Geburtstag." if a else "")) for n, a in geburtstage_am(o["liste"], bald)]
    if aus:
        o["gemeldet"] = str(heute)
    return aus


# ---------------------------------------------------------------- Lernzeit
def lernzeit(o, was, jetzt):
    """Ändert den Stand der Lernzeit. was: los, pause, weiter (nächster Abschnitt), stopp, um (die Zeit ist abgelaufen)."""
    heute = str(datetime.fromtimestamp(jetzt).date())
    if o["tag"] != heute:
        o["tag"], o["geschafft"] = heute, 0
    dauer = lambda: o[o["phase"]] * 60      # noqa: E731
    if was == "los":
        o["ende"], o["rest"] = int(jetzt) + (o["rest"] or dauer()), 0
    elif was == "pause" and o["ende"]:
        o["rest"], o["ende"] = max(1, o["ende"] - int(jetzt)), 0
    elif was == "stopp":
        o["phase"], o["ende"], o["rest"] = "arbeit", 0, 0
    elif was in ("weiter", "um"):
        lief = o["ende"] > 0
        if o["phase"] == "arbeit":
            if was == "um":
                o["geschafft"] += 1
            o["phase"] = "lang" if o["geschafft"] and o["geschafft"] % o["runden"] == 0 and was == "um" else "pause"
        else:
            o["phase"] = "arbeit"
        o["rest"], o["ende"] = 0, int(jetzt) + dauer() if lief else 0


# ---------------------------------------------------------------- Stempeluhr
def verbuche(o, bis):
    """Schreibt die Zeit seit dem Kommen gut, über Mitternacht hinweg jedem Tag seinen Teil."""
    von = o["seit"]
    while von < bis:
        tag = datetime.fromtimestamp(von).date()
        ende = min(bis, int(datetime.combine(tag + timedelta(days=1), datetime.min.time()).timestamp()))
        buche(o, str(tag), ende - von)
        von = ende
    o["seit"] = 0


def buche(o, tag, sekunden):
    was = o["was"].strip() if o["projekte"] else ""
    z = next((t for t in o["tage"] if t["tag"] == tag and t["was"] == was), None)
    if not z:
        z = {"tag": tag, "sekunden": 0, "was": was}
        o["tage"] = sorted([*o["tage"], z], key=lambda t: t["tag"])
        z = next(t for t in o["tage"] if t is z)
    z["sekunden"] = max(0, z["sekunden"] + sekunden)
    o["tage"] = [t for t in o["tage"] if t["sekunden"]]


def zeiten_tabelle(o):
    """Als CSV mit Semikolon und Dezimalkomma, wie es deutsche Tabellenprogramme erwarten."""
    aus = io.StringIO()
    w = csv.writer(aus, delimiter=";")
    w.writerow(["Tag", "Stunden", "Aufgabe"])
    for t in o["tage"]:
        was = t["was"]
        # Beginnt ein Feld wie eine Formel, rechnete die Tabelle es aus.
        w.writerow([t["tag"], f"{t['sekunden'] / 3600:.2f}".replace(".", ","), "'" + was if was[:1] in ("=", "+", "-", "@") else was])
    return aus.getvalue()
