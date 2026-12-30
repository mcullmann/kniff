"""Bilder für bewegte Hintergründe: die Ebenen der Skin-Bilder und kleine Zeichnungen wie Schneeflocken.

Alles ist selbst gezeichnet. Wie sich die Ebenen bewegen, steht in daten/bewegung.json; die Bewegung selbst macht qml/Bewegt.qml.
"""
import functools
import json
import math
import re
import xml.etree.ElementTree as ET

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from .skins import DATEN

SZENEN = json.loads((DATEN / "bewegung.json").read_text("utf-8"))
SVG = "http://www.w3.org/2000/svg"
VERLAEUFE = {f"{{{SVG}}}{n}" for n in ("defs", "linearGradient", "radialGradient")}
MASS = 1440, 900        # in diesem Maß sind alle Hintergrundbilder gezeichnet


@functools.lru_cache(4)
def zeichnung(skin):
    """Die Elemente eines Hintergrundbilds als Text, dazu die Nummern der Farbverläufe."""
    wurzel = ET.parse(DATEN / f"skins/hintergrund/{skin}.svg").getroot()
    ET.register_namespace("", SVG)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")      # Qt erkennt eingebettete Bilder nur an genau diesem Kürzel.
    return [ET.tostring(e, "unicode") for e in wurzel], {i for i, e in enumerate(wurzel) if e.tag in VERLAEUFE}


def svg(skin, teile, kasten, breite, hoehe):
    elemente, verlaeufe = zeichnung(skin)
    inhalt = "".join(e for i, e in enumerate(elemente) if i in verlaeufe or i in teile)
    return f'<svg xmlns="{SVG}" width="{breite}" height="{hoehe}" viewBox="{" ".join(map(str, kasten))}">{inhalt}</svg>'.encode()


def rest(skin):
    """Was sich nicht bewegt und deshalb als Grund liegen bleibt: alle Elemente, die zu keiner Ebene gehören."""
    elemente, verlaeufe = zeichnung(skin)
    bewegt = {t for e in SZENEN[skin]["ebenen"] for t in e["teile"]}
    return [i for i in range(len(elemente)) if i not in verlaeufe | bewegt]


def ebene(skin, nr, breite):
    """Ein Teil des Hintergrundbilds für sich allein. nr -1: der ruhende Grund. breite: wie viele Bildpunkte die ganzen 1440 Einheiten bekommen."""
    if skin not in SZENEN or not -1 <= nr < len(SZENEN[skin]["ebenen"]):
        return QImage()
    e = SZENEN[skin]["ebenen"][nr] if nr >= 0 else {"teile": rest(skin), "kasten": (0, 0, *MASS)}
    m = min(max(breite, 160), 3840) / MASS[0]
    b, h = max(1, round(e["kasten"][2] * m)), max(1, round(e["kasten"][3] * m))
    return QImage.fromData(svg(skin, e["teile"], e["kasten"], b, h), "SVG").convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


# ---------------------------------------------------------------- Kleine Zeichnungen
def leer(b, h):
    bild = QImage(b, h, QImage.Format.Format_ARGB32_Premultiplied)
    bild.fill(0)
    p = QPainter(bild)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    return bild, p


def mit(farbe, deck):
    c = QColor(farbe)
    c.setAlphaF(deck)
    return c


def licht(farbe):
    """Ein weicher Lichtpunkt mit hellem Kern."""
    bild, p = leer(96, 96)
    g = QRadialGradient(QPointF(48, 48), 48)
    for stelle, f in ((0, mit("#ffffff", .95)), (.12, mit(QColor(farbe).lighter(140), .85)), (.35, mit(farbe, .28)), (1, mit(farbe, 0))):
        g.setColorAt(stelle, f)
    p.fillRect(bild.rect(), QBrush(g))
    p.end()
    return bild


def flocke(farbe):
    bild, p = leer(32, 32)
    g = QRadialGradient(QPointF(16, 16), 15)
    # weiß mit einem Hauch Farbe am Rand, damit sie auch vor hellen Bildern zu sehen ist
    for stelle, f in ((0, mit("#ffffff", .95)), (.55, mit("#ffffff", .85)), (.75, mit(farbe, .6)), (1, mit(farbe, 0))):
        g.setColorAt(stelle, f)
    p.fillRect(bild.rect(), QBrush(g))
    p.end()
    return bild


