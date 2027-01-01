"""Akkus von Maus, Tastatur, Kopfhörern und anderem Zubehör. Als „Zubehoer“ in QML.

Zwei Quellen gibt es immer: UPower kennt, was der Linux-Kern meldet (Funkmäuse, Spielgeräte), BlueZ die Geräte an Bluetooth. Manches steht in
beiden, dann gilt eine gemeinsame Zeile. Gelesen wird dort nur auf ein Zeichen der beiden Dienste hin, nicht nach der Uhr.
Zwei weitere zählen nur, wenn sie eingerichtet sind: HeadsetControl (Kopfhörer mit eigenem Funkstecker) und OpenRazer. Sie melden sich nicht von selbst."""
import json
import re
import shutil
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from gi.repository import GLib

from .vorgaenge import rufe

UPOWER, WEG, GERAET = "org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower.Device"
EIGEN = "org.freedesktop.DBus.Properties"
# Art bei UPower -> (Zeichen in Rastona, Wort)
ARTEN = {5: ("maus", "Maus"), 6: ("tastatur", "Tastatur"), 7: ("handy", "Handy"), 8: ("handy", "Handy"), 9: ("musik", "Musikspieler"), 10: ("stift", "Zeichentablett"),
         12: ("spielgeraet", "Spielgerät"), 13: ("stift", "Stift"), 14: ("maus", "Touchpad"), 17: ("kopfhoerer", "Kopfhörer"), 18: ("lautsprecher", "Lautsprecher"),
         19: ("kopfhoerer", "Kopfhörer"), 21: ("lautsprecher", "Tongerät"), 22: ("regler", "Fernbedienung"), 23: ("drucker", "Drucker"), 25: ("kamera", "Kamera"), 26: ("uhr", "Uhr")}
RECHNER = (1, 3)                        # Netzteil und Notstrom gehören nicht zum Zubehör
STUFEN = {3: "fast leer", 4: "so gut wie leer", 5: "so gut wie leer", 6: "gut gefüllt", 7: "gut gefüllt", 8: "ganz voll"}       # Manche Geräte kennen nur grobe Stufen
UNBEKANNT = 0                           # Stufe bei UPower: Die Prozentzahl daneben ist dann erfunden (immer 50)
LADEND, VOLL = 1, 4
KRITISCH = 5                            # Prozent; dann wird noch einmal gewarnt
ERHOLT = 10                             # So weit über der Grenze gilt ein Akku als wieder geladen
TAKT = 3 * 60 * 1000                    # So oft werden HeadsetControl und OpenRazer gefragt
RAZER, RAZERWEG = "org.razer", "/org/razer"
RAZERARTEN = {"mouse": ("maus", "Maus"), "keyboard": ("tastatur", "Tastatur"), "keypad": ("tastatur", "Tastatur"), "headset": ("kopfhoerer", "Kopfhörer")}
# Funkstecker, an denen Tastaturen ihren Stand verschweigen (Quelltext: github.com/Keychron/qmk_firmware, keyboards/keychron/common)
STUMM = {(0x3434, 0xD030)}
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
    bekannt = stufe != UNBEKANNT
    if not bekannt and zustand not in (LADEND, VOLL):           # ausgeschaltet, oder die Maus hängt gerade am Kabel und meldet sich dort
        return None
    zeichen, wort = ARTEN.get(art, ("akku", "Gerät"))
    return zeile(pfad, (w.get("Model") or "").strip() or wort, zeichen, wort, w["Percentage"] if bekannt else None, adresse(w.get("Serial"), w.get("NativePath")),
                 stufe if grob else 0, zustand == LADEND, zustand == VOLL)


def zeile(id, name, zeichen, art, prozent, adresse="", stufe=0, laedt=False, voll=False):
    """Ein Gerät. prozent None: Es lädt, verrät aber nicht, wie voll es ist."""
    return {"id": id, "adresse": adresse, "name": name, "zeichen": zeichen, "art": art, "bekannt": prozent is not None,
            "prozent": 0 if prozent is None else min(100, max(0, round(prozent))), "stufe": stufe, "laedt": laedt, "voll": voll}


