"""Die Urkunde am Ende eines Kurses: einmal gezeichnet, als Bild fürs Fenster und als PDF zum Drucken."""
import datetime
import math
from pathlib import Path

from PyQt6.QtCore import QLocale, QMarginsF, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QImageReader, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF

BREIT, HOCH = 2970, 2100        # Zehntelmillimeter, A4 quer
TINTE, GOLD, BLAU = QColor("#26324a"), QColor("#e0a526"), QColor("#2f6fd0")


def stern(p, x, y, r, farbe):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(farbe)
    p.drawPolygon(QPolygonF([QPointF(x + (r if i % 2 == 0 else r * .45) * math.sin(math.pi * i / 5), y - (r if i % 2 == 0 else r * .45) * math.cos(math.pi * i / 5)) for i in range(10)]))


def schreibe(p, feld, text, groesse, farbe=TINTE, fett=False, mitte=True):
    """Passt der Text nicht in sein Feld, wird er kleiner."""
    f = QFont(p.font())
    f.setBold(fett)
    wie = (Qt.AlignmentFlag.AlignHCenter if mitte else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap
    while True:
        f.setPixelSize(int(groesse))
        p.setFont(f)
        r = p.boundingRect(feld, int(wie), text)
        if groesse < 24 or r.height() <= feld.height() and r.width() <= feld.width():
            break
        groesse *= .92
    p.setPen(farbe)
    p.drawText(feld, int(wie), text)


def male(p, a):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(QRectF(0, 0, BREIT, HOCH), QColor("#fffdf6"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(BLAU, 22))
    p.drawRoundedRect(QRectF(80, 80, BREIT - 160, HOCH - 160), 60, 60)
    p.setPen(QPen(GOLD, 7))
    p.drawRoundedRect(QRectF(115, 115, BREIT - 230, HOCH - 230), 44, 44)
    for x, y in ((230, 230), (BREIT - 230, 230), (230, HOCH - 230), (BREIT - 230, HOCH - 230)):
        stern(p, x, y, 62, GOLD)
    funki = QImageReader(str(Path(__file__).parent / "daten/funki.svg"))
    funki.setScaledSize(QSize(870, 972))
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(BREIT / 2 - 145, 165, 290, 324), funki.read())
    schreibe(p, QRectF(300, 510, BREIT - 600, 190), a["titel"], 165, BLAU, True)
    schreibe(p, QRectF(300, 715, BREIT - 600, 80), "Diese Urkunde bekommt", 58)
    schreibe(p, QRectF(300, 800, BREIT - 600, 200), a["name"], 150, TINTE, True)
    p.setPen(QPen(GOLD, 6))
    p.drawLine(QPointF(BREIT * .28, 1012), QPointF(BREIT * .72, 1012))
    schreibe(p, QRectF(300, 1035, BREIT - 600, 80), "Alle Kapitel gelesen und alle Übungen gelöst:", 54)
    schreibe(p, QRectF(330, 1130, BREIT - 660, 270), " · ".join(a["kapitel"]), 52)
    if a["spiel"]:
        text = f"{a['sterne']} von {a['moeglich']} Sternen"
        stern(p, BREIT / 2 - 440, 1482, 48, GOLD)
        stern(p, BREIT / 2 + 440, 1482, 48, GOLD)
        schreibe(p, QRectF(BREIT / 2 - 370, 1430, 740, 100), text, 62, TINTE, True)
    p.setPen(QPen(TINTE, 4))
    for x in (360, BREIT - 360 - 800):
        p.drawLine(QPointF(x, 1800), QPointF(x + 800, 1800))
    schreibe(p, QRectF(360, 1700, 800, 90), QLocale().toString(datetime.date.today(), QLocale.FormatType.LongFormat), 48)
    schreibe(p, QRectF(360, 1810, 800, 60), "Datum", 40)
    schreibe(p, QRectF(BREIT - 1160, 1810, 800, 60), "Unterschrift", 40)


def als_bild(a, breite):
    b = QImage(breite, breite * HOCH // BREIT, QImage.Format.Format_RGB32)
    p = QPainter(b)
    p.scale(breite / BREIT, breite / BREIT)
    male(p, a)
    p.end()
    return b


def als_pdf(a, datei):
    with open(datei, "xb"):     # nie etwas überschreiben
        pass
    s = QPdfWriter(str(datei))
    s.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Landscape, QMarginsF(0, 0, 0, 0)))
    s.setResolution(254)        # genau ein Zehntelmillimeter je Punkt
    s.setTitle(a["titel"])
    p = QPainter(s)
    male(p, a)
    p.end()
    del s
    if not Path(datei).stat().st_size:
        raise OSError(0, "Die Datei ist leer")
