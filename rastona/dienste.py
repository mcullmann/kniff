"""Was eine Oberfläche dem System bereitstellt: Benachrichtigungen, Infobereich, Ton, Netz, Akku, Ausschalten."""
import os
import re
import shutil
import struct
import subprocess
import time

import gi
from PyQt6.QtCore import QByteArray, QObject, QProcess, QProcessEnvironment, QTimer, pyqtSignal

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import start  # noqa: E402
from .kinderzeit import dauer  # noqa: E402


def englisch():
    """Hilfsprogramme antworten damit immer gleich, egal welche Sprache eingestellt ist."""
    u = QProcessEnvironment.systemEnvironment()
    u.insert("LC_ALL", "C.UTF-8")
    return u


class Befehle(QObject):
    """Startet Hilfsprogramme, ohne die Oberfläche anzuhalten."""

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.laufend = set()

    def los(self, befehl, fertig=None, eingabe=None):
        if not shutil.which(befehl[0]):
            if fertig:
                fertig(127, "", befehl[0] + " fehlt")
            return
        p = QProcess(self)
        p.setProcessEnvironment(englisch())
        self.laufend.add(p)

        def ende(code, _art=None):
            self.laufend.discard(p)
            aus = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            fehl = bytes(p.readAllStandardError()).decode("utf-8", "replace")
            p.deleteLater()
            if fertig:
                fertig(code, aus, fehl)
        p.finished.connect(ende)
        p.start(befehl[0], befehl[1:])
        if eingabe is not None:
            p.write(QByteArray(eingabe.encode()))
        p.closeWriteChannel()


def rufe(bus, name, pfad, schnittstelle, was, werte=None, fertig=None, frist=5000):
    def antwort(b, r):
        try:
            v = b.call_finish(r).unpack()
        except GLib.Error as e:
            v = None
            if fertig is None and "ServiceUnknown" not in e.message:
                print(f"rastona: {was}: {e.message}")
        if fertig:
            fertig(v)
    bus.call(name, pfad, schnittstelle, was, werte, None, Gio.DBusCallFlags.NONE, frist, None, antwort)


# ---------------------------------------------------------------- Benachrichtigungen
MELDUNGEN = """<node><interface name="org.freedesktop.Notifications">
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
</interface></node>"""


def nur_text(t):
    """Nachrichten dürfen Auszeichnungen enthalten; gezeigt wird reiner Text."""
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"</?(b|i|u|a|img)\b[^>]*>", "", t)
    for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&#39;", "'"), ("&amp;", "&")):
        t = t.replace(a, b)
    return t


class Benachrichtigungen(QObject):
    geaendert = pyqtSignal()
    neu = pyqtSignal(dict)
    weg = pyqtSignal(int)

    def __init__(self, bus, bildablage, eltern=None):
        super().__init__(eltern)
        self.bus, self.ablage = bus, bildablage
        self.liste, self.nummer, self.uhren = [], 0, {}
        info = Gio.DBusNodeInfo.new_for_xml(MELDUNGEN).interfaces[0]
        bus.register_object("/org/freedesktop/Notifications", info, self.ruf, None, None)
        Gio.bus_own_name_on_connection(bus, "org.freedesktop.Notifications", Gio.BusNameOwnerFlags.REPLACE, None, None)

    def ruf(self, _bus, _wer, _pfad, _schnitt, was, werte, antwort):
        if was == "GetCapabilities":
            antwort.return_value(GLib.Variant("(as)", (["body", "actions", "icon-static", "persistence"],)))
        elif was == "GetServerInformation":
            antwort.return_value(GLib.Variant("(ssss)", ("Rastona", "Rastona", "1", "1.2")))
        elif was == "CloseNotification":
            self.schliesse(werte.unpack()[0], 3)
            antwort.return_value(None)
        elif was == "Notify":
            programm, ersetzt, bild, titel, text, tun, hinweise, frist = werte.unpack()
            if not ersetzt:
                self.nummer += 1
                ersetzt = self.nummer
            roh = hinweise.get("image-data") or hinweise.get("image_data") or hinweise.get("icon_data")
            pfad = hinweise.get("image-path") or hinweise.get("image_path") or bild
            if roh:
                b, h, zeile, alpha, _tiefe, kan, daten = roh
                pfad = self.ablage.merke_roh(f"meldung-{ersetzt}", b, h, zeile, alpha, bytes(daten))
            m = {"id": ersetzt, "programm": programm, "bild": pfad or "", "titel": nur_text(titel), "text": nur_text(text).strip(),
                 "tun": [{"id": a, "name": n} for a, n in zip(tun[::2], tun[1::2])], "zeit": time.strftime("%H:%M"),
                 "wichtig": hinweise.get("urgency", 1) == 2, "fluechtig": bool(hinweise.get("transient", False))}
            self.liste = [m] + [x for x in self.liste if x["id"] != ersetzt][:49]
            self.neu.emit(m)
            self.geaendert.emit()
            antwort.return_value(GLib.Variant("(u)", (ersetzt,)))

    def schliesse(self, nummer, grund=2):
        if any(m["id"] == nummer for m in self.liste):
            self.liste = [m for m in self.liste if m["id"] != nummer]
            self.bus.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "NotificationClosed",
                                 GLib.Variant("(uu)", (nummer, grund)))
            self.weg.emit(nummer)
            self.geaendert.emit()

    def tue(self, nummer, aktion):
        self.bus.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "ActionInvoked",
                             GLib.Variant("(us)", (nummer, aktion)))
        self.schliesse(nummer)


