"""Persönliche Anpassungen: leitet aus einem Skin und den geänderten Werten einen eigenen Skin ab.

Welche Optionen es gibt, steht in optionen.json. Dieselbe Datei erzeugt die Regler in der Leiste.
"""
import copy
import json
from pathlib import Path

from bauen import farbe, helligkeit, misch

OPTIONEN = {o["id"]: o for g in json.loads((Path(__file__).resolve().parent / "optionen.json").read_text("utf-8"))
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
    l, y, w, a = s["leiste"], s["symbole"], s["fenster"], s["ablage"]
    return {
        "akzent": s["farben"]["akzent"], "effekte": 100, "hoehe": l["hoehe"], "hintergrund": s["id"],
        "leistenfarbe": farbe(l["fuellung"][-1])[0], "deckkraft": deckung(l["fuellung"][-1]),
        "unschaerfe": any(farbe(c)[1] < 1 for c in l["fuellung"]), "seite": l["seite"], "schwebend": l["schwebend"],
        "leistenecken": l["radius"], "suche": l["suche"],
        "lichtkante": deckung(l["lichtkante"]), "lichtfarbe": farbe(l["lichtkante"] or "#ffffff")[0],
        "leuchten": 100 if y["aktiv"] == "leuchten" else 0, "leuchtfarbe": "programm" if y["form"] == "glanz" else "akzent",
        "mausglanz": 38 if l["mausglanz"] else 0, "mausfarbe": farbe(l["mausglanz"] or l["akzent"])[0], "mausgroesse": 190,
        "leistenschatten": round(l["schatten"] * 100), "glanz": 100, "kachelschatten": 100,
        "leistenrand": deckung(l["rand"]), "tempo": 100,
        "kachelform": y["form"], "symbolgroesse": y["groesse"], "symbolecken": y["radius"],
        "anzeige": "feld" if y["aktiv"] == "feld" else "strich", "beschriftung": y["beschriftung"],
        "titelfarbe": w["titelAktiv"], "fensterecken": w["radius"], "fensterlicht": deckung(w.get("lichtkante")),
        "fensterschatten": round(w["schatten"] * 100), "fensterrand": deckung(w["rand"]),
        "ablagezahl": a["anzahl"], "ablageform": a["form"], "tippminuten": 10,
        "tastenhilfe": True, "hilfeverzug": 700, "figur": l.get("figur", False), "startkacheln": l.get("startkacheln", "ruhig"),
    }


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
    try:
        zahl = round(float(wert))
    except (ValueError, OverflowError):
        raise ValueError(f"{schluessel}: bitte eine Zahl angeben, nicht {wert}") from None
    if not o["von"] <= zahl <= o["bis"]:
        raise ValueError(f"{schluessel}: möglich ist {o['von']} bis {o['bis']}")
    return zahl


def kontrast(a, b):
    a, b = sorted((helligkeit(a), helligkeit(b)))
    return (b + .05) / (a + .05)


def lesbar_auf(grund):
    return max(("#101418", "#ffffff"), key=lambda c: kontrast(c, grund))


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


def anwenden(skin, werte):
    """Gibt den angepassten Skin zurück. Nur geänderte Werte greifen ein, alles andere bleibt wie entworfen."""
    s = copy.deepcopy(skin)
    alt = standard(skin)
    neu = {**alt, **werte}
    staerke = neu["effekte"] / 100
    for k in EFFEKTE:
        neu[k] = min(neu[k] * staerke, 100 if OPTIONEN[k]["bis"] == 100 else 300)
    anders = {k for k in neu if neu[k] != alt[k]}
    f, l, y, a, t, w = (s[k] for k in ("farben", "leiste", "symbole", "ablage", "tipp", "fenster"))

    if "leistenfarbe" in anders:
        c, grundalt = neu["leistenfarbe"], alt["leistenfarbe"]
        l["fuellung"] = [verschoben(x, grundalt, c) for x in l["fuellung"]]
        if kontrast(l["text"], c) < 4.5:
            l["text"] = lesbar_auf(c)
        l["akzent"] = abgesetzt(l["akzent"], c)
        s["startknopf"] = [l["text"], abgesetzt(s["startknopf"][1], c)]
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
        grund = misch(l["fuellung"][-1], l["fuellung"][0], .3)
        l["akzent"] = abgesetzt(c, grund)
        s["startknopf"][1] = l["akzent"]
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
                                      "anzeige", "tempo", "tippminuten", "tastenhilfe", "hilfeverzug", "figur", "startkacheln", "hintergrund")}
    return s
