"""Der Rundgang beim ersten Start: Frage nach dem Vorwissen, Skin, WLAN, erste Tasten, Schutz der eigenen Dateien. Fenster: qml/Rundgang.qml"""
import json

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import skins, system

OFFEN, FERTIG = "offen", "fertig"


def lies_karten():
    """Die Karten der Seite „Deine Dateien“. Jeder Teil von Rastona trägt seine eigene in daten/rundgang.json ein.
    Gehört sie zu einer Funktion, die beim Einrichten abgewählt wurde, bleibt sie weg."""
    ohne = system.abgewaehlt()
    return [k for k in json.loads((skins.DATEN / "rundgang.json").read_text("utf-8"))["karten"] if k.get("funktion") not in ohne]


def erster_start(e, notstart=False):
    """War Rastona hier noch nie an? Beim ersten Start legt die Oberfläche die Programme der Leiste fest, deshalb fehlen sie nur davor.
    Eine beiseitegelegte Datei verrät, dass es doch schon Einstellungen gab."""
    return e["leiste"] is None and not notstart and not any(e.datei.parent.glob("einstellungen.defekt*"))


class Rundgang(QObject):
    gedrueckt = pyqtSignal(str)     # Aktion, die gerade jemand mit einer Tastenkombination ausgelöst hat
    begonnen = pyqtSignal()
    uebersprungen = pyqtSignal()    # die erste Frage ist schon beantwortet

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.karten_ = lies_karten()
        kern.x.taste.connect(self.gedrueckt)

    def merke(self, stand):
        if self.k.e["rundgang"] != stand:
            self.k.e["rundgang"] = stand
            self.k.speichern.start()

    @property
    def fenster(self):
        return self.k.fensterobjekte["rundgang"]

    def start(self):
        """Nach der Anmeldung. Wer Rastona mittendrin neu lädt, bekommt den Rundgang noch einmal."""
        if self.k.e["rundgang"] == OFFEN:
            QTimer.singleShot(1200, lambda: self.k.e["rundgang"] == OFFEN and self.zeige())

    @pyqtSlot()
    def ersteSchritte(self):
        """Wer noch nie an einem Computer saß, lernt ihn erst kennen. Der Rundgang bleibt offen und kommt danach."""
        self.wechselt = True
        self.fenster.close()
        self.k.anfang.oeffne()

    def weiter(self):
        """Nach den „Ersten Schritten“, gleich mit der Seite hinter der Frage."""
        self.zeige()
        self.uebersprungen.emit()

    wechselt = False

    def zeige(self):
        w = self.fenster
        if not w.isVisible():
            self.k.stelle_auf(w, "rastona-rundgang", "rastona-rundgang", 900, 690)
            self.begonnen.emit()
        QTimer.singleShot(60, lambda: self.k.x.aktiviere(int(w.winId())))

    @pyqtProperty(str, constant=True)
    def karten(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.karten_)

    @pyqtSlot(str)
    def oeffne(self, kennung):
        self.k.starte_rastona(*next(k["befehl"] for k in self.karten_ if k["id"] == kennung))

    @pyqtSlot()
    def rueckeZurecht(self):
        """Nach dem Üben liegt das Fenster an einer Seite; für die übrigen Seiten braucht es wieder seine Größe."""
        n, x = int(self.fenster.winId()), self.k.x
        if n in x.liste and (x.liste[n]["gross"] or x.auf_platz(n)):
            x.zurueck(n)

    @pyqtSlot(bool)
    def beendet(self, bis_zum_ende):
        """Auch wer das Fenster schließt, will nicht noch einmal gefragt werden. Wer zu den „Ersten Schritten“ geht, kommt wieder."""
        if self.wechselt:
            self.wechselt = False
            return
        if self.k.e["rundgang"] == OFFEN and not bis_zum_ende:
            self.k.selbstmeldung("Rundgang", "Du kannst ihn jederzeit nachholen: Tippe „Rundgang“ ins Startmenü.")
        self.merke(FERTIG)

    def zu(self):
        self.merke(FERTIG)
        self.fenster.close()
