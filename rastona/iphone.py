"""Meldungen vom iPhone über Bluetooth, ohne App. Apple bietet dafür den „Apple Notification Center Service“ (ANCS), den auch Uhren anderer Hersteller nutzen.

Ablauf: Der Rechner macht sich per Bluetooth Low Energy bemerkbar, das iPhone verbindet sich mit ihm, wird gekoppelt und fragt einmal, ob es
Meldungen teilen darf. Danach erscheinen drei Merkmale (GATT) am Gerät: eins kündigt Meldungen an, eins nimmt Fragen, eins liefert die Antworten.
Beschreibung von Apple: „Apple Notification Center Service (ANCS) Specification“.
Der obere Teil braucht weder Bluetooth noch Bildschirm.
"""
import json
import os
import re
import struct
import time
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import einstellungen, iphonemusik  # noqa: E402

DIENST = "7905f431-b5ce-4e99-a40f-4b1e122d00d0"
ANKUENDIGUNG = "9fbf120d-6301-42d9-8c58-25e699a21dbd"
FRAGEN = "69d1d8f3-45e1-49a8-9821-9bbdfdaad9d9"
ANTWORTEN = "22eac6e9-24d6-4bb5-be44-b36ace7c7bfb"
LAUTLOS, WICHTIG, SCHON_DA, JA, NEIN = 1, 2, 4, 8, 16
APP, TITEL, UNTERTITEL, TEXT, JAWORT, NEINWORT = 0, 1, 2, 3, 6, 7
VERLANGT = ((APP, 0), (TITEL, 200), (UNTERTITEL, 200), (TEXT, 1000), (JAWORT, 0), (NEINWORT, 0))
ANRUF = 1
BLUEZ, GERAET, ADAPTER, MERKMAL, WERBUNG = "org.bluez", "org.bluez.Device1", "org.bluez.Adapter1", "org.bluez.GattCharacteristic1", "org.bluez.LEAdvertisingManager1"
AKKU = "org.bluez.Battery1"
AKKU_LEER = 15      # Prozent, ab denen Rastona einmal Bescheid sagt
SCHILD = "/io/github/mcullmann/Rastona/Handy"
SCHILDXML = """<node><interface name="org.bluez.LEAdvertisement1"><method name="Release"/>
<property name="Type" type="s" access="read"/><property name="SolicitUUIDs" type="as" access="read"/>
<property name="Includes" type="as" access="read"/></interface></node>"""


# ------------------------------------------------------------ Sprache des iPhones
def lies_ankuendigung(b):
    """8 Bytes -> {was: neu|anders|weg, merkmale, art, nr} oder None"""
    if len(b) < 8 or b[0] > 2:
        return None
    was, merkmale, art, _zahl, nr = struct.unpack("<BBBBI", b[:8])
    return {"was": ("neu", "anders", "weg")[was], "merkmale": merkmale, "art": art, "nr": nr}


def frage_meldung(nr):
    return struct.pack("<BI", 0, nr) + b"".join(struct.pack("<BH", k, n) if n else bytes([k]) for k, n in VERLANGT)


def frage_app(kennung):
    return b"\x01" + kennung.encode() + b"\0\0"


def tu(nr, ja):
    return struct.pack("<BIB", 2, nr, 0 if ja else 1)


def lies_antwort(b, felder):
    """Setzt die Antwort zusammen, die in Stücken kommt. Vollständig: (Schlüssel, {Feld: Text}); sonst None. Schlüssel ist die Nummer oder die App."""
    if b[:1] == b"\0" and len(b) >= 5:
        schluessel, i = struct.unpack("<I", b[1:5])[0], 5
    elif b[:1] == b"\1" and b"\0" in b[1:]:
        i = b.index(0, 1) + 1
        schluessel = b[1:i - 1].decode("utf-8", "replace")
    else:
        return None
    aus = {}
    for _ in range(felder):
        if len(b) < i + 3:
            return None
        k, n = struct.unpack("<BH", b[i:i + 3])
        if len(b) < i + 3 + n:
            return None
        aus[k] = b[i + 3:i + 3 + n].decode("utf-8", "replace")
        i += 3 + n
    return schluessel, aus


