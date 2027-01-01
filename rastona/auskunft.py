"""Zeilen der Einstellungen, die vom Rechner abhängen: Tongeräte, Laufwerke, Drucker, Standardprogramme … Als „Auskunft“ in QML.

Jede Liste hat eine Funktion l_NAME, die Zeilen liefert, und meist t_NAME, die eine Änderung ausführt.
Eine Zeile: id, name, hilfe, bild (Zeichen) oder symbol, art (info, schalter, regler, wahl, text, balken, knopf), wert, dazu knoepfe.
"""
import datetime
import json
import locale
import os
import platform
import pwd
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

import rastona  # noqa: E402
from . import backup, bildtext, design, einstellungen, fremdstarter, programme, regelung, schriften, system, werkstatt, zuruf  # noqa: E402
from .kinderzeit import dauer  # noqa: E402
from .modell import Zeilen  # noqa: E402

EIGEN = "org.freedesktop.DBus.Properties"
ARTEN = [("web", "Internet", "welt", ("x-scheme-handler/http", "x-scheme-handler/https", "text/html")),
         ("mail", "E-Mail", "brief", ("x-scheme-handler/mailto",)), ("ordner", "Ordner", "ordner", ("inode/directory",)),
         ("text", "Textdateien", "text", ("text/plain",)), ("pdf", "PDF", "blatt", ("application/pdf",)),
         ("bild", "Bilder", "bild", ("image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/tiff")),
         ("musik", "Musik", "note", ("audio/mpeg", "audio/flac", "audio/x-vorbis+ogg", "audio/ogg", "audio/mp4", "audio/x-wav")),
         ("video", "Videos", "film", ("video/mp4", "video/x-matroska", "video/webm", "video/quicktime", "video/x-msvideo")),
         ("kalender", "Kalender", "kalender", ("text/calendar",)), ("archiv", "Gepackte Dateien", "paket", ("application/zip", "application/x-compressed-tar", "application/x-7z-compressed"))]
WERKZEUGE = {
    "updates": [("mintupdate", "Aktualisierungsverwaltung öffnen"), ("update-manager", "Aktualisierungen öffnen"), ("gnome-software --mode=updates", "Aktualisierungen öffnen"), ("plasma-discover --mode update", "Aktualisierungen öffnen")],
    "software": [("mintinstall", "Programme finden und entfernen"), ("gnome-software", "Programme finden und entfernen"), ("plasma-discover", "Programme finden und entfernen"), ("synaptic-pkexec", "Alle Pakete (für Experten)")],
    "quellen": [("pkexec mintsources", "Woher Programme kommen"), ("software-properties-gtk", "Woher Programme kommen")],
    "treiber": [("mintdrivers", "Treiber, etwa für Nvidia"), ("driver-manager", "Treiber, etwa für Nvidia"), ("software-properties-gtk --open-tab=4", "Treiber, etwa für Nvidia")],
    "sicherung": [("timeshift-launcher", "Sicherungen des Systems"), ("mintbackup", "Eigene Dateien sichern")],
    "netz": [("nm-connection-editor", "Alle Verbindungen im Einzelnen")],
    "drucker": [("system-config-printer", "Drucker hinzufügen …")],
    "konten": [("cinnamon-settings-users", "Personen hinzufügen oder entfernen"), ("users-admin", "Personen hinzufügen oder entfernen"), ("gnome-control-center user-accounts", "Personen hinzufügen oder entfernen")],
    "sprache": [("mintlocale", "Sprachen und Region des Rechners"), ("gnome-language-selector", "Sprachen und Region des Rechners")],
    "firewall": [("gufw", "Firewall einstellen")],
}

def groesse(b):
    for e in ("Byte", "KB", "MB", "GB", "TB"):
        if b < 1000 or e == "TB":
            return f"{b:.0f} {e}" if e in ("Byte", "KB", "MB") or b >= 100 else f"{b:.1f} {e}".replace(".", ",")
        b /= 1000


def teile(zeile):
    """Eine Zeile aus `nmcli -t`; Doppelpunkte in Namen stehen dort mit einem Schrägstrich davor."""
    return [re.sub(r"\\(.)", r"\1", t) for t in re.split(r"(?<!\\):", zeile)]


def belegungen(pfad="/usr/share/X11/xkb/rules/evdev.xml"):
    """Alle Tastaturbelegungen: [["de", "Deutsch"], ["de(neo)", "…"]]"""
    try:
        import gettext
        t = gettext.translation("xkeyboard-config", "/usr/share/locale", ["de"], fallback=True).gettext
        aus = []
        for l in ET.parse(pfad).getroot().iter("layout"):
            n = l.findtext("configItem/name")
            aus.append([n, t(l.findtext("configItem/description") or n)])
            for v in l.iter("variant"):
                k = v.findtext("configItem/name")
                aus.append([f"{n}({k})", t(v.findtext("configItem/description") or k)])
        return sorted((a for a in aus if a[0] != "custom"), key=lambda a: programme.einfach(a[1]))
    except (OSError, ET.ParseError):
        return []


def umbauten(pfad="/usr/share/X11/xkb/rules/evdev.xml"):
    """Alle Optionen der Tastatur: [["ctrl:swapcaps", "Gruppe: Text"]]"""
    try:
        import gettext
        t = gettext.translation("xkeyboard-config", "/usr/share/locale", ["de"], fallback=True).gettext
        aus = []
        for g in ET.parse(pfad).getroot().iter("group"):
            gruppe = t(g.findtext("configItem/description") or "")
            for o in g.iter("option"):
                n = o.findtext("configItem/name") or ""
                if regelung.umbau_erlaubt(n):
                    aus.append([n, f"{gruppe}: {t(o.findtext('configItem/description') or n)}"])
        return aus
    except (OSError, ET.ParseError):
        return []


def drucker_aus(text):
    """Antwort von `lpstat -p -d` -> (Drucker, Standard)"""
    alle = [(m[1], m[2]) for m in re.finditer(r"^printer (\S+) (.*?)(?:\.|$)", text, re.M)]
    m = re.search(r"^system default destination: (\S+)", text, re.M)
    return alle, m[1] if m else ""


DRUCKVORGABEN = {"PageSize": "Papier", "media": "Papier", "Duplex": "Beidseitig", "sides": "Beidseitig", "ColorModel": "Farbe", "print-color-mode": "Farbe", "ColorMode": "Farbe",
                 "InputSlot": "Fach", "MediaType": "Papiersorte", "cupsPrintQuality": "Güte", "print-quality": "Güte", "OutputMode": "Güte", "Resolution": "Auflösung"}
DRUCKWERTE = {"None": "Nein", "DuplexNoTumble": "Ja, an der langen Seite drehen", "DuplexTumble": "Ja, an der kurzen Seite drehen", "one-sided": "Nein",
              "two-sided-long-edge": "Ja, an der langen Seite drehen", "two-sided-short-edge": "Ja, an der kurzen Seite drehen", "Gray": "Grau", "RGB": "Bunt", "CMYK": "Bunt (CMYK)",
              "monochrome": "Grau", "color": "Bunt", "Draft": "Entwurf", "Normal": "Normal", "High": "Hoch", "Auto": "Automatisch", "auto": "Automatisch"}


def druckvorgaben(text):
    """Antwort von `lpoptions -p NAME -l`, etwa „Duplex/2-Sided Printing: *None DuplexNoTumble“ -> Zeilen für die Einstellungen."""
    aus = []
    for z in text.splitlines():
        m = re.match(r"([\w-]+)/([^:]*):\s*(.*)$", z)
        werte = m[3].split() if m else []
        if m and m[1] in DRUCKVORGABEN and len(werte) > 1:
            jetzt = next((w[1:] for w in werte if w.startswith("*")), "")
            werte = [w.lstrip("*") for w in werte if not w.lstrip("*").startswith("Custom.")]
            aus.append({"id": m[1], "name": DRUCKVORGABEN[m[1]], "art": "wahl", "wert": jetzt, "werte": [[w, DRUCKWERTE.get(w, w)] for w in werte]})
    return aus


def beispiel(gebiet):
    """Wie Datum und Zahl in diesem Gebiet aussehen, zum Beispiel „31.12.2026, 1.234,5“."""
    try:
        alt = locale.setlocale(locale.LC_TIME), locale.setlocale(locale.LC_NUMERIC)
        try:
            locale.setlocale(locale.LC_TIME, gebiet)
            locale.setlocale(locale.LC_NUMERIC, gebiet)
            return datetime.date(2026, 12, 31).strftime("%x") + "  " + locale.format_string("%.1f", 1234.5, grouping=True)
        finally:
            locale.setlocale(locale.LC_TIME, alt[0])
            locale.setlocale(locale.LC_NUMERIC, alt[1])
    except locale.Error:
        return gebiet


def xfassung(n):
    """12101011 -> „21.1.11“, wie der X-Server sich selbst nennt"""
    if n < 12100000:        # bis 1.20 stand die 1 noch vorn
        return f"{n // 10000000}.{n // 100000 % 100}.{n // 1000 % 100}"
    n -= 10000000
    return f"{n // 100000}.{n // 1000 % 100}.{n % 1000}"


def temperaturen(wurzel="/sys/class/hwmon"):
    """[("Prozessor", 48)] aus den Fühlern, die der Kernel kennt; je Baustein der höchste Wert."""
    namen = {"coretemp": "Prozessor", "k10temp": "Prozessor", "zenpower": "Prozessor", "cpu_thermal": "Prozessor", "amdgpu": "Grafik", "nouveau": "Grafik", "nvme": "SSD", "drivetemp": "Festplatte"}
    aus = {}
    for o in sorted(Path(wurzel).glob("hwmon*")):
        name = namen.get(lies_datei(o / "name").strip())
        werte = [int(t) for t in (lies_datei(p).strip() for p in o.glob("temp*_input")) if t.lstrip("-").isdigit()]
        if name and werte:
            aus[name] = max(aus.get(name, -99), round(max(werte) / 1000))
    return list(aus.items())


def kopfzahl(text, muster):
    m = re.search(muster, text, re.M)
    return m[1].strip() if m else ""


def lies_datei(pfad):
    try:
        return Path(pfad).read_text("utf-8", "replace")
    except OSError:
        return ""