# ---------------------------------------------------------------- Infobereich
WAECHTER = """<node><interface name="org.kde.StatusNotifierWatcher">
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
<method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/>
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<property name="ProtocolVersion" type="i" access="read"/>
<signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
<signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
<signal name="StatusNotifierHostRegistered"/>
</interface></node>"""
SNI = "org.kde.StatusNotifierItem"
XAPP = "org.x.StatusIcon"
# Netz, Ton und Bluetooth zeigt Rastona selbst.
EIGENE = ("nm-applet", "network", "xapp-sn-watcher", "blueman")


class Infobereich(QObject):
    geaendert = pyqtSignal()
    menue = pyqtSignal(object)

    def __init__(self, bus, bildablage, eltern=None, alt=None):
        super().__init__(eltern)
        self.bus, self.ablage = bus, bildablage
        self.alt = alt          # Symbole älterer Programme, siehe altsymbole.py
        self.eintraege = {}
        info = Gio.DBusNodeInfo.new_for_xml(WAECHTER).interfaces[0]
        bus.register_object("/StatusNotifierWatcher", info, self.ruf, self.eigenschaft, None)
        Gio.bus_own_name_on_connection(bus, "org.kde.StatusNotifierWatcher", Gio.BusNameOwnerFlags.REPLACE, None, None)
        Gio.bus_own_name_on_connection(bus, f"org.kde.StatusNotifierHost-{os.getpid()}", 0, None, None)
        # Mint-Programme melden sich nur bei einem solchen Namen mit ihren eigenen Symbolen.
        Gio.bus_own_name_on_connection(bus, f"org.x.StatusIconMonitor.rastona_{os.getpid()}", 0, None, None)
        for schnitt in (SNI, "org.freedesktop.DBus.Properties"):
            bus.signal_subscribe(None, schnitt, None, None, None, 0, self.meldung)
        bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, None, 0, self.besitzer)
        rufe(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None,
             lambda v: [self.xapp(n) for n in (v[0] if v else [])])
        self.sammler = QTimer(self, singleShot=True, interval=80)
        self.sammler.timeout.connect(self.geaendert)
        if alt:
            alt.geaendert.connect(self.sammler.start)
            self.sammler.start()

    def eigenschaft(self, _b, _w, _p, _s, name):
        return {"RegisteredStatusNotifierItems": GLib.Variant("as", [k for k, e in self.eintraege.items() if e["art"] == "sni"]),
                "IsStatusNotifierHostRegistered": GLib.Variant("b", True), "ProtocolVersion": GLib.Variant("i", 0)}[name]

    def ruf(self, _bus, wer, _pfad, _schnitt, was, werte, antwort):
        if was == "RegisterStatusNotifierItem":
            s = werte.unpack()[0]
            name, pfad = (wer, s) if s.startswith("/") else (s, "/StatusNotifierItem")
            k = name + pfad
            if k not in self.eintraege:
                self.eintraege[k] = {"art": "sni", "name": name, "wer": wer, "pfad": pfad, "e": {}}
                self.signal("StatusNotifierItemRegistered", k)
            self.lies(k)
        antwort.return_value(None)

    def signal(self, name, k):
        self.bus.emit_signal(None, "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher", name, GLib.Variant("(s)", (k,)))

    def xapp(self, name):
        if name.startswith(XAPP + "."):
            def objekte(v):
                for pfad, _schnitte in ((v or [{}])[0]).items():
                    k = name + pfad
                    self.eintraege[k] = {"art": "xapp", "name": name, "wer": name, "pfad": pfad, "e": {}}
                    self.lies(k)
            rufe(self.bus, name, "/org/x/StatusIcon", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, objekte)

    def besitzer(self, _b, _w, _p, _s, _n, werte):
        name, _alt, neu = werte.unpack()
        if neu:
            self.xapp(name)
            return
        for k in [k for k, e in self.eintraege.items() if name in (e["name"], e["wer"])]:
            del self.eintraege[k]
            self.signal("StatusNotifierItemUnregistered", k)
            self.sammler.start()

    def meldung(self, _b, wer, pfad, _s, _n, _werte):
        for k, e in self.eintraege.items():
            if e["pfad"] == pfad and (wer in (e["wer"], e["name"], e.get("eigner")) or e["art"] == "xapp"):
                self.lies(k)

    def lies(self, k):
        e = self.eintraege[k]
        schnitt = SNI if e["art"] == "sni" else XAPP

        def da(v):
            if v and k in self.eintraege:
                e["e"] = v[0]
                self.sammler.start()
        rufe(self.bus, e["name"], e["pfad"], "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (schnitt,)), da)

    def zeilen(self):
        aus = []
        for k, e in self.eintraege.items():
            v = e["e"]
            if not v:
                continue
            if e["art"] == "xapp":
                if not v.get("Visible") or any(x in (v.get("Name") or "") for x in EIGENE):
                    continue
                aus.append({"id": k, "bild": v.get("IconName") or "image-missing", "name": v.get("TooltipText") or v.get("Name") or "",
                            "text": v.get("Label") or "", "ruft": False})
                continue
            if v.get("Status") == "Passive" or any(x in (v.get("Id") or "") for x in EIGENE):
                continue
            ruft = v.get("Status") == "NeedsAttention"
            bild = (v.get("AttentionIconName") if ruft else "") or v.get("IconName") or ""
            if bild and not bild.startswith("/") and v.get("IconThemePath"):
                for endung in (".svg", ".png"):
                    for wo in ("", "/hicolor/scalable/apps", "/hicolor/22x22/apps", "/hicolor/24x24/apps", "/hicolor/22x22/status"):
                        p = f"{v['IconThemePath']}{wo}/{bild}{endung}"
                        if os.path.exists(p):
                            bild = p
                            break
            if not bild and v.get("IconPixmap"):
                b, h, daten = max(v["IconPixmap"], key=lambda t: (t[0] <= 64, t[0]))
                daten = bytes(daten)
                if b > 0 and h > 0 and len(daten) >= b * h * 4:
                    argb = struct.pack(f"={b * h}I", *struct.unpack(f">{b * h}I", daten[:b * h * 4]))
                    bild = self.ablage.merke_argb(f"info-{abs(hash(k))}", b, h, argb)
            tipp = v.get("ToolTip")
            aus.append({"id": k, "bild": bild or "application-x-executable", "text": "", "ruft": ruft,
                        "name": nur_text((tipp[2] if tipp and len(tipp) > 2 else "") or v.get("Title") or v.get("Id") or "")})
        for n, name, klasse, (g, bild) in self.alt.zeilen() if self.alt else ():
            if not any(x in klasse.lower() for x in EIGENE):
                aus.append({"id": f"alt:{n}", "bild": self.ablage.merke_argb(f"info-alt-{n}", g, g, bild), "name": klasse if not name or name == "JavaEmbeddedFrame" else name, "text": "", "ruft": False})
        return aus

    def klick(self, k, taste, x, y):
        """taste: 1 links, 2 Mitte, 3 rechts"""
        if k.startswith("alt:"):
            self.alt.klick(int(k[4:]), taste)
            return
        e = self.eintraege.get(k)
        if not e:
            return
        if e["art"] == "xapp":
            for was in ("ButtonPress", "ButtonRelease"):
                rufe(self.bus, e["name"], e["pfad"], XAPP, was, GLib.Variant("(iiuui)", (x, y, taste, 0, 3)))
            return
        ort = GLib.Variant("(ii)", (x, y))
        menue = e["e"].get("Menu")
        if menue and menue != "/NO_DBUSMENU" and (taste == 3 or e["e"].get("ItemIsMenu")):
            self.hole_menue(k, menue)
        elif taste == 1:
            # Manche Programme kennen nur ein Menü und lehnen den Klick ab.
            def antwort(v):
                if v is None and menue:
                    self.hole_menue(k, menue)
            rufe(self.bus, e["name"], e["pfad"], SNI, "Activate", ort, antwort)
        else:
            rufe(self.bus, e["name"], e["pfad"], SNI, "ContextMenu" if taste == 3 else "SecondaryActivate", ort)

    def hole_menue(self, k, pfad):
        e = self.eintraege[k]

        def zeilen(knoten):
            aus = []
            for v in knoten[2]:
                nr, eig, _kinder = v
                if eig.get("visible") is False:
                    continue
                if eig.get("type") == "separator":
                    aus.append({"trenner": True})
                    continue
                aus.append({"name": re.sub(r"_(.)", r"\1", eig.get("label", "")), "aktiv": eig.get("enabled", True),
                            "haken": eig.get("toggle-state", 0) == 1 and bool(eig.get("toggle-type")), "nr": nr, "bild": eig.get("icon-name", ""),
                            "unter": zeilen(v)})
            return aus

        def da(v):
            if v:
                self.menue.emit({"art": "info", "id": k, "pfad": pfad, "zeilen": zeilen(v[1])})
        def bereit(_v):
            rufe(self.bus, e["name"], pfad, "com.canonical.dbusmenu", "GetLayout", GLib.Variant("(iias)", (0, -1, [])), da)
        rufe(self.bus, e["name"], pfad, "com.canonical.dbusmenu", "AboutToShow", GLib.Variant("(i)", (0,)), bereit, 1000)

    def menue_klick(self, k, pfad, nr):
        e = self.eintraege.get(k)
        if e:
            rufe(self.bus, e["name"], pfad, "com.canonical.dbusmenu", "Event",
                 GLib.Variant("(isvu)", (nr, "clicked", GLib.Variant("i", 0), int(time.time()) & 0xFFFFFFFF)))


# ---------------------------------------------------------------- Ton, Netz, Akku, Helligkeit
class System(QObject):
    geaendert = pyqtSignal()
    anzeige = pyqtSignal(str, int)      # kurze Einblendung: was, Prozent
    hinweis = pyqtSignal(str)
    tongeraete = pyqtSignal()           # Geräte, Programme oder Lautstärken haben sich geändert
    tonmax = 100
    grenzen = (10, 5)                   # Prozent, bei denen der leere Akku gemeldet wird

    def __init__(self, befehle, eltern=None):
        super().__init__(eltern)
        self.b = befehle
        self.werte = {"ton": -1, "stumm": False, "akku": -1, "laedt": False, "akkutext": "", "netz": "", "netzart": "keins",
                      "netzstaerke": 0, "wlan": False, "wlanan": False, "netze": [], "hell": -1, "bluetooth": False, "sucht": False}
        self.dbus = None
        try:
            self.dbus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error as e:
            print("rastona: kein System-Bus:", e.message)
        self.tonmelder = None
        self.netzuhr = QTimer(self, singleShot=True, interval=400)
        self.netzuhr.timeout.connect(self.lies_netz)
        self.tonuhr = QTimer(self, singleShot=True, interval=60)
        self.tonuhr.timeout.connect(self.lies_ton)
        if self.dbus:
            self.dbus.signal_subscribe("org.freedesktop.NetworkManager", None, None, None, None, 0, lambda *a: self.netzuhr.start())
            self.dbus.signal_subscribe("org.freedesktop.UPower", "org.freedesktop.DBus.Properties", None, None, None, 0, lambda *a: self.lies_akku())
        self.hoere_ton()
        self.lies_netz()
        self.lies_akku()
        self.lies_hell()
        self.werte["bluetooth"] = bool(shutil.which("blueman-manager"))

    def setze(self, **neu):
        if any(self.werte[k] != v for k, v in neu.items()):
            self.werte.update(neu)
            self.geaendert.emit()

    # Ton
    def hoere_ton(self):
        if not shutil.which("pactl"):
            return
        self.tonmelder = QProcess(self)
        self.tonmelder.setProcessEnvironment(englisch())
        self.tonmelder.readyReadStandardOutput.connect(self.ton_meldet)
        self.tonmelder.finished.connect(lambda *a: QTimer.singleShot(5000, self.hoere_ton))
        self.tonmelder.start("pactl", ["subscribe"])
        self.tonuhr.start()

    def ton_meldet(self):
        t = bytes(self.tonmelder.readAllStandardOutput()).decode("utf-8", "replace")
        if " on sink #" in t or " on server" in t:
            self.tonuhr.start()
        if re.search(r" on (sink|source|sink-input|card|server)\b", t):
            self.tongeraete.emit()

    def lies_ton(self):
        def laut(code, aus, _f):
            m = re.search(r"(\d+)%", aus)
            if code == 0 and m:
                self.setze(ton=int(m[1]))
        self.b.los(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], laut)
        self.b.los(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], lambda c, a, f: c == 0 and self.setze(stumm="yes" in a))

    def ton(self, prozent):
        prozent = max(0, min(self.tonmax, prozent))
        self.b.los(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{prozent}%"])
        if self.werte["stumm"] and prozent:
            self.b.los(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"])
        self.setze(ton=prozent)

    def ton_um(self, schritt):
        self.ton(max(self.werte["ton"], 0) + schritt)
        self.anzeige.emit("ton", self.werte["ton"])

    def stumm(self, zeigen=True):
        self.b.los(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
        self.setze(stumm=not self.werte["stumm"])
        if zeigen:
            self.anzeige.emit("stumm" if self.werte["stumm"] else "ton", self.werte["ton"])

    # Netz
    def lies_netz(self):
        def da(code, aus, _f):
            if code:
                return
            neu = {"netz": "", "netzart": "keins", "wlan": False}
            for z in aus.splitlines():
                art, zustand, name = (re.split(r"(?<!\\):", z) + ["", "", ""])[:3]
                neu["wlan"] = neu["wlan"] or art == "wifi"
                if zustand == "connected" and art in ("ethernet", "wifi") and neu["netzart"] != "kabel":
                    neu.update(netz=name.replace("\\:", ":"), netzart="kabel" if art == "ethernet" else "wlan")
            self.setze(**neu)
            if neu["wlan"]:
                self.b.los(["nmcli", "-t", "-f", "WIFI", "radio"], lambda c, a, f: self.setze(wlanan=a.strip() == "enabled"))
                self.lies_netze(False)
        self.b.los(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], da)

    def lies_netze(self, suchen=True):
        def da(code, aus, _f):
            netze = {}
            for z in aus.splitlines():
                an, staerke, sicher, name = (re.split(r"(?<!\\):", z, maxsplit=3) + [""] * 4)[:4]
                name = name.replace("\\:", ":").replace("\\\\", "\\")
                if name and (name not in netze or an == "*" or int(staerke or 0) > netze[name]["staerke"] and not netze[name]["an"]):
                    netze[name] = {"name": name, "staerke": int(staerke or 0), "sicher": sicher not in ("", "--"), "an": an == "*"}
            liste = sorted(netze.values(), key=lambda n: (not n["an"], -n["staerke"]))[:12]
            self.setze(netze=liste, sucht=False, netzstaerke=next((n["staerke"] for n in liste if n["an"]), 0))
        if suchen:
            self.setze(sucht=True)
        self.b.los(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", "--rescan", "yes" if suchen else "no"], da)

    def verbinde(self, name, passwort, fertig):
        """Das Passwort geht über die Eingabe, damit es in keiner Prozessliste steht."""
        def da(code, aus, fehl):
            t = (aus + fehl).lower()
            fertig("" if code == 0 else "passwort" if "secrets" in t or "password" in t or "802-11" in t else "fehler")
            self.netzuhr.start()

        def bekannt(code, aus, _f):
            namen = [z.replace("\\:", ":") for z in aus.splitlines()]
            if name in namen and not passwort:
                self.b.los(["nmcli", "connection", "up", "id", name], da)
            elif passwort:
                self.b.los(["nmcli", "--ask", "device", "wifi", "connect", name], da, passwort + "\n")
            else:
                self.b.los(["nmcli", "device", "wifi", "connect", name], da)
        self.b.los(["nmcli", "-t", "-f", "NAME", "connection"], bekannt)

    def wlan(self, an):
        self.b.los(["nmcli", "radio", "wifi", "on" if an else "off"], lambda *a: self.netzuhr.start())
        self.setze(wlanan=an)

    # Akku
    def lies_akku(self):
        if not self.dbus:
            return

        def da(v):
            if not v or not v[0].get("IsPresent"):
                return
            v = v[0]
            laedt = v.get("State") in (1, 4, 5)
            rest = v.get("TimeToFull" if laedt else "TimeToEmpty", 0)
            text = dauer(rest) if rest else ""
            alt, neu = self.werte["akku"], round(v.get("Percentage", 0))
            self.setze(akku=neu, laedt=laedt, akkutext=(f"voll in {text}" if laedt else f"noch {text}") if text else ("lädt" if laedt else ""))
            for grenze in self.grenzen:
                if not laedt and neu <= grenze < alt:
                    self.hinweis.emit(f"Der Akku hat nur noch {neu} %. Bitte das Ladekabel anstecken.")
        rufe(self.dbus, "org.freedesktop.UPower", "/org/freedesktop/UPower/devices/DisplayDevice", "org.freedesktop.DBus.Properties",
             "GetAll", GLib.Variant("(s)", ("org.freedesktop.UPower.Device",)), da)

    # Helligkeit: über die Anmeldeverwaltung, das braucht keine besonderen Rechte
    def geraet(self):
        try:
            namen = sorted(os.listdir("/sys/class/backlight"))
        except OSError:
            return None
        return namen[0] if namen else None

    def lies_hell(self):
        g = self.geraet()
        if g:
            try:
                with open(f"/sys/class/backlight/{g}/brightness") as a, open(f"/sys/class/backlight/{g}/max_brightness") as b:
                    self.setze(hell=round(100 * int(a.read()) / int(b.read())))
            except (OSError, ValueError, ZeroDivisionError):
                pass

    def hell(self, prozent):
        g = self.geraet()
        if not g or not self.dbus:
            return
        prozent = max(2, min(100, prozent))
        with open(f"/sys/class/backlight/{g}/max_brightness") as b:
            wert = round(int(b.read()) * prozent / 100)
        rufe(self.dbus, "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness",
             GLib.Variant("(ssu)", ("backlight", g, wert)))
        self.setze(hell=prozent)

    def hell_um(self, schritt):
        self.lies_hell()
        if self.werte["hell"] >= 0:
            self.hell(self.werte["hell"] + schritt)
            self.anzeige.emit("hell", self.werte["hell"])

    # Ausschalten
    def strom(self, was):
        if self.dbus:
            rufe(self.dbus, "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                 {"aus": "PowerOff", "neustart": "Reboot", "schlaf": "Suspend"}[was], GLib.Variant("(b)", (True,)), None, 60000)

    def medien(self, was):
        """Wiedergabe steuern: an den Spieler, der gerade läuft, sonst an den ersten; Handys kommen zuletzt."""
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def namen(v):
            spieler = sorted((n for n in (v[0] if v else []) if n.startswith("org.mpris.MediaPlayer2.")), key=lambda n: "rastona_iphone" in n or "kdeconnect" in n)
            offen, laufend = set(spieler), []

            def antwort(v, n):
                offen.discard(n)
                if v and v[0] == "Playing":
                    laufend.append(n)
                if not offen:
                    rufe(bus, min(laufend or spieler, key=spieler.index), "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", was)
            for n in spieler:
                rufe(bus, n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "PlaybackStatus")), lambda v, n=n: antwort(v, n), 700)
        rufe(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None, namen)


# ---------------------------------------------------------------- „Im Ordner zeigen“
def zeige_im_ordner(bus):
    """Andere Programme, etwa Firefox bei Downloads, bitten über diesen Dienst darum, eine Datei in ihrem Ordner zu zeigen."""
    name, args = "org.freedesktop.FileManager1", '<arg type="as" direction="in"/><arg type="s" direction="in"/>'
    xml = f'<node><interface name="{name}">' + "".join(f'<method name="{m}">{args}</method>' for m in ("ShowFolders", "ShowItems", "ShowItemProperties")) + "</interface></node>"

    def ruf(_b, _w, _p, _s, was, werte, antwort):
        antwort.return_value(None)
        subprocess.Popen(start("rastona", "dateien", *([] if was == "ShowFolders" else ["--zeige"]), *werte.unpack()[0]), start_new_session=True)
    bus.register_object("/org/freedesktop/FileManager1", Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], ruf, None, None)
    Gio.bus_own_name_on_connection(bus, name, Gio.BusNameOwnerFlags.NONE, None, None)
