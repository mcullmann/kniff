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

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.alle_, self.bereit = kern, lies_neues(), False
        self.laeuft = system.fassung()      # Spielt Linux nebenbei eine neue Fassung ein, sind deren Neuerungen noch nicht zu sehen.
        kern.regelung.werteGeaendert.connect(self.geaendert)

    def start(self):
        """Erst wenn der Schreibtisch steht, sonst geht die Karte im Trubel der Anmeldung unter."""
        if not self.offene():
            self.gesehen()
        QTimer.singleShot(2500, self.zeige)

    def zeige(self):
        self.bereit = True
        self.geaendert.emit()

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

    @pyqtSlot(str)
    def probiere(self, name):
        """Der Knopf neben einer Neuerung: eine Aktion oder ein Fenster von Rastona. Die Karte bleibt, damit auch die übrigen noch dran sind."""
        tun = next((n.get("tun") for n in self.alle_ if n["name"] == name), None)
        if isinstance(tun, list):
            self.k.klappe_zu()
            self.k.starte_rastona(*tun)
        elif tun:
            self.k.tue(tun)
