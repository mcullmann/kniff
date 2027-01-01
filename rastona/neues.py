"""Was ist neu? Nach einem Update zeigt eine kleine Karte die Neuerungen (daten/neues.json). Fenster: qml/NeuesKarte.qml, alles: qml/NeuesListe.qml"""
import json
import re

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import skins, system

KARTE = 4       # so viele passen auf die Karte, der Rest steht in der Liste


def zahl(fassung):
    """„0.84.1“ → (0, 84, 1); leer, wenn das keine Fassung ist"""
    return tuple(map(int, fassung.split("."))) if re.fullmatch(r"\d{1,6}(\.\d{1,6}){0,3}", fassung) else ()


def lies_neues(ohne=None):
    """Alle Neuerungen, die neuesten zuerst. Was beim Einrichten abgewählt wurde, bleibt weg."""
    ohne = system.abgewaehlt() if ohne is None else ohne
    alle = [n for n in json.loads((skins.DATEN / "neues.json").read_text("utf-8")) if n.get("funktion") not in ohne]
    return sorted(alle, key=lambda n: zahl(n["fassung"]), reverse=True)


def ungesehen(alle, gesehen):
    """Was seit der zuletzt angesehenen Fassung dazukam. Fehlt die Angabe, lief hier zuletzt ein Rastona ohne diese Karte: Dann genügen die neuesten."""
    if zahl(gesehen):
        return [n for n in alle if zahl(n["fassung"]) > zahl(gesehen)]
    return alle[:KARTE]


class Neues(QObject):
    geaendert = pyqtSignal()
    wahlGeaendert = pyqtSignal()
    rahmenGeaendert = pyqtSignal()
    verwalten = pyqtSignal()        # Zeit.qml soll ihre Verwaltung zeigen

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.alle_, self.bereit = kern, lies_neues(), False
        self.laeuft = system.fassung()      # Spielt Linux nebenbei eine neue Fassung ein, sind deren Neuerungen noch nicht zu sehen.
        self.gewaehlt_, self.skin_, self.rahmen_ = "", "", ""
        self.rahmenuhr = QTimer(self, singleShot=True, interval=12_000)
        self.rahmenuhr.timeout.connect(self.rahmenWeg)
        kern.offenGeaendert.connect(self.zugeklappt)
        kern.regelung.werteGeaendert.connect(self.geaendert)

    def start(self):
        """Erst wenn der Schreibtisch steht, sonst geht die Karte im Trubel der Anmeldung unter."""
        if not self.offene():
            self.gesehen()
        QTimer.singleShot(2500, self.zeige)

    def zeige(self):
        self.bereit = True
        self.geaendert.emit()

    def zugeklappt(self):
        if self.k.modus != "neues":
            self.gewaehlt = ""
        if self.k.modus != "zeit":
            self.rahmenWeg()

    def offene(self):
        return ungesehen(self.alle_, self.k.e["neues"])

    @pyqtProperty(str, constant=True)
    def alle(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.alle_)

    @pyqtProperty(str, notify=geaendert)
    def karte(self):
        """Als JSON, was auf der Karte steht; leer, wenn sie nicht erscheinen soll."""
        offen = self.offene() if self.bereit and self.k.regelung("neues.zeigen") else []
        return json.dumps({"punkte": offen[:KARTE], "mehr": max(0, len(offen) - KARTE)}) if offen else ""

    @pyqtProperty(str, constant=True)
    def fassung(self):
        return self.laeuft

    @pyqtSlot()
    def gesehen(self):
        """Gilt für die laufende Fassung. Eine ältere ändert nichts: Nach einem Rückweg käme sonst alles noch einmal."""
        jetzt = self.laeuft
        if zahl(jetzt) > zahl(self.k.e["neues"]):
            self.k.e["neues"] = jetzt
            self.k.speichern.start()
            self.geaendert.emit()

    # ------------------------------------------------------------ Genauer hinsehen
    @pyqtProperty(str, notify=wahlGeaendert)
    def gewaehlt(self):
        """Name der Neuerung, die gerade genauer erklärt wird; leer: die ganze Liste"""
        return self.gewaehlt_

    @gewaehlt.setter
    def gewaehlt(self, name):
        if name != self.gewaehlt_:
            self.gewaehlt_ = name
            self.wahlGeaendert.emit()

    @pyqtSlot(str)
    def erklaere(self, name):
        """„Zeig mal“ auf der Karte"""
        self.gewaehlt = name
        if self.k.modus != "neues":
            self.k.zeige("neues")

    @pyqtSlot(str)
    def probiere(self, name):
        """Der Knopf unter der Erklärung: führt genau dorthin, wo das Neue steckt."""
        tun = next((n.get("tun") for n in self.alle_ if n["name"] == name), None)
        if isinstance(tun, list):
            self.k.klappe_zu()
            self.k.starte_rastona(*tun)
            return
        art, _, rest = (tun or "").partition(":")
        if not rest:
            if tun:
                self.k.tue(tun)
        elif art == "einstellungen":
            seite, _, option = rest.partition(":")
            self.k.oeffne_einstellungen(seite, option)
        elif art == "kurs":
            self.k.klappe_zu()
            self.k.anfang.fuehre(rest)
        elif art == "skin":
            self.skin_ = rest
            self.k.tue("skins")
        elif art == "widgets":
            self.k.zeige("zeit")
            QTimer.singleShot(150, self.verwalten.emit)

    @pyqtSlot(str)
    def anleitung(self, kennung):
        self.k.klappe_zu()
        self.k.anfang.fuehre("anleitung:" + kennung)

    @pyqtSlot(result=str)
    def nimmSkin(self):
        """Der Skin, den die Auswahl hervorheben soll, einmal"""
        skin, self.skin_ = self.skin_, ""
        return skin

    def widget(self, art):
        """Eins dieser Art, am liebsten hinter der Uhr"""
        passend = [w for w in self.k.widgets.alle() if w["art"] == art]
        return min(passend, key=lambda w: w["o"]["immer"], default=None)

    @pyqtSlot(str)
    def zeigeWidget(self, art):
        """Öffnet die Stelle, an der das Widget liegt, und rahmt es ein. Fehlt es noch, kommt es hinter die Uhr."""
        w = self.widget(art)
        if w and w["o"]["immer"]:
            self.k.klappe_zu()
            if self.k.widgets.verborgen(w):
                self.k.widgets.zeigeRand()
            if w["o"]["ebene"] == "tisch" and self.k.x.sichtbare(alle=True):
                self.k.tue("schreibtisch")
            QTimer.singleShot(400, lambda: self.rahme(w["id"]))
            return
        self.k.zeige("zeit")

        def da():       # Erst wenn die Fläche steht, rollt sie zum Widget.
            kennung = w["id"] if w else self.k.widgets.neu(art)
            if w:
                self.k.widgets.gezeigtesNeu.emit(kennung)
            QTimer.singleShot(400, lambda: self.rahme(kennung))
        QTimer.singleShot(200, da)

    def rahme(self, kennung):
        self.rahmen_ = kennung
        self.rahmenGeaendert.emit()
        if kennung:
            self.rahmenuhr.start()

    @pyqtProperty(str, notify=rahmenGeaendert)
    def rahmen(self):
        """Widget, um das gerade der leuchtende Rahmen liegt (Rastona.qml)"""
        return self.rahmen_

    @pyqtSlot()
    def rahmenWeg(self):
        if self.rahmen_:
            self.rahmenuhr.stop()
            self.rahme("")
