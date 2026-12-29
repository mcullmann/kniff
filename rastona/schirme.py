"""Bildschirme ausrechnen: Lage, Größe, Drehung und Farben. Ohne Qt, damit auch die Anmeldung es nutzen kann.

Ein Schirm ist ein Wörterbuch: name, an, haupt, x, y, modus ("1920x1080"), rate, drehung, spiegel, groesse (Prozent).
"""
import datetime
import hashlib
import math
import re
import struct
from pathlib import Path

FELDER = ("name", "an", "haupt", "x", "y", "modus", "rate", "drehung", "spiegel", "groesse", "gleich")
DREHUNGEN = ("normal", "right", "inverted", "left")
SPIEGEL = {"normal": "", "x": "X axis", "y": "Y axis", "xy": "X and Y axis"}
INNEN = ("eDP", "LVDS", "DSI")
# Eigenschaften, die ein Grafiktreiber anbieten kann, mit dem Namen in der Oberfläche
BESONDERES = {"Broadcast RGB": "Farbbereich", "scaling mode": "Bild einpassen", "TearFree": "Risse im Bild vermeiden", "max bpc": "Farbtiefe",
              "underscan": "Rand ausgleichen", "Colorspace": "Farbraum", "content type": "Art des Inhalts", "dither": "Farben mischen"}


def edid_lesen(hexa):
    """Name des Bildschirms und eine Kennung, an der Rastona ihn wiedererkennt."""
    try:
        b = bytes.fromhex(hexa)
    except ValueError:
        return "", ""
    if len(b) < 128:
        return "", ""
    name = ""
    for i in range(54, 126, 18):
        if b[i:i + 4] == b"\0\0\0\xfc":
            name = b[i + 5:i + 18].split(b"\n")[0].decode("cp437", "replace").strip()
    return name, hashlib.sha256(b[:128]).hexdigest()[:12]


