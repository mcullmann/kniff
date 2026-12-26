"""Spielmodus: volle Leistung, keine Effekte, keine Störung. Als „Spiel“ in QML.

Er überlagert die Einstellungen nur, solange er an ist, und schreibt nichts davon in eine Datei. Deshalb gilt danach alles wie vorher,
auch wenn Kniff mittendrin abstürzt: Die Leistungsstufe ist nur geliehen, und das System nimmt sie zurück, sobald die Verbindung endet.
"""
import time

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

LEISTUNG = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles", "net.hadess.PowerProfiles")
WIEDERHOLT = .7         # Sekunden: so dicht folgen eine gehaltene Taste und dieselbe Taste auf zwei Wegen aufeinander


def ist_spiel(klasse, kategorien=""):
    """Gehört dieses Fenster zu einem Spiel? klasse: von Steam und Wine; kategorien: aus dem Eintrag des Programms."""
    k = klasse.casefold()
    return k.startswith("steam_app_") or k == "gamescope" or k.endswith(".exe") or "Game" in (kategorien or "").split(";")


class Spielmodus(QObject):
    geaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.an = False
        self.gedrueckt = -9.0
        self.leihe = 0              # Nummer, unter der das System die Leistungsstufe verliehen hat
        self.fragt = False          # die Antwort darauf steht noch aus
        self.leistung = ""          # "", an, fehlt, von-hand
        self.gezeichnet = (False, False)        # womit picom zuletzt eingerichtet wurde
        self.gehalten = False       # ob er den Bildschirm gerade anhält
        self.spielfenster = 0       # damit ging er von selbst an
        self.abgelehnt = 0          # hier hat jemand ihn von Hand ausgeschaltet
        self.endeuhr = QTimer(self, singleShot=True, interval=3000)
        self.endeuhr.timeout.connect(self.spiel_zu_ende)
        self.r.werteGeaendert.connect(self.wende_an)
        kern.x.geaendert.connect(self.sieh_nach)
        kern.x.gefangen.connect(lambda _k: self.uebergehe())
        self.bus = kern.system_.dbus
        if self.bus:
            self.bus.signal_subscribe(LEISTUNG[0], LEISTUNG[2], "ProfileReleased", LEISTUNG[1], None, 0, self.zurueckgenommen)

    # ------------------------------------------------------------ Was gerade gilt
    def gilt(self, was):
        return self.an and self.r("spiel." + was)

    @property
    def zeichnung(self):
        """Womit picom eingerichtet sein soll: (ohne Effekte, ohne auf den Bildschirm zu warten)."""
        return self.gilt("effekte"), self.gilt("takt")

    @property
    def wach(self):
        """Mit dem Spielgerät in der Hand tippt niemand. Wer selbst sperrt, ist aber weg."""
        return self.gilt("wach") and not self.k.gesperrt

    def stoert(self, m):
        """Soll diese Meldung warten? Antworten von Kniff auf das, was man gerade tut, gehen weiter auf."""
        return self.gilt("meldungen") and not m["wichtig"] and (m["programm"] != "Kniff" or m["bleibt"])

    @pyqtProperty("QVariant", notify=geaendert)
    def stand(self):
        return {"an": self.an, "ruhig": self.gilt("effekte")}

    def lage(self):
        """Ein Satz für die Einstellungen."""
        if not self.an:
            return "Gilt nur, solange er an ist. Danach ist alles wie vorher."
        return {"an": "Volle Leistung ist an.", "fehlt": "Volle Leistung lässt sich hier nicht einschalten. Alles andere wirkt.",
                "von-hand": "Die Leistung hast du inzwischen selbst umgestellt."}.get(self.leistung, "Er ist an.")

    # ------------------------------------------------------------ An und aus
    def uebergehe(self):
        self.gedrueckt = time.monotonic()

    def taste(self, mitgehoert=False):
        """Win+F. Hat ein Spiel die Tastatur für sich, kommt nur die mitgehörte Taste an, sonst kommen beide."""
        if mitgehoert and (self.k.gesperrt or self.k.x.faengt):
            return
        jetzt, vorher = time.monotonic(), self.gedrueckt
        self.gedrueckt = jetzt
        if jetzt - vorher > WIEDERHOLT:
            self.setze(not self.an)

    def tue(self, aktion):
        if aktion == "spielmodus":
            self.taste()
        elif aktion in ("spiel-an", "spiel-aus"):
            self.setze(aktion == "spiel-an")
        else:
            return False
        return True

    @pyqtSlot(bool)
    def setze(self, an, fenster=0):
        """fenster: das Spiel, für das er von selbst angeht."""
        if an == self.an:
            if an and not fenster:
                self.spielfenster = 0       # ausdrücklich gewünscht: bleibt auch nach dem Spiel an
            return
        if not an:
            self.abgelehnt = self.spielfenster or (self.k.x.aktiv if self.k.x.vollbild() else 0)
        self.an, self.spielfenster = an, fenster if an else 0
        self.leistung = ""
        self.endeuhr.stop()
        self.wende_an()
        grund = getattr(self.k, "grund", None)      # bewegter Hintergrund und Skinwechsel nach Uhrzeit
        if grund:
            grund.halte("spiel", an)
        self.k.einblendung.emit("spielgeraet", -1, "Spielmodus an" if an else "Spielmodus aus")
        self.k.werk.geschieht("spiel-an" if an else "spiel-aus")

    def wende_an(self):
        """Stellt her, was gerade gelten soll; auch nachdem jemand die Einstellungen geändert hat."""
        if self.zeichnung != self.gezeichnet:
            self.gezeichnet = self.zeichnung
            self.k.auftragen.start()
        self.leihe_leistung()
        if self.wach != self.gehalten:
            self.gehalten = self.wach
            self.r.energie()
        self.geaendert.emit()

    # ------------------------------------------------------------ Leistungsstufe
    def rufe(self, was, werte, da):
        def antwort(b, r):
            try:
                v = b.call_finish(r).unpack()
            except GLib.Error as f:
                print("kniff: Leistungsstufe:", f.message)
                v = None
            da(v)
        self.bus.call(LEISTUNG[0], LEISTUNG[1], LEISTUNG[2], was, werte, None, Gio.DBusCallFlags.NONE, 5000, None, antwort)

    def leihe_leistung(self):
        soll = self.gilt("leistung")
        if soll and not self.leihe and not self.fragt and not self.leistung:
            if not self.bus:
                self.leistung = "fehlt"
                return
            self.fragt = True
            self.rufe("HoldProfile", GLib.Variant("(sss)", ("performance", "Spielmodus", "io.github.mcullmann.Kniff")), self.geliehen)
        elif not soll:
            self.leistung = ""
            if self.leihe:
                nummer, self.leihe = self.leihe, 0
                self.rufe("ReleaseProfile", GLib.Variant("(u)", (nummer,)), lambda _v: None)

    def geliehen(self, v):
        self.fragt = False
        self.leihe = v[0] if v else 0
        self.leistung = "an" if v else "fehlt"
        self.leihe_leistung()       # vielleicht ist er inzwischen schon wieder aus
        self.geaendert.emit()

    def zurueckgenommen(self, _b, _w, _p, _s, _n, werte):
        """Jemand hat die Stufe selbst gewählt; das geht vor."""
        if self.leihe and werte.unpack()[0] == self.leihe:
            self.leihe, self.leistung = 0, "von-hand"
            self.geaendert.emit()

    # ------------------------------------------------------------ Von selbst
    def sieh_nach(self):
        x = self.k.x
        if self.abgelehnt not in x.liste:
            self.abgelehnt = 0
        if self.spielfenster:
            if self.spielfenster in x.liste:
                self.endeuhr.stop()
            elif not self.endeuhr.isActive():
                self.endeuhr.start()        # manche Spiele öffnen ihr Fenster beim Umschalten neu
        elif not self.an and self.r("spiel.selbst") and x.aktiv != self.abgelehnt and self.spiel_vorn():
            self.setze(True, x.aktiv)

    def spiel_vorn(self):
        x = self.k.x
        if not x.vollbild() or not x.normal(x.liste[x.aktiv]):
            return False
        f = x.liste[x.aktiv]
        i = self.k.programme.alle.get(self.k.programme.zu_fenster(f))
        return ist_spiel(f["klasse"], i.get_categories() if i else "")

    def spiel_zu_ende(self):
        if self.spielfenster and self.spielfenster not in self.k.x.liste:
            if self.spiel_vorn():
                self.spielfenster = self.k.x.aktiv
            else:
                self.setze(False)