def app_name(kennung):
    """Notname, falls das iPhone den richtigen nicht nennt: „net.whatsapp.WhatsApp“ -> „WhatsApp“"""
    letzter = kennung.rpartition(".")[2]
    return letzter[:1].upper() + letzter[1:] or "iPhone"


CODEWORT = re.compile(r"\b(code|codes|pin|m?tan|otp|passcode|einmal\w*|bestätigungs\w*|sicherheits(code|zahl|nummer)|verifi\w+|freigabecode|anmeldecode|login)\b|\w+code\b", re.I)

KEINCODE = re.compile(r"\b(bar|strich|qr|rabatt|gutschein|aktions|promo|post|zip|farb|quell|source|länder)[ -]?codes?\b", re.I)
RUFNUMMER = re.compile(r"\b(ruf\w*|tel\.?|telefon\w*|hotline|call|phone)( an| uns| us| unter| bitte)*:?\s*$", re.I)
JAHR = re.compile(r"\b(von|vom|in|im|seit|ab|bis|jahr|from|since|of|until)\s$", re.I)


def einmalcode(text):
    """Der Einmalcode aus einer Nachricht wie „Dein Code lautet 123 456“, sonst "". Lieber keiner als ein falscher: Preise, Uhrzeiten, Daten und Telefonnummern zählen nicht."""
    text = KEINCODE.sub(lambda m: "_" * len(m[0]), text)
    if not (wort := CODEWORT.search(text)):
        return ""
    funde = []
    for m in re.finditer(r"(?:(?<![\w+.,:/€$-])|(?<=[A-Za-z]:))(?:[A-Z]{1,3}-)?(\d{3}[ -]\d{3}|\d{4,8})(?![\w:/€$%]|[.,-]\d|\s?(?:€|EUR|Euro|Uhr|Minuten|Stunden|Prozent|%))", text):
        z, davor = re.sub(r"\D", "", m[1]), text[:m.start()]
        if davor.endswith(":") and not any(w.end() == m.start() - 1 for w in CODEWORT.finditer(text)):      # „Code:4829“ ja, „rechner:8080“ nein
            continue
        if re.search(r"\d[ /-]$", davor) or re.match(r" \d", text[m.end():]) or RUFNUMMER.search(davor):       # Teil einer Telefonnummer
            continue
        if re.match(r"(19|20)\d\d$", z) and JAHR.search(davor):
            continue
        if not (len(z) == 4 and re.match(r"(19|20)\d\d$", z) and re.search(r"[.\s](19|20)\d\d$", text[:m.end()][-6:]) and re.search(r"\d\.\s?\w*\s?$", text[:m.start()])):     # 24. Dezember 2026
            funde.append((min(abs(m.start() - wort.end()), abs(wort.start() - m.end())), z))
    return min(funde)[1] if funde else ""


# ------------------------------------------------------------ Apps, die sich schon gemeldet haben
def appdatei():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona/iphone-apps.json"