def lies(text):
    """Macht aus der Ausgabe von `xrandr --verbose` die Liste aller Ausgänge."""
    aus, s, eigen, edid = [], None, None, None
    modus = None
    for z in text.splitlines():
        m = re.match(r"(\S+) (connected|disconnected|unknown connection) ?(primary )?(?:(\d+)x(\d+)\+(-?\d+)\+(-?\d+) )?(?:\(0x[0-9a-f]+\) )?(\w+)? ?(X axis|Y axis|X and Y axis)? ?\(([^)]*)\)(?: (\d+)mm x (\d+)mm)?", z)
        if m:
            lage = m[4] is not None
            s = {"name": m[1], "da": m[2] == "connected", "haupt": bool(m[3]), "an": lage, "x": int(m[6] or 0), "y": int(m[7] or 0),
                 "drehung": m[8] if lage and m[8] in DREHUNGEN else "normal",
                 "spiegel": next((k for k, v in SPIEGEL.items() if v == (m[9] or "")), "normal") if lage else "normal",
                 "kann_drehen": "left" in m[10], "kann_spiegeln": "x axis" in m[10], "breite_mm": int(m[11] or 0), "hoehe_mm": int(m[12] or 0),
                 "modus": "", "rate": 0, "modi": [], "wunschmodus": "", "wunschrate": 0, "titel": "", "kennung": "", "eigen": [], "faktor": 1.0,
                 "innen": m[1].startswith(INNEN), "gleich": False}
            aus.append(s)
            eigen = edid = modus = None
            continue
        if s is None:
            continue
        if edid is not None:
            t = z.strip()
            if re.fullmatch(r"[0-9a-f]{32}", t):
                edid.append(t)
                continue
            s["titel"], s["kennung"] = edid_lesen("".join(edid))
            edid = None
        if m := re.match(r"  (\S+) \(0x[0-9a-f]+\)\s+[\d.]+MHz(.*)", z):
            modus = (m[1], m[2])
            eigen = None
            continue
        if modus and (m := re.match(r"\s+v:.*clock\s+([\d.]+)Hz", z)):
            name, rest = modus
            modus = None
            if not re.fullmatch(r"\d+x\d+\S*", name) or "Interlace" in rest or "DoubleScan" in rest:
                continue
            rate = float(m[1])
            if (name, rate) not in s["modi"]:
                s["modi"].append((name, rate))
            if "*current" in rest:
                s["modus"], s["rate"] = name, rate
            if "+preferred" in rest and not s["wunschmodus"]:
                s["wunschmodus"], s["wunschrate"] = name, rate
            continue
        if m := re.match(r"\t([^\t:][^:]*):\s*(.*)", z):
            name, wert = m[1], m[2].strip()
            eigen = None
            if name == "EDID":
                edid = []
            elif name == "Transform":
                try:
                    s["faktor"] = float(wert.split()[0])
                except (ValueError, IndexError):
                    pass
            elif name in BESONDERES:
                eigen = {"name": name, "titel": BESONDERES[name], "wert": wert, "werte": []}
                s["eigen"].append(eigen)
            continue
        if eigen and (m := re.match(r"\t\tsupported: (.*)", z)):
            eigen["werte"] = [w.strip() for w in m[1].split(",") if w.strip()]
        elif eigen and (m := re.match(r"\t\t\s+(\S.*)", z)) and eigen["werte"]:
            eigen["werte"] += [w.strip() for w in m[1].split(",") if w.strip()]
        elif eigen and (m := re.match(r"\t\trange: \((\d+), (\d+)\)", z)) and int(m[2]) - int(m[1]) <= 16:
            eigen["werte"] = [str(i) for i in range(int(m[1]), int(m[2]) + 1) if i % 2 == 0]
    if edid:
        s["titel"], s["kennung"] = edid_lesen("".join(edid))
    for i, s in enumerate(a for a in aus if a["da"]):
        s["nr"] = i + 1
        s["titel"] = s["titel"] or ("Eingebauter Bildschirm" if s["innen"] else "Bildschirm " + s["name"])
        s["eigen"] = [e for e in s["eigen"] if len(e["werte"]) > 1]
        s["modi"].sort(key=lambda m: (-mass(m[0])[0] * mass(m[0])[1], -mass(m[0])[0], -m[1]))
        s["groesse"] = max(50, min(500, round(100 / s["faktor"]))) if s["faktor"] > 0 else 100
        if s["breite_mm"] and s["hoehe_mm"]:
            s["zoll"] = round(math.hypot(s["breite_mm"], s["hoehe_mm"]) / 25.4, 1)
        if not s["an"]:
            s["modus"], s["rate"] = bester(s)
    an = [s for s in aus if s["an"]]
    for s in an:    # liegt auf einem anderen: zeigt dasselbe
        s["gleich"] = any(a is not s and (a["x"], a["y"]) == (s["x"], s["y"]) and (a["haupt"] or an.index(a) < an.index(s)) and not s["haupt"] for a in an)
    return aus


def bester(s):
    if s["wunschmodus"]:
        gleiche = [r for m, r in s["modi"] if m == s["wunschmodus"]]
        return s["wunschmodus"], s["wunschrate"] or max(gleiche, default=0)
    return s["modi"][0] if s["modi"] else ("", 0)


def mass(modus):
    m = re.match(r"(\d+)x(\d+)", modus or "")
    return (int(m[1]), int(m[2])) if m else (0, 0)


def flaeche(s):
    """So viel Platz nimmt der Schirm auf dem gemeinsamen Schreibtisch ein."""
    b, h = mass(s["modus"])
    f = 100 / (s.get("groesse") or 100)
    b, h = round(b * f), round(h * f)
    return (h, b) if s["drehung"] in ("left", "right") else (b, h)


def raeume_auf(liste):
    """Genau ein Hauptbildschirm, mindestens einer an, die Ecke oben links bei 0,0."""
    an = [s for s in liste if s["an"]]
    if not an and liste:
        liste[0]["an"] = True
        an = liste[:1]
    haupt = next((s for s in an if s["haupt"]), an[0] if an else None)
    for s in liste:
        s["haupt"] = s is haupt
        if s is haupt or not s["an"]:
            s["gleich"] = False
        if s["gleich"]:
            s["x"], s["y"] = haupt["x"], haupt["y"]
    x0, y0 = min((s["x"] for s in an), default=0), min((s["y"] for s in an), default=0)
    for s in an:
        s["x"] -= x0
        s["y"] -= y0
    return liste


