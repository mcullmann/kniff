"""Akkus von Maus, Tastatur, Kopfhörern und anderem Zubehör. Als „Zubehoer“ in QML.

Zwei Quellen: UPower kennt, was der Linux-Kern meldet (Funkmäuse, Spielgeräte), BlueZ die Geräte an Bluetooth. Manches steht in beiden,
dann gilt eine gemeinsame Zeile. Gelesen wird nur auf ein Zeichen der beiden Dienste hin, nicht nach der Uhr."""
import re

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from gi.repository import GLib

from .dienste import rufe

UPOWER, WEG, GERAET = "org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower.Device"
EIGEN = "org.freedesktop.DBus.Properties"
# Art bei UPower -> (Zeichen in Rastona, Wort)
ARTEN = {5: ("maus", "Maus"), 6: ("tastatur", "Tastatur"), 7: ("handy", "Handy"), 8: ("handy", "Handy"), 9: ("musik", "Musikspieler"), 10: ("stift", "Zeichentablett"),
         12: ("spielgeraet", "Spielgerät"), 13: ("stift", "Stift"), 14: ("maus", "Touchpad"), 17: ("kopfhoerer", "Kopfhörer"), 18: ("lautsprecher", "Lautsprecher"),
         19: ("kopfhoerer", "Kopfhörer"), 21: ("lautsprecher", "Tongerät"), 22: ("regler", "Fernbedienung"), 23: ("drucker", "Drucker"), 25: ("kamera", "Kamera"), 26: ("uhr", "Uhr")}
RECHNER = (1, 3)                        # Netzteil und Notstrom gehören nicht zum Zubehör
STUFEN = {3: "fast leer", 4: "so gut wie leer", 5: "so gut wie leer", 6: "gut gefüllt", 7: "gut gefüllt", 8: "ganz voll"}       # Manche Geräte kennen nur grobe Stufen
LADEND, VOLL = 1, 4
KRITISCH = 5                            # Prozent; dann wird noch einmal gewarnt
ERHOLT = 10                             # So weit über der Grenze gilt ein Akku als wieder geladen
ADRESSE = re.compile(r"(?<![0-9a-f])(?:[0-9a-f]{2}[:_-]){5}[0-9a-f]{2}(?![0-9a-f])", re.I)


def adresse(*texte):
    """Die Bluetooth-Adresse aus Seriennummer oder Pfad, einheitlich geschrieben; leer, wenn keine darin steht."""
    m = next((m for t in texte if (m := ADRESSE.search(t or ""))), None)
    return re.sub("[_-]", ":", m[0]).upper() if m else ""


def aus_upower(pfad, w):
    """Eine Zeile aus den Angaben von UPower, oder None: der Akku des Rechners, ein Netzteil oder ein Gerät, das gerade nichts sagt."""
    art, zustand, stufe = w.get("Type", 0), w.get("State", 0), w.get("BatteryLevel", 1)
    if art in RECHNER or w.get("PowerSupply") or not w.get("IsPresent", True) or w.get("Percentage") is None:
        return None
    grob = STUFEN.get(stufe, "")
    if zustand == 0 and not grob and w["Percentage"] <= 0:      # schläft und hat sich noch nie gemeldet
        return None
    zeichen, wort = ARTEN.get(art, ("akku", "Gerät"))
    return {"id": pfad, "adresse": adresse(w.get("Serial"), w.get("NativePath")), "name": (w.get("Model") or "").strip() or wort, "zeichen": zeichen, "art": wort,
            "prozent": min(100, max(0, round(w["Percentage"]))), "stufe": stufe if grob else 0, "laedt": zustand == LADEND, "voll": zustand == VOLL}


def aus_bluez(geraete):
    return [{"id": g["pfad"], "adresse": g["adresse"].upper(), "name": g["name"], "zeichen": "akku" if g["zeichen"] == "bluetooth" else g["zeichen"], "art": g["art"],
             "prozent": g["akku"], "stufe": 0, "laedt": False, "voll": False} for g in geraete if g["verbunden"] and g["akku"] >= 0]


