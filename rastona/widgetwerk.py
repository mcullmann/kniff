"""Rechenregeln einzelner Widgets, die auch ohne sichtbare Oberfläche gelten: Listen säubern, Erinnerungen, Lernzeit, Stempeluhr. Ohne Qt."""
import csv
import hashlib
import io
import re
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


# ---------------------------------------------------------------- Neues von Claude
def neues_von_claude(alt, projekte):
    """Vergleicht den Stand der Projekte mit dem letzten. alt und Ergebnis: {"projekte": je Nummer Frage, Offenes und Fertiges, "liste": Meldungen}.
    Dazu kommt, was gerade neu ist. Beim allerersten Mal ist nichts neu, die Liste zeigt dann den jetzigen Stand."""
    erstes = not alt["projekte"]
    stand, liste, neu = {}, [], []
    for p in projekte:
        nr, vor = str(p["nr"]), alt["projekte"].get(str(p["nr"]))
        bisher = [m for m in alt["liste"] if m["nr"] == nr]

        def melde(art, text, dazu=""):
            m = {"id": hashlib.sha1(f"{nr} {art} {p['zeit']} {text}".encode()).hexdigest()[:12], "nr": nr, "art": art, "text": text, "dazu": dazu,
                 "zeit": p["zeit"], "projekt": p["name"], "link": p["link"]}
            liste.append(m)
            if not erstes:
                neu.append(m)
        frage, offen = p["frage"], p["offen"]
        if vor and (vor["frage"], vor["offen"]) == (frage, offen):
            liste += [m for m in bisher if m["art"] == "frage"]        # weggeklickt bleibt weg, bis Claude etwas anderes fragt
        elif frage and (not vor or vor["frage"] != frage):
            melde("frage", frage, offen)
        elif offen and (not vor or vor["offen"] != offen):
            melde("frage", offen, frage)
        elif frage or offen:        # eine von beiden ist beantwortet, die andere steht noch da
            liste += [{**m, "text": frage or offen, "dazu": ""} for m in bisher if m["art"] == "frage"]
        # Das Neueste steht oben. Neu ist, was über dem ersten Bekannten steht; ein umformulierter alter Punkt zählt so nicht.
        kennt = set(vor["fertig"]) if vor else set()
        bis = next((i for i, t in enumerate(p["fertig"]) if t in kennt), 1 if kennt or not vor else 5)
        for t in p["fertig"][:min(bis, 5)]:
            melde("fertig", t)
        liste += [m for m in bisher if m["art"] == "fertig"]
        stand[nr] = {"frage": frage, "offen": offen, "fertig": p["fertig"][:30] or (vor["fertig"] if vor else [])}
    liste = [{**m, "projekt": next(p["name"] for p in projekte if str(p["nr"]) == m["nr"])} for m in liste]
    liste.sort(key=lambda m: -m["zeit"])
    fragen, fertig = ([m for m in liste if m["art"] == a] for a in ("frage", "fertig"))
    return {"projekte": stand, "liste": fragen + fertig[:60]}, neu


def claude_gemerkt(d):
    """Der gespeicherte Stand, soweit er ganz ist; sonst beginnt der Vergleich von vorn."""
    text = lambda x, *k: isinstance(x, dict) and all(isinstance(x.get(i), str) for i in k)      # noqa: E731
    leer = {"projekte": {}, "liste": []}
    if not isinstance(d, dict) or not isinstance(d.get("projekte"), dict) or not isinstance(d.get("liste"), list):
        return leer
    if not all(text(p, "frage", "offen") and isinstance(p.get("fertig"), list) and all(isinstance(t, str) for t in p["fertig"]) for p in d["projekte"].values()):
        return leer
    if not all(text(m, "id", "nr", "art", "text", "dazu", "projekt", "link") and type(m.get("zeit")) is int for m in d["liste"]):
        return leer
    return {k: d[k] for k in leer}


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