def aus_bluez(geraete):
    return [zeile(g["pfad"], g["name"], "akku" if g["zeichen"] == "bluetooth" else g["zeichen"], g["art"], g["akku"], g["adresse"].upper())
            for g in geraete if g["verbunden"] and g["akku"] >= 0]


def aus_headsetcontrol(text):
    """Zeilen aus „headsetcontrol -o json“. Ist der Kopfhörer aus, steht dort BATTERY_UNAVAILABLE."""
    aus = []
    try:
        for g in json.loads(text)["devices"]:
            akku = g.get("battery") or {}
            stand, laedt = akku.get("level", -1), akku.get("status") == "BATTERY_CHARGING"
            if laedt or akku.get("status") == "BATTERY_AVAILABLE" and stand >= 0:
                aus.append(zeile(f"headset-{g.get('id_vendor')}-{g.get('id_product')}", str(g.get("device") or "").strip() or "Kopfhörer", "kopfhoerer", "Kopfhörer",
                                 stand if stand >= 0 else None, laedt=laedt))
    except (ValueError, KeyError, TypeError, AttributeError):       # ältere Fassungen kennen „-o json“ nicht
        return []
    return aus


def aus_razer(nummer, name, art, prozent, laedt):
    """Eine Zeile von OpenRazer oder None. 0 und -1 bedeuten dort „gerade nicht zu erfahren“, etwa weil die Maus schläft."""
    if not laedt and not (prozent and prozent > 0):
        return None
    return zeile("razer-" + nummer, name or "Razer", *RAZERARTEN.get(art, ("akku", "Gerät")), prozent if prozent and prozent > 0 else None, laedt=bool(laedt))


def modell(name):
    """Woran sich dasselbe Gerät unter zwei Namen erkennen lässt: Wörter mit Ziffern, etwa „g733“."""
    return {w for w in re.findall(r"\w+", name.casefold()) if re.search(r"\d", w)}


def stumme(wurzel="/"):
    """Namen angesteckter Funkstecker, die den Akkustand von Tastaturen nicht weitergeben."""
    aus = set()
    for d in Path(wurzel, "sys/class/hidraw").glob("*/device/uevent"):
        try:
            t = d.read_text("utf-8", "replace")
        except OSError:
            continue
        m = re.search(r"^HID_ID=0003:([0-9A-F]+):([0-9A-F]+)$", t, re.M | re.I)
        if m and (int(m[1], 16), int(m[2], 16)) in STUMM:
            n = re.search(r"^HID_NAME=(.+)$", t, re.M)
            worte = n[1].split() if n else []
            aus.add(" ".join(w for i, w in enumerate(worte) if i == 0 or w != worte[i - 1]) or "Keychron Link")      # „Keychron Keychron Link“
    return sorted(aus)


def zusammen(upower, bluez, ab, weitere=()):
    """Alle Quellen in einer Liste, Fastleeres zuerst. Bei Geräten in beiden weiß UPower, ob sie laden, BlueZ den Namen, den man selbst vergeben hat."""
    da = [modell(z["name"]) for z in (*upower, *bluez) if z["zeichen"] not in ("maus", "tastatur")]
    upower = [*upower, *(z for z in weitere if z["zeichen"] != "kopfhoerer" or not any(modell(z["name"]) & m for m in da))]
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
        if z["bekannt"] and (not alt["bekannt"] or alt["stufe"] and not z["stufe"]):         # genaue Prozente gehen vor grobe Stufen
            alt["prozent"], alt["stufe"], alt["bekannt"] = z["prozent"], z["stufe"], True
    for z in aus:
        laedt = z["laedt"] or z["voll"] or not z["bekannt"]
        z["niedrig"] = not laedt and (z["stufe"] in (3, 4, 5) if z["stufe"] else z["prozent"] <= ab)
        z["kritisch"] = not laedt and (z["stufe"] in (4, 5) if z["stufe"] else z["prozent"] <= KRITISCH)
        z["text"] = STUFEN[z["stufe"]] if z["stufe"] else f"{z['prozent']} %" if z["bekannt"] else "ganz voll" if z["voll"] else "wird geladen"
    return sorted(aus, key=lambda z: (not z["kritisch"], not z["niedrig"], not z["bekannt"], z["prozent"], z["name"].casefold(), z["id"]))


