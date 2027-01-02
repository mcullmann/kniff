"""Systemeinstellungen: Welche es gibt, steht in daten/system.json; hier werden sie geprüft, gemerkt und angewendet. Als „R“ in QML.

Gemerkt wird nur, was von der Vorgabe abweicht. Eingabegeräte bleiben unberührt, solange niemand etwas ändert.
"""
import ctypes
import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from Xlib import display as xdisplay
from Xlib.ext import screensaver, xinput

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import arbeitsplatz, design, diktat, fenster, hausmeister, schirme, setups, skins, sperre, suchen, system, tasten  # noqa: E402
from .programme import einfach, enthaelt  # noqa: E402

KATALOG = json.loads((Path(__file__).resolve().parent / "daten/system.json").read_text("utf-8"))
SKINOPTIONEN = {o["id"]: o for g in json.loads((Path(__file__).resolve().parent / "daten/optionen.json").read_text("utf-8")) for o in g["optionen"]}
AUSWAERTS = {k for s in KATALOG for t in s["teile"] for k in t.get("skinoptionen", [])}      # Skin-Optionen, die auf einer anderen Seite stehen
OPTIONEN = {o["id"]: o for s in KATALOG for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o}
MINUTEN = [[1, "1 Minute"]] + [[m, f"{m} Minuten"] for m in (2, 3, 5, 10, 15, 20, 30, 45)] + [[60, "1 Stunde"], [120, "2 Stunden"], [0, "Nie"]]
UHRZEITEN = [[f"{h:02}:{m:02}", f"{h}:{m:02} Uhr"] for h in range(24) for m in (0, 30)]
LOGIN = ("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager")
HEMMXML = """<node><interface name="org.freedesktop.ScreenSaver">
<method name="Inhibit"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="u" direction="out"/></method>
<method name="UnInhibit"><arg type="u" direction="in"/></method>
<method name="SimulateUserActivity"/><method name="Lock"/><method name="GetActive"><arg type="b" direction="out"/></method>
</interface></node>"""


def designs(art, pruefe):
    """Installierte Designs: Name -> vorhanden."""
    aus = set()
    for o in (Path.home() / f".{art}", Path.home() / f".local/share/{art}", Path("/usr/share") / art, Path("/usr/local/share") / art):
        try:
            aus |= {p.name for p in o.iterdir() if (p / pruefe).exists()}
        except OSError:
            pass
    return sorted(aus - {"default", "hicolor"}, key=str.casefold)


def ist_symboldesign(name):
    for o in (Path.home() / ".icons", Path.home() / ".local/share/icons", Path("/usr/share/icons")):
        try:
            t = (o / name / "index.theme").read_text("utf-8", "replace")
            return re.search(r"^Directories=.", t, re.M) is not None and not re.search(r"^Hidden=true", t, re.M)
        except OSError:
            pass
    return False


