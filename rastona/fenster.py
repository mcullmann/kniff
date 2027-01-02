"""Spricht mit dem X-Server: offene Fenster, Win-Tasten und das Anordnen von Fenstern.

Rastona nutzt nur Absprachen, die jeder Fensterverwalter kennt (EWMH). Alle Maße hier sind echte Bildpunkte.
"""
import struct
import threading
import time

from PyQt6.QtCore import QAbstractEventDispatcher, QObject, QSocketNotifier, QTimer, pyqtSignal
from Xlib import XK, X, Xatom, Xutil, error
from Xlib import display as xdisplay
from Xlib.ext import record, shape, xinerama, xtest
from Xlib.protocol import event as xevent
from Xlib.protocol import rq

from . import flatpak, gleiten, leisten, platzwahl

SUPER = (0xFFEB, 0xFFEC)
XF86 = {"XF86AudioRaiseVolume": 0x1008FF13, "XF86AudioLowerVolume": 0x1008FF11, "XF86AudioMute": 0x1008FF12,
        "XF86AudioMicMute": 0x1008FFB2, "XF86AudioPlay": 0x1008FF14, "XF86AudioNext": 0x1008FF17, "XF86AudioPrev": 0x1008FF16,
        "XF86MonBrightnessUp": 0x1008FF02, "XF86MonBrightnessDown": 0x1008FF03, "XF86PowerOff": 0x1008FF2A}
MODS = {"Win": X.Mod4Mask, "Umschalt": X.ShiftMask, "Strg": X.ControlMask, "Alt": X.Mod1Mask}
XK.load_keysym_group("xf86")        # Sondertasten wie Taschenrechner und Post
TASTENNAMEN = {}                    # Zeichen -> Name; der erste gewinnt
for _n in dir(XK):
    if _n.startswith("XK_"):
        TASTENNAMEN.setdefault(getattr(XK, _n), _n[3:].replace("XF86_", "XF86"))
TASTENNAMEN |= {v: k for k, v in XF86.items()}
EGAL = (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask)   # Feststelltaste und Ziffernblock stören nicht

# Plätze als Anteile des freien Bildschirms: x, y, Breite, Höhe
PLAETZE = {
    "links": (0, 0, .5, 1), "rechts": (.5, 0, .5, 1), "oben": (0, 0, 1, .5), "unten": (0, .5, 1, .5),
    "obenlinks": (0, 0, .5, .5), "obenrechts": (.5, 0, .5, .5), "untenlinks": (0, .5, .5, .5), "untenrechts": (.5, .5, .5, .5),
    "drittel-links": (0, 0, 1 / 3, 1), "drittel-mitte": (1 / 3, 0, 1 / 3, 1), "drittel-rechts": (2 / 3, 0, 1 / 3, 1),
    "zweidrittel-links": (0, 0, 2 / 3, 1), "zweidrittel-rechts": (1 / 3, 0, 2 / 3, 1),
}
MASSE = {"teilung": 50}        # aus den Einstellungen: Breite der linken Hälfte in %
REITER = 34     # Höhe der Reiter über einem Fensterstapel
SCHREIBBAR = ("_NET_WM_WINDOW_TYPE_NORMAL", "_NET_WM_WINDOW_TYPE_DIALOG", "_NET_WM_WINDOW_TYPE_UTILITY")     # keine Leisten, Menüs, Schreibtische
VIERTEL = ("obenlinks", "obenrechts", "untenlinks", "untenrechts")
# Win+Pfeil: von welchem Platz wohin
WEITER = {
    "links": {"obenrechts": "obenlinks", "untenrechts": "untenlinks"},
    "rechts": {"obenlinks": "obenrechts", "untenlinks": "untenrechts"},
    "oben": {"links": "obenlinks", "rechts": "obenrechts", "untenlinks": "links", "untenrechts": "rechts"},
    "unten": {"links": "untenlinks", "rechts": "untenrechts", "obenlinks": "links", "obenrechts": "rechts"},
}


luecke = [0]        # Abstand zwischen angeordneten Fenstern in Bildpunkten; stellt der Skin ein


