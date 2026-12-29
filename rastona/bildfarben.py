"""Farben aus dem Hintergrundbild: Welche Farben prägen ein Foto, und wie sieht der Skin damit aus?

Gerechnet wird in OKLCH (Helligkeit, Buntheit, Farbwinkel). Leiste und Fenstertitel behalten die Helligkeit, die der Skin
für sie vorsieht, und übernehmen nur den Farbton; ein heller Skin bleibt also hell. Den Kontrast der Schrift stellt
skins.anwenden() her. Durchscheinende Leisten werden so weit gedeckt, dass die Schrift auch über der ungünstigsten Stelle
des Bildes lesbar ist.
"""
import math

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QImageReader

from . import skins

FAECHER = 36            # Farbkreis in Schritten von 10 Grad
HOECHSTENS = 5
ZEILEN = (.33, .5, .72)  # in dieser Höhe der Leiste steht Schrift
BUNT = .035             # darunter gilt eine Farbe als grau
FARBEN = ("akzent", "leistenfarbe", "titelfarbe", "lichtfarbe", "mausfarbe")      # Optionen eines Skins, die das Bild bestimmt


def linear(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def nach_oklch(r, g, b):
    """0 bis 255 je Kanal -> Helligkeit 0 bis 1, Buntheit, Winkel in Grad"""
    r, g, b = (linear(v / 255) for v in (r, g, b))
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    x, y = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .8086757660 * s
    return .2104542553 * l + .7936177850 * m - .0040720468 * s, math.hypot(x, y), math.degrees(math.atan2(y, x)) % 360


def aus_oklch(hell, bunt, winkel):
    """Als #rrggbb. Ist die Farbe bunter, als ein Bildschirm zeigen kann, sinkt nur die Buntheit."""
    hell = min(max(hell, 0), 1)
    for i in range(41):
        c = bunt * (1 - i / 40)
        x, y = c * math.cos(math.radians(winkel)), c * math.sin(math.radians(winkel))
        l, m, s = (hell + .3963377774 * x + .2158037573 * y) ** 3, (hell - .1055613458 * x - .0638541728 * y) ** 3, (hell - .0894841775 * x - 1.2914855480 * y) ** 3
        k = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.7076147010 * s)
        if all(-.0005 <= v <= 1.0005 for v in k):
            break
    return "#" + "".join(f"{round(255 * (v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)):02x}" for v in (min(max(v, 0), 1) for v in k))


def zerlegt(farbe):
    return nach_oklch(*(int(farbe[i:i + 2], 16) for i in (1, 3, 5)))


def abstand(a, b):
    return abs((a - b + 180) % 360 - 180)


def punkte(bild):
    """Alle Bildpunkte als (r, g, b); was durchsichtig ist, zählt nicht."""
    b = bild.convertToFormat(QImage.Format.Format_RGBA8888)
    roh = b.constBits().asstring(b.sizeInBytes())
    return [(roh[i], roh[i + 1], roh[i + 2]) for i in range(0, len(roh) - 3, 4) if roh[i + 3] > 127]


def toene(liste):
    """Die prägenden Farben, die wichtigste zuerst; leer bei einem Bild fast ohne Farbe.

    Jeder Farbwinkel zählt mit seiner Fläche mal seiner Buntheit. Eine kleine kräftige Blüte kann so vor einer großen blassen Wand stehen.
    """
    fach = [[0.0] * 5 for _ in range(FAECHER)]      # Gewicht, Helligkeit, Buntheit, x, y
    for hell, bunt, winkel in (nach_oklch(*p) for p in liste):
        w = max(0, bunt - .02)
        if w and .12 < hell < .98:
            f = fach[int(winkel / 360 * FAECHER) % FAECHER]
            for i, v in enumerate((1, hell, bunt, math.cos(math.radians(winkel)), math.sin(math.radians(winkel)))):
                f[i] += w * v
    rund = [sum(fach[(i + d) % FAECHER][0] * g for d, g in ((-1, .5), (0, 1), (1, .5))) for i in range(FAECHER)]
    aus = []
    for i in sorted(range(FAECHER), key=rund.__getitem__, reverse=True):
        w, hell, bunt, x, y = (sum(fach[(i + d) % FAECHER][k] for d in (-1, 0, 1)) for k in range(5))
        if len(aus) == HOECHSTENS or w < .0012 * max(len(liste), 1) or rund[i] < max(rund) * .04:
            break
        winkel = math.degrees(math.atan2(y, x)) % 360
        if bunt / w >= BUNT and all(abstand(winkel, h) >= 32 for _, _, h in aus):
            aus.append((hell / w, bunt / w, winkel))
    return [aus_oklch(*t) for t in aus]


