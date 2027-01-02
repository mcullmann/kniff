"""„Erste Schritte“: Startseite nach der Anmeldung, Lehrgang für alle, die noch nie an einem Computer saßen, und Anleitungen zu allem,
was Rastona besonders macht. Stand, Übungsfenster und Fingerzeig. Fenster: qml/ErsteSchritte.qml

Texte und Reihenfolge des Lehrgangs stehen in daten/anfang.json, die Anleitungen in daten/anleitungen.json. Geübt wird an der echten Leiste und an echten Fenstern, an eigenen Dateien nie.
"""
import json

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import design, lernstand, skins, system
from .schule import Schule

KLASSE, UEBUNG = "rastona-anfang", "rastona-uebung"
ECKEN = {"links": "oben links", "rechts": "oben rechts"}      # wo die Knöpfe am Fenster sitzen
SEITEN = {"unten": "unten", "oben": "oben", "links": "links", "rechts": "rechts"}
# (Kennung, Auftrag, Hilfe dazu). Reihenfolge der Übung am echten Fenster
FENSTER = [
    ("schieben", "Verschieb dieses Fenster.", "Bring den Pfeil auf den Streifen ganz oben. Halte die linke Taste fest, bewege die Maus und lass wieder los."),
    ("gross", "Mach das Fenster ganz groß.", "Klick auf das Viereck {ecke}."),
    ("kleiner", "Mach es wieder kleiner.", "Klick noch einmal auf dieselbe Stelle."),
    ("ablegen", "Leg das Fenster weg.", "Klick auf den Strich {ecke}. Hol es danach zurück: Klick {leiste} in der Leiste auf den roten Luftballon."),
    ("holen", "Hol das Fenster zurück.", "Klick in der Leiste auf den roten Luftballon."),
    ("zu", "Schließ das Fenster.", "Klick auf das Kreuz {ecke}."),
]


def lies_anleitungen():
    """Ohne die Anleitungen zu Funktionen, die beim Einrichten abgewählt wurden, und ohne Gruppen, die dadurch leer wären."""
    d, ohne = json.loads((skins.DATEN / "anleitungen.json").read_text("utf-8")), system.abgewaehlt()
    d["anleitungen"] = [a for a in d["anleitungen"] if a.get("funktion") not in ohne]
    da = {a["gruppe"] for a in d["anleitungen"]}
    d["gruppen"] = [g for g in d["gruppen"] if g["id"] in da]
    return d


