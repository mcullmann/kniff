"""„Bemalen“: Pfeile, Text und Textmarker auf ein Bildschirmfoto oder ein anderes Bild malen, es zuschneiden und speichern.

Das geöffnete Bild bleibt, wie es ist; gespeichert wird daneben. In QML heißt dieses Objekt „D“, weil es sich die Bausteine mit „Dateien“ teilt.
Was gezeichnet wird, steht in malen.py.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QColorSpace, QGuiApplication, QIcon, QImage, QImageReader, QImageWriter, QPainter, QPen
from PyQt6.QtQml import QJSValue, QQmlApplicationEngine, qmlRegisterType
from PyQt6.QtQuick import QQuickPaintedItem

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import bilder, dateibilder, dateiverwalter, design, einstellungen, malen, skins, zuruf  # noqa: E402

# Kennung, Name, Zeichen, Taste, Erklärung, nur für Experten
WERKZEUGE = (
    ("wahl", "Auswählen", "zeiger", "A", "Etwas Gemaltes anklicken, verschieben, ändern oder löschen", False),
    ("pfeil", "Pfeil", "pfeil", "P", "Maustaste halten und dorthin ziehen, wo die Spitze hin soll", False),
    ("text", "Text", "text", "T", "Dorthin klicken, wo der Text stehen soll", False),
    ("marker", "Textmarker", "marker", "M", "Über den Text ziehen", False),
    ("stift", "Stift", "stift", "S", "Frei malen", False),
    ("rahmen", "Rahmen", "rahmen", "R", "Von einer Ecke zur anderen ziehen", False),
    ("verdecken", "Verdecken", "verdecken", "V", "Über Namen oder Nummern ziehen, die niemand lesen soll", False),
    ("schnitt", "Zuschneiden", "zuschneiden", "Z", "Den Teil markieren, der bleiben soll", False),
    ("linie", "Linie", "minus", "L", "Von einem Ende zum anderen ziehen", True),
    ("kreis", "Kreis", "kreis", "K", "Von einer Ecke zur anderen ziehen", True),
    ("nummer", "Nummer", "nummer", "N", "Jeder Klick setzt die nächste Zahl", True),
)
FARBEN = ("#e5342b", "#ff8a00", "#ffe032", "#2fa84f", "#2478e8", "#9444d8", "#191c22", "#ffffff")
STAERKEN = (("dünn", 3), ("mittel", 5), ("dick", 10))
VORGABEN = {"werkzeug": "pfeil", "farbe": FARBEN[0], "markerfarbe": FARBEN[2], "staerke": 5, "deckung": 100, "fuellen": False, "doppelt": False, "kasten": False, "fenster": [1100, 740]}
SCHREIBBAR = {"png": "png", "jpg": "jpg", "jpeg": "jpg", "webp": "webp"}
RAND = 26               # so viel Luft bleibt um das Bild
VERLAUF = 200           # so viele Schritte lassen sich zurücknehmen


def gueltige_werte(roh):
    aus = json.loads(json.dumps(VORGABEN))
    if isinstance(roh, dict):
        for k, v in roh.items():
            if k in VORGABEN and type(v) is type(VORGABEN[k]):
                aus[k] = v
    if aus["werkzeug"] not in [w[0] for w in WERKZEUGE] or aus["werkzeug"] in ("wahl", "schnitt"):
        aus["werkzeug"] = "pfeil"
    for k in ("farbe", "markerfarbe"):
        if not (len(aus[k]) == 7 and QColor(aus[k]).isValid()):
            aus[k] = VORGABEN[k]
    aus["staerke"], aus["deckung"] = min(max(aus["staerke"], 1), 40), min(max(aus["deckung"], 10), 100)
    if len(aus["fenster"]) != 2 or not all(type(x) is int and 300 < x < 20000 for x in aus["fenster"]):
        aus["fenster"] = list(VORGABEN["fenster"])
    return aus


def lade(pfad):
    """Das Bild aufrecht und in den üblichen Farben; ein Text, wenn es nicht geht."""
    l = QImageReader(str(pfad))
    l.setAutoTransform(True)
    l.setDecideFormatFromContent(True)
    bild = l.read()
    if bild.isNull():
        return None, "Dieses Bild ist zu groß." if l.size().isValid() and l.size().width() * l.size().height() > 60_000_000 else "Diese Datei ist kein Bild, das Rastona anzeigen kann."
    return in_srgb(bild), ""


def in_srgb(bild):
    f = bild.colorSpace()
    if f.isValid() and f != QColorSpace(QColorSpace.NamedColorSpace.SRgb):
        bild.convertToColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
    bild.setDevicePixelRatio(1)
    return bild


def freier_name(ordner, stamm, art):
    """Ein Name, den es noch nicht gibt; die leere Datei ist danach angelegt."""
    i = 1
    while True:
        p = Path(ordner) / f"{stamm}{f' {i}' if i > 1 else ''}.{art}"
        try:
            p.open("x").close()
            return p
        except FileExistsError:
            i += 1


def schreibe(bild, ziel, guete=90):
    """Erst vollständig daneben, dann an seinen Platz: Bricht das Schreiben ab, ist nichts Halbes da."""
    ziel = Path(ziel)
    art = SCHREIBBAR[ziel.suffix[1:].lower()]
    if art == "jpg" and bild.hasAlphaChannel():     # JPG kennt nichts Durchsichtiges, daraus würde Schwarz
        voll = QImage(bild.size(), QImage.Format.Format_RGB32)
        voll.fill(QColor("white"))
        m = QPainter(voll)
        m.drawImage(0, 0, bild)
        m.end()
        bild = voll
    teil = ziel.with_name(f".{ziel.name[:200]}.{os.getpid()}.teil")
    try:
        s = QImageWriter(str(teil), art.encode())
        if art != "png":
            s.setQuality(guete)
        if not s.write(bild):
            raise OSError(s.errorString())
        os.replace(teil, ziel)
    finally:
        teil.unlink(missing_ok=True)


class Blatt(QQuickPaintedItem):
    """Die Fläche mit dem Bild"""
    herr = None

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setAntialiasing(True)
        self.herr.neuZeichnen.connect(self.update)

    def geometryChange(self, neu, alt):
        super().geometryChange(neu, alt)
        self.herr.lege(neu.width(), neu.height(), self.window().effectiveDevicePixelRatio() if self.window() else 1)

    def paint(self, m):
        self.herr.zeichne(m)


class Bemalen(QObject):
    reihe = tuple(w[0] for w in WERKZEUGE)      # welche Werkzeuge in welcher Reihenfolge
    skinGeaendert = pyqtSignal()
    werteGeaendert = pyqtSignal()
    standGeaendert = pyqtSignal()
    tipptGeaendert = pyqtSignal()
    neuZeichnen = pyqtSignal()
    meldung = pyqtSignal(str, bool)
    _ruf = pyqtSignal(object)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._ruf.connect(lambda f: f(), Qt.ConnectionType.QueuedConnection)
        self.datei = einstellungen.ordner() / "bemalen.json"
        try:
            roh = json.loads(self.datei.read_text("utf-8"))
        except (OSError, ValueError):
            roh = {}
        self.e = gueltige_werte(roh)
        self.speicheruhr = QTimer(self, singleShot=True, interval=400)
        self.speicheruhr.timeout.connect(self.speichere_werte)
        self.schrift = design.schriftart()
        self.bastler, self.guete, self.fotoordner = False, 90, ""
        self.lies_skin()
        ordner = einstellungen.ordner()
        ordner.mkdir(parents=True, exist_ok=True)
        self.skinuhr = QTimer(self, singleShot=True, interval=250)
        self.skinuhr.timeout.connect(self.lies_skin)
        self.skinwache = Gio.File.new_for_path(str(ordner)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.skinwache.connect("changed", lambda _m, f, g, *_: any(x and x.get_basename() == "einstellungen.json" for x in (f, g)) and self.skinuhr.start())

        self.b, self.h, self.dichte = 0.0, 0.0, 1.0     # Größe der Fläche
        self.zoom, self.schub = 0.0, (0.0, 0.0)         # 0: ganzes Bild
        self.setze_bild(None)

    # ------------------------------------------------------------ Aussehen und Merken
    def lies_skin(self):
        e = einstellungen.Einstellungen()
        alle = skins.alle_skins()
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        f = dateiverwalter.farben(s)
        self.farben_ = {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": skins.tempo(s, e), "schrift": self.schrift, "ordner": f["akzent"]}
        self.bastler = e["system"].get("rastona.erweitert") is True
        g, o = e["system"].get("foto.guete", 90), e["system"].get("foto.ordner", "")
        self.guete, self.fotoordner = g if type(g) is int and 30 <= g <= 100 else 90, o if isinstance(o, str) else ""
        self.werteGeaendert.emit()
        self.skinGeaendert.emit()

    farben = pyqtProperty("QVariant", lambda s: s.farben_, notify=skinGeaendert)
    ordnerfarben = pyqtProperty("QVariant", lambda s: {}, constant=True)
    toene = pyqtProperty("QVariant", lambda s: list(FARBEN), constant=True)
    staerken = pyqtProperty("QVariant", lambda s: [{"name": n, "wert": w} for n, w in STAERKEN], constant=True)

    @pyqtProperty("QVariant", notify=werteGeaendert)
    def werkzeuge(self):
        return [{"id": w[0], "name": w[1], "zeichen": w[2], "taste": w[3], "hilfe": w[4]} for w in sorted((w for w in WERKZEUGE if w[0] in self.reihe and (self.bastler or not w[5])), key=lambda w: self.reihe.index(w[0]))]

    @pyqtProperty("QVariant", notify=werteGeaendert)
    def werte(self):
        return {**self.e, "werkzeug": self.werkzeug, "bastler": self.bastler}

    @pyqtProperty(QRect, constant=True)
    def frei(self):
        return QGuiApplication.primaryScreen().availableGeometry()

    def speichere_werte(self):
        try:
            einstellungen.sichere(self.datei, self.e)
        except OSError as e:
            print("rastona: Einstellungen von Bemalen nicht gespeichert:", e)

    @pyqtSlot(str, "QVariant")
    def setze(self, k, v):
        """Farbe, Stärke und Ähnliches; ist etwas ausgewählt, ändert es sich mit."""
        v = v.toVariant() if isinstance(v, QJSValue) else v
        if k in ("staerke", "deckung"):
            v = round(v)
        if k == "fenster":
            v = [int(x) for x in v]
        if k == "farbe":
            if not QColor(v).isValid():
                return
            v = QColor(v).name()
            art = self.formen[self.wahl]["art"] if self.wahl >= 0 else self.werkzeug
            k = "markerfarbe" if art == "marker" else "farbe"
        neu = gueltige_werte({**self.e, k: v})
        if k not in VORGABEN or k == "werkzeug" or neu[k] != v:
            return
        self.e[k] = v
        self.speicheruhr.start()
        if self.wahl >= 0 and k != "fenster":
            f = self.formen[self.wahl]
            name = "farbe" if k == "markerfarbe" else k
            wert = {"staerke": lambda: float(v) * self.mass, "deckung": lambda: v / 100}.get(k, lambda: v)()
            if f[name] != wert:
                self.tue(self.formen[:self.wahl] + ({**f, name: wert},) + self.formen[self.wahl + 1:], zug=(name, self.wahl))
                if self.text:
                    self.text["form"] = self.formen[self.wahl]
        self.werteGeaendert.emit()
        if self.text:
            self.tipptGeaendert.emit()

    @pyqtSlot(str)
    def nimmWerkzeug(self, w):
        if w not in [x["id"] for x in self.werkzeuge] or not self.bild or w == self.werkzeug:
            return
        self.schreibeFertig(True)
        self.beende_zug()
        if self.werkzeug == "schnitt":
            self.schneide()
        self.werkzeug = w
        if w == "schnitt":
            self.rahmen = self.schnitt or (0, 0, self.bild.width(), self.bild.height())
            self.zoom, self.schub = 0.0, (0.0, 0.0)
        elif w != "wahl":
            self.e["werkzeug"] = w
            self.speicheruhr.start()
        self.waehle(-1)
        self.werteGeaendert.emit()
        self.standGeaendert.emit()
        self.skaliert = None
        self.neuZeichnen.emit()

    # ------------------------------------------------------------ Bild und Verlauf
    def setze_bild(self, bild, pfad=None, name=""):
        self.bild, self.pfad, self.name = bild, Path(pfad) if pfad else None, name
        self.formen, self.schnitt, self.wahl = (), None, -1
        self.verlauf, self.stelle, self.letzter_zug = [((), None)], 0, None
        self.gesichert, self.ziel, self.zielstand = self.verlauf[0], None, None
        self.zug, self.jetzt, self.text, self.rahmen = None, None, None, None
        self.fertig, self.skaliert, self.ohne = None, None, ()
        self.werkzeug = self.e["werkzeug"]
        self.mass = malen.masstab(bild.width(), bild.height()) if bild else 1.0
        self.zoom, self.schub = 0.0, (0.0, 0.0)
        self.werteGeaendert.emit()
        self.tipptGeaendert.emit()
        self.zeige()

    def zeige(self):
        self.fertig = self.skaliert = None
        self.standGeaendert.emit()
        self.neuZeichnen.emit()

    def tue(self, formen=None, schnitt=False, zug=None):
        """Ein Schritt, der sich zurücknehmen lässt. Gleicher zug hintereinander (Regler) zählt als ein Schritt."""
        neu = (self.formen if formen is None else tuple(formen), self.schnitt if schnitt is False else schnitt)
        if neu == (self.formen, self.schnitt):
            return
        if not (zug and zug == self.letzter_zug and self.verlauf[self.stelle] is not self.gesichert):
            self.stelle += 1
        self.verlauf[self.stelle:] = [neu]
        if len(self.verlauf) > VERLAUF + 1:
            del self.verlauf[0]
            self.stelle -= 1
        self.letzter_zug = zug
        self.formen, self.schnitt = neu
        self.wahl = min(self.wahl, len(self.formen) - 1)
        self.zeige()

    def gehe(self, um):
        self.beende_zug()
        self.schreibeFertig(False)
        if not self.bild or not 0 <= self.stelle + um < len(self.verlauf):
            return
        self.stelle += um
        self.formen, self.schnitt = self.verlauf[self.stelle]
        self.letzter_zug, self.wahl = None, -1
        if self.werkzeug == "schnitt":
            self.rahmen = self.schnitt or (0, 0, self.bild.width(), self.bild.height())
        self.zeige()

    @pyqtSlot()
    def nimmZurueck(self):
        self.gehe(-1)

    @pyqtSlot()
    def wiederhole(self):
        self.gehe(1)

    def geaendert(self):
        return bool(self.bild) and self.verlauf[self.stelle] is not self.gesichert and (self.verlauf[self.stelle] != ((), None) or self.gesichert is not self.verlauf[0])

    @pyqtProperty("QVariant", notify=standGeaendert)
    def stand(self):
        g = self.schnitt or ((0, 0, self.bild.width(), self.bild.height()) if self.bild else (0, 0, 0, 0))
        if self.werkzeug == "schnitt" and self.rahmen:
            g = tuple(round(x) for x in self.rahmen)
        f = self.formen[self.wahl] if self.wahl >= 0 else None
        return {"da": bool(self.bild), "name": self.ziel.name if self.ziel else self.name, "zurueck": self.stelle > 0, "vor": self.stelle < len(self.verlauf) - 1, "geaendert": self.geaendert(),
                "masse": f"{g[2]} × {g[3]}", "gewaehlt": f["art"] if f else "", "zoom": round(self.ansicht()[0] * 100) if self.bild else 100, "passt": not self.zoom,
                "original": bool(self.pfad and self.pfad.suffix[1:].lower() in SCHREIBBAR)}

    # ------------------------------------------------------------ Was man sieht
    @pyqtSlot(float, float, float)
    def lege(self, b, h, dichte):
        if (b, h, dichte) != (self.b, self.h, self.dichte):
            self.b, self.h, self.dichte = b, h, dichte
            self.skaliert = None
            self.standGeaendert.emit()
            self.tipptGeaendert.emit()
            self.neuZeichnen.emit()

    def sichtbar(self):
        """Der Teil des Fotos, der zu sehen ist: beim Zuschneiden alles, sonst nur, was bleibt"""
        return self.schnitt if self.schnitt and self.werkzeug != "schnitt" else (0, 0, self.bild.width(), self.bild.height())

    def ansicht(self):
        """(Größe, x, y): Bildpunkt (0, 0) des Fotos liegt auf der Fläche bei x, y."""
        x, y, b, h = self.sichtbar()
        s = self.zoom or max(.01, min((self.b - 2 * RAND) / b, (self.h - 2 * RAND) / h, 1 / self.dichte))
        return s, (self.b - b * s) / 2 - x * s + self.schub[0], (self.h - h * s) / 2 - y * s + self.schub[1]

    def ins_bild(self, x, y):
        s, ox, oy = self.ansicht()
        return (x - ox) / s, (y - oy) / s

    @pyqtSlot(float, float, float)
    def vergroessere(self, um, x, y):
        """Um diesen Faktor, der Punkt unter der Maus bleibt stehen; 0 zeigt wieder alles."""
        if not self.bild or self.werkzeug == "schnitt" and um:
            return
        if not um:
            self.zoom, self.schub = 0.0, (0.0, 0.0)
        else:
            px, py = self.ins_bild(x, y)
            self.zoom = min(max(self.ansicht()[0] * um, .05), 16)
            s, ox, oy = self.ansicht()
            self.schub = (self.schub[0] + x - ox - px * s, self.schub[1] + y - oy - py * s)
            self.halte_im_blick()
        self.skaliert = None
        self.standGeaendert.emit()
        self.tipptGeaendert.emit()
        self.neuZeichnen.emit()

    def halte_im_blick(self):
        """Das Bild lässt sich nicht ganz aus dem Fenster schieben."""
        _, _, b, h = self.sichtbar()
        s = self.ansicht()[0]
        gx, gy = (max(0, (g * s - f) / 2 + RAND) for g, f in ((b, self.b), (h, self.h)))
        self.schub = (min(max(self.schub[0], -gx), gx), min(max(self.schub[1], -gy), gy))

    @pyqtSlot(float, float)
    def schiebe(self, dx, dy):
        if self.bild and self.zoom:
            self.schub = (self.schub[0] + dx, self.schub[1] + dy)
            self.halte_im_blick()
            self.tipptGeaendert.emit()
            self.neuZeichnen.emit()

    def zeichne(self, m):
        if not self.bild:
            return
        if self.fertig is None:
            self.fertig = malen.bemalt(self.bild, self.formen, self.schrift, self.ohne)
            self.skaliert = None
        s, ox, oy = self.ansicht()
        x, y, b, h = self.sichtbar()
        ziel = QRectF(ox + x * s, oy + y * s, b * s, h * s)
        m.save()
        m.setPen(Qt.PenStyle.NoPen)
        for i in range(6):          # weicher Schatten
            m.setBrush(QColor(0, 0, 0, 9))
            m.drawRoundedRect(ziel.adjusted(-i, -i + 2, i, i + 2), i, i)
        if self.bild.hasAlphaChannel():
            m.fillRect(ziel, QColor("white"))
        m.setClipRect(ziel)
        if s * self.dichte < 1:     # verkleinert: einmal sauber rechnen, dann nur noch hinlegen
            if self.skaliert is None:
                teil = self.fertig if (x, y, b, h) == (0, 0, self.bild.width(), self.bild.height()) else self.fertig.copy(x, y, b, h)
                self.skaliert = teil.scaled(QSize(max(1, round(b * s * self.dichte)), max(1, round(h * s * self.dichte))), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            m.drawImage(ziel, self.skaliert)
        else:
            m.drawImage(ziel, self.fertig, QRectF(x, y, b, h))
        if self.jetzt:
            m.translate(ox, oy)
            m.scale(s, s)
            malen.male(m, self.jetzt, self.bild, self.schrift)
        m.restore()
        m.setRenderHint(QPainter.RenderHint.Antialiasing)
        akzent = QColor(self.farben_["akzent"])
        if self.werkzeug == "schnitt" and self.rahmen:
            r = QRectF(ox + self.rahmen[0] * s, oy + self.rahmen[1] * s, self.rahmen[2] * s, self.rahmen[3] * s)
            for q in (QRectF(ziel.left(), ziel.top(), ziel.width(), r.top() - ziel.top()), QRectF(ziel.left(), r.bottom(), ziel.width(), ziel.bottom() - r.bottom()),
                      QRectF(ziel.left(), r.top(), r.left() - ziel.left(), r.height()), QRectF(r.right(), r.top(), ziel.right() - r.right(), r.height())):
                m.fillRect(q, QColor(0, 0, 0, 150))
            m.setBrush(Qt.BrushStyle.NoBrush)
            m.setPen(QPen(QColor(255, 255, 255, 90), 1))
            for i in (1, 2):
                m.drawLine(QPointF(r.x() + r.width() * i / 3, r.top()), QPointF(r.x() + r.width() * i / 3, r.bottom()))
                m.drawLine(QPointF(r.left(), r.y() + r.height() * i / 3), QPointF(r.right(), r.y() + r.height() * i / 3))
            m.setPen(QPen(akzent, 2))
            m.drawRect(r)
            self.zeichne_griffe(m, self.schnittgriffe(), akzent)
        f = self.gewaehlte()
        if f:
            k = malen.flaeche(f, self.schrift).boundingRect()
            m.setBrush(Qt.BrushStyle.NoBrush)
            m.setPen(QPen(akzent, 1.4, Qt.PenStyle.DashLine))
            m.drawRect(QRectF(ox + k.x() * s, oy + k.y() * s, k.width() * s, k.height() * s).adjusted(-5, -5, 5, 5))
            self.zeichne_griffe(m, [(ox + a * s, oy + c * s) for a, c in malen.griffe(f)], akzent)

    @staticmethod
    def zeichne_griffe(m, orte, akzent):
        m.setPen(QPen(akzent, 2))
        m.setBrush(QColor("white"))
        for x, y in orte:
            m.drawEllipse(QPointF(x, y), 6, 6)

    def gewaehlte(self):
        return None if self.wahl < 0 or self.text else self.jetzt if self.jetzt else self.formen[self.wahl]

    def schnittgriffe(self):
        """Acht Griffe auf der Fläche, reihum ab oben links"""
        s, ox, oy = self.ansicht()
        x, y, b, h = self.rahmen
        return [(ox + (x + b * u) * s, oy + (y + h * v) * s) for u, v in ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5))]

    # ------------------------------------------------------------ Maus
    def waehle(self, i):
        if i != self.wahl:
            self.wahl, self.letzter_zug = i, None
            self.standGeaendert.emit()
            self.neuZeichnen.emit()

    def neue_form(self, art, punkte, **mehr):
        e = self.e
        return malen.form(art, punkte, farbe=e["markerfarbe" if art == "marker" else "farbe"], staerke=float(e["staerke"]) * self.mass, deckung=e["deckung"] / 100 if self.bastler else 1.0,
                          **{k: e[k] and self.bastler for k in ("fuellen", "doppelt", "kasten")}, **mehr)

    @staticmethod
    def nah(orte, x, y):
        n = [((a - x) ** 2 + (b - y) ** 2, i) for i, (a, b) in enumerate(orte)]
        weit, i = min(n, default=(1e9, -1))
        return i if weit <= 13 ** 2 else -1

    @pyqtSlot(float, float)
    def druecke(self, x, y):
        if not self.bild:
            return
        if self.text:           # der Klick daneben beendet das Schreiben
            self.schreibeFertig(True)
            return
        self.beende_zug()
        s, ox, oy = self.ansicht()
        p, w = self.ins_bild(x, y), self.werkzeug
        self.zug = {"von": p, "maus": (x, y), "weit": False}
        if w == "schnitt":
            i, r = self.nah(self.schnittgriffe(), x, y), self.rahmen
            innen = r[0] < p[0] < r[0] + r[2] and r[1] < p[1] < r[1] + r[3]
            ganz = tuple(r) == (0, 0, self.bild.width(), self.bild.height())
            self.zug |= {"art": "griff" if i >= 0 else "schieben" if innen and not ganz else "neu", "griff": i, "rahmen": r}
        elif w == "wahl":
            if self.wahl >= 0:
                g = malen.griffe(self.formen[self.wahl])
                i = self.nah([(ox + a * s, oy + b * s) for a, b in g], x, y)
                if i >= 0:
                    self.zug |= {"art": "griff", "griff": i, "form": self.formen[self.wahl]}
                    return
            i = next((i for i in range(len(self.formen) - 1, -1, -1) if malen.trifft(self.formen[i], *p, 5 / s, self.schrift)), -1)
            self.waehle(i)
            self.zug = self.zug | {"art": "schieben", "form": self.formen[i]} if i >= 0 else {**self.zug, "art": "schwenk"} if self.zoom else None
        elif w == "text":
            self.zug = None
            f = self.neue_form("text", [p])
            self.beginne_text({**f, "punkte": ((p[0], p[1] - malen.schriftgroesse(f["staerke"]) * .6),)}, -1)
        elif w == "nummer":
            self.zug = None
            self.tue(self.formen + (self.neue_form("nummer", [p], nr=max((f["nr"] for f in self.formen), default=0) + 1),))
        else:
            self.zug["art"] = "malen"
            self.jetzt = self.neue_form(w, [p, p])
            self.neuZeichnen.emit()

    @pyqtSlot(float, float, bool)
    def ziehe(self, x, y, gerade):
        z = self.zug
        if not z:
            return
        if not z["weit"]:
            if abs(x - z["maus"][0]) + abs(y - z["maus"][1]) < 4:
                return
            z["weit"] = True
            if z["art"] in ("griff", "schieben") and "form" in z:       # solange sie wandert, liegt die Form obenauf
                self.ohne, self.fertig = (self.wahl,), None
        p, von = self.ins_bild(x, y), z["von"]
        dx, dy = p[0] - von[0], p[1] - von[1]
        if z["art"] == "schwenk":
            self.schiebe(x - z["maus"][0], y - z["maus"][1])
            z["maus"] = (x, y)
            return
        if "rahmen" in z:
            self.rahmen = self.neuer_rahmen(z, p, dx, dy, gerade)
            self.standGeaendert.emit()
        elif z["art"] == "malen":
            f = self.jetzt
            if f["art"] in malen.WEG and not (gerade and f["art"] == "marker"):
                a = f["punkte"][-1]
                if (a[0] - p[0]) ** 2 + (a[1] - p[1]) ** 2 < 2:
                    return
                self.jetzt = {**f, "punkte": (f["punkte"] if len(f["punkte"]) > 2 or f["punkte"][0] != f["punkte"][1] else f["punkte"][:1]) + (p,)}
            else:
                self.jetzt = {**f, "punkte": (von, malen.gerastet(f["art"], von, p) if gerade else p)}
        elif z["art"] == "griff":
            f = z["form"]
            if gerade:
                fest = malen.griffe(f)[1 - z["griff"] if len(malen.griffe(f)) == 2 else (z["griff"] + 2) % 4]
                p = malen.gerastet(f["art"], fest, p)
            self.jetzt = malen.am_griff(f, z["griff"], *p)
        else:
            self.jetzt = malen.verschoben(z["form"], dx, dy)
        self.neuZeichnen.emit()

    def neuer_rahmen(self, z, p, dx, dy, gerade):
        gb, gh = self.bild.width(), self.bild.height()
        x, y, b, h = z["rahmen"]
        if z["art"] == "schieben":
            return min(max(x + dx, 0), gb - b), min(max(y + dy, 0), gh - h), b, h
        px, py = min(max(p[0], 0), gb), min(max(p[1], 0), gh)
        if z["art"] == "neu":
            ax, ay = min(max(z["von"][0], 0), gb), min(max(z["von"][1], 0), gh)
            if gerade:
                px, py = malen.gerastet("rahmen", (ax, ay), (px, py))
        else:
            i = z["griff"]
            ax, bx = (x + b, px) if i in (0, 6, 7) else (x, px) if i in (2, 3, 4) else (x, x + b)
            ay, by = (y + h, py) if i in (0, 1, 2) else (y, py) if i in (4, 5, 6) else (y, y + h)
            px, py = bx, by
        x, y = min(ax, px), min(ay, py)
        return x, y, min(max(abs(px - ax), 4), gb - x), min(max(abs(py - ay), 4), gh - y)

    @pyqtSlot()
    def lasse(self):
        z, f = self.zug, self.jetzt
        self.zug = None
        if not z:
            return
        self.jetzt = None
        if self.ohne:
            self.ohne, self.fertig = (), None
        if z["art"] == "malen":
            if z["weit"]:
                if f["art"] == "marker":
                    f = {**f, "punkte": tuple(malen.begradigt(f["punkte"], malen.markerdicke(f["staerke"])))}
                self.tue(self.formen + (f,))
            elif f["art"] == "stift":
                self.tue(self.formen + (f,))
            else:
                self.meldung.emit("Halte die Maustaste gedrückt und zieh.", False)
        elif f and z["weit"]:
            self.tue(self.formen[:self.wahl] + (f,) + self.formen[self.wahl + 1:])
        self.neuZeichnen.emit()

    def beende_zug(self):
        """Bricht ab, was die Maus gerade tut, ohne es zu übernehmen."""
        if self.zug and "rahmen" in self.zug:
            self.rahmen = self.zug["rahmen"]
        if self.ohne or self.jetzt:
            self.ohne, self.jetzt, self.fertig = (), None, None
            self.neuZeichnen.emit()
        self.zug = None

    @pyqtSlot(float, float, result=str)
    def zeiger(self, x, y):
        """Welcher Mauszeiger hier passt"""
        if not self.bild:
            return ""
        if self.werkzeug == "schnitt":
            i = self.nah(self.schnittgriffe(), x, y)
            return "kreuz" if i < 0 else ("schraeg1", "hoch", "schraeg2", "quer")[i % 4]
        if self.werkzeug != "wahl":
            return "text" if self.werkzeug == "text" else "kreuz"
        s, ox, oy = self.ansicht()
        if self.wahl >= 0 and self.nah([(ox + a * s, oy + b * s) for a, b in malen.griffe(self.formen[self.wahl])], x, y) >= 0:
            return "hand"
        p = self.ins_bild(x, y)
        return "schieben" if any(malen.trifft(f, *p, 5 / s, self.schrift) for f in self.formen) else ""

    # ------------------------------------------------------------ Text
    def beginne_text(self, f, stelle):
        self.text = {"form": f, "stelle": stelle, "eingabe": f["text"]}
        if stelle >= 0:
            self.ohne, self.fertig = (stelle,), None
            self.neuZeichnen.emit()
        self.tipptGeaendert.emit()

    @pyqtProperty("QVariant", notify=tipptGeaendert)
    def tippt(self):
        """Das Schreibfeld auf dem Bild; leer, wenn gerade niemand schreibt"""
        if not self.text:
            return None
        f, (s, ox, oy) = self.text["form"], self.ansicht()
        if self.text["stelle"] < 0:     # Farbe und Größe lassen sich beim Schreiben noch wechseln
            f = self.text["form"] = {**self.neue_form("text", f["punkte"])}
        return {"x": ox + f["punkte"][0][0] * s, "y": oy + f["punkte"][0][1] * s, "groesse": malen.schriftgroesse(f["staerke"]) * s, "farbe": f["farbe"], "hell": malen.helligkeit(f["farbe"]) > .62, "text": self.text["eingabe"]}

    @pyqtSlot(str)
    def tippe(self, text):
        if self.text:
            self.text["eingabe"] = text

    @pyqtSlot(bool)
    def schreibeFertig(self, gilt):
        t, self.text = self.text, None
        if not t:
            return
        self.ohne, self.fertig = (), None
        if gilt:
            text = "\n".join(z.rstrip() for z in t["eingabe"].replace("\t", "    ").split("\n")).strip("\n")
            f = {**t["form"], "text": text}
            i = t["stelle"]
            if i < 0 and text.strip():
                self.tue(self.formen + (f,))
            elif i >= 0:
                self.tue(self.formen[:i] + ((f,) if text.strip() else ()) + self.formen[i + 1:])
        self.tipptGeaendert.emit()
        self.neuZeichnen.emit()

    @pyqtSlot(float, float)
    def doppelt(self, x, y):
        """Doppelklick auf einen Text: weiterschreiben"""
        if self.bild and self.werkzeug == "wahl" and self.wahl >= 0 and self.formen[self.wahl]["art"] == "text":
            self.beende_zug()
            self.beginne_text(self.formen[self.wahl], self.wahl)

    # ------------------------------------------------------------ Auswahl und Zuschnitt
    @pyqtSlot()
    def loesche(self):
        if self.wahl >= 0 and not self.zug:
            i, self.wahl = self.wahl, -1
            self.tue(self.formen[:i] + self.formen[i + 1:])

    @pyqtSlot(int, int)
    def ruecke(self, dx, dy):
        if self.wahl >= 0 and not self.zug:
            i = self.wahl
            self.tue(self.formen[:i] + (malen.verschoben(self.formen[i], dx * self.mass, dy * self.mass),) + self.formen[i + 1:], zug=("ruecken", i))

    @pyqtSlot(result=bool)
    def brichAb(self):
        """Esc: das Nächstliegende beenden. Nein heißt: Es gab nichts."""
        if self.zug:
            self.beende_zug()
        elif self.werkzeug == "schnitt":
            self.rahmen = self.schnitt or (0, 0, self.bild.width(), self.bild.height())
            self.nimmWerkzeug("wahl")
        elif self.wahl >= 0:
            self.waehle(-1)
        else:
            return False
        self.neuZeichnen.emit()
        return True

    def schneide(self):
        if self.bild and self.rahmen:
            neu = malen.gueltiger_schnitt(self.rahmen, self.bild.width(), self.bild.height())
            self.rahmen = None
            self.zoom, self.schub = 0.0, (0.0, 0.0)
            self.tue(schnitt=neu)

    @pyqtSlot()
    def schnittFertig(self):
        if self.werkzeug == "schnitt":
            self.nimmWerkzeug("wahl")

    @pyqtSlot()
    def schnittGanz(self):
        if self.werkzeug == "schnitt":
            self.rahmen = (0, 0, self.bild.width(), self.bild.height())
            self.standGeaendert.emit()
            self.neuZeichnen.emit()

    # ------------------------------------------------------------ Speichern, Kopieren, Öffnen
    def ergebnis(self):
        self.schreibeFertig(True)
        self.beende_zug()
        if self.werkzeug == "schnitt":
            self.schnittFertig()
        return malen.beschnitten(malen.bemalt(self.bild, self.formen, self.schrift), self.schnitt)

    def ordner(self):
        return self.pfad.parent if self.pfad else bilder.fotoordner(self.fotoordner)

    @staticmethod
    def zustand(p):
        try:
            s = p.stat()
            return s.st_ino, s.st_mtime_ns, s.st_size
        except OSError:
            return None

    @pyqtSlot(result=bool)
    def speichere(self):
        """Neben das Original; weiteres Speichern erneuert dieselbe Datei, solange sie niemand sonst geändert hat."""
        if not self.bild:
            return False
        bild = self.ergebnis()
        art = SCHREIBBAR.get(self.pfad.suffix[1:].lower(), "png") if self.pfad else "png"
        stamm = f"{self.pfad.stem} bemalt" if self.pfad and not self.pfad.stem.endswith("bemalt") else self.pfad.stem if self.pfad else time.strftime("Bild %Y-%m-%d %H-%M-%S")
        eigen = self.ziel and self.zielstand and self.zustand(self.ziel) == self.zielstand
        grund = ""
        for ordner in dict.fromkeys((self.ziel.parent if eigen else self.ordner(), bilder.fotoordner(self.fotoordner))):
            neu = None
            try:
                ordner.mkdir(parents=True, exist_ok=True)
                neu = None if eigen else freier_name(ordner, stamm, art)
                schreibe(bild, neu or self.ziel, self.guete)
            except OSError as f:
                if neu:
                    neu.unlink(missing_ok=True)
                grund, eigen = f.strerror or str(f), None
                continue
            self.gemerkt(neu or self.ziel)
            self.meldung.emit(f"Gespeichert als „{self.ziel.name}“" + (". Das Original bleibt." if self.pfad and ordner == self.pfad.parent else f" in „{ordner.name}“."), False)
            return True
        self.meldung.emit(f"Das Speichern hat nicht geklappt: {grund}", False)
        return False

    def gemerkt(self, ziel):
        self.ziel, self.zielstand, self.gesichert = ziel, self.zustand(ziel), self.verlauf[self.stelle]
        self.letzter_zug = None
        self.standGeaendert.emit()

    @pyqtSlot()
    def ersetzeOriginal(self):
        """Für Experten: Das Original wandert in den Papierkorb, das bemalte Bild bekommt seinen Namen."""
        if not self.bild or not self.pfad or self.pfad.suffix[1:].lower() not in SCHREIBBAR:
            return
        ziel, bild = self.pfad, self.ergebnis()
        halb = ziel.with_name(f".{ziel.stem[:180]}.neu{ziel.suffix}")
        try:
            schreibe(bild, halb, self.guete)        # erst wenn das neue Bild sicher da ist, geht das alte
            try:
                if ziel.exists():
                    Gio.File.new_for_path(str(ziel)).trash(None)
                try:
                    os.link(halb, ziel)             # überschreibt nie, was inzwischen dort liegt
                except FileExistsError:
                    raise
                except OSError:                     # USB-Sticks kennen keine zweiten Namen
                    os.rename(halb, ziel)
            finally:
                halb.unlink(missing_ok=True)
        except (OSError, GLib.Error) as f:
            self.meldung.emit(f"Das hat nicht geklappt: {getattr(f, 'message', '') or getattr(f, 'strerror', '') or f}", False)
            return
        self.gemerkt(ziel)
        self.meldung.emit("Ersetzt. Das alte Bild liegt im Papierkorb.", False)

    @pyqtSlot()
    def speichereUnter(self):
        """Für Experten: Ordner wählen"""
        def da(wo):
            if not wo:
                return
            neu = None
            try:
                art = SCHREIBBAR.get(self.pfad.suffix[1:].lower(), "png") if self.pfad else "png"
                bild = self.ergebnis()
                neu = freier_name(wo, self.pfad.stem if self.pfad else time.strftime("Bild %Y-%m-%d %H-%M-%S"), art)
                schreibe(bild, neu, self.guete)
            except OSError as f:
                if neu:
                    neu.unlink(missing_ok=True)
                self.meldung.emit(f"Das Speichern hat nicht geklappt: {f.strerror or f}", False)
                return
            self.gemerkt(neu)
            self.meldung.emit(f"Gespeichert als „{neu.name}“ in „{neu.parent.name}“.", False)
        if self.bild:
            self.frage(["--directory", "--title=Wohin mit dem Bild?", f"--filename={self.ordner()}/"], da)

    @pyqtSlot()
    def kopiere(self):
        if self.bild:
            self.app.clipboard().setImage(self.ergebnis())
            self.meldung.emit("Kopiert. Einfügen mit Strg+V.", False)

    def frage(self, a, dann):
        def arbeit():
            try:
                aus = subprocess.run(["zenity", "--file-selection", *a], capture_output=True, text=True, check=False).stdout.rstrip("\n")
            except OSError:
                self._ruf.emit(lambda: self.meldung.emit("Dafür fehlt das Programm „zenity“ aus der Softwareverwaltung.", False))
                return
            self._ruf.emit(lambda: dann(aus))
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtSlot()
    def oeffneWahl(self):
        self.frage(["--title=Bild wählen", f"--filename={bilder.fotoordner(self.fotoordner)}/", "--file-filter=Bilder | *.png *.jpg *.jpeg *.webp *.bmp *.gif *.PNG *.JPG *.JPEG"], lambda p: p and self.oeffne(p))

    @pyqtSlot(str)
    def oeffne(self, p):
        p = QUrl(p).toLocalFile() if p.startswith("file:") else p
        if self.geaendert():
            self.meldung.emit("Speichere erst dieses Bild.", False)
            return
        bild, grund = lade(p)
        if bild is None:
            self.meldung.emit(grund, False)
            return
        self.setze_bild(bild, os.path.abspath(p), os.path.basename(p))

    @pyqtSlot()
    def fuegeEin(self):
        if self.bild:
            return
        bild = self.app.clipboard().image()
        if bild.isNull():
            self.meldung.emit("Du hast noch kein Bild kopiert.", False)
        else:
            self.setze_bild(in_srgb(bild), None, "Kopiertes Bild")

    @pyqtSlot()
    def fotografiere(self):
        subprocess.Popen([*zuruf.rastona(), "tue", "bemalen"], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)
        QTimer.singleShot(0, self.app.quit)


def main(a):
    if len(a) > 1 or a and a[0].startswith("-"):
        print("Aufruf: rastona bemalen [BILD]", file=sys.stderr)
        return 1
    pfad = QUrl(a[0]).toLocalFile() if a and a[0].startswith("file:") else os.path.abspath(a[0]) if a else ""
    if pfad and not os.path.isfile(pfad):
        print(f"Dieses Bild gibt es nicht: {pfad}", file=sys.stderr)
        return 1
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    os.environ["QSG_RENDER_LOOP"] = "basic"         # Die Fläche zeichnet Python; ein eigener Zeichenfaden könnte sich mit ihm gegenseitig aufhalten.
    app = QGuiApplication([sys.argv[0], "-name", "rastona-bemalen"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE", "QSG_RENDER_LOOP", "PYTHONPATH", "PYTHONNOUSERSITE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-bemalen")
    app.setDesktopFileName("rastona-bemalen")
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-bemalen.svg"), Path(__file__).parent.parent / "paket/rastona-bemalen.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.exit(0))     # quit() ließe das Fenster erst nachfragen
    puls = QTimer(interval=1000)     # damit Python Signale auch bearbeitet, wenn sonst nichts geschieht
    puls.timeout.connect(lambda: None)
    puls.start()
    d = Bemalen(app)
    schrift = app.font()
    schrift.setFamily(d.schrift)
    app.setFont(schrift)
    Blatt.herr = d
    qmlRegisterType(Blatt, "Rastona.Bemalen", 1, 0, "Blatt")
    from . import gleiten
    gleiten.klinge_aus(app)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", d)
    if pfad:
        d.oeffne(pfad)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/bemalen/Bemalen.qml")))
    if not maschine.rootObjects():
        return 3
    if pfad and not d.bild:
        d.meldung.emit(lade(pfad)[1], False)
    code = app.exec()
    if d.speicheruhr.isActive():
        d.speichere_werte()
    del maschine
    sys.stdout.flush()
    return code