def lies(pfad):
    """(Farben, Felder): die prägenden Farben und das Bild in groben Feldern, an denen sich die Lesbarkeit misst."""
    l = QImageReader(str(pfad))
    l.setAutoTransform(True)
    if l.size().isValid():
        l.setScaledSize(l.size().scaled(QSize(96, 96), Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1)))
    bild = l.read()
    if bild.isNull():
        return [], []
    alle = punkte(bild)
    return toene(alle), alle


def werte(skin, eigene, gelesen, wie="alles", kraft=100, wahl=0):
    """Was an diesem Skin anders wird: {Option: Wert}. wahl: 0 für die wichtigste Farbe, sonst die Nummer der Farbe."""
    farben, felder = gelesen
    aus = {}
    if wie == "aus":
        return aus
    if farben:
        erste = farben[wahl - 1 if 0 < wahl <= len(farben) else 0]
        zweite = next((f for f in farben if f != erste), erste)
        k = kraft / 100
        hell, bunt, winkel = zerlegt(erste)
        aus["akzent"] = aus_oklch(min(max(hell, .5), .78), max(bunt, .11) * k, winkel)
    if farben and wie == "alles":
        alt = {**skins.standard(skin), **eigene}
        for option, ton, hoechstens in (("leistenfarbe", .055, .955), ("titelfarbe", .035, .97)):
            h, c, _ = zerlegt(alt[option])
            if h > .8:
                ton /= 2        # auf hellen Flächen wirkt dieselbe Buntheit viel greller
            # Reines Weiß trägt keine Farbe und wird deshalb eine Spur dunkler; eine schon bunte Leiste bleibt so bunt, wie sie ist.
            aus[option] = aus_oklch(min(h, hoechstens), max(c, min(ton, bunt)) * k, winkel)
        _, b2, w2 = zerlegt(zweite)
        aus["lichtfarbe"] = aus_oklch(.92, min(b2, .07) * k, w2)
        aus["mausfarbe"] = aus_oklch(.88, min(b2, .09) * k, w2)
    noetig = deckung(skin, {**eigene, **aus}, felder)
    return aus if noetig is None else {**aus, "deckkraft": noetig}


def auf_hoehe(stufen, t):
    """Farbe und Deckkraft eines Verlaufs an der Stelle t, von 0 (oben) bis 1 (unten)."""
    i = min(int(t * (len(stufen) - 1)), len(stufen) - 2)
    if i < 0:
        return skins.farbe(stufen[0])
    (a, da), (b, db), t = skins.farbe(stufen[i]), skins.farbe(stufen[i + 1]), t * (len(stufen) - 1) - i
    return skins.misch(a, b, t), da + (db - da) * t


def deckung(skin, w, felder):
    """Wie dicht eine durchscheinende Leiste sein muss, damit ihre Schrift überall lesbar ist; None: reicht schon."""
    if not felder:
        return None
    felder = set(felder)

    def lesbar(l):
        schrift = skins.helligkeit(l["text"])
        for t in ZEILEN:
            grund, dicht = auf_hoehe(l["fuellung"], t)
            if dicht == 1:
                hell = dunkel = skins.helligkeit(grund)
            else:       # Die Leuchtdichte ist eine Summe über die drei Kanäle; je Kanal genügt daher eine Tabelle.
                rot, gruen, blau = ([anteil * linear((v * (1 - dicht) + int(grund[i:i + 2], 16) * dicht) / 255) for v in range(256)]
                                    for i, anteil in ((1, .2126), (3, .7152), (5, .0722)))
                alle = [rot[r] + gruen[g] + blau[b] for r, g, b in felder]
                hell, dunkel = max(alle), min(alle)
            for hinten in (hell, dunkel):
                if (max(hinten, schrift) + .05) / (min(hinten, schrift) + .05) < 4.55:      # etwas mehr als 4,5, weil Farben beim Zeichnen gerundet werden
                    return False
        return True
    if lesbar(skins.anwenden(skin, w)["leiste"]):
        return None
    jetzt = {**skins.standard(skin), **w}["deckkraft"]
    return next((d for d in range(jetzt // 5 * 5 + 5, 100, 5) if lesbar(skins.anwenden(skin, {**w, "deckkraft": d})["leiste"])), 100)
