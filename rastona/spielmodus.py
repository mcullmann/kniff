"""Spielmodus: volle Leistung, keine Effekte, keine Störung. Als „Spiel“ in QML.

Er überlagert die Einstellungen nur, solange er an ist, und schreibt nichts davon in eine Datei. Deshalb gilt danach alles wie vorher,
auch wenn Rastona mittendrin abstürzt: Die Leistungsstufe ist nur geliehen, und das System nimmt sie zurück, sobald die Verbindung endet.
"""
import json
import os
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

VORSCHLAEGE = Path(__file__).resolve().parent / "daten/spiele.json"
LEISTUNG = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles", "net.hadess.PowerProfiles")
WIEDERHOLT = .7         # Sekunden: so dicht folgen eine gehaltene Taste und dieselbe Taste auf zwei Wegen aufeinander


def ist_spiel(klasse, kategorien="", name="", auch=""):
    """Gehört dieses Fenster zu einem Spiel? klasse: von Steam und Wine; kategorien, name: aus dem Eintrag des Programms; auch: eigene Liste mit Kommas."""
    k = klasse.casefold()
    if {k, name.casefold()} & {t.strip().casefold() for t in auch.split(",") if t.strip()}:
        return True
    return k.startswith("steam_app_") or k == "gamescope" or k.endswith(".exe") or "Game" in (kategorien or "").split(";")


def dauer(sekunden):
    """Auf halbe Stunden genau, wie nach dem Wort „seit“."""
    halbe = max(1, round(sekunden / 1800))
    fest = {1: "einer halben Stunde", 2: "einer Stunde", 3: "eineinhalb Stunden"}
    return fest.get(halbe) or f"{halbe // 2}{'½' if halbe % 2 else ''} Stunden"


