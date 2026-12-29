"""Was sich auf ein Bild malen lässt: Pfeile, Text, Textmarker und mehr. Reine Berechnung und Zeichnung, ohne Fenster.

Eine Form ist ein dict, das nach dem Anlegen niemand mehr ändert; so genügt es fürs Zurücknehmen, sich die alte Liste zu merken.
Alle Maße gelten in Bildpunkten des Fotos. Was hier gezeichnet wird, steht genauso in der gespeicherten Datei.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF

ZWEI = ("pfeil", "linie", "rahmen", "kreis", "verdecken")       # aus zwei Punkten, danach an Griffen veränderbar
WEG = ("stift", "marker")                                       # der Weg der Maus
PUNKT = ("text", "nummer")                                      # sitzt an einer Stelle
ARTEN = ZWEI + WEG + PUNKT
VORGABE = {"farbe": "#e5342b", "staerke": 5.0, "deckung": 1.0, "text": "", "nr": 0, "fuellen": False, "doppelt": False, "kasten": False}


def form(art, punkte, **mehr):
    if art not in ARTEN or set(mehr) - set(VORGABE):
        raise ValueError(f"Diese Form gibt es nicht: {art} {sorted(mehr)}")
    return {**VORGABE, **mehr, "art": art, "punkte": tuple((float(x), float(y)) for x, y in punkte)}


def masstab(breite, hoehe):
    """Auf großen Fotos wird alles dicker gezeichnet, sonst wäre es beim Ansehen kaum zu sehen."""
    return max(1.0, math.hypot(breite, hoehe) / 2300)


def kasten(f):
    """Das Rechteck zwischen den beiden Punkten"""
    (ax, ay), (bx, by) = f["punkte"][0], f["punkte"][-1]
    return QRectF(min(ax, bx), min(ay, by), abs(ax - bx), abs(ay - by))


def gerastet(art, a, b):
    """Mit gedrückter Umschalttaste: Pfeile in Schritten von 15 Grad, Rahmen als Quadrat."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if art in ("pfeil", "linie", "marker"):
        weit, winkel = math.hypot(dx, dy), round(math.atan2(dy, dx) / math.radians(15)) * math.radians(15)
        return a[0] + weit * math.cos(winkel), a[1] + weit * math.sin(winkel)
    g = max(abs(dx), abs(dy))
    return a[0] + math.copysign(g, dx), a[1] + math.copysign(g, dy)


def begradigt(punkte, dicke):
    """Ein Textmarker, der fast waagerecht geführt wurde, soll eine gerade Zeile ergeben."""
    ys = [y for _, y in punkte]
    xs = [x for x, _ in punkte]
    if max(ys) - min(ys) < dicke * .9 and max(xs) - min(xs) > 2 * (max(ys) - min(ys)):
        y = sum(ys) / len(ys)
        return [(min(xs), y), (max(xs), y)]
    return punkte


# ---------------------------------------------------------------- Umrisse
def schrift(f, familie=""):
    s = QFont(familie) if familie else QFont()
    s.setPixelSize(schriftgroesse(f["staerke"]))
    s.setWeight(QFont.Weight.Bold)
    return s


def schriftgroesse(staerke):
    return max(6, round(12 + staerke * 3.2))


def markerdicke(staerke):
    return 10 + staerke * 4


def textkasten(f, familie=""):
    m, zeilen = QFontMetricsF(schrift(f, familie)), f["text"].split("\n")
    x, y = f["punkte"][0]
    return QRectF(x, y, max(m.horizontalAdvance(z) for z in zeilen), m.height() * len(zeilen))


def polster(f):
    return schriftgroesse(f["staerke"]) * .32


def radius(f):
    return 12 + f["staerke"] * 2.6