class Anfang(QObject):
    geaendert = pyqtSignal()
    fensterGeaendert = pyqtSignal()
    dateienGeaendert = pyqtSignal()
    ortGeaendert = pyqtSignal()
    begonnen = pyqtSignal()
    gefuehrt = pyqtSignal(str, str)     # Seite des Fensters, dazu die Kennung einer Anleitung
    gesagt = False

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.alles = lernstand.kurse()
        self.lohn = json.loads((skins.DATEN / "abzeichen.json").read_text("utf-8"))
        self.schule = Schule(kern, self)
        self.anleitungen_ = lies_anleitungen()
        self.stand, self.start, self.da, self.offen, self.ziel, self.wechselt = 0, None, False, False, "", False
        self.gewartet = QTimer(self, singleShot=True, interval=700)     # bis das neue Fenster seinen Platz gefunden hat
        self.gewartet.timeout.connect(self.merke_start)
        kern.skinGeaendert.connect(self.geaendert)
        kern.x.geaendert.connect(self.pruefe)
        kern.x.bewegt.connect(self.pruefe)

    # ------------------------------------------------------------ Stand
    @property
    def e(self):
        """Der Stand dessen, der gerade lernt: das eigene Konto oder ein Schüler der Klasse."""
        return self.k.e["anfang"] | (self.schule.wer_["stand"] if self.schule.wer_ else {})

    def merke(self, **neu):
        if all(self.e.get(k) == v for k, v in neu.items()):
            return
        if self.schule.wer_ and set(neu) <= set(lernstand.LEER):
            self.schule.merke(neu)
        else:
            self.k.e["anfang"] = {**self.k.e["anfang"], **neu}
            self.k.speichern.start()
        self.geaendert.emit()

    def dazu(self, liste, *neu):
        return {liste: [*self.e[liste], *(n for n in neu if n not in self.e[liste])]}

    def rechne(self):
        return lernstand.bilanz(self.alles, self.e, self.lohn)

    @pyqtProperty(str, notify=geaendert)
    def bilanz(self):
        """Sterne, Stufe und Abzeichen als JSON"""
        return json.dumps(self.rechne())

    @pyqtProperty(str, constant=True)
    def belohnungen(self):
        return json.dumps(self.lohn)

    @pyqtProperty(bool, notify=geaendert)
    def spiel(self):
        """Sterne und Abzeichen zeigen? In der Klasse entscheidet die Lehrkraft."""
        return self.schule.spiel if self.schule.an else self.k.e["anfang"]["spiel"]

    @spiel.setter
    def spiel(self, an):
        self.merke(spiel=an)

    @pyqtProperty(str, constant=True)
    def daten(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.alles)

    @pyqtProperty("QStringList", notify=geaendert)
    def fertig(self):
        return self.e["fertig"]

    @pyqtProperty("QStringList", notify=geaendert)
    def geloeste(self):
        return self.e["geloest"]

    @pyqtProperty("QStringList", notify=geaendert)
    def quizze(self):
        return self.e["quiz"]

    @pyqtProperty(str, notify=geaendert)
    def ortKapitel(self):
        return self.e["kapitel"]

    @pyqtProperty(int, notify=geaendert)
    def ortSeite(self):
        return self.e["seite"]

    @pyqtProperty(bool, notify=geaendert)
    def gross(self):
        return self.e["gross"] or self.k.skin_["werte"].get("textgroesse", 100) >= 125       # „Schrift und Knöpfe größer“ gilt auch hier

    @gross.setter
    def gross(self, an):
        self.merke(gross=an)

    @pyqtProperty(bool, notify=geaendert)
    def angefangen(self):
        return bool(self.e["fertig"] or self.e["kapitel"])

    @pyqtProperty(bool, notify=geaendert)
    def rundgangOffen(self):
        return self.k.e["rundgang"] == "offen"

    @pyqtSlot(str, int)
    def merkeOrt(self, kapitel, seite):
        self.merke(kapitel=kapitel, seite=seite)

    @pyqtSlot(str)
    def geschafft(self, kapitel):
        self.merke(**self.dazu("fertig", kapitel), kapitel="", seite=0)

    @pyqtSlot(str)
    def geloest(self, uebung):
        self.merke(**self.dazu("geloest", uebung))

    @pyqtSlot(str)
    def quizGeschafft(self, kapitel):
        self.merke(**self.dazu("quiz", kapitel))

    @pyqtSlot(result="QStringList")
    def neueAbzeichen(self):
        """Verdiente Abzeichen, die noch niemand gefeiert hat. Danach gelten sie als gefeiert."""
        neu = [a for a in self.rechne()["abzeichen"] if a not in self.e["gefeiert"]]
        self.merke(**self.dazu("gefeiert", *neu))
        return neu

    # ------------------------------------------------------------ Nach dem Anmelden
    @pyqtProperty(bool, notify=geaendert)
    def beimStart(self):
        return self.e["start"]

    @beimStart.setter
    def beimStart(self, an):
        self.merke(start=an)
        if not an:      # Wer das Fenster abwählt, will auch nicht den Rundgang an seiner Stelle.
            self.k.rundgang.merke("fertig")

    def starte(self, angemeldet):
        """Zeigt sich das Fenster von selbst? Nach dem Neuladen nur, solange die Einrichtung noch offen ist."""
        if self.beimStart and (angemeldet or self.rundgangOffen):
            QTimer.singleShot(1200, lambda: self.beimStart and self.oeffne())
            return True
        return False

    # ------------------------------------------------------------ Anleitungen
    @pyqtProperty(str, constant=True)
    def anleitungen(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.anleitungen_)

    @pyqtProperty("QStringList", notify=geaendert)
    def gelesen(self):
        return self.e["gelesen"]

    @pyqtSlot(str)
    def merkeGelesen(self, kennung):
        if kennung not in self.e["gelesen"]:
            self.merke(gelesen=[*self.e["gelesen"], kennung])

    @pyqtSlot(str)
    def probiere(self, kennung):
        """Der Knopf unter einer Anleitung: eine Aktion oder ein Fenster von Rastona."""
        tun = next((a.get("tun") for a in self.anleitungen_["anleitungen"] if a["id"] == kennung), None)
        if isinstance(tun, list):
            self.k.starte_rastona(*tun)
        elif tun:
            self.k.tue(tun)

    # ------------------------------------------------------------ Worte, die vom Skin abhängen
    @pyqtProperty(str, notify=geaendert)
    def ecke(self):
        """Wo die Knöpfe am Fenster sitzen."""
        return "links" if design.WAHL.get("fenster.knoepfe") == "links" else "rechts"

    @pyqtSlot(str, result=str)
    def satz(self, text):
        return text.replace("{ecke}", ECKEN[self.ecke]).replace("{leiste}", SEITEN.get(self.k.lage["seite"], SEITEN["unten"]))

    # ------------------------------------------------------------ Hauptfenster
    @pyqtSlot()
    def oeffne(self):
        w = self.k.fensterobjekte["anfang"]
        if not w.isVisible():
            self.schule.lade()
            self.k.stelle_auf(w, KLASSE, "rastona-anfang", 1040, 760)
            self.geaendert.emit()
            self.begonnen.emit()
        QTimer.singleShot(60, lambda: self.k.x.aktiviere(int(w.winId())))

    def fuehre(self, wohin):
        """Öffnet das Fenster gleich an einer Stelle: ein Kurs, „erfolge“, „anleitungen“ oder „anleitung:KENNUNG“."""
        self.oeffne()
        seite, _, kennung = wohin.partition(":")
        self.gefuehrt.emit(seite, kennung)

    @pyqtSlot()
    def einrichten(self):
        """Weiter mit dem Rundgang: Aussehen, WLAN, erste Tasten. Danach geht es hier weiter."""
        self.wechselt = True
        self.k.fensterobjekte["anfang"].close()
        self.k.rundgang.zeige(danach=self.oeffne)

    def zu(self):
        """Endgültig, für Testsitzungen."""
        self.beimStart, self.wechselt = False, self.k.fensterobjekte["anfang"].isVisible()
        self.k.fensterobjekte["anfang"].close()

    @pyqtSlot()
    def geschlossen(self):
        self.zeige("")
        self.uebungsfensterZu()
        self.schule.abmelden()      # Der Nächste an diesem Rechner sagt selbst, wer er ist.
        if not self.wechselt and not self.gesagt and not self.beimStart:
            self.gesagt = True      # einmal je Sitzung genügt, und gar nicht, wenn es nach dem Anmelden von selbst wiederkommt
            self.k.selbstmeldung("Bis bald!", "Weiter geht es jederzeit: Öffne das Startmenü und tippe „Erste Schritte“.")
        self.wechselt = False

    # ------------------------------------------------------------ Fingerzeig
    @pyqtProperty(str, notify=ortGeaendert)
    def zeigtAuf(self):
        return self.ziel

    @pyqtSlot(str)
    def zeige(self, was):
        """leiste, start oder zeit; leer: nichts. Den Ort rechnet Rastona.qml aus."""
        if was != self.ziel:
            self.ziel = was
            self.ortGeaendert.emit()

    # ------------------------------------------------------------ Übung am echten Fenster
    @pyqtProperty("QStringList", constant=True)
    def fensterschritte(self):
        return [t for _, t, _ in FENSTER]

    @pyqtProperty(int, notify=fensterGeaendert)
    def fensterstand(self):
        return self.stand

    @pyqtProperty(bool, notify=fensterGeaendert)
    def uebungsfensterDa(self):
        return self.da

    @pyqtProperty(str, notify=fensterGeaendert)
    def fensterhilfe(self):
        return self.satz(FENSTER[self.stand][2]) if self.stand < len(FENSTER) else ""

    @pyqtProperty(bool, notify=dateienGeaendert)
    def dateienOffen(self):
        return self.offen

    @property
    def uebung(self):
        return self.k.fensterobjekte.get("uebungsfenster")

    @pyqtSlot()
    def oeffneUebungsfenster(self):
        w = self.uebung
        if self.stand >= len(FENSTER):
            self.stand = 0
        self.stand = min(self.stand, 3) if self.stand != 2 else 1      # ein neues Fenster ist weder groß noch weggelegt
        self.start, self.da = None, True
        self.k.stelle_auf(w, UEBUNG, "rastona-uebung", 560, 340)
        self.gewartet.start()
        self.fensterGeaendert.emit()
        QTimer.singleShot(60, lambda: self.k.x.aktiviere(int(w.winId())))

    @pyqtSlot()
    def uebungsfensterZu(self):
        self.stand = 0
        if self.da:
            self.da = False
            self.uebung.close()
        self.fensterGeaendert.emit()

    def merke_start(self):
        n = int(self.uebung.winId())
        if self.da and n in self.k.x.liste:
            self.start = self.k.x.rahmen(n)
            self.pruefe()

    @pyqtSlot(str)
    def fensterEreignis(self, was):
        """Das Übungsfenster ist zugegangen, ob vom Lernenden oder von uns."""
        if was == "zu" and self.da:
            self.da = False
            if self.stand == 5:
                self.stand = 6
                QTimer.singleShot(60, lambda: self.k.fensterobjekte["anfang"].isVisible() and self.k.x.aktiviere(int(self.k.fensterobjekte["anfang"].winId())))
            self.fensterGeaendert.emit()

    def pruefe(self):
        offen = any(f["klasse"] == "rastona-dateien" for f in self.k.x.liste.values())
        if offen != self.offen:
            self.offen = offen
            self.dateienGeaendert.emit()
        if not self.da or not self.start or not self.uebung:
            return
        n = int(self.uebung.winId())
        f = self.k.x.liste.get(n)
        if not f:
            return
        neu = naechster(self.stand, f["gross"], f["minimiert"], self.start, self.k.x.rahmen(n))
        if neu != self.stand:
            self.stand = neu
            self.fensterGeaendert.emit()


def naechster(stand, gross, minimiert, start, jetzt):
    """Der Schritt, der nach diesem Zustand des Übungsfensters dran ist. Wer vorgreift, bekommt den Schritt trotzdem erst an seiner Stelle."""
    if stand == 0 and not gross and not minimiert and abs(jetzt[0] - start[0]) + abs(jetzt[1] - start[1]) > 25:
        return 1
    if stand == 1 and gross and not minimiert:
        return 2
    if stand == 2 and not gross and not minimiert:
        return 3
    if stand == 3 and minimiert:
        return 4
    if stand == 4 and not minimiert:
        return 5
    return stand