# ---------------------------------------------------------------- Claude auf diesem Rechner und im Browser
def neues_von_hier(liste, zettel):
    """Verarbeitet Zettel von Claude Code (claudemelder.py). Je Sitzung bleibt höchstens ein Eintrag. Ergebnis: Liste und was gemeldet werden soll."""
    neu = []
    for z in zettel:
        nr = "code:" + z["sitzung"]
        alt = next((m for m in liste if m["nr"] == nr), None)
        if alt and alt["ns"] > z["ns"]:
            continue
        if z["was"] == "wartet" and alt and alt["art"] == "frage":      # die Frage selbst kam schon, erst jetzt wartet Claude wirklich
            neu.append(alt)
            continue
        if z["was"] == "ende" and alt and alt["art"] == "fertig":
            continue
        liste = [m for m in liste if m is not alt]
        if z["was"] in ("weiter", "ende"):
            neu = [m for m in neu if m["nr"] != nr]
            continue
        m = {"id": hashlib.sha1(f"{nr} {z['ns']}".encode()).hexdigest()[:12], "nr": nr, "art": "fertig" if z["was"] == "fertig" else "frage", "text": z["text"], "dazu": z["werkzeug"],
             "zeit": z["ns"] // 10 ** 9, "projekt": z["projekt"], "link": "", "quelle": "code", "erlaubnis": bool(z["werkzeug"]),
             "ns": z["ns"], "kette": z["kette"], "verlauf": z["verlauf"] if z["was"] in ("erlaubnis", "wartet") else ""}
        liste = [m, *liste]
        if z["was"] != "erlaubnis":
            neu.append(m)
    return liste[:60], list({m["nr"]: m for m in neu}.values())


def beantwortet(m, geaendert):
    """Schreibt Claude nach der Frage am Verlauf weiter, hat sie jemand beantwortet. geaendert: Zeitpunkt der letzten Änderung in Nanosekunden."""
    return bool(m["verlauf"]) and geaendert > m["ns"] + 4 * 10 ** 9


def claude_im_titel(titel, projekt):
    """Claude Code setzt ein Sternchen oder ein drehendes Zeichen vor den Namen des Fensters."""
    return bool(re.match(r"[✳✻✽✶✢·⠀-⣿]", titel)) or "claude" in titel.lower() or len(projekt) > 2 and projekt.lower() in titel.lower()


CLAUDE_SEITE = re.compile(r"^\W*(via |über |de |da |przez )?(https?://)?(www\.)?claude\.(ai|com)/?\W*$", re.I)
WARTEWORTE = re.compile(r"\?|\b(needs?|wait(s|ing)|approv\w+|permission|input|question|wartet|braucht|frage|rückfrage|genehmig\w+|erlaubnis)\b", re.I)


def meldung_von_claude(m, jetzt):
    """Eine Benachrichtigung von claude.ai im Browser oder der Claude-App, auch vom Handy; sonst None."""
    zeilen = m["text"].splitlines()
    web = any(CLAUDE_SEITE.match(z) for z in zeilen)
    handy = "kde" in m["programm"].lower() and re.match(r"claude\b", m["titel"], re.I)
    if m["programm"] == "Rastona" or not (web or handy or re.fullmatch(r"claude( desktop| ai)?|claude\.ai", m["programm"].strip(), re.I)):
        return None
    text = " ".join(z.strip() for z in zeilen if z.strip() and not CLAUDE_SEITE.match(z))
    titel = re.sub(r"( · )?\bClaude$", "", m["titel"].strip()) or ""
    return {"id": f"web-{m['id']}-{jetzt}", "nr": f"web:{m['id']}", "art": "frage" if WARTEWORTE.search(f"{titel} {text}") else "fertig", "text": text or titel, "dazu": "",
            "zeit": int(jetzt), "projekt": titel if text else "", "link": "https://claude.ai" if web else "", "quelle": "web", "erlaubnis": False, "ns": int(jetzt * 10 ** 9), "kette": [], "verlauf": ""}


def hier_gemerkt(liste):
    """Gespeicherte Einträge von diesem Rechner, soweit sie ganz sind."""
    felder = {**dict.fromkeys(("id", "nr", "art", "text", "dazu", "projekt", "link", "quelle", "verlauf"), str), "zeit": int, "ns": int, "erlaubnis": bool, "kette": list}
    return [m for m in liste if isinstance(m, dict) and all(type(m.get(k)) is a for k, a in felder.items()) and m["art"] in ("frage", "fertig")][:60] if isinstance(liste, list) else []
