"""„Fresser“: zeigt als Kachelbild, was den Speicherplatz, den Arbeitsspeicher und den Prozessor füllt. Vorbild ist Disktree aus Omarchy.

Gemessen wird in Hintergrundfäden (messen.py). In QML heißt dieses Objekt „D“, weil es sich die Bausteine mit „Dateien“ teilt.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QRect, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtQml import QJSValue, QQmlApplicationEngine

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import bilder, dateiarbeit, dateibilder, dateiverwalter, design, einstellungen, messen, programme, skins, zuruf  # noqa: E402
from .dateien import MONATE, groesse, zahl  # noqa: E402
from .modell import Zeilen  # noqa: E402

BUSNAME, BUSPFAD = "io.github.mcullmann.Rastona.Fresser", "/io/github/mcullmann/Rastona/Fresser"
BUSXML = f"""<node><interface name="{BUSNAME}"><method name="Oeffne"><arg type="as" direction="in"/></method></interface></node>"""
SEITEN = {"platte": "platte", "speicher": "platte", "speicherplatz": "platte", "ram": "ram", "arbeitsspeicher": "ram", "cpu": "cpu", "prozessor": "cpu"}
VORGABEN = {"seite": "platte", "fenster": [1120, 720], "was": "groesse", "farbe": "art", "tief": 2, "teile": False}
# Kacheln nach Alter: bis zu wie vielen Jahren, Name, Farbe. Ohne Rot, das heißt schon „vorgemerkt“.
ALTER = ((1 / 12, "diesen Monat", "#2f9e62"), (.5, "halbes Jahr", "#17a2a8"), (1, "ein Jahr", "#3b7ff0"), (3, "drei Jahre", "#8a5cf0"), (float("inf"), "älter", "#7b8794"))
FARBEN = {a: dateibilder.GRUPPEN[a][0] for a in messen.ARTEN}
ARTNAMEN = {"bild": "Bilder", "film": "Videos", "musik": "Musik", "dokument": "Dokumente", "archiv": "Gepacktes", "code": "Text und Code", "programm": "Programmteile", "sonst": "Anderes"}
FUGE = 4                # Punkte zwischen zwei Kacheln
KLEINSTE = 620          # Fläche in Punkten, ab der sich eine eigene Kachel lohnt
HOECHSTENS = 420        # Kacheln auf einmal
LEISTE = 25             # Höhe der Überschrift einer Kachel, die weitere enthält


def prozent(x):
    return f"{x:.0f} %" if x >= 9.95 or x < .05 else f"{x:.1f} %".replace(".", ",")


def seit(t):
    """Wann zuletzt etwas geändert wurde, ungefähr."""
    if not t:
        return ""
    z = time.localtime(t)
    return f"{MONATE[z.tm_mon - 1]} {z.tm_year}"


def laufwerke(text=None):
    """Eingehängte echte Laufwerke, jedes einmal: [(Ordner, Gerät)]"""
    if text is None:
        try:
            text = Path("/proc/self/mounts").read_text("utf-8", "surrogateescape")
        except OSError:
            return []
    aus, da = [], set()
    for z in text.splitlines():
        geraet, ort, art = z.split(" ")[:3]
        ort = ort.replace("\\040", " ")
        if geraet.startswith("/dev/") and not geraet.startswith("/dev/loop") and art not in ("squashfs", "iso9660") and geraet not in da and not ort.startswith(("/boot", "/efi", "/snap")):
            da.add(geraet)
            aus.append((ort, geraet))
    return aus


class Fensterliste:
    """Welche Fenster gehören zu welchem Vorgang? Fehlt der Bildschirm X11, gibt es eben keine."""

    kennt_vorgang = False       # Der Bildschirm selbst weiß, welcher Vorgang ein Fenster geöffnet hat

    def __init__(self):
        try:
            from Xlib import display
            self.d = display.Display()
            if self.d.has_extension("X-Resource") and (v := self.d.res_query_version(1, 2)) and (v.server_major, v.server_minor) >= (1, 2):
                self.kennt_vorgang = True
            self.wurzel = self.d.screen().root
        except Exception:       # noqa: BLE001  python-xlib meldet hier viele verschiedene Fehler
            self.d = None

    def lies(self):
        aus = {}
        if not self.d:
            return aus
        from Xlib import X, error
        liste = self.wurzel.get_full_property(self.d.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
        for nr in liste.value if liste else []:
            if p := self.vorgang(int(nr)):
                aus.setdefault(p, []).append(int(nr))
                continue
            try:
                p = self.d.create_resource_object("window", nr).get_full_property(self.d.intern_atom("_NET_WM_PID"), X.AnyPropertyType)
            except error.XError:
                continue
            if p and len(p.value):
                aus.setdefault(int(p.value[0]), []).append(int(nr))
        return aus

    def vorgang(self, nr):
        """Abgeschottete Programme (Flatpak) nennen in _NET_WM_PID eine Nummer, die nur bei ihnen gilt. Der Bildschirm kennt die richtige."""
        if not self.kennt_vorgang:
            return 0
        from Xlib import error
        from Xlib.ext import res
        try:
            for i in self.d.res_query_client_ids([{"client": nr, "mask": res.LocalClientPIDMask}]).ids:
                if i.spec.mask & res.LocalClientPIDMask and len(i.value):
                    return int(i.value[0])
        except error.XError:
            pass
        return 0

    def bitte(self, nr, was):
        """was: _NET_CLOSE_WINDOW oder _NET_ACTIVE_WINDOW"""
        from Xlib import X
        from Xlib.protocol import event
        w = self.d.create_resource_object("window", nr)
        daten = [0, 2, 0, 0, 0] if was == "_NET_CLOSE_WINDOW" else [2, 0, 0, 0, 0]
        self.wurzel.send_event(event.ClientMessage(window=w, client_type=self.d.intern_atom(was), data=(32, daten)), event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        self.d.flush()


class Wegwerfen(dateiarbeit.Auftrag):
    """In den Papierkorb, aber nur, was beim Messen schon dort lag: Unter demselben Namen kann inzwischen etwas anderes liegen."""

    def __init__(self, nach_pfad, **mehr):
        super().__init__("papierkorb", [Gio.File.new_for_path(p) for p in nach_pfad], **mehr)
        self.ausweise = {p: k.ausweis for p, k in nach_pfad.items()}

    def _papierkorb(self, q):
        try:
            s = os.lstat(q.get_path())
        except OSError:
            s = None        # den Grund nennt gleich der Papierkorb selbst
        if s and (s.st_dev, s.st_ino) != self.ausweise[q.get_path()]:
            raise GLib.Error.new_literal(Gio.io_error_quark(), "Hier liegt inzwischen etwas anderes. Miss noch einmal, bevor du es wegwirfst.", Gio.IOErrorEnum.FAILED)
        super()._papierkorb(q)


class Fresser(QObject):
    skinGeaendert = pyqtSignal()
    werteGeaendert = pyqtSignal()
    standGeaendert = pyqtSignal()
    wahlGeaendert = pyqtSignal()
    ortGeaendert = pyqtSignal()
    meldung = pyqtSignal(str, bool)
    nachVorn = pyqtSignal()
    _ruf = pyqtSignal(object)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._ruf.connect(lambda f: f(), Qt.ConnectionType.QueuedConnection)
        self.datei = einstellungen.ordner() / "fresser.json"
        self.e = json.loads(json.dumps(VORGABEN))
        try:
            for k, v in json.loads(self.datei.read_text("utf-8")).items():
                if k in VORGABEN and type(v) is type(VORGABEN[k]):
                    self.e[k] = v
        except (OSError, ValueError, AttributeError):
            pass
        if self.e["seite"] not in ("platte", "ram", "cpu") or self.e["was"] not in ("groesse", "laenge", "anzahl") or self.e["farbe"] not in ("art", "alter"):
            self.e = json.loads(json.dumps(VORGABEN))
        if len(self.e["fenster"]) != 2 or not all(type(x) is int and x > 300 for x in self.e["fenster"]):
            self.e["fenster"] = list(VORGABEN["fenster"])
        self.e["tief"] = min(max(self.e["tief"], 1), 4)
        self.speichern = QTimer(self, singleShot=True, interval=400)
        self.speichern.timeout.connect(self.speichere)
        self.schrift = design.schriftart()
        self.bastler = False
        self.lies_skin()
        ordner = einstellungen.ordner()
        ordner.mkdir(parents=True, exist_ok=True)
        self.skinuhr = QTimer(self, singleShot=True, interval=250)
        self.skinuhr.timeout.connect(self.lies_skin)
        self.skinwache = Gio.File.new_for_path(str(ordner)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.skinwache.connect("changed", lambda _m, f, g, *_: any(x and x.get_basename() == "einstellungen.json" for x in (f, g)) and self.skinuhr.start())

        self.modell = Zeilen(["id", "x", "y", "b", "h", "name", "text", "farbe", "bild", "ebene", "ordner", "grund", "kopf", "still", "kann"], self)
        self.liste = Zeilen(["id", "name", "text", "bild", "farbe", "ordner", "wo"], self)
        self.breite = self.hoehe = 0
        self.wahl_, self.marken = "", []
        # Festplatte
        self.messung, self.hier, self.knoten, self.naechste = None, None, {}, 1
        self.takt = QTimer(self, interval=600)
        self.takt.timeout.connect(self.zeige)
        self.wirft, self.ruecknahme = None, []     # Rücknahmen: (Schritte, Knoten, Messung), das Jüngste zuletzt
        self.holt, self.nochmal = False, 0
        # Programme
        self.vorgaenge, self.gruppen, self.folge, self.glatt = messen.Vorgaenge(), {}, [], {}
        p = programme.Programme()
        self.nenne = messen.benenner(p.alle, p.zuordnung)
        self.fensterliste, self.fenster_ = Fensterliste(), {}
        self.misst_vorgaenge, self.haengt = False, ""
        self.herz = QTimer(self, interval=2000)
        self.herz.timeout.connect(self.miss_vorgaenge)
        self.besondere = [d for d in (GLib.get_user_special_dir(getattr(GLib.UserDirectory, a)) for a in dir(GLib.UserDirectory) if a.startswith("DIRECTORY_")) if d]

    def rufe(self, f):
        """Führt f im Faden der Oberfläche aus."""
        self._ruf.emit(f)

    # ------------------------------------------------------------ Aussehen und Merken
    def lies_skin(self):
        e = einstellungen.Einstellungen()
        alle = skins.alle_skins()
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        f = dateiverwalter.farben(s)
        self.farben_ = {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": s["werte"]["tempo"], "schrift": self.schrift, "ordner": f["akzent"]}
        an = e["system"].get("rastona.erweitert") is True
        if an != self.bastler:
            self.bastler = an
            self.werteGeaendert.emit()
        self.skinGeaendert.emit()

    farben = pyqtProperty("QVariant", lambda s: s.farben_, notify=skinGeaendert)
    werte = pyqtProperty("QVariant", lambda s: {**s.e, "bastler": s.bastler}, notify=werteGeaendert)
    ordnerfarben = pyqtProperty("QVariant", lambda s: {}, constant=True)
    kacheln = pyqtProperty(QObject, lambda s: s.modell, constant=True)

    @pyqtSlot(str, "QVariant")
    def setze(self, k, v):
        v = v.toVariant() if isinstance(v, QJSValue) else v
        if k in VORGABEN and isinstance(VORGABEN[k], int) and not isinstance(VORGABEN[k], bool):
            v = int(v)
        if k == "fenster":
            v = [int(x) for x in v]
        if k not in VORGABEN or self.e[k] == v:
            return
        self.e[k] = v
        self.speichern.start()
        self.werteGeaendert.emit()
        self.zeige()

    def speichere(self):
        try:
            einstellungen.sichere(self.datei, self.e)
        except OSError as e:
            print("rastona: Einstellungen von Fresser nicht gespeichert:", e)

    # ------------------------------------------------------------ Seiten
    @pyqtSlot(str)
    def zeigeSeite(self, s):
        if s != self.e["seite"]:
            self.wahl_ = ""
            self.setze("seite", s)
        if s == "platte" and not self.messung:
            self.miss(str(Path.home()))
        self.zeige()

    @pyqtSlot(float, float)
    def lege(self, b, h):
        """Die Fläche für die Kacheln hat eine neue Größe."""
        if b > 40 and h > 40 and (b, h) != (self.breite, self.hoehe):
            self.breite, self.hoehe = b, h
            self.zeige()

    def zeige(self):
        if self.breite:
            self.modell.setze(self.kacheln_platte() if self.e["seite"] == "platte" else self.kacheln_programme())
        self.liste.setze(self.lies_groesste())
        self.standGeaendert.emit()
        self.wahlGeaendert.emit()

    @staticmethod
    def kachel(kennung, r, name, text, farbe, ebene=0, **mehr):
        x, y, b, h = r
        return {"id": kennung, "x": x + FUGE / 2, "y": y + FUGE / 2, "b": max(b - FUGE, 1), "h": max(h - FUGE, 1), "name": name, "text": text, "farbe": farbe, "ebene": ebene,
                "bild": "", "ordner": False, "grund": "", "kopf": False, "still": False, "kann": True, **mehr}

    # ------------------------------------------------------------ Speicherplatz
    @pyqtSlot(str)
    def miss(self, ort):
        if self.messung:
            self.messung.halt = True
        self.messung = m = messen.Messung(ort)
        self.hier, self.knoten, self.marken, self.wahl_ = m.wurzel, {}, [], ""
        self.ruecknahme = [(schritte, [], None) for schritte, _, _ in self.ruecknahme]     # die alten Kacheln braucht niemand mehr

        def arbeit():
            fehler = None
            try:
                m.lies()
            except Exception as f:      # noqa: BLE001  Der Faden darf nicht still verschwinden, sonst mäße das Fenster ewig.
                fehler = f
            self.rufe(lambda: self.gemessen(m, fehler))
        threading.Thread(target=arbeit, daemon=True).start()
        self.takt.start()
        self.zeige()
        self.ortGeaendert.emit()

    def gemessen(self, m, fehler):
        if fehler:
            print("rastona: Messen abgebrochen:", repr(fehler), file=sys.stderr)
        if m is self.messung:
            self.takt.stop()
            m.fertig = True
            self.zeige()
            if fehler:
                self.meldung.emit("Beim Messen ging etwas schief. Das Bild ist nicht vollständig.", False)

    @pyqtSlot()
    def halteAn(self):
        if self.messung:
            self.messung.halt = True

    @pyqtSlot()
    def neuMessen(self):
        if self.e["seite"] == "platte":
            self.miss(self.messung.ort if self.messung else str(Path.home()))
        else:
            self.miss_vorgaenge()

    @pyqtProperty("QVariant", notify=ortGeaendert)
    def orte(self):
        jetzt = self.messung.ort if self.messung else ""
        aus = [{"ort": str(Path.home()), "name": "Meine Dateien", "zeichen": "heim"}, {"ort": "/", "name": "Ganzer Rechner", "zeichen": "monitor"}]
        aus += [{"ort": o, "name": os.path.basename(o) or o, "zeichen": "platte"} for o, _ in laufwerke() if o not in ("/", str(Path.home()))]
        if jetzt and jetzt not in [o["ort"] for o in aus]:
            aus.append({"ort": jetzt, "name": messen.zeigbar(os.path.basename(jetzt) or jetzt), "zeichen": "ordner"})
        return [{**o, "an": o["ort"] == jetzt} for o in aus]

    def nummer(self, k):
        if not k.nr:
            k.nr = self.naechste
            self.naechste += 1
        self.knoten[k.nr] = k
        return str(k.nr)

    def finde(self, kennung):
        return self.knoten.get(int(kennung)) if kennung.isdigit() else None

    def name(self, k):
        """Versteckte Ordner heißen für Laien nach dem, was darin liegt; Experten sehen den echten Namen."""
        if not self.bastler and k.eltern and k.ordner:
            wort = "Papierkorb" if messen.MUELL.match(k.name) else messen.VERSTAENDLICH.get(os.path.relpath(k.pfad(), Path.home())) if k.name[0] == "." or k.name in ("Trash", "share", "state") else None
            if wort:
                return wort
        return messen.zeigbar(k.name)

    def masstext(self, wert):
        return zahl(wert, "Datei", "Dateien") if self.e["was"] == "anzahl" and self.bastler else groesse(wert)

    def kacheln_platte(self):
        aus, was, tief = [], self.e["was"] if self.bastler else "groesse", self.e["tief"] if self.bastler else VORGABEN["tief"]
        alter = self.bastler and self.e["farbe"] == "alter"
        jetzt, stelle = time.time(), {"groesse": 0, "laenge": 1, "anzahl": 2}[was]

        def ton(k):
            if not alter:
                return FARBEN[k.art]
            jahre = max(0, jetzt - k.zeit) / 31_557_600
            return next(farbe for bis, _, farbe in ALTER if jahre < bis)

        def fuelle(knoten, r, ebene, grund):
            x, y, b, h = r
            alle = sorted(((k.wert(was), i, k) for i, k in enumerate(list(knoten.kinder)) if k.wert(was) > 0), key=lambda t: (-t[0], t[1]))
            summe = sum(t[0] for t in alle) + knoten.rest[stelle]
            if not summe:
                return
            noetig = summe * KLEINSTE / (b * h)
            gross = [t for t in alle if t[0] >= noetig][:max(4, HOECHSTENS - len(aus))]
            klein = summe - sum(t[0] for t in gross)
            anzahl = knoten.rest[2] + sum(k.anzahl for _, _, k in alle[len(gross):])
            werte = [t[0] for t in gross] + ([klein] if klein > 0 else [])
            for i, p in enumerate(messen.kacheln(werte, x, y, b, h)):
                if i == len(gross):
                    if p[2] * p[3] > 250:
                        aus.append(self.kachel("klein" + self.nummer(knoten), p, "Kleinkram", f"{self.masstext(klein)} in {zahl(anzahl, 'Datei', 'Dateien')}" if anzahl else self.masstext(klein), "#8391a1", ebene, still=True, kann=False))
                    continue
                k = gross[i][2]
                warum = grund or k.grund
                innen = k.ordner and k.kinder and ebene + 1 < tief and p[2] > 84 and p[3] > 72 and len(aus) < HOECHSTENS
                aus.append(self.kachel(self.nummer(k), p, self.name(k), self.masstext(gross[i][0]), ton(k), ebene, ordner=k.ordner, grund=k.grund, kopf=bool(innen)))
                if innen:
                    fuelle(k, (p[0] + FUGE, p[1] + LEISTE, p[2] - 2 * FUGE, p[3] - LEISTE - FUGE), ebene + 1, warum)
        if self.hier:
            fuelle(self.hier, (0, 0, self.breite, self.hoehe), 0, "")
        return aus

    @pyqtProperty("QVariant", notify=ortGeaendert)
    def weg(self):
        aus, k = [], self.hier
        while k:
            aus.insert(0, {"id": self.nummer(k), "name": self.name(k) if k.eltern else next((o["name"] for o in self.orte if o["an"]), k.name)})
            k = k.eltern
        return aus

    @pyqtSlot(str)
    def hinein(self, kennung):
        k = self.finde(kennung)
        if not k or self.e["seite"] != "platte":
            return
        if k.ordner and (k.kinder or k.rest[2]):
            if not k.kinder:
                self.meldung.emit("Darin ist nur Kleinkram.", False)
                return
            self.hier, self.wahl_ = k, ""
            self.zeige()
            self.ortGeaendert.emit()
        elif not k.ordner:
            self.zeigeInDateien(kennung)

    @pyqtSlot(result=bool)
    def hoch(self):
        if self.e["seite"] != "platte" or not self.hier or not self.hier.eltern:
            return False
        self.wahl_, self.hier = str(self.hier.nr), self.hier.eltern
        self.zeige()
        self.ortGeaendert.emit()
        return True

    @pyqtSlot(str)
    def zeigeInDateien(self, kennung):
        k = self.finde(kennung)
        if k:
            self.starte("dateien", *([] if k.ordner else ["--zeige"]), k.pfad())

    @pyqtSlot()
    def zeigePapierkorb(self):
        self.starte("dateien", "trash:///")

    @staticmethod
    def starte(*a):
        subprocess.Popen([*zuruf.rastona(), *a], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    # ---- Wegwerfen
    @pyqtSlot(str)
    def merke(self, kennung):
        """Zum Wegwerfen vormerken oder wieder loslassen. Steckt etwas in einem vorgemerkten Ordner, zählt der Ordner."""
        k = self.finde(kennung)
        if not k:
            return
        if k in self.marken:
            self.marken = [x for x in self.marken if x is not k]
        elif grund := self.schutz(k):
            self.meldung.emit(grund, False)
        elif any(self.liegt_in(k, m) for m in self.marken):
            self.meldung.emit("Der Ordner darüber ist schon vorgemerkt.", False)
        else:
            self.marken = [m for m in self.marken if not self.liegt_in(m, k)] + [k]
        self.wahlGeaendert.emit()

    @staticmethod
    def liegt_in(k, ordner):
        while k := k.eltern:
            if k is ordner:
                return True
        return False

    def schutz(self, k):
        return "Diesen Ordner siehst du dir gerade an." if not k.eltern else messen.gesperrt(k.pfad(), self.besondere)

    @pyqtProperty("QVariant", notify=wahlGeaendert)
    def vorgemerkt(self):
        return {"ids": [str(k.nr) for k in self.marken], "zahl": len(self.marken), "summe": groesse(sum(k.groesse for k in self.marken)),
                "namen": [self.name(k) for k in self.marken[:6]], "wirft": self.wirft is not None}

    @pyqtSlot()
    def vergissMarken(self):
        self.marken = []
        self.wahlGeaendert.emit()

    @pyqtSlot(str)
    def wirfWeg(self, kennung):
        """In den Papierkorb: das Vorgemerkte, ohne Vorgemerktes die gewählte Kachel. Endgültig gelöscht wird hier nie."""
        einzeln = self.finde(kennung)
        was = list(self.marken) or ([einzeln] if einzeln else [])
        if not was or self.wirft:
            return
        for k in was:
            if grund := self.schutz(k):
                self.meldung.emit(grund, False)
                return
        nach_pfad, probleme = {k.pfad(): k for k in was}, []

        def frage(a, daten):        # beantwortet sofort: überspringen, nie endgültig löschen
            probleme.append(daten.get("text") or "Auf diesem Laufwerk gibt es keinen Papierkorb. Lösche es in „Dateien“.")
            a.antworte("nein")
        a = Wegwerfen(nach_pfad, frage=frage, fertig=lambda a: self.rufe(lambda: self.weggeworfen(a, nach_pfad, probleme)))
        self.wirft = a
        self.wahlGeaendert.emit()
        a.start()

    def weggeworfen(self, a, nach_pfad, probleme):
        self.wirft = None
        fort = [nach_pfad[s[1].get_path()] for s in a.zurueck if s[1].get_path() in nach_pfad]
        for k in fort:
            messen.Messung.nimm_weg(k)
        self.marken = [k for k in self.marken if k not in fort]
        if fort:
            self.ruecknahme, self.wahl_ = self.ruecknahme[-29:] + [(a.zurueck, fort, self.messung)], ""
        self.zeige()
        if probleme or a.fehler:
            self.meldung.emit(probleme[0] if probleme else a.fehler, False)
        elif fort:
            self.meldung.emit(f"{groesse(sum(k.groesse for k in fort))} liegen im Papierkorb. Leere ihn, dann wird der Platz frei.", True)

    @pyqtSlot()
    def nimmZurueck(self):
        if self.holt:       # nacheinander, sonst käme der Inhalt vor seinem Ordner zurück
            self.nochmal += 1
            return
        if not self.ruecknahme:
            self.meldung.emit("Es gibt nichts, was man rückgängig machen kann.", False)
            return
        self.holt = True
        schritte, knoten, messung = self.ruecknahme.pop()

        def fertig(a):
            self.holt = False
            zeige_ergebnis(a)
            if self.nochmal:
                self.nochmal -= 1
                if self.ruecknahme:
                    self.nimmZurueck()

        def zeige_ergebnis(a):
            if a.fehler or fehler or a.abgebrochen:
                self.meldung.emit((fehler or [a.fehler])[0], False)
                self.neuMessen()        # was genau zurückkam, weiß nur die Platte
                return
            if a.daneben:
                self.meldung.emit(dateiarbeit.daneben(a), False)
                self.neuMessen()
                return
            if messung is self.messung:
                for k in knoten:
                    messen.Messung.lege_zurueck(k)
                self.zeige()
            else:
                self.neuMessen()
            self.meldung.emit("Alles wieder da.", False)
        fehler = []

        def frage(a, daten):
            fehler.append(daten.get("text", "Das ließ sich nicht zurückholen."))
            a.antworte("nein")
        dateiarbeit.Zuruecknehmen(schritte, frage=frage, fertig=lambda a: self.rufe(lambda: fertig(a))).start()

    # ------------------------------------------------------------ Arbeitsspeicher und Prozessor
    def miss_vorgaenge(self):
        """Läuft auch, wenn das Bild der Platte vorn ist: Oben stehen immer alle drei Füllstände."""
        if self.misst_vorgaenge:
            return
        self.misst_vorgaenge = True

        def arbeit():
            try:
                aus = self.vorgaenge.miss()
            except Exception as f:      # noqa: BLE001
                print("rastona: Programme nicht lesbar:", repr(f), file=sys.stderr)
                aus = None
            self.rufe(lambda: self.vorgaenge_da(aus))
        threading.Thread(target=arbeit, daemon=True).start()

    def vorgaenge_da(self, liste):
        self.misst_vorgaenge = False
        if liste is None:
            return
        neu = {}
        for g in liste:
            alt = self.glatt.get(g["id"])
            g["ruhig"] = g["last"] if alt is None else alt * .55 + g["last"] * .45      # sonst zappelt das Bild
            g["name"], g["bild"] = self.nenne(g["programm"])
            neu[g["id"]] = g
        self.gruppen, self.glatt = neu, {k: g["ruhig"] for k, g in neu.items()}
        self.fenster_ = self.fensterliste.lies()
        if self.haengt and not self.lebende(self.haengt):
            self.haengt = ""
        if self.e["seite"] == "platte":
            self.standGeaendert.emit()
        else:
            self.zeige()

    def kacheln_programme(self):
        ram, zahlen = self.e["seite"] == "ram", self.vorgaenge.zahlen
        if not self.gruppen or not zahlen:
            return []
        feld = "ram" if ram else "ruhig"
        text = (lambda w: groesse(w)) if ram else prozent
        werte = {k: g[feld] for k, g in self.gruppen.items() if not g["system"] and g[feld] > 0}
        system = {k: g[feld] for k, g in self.gruppen.items() if g["system"] and g[feld] > 0}
        aus, b, h = [], self.breite, self.hoehe
        if ram:         # links das Belegte, rechts das Freie
            belegt = max(zahlen["ram"] - zahlen["frei"], 1)
            rest = belegt - sum(werte.values()) - sum(system.values())
            if rest > 0:
                system["kern"] = rest
            anteil = max(belegt / max(zahlen["ram"], 1), .65)     # Ist fast alles frei, blieben die Programme sonst winzig; genau zeigt es der Balken oben
            if b * (1 - anteil) > 30:
                b *= anteil
                aus.append(self.kachel("frei", (b, 0, self.breite - b, h), "Frei", text(zahlen["frei"]), "#8391a1", still=True, kann=False))
        summe = sum(werte.values()) + sum(system.values())
        if summe < (1 if ram else .3):
            return aus
        noetig = summe * KLEINSTE * 1.6 / (b * h)
        klein = {k for k, w in werte.items() if w < noetig}
        alle = {k: w for k, w in werte.items() if k not in klein}
        if klein:
            alle["kleine"] = sum(werte[k] for k in klein)
        if sum(system.values()) > 0:
            alle["system"] = sum(system.values())
        self.folge = messen.ruhig_geordnet(alle, self.folge)
        for k, p in zip(self.folge, messen.kacheln([alle[k] for k in self.folge], 0, 0, b, h)):
            if k == "kleine":
                aus.append(self.kachel(k, p, "Kleine Programme", f"{text(alle[k])} in {len(klein)}", "#8391a1", still=True, kann=False))
            elif k == "system":
                innen = p[2] > 120 and p[3] > 90
                aus.append(self.kachel(k, p, "Dein System", text(alle[k]), "#7b8794", kopf=innen, kann=False))
                if innen:
                    r = (p[0] + FUGE, p[1] + LEISTE, p[2] - 2 * FUGE, p[3] - LEISTE - FUGE)
                    gross = sorted((x for x in system if system[x] * r[2] * r[3] / alle[k] > KLEINSTE * 1.6), key=lambda x: -system[x])
                    rest = alle[k] - sum(system[x] for x in gross)
                    for x, q in zip([*gross, "systemrest"], messen.kacheln([*(system[x] for x in gross), *([rest] if rest > 0 else [])], *r)):
                        name = {"kern": "Linux selbst", "systemrest": "Kleine Helfer"}.get(x) or self.gruppen[x]["name"]
                        aus.append(self.kachel(x, q, name, text(system.get(x, rest)), "#7b8794", 1, still=True, kann=x in self.gruppen))
            else:
                g = self.gruppen[k]
                anteil = alle[k] / (zahlen["ram"] if ram else 100)
                aus.append(self.kachel(k, p, g["name"], text(alle[k]), "#e5484d" if anteil > (.3 if ram else .5) else "#f0872c" if anteil > (.12 if ram else .2) else self.farben_["akzent"], bild=self.programmbild(g["bild"])))
        return aus

    def programmbild(self, name):
        return dateibilder.programmbild(name) if name else ""

    def lebende(self, kennung):
        g = self.gruppen.get(kennung)
        return [t for t in g["teile"] if t["meins"] and messen.lebt(t["nr"], t["start"])] if g else []

    def fenster_von(self, g):
        return [n for t in g["teile"] for n in self.fenster_.get(t["nr"], [])]

    @pyqtSlot(str)
    def zumFenster(self, kennung):
        g = self.gruppen.get(kennung)
        for n in self.fenster_von(g)[:1] if g else []:
            self.fensterliste.bitte(n, "_NET_ACTIVE_WINDOW")

    @pyqtSlot(str, bool)
    def beende(self, kennung, sofort):
        """Bittet ein Programm zu gehen: über sein Fenster, damit es nach Ungespeichertem fragen kann, sonst mit SIGTERM."""
        g = self.gruppen.get(kennung)
        if not g or g["system"]:
            return
        fenster = self.fenster_von(g)
        if fenster and not sofort:
            for n in fenster:
                self.fensterliste.bitte(n, "_NET_CLOSE_WINDOW")
        else:
            self.sende([t for t in self.lebende(kennung)], signal.SIGKILL if sofort else signal.SIGTERM)
        QTimer.singleShot(600, self.miss_vorgaenge)
        QTimer.singleShot(200 if sofort else 3500, lambda: self.sieh_nach(kennung, g["name"]))

    @pyqtSlot(str, int, bool)
    def beendeTeil(self, kennung, nr, sofort):
        g = self.gruppen.get(kennung)
        if g and not g["system"]:
            self.sende([t for t in self.lebende(kennung) if t["nr"] == nr], signal.SIGKILL if sofort else signal.SIGTERM)
            QTimer.singleShot(500, self.miss_vorgaenge)

    def sende(self, teile, was):
        for t in teile:
            if t["nr"] != os.getpid() and messen.lebt(t["nr"], t["start"]):
                try:
                    os.kill(t["nr"], was)
                except OSError as f:
                    self.meldung.emit(f"Das ging nicht: {f.strerror}", False)

    def sieh_nach(self, kennung, name):
        self.haengt = kennung if self.lebende(kennung) else ""
        if not self.haengt:
            self.meldung.emit(f"„{name}“ ist beendet.", False)
            if self.wahl_ == kennung:
                self.wahl_ = ""
        self.wahlGeaendert.emit()

    # ------------------------------------------------------------ Auswahl und Angaben für die Seite
    @pyqtSlot(str)
    def waehle(self, kennung):
        self.wahl_ = kennung
        self.wahlGeaendert.emit()

    @pyqtSlot(str)
    def zeigeStelle(self, kennung):
        """Aus der Liste der Vorschläge: den Ordner darum herum zeigen und die Stelle markieren."""
        k = self.finde(kennung)
        if k and k.eltern:
            self.hier, self.wahl_ = k.eltern, kennung
            self.zeige()
            self.ortGeaendert.emit()

    @pyqtProperty(str, notify=wahlGeaendert)
    def wahl(self):
        return self.wahl_

    @pyqtProperty("QVariant", notify=wahlGeaendert)
    def angaben(self):
        """Was rechts zur gewählten Kachel steht; None ohne Auswahl."""
        if self.e["seite"] == "platte":
            k = self.finde(self.wahl_)
            if not k or not k.eltern:
                return None
            oben = self.messung.wurzel.groesse or 1
            return {"id": self.wahl_, "name": self.name(k), "bild": "", "ordner": k.ordner, "farbe": FARBEN[k.art], "gross": groesse(k.groesse), "schutz": self.schutz(k),
                    "zeilen": [["Anteil", prozent(100 * k.groesse / oben)]] + ([["Inhalt", zahl(k.anzahl, "Datei", "Dateien")]] if k.ordner else []) + [["Meistens", ARTNAMEN[k.art]] if k.ordner else ["Art", ARTNAMEN[k.art]],
                               ["Geändert", seit(k.zeit)]] + ([["Länge", groesse(k.laenge)]] if self.bastler else []),
                    "pfad": messen.zeigbar(k.pfad()), "hinweis": messen.GRUENDE.get(self.grund_von(k), "") or ("" if self.schutz(k) else messen.warnung(k.pfad())), "hinein": k.ordner and bool(k.kinder), "teile": []}
        g = self.gruppen.get(self.wahl_)
        if not g:
            hinweis = {"frei": "Diesen Speicher kann jedes Programm sofort haben. Einen Teil nutzt Linux bis dahin als schnelle Ablage.", "kern": "Linux selbst und Speicher, der zu keinem Programm gehört.",
                       "system": "Das braucht dein Rechner, um zu laufen: Bildschirm, Ton, Netz und kleine Helfer."}.get(self.wahl_)
            z = next((z for z in self.modell.zeilen if z["id"] == self.wahl_), None)
            return {"id": self.wahl_, "name": z["name"], "bild": "", "gross": z["text"], "farbe": z["farbe"], "zeilen": [], "hinweis": hinweis, "schutz": "", "system": True, "teile": []} if z and hinweis else None
        ram = self.e["seite"] == "ram"
        return {"id": self.wahl_, "name": g["name"], "bild": self.programmbild(g["bild"]), "farbe": self.farben_["akzent"], "gross": groesse(g["ram"]) if ram else prozent(g["ruhig"]),
                "zeilen": [["Prozessor", prozent(g["ruhig"])] if ram else ["Arbeitsspeicher", groesse(g["ram"])], ["Läuft in", zahl(len(g["teile"]), "Teil", "Teilen")]],
                "hinweis": "Das gehört zu deinem System und bleibt besser an." if g["system"] else "Das Programm läuft noch. Vielleicht fragt es dich gerade etwas." if self.haengt == self.wahl_ else "",
                "system": g["system"], "fenster": not g["system"] and bool(self.fenster_von(g)), "haengt": self.haengt == self.wahl_, "schutz": "", "pfad": "",
                "teile": [{"nr": t["nr"], "text": groesse(t["ram"]) if ram else prozent(t["last"]), "zeile": t["zeile"], "meins": t["meins"] and not g["system"]} for t in g["teile"][:40]] if self.bastler else []}

    def grund_von(self, k):
        while k:
            if k.grund:
                return k.grund
            k = k.eltern
        return ""

    groesste = pyqtProperty(QObject, lambda s: s.liste, constant=True)

    def lies_groesste(self):
        """Die Liste rechts, solange nichts gewählt ist."""
        if self.e["seite"] == "platte":
            return [{"id": self.nummer(k), "name": self.name(k), "text": groesse(k.groesse), "bild": "", "farbe": FARBEN[k.art], "ordner": k.ordner,
                     "wo": (self.name(k.eltern) if k.eltern.eltern else "") if not k.grund else {"korb": "Leeren macht Platz", "zwischen": "Zwischenspeicher", "bausteine": "Bausteine"}[k.grund]} for k in self.messung.vorschlaege()] if self.messung else []
        feld, text = ("ram", groesse) if self.e["seite"] == "ram" else ("ruhig", prozent)
        liste = sorted((g for g in self.gruppen.values() if not g["system"] and g[feld] > (5e6 if feld == "ram" else .1)), key=lambda g: -g[feld])[:8]
        return [{"id": g["id"], "name": g["name"], "text": text(g[feld]), "bild": self.programmbild(g["bild"]), "farbe": self.farben_["akzent"], "ordner": False, "wo": ""} for g in liste]

    @pyqtProperty(QRect, constant=True)
    def frei(self):
        """Der Bildschirm ohne Leisten. Bei mehreren Bildschirmen kennt Qt die Leisten nicht, dann ist es der ganze."""
        return QGuiApplication.primaryScreen().availableGeometry()

    @pyqtProperty("QVariant", notify=standGeaendert)
    def stand(self):
        z, m = self.vorgaenge.zahlen, self.messung
        try:
            s = os.statvfs(m.ort if m else Path.home())
            voll, frei = 1 - s.f_bavail / max(s.f_blocks - s.f_bfree + s.f_bavail, 1), s.f_bavail * s.f_frsize
        except OSError:
            voll, frei = 0, 0
        belegt = 1 - z["frei"] / z["ram"] if z.get("ram") else 0
        return {"platte": {"voll": voll, "text": groesse(frei) + " frei"}, "ram": {"voll": belegt, "text": groesse(z["frei"]) + " frei" if z.get("ram") else ""},
                "cpu": {"voll": z.get("last", 0) / 100, "text": prozent(z.get("last", 0))},
                "misst": bool(m and not m.fertig), "jetzt": messen.zeigbar(m.jetzt) if m else "", "summe": groesse(m.wurzel.groesse) if m else "", "hier": groesse(self.hier.groesse) if self.hier else "",
                "anzahl": zahl(m.wurzel.anzahl, "Datei", "Dateien") if m else "", "gesperrt": m.gesperrt if m else 0,
                "arten": self.legende(), "leer": not self.modell.zeilen or self.e["seite"] == "cpu" and not any(z["kann"] for z in self.modell.zeilen)}

    def legende(self):
        if self.bastler and self.e["farbe"] == "alter":
            return [{"name": name, "farbe": farbe} for _, name, farbe in ALTER]
        return [{"name": ARTNAMEN[a], "farbe": FARBEN[a]} for a in self.gezeigte_arten()]

    def gezeigte_arten(self):
        da = {z["farbe"] for z in self.modell.zeilen if not z["still"]} if self.e["seite"] == "platte" else set()
        return [a for a in messen.ARTEN[1:] + messen.ARTEN[:1] if FARBEN[a] in da]

    # ------------------------------------------------------------ Start
    def oeffne(self, a):
        a = [x for x in a if x]
        seite = SEITEN.get(a[0].lower()) if a else None
        orte = a[1:] if seite else a
        if orte and os.path.isdir(orte[0]):
            seite = "platte"
            self.miss(os.path.abspath(orte[0]))
        self.zeigeSeite(seite or self.e["seite"])
        self.nachVorn.emit()


def main(a):
    if any(x.startswith("-") for x in a) or len(a) > 2 or a and a[0].lower() not in SEITEN and not os.path.isdir(a[0]) or len(a) == 2 and not os.path.isdir(a[1]):
        print("Aufruf: rastona fresser [platte|ram|cpu] [ORDNER]", file=sys.stderr)
        return 1
    a = [os.path.abspath(x) if os.path.isdir(x) and x.lower() not in SEITEN else x for x in a]
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    try:
        bus.call_sync(BUSNAME, BUSPFAD, BUSNAME, "Oeffne", GLib.Variant("(as)", (a,)), None, Gio.DBusCallFlags.NO_AUTO_START, 5000)
        return 0            # läuft schon und kommt nach vorn
    except GLib.Error:
        pass
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-fresser"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE", "PYTHONPATH", "PYTHONNOUSERSITE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-fresser")
    app.setDesktopFileName("rastona-fresser")
    QIcon.setThemeName(design.programmdesign(skins.fertig(next((s for s in skins.alle_skins() if s["id"] == einstellungen.Einstellungen()["skin"]), skins.alle_skins()[-1]), {}))[1])
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-fresser.svg"), Path(__file__).parent.parent / "paket/rastona-fresser.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    d = Fresser(app)
    schrift = app.font()
    schrift.setFamily(d.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", d)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/fresser/Fresser.qml")))
    if not maschine.rootObjects():
        return 3

    def ruf(_b, _s, _o, _i, _name, werte, antwort):
        antwort.return_value(None)
        QTimer.singleShot(0, lambda: d.oeffne(werte.unpack()[0]))
    bus.register_object(BUSPFAD, Gio.DBusNodeInfo.new_for_xml(BUSXML).interfaces[0], ruf, None, None)
    Gio.bus_own_name_on_connection(bus, BUSNAME, Gio.BusNameOwnerFlags.NONE, None, None)
    d.oeffne(a)
    d.miss_vorgaenge()
    QTimer.singleShot(700, d.miss_vorgaenge)        # der Anteil am Prozessor braucht zwei Messungen
    d.herz.start()
    code = app.exec()
    d.halteAn()
    if d.speichern.isActive():
        d.speichere()
    sys.stdout.flush()
    os._exit(code)          # laufende Hintergrundfäden halten das Ende sonst auf
