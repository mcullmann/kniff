"""Skins laden und anpassen: leitet aus einem Skin und den geänderten Werten einen eigenen Skin ab.

Welche Optionen es gibt, steht in optionen.json. Dieselbe Datei erzeugt die Regler in der Leiste.
"""
import copy
import json
import os
import re
from pathlib import Path


DATEN = Path(__file__).resolve().parent / "daten"
PFLICHT = {"nummer", "id", "name", "beschreibung", "dunkel", "farben", "leiste",
           "symbole", "ablage", "tipp", "fenster", "startknopf", "startfeld"}


def ordner():
    """Hier liegen selbst gemachte Skins."""
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona/skins"


def alle_skins():
    fest = lade_skins()
    return fest + eigene_skins(fest, ordner())


def eigene_skins(skins, ordner):
    """Selbst gemachte Skins: Jede Datei nennt einen mitgelieferten Skin als Basis und die Werte, die davon abweichen."""
    aus = []
    for p in sorted(Path(ordner).glob("*.json")):
        try:
            d = json.loads(p.read_text("utf-8"))
            grund = next(s for s in skins if s["id"] == d["basis"])
            werte = {k: pruefe(k, v, skins) for k, v in d["werte"].items() if k in OPTIONEN and not OPTIONEN[k].get("immer")}
            aus.append({**copy.deepcopy(grund), "nummer": len(skins) + len(aus) + 1, "id": "eigen-" + kennung(p.stem), "name": str(d["name"])[:40],
                        "beschreibung": f"Eigener Skin, aufgebaut auf {grund['name']}.", "basis": grund["id"], "vorgabe": werte, "datei": str(p)})
        except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration, RecursionError) as f:
            print(f"rastona: eigener Skin {p.name} ist nicht lesbar: {f!r}")
    return aus


def kennung(name):
    """Aus einem Namen wird ein Dateiname ohne Sonderzeichen."""
    n = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        n = n.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-") or "skin"


def lade_skins(ordner=DATEN / "skins"):
    skins = [json.loads(p.read_text("utf-8")) for p in sorted(ordner.glob("*.json"))]
    for s in skins:
        fehlt = PFLICHT - s.keys()
        if fehlt:
            raise ValueError(f"Skin {s.get('id', '?')}: es fehlt {', '.join(sorted(fehlt))}")
        if not re.fullmatch(r"[a-z0-9-]+", s["id"]):
            raise ValueError(f"Ungültige Skin-Kennung: {s['id']}")
    return skins


def farbe(wert):
    """'#rrggbb' oder '#aarrggbb' (wie in Qt) -> (rgb, deckkraft)"""
    if not re.fullmatch(r"#([0-9a-fA-F]{2})?[0-9a-fA-F]{6}", wert):
        raise ValueError(f"Keine Farbe: {wert}")
    if len(wert) == 9:
        return "#" + wert[3:], int(wert[1:3], 16) / 255
    return wert, 1.0


def helligkeit(wert):
    """Relative Leuchtdichte nach WCAG 2.2, 0 (schwarz) bis 1 (weiß)."""
    h = farbe(wert)[0]
    k = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in k)
    return .2126 * r + .7152 * g + .0722 * b


def misch(a, b, t):
    a, b = farbe(a)[0], farbe(b)[0]
    return "#" + "".join(f"{round(int(a[i:i+2], 16) * (1 - t) + int(b[i:i+2], 16) * t):02x}" for i in (1, 3, 5))


OPTIONEN = {o["id"]: o for g in json.loads((DATEN / "optionen.json").read_text("utf-8"))
            for o in g["optionen"]}
# Diese Werte verstärkt oder dämpft der Regler "Alle Effekte" gemeinsam.
EFFEKTE = ("lichtkante", "leuchten", "mausglanz", "leistenschatten", "glanz", "kachelschatten", "fensterlicht", "fensterschatten")


def deckung(wert):
    return round(farbe(wert)[1] * 100) if wert else 0


def mit_deckung(wert, prozent):
    """Farbe mit neuer Deckkraft im Qt-Format #aarrggbb; 0 % heißt: gar nicht zeichnen."""
    return f"#{round(min(max(prozent, 0), 100) * 2.55):02x}{farbe(wert)[0][1:]}" if prozent > 0 else None


def standard(s):
    """Der Wert jeder Option, wie ihn der Skin von sich aus mitbringt."""
    return {**grundwerte(s), **s.get("vorgabe", {})}