def ueberlappt(a, b):
    (ab, ah), (bb, bh) = flaeche(a), flaeche(b)
    return a["x"] < b["x"] + bb and b["x"] < a["x"] + ab and a["y"] < b["y"] + bh and b["y"] < a["y"] + ah


SEITEN = {"links": "links von", "rechts": "rechts von", "oben": "über", "unten": "unter"}
UEBERHANG = 40      # so viele Punkte Kante teilen sich zwei Nachbarn mindestens, sonst käme die Maus nicht hinüber


def kante(a, b):
    """(Seite, an der b neben a liegt; Länge der gemeinsamen Kante) oder None."""
    (ab, ah), (bb, bh) = flaeche(a), flaeche(b)
    hoch = min(a["y"] + ah, b["y"] + bh) - max(a["y"], b["y"])
    quer = min(a["x"] + ab, b["x"] + bb) - max(a["x"], b["x"])
    if hoch > 0:
        if b["x"] == a["x"] + ab:
            return "rechts", hoch
        if b["x"] + bb == a["x"]:
            return "links", hoch
    if quer > 0:
        if b["y"] == a["y"] + ah:
            return "unten", quer
        if b["y"] + bh == a["y"]:
            return "oben", quer
    return None


def sichtbare(liste):
    return [s for s in liste if s["an"] and not s["gleich"]]


def nachbar(liste, name):
    """(Nachbar, Seite, Versatz) aus Sicht des genannten Schirms: Er liegt auf dieser Seite des Nachbarn, um so viele Punkte tiefer oder weiter rechts."""
    s = next((s for s in sichtbare(liste) if s["name"] == name), None)
    alle = [(a, *k) for a in sichtbare(liste) if s and a is not s and (k := kante(a, s))]
    if not alle:
        return None
    a, seite, _ = max(alle, key=lambda t: (t[0]["haupt"], t[2]))
    return a, seite, s["y"] - a["y"] if seite in ("links", "rechts") else s["x"] - a["x"]


def neben(a, s, seite, versatz):
    """Der Platz für s auf dieser Seite von a."""
    (ab, ah), (b, h) = flaeche(a), flaeche(s)
    if seite in ("links", "rechts"):
        versatz = max(UEBERHANG - h, min(ah - UEBERHANG, versatz))
        return a["x"] + (ab if seite == "rechts" else -b), a["y"] + versatz
    versatz = max(UEBERHANG - b, min(ab - UEBERHANG, versatz))
    return a["x"] + versatz, a["y"] + (ah if seite == "unten" else -h)