def bekannte_apps():
    """{Kennung: Name} – das iPhone verrät nur die Apps, von denen schon eine Meldung kam."""
    try:
        d = json.loads(appdatei().read_text("utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def merke_app(kennung, name):
    alle = bekannte_apps()
    if kennung and alle.get(kennung) != name:
        try:
            appdatei().parent.mkdir(parents=True, exist_ok=True)
            einstellungen.sichere(appdatei(), {**alle, kennung: name})
        except OSError as f:
            print("rastona:", f)


def ist_iphone(g):
    """Hat dieses Bluetooth-Gerät den Dienst von Apple, oder ist es ein gekoppeltes Handy von Apple?"""
    return DIENST in [u.lower() for u in g.get("UUIDs", [])] or bool(g.get("Paired")) and g.get("Icon") == "phone" and str(g.get("Modalias", "")).lower().startswith("bluetooth:v004c")


def lage(objekte):
    """Was das Fenster „Handy“ wissen will: {bluetooth: fehlt|aus|an, name, verbunden, meldet}"""
    adapter = [o[ADAPTER] for o in objekte.values() if ADAPTER in o]
    aus = {"bluetooth": "an" if any(a.get("Powered") for a in adapter) else "aus" if adapter else "fehlt", "rechner": next((a.get("Alias", "") for a in adapter), ""),
           "name": "", "verbunden": False, "meldet": False, "akku": -1, "musik": False}
    for p, o in objekte.items():
        g = o.get(GERAET)
        if g and g.get("Paired") and ist_iphone(g) and not aus["meldet"]:
            meldet = any(q.startswith(p + "/") and x.get(MERKMAL, {}).get("UUID", "").lower() == ANKUENDIGUNG and x[MERKMAL].get("Notifying") for q, x in objekte.items())
            aus |= {"name": g.get("Alias") or "iPhone", "verbunden": bool(g.get("Connected")), "meldet": meldet,
                    "akku": o.get(AKKU, {}).get("Percentage", -1) if g.get("Connected") else -1,
                    "musik": any(q.startswith(p + "/") and x.get(MERKMAL, {}).get("UUID", "").lower() == iphonemusik.NEUES and x[MERKMAL].get("Notifying") for q, x in objekte.items())}
    return aus


# ------------------------------------------------------------ Verbindung
class Sitzung:
    """Eine Verbindung zu einem iPhone. Nummern und App-Namen gelten nur so lange, wie sie besteht."""

    def __init__(self, geraet, orte, schreibe, zeige, schliesse):
        self.geraet, self.orte = geraet, orte           # orte: UUID -> Pfad
        self.schreibe, self.zeige, self.schliesse = schreibe, zeige, schliesse
        self.namen, self.meldungen = {}, {}             # App -> Name; Nummer -> Meldung
        self.schlange, self.fragt, self.teile, self.seit = [], None, b"", 0

    def ankuendigung(self, b):
        a = lies_ankuendigung(b)
        if not a:
            return
        nr = a["nr"]
        if a["was"] == "weg":
            self.schlange = [s for s in self.schlange if s != ("meldung", nr)]
            if self.meldungen.pop(nr, None) is not None:
                self.schliesse(self, nr)
            return
        self.meldungen[nr] = {**self.meldungen.get(nr, {}), **a}
        if ("meldung", nr) not in self.schlange:
            self.schlange.append(("meldung", nr))
        self.weiter()

    def weiter(self):
        """Immer nur eine Frage zugleich, sonst mischen sich die Stücke der Antworten."""
        if self.fragt and time.monotonic() - self.seit < 10 or not self.schlange:
            return
        self.fragt, self.teile, self.seit = self.schlange.pop(0), b"", time.monotonic()
        art, wert = self.fragt
        self.schreibe(self, frage_meldung(wert) if art == "meldung" else frage_app(wert), self.abgelehnt)

    def abgelehnt(self):
        """Die Meldung gibt es nicht mehr, oder die App hat keinen Namen."""
        frage, self.fragt = self.fragt, None
        if frage and frage[0] == "app":
            self.namen[frage[1]] = app_name(frage[1])
            self.fertige(frage[1])
        self.weiter()

    def antwort(self, b):
        if not self.fragt:
            return
        self.teile += b
        art, wert = self.fragt
        fertig = lies_antwort(self.teile, len(VERLANGT) if art == "meldung" else 1)
        if not fertig:
            return
        schluessel, felder = fertig
        self.fragt = None
        if schluessel == wert and art == "app":
            self.namen[wert] = felder.get(0) or app_name(wert)
            self.fertige(wert)
        elif schluessel == wert and wert in self.meldungen:
            m = self.meldungen[wert]
            m["felder"] = felder
            app = felder.get(APP, "")
            if app in self.namen or not app:
                self.zeige(self, m)
            elif ("app", app) not in self.schlange:
                self.schlange.insert(0, ("app", app))
        self.weiter()

    def fertige(self, app):
        """Der Name der App ist da: Alles zeigen, was darauf gewartet hat."""
        for m in list(self.meldungen.values()):
            if m.get("felder", {}).get(APP) == app and not m.get("gezeigt"):
                self.zeige(self, m)


class IPhone:
    """Läuft in der Oberfläche und reicht die Meldungen des iPhones an deren Meldungen weiter. Ab Werk aus."""

    def __init__(self, kern, bus):
        self.k, self.bus = kern, bus
        self.laeuft, self.koppelt, self.wirbt = False, 0, ""
        self.sitzungen, self.nummern, self.abos = {}, {}, []
        self.musik, self.gewarnt = {}, set()        # Gerät -> Musik; Geräte, deren leerer Akku schon gemeldet ist
        self.wartet = self.takt = 0
        if bus:
            info = Gio.DBusNodeInfo.new_for_xml(SCHILDXML).interfaces[0]
            bus.register_object(SCHILD, info, self.schild, self.schildwert, None)
        kern.regelung.werteGeaendert.connect(self.richte)
        self.richte()

    def richte(self):
        soll = bool(self.bus and self.k.regelung("handy.iphone"))
        if soll == self.laeuft:
            if soll:
                self.bald()         # die Musik lässt sich einzeln abschalten
            return
        self.laeuft = soll
        if soll:
            for schnitt in ("org.freedesktop.DBus.Properties", "org.freedesktop.DBus.ObjectManager"):
                self.abos.append(self.bus.signal_subscribe(BLUEZ, schnitt, None, None, None, 0, self.signal))
            self.abos.append(self.bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, BLUEZ, 0, self.neu_gestartet))
            self.takt = GLib.timeout_add_seconds(20, self.bald_immer)      # falls eine Anmeldung scheitert, etwa weil am iPhone noch die Erlaubnis fehlt
            self.bald()
            return
        for a in self.abos:
            self.bus.signal_unsubscribe(a)
        self.abos = []
        GLib.source_remove(self.takt)
        for g in list(self.musik):
            self.musik.pop(g).schliesse(True)
        for s in list(self.sitzungen.values()):
            for u in (ANKUENDIGUNG, ANTWORTEN):
                self.rufe(s.orte[u], MERKMAL, "StopNotify")
            self.beende(s.geraet)
        self.wirb("")

    def rufe(self, pfad, schnitt, was, werte=None, fertig=None, frist=30000):
        def da(b, r):
            try:
                v, f = b.call_finish(r).unpack(), ""
            except GLib.Error as e:
                v, f = None, (Gio.DBusError.get_remote_error(e) or "timeout").rpartition(".")[2]
            if fertig:
                fertig(v, f)
        self.bus.call(BLUEZ, pfad, schnitt, was, werte, None, Gio.DBusCallFlags.NONE, frist, None, da)

    # ---- sich bemerkbar machen
    def schild(self, _b, _wer, _pfad, _schnitt, _was, _werte, antwort):
        self.wirbt = ""         # Release: BlueZ hat das Schild abgenommen
        antwort.return_value(None)

    def schildwert(self, _b, _w, _p, _s, name):
        return {"Type": GLib.Variant("s", "peripheral"), "SolicitUUIDs": GLib.Variant("as", [DIENST]),
                "Includes": GLib.Variant("as", ["local-name"])}[name]      # Mehr passt in 31 Bytes nicht hinein.

    def wirb(self, adapter):
        if adapter == self.wirbt:
            return
        if self.wirbt:
            self.rufe(self.wirbt, WERBUNG, "UnregisterAdvertisement", GLib.Variant("(o)", (SCHILD,)))
        self.wirbt = adapter

        def da(_v, f):
            if f and f != "AlreadyExists" and self.wirbt == adapter:
                self.wirbt = ""
        if adapter:
            self.rufe(adapter, WERBUNG, "RegisterAdvertisement", GLib.Variant("(oa{sv})", (SCHILD, {})), da)

    def kopple(self):
        """Drei Minuten lang kann sich ein iPhone koppeln. Den Zahlenvergleich zeigt die Bluetooth-Seite (funk.py)."""
        def da(v, _f):
            a = next((p for p, o in sorted((v[0] if v else {}).items()) if ADAPTER in o), "")
            if not a:
                self.k.selbstmeldung("Kein Bluetooth", "Dieser Rechner hat kein Bluetooth. Ein kleiner USB-Stecker für Bluetooth rüstet es nach.")
                return
            self.koppelt = time.monotonic() + 180
            self.k.funk.zustaendig(True)

            def sichtbar(_v, f):
                if f:
                    self.koppelt = 0
                    self.k.selbstmeldung("Bluetooth ist aus", "Schalte Bluetooth ein und versuche es noch einmal.", "Einstellungen", lambda: self.k.oeffne_einstellungen("bluetooth"))
                    return
                # BlueZ nimmt beides nach dieser Zeit von selbst zurück.
                for name, wert in (("DiscoverableTimeout", GLib.Variant("u", 180)), ("PairableTimeout", GLib.Variant("u", 180)),
                                   ("Pairable", GLib.Variant("b", True)), ("Discoverable", GLib.Variant("b", True))):
                    self.setze(a, name, wert)
                self.bald()
            self.setze(a, "Powered", GLib.Variant("b", True), sichtbar)
            GLib.timeout_add_seconds(181, self.kopplung_vorbei)
        if not self.bus:
            da(None, "")
            return
        self.rufe("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, da)

    def kopplung_vorbei(self):
        if self.koppelt and time.monotonic() >= self.koppelt:
            self.koppelt = 0
            self.bald()
        return False

    def setze(self, pfad, name, wert, fertig=None):
        self.rufe(pfad, "org.freedesktop.DBus.Properties", "Set", GLib.Variant("(ssv)", (ADAPTER, name, wert)), fertig)

    # ---- BlueZ zusehen
    def neu_gestartet(self, *_):
        for g in list(self.sitzungen):
            self.beende(g)
        self.wirbt = ""
        self.bald()

    def signal(self, _b, _wer, pfad, _schnitt, was, werte):
        if was == "PropertiesChanged":
            schnitt, neu, _ = werte.unpack()
            if schnitt == MERKMAL and "Value" in neu:
                for s in self.sitzungen.values():
                    if pfad == s.orte[ANKUENDIGUNG]:
                        s.ankuendigung(bytes(neu["Value"]))
                    elif pfad == s.orte[ANTWORTEN]:
                        s.antwort(bytes(neu["Value"]))
                for m in self.musik.values():
                    if pfad in m.orte.values():
                        m.signal(pfad, bytes(neu["Value"]))
                return
            if schnitt == AKKU:
                self.bald()
                return
            if schnitt == GERAET and not {"Connected", "ServicesResolved", "Paired", "UUIDs"} & set(neu) or schnitt not in (GERAET, ADAPTER, MERKMAL):
                return
        self.bald()

    def bald(self):
        if not self.wartet:
            self.wartet = GLib.timeout_add(300, self.sieh_nach)

    def bald_immer(self):
        for s in self.sitzungen.values():
            s.weiter()
        self.bald()
        return self.laeuft

    def sieh_nach(self):
        self.wartet = 0
        if self.laeuft:
            self.rufe("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, lambda v, _f: self.laeuft and self.ordne(v[0] if v else {}))
        return False

    def ordne(self, objekte):
        da, wartend = set(), ""
        for p, o in objekte.items():
            g = o.get(GERAET)
            if not g or not g.get("Paired") or not ist_iphone(g):
                continue
            orte = {x[MERKMAL].get("UUID", "").lower(): q for q, x in objekte.items() if q.startswith(p + "/") and MERKMAL in x}
            if g.get("Connected") and g.get("ServicesResolved") and {ANKUENDIGUNG, FRAGEN, ANTWORTEN} <= set(orte):
                da.add(p)
                if p not in self.sitzungen:
                    self.beginne(p, orte)
                spielt = bool(self.k.regelung("handy.musik")) and {iphonemusik.BEFEHLE, iphonemusik.NEUES} <= set(orte)
                if spielt and p not in self.musik:
                    self.musik[p] = iphonemusik.Musik(self.rufe, orte, self.k.bus, MERKMAL)
                elif not spielt and p in self.musik:
                    self.musik.pop(p).schliesse(True)
                self.sieh_akku(p, g.get("Alias") or "iPhone", o.get(AKKU, {}).get("Percentage", -1))
            elif objekte.get(g.get("Adapter"), {}).get(ADAPTER, {}).get("Powered"):
                wartend = g["Adapter"]      # Das iPhone verbindet sich nur, wenn es den Rechner bemerkt.
            if not g.get("Trusted"):
                self.rufe(p, "org.freedesktop.DBus.Properties", "Set", GLib.Variant("(ssv)", (GERAET, "Trusted", GLib.Variant("b", True))))
        for p in set(self.sitzungen) - da:
            self.beende(p)
        if self.koppelt:
            wartend = wartend or next((p for p, o in sorted(objekte.items()) if o.get(ADAPTER, {}).get("Powered")), "")
        self.wirb(wartend if WERBUNG in objekte.get(wartend, {}) else "")

    def beginne(self, geraet, orte):
        s = self.sitzungen[geraet] = Sitzung(geraet, orte, self.schreibe, self.zeige, self.schliesse)

        def angemeldet(_v, f):
            if f and f != "InProgress" and self.sitzungen.get(geraet) is s:
                del self.sitzungen[geraet]      # Der Takt versucht es wieder.

        def antworten_bereit(_v, f):
            if f and f != "InProgress":
                angemeldet(None, f)
            else:       # Ankündigungen erst jetzt: Sie kommen sofort, und dann muss die Antwort schon ankommen können.
                self.rufe(orte[ANKUENDIGUNG], MERKMAL, "StartNotify", None, angemeldet)
        self.rufe(orte[ANTWORTEN], MERKMAL, "StartNotify", None, antworten_bereit)

    def sieh_akku(self, geraet, name, prozent):
        """Einmal je Entladung Bescheid sagen"""
        if prozent > AKKU_LEER + 10:
            self.gewarnt.discard(geraet)
        elif 0 <= prozent <= AKKU_LEER and geraet not in self.gewarnt:
            self.gewarnt.add(geraet)
            self.k.selbstmeldung("Akku fast leer", f"„{name}“ hat noch {prozent} %.", bild="rastona-handy")

    def beende(self, geraet):
        if geraet in self.musik:
            self.musik.pop(geraet).schliesse()
        s = self.sitzungen.pop(geraet, None)
        for (g, nr), n in list(self.nummern.items()):
            if s and g == geraet:       # Die Meldung bleibt lesbar, ihre Knöpfe erreichen das iPhone aber nicht mehr.
                if s.meldungen.get(nr, {}).get("art") == ANRUF:
                    self.schliesse(s, nr)       # Ob es noch klingelt, weiß jetzt niemand mehr.
                    continue
                del self.nummern[g, nr]
                self.k.meldung_ohne_knoepfe(n)

    def schreibe(self, s, daten, abgelehnt=None):
        self.rufe(s.orte[FRAGEN], MERKMAL, "WriteValue", GLib.Variant("(aya{sv})", (daten, {"type": GLib.Variant("s", "request")})),
                  lambda _v, f: f and abgelehnt and self.sitzungen.get(s.geraet) is s and abgelehnt())

    # ---- anzeigen
    def zeige(self, s, m):
        f, app = m["felder"], m["felder"].get(APP, "")
        m["gezeigt"] = True
        name = s.namen.get(app, "iPhone")
        merke_app(app, name)
        if app in self.k.regelung.gemerkt.get("handy.stumm", []):
            return
        text = "\n".join(t for t in (f.get(UNTERTITEL, ""), f.get(TEXT, "")) if t)
        knoepfe = [(f.get(feld) or notwort, ja) for merkmal, feld, notwort, ja in ((JA, JAWORT, "Annehmen", True), (NEIN, NEINWORT, "Weg", False)) if m["merkmale"] & merkmal]
        aktionen = [(wort, lambda ja=ja: self.schreibe(s, tu(nr, ja))) for wort, ja in knoepfe]
        if code := einmalcode(f"{f.get(TITEL, '')}\n{text}"):
            aktionen.insert(0, (f"Code {code} kopieren", lambda: self.k.kopiere_geheim(code)))
        still = bool(m["merkmale"] & (LAUTLOS | SCHON_DA))
        nr = m["nr"]
        self.nummern[s.geraet, nr] = self.k.handymeldung(
            self.nummern.get((s.geraet, nr)), name, " · ".join(dict.fromkeys(t for t in (f.get(TITEL, ""), name) if t)), text, aktionen,
            still, m["art"] == ANRUF)

    def schliesse(self, s, nr):
        n = self.nummern.pop((s.geraet, nr), None)
        if n is not None:
            self.k.meldungen_.schliesse(n, 3)