class Zubehoer(QObject):
    geaendert = pyqtSignal()

    def __init__(self, k):
        super().__init__(k)
        self.k, self.bus = k, k.system_.dbus
        self.upower, self.liste_, self.gewarnt, self.runde = [], [], {}, 0
        self.headsets, self.razer, self.stumm_, self.lauf = [], [], [], None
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
        self.sitzungsbus = getattr(k, "bus", None)
        if self.sitzungsbus:
            self.takt = QTimer(self, interval=TAKT)
            self.takt.timeout.connect(self.frage)
            self.takt.start()
            self.sitzungsbus.signal_subscribe(RAZER, "razer.devices", None, None, None, 0, lambda *_: self.frage_razer())
            QTimer.singleShot(4000, self.frage)         # erst, wenn die Oberfläche steht

    # ------------------------------------------------------------ was sich nicht von selbst meldet
    def frage(self):
        stumm = stumme()
        if stumm != self.stumm_:
            self.stumm_ = stumm
            self.geaendert.emit()
        self.frage_headset()
        self.frage_razer()

    def frage_headset(self):
        programm = shutil.which("headsetcontrol")
        if self.lauf:                       # antwortet seit der letzten Runde nicht
            self.lauf.kill()
            return
        if not programm:
            if self.headsets:
                self.headsets = []
                self.rechne()
            return
        p = self.lauf = QProcess(self)

        def ende(*_):
            if self.lauf is p:
                self.lauf = None
                self.headsets = aus_headsetcontrol(bytes(p.readAllStandardOutput()).decode("utf-8", "replace"))
                self.rechne()
                p.deleteLater()
        p.finished.connect(ende)
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and ende())
        p.start(programm, ["-b", "-o", "json"])

    def frage_razer(self):
        """Nur wenn OpenRazer schon läuft; eine Frage an den Dienst selbst würde ihn sonst starten."""
        b = self.sitzungsbus

        def besetzt(v):
            if v and v[0]:
                rufe(b, RAZER, RAZERWEG, "razer.devices", "getDevices", None, geraete)
            elif self.razer:
                self.razer = []
                self.rechne()

        def geraete(v):
            nummern, zeilen = list(v[0]) if v else [], []
            offen = len(nummern)

            def fertig(z):
                nonlocal offen
                offen -= 1
                if z:
                    zeilen.append(z)
                if offen <= 0:
                    self.razer = sorted(zeilen, key=lambda z: z["id"])
                    self.rechne()

            def eines(n):
                weg, w = f"{RAZERWEG}/device/{n}", []
                fragen = [("misc", "getDeviceName"), ("misc", "getDeviceType"), ("power", "getBattery"), ("power", "isCharging")]

                def weiter(v):
                    w.append(v[0] if v else None)
                    if len(w) < len(fragen):
                        naechste()
                    else:
                        fertig(aus_razer(n, *w))

                def naechste():
                    teil, was = fragen[len(w)]
                    rufe(b, RAZER, weg, "razer.device." + teil, was, None, weiter)
                naechste()
            for n in nummern:
                eines(n)
            if not nummern:
                fertig(None)
        rufe(b, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (RAZER,)), besetzt)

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
        neu = zusammen(self.upower, aus_bluez(self.k.funk.geraete), self.k.regelung("strom.zubehoer_ab"), [*self.headsets, *self.razer])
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

    @pyqtProperty(str, notify=geaendert)
    def stumm(self):
        """Der Funkstecker einer Tastatur, von der hier nichts zu erfahren ist; leer, sobald sie auf anderem Weg in der Liste steht."""
        return "" if any(z["zeichen"] == "tastatur" for z in self.liste_) or not self.stumm_ else self.stumm_[0]

    @pyqtSlot()
    def alsWidget(self):
        """Legt das Widget gleich sichtbar auf den Schreibtisch."""
        w = self.k.widgets
        w.docke(w.neu("zubehoer"), "tisch")