def naechster_platz(s, fest, x, y, spiel=0):
    """Der Platz ohne Lücke und ohne Überlappung, der x, y am nächsten liegt. spiel: so nah rasten gleiche Kanten und Mitten ein."""
    b, h = flaeche(s)

    def rastet(v, stellen):
        nah = min(stellen, key=lambda k: abs(k - v))
        return nah if abs(nah - v) <= spiel else v
    moeglich = []
    for a in fest:
        ab, ah = flaeche(a)
        yy = rastet(y - a["y"], (0, ah - h, (ah - h) // 2))
        xx = rastet(x - a["x"], (0, ab - b, (ab - b) // 2))
        moeglich += [neben(a, s, "rechts", yy), neben(a, s, "links", yy), neben(a, s, "unten", xx), neben(a, s, "oben", xx)]
    moeglich.sort(key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
    for p in moeglich:
        if not any(ueberlappt({**s, "x": p[0], "y": p[1]}, a) for a in fest):
            return p
    return max(a["x"] + flaeche(a)[0] for a in fest), min(a["y"] for a in fest)


def fuege(liste, zuerst=()):
    """Rückt alles zusammen: Was gut liegt, bleibt; was überlappt oder allein steht, kommt an den nächsten freien Platz."""
    raeume_auf(liste)
    offen = sichtbare(liste)
    fest = [s for s in zuerst if s in offen] or [s for s in offen if s["haupt"]]
    offen = [s for s in offen if not any(s is f for f in fest)]
    while offen:
        def abstand(s):
            return min((s["x"] - f["x"]) ** 2 + (s["y"] - f["y"]) ** 2 for f in fest)
        offen.sort(key=abstand)
        gut = [s for s in offen if any(kante(f, s) for f in fest) and not any(ueberlappt(s, f) for f in fest)]
        s = (gut or offen)[0]
        if not gut:
            s["x"], s["y"] = naechster_platz(s, fest, s["x"], s["y"])
        fest.append(s)
        offen = [o for o in offen if o is not s]
    return raeume_auf(liste)


def lege(liste, name, x, y, spiel=0):
    """Legt den Schirm an die nächste Kante eines anderen."""
    s = next(s for s in liste if s["name"] == name)
    fest = [a for a in sichtbare(liste) if a is not s]
    if fest and s["an"] and not s["gleich"]:
        s["x"], s["y"] = naechster_platz(s, fest, x, y, spiel)
    return fuege(liste)


def stelle(liste, name, bezug, seite, versatz=0):
    """Legt den Schirm auf eine Seite eines anderen; wer dort schon steht, macht Platz."""
    s, a = (next((s for s in sichtbare(liste) if s["name"] == n), None) for n in (name, bezug))
    if s and a and s is not a and seite in SEITEN:
        s["x"], s["y"] = neben(a, s, seite, versatz)
        fuege(liste, (a, s))
    return liste


def beziehungen(liste):
    """Wer wo neben wem liegt, vom Hauptbildschirm aus: [(Name, Nachbar, Seite, Versatz)]."""
    an = sichtbare(liste)
    fertig, aus = [s for s in an if s["haupt"]], []
    for a in fertig:        # wächst beim Durchlaufen
        for s in an:
            k = kante(a, s) if not any(s is f for f in fertig) else None
            if k:
                fertig.append(s)
                aus.append((s["name"], a["name"], k[0], s["y"] - a["y"] if k[0] in ("links", "rechts") else s["x"] - a["x"]))
    return aus


def nach_aenderung(liste, vorher):
    """Neue Auflösung, Größe oder Drehung: Jeder bleibt auf seiner Seite und behält seinen Höhenunterschied."""
    raeume_auf(liste)
    an = {s["name"]: s for s in sichtbare(liste)}
    for name, bezug, seite, versatz in vorher:
        if name in an and bezug in an and not an[name]["haupt"]:
            an[name]["x"], an[name]["y"] = neben(an[bezug], an[name], seite, versatz)
    return fuege(liste)


def empfohlene_groesse(s):
    """Prozent, mit denen Schrift auf jedem Schirm etwa gleich groß wirkt, in den üblichen Stufen; 0, wenn die Maße fehlen."""
    if not s["breite_mm"] or not s["hoehe_mm"]:
        return 0
    b, h = mass(s["modus"])
    dichte = math.hypot(b, h) / (math.hypot(s["breite_mm"], s["hoehe_mm"]) / 25.4)
    return next((g for grenze, g in ((125, 100), (150, 125), (185, 150), (225, 175), (270, 200)) if dichte < grenze), 250)


def ordne(liste, art):
    """weiter: nebeneinander, gleich: alle zeigen dasselbe, innen/aussen: nur einer davon."""
    innen = next((s for s in liste if s["innen"]), liste[0])
    haupt = next((s for s in liste if s["haupt"]), innen)
    lagen = sichtbare(liste)
    for s in liste:
        s["gleich"] = art == "gleich" and s is not haupt
        s["an"] = {"innen": s is innen, "aussen": s is not innen}.get(art, True)
    if art == "aussen" and len(liste) == 1:
        innen["an"] = True
    # Was schon sein eigenes Bild zeigt, behält seinen Platz; der Rest kommt rechts dazu.
    lagen = [s for s in lagen if s["an"] and not s["gleich"]]
    for s in sichtbare(liste):
        if not any(s is l for l in lagen):
            s["x"], s["y"] = max((l["x"] + flaeche(l)[0] for l in lagen), default=0), min((l["y"] for l in lagen if l["haupt"]), default=0)
            lagen.append(s)
    return fuege(liste)


def befehl(liste, jetzt):
    """Der Aufruf von xrandr. jetzt: der gelesene Stand, um nur Nötiges zu ändern."""
    alt = {s["name"]: s for s in jetzt}
    haupt = next((s for s in liste if s["haupt"]), None)
    b = ["xrandr"]
    for s in liste:
        a = alt.get(s["name"], {})
        b += ["--output", s["name"]]
        if not s["an"]:
            b += ["--off"]
            continue
        b += ["--mode", s["modus"]] + (["--rate", f"{s['rate']:.2f}"] if s["rate"] else [])
        b += ["--pos", f"{s['x']}x{s['y']}"]
        if a.get("kann_drehen") or s["drehung"] != "normal":
            b += ["--rotate", s["drehung"]]
        if a.get("kann_spiegeln") or s["spiegel"] != "normal":
            b += ["--reflect", s["spiegel"]]
        f = 100 / (s.get("groesse") or 100)
        if s["gleich"] and haupt:
            if flaeche(s) != flaeche(haupt) or abs(a.get("faktor", 1) - 1) > .001:
                b += ["--scale-from", "{}x{}".format(*flaeche(haupt))]
        elif abs(f - 1) > .001 or abs(a.get("faktor", 1) - 1) > .001:
            # Manche Treiber lehnen jede Skalierung ab, auch die mit 1. Deshalb nur, wenn es nötig ist.
            b += ["--scale", f"{f:.4f}"]
        if s["haupt"]:
            b += ["--primary"]
    gemeint = {s["name"] for s in liste}
    for s in jetzt:     # abgezogen, aber noch an: sonst bleiben dort Fenster verschwunden
        if s["name"] not in gemeint and not s["da"] and s["an"]:
            b += ["--output", s["name"], "--off"]
    return b


def befehle(liste, jetzt):
    """Alle nötigen Aufrufe. Der X-Server prüft beim Ändern der Gesamtfläche die unskalierte Größe, xrandr die skalierte;
    ein vergrößert angezeigter Schirm ließe den Aufruf deshalb scheitern (BadMatch) und wird vorher auf 100 % gestellt."""
    vorher = [t for s in jetzt if s["an"] and s["faktor"] < .999 for t in ("--output", s["name"], "--scale", "1")]
    ziel = befehl(liste, [{**s, "faktor": 1.0} if s["faktor"] < .999 else s for s in jetzt])
    return ([["xrandr"] + vorher] if vorher else []) + [ziel]


def zusammenstellung(liste):
    """Kennung für genau diese angeschlossenen Bildschirme."""
    return " ".join(sorted(f"{s['name']}:{s['kennung']}" for s in liste if s["da"]))


def gemerkt(schirme, lagen):
    """Die gespeicherte Anordnung für diese Bildschirme, sofern sie noch passt."""
    da = {s["name"]: s for s in schirme if s["da"]}
    try:
        kennung = zusammenstellung(schirme)
        if kennung not in lagen and not all(s["kennung"] for s in da.values()):
            # Manche Adapter verschweigen, welcher Bildschirm dranhängt; dann zählt der Anschluss.
            kennung = next((k for k, v in reversed(lagen.items()) if sorted(g["name"] for g in v) == sorted(da)), kennung)
        liste = [{**da[g["name"]], **{k: g[k] for k in FELDER if k in g}} for g in lagen[kennung]]
        for s in liste:
            if s["an"] and s["modus"] not in {m for m, _ in s["modi"]}:
                return None
            if s["drehung"] not in DREHUNGEN or s["spiegel"] not in SPIEGEL or not 50 <= s["groesse"] <= 500:
                return None
            s["x"], s["y"], s["rate"] = int(s["x"]), int(s["y"]), float(s["rate"])
        return raeume_auf(liste) if len(liste) == len(da) else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def kern(liste):
    return [{k: s[k] for k in FELDER} for s in liste]


def modeline(text):
    """`cvt 1600 900 60` -> (Name, Werte)"""
    m = re.search(r'^Modeline "([^"]+)"\s+(.*)$', text, re.M)
    if not m:
        return None
    b, h, r = re.match(r"(\d+)x(\d+)_([\d.]+)", m[1]).groups()
    return f"{b}x{h}_{r}", m[2].split()


# ---------------------------------------------------------------- Farben und Nachtlicht
def lichtfarbe(k):
    """Anteile von Rot, Grün, Blau für eine Farbtemperatur in Kelvin (Näherung nach Tanner Helland), 6500 K ist neutral."""
    def roh(k):
        t = k / 100
        r = 255 if t <= 66 else 329.698727446 * (t - 60) ** -.1332047592
        g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -.0755148492
        b = 255 if t >= 66 else 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
        return [max(0, min(255, v)) for v in (r, g, b)]
    if k >= 6500:
        return 1.0, 1.0, 1.0
    return tuple(min(1, a / b) for a, b in zip(roh(k), roh(6500)))


def rampe(n, farbe=(1, 1, 1), hell=100, kontrast=100, gamma=100, umkehren=False):
    """Farbtabelle der Grafikkarte; hell, kontrast und gamma in Prozent. Ganz schwarz wird es nie."""
    hell, kontrast, gamma = max(20, min(100, hell)) / 100, max(50, min(150, kontrast)) / 100, max(40, min(250, gamma)) / 100
    aus = []
    for anteil in farbe:
        w = []
        for i in range(n):
            v = i / (n - 1)
            v = (1 - v if umkehren else v) ** (1 / gamma)
            v = max(0, min(1, (v - .5) * kontrast + .5))
            w.append(round(65535 * v * hell * anteil))
        aus.append(w)
    return aus


def profil(daten):
    """Name und Kurven (vcgt) aus einem ICC-Farbprofil: (Name, None oder drei Listen mit Werten von 0 bis 1)."""
    if len(daten) < 132 or daten[36:40] != b"acsp":
        raise ValueError("kein Farbprofil")
    teile = {}
    for i in range(min(200, struct.unpack_from(">I", daten, 128)[0])):
        k, ab, n = struct.unpack_from(">4sII", daten, 132 + 12 * i)
        teile[k] = daten[ab:ab + n]
    name = ""
    d = teile.get(b"desc", b"")
    if d[:4] == b"desc":
        name = d[12:12 + struct.unpack_from(">I", d, 8)[0]].split(b"\0")[0].decode("latin-1")
    elif d[:4] == b"mluc" and struct.unpack_from(">I", d, 8)[0]:
        n, ab = struct.unpack_from(">II", d, 20)
        name = d[ab:ab + n].decode("utf-16-be", "replace").strip("\0")
    v, kurven = teile.get(b"vcgt", b""), None
    if len(v) >= 18 and struct.unpack_from(">I", v, 8)[0] == 0:
        kanaele, stufen, breite = struct.unpack_from(">HHH", v, 12)
        if kanaele not in (1, 3) or stufen < 2 or breite not in (1, 2):
            raise ValueError("unbekannte Farbkurven")
        werte = struct.unpack_from(f">{kanaele * stufen}{'B' if breite == 1 else 'H'}", v, 18)
        kurven = [[w / (256 ** breite - 1) for w in werte[k * stufen:(k + 1) * stufen]] for k in range(kanaele)]
        kurven = kurven if kanaele == 3 else kurven * 3
    elif len(v) >= 48:
        zahlen = [z / 65536 for z in struct.unpack_from(">9i", v, 12)]
        kurven = [[lo + (hi - lo) * (i / 255) ** g for i in range(256)] for g, lo, hi in (zahlen[k:k + 3] for k in (0, 3, 6))]
    return name, kurven


def durch_kurve(tabelle, kurven):
    """Schickt eine Farbtabelle durch die Kurven eines Farbprofils."""
    aus = []
    for w, k in zip(tabelle, kurven):
        neu = []
        for v in w:
            p = v / 65535 * (len(k) - 1)
            i = min(int(p), len(k) - 2)
            neu.append(max(0, min(65535, round(65535 * (k[i] + (k[i + 1] - k[i]) * (p - i))))))
        aus.append(neu)
    return aus


def sprung(schirme, x, y, dx, dy):
    """Die Maus drückt am Rand gegen eine Stelle, neben der nichts ist: Wohin sie auf dem Nachbarschirm gehört, sonst None."""
    hier = next((s for s in schirme if s[0] <= x < s[0] + s[2] and s[1] <= y < s[1] + s[3]), None)
    if not hier:
        return None
    sx, sy, sb, sh = hier
    for druck, am_rand, ziel in ((dx > abs(dy), x >= sx + sb - 1, sx + sb), (-dx > abs(dy), x <= sx, sx - 1)):
        if druck and am_rand:
            dort = [s for s in schirme if s[0] <= ziel < s[0] + s[2] and (s[0] == ziel or s[0] + s[2] - 1 == ziel)]
            if not dort or any(s[1] <= y < s[1] + s[3] for s in dort):
                return None
            s = min(dort, key=lambda s: max(s[1] - y, y - s[1] - s[3] + 1))
            return ziel, max(s[1], min(s[1] + s[3] - 1, y))
    for druck, am_rand, ziel in ((dy > abs(dx), y >= sy + sh - 1, sy + sh), (-dy > abs(dx), y <= sy, sy - 1)):
        if druck and am_rand:
            dort = [s for s in schirme if s[1] <= ziel < s[1] + s[3] and (s[1] == ziel or s[1] + s[3] - 1 == ziel)]
            if not dort or any(s[0] <= x < s[0] + s[2] for s in dort):
                return None
            s = min(dort, key=lambda s: max(s[0] - x, x - s[0] - s[2] + 1))
            return max(s[0], min(s[0] + s[2] - 1, x)), ziel
    return None


def ort_der_zeitzone(zone, tabelle="/usr/share/zoneinfo/zone1970.tab"):
    """Ungefähre Lage aus der eingestellten Zeitzone; so braucht das Nachtlicht weder Internet noch Standort."""
    try:
        for z in Path(tabelle).read_text("utf-8").splitlines():
            t = z.split("\t")
            if len(t) > 2 and t[2] == zone and not z.startswith("#"):
                b, l = re.match(r"([+-]\d+)([+-]\d+)", t[1]).groups()

                def grad(w):
                    v, z = w[0], w[1:]
                    n = 2 if len(z) in (4, 6) else 3
                    g = int(z[:n]) + int(z[n:n + 2]) / 60
                    return -g if v == "-" else g
                return grad(b), grad(l)
    except (OSError, AttributeError, ValueError):
        pass
    return 51.0, 10.0


def sonne(breite, laenge, tag, verschiebung):
    """Sonnenaufgang und -untergang in Minuten nach Mitternacht (Ortszeit); verschiebung: Minuten vor UTC."""
    n = tag.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1 + .5)
    zeit = 229.18 * (.000075 + .001868 * math.cos(g) - .032077 * math.sin(g) - .014615 * math.cos(2 * g) - .040849 * math.sin(2 * g))
    d = .006918 - .399912 * math.cos(g) + .070257 * math.sin(g) - .006758 * math.cos(2 * g) + .000907 * math.sin(2 * g)
    b = math.radians(breite)
    c = math.cos(math.radians(90.833)) / (math.cos(b) * math.cos(d)) - math.tan(b) * math.tan(d)
    if c <= -1:
        return 0, 1440
    if c >= 1:
        return 720, 720
    w = math.degrees(math.acos(c))
    mittag = 720 - 4 * laenge - zeit + verschiebung
    return round(mittag - 4 * w) % 1440, round(mittag + 4 * w) % 1440


def minuten(uhr):
    h, m = uhr.split(":")
    return int(h) * 60 + int(m)


def in_spanne(jetzt, von, bis):
    return von <= jetzt < bis if von <= bis else jetzt >= von or jetzt < bis


def nachtanteil(jetzt, von, bis, weich=30):
    """0 bei Tag, 1 in der Nacht; am Anfang und am Ende gleitet der Wert, damit es niemand als Sprung bemerkt."""
    if von == bis or not in_spanne(jetzt, von, bis):
        return 0.0
    weich = min(max(weich, 1), ((bis - von) % 1440) / 2)
    return min(1.0, ((jetzt - von) % 1440 + 1) / weich, ((bis - jetzt) % 1440) / weich)


def jetzt_in_minuten():
    j = datetime.datetime.now()
    return j.hour * 60 + j.minute
