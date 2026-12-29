"""Bewegter Hintergrund und Skin nach Tageszeit. Als „Grund“ in QML.

Beides ist ab Werk aus. Gründe zum Anhalten melden sich mit halte(); solange einer gilt, steht der Hintergrund still
und ein fälliger Skinwechsel wartet.
"""
import json
import os

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QImageReader
from Xlib.ext import screensaver

from . import bewegung, schirme

HELL, DUNKEL = "feinschliff", "lichtkante"      # wenn niemand etwas gewählt hat
TEXTE = {"spiel": "Der Spielmodus ist an.", "akku": "Der Rechner läuft gerade mit Akku.", "ruhe": "Unter „Leichter bedienen“ sind Bewegungen ausgeschaltet.",
         "gesperrt": "Der Bildschirm ist gesperrt.", "aus": "Der Bildschirm ist aus."}


def tagsueber(jetzt, art, sonne, von, bis):
    """Ist jetzt der helle Skin dran? sonne: Aufgang und Untergang, von/bis: eigene Uhrzeiten; alles in Minuten nach Mitternacht."""
    auf, unter = sonne if art == "sonne" else (von, bis)
    return schirme.in_spanne(jetzt, auf, unter)


def passender(kennung, liste, dunkel):
    """Der gewählte Skin, oder die Vorgabe, wenn keiner gewählt ist oder es ihn nicht mehr gibt."""
    return kennung if any(s["id"] == kennung for s in liste) else DUNKEL if dunkel else HELL


def bedeckt(punkte, rahmen):
    """Liegt über jedem Punkt ein Fenster?"""
    return all(any(x <= px < x + b and y <= py < y + h for x, y, b, h in rahmen) for px, py in punkte)


