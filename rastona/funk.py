"""Bluetooth über BlueZ: suchen, koppeln, verbinden. Als „Funk“ in QML."""
import gi
from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .modell import Zeilen  # noqa: E402

BLUEZ, GERAET, ADAPTER, AKKU = "org.bluez", "org.bluez.Device1", "org.bluez.Adapter1", "org.bluez.Battery1"
EIGEN = "org.freedesktop.DBus.Properties"
AGENT = "/io/github/mcullmann/Rastona/Kopplung"
AGENTXML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/><method name="Cancel"/>
<method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
<method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
<method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
<method name="RequestAuthorization"><arg type="o" direction="in"/></method>
<method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>"""
# Symbolname von BlueZ -> (Zeichen in Rastona, Wort)
ARTEN = {"audio-headset": ("kopfhoerer", "Kopfhörer"), "audio-headphones": ("kopfhoerer", "Kopfhörer"), "audio-card": ("lautsprecher", "Lautsprecher"),
         "input-mouse": ("maus", "Maus"), "input-keyboard": ("tastatur", "Tastatur"), "input-gaming": ("spielgeraet", "Spielgerät"),
         "input-tablet": ("stift", "Zeichentablett"), "phone": ("handy", "Handy"), "computer": ("laptop", "Computer"),
         "camera-photo": ("kamera", "Kamera"), "camera-video": ("kamera", "Kamera"), "printer": ("drucker", "Drucker"), "video-display": ("monitor", "Bildschirm")}
FEHLER = {"AuthenticationFailed": "Der Code hat nicht gepasst. Bitte noch einmal versuchen.",
          "AuthenticationCanceled": "Das Koppeln wurde abgebrochen.", "AuthenticationRejected": "Das andere Gerät hat abgelehnt.",
          "AuthenticationTimeout": "Das andere Gerät hat nicht geantwortet.", "ConnectionAttemptFailed": "Das Gerät ist nicht erreichbar. Ist es an und in der Nähe?",
          "NotReady": "Bluetooth ist gerade aus.", "InProgress": "Einen Moment, das läuft schon.", "ProfileUnavailable": "Mit diesem Gerät kann sich der Rechner so nicht verbinden."}


class Bluetooth(QObject):
    geaendert = pyqtSignal()
    frageGeaendert = pyqtSignal()
    gefragt = pyqtSignal()      # ein Gerät will etwas, auch wenn die Einstellungen zu sind

    def __init__(self, bus, befehle, eltern=None):
        super().__init__(eltern)
        self.bus, self.befehle = bus, befehle
        self.objekte = {}
        self.laeuft = {}        # Pfad -> was gerade geschieht
        self.meldungen = {}     # Pfad -> letzter Fehler
        self.frage_, self.antwort = None, None
        self.sucht = self.offen = False
        # Beim Suchen ändert sich die Funkstärke ständig. Zeilen bleiben dabei bestehen, sonst ginge mancher Klick verloren.
        self.eigene_, self.fremde_ = Zeilen("id g".split(), self), Zeilen("id g".split(), self)
        self.uhr = QTimer(self, singleShot=True, interval=250)
        self.uhr.timeout.connect(self.lies)
        if not bus:
            return
        info = Gio.DBusNodeInfo.new_for_xml(AGENTXML).interfaces[0]
        bus.register_object(AGENT, info, self.agent, None, None)
        for schnitt in (EIGEN, "org.freedesktop.DBus.ObjectManager"):
            bus.signal_subscribe(BLUEZ, schnitt, None, None, None, 0, lambda *_: self.uhr.isActive() or self.uhr.start())
        bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, BLUEZ, 0, self.dienst)
        self.dienst()

    def rufe(self, pfad, schnitt, was, werte=None, fertig=None, frist=8000):
        if not self.bus:        # Rechner ohne System-Bus: kein Bluetooth
            if fertig:
                fertig(None, "ServiceUnknown")
            return
        def da(b, r):
            fehler = ""
            v = None
            try:
                v = b.call_finish(r).unpack()
            except GLib.Error as e:
                fehler = Gio.DBusError.get_remote_error(e) or "timeout"
            if fertig:
                fertig(v, fehler.split(".")[-1])
        self.bus.call(BLUEZ, pfad, schnitt, was, werte, None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, frist, None, da)

    def dienst(self, *_):
        """BlueZ ist da oder neu gestartet: Rastona meldet sich als der, der nach Codes fragt."""
        self.rufe("/org/bluez", "org.bluez.AgentManager1", "RegisterAgent", GLib.Variant("(os)", (AGENT, "KeyboardDisplay")),
                  lambda _v, f: self.offen and not f and self.zustaendig(True))
        self.lies()

    def zustaendig(self, an):
        """Nur solange die Bluetooth-Seite offen ist, gehen Anfragen fremder Geräte an Rastona, sonst an das Programm des Systems."""
        if an:
            self.rufe("/org/bluez", "org.bluez.AgentManager1", "RequestDefaultAgent", GLib.Variant("(o)", (AGENT,)))

    # ------------------------------------------------------------ Lesen
    def lies(self):
        def da(v, _f):
            self.objekte = v[0] if v else {}
            self.melde()
        self.rufe("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, da)

    def melde(self):
        alle = self.geraete
        self.eigene_.setze([{"id": g["pfad"], "g": g} for g in alle if g["gekoppelt"]])
        self.fremde_.setze([{"id": g["pfad"], "g": g} for g in alle if not g["gekoppelt"]])
        self.geaendert.emit()

    @pyqtProperty(QObject, constant=True)
    def eigene(self):
        return self.eigene_

    @pyqtProperty(QObject, constant=True)
    def fremde(self):
        return self.fremde_

    @property
    def adapter(self):
        alle = sorted(p for p, o in self.objekte.items() if ADAPTER in o)
        an = [p for p in alle if self.objekte[p][ADAPTER].get("Powered")]
        return (an or alle or [None])[0]

    @pyqtProperty("QVariant", notify=geaendert)
    def stand(self):
        a = self.adapter
        e = self.objekte[a][ADAPTER] if a else {}
        return {"da": a is not None, "an": bool(e.get("Powered")), "sichtbar": bool(e.get("Discoverable")), "sucht": bool(e.get("Discovering")),
                "name": e.get("Alias", ""), "adresse": e.get("Address", ""), "wechselt": "adapter" in self.laeuft,
                "meldung": self.meldungen.get("adapter", ""), "verbunden": sum(1 for g in self.geraete if g["verbunden"])}

    @pyqtProperty("QVariant", notify=geaendert)
    def geraete(self):
        a = self.adapter
        aus = []
        for p, o in self.objekte.items():
            g = o.get(GERAET)
            if not g or g.get("Adapter") != a:
                continue
            # Ohne Namen ist es ein Funkzeichen aus der Nachbarschaft, mit dem niemand etwas anfangen kann.
            if not g.get("Paired") and not g.get("Name"):
                continue
            zeichen, art = ARTEN.get(g.get("Icon", ""), ("bluetooth", "Gerät"))
            aus.append({"pfad": p, "name": g.get("Alias") or g.get("Name") or g.get("Address", ""), "zeichen": zeichen, "art": art,
                        "verbunden": bool(g.get("Connected")), "gekoppelt": bool(g.get("Paired")), "auto": bool(g.get("Trusted")),
                        "akku": o.get(AKKU, {}).get("Percentage", -1), "nah": g.get("RSSI", -200), "adresse": g.get("Address", ""),
                        "senden": g.get("Icon", "") in ("phone", "computer"),
                        "laeuft": self.laeuft.get(p, ""), "meldung": self.meldungen.get(p, "")})
        return sorted(aus, key=lambda g: (not g["verbunden"], not g["gekoppelt"], g["name"].casefold()))

    # ------------------------------------------------------------ Adapter
    def setze(self, pfad, schnitt, name, wert, fertig=None):
        self.rufe(pfad, EIGEN, "Set", GLib.Variant("(ssv)", (schnitt, name, wert)), fertig)

    @pyqtSlot(bool)
    def schalte(self, an):
        a = self.adapter
        if not a:
            return
        self.laeuft["adapter"] = "schaltet"
        self.meldungen.pop("adapter", None)
        self.melde()

        def ende(_v, f):
            self.laeuft.pop("adapter", None)
            if f:
                self.meldungen["adapter"] = "Bluetooth lässt sich nicht einschalten. Gibt es am Rechner eine Taste oder einen Schalter dafür?"
            elif an and self.offen:
                self.suche(True)
            self.lies()

        def erster(v, f):
            if f and an:        # meist hält der Flugmodus den Funk fest
                self.befehle.los(["rfkill", "unblock", "bluetooth"],
                                 lambda *_: QTimer.singleShot(600, lambda: self.setze(a, ADAPTER, "Powered", GLib.Variant("b", True), ende)))
            else:
                ende(v, f)
        self.setze(a, ADAPTER, "Powered", GLib.Variant("b", an), erster)

    @pyqtSlot(bool)
    def oeffne(self, offen):
        """Die Bluetooth-Seite ist zu sehen (dann wird gesucht) oder nicht mehr."""
        self.offen = offen
        if offen:
            self.zustaendig(True)
        elif self.bus:
            self.rufe("/org/bluez", "org.bluez.AgentManager1", "UnregisterAgent", GLib.Variant("(o)", (AGENT,)), lambda *_: self.dienst())
        self.suche(offen)

    @pyqtSlot(bool)
    def suche(self, an):
        a = self.adapter
        if a and self.objekte[a][ADAPTER].get("Powered") and an != self.sucht:
            self.sucht = an
            self.rufe(a, ADAPTER, "StartDiscovery" if an else "StopDiscovery", None, lambda _v, f: f and setattr(self, "sucht", False))

    @pyqtSlot(bool)
    def sichtbar(self, an):
        if self.adapter:
            self.setze(self.adapter, ADAPTER, "Discoverable", GLib.Variant("b", an))

    @pyqtSlot(str)
    def nenne(self, name):
        if self.adapter and name.strip():
            self.setze(self.adapter, ADAPTER, "Alias", GLib.Variant("s", name.strip()[:60]))

    # ------------------------------------------------------------ Geräte
    def tu(self, pfad, text, was, danach=None, frist=60000):
        self.laeuft[pfad] = text
        self.meldungen.pop(pfad, None)
        self.melde()

        def da(_v, f):
            self.laeuft.pop(pfad, None)
            if f and f != "AlreadyExists" and not (was == "Connect" and f == "AlreadyConnected"):
                self.meldungen[pfad] = FEHLER.get(f, "Das hat nicht geklappt. Ist das Gerät an und in der Nähe?")
                if was == "Pair":
                    self.frage_ = None
                    self.frageGeaendert.emit()
            elif danach:
                danach()
            self.lies()
        self.rufe(pfad, GERAET, was, None, da, frist)

    @pyqtSlot(str)
    def verbinde(self, pfad):
        g = self.objekte.get(pfad, {}).get(GERAET)
        if not g:
            return
        if g.get("Paired"):
            self.tu(pfad, "Verbinde …", "Connect")
            return

        def gekoppelt():
            self.setze(pfad, GERAET, "Trusted", GLib.Variant("b", True))
            self.tu(pfad, "Verbinde …", "Connect")
        self.tu(pfad, "Kopple …", "Pair", gekoppelt)

    @pyqtSlot(str)
    def trenne(self, pfad):
        self.tu(pfad, "Trenne …", "Disconnect")

    @pyqtSlot(str)
    def brichAb(self, pfad):
        self.rufe(pfad, GERAET, "CancelPairing")

    @pyqtSlot(str)
    def vergiss(self, pfad):
        if self.adapter:
            self.rufe(self.adapter, ADAPTER, "RemoveDevice", GLib.Variant("(o)", (pfad,)), lambda *_: self.lies())

    @pyqtSlot(str, bool)
    def auto(self, pfad, an):
        self.setze(pfad, GERAET, "Trusted", GLib.Variant("b", an))

    @pyqtSlot(str, str)
    def umbenennen(self, pfad, name):
        self.setze(pfad, GERAET, "Alias", GLib.Variant("s", name.strip()[:60]))

    @pyqtSlot(str)
    def sendeDatei(self, pfad):
        g = self.objekte.get(pfad, {}).get(GERAET, {})
        self.befehle.los(["blueman-sendto", "--device=" + g.get("Address", "")])

    # ------------------------------------------------------------ Fragen beim Koppeln
    @pyqtProperty("QVariant", notify=frageGeaendert)
    def frage(self):
        return self.frage_

    def agent(self, _b, _wer, _pfad, _schnitt, was, werte, antwort):
        w = werte.unpack()
        if was in ("Release", "Cancel"):
            self.frage_ = self.antwort = None
            self.frageGeaendert.emit()
            antwort.return_value(None)
            return
        g = self.objekte.get(w[0], {}).get(GERAET, {})
        name = g.get("Alias") or "Ein Gerät"
        if was == "AuthorizeService" and g.get("Paired") and g.get("Trusted"):
            antwort.return_value(None)
            return
        code = str(w[1]) if was == "DisplayPinCode" else f"{w[1]:06}" if was in ("DisplayPasskey", "RequestConfirmation") else ""
        self.frage_ = {"geraet": w[0], "name": name, "code": code,
                       "art": {"RequestConfirmation": "vergleich", "DisplayPinCode": "zeige", "DisplayPasskey": "zeige",
                               "RequestPinCode": "eingabe", "RequestPasskey": "eingabe"}.get(was, "erlaube")}
        if self.frage_["art"] == "zeige":
            antwort.return_value(None)
        else:
            self.antwort = (antwort, was)
        self.frageGeaendert.emit()
        if not self.offen:
            self.gefragt.emit()

    @pyqtSlot(bool, str)
    def antworte(self, ja, text=""):
        frage, offen = self.frage_, self.antwort
        self.frage_ = self.antwort = None
        self.frageGeaendert.emit()
        if offen is None:
            if not ja and frage:
                self.brichAb(frage["geraet"])
            return
        antwort, was = offen
        if not ja or was == "RequestPasskey" and not text.isdigit():
            antwort.return_dbus_error("org.bluez.Error.Rejected", "abgelehnt")
        elif was == "RequestPinCode":
            antwort.return_value(GLib.Variant("(s)", (text[:16],)))
        elif was == "RequestPasskey":
            antwort.return_value(GLib.Variant("(u)", (min(int(text), 999999),)))
        else:
            antwort.return_value(None)