def blase(farbe):
    """Eine Seifenblase: fast durchsichtig, heller Rand, ein Glanzpunkt."""
    bild, p = leer(128, 128)
    g = QRadialGradient(QPointF(64, 64), 60)
    for stelle, f in ((0, mit("#ffffff", .03)), (.75, mit(farbe, .1)), (.94, mit("#ffffff", .42)), (1, mit("#ffffff", 0))):
        g.setColorAt(stelle, f)
    p.setBrush(QBrush(g))
    p.drawEllipse(QRectF(4, 4, 120, 120))
    p.setBrush(mit("#ffffff", .7))
    p.translate(42, 38)
    p.rotate(-40)
    p.drawEllipse(QRectF(-13, -6, 26, 12))
    p.end()
    return bild


def blatt(farbe):
    bild, p = leer(64, 64)
    form = QPainterPath(QPointF(8, 56))
    form.cubicTo(QPointF(4, 24), QPointF(26, 6), QPointF(58, 6))
    form.cubicTo(QPointF(58, 38), QPointF(40, 60), QPointF(8, 56))
    p.fillPath(form, QColor(farbe))
    p.setPen(QPen(mit(QColor(farbe).darker(150), .7), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(4, 60), QPointF(46, 18))
    p.end()
    return bild


def schweif(farbe):
    """Eine Sternschnuppe, die nach rechts fliegt."""
    bild, p = leer(256, 8)
    g = QLinearGradient(0, 0, 256, 0)
    g.setColorAt(0, mit(farbe, 0))
    g.setColorAt(1, mit("#ffffff", .95))
    p.setBrush(QBrush(g))
    p.drawPolygon(QPointF(0, 4), QPointF(252, 1.5), QPointF(255, 4), QPointF(252, 6.5))
    p.end()
    return bild


def welle(farbe, nr):
    """Eine leuchtende Linie, die rechts so aufhört, wie sie links anfängt; darunter läuft ein Schein aus."""
    b, h = 1440, 320
    bild, p = leer(b, h)
    n = int(nr) % 3

    def y(x):
        w = 2 * math.pi * x / b
        return 110 + 46 * math.sin(w * (n + 1) + n) + 20 * math.sin(w * (n + 3) + 2 * n)
    linie = QPainterPath(QPointF(0, y(0)))
    for x in range(8, b + 1, 8):
        linie.lineTo(QPointF(x, y(x)))
    flaeche = QPainterPath(linie)
    flaeche.lineTo(QPointF(b, h))
    flaeche.lineTo(QPointF(0, h))
    g = QLinearGradient(0, 40, 0, h)
    g.setColorAt(0, mit(farbe, .3))
    g.setColorAt(1, mit(farbe, 0))
    p.fillPath(flaeche, QBrush(g))
    for dicke, deck in ((9, .12), (4.5, .22), (1.8, .9)):
        p.setPen(QPen(mit(QColor(farbe).lighter(130), deck), dicke))
        p.drawPath(linie)
    p.end()
    return bild


def schleier(farbe, nr):
    """Ein Vorhang aus Polarlicht aus vielen senkrechten Streifen. Auch er passt an seinen Enden zusammen."""
    b, h = 720, 256
    bild, p = leer(b, h)
    n = int(nr) % 3
    unten = QColor(farbe)
    oben = QColor.fromHsvF((unten.hsvHueF() + .14) % 1, .7, 1)
    for x in range(0, b, 2):
        w = 2 * math.pi * x / b
        fuss = 176 + 34 * math.sin(w * (n + 1) + n) + 16 * math.sin(w * (n + 4))
        hell = .55 + .28 * math.sin(w * (5 + n) + n) + .17 * math.sin(w * (13 + 2 * n))
        g = QLinearGradient(0, 0, 0, fuss + 34)
        for stelle, f in ((0, mit(oben, 0)), (.45, mit(oben, .16 * hell)), (.84, mit(unten, .62 * hell)), (1, mit(unten, 0))):
            g.setColorAt(stelle, f)
        p.fillRect(QRectF(x, 0, 2, fuss + 34), QBrush(g))
    p.end()
    return bild


ZEICHNUNGEN = {"licht": licht, "flocke": flocke, "blase": blase, "blatt": blatt, "schweif": schweif, "welle": welle, "schleier": schleier}


def bild(teile):
    """Für image://rastona/bewegt/NAME/FARBE[/NR]"""
    if teile[0] == "ebene":
        return ebene(teile[1], int(teile[2]), int(teile[3]))
    if teile[0] not in ZEICHNUNGEN or not re.fullmatch(r"[0-9a-f]{6}", teile[1]):
        return QImage()
    return ZEICHNUNGEN[teile[0]]("#" + teile[1], *teile[2:3])
