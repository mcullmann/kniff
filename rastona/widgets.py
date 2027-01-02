"""Die Widgets hinter der Uhr: welche es gibt, was sie zeigen und woher ihre Daten kommen.

Aufbau, Notizen und eigene Termine liegen in ~/.config/rastona/widgets.json, zuletzt geholte Daten in ~/.cache/rastona.
Zugangsdaten stehen in keiner der beiden Dateien, sondern im Schlüsselbund (tresor.py).
"""
import json
import os
import re
import shutil
import sys
import textwrap
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import gi
from PyQt6.QtCore import QFileSystemWatcher, QObject, QProcess, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import claudemelder, erreichbar, fernhilfe, fuehler, grundlage, holen, messen, passwort, programme, rechnen, vonkniff, widgetlager, widgetquellen, widgetwerk  # noqa: E402
from .dateibilder import gruppe  # noqa: E402
from .grundlage import teile  # noqa: E402
from .vorgaenge import rufe  # noqa: E402
from . import sprache  # noqa: E402
from .kalender import LAENDER, feiertage, heimat  # noqa: E402
from .modell import Zeilen  # noqa: E402

ARTEN = json.loads((Path(__file__).parent / "daten/widgets.json").read_text("utf-8"))
NACH_ART = {a["art"]: a for a in ARTEN}
SPALTEN = 5                             # höchstens; ab Werk sind es drei
# Hat jedes Widget. Der Rest betrifft seinen Platz außerhalb der Fläche hinter der Uhr: „immer“ legt es auf den Schreibtisch, „ebene“
# hinter die Fenster (tisch), davor (vorn) oder an den Rand, wo Fenster ihm Platz machen (platz). „ecke“ ist die nächste Ecke des
# Bildschirms (l oder r, dann o oder u, leer: von allein), dx und dy der Abstand zu ihr. Angedockt wird an der Seite der Ecke oder oben. So bleibt es auch bei anderer Auflösung am Rand.
JEDES = {"name": "", "farbe": "", "immer": False, "ebene": "tisch", "schirm": "", "ecke": "", "dx": 14, "dy": 14, "oben": False, "kbreite": 0, "khoehe": 0, "zoom": 100, "deckkraft": 86}
GRENZEN = {"dx": (0, 20000), "dy": (0, 20000), "kbreite": (0, 4000), "khoehe": (0, 4000), "zoom": (50, 300), "deckkraft": (0, 100)}
FORM = ("immer", "ebene", "schirm", "ecke", "oben", "zwei", "unter", "takt", "melden", "verkehr", "was")     # Felder, die mehr als das eine Widget angehen
KLEINSTES = (140, 60)                   # Breite und Höhe, 0 heißt jeweils: von allein
ALLGEMEIN = {"spalten": 3, "randzu": False, "breite": 344, "abstand": 12, "vorher": 0, "fremd": False, "land": heimat(sprache(), next((os.environ[v] for v in ("LC_ALL", "LC_TIME", "LANG") if os.environ.get(v)), "")), "bastler": False, "festgestellt": False,
             "claude": ""}      # Adresse von Vikunja, sobald „Neues von Claude“ verbunden ist
ANFANG = [["uhr", "wetter", "dateien"], ["kalender", "meldungen"], [], [], []]
FARBEN = ["#3b82f6", "#e0533d", "#2ba56b", "#b45ad6", "#e39a13", "#17a2b8", "#d6457f", "#7a7f87"]
FRISCH = {"wetter": 1800, "nachrichten": 1800, "dateien": 180, "fotos": 86400, "fresser": 86400, "kalender": 900, "quellen": 60, "kurse": 43200}      # Sekunden
STAEDTE = [("London", "Europe/London"), ("Lissabon", "Europe/Lisbon"), ("Athen", "Europe/Athens"), ("Istanbul", "Europe/Istanbul"),
           ("Kairo", "Africa/Cairo"), ("Nairobi", "Africa/Nairobi"), ("Kapstadt", "Africa/Johannesburg"), ("Dubai", "Asia/Dubai"),
           ("Neu-Delhi", "Asia/Kolkata"), ("Bangkok", "Asia/Bangkok"), ("Singapur", "Asia/Singapore"), ("Peking", "Asia/Shanghai"),
           ("Seoul", "Asia/Seoul"), ("Tokio", "Asia/Tokyo"), ("Sydney", "Australia/Sydney"), ("Auckland", "Pacific/Auckland"),
           ("Honolulu", "Pacific/Honolulu"), ("Los Angeles", "America/Los_Angeles"), ("Denver", "America/Denver"), ("Chicago", "America/Chicago"),
           ("Mexiko-Stadt", "America/Mexico_City"), ("New York", "America/New_York"), ("São Paulo", "America/Sao_Paulo"),
           ("Buenos Aires", "America/Argentina/Buenos_Aires")]
AUSGABE = 16000                         # so viele Bytes eines eigenen Befehls werden höchstens gelesen
ZUSTAND = Path("/usr/share/rastona/zustand")
EINRICHTEN = [("apt-get", "install", "-y"), ("dnf", "install", "-y"), ("zypper", "--non-interactive", "install"), ("pacman", "-S", "--needed", "--noconfirm")]


def einrichter(programme=None, merken=True):
    """Aufruf der Paketverwaltung dieses Rechners mit festem Pfad oder None. pkexec suchte einen bloßen Namen im Suchpfad der Person."""
    for name, *rest in EINRICHTEN:
        if (programme is None or name in programme) and (pfad := shutil.which(name, path="/usr/sbin:/usr/bin:/sbin:/bin")):
            # Was Rastona für sich holt, geht beim Entfernen wieder mit (paket/zustand).
            return [*([str(ZUSTAND), "holen"] if merken and ZUSTAND.exists() else []), pfad, *rest]
    return None


SPIELER = "org.mpris.MediaPlayer2"


def neue_id():
    return uuid.uuid4().hex[:8]


def widget(art, **o):
    return {"id": neue_id(), "art": art, "o": {**JEDES, **json.loads(json.dumps(NACH_ART[art]["vorgabe"])), **o}}


def passt(wert, vorgabe):
    """Hat ein Wert die Art seiner Vorgabe? Wahrheitswerte gelten in Python sonst auch als Zahlen."""
    return vorgabe is None or type(wert) is type(vorgabe)