def raster(x, y, b, h, spalten=8, zeilen=6):
    """Punkte, verteilt über eine Fläche; keiner liegt in der Mitte, wo zwischen Fenstern eine Lücke sein kann."""
    return [(x + b * (2 * i + 1) // (2 * spalten), y + h * (2 * j + 1) // (2 * zeilen)) for i in range(spalten) for j in range(zeilen)]


def ist_bewegt(pfad):
    """Hat diese Bilddatei mehrere Einzelbilder, wie manche GIF und WebP?"""
    if not pfad or not os.path.isfile(pfad):
        return False
    l = QImageReader(str(pfad))
    return l.supportsAnimation() and l.imageCount() != 1


class Grund(QObject):
    geaendert = pyqtSignal()
    szeneGeaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.gruende = set()
        self.frei, self.gesehen = [], kern.e["skin"]
        self.szene_, self.gif = "", ("", False)
        self.uhr = QTimer(self, interval=5000)
        self.uhr.timeout.connect(self.sieh_nach)

    def start(self):
        """Erst wenn die Fenster von Rastona stehen."""
        self.k.weiche.timeout.connect(self.miss)
        self.k.skinGeaendert.connect(self.lies_szene)
        self.r.werteGeaendert.connect(self.stelle_ein)
        self.stelle_ein()

    # ------------------------------------------------------------ Skin nach Tageszeit
    def tag(self):
        r = self.r
        return tagsueber(schirme.jetzt_in_minuten(), r("skin.wann"), self.k.anzeige.sonnenzeiten(), schirme.minuten(r("skin.von")), schirme.minuten(r("skin.bis")))

    def faellig(self):
        """Der Skin, der zu dieser Tageszeit gehört."""
        tag = self.tag()
        return passender(self.r("skin.tag" if tag else "skin.nacht"), self.k.skins, not tag)

    def vor_dem_start(self):
        """Beim Anmelden gleich richtig, ohne dass jemand den Wechsel sieht."""
        if self.r("skin.tageszeit"):
            self.k.e["skin"] = self.gesehen = self.faellig()
            self.r.lies()

    def skin_gezeigt(self):
        """Hat jemand selbst einen Skin gewählt, gilt er ab jetzt für diese Tageszeit."""
        neu = self.k.e["skin"]
        if neu != self.gesehen:
            self.gesehen = neu
            if self.r("skin.tageszeit") and neu != self.faellig():
                self.r.setze("skin.tag" if self.tag() else "skin.nacht", neu)

    def beginne(self):
        """Gerade eingeschaltet: Der jetzige Skin behält seinen Platz, den anderen schlägt Rastona vor."""
        jetzt = self.k.skin_mit(self.k.e["skin"])
        for k, dunkel in (("skin.tag", False), ("skin.nacht", True)):
            if not self.r(k):
                self.r.setze(k, jetzt["id"] if jetzt["dunkel"] == dunkel else DUNKEL if dunkel else HELL)

    def wechsle(self):
        k = self.k
        self.skin_gezeigt()     # mit „rastona setze“ kommt eine Wahl erst hier an
        if self.r("skin.tageszeit") and k.e["skin"] != self.faellig() and "spiel" not in self.gruende and not k.x.vollbild() and not k.film.laeuft and not k.modus:
            k.e["skin"] = self.gesehen = self.faellig()
            k.zeige_skin()

    # ------------------------------------------------------------ Bewegter Hintergrund
    def halte(self, grund, an):
        """Ein Grund zum Anhalten kommt dazu oder fällt weg, zum Beispiel "spiel" vom Spielmodus."""
        if an != (grund in self.gruende):
            (self.gruende.add if an else self.gruende.discard)(grund)
            self.geaendert.emit()
            if not an:
                self.wechsle()

    def bildschirm_aus(self):
        r = self.r
        minuten = 0 if r("strom.wach") and r.hemmer else r("strom.aus_" + ("akku" if r.akkubetrieb else "netz"))
        return bool(minuten and r.kann_leerlauf) and screensaver.query_info(r.d.screen().root).idle >= minuten * 60000

    def sieh_nach(self):
        r = self.r
        if r("grund.bewegt") != "aus":
            self.halte("akku", r("grund.akku") and r.akkubetrieb)
            self.halte("ruhe", r("hilfe.ruhe"))
            self.halte("gesperrt", self.k.gesperrt)
            self.halte("aus", self.bildschirm_aus())
        self.wechsle()

    def miss(self):
        """Auf welchen Bildschirmen ist vom Hintergrund etwas zu sehen?"""
        if self.r("grund.bewegt") == "aus":
            return
        x = self.k.x
        rahmen = [x.eigener_rahmen(n) for n in x.sichtbare(alle=True)]
        ort = {s[:2]: i for i, s in enumerate(x.schirme())}
        frei = [not (rahmen and (s["echtx"], s["echty"]) in ort and bedeckt(raster(*x.frei(ort[s["echtx"], s["echty"]])), rahmen)) for s in self.k.lage["tisch"]]
        if frei != self.frei:
            self.frei = frei
            self.geaendert.emit()

    def lies_szene(self):
        """Womit sich „Das Bild selbst“ bewegt: mit den Ebenen des Skin-Bilds, als GIF oder als langsame Kamerafahrt."""
        w, neu = self.k.skin_["werte"], ""
        if self.r("grund.bewegt") == "bild" and self.r("grund.lage") != "farbe":
            eigen = self.k.e["eigenesBild"] if self.k.eigenesBild else ""
            if eigen != self.gif[0]:
                self.gif = eigen, ist_bewegt(eigen)
            skin = w["hintergrund"] if w["hintergrund"] != "bleibt" else self.k.skin_.get("basis", self.k.skin_["id"])
            if eigen:
                neu = json.dumps({"art": "film" if self.gif[1] else "fahrt"})
            elif skin in bewegung.SZENEN:
                neu = json.dumps({"art": "ebenen", "skin": skin, **bewegung.SZENEN[skin]})
        if neu != self.szene_:
            self.szene_ = neu
            self.szeneGeaendert.emit()

    def stelle_ein(self):
        """Die Einstellungen haben sich geändert."""
        an = self.r("skin.tageszeit")
        if an and not (self.r("skin.tag") and self.r("skin.nacht")):
            self.beginne()      # setzt Werte und ruft dadurch noch einmal hierher
            return
        (self.uhr.start if an or self.r("grund.bewegt") != "aus" else self.uhr.stop)()
        self.lies_szene()
        self.miss()
        self.sieh_nach()

    @pyqtProperty("QVariant", notify=geaendert)
    def laeuft(self):
        """Je Bildschirm, ob sich dort etwas bewegen soll."""
        return [f and not self.gruende for f in self.frei]

    @pyqtProperty(str, notify=geaendert)
    def pause(self):
        """Warum gerade nichts läuft, für die Einstellungen."""
        return next((t for g, t in TEXTE.items() if g in self.gruende), "")

    @pyqtProperty(str, notify=szeneGeaendert)
    def szene(self):
        return self.szene_

    @pyqtProperty(int, constant=True)
    def hoechstens(self):
        """Bilder in der Sekunde. Ohne Grafikkarte zeichnet der Prozessor, dann müssen wenige genügen."""
        return 60 if os.environ.get("RASTONA_PICOM") == "glx" else 5