def grundwerte(s):
    l, y, w, a = s["leiste"], s["symbole"], s["fenster"], s["ablage"]
    vor = s.get("vorgaben", {})
    return {
        **{k: vor.get(k, o["vor"]) for k, o in OPTIONEN.items() if "vor" in o},
        "akzent": s["farben"]["akzent"], "effekte": 100, "hoehe": l["hoehe"], "hintergrund": s.get("basis", s["id"]),
        "leistenfarbe": farbe(l["fuellung"][-1])[0], "deckkraft": deckung(l["fuellung"][-1]),
        "unschaerfe": any(farbe(c)[1] < 1 for c in l["fuellung"]), "seite": l["seite"], "schwebend": l["schwebend"],
        "leistenecken": l["radius"], "suche": l["suche"],
        "lichtkante": deckung(l["lichtkante"]), "lichtfarbe": farbe(l["lichtkante"] or "#ffffff")[0],
        "leuchten": 100 if y["aktiv"] == "leuchten" else 0, "leuchtfarbe": "programm" if y["form"] == "glanz" else "akzent",
        "mausglanz": 38 if l["mausglanz"] else 0, "mausfarbe": farbe(l["mausglanz"] or l["akzent"])[0], "mausgroesse": 190,
        "leistenschatten": round(l["schatten"] * 100), "glanz": 100, "kachelschatten": 100,
        "leistenrand": deckung(l["rand"]), "tempo": 100,
        "kachelform": y["form"], "symbolgroesse": y["groesse"], "symbolecken": y["radius"],
        "anzeige": vor.get("anzeige") or (y["aktiv"] if y["aktiv"] in ("feld", "punkt", "punkte") else "strich"), "beschriftung": y["beschriftung"],
        "titelfarbe": w["titelAktiv"], "fensterecken": w["radius"], "fensterlicht": deckung(w.get("lichtkante")),
        "fensterschatten": round(w["schatten"] * 100), "fensterrand": deckung(w["rand"]),
        "ablagezahl": a["anzahl"], "ablageform": a["form"], "tippminuten": 10,
        "tastenhilfe": True, "hilfeverzug": 700, "figur": l.get("figur", False), "startkacheln": l.get("startkacheln", "ruhig"),
        "partner": True, "band": "aus",
        # Wie stark ein Skin leuchtet und glänzt, darf er selbst festlegen.
        **{k: vor[k] for k in ("leuchten", "leuchtfarbe", "mausglanz", "mausgroesse", "glanz", "kachelschatten") if k in vor},
    }


def merkort(anpassungen, kennung, option):
    """Wo eine Anpassung steht: beim Skin oder, wenn sie für alle Skins gilt, unter "alle"."""
    return anpassungen.setdefault("alle" if OPTIONEN.get(option, {}).get("immer") else kennung, {})


def eigene(anpassungen, kennung):
    """Alle Anpassungen, die bei diesem Skin gelten. Unter "bild" stehen die Farben aus dem Hintergrundbild (bildfarben.py)."""
    return {**anpassungen.get("alle", {}), **anpassungen.get(kennung, {}), **anpassungen.get("bild", {})}


def aussehen(anpassungen, kennung):
    """Was zu sehen ist, ohne das, was für alle Skins gilt: So wird daraus ein eigener Skin."""
    return {**anpassungen.get(kennung, {}), **anpassungen.get("bild", {})}


def selbst_gewaehlt(e, optionen, gezeigt=None):
    """Wer eine Farbe ändert, die gerade vom Hintergrundbild kommt, bestimmt ab jetzt selbst. Die übrigen Farben bleiben, wie sie sind.

    gezeigt: {Kennung: Farben vom Bild}, wenn gerade ein anderer Skin als der gewählte zu sehen ist."""
    gemerkt = e["anpassungen"].get("bild", {})
    sichtbar = {e["skin"]: gemerkt} if gezeigt is None else gezeigt
    if not set(optionen) & {k for farben in sichtbar.values() for k in farben} - {"deckkraft"}:
        return False
    for kennung, farben in {e["skin"]: gemerkt, **sichtbar}.items():
        if farben:
            e["anpassungen"].setdefault(kennung, {}).update(farben)
    e["anpassungen"].pop("bild", None)
    e["system"].pop("grund.farben", None)
    return True