class Auskunft(QObject):
    fertig = pyqtSignal(str)

    def __init__(self, kern):
        super().__init__(kern)
        self.kern, self.r, self.b = kern, kern.regelung, kern.befehle
        self.modelle, self.sichtbar, self.geladen = {}, set(), set()
        self.belegungen_ = self.umbauten_ = None
        self.akku = ""
        self.tonuhr = QTimer(self, singleShot=True, interval=250)
        self.tonuhr.timeout.connect(lambda: self.auffrischen("ton."))
        kern.system_.tongeraete.connect(self.tonuhr.start)
        kern.spiel.geaendert.connect(lambda: self.auffrischen("spiel."))
        self.schriften_laden = False
        self.quelle_wartet = False      # die Passwortfrage zum Schalter „Rastona gleich mit aktualisieren“ steht noch
        self.takt = QTimer(self, interval=5000)
        self.takt.timeout.connect(lambda: [self.auffrischen(a) for a in ("strom.akku", "netz.jetzt", "drucker.auftraege", "bildtext")])

    # ------------------------------------------------------------ Schnittstelle zu QML
    @pyqtSlot(str, result=QObject)
    def liste(self, name):
        if name not in self.modelle:
            self.modelle[name] = Zeilen(["id", "z"], self)
        return self.modelle[name]

    @pyqtSlot("QVariantList")
    def zeige(self, namen):
        """Diese Listen sind jetzt zu sehen; nur sie werden gelesen."""
        self.sichtbar = {str(n) for n in namen or []}
        (self.takt.start if self.sichtbar else self.takt.stop)()
        for n in self.sichtbar:
            self.lade(n)

    @pyqtSlot(str, result=bool)
    def istGeladen(self, name):
        return name in self.geladen

    def lade(self, name):
        try:
            getattr(self, "l_" + name.replace(".", "_"))(lambda zeilen: self.gib(name, zeilen))
        except (OSError, GLib.Error, ValueError, KeyError) as e:
            print(f"rastona: {name}:", e)
            self.gib(name, [])

    def gib(self, name, zeilen):
        self.liste(name).setze([{"id": z["id"], "z": z} for z in zeilen if z])
        self.geladen.add(name)
        self.fertig.emit(name)

    def auffrischen(self, anfang):
        for n in self.sichtbar:
            if n.startswith(anfang):
                self.lade(n)

    @pyqtSlot(str, str, "QVariant")
    def tue(self, name, k, wert):
        f = getattr(self, "t_" + name.replace(".", "_"), None)
        if f:
            f(k, wert)

    def los(self, befehl, name="", fehler=""):
        """Führt einen Befehl aus und liest danach die Liste neu."""
        def da(code, _a, fehl):
            if code and fehler:
                self.kern.selbstmeldung(fehler, fehl.strip().splitlines()[-1][:200] if fehl.strip() else "Das hat nicht geklappt.")
            if name:
                QTimer.singleShot(200, lambda: self.lade(name))
        self.b.los(befehl, da)

    def dbus(self, name, pfad, schnitt, was, werte=None, da=None, frist=5000):
        bus = self.kern.system_.dbus
        if not bus:
            if da:
                da(None, "kein System-Bus")
            return

        def antwort(b, r):
            try:
                v, f = b.call_finish(r).unpack(), ""
            except GLib.Error as e:
                v, f = None, e.message
            if da:
                da(v, f)
        bus.call(name, pfad, schnitt, was, werte, None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, frist, None, antwort)

    def aendere(self, name, pfad, schnitt, was, werte, liste, titel):
        """Eine Änderung am ganzen Rechner; das System fragt dafür nach dem Passwort."""
        def da(_v, f):
            if f and "NotAuthorized" not in f and "dismissed" not in f:
                self.kern.selbstmeldung(titel, f.split(": ")[-1][:200])
            self.lade(liste)
        self.dbus(name, pfad, schnitt, was, werte, da, 120000)

    def werkzeug(self, art):
        """Zeilen für vorhandene Programme des Systems, die eine Aufgabe übernehmen."""
        aus = []
        for befehl, name in WERKZEUGE[art]:
            erstes = befehl.split()[1 if befehl.startswith("pkexec ") else 0]
            if shutil.which(erstes) and name not in [z["name"] for z in aus]:
                aus.append({"id": "werkzeug:" + befehl, "name": name, "art": "knopf", "wert": "Öffnen", "bild": "vor"})
        return aus

    def werkzeug_oeffnen(self, k):
        if k.startswith("werkzeug:") and k[9:] in [b for l in WERKZEUGE.values() for b, _ in l]:
            self.kern.programmAufrufen(k[9:])
            return True
        return False

    # ------------------------------------------------------------ Ton
    def pactl(self, was, da):
        def lies(code, aus, _f):
            try:
                da(json.loads(aus) if code == 0 else [])
            except ValueError:
                da([])
        self.b.los(["pactl", "-f", "json", "list", was], lies)

    @staticmethod
    def laut(g):
        w = [int(v["value_percent"].rstrip("%")) for v in g.get("volume", {}).values()]
        return max(w, default=0)

    def tonliste(self, ausgabe, gib):
        was, wort = ("sinks", "sink") if ausgabe else ("sources", "source")

        def da(alle):
            def mit(_c, standard, _f):
                standard = standard.strip()
                geraete = [g for g in alle if ausgabe or not g.get("monitor_source") and not g["name"].endswith(".monitor")]
                if not geraete:
                    gib([{"id": "keins", "name": "Kein Lautsprecher gefunden" if ausgabe else "Kein Mikrofon gefunden", "art": "info", "wert": ""}])
                    return
                g = next((g for g in geraete if g["name"] == standard), geraete[0])
                anschluesse = [p for p in g.get("ports", []) if p.get("availability") != "not available"]
                kanaele = {k: int(v["value_percent"].rstrip("%")) for k, v in g.get("volume", {}).items()}
                l, r = kanaele.get("front-left"), kanaele.get("front-right")
                gib([
                    {"id": "geraet", "name": "Ausgabe über" if ausgabe else "Aufnehmen mit", "art": "wahl", "wert": g["name"], "bild": "lautsprecher" if ausgabe else "mikrofon",
                     "werte": [[x["name"], x.get("description") or x["name"]] for x in geraete]},
                    len(anschluesse) > 1 and {"id": "anschluss", "name": "Anschluss", "art": "wahl", "wert": g.get("active_port"), "werte": [[p["name"], p["description"]] for p in anschluesse]},
                    {"id": "laut", "name": "Lautstärke" if ausgabe else "Empfindlichkeit", "art": "regler", "von": 0, "bis": 150 if self.r("ton.ueber") else 100, "schritt": 1, "einheit": "%", "wert": self.laut(g)},
                    {"id": "stumm", "name": "Stumm", "art": "schalter", "wert": bool(g.get("mute"))},
                    ausgabe and l is not None and r is not None and
                    {"id": "balance", "name": "Links oder rechts lauter", "fein": True, "art": "regler", "von": -100, "bis": 100, "schritt": 10, "einheit": "", "wert": 0 if max(l, r) == 0 else round(100 * (r - l) / max(l, r))},
                    ausgabe and {"id": "test", "name": "Klingt es gut?", "art": "knopf", "wert": "Ton testen", "bild": "ton"}])
            self.b.los(["pactl", "get-default-" + wort], mit)
        self.pactl(was, da)

    def l_ton_aus(self, gib):
        self.tonliste(True, gib)

    def l_ton_ein(self, gib):
        self.tonliste(False, gib)

    def ton_tun(self, wort, k, v, liste):
        ziel = f"@DEFAULT_{wort.upper()}@"
        if k == "geraet":
            self.los(["pactl", "set-default-" + wort, v], liste)
        elif k == "anschluss":
            z = next((z["z"] for z in self.liste(liste).zeilen if z["id"] == "geraet"), None)
            self.los(["pactl", f"set-{wort}-port", z["wert"] if z else ziel, v], liste)
        elif k == "laut":
            self.los(["pactl", f"set-{wort}-volume", ziel, f"{int(v)}%"])
        elif k == "stumm":
            self.los(["pactl", f"set-{wort}-mute", ziel, "1" if v else "0"], liste)
        elif k == "balance":
            laut = next((z["z"]["wert"] for z in self.liste(liste).zeilen if z["id"] == "laut"), 50)
            v = int(v) / 100
            self.los(["pactl", f"set-{wort}-volume", ziel, f"{round(laut * min(1, 1 - v))}%", f"{round(laut * min(1, 1 + v))}%"])
        elif k == "test":
            for d in ("stereo/audio-channel-front-left.oga", "stereo/complete.oga", "stereo/bell.oga"):
                if os.path.exists("/usr/share/sounds/freedesktop/" + d):
                    self.los(["paplay", "/usr/share/sounds/freedesktop/" + d], fehler="Kein Ton")
                    return
            self.los(["speaker-test", "-t", "sine", "-f", "440", "-l", "1", "-p", "1"], fehler="Kein Ton")

    def t_ton_aus(self, k, v):
        self.ton_tun("sink", k, v, "ton.aus")

    def t_ton_ein(self, k, v):
        self.ton_tun("source", k, v, "ton.ein")

    def l_ton_programme(self, gib):
        self.pactl("sink-inputs", lambda alle: gib([
            {"id": str(e["index"]), "name": e["properties"].get("application.name") or e["properties"].get("media.name", "Programm"), "art": "regler", "von": 0,
             "bis": 150 if self.r("ton.ueber") else 100, "schritt": 1, "einheit": "%", "wert": self.laut(e), "symbol": e["properties"].get("application.icon_name") or "audio-x-generic",
             "knoepfe": [{"id": "laut" if e.get("mute") else "stumm", "bild": "stumm" if e.get("mute") else "ton", "name": "Ton an" if e.get("mute") else "Stumm"}]} for e in alle]))

    def t_ton_programme(self, k, v):
        nr, _, was = k.partition("/")
        if was:
            self.los(["pactl", "set-sink-input-mute", nr, "1" if was == "stumm" else "0"], "ton.programme")
        else:
            self.los(["pactl", "set-sink-input-volume", nr, f"{int(v)}%"])

    def l_ton_karten(self, gib):
        def da(karten):
            aus = []
            for c in karten:
                profile = [[k, p["description"]] for k, p in c.get("profiles", {}).items() if p.get("available", True)]
                if len(profile) > 1:
                    aus.append({"id": c["name"], "name": c["properties"].get("device.description", c["name"]), "art": "wahl", "wert": c.get("active_profile"), "werte": profile})
            gib(aus)
        self.pactl("cards", da)

    def t_ton_karten(self, k, v):
        self.los(["pactl", "set-card-profile", k, v], "ton.karten")

    # ------------------------------------------------------------ Meldungen
    def l_meldung_programme(self, gib):
        namen = {m["programm"] for m in self.kern.meldungen_.liste if m["programm"] not in ("", "Rastona")} | set(self.r.stumme)
        gib([{"id": n, "name": n, "art": "schalter", "wert": n not in self.r.stumme} for n in sorted(namen, key=str.casefold)])

    def t_meldung_programme(self, k, an):
        self.r.gemerkt["meldung.stumm"] = [n for n in self.r.stumme if n != k] + ([] if an else [k])
        self.kern.speichern.start()
        self.lade("meldung.programme")

    # ------------------------------------------------------------ Strom
    def l_strom_akku(self, gib):
        """Der Akku des Rechners, darunter Maus, Tastatur, Kopfhörer und was sonst noch einen hat (zubehoer.py)."""
        zubehoer = [{"id": z["id"], "name": z["name"], "hilfe": "lädt" if z["laedt"] and z["bekannt"] else "", "bild": z["zeichen"],
                     **({"art": "balken", "wert": z["prozent"], "text": z["text"]} if z["bekannt"] else {"art": "info", "wert": z["text"]}), "rot": z["niedrig"], "haupt": False} for z in self.kern.zubehoer.liste]
        if self.kern.zubehoer.stumm:
            zubehoer.append({"id": "stumm", "name": "Kabellose Tastatur", "hilfe": f"Am Funkstecker „{self.kern.zubehoer.stumm}“ verrät sie ihren Akkustand nicht. Verbinde sie über Bluetooth, dann steht er hier.",
                             "art": "info", "wert": "", "bild": "tastatur"})

        def geraete(v, _f):
            pfade = list(v[0]) if v else []
            zeilen = []
            offen = len(pfade)
            if not pfade:
                gib(zubehoer)

            def eines(p, w):
                nonlocal offen
                offen -= 1
                w = w[0] if w else {}
                if w.get("Type") == 2 and w.get("PowerSupply") and w.get("IsPresent", True) and w.get("Percentage") is not None:
                    text = [{1: "lädt", 2: "wird benutzt", 4: "voll", 5: "wartet auf Strom", 6: "wartet"}.get(w.get("State"), "")]
                    rest = w.get("TimeToFull" if w.get("State") == 1 else "TimeToEmpty", 0)
                    if rest:
                        text.append(("voll in " if w.get("State") == 1 else "reicht noch ") + dauer(rest))
                    if 0 < w.get("Capacity", 0) <= 100:
                        text.append(f"Zustand {w['Capacity']:.0f} % vom Neuwert")
                    if w.get("ChargeCycles", -1) > 0:
                        text.append(f"{w['ChargeCycles']} Mal geladen")
                    zeilen.append({"id": p, "name": "Akku", "hilfe": ", ".join(t for t in text if t), "art": "balken",
                                   "wert": round(w["Percentage"]), "text": f"{w['Percentage']:.0f} %", "bild": "blitz" if w.get("State") == 1 else "akku", "rot": w["Percentage"] <= 10, "haupt": True})
                if not offen:
                    gib(sorted(zeilen, key=lambda z: z["id"]) + zubehoer)
            for p in pfade:
                self.dbus("org.freedesktop.UPower", p, EIGEN, "GetAll", GLib.Variant("(s)", ("org.freedesktop.UPower.Device",)), lambda w, _f, p=p: eines(p, w))
        self.dbus("org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower", "EnumerateDevices", None, geraete)

    PROFILE = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles")

    def l_strom_profil(self, gib):
        namen = {"power-saver": "Sparsam: Der Akku hält länger", "balanced": "Ausgewogen", "performance": "Schnell: volle Leistung"}

        def da(v, _f):
            v = v[0] if v else {}
            stufen = [p["Profile"] for p in v.get("Profiles", [])]
            gib([len(stufen) > 1 and {"id": "profil", "name": "Leistung", "art": "wahl", "wert": v.get("ActiveProfile"), "bild": "blitz", "werte": [[s, namen.get(s, s)] for s in stufen]}])
        self.dbus(*self.PROFILE, EIGEN, "GetAll", GLib.Variant("(s)", (self.PROFILE[0],)), da)

    def t_strom_profil(self, _k, v):
        self.aendere(*self.PROFILE, EIGEN, "Set", GLib.Variant("(ssv)", (self.PROFILE[0], "ActiveProfile", GLib.Variant("s", v))), "strom.profil", "Leistung")

    # ------------------------------------------------------------ Spielmodus
    def l_spiel_jetzt(self, gib):
        s = self.kern.spiel
        gib([{"id": "an", "name": "Spielmodus", "hilfe": s.lage(), "bild": "spielgeraet", "art": "schalter", "wert": s.an}])

    def t_spiel_jetzt(self, _k, v):
        self.kern.spiel.setze(bool(v))

    def l_spiel_programme(self, gib):
        s, alle = self.kern.spiel, self.kern.programme
        zeilen = []
        for k in s.programme:
            z = alle.zeile(k) if k in alle.alle else {"name": k, "bild": "application-x-executable"}
            zeilen.append({"id": k, "name": z["name"], "hilfe": "" if k in alle.alle else "Dieses Programm gibt es hier nicht mehr.", "symbol": z["bild"], "art": "info", "wert": "",
                           "knoepfe": [{"id": "weg", "name": "Entfernen", "bild": "zu"}]})
        gib([*zeilen, {"id": "+", "name": "Noch eins" if zeilen else "Programm auswählen", "hilfe": "" if zeilen else "Es startet, sobald du den Spielmodus einschaltest.", "art": "wahl", "wert": "", "bild": "plus",
                       "werte": [["", "Auswählen …"]] + [[p["id"], p["name"]] for p in alle.liste() if p["id"] not in s.programme]}])

    def t_spiel_programme(self, k, v):
        s = self.kern.spiel
        if k == "+" and v in self.kern.programme.alle:
            s.merke([*s.programme, v])
        elif k.endswith("/weg"):
            s.merke([n for n in s.programme if n != k.removesuffix("/weg")])
        self.auffrischen("spiel.")

    def l_spiel_vorschlaege(self, gib, weitere=False):
        """Was da ist, lässt sich gleich hinzufügen. Von dem, was fehlt, sehen alle nur das Bekannteste."""
        zeilen = []
        for v in self.kern.spiel.vorschlaege():
            if v["da"] in self.kern.spiel.programme or weitere != (not v["da"] and not v.get("bekannt")):
                continue
            zeilen.append({"id": v["da"] or "holen:" + v["flathub"], "name": v["name"], "hilfe": v["text"], "art": "knopf", "wert": "Hinzufügen" if v["da"] else "Holen …",
                           **({"symbol": self.kern.programme.zeile(v["da"])["bild"]} if v["da"] else {"bild": "runterladen"})})
        gib(sorted(zeilen, key=lambda z: z["id"].startswith("holen:")))

    def l_spiel_mehr(self, gib):
        self.l_spiel_vorschlaege(gib, True)

    def t_spiel_vorschlaege(self, k, _v):
        if k.startswith("holen:"):
            self.oeffne_adresse("https://flathub.org/de/apps/" + k[6:])
        else:
            self.t_spiel_programme("+", k)

    t_spiel_mehr = t_spiel_vorschlaege

    # ------------------------------------------------------------ Akku schonen
    def l_strom_schonen(self, gib):
        def da(v, _f):
            v = v[0] if v else {}
            ende = v.get("ChargeEndThreshold", 0)
            gib([v.get("ChargeThresholdSupported") and {"id": "schonen", "name": "Nicht ganz voll laden", "bild": "akku", "art": "schalter", "wert": bool(v.get("ChargeThresholdEnabled")),
                                                        "hilfe": (f"Hört bei {ende} % auf. " if 0 < ende < 100 else "") + "Der Akku lebt länger, wenn der Laptop meist am Kabel hängt."}])
        self.dbus("org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower", "EnumerateDevices", None,
                  lambda v, _f: self.finde_akku(list(v[0]) if v else [], da))

    def finde_akku(self, pfade, da):
        self.akku = next((p for p in pfade if "/battery_BAT" in p or "/battery_CMB" in p), "")
        if self.akku:
            self.dbus("org.freedesktop.UPower", self.akku, EIGEN, "GetAll", GLib.Variant("(s)", ("org.freedesktop.UPower.Device",)), da)
        else:
            da(None, "")

    def t_strom_schonen(self, _k, v):
        self.aendere("org.freedesktop.UPower", self.akku, "org.freedesktop.UPower.Device", "EnableChargeThreshold", GLib.Variant("(b)", (bool(v),)), "strom.schonen", "Akku schonen")

    # ------------------------------------------------------------ Speicher
    def l_speicher_laufwerke(self, gib):
        aus, gesehen = [], set()
        for z in lies_datei("/proc/mounts").splitlines():
            geraet, ort, art, *_ = z.split()
            ort = re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), ort)
            if not geraet.startswith("/dev/") or art == "squashfs" or geraet in gesehen or ort.startswith(("/boot", "/snap", "/etc/")):
                continue
            gesehen.add(geraet)
            try:
                s = os.statvfs(ort)
            except OSError:
                continue
            ganz, frei = s.f_blocks * s.f_frsize, s.f_bavail * s.f_frsize
            if ganz:
                p = round(100 * (ganz - frei) / ganz)
                aus.append({"id": geraet, "name": "Dieser Rechner" if ort == "/" else Path(ort).name, "hilfe": "", "technik": f"{ort} · {art} · {geraet}", "art": "balken", "wert": p,
                            "text": f"{groesse(frei)} von {groesse(ganz)} frei", "bild": "platte", "rot": p >= 92})
        gib(aus)

    def l_speicher_ordner(self, gib):
        D = GLib.UserDirectory
        orte = [(GLib.get_user_special_dir(d), n, b) for d, n, b in ((D.DIRECTORY_DOWNLOAD, "Downloads", "runterladen"), (D.DIRECTORY_DOCUMENTS, "Dokumente", "blatt"),
                (D.DIRECTORY_PICTURES, "Bilder", "bild"), (D.DIRECTORY_VIDEOS, "Videos", "film"), (D.DIRECTORY_MUSIC, "Musik", "note"))]
        orte += [(str(Path(GLib.get_user_cache_dir())), "Zwischenspeicher der Programme", "platte"), (str(Path(GLib.get_user_data_dir()) / "Trash"), "Papierkorb", "muell")]
        orte = [(o, n, b) for o, n, b in orte if o and os.path.isdir(o) and Path(o) != Path.home()]
        bild = {"fresser": {"id": "fresser", "name": "Was braucht am meisten Platz?", "bild": "gitter", "art": "info", "wert": "", "knoepfe": [{"id": "zeigen", "name": "Als Bild zeigen", "bild": "auge"}]}}
        zeilen = bild | {o: {"id": o, "name": n, "bild": b, "art": "info", "wert": "wird gezählt …",
                      "knoepfe": [{"id": "leeren", "name": "Leeren", "bild": "muell", "frage": "Alles im Papierkorb für immer löschen?"}] if n == "Papierkorb"
                      else [{"id": "oeffnen", "name": "Öffnen", "bild": "ordner"}]} for o, n, b in orte}
        gib(list(zeilen.values()))
        for o, *_ in orte:
            def da(_c, aus, _f, o=o):
                m = re.match(r"(\d+)", aus)
                zeilen[o] = {**zeilen[o], "wert": groesse(int(m[1]) * 1024) if m else "?"}
                gib(list(zeilen.values()))
            self.b.los(["du", "-skx", o], da)

    def t_speicher_ordner(self, k, _v):
        ort, _, was = k.rpartition("/")
        if ort == "fresser":
            self.kern.starte_rastona("fresser", "platte")
        elif was == "leeren":
            self.los(["gio", "trash", "--empty"], "speicher.ordner", "Papierkorb")
        else:
            programme.oeffne(ort)

    # ------------------------------------------------------------ Tastatur
    def l_tastatur_belegung(self, gib):
        if self.belegungen_ is None:
            self.belegungen_ = belegungen()
        namen = dict(self.belegungen_)

        def zeige(jetzt, vom_system):
            gib([{"id": b, "name": namen.get(b, b), "art": "info", "wert": "Standard" if i == 0 and len(jetzt) > 1 else "", "bild": "tastatur",
                  "hilfe": "Vom System übernommen" if vom_system else "",
                  "knoepfe": [k for k in ({"id": "hoch", "name": "Nach oben", "bild": "hoch"} if i else None, {"id": "weg", "name": "Entfernen", "bild": "zu"} if len(jetzt) > 1 else None) if k]}
                 for i, b in enumerate(jetzt)]
                + [len(jetzt) < 4 and {"id": "+", "name": "Belegung hinzufügen", "art": "wahl", "wert": "", "bild": "plus", "werte": [["", "Auswählen …"]] + [b for b in self.belegungen_ if b[0] not in jetzt]}])
        if self.r.belegung:
            zeige(self.r.belegung.split(","), False)
            return

        def da(_c, aus, _f):
            l, v = kopfzahl(aus, r"^layout:\s*(.*)$").split(","), kopfzahl(aus, r"^variant:\s*(.*)$").split(",")
            zeige([a + (f"({v[i]})" if i < len(v) and v[i] else "") for i, a in enumerate(l) if a], True)
        self.b.los(["setxkbmap", "-query"], da)

    def t_tastatur_belegung(self, k, v):
        jetzt = [z["id"] for z in self.liste("tastatur.belegung").zeilen if z["id"] != "+"]
        name, _, was = k.partition("/")
        if k == "+" and v:
            jetzt.append(v)
        elif was == "weg" and len(jetzt) > 1:
            jetzt.remove(name)
        elif was == "hoch":
            i = jetzt.index(name)
            jetzt.insert(max(0, i - 1), jetzt.pop(i))
        else:
            return
        self.r.gemerkt["tastatur.belegung"] = ",".join(jetzt)
        self.kern.speichern.start()
        self.r.tastatur()
        self.lade("tastatur.belegung")

    @property
    def mehr(self):
        m = self.r.gemerkt.get("tastatur.mehr", [])
        return [o for o in m if regelung.umbau_erlaubt(o)] if isinstance(m, list) else []

    def l_tastatur_mehr(self, gib):
        """Alle Umbauten, die XKB kennt, etwa Feststelltaste und Strg tauschen."""
        if self.umbauten_ is None:
            self.umbauten_ = umbauten()
        namen = dict(self.umbauten_)
        gib([{"id": o, "name": namen.get(o, o), "hilfe": o, "art": "info", "wert": "", "bild": "tastatur", "knoepfe": [{"id": "weg", "name": "Entfernen", "bild": "zu"}]} for o in self.mehr]
            + [{"id": "+", "name": "Umbau hinzufügen", "hilfe": "Zum Beispiel Strg und Feststelltaste tauschen", "art": "wahl", "wert": "", "bild": "plus",
                "werte": [["", "Auswählen …"]] + [u for u in self.umbauten_ if u[0] not in self.mehr]}])

    def t_tastatur_mehr(self, k, v):
        neu = [m for m in self.mehr if m != k.removesuffix("/weg")] + ([v] if k == "+" and v else [])
        self.r.gemerkt["tastatur.mehr"] = neu
        self.kern.speichern.start()
        self.r.tastatur()
        self.lade("tastatur.mehr")

    # ------------------------------------------------------------ Drucker
    def l_drucker(self, gib):
        def da(_c, aus, _f):
            alle, standard = drucker_aus(aus)
            zeilen = [{"id": n, "name": n.replace("_", " "), "hilfe": {"is idle": "Bereit", "disabled": "Angehalten"}.get(next((s for s in ("is idle", "disabled") if s in z), ""), "Druckt gerade"),
                       "art": "info", "wert": "Standard" if n == standard else "", "bild": "drucker",
                       "knoepfe": ([] if n == standard else [{"id": "standard", "name": "Als Standard", "bild": "haken"}]) + [{"id": "test", "name": "Testseite", "bild": "blatt"}]} for n, z in alle]
            mehr = self.werkzeug("drucker") or [{"id": "cups", "name": "Drucker hinzufügen", "hilfe": "Öffnet die Druckerverwaltung im Browser.", "art": "knopf", "wert": "Öffnen", "bild": "plus"}]
            gib(zeilen + mehr)
        self.b.los(["lpstat", "-p", "-d"], da)

    def t_drucker(self, k, _v):
        name, _, was = k.partition("/")
        if k == "cups":
            Gio.AppInfo.launch_default_for_uri("http://localhost:631/admin", None)
        elif self.werkzeug_oeffnen(k):
            pass
        elif was == "standard":
            self.los(["lpoptions", "-d", name], "drucker", "Drucker")
        elif was == "test":
            for d in ("/usr/share/cups/data/default-testpage.pdf", "/usr/share/cups/data/testprint", "/usr/share/cups/data/default.pdf"):
                if os.path.exists(d):
                    self.los(["lp", "-d", name, d], "drucker.auftraege", "Drucker")
                    return
            self.kern.selbstmeldung("Testseite", "Auf diesem Rechner liegt keine Testseite.")

    def l_drucker_auftraege(self, gib):
        self.b.los(["lpstat", "-o"], lambda _c, aus, _f: gib([
            {"id": z.split()[0], "name": z.split()[0].replace("_", " "), "art": "info", "wert": "", "bild": "blatt", "knoepfe": [{"id": "weg", "name": "Abbrechen", "bild": "zu"}]}
            for z in aus.splitlines() if z.strip()]))

    def t_drucker_auftraege(self, k, _v):
        self.los(["cancel", k.rpartition("/")[0]], "drucker.auftraege", "Drucker")

    def l_drucker_vorgaben(self, gib):
        """Was der Standarddrucker kann, laut seiner Beschreibung (PPD oder IPP)."""
        def da(_c, aus, _f):
            name = drucker_aus(aus)[1]
            if name:
                self.b.los(["lpoptions", "-p", name, "-l"], lambda _c, t, _f: gib(druckvorgaben(t)))
            else:
                gib([])
        self.b.los(["lpstat", "-p", "-d"], da)

    def t_drucker_vorgaben(self, k, v):
        def da(_c, aus, _f):
            name = drucker_aus(aus)[1]
            if name and v in [w for z in self.liste("drucker.vorgaben").zeilen if z["id"] == k for w, _ in z["z"]["werte"]]:
                self.los(["lpoptions", "-p", name, "-o", f"{k}={v}"], "drucker.vorgaben", "Drucker")
        self.b.los(["lpstat", "-p", "-d"], da)

    # ------------------------------------------------------------ Backup
    def l_backup(self, gib):
        e, st = backup.lies(), backup.stand()
        if not e["ziele"]:
            gib([{"id": "start", "name": "Noch kein Backup", "hilfe": "Geht der Rechner kaputt, sind deine Dateien weg. Mit einer USB-Platte richtest du in wenigen Minuten ein Backup ein.", "art": "knopf", "wert": "Einrichten", "bild": "schild"}])
            return
        aus = []
        for z in e["ziele"]:
            s = st.get(z["id"], {})
            gut = s.get("ergebnis") == "gut"
            aus.append({"id": "ziel:" + z["id"], "name": z["name"], "hilfe": f"Zuletzt gesichert: {backup.wann_text(s.get('zeit'))}" + ("" if gut or not s.get("text") else f". {s['text']}"), "art": "knopf", "wert": "Öffnen", "bild": "schild" if gut else "info"})
        gib([*aus, {"id": "wann", "name": "Von selbst sichern", "art": "info", "wert": backup.WANNTEXT[e["wann"]], "bild": "uhr"}])

    def l_backup_rueckweg(self, gib):
        s = backup.lies_json("/var/lib/rastona-rueckweg/stand.json")
        gib([{"id": "rueckweg", "name": "Sicherungspunkt vor jedem Update", "hilfe": "Geht nach einem Update etwas nicht mehr, stellst du das System damit wieder zurück.", "art": "knopf", "wert": "Ansehen" if s.get("an") is True else "Einschalten", "bild": "widerruf"}, *self.werkzeug("sicherung")])

    def t_backup(self, k, _v):
        self.kern.starte_rastona("backup")

    def t_backup_rueckweg(self, k, _v):
        if not self.werkzeug_oeffnen(k):
            self.kern.starte_rastona("backup", "rueckweg")

    # ------------------------------------------------------------ Handy
    def l_handy(self, gib):
        gib([{"id": "start", "name": "Handy verbinden", "hilfe": "Fotos und Dateien schicken, Meldungen am Rechner lesen. Für iPhone und Android.", "art": "knopf", "wert": "Öffnen", "bild": "handy"},
             {"id": "teilen", "name": "Fotos und Dateien schicken", "hilfe": "Ohne App: QR-Code mit der Kamera lesen, fertig.", "art": "knopf", "wert": "QR-Code zeigen", "bild": "bild"},
             {"id": "rechner", "name": "Mit einem anderen Rechner teilen", "hilfe": "Auf dem einen kopieren, auf dem anderen einfügen. Auch mit Windows.", "art": "knopf", "wert": "Öffnen", "bild": "monitor"},
             {"id": "suche", "name": "Etwas klappt nicht", "hilfe": "Rastona sieht nach, woran es liegt.", "art": "knopf", "wert": "Fehler suchen", "bild": "lupe"}])

    def t_handy(self, k, _v):
        if k == "suche":
            self.kern.starte_rastona("fehlersuche", "handy")
        else:
            self.kern.starte_rastona("handy", *(["--" + k] if k in ("teilen", "rechner") else []))

    def l_fehlersuche(self, gib):
        gib([{"id": "start", "name": "Etwas klappt nicht", "hilfe": "Handy, Internet, Ton, Drucker und mehr: Rastona sieht nach, woran es liegt.", "art": "knopf", "wert": "Fehler suchen", "bild": "lupe"}])

    def t_fehlersuche(self, _k, _v):
        self.kern.starte_rastona("fehlersuche")

    # ------------------------------------------------------------ Netz
    def l_netz_jetzt(self, gib):
        def da(_c, aus, _f):
            zeilen = []
            for block in aus.split("\n\n"):
                w = {}
                for z in block.splitlines():
                    k, _, v = z.partition(":")
                    w.setdefault(re.sub(r"\[\d+\]", "", k), []).append(v)
                art = w.get("GENERAL.TYPE", [""])[0]
                if art not in ("wifi", "ethernet", "wireguard", "tun", "gsm") or not w.get("GENERAL.STATE", [""])[0].startswith("100"):
                    continue
                g = w["GENERAL.DEVICE"][0]
                zeilen.append({"id": g, "name": w.get("GENERAL.CONNECTION", [g])[0], "bild": "wlan" if art == "wifi" else "kabel", "art": "info", "wert": "verbunden",
                               "hilfe": "\n".join(t for t in ("Adresse " + ", ".join(w.get("IP4.ADDRESS", []) or ["keine"]),
                                                              w.get("IP4.GATEWAY", [""])[0] and "Router " + w["IP4.GATEWAY"][0],
                                                              w.get("IP4.DNS") and "DNS " + ", ".join(w["IP4.DNS"]),
                                                              "Gerät " + g + ", " + w.get("GENERAL.HWADDR", [""])[0]) if t)})
            gib(zeilen + self.werkzeug("netz"))
        self.b.los(["nmcli", "-t", "-e", "no", "-f", "GENERAL,IP4", "device", "show"], da)

    def t_netz_jetzt(self, k, _v):
        self.werkzeug_oeffnen(k)

    FEIN = {"dns": ("ipv4.dns", "Namen auflösen mit", "DNS-Adressen mit Komma, zum Beispiel: 9.9.9.9, 1.1.1.1. Leer heißt: wie der Router."),
            "adresse": ("ipv4.addresses", "Feste Adresse", "Zum Beispiel: 192.168.1.20/24. Leer heißt: vom Router."),
            "router": ("ipv4.gateway", "Router", "Nur mit fester Adresse nötig.")}

    def l_netz_fein(self, gib):
        """Einstellungen der Verbindung, die gerade benutzt wird."""
        def da(alle):
            v = next(((u, art, n) for u, art, _a, an, n in alle if an == "yes" and art in ("802-11-wireless", "802-3-ethernet")), None)
            if not v:
                gib([])
                return
            u, art, name = v
            self.netzkennung = u
            felder = ["ipv4.method", "ipv4.dns", "ipv4.addresses", "ipv4.gateway", "ipv6.method", "connection.metered", f"{art}.cloned-mac-address"]

            def werte(_c, aus, _f):
                w = dict(z.partition(":")[::2] for z in aus.splitlines())
                fest = w.get("ipv4.method") == "manual"
                gib([{"id": k, "name": n, "hilfe": h + (f" Gilt für „{name}“." if k == "dns" else ""), "art": "text", "wert": w.get(f, "")} for k, (f, n, h) in self.FEIN.items() if k != "router" or fest]
                    + [{"id": "mac", "name": "Geräteadresse verschleiern", "hilfe": "Das Netz sieht jedes Mal ein anderes Gerät. Manche Netze lassen dann niemanden hinein.", "art": "schalter",
                        "wert": w.get(felder[-1], "") in ("random", "stable")},
                       {"id": "v6", "name": "IPv6 benutzen", "art": "schalter", "wert": w.get("ipv6.method", "") not in ("disabled", "ignore")},
                       {"id": "sparsam", "name": "Datenvolumen sparen", "hilfe": "Große Downloads im Hintergrund warten, wenn das Programm darauf achtet.", "art": "schalter", "wert": w.get("connection.metered") == "yes"}])
            self.netzart = art
            self.b.los(["nmcli", "-t", "-e", "no", "-f", ",".join(felder), "connection", "show", "uuid", u], werte)
        self.verbindungen(da)

    netzkennung = netzart = ""

    def t_netz_fein(self, k, v):
        a = []
        if k in self.FEIN:
            v = ",".join(t.strip() for t in str(v).split(",") if t.strip())
            if v and not re.fullmatch(r"[\d.,]+" if k != "adresse" else r"[\d.]+/\d\d?", v):
                self.kern.selbstmeldung("Netz", "So sieht keine Adresse aus: " + v)
                self.lade("netz.fein")
                return
            if k == "dns":
                a = ["ipv4.dns", v, "ipv4.ignore-auto-dns", "yes" if v else "no"]
            elif k == "adresse":
                a = ["ipv4.method", "manual", "ipv4.addresses", v] if v else ["ipv4.method", "auto", "ipv4.addresses", "", "ipv4.gateway", ""]
            else:
                a = ["ipv4.gateway", v]
        elif k == "mac":
            a = [self.netzart + ".cloned-mac-address", "random" if v else ""]
        elif k == "v6":
            a = ["ipv6.method", "auto" if v else "disabled"]
        elif k == "sparsam":
            a = ["connection.metered", "yes" if v else "unknown"]
        if not a or not self.netzkennung:
            return

        def da(code, _a, fehl):
            if code:
                self.kern.selbstmeldung("Netz", fehl.strip()[-200:] or "Das hat nicht geklappt.")
                self.lade("netz.fein")
            else:       # erst mit neuer Verbindung gilt es
                self.los(["nmcli", "connection", "up", "uuid", self.netzkennung], "netz.fein", "Netz")
        self.b.los(["nmcli", "connection", "modify", "uuid", self.netzkennung, *a], da)

    # ------------------------------------------------------------ Unter der Haube
    def l_werkstatt_teile(self, gib):
        gib([{"id": i, "name": n, "hilfe": h, "art": "knopf", "wert": "Neu starten"} for i, n, h in (
            ("oberflaeche", "Oberfläche", "Leiste, Menüs und Einstellungen. Deine Fenster bleiben offen."),
            ("openbox", "Fensterverwalter Openbox", "Rahmen und Tasten der Fenster"),
            ("picom", "Schatten und Durchsicht (picom)", "Hilft, wenn Fenster falsch gezeichnet werden"))]
            + [{"id": "protokoll", "name": "Protokoll", "hilfe": "Was Rastona seit der Anmeldung gemeldet hat", "art": "knopf", "wert": "Öffnen"}])

    def t_werkstatt_teile(self, k, _v):
        if k == "protokoll":
            self.kern.werk.oeffne_text(design.ordner() / "sitzung.log")
        else:
            self.kern.werk.neu(k)

    def l_werkstatt_dateien(self, gib):
        gib([{"id": "umgebung", "name": "Umgebungsvariablen", "hilfe": "Gilt nach der nächsten Anmeldung für alle Programme.", "art": "knopf", "wert": "Bearbeiten"},
             {"id": "eigenes", "name": "Eigene Zeilen für Openbox, picom und GTK", "hilfe": "tasten.xml, fenster.xml, picom.conf, gtk.css. Rastona hängt sie an seine Einrichtung an.", "art": "knopf", "wert": "Öffnen"},
             {"id": "ordner", "name": "Ordner mit allen Einstellungen", "hilfe": "~/.config/rastona", "art": "knopf", "wert": "Öffnen"},
             {"id": "erzeugt", "name": "Dateien für Openbox, picom und Programme", "hilfe": "Rastona schreibt sie selbst. Änderungen dort gehen verloren.", "art": "knopf", "wert": "Ansehen"}])

    def t_werkstatt_dateien(self, k, _v):
        w = self.kern.werk
        if k == "umgebung":
            w.oeffne_text(werkstatt.umgebungsdatei(), werkstatt.UMGEBUNG)
        elif k == "eigenes":
            o = einstellungen.ordner() / "eigenes"
            o.mkdir(parents=True, exist_ok=True)
            programme.oeffne(o)
        else:
            programme.oeffne(einstellungen.ordner() if k == "ordner" else design.ordner())

    def l_netz_funk(self, gib):
        def da(_c, aus, _f):
            t = teile(aus.strip()) + ["", ""]
            w = self.kern.system_.werte
            blau = self.kern.funk.stand
            zeilen = [{"id": "flug", "name": "Flugmodus", "hilfe": "Schaltet WLAN und Bluetooth zusammen aus.", "art": "schalter", "bild": "flugzeug",
                       "wert": t[0] != "enabled" and t[1] != "enabled" and not blau["an"]}] if w["wlan"] or blau["da"] else []

            def hotspot(_c, namen, _f):
                an = "Rastona-Hotspot" in namen.splitlines()
                zeilen.append({"id": "hotspot", "name": "Hotspot", "hilfe": "Andere Geräte gehen über diesen Rechner ins Internet. Das WLAN selbst trennt sich dabei.", "art": "schalter", "bild": "wlan", "wert": an})
                if not an:
                    gib(zeilen)
                    return

                def zugang(_c, text, _f):
                    name, wort = kopfzahl(text, r"^802-11-wireless\.ssid:(.*)$"), kopfzahl(text, r"^802-11-wireless-security\.psk:(.*)$")
                    gib(zeilen + [{"id": "zugang", "name": "Name " + name, "hilfe": "Passwort " + wort, "art": "info", "wert": ""}])
                self.b.los(["nmcli", "-s", "-t", "-f", "802-11-wireless.ssid,802-11-wireless-security.psk", "connection", "show", "Rastona-Hotspot"], zugang)
            if w["wlan"]:
                self.b.los(["nmcli", "-t", "-e", "no", "-f", "NAME", "connection", "show", "--active"], hotspot)
            else:
                gib(zeilen)
        self.b.los(["nmcli", "-t", "-f", "WIFI,WWAN", "radio"], da)

    def t_netz_funk(self, k, v):
        if k == "flug":
            self.kern.funk.schalte(not v)
            self.los(["nmcli", "radio", "all", "off" if v else "on"], "netz.funk", "Flugmodus")
        elif k == "hotspot" and v:
            self.los(["nmcli", "device", "wifi", "hotspot", "con-name", "Rastona-Hotspot", "ssid", platform.node()[:32] or "Rastona"], "netz.funk", "Hotspot")
        elif k == "hotspot":
            self.los(["nmcli", "connection", "down", "id", "Rastona-Hotspot"], "netz.funk", "Hotspot")

    def verbindungen(self, da):
        self.b.los(["nmcli", "-t", "-f", "UUID,TYPE,AUTOCONNECT,ACTIVE,NAME", "connection", "show"],
                   lambda _c, aus, _f: da([teile(z) for z in aus.splitlines() if len(teile(z)) == 5]))

    def l_netz_vpn(self, gib):
        self.verbindungen(lambda alle: gib([{"id": u, "name": n, "art": "schalter", "wert": an == "yes", "bild": "schild"} for u, art, _a, an, n in alle if art in ("vpn", "wireguard")]))

    def t_netz_vpn(self, k, an):
        self.los(["nmcli", "connection", "up" if an else "down", "uuid", k], "netz.vpn", "VPN")

    def l_netz_bekannt(self, gib):
        self.verbindungen(lambda alle: gib([
            {"id": u, "name": n, "hilfe": "Von selbst verbinden", "art": "schalter", "wert": auto == "yes", "bild": "wlan",
             "knoepfe": [{"id": "weg", "name": "Vergessen", "bild": "muell", "frage": f"„{n}“ vergessen? Beim nächsten Mal brauchst du das Passwort wieder."}]}
            for u, art, auto, _an, n in alle if art == "802-11-wireless" and n != "Rastona-Hotspot"]))

    def t_netz_bekannt(self, k, v):
        u, _, was = k.partition("/")
        if was == "weg":
            self.los(["nmcli", "connection", "delete", "uuid", u], "netz.bekannt", "WLAN")
        else:
            self.los(["nmcli", "connection", "modify", "uuid", u, "connection.autoconnect", "yes" if v else "no"], "netz.bekannt", "WLAN")

    # ------------------------------------------------------------ Standardprogramme: nur für Rastona, in rastona-mimeapps.list
    def l_standard(self, gib):
        aus = []
        for k, name, bild, typen in ARTEN:
            alle = {i.get_id(): i.get_display_name() for i in programme.brauchbar(Gio.AppInfo.get_recommended_for_type(typen[0]) + Gio.AppInfo.get_all_for_type(typen[0])) if i.get_id()}
            jetzt = programme.standard(typen[0])
            if alle:
                aus.append({"id": k, "name": name, "bild": bild, "art": "wahl", "wert": jetzt.get_id() if jetzt else "", "werte": [[i, n] for i, n in alle.items()]})
        terminals = self.kern.terminals()
        if terminals:
            aus.append({"id": "terminal", "name": "Terminal", "bild": "terminal", "art": "wahl", "wert": self.kern.terminal(), "werte": [[k, self.kern.programme.zeile(k)["name"]] for k in terminals]})
        gib(aus)

    def t_standard(self, k, v):
        if k == "terminal":
            self.r.gemerkt["terminal"] = v
            self.kern.speichern.start()
            self.lade("standard")
            return
        typen = next(t for a, _n, _b, t in ARTEN if a == k)
        kann = set((Gio.DesktopAppInfo.new(v).get_supported_types() or []) if Gio.DesktopAppInfo.new(v) else [])
        programme.merke_standard(v, [t for t in typen if t == typen[0] or t in kann])
        QTimer.singleShot(900, lambda: self.lade("standard"))

    # ------------------------------------------------------------ Autostart
    @property
    def start_dazu(self):
        return [k for k in self.r.gemerkt.get("autostart.dazu", []) if isinstance(k, str)]

    def l_autostart(self, gib):
        aus = self.r.gemerkt.get("autostart.aus", [])
        zeilen = [{"id": n, "name": i.get_display_name(), "hilfe": "Ruht: Rastona kümmert sich selbst um die Gesten" if self.kern.gesten.da and programme.macht_gesten(i) else i.get_description() or "", "symbol": i.get_icon().to_string() if i.get_icon() else "application-x-executable",
                   "art": "schalter", "wert": n not in aus} for n, i in programme.autostartliste() if n not in fremdstarter.RUHT]
        for k in self.start_dazu:
            if k in self.kern.programme.alle:
                p = self.kern.programme.zeile(k)
                zeilen.append({"id": "dazu:" + k, "name": p["name"], "hilfe": "Von dir dazugenommen", "symbol": p["bild"], "art": "info", "wert": "", "knoepfe": [{"id": "weg", "name": "Entfernen", "bild": "zu"}]})
        gib(sorted(zeilen, key=lambda z: programme.einfach(z["name"])))

    def t_autostart(self, k, an):
        if k.startswith("dazu:"):
            self.r.gemerkt["autostart.dazu"] = [n for n in self.start_dazu if n != k[5:].removesuffix("/weg")]
        else:
            self.r.gemerkt["autostart.aus"] = [n for n in self.r.gemerkt.get("autostart.aus", []) if n != k] + ([] if an else [k])
        self.kern.speichern.start()
        self.lade("autostart")

    def l_autostart_dazu(self, gib):
        gib([{"id": "+", "name": "Programm auswählen", "art": "wahl", "wert": "", "bild": "plus", "werte": [["", "Auswählen …"]] + [[p["id"], p["name"]] for p in self.kern.programme.liste() if p["id"] not in self.start_dazu]}])

    def t_autostart_dazu(self, _k, v):
        if v in self.kern.programme.alle:
            self.r.gemerkt["autostart.dazu"] = self.start_dazu + [v]
            self.kern.speichern.start()
            self.lade("autostart")
            self.lade("autostart.dazu")

    # ------------------------------------------------------------ Updates und Programme
    def l_updates(self, gib):
        mehr = self.werkzeug("updates")[:1] + self.werkzeug("treiber")[:1]
        mit = system.paketquelle()
        if mit is not None:
            mehr.append({"id": "rastona", "name": "Rastona gleich mit aktualisieren", "bild": "neustart", "art": "schalter", "wert": mit, "aktiv": not self.quelle_wartet,
                         "hilfe": f"Neue Fassungen von Rastona kommen dann mit den Updates von Linux. Du hast Rastona {system.fassung()}."})
        gib([{"id": "zahl", "name": "Bereit zum Aktualisieren", "art": "info", "wert": "wird gezählt …", "bild": "runterladen"}] + mehr)

        def da(code, aus, _f):
            n = system.zaehle_updates(f, code, aus)
            gib([n is not None and {"id": "zahl", "name": "Bereit zum Aktualisieren", "art": "info", "wert": f"{n} Pakete" if n != 1 else "1 Paket", "bild": "runterladen",
                                "hilfe": "Stand der letzten Suche des Systems"}] + mehr)
        f = system.familie()
        if f in system.UPDATES:
            self.b.los(system.UPDATES[f], da)
        else:
            gib(mehr or [{"id": "keins", "name": "Keine Aktualisierungsverwaltung gefunden", "art": "info", "wert": ""}])

    def t_updates(self, k, v):
        if k != "rastona":
            self.werkzeug_oeffnen(k)
            return
        if self.quelle_wartet:
            return
        self.quelle_wartet = True

        def da(code, _aus, fehl):
            self.quelle_wartet = False
            if code:
                self.kern.selbstmeldung("Es bleibt, wie es war", "Ohne Passwort ändert sich hier nichts." if code == 126 else
                                        "Die Passwortfrage ist nicht verfügbar." if code == 127 else (fehl.strip().splitlines() or ["Das hat nicht geklappt."])[-1][:200])
            self.auffrischen("updates")
        self.b.los(["pkexec", str(system.QUELLE), "an" if v else "aus"], da)
        self.auffrischen("updates")

    def l_software(self, gib):
        gib(self.werkzeug("software") + self.werkzeug("quellen")[:1] or [{"id": "keins", "name": "Keine Programmverwaltung gefunden", "art": "info", "wert": ""}])

    def t_software(self, k, _v):
        self.werkzeug_oeffnen(k)

    # ------------------------------------------------------------ Schriften für Word-Dokumente
    @staticmethod
    def schriftbefehl():
        return system.befehl_fuer([b for b in system.bausteine() if b["probe"].startswith("schrift:") and b["probe"] != "schrift:emoji" and not system.vorhanden(b["probe"])])

    def l_office(self, gib):
        fehlt = [a for a, _, wie in schriften.stand()[:len(schriften.DATEN["gleich"])] if wie == "fehlt"]
        befehl = self.schriftbefehl() if fehlt else ""
        zeilen = [{"id": "gleich", "name": "Calibri, Aptos, Arial und Times New Roman", "bild": "text", "art": "info", "wert": "Alles da",
                   "hilfe": "Diese Schriften gehören Microsoft. Rastona nimmt freie Schriften, deren Buchstaben genauso breit sind. So bleiben Zeilen und Seiten, wo sie waren."}]
        if fehlt:
            zeilen[0].update(wert="Befehl kopieren" if befehl else "Fehlt", art="knopf" if befehl else "info", hilfe=f"Es fehlt ein Ersatz für: {', '.join(fehlt)}." + (f" Dieser Befehl holt ihn:\n{befehl}" if befehl else ""))
        z = {"id": "mehr", "name": "Weitere Schriften von Word und Windows", "bild": "runterladen", "art": "knopf", "wert": "Holen",
             "hilfe": f"Für Dokumente mit Verdana, Garamond, Century Gothic und anderen. Lädt {schriften.MB} MB aus dem Internet."}
        if self.schriften_laden:
            z.update(art="info", wert=f"{schriften.fortschritt()} %", hilfe="Die Schriften werden geladen. Du kannst solange weiterarbeiten.")
            QTimer.singleShot(700, lambda: self.schriften_laden and self.auffrischen("office"))
        elif schriften.geholt():
            z.update(wert="Entfernen", hilfe="Sind da. Offene Programme sehen sie nach einem Neustart des Programms.")
        gib(zeilen + [z])

    def t_office(self, k, _v):
        if k == "gleich":
            self.kern.zwischenablage.setText(self.schriftbefehl())
        elif k == "mehr" and not self.schriften_laden:
            weg = schriften.geholt()
            self.schriften_laden = not weg

            def da(code, _a, fehl):
                self.schriften_laden = False
                if code:
                    self.kern.selbstmeldung("Schriften", fehl.strip().splitlines()[-1][:200] if fehl.strip() else "Das hat nicht geklappt.")
                self.auffrischen("office")
            self.b.los([shutil.which("rastona") or "/usr/bin/rastona", "schriften", "entfernen" if weg else "holen"], da)
            self.auffrischen("office")

    def l_office_alle(self, gib):
        gib([{"id": a, "name": a, "art": "info", "wert": {"echt": "Ist da", "ersatz": b, "fehlt": "Kein Ersatz"}[wie]} for a, b, wie in schriften.stand()])

    def l_windows(self, gib):
        gib([{"id": "oeffnen", "name": "Windows-Programme öffnen", "hilfe": "Für Dateien mit der Endung .exe oder .msi. Ein Doppelklick darauf genügt auch.", "art": "knopf", "wert": "Öffnen", "bild": "paket"}])

    def t_windows(self, _k, _v):
        self.kern.starte_rastona("windows")

    def wegzeilen(self, bastler):
        for w in system.wege():
            if bool(w.get("bastler")) != bastler:
                continue
            z = {"id": w["id"], "name": w["name"], "hilfe": w["hilfe"], "bild": w["bild"], "art": "info", "wert": ""}
            befehl = w.get("befehl") if w["da"] else w.get("einrichten")
            if w.get("oeffnen") and w["da"]:
                z.update(art="knopf", wert="Öffnen")
            elif befehl:
                z.update(art="knopf", wert="Befehl kopieren", hilfe=f"{z['hilfe']}\n{'Erst einrichten' if not w['da'] else 'Befehl' if w['id'] == 'alles' else 'Beispiel'}: {befehl}")
            yield z

    def l_software_wege(self, gib):
        gib([*self.wegzeilen(False), {"id": "anleitung", "name": "Die ganze Anleitung", "hilfe": f"Alle Wege für {system.name()}, mit Vor- und Nachteilen. Öffnet sich im Internet.",
                                      "art": "knopf", "wert": "Lesen", "bild": "text"}])

    def l_software_bastler(self, gib):
        gib(list(self.wegzeilen(True)))

    def l_software_funktionen(self, gib):
        """Was beim Einrichten dazukam. Abgewähltes bleibt sichtbar, damit klar ist, warum etwas nicht geht."""
        zeilen = [{"id": z["id"], "name": z["name"], "hilfe": {"da": z["wozu"] + ".", "rest": "Du hast es abgewählt. Die Pakete dafür sind noch auf dem Rechner."}.get(z["stand"], z["ohne"]), "art": "info",
                   "wert": {"da": "Ist da", "weg": "Abgewählt", "rest": "Abgewählt", "fehlt": "Fehlt"}[z["stand"]]} for z in system.funktionen()]
        gib([*zeilen, {"id": "aendern", "name": "Auswahl ändern", "hilfe": "Dafür braucht es ein Terminal. Der Befehl fragt noch einmal, was du haben möchtest.", "art": "knopf", "wert": "Befehl kopieren", "bild": "runterladen"},
             {"id": "handbuch", "name": "Handbuch zur Installation", "hilfe": "Jedes Paket, wozu es da ist und was ohne es fehlt. Öffnet sich im Internet.", "art": "knopf", "wert": "Lesen", "bild": "text"}])

    def t_software_funktionen(self, k, _v):
        if k == "handbuch":
            self.oeffne_adresse(system.HANDBUCH)
        elif k == "aendern":
            self.kopiere_befehl(system.AENDERN)

    def kopiere_befehl(self, befehl):
        self.kern.zwischenablage.setText(befehl)
        self.kern.selbstmeldung("Befehl kopiert", "Öffne ein Terminal mit Strg + Alt + T und füge ihn dort mit Strg + Umschalt + V ein.")

    def t_software_wege(self, k, _v):
        if k == "anleitung":
            self.oeffne_adresse(system.ANLEITUNG)
            return
        w = next((w for w in system.wege() if w["id"] == k), None)
        if not w:
            return
        if w.get("oeffnen") and w["da"]:
            self.oeffne_adresse(w["oeffnen"])
        elif befehl := w.get("befehl") if w["da"] else w.get("einrichten"):
            self.kopiere_befehl(befehl)

    t_software_bastler = t_software_wege

    def oeffne_adresse(self, adresse):
        try:
            Gio.AppInfo.launch_default_for_uri(adresse, None)
        except GLib.Error:
            self.kern.selbstmeldung("Kein Internetprogramm gefunden", adresse)

    # ------------------------------------------------------------ Zeit und Sprache
    ZEIT = ("org.freedesktop.timedate1", "/org/freedesktop/timedate1")

    def l_zeit(self, gib):
        def zonen(_c, aus, _f):
            alle = [z for z in aus.split() if "/" in z or z == "UTC"]

            def da(v, _f):
                v = v[0] if v else {}
                gib([v and {"id": "NTP", "name": "Uhr von selbst stellen", "hilfe": "Holt die genaue Zeit aus dem Internet.", "art": "schalter", "wert": bool(v.get("NTP")), "bild": "uhr", "aktiv": bool(v.get("CanNTP", True))},
                     v and not v.get("NTP") and {"id": "stellen", "name": "Uhr stellen", "hilfe": "Zum Beispiel: 2026-12-31 18:30", "art": "text", "wert": GLib.DateTime.new_now_local().format("%Y-%m-%d %H:%M")},
                     v and {"id": "zone", "name": "Zeitzone", "art": "wahl", "wert": v.get("Timezone", ""), "bild": "welt", "werte": [[z, z.replace("_", " ").replace("/", " / ")] for z in alle]},
                     v and {"id": "LocalRTC", "fein": True, "name": "Uhr mit Windows teilen", "hilfe": "Gegen eine falsche Uhr, wenn auf diesem Rechner auch Windows startet. Die eingebaute Uhr läuft dann in Ortszeit.", "art": "schalter", "wert": bool(v.get("LocalRTC"))}])
            self.dbus(*self.ZEIT, EIGEN, "GetAll", GLib.Variant("(s)", (self.ZEIT[0],)), da)
        self.b.los(["timedatectl", "list-timezones"], zonen)

    def t_zeit(self, k, v):
        if k == "NTP":
            self.aendere(*self.ZEIT, self.ZEIT[0], "SetNTP", GLib.Variant("(bb)", (bool(v), True)), "zeit", "Uhr")
        elif k == "LocalRTC":       # False: die Zeit stimmt schon, nur die eingebaute Uhr richtet sich danach
            self.aendere(*self.ZEIT, self.ZEIT[0], "SetLocalRTC", GLib.Variant("(bbb)", (bool(v), False, True)), "zeit", "Uhr")
        elif k == "zone":
            self.aendere(*self.ZEIT, self.ZEIT[0], "SetTimezone", GLib.Variant("(sb)", (v, True)), "zeit", "Zeitzone")
        elif m := re.fullmatch(r"\s*(\d{4})-(\d\d?)-(\d\d?)\s+(\d\d?):(\d\d)\s*", v or ""):
            t = GLib.DateTime.new_local(*[int(x) for x in m.groups()], 0)
            if t:
                self.aendere(*self.ZEIT, self.ZEIT[0], "SetTime", GLib.Variant("(xbb)", (t.to_unix() * 1000000, False, True)), "zeit", "Uhr")
        else:
            self.kern.selbstmeldung("Uhr stellen", "Bitte so schreiben: 2026-12-31 18:30")

    def l_sprache(self, gib):
        def da(_c, aus, _f):
            namen = {"de": "Deutsch", "en": "English", "fr": "Français", "es": "Español", "it": "Italiano", "nl": "Nederlands", "pl": "Polski", "tr": "Türkçe", "pt": "Português", "ru": "Русский", "uk": "Українська"}
            alle = sorted({z.replace("utf8", "UTF-8") for z in aus.split() if z.lower().endswith(("utf8", "utf-8")) and not z.startswith("C.")})
            eigene = [[s, namen.get(s, s)] for s in rastona.sprachen()]
            gib([len(eigene) > 1 and {"id": "rastona", "name": "Sprache von Rastona", "hilfe": "Rastona lädt sich dann kurz neu. Deine Fenster bleiben offen.", "art": "wahl", "bild": "blase",
                  "wert": self.r.gemerkt.get("rastona.sprache", ""), "werte": [["", "Wie die Programme"]] + eigene},
                 {"id": "sprache", "name": "Sprache der Programme", "hilfe": "Gilt in Rastona nach der nächsten Anmeldung.", "art": "wahl", "bild": "welt", "wert": self.r.gemerkt.get("sprache", ""),
                  "werte": [["", "Wie das System"]] + [[z, f"{namen.get(z[:2], z[:2])} ({z[3:5]})"] for z in alle]},
                 {"id": "formate", "fein": True, "name": "Datum, Zahlen und Papier", "hilfe": "Zum Beispiel Programme auf Englisch, aber Datum und Komma wie in Deutschland. Gilt nach der nächsten Anmeldung.", "art": "wahl", "wert": self.r.gemerkt.get("formate", ""),
                  "werte": [["", "Wie die Sprache"]] + [[z, f"{namen.get(z[:2], z[:2])} ({z[3:5]}): {beispiel(z)}"] for z in alle]}] + self.werkzeug("sprache"))
        self.b.los(["locale", "-a"], da)

    def t_sprache(self, k, v):
        if not self.werkzeug_oeffnen(k):
            k = {"formate": k, "rastona": "rastona.sprache"}.get(k, "sprache")
            self.r.gemerkt.pop(k, None)
            if v:
                self.r.gemerkt[k] = v
            self.kern.speichern.start()
            self.lade("sprache")
            if k == "rastona.sprache":
                self.kern.tue("neustart")

    # ------------------------------------------------------------ Konto
    KONTEN = ("org.freedesktop.Accounts", "/org/freedesktop/Accounts")

    @property
    def eigenes_konto(self):
        return self.KONTEN[0], f"/org/freedesktop/Accounts/User{os.getuid()}"

    def l_konto(self, gib):
        p = pwd.getpwuid(os.getuid())
        gib([{"id": "name", "name": "Name", "art": "text", "wert": p.pw_gecos.split(",")[0] or p.pw_name, "bild": "person", "hilfe": "Anmeldename: " + p.pw_name},
             {"id": "bild", "name": "Bild", "art": "knopf", "wert": "Bild wählen …", "symbol": self.kern.nutzerbild, "bild": "" if self.kern.nutzerbild else "bild"},
             {"id": "passwort", "name": "Passwort", "hilfe": "Öffnet ein Terminal. Beim Tippen ist nichts zu sehen, das gehört so.", "art": "knopf", "wert": "Ändern …", "bild": "schloss"}])

    def t_konto(self, k, v):
        if k == "name" and v.strip():
            self.aendere(*self.eigenes_konto, self.KONTEN[0] + ".User", "SetRealName", GLib.Variant("(s)", (v.strip()[:80],)), "konto", "Name")
        elif k == "bild":
            def da(code, aus, _f):
                if code == 0 and aus.strip():
                    self.aendere(*self.eigenes_konto, self.KONTEN[0] + ".User", "SetIconFile", GLib.Variant("(s)", (aus.strip(),)), "konto", "Bild")
            self.b.los(["zenity", "--file-selection", "--title=Bild wählen", "--file-filter=Bilder | *.png *.jpg *.jpeg"], da)
        elif k == "passwort":
            t = next((t for t in ("x-terminal-emulator", "gnome-terminal", "xterm") if shutil.which(t)), None)
            if t:
                self.b.los([t, "-e", "sh -c 'passwd; echo; echo Eingabe drücken zum Schließen; read x'"] if t != "gnome-terminal" else [t, "--", "sh", "-c", "passwd; echo; echo Eingabe drücken zum Schließen; read x"])

    def l_konto_alle(self, gib):
        gib([{"id": p.pw_name, "name": p.pw_gecos.split(",")[0] or p.pw_name, "hilfe": p.pw_name, "art": "info", "wert": "Du" if p.pw_uid == os.getuid() else "", "bild": "person"}
             for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(("nologin", "false"))] + self.werkzeug("konten")[:1])

    t_konto_alle = t_updates

    # ------------------------------------------------------------ Schutz und Hilfsprogramme
    def l_schutz(self, gib):
        ufw = lies_datei("/etc/ufw/ufw.conf")
        an = re.search(r"^ENABLED=yes", ufw, re.M) is not None
        auto = re.search(r'Unattended-Upgrade\s+"[1-9]', "".join(lies_datei(p) for p in sorted(Path("/etc/apt/apt.conf.d").glob("*")) if p.is_file())) if os.path.isdir("/etc/apt/apt.conf.d") else None

        def da(_c, aus, _f):
            gib([ufw and {"id": "ufw", "name": "Firewall", "hilfe": "Blockt Verbindungen, die von außen kommen.", "art": "info", "wert": "an" if an else "aus", "bild": "schild", "rot": not an},
                 {"id": "platte", "name": "Festplatte verschlüsselt", "hilfe": "Schützt deine Dateien, wenn der Rechner gestohlen wird.", "art": "info", "wert": aus.strip() or "unklar", "bild": "schloss"},
                 {"id": "geheim", "name": "Geheimfächer und Laufwerke", "hilfe": "Ordner, Sticks und Dateien mit einem Passwort schützen.", "art": "knopf", "wert": "Verschlüsseln", "bild": "schloss"},
                 auto is not None and {"id": "auto", "name": "Sicherheitsupdates von selbst", "art": "info", "wert": "an", "bild": "runterladen"}] + self.werkzeug("firewall"))
        self.b.los([*zuruf.rastona(), "verschluesseln", "--rechner"], da)

    def t_schutz(self, k, v):
        if k == "geheim":
            self.kern.starte_rastona("verschluesseln")
        else:
            self.t_updates(k, v)

    def l_hilfsprogramme(self, gib):
        h, aus = self.kern.hilfen, []
        if h.fehlt("vorleser"):
            aus.append({"id": "vorleser", "name": "Stimme und Vorleseprogramm", "bild": "lautsprecher", "hilfe": "Beides fehlt noch. Rastona holt es aus den Paketquellen von Linux."})
        else:
            aus.append({"id": "probe", "name": "Markierten Text vorlesen", "bild": "lautsprecher", "wert": "Probe hören",
                        "hilfe": "Text mit der Maus markieren, dann Win + Umschalt + H. Noch einmal drücken: aufhören."})
        if not h.fehlt("leseschrift"):
            aus.append({"id": "schrift", "name": "Schrift „OpenDyslexic“ benutzen", "bild": "text", "art": "schalter", "wert": self.r("schrift.art") == "OpenDyslexic",
                        "hilfe": "Buchstaben mit schwerem Fuß. Manchen hilft das bei Leseschwäche."})
        elif h.pakete("leseschrift"):
            aus.append({"id": "leseschrift", "name": "Schrift „OpenDyslexic“ holen", "bild": "text", "hilfe": "Buchstaben mit schwerem Fuß. Manchen hilft das bei Leseschwäche."})
        gib([{"art": "knopf", "wert": "Wird geholt …" if h.richtet == z["id"] else "Einrichten", "aktiv": not h.richtet, **z} for z in aus])

    def t_hilfsprogramme(self, k, v):
        if k == "probe":
            self.kern.hilfen.probe()
        elif k == "schrift":
            self.r.setze("schrift.art", "OpenDyslexic" if v else "")
            self.auffrischen("hilfsprogramme")
        else:
            self.kern.hilfen.richteEin(k)

    # ------------------------------------------------------------ Text in Bildern
    def l_bildtext(self, gib):
        s, w = bildtext.stand(), self.kern.bildtext
        if not self.r("bildtext.an"):
            gib([{"id": "stand", "name": "Ausgeschaltet", "hilfe": "Das Verzeichnis ist gelöscht.", "bild": "lupe", "art": "info", "wert": ""}])
            return
        if s and s["fehlt"]:
            gib([{"id": "stand", "name": "Ein Baustein fehlt noch", "hilfe": "„rastona pruefen“ im Terminal nennt den Befehl, der ihn holt.", "bild": "lupe", "art": "info", "wert": "", "rot": True}])
            return
        zahl = lambda n: f"{n:,}".replace(",", ".")      # noqa: E731
        warten = s["warten"] if s else 0
        lage = "Rastona liest gerade." if w.vorgang else "" if s and not warten else "Weiter geht es nach dem Spielen." if self.kern.spiel.an else "Weiter geht es am Ladekabel." if not w.darf() else "Gleich geht es los."
        gib([{"id": "stand", "name": "Schon gelesen", "bild": "lupe", "art": "info", "wert": zahl(s["gelesen"]) if s else "0",
              "hilfe": " ".join(t for t in (lage, f"Es fehlen noch {zahl(warten)}." if warten else "Alles ist gelesen." if s and not w.vorgang else "",
                                             f"Nicht lesbar: {zahl(s['unlesbar'] - warten)}." if s and s["unlesbar"] > warten else "") if t),
              "knoepfe": [] if w.gewollt and w.vorgang else [{"id": "jetzt", "name": "Jetzt lesen", "bild": "neustart"}]},
             s and {"id": "platz", "name": "So viel Platz braucht das", "bild": "platte", "art": "info", "wert": groesse(s["byte"])}])

    def t_bildtext(self, k, _v):
        if k.endswith("jetzt"):
            self.kern.bildtext.sofort()
            self.lade("bildtext")

    # ------------------------------------------------------------ Diktieren
    def l_diktat(self, gib):
        i = self.kern.ideen
        laedt = i.d["lage"] == "laedt"
        aus = self.kern.regelung.ohne_diktat        # dann steht hier nur noch, was sich löschen lässt
        modelle = [m for m in json.loads(i.diktatModelle) if m["da"] or not aus]

        def zeile(m):
            jetzt = m["id"] == i.d["modell"]
            stand = f"{i.d['prozent']} %" if laedt and jetzt else "Wird benutzt" if m["da"] and jetzt and not aus else "Geladen" if m["da"] else ""
            knopf = [] if laedt else [{"id": "weg", "name": "Löschen", "bild": "muell", "frage": f"{m['name']} löschen? Du kannst es jederzeit neu laden."}] if m["da"] \
                else [{"id": "laden", "name": f"{m['name']} laden ({m['mb']} MB)", "bild": "runterladen"}]
            return {"id": m["id"], "name": m["name"] + (" (empfohlen)" if m["empfohlen"] else ""), "hilfe": f"{m['text']} Beim Diktieren braucht es etwa {str(round(m['ram'] / 1000, 1)).replace('.', ',')} GB Arbeitsspeicher.",
                    "bild": "mikrofon", "art": "info", "wert": stand, "knoepfe": knopf}
        gib([zeile(m) for m in modelle] if modelle or aus else
            [{"id": "keine", "name": "Für diesen Rechner gibt es noch keine Spracherkennung.", "bild": "mikrofon", "art": "info", "wert": ""}])

    def t_diktat(self, k, _v):
        m, _, was = k.partition("/")
        if was == "laden":
            self.kern.ideen.diktatNimm(m)
            self.kern.ideen.diktatLaden()
        elif was == "weg":
            self.kern.ideen.diktat_loesche(m)

    # ------------------------------------------------------------ Über diesen Rechner
    def l_info_geraet(self, gib):
        prozessor = kopfzahl(lies_datei("/proc/cpuinfo"), r"^model name\s*:\s*(.*)$") or platform.machine()
        ram = int(kopfzahl(lies_datei("/proc/meminfo"), r"^MemTotal:\s*(\d+)") or 0) * 1024
        modell = " ".join(dict.fromkeys(lies_datei("/sys/class/dmi/id/" + n).strip() for n in ("sys_vendor", "product_name", "product_version"))).strip()

        def da(_c, aus, _f):
            karte = kopfzahl(aus, r"^\s*Device:\s*(.*?)(?: \(0x\w+\))?$") or kopfzahl(aus, r"^OpenGL renderer string:\s*(.*)$")
            zeilen = [{"id": "name", "name": "Name des Rechners", "hilfe": "So heißt er im Netz.", "art": "text", "wert": platform.node(), "bild": "laptop"},
                      modell and {"id": "modell", "name": "Gerät", "art": "info", "wert": modell},
                      {"id": "prozessor", "name": "Prozessor", "art": "info", "wert": re.sub(r"\((R|TM)\)", "", prozessor), "hilfe": f"{os.cpu_count()} Kerne"},
                      {"id": "ram", "name": "Arbeitsspeicher", "art": "info", "wert": groesse(ram)}, karte and {"id": "karte", "name": "Grafik", "art": "info", "wert": karte}]
            bios = " vom ".join(t for t in (lies_datei("/sys/class/dmi/id/" + n).strip() for n in ("bios_version", "bios_date")) if t)
            treiber = kopfzahl(aus, r"^OpenGL (?:core profile )?version string:\s*(.*)$")
            x = self.r.d.display.info
            zeilen += [bios and {"id": "bios", "fein": True, "name": "BIOS", "art": "info", "wert": bios},
                       {"id": "start", "fein": True, "name": "Startart", "art": "info", "wert": "UEFI" if os.path.isdir("/sys/firmware/efi") else "BIOS (ohne UEFI)"},
                       treiber and {"id": "treiber", "fein": True, "name": "Grafiktreiber", "art": "info", "wert": treiber},
                       {"id": "xserver", "fein": True, "name": "X-Server", "art": "info", "wert": f"{x.vendor} {xfassung(x.release_number)}"}]
            zeilen += [{"id": "warm:" + n, "fein": True, "name": "Temperatur " + n, "art": "info", "wert": f"{w} °C"} for n, w in temperaturen()]
            self.merke_info(zeilen)
            gib(zeilen)
        self.b.los(["glxinfo", "-B"], da)

    info = {}

    def merke_info(self, zeilen):
        self.info = {**self.info, **{z["name"]: z["wert"] for z in zeilen if z and z["id"] not in ("name", "kopieren")}}

    def t_info_geraet(self, _k, v):
        name = re.sub(r"[^A-Za-z0-9-]+", "-", v.strip()).strip("-")[:63]
        if name:
            self.aendere("org.freedesktop.hostname1", "/org/freedesktop/hostname1", "org.freedesktop.hostname1", "SetStaticHostname", GLib.Variant("(sb)", (name, True)), "info.geraet", "Name")

    def l_info_system(self, gib):
        os_ = lies_datei("/etc/os-release")
        fassung = next((f.strip() for f in (lies_datei(Path(__file__).parent.parent / "paket/fassung"), lies_datei(Path(__file__).parent / "fassung")) if f.strip()), "?")
        sek = float((lies_datei("/proc/uptime") or "0").split()[0])
        zeilen = [{"id": "os", "name": "System", "art": "info", "wert": kopfzahl(os_, r'^PRETTY_NAME="?(.*?)"?$'), "bild": "info"},
                  {"id": "kern", "fein": True, "name": "Kernel", "art": "info", "wert": platform.release()}, {"id": "rastona", "name": "Rastona", "art": "info", "wert": fassung},
                  {"id": "seit", "name": "Läuft seit", "art": "info", "wert": dauer(sek)}]
        self.merke_info(zeilen)
        gib(zeilen + [{"id": "kopieren", "name": "Für eine Frage im Forum", "hilfe": "Kopiert diese Angaben ohne den Namen des Rechners.", "art": "knopf", "wert": "Kopieren", "bild": "stapel"}])

    def t_info_system(self, _k, _v):
        self.kern.zwischenablage.setText("\n".join(f"{n}: {w}" for n, w in self.info.items()))
        self.kern.selbstmeldung("Kopiert", "Einfügen mit Strg+V.")