def listen(art):
    """Auswahlen, die davon abhängen, was installiert ist."""
    if art == "spielskins":
        return [["", "Bleibt, wie er ist"], *listen("skins")]
    if art == "zeiger":
        return [["", "Wie das System"]] + [[n, n] for n in designs("icons", "cursors")]
    if art == "skins":
        return [[s["id"], f"{s['name']} ({'dunkel' if s['dunkel'] else 'hell'})"] for s in skins.alle_skins()]
    if art == "programmdesigns":
        return [["", "Passend zum Skin"]] + [[n, n] for n in designs("themes", "gtk-3.0")]
    if art == "symboldesigns":
        return [["", "Passend zum Skin"]] + [[n, n] for n in designs("icons", "index.theme") if ist_symboldesign(n)]
    if art == "setups":
        return [["", "Mit leerem Schreibtisch"], ["weiter", "Mit allem, was zuletzt offen war"]] + [[s["id"], f"Mit dem Setup „{s['name']}“"] for s in setups.liste()]
    if art == "terminalstart":
        return [["eins", "Ein Terminal"], ["zwei", "Halbiert"], ["vier", "Geviertelt"]] + [[p["id"], f"Arbeitsplatz: {p['name']}"] for p in arbeitsplatz.liste()]
    if art in ("schriften", "festschriften"):
        try:
            aus = subprocess.run(["fc-list", ":spacing=100" if art == "festschriften" else ":", "family"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired):
            aus = ""
        return [["", "Automatisch"]] + [[n, n] for n in sorted({z.split(",")[0].strip() for z in aus.splitlines() if z.strip()}, key=str.casefold)]
    return []


def pruefe(k, v):
    """Gibt den Wert im richtigen Typ zurück oder meldet einen ValueError."""
    o = OPTIONEN.get(k)
    if o is None:
        raise ValueError(f"Diese Einstellung gibt es nicht: {k}")
    art = o["art"]
    if art == "schalter" and isinstance(v, bool):
        return v
    if art == "regler" and isinstance(v, (int, float)) and not isinstance(v, bool) and o["von"] <= v <= o["bis"]:
        return round(v)
    if art == "zeit" and isinstance(v, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
        return v
    if art == "farbe" and isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v
    if art == "text" and isinstance(v, str) and len(v) < 500 and v.isprintable():
        return v
    if art == "aktion":
        return tasten.pruefe_aktion(v)
    if art in ("wahl", "minuten") and not isinstance(v, bool):
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if isinstance(o.get("werte"), str):     # was installiert ist, kann sich ändern; hier zählt nur die Form
            if isinstance(v, str) and len(v) < 120 and v.isprintable() and not set(v) & set('"\\/<>'):
                return v
        elif v in [w for w, _ in (MINUTEN if art == "minuten" else o["werte"])]:
            return v
    raise ValueError(f"{o['name']}: {v} passt nicht")


def aus_text(k, v):
    """Wert aus dem Terminal: „an“, „aus“ und Zahlen in den passenden Typ."""
    art = OPTIONEN.get(k, {}).get("art")
    if art == "schalter":
        v = {"an": True, "ja": True, "aus": False, "nein": False}.get(v.lower(), v)
    elif art in ("regler", "minuten") or art == "wahl" and isinstance(OPTIONEN[k]["vor"], int):
        try:
            v = int(v)
        except ValueError:
            pass
    return pruefe(k, v)


def vorgaben(skin, gemerkt):
    """Was gilt, solange niemand selbst etwas wählt: die Vorgabe von Rastona oder die des Skins."""
    return {k: o["vor"] for k, o in OPTIONEN.items()} | gueltige(skins.mitgebracht(skin, gemerkt))


def gueltige(gemerkt):
    aus = {}
    for k, v in gemerkt.items():
        if k in OPTIONEN:
            try:
                aus[k] = pruefe(k, v)
            except ValueError as f:
                print("rastona:", f)
    return aus


# ---------------------------------------------------------------- Maus und Touchpad
def zeigerbefehle(nr, eigenschaften, werte, eigene):
    """Aufrufe von xinput für ein Gerät. eigene: nur diese Einstellungen hat jemand geändert."""
    def hat(name):
        m = re.search(rf"libinput {re.escape(name)} \(\d+\):\s*(.*)", eigenschaften)
        return m[1].split(",") if m else None
    pad = hat("Tapping Enabled") is not None
    a = "pad." if pad else "maus."
    b = []

    def setze(k, name, wert):
        ist = hat(name)
        if a + k in eigene and ist is not None:
            w = wert(werte[a + k], len(ist))
            b.append(["xinput", "set-prop", str(nr), "libinput " + name, *(w if isinstance(w, list) else [w])])

    def ja(v, _n):
        return "1" if v else "0"
    setze("tempo", "Accel Speed", lambda v, _n: f"{v / 100:.2f}")
    setze("natuerlich", "Natural Scrolling Enabled", ja)
    if pad:
        setze("tippen", "Tapping Enabled", ja)
        setze("ziehen", "Tapping Drag Enabled", ja)
        setze("halten", "Tapping Drag Lock Enabled", ja)
        setze("quer", "Horizontal Scroll Enabled", ja)
        setze("weg", "Scrolling Pixel Distance", lambda v, _n: str(v))
        setze("finger", "Tapping Button Mapping Enabled", lambda v, _n: ["1", "0"] if v == "lrm" else ["0", "1"])
        setze("schreiben", "Disable While Typing Enabled", ja)
        setze("rollen", "Scroll Method Enabled", lambda v, _n: {"zwei": ["1", "0", "0"], "rand": ["0", "1", "0"], "aus": ["0", "0", "0"]}[v])
        setze("klick", "Click Method Enabled", lambda v, _n: ["1", "0"] if v == "ecke" else ["0", "1"])
        if {"pad.an", "pad.bei_maus"} & set(eigene) and hat("Send Events Mode Enabled") is not None:
            b.append(["xinput", "set-prop", str(nr), "libinput Send Events Mode Enabled", "0" if werte["pad.an"] else "1",
                      "1" if werte["pad.an"] and werte["pad.bei_maus"] else "0"])
    else:
        setze("links", "Left Handed Enabled", ja)
        setze("mitte", "Middle Emulation Enabled", ja)
        setze("fein", "High Resolution Wheel Scrolling Enabled", ja)
        setze("rollknopf", "Scroll Method Enabled", lambda v, _n: ["0", "0", "1" if v else "0"])
        setze("rollknopf", "Button Scrolling Button", lambda v, _n: v or "0")
        setze("profil", "Accel Profile Enabled", lambda v, n: (["1", "0"] if v else ["0", "1"]) + ["0"] * (n - 2))
    return b


# ---------------------------------------------------------------- Tastatur
def umbau_erlaubt(o):
    """Ist das eine Option von XKB, die Rastona setzt? „grab:…“ nie: Damit löst ein Tastendruck Tastatur und Maus vom Sperrbild."""
    return isinstance(o, str) and re.fullmatch(r"(?!grab:)[\w-]+:[\w-]+", o, re.IGNORECASE) is not None


def tastaturbefehle(werte, eigene, belegung, mehr=None):
    """belegung: "de,us(intl)" oder leer für die des Systems. mehr: weitere Optionen von XKB; None, solange niemand welche gewählt hat."""
    b = []
    teile = [re.fullmatch(r"([\w-]+)(?:\(([\w-]+)\))?", t.strip()) for t in belegung.split(",") if t.strip()]
    teile = [t for t in teile if t][:4]
    if teile:
        b.append(["setxkbmap", "-layout", ",".join(t[1] for t in teile), "-variant", ",".join(t[2] or "" for t in teile)])
    if teile or {"tastatur.wechsel", "tastatur.feststell", "tastatur.compose"} & set(eigene) or mehr is not None:
        o = ["setxkbmap", "-option", ""]
        for k in ("wechsel", "feststell", "compose"):
            v = werte["tastatur." + k]
            if v and (k != "wechsel" or len(teile) > 1):
                o += ["-option", v]
        for m in mehr or []:
            if umbau_erlaubt(m):
                o += ["-option", m]
        b.append(o)
    # setxkbmap stellt die Wiederholung zurück, deshalb danach
    if b or {"tastatur.verzug", "tastatur.wdh"} & set(eigene):
        b.append(["xset", "r", "rate", str(werte["tastatur.verzug"]), str(werte["tastatur.wdh"])])
    return b


def xkb(steuerung=None, num=False):
    """Bedienhilfen und Ziffernblock; dafür gibt es kein Programm, das überall installiert ist."""
    try:
        x = ctypes.CDLL("libX11.so.6")
        x.XOpenDisplay.restype = ctypes.c_void_p
        d = x.XOpenDisplay(None)
        if not d:
            return
        d = ctypes.c_void_p(d)
        a = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int(1), ctypes.c_int(0)
        if x.XkbQueryExtension(d, *[ctypes.byref(i) for i in a]):
            for maske, an in (steuerung or {}).items():
                x.XkbChangeEnabledControls(d, 0x100, ctypes.c_uint(maske), ctypes.c_uint(maske if an else 0))
            if num:
                x.XkbLockModifiers(d, 0x100, 16, 16)
        x.XCloseDisplay(d)
    except (OSError, AttributeError) as e:
        print("rastona: Tastaturhilfen:", e)


BEDIENHILFEN = {"hilfe.langsam": 1 << 1, "hilfe.prellen": 1 << 2, "hilfe.einrasten": 1 << 3, "hilfe.maustasten": 3 << 4}


def strombefehle(aus, sperre, gehemmt):
    """Minuten bis Bildschirm aus und bis zum Sperren; 0 heißt nie."""
    if gehemmt:
        return [["xset", "s", "off"], ["xset", "-dpms"]]
    b = [["xset", "s", str(sperre * 60), "5"] if sperre else ["xset", "s", "off"]]
    if not aus:
        return b + [["xset", "-dpms"]]
    s = str(aus * 60 + (30 if aus == sperre else 0))    # erst das Sperrbild, dann dunkel
    return b + [["xset", "+dpms"], ["xset", "dpms", s, s, s]]


class Regelung(QObject):
    werteGeaendert = pyqtSignal()
    gehezu = pyqtSignal(str, str)

    def __init__(self, kern):
        super().__init__(kern)
        self.kern = kern
        self.abgewaehlt = system.abgewaehlt()
        self.gemerkt = kern.e["system"]
        self.lies()
        self.offen, self.angefasst = set(), set()
        self.haus = hausmeister.Hausmeister(kern, self)
        self.uhr = QTimer(self, singleShot=True, interval=120)
        self.uhr.timeout.connect(self.trage_auf)
        self.d = xdisplay.Display()
        self.d.set_error_handler(lambda *a: None)
        self.kann_leerlauf = self.d.has_extension("MIT-SCREEN-SAVER")
        self.hemmer, self.hemmnummer = {}, 0
        self.fds = {}
        self.akkubetrieb = False
        self.geschlafen = False
        self.schlafuhr = QTimer(self, interval=20000)
        self.schlafuhr.timeout.connect(self.leerlauf)
        self.bilduhr = QTimer(self)
        self.bilduhr.timeout.connect(self.naechstes_bild)
        self.geraeteuhr = QTimer(self, singleShot=True, interval=700)
        self.geraeteuhr.timeout.connect(lambda: (self.eingabe(), self.tastatur()))
        try:
            self.d.screen().root.xinput_select_events([(xinput.AllDevices, xinput.HierarchyChangedMask)])
            self.d.flush()
            self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
            self.horcher.activated.connect(self.neues_geraet)
        except Exception as e:
            print("rastona: neue Mäuse erkennt Rastona hier erst nach der Anmeldung:", e)

    # ------------------------------------------------------------ Werte
    def lies(self):
        self.gemerkt = self.kern.e["system"]
        self.eigene = gueltige(self.gemerkt)
        self.vorgaben_ = vorgaben(self.kern.skin_mit(self.kern.e["skin"]), self.gemerkt)
        self.alle = self.vorgaben_ | self.eigene
        self.kern.system_.tonmax = 150 if self.alle["ton.ueber"] else 100
        self.kern.system_.grenzen = (self.alle["strom.warnung"], 5)
        x = self.kern.x
        x.flaechen, x.andocken = self.alle["fenster.flaechen"], self.alle["fenster.andocken"]
        x.mit_platzwahl = self.alle["fenster.platzwahl"]
        fenster.MASSE["teilung"] = self.alle["fenster.teilung"]
        knoepfe = {k: self.alle[f"maus.taste{k}"] for k in (8, 9) if self.alle[f"maus.taste{k}"]}
        if knoepfe != x.knoepfe:
            x.belege_knoepfe(knoepfe)

    def skin_gewechselt(self):
        """Ein anderer Skin bringt vielleicht andere Fensterknöpfe oder eine andere Rollrichtung mit."""
        if vorgaben(self.kern.skin_mit(self.kern.e["skin"]), self.gemerkt) != self.vorgaben_:
            self.neu_lesen()

    def neu_lesen(self):
        """Die Datei wurde von außen geändert, etwa mit `rastona einstellen`."""
        self.angelegt = self.kern.x.angelegte()
        self.uebernimm()

    def uebernimm(self):
        vorher = self.alle
        self.lies()
        anders = {k for k in self.alle if self.alle[k] != vorher[k]}
        self.werteGeaendert.emit()
        self.angefasst |= anders
        self.offen |= {k.split(".")[0] for k in anders}
        self.uhr.start()

    def __call__(self, k):
        return self.alle[k]

    @pyqtProperty("QVariant", notify=werteGeaendert)
    def werte(self):
        return self.alle

    @pyqtProperty("QVariant", notify=werteGeaendert)
    def vorgaben(self):
        return self.vorgaben_

    @property
    def ohne_diktat(self):
        """Beim Einrichten abgewählt oder in diesem Konto ausgeschaltet: Dann fehlt es überall, als gäbe es das Diktieren nicht."""
        return "diktat" in self.abgewaehlt or not self.alle["diktat.an"]

    def katalog(self):
        """Der Katalog ohne die Seiten, deren Funktion beim Einrichten abgewählt wurde."""
        if "diktat" not in self.abgewaehlt:
            return KATALOG
        weg = ("sprache",)
        geladen = any(diktat.bereit(m["id"]) for m in diktat.modelle())      # dann bleibt die Liste, damit sich der Platz zurückholen lässt
        return [{**s, "teile": [t for t in s["teile"] if "liste" in t]} if s["id"] == "diktat" else s for s in KATALOG if s["id"] not in weg and (s["id"] != "diktat" or geladen)]

    @pyqtProperty("QVariant", constant=True)
    def geraete(self):
        """Was dieser Rechner hat: Akku, Deckel, Touchpad (Merkmal „nur“ in system.json)."""
        return hausmeister.geraete()

    @pyqtProperty(str, constant=True)
    def seiten(self):
        """Der Katalog mit ausgefüllten Auswahlen, als JSON.

        Qt 6.12 (anders als 6.9) fragt bei Listen aus Python für jeden gelesenen Eintrag wieder nach dem Ganzen;
        damit stand die Oberfläche beim Öffnen der Einstellungen über zehn Sekunden still.
        """
        aus = json.loads(json.dumps(self.katalog()))
        for s in aus:
            for t in s["teile"]:
                for i, o in enumerate(t.get("optionen", [])):
                    if "wie" in o:
                        o = t["optionen"][i] = json.loads(json.dumps(OPTIONEN[o["wie"]] | {k: v for k, v in o.items() if k not in ("id", "wie")}))
                    w = MINUTEN if o["art"] == "minuten" else UHRZEITEN if o["art"] == "zeit" else o.get("werte")
                    if w is not None:
                        o["art"] = "wahl"
                        o["werte"] = listen(w) if isinstance(w, str) else w
        return json.dumps(aus)

    @pyqtSlot(str, "QVariant")
    def setze(self, k, v):
        try:
            v = pruefe(k, v)
        except ValueError as f:
            print("rastona:", f)
            return
        if self.alle[k] == v:
            return
        if k == "fenster.teilung" and k not in self.angefasst:
            self.angelegt = self.kern.x.angelegte()     # was jetzt auf einem Platz liegt, rückt gleich nach
        if v == self.vorgaben_[k]:
            self.gemerkt.pop(k, None)
        else:
            self.gemerkt[k] = v
        if k == "sprache.an" and v:
            self.gemerkt.pop("diktat.an", None)     # ohne Diktieren gibt es keine Spracherkennung
        self.kern.speichern.start()
        self.uebernimm()

    @pyqtSlot(str)
    def zuruecksetzen(self, k):
        self.setze(k, self.vorgaben_[k])

    @pyqtSlot(str, result=bool)
    def eigen(self, k):
        return k in self.eigene

    def worte(self):
        """Alle Texte, in denen die Suche nachsieht; daraus lernt sie, Tippfehler zu erkennen."""
        for s in self.katalog():
            yield f"{s['name']} {s['text']} {s['worte']}"
            for t in s["teile"]:
                yield t.get("titel") or ""
                yield from (SKINOPTIONEN[k]["name"] for k in t.get("skinoptionen", []))
                for o in t.get("optionen", []):
                    o = OPTIONEN[o.get("wie", o["id"])]
                    yield f"{o['name']} {o.get('worte', '')}"

    @pyqtSlot(str, result="QVariant")
    def suche(self, text):
        """Einstellungen, in deren Namen, Erklärung oder Stichworten alle Wörter vorkommen."""
        worte = einfach(text).split()
        if not worte:
            return []
        treffer = self.finde(worte)
        if not treffer:     # vertippt? Dann zählt, was fast so geschrieben ist
            neu = suchen.berichtigt(text, suchen.wortschatz(*self.worte()))
            treffer = self.finde(neu.split()) if neu else []
        # Bei gleichem Rang steht die Seite vor ihren Teilen. Heißen ein Abschnitt und eine Einstellung einer Seite gleich, genügt ein Treffer.
        aus, gesehen = [], {}
        for _, _, _, t in sorted(treffer, key=lambda t: t[:3]):
            k = (t["seite"], t["name"])
            if k in gesehen:
                gesehen[k]["option"] = gesehen[k]["option"] or t["option"]
                continue
            gesehen[k] = t
            aus.append(t)
        return aus[:40]

    def finde(self, worte):
        treffer = []
        for s in self.katalog():
            eintraege = [(s["name"], s["text"], s["worte"], "", "", 0)]
            for t in s["teile"]:
                if t.get("titel") and t["titel"] != s["name"]:
                    eintraege.append((t["titel"], s["name"], "", "", "", 1))
                for o in t.get("optionen", []):
                    o = OPTIONEN[o.get("wie", o["id"])]
                    eintraege.append((o["name"], s["name"], o.get("worte", ""), o.get("hilfe", ""), o["id"], 1))
                for k in t.get("skinoptionen", []):
                    eintraege.append((SKINOPTIONEN[k]["name"], s["name"], SKINOPTIONEN[k].get("worte", ""), SKINOPTIONEN[k].get("hilfe", ""), "skin:" + k, 0))      # steht hier, weil viele es suchen: vor Gleichrangigem
            if s["id"] == "aussehen":
                eintraege += [(o["name"], s["name"], "", o.get("hilfe", ""), "", 1) for k, o in SKINOPTIONEN.items() if k not in AUSWAERTS]
            for name, zusatz, mehr, hilfe, k, tief in eintraege:
                n, alles = einfach(name), einfach(f"{name} {zusatz} {mehr}")
                if all(enthaelt(f"{alles} {einfach(hilfe)}", w) for w in worte):
                    # Was nur in der Erklärung steht, ist selten gemeint und kommt zuletzt.
                    rang = 0 if n.startswith(worte[0]) else 1 if all(w in n for w in worte) else 4 if not all(enthaelt(alles, w) for w in worte) else 2 if tief == 0 else 3
                    treffer.append((rang, tief, len(treffer), {"seite": s["id"], "option": k, "name": name, "text": zusatz, "bild": s["bild"]}))
        return treffer

    # ------------------------------------------------------------ Anwenden
    def start(self):
        """Nach der Anmeldung: alles herstellen, was von der Vorgabe abweicht."""
        self.eingabe(self.kern.spiel.liegengeblieben())
        self.tastatur()
        self.hilfen()
        self.energie()
        self.haus.start()
        self.bildwechsel()
        if self.alle["tastatur.num"]:
            xkb(num=True)
        if any(k.startswith("proxy.") for k in self.eigene):
            self.proxy()
        info = Gio.DBusNodeInfo.new_for_xml(HEMMXML).interfaces[0]
        for p in ("/org/freedesktop/ScreenSaver", "/ScreenSaver"):
            self.kern.bus.register_object(p, info, self.hemmruf, None, None)
        Gio.bus_own_name_on_connection(self.kern.bus, "org.freedesktop.ScreenSaver", Gio.BusNameOwnerFlags.NONE, None, None)
        self.kern.bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, None, 0, self.hemmer_weg)
        self.bus = self.kern.system_.dbus
        if self.bus:
            self.bus.signal_subscribe("org.freedesktop.UPower", "org.freedesktop.DBus.Properties", "PropertiesChanged", "/org/freedesktop/UPower", None, 0,
                                      lambda _b, _w, _p, _s, _n, v: self.strom_meldet(v.unpack()[1]))
            self.bus.call("org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.DBus.Properties", "GetAll",
                          GLib.Variant("(s)", ("org.freedesktop.UPower",)), None, 0, 5000, None, self.strom_gelesen)
            self.halte()

    bus = None
    gelesen = False     # der Stand beim Anmelden ist noch kein Ereignis
    angelegt = ()

    def trage_auf(self):
        gruppen, self.offen = self.offen, set()
        if gruppen & {"maus", "pad"}:
            self.eingabe(self.angefasst)
        if "fenster.flaechen" in self.angefasst:
            self.kern.x.melde(self.kern.x.wurzel, "_NET_NUMBER_OF_DESKTOPS", [self.alle["fenster.flaechen"]])
        if "hilfe.kontrast" in self.angefasst:
            self.kern.zeige_skin(False)
        if "schrift.art" in self.angefasst:
            self.kern.schrift = design.schriftart()
        if gruppen & {"schrift", "design", "fenster", "flaeche", "maus", "bild"} or self.angefasst & {"hilfe.kontrast", "hilfe.farben"}:
            design.waehle(skins.bedienung(self.kern.e, self.kern.skins), self.kern.e["regeln"])
            self.kern.trage_auf()
        if self.angefasst & {"maus.groesse", "maus.bild"}:
            self.zeiger()
        if self.angefasst & {"maus.schuetteln", "maus.schuettelsinn", "maus.schuettelgross"}:
            self.kern.zappel.richte_ein()
        if "schirm.kante" in self.angefasst:
            self.kern.schirmwechsel.richte_maus()
        if "tastatur" in gruppen:
            self.tastatur(self.angefasst)
            if "tastatur.num" in self.angefasst and self.alle["tastatur.num"]:
                xkb(num=True)
        if "hilfe" in gruppen:
            self.hilfen(self.angefasst)
            self.kern.hilfen.stelle(set(self.angefasst))
        if gruppen & {"strom", "sperre"}:
            self.energie()
            self.halte()
        if "nacht" in gruppen or "hilfe.farben" in self.angefasst:
            self.kern.anzeige.farben()
        if "hilfe.farben" in self.angefasst and design.farbfilter(self.alle["hilfe.farben"]) and (os.environ.get("RASTONA_PICOM", "glx") != "glx" or design.picom_fassung() < 10):
            self.kern.selbstmeldung("Farben ändern", "Das geht nur mit picom ab Fassung 10 und einer Grafikkarte, die OpenGL kann. Hier wirkt nur „Umkehren“.")
        self.haus.geaendert(self.angefasst)
        if "fenster.teilung" in self.angefasst:
            self.kern.x.ordne_neu(self.angelegt)
        if "ecke" in gruppen:
            self.kern.werk.richte_ecken()
        if "grund" in gruppen:
            self.bildwechsel()
            self.kern.richte_ein()
        if "proxy" in gruppen:
            self.proxy()
        self.angefasst = set()

    def fuehre_aus(self, liste):
        """Nacheinander, weil manche Befehle die Wirkung früherer aufheben."""
        if liste:
            self.kern.befehle.los(liste[0], lambda *_: self.fuehre_aus(liste[1:]))

    def eingabe(self, dazu=()):
        eigene = {k for k in self.alle if k in self.eigene or self.alle[k] != OPTIONEN[k]["vor"]} | set(dazu) | set(self.kern.spiel.zeiger)
        if not any(k.startswith(("maus.", "pad.")) for k in eigene):
            return

        def geraete(_c, aus, _f):
            for nr in aus.split():
                self.kern.befehle.los(["xinput", "list-props", nr],
                                      lambda c, t, _e, nr=nr: c == 0 and "XTEST" not in t and self.fuehre_aus(zeigerbefehle(nr, t, self.alle | self.kern.spiel.zeiger, eigene)))
        self.kern.befehle.los(["xinput", "list", "--id-only"], geraete)

    def neues_geraet(self):
        while self.d.pending_events():
            self.d.next_event()
        self.geraeteuhr.start()

    def zeiger(self):
        self.kern.befehle.los(["xrdb", "-merge"], lambda *_: self.kern.befehle.los(["xsetroot", "-cursor_name", "left_ptr"]),
                              f"Xcursor.size: {self.alle['maus.groesse'] * self.kern.faktor}\n" + (f"Xcursor.theme: {self.alle['maus.bild']}\n" if self.alle["maus.bild"] else ""))

    @property
    def belegung(self):
        b = self.gemerkt.get("tastatur.belegung", "")
        return b if isinstance(b, str) else ""

    def tastatur(self, dazu=()):
        self.fuehre_aus(tastaturbefehle(self.alle, set(self.eigene) | set(dazu), self.belegung, self.gemerkt.get("tastatur.mehr")))

    def hilfen(self, dazu=()):
        s = {m: self.alle[k] for k, m in BEDIENHILFEN.items() if k in self.eigene or k in dazu}
        if s:
            xkb(s)

    def proxy(self):
        if "rastona" not in os.environ.get("DCONF_PROFILE", "") or not shutil.which("gsettings"):
            return
        w = self.alle
        rechner, _, tor = w["proxy.rechner"].rpartition(":")
        if not tor.isdigit() or not 0 < int(tor) < 65536:
            rechner, tor = w["proxy.rechner"], "8080"
        b = [["org.gnome.system.proxy", "mode", w["proxy.art"]], ["org.gnome.system.proxy", "autoconfig-url", w["proxy.url"]],
             ["org.gnome.system.proxy", "ignore-hosts", str([h.strip() for h in w["proxy.ohne"].split(",") if h.strip()] or "@as []")]]
        for art in ("http", "https"):
            b += [["org.gnome.system.proxy." + art, "host", rechner], ["org.gnome.system.proxy." + art, "port", tor]]
        self.fuehre_aus([["gsettings", "set", *z] for z in b])

    # ------------------------------------------------------------ Bildschirm aus, schlafen, Deckel
    def energie(self):
        art = "akku" if self.akkubetrieb else "netz"
        self.stelle_strom(strombefehle(self.alle["strom.aus_" + art], 0 if self.kern.hilfen.ohne_sperre() else self.alle["sperre.nach"], self.gehemmt()))
        (self.schlafuhr.start if self.alle["strom.schlaf_" + art] and self.kann_leerlauf else self.schlafuhr.stop)()

    stromliste = None       # was gerade eingestellt wird
    stromdanach = None      # was danach gelten soll

    def stelle_strom(self, liste):
        """Eine Reihe nach der anderen. Springt ein Video weiter, meldet es sich ab und gleich wieder an; liefen beide Reihen
        nebeneinander, bliebe manchmal die erste stehen und der Bildschirm ginge mitten im Film aus."""
        if self.stromliste is not None:
            self.stromdanach = liste
            return
        self.stromliste = liste

        def weiter(rest):
            if rest:
                self.kern.befehle.los(rest[0], lambda *_: weiter(rest[1:]))
                return
            self.stromliste, danach, self.stromdanach = None, self.stromdanach, None
            if danach is not None and danach != liste:
                self.stelle_strom(danach)
        weiter(liste)

    def gehemmt(self):
        """Soll der Bildschirm an und der Rechner wach bleiben? Auf einem Startmedium immer: Ein dunkler Bildschirm mitten in der Installation sieht aus, als sei sie gescheitert."""
        return sperre.startmedium() or self.kern.spiel.wach or self.alle["strom.wach"] and bool(self.hemmer)

    def leerlauf(self):
        """Schläft nach der eingestellten Zeit ohne Eingabe, außer ein Programm bittet darum, wach zu bleiben."""
        frist = self.alle["strom.schlaf_" + ("akku" if self.akkubetrieb else "netz")] * 60000
        ruht = screensaver.query_info(self.d.screen().root).idle
        if not frist or ruht < frist:
            self.geschlafen = False
            return
        if self.geschlafen or self.gehemmt():
            return

        def da(b, r):
            try:
                gesperrt = b.call_finish(r).unpack()[0]
            except GLib.Error:
                gesperrt = ""
            if not self.geschlafen and not {"idle", "sleep"} & set(gesperrt.split(":")):
                self.geschlafen = True      # erst nach der nächsten Eingabe wieder
                self.kern.strom("schlaf")
        if self.bus:
            self.bus.call(LOGIN[0], LOGIN[1], "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (LOGIN[2], "BlockInhibited")), None, 0, 3000, None, da)

    def hemmruf(self, _b, wer, _p, _s, was, werte, antwort):
        if was == "Inhibit":
            self.hemmnummer += 1
            self.hemmer[self.hemmnummer] = wer
            antwort.return_value(GLib.Variant("(u)", (self.hemmnummer,)))
            self.energie()
        elif was == "UnInhibit":
            self.hemmer.pop(werte.unpack()[0], None)
            antwort.return_value(None)
            self.energie()
        elif was == "GetActive":
            antwort.return_value(GLib.Variant("(b)", (self.kern.gesperrt,)))
        else:
            antwort.return_value(None)
            if was == "Lock":
                self.kern.sperre()
            else:
                self.kern.befehle.los(["xset", "s", "reset"])

    def hemmer_weg(self, _b, _w, _p, _s, _n, werte):
        name, _alt, neu = werte.unpack()
        if not neu and name in self.hemmer.values():
            self.hemmer = {k: v for k, v in self.hemmer.items() if v != name}
            self.energie()

    def strom_gelesen(self, b, r):
        try:
            v = b.call_finish(r).unpack()[0]
        except GLib.Error:
            return
        v.pop("LidIsClosed", None)      # der Stand beim Anmelden ist kein Zuklappen
        self.strom_meldet(v)
        self.gelesen = True

    def strom_meldet(self, neu):
        if "OnBattery" in neu and neu["OnBattery"] != self.akkubetrieb:
            self.akkubetrieb = neu["OnBattery"]
            if self.gelesen:
                self.kern.werk.geschieht("akku" if self.akkubetrieb else "netz")
            self.energie()
            if getattr(self.kern, "bildtext", None):
                self.kern.bildtext.richte()
            self.kern.grund.sieh_nach()
        if "OnBattery" in neu:
            self.haus.stromquelle(self.akkubetrieb)
        if neu.get("LidIsClosed") and self.alle["strom.deckel"] != "system":
            self.klappe(self.alle["strom.deckel"])

    def klappe(self, was):
        aussen = [s for s in self.kern.anzeige.schirme_ if s["da"] and s["an"] and not s["innen"]]
        if was == "sperren":
            self.kern.sperre_selbst()
        elif was in ("schlaf", "aus") and not aussen:
            self.kern.strom(was)

    def knopf(self):
        """Der Einschaltknopf des Rechners."""
        was = self.alle["strom.taste"]
        if was == "fragen":
            self.kern.zeige("ausschalten")
        elif was in ("schlaf", "aus"):
            self.kern.strom(was)

    def halte(self):
        """Solange Rastona Deckel oder Knopf selbst übernimmt, bittet es die Anmeldeverwaltung, nichts zu tun."""
        for was, k in (("handle-lid-switch", "strom.deckel"), ("handle-power-key", "strom.taste")):
            soll = self.alle[k] != "system"
            if soll and was not in self.fds:
                try:
                    v, fds = self.bus.call_with_unix_fd_list_sync(*LOGIN, "Inhibit", GLib.Variant("(ssss)", (was, "Rastona", "In den Einstellungen gewählt", "block")),
                                                                 None, 0, 3000, None, None)
                    self.fds[was] = fds.get(v.unpack()[0])
                except (GLib.Error, AttributeError, TypeError) as e:
                    print(f"rastona: {was}:", getattr(e, "message", e))
            elif not soll and was in self.fds:
                os.close(self.fds.pop(was))

    # ------------------------------------------------------------ Hintergrund und Meldungen
    def bildwechsel(self):
        m = self.alle["grund.wechsel"]
        if m:
            self.bilduhr.start(m * 60000)
        else:
            self.bilduhr.stop()

    def naechstes_bild(self):
        jetzt = Path(self.kern.e["eigenesBild"] or "/")
        if self.kern.skin_["werte"]["hintergrund"] != "bleibt" or not jetzt.is_file() or self.kern.spiel.gilt("effekte"):
            return
        bilder = sorted(p for p in jetzt.parent.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".svg", ".gif"))
        if len(bilder) > 1:
            i = bilder.index(jetzt) if jetzt in bilder else -1
            self.kern.e["eigenesBild"] = str(random.choice([b for b in bilder if b != jetzt]) if self.alle["grund.zufall"] else bilder[(i + 1) % len(bilder)])
            self.kern.speichern.start()
            self.kern.richte_ein()

    def darf_stoeren(self, m):
        """Darf diese Meldung jetzt aufgehen?"""
        w = self.alle
        if m["programm"] in self.stumme:
            return False
        if self.kern.spiel.stoert(m):
            return False
        if m["wichtig"] or m["programm"] == "Rastona":
            return True
        if w["film.ruhe"] and self.kern.film.laeuft:
            return False
        if w["meldung.still"] or w["meldung.vollbild"] and self.kern.x.vollbild():
            return False
        return not (w["meldung.nachts"] and schirme.in_spanne(schirme.jetzt_in_minuten(), schirme.minuten(w["meldung.von"]), schirme.minuten(w["meldung.bis"])))

    @property
    def stumme(self):
        s = self.gemerkt.get("meldung.stumm", [])
        return s if isinstance(s, list) else []