def pruefe(schluessel, wert, skins):
    """Nimmt Text oder JSON-Werte an und gibt den gültigen Wert zurück."""
    if schluessel not in OPTIONEN:
        raise ValueError(f"Diese Option gibt es nicht: {schluessel}")
    o = OPTIONEN[schluessel]
    if o["art"] == "farbe":
        wert = str(wert).lower()
        if len(wert) != 7:
            raise ValueError(f"{schluessel}: Farbe bitte als #rrggbb angeben, nicht {wert}")
        return farbe(wert)[0]
    if o["art"] == "schalter":
        if str(wert).lower() not in ("true", "false", "an", "aus"):
            raise ValueError(f"{schluessel}: bitte an oder aus angeben, nicht {wert}")
        return str(wert).lower() in ("true", "an")
    if o["art"] == "wahl":
        erlaubt = list(o["werte"]) + ([s["id"] for s in skins] if schluessel == "hintergrund" else [])
        if wert not in erlaubt:
            raise ValueError(f"{schluessel}: möglich sind {', '.join(erlaubt)}")
        return wert
    if o["art"] == "reihe":
        return ",".join(pruefe_reihe(schluessel, str(wert), o["werte"]))
    try:
        zahl = round(float(wert))
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"{schluessel}: bitte eine Zahl angeben, nicht {wert}") from None
    if not o["von"] <= zahl <= o["bis"]:
        raise ValueError(f"{schluessel}: möglich ist {o['von']} bis {o['bis']}")
    return zahl


MEHRFACH = ("luft", "trenner")      # Bausteine der Leiste, die mehrmals vorkommen dürfen


def pruefe_reihe(schluessel, text, erlaubt):
    """Bausteine der Leiste in ihrer Reihenfolge. Doppeltes entfällt."""
    aus = []
    for k in (t.strip() for t in text.split(",")):
        if k and k not in erlaubt:
            raise ValueError(f"{schluessel}: möglich sind {', '.join(erlaubt)}")
        if k and (k in MEHRFACH or k not in aus):
            aus.append(k)
    return aus


# Bausteine der Leiste, die sich auch über eine eigene Option abschalten lassen: Baustein -> (Option, Wert für aus, Wert für an)
SCHALTER = {"suche": ("suche", "keine", "symbol"), "ablage": ("ablagezahl", 0, 4), "streifen": ("schreibtischstreifen", False, True)}


def gekoppelt(option, wert, jetzt):
    """Was sich mitändern muss, damit eine Änderung zu sehen ist: Wer die Suche in die Leiste holt, will sie auch sehen, und umgekehrt."""
    if option in ("inhalt", "zweitinhalt"):
        neu = set(wert.split(",")) - set(jetzt[option].split(","))
        return {o: an for k, (o, aus, an) in SCHALTER.items() if k in neu and jetzt[o] == aus}
    dort = jetzt["zweitinhalt"].split(",") if jetzt["zweitleiste"] != "aus" else []
    for k, (o, aus, _an) in SCHALTER.items():
        reihe = [x for x in jetzt["inhalt"].split(",") if x]
        if o == option and wert != aus and k not in reihe and k not in dort:
            wo = len(reihe) if k == "streifen" else reihe.index("uhr") if k == "ablage" and "uhr" in reihe else min(1, len(reihe))
            return {"inhalt": ",".join(reihe[:wo] + [k] + reihe[wo:])}
    return {}


def kontrast(a, b):
    a, b = sorted((helligkeit(a), helligkeit(b)))
    return (b + .05) / (a + .05)


def lesbar_auf(grund):
    """Weiß oder fast Schwarz; bei mittleren Tönen reicht nur reines Schwarz für 4,5:1."""
    beste = max(("#101418", "#ffffff"), key=lambda c: kontrast(c, grund))
    return beste if kontrast(beste, grund) >= 4.5 else "#000000"


def abgesetzt(c, grund, mindestens=3):
    """Hellt eine Farbe auf oder dunkelt sie ab, bis sie sich vom Grund genug abhebt."""
    ziel = lesbar_auf(grund)
    for i in range(21):
        neu = misch(c, ziel, i / 20)
        if kontrast(neu, grund) >= mindestens:
            return neu
    return ziel


def getoent(grund, ton, anteil, schrift):
    """Mischt einen Ton in den Grund, aber nur so weit, dass die Schrift darauf lesbar bleibt."""
    for i in range(10, 0, -1):
        c = misch(grund, ton, anteil * i / 10)
        if kontrast(c, schrift) >= 4.5:
            return c
    return farbe(grund)[0]


def verschoben(stufe, alt, neu):
    """Überträgt den Abstand zweier Verlaufsstufen auf eine neue Grundfarbe."""
    k = [(int(farbe(stufe)[0][i:i + 2], 16) - int(alt[i:i + 2], 16) + int(neu[i:i + 2], 16)) for i in (1, 3, 5)]
    return f"#{round(farbe(stufe)[1] * 255):02x}" + "".join(f"{min(max(v, 0), 255):02x}" for v in k)