def platz_in(name, frei):
    x, y, b, h = frei
    ax, ay, ab, ah = PLAETZE[name]
    links, oben, rechts, unten = ax, ay, ax + ab, ay + ah
    if "drittel" not in name:
        links, rechts = (MASSE["teilung"] / 100 if v == .5 else v for v in (links, rechts))
    x0, y0, x1, y1 = x + round(b * links), y + round(h * oben), x + round(b * rechts), y + round(h * unten)
    g = luecke[0]
    if g:       # am Rand die ganze Lücke, zwischen zwei Fenstern jeder die halbe
        x0, y0 = x0 + (g if links == 0 else g // 2), y0 + (g if oben == 0 else g // 2)
        x1, y1 = x1 - (g if rechts > .999 else g - g // 2), y1 - (g if unten > .999 else g - g // 2)
    return x0, y0, x1 - x0, y1 - y0


def welcher_platz(rahmen, frei, spiel=48):
    """Erkennt am Rahmen, ob ein Fenster gerade auf einem der Plätze liegt."""
    for n in PLAETZE:
        if all(abs(a - b) <= spiel for a, b in zip(rahmen, platz_in(n, frei))):
            return n
    return None


def schnitt(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(w, 0) * max(h, 0)


def nachbar(von, andere, richtung):
    """Das nächste Rechteck in einer Richtung (für das Tauschen)."""
    mx, my = von[0] + von[2] / 2, von[1] + von[3] / 2
    bestes, weite = None, None
    for k, r in andere.items():
        dx, dy = r[0] + r[2] / 2 - mx, r[1] + r[3] / 2 - my
        vor, seit = {"links": (-dx, dy), "rechts": (dx, dy), "oben": (-dy, dx), "unten": (dy, dx)}[richtung]
        if vor > 20 and vor >= abs(seit) * .5:
            w = vor + 2 * abs(seit)
            if weite is None or w < weite:
                bestes, weite = k, w
    return bestes


class Tastenwache(threading.Thread):
    """Hört die Win-Taste mit, ohne sie jemandem wegzunehmen: allein gedrückt, gehalten oder mit anderer Taste."""

    def __init__(self, melde):
        super().__init__(daemon=True)
        self.melde = melde
        self.haupt, self.zuhoerer = xdisplay.Display(), xdisplay.Display()
        self.super = {c for s in SUPER for c, _ in self.haupt.keysym_to_keycodes(s)}
        self.unten, self.sauber = False, False
        self.immer = {}             # (Taste, Zusatztasten): Aktion, die auch gilt, wenn ein Menü die Tastatur hat

    def run(self):
        ctx = self.zuhoerer.record_create_context(0, [record.AllClients], [{
            "core_requests": (0, 0), "core_replies": (0, 0), "ext_requests": (0, 0, 0, 0), "ext_replies": (0, 0, 0, 0),
            "delivered_events": (0, 0), "device_events": (X.KeyPress, X.ButtonRelease), "errors": (0, 0),
            "client_started": False, "client_died": False}])
        self.zuhoerer.record_enable_context(ctx, self.daten)

    def daten(self, antwort):
        if antwort.category != record.FromServer or antwort.client_swapped or not antwort.data or antwort.data[0] < 2:
            return
        rest = antwort.data
        while rest:
            e, rest = rq.EventField(None).parse_binary_value(rest, self.zuhoerer.display, None, None)
            if e.type == X.KeyPress and e.detail in self.super:
                if not self.unten:
                    self.unten, self.sauber = True, not (e.state & (X.ShiftMask | X.ControlMask | X.Mod1Mask))
                    self.melde("win-unten")
            elif e.type == X.KeyRelease and e.detail in self.super:
                self.melde("win-allein" if self.sauber else "win-oben")
                self.unten = self.sauber = False
            elif e.type in (X.KeyPress, X.ButtonPress):
                if e.type == X.KeyPress and self.immer.get((e.detail, e.state & sum(MODS.values()))):
                    self.melde("immer:" + self.immer[(e.detail, e.state & sum(MODS.values()))])
                if self.unten and self.sauber:
                    self.sauber = False
                    self.melde("win-mit")
                if e.type == X.ButtonPress and e.detail == 1:
                    self.melde("maus-unten")
            elif e.type == X.KeyRelease:
                self.melde(f"los:{e.detail}")
            elif e.type == X.ButtonRelease and e.detail == 1:
                self.melde("maus-oben")


class Fenster(QObject):
    geaendert = pyqtSignal()
    bewegt = pyqtSignal()               # ein Fenster hat Ort, Größe oder Zustand geändert
    taste = pyqtSignal(str)             # eine angemeldete Tastenkombination
    wache = pyqtSignal(str)             # Meldungen der Tastenwache
    kante = pyqtSignal(object)          # Vorschau beim Ziehen an den Bildschirmrand: Rechteck oder None
    platzwahl = pyqtSignal(object)      # Auswahl der Aufteilungen beim Ziehen nach oben oder None
    platzfeld = pyqtSignal(int, int)    # getroffenes Feld darin: Karte, Feld; -1, -1 für keines
    abgelegt = pyqtSignal(int, str)     # Fenster liegt jetzt auf einem Platz
    gefangen = pyqtSignal(str)          # beim Belegen gedrückte Tastenkombination; leer: abgebrochen
    stapelGeaendert = pyqtSignal()      # Reiter neu zeichnen

    andocken = True                     # rastet beim Ziehen an den Bildschirmrand ein
    mit_platzwahl = True                # zeigt beim Ziehen nach oben die Aufteilungen
    flaechen = 4                        # Zahl der Arbeitsflächen
    ordner = None                       # ordnet neue Fenster von selbst ein, siehe selbstordnen.py

    def __init__(self, eigene=(), eltern=None):
        super().__init__(eltern)
        self.d = xdisplay.Display()
        self.d.set_error_handler(lambda *a: None)   # Fenster verschwinden jederzeit; Anfragen danach sind normal
        self.kennt_vorgang = flatpak.kennt_vorgang(self.d)
        self.wurzel = self.d.screen().root
        self.gleiter = gleiten.Gleiter()
        gleiten.raeume_reste(self.d)
        self.atome = {}
        self.namen = {}
        self.liste = {}         # Fensternummer -> Eigenschaften
        self.reihe = []         # nach Öffnen
        self.stapel = []        # unten nach oben
        self.geschlossen = set()    # seit dem letzten Lesen geschlossene Fenster; X vergibt ihre Nummern gleich wieder
        self.bildzahl = 0           # zählt die Symbole, die Fenster mitbrachten; so trägt keines den Namen eines früheren
        self.aktiv = 0
        self.flaeche = 0
        self.belegt = {}
        self.vorher = {}        # Rahmen vor dem Andocken
        self.leisten = set()    # eigene Leisten; eine ganz neue steht noch nicht in der Fensterliste
        self.wandelt, self.gefuellt = set(), set()      # siehe halte_frei
        self.zeit = X.CurrentTime
        self.schreibtisch_versteckt = []
        self.wurzel.change_attributes(event_mask=X.PropertyChangeMask | X.SubstructureNotifyMask)
        self.merker = QTimer(self, singleShot=True, interval=25)
        self.merker.timeout.connect(self.lies)
        self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
        self.horcher.activated.connect(self.ereignisse)
        if ablauf := QAbstractEventDispatcher.instance():
            ablauf.aboutToBlock.connect(self.hole_nach)
        self.zieher = QTimer(self, interval=50)
        self.zieher.timeout.connect(self.ziehen)
        self.wache.connect(self.maus)
        self.gezogen = None
        self.gezogen_start = (0, 0, 0, 0)
        self.vor_dem_druck = frozenset()    # Fenster, die es beim Drücken der Maustaste schon gab
        self.bewegt_sich = set()            # Fenster, die ihr Programm selbst bewegt; zieht Openbox, meldet es das erst am Ende
        self.abgerissen = 0                 # Fenster, das gerade aus einem Reiter entstanden ist und an der Maus hängt
        self.wunsch = {}
        self.wachposten = None
        self.schublade = 0          # Fenster in der Schublade; es nimmt am Anordnen nicht teil
        self.paare = {}             # links und rechts nebeneinander: Fenster -> Partner
        self.gruppen = []           # Fensterstapel: {"id", "mitglieder", "vorn", "rahmen"}
        self.gruppennummer = 0
        self.reiterhoehe = REITER
        self.band = 0               # Endlosband: so viele Fenster nebeneinander, 0 = aus
        self.bandreihe, self.bandstart, self.bandstand = [], 0, None
        self.folgeuhr = QTimer(self, singleShot=True, interval=30)
        self.folgeuhr.timeout.connect(self.stapel_folgen)
        self.lies()

    def starte_wache(self):
        try:
            self.wachposten = Tastenwache(self.wache.emit)
            self.merke_immer()
            self.wachposten.start()
        except Exception as e:      # ohne RECORD-Erweiterung fehlen nur "Win allein" und die Tastenhilfe
            print("rastona: Win-Taste allein ist hier nicht erkennbar:", e)

    # ------------------------------------------------------------ Grundlagen
    def a(self, name):
        if name not in self.atome:
            self.atome[name] = self.d.intern_atom(name)
            self.namen[self.atome[name]] = name
        return self.atome[name]

    def name(self, atom):
        if atom not in self.namen:
            self.namen[atom] = self.d.get_atom_name(atom)
        return self.namen[atom]

    def fenster(self, nummer):
        return self.d.create_resource_object("window", nummer)

    def lese(self, w, name, art=X.AnyPropertyType, laenge=4096):
        try:
            p = w.get_full_property(self.a(name), art, laenge)
        except (error.XError, struct.error, ValueError):
            return None
        return p.value if p is not None else None

    def text(self, w, name):
        v = self.lese(w, name)
        if v is None:
            return ""
        return v.decode("utf-8", "replace").strip("\0") if isinstance(v, bytes) else str(v)

    def melde(self, w, art, daten, an_wurzel=True):
        daten = (list(daten) + [0] * 5)[:5]
        e = xevent.ClientMessage(window=w, client_type=self.a(art), data=(32, [v & 0xFFFFFFFF for v in daten]))
        ziel = self.wurzel if an_wurzel else w
        ziel.send_event(e, event_mask=(X.SubstructureRedirectMask | X.SubstructureNotifyMask) if an_wurzel else 0)
        self.d.flush()

    # ------------------------------------------------------------ Fensterliste
    def lies(self):
        w = self.wurzel
        offen = list(self.lese(w, "_NET_CLIENT_LIST") or [])
        # Trägt schon ein neues Fenster die Nummer eines geschlossenen? Dann erst das alte ganz vergessen, sonst erbt das neue dessen
        # Zustand und Platz, und seine Änderungen bemerkte niemand.
        ersetzt, self.geschlossen = self.geschlossen.intersection(offen, self.liste), set()
        offen = [n for n in offen if n not in ersetzt]
        self.stapel = list(self.lese(w, "_NET_CLIENT_LIST_STACKING") or offen)
        aktiv = (self.lese(w, "_NET_ACTIVE_WINDOW") or [0])[0]
        self.flaeche = (self.lese(w, "_NET_CURRENT_DESKTOP") or [0])[0]
        for n in list(self.liste):
            if n not in offen:
                del self.liste[n]
                self.vorher.pop(n, None)
                self.gefuellt.discard(n)
        for n in offen:
            if n not in self.liste:
                self.fenster(n).change_attributes(event_mask=X.PropertyChangeMask | X.StructureNotifyMask)
                self.bildzahl += 1
                self.liste[n] = {"nr": n, "neu": True, "bildstand": self.bildzahl}
            if self.liste[n].pop("neu", False):
                self.lies_fenster(self.liste[n])
        self.reihe = offen
        if self.zieher.isActive() and self.abgerissen not in self.liste:
            self.abgerissen = next((n for n in offen if self.haengt_an_maus(n)), 0)
        neu_vorn = aktiv != self.aktiv
        if aktiv in self.liste and self.liste[aktiv]["klasse"] != "rastona":
            self.liste[aktiv]["zuletzt"] = time.monotonic()
        self.aktiv = aktiv
        self.pflege_stapel()
        if neu_vorn:
            self.hole_partner()
        if self.schublade not in self.liste:
            self.schublade = 0
        if self.band:
            self.ordne_band()
        if self.ordner:
            self.ordner.pflege()
        if self.innenraender:
            self.halte_frei()
        self.geaendert.emit()
        vorn = self.liste.get(aktiv)
        self.gleiter.achte(aktiv if vorn and self.normal(vorn) else 0, (self.tischfenster, *(n for n in offen if n != aktiv and self.normal(self.liste[n]))))
        if ersetzt:
            self.lies()

    def lies_fenster(self, e):
        w = self.fenster(e["nr"])
        klasse = self.lese(w, "WM_CLASS")
        teile = klasse.decode("utf-8", "replace").split("\0") if isinstance(klasse, bytes) else ["", ""]
        zustand = {self.name(a) for a in (self.lese(w, "_NET_WM_STATE") or [])}
        art = [self.name(a) for a in (self.lese(w, "_NET_WM_WINDOW_TYPE") or [])]
        flaeche = self.lese(w, "_NET_WM_DESKTOP")
        e.update(
            instanz=teile[0], klasse=teile[1] if len(teile) > 1 else teile[0],
            titel=self.text(w, "_NET_WM_NAME") or self.text(w, "WM_NAME"),
            flatpak=e["flatpak"] if "flatpak" in e else flatpak.kennung(flatpak.vorgang(self.d, e["nr"])) if self.kennt_vorgang else None,
            gtk=self.text(w, "_GTK_APPLICATION_ID"), pid=(self.lese(w, "_NET_WM_PID") or [0])[0],
            flaeche=flaeche[0] if flaeche else 0, art=next((a for a in art if a.startswith("_NET_WM")), "_NET_WM_WINDOW_TYPE_NORMAL"),
            minimiert="_NET_WM_STATE_HIDDEN" in zustand, voll="_NET_WM_STATE_FULLSCREEN" in zustand,
            gross={"_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ"} <= zustand,
            ruft="_NET_WM_STATE_DEMANDS_ATTENTION" in zustand, gerollt="_NET_WM_STATE_SHADED" in zustand,
            schwebt=bool({"_NET_WM_STATE_ABOVE", "_NET_WM_STATE_MODAL"} & zustand),
            ohne_leiste="_NET_WM_STATE_SKIP_TASKBAR" in zustand)
        if not e["gross"] and not e["voll"] and any(r := self.rand(e["nr"])):
            e["raender"] = r

    def normal(self, e):
        return not e["ohne_leiste"] and e["klasse"] != "rastona" and e["art"] in SCHREIBBAR

    def hier(self, e):
        return e["flaeche"] in (self.flaeche, 0xFFFFFFFF)

    def programme(self):
        return [self.liste[n] for n in self.reihe if n in self.liste and self.normal(self.liste[n])]

    def vollbild(self):
        """Füllt das aktive Programm den ganzen Bildschirm, etwa ein Film?"""
        e = self.liste.get(self.aktiv)
        return bool(e and e["voll"] and not e["minimiert"])

    def nenne(self, nummer, klasse):
        """Gibt einem eigenen Fenster eine eigene Klasse. So bekommt es Rahmen und Platz in der Leiste wie jedes Programm."""
        self.fenster(nummer).set_wm_class(klasse, klasse)
        self.d.flush()

    def sichtbare(self, schirm=None, alle=False):
        """Sichtbare Fenster dieser Arbeitsfläche, oberstes zuerst. Ohne "alle" zählt ein Fensterstapel als ein
        Fenster, und die Schublade fehlt."""
        aus = []
        for n in reversed(self.stapel):
            e = self.liste.get(n)
            if not alle and (n == self.schublade or (self.gruppe(n) or {}).get("vorn", n) != n):
                continue
            if e and self.normal(e) and self.hier(e) and not e["minimiert"]:
                if schirm is None or self.schirm_von(self.rahmen(n)) == schirm:
                    aus.append(n)
        return aus

    def symbolbild(self, nummer, groesse=64):
        """Das Symbol, das ein Fenster selbst mitbringt: (Breite, Höhe, ARGB-Bytes) oder None."""
        v = self.lese(self.fenster(nummer), "_NET_WM_ICON", Xatom.CARDINAL, 1 << 20)
        if not v:
            return None
        i, bestes = 0, None
        while i + 2 < len(v):
            b, h = int(v[i]), int(v[i + 1])
            if not 0 < b <= 1024 or not 0 < h <= 1024 or i + 2 + b * h > len(v):
                break
            if bestes is None or abs(b - groesse) < abs(bestes[0] - groesse):
                bestes = (b, h, i + 2)
            i += 2 + b * h
        if not bestes:
            return None
        b, h, i = bestes
        return b, h, struct.pack(f"={b * h}I", *(int(x) & 0xFFFFFFFF for x in v[i:i + b * h]))

    # ------------------------------------------------------------ Ereignisse
    def hole_nach(self):
        """Bevor das Programm auf Neues wartet: Ereignisse, die zusammen mit einer Antwort von X kamen, liegen schon in der Warteschlange.
        Der Horcher meldet sie nicht mehr; sonst bliebe zum Beispiel ein Fensterwechsel bis zum nächsten Ereignis unbemerkt."""
        if self.d.display.event_queue:
            QTimer.singleShot(0, self.ereignisse)

    def ereignisse(self):
        neu = neue_lage = False
        while self.d.pending_events():
            e = self.d.next_event()
            if e.type == X.PropertyNotify:
                self.zeit = e.time
                n = self.name(e.atom)
                if e.window.id == self.wurzel.id:
                    neu |= n in ("_NET_CLIENT_LIST", "_NET_CLIENT_LIST_STACKING", "_NET_ACTIVE_WINDOW", "_NET_CURRENT_DESKTOP", "_NET_WORKAREA")
                elif e.window.id in self.liste and n in ("_NET_WM_NAME", "WM_NAME", "WM_CLASS", "_NET_WM_STATE", "_NET_WM_DESKTOP",
                                                         "_NET_WM_WINDOW_TYPE", "_NET_WM_ICON", "_GTK_APPLICATION_ID"):
                    self.liste[e.window.id]["neu"] = True
                    if n == "_NET_WM_ICON":
                        self.bildzahl += 1
                        self.liste[e.window.id]["bildstand"] = self.bildzahl
                    neu = True
            elif e.type == X.DestroyNotify:
                if e.window.id in self.liste:
                    self.geschlossen.add(e.window.id)
                    neu = True
            elif e.type == X.ConfigureNotify:
                neue_lage = True
                if self.gezogen and self.gezogen["zieht"]:
                    self.bewegt_sich.add(e.window.id)
                if self.ordner:
                    self.ordner.bewegt(e.window.id)
                g = self.gruppe(e.window.id)
                if g and g["vorn"] == e.window.id and not self.folgeuhr.isActive():
                    self.folgeuhr.start()
            elif e.type == X.KeyPress and self.faengt:
                self.fange_taste(e)
            elif e.type == X.ButtonPress and e.detail in self.knoepfe:
                self.zeit = e.time
                self.taste.emit(self.knoepfe[e.detail])
            elif e.type == X.KeyPress:
                self.zeit = e.time
                maske = e.state & (X.Mod4Mask | X.ShiftMask | X.ControlMask | X.Mod1Mask)
                k = self.belegt.get((e.detail, maske))
                if k:
                    if neu or self.merker.isActive():
                        self.lies()     # sonst träfe ein Kürzel gleich nach dem Fensterwechsel noch das vorige Fenster
                    self.taste.emit(k)
            elif e.type == X.MappingNotify:
                self.d.refresh_keyboard_mapping(e)
                if e.request == X.MappingKeyboard:
                    QTimer.singleShot(300, self.neu_anmelden)
        if neue_lage or neu:
            self.bewegt.emit()
        if neu and not self.merker.isActive():
            self.merker.start()

    # ------------------------------------------------------------ Tasten
    def anmelden(self, tasten):
        """tasten: {"Win+Umschalt+Left": "kennung"}. Gibt zurück, was schon jemand anderem gehört."""
        self.wunsch = tasten
        neu = {}
        for kombi, kennung in tasten.items():
            *mods, taste = kombi.split("+")
            sym = XF86.get(taste) or XK.string_to_keysym(taste) or XK.string_to_keysym(taste.replace("XF86", "XF86_"))
            if not sym:
                continue
            codes = {c for c, i in self.d.keysym_to_keycodes(sym) if i < 2 or not mods}
            if taste == "asciicircum":      # gemeint ist die Taste links neben der 1, wie immer sie belegt ist
                codes = {49}
            if taste == "plus":             # auf manchen Tastaturen, etwa der amerikanischen, liegt es nur mit Umschalt; dazu das vom Ziffernblock
                codes = {c for s in (sym, XK.string_to_keysym("KP_Add")) for c, i in self.d.keysym_to_keycodes(s) if i < 2}
            maske = 0
            for m in mods:
                maske |= MODS[m]
            for c in codes:
                neu[(c, maske)] = (kombi, kennung)
        if self.angemeldet == neu:      # sonst ginge ein Tastendruck verloren, der genau jetzt kommt
            return []
        self.angemeldet = neu
        self.wurzel.ungrab_key(X.AnyKey, X.AnyModifier)
        self.belegt, vergeben = {}, []
        for (c, maske), (kombi, kennung) in neu.items():
            fehler = error.CatchError(error.BadAccess)
            for extra in EGAL:
                self.wurzel.grab_key(c, maske | extra, True, X.GrabModeAsync, X.GrabModeAsync, onerror=fehler)
            self.d.sync()
            if fehler.get_error():
                vergeben.append(kombi)
            else:
                self.belegt[(c, maske)] = kennung
        self.d.flush()
        self.merke_immer()
        return vergeben

    def merke_immer(self):
        if self.wachposten:
            self.wachposten.immer = {t: k for t, k in self.belegt.items() if k in ("ki-aus", "spielmodus")}

    angemeldet = None

    def neu_anmelden(self):
        self.anmelden(self.wunsch)

    faengt = False
    knoepfe = {}        # Mausknopf -> Aktion

    def fange(self, an):
        """Zum Belegen: Der nächste Tastendruck löst nichts aus, sondern wird gemeldet."""
        if an and not self.faengt:
            self.faengt = self.wurzel.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime) == X.GrabSuccess
            if not self.faengt:
                self.gefangen.emit("")
        elif not an and self.faengt:
            self.faengt = False
            self.d.ungrab_keyboard(X.CurrentTime)
        self.d.flush()

    def fange_taste(self, e):
        sym = self.d.keycode_to_keysym(e.detail, 0)
        name = "asciicircum" if e.detail == 49 else TASTENNAMEN.get(sym, "")
        if not name or name.endswith(("_L", "_R", "_Lock")) or name == "ISO_Level3_Shift":
            return
        self.fange(False)
        mods = [m for m, maske in MODS.items() if e.state & maske]
        self.gefangen.emit("" if name == "Escape" and not mods else "+".join(mods + [name]))

    def belege_knoepfe(self, knoepfe):
        """Zusätzliche Mausknöpfe (8 und 9 liegen unter dem Daumen): {Knopf: Aktion}."""
        for k in self.knoepfe:
            self.wurzel.ungrab_button(k, X.AnyModifier)
        self.knoepfe = knoepfe
        for k in knoepfe:
            self.wurzel.grab_button(k, X.AnyModifier, False, X.ButtonPressMask, X.GrabModeAsync, X.GrabModeAsync, X.NONE, X.NONE)
        self.d.flush()

    def ist_unten(self, codes):
        """Ist eine dieser Tasten gerade gedrückt?"""
        gedrueckt = self.d.query_keymap()
        return any(gedrueckt[c // 8] & (1 << (c % 8)) for c in codes)

    def code(self, sym):
        return self.d.keysym_to_keycode(XK.string_to_keysym(sym))

    def tippe(self, *tasten):
        """Drückt eine Tastenkombination, etwa Strg+V zum Einfügen. Noch gehaltene Zusatztasten werden vorher gelöst."""
        gedrueckt = self.d.query_keymap()
        for sym in ("Super_L", "Super_R", "Shift_L", "Shift_R", "Alt_L", "Control_L", "Control_R"):
            c = self.code(sym)
            if c and gedrueckt[c // 8] & (1 << (c % 8)):
                xtest.fake_input(self.d, X.KeyRelease, c)
        codes = [self.code(t) for t in tasten]
        for c in codes:
            xtest.fake_input(self.d, X.KeyPress, c)
        for c in reversed(codes):
            xtest.fake_input(self.d, X.KeyRelease, c)
        self.d.flush()

    # ------------------------------------------------------------ Bildschirme und Maße
    def schirme(self):
        try:
            s = [(m.x, m.y, m.width, m.height) for m in xinerama.query_screens(self.d).screens]
        except Exception:
            s = []
        if not s:
            g = self.wurzel.get_geometry()
            s = [(0, 0, g.width, g.height)]
        return list(dict.fromkeys(s))

    def schirm_von(self, r):
        s = self.schirme()
        return max(range(len(s)), key=lambda i: schnitt(r, s[i]))

    def frei(self, schirm, nur_hilfen=False):
        """Der Teil eines Bildschirms, den keine Leiste belegt. nur_hilfen: Es zählen allein Lupe und Bildschirmtastatur."""
        x, y, b, h = self.schirme()[schirm]
        g = self.wurzel.get_geometry()
        l, r, o, u = x, x + b, y, y + h
        for n in self.leisten | set(self.reihe):
            if nur_hilfen and not self.lese(self.fenster(n), "_RASTONA_HILFE"):
                continue
            v = self.lese(self.fenster(n), "_RASTONA_RAND") or self.lese(self.fenster(n), "_NET_WM_STRUT_PARTIAL")
            if not v or len(v) < 12:
                continue
            sl, sr, so, su, l0, l1, r0, r1, o0, o1, u0, u1 = (int(i) for i in v)
            if sl and x < sl <= x + b and l0 < y + h and l1 >= y:
                l = max(l, sl)
            if sr and x <= g.width - sr < x + b and r0 < y + h and r1 >= y:
                r = min(r, g.width - sr)
            if so and y < so <= y + h and o0 < x + b and o1 >= x:
                o = max(o, so)
            if su and y <= g.height - su < y + h and u0 < x + b and u1 >= x:
                u = min(u, g.height - su)
        return l, o, r - l, u - o

    def rand(self, nummer):
        v = self.lese(self.fenster(nummer), "_NET_FRAME_EXTENTS")
        return tuple(int(i) for i in v[:4]) if v is not None and len(v) >= 4 else (0, 0, 0, 0)

    def rahmen(self, nummer):
        """Lage eines Fensters mit Titelleiste, bei einem Fensterstapel auch mit den Reitern."""
        x, y, b, h = self.eigener_rahmen(nummer)
        if self.gruppe(nummer):
            return x, y - self.reiterhoehe, b, h + self.reiterhoehe
        return x, y, b, h

    def eigener_rahmen(self, nummer):
        try:
            w = self.fenster(nummer)
            g = w.get_geometry()
            p = self.wurzel.translate_coords(w, 0, 0)
        except error.XError:
            return 0, 0, 0, 0
        l, r, o, u = self.rand(nummer)
        return p.x - l, p.y - o, g.width + l + r, g.height + o + u

    # ------------------------------------------------------------ Fenster bedienen
    def zustand(self, nummer, an, *was):
        w = self.fenster(nummer)
        for i in range(0, len(was), 2):
            zwei = [self.a(f"_NET_WM_STATE_{n}") for n in was[i:i + 2]]
            self.melde(w, "_NET_WM_STATE", [1 if an else 0, zwei[0], zwei[1] if len(zwei) > 1 else 0, 2])

    def nur_hier(self, nummer, x, y, breite, hoehe):
        """Ein Fenster nimmt nur in diesem Rechteck Mausklicks an, daneben gelten sie dem, was dahinter liegt."""
        self.fenster(nummer).shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [(x, y, breite, hoehe)])
        self.d.flush()

    def aktiviere(self, nummer):
        f = self.liste.get(nummer)
        if f and not self.hier(f):
            self.gehe(f["flaeche"])
        self.melde(self.fenster(nummer), "_NET_ACTIVE_WINDOW", [2, self.zeit, 0])

    def minimiere(self, nummer):
        self.melde(self.fenster(nummer), "WM_CHANGE_STATE", [Xutil.IconicState])

    def schliesse(self, nummer):
        self.melde(self.fenster(nummer), "_NET_CLOSE_WINDOW", [self.zeit, 2])

    def gehe(self, flaeche):
        self.melde(self.wurzel, "_NET_CURRENT_DESKTOP", [flaeche % self.flaechen, self.zeit])

    def hole(self, nummer):
        """Holt ein Fenster aus der Leiste zurück."""
        self.fenster(nummer).map()
        self.d.flush()

    def bringe(self, nummer, flaeche):
        self.melde(self.fenster(nummer), "_NET_WM_DESKTOP", [flaeche % self.flaechen, 2])

    def setze(self, nummer, rechteck):
        """Legt ein Fenster samt Titelleiste genau in ein Rechteck; ein Fensterstapel kommt ganz mit."""
        self.gleiter.beginne(nummer, rechteck)
        g = self.gruppe(nummer)
        if not g:
            self.setze_eines(nummer, rechteck)
            return
        x, y, b, h = rechteck
        for n in g["mitglieder"]:
            self.setze_eines(n, (x, y + self.reiterhoehe, b, h - self.reiterhoehe))
        self.folgeuhr.start()

    def lagen(self):
        """Die Rahmen aller gewöhnlich großen Fenster."""
        return {e["nr"]: self.eigener_rahmen(e["nr"]) for e in self.programme() if not (e["gross"] or e["voll"] or e["minimiert"])}

    def setze_eines(self, nummer, rechteck):
        e = self.liste.get(nummer)
        raender = self.rand(nummer)
        if e and (e.get("gross") or e.get("voll")):
            self.zustand(nummer, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ", "FULLSCREEN")
            raender = e.get("raender", raender)     # Ganz groß hat es links und rechts keinen Rand; gleich hat es wieder einen.
        x, y, b, h = rechteck
        l, r, o, u = raender
        # Breite und Höhe meinen den Inhalt, x und y bei Schwerkraft 1 (Nordwest) den Rahmen, bei 10 (ortsfest) den Inhalt. Es muss die
        # des Fensters sein: Openbox merkt sich x und y unverändert und legte es sonst bei der nächsten Gelegenheit um die Titelleiste
        # zu hoch, etwa beim Ziehen, nach „ganz groß“ oder wenn es seine Einrichtung neu liest.
        fest = self.ortsfest(nummer)
        self.melde(self.fenster(nummer), "_NET_MOVERESIZE_WINDOW",
                   [(10 if fest else 1) | 0xF << 8 | 2 << 12, x + l * fest, y + o * fest, max(b - l - r, 50), max(h - o - u, 30)])

    def ortsfest(self, nummer):
        """Programme mit Qt und LibreOffice nennen bei Lagen ihren Inhalt statt des Rahmens."""
        try:
            h = self.fenster(nummer).get_wm_normal_hints()
        except error.XError:
            return False
        return bool(h and h.flags & Xutil.PWinGravity and h.win_gravity == X.StaticGravity)

    def angelegte(self):
        """Alle Fenster, die auf einem Platz liegen: (Nummer, Bildschirm, Platz)."""
        aus = []
        for e in self.programme():
            if not e["gross"] and not e["voll"]:
                r = self.rahmen(e["nr"])
                s = self.schirm_von(r)
                p = welcher_platz(r, self.frei(s)) or ("ganz" if self.fuellt(e["nr"]) else None)
                if p:
                    aus.append((e["nr"], s, p))
        return aus

    def merke(self, nummer):
        r = self.rahmen(nummer)
        s = self.schirm_von(r)
        if not self.liste.get(nummer, {}).get("gross") and welcher_platz(r, self.frei(s)) is None:
            self.vorher[nummer] = r

    def lege(self, nummer, platz):
        if nummer not in self.liste:
            return
        self.merke(nummer)
        frei = self.frei(self.schirm_von(self.rahmen(nummer)))
        self.setze(nummer, platz_in(platz, frei))
        self.abgelegt.emit(nummer, platz)

    def ziel(self):
        """Das Fenster, das ein Kürzel meint: das aktive oder sonst das oberste."""
        e = self.liste.get(self.aktiv)
        if e and self.normal(e) and not e["minimiert"]:
            return self.aktiv
        s = self.sichtbare()
        return s[0] if s else 0

    def schreibziel(self):
        """Das Fenster, in dem man gerade schreibt. Anders als bei ziel() zählen auch Fenster, die nicht in der Leiste stehen, etwa
        das ausklappbare Terminal Guake. 0: Es steht keins vorn."""
        e = self.liste.get(self.aktiv)
        return self.aktiv if e and e["klasse"] != "rastona" and not e["minimiert"] and e["art"] in SCHREIBBAR else 0

    def pfeil(self, richtung):
        n = self.ziel()
        if not n:
            return
        e = self.liste[n]
        r = self.rahmen(n)
        jetzt = None if e["gross"] else welcher_platz(r, self.frei(self.schirm_von(r)))
        weiter = WEITER[richtung].get(jetzt)
        if weiter:
            self.lege(n, weiter)
        elif richtung in ("links", "rechts"):
            self.lege(n, richtung)
        elif richtung == "oben":
            self.merke(n)
            self.mache_gross(n)
        elif e["gross"] or jetzt or self.fuellt(n):
            self.zurueck(n)
        else:
            self.minimiere(n)

    def mache_gross(self, n):
        if self.gruppe(n):      # über einem ganz großen Fenster wäre kein Platz für die Reiter
            self.setze(n, self.frei(self.schirm_von(self.rahmen(n))))
        else:
            self.gleiter.beginne(n, self.frei(self.schirm_von(self.rahmen(n))))
            self.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")

    def zurueck(self, nummer):
        """Gibt einem Fenster die Größe von vor dem Andocken."""
        e = self.liste[nummer]
        if e["gross"]:
            self.zustand(nummer, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        r = self.vorher.pop(nummer, None)
        if r:
            self.setze(nummer, r)
        elif not e["gross"]:
            x, y, b, h = self.frei(self.schirm_von(self.rahmen(nummer)))
            self.setze(nummer, (x + b // 6, y + h // 8, b * 2 // 3, h * 3 // 4))

    def zwei_vier(self):
        """Win+Z: der Reihe nach vier Fenster, zwei Fenster, nur das vordere ganz groß."""
        self.lies()
        n = self.ziel()
        if not n:
            return
        schirm = self.schirm_von(self.rahmen(n))
        frei = self.frei(schirm)
        alle = self.sichtbare(schirm)
        if n in alle:
            alle.remove(n)
            alle.insert(0, n)
        vier = all(welcher_platz(self.rahmen(f), frei) in VIERTEL and not self.liste[f]["gross"] for f in alle[:4])
        zwei = {welcher_platz(self.rahmen(f), frei) for f in alle[:2]} <= {"links", "rechts"} and not any(self.liste[f]["gross"] for f in alle[:2])
        if zwei:
            self.merke(n)
            self.mache_gross(n)
            return
        plaetze = ("links", "rechts") if vier else VIERTEL
        for f, p in reversed(list(zip(alle, plaetze))):
            self.merke(f)
            self.setze(f, platz_in(p, frei))
            self.aktiviere(f)

    def tausche(self, richtung):
        """Win+Umschalt+Pfeil: zwei Fenster wechseln die Plätze. Ohne Nachbarn geht es zum nächsten Bildschirm."""
        n = self.ziel()
        if not n:
            return
        lagen = {f: self.rahmen(f) for f in self.sichtbare()}
        eigen = lagen.pop(n)
        anderes = nachbar(eigen, lagen, richtung)
        if anderes:
            gross = [self.liste[f]["gross"] for f in (n, anderes)]
            self.setze(n, lagen[anderes])
            self.setze(anderes, eigen)
            for f, g in ((n, gross[1]), (anderes, gross[0])):
                if g:
                    self.zustand(f, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
            self.aktiviere(n)
            return
        s = self.schirme()
        i = self.schirm_von(eigen)
        j = nachbar(s[i], {k: r for k, r in enumerate(s) if k != i}, richtung)
        if j is not None:
            alt, neu = self.frei(i), self.frei(j)
            gross = self.liste[n]["gross"]
            fx, fy = neu[2] / alt[2], neu[3] / alt[3]
            self.setze(n, (round(neu[0] + (eigen[0] - alt[0]) * fx), round(neu[1] + (eigen[1] - alt[1]) * fy),
                           round(eigen[2] * fx), round(eigen[3] * fy)))
            if gross:
                self.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")

    def schreibtisch(self):
        """Win+D: alles weg; noch einmal, und alles ist wieder da."""
        self.lies()     # auch ein Fenster, das gerade erst aufgegangen ist, gehört dazu
        offen = self.sichtbare(alle=True)
        if offen:
            self.schreibtisch_versteckt = offen
            for n in offen:
                self.minimiere(n)
        else:
            for n in reversed(self.schreibtisch_versteckt):
                if n in self.liste:
                    self.aktiviere(n)
            self.schreibtisch_versteckt = []

    def zum_nachbarn(self, richtung):
        """Win+Alt+Pfeil: Das nächste Fenster in dieser Richtung wird aktiv."""
        n = self.ziel()
        if n:
            f = nachbar(self.rahmen(n), {f: self.rahmen(f) for f in self.sichtbare() if f != n}, richtung)
            if f:
                self.aktiviere(f)

    def hebe(self, nummer):
        """Holt ein Fenster nach oben, ohne dass es die Eingabe bekommt."""
        self.melde(self.fenster(nummer), "_NET_RESTACK_WINDOW", [2, 0, X.Above])

    def bild(self, nummer):
        """Der Inhalt eines Fensters samt Titelleiste, auch wenn es verdeckt ist: (Breite, Höhe, Bytes) oder None.
        Das geht nur mit laufendem Compositor und nicht bei verkleinerten Fenstern."""
        try:
            w = self.fenster(nummer)
            while True:
                eltern = w.query_tree().parent
                if eltern.id == self.wurzel.id:
                    break
                w = eltern
            g = w.get_geometry()
            p = w.composite_name_window_pixmap()
            r = p.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
            p.free()
            return (g.width, g.height, r.data) if len(r.data) == g.width * g.height * 4 else None
        except (error.XError, AttributeError, struct.error):
            return None

    # ------------------------------------------------------------ Fensterpaare
    def auf_platz(self, n, platz=None):
        """Auf welchem Platz liegt ein sichtbares Fenster dieser Fläche?"""
        e = self.liste.get(n)
        if not e or e["minimiert"] or e["gross"] or not self.hier(e):
            return None
        r = self.rahmen(n)
        p = welcher_platz(r, self.frei(self.schirm_von(r)))
        return p if platz in (None, p) else None

    def partner_fuer(self, n, platz):
        """Nach dem Andocken links oder rechts: Wer liegt schon in der anderen Hälfte? Gibt ihn oder None zurück."""
        gegen = {"links": "rechts", "rechts": "links"}[platz]
        schirm = self.schirm_von(self.rahmen(n))
        halb = platz_in(gegen, self.frei(schirm))
        for f in self.sichtbare(schirm):
            if f != n and schnitt(self.rahmen(f), halb) > halb[2] * halb[3] * .1:
                return f if self.auf_platz(f, gegen) else None
        return None

    def verbinde(self, a, b):
        for n in (a, b):
            self.trenne(n)
        self.paare[a], self.paare[b] = b, a

    def trenne(self, n):
        self.paare.pop(self.paare.pop(n, None), None)

    def hole_partner(self):
        """Kommt ein Fenster eines Paares nach vorn, kommt das andere mit."""
        n = self.aktiv
        p = self.paare.get(n)
        if p is None:
            return
        if p not in self.liste or {self.auf_platz(n), self.auf_platz(p)} != {"links", "rechts"}:
            if p not in self.liste or not (self.liste[p]["minimiert"] or self.liste[n]["gross"]):
                self.trenne(n)
            return
        if self.sichtbare()[:2] not in ([n, p], [p, n]):
            self.hebe(p)
            self.hebe(n)

    # ------------------------------------------------------------ Fensterstapel mit Reitern
    def gruppe(self, n):
        return next((g for g in self.gruppen if n in g["mitglieder"]), None)

    def staple(self, n, dazu):
        """Legt das Fenster "dazu" auf den Stapel von n; gibt es noch keinen, entsteht er."""
        if n == dazu or n not in self.liste or dazu not in self.liste:
            return
        rahmen = self.rahmen(n)
        if self.liste[n]["gross"]:
            rahmen = self.frei(self.schirm_von(rahmen))
        self.nimm_heraus(dazu, still=True)
        self.trenne(dazu)
        g = self.gruppe(n)
        if not g:
            self.gruppennummer += 1
            g = {"id": self.gruppennummer, "mitglieder": [n], "vorn": n, "rahmen": None}
            self.gruppen.append(g)
        g["mitglieder"].insert(g["mitglieder"].index(n) + 1, dazu)
        g["vorn"] = dazu
        self.setze(n, rahmen)
        self.stapelGeaendert.emit()
        self.aktiviere(dazu)

    def nimm_heraus(self, n, still=False):
        """Löst ein Fenster aus seinem Stapel; bleibt nur eines übrig, ist auch das wieder ein gewöhnliches Fenster."""
        g = self.gruppe(n)
        if not g:
            return
        rahmen = self.rahmen(n)
        i = g["mitglieder"].index(n)
        g["mitglieder"].remove(n)
        if g["vorn"] == n:
            g["vorn"] = g["mitglieder"][min(i, len(g["mitglieder"]) - 1)]
        self.loese_kleine(rahmen)
        if not still:
            x, y, b, h = rahmen
            self.setze_eines(n, (x + 48, y + 48, b, h))
            self.aktiviere(n)
        self.stapelGeaendert.emit()

    def loese_kleine(self, rahmen=None):
        for g in [g for g in self.gruppen if len(g["mitglieder"]) < 2]:
            self.gruppen.remove(g)
            for n in g["mitglieder"]:
                r = rahmen or g["rahmen"]
                if r:
                    self.setze_eines(n, r)
                if self.liste[n]["minimiert"]:
                    self.aktiviere(n)

    def blaettere(self, um):
        g = self.gruppe(self.ziel())
        if g:
            m = g["mitglieder"]
            self.aktiviere(m[(m.index(g["vorn"]) + um) % len(m)])

    def pflege_stapel(self):
        """Nach jeder Änderung der Fensterliste: Geschlossenes streichen, das aktive Fenster ist vorn."""
        if not self.gruppen:
            return
        for g in self.gruppen:
            uebrig = [n for n in g["mitglieder"] if n in self.liste]
            if g["vorn"] not in uebrig and uebrig:
                i = g["mitglieder"].index(g["vorn"])
                g["vorn"] = uebrig[min(i, len(uebrig) - 1)]
                if len(uebrig) > 1:
                    self.aktiviere(g["vorn"])
            g["mitglieder"] = uebrig
            if self.aktiv in uebrig:
                g["vorn"] = self.aktiv
            vorn = self.liste.get(g["vorn"])
            if vorn and vorn["gross"]:
                self.zustand(g["vorn"], False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
                self.setze(g["vorn"], self.frei(self.schirm_von(self.rahmen(g["vorn"]))))
            elif vorn and vorn["minimiert"]:
                for n in uebrig:
                    if not self.liste[n]["minimiert"]:
                        self.minimiere(n)
        self.loese_kleine()
        self.stapel_folgen()
        self.stapelGeaendert.emit()

    def stapel_folgen(self):
        """Wird das vordere Fenster bewegt oder verändert, ziehen die anderen und die Reiter nach."""
        for g in self.gruppen:
            r = self.rahmen(g["vorn"])
            if r != g["rahmen"] and r[2]:
                g["rahmen"] = r
                x, y, b, h = r
                for n in g["mitglieder"]:
                    if n != g["vorn"]:
                        self.setze_eines(n, (x, y + self.reiterhoehe, b, h - self.reiterhoehe))
                self.stapelGeaendert.emit()

    # ------------------------------------------------------------ Endlosband (nur für Experten, ab Werk aus)
    def ordne_band(self):
        """Alle Fenster liegen in einer langen Reihe; zu sehen ist immer der Teil mit dem aktiven Fenster.
        Was links oder rechts davon liegt, wartet verdeckt unter dem äußersten Fenster."""
        da = [n for n in reversed(self.sichtbare(0)) if n != self.abgerissen and self.liste[n]["art"] == "_NET_WM_WINDOW_TYPE_NORMAL"]
        reihe = [n for n in self.bandreihe if n in da]
        alt = self.bandreihe_aktiv if self.bandreihe_aktiv in reihe else None
        for n in da:
            if n not in reihe:
                reihe.insert(reihe.index(alt) + 1 if alt else len(reihe), n)
                alt = alt and n     # Gehen zwei zugleich auf, liegen sie in der Reihenfolge, in der sie kamen.
        self.bandreihe = reihe
        if self.aktiv in reihe:
            self.bandreihe_aktiv = self.aktiv
        if not reihe:
            self.bandstand = None
            return
        k = min(self.band, len(reihe))
        i = reihe.index(self.bandreihe_aktiv) if self.bandreihe_aktiv in reihe else 0
        self.bandstart = max(0, min(max(min(self.bandstart, i), i - k + 1), len(reihe) - k))
        frei = self.frei(0)
        stand = (tuple(reihe), self.bandstart, k, frei)
        if stand == self.bandstand:
            return
        self.bandstand = stand
        x, y, b, h = frei
        sichtbar = reihe[self.bandstart:self.bandstart + k]
        for j, n in enumerate(reihe):
            s = max(0, min(j - self.bandstart, k - 1))
            x0, x1 = x + round(b * s / k), x + round(b * (s + 1) / k)
            if not self.liste[n]["gross"]:
                self.setze(n, (x0, y, x1 - x0, h))
        for n in sichtbar:
            if n != self.aktiv:
                self.hebe(n)
        if self.aktiv in sichtbar:
            self.hebe(self.aktiv)

    bandreihe_aktiv = 0

    def band_weiter(self, um, tauschen=False):
        """Win+Pfeil geht zum Nachbarn auf dem Band, mit Umschalt rückt das Fenster selbst weiter."""
        r, n = self.bandreihe, self.bandreihe_aktiv     # schon das Ziel des vorigen Tastendrucks, auch wenn es noch unterwegs ist
        if n not in r:
            return None
        i = r.index(n)
        j = i + um
        if 0 <= j < len(r):
            if tauschen:
                r[i], r[j] = r[j], r[i]
                self.ordne_band()
            else:
                self.aktiviere(r[j])
                self.bandreihe_aktiv = r[j]
                i = j
        return r.index(n) + 1 if tauschen else i + 1, len(r)

    # ------------------------------------------------------------ Ziehen an den Rand wie in Windows
    def maus(self, was):
        if was == "maus-unten":
            self.gezogen = None
            if self.ordner:
                self.ordner.gezogen = None
            self.vor_dem_druck, self.abgerissen = frozenset(self.liste), 0
            self.bewegt_sich.clear()
            if self.andocken or self.band or self.ordner and self.ordner.an:
                self.zieher.start()
        elif was == "maus-oben" and self.zieher.isActive():
            if self.gezogen and not (self.ordner and self.ordner.wo(self.gezogen["nr"])):
                self.ziehen()       # ein schneller Wurf an den Rand läge sonst zwischen zwei Blicken; das Ordnen sieht selbst nach
            self.zieher.stop()
            g, lose = self.gezogen, self.abgerissen
            self.lass_ab()
            self.gezogen, self.abgerissen = None, 0
            if g and g["platz"]:
                QTimer.singleShot(60, lambda: self.am_rand(g["nr"], g["platz"]))
            if lose:                # erst jetzt bekommt es seinen Platz beim Ordnen
                self.merker.start()

    def lass_ab(self):
        """Nimmt alle Vorschauen weg, die beim Ziehen erschienen sind."""
        g = self.gezogen or {}
        if g.get("wahl"):
            self.platzwahl.emit(None)
        if g.get("ziel") or g.get("platz"):
            self.kante.emit(None)

    def haengt_an_maus(self, n):
        """Browser machen aus einem herausgezogenen Reiter noch während des Ziehens ein neues Fenster und bewegen es selbst.
        Es gehört demselben Programm wie ein Fenster von vorher, und die Maus hält es oben fest."""
        e = self.liste.get(n)
        if not e or n in self.vor_dem_druck or not e["pid"] or not self.normal(e):
            return False
        if not any(self.liste[v]["pid"] == e["pid"] for v in self.vor_dem_druck if v in self.liste):
            return False
        p = self.wurzel.query_pointer()
        x, y, b, _ = self.rahmen(n)
        return bool(p.mask & X.Button1Mask) and x <= p.root_x < x + b and y <= p.root_y < y + 3 * self.reiterhoehe

    def am_rand(self, n, platz):
        if n not in list(self.lese(self.wurzel, "_NET_CLIENT_LIST") or []):
            return      # der Browser hat das Fenster inzwischen als Reiter in ein anderes gesteckt
        i, p = platz
        self.vorher[n] = self.gezogen_start
        if p != "gross":
            self.setze(n, platz_in(p, self.frei(i)))
            self.abgelegt.emit(n, p)
        elif self.gruppe(n):
            self.setze(n, self.frei(i))
        else:
            # Openbox nimmt den Bildschirm, auf dem das meiste vom Fenster liegt; gemeint ist der mit der Maus.
            # Oben darf nichts hinausragen, sonst läge die Titelleiste nach dem Verkleinern außerhalb.
            r, (fx, fy, fb, fh) = self.rahmen(n), self.frei(i)
            if self.schirm_von(r) != i or r[1] < fy:
                b, h = min(r[2], fb), min(r[3], fh)
                self.setze(n, (min(max(r[0], fx), fx + fb - b), min(max(r[1], fy), fy + fh - h), b, h))
            self.mache_gross(n)

    def ziehen(self):
        # Frisch nachsehen: Der Klick macht das Fenster vielleicht gerade erst aktiv, und mitten im Ziehen
        # wechselt es, wenn ein Browser einen Reiter herauslöst oder in ein anderes Fenster steckt.
        aktiv = (self.lese(self.wurzel, "_NET_ACTIVE_WINDOW") or [0])[0]
        if aktiv in self.liste and self.normal(self.liste[aktiv]) and aktiv != (self.gezogen or {}).get("nr"):
            self.lass_ab()
            ab = (self.gezogen or {}).get("ab", self.wurzel.query_pointer().root_y)
            self.gezogen = {"nr": aktiv, "start": self.rahmen(aktiv), "platz": None, "zieht": False, "ab": ab}
            if aktiv != self.abgerissen:
                return
        if self.gezogen is None:
            return
        g = self.gezogen
        p = self.wurzel.query_pointer()
        x, y = p.root_x, p.root_y
        g["ab"] = max(g["ab"], y)       # tiefster Punkt; von dort zählt der Weg nach oben
        if g["nr"] == self.abgerissen and not g["zieht"]:
            g["zieht"] = True
            self.gezogen_start = g["start"]
        if not g["zieht"]:
            r = self.rahmen(g["nr"])
            if r[2:] != g["start"][2:]:         # Größe ändern ist kein Ziehen
                g["start"] = r
                if self.ordner:
                    self.ordner.halte_fest()
                return
            if abs(r[0] - g["start"][0]) + abs(r[1] - g["start"][1]) < 12:
                return
            g["zieht"] = True
            self.gezogen_start = g["start"]
        if self.ordner and self.ordner.wo(g["nr"]):
            self.ordner.halte_fest()
            ziel = self.ordner.zielplatz(g["nr"])       # hier tauschen gleich zwei Fenster
            if ziel != g.get("ziel"):
                g["ziel"] = ziel
                self.kante.emit(ziel)
            return
        if not self.andocken:
            return
        s = self.schirme()
        i = next((k for k, (sx, sy, b, h) in enumerate(s) if sx <= x < sx + b and sy <= y < sy + h), 0)
        sx, sy, b, h = s[i]
        platz = None
        ecke = h // 5
        if x <= sx + 2 and not any(o[0] + o[2] == sx for o in s):
            platz = (i, "obenlinks" if y < sy + ecke else "untenlinks" if y > sy + h - ecke else "links")
        elif x >= sx + b - 3 and not any(o[0] == sx + b for o in s):
            platz = (i, "obenrechts" if y < sy + ecke else "untenrechts" if y > sy + h - ecke else "rechts")
        elif y <= sy + 2:
            platz = (i, "gross")
        if (g["nr"] == self.abgerissen or g["nr"] in self.bewegt_sich) and platz is None and self.ueber_reitern(g["nr"], x, y):
            if g.get("wahl"):
                g["wahl"] = None
                self.platzwahl.emit(None)
        else:
            platz = self.waehle_platz(g, i, x, y) or platz
        if platz != g["platz"]:
            g["platz"] = platz
            self.kante.emit(None if platz is None else self.frei(i) if platz[1] == "gross" else platz_in(platz[1], self.frei(i)))

    def ueber_reitern(self, n, x, y):
        """Zeigt die Maus auf die Reiter eines anderen Fensters desselben Programms? Dann soll der Reiter dort hinein."""
        for f in self.sichtbare(alle=True):
            if f != n:
                fx, fy, fb, fh = self.rahmen(f)
                if fx <= x < fx + fb and fy <= y < fy + fh:
                    return self.liste[f]["pid"] == self.liste[n]["pid"] and y < fy + 1.5 * self.reiterhoehe
        return False

    def waehle_platz(self, g, i, x, y):
        """Zeigt oben am Bildschirm die Aufteilungen und nennt den Platz unter der Maus."""
        wahl, mass = g.get("wahl"), self.reiterhoehe / REITER
        if wahl:
            if wahl["schirm"] != i or y > wahl["lage"][1] + wahl["lage"][3] + 50 * mass:
                g["wahl"] = None
                self.platzwahl.emit(None)
                return None
        elif self.mit_platzwahl and y < self.schirme()[i][1] + self.schirme()[i][3] // 4:
            frei = self.frei(i)
            if platzwahl.erscheint(y, g["ab"], frei[1], mass):
                wahl = g["wahl"] = {**platzwahl.auswahl(frei, PLAETZE, mass), "schirm": i, "feld": None}
                self.platzwahl.emit(wahl)
        if not wahl:
            return None
        feld = platzwahl.treffer(wahl, x, y)
        if feld != wahl["feld"]:
            wahl["feld"] = feld
            self.neues_feld = feld or (-1, -1)
            QTimer.singleShot(0, lambda: self.platzfeld.emit(*self.neues_feld))       # nach der Vorschau, damit die Auswahl darüber liegt
        return (i, wahl["karten"][feld[0]][1][feld[1]][0]) if feld else None

    def ordne_neu(self, angelegt):
        for n, schirm, platz in angelegt:
            if n in self.liste and not (self.ordner and self.ordner.wo(n)):
                if platz == "ganz" and not self.innen(schirm):
                    self.gefuellt.discard(n)
                    self.mache_gross(n)
                else:
                    self.setze(n, self.frei(schirm) if platz == "ganz" else platz_in(platz, self.frei(schirm)))
        if self.ordner:
            self.ordner.pflege()

    def lose(self, angelegt):
        """Alle Fenster ohne festen Platz: (Nummer, Lage, Bildschirm, freie Fläche)."""
        fest, aus = {n for n, _, _ in angelegt}, []
        for e in self.programme():
            if e["nr"] not in fest and not e["gross"] and not e["voll"] and not (self.ordner and self.ordner.wo(e["nr"])):
                r = self.rahmen(e["nr"])
                s = self.schirm_von(r)
                aus.append((e["nr"], r, s, self.frei(s)))
        return aus

    def hole_hervor(self, lose):
        """Rückt Fenster beiseite, die eine Leiste seitdem verdeckt: Ohne Titelleiste ließen sie sich nicht mehr greifen."""
        fertig = set()
        for n, r, schirm, alt in lose:
            if n in self.liste and n not in fertig:
                fertig |= set((self.gruppe(n) or {"mitglieder": ()})["mitglieder"])
                neu = leisten.hinein(r, alt, self.frei(schirm))
                if neu != r:
                    self.setze(n, neu)

    # ------------------------------------------------------------ Eigene Fenster einrichten
    def flaechenmass(self):
        """Breite und Höhe aller Bildschirme zusammen."""
        g = self.wurzel.get_geometry()
        return g.width, g.height

    def als_leiste(self, nummer, rand, innen=False, eingabe=None, darunter=False):
        """rand: was Fenster frei lassen sollen. innen: Dort grenzt noch ein Bildschirm an.

        Openbox würde mit diesem Rand den Nachbarn verkleinern. Dann kennt ihn nur Rastona selbst und hält ihn frei (halte_frei).
        """
        w = self.fenster(nummer)
        self.leisten.add(nummer)
        strut = [0] * 12 if innen else rand
        w.change_property(self.a("_RASTONA_RAND"), Xatom.CARDINAL, 32, rand)
        w.change_property(self.a("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [self.a("_NET_WM_WINDOW_TYPE_DOCK")])
        w.change_property(self.a("_NET_WM_DESKTOP"), Xatom.CARDINAL, 32, [0xFFFFFFFF])
        w.change_property(self.a("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32, strut)
        w.change_property(self.a("_NET_WM_STRUT"), Xatom.CARDINAL, 32, strut[:4])
        if eingabe:
            w.shape_rectangles(shape.SO.Set, shape.SK.Input, 0, 0, 0,
                               [{"x": eingabe[0], "y": eingabe[1], "width": eingabe[2], "height": eingabe[3]}])
        # Ein noch nicht gezeigtes Fenster bringt seinen Zustand mit, bei einem gezeigten ändert ihn nur der Fensterverwalter.
        unten = self.a("_NET_WM_STATE_BELOW")
        if (unten in (self.lese(w, "_NET_WM_STATE") or [])) != darunter:
            if w.get_attributes().map_state == X.IsUnmapped:
                w.change_property(self.a("_NET_WM_STATE"), Xatom.ATOM, 32, [unten] if darunter else [])
            else:
                self.zustand(nummer, darunter, "BELOW")
        self.d.flush()

    def als_widget(self, nummer, rand, innen=False):
        """Ein Widget in einem eigenen Fenster: auf allen Arbeitsflächen und vor den Programmen. rand wie bei als_leiste."""
        w = self.fenster(nummer)
        (self.leisten.add if any(rand) else self.leisten.discard)(nummer)
        w.change_property(self.a("_RASTONA_RAND"), Xatom.CARDINAL, 32, rand)
        if w.get_attributes().map_state == X.IsUnmapped:
            w.change_property(self.a("_NET_WM_DESKTOP"), Xatom.CARDINAL, 32, [0xFFFFFFFF])
        strut = [0] * 12 if innen else rand
        w.change_property(self.a("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32, strut)
        w.change_property(self.a("_NET_WM_STRUT"), Xatom.CARDINAL, 32, strut[:4])
        self.d.flush()

    def ohne_rand(self, nummer):
        w = self.fenster(nummer)
        for name in ("_RASTONA_RAND", "_NET_WM_STRUT_PARTIAL", "_NET_WM_STRUT"):
            w.delete_property(self.a(name))
        self.d.flush()

    # ---- Ganz große Fenster neben einer Leiste, die an einen anderen Bildschirm grenzt: Openbox legte sie unter die Leiste.
    innenraender = False        # gibt es so eine Leiste?

    def innen(self, schirm):
        """Belegt eine Leiste, von der Openbox nichts weiß, einen Teil dieses Bildschirms?"""
        if not self.innenraender:
            return False
        s = self.schirme()[schirm]
        for n in self.leisten:
            v = self.lese(self.fenster(n), "_RASTONA_RAND")
            if v and any(v) and not any(self.lese(self.fenster(n), "_NET_WM_STRUT_PARTIAL") or ()):
                g = self.wurzel.translate_coords(self.fenster(n), 0, 0)
                if s[0] <= g.x < s[0] + s[2] and s[1] <= g.y < s[1] + s[3]:
                    return True
        return False

    def halte_frei(self):
        """Macht aus einem ganz großen Fenster eines, das genau die freie Fläche füllt. Der nächste Klick auf „groß“ stellt es zurück."""
        for n, e in list(self.liste.items()):
            if e["gross"] and not e["voll"] and not e["minimiert"] and self.normal(e) and n not in self.wandelt:
                schirm = self.schirm_von(self.rahmen(n))
                if self.innen(schirm):
                    self.wandelt.add(n)
                    self.zustand(n, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
                    QTimer.singleShot(80, lambda n=n, schirm=schirm: self.fuelle(n, schirm))

    def fuelle(self, n, schirm):
        self.wandelt.discard(n)
        if n not in self.liste or schirm >= len(self.schirme()):
            return
        if n in self.gefuellt and self.fuellt(n):
            self.gefuellt.discard(n)
            self.zurueck(n)
            return
        if n not in self.vorher:
            self.vorher[n] = self.rahmen(n)
        self.gefuellt.add(n)
        self.setze(n, self.frei(schirm))

    def fuellt(self, n):
        """Füllt dieses Fenster gerade die freie Fläche, ohne für Openbox ganz groß zu sein?"""
        r = self.rahmen(n)
        return n in self.gefuellt and all(abs(a - b) <= 16 for a, b in zip(r, self.frei(self.schirm_von(r))))

    def setze_luecke(self, g):
        if g != luecke[0]:
            liegt = self.angelegte()
            luecke[0] = g
            self.ordne_neu(liegt)

    # ---- Vorhang: ein Standbild des Bildschirms, das Klicks durchlässt. Es verdeckt, dass ohne Compositor alles Durchsichtige schwarz ist.
    vorhang = None
    tischfenster = 0

    def vorhang_zu(self, auch_grund):
        """Der X-Server kopiert den Bildschirm selbst; so kostet es auch bei großen Bildschirmen kaum Zeit.

        picom ab Fassung 12 zeichnet sein erstes Bild, bevor es die Fenster kennt: nur den Hintergrund aus _XROOTPMAP_ID,
        ohne diese Angabe schwarz. Darum steht das Standbild mit `auch_grund` so lange auch dort. Ältere Fassungen brauchen das
        nicht und stürzen ab, wenn die Angabe wieder verschwindet."""
        if self.vorhang:        # Der Compositor setzt vielleicht gerade aus, ein neues Bild wäre schwarz.
            return
        w = self.wurzel
        g = w.get_geometry()
        bild = w.create_pixmap(g.width, g.height, g.depth)
        gc = w.create_gc(subwindow_mode=X.IncludeInferiors, graphics_exposures=False)
        bild.copy_area(gc, w, 0, 0, g.width, g.height, 0, 0)
        v = w.create_window(0, 0, g.width, g.height, 0, g.depth, background_pixmap=bild, override_redirect=True)
        v.set_wm_class("rastona", "rastona")        # davon nimmt picom Schatten und Überblenden aus
        v.set_wm_name("Rastona-Vorhang")
        v.shape_rectangles(shape.SO.Set, shape.SK.Input, 0, 0, 0, [])
        v.map()
        gc.free()
        alt = None
        if auch_grund:
            alt = w.get_full_property(self.a("_XROOTPMAP_ID"), Xatom.PIXMAP)
            w.change_property(self.a("_XROOTPMAP_ID"), Xatom.PIXMAP, 32, [bild.id])
        self.d.sync()
        self.vorhang = v, bild, auch_grund, alt and list(alt.value)

    def vorhang_auf(self):
        if self.vorhang:
            v, bild, auch_grund, alt = self.vorhang
            if alt:
                self.wurzel.change_property(self.a("_XROOTPMAP_ID"), Xatom.PIXMAP, 32, alt)
            elif auch_grund:
                self.wurzel.delete_property(self.a("_XROOTPMAP_ID"))
            self.d.sync()
            self.vorhang = None
            if not self.gleiter.vergehe(v.id, bild.id):
                v.destroy()
                bild.free()
                self.d.flush()

    def als_schreibtisch(self, nummer):
        self.tischfenster = nummer
        w = self.fenster(nummer)
        w.change_property(self.a("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [self.a("_NET_WM_WINDOW_TYPE_DESKTOP")])
        self.d.flush()

    def ueber_alles(self, nummer):
        """Legt ein Fenster in echten Bildpunkten über alle Bildschirme. Qt verrechnet sich dabei, sobald die Schrift größer als 100 % ist."""
        s = self.schirme()
        x, y = min(r[0] for r in s), min(r[1] for r in s)
        self.fenster(nummer).configure(x=x, y=y, width=max(r[0] + r[2] for r in s) - x, height=max(r[1] + r[3] for r in s) - y)
        self.d.flush()

    def als_reiter(self, nummer, zu):
        """Reiter gehören zu einem Fenster: Sie liegen immer darüber, wechseln und verschwinden mit ihm."""
        self.fenster(nummer).change_property(self.a("WM_TRANSIENT_FOR"), Xatom.WINDOW, 32, [zu])
        self.d.flush()

    def durchlaessig(self, nummer):
        self.fenster(nummer).shape_rectangles(shape.SO.Set, shape.SK.Input, 0, 0, 0, [])
        self.d.flush()

    def hat_schatten(self):
        """Läuft ein Compositor? Ohne ihn gibt es keine Durchsichtigkeit."""
        return self.d.get_selection_owner(self.a("_NET_WM_CM_S0")) != X.NONE