def zusammen(upower, bluez, ab):
    """Beide Quellen in einer Liste, Fastleeres zuerst. Bei Geräten in beiden weiß UPower, ob sie laden, BlueZ den Namen, den man selbst vergeben hat."""
    aus, nach = [], {}
    for z in [*bluez, *upower]:
        alt = nach.get(z["adresse"]) if z["adresse"] else None
        if alt is None:
            z = dict(z)
            aus.append(z)
            if z["adresse"]:
                nach[z["adresse"]] = z
            continue
        alt["laedt"], alt["voll"] = alt["laedt"] or z["laedt"], alt["voll"] or z["voll"]
        if alt["zeichen"] == "akku":
            alt["zeichen"], alt["art"] = z["zeichen"], z["art"]
        if alt["stufe"] and not z["stufe"]:         # genaue Prozente gehen vor grobe Stufen
            alt["prozent"], alt["stufe"] = z["prozent"], 0
    for z in aus:
        laedt = z["laedt"] or z["voll"]
        z["niedrig"] = not laedt and (z["stufe"] in (3, 4, 5) if z["stufe"] else z["prozent"] <= ab)
        z["kritisch"] = not laedt and (z["stufe"] in (4, 5) if z["stufe"] else z["prozent"] <= KRITISCH)
        z["text"] = STUFEN[z["stufe"]] if z["stufe"] else f"{z['prozent']} %"
    return sorted(aus, key=lambda z: (not z["kritisch"], not z["niedrig"], z["prozent"], z["name"].casefold(), z["id"]))


class Zubehoer(QObject):
    geaendert = pyqtSignal()

    def __init__(self, k):
        super().__init__(k)
        self.k, self.bus = k, k.system_.dbus
        self.upower, self.liste_, self.gewarnt, self.runde = [], [], {}, 0
        self.uhr = QTimer(self, singleShot=True, interval=300)
        self.uhr.timeout.connect(self.lies)
        k.funk.geaendert.connect(self.rechne)
        k.regelung.werteGeaendert.connect(self.rechne)
        if self.bus:
            bald = lambda *_: self.uhr.isActive() or self.uhr.start()      # noqa: E731
            for schnitt, was in ((EIGEN, "PropertiesChanged"), (UPOWER, None)):
                self.bus.signal_subscribe(UPOWER, schnitt, was, None, None, 0, bald)
            self.bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, UPOWER, 0, bald)
            self.lies()
        self.rechne()

    def lies(self):
        self.runde += 1
        runde, zeilen = self.runde, {}

        def alle(v):
            pfade = list(v[0]) if v else []
            offen = set(pfade)

            def eines(p, w):
                offen.discard(p)
                z = aus_upower(p, w[0]) if w else None
                if z:
                    zeilen[p] = z
                if not offen:
                    fertig()
            for p in pfade:
                rufe(self.bus, UPOWER, p, EIGEN, "GetAll", GLib.Variant("(s)", (GERAET,)), lambda w, p=p: eines(p, w))
            if not pfade:
                fertig()

        def fertig():
            if runde == self.runde:         # sonst ist schon eine neuere Abfrage unterwegs
                self.upower = [zeilen[p] for p in sorted(zeilen)]
                self.rechne()
        rufe(self.bus, UPOWER, WEG, UPOWER, "EnumerateDevices", None, alle)

    def rechne(self):
        neu = zusammen(self.upower, aus_bluez(self.k.funk.geraete), self.k.regelung("strom.zubehoer_ab"))
        if neu != self.liste_:
            self.liste_ = neu
            self.geaendert.emit()
        self.warne()

    def warne(self):
        """Je Entladung einmal bei der eingestellten Grenze und einmal kurz vor Schluss."""
        for z in self.liste_:
            wer = z["adresse"] or z["id"]
            if z["laedt"] or z["voll"] or z["stufe"] >= 6 or not z["stufe"] and z["prozent"] >= self.k.regelung("strom.zubehoer_ab") + ERHOLT:
                self.gewarnt.pop(wer, None)
            stand = 2 if z["kritisch"] else 1 if z["niedrig"] else 0
            if stand <= self.gewarnt.get(wer, 0):
                continue
            if not self.k.regelung("strom.zubehoer") or z["id"] in getattr(getattr(self.k, "iphone", None), "sitzungen", ()):       # das iPhone warnt selbst
                continue
            self.gewarnt[wer] = stand
            self.k.selbstmeldung("Akku fast leer", f"„{z['name']}“ ist fast leer. Bitte bald laden." if z["stufe"] else f"„{z['name']}“ hat noch {z['prozent']} %. Bitte bald laden.")

    @pyqtProperty("QVariantList", notify=geaendert)
    def liste(self):
        return self.liste_

    @pyqtSlot()
    def alsWidget(self):
        """Legt das Widget gleich sichtbar auf den Schreibtisch."""
        w = self.k.widgets
        w.docke(w.neu("zubehoer"), "tisch")