def leistengrund(l):
    """Die Farbe, die der Verlauf der Leiste im Mittel zeigt; an ihr misst sich die Lesbarkeit."""
    return misch(l["fuellung"][-1], l["fuellung"][0], .3)


def anwenden(skin, werte):
    """Gibt den angepassten Skin zurück. Nur geänderte Werte greifen ein, alles andere bleibt wie entworfen."""
    s = copy.deepcopy(skin)
    alt = grundwerte(skin)
    neu = {**alt, **skin.get("vorgabe", {}), **werte}
    staerke = neu["effekte"] / 100
    for k in EFFEKTE:
        neu[k] = min(neu[k] * staerke, 100 if OPTIONEN[k]["bis"] == 100 else 300)
    anders = {k for k in neu if neu[k] != alt[k]}
    f, l, y, a, t, w = (s[k] for k in ("farben", "leiste", "symbole", "ablage", "tipp", "fenster"))

    if "leistenfarbe" in anders:
        c, grundalt = neu["leistenfarbe"], alt["leistenfarbe"]
        l["fuellung"] = [verschoben(x, grundalt, c) for x in l["fuellung"]]
        c = leistengrund(l)
        if kontrast(l["text"], c) < 4.5:
            l["text"] = lesbar_auf(c)
        l["akzent"] = abgesetzt(l["akzent"], c)
        if y["feld"]:
            y["feld"] = mit_deckung(l["text"], 15)
        if not a["farben"]:
            a.update(flaeche=getoent(c, l["text"], .1, l["text"]), text=l["text"], rand=misch(c, l["text"], .4))
        t.update(flaeche=getoent(c, l["text"], .1, l["text"]), text=l["text"], rand=misch(c, l["text"], .3))
    if "akzent" in anders:
        c = neu["akzent"]
        f["akzent"] = abgesetzt(c, f["fenster"])
        f["akzenttext"] = lesbar_auf(f["akzent"])
        f["auswahl"] = getoent(f["fenster"], c, .3, f["text"])
        grund = leistengrund(l)
        l["akzent"] = abgesetzt(c, grund)
        # Das Startfeld trägt die gewählte Farbe, das Zeichen darauf bleibt gut zu sehen.
        s["startfeld"]["fuellung"] = [misch(c, "#ffffff", .12), c]
        s["startknopf"] = [lesbar_auf(c), abgesetzt(misch(lesbar_auf(c), c, .3), c)]
        t["knopf"], t["knopftext"] = c, lesbar_auf(c)
    if "deckkraft" in anders:
        d0, d1 = alt["deckkraft"] / 100, neu["deckkraft"] / 100

        def deck(x):
            d = farbe(x)[1]
            return d * d1 / d0 if d1 <= d0 else 1 - (1 - d) * (1 - d1) / (1 - d0)
        l["fuellung"] = [mit_deckung(x, deck(x) * 100) for x in l["fuellung"]]
    l["unschaerfe"] = neu["unschaerfe"]
    if anders & {"lichtkante", "lichtfarbe"}:
        l["lichtkante"] = mit_deckung(neu["lichtfarbe"], neu["lichtkante"])
    if "leistenrand" in anders:
        l["rand"] = mit_deckung(l["rand"] or l["text"], neu["leistenrand"])
    if "titelfarbe" in anders:
        w["titelAktiv"] = neu["titelfarbe"]
        if kontrast(w["titelTextAktiv"], w["titelAktiv"]) < 4.5:
            w["titelTextAktiv"] = lesbar_auf(w["titelAktiv"])
    if "fensterlicht" in anders:
        w["lichtkante"] = mit_deckung(w.get("lichtkante") or "#ffffff", neu["fensterlicht"])
    if "fensterrand" in anders:
        w["rand"] = mit_deckung(w["rand"], neu["fensterrand"])
    l.update(hoehe=neu["hoehe"], seite=neu["seite"], schwebend=neu["schwebend"], radius=neu["leistenecken"],
             suche=neu["suche"], schatten=neu["leistenschatten"] / 100)
    y.update(form=neu["kachelform"], groesse=neu["symbolgroesse"], radius=neu["symbolecken"], beschriftung=neu["beschriftung"])
    a.update(anzahl=neu["ablagezahl"], form=neu["ablageform"])
    w.update(radius=neu["fensterecken"], schatten=neu["fensterschatten"] / 100)
    # Was die Leiste selbst zeichnet, liest sie hier ab.
    s["werte"] = {k: neu[k] for k in ("leuchten", "leuchtfarbe", "mausglanz", "mausfarbe", "mausgroesse", "glanz", "kachelschatten",
                                      "anzeige", "tempo", "tippminuten", "tastenhilfe", "hilfeverzug", "figur", "startkacheln", "hintergrund", "partner", "band")}
    s["werte"].update({k: neu[k] for k, o in OPTIONEN.items() if "vor" in o})
    return s