def lies_json(datei):
    try:
        d = json.loads(datei.read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def lade_aufbau(datei):
    """Der gespeicherte Aufbau. Ist die Datei kaputt, gilt die Vorgabe, und das Original bleibt als Kopie daneben liegen."""
    if not datei.exists():
        return gueltig({})
    try:
        d = json.loads(datei.read_text("utf-8"))
        if not isinstance(d, dict):
            raise ValueError("kein Aufbau")
        return gueltig(d)
    except Exception as e:       # noqa: BLE001  Was auch immer in der Datei steht: Die Anmeldung muss gelingen.
        print(f"rastona: {datei} ist nicht lesbar, es gelten die Vorgaben: {e!r}", file=sys.stderr)
        try:
            shutil.copy2(datei, datei.with_suffix(".defekt.json"))
        except OSError:
            pass
        return gueltig({})


def hat(x, **arten):
    return isinstance(x, dict) and all(isinstance(x.get(k), a) and not isinstance(x.get(k), bool) for k, a in arten.items())


def aus_js(wert):
    """Listen und Angaben aus QML kommen verpackt an, einfache Werte nicht."""
    return wert.toVariant() if hasattr(wert, "toVariant") else wert


def bereinigt(o, art):
    """Zahlen in ihren Grenzen und nur ein Ort, den es geben kann."""
    grenzen = {m["id"]: (m["von"], m["bis"]) for m in NACH_ART[art]["mehr"] if m["art"] == "regler"}
    grenzen |= {k: (a, 2 ** 40) for k, a in (("dauer", 1), ("ende", 0), ("rest", 0)) if k in o}
    for m in NACH_ART[art]["mehr"]:
        if m["art"] == "wahl" and str(o[m["id"]]) not in m["werte"]:
            o[m["id"]] = NACH_ART[art]["vorgabe"][m["id"]]
    grenzen |= GRENZEN | ({"seit": (0, 2 ** 40), "geschafft": (0, 999)} if art in ("arbeitszeit", "konzentration") else {})
    for k, (a, b) in grenzen.items():
        if k in o:
            o[k] = min(max(o[k], a), b)
    for k, kleinst in zip(("kbreite", "khoehe"), KLEINSTES):
        o[k] = max(o[k], kleinst) if o[k] else 0
    o["ebene"] = o["ebene"] if o["ebene"] in ("tisch", "vorn", "platz") else "tisch"
    o["ecke"] = o["ecke"] if o["ecke"] in ("lo", "lu", "ro", "ru") else ""
    o["oben"] = o["oben"] and o["ebene"] == "platz"
    if art == "konzentration" and o["phase"] not in ("arbeit", "pause", "lang"):
        o["phase"] = "arbeit"
    if art == "fresser" and o["was"] not in ("platte", "ram", "cpu"):
        o["was"] = "ram"
    if "ort" in o and not hat(o["ort"], name=str, breite=(int, float), laenge=(int, float)):
        o["ort"] = None
    for k, felder in NACH_ART[art].get("listen", {}).items():
        o[k] = widgetwerk.reine_liste(o[k], felder)
    if art == "rechner":        # nur Bekanntes, und jede Zeile einmal
        bekannt = {z["art"] for z in NACH_ART[art]["zeilen"]}
        o["zeilen"] = list({(z["art"], z["was"]): z for z in o["zeilen"] if z["art"] in bekannt}.values())
    return o


def rechnerzeilen(eigen):
    """Bis 0.63 hatte „Mein Rechner“ feste Zeilen und Schalter für weitere. Was an war, bleibt da, in der alten Reihenfolge."""
    zeilen = [*NACH_ART["rechner"]["vorgabe"]["zeilen"]]
    orte = eigen.get("laufwerke") if isinstance(eigen.get("laufwerke"), str) else ""
    zeilen += [{"art": "laufwerk", "was": o.strip()} for o in orte.split(",") if o.strip().startswith("/")]
    zeilen += [{"art": z, "was": ""} for alt, neu in (("verlauf", ["verlauf"]), ("kerne", ["kerne"]), ("netz", ["netz"]), ("laufzeit", ["laufzeit", "last", "auslagerung"])) if eigen.get(alt) is True for z in neu]
    zahl = eigen.get("prozesse")
    aus = {**eigen, "zeilen": zeilen}
    if type(zahl) is int and zahl > 0:
        zeilen.append({"art": "prozesse", "was": ""})
    else:
        aus.pop("prozesse", None)
    return aus


def gemerktes(m):
    """Zuletzt geholte Daten und Termine, soweit sie ganz sind; der Rest wird einfach neu geholt."""
    stand = lambda x: hat(x) and type(x.get("stand", 0)) in (int, float)       # noqa: E731
    daten = {i: {**w, "laedt": False} for i, w in m.get("daten", {}).items() if stand(w)} if hat(m.get("daten")) else {}
    termin = dict.fromkeys(("titel", "ort", "von", "tag", "letzter", "uhr", "ende"), str)
    fremd = {i: {**k, "liste": [t for t in k["liste"] if hat(t, **termin)] if isinstance(k.get("liste"), list) else []}
             for i, k in m.get("termine", {}).items() if stand(k)} if hat(m.get("termine")) else {}
    return daten, fremd


def gueltig(d):
    """Übernimmt nur, was zu dieser Fassung passt; eine von Hand geänderte Datei darf nichts lahmlegen."""
    spalten, da = [], set()

    def sauber(w):
        if not hat(w, art=str, id=str) or w["art"] not in NACH_ART:
            return None
        vorgabe = widget(w["art"])["o"]
        eigen = w.get("o") if isinstance(w.get("o"), dict) else {}
        if w["art"] == "rechner" and "zeilen" not in eigen:
            eigen = rechnerzeilen(eigen)
        kennung = neue_id() if w["id"] in da else w["id"]
        da.add(kennung)
        return {"id": kennung, "art": w["art"], "o": bereinigt({**vorgabe, **{k: v for k, v in eigen.items() if k in vorgabe and passt(v, vorgabe[k])}}, w["art"])}
    roh = d.get("spalten") if isinstance(d.get("spalten"), list) else None
    for s in (roh or [])[:SPALTEN]:
        spalten.append([w for w in map(sauber, s if isinstance(s, list) else []) if w])
    if roh is None:
        spalten = [[widget(a) for a in s] for s in ANFANG]
    spalten += [[] for _ in range(SPALTEN - len(spalten))]
    felder = {"kalender": ("id", "art", "name", "farbe"), "speicher": ("id", "art", "name"), "eigene": ("id", "tag", "titel")}
    listen = {k: [x for x in d[k] if hat(x, **dict.fromkeys(f, str))] if isinstance(d.get(k), list) else [] for k, f in felder.items()}
    for t in listen["eigene"]:
        t["uhr"] = t["uhr"] if hat(t, uhr=str) else ""
        t["wieder"] = t["wieder"] if t.get("wieder") in ("woche", "monat", "jahr") else ""
    roh = d.get("allgemein") if isinstance(d.get("allgemein"), dict) else {}
    allgemein = {k: roh[k] if k in roh and passt(roh[k], v) else v for k, v in ALLGEMEIN.items()}
    allgemein["spalten"] = min(max(allgemein["spalten"], 1), SPALTEN)
    allgemein["breite"] = min(max(allgemein["breite"], 280), 640)
    allgemein["abstand"] = min(max(allgemein["abstand"], 0), 40)
    allgemein["vorher"] = min(max(allgemein["vorher"], 0), 1440)
    return {"spalten": spalten, "allgemein": allgemein, **listen, **widgetlager.gueltige_saetze(d, spalten, sauber)}


def wiederholt(tag, wie, von, bis):
    """Alle Tage zwischen von und bis, an denen ein Termin stattfindet. Fehlt der Tag im Monat, gilt der nächste Morgen."""
    if not wie:
        return [tag] if von <= tag <= bis else []
    if wie == "woche":
        erster = max(tag, von + timedelta(days=(tag - von).days % 7))
        return [erster + timedelta(days=7 * i) for i in range(max(0, (bis - erster).days // 7 + 1))]
    aus = []
    for m in range(max(von.year, tag.year) * 12, bis.year * 12 + 12):
        if wie == "jahr" and m % 12 != tag.month - 1:
            continue
        try:
            t = tag.replace(year=m // 12, month=m % 12 + 1)
        except ValueError:      # 29. Februar, 31. April
            t = date(m // 12, m % 12 + 2, 1)
        if max(von, tag) <= t <= bis:
            aus.append(t)
    return aus


def eigene_termine(eigene, von, bis):
    """Selbst eingetragene Termine; Geburtstage kommen jedes Jahr wieder."""
    aus = []
    for t in eigene:
        try:
            tag = date.fromisoformat(t["tag"])
        except (KeyError, ValueError, TypeError):
            continue
        uhr = t.get("uhr", "")
        wie = t.get("wieder") or ("jahr" if t.get("jedesjahr") else "")
        aus += [{"titel": t.get("titel", ""), "ort": "", "von": f"{d}T{uhr or '00:00'}", "tag": str(d), "letzter": str(d), "uhr": uhr, "ende": "",
                 "eigen": t["id"], "wieder": wie, "erster": str(tag)} for d in wiederholt(tag, wie, von, bis)]
    return aus


class Widgets(widgetlager.Lager, widgetquellen.Quellen, fernhilfe.Fernhilfe, QObject):
    datenGeaendert = pyqtSignal()
    termineGeaendert = pyqtSignal()
    quellenGeaendert = pyqtSignal()
    musikGeaendert = pyqtSignal()
    rechnerGeaendert = pyqtSignal()
    fresserGeaendert = pyqtSignal()
    _gemessen = pyqtSignal(object)
    _gefuehlt = pyqtSignal(object)
    netzGeaendert = pyqtSignal()
    _geprueft = pyqtSignal(object)
    aufbauGeaendert = pyqtSignal()
    randGeaendert = pyqtSignal()
    schirmeGeaendert = pyqtSignal()
    verbunden = pyqtSignal(str, str)        # wofür, Fehlertext (leer: hat geklappt)
    claudeGeaendert = pyqtSignal()
    orteGefunden = pyqtSignal(str, str, "QVariant")     # Widget, Fehlertext, Orte

    def __init__(self, k):
        super().__init__(k)
        self.k = k
        self.datei = grundlage.ordner() / "widgets.json"
        self.merkdatei = grundlage.lager() / "widgets.json"
        self.d = lade_aufbau(self.datei)
        m = lies_json(self.merkdatei)
        self.daten_, self.fremd = gemerktes(m)
        self.claude_ = {**widgetwerk.claude_gemerkt(m.get("claude")), "fehler": "", "laedt": False, "geholt": False}
        self.claude_versucht = 0
        self.hier = widgetwerk.hier_gemerkt(m["claude"].get("hier") if isinstance(m.get("claude"), dict) else None)
        self.claudeblasen = {}
        self.melder = {"da": False, "an": False, "fehler": ""}
        self.nutzung = {"abo": False, "alt": False, "liste": [], "zeit": 0, "fehler": ""}
        self.nutzung_versucht = 0
        self.briefkasten = QFileSystemWatcher(self)
        self.hieruhr = QTimer(self, singleShot=True, interval=150)
        self.hieruhr.timeout.connect(self.lies_hier)
        self.briefkasten.directoryChanged.connect(lambda *_: self.hieruhr.start())
        self.quellen_ = {"quellen": [], "kalenderkonten": [], "rclone": False, "onlinekonten": False}
        self.modelle = [Zeilen(["id", "art", "o"], self) for _ in range(SPALTEN)]
        self.grund = Zeilen(["id", "art", "o"], self)
        self.freie = Zeilen(["id", "art", "o"], self)       # jedes in einem eigenen Fenster, vor den Programmen
        self.fenster, self.masse, self.fuer_tisch = {}, {}, False
        self.richtet = False
        self.passwoerter_ = passwort.Passwoerter(self)
        self.laeuft, self.zuletzt = {}, {}
        self.versucht = {}
        self.entfernt = None
        self.form = None                        # woran sich erkennen lässt, ob sich mehr als ein Wert geändert hat
        self.einstellt = set()                  # Widgets, deren Einstellungen offen sind
        self.offen = False
        self.musik_ = {}
        self.rechner_ = {"last": 0, "speicher": 0, "platte": 0, "frei": "", "takt": None, "verlauf": [], "verlaufram": [], "verlaufgrad": [], "f": {}}
        self.fuehlt, self.alles_fuehlen = False, 0
        self._gefuehlt.connect(self.gefuehlt)
        k.lageGeaendert.connect(self.schirmeGeaendert)
        k.anzeige.geaendert.connect(self.schirmeGeaendert)
        self.sichern = QTimer(self, singleShot=True, interval=500)
        self.sichern.timeout.connect(self.speichere)
        self.merken = QTimer(self, singleShot=True, interval=2000)
        self.merken.timeout.connect(lambda: grundlage.sichere(self.merkdatei, {"daten": self.daten_, "termine": self.fremd, "claude": {**{k: self.claude_[k] for k in ("projekte", "liste")}, "hier": self.hier}}))
        self.uhr = QTimer(self, interval=15000)
        self.uhr.timeout.connect(self.schlag)
        self.gesehen = datetime.now()
        self.uhr.start()
        self.zaehluhr = QTimer(self, interval=500)      # nur, solange ein Timer oder die Lernzeit läuft
        self.zaehluhr.timeout.connect(self.zaehle)
        self.messung = QTimer(self, interval=2000)
        self.messung.timeout.connect(self.miss)
        self.vorgaenge, self.fresser_, self.fressermisst = messen.Vorgaenge(), {}, False
        self.fresseruhr = QTimer(self, interval=5000)
        self.fresseruhr.timeout.connect(self.miss_fresser)
        self._gemessen.connect(self.fresser_da)
        self.netz_, self.lampen, self.prueft = {}, {}, set()
        self.pruefuhr = QTimer(self, interval=1000)
        self.pruefuhr.timeout.connect(self.pruefe)
        self._geprueft.connect(self.geprueft)
        self.musikuhr = QTimer(self, singleShot=True, interval=120)
        self.musikuhr.timeout.connect(self.lies_musik)
        k.bus.signal_subscribe(None, SPIELER + ".Player", "Seeked", "/org/mpris/MediaPlayer2", None, Gio.DBusSignalFlags.NONE, lambda *_: any(w["art"] == "musik" for w in self.sichtbare()) and self.musikuhr.start())
        for schnitt in ("org.freedesktop.DBus.Properties", "org.freedesktop.DBus"):
            k.bus.signal_subscribe(None, schnitt, "PropertiesChanged" if "Prop" in schnitt else "NameOwnerChanged",
                                   "/org/mpris/MediaPlayer2" if "Prop" in schnitt else "/org/freedesktop/DBus", None, Gio.DBusSignalFlags.NONE,
                                   lambda *_: any(w["art"] == "musik" for w in self.sichtbare()) and self.musikuhr.start())
        k.app.aboutToQuit.connect(lambda: self.sichern.isActive() and self.speichere())
        self.richte_quellen_ein()
        self.richte_fernhilfe_ein()
        self.zeige_aufbau()
        self.aufbauGeaendert.connect(self.stelle_melder)
        k.meldungen_.neu.connect(self.claude_im_web)
        self.stelle_melder()
        self.rechne_termine()
        self.stelle_uhr()
        if self.sichtbare():        # auf dem Schreibtisch, sobald die Sitzung steht
            QTimer.singleShot(3000, lambda: (self.lies_quellen(), self.lies_musik(), self.schlag()))

    # ------------------------------------------------------------ Aufbau
    def speichere(self):
        grundlage.sichere(self.datei, self.d)

    def zeige_aufbau(self):
        for m, s in zip(self.modelle, self.d["spalten"]):
            m.setze([{**w, "o": dict(w["o"])} for w in s])
        draussen = [{**w, "o": dict(w["o"])} for w in self.alle() if w["o"]["immer"]]
        self.grund.setze([w for w in draussen if w["o"]["ebene"] == "tisch"])
        self.freie.setze([w for w in draussen if w["o"]["ebene"] != "tisch" and not self.verborgen(w)])
        # Ein Wert mehr oder weniger, etwa beim Schieben eines Reglers, geht nur das eine Widget an.
        form = ([[(w["id"], w["o"]["name"], *(w["o"].get(k) for k in FORM)) for w in s] for s in self.d["spalten"]], self.lage_als_text(), self.entfernt and self.entfernt[2]["id"], self.randZu)
        if form != self.form:
            self.form = form
            self.aufbauGeaendert.emit()
        self.stelle_messung()

    @pyqtProperty(str, notify=aufbauGeaendert)
    def bestand(self):
        """Alles zum Verwalten: Zusammenstellungen, vorhandene, wartende und gelöschte Widgets (JSON)"""
        return self.lage_als_text()

    @pyqtSlot(str, bool)
    def merkeEinstellen(self, wo, an):
        """Damit die Einstellungen offen bleiben, wenn ein Widget dabei in ein anderes Fenster umzieht."""
        (self.einstellt.add if an else self.einstellt.discard)(wo)

    @pyqtSlot(str, result=bool)
    def stelltEin(self, wo):
        return wo in self.einstellt

    @pyqtSlot(QObject, int, int, int, int)
    def setzeOrt(self, fenster, x, y, breite, hoehe):
        """Lage und Größe eines Fensters in einem Zug; einzeln gesetzt, wanderte es sichtbar."""
        fenster.setGeometry(x, y, max(1, breite), max(1, hoehe))

    @pyqtProperty(bool, constant=True)
    def formbar(self):
        """Ob ein Fenster größer sein darf als das, was man davon sieht (klickbar)."""
        return hasattr(self.k.x, "nur_hier")

    @pyqtSlot(QObject, int, int, int, int)
    def klickbar(self, fenster, x, y, breite, hoehe):
        """Nur hier fängt ein Fenster Klicks ab; der durchsichtige Rest lässt sie durch."""
        if self.formbar:
            f = getattr(self.k, "faktor", 1)
            self.k.x.nur_hier(int(fenster.winId()), *(round(w * f) for w in (x, y, breite, hoehe)))

    @pyqtSlot(QObject)
    @pyqtSlot(QObject, bool)
    def verklinge(self, fenster, programm=False):
        """Ein Fenster, das gleich zugeht, vergeht weich, wo es war (gleiten.py). Wo es das nicht gibt, ist es sofort weg."""
        if (g := getattr(self.k.x, "gleiter", None)) and not self.k.x.vorhang:
            g.verklinge(int(fenster.winId()), programm)

    @pyqtProperty(QObject, constant=True)
    def aufSchreibtisch(self):
        return self.grund

    @pyqtProperty(QObject, constant=True)
    def passwoerter(self):
        return self.passwoerter_

    @pyqtProperty(bool, notify=aufbauGeaendert)
    def draussen(self):
        return any(w["o"]["immer"] for w in self.alle())

    @pyqtProperty(QObject, constant=True)
    def davor(self):
        return self.freie

    # ---- Platz außerhalb der Fläche hinter der Uhr. Gerechnet wird in qml/Lage.js, hier steht nur, was bleibt.
    @pyqtSlot(str, "QVariant")
    def lege(self, kennung, lage):
        """Merkt sich Ecke, Abstand und Größe nach dem Ziehen."""
        lage = aus_js(lage)
        w = self.finde(kennung)[2]
        if w and isinstance(lage, dict):
            neu = {k: int(v) if type(JEDES[k]) is int and isinstance(v, float) else v for k, v in lage.items() if k in ("schirm", "ecke", "dx", "dy", "kbreite", "khoehe", "ebene")}
            w["o"] = bereinigt({**w["o"], **{k: v for k, v in neu.items() if passt(v, JEDES[k])}, "immer": True}, w["art"])
            self.geaendert()

    @pyqtSlot(str, str)
    def docke(self, kennung, wo, lage=None):
        """wo: tisch, vorn, links, rechts, oben oder leer (nur noch hinter der Uhr). Am Rand reiht es sich unter die, die schon dort sind."""
        w = self.finde(kennung)[2]
        if not w:
            return
        o = w["o"]
        dort = [a for a in self.alle() if a is not w and a["o"]["immer"] and a["o"]["ebene"] == "platz" and self.schirmname(a["o"]) == self.schirmname(o)]
        if wo == "oben":
            rechts = max((a["o"]["dx"] + self.masse.get(a["id"], (344, 0))[0] + 8 for a in dort if a["o"]["oben"] and a["o"]["ecke"] == "lo"), default=8)
            o.update(immer=True, ebene="platz", oben=True, ecke="lo", dx=rechts, dy=8)
        elif wo in ("links", "rechts"):
            seite = wo[0]
            andere = [a for a in dort if not a["o"]["oben"] and a["o"]["ecke"] == seite + "o"]
            unten = max((a["o"]["dy"] + self.masse.get(a["id"], (0, 200))[1] + 8 for a in andere), default=8)
            o.update(immer=True, ebene="platz", oben=False, ecke=seite + "o", dx=8, dy=unten)
        elif wo in ("tisch", "vorn"):
            if wo == "vorn" and not o["ecke"]:
                o.update(ecke="ro", dx=14, dy=self.unter_rechts_oben(w))
            if o["ebene"] == "platz":       # vom Rand weg, sonst sähe man keinen Unterschied
                o["ecke"] = o["ecke"] if wo == "vorn" else ""
            o.update(immer=True, ebene=wo, oben=False)
        else:
            o["immer"] = False
        o.update(lage or {})
        if o["immer"] and o["ebene"] == "platz":        # Wer etwas an den Rand legt, will es dort auch sehen.
            self.d["allgemein"]["randzu"] = False
        self.geaendert()
        self.frische_auf(w)
        if w["art"] == "dateien":
            self.lies_quellen()
        self.stelle_uhr()

    @pyqtSlot(str, str, str, "QVariant")
    def dockeBei(self, kennung, rand, schirm, lage):
        """Angedockt an der Stelle, an der es losgelassen wurde; ohne lage hinter die, die dort schon sind."""
        w, lage = self.finde(kennung)[2], aus_js(lage)
        if w and rand in ("links", "rechts", "oben"):
            w["o"]["schirm"] = schirm
            ort = {k: min(max(int(v), 0), GRENZEN[k][1]) for k, v in lage.items() if k in ("dx", "dy") and type(v) in (int, float)} if isinstance(lage, dict) else {}
            if ort and rand == "oben" and lage.get("ecke") in ("lo", "ro"):
                ort["ecke"] = lage["ecke"]
            self.docke(kennung, rand, ort)

    def unter_rechts_oben(self, w, schirm=None):
        """Abstand nach oben, bei dem nichts verdeckt wird, was rechts oben schon liegt"""
        schirm = schirm or self.schirmname(w["o"])
        return max((a["o"]["dy"] + self.masse.get(a["id"], (0, 200))[1] + 12 for a in self.alle()
                    if a is not w and a["o"]["immer"] and a["o"]["ecke"] == "ro" and a["o"]["ebene"] != "platz" and self.schirmname(a["o"]) == schirm), default=14)

    def schirmname(self, o):
        """Der Bildschirm eines Widgets. Ist seiner gerade nicht angeschlossen, der Hauptbildschirm."""
        namen = [s["name"] for s in self.k.lage["tisch"]]
        return o["schirm"] if o["schirm"] in namen else namen[self.k.lage["schirmnr"]] if self.k.lage["schirmnr"] < len(namen) else namen[0]

    @pyqtSlot(str, result=str)
    def schirmVon(self, kennung):
        w = self.finde(kennung)[2]
        return self.schirmname(w["o"]) if w else ""

    @pyqtProperty("QVariant", notify=schirmeGeaendert)
    def schirme(self):
        """Bildschirme zur Auswahl, mit derselben Nummer wie in den Einstellungen; bei nur einem gibt es nichts zu wählen."""
        da = {s["name"]: s for s in self.k.anzeige.entwurf_}
        namen = [s["name"] for s in self.k.lage["tisch"]]
        texte = [(n, f"Bildschirm {da.get(n, {}).get('nr', i + 1)}", da.get(n, {}).get("titel", "")) for i, n in enumerate(namen)]
        return [{"name": n, "text": f"{t} ({titel})" if titel else t} for n, t, titel in texte] if len(namen) > 1 else []

    @pyqtSlot(str, str)
    def aufSchirm(self, kennung, name):
        """Auf einen anderen Bildschirm, an die gleiche Stelle. Angedocktes bleibt am gleichen Rand."""
        w = self.finde(kennung)[2]
        if not w or name not in [s["name"] for s in self.k.lage["tisch"]] or name == self.schirmname(w["o"]):
            return
        o = w["o"]
        o["schirm"] = name
        if o["ebene"] == "platz":
            self.docke(kennung, "oben" if o["oben"] else "links" if o["ecke"][:1] == "l" else "rechts")
            return
        if not o["ecke"]:       # lag bisher von allein: dort unter das, was schon rechts oben liegt
            o.update(ecke="ro", dx=14, dy=self.unter_rechts_oben(w, name))
        self.geaendert()

    @pyqtSlot(str, int, int)
    def merkeMass(self, kennung, breite, hoehe):
        self.masse[kennung] = (breite, hoehe)

    @pyqtSlot(str, QObject)
    def fensterDa(self, kennung, fenster):
        self.fenster[kennung] = {"fenster": fenster, "seite": "", "dicke": 0, "schirm": None}
        self.k.stelle_widgets()
        fenster.setProperty("_q_showWithoutActivating", True)       # Wer gerade tippt, tippt im selben Programm weiter.
        fenster.show()

    @pyqtSlot(str)
    def fensterWeg(self, kennung):
        if self.fenster.pop(kennung, None):
            self.k.stelle_widgets()
            self.randGeaendert.emit()

    @pyqtSlot(str, str, int, "QVariant")
    def platzbedarf(self, kennung, seite, dicke, schirm):
        """Wie viel Rand Fenster für ein angedocktes Widget frei lassen; seite leer: keinen."""
        schirm = aus_js(schirm)
        f = self.fenster.get(kennung)
        neu = {"seite": seite, "dicke": dicke, "schirm": {k: schirm[k] for k in ("x", "y", "width", "height")} if seite else None}
        if f and any(f[k] != v for k, v in neu.items()):
            f.update(neu)
            self.k.stelle_widgets()
            self.randGeaendert.emit()

    @pyqtProperty("QVariant", notify=randGeaendert)
    def raender(self):
        """Je angedocktem Widget Bildschirm, Seite und Dicke des Randes."""
        return [{**f["schirm"], "seite": f["seite"], "dicke": f["dicke"]} for f in self.fenster.values() if f["seite"]]

    @pyqtSlot()
    def waehleFuerTisch(self):
        """Vom Schreibtisch aus: Was jetzt ausgesucht wird, kommt gleich dorthin."""
        self.fuer_tisch = True
        self.k.zeige("zeit")

    @pyqtSlot(result=bool)
    def nimmTischwunsch(self):
        ja, self.fuer_tisch = self.fuer_tisch, False
        return ja

    def sichtbare(self):
        """Widgets, die gerade jemand sehen kann."""
        return [w for w in self.alle() if self.offen or w["o"]["immer"] and not self.verborgen(w)]

    # ---- Alles am Rand mit einem Klick weg und wieder da. Platz, Größe und Inhalt bleiben, wie sie sind.
    def verborgen(self, w):
        return self.d["allgemein"]["randzu"] and w["o"]["immer"] and w["o"]["ebene"] == "platz"

    @pyqtProperty(bool, notify=aufbauGeaendert)
    def amRand(self):
        """Ob überhaupt ein Widget am Rand angedockt ist, auch wenn es gerade versteckt ist"""
        return any(w["o"]["immer"] and w["o"]["ebene"] == "platz" for w in self.alle())

    @pyqtProperty(bool, notify=aufbauGeaendert)
    def randZu(self):
        return self.d["allgemein"]["randzu"]

    @pyqtSlot(result=bool)
    def randUm(self):
        """Versteckt die Widgets am Rand oder holt sie zurück. Falsch, wenn dort keins ist."""
        if not self.amRand:
            return False
        self.zeigeRand(self.randZu)
        return True

    def zeigeRand(self, an=True):
        if self.randZu != an:
            return
        self.d["allgemein"]["randzu"] = not an
        self.geaendert()
        if an:
            for w in self.alle():
                if w["o"]["immer"] and w["o"]["ebene"] == "platz":
                    self.frische_auf(w)
        self.stelle_uhr()

    def geaendert(self):
        self.zeige_aufbau()
        self.sichern.start()

    def alle(self):
        return [w for s in self.d["spalten"] for w in s]

    def finde(self, kennung):
        for i, s in enumerate(self.d["spalten"]):
            for j, w in enumerate(s):
                if w["id"] == kennung:
                    return i, j, w
        return -1, -1, None

    @staticmethod
    def erzeuge(art):
        return widget(art) if art in NACH_ART else None

    @pyqtSlot(int, result=QObject)
    def spalte(self, i):
        return self.modelle[i]

    @pyqtProperty("QVariant", notify=aufbauGeaendert)
    def anzahl(self):
        return [len(s) for s in self.d["spalten"]]

    @pyqtSlot(str, result=bool)
    def gibtEs(self, art):
        return any(w["art"] == art for w in self.alle())

    @pyqtProperty("QVariant", notify=aufbauGeaendert)
    def breit(self):
        """Spalten, die Platz für zwei Hälften nebeneinander brauchen."""
        return [any(w["art"] == "dateien" and w["o"]["zwei"] and not w["o"]["unter"] for w in s) for s in self.d["spalten"]]

    @pyqtProperty("QVariant", notify=aufbauGeaendert)
    def allgemein(self):
        return self.d["allgemein"]

    @pyqtSlot(str, "QVariant")
    def allgemeinSetzen(self, was, wert):
        wert = aus_js(wert)
        if was in ALLGEMEIN and isinstance(ALLGEMEIN[was], int) and not isinstance(ALLGEMEIN[was], bool):
            wert = int(wert)
        if was not in ALLGEMEIN or not passt(wert, ALLGEMEIN[was]) or self.d["allgemein"][was] == wert:
            return
        self.d["allgemein"] = gueltig({"spalten": [], "allgemein": {**self.d["allgemein"], was: wert}})["allgemein"]
        if was == "spalten":        # was weiter rechts lag, rückt in die kürzesten Spalten
            s, n = self.d["spalten"], self.d["allgemein"]["spalten"]
            for w in [w for sp in s[n:] for w in sp]:
                min(s[:n], key=len).append(w)
            s[n:] = [[] for _ in s[n:]]
            self.zeige_aufbau()
        self.aufbauGeaendert.emit()
        self.sichern.start()
        if was == "land":
            self.rechne_termine()

    @pyqtProperty("QVariant", constant=True)
    def laender(self):
        return [{"kennung": k, "text": n} for k, n in LAENDER.items()]

    @pyqtProperty("QVariant", constant=True)
    def arten(self):
        return ARTEN

    @pyqtProperty("QVariant", constant=True)
    def farben(self):
        return FARBEN

    @pyqtSlot(str, result=str)
    def neu(self, art):
        """Legt ein Widget an, dort wo am meisten Platz ist."""
        w = self.erzeuge(art)
        if not w:
            return ""
        s = self.d["spalten"]
        leer = [i for i in range(self.d["allgemein"]["spalten"]) if not s[i]]
        voll = all(len(x) >= 3 for x in s if x)
        ziel = leer[0] if leer and voll else min((i for i in range(SPALTEN) if s[i] or not any(s)), key=lambda i: len(s[i]))
        s[ziel].append(w)
        self.geaendert()
        self.frische_auf(w)
        self.stelle_uhr()
        self.gezeigtesNeu.emit(w["id"])
        return w["id"]

    @pyqtSlot(str, str, result=str)
    def neuMit(self, art, angaben):
        """Legt ein Widget an, das schon eingestellt ist (JSON), etwa für ein einzelnes Gerät aus „Mein Zuhause“."""
        kennung = self.neu(art)
        for k, v in json.loads(angaben).items():
            self.setze(kennung, k, v)
        return kennung

    @pyqtSlot(str)
    def weg(self, kennung):
        i, j, w = self.finde(kennung)
        if w:
            del self.d["spalten"][i][j]
            self.entfernt = (i, j, w)
            woanders = widgetlager.plaene_mit(self.d["saetze"], kennung, self.d["satz"])
            if woanders:        # Dort bleibt es, samt Inhalt.
                self.d["lager"].append(w)
            else:
                widgetlager.Lager.in_den_korb(self, w, i, j)
            self.einstellt -= {kennung, kennung + "/tisch"}
            self.vergiss_daten(kennung)
            self.geaendert()
            self.merken.start()
            self.stelle_uhr()
            if not self.offen:      # in der Fläche hinter der Uhr steht dafür ein Knopf
                self.k.selbstmeldung("Widget gelöscht", f"„{w['o']['name'] or NACH_ART[w['art']]['name']}“ ist weg.", "Zurückholen", lambda: self.setze_ein(i, j, w), ueberall=False)

    def setze_ein(self, i, j, w):
        if self.finde(w["id"])[2]:
            return
        if self.entfernt and self.entfernt[2]["id"] == w["id"]:
            self.entfernt = None
        for wo in ("korb", "lager"):
            self.d[wo] = [x for x in self.d[wo] if x["id"] != w["id"]]
        self.d["spalten"][i].insert(j, w)
        self.geaendert()
        self.frische_auf(w)
        self.stelle_uhr()

    @pyqtProperty(str, notify=aufbauGeaendert)
    def rueckholbar(self):
        """Name des zuletzt weggenommenen Widgets, solange die Fläche offen ist."""
        return self.entfernt[2]["o"]["name"] or NACH_ART[self.entfernt[2]["art"]]["name"] if self.entfernt else ""

    @pyqtSlot()
    def zurueckholen(self):
        if self.entfernt:
            self.setze_ein(*self.entfernt)

    @pyqtSlot(str)
    def verdopple(self, kennung):
        i, j, w = self.finde(kennung)
        if w:
            neu = {"id": neue_id(), "art": w["art"], "o": json.loads(json.dumps(w["o"]))}
            if w["art"] in ("timer", "konzentration"):
                neu["o"]["ende"] = neu["o"]["rest"] = 0
            if w["art"] == "stoppuhr":
                neu["o"].update(seit=0, summe=0, runden=[])
            if w["art"] == "arbeitszeit":
                neu["o"]["seit"] = 0
            neu["o"]["dx"], neu["o"]["dy"] = w["o"]["dx"] + 24, w["o"]["dy"] + 24
            self.d["spalten"][i].insert(j + 1, neu)
            self.geaendert()
            self.frische_auf(neu)

    @pyqtSlot(str)
    def zuruecksetzen(self, kennung):
        """Stellt alles auf Anfang, was unter „Für Experten“ steht; Inhalte wie Notizen und Aufgaben bleiben."""
        w = self.finde(kennung)[2]
        if w:
            vorgabe = widget(w["art"])["o"]
            for k in ["name", "farbe", "zoom", "deckkraft", "kbreite", "khoehe", *(["zeilen"] if w["art"] == "rechner" else []), *(m["id"] for m in NACH_ART[w["art"]]["mehr"])]:
                w["o"][k] = vorgabe[k]
            self.vergiss_daten(kennung)
            self.geaendert()
            self.frische_auf(w)

    def vergiss_daten(self, kennung):
        for k in (kennung, kennung + "/2"):
            self.daten_.pop(k, None)
            self.versucht.pop(k, None)
        self.datenGeaendert.emit()

    # Der ganze Aufbau als Datei, zum Aufheben oder für einen anderen Rechner
    @pyqtSlot()
    def aufbauSichern(self):
        """Fragt nur nach dem Ordner; der Name enthält den Tag, und eine vorhandene Datei bleibt immer stehen."""
        def da(code, aus, _f):
            if code == 0 and os.path.isdir(aus.strip()):
                self.k.selbstmeldung("Widgets", self.lege_ab(Path(aus.strip())))
            if not self.offen:
                self.k.zeige("zeit")
        self.k.befehle.los(["zenity", "--file-selection", "--directory", "--title=Wohin mit dem Aufbau?", "--filename=" + (holen.ordner_namens("DOCUMENTS") or str(Path.home()))], da)

    def lege_ab(self, ordner):
        name = f"rastona-widgets-{date.today()}"
        ziel = next(z for z in (ordner / f"{name}{n}.json" for n in ["", *(f"-{i}" for i in range(2, 10000))]) if not z.exists())
        try:
            grundlage.sichere(ziel, {"rastona-widgets": 1, **{k: self.d[k] for k in ("spalten", "eigene", "saetze", "satz", "lager")}, "allgemein": {**self.d["allgemein"], "claude": ""}})
        except OSError as e:
            return f"Das Speichern hat nicht geklappt: {e.strerror}"
        return f"Gespeichert: {ziel}"

    @pyqtSlot()
    def aufbauLaden(self):
        def da(code, aus, _f):
            if code == 0 and aus.strip():
                self.k.selbstmeldung("Widgets", self.uebernimm(Path(aus.strip())))
            if not self.offen:
                self.k.zeige("zeit")
        self.k.befehle.los(["zenity", "--file-selection", "--title=Aufbau laden", f"--filename={holen.ordner_namens('DOCUMENTS') or Path.home()}/", "--file-filter=Aufbau | *.json"], da)

    def uebernimm(self, datei):
        """Lädt einen Aufbau. Der bisherige bleibt als Datei daneben liegen, und fremde Befehle laufen erst nach Erlaubnis."""
        d = vonkniff.uebersetze(lies_json(datei))
        if "rastona-widgets" not in d:
            return "Das ist kein gespeicherter Aufbau."
        try:
            neu = gueltig(d)
        except Exception as e:       # noqa: BLE001  fremde Datei, siehe lade_aufbau
            print(f"rastona: {datei}: {e!r}", file=sys.stderr)
            return "Diese Datei ist kaputt. Dein Aufbau bleibt, wie er ist."
        for w in [w for s in neu["spalten"] for w in s] + neu["lager"]:
            if w["art"] == "befehl":
                w["o"]["an"] = False
        kopie = self.datei.with_suffix(".vorher.json")
        grundlage.sichere(kopie, self.d)
        neu["allgemein"]["claude"] = self.d["allgemein"]["claude"]
        self.d = {**neu, "kalender": self.d["kalender"], "speicher": self.d["speicher"], "korb": self.d["korb"]}
        self.daten_, self.versucht, self.entfernt = {}, {}, None
        self.geaendert()
        self.datenGeaendert.emit()
        self.rechne_termine()
        self.stelle_uhr()
        for w in self.alle():
            self.frische_auf(w)
        return f"Der Aufbau ist geladen. Der alte liegt in {kopie}."

    @pyqtSlot(str, int, int)
    def verschiebe(self, kennung, spalte, platz):
        i, j, w = self.finde(kennung)
        if w and 0 <= spalte < SPALTEN:
            platz = max(0, min(platz, len(self.d["spalten"][spalte])))
            del self.d["spalten"][i][j]
            self.d["spalten"][spalte].insert(max(0, platz), w)
            self.geaendert()

    @pyqtSlot(str, str, "QVariant")
    def setze(self, kennung, was, wert):
        wert = aus_js(wert)
        _, _, w = self.finde(kennung)
        if not w or was not in w["o"]:
            return
        vorgabe = widget(w["art"])["o"][was]
        if type(vorgabe) is int and isinstance(wert, (int, float)):       # QML kennt nur eine Art von Zahlen
            wert = int(wert)
        if was in NACH_ART[w["art"]].get("listen", {}):
            wert = widgetwerk.reine_liste(wert, NACH_ART[w["art"]]["listen"][was])
        if not passt(wert, vorgabe) or w["o"][was] == wert:
            return
        w["o"][was] = wert
        self.geaendert()
        if was == "was":
            self.frische_auf(w)
        if w["art"] in widgetquellen.NACHSEHEN:
            self.sieh_nach(w, True)
        elif w["art"] in ("server", "netz") and was in ("liste", "ziel", "takt"):        # Neues gleich prüfen, nicht erst beim nächsten Takt
            self.versucht.pop(kennung, None)
            QTimer.singleShot(0, self.pruefe)
        elif was in ("ort", "adresse", "ordner", "quelle", "quelle2") or any(m["id"] == was and m.get("holt") for m in NACH_ART[w["art"]]["mehr"]):
            holt = {teil for teil, *_ in self.auftraege(w)}
            for teil in ("",) if was == "quelle" else ("/2",) if was == "quelle2" else ("", "/2"):      # andere Quelle, andere Daten
                # Das Alte bleibt blass stehen, bis das Neue da ist. Sonst fiele das Widget zusammen und wüchse gleich wieder.
                if teil in holt and kennung + teil in self.daten_:
                    self.daten_[kennung + teil] = {**self.daten_[kennung + teil], "veraltet": True, "stand": 0}
                    self.versucht.pop(kennung + teil, None)
                else:
                    self.daten_.pop(kennung + teil, None)
            self.datenGeaendert.emit()
            self.frische_auf(w)

    # ------------------------------------------------------------ Daten holen
    @pyqtProperty("QVariant", notify=datenGeaendert)
    def daten(self):
        return self.daten_

    def auftrag(self, schluessel, auftrag, fertig):
        """Schickt einen Auftrag an holen.py. Derselbe Auftrag läuft nie doppelt."""
        if schluessel in self.laeuft:
            return False
        p = QProcess(self)
        self.laeuft[schluessel] = p

        def ende(*_):
            if self.laeuft.pop(schluessel, None) is None:
                return
            try:
                a = json.loads(bytes(p.readAllStandardOutput()).decode("utf-8"))
            except ValueError:
                a = {"fehler": "Das hat nicht geklappt."}
            p.deleteLater()
            fertig(a)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        p.finished.connect(ende)
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and ende())
        p.start(sys.executable, ["-I", "-B", holen.__file__])
        p.write(json.dumps(auftrag).encode())
        p.closeWriteChannel()
        QTimer.singleShot(240_000, lambda: self.laeuft.get(schluessel) is p and p.kill())
        return True

    def hole(self, kennung, auftrag, teil=""):
        """Holt Daten für ein Widget oder seine zweite Hälfte ("/2"). Bei einem Fehler bleibt der alte Stand sichtbar."""
        platz = kennung + teil
        schluessel = (platz, json.dumps(auftrag, sort_keys=True))

        def da(a):
            if not self.finde(kennung)[2] or self.zuletzt.get(platz) != schluessel:      # inzwischen gelöscht oder umgestellt
                return
            if "fehler" in a:
                alt = self.daten_.get(platz, {})
                self.daten_[platz] = {**({} if alt.get("veraltet") else alt), "laedt": False, "fehler": a["fehler"]}
            else:
                self.daten_[platz] = {**a, "laedt": False, "fehler": "", "stand": int(time.time())}
                self.merken.start()
            self.datenGeaendert.emit()
        self.zuletzt[platz] = schluessel
        self.versucht[platz] = time.time()
        if self.auftrag(schluessel, auftrag, da):
            self.daten_[platz] = {**self.daten_.get(platz, {}), "laedt": True}
            self.datenGeaendert.emit()

    def auftraege(self, w):
        """Was ein Widget braucht: (Teil, Auftrag, Sekunden bis zum nächsten Mal)"""
        o, art = w["o"], w["art"]
        frist = o.get("takt", 0) * 60
        if art == "wetter" and o["ort"]:
            return [("", {"was": "wetter", "breite": o["ort"]["breite"], "laenge": o["ort"]["laenge"], **{k: o[k] for k in ("grad", "wind", "tage", "schritt", "modell")}},
                     frist or FRISCH["wetter"])]
        if art == "nachrichten" and o["adresse"]:
            return [("", {"was": "nachrichten", "adresse": o["adresse"], "weitere": o["weitere"].split()}, frist or FRISCH["nachrichten"])]
        if art == "umrechnen" and o["was"] == "geld":
            return [("", {"was": "kurse"}, FRISCH["kurse"])]
        if art == "foto":
            return [("", {"was": "fotos", "ordner": o["ordner"]}, FRISCH["fotos"])]
        if art == "fresser" and o["was"] == "platte":
            return [("", {"was": "fresser", "ordner": o["ordner"]}, FRISCH["fresser"])]
        if art == "dateien":
            hier = [("", o["quelle"])] + ([("/2", o["quelle2"])] if o["zwei"] else [])
            return [(teil, {"was": "dateien", "liste": liste, "nur": o["nur"], "ohne": o["ohne"]}, frist or FRISCH["dateien"])
                    for teil, liste in ((t, self.gewaehlt(q)) for t, q in hier) if liste]
        return []

    def frische_auf(self, w, erzwinge=False, geduld=0):
        """Holt, was veraltet ist. geduld: So viele Sekunden nach dem letzten Versuch passiert nichts."""
        jetzt = time.time()
        for teil, auftrag, frist in self.auftraege(w):
            platz = w["id"] + teil
            if erzwinge or jetzt - self.daten_.get(platz, {}).get("stand", 0) > frist and jetzt - self.versucht.get(platz, 0) >= min(geduld, frist):
                self.hole(w["id"], {**auftrag, "fragen": True} if erzwinge else auftrag, teil)
        if w["art"] in widgetquellen.NACHSEHEN:
            self.sieh_nach(w, erzwinge)
        if w["art"] == "befehl" and w["o"]["an"] and w["o"]["befehl"].strip() and (erzwinge or jetzt - self.versucht.get(w["id"], 0) >= w["o"]["alle"]):
            self.fuehre_aus(w)

    def fuehre_aus(self, w):
        """Lässt den Befehl eines Widgets laufen, höchstens 20 Sekunden. Die Ausgabe wird nicht gespeichert."""
        i, befehl = w["id"], w["o"]["befehl"]
        if ("befehl", i) in self.laeuft:
            return
        self.laeuft[("befehl", i)] = None
        self.versucht[i] = time.time()

        def da(code, aus, fehler):
            self.laeuft.pop(("befehl", i), None)
            n = self.finde(i)[2]
            if not n or n["o"]["befehl"] != befehl or not n["o"]["an"]:
                return
            text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\r", "", aus).rstrip()
            zahl = fehler.strip().rsplit("\n", 1)[-1]
            code = int(zahl) if zahl.isdigit() else code
            code = 0 if code == 141 else code       # nur abgeschnitten, weil es zu viel war
            self.daten_[i] = {"text": text, "code": code, "stand": int(time.time()),
                              "fehler": "" if code == 0 else "Der Befehl hat zu lange gebraucht." if code == 124 else f"Der Befehl endete mit Code {code}."}
            self.datenGeaendert.emit()
        self.k.befehle.los(["env", "-u", "LC_ALL", "LANG=" + os.environ.get("LANG", "C.UTF-8"), "sh", "-c",
                               f'{{ timeout -k 2 20 sh -c "$1" 2>&1; echo $? >&2; }} | head -c {AUSGABE}', "rastona", befehl], da)

    @pyqtSlot(str, str)
    def befehlSetzen(self, kennung, befehl):
        w = self.finde(kennung)[2]
        if w and w["art"] == "befehl":
            w["o"]["befehl"], w["o"]["an"] = befehl.strip(), bool(befehl.strip())
            self.vergiss_daten(kennung)
            self.geaendert()
            self.frische_auf(w, True)
            self.stelle_uhr()

    @pyqtSlot(str, int, bool, result="QVariant")
    def rechne(self, text, stellen, basis):
        return rechnen.antwort(text, stellen, basis)

    @pyqtSlot(str, bool)
    def zweiHaelften(self, kennung, an):
        """Teilt „Letzte Änderungen“ in der Mitte und sucht gleich zwei passende Speicher aus."""
        w = self.finde(kennung)[2]
        if not w or w["art"] != "dateien":
            return
        o = w["o"]
        o["zwei"] = an
        if an:
            da = sorted(self.quellen, key=lambda q: q["art"] == "hier")       # Dieser Rechner zuletzt
            if o["quelle"] == "alle" and da:
                o["quelle"] = da[0]["id"]
            if not o["quelle2"] or o["quelle2"] == o["quelle"]:
                o["quelle2"] = next((q["id"] for q in da if q["id"] != o["quelle"]), "")
        self.vergiss_daten(kennung)
        self.geaendert()
        self.frische_auf(w)

    def gewaehlt(self, quelle):
        """Welche Speicher ein Widget zeigt. "alle": abgeglichene Ordner und verbundene Speicher, sonst dieser Rechner."""
        da = self.d["speicher"] + self.quellen_["quellen"]
        if quelle == "alle":
            eigene = [q for q in da if q["art"] in ("ordner", "kdrive", "nextcloud")]
            return eigene or [q for q in da if q["art"] == "hier"]
        return [q for q in da if q["id"] == quelle][:1]

    @pyqtSlot()
    def oeffnen(self):
        """Die Fläche geht auf: Was alt ist, wird frisch geholt."""
        self.offen = True
        for w in self.alle():
            if w["art"] != "dateien":
                self.frische_auf(w)
        self.lies_quellen()
        self.hole_kalender()
        self.hole_claude()
        self.hole_nutzung()
        self.stelle_melder()
        self.lies_musik()
        self.stelle_uhr()
        self.rechner_["takt"] = None
        self.stelle_messung()
        self.pruefe()

    @pyqtSlot()
    def schliessen(self):
        self.offen = False
        self.entfernt = None
        self.einstellt = {w for w in self.einstellt if w.endswith("/tisch")}
        self.zeige_aufbau()
        self.stelle_messung()
        self.stelle_uhr()

    @pyqtSlot()
    def neuLaden(self):
        for w in self.alle():
            if w["art"] != "dateien":
                self.frische_auf(w, True)
        self.lies_quellen(True)
        self.hole_kalender(True)
        self.hole_claude(True)
        self.hole_nutzung(10)

    @pyqtSlot(str, str)
    def ortSuchen(self, kennung, name):
        if name.strip():
            self.auftrag(("orte", kennung, name), {"was": "orte", "name": name.strip()}, lambda a: self.orteGefunden.emit(kennung, a.get("fehler", ""), a.get("orte", [])))

    # ------------------------------------------------------------ Speicher
    @pyqtProperty("QVariant", notify=quellenGeaendert)
    def quellen(self):
        """Alle Speicher, aus denen ein Widget wählen kann."""
        return [{**q, "verbunden": True} for q in self.d["speicher"]] + self.quellen_["quellen"]

    @pyqtProperty("QVariant", notify=quellenGeaendert)
    def moeglich(self):
        return {k: v for k, v in self.quellen_.items() if k != "quellen"}

    def lies_quellen(self, erzwinge=False):
        def da(a):
            if "fehler" not in a:
                self.quellen_ = a
                self.quellenGeaendert.emit()
            for w in self.alle():
                if w["art"] == "dateien":
                    self.frische_auf(w, erzwinge)
        self.auftrag("quellen", {"was": "quellen"}, da)

    def merke_verbindung(self, wofuer, a, name):
        """Sagt Bescheid, ob eine Verbindung geklappt hat. Ist die Fläche schon zu, kommt eine Meldung."""
        fehler = a.get("fehler", "")
        self.verbunden.emit(wofuer, fehler)     # auch für Widgets auf dem Schreibtisch, sonst warteten sie ewig
        if not self.offen and not any(w["art"] == wofuer for w in self.sichtbare()):
            self.k.selbstmeldung(name, fehler or "Verbunden. Du findest alles bei der Uhr.")
        return not fehler

    @pyqtSlot(str, str, str, str, str)
    def verbindeSpeicher(self, art, adresse, nutzer, passwort, fuer):
        def da(a):
            if self.merke_verbindung("speicher", a, "Speicher verbinden"):
                self.d["speicher"].append(a["speicher"])
                self.quellenGeaendert.emit()
                self.waehle_quelle(fuer, a["speicher"]["id"])
        self.auftrag("verbinde", {"was": "verbinde_speicher", "art": art, "adresse": adresse, "nutzer": nutzer, "passwort": passwort}, da)

    def waehle_quelle(self, fuer, quelle):
        """Das Widget, aus dem heraus verbunden wurde, zeigt den neuen Speicher; bei "alle" ist er ohnehin dabei."""
        kennung, _, zweite = fuer.partition("/")
        was = "quelle2" if zweite else "quelle"
        w = self.finde(kennung)[2]
        if w and w["art"] == "dateien" and (w["o"][was] != "alle" or quelle not in [q["id"] for q in self.gewaehlt("alle")]):
            self.setze(kennung, was, quelle)
        self.sichern.start()
        for w in self.alle():
            if w["art"] == "dateien":
                self.frische_auf(w, True)

    @pyqtSlot(str)
    def speicherWeg(self, kennung):
        q = next((q for q in self.d["speicher"] if q["id"] == kennung), None)
        if not q:
            return
        self.d["speicher"].remove(q)
        if q["art"] != "ordner":
            self.vergiss(kennung)
        self.quellenGeaendert.emit()
        for w in self.alle():
            if w["art"] != "dateien":
                continue
            o = w["o"]
            if o["quelle2"] == kennung:
                o["quelle2"], o["zwei"] = "", False
            if o["quelle"] in (kennung, "alle"):
                o["quelle"] = "alle"
                self.vergiss_daten(w["id"])
                self.frische_auf(w, True)
        self.datenGeaendert.emit()
        self.geaendert()

    def vergiss(self, konto):
        self.auftrag(("vergiss", konto), {"was": "vergiss", "konto": konto},
                     lambda a: "fehler" in a and self.k.selbstmeldung("Schlüsselbund", a["fehler"]))

    @pyqtSlot(str, str)
    def ordnerWaehlen(self, fuer, was):
        """Ein Ordner für Dateien ("quelle") oder Fotos ("ordner") über den Dialog des Systems."""
        def da(code, aus, _f):
            pfad = aus.strip()
            if code == 0 and os.path.isdir(pfad):
                if was == "quelle":
                    kennung = "ordner:" + pfad
                    if all(q["id"] != kennung for q in self.quellen):
                        self.d["speicher"].append({"id": kennung, "art": "ordner", "name": os.path.basename(pfad) or pfad, "pfad": pfad, "dienst": "ordner"})
                        self.quellenGeaendert.emit()
                    self.waehle_quelle(fuer, kennung)
                else:
                    self.setze(fuer, was, pfad)
            if not self.offen:
                self.k.zeige("zeit")
        self.k.befehle.los(["zenity", "--file-selection", "--directory", "--title=Ordner wählen"], da)

    @pyqtSlot()
    def onlineKonten(self):
        b = holen.online_konten()
        if b:
            self.k.programmAufrufen(b + (" online-accounts" if b == "gnome-control-center" else ""))

    @pyqtProperty(bool, notify=quellenGeaendert)
    def richtetEin(self):
        return self.richtet

    @pyqtSlot(str)
    def richteEin(self, paket):
        """Holt ein freiwilliges Programm aus den Paketquellen; das System fragt vorher nach dem Passwort."""
        befehl = einrichter(merken=paket != "keepassxc")       # Der Passwortspeicher gehört dir und bleibt auch ohne Rastona.
        if paket not in ("rclone", "gnome-online-accounts-gtk", "keepassxc") or self.richtet:
            return
        if not befehl or not shutil.which("pkexec"):
            self.k.selbstmeldung("Einrichten", f"Das geht hier nicht von allein. Bitte das Paket {paket} über die Programmverwaltung holen.")
            return

        def da(code, _a, _f):
            self.richtet = False
            self.quellenGeaendert.emit()
            if code == 0:
                self.lies_quellen()
            if code or not self.offen:
                self.k.selbstmeldung("Einrichten", "Das hat nicht geklappt." if code else "Fertig. Bei der Uhr geht es weiter.")
        self.richtet = True
        self.quellenGeaendert.emit()
        self.k.befehle.los(["pkexec", *befehl, paket], da)

    @pyqtSlot(str)
    def verbindeDropbox(self, fuer):
        """rclone öffnet die Anmeldeseite von Dropbox im Browser und behält den Zugang bei sich."""
        namen = [q["pfad"] for q in self.quellen_["quellen"] if q["art"] == "rclone"]
        name = next(n for n in ["rastona-dropbox"] + [f"rastona-dropbox-{i}" for i in range(2, 99)] if n + ":" not in namen)

        def fertig(code, _a, _f):
            if code:
                self.k.befehle.los(["rclone", "config", "delete", name])
            a = {"fehler": "Die Anmeldung bei Dropbox wurde nicht fertig."} if code else {}
            if self.merke_verbindung("speicher", a, "Dropbox"):
                def da(neu):
                    if "fehler" not in neu:
                        self.quellen_ = neu
                        self.quellenGeaendert.emit()
                        self.waehle_quelle(fuer, "rclone:" + name)
                self.auftrag("quellen", {"was": "quellen"}, da)
        self.k.befehle.los(["timeout", "300", "rclone", "config", "create", name, "dropbox"], fertig)

    @pyqtSlot(str, result=str)
    def dateibild(self, name):
        """Symbolname zur Endung einer Datei, auch wenn sie nur im Netz liegt."""
        return f"blatt:{gruppe(Gio.content_type_guess(name, None)[0])}/{teile(name)[1].rpartition('.')[2].upper()[:5]}"

    @pyqtSlot(str, str)
    def oeffne(self, pfad, link):
        """Öffnet eine Datei auf diesem Rechner oder ihre Seite im Browser."""
        self.k.klappe_zu()
        if pfad:
            if pfad.endswith(".desktop"):
                self.k.oeffneDatei(pfad)
            elif not programme.oeffne(pfad):
                self.k.selbstmeldung("Datei öffnen", "Für diese Datei gibt es kein passendes Programm, oder sie ist nicht mehr da.")
        elif link.startswith(("https://", "http://")):
            try:
                Gio.AppInfo.launch_default_for_uri(link, None)
            except GLib.Error:
                self.k.selbstmeldung("Browser", "Es gibt keinen Browser, der die Seite öffnen kann.")

    # ------------------------------------------------------------ Kalender
    def zeitraum(self):
        heute = date.today()
        return heute - timedelta(days=62), heute + timedelta(days=400)

    def rechne_termine(self):
        von, bis = self.zeitraum()
        aus = [{**t, "farbe": "", "kalender": "Mein Kalender"} for t in eigene_termine(self.d["eigene"], von, bis)]
        for k in self.d["kalender"]:
            if k.get("an", True):
                aus += [{**t, "farbe": k["farbe"], "kalender": k["name"], "eigen": ""} for t in self.fremd.get(k["id"], {}).get("liste", [])]
        aus += [{"titel": n, "ort": "", "von": f"{t}T00:00", "tag": str(t), "letzter": str(t), "uhr": "", "ende": "", "eigen": "", "farbe": "#e0533d",
                 "kalender": "Feiertage"} for j in range(von.year, bis.year + 1) for t, n in feiertage(self.d["allgemein"]["land"], j) if von <= t <= bis]
        self.termine_ = sorted(aus, key=lambda t: (t["von"], t["titel"]))
        self.termineGeaendert.emit()

    @pyqtProperty("QVariant", notify=termineGeaendert)
    def termine(self):
        return self.termine_

    @pyqtProperty("QVariant", notify=termineGeaendert)
    def kalender(self):
        return [{**k, "an": k.get("an", True), "fehler": self.fremd.get(k["id"], {}).get("fehler", ""), "laedt": "kalender" in self.laeuft} for k in self.d["kalender"]]

    def hole_kalender(self, erzwinge=False):
        liste = [k for k in self.d["kalender"] if k.get("an", True) and (erzwinge or time.time() - self.fremd.get(k["id"], {}).get("stand", 0) > FRISCH["kalender"])]
        if not liste:
            return
        von, bis = self.zeitraum()

        def da(a):
            jetzt = int(time.time())
            for i, t in a.get("termine", {}).items():
                self.fremd[i] = {"liste": t, "stand": jetzt, "fehler": ""}
            for i, f in ({k["id"]: a["fehler"] for k in liste} if "fehler" in a else a.get("fehlerliste", {})).items():
                self.fremd[i] = {**self.fremd.get(i, {}), "fehler": f}
            da_noch = {k["id"] for k in self.d["kalender"]}
            self.fremd = {i: x for i, x in self.fremd.items() if i in da_noch}
            self.merken.start()
            self.rechne_termine()
        if self.auftrag("kalender", {"was": "kalender", "liste": liste, "von": str(von), "bis": str(bis), "fragen": erzwinge}, da):
            self.termineGeaendert.emit()

    def neue_kalender(self, a):
        if not self.merke_verbindung("kalender", a, "Kalender verbinden"):
            return
        for k in a["kalender"]:
            benutzt = [x["farbe"].lower() for x in self.d["kalender"]]
            farbe = k.get("farbe") or next((f for f in FARBEN if f not in benutzt), FARBEN[len(benutzt) % len(FARBEN)])
            self.d["kalender"].append({**k, "farbe": farbe, "an": True})
        self.sichern.start()
        self.termineGeaendert.emit()
        self.hole_kalender()

    @pyqtSlot(str, str, str)
    def verbindeKalender(self, adresse, nutzer, passwort):
        self.auftrag("verbinde", {"was": "verbinde_kalender", "adresse": adresse, "nutzer": nutzer, "passwort": passwort}, self.neue_kalender)

    @pyqtSlot(str)
    def kalenderAusKonto(self, pfad):
        self.auftrag("verbinde", {"was": "kalender_aus_konten", "pfad": pfad}, self.neue_kalender)

    @pyqtSlot()
    def kalenderDatei(self):
        def da(code, aus, _f):
            if not self.offen:
                self.k.zeige("zeit")
            if code == 0 and aus.strip():
                self.verbindeKalender(aus.strip(), "", "")
        self.k.befehle.los(["zenity", "--file-selection", "--title=Kalenderdatei wählen", "--file-filter=Kalender | *.ics *.ical"], da)

    @pyqtSlot(str, str, "QVariant")
    def kalenderSetzen(self, kennung, was, wert):
        wert = aus_js(wert)
        k = next((k for k in self.d["kalender"] if k["id"] == kennung), None)
        if k and was in ("name", "farbe", "an"):
            k[was] = wert
            self.sichern.start()
            self.rechne_termine()
            if was == "an" and wert:
                self.hole_kalender()

    @pyqtSlot(str)
    def kalenderWeg(self, kennung):
        k = next((k for k in self.d["kalender"] if k["id"] == kennung), None)
        if not k:
            return
        self.d["kalender"].remove(k)
        self.fremd.pop(kennung, None)
        if k["art"] in ("ics", "caldav") and all(x.get("konto") != k["konto"] for x in self.d["kalender"]):
            self.vergiss(k["konto"])
        self.sichern.start()
        self.merken.start()
        self.rechne_termine()

    @pyqtSlot(str, str, str, str, str)
    def terminSetzen(self, kennung, tag, uhr, titel, wieder):
        """Trägt einen Termin ein. Mit einer Kennung ersetzt er den alten."""
        if titel.strip():
            self.d["eigene"] = [t for t in self.d["eigene"] if t["id"] != kennung]
            self.d["eigene"].append({"id": kennung or neue_id(), "tag": tag, "uhr": uhr, "titel": titel.strip(), "wieder": wieder})
            self.sichern.start()
            self.rechne_termine()

    @pyqtSlot(str)
    def terminWeg(self, kennung):
        self.d["eigene"] = [t for t in self.d["eigene"] if t["id"] != kennung]
        self.sichern.start()
        self.rechne_termine()

    # ------------------------------------------------------------ Uhr, Timer, Erinnerungen
    @pyqtProperty("QVariant", constant=True)
    def staedte(self):
        return [{"name": n, "zone": z} for n, z in STAEDTE]

    @pyqtSlot(str, result=bool)
    def zoneGibtEs(self, zone):
        try:
            return bool(ZoneInfo(zone))
        except (KeyError, ValueError, OSError):
            return False

    @pyqtSlot(str, result=int)
    def versatz(self, zone):
        """Minuten, um die es an einem Ort früher (-) oder später (+) ist als hier."""
        jetzt = datetime.now().astimezone()
        try:
            return round((jetzt.astimezone(ZoneInfo(zone)).utcoffset() - jetzt.utcoffset()).total_seconds() / 60)
        except (KeyError, ValueError, OSError):
            return 0

    def stelle_uhr(self):
        """Läuft ein Timer, zählt jede Sekunde; nach Terminen zu sehen, reicht viermal je Minute."""
        laeuft = any(w["art"] in ("timer", "konzentration") and w["o"]["ende"] for w in self.alle_da())
        if laeuft != self.zaehluhr.isActive():
            self.zaehluhr.start() if laeuft else self.zaehluhr.stop()
        self.uhr.setInterval(5000 if any(w["art"] == "befehl" for w in self.sichtbare()) else 15000)

    @pyqtSlot(str, str, int)
    def timer(self, kennung, was, sekunden):
        w = self.finde(kennung)[2]
        if not w or w["art"] != "timer":
            return
        o = w["o"]
        if was == "los":
            o["dauer"] = sekunden if sekunden > 0 else o["dauer"]
            o["ende"], o["rest"] = int(time.time()) + (o["rest"] if o["rest"] and sekunden <= 0 else o["dauer"]), 0
        elif was == "pause" and o["ende"]:
            o["rest"], o["ende"] = max(1, o["ende"] - int(time.time())), 0
        elif was == "stopp":
            o["ende"] = o["rest"] = 0
        elif was == "mehr" and (o["ende"] or o["rest"]) and 0 < sekunden <= 3600:       # eine Minute länger, auch im Lauf
            o["ende" if o["ende"] else "rest"] += sekunden
            o["dauer"] += sekunden
        self.stelle_uhr()
        self.geaendert()

    @pyqtSlot(str, str)
    def lernzeit(self, kennung, was):
        w = self.finde(kennung)[2]
        if w and w["art"] == "konzentration":
            widgetwerk.lernzeit(w["o"], was, time.time())
            self.stelle_uhr()
            self.geaendert()

    @pyqtSlot(str)
    def stempel(self, kennung):
        """Kommen oder gehen."""
        w = self.finde(kennung)[2]
        if w and w["art"] == "arbeitszeit":
            if w["o"]["seit"]:
                widgetwerk.verbuche(w["o"], int(time.time()))
            else:
                w["o"]["seit"] = int(time.time())
            self.geaendert()

    @pyqtSlot(str, int)
    def bucheNach(self, kennung, minuten):
        w = self.finde(kennung)[2]
        if w and w["art"] == "arbeitszeit":
            widgetwerk.buche(w["o"], str(date.today()), minuten * 60)
            self.geaendert()

    @pyqtSlot(str)
    def zeitenAlsDatei(self, kennung):
        """Legt die Stunden als Tabelle in den Ordner Dokumente. Eine vorhandene Datei bleibt stehen."""
        w = self.finde(kennung)[2]
        if not w or w["art"] != "arbeitszeit":
            return
        self.lege_tabelle("Stunden", widgetwerk.zeiten_tabelle(w["o"]), "Stempeluhr")

    @pyqtProperty("QVariant", notify=aufbauGeaendert)
    def plaene(self):
        """Fächer aus allen Stundenplänen"""
        return list(dict.fromkeys(p["text"] for w in self.alle() if w["art"] == "stundenplan" for p in w["o"]["plan"]))

    @pyqtProperty("QVariant", constant=True)
    def ueblicheOrdner(self):
        """Ordner zum Antippen, mit ihren Namen in der Sprache des Systems"""
        alle = [holen.ordner_namens(n) for n in ("DOWNLOAD", "DESKTOP", "DOCUMENTS", "PICTURES")]
        return [{"name": os.path.basename(p), "pfad": p} for p in dict.fromkeys(alle) if p and p != str(Path.home()) and os.path.isdir(p)]

    @pyqtSlot(str)
    def ausgabenAlsDatei(self, kennung):
        w = self.finde(kennung)[2]
        if w and w["art"] == "kasse":
            self.lege_tabelle("Ausgaben", widgetwerk.ausgaben_tabelle(w["o"]), "Haushaltskasse")

    @pyqtSlot(str)
    def aufDenZettel(self, text):
        """Schreibt etwas auf den ersten Einkaufszettel; gibt es keinen, entsteht einer."""
        w = next((w for w in self.alle() if w["art"] == "einkauf"), None) or self.finde(self.neu("einkauf"))[2]
        da = {p["text"].casefold() for p in w["o"]["liste"] if not p["fertig"]}
        neu = [t for t in dict.fromkeys(t.strip() for t in re.split(r"[,;\n]", text)) if t and t.casefold() not in da]
        self.setze(w["id"], "liste", [*w["o"]["liste"], *({"text": t, "fertig": False} for t in neu)])

    @pyqtSlot(str)
    def alsCode(self, text):
        """Zeigt einen Text als QR-Code, damit das Handy ihn mitnehmen kann."""
        self.k.zeige_code({"text": text})

    @pyqtSlot(result=str)
    def ausAblage(self):
        return self.k.zwischenablage.text()[:200_000]

    @pyqtSlot(str, result="QVariant")
    def sucheProgramme(self, text):
        """Bis zu sechs Programme, deren Name passt."""
        return [{"id": z["id"], "name": z["name"], "bild": z["bild"]} for z in self.k.programme.suche(text)[:6]] if text.strip() else []

    @pyqtSlot(str, bool)
    def starterDatei(self, kennung, ordner):
        """Sucht eine Datei oder einen Ordner für „Schnellstart“ aus."""
        def da(code, aus, _f):
            pfad, w = aus.strip(), self.finde(kennung)[2]
            if code == 0 and pfad and w and w["art"] == "starter":
                bild = "folder" if os.path.isdir(pfad) else self.dateibild(pfad)
                self.setze(kennung, "liste", [*w["o"]["liste"], {"ziel": pfad, "art": "datei", "text": os.path.basename(pfad) or pfad, "bild": bild}])
            if not self.offen and w and not w["o"]["immer"]:
                self.k.zeige("zeit")
        self.k.befehle.los(["zenity", "--file-selection", *(["--directory"] if ordner else []), "--title=" + ("Ordner wählen" if ordner else "Datei wählen")], da)

    @pyqtSlot(str, str)
    def starte(self, art, ziel):
        if art == "prog":
            self.k.klappe_zu()
            if ziel in self.k.programme.alle:       # ein geladener Aufbau kann hier alles nennen
                self.k.starte(ziel)
            else:
                self.k.selbstmeldung("Programm startet nicht", ziel)
        else:
            self.oeffne(ziel if art == "datei" else "", ziel if art == "web" else "")

    def zaehle(self):
        for w in self.alle_da():
            if w["art"] == "timer" and w["o"]["ende"] and w["o"]["ende"] <= time.time():
                w["o"]["ende"] = 0
                name = f"„{w['o']['name']}“" if w["o"]["name"] else f"Dein Timer über {self.lang(w['o']['dauer'])}"
                self.k.selbstmeldung("Die Zeit ist um", name + " ist fertig.")
                if w["o"]["ton"]:
                    self.klingle()
                if w["o"]["wieder"]:
                    w["o"]["ende"] = int(time.time()) + w["o"]["dauer"]
                self.stelle_uhr()
                self.geaendert()
            elif w["art"] == "konzentration" and w["o"]["ende"] and w["o"]["ende"] <= time.time():
                o = w["o"]
                verpasst = time.time() - o["ende"] > 600        # Der Rechner schlief; dann nicht von allein weiterlaufen.
                widgetwerk.lernzeit(o, "um", time.time())
                if verpasst:
                    o["ende"] = 0
                self.k.selbstmeldung("Geschafft" if o["phase"] != "arbeit" else "Weiter geht es",
                                     f"Jetzt {o[o['phase']]} Minuten Pause." if o["phase"] != "arbeit" else f"Die nächsten {o['arbeit']} Minuten.")
                if o["ton"]:
                    self.klingle()
                self.stelle_uhr()
                self.geaendert()

    def schlag(self):
        jetzt = datetime.now()
        self.zaehle()
        if jetzt.minute != self.gesehen.minute or jetzt.date() != self.gesehen.date():
            a = self.d["allgemein"]
            um = timedelta(minutes=a["vorher"])
            seit = (max(self.gesehen, jetzt - timedelta(minutes=30)) + um).strftime("%Y-%m-%dT%H:%M")     # nach langem Schlaf nicht alles nachholen
            bis = (jetzt + um).strftime("%Y-%m-%dT%H:%M")
            for t in self.termine_:
                if (t["eigen"] or a["fremd"]) and t["uhr"] and seit < t["von"][:16] <= bis:
                    self.k.selbstmeldung(t["titel"], f"In {a['vorher']} Minuten, um {t['uhr']} Uhr" if a["vorher"] else f"Jetzt, um {t['uhr']} Uhr")
            if jetzt.minute % 15 == 0 and (a["fremd"] or any(w["art"] in ("kalender", "termine") for w in self.sichtbare())):
                self.hole_kalender()
            if jetzt.date() != self.gesehen.date():
                self.rechne_termine()
            for w in self.alle_da():
                for titel, text in widgetwerk.erinnerungen(w, jetzt):
                    self.k.selbstmeldung(titel, text)
                    self.sichern.start()
            self.gesehen = jetzt
        for w in self.sichtbare():
            self.frische_auf(w, geduld=300)
        self.hole_claude()
        self.hole_nutzung()
        self.stelle_melder()

    @staticmethod
    def lang(s):
        return f"{s // 60} Minuten" if s >= 120 and not s % 60 else "1 Minute" if s == 60 else f"{s // 60}:{s % 60:02} Minuten" if s > 60 else f"{s} Sekunden"

    def klingle(self):
        ton = next((p for p in ("/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga", "/usr/share/sounds/freedesktop/stereo/complete.oga")
                    if os.path.exists(p)), None)
        if ton and shutil.which("paplay"):
            self.k.befehle.los(["paplay", ton])

    # ------------------------------------------------------------ Neues von Claude
    @pyqtProperty("QVariant", notify=claudeGeaendert)
    def claude(self):
        """liste: alles zusammen, das Neueste zuerst. verbunden: Gibt es überhaupt eine Quelle?"""
        hier = [{**{k: v for k, v in m.items() if k not in ("ns", "kette", "verlauf")}, "fenster": self.claudefenster(m) if m["quelle"] == "code" else 0} for m in self.hier]
        liste = sorted([*({**m, "quelle": "vikunja", "erlaubnis": False, "fenster": 0} for m in self.claude_["liste"]), *hier], key=lambda m: -m["zeit"])
        return {**{k: v for k, v in self.claude_.items() if k != "projekte"}, "liste": liste, "melder": self.melder, "nutzung": self.nutzung}

    def claudefenster(self, m):
        """Das Fenster, in dem diese Sitzung läuft, 0: nicht zu finden. Bei mehreren zählt das mit dem passenden Namen."""
        x = getattr(self.k, "x", None)
        da = [(n, f) for n, f in x.liste.items() if f["pid"] and f["pid"] in m["kette"]] if x and m["kette"] else []
        return next((n for n, f in da if widgetwerk.claude_im_titel(f["titel"], m["projekt"])), da[0][0] if da else 0)

    def stelle_melder(self):
        """Der Briefkasten für Claude Code steht nur, solange es ein Widget dafür gibt. Ohne ihn schreiben die Hooks nichts."""
        ziel, da = claudemelder.ablage(), any(w["art"] == "claude" for w in self.alle())
        if not da and not self.melder["an"] and not ziel.is_dir():
            return
        neu = {"da": bool(shutil.which("claude", path=grundlage.suchpfad())) or claudemelder.einstellungsdatei().parent.is_dir(), "an": claudemelder.an(), "fehler": self.melder["fehler"]} if da else {"da": False, "an": False, "fehler": ""}
        try:
            if neu["an"]:
                ziel.mkdir(parents=True, exist_ok=True, mode=0o700)
            elif ziel.is_dir():
                shutil.rmtree(ziel, ignore_errors=True)
        except OSError as f:
            neu["fehler"] = str(f.strerror)
        orte = [str(o) for o in (ziel, self.helferheim().joinpath(*claudemelder.UNTER)) if neu["an"] and o.is_dir()]
        if alt := [o for o in self.briefkasten.directories() if o not in orte]:
            self.briefkasten.removePaths(alt)
        if dazu := [o for o in orte if o not in self.briefkasten.directories()]:
            self.briefkasten.addPaths(dazu)
        if neu != self.melder:
            self.melder = neu
            self.claudeGeaendert.emit()
        self.lies_hier()

    @staticmethod
    def helferheim():
        return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/ki/claude-code"

    def lies_hier(self):
        if not self.melder["an"]:
            return
        zettel = claudemelder.lies(claudemelder.ablage().parent.parent, claudemelder.UNTER[1:])
        # Im Kasten des KI-Helfers gelten andere Vorgangsnummern und Pfade.
        zettel += [{**z, "sitzung": "helfer-" + z["sitzung"], "kette": [], "verlauf": ""} for z in claudemelder.lies(self.helferheim())]
        liste, neu = widgetwerk.neues_von_hier(self.hier, sorted(zettel, key=lambda z: z["ns"]))
        liste = [m for m in liste if not (m["verlauf"] and widgetwerk.beantwortet(m, self.geaendert_um(m["verlauf"])))]
        if liste != self.hier:
            self.hier = liste
            for k in set(self.claudeblasen) - {m["id"] for m in liste}:      # beantwortet, dann braucht es die Sprechblase nicht mehr
                self.k.meldungen_.schliesse(self.claudeblasen.pop(k))
            self.claudeGeaendert.emit()
            self.merken.start()
        self.melde_claude([m for m in neu if m in liste and not self.sieht_hin(m)])
        if neu:
            self.hole_nutzung(120)

    @staticmethod
    def geaendert_um(pfad):
        try:
            return os.stat(pfad).st_mtime_ns
        except (OSError, ValueError):
            return 0

    def sieht_hin(self, m):
        """Wer die Antwort gerade vor sich hat, braucht keine Meldung. In einem Terminal mit Reitern zeigt der Name des Fensters, welcher vorn ist."""
        x = getattr(self.k, "x", None)
        f = x.liste.get(x.aktiv) if x else None
        return bool(f and f["pid"] and f["pid"] in m["kette"] and widgetwerk.claude_im_titel(f["titel"], m["projekt"]))

    def claude_im_web(self, meldung):
        """Benachrichtigungen von claude.ai kommen vom Browser und sind schon zu sehen. Hier werden sie nur gesammelt."""
        if not any(w["art"] == "claude" for w in self.alle()):
            return
        m = widgetwerk.meldung_von_claude(meldung, time.time())
        if m:
            self.hier = [m, *(a for a in self.hier if a["nr"] != m["nr"] or m["ns"] - a["ns"] > 600 * 10 ** 9)][:60]
            self.claudeGeaendert.emit()
            self.merken.start()

    @pyqtSlot(bool)
    def schalteMelder(self, ein):
        try:
            claudemelder.schalte(ein)
            fehler = ""
        except claudemelder.Nein as f:
            fehler = str(f)
        self.melder = {**self.melder, "fehler": fehler}
        self.claudeGeaendert.emit()
        self.stelle_melder()

    @pyqtSlot(str)
    def zeigeClaude(self, kennung):
        """Holt das Fenster nach vorn, in dem Claude fragt oder fertig ist."""
        m = next((m for m in self.hier if m["id"] == kennung), None)
        n = self.claudefenster(m) if m else 0
        if n:
            self.k.x.aktiviere(n)
        elif m and m["link"]:
            self.oeffne("", m["link"])
        else:
            self.k.zeige("zeit")

    def hole_nutzung(self, abstand=600):
        """Wie viel vom Abo verbraucht ist, solange es jemand sieht. abstand: So viele Sekunden muss die letzte Frage her sein."""
        if not any(w["art"] == "claude" and w["o"]["nutzung"] for w in self.sichtbare()) or self.nutzung["alt"]:
            return
        jetzt = time.time()
        if any(self.nutzung["zeit"] < n["neu"] <= jetzt for n in self.nutzung["liste"]):       # seitdem beginnt es wieder bei null
            abstand = min(abstand, 60)
        if jetzt - self.nutzung_versucht < abstand:
            return
        self.nutzung_versucht = jetzt

        def da(a):
            neu = {**self.nutzung, "fehler": a["fehler"]} if "fehler" in a else {**a, "zeit": int(time.time()), "fehler": ""}
            if "fehler" not in a and a["abo"] and not a["liste"]:       # Der Dienst schweigt gerade, dann gilt der alte Stand weiter.
                neu = {**self.nutzung, "abo": True, "fehler": ""}
            self.nutzung = neu
            self.claudeGeaendert.emit()
        grundlage.lager().mkdir(parents=True, exist_ok=True)
        self.auftrag("nutzung", {"was": "claude_nutzung", "pfad": grundlage.suchpfad(), "ordner": str(grundlage.lager())}, da)

    def hole_claude(self, erzwinge=False):
        """Sieht in Vikunja nach, solange ein Widget zu sehen ist oder Bescheid sagen soll. Mehrere Widgets teilen sich einen Abruf."""
        sichtbar = {w["id"] for w in self.sichtbare()}
        takte = [w["o"]["takt"] for w in self.alle() if w["art"] == "claude" and (w["id"] in sichtbar or w["o"]["melden"])]
        adresse = self.d["allgemein"]["claude"]
        if not takte or not adresse or not erzwinge and time.time() - self.claude_versucht < min(takte) * 60:
            return

        def da(a):
            if self.d["allgemein"]["claude"] != adresse:        # inzwischen getrennt
                return
            if "fehler" in a:
                self.claude_.update(laedt=False, fehler=a["fehler"])
                self.claudeGeaendert.emit()
            else:
                self.claude_da(a["projekte"])
        self.claude_versucht = time.time()
        if self.auftrag("claude", {"was": "claude", "fragen": erzwinge}, da):
            self.claude_["laedt"] = True
            self.claudeGeaendert.emit()

    def claude_da(self, projekte):
        stand, neu = widgetwerk.neues_von_claude(self.claude_, projekte)
        self.claude_ = {**stand, "fehler": "", "laedt": False, "geholt": True}
        self.claudeGeaendert.emit()
        self.merken.start()
        self.melde_claude(neu)

    def melde_claude(self, neu):
        zeigen = {w["o"]["zeigen"] for w in self.alle() if w["art"] == "claude" and w["o"]["melden"]}
        neu = [m for m in neu if zeigen & {"alles", "fragen" if m["art"] == "frage" else "fertig"}]
        je = list({(m["nr"], m["art"]): m for m in reversed(neu)}.values())       # von jedem Projekt nur das Neueste
        if len(je) > 4:       # der Rechner war länger aus
            self.k.selbstmeldung("Neues von Claude", f"{len(neu)} Meldungen aus deinen Projekten", "Ansehen", lambda: self.k.zeige("zeit"), bild="rastona-frage")
            return
        for m in je:
            text = textwrap.shorten(m["text"], 200, placeholder=" …")
            if m.get("erlaubnis"):
                text = f"Claude bittet um Erlaubnis: {text or m['dazu']}"
            text = text or ("Claude wartet auf deine Antwort." if m["art"] == "frage" else "Claude ist fertig.")
            name = m["projekt"] or "Claude"
            n = self.k.selbstmeldung(f"Frage: {name}" if m["art"] == "frage" else f"Fertig: {name}", text, "Ansehen", lambda m=m: self.zeigeClaude(m["id"]) if m.get("quelle") else self.oeffne("", m["link"]),
                                 bild="rastona-frage" if m["art"] == "frage" else "rastona-fertig")
            if m.get("quelle"):
                self.claudeblasen[m["id"]] = n

    @pyqtSlot(str, str)
    def verbindeClaude(self, adresse, token):
        def da(a):
            if self.merke_verbindung("claude", a, "Neues von Claude"):
                self.d["allgemein"]["claude"] = a["adresse"]
                self.claude_ = {"projekte": {}, "liste": []}
                self.claude_versucht = time.time()
                self.claude_da(a["projekte"])
                self.aufbauGeaendert.emit()
                self.sichern.start()
        self.auftrag("verbinde", {"was": "verbinde_claude", "adresse": adresse, "passwort": token}, da)

    @pyqtSlot()
    def trenneClaude(self):
        self.d["allgemein"]["claude"] = ""
        self.claude_ = {"projekte": {}, "liste": [], "fehler": "", "laedt": False, "geholt": False}
        self.claude_versucht = 0
        self.vergiss(holen.CLAUDE)
        self.claudeGeaendert.emit()
        self.aufbauGeaendert.emit()
        self.sichern.start()
        self.merken.start()

    @pyqtSlot(str)
    def claudeGelesen(self, kennung):
        """Nimmt eine Meldung aus der Liste, nur auf diesem Rechner."""
        self.claude_["liste"] = [m for m in self.claude_["liste"] if m["id"] != kennung]
        self.hier = [m for m in self.hier if m["id"] != kennung]
        self.claudeGeaendert.emit()
        self.merken.start()

    # ------------------------------------------------------------ Musik
    @pyqtProperty("QVariant", notify=musikGeaendert)
    def musik(self):
        return self.musik_

    def lies_musik(self):
        """Fragt alle Spieler; der erste, der wirklich spielt, gewinnt."""
        bus, gefunden = self.k.bus, []

        def zeige():
            neu = next((g for g in gefunden if g["spielt"]), gefunden[0] if gefunden else {})
            if neu != self.musik_:
                self.musik_ = neu
                self.musikGeaendert.emit()

        def namen(v):
            spieler = [n for n in (v[0] if v else []) if n.startswith(SPIELER + ".")]
            rest = [len(spieler)]
            if not spieler:
                zeige()
            for n in spieler:
                def da(v, n=n):
                    rest[0] -= 1
                    if v and v[0].get("Metadata"):
                        m = v[0]["Metadata"]
                        wer = m.get("xesam:artist") or []
                        bild = str(m.get("mpris:artUrl") or "")
                        if m.get("xesam:title"):
                            gefunden.append({"bus": n, "titel": str(m["xesam:title"]), "wer": ", ".join(wer) if isinstance(wer, list) else str(wer),
                                             "bild": bild if bild.startswith(("file://", "https://")) else "", "spielt": v[0].get("PlaybackStatus") == "Playing",
                                             "stand": time.time(), "pos": (v[0].get("Position") or 0) / 1e6, "laenge": (m.get("mpris:length") or 0) / 1e6,
                                             "vor": bool(v[0].get("CanGoNext")), "zurueck": bool(v[0].get("CanGoPrevious"))})
                    if not rest[0]:
                        zeige()
                rufe(bus, n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (SPIELER + ".Player",)), da, 1500)
        rufe(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None, namen)

    @pyqtSlot(str)
    def musikTun(self, was):
        if self.musik_ and was in ("PlayPause", "Next", "Previous"):
            rufe(self.k.bus, self.musik_["bus"], "/org/mpris/MediaPlayer2", SPIELER + ".Player", was, None, lambda _v: self.musikuhr.start())

    # ------------------------------------------------------------ Rechner
    @pyqtProperty("QVariant", notify=rechnerGeaendert)
    def rechner(self):
        return self.rechner_

    def stelle_messung(self):
        self.stelle_fresser()
        self.stelle_pruefung()
        takte = [w["o"]["takt"] if w["art"] == "rechner" else 2 for w in self.sichtbare() if w["art"] == "rechner" or w["art"] == "netz" and w["o"]["verkehr"]]
        if not takte:
            self.messung.stop()
        elif not self.messung.isActive() or self.messung.interval() != max(1, min(takte)) * 1000:
            self.messung.start(max(1, min(takte)) * 1000)
            self.miss()

    # ------------------------------------------------------------ Internet und Server
    netz = pyqtProperty("QVariant", lambda s: s.netz_, notify=netzGeaendert)
    server = pyqtProperty("QVariant", lambda s: s.lampen, notify=netzGeaendert)

    def pruefende(self):
        """Was gerade nachsehen will. „Läuft alles?“ sieht auch ungesehen nach, wenn es Ausfälle melden soll."""
        sichtbar = {w["id"] for w in self.sichtbare()}
        return [w for w in self.alle() if w["art"] == "netz" and w["id"] in sichtbar
                or w["art"] == "server" and w["o"]["liste"] and (w["id"] in sichtbar or w["o"]["melden"])]

    def stelle_pruefung(self):
        if self.pruefende():
            if not self.pruefuhr.isActive():
                self.pruefuhr.start()
                QTimer.singleShot(0, self.pruefe)
        else:
            self.pruefuhr.stop()

    def pruefe(self):
        """Fragt in einem Hintergrundfaden, was an der Reihe ist."""
        jetzt = time.time()
        for w in self.pruefende():
            i, o = w["id"], w["o"]
            if i in self.prueft or jetzt - self.versucht.get(i, 0) < o["takt"]:
                continue
            self.versucht[i] = jetzt
            self.prueft.add(i)
            ziele = [z["ziel"] for z in o["liste"]] if w["art"] == "server" else o["ziel"]

            def arbeit(i=i, art=w["art"], ziele=ziele):
                try:
                    aus = erreichbar.pruefe_alle(ziele) if art == "server" else erreichbar.lage(ziele)
                except Exception as f:      # noqa: BLE001  Ohne Antwort sähe das Widget nie wieder nach.
                    print("rastona: Nachsehen im Netz misslang:", repr(f), file=sys.stderr)
                    aus = None
                self._geprueft.emit((i, art, aus))
            threading.Thread(target=arbeit, daemon=True).start()

    def geprueft(self, stand):
        i, art, aus = stand
        self.prueft.discard(i)
        w = self.finde(i)[2]
        if aus is None or not w:
            return
        if art == "netz":
            alt = self.netz_.get(i, {}).get("verlauf", [])
            self.netz_ = {**{k: v for k, v in self.netz_.items() if self.finde(k)[2]}, i: {**aus, "verlauf": [*alt, aus["ms"] if aus["da"] else -1][-40:], "stand": int(time.time())}}
        else:
            neu = {}
            for z in w["o"]["liste"]:
                a = aus.get(z["ziel"])
                if not a:
                    continue
                alt = self.lampen.get(z["ziel"])
                # Erst der zweite Fehlschlag gilt; ein einzelner ist oft nur ein Schluckauf.
                fehl = 0 if a["an"] else (alt["fehl"] if alt else 0) + 1
                war = alt["gilt"] if alt else None
                gilt = True if a["an"] else False if fehl >= 2 else war
                neu[z["ziel"]] = {**a, "fehl": fehl, "gilt": gilt, "stand": int(time.time())}
                if w["o"]["melden"] and war is not None and gilt is not None and gilt != war:
                    self.k.selbstmeldung(z["text"] or z["ziel"], "Läuft wieder." if gilt else "Antwortet nicht mehr.")
                if fehl == 1 and war is not False:
                    self.versucht[i] = time.time() - w["o"]["takt"] + 5       # gleich noch einmal
            da = {z["ziel"] for x in self.alle() if x["art"] == "server" for z in x["o"]["liste"]}
            self.lampen = {k: v for k, v in {**self.lampen, **neu}.items() if k in da}
        self.netzGeaendert.emit()

    # ------------------------------------------------------------ Fresser
    fresser = pyqtProperty("QVariant", lambda s: s.fresser_, notify=fresserGeaendert)

    def stelle_fresser(self):
        takte = [w["o"]["takt"] for w in self.sichtbare() if w["art"] == "fresser" and w["o"]["was"] != "platte"]
        if not takte:
            self.fresseruhr.stop()
        elif not self.fresseruhr.isActive() or self.fresseruhr.interval() != min(takte) * 1000:
            self.fresseruhr.start(min(takte) * 1000)
            self.miss_fresser()
            QTimer.singleShot(1200, self.miss_fresser)      # der Anteil am Prozessor braucht zwei Messungen

    def miss_fresser(self):
        """In einem Hintergrundfaden, damit die Leiste auch bei vielen Programmen nicht stockt."""
        if self.fressermisst:
            return
        self.fressermisst = True

        def arbeit():
            try:
                aus = self.vorgaenge.miss()
            except Exception as f:      # noqa: BLE001  Ohne Antwort bliebe das Widget für immer stehen.
                print("rastona: Programme nicht lesbar:", repr(f), file=sys.stderr)
                aus = None
            self._gemessen.emit(aus)
        threading.Thread(target=arbeit, daemon=True).start()

    def fresser_da(self, liste):
        self.fressermisst = False
        if liste is None:
            return
        nenne = messen.benenner(self.k.programme.alle, self.k.programme.zuordnung)
        aus = {}
        for was, feld, ab in (("ram", "ram", 2e6), ("cpu", "last", .1)):
            eigene = sorted((g for g in liste if not g["system"] and g[feld] > ab), key=lambda g: -g[feld])[:20]
            aus[was] = [{"name": nenne(g["programm"])[0], "bild": nenne(g["programm"])[1], "wert": g[feld]} for g in eigene]
            aus[was + "alle"] = sum(g[feld] for g in liste)
        self.fresser_ = {**aus, "zahlen": self.vorgaenge.zahlen}
        self.fresserGeaendert.emit()

    @pyqtSlot("QVariantList", float, float, result="QVariant")
    def kacheln(self, werte, breite, hoehe):
        """Teilt eine Fläche nach Werten auf: je Wert [x, y, Breite, Höhe]."""
        folge = sorted(range(len(werte)), key=lambda i: -werte[i])
        plaetze = dict(zip(folge, messen.kacheln([max(float(werte[i]), 1e-6) for i in folge], 0, 0, breite, hoehe)))
        return [list(plaetze[i]) for i in range(len(werte))]

    def miss(self):
        alt, neu = self.rechner_, {}
        try:
            with open("/proc/stat") as f:
                zeiten = [[int(x) for x in z.split()[1:9]] for z in f if z.startswith("cpu")]
            takt = [(z[3] + z[4], sum(z)) for z in zeiten]
            vorher = alt["takt"] if alt["takt"] and len(alt["takt"]) == len(takt) else takt
            anteile = [round(100 * (1 - (n[0] - a[0]) / (n[1] - a[1]))) if n[1] > a[1] else 0 for n, a in zip(takt, vorher)]
            neu.update(takt=takt, last=anteile[0], kerne=anteile[1:], verlauf=[*alt["verlauf"], anteile[0]][-60:])
            with open("/proc/meminfo") as f:
                m = {k: int(v.split()[0]) for k, v in (z.split(":", 1) for z in f)}
            neu["speicher"] = round(100 * (1 - m["MemAvailable"] / m["MemTotal"]))
            neu["verlaufram"] = [*alt["verlaufram"], neu["speicher"]][-60:]
            neu["ram"] = f"{(m['MemTotal'] - m['MemAvailable']) / 1048576:.1f} von {m['MemTotal'] / 1048576:.0f} GB".replace(".", ",")
            neu["auslagerung"] = round(100 * (1 - m["SwapFree"] / m["SwapTotal"])) if m.get("SwapTotal") else 0
            p = shutil.disk_usage(Path.home())
            neu["platte"], neu["frei"] = round(100 * p.used / p.total), f"{p.free / 1e9:.0f} GB frei"
            with open("/proc/uptime") as f:
                neu["laeuft"] = int(float(f.read().split()[0]))
            neu["mittel"] = [round(x, 2) for x in os.getloadavg()]
        except (OSError, ValueError, KeyError, IndexError):
            return
        neu["f"], neu["verlaufgrad"] = alt["f"], alt["verlaufgrad"]
        will = {z["art"] for w in self.sichtbare() if w["art"] == "rechner" for z in w["o"]["zeilen"]}
        self.fuehle(will)
        if "prozesse" in will:
            neu["prozesszeit"] = prozesse()
            vorher, alles = alt.get("prozesszeit", {}), (takt[0][1] - alt["takt"][0][1] if alt["takt"] else 0) / max(1, len(takt) - 1)
            liste = [{"name": n, "last": round(100 * (z - vorher[p][1]) / alles) if p in vorher and alles else 0, "mb": round(mb)} for p, (n, z, mb) in neu["prozesszeit"].items()]
            neu["prozesse"] = sorted(liste, key=lambda x: (-x["last"], -x["mb"]))[:15]
        netz, jetzt = verkehr(), time.monotonic()
        neu["netz"] = {"summe": netz, "zeit": jetzt, "rein": 0, "raus": 0}
        if alt.get("netz") and jetzt > alt["netz"]["zeit"]:
            neu["netz"].update({k: max(0, round((netz[i] - alt["netz"]["summe"][i]) / (jetzt - alt["netz"]["zeit"]))) for i, k in enumerate(("rein", "raus"))})
        self.rechner_ = neu
        self.rechnerGeaendert.emit()

    @pyqtSlot()
    def fuehleAlles(self):
        """Beim Einstellen: einmal nachsehen, was dieser Rechner überhaupt messen kann."""
        self.alles_fuehlen = time.monotonic() + 3
        self.miss()

    def fuehle(self, will):
        """Liest in einem Hintergrundfaden die Fühler, die jemand sehen will. Dauert es länger als ein Takt, fällt der nächste aus."""
        will = {"grad" if z == "verlaufgrad" else "akku" if z == "strom" else z for z in will} & set(fuehler.ARTEN)
        if time.monotonic() < self.alles_fuehlen:
            will = set(fuehler.ARTEN)
        orte = {z["was"] for w in self.sichtbare() if w["art"] == "rechner" for z in w["o"]["zeilen"] if z["art"] == "laufwerk"}
        if self.fuehlt or not will and not orte:
            return
        self.fuehlt, vorher = True, self.rechner_["f"]

        def arbeit():
            try:
                aus = fuehler.miss(will, orte, vorher)
            except Exception as f:      # noqa: BLE001  Ein seltsamer Fühler darf die übrigen Werte nicht mitnehmen.
                print("rastona: Fühler ablesen misslang:", repr(f), file=sys.stderr)
                aus = {}
            self._gefuehlt.emit(aus)
        threading.Thread(target=arbeit, daemon=True).start()

    def gefuehlt(self, aus):
        self.fuehlt = False
        r = self.rechner_
        r["f"] = {**r["f"], **aus}
        if aus.get("grad") is not None:
            r["verlaufgrad"] = [*r["verlaufgrad"], aus["grad"]][-60:]
        self.rechnerGeaendert.emit()

    @pyqtSlot(str)
    def rechnerOrdner(self, kennung):
        """Ein Laufwerk oder Ordner für „Mein Rechner“; gezeigt wird, wie voll das Laufwerk ist, auf dem er liegt."""
        def da(code, aus, _f):
            pfad, w = aus.strip("\n"), self.finde(kennung)[2]
            if code == 0 and os.path.isdir(pfad) and w and all(z["was"] != pfad for z in w["o"]["zeilen"]):
                self.setze(kennung, "zeilen", [*w["o"]["zeilen"], {"art": "laufwerk", "was": pfad}])
            if not self.offen and w and not w["o"]["immer"]:
                self.k.zeige("zeit")
        self.k.befehle.los(["zenity", "--file-selection", "--directory", "--title=Laufwerk oder Ordner wählen"], da)


def prozesse():
    """Nummer -> (Name, verbrauchte Zeit, Speicher in MB)"""
    aus, seite = {}, os.sysconf("SC_PAGE_SIZE") / 1e6
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open(f"/proc/{p}/stat") as f:
                    vorn, hinten = f.read().rsplit(")", 1)
                w = hinten.split()
                aus[p] = vorn.split("(", 1)[1], int(w[11]) + int(w[12]), int(w[21]) * seite
            except (OSError, ValueError, IndexError):       # schon zu Ende
                pass
    return aus


def verkehr():
    """Empfangene und gesendete Bytes aller echten Netzkarten; virtuelle Netze zählten sonst doppelt."""
    rein = raus = 0
    try:
        for z in Path("/proc/net/dev").read_text().splitlines()[2:]:
            name, w = z.split(":", 1)
            if os.path.exists(f"/sys/class/net/{name.strip()}/device"):
                w = w.split()
                rein, raus = rein + int(w[0]), raus + int(w[8])
    except (OSError, ValueError, IndexError):
        pass
    return rein, raus