def zettel():
    """Liegt da, solange Maus oder Touchpad anders eingestellt sind; nach einem Absturz weiß Rastona so, was zurückzustellen ist."""
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "rastona-spiel-zeiger"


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
        self.ueberzogen = ""        # Kennung des Skins, den er gerade über den gewählten legt
        self.skinwahl = ("", "")    # was dabei eingestellt war: (Skin zum Spielen, gewöhnlicher Skin)
        self.skin_selbst = False    # inzwischen hat jemand selbst einen gewählt
        self.zeiger = {}            # Einstellungen für Maus und Touchpad, die gerade überlagert sind
        self.ohne_nachtlicht = False
        self.mitgestartet = {}      # Programm -> wann
        self.seit = 0.0
        self.pausenuhr = QTimer(self)
        self.pausenuhr.timeout.connect(self.pause)
        self.endeuhr = QTimer(self, singleShot=True)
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
        """Soll diese Meldung warten? Antworten von Rastona auf das, was man gerade tut, gehen weiter auf."""
        return self.gilt("meldungen") and not m["wichtig"] and (m["programm"] != "Rastona" or m["bleibt"])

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
            nr = self.spielfenster or (self.k.x.aktiv if self.k.x.vollbild() else 0)
            self.abgelehnt = nr if nr in self.k.x.liste else 0      # ist das Spiel schon zu, bekommt das nächste oft dieselbe Nummer
        self.an, self.spielfenster = an, fenster if an else 0
        self.leistung, self.skin_selbst, self.seit = "", False, time.monotonic()
        self.endeuhr.stop()
        self.wende_an()
        grund = getattr(self.k, "grund", None)      # bewegter Hintergrund und Skinwechsel nach Uhrzeit
        if grund:
            grund.halte("spiel", an)
        self.k.einblendung.emit("spielgeraet", -1, "Spielmodus an" if an else "Spielmodus aus")
        self.k.werk.geschieht("spiel-an" if an else "spiel-aus")
        if not an:
            self.beende_programme()
        elif not fenster or self.r("spiel.start_selbst"):
            self.starte_programme()

    def wende_an(self):
        """Stellt her, was gerade gelten soll; auch nachdem jemand die Einstellungen geändert hat."""
        if self.zeichnung != self.gezeichnet:
            self.gezeichnet = self.zeichnung
            self.k.auftragen.start()
        self.leihe_leistung()
        if self.wach != self.gehalten:
            self.gehalten = self.wach
            self.r.energie()
        self.stelle_zeiger()
        if self.gilt("nacht") != self.ohne_nachtlicht:
            self.ohne_nachtlicht = not self.ohne_nachtlicht
            self.k.anzeige.farben()
        takt = self.r("spiel.pause") * 60000 if self.an else 0
        if takt != (self.pausenuhr.interval() if self.pausenuhr.isActive() else 0):
            (self.pausenuhr.start(takt) if takt else self.pausenuhr.stop())
        self.zieh_an()
        self.geaendert.emit()

    def stelle_zeiger(self):
        neu = {k: False for k, was in (("maus.profil", "maus"), ("pad.an", "pad")) if self.gilt(was)}
        if neu == self.zeiger:
            return
        betroffen, self.zeiger = {*neu, *self.zeiger}, neu
        try:
            zettel().write_text(" ".join(neu), "utf-8") if neu else zettel().unlink(missing_ok=True)
        except OSError as f:
            print("rastona: Spielmodus:", f)
        self.r.eingabe(betroffen)

    @staticmethod
    def liegengeblieben():
        """Was nach einem Absturz an Maus und Touchpad noch zurückzustellen ist."""
        try:
            alt = set(zettel().read_text("utf-8").split()) & {"maus.profil", "pad.an"}
            zettel().unlink()
            return alt
        except (OSError, ValueError):
            return set()

    def pause(self):
        if not self.k.gesperrt:
            self.k.selbstmeldung("Zeit für eine Pause", f"Du spielst seit {dauer(time.monotonic() - self.seit)}. Steh kurz auf, trink etwas und schau aus dem Fenster.", bild="spielgeraet")

    # ------------------------------------------------------------ Skin
    def zieh_an(self):
        """Zeigt den Skin zum Spielen oder wieder den gewöhnlichen. Der gewöhnliche bleibt dabei in den Einstellungen stehen."""
        wunsch = self.r("spiel.skin")
        if wunsch != self.skinwahl[0]:
            self.skin_selbst = False
        neu = wunsch if self.an and not self.skin_selbst and any(s["id"] == wunsch for s in self.k.skins) else ""
        self.skinwahl = wunsch, self.skinwahl[1] if self.ueberzogen else self.k.e["skin"]
        if neu != self.ueberzogen:
            self.ueberzogen = neu
            self.k.zeige_skin(False)

    def skin_von_hand(self):
        """Jemand hat selbst einen Skin gewählt; das geht vor, bis der Spielmodus das nächste Mal angeht."""
        if self.ueberzogen:
            self.ueberzogen, self.skin_selbst = "", True

    def skin_gewechselt(self):
        """Auch `rastona setze` und ein neuer eigener Skin sind eine eigene Wahl."""
        if self.k.e["skin"] != self.skinwahl[1]:
            self.skin_von_hand()

    # ------------------------------------------------------------ Programme, die mitstarten
    @property
    def programme(self):
        return [k for k in self.r.gemerkt.get("spiel.programme", []) if isinstance(k, str)]

    def merke(self, liste):
        self.r.gemerkt["spiel.programme"] = list(dict.fromkeys(liste))
        if not liste:
            del self.r.gemerkt["spiel.programme"]
        self.k.speichern.start()

    def vorschlaege(self):
        """Steam und Ähnliches; „da“ ist die Kennung des Programms, wenn es auf diesem Rechner ist, sonst leer."""
        alle = self.k.programme.alle
        return [{**v, "da": next((k for k in (*v["kennungen"], v["flathub"]) if k in alle), "")} for v in json.loads(VORSCHLAEGE.read_text("utf-8"))]

    def offen(self):
        """[(Programm, Fenster)]"""
        return [(self.k.programme.zu_fenster(f), f["nr"]) for f in self.k.x.programme()]

    def starte_programme(self):
        offen, jetzt = {k for k, _ in self.offen()}, time.monotonic()
        self.mitgestartet = {k: wann for k, wann in self.mitgestartet.items() if k in offen or jetzt - wann <= 30}
        for k in self.programme:
            # Steam braucht eine Weile bis zum ersten Fenster; so lange nicht noch einmal
            if k in self.k.programme.alle and k not in offen and k not in self.mitgestartet:
                self.mitgestartet[k] = jetzt
                self.k.starte(k)

    def beende_programme(self):
        """Schließt auf Wunsch die Fenster, die er selbst geöffnet hat. Wer ungespeicherte Arbeit hat, fragt dabei nach."""
        if self.r("spiel.zu"):
            for k, nr in self.offen():
                if k in self.mitgestartet:
                    self.k.x.schliesse(nr)
            self.mitgestartet = {}

    # ------------------------------------------------------------ Leistungsstufe
    def rufe(self, was, werte, da):
        def antwort(b, r):
            try:
                v = b.call_finish(r).unpack()
            except GLib.Error as f:
                print("rastona: Leistungsstufe:", f.message)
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
            self.rufe("HoldProfile", GLib.Variant("(sss)", ("performance", "Spielmodus", "io.github.mcullmann.Rastona")), self.geliehen)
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
                self.endeuhr.start(self.r("spiel.warten") * 1000)        # manche Spiele öffnen ihr Fenster beim Umschalten neu
        elif not self.an and self.r("spiel.selbst") and x.aktiv != self.abgelehnt and self.spiel_vorn():
            self.setze(True, x.aktiv)

    def spiel_vorn(self):
        x = self.k.x
        if not x.vollbild() or not x.normal(x.liste[x.aktiv]):
            return False
        f = x.liste[x.aktiv]
        i = self.k.programme.alle.get(self.k.programme.zu_fenster(f))
        return ist_spiel(f["klasse"], i.get_categories() if i else "", i.get_display_name() if i else "", self.r("spiel.auch"))

    def spiel_zu_ende(self):
        if self.spielfenster and self.spielfenster not in self.k.x.liste:
            if self.spiel_vorn():
                self.spielfenster = self.k.x.aktiv
            else:
                self.setze(False)