def stark(e):
    """Hat jemand unter „Leichter bedienen“ starken Kontrast eingeschaltet?"""
    return e["system"].get("hilfe.kontrast") is True


def tempo(s, e):
    """Dauer der Bewegungen in Prozent; 0, wenn jemand unter „Leichter bedienen“ Bewegungen abgeschaltet hat."""
    return 0 if e["system"].get("hilfe.ruhe") is True else s["werte"]["tempo"]


def mit_starkem_kontrast(s):
    """Schwarz und Weiß mit einer Signalfarbe, ohne Durchsichtiges und ohne Verläufe. Form und Größe bleiben wie im Skin."""
    grund, schrift, akzent = ("#000000", "#ffffff", "#ffe100") if s["dunkel"] else ("#ffffff", "#000000", "#0000a8")
    darauf = lesbar_auf(akzent)
    s["farben"].update(fenster=grund, flaeche=grund, text=schrift, nebentext=schrift, linie=schrift, akzent=akzent, akzenttext=darauf,
                       auswahl="#5c5200" if s["dunkel"] else "#ffe680")
    s["leiste"].update(fuellung=[grund] * len(s["leiste"]["fuellung"]), rand=schrift, lichtkante=None, text=schrift, akzent=akzent, unschaerfe=False)
    if s["symbole"]["feld"]:
        s["symbole"]["feld"] = mit_deckung(schrift, 25)
    s["ablage"].update(flaeche=grund, text=schrift, rand=schrift, farben=None)
    s["tipp"].update(flaeche=grund, text=schrift, knopf=akzent, knopftext=darauf, rand=schrift)
    s["fenster"].update(titel=grund, titelAktiv=akzent, titelText=schrift, titelTextAktiv=darauf, rand=schrift, lichtkante=None)
    s["startfeld"]["fuellung"], s["startknopf"], s["klappengrund"] = [akzent, akzent], [darauf, darauf], grund
    s["werte"].update(leuchten=0, mausglanz=0, glanz=0, spiegelung=0, klappendeckung=100, ruhedeckkraft=100, ruhedunkel=0, fensterunschaerfe=False)
    return s


def fertig(skin, werte, stark=False):
    """Der angepasste Skin mit allem, was die Oberfläche zum Zeichnen braucht. stark: in Schwarz und Weiß, siehe mit_starkem_kontrast."""
    s = anwenden(skin, werte)
    if stark:
        s = mit_starkem_kontrast(s)
    l = s["leiste"]
    # Startmenü und Fenster der Leiste tragen deren Farbe; alles darin richtet sich nach ihr.
    grund = leistengrund(l) if not stark and "leistenfarbe" in {**skin.get("vorgabe", {}), **werte} else s.get("klappengrund") or leistengrund(l)
    s["klappe"] = {
        "grund": grund, "feld": misch(grund, l["text"], .06), "text": l["text"], "neben": l["text"] if stark else misch(l["text"], grund, .3),
        "akzent": l["akzent"], "akzenttext": lesbar_auf(l["akzent"]),
        "rand": l["rand"] or s["fenster"]["rand"] or misch(grund, l["text"], .2), "licht": l["lichtkante"],
        "radius": min(s["fenster"]["radius"], 14), "deckung": s["werte"]["klappendeckung"], "schatten": l["schatten"],
    }
    s["standard"], s["geaendert"] = standard(skin), dict(werte)
    return s


def mitgebracht(skin, gemerkt):
    """Systemeinstellungen, die der Skin mitbringt. Wer nur das Aussehen will, schaltet sie mit skin.bedienung ab."""
    return dict(skin.get("system", {})) if gemerkt.get("skin.bedienung") is not False else {}


def bedienung(e, alle=None):
    """Die gemerkten Systemeinstellungen, ergänzt um die des gewählten Skins. Die eigene Wahl geht immer vor."""
    alle = alle or alle_skins()
    grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
    return {**mitgebracht(grund, e["system"]), **e["system"]}


def zeige(wert):
    return {True: "an", False: "aus"}.get(wert, str(wert)) if isinstance(wert, bool) else str(wert)