def pfeilumriss(a, b, dicke, doppelt=False):
    """Hinten schmal, vorn kräftig, mit Spitze; doppelt: Spitzen an beiden Enden."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    weit = math.hypot(dx, dy) or 1
    kopf = min(dicke * 4.2, weit * (.45 if doppelt else .75))
    halb, schaft = kopf * .52, min(dicke, kopf * .4) / 2
    kerbe = kopf * .84
    if doppelt:
        punkte = [(0, 0), (kopf, halb), (kerbe, schaft), (weit - kerbe, schaft), (weit - kopf, halb), (weit, 0),
                  (weit - kopf, -halb), (weit - kerbe, -schaft), (kerbe, -schaft), (kopf, -halb)]
    else:
        punkte = [(0, schaft * .45), (weit - kerbe, schaft), (weit - kopf, halb), (weit, 0), (weit - kopf, -halb), (weit - kerbe, -schaft), (0, -schaft * .45)]
    c, s = dx / weit, dy / weit
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(a[0] + x * c - y * s, a[1] + x * s + y * c) for x, y in punkte]))
    p.closeSubpath()
    return p


def weg(punkte):
    """Der Weg der Maus, geglättet"""
    p = QPainterPath(QPointF(*punkte[0]))
    if len(punkte) < 3:
        p.lineTo(QPointF(*punkte[-1]) + (QPointF(.01, 0) if punkte[0] == punkte[-1] else QPointF()))
        return p
    for (x, y), (nx, ny) in zip(punkte[1:-1], punkte[2:]):
        p.quadTo(QPointF(x, y), QPointF((x + nx) / 2, (y + ny) / 2))
    p.lineTo(QPointF(*punkte[-1]))
    return p


def flaeche(f, familie=""):
    """Wo die Form liegt, zum Anklicken und Umranden"""
    a = f["art"]
    if a == "pfeil":
        return pfeilumriss(f["punkte"][0], f["punkte"][-1], f["staerke"] * 1.5, f["doppelt"])
    p = QPainterPath()
    if a == "text":
        q = polster(f) if f["kasten"] else 0
        p.addRect(textkasten(f, familie).adjusted(-q, -q * .5, q, q * .5))
    elif a == "nummer":
        p.addEllipse(QPointF(*f["punkte"][0]), radius(f), radius(f))
    elif a == "verdecken" or f["fuellen"] and a in ("rahmen", "kreis"):
        (p.addEllipse if a == "kreis" else p.addRect)(kasten(f))
    else:
        if a == "rahmen":
            p.addRect(kasten(f))
        elif a == "kreis":
            p.addEllipse(kasten(f))
        else:
            p = weg(f["punkte"])
        s = QPainterPathStroker()
        s.setWidth(markerdicke(f["staerke"]) if a == "marker" else f["staerke"])
        s.setCapStyle(Qt.PenCapStyle.RoundCap)
        return s.createStroke(p)
    return p


def trifft(f, x, y, spiel, familie=""):
    return flaeche(f, familie).intersects(QRectF(x - spiel, y - spiel, 2 * spiel, 2 * spiel))


def griffe(f):
    """Punkte, an denen sich die Form verändern lässt"""
    if f["art"] in ("pfeil", "linie"):
        return [f["punkte"][0], f["punkte"][-1]]
    if f["art"] in ZWEI:
        r = kasten(f)
        return [(r.left(), r.top()), (r.right(), r.top()), (r.right(), r.bottom()), (r.left(), r.bottom())]
    return []


def am_griff(f, i, x, y):
    """Die Form, nachdem Griff i an diese Stelle gezogen wurde"""
    if f["art"] in ("pfeil", "linie"):
        a, b = f["punkte"][0], f["punkte"][-1]
        return {**f, "punkte": ((x, y), b) if i == 0 else (a, (x, y))}
    return {**f, "punkte": (griffe(f)[(i + 2) % 4], (x, y))}


def verschoben(f, dx, dy):
    return {**f, "punkte": tuple((x + dx, y + dy) for x, y in f["punkte"])}


# ---------------------------------------------------------------- Zeichnen
def helligkeit(farbe):
    c = QColor(farbe)
    return (.299 * c.red() + .587 * c.green() + .114 * c.blue()) / 255


def gegen(farbe):
    """Der Rand hebt die Form von jedem Untergrund ab."""
    return QColor(255, 255, 255, 225) if helligkeit(farbe) < .75 else QColor(25, 28, 34, 215)


def mittel(bild, r):
    """Mittlere Farbe eines Ausschnitts oder nichts, wenn er leer ist"""
    r = r.intersected(bild.rect())
    if r.isEmpty():
        return None
    klein = bild.copy(r).scaled(8, 8, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p = [klein.pixelColor(x, y) for x in range(8) for y in range(8)]
    return QColor(*(sum(getattr(c, k)() for c in p) // 64 for k in ("red", "green", "blue")))


def verdecke(m, f, bild):
    """Kästchen wie bei einem unscharfen Bild. Ihre Farben stammen nur aus der Umgebung und dem Zufall:
    Aus echt verpixeltem Text lässt sich der Text manchmal zurückrechnen, hieraus nicht."""
    r = kasten(f).toAlignedRect().intersected(bild.rect())
    if r.isEmpty():
        return
    d = max(4, min(r.width(), r.height()) // 6)
    rand = [mittel(bild, q) for q in (QRect(r.x(), r.y() - d, r.width(), d), QRect(r.x(), r.bottom() + 1, r.width(), d), QRect(r.x() - d, r.y(), d, r.height()), QRect(r.right() + 1, r.y(), d, r.height()))]
    rand = [c for c in rand if c] or [QColor(128, 128, 128)]
    grund = [sum(getattr(c, k)() for c in rand) / len(rand) for k in ("red", "green", "blue")]
    dunkler = sum(grund) > 330
    g = min(max(6, round(min(r.width(), r.height()) / 3.5)), max(12, round(f["staerke"] * 5)))
    zufall = random.Random(f"{r.x()} {r.y()} {r.width()} {r.height()}")
    m.save()
    m.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    m.setClipRect(r, Qt.ClipOperation.IntersectClip)
    for y in range(r.top(), r.bottom() + 1, g):
        for x in range(r.left(), r.right() + 1, g):
            um = zufall.uniform(.08, .5)
            m.fillRect(x, y, g, g, QColor(*(round(c * (1 - um) + (0 if dunkler else 255) * um) for c in grund)))
    m.restore()


def male(m, f, bild, familie=""):
    """Zeichnet eine Form; bild ist das Foto darunter, ohne Bemalung."""
    a, dicke, farbe = f["art"], f["staerke"], QColor(f["farbe"])
    if a == "verdecken":
        verdecke(m, f, bild)
        return
    m.save()
    m.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    rund = (Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    halo = max(1.2, dicke * .28)
    if a == "marker":
        p = weg(f["punkte"])
        unter = mittel(bild, flaeche(f).boundingRect().toAlignedRect())
        if unter and helligkeit(unter) < .45:       # auf dunklem Grund bliebe vom Abdunkeln nichts zu sehen
            farbe.setAlphaF(.42 * f["deckung"])
        else:
            m.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            hell = 1 - .72 * f["deckung"]           # gemischt mit Weiß, damit auch Blau und Rot den Text lesbar lassen
            if helligkeit(farbe) < .7:
                farbe = QColor(*(round(c + (255 - c) * max(hell, .5)) for c in (farbe.red(), farbe.green(), farbe.blue())))
            else:
                farbe = QColor(*(round(c + (255 - c) * (1 - f["deckung"])) for c in (farbe.red(), farbe.green(), farbe.blue())))
        m.setPen(QPen(QBrush(farbe), markerdicke(dicke), Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap if len(f["punkte"]) == 2 and f["punkte"][0] != f["punkte"][1] else Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        m.drawPath(p)
        m.restore()
        return
    m.setOpacity(m.opacity() * f["deckung"])
    if a == "pfeil":
        p = flaeche(f)
        m.setPen(QPen(QBrush(gegen(farbe)), halo * 2, *rund))
        m.drawPath(p)
        m.setPen(QPen(QBrush(farbe), dicke * .25, *rund))
        m.setBrush(farbe)
        m.drawPath(p)
    elif a == "text":
        r, s = textkasten(f, familie), schrift(f, familie)
        maß = QFontMetricsF(s)
        if f["kasten"]:
            q = polster(f)
            m.setPen(Qt.PenStyle.NoPen)
            m.setBrush(farbe)
            m.drawRoundedRect(r.adjusted(-q, -q * .5, q, q * .5), q, q)
            farbe = QColor("white") if helligkeit(farbe) < .62 else QColor("#191c22")
        m.setFont(s)
        for i, z in enumerate(f["text"].split("\n")):
            ort = QPointF(r.x(), r.y() + maß.ascent() + i * maß.height())
            if not f["kasten"]:
                p = QPainterPath()
                p.addText(ort, s, z)
                m.setBrush(Qt.BrushStyle.NoBrush)
                m.setPen(QPen(QBrush(gegen(farbe)), max(2.0, schriftgroesse(dicke) * .16), *rund))
                m.drawPath(p)
            m.setPen(farbe)
            m.drawText(ort, z)
    elif a == "nummer":
        o, r = QPointF(*f["punkte"][0]), radius(f)
        m.setPen(QPen(QBrush(gegen(farbe)), max(1.5, r * .12)))
        m.setBrush(farbe)
        m.drawEllipse(o, r, r)
        s = QFont(familie) if familie else QFont()
        s.setPixelSize(max(6, round(r * (1.2 if f["nr"] < 10 else .95))))
        s.setWeight(QFont.Weight.Bold)
        m.setFont(s)
        m.setPen(QColor("white") if helligkeit(farbe) < .62 else QColor("#191c22"))
        m.drawText(QRectF(o.x() - r, o.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, str(f["nr"]))
    else:
        p = QPainterPath()
        if a == "rahmen":
            p.addRoundedRect(kasten(f), min(dicke, 8), min(dicke, 8))
        elif a == "kreis":
            p.addEllipse(kasten(f))
        else:
            p = weg(f["punkte"])
        gefuellt = f["fuellen"] and a in ("rahmen", "kreis")
        if a != "stift" and not gefuellt:
            m.setPen(QPen(QBrush(gegen(farbe)), dicke + halo * 1.3, *rund))
            m.drawPath(p)
        if gefuellt:
            m.setBrush(farbe)
        m.setPen(QPen(QBrush(farbe), dicke, *rund))
        m.drawPath(p)
    m.restore()


def bemalt(bild, formen, familie="", ohne=()):
    """Das Foto mit allen Formen; ohne: Stellen in der Liste, die fehlen sollen"""
    aus = bild.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied if bild.hasAlphaChannel() else QImage.Format.Format_RGB32)
    if formen:
        m = QPainter(aus)
        for i, f in enumerate(formen):
            if i not in ohne:
                male(m, f, bild, familie)
        m.end()
    return aus


def beschnitten(bild, schnitt):
    return bild.copy(QRect(*schnitt)) if schnitt else bild


def gueltiger_schnitt(r, breite, hoehe):
    """Auf ganze Bildpunkte im Foto gebracht; nichts, wenn es das ganze Foto ist oder zu wenig übrig bliebe"""
    x, y = max(0, round(min(r[0], r[0] + r[2]))), max(0, round(min(r[1], r[1] + r[3])))
    b, h = min(breite, round(max(r[0], r[0] + r[2]))) - x, min(hoehe, round(max(r[1], r[1] + r[3]))) - y
    return None if b < 4 or h < 4 or (x, y, b, h) == (0, 0, breite, hoehe) else (x, y, b, h)
