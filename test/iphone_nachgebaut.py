"""Ein nachgebautes BlueZ mit einem iPhone, das Meldungen teilt. Läuft auf einem eigenen Bus, nie auf dem des Rechners.

Von Hand: python3 test/iphone_nachgebaut.py ADRESSE_DES_BUSSES   (schickt nach dem Verbinden drei Meldungen)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gi  # noqa: E402

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from rastona import iphone as i, iphonemusik as m  # noqa: E402

A, G = "/org/bluez/hci0", "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF"
ORTE = {i.ANKUENDIGUNG: G + "/service0030/char0031", i.FRAGEN: G + "/service0030/char0034", i.ANTWORTEN: G + "/service0030/char0036"}
MUSIK = {m.BEFEHLE: G + "/service0040/char0041", m.NEUES: G + "/service0040/char0044", m.GANZES: G + "/service0040/char0047"}
XML = """<node><interface name="org.freedesktop.DBus.ObjectManager"><method name="GetManagedObjects"><arg type="a{oa{sa{sv}}}" direction="out"/></method></interface>
<interface name="org.bluez.LEAdvertisingManager1"><method name="RegisterAdvertisement"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/></method>
<method name="UnregisterAdvertisement"><arg type="o" direction="in"/></method></interface>
<interface name="org.bluez.AgentManager1"><method name="RegisterAgent"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestDefaultAgent"><arg type="o" direction="in"/></method><method name="UnregisterAgent"><arg type="o" direction="in"/></method></interface>
<interface name="org.bluez.GattCharacteristic1"><method name="StartNotify"/><method name="StopNotify"/>
<method name="WriteValue"><arg type="ay" direction="in"/><arg type="a{sv}" direction="in"/></method>
<method name="ReadValue"><arg type="a{sv}" direction="in"/><arg type="ay" direction="out"/></method></interface>
<interface name="org.freedesktop.DBus.Properties"><method name="Set"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/></method></interface></node>"""


class IPhone:
    def __init__(self, bus, gekoppelt=True, stueck=20, musik=False):
        self.bus, self.stueck = bus, stueck
        self.werte = {"Powered": True, "Alias": "Laptop", "Address": "00:11:22:33:44:55", "Discoverable": False, "Pairable": False}
        self.gekoppelt, self.verbunden, self.erlaubt = gekoppelt, False, True
        self.hoert, self.schild, self.taten, self.gestellt = set(), "", [], []
        self.musik, self.akku, self.lied, self.befehle, self.gelesen = musik, None, {}, [], b""     # musik: bietet das iPhone AMS an?
        self.meldungen, self.namen = {}, {"net.whatsapp.WhatsApp": "WhatsApp", "com.apple.mobilephone": "Telefon"}
        info = {s.name: s for s in Gio.DBusNodeInfo.new_for_xml(XML).interfaces}
        for pfad, namen in (("/", ["org.freedesktop.DBus.ObjectManager"]), ("/org/bluez", ["org.bluez.AgentManager1"]), (A, ["org.bluez.LEAdvertisingManager1", "org.freedesktop.DBus.Properties"]),
                            (G, ["org.freedesktop.DBus.Properties"]), *((p, ["org.bluez.GattCharacteristic1"]) for p in (*ORTE.values(), *MUSIK.values()))):
            for n in namen:
                bus.register_object(pfad, info[n], self.ruf, None, None)
        bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", ("org.bluez", 0)), None, 0, 2000)

    def objekte(self):
        s, b, a = (lambda t: GLib.Variant("s", t)), (lambda w: GLib.Variant("b", w)), (lambda li: GLib.Variant("as", li))
        aus = {A: {i.ADAPTER: {k: GLib.Variant({bool: "b", int: "u"}.get(type(v), "s"), v) for k, v in self.werte.items()}, i.WERBUNG: {}}}
        if self.gekoppelt:
            aus[G] = {i.GERAET: {"Adapter": GLib.Variant("o", A), "Alias": s("Omas iPhone"), "Name": s("Omas iPhone"), "Address": s("AA:BB:CC:DD:EE:FF"), "Icon": s("phone"), "Paired": b(True),
                                 "Trusted": b(True), "Connected": b(self.verbunden), "ServicesResolved": b(self.verbunden), "UUIDs": a([i.DIENST])}}
            if self.verbunden:
                aus |= {p: {i.MERKMAL: {"UUID": s(u), "Notifying": b(p in self.hoert)}} for u, p in {**ORTE, **(MUSIK if self.musik else {})}.items()}
            if self.akku is not None:
                aus[G]["org.bluez.Battery1"] = {"Percentage": GLib.Variant("y", self.akku)}
        return aus

    def ruf(self, _b, wer, pfad, _s, was, werte, antwort):
        w = werte.unpack()
        self.taten.append((was, pfad))
        if was == "GetManagedObjects":
            antwort.return_value(GLib.Variant("(a{oa{sa{sv}}})", (self.objekte(),)))
            return
        if was == "Set":
            self.werte[w[1]] = w[2]
        elif was == "RegisterAdvertisement":
            self.schild = w[0]
        elif was == "UnregisterAdvertisement":
            self.schild = ""
        elif was == "StartNotify":
            if not self.erlaubt:
                antwort.return_dbus_error("org.bluez.Error.NotPermitted", "nein")
                return
            self.hoert.add(pfad)
        elif was == "StopNotify":
            self.hoert.discard(pfad)
        elif was == "ReadValue":
            antwort.return_value(GLib.Variant("(ay)", (self.gelesen,)))
            return
        elif was == "WriteValue" and pfad in MUSIK.values():
            b = bytes(w[0])
            if pfad == MUSIK[m.BEFEHLE]:
                self.befehle.append(b[0])
            elif pfad == MUSIK[m.GANZES]:
                self.gelesen = self.lied[b[0], b[1]].encode()
            else:
                for attribut in b[1:]:
                    self.spiele(b[0], attribut)
        elif was == "WriteValue":
            self.gestellt.append(bytes(w[0]))
            daten = self.antwort(bytes(w[0]))
            if daten is None:
                antwort.return_dbus_error("org.bluez.Error.Failed", "0xa2")
                return
            for n in range(0, len(daten), self.stueck):
                self.sende(ORTE[i.ANTWORTEN], daten[n:n + self.stueck])
        antwort.return_value(None)

    def antwort(self, b):
        if b[0] == 2:
            return b""
        if b[0] == 1:
            app = b[1:b.index(0, 1)].decode()
            if app not in self.namen:
                return None
            n = self.namen[app].encode()
            return b[:1] + app.encode() + b"\0\0" + struct.pack("<H", len(n)) + n
        nr = struct.unpack("<I", b[1:5])[0]
        if nr not in self.meldungen:
            return None
        teile = [t.encode() for t in self.meldungen[nr]]
        return b[:5] + b"".join(struct.pack("<BH", k, len(t)) + t for (k, _), t in zip(i.VERLANGT, teile))

    def signal(self, pfad, schnitt, werte):
        self.bus.emit_signal(None, pfad, "org.freedesktop.DBus.Properties", "PropertiesChanged", GLib.Variant("(sa{sv}as)", (schnitt, werte, [])))

    def sende(self, pfad, daten):
        self.signal(pfad, i.MERKMAL, {"Value": GLib.Variant("ay", daten)})

    def spiele(self, art, attribut, text=None):
        """Etwas am iPhone hat sich geändert; lange Werte kommen abgeschnitten."""
        if text is not None:
            self.lied[art, attribut] = text
        if (art, attribut) in self.lied:
            b = self.lied[art, attribut].encode()
            self.sende(MUSIK[m.NEUES], bytes([art, attribut, len(b) > self.stueck]) + b[:self.stueck])

    def lade(self, prozent):
        self.akku = prozent
        self.signal(G, "org.bluez.Battery1", {"Percentage": GLib.Variant("y", prozent)})

    def verbinde(self, an=True):
        self.verbunden = an
        self.hoert.clear()
        self.signal(G, i.GERAET, {"Connected": GLib.Variant("b", an), "ServicesResolved": GLib.Variant("b", an)})

    def melde(self, nr, app, titel, text, unter="", ja="", nein="Löschen", art=4, merkmale=0, was=0):
        self.meldungen[nr] = (app, titel, unter, text, ja, nein)
        self.sende(ORTE[i.ANKUENDIGUNG], struct.pack("<BBBBI", was, merkmale | (i.JA if ja else 0) | (i.NEIN if nein else 0), art, 1, nr))

    def entferne(self, nr):
        self.meldungen.pop(nr, None)
        self.sende(ORTE[i.ANKUENDIGUNG], struct.pack("<BBBBI", 2, 0, 4, 0, nr))


def verbindung(adresse):
    return Gio.DBusConnection.new_for_address_sync(adresse, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)


if __name__ == "__main__":
    p = IPhone(verbindung(sys.argv[1]))

    def los():
        if ORTE[i.ANKUENDIGUNG] in p.hoert:
            p.melde(1, "net.whatsapp.WhatsApp", "Oma", "Kommt ihr morgen zum Kaffee? Ich habe Kuchen gebacken 🍰")
            GLib.timeout_add(1500, lambda: p.melde(2, "com.apple.mobilephone", "Papa", "Eingehender Anruf", ja="Annehmen", nein="Ablehnen", art=1))
            return False
        return True
    GLib.timeout_add(1000, lambda: p.verbinde())
    GLib.timeout_add(300, los)
    GLib.MainLoop().run()
