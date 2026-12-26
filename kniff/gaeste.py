"""Fremde Fenster als Reiter in „Dateien“: Terminals von Kniff und der Browser, den man ohnehin benutzt.

Ein Gast bleibt ein eigenes Programm. Sein Fenster hängt nur nicht mehr am Bildschirm, sondern im Fenster von „Dateien“ (dem Wirt),
unter den Reitern. Diese Datei übernimmt dafür, was sonst die Fensterverwaltung tut: Platz, Tasten, Zeigen und Verbergen.

  Browser    öffnet ein gewöhnliches Fenster; es wird geholt und auf Wunsch wieder auf den Bildschirm gestellt
  Terminal   legt seinen Reiter selbst in ein rahmenloses Fenster (kniff/terminal.py, Gastfenster). Die Shell läuft beim Umzug weiter.

Beide Seiten rufen einander über D-Bus, siehe zuruf.py. In QML heißt dieses Objekt „G“.
"""
import ctypes
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

import gi
from PyQt6 import sip
from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication
from Xlib import X, XK, Xatom, error
from Xlib import display as xdisplay
from Xlib.protocol import event as xevent

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .programme import Programme  # noqa: E402
from .zuruf import GASTPFAD, TERMINAL, kniff, rufe  # noqa: E402

FRIST = 40          # so lange darf ein Browser zum Starten brauchen, in Sekunden
SPERREN = [a | b for a in (0, X.LockMask) for b in (0, X.Mod2Mask)]       # Feststelltaste und Ziffernblock dürfen an sein


def kurzer_titel(titel, namen):
    """„Wetter — Mozilla Firefox“ -> „Wetter“: Dass es der Browser ist, zeigt schon das Zeichen auf dem Reiter."""
    vorn, _strich, hinten = re.sub(r"\s+[—–-]\s+(?=[^—–-]*$)", "\0", titel, count=1).partition("\0")
    klein = (hinten or vorn).casefold()
    if any(n in klein for n in namen):
        return vorn if hinten else ""
    return titel


def neues_fenster_aktion(aktionen):
    """Firefox, Chrome und viele andere bringen in ihrer .desktop-Datei die Aktion „neues Fenster“ mit."""
    return next((a for a in aktionen if re.sub(r"[^a-z]", "", a.casefold()) == "newwindow"), None)


class Rettung:
    """Sagt dem Bildschirm: Verschwindet „Dateien“ unerwartet, kommen die Gäste zurück auf den Bildschirm, statt mit unterzugehen.

    Das geht nur über die Verbindung, der das Fenster des Wirts gehört, also die von Qt. PyQt6 reicht sie nicht heraus.
    Klappt der Umweg nicht, läuft alles Übrige trotzdem."""

    def __init__(self, app):
        self.xcb = self.bund = None
        try:
            finde = ctypes.CDLL("libQt6Gui.so.6")._ZNK15QGuiApplication16resolveInterfaceEPKci
            finde.restype, finde.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            ding = finde(sip.unwrapinstance(app), b"QX11Application", 1)
            if ding and QGuiApplication.platformName() == "xcb":
                tafel = ctypes.cast(ctypes.cast(ding, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
                self.bund = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)(tafel[3])(ding)      # nach zwei Destruktoren und display(): connection()
                # Die gewöhnliche Liste (xcb_change_save_set) genügt nicht: Sie rettet nur in den Rahmen des Wirts, und der verschwindet auch.
                self.xfixes = ctypes.CDLL("libxcb-xfixes.so.0")
                self.xfixes.xcb_xfixes_change_save_set.argtypes = [ctypes.c_void_p, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint32]
                self.xcb = ctypes.CDLL("libxcb.so.1")
                self.xcb.xcb_flush.argtypes = [ctypes.c_void_p]
        except (OSError, AttributeError) as f:
            print("kniff: Gäste sind beim Absturz nicht gesichert:", f, file=sys.stderr)

    def merke(self, nummer, an):
        if self.xcb and self.bund:
            self.xfixes.xcb_xfixes_change_save_set(self.bund, 0 if an else 1, 1, 0, nummer)      # 1: auf den Bildschirm, 0: und dort zeigen
            self.xcb.xcb_flush(self.bund)


class Gast(QObject):
    """Ein Reiter mit fremdem Inhalt. Nummer 0: Das Fenster ist noch unterwegs."""
    geaendert = pyqtSignal()
    weg = pyqtSignal()

    def __init__(self, gaeste, art):
        super().__init__(gaeste)
        self.art_, self.nr, self.titel_, self.wirt, self.eigen = art, 0, "", 0, []

    gast = pyqtProperty(bool, lambda s: True, constant=True)
    art = pyqtProperty(str, lambda s: s.art_, constant=True)
    name = pyqtProperty(str, lambda s: "Terminal" if s.art_ == "terminal" else "Browser", constant=True)
    da = pyqtProperty(bool, lambda s: s.nr != 0, notify=geaendert)
    titel = pyqtProperty(str, lambda s: s.titel_ or s.name, notify=geaendert)
    nummer = pyqtProperty(str, lambda s: str(s.nr), notify=geaendert)
    # Was ein Reiter sonst noch gefragt wird, siehe Blick
    uri = pyqtProperty(str, lambda s: "", constant=True)
    start = pyqtProperty(bool, lambda s: False, constant=True)
    papierkorb = pyqtProperty(bool, lambda s: False, constant=True)
    etikett = pyqtProperty(bool, lambda s: False, constant=True)


class Wirt:
    """Ein Fenster von „Dateien“, aus Sicht des Bildschirms."""

    def __init__(self, w):
        self.w, self.jetzt, self.kopf, self.rand, self.greift = w, None, 0, 0, False


class Gaeste(QObject):
    kommt = pyqtSignal(int, QObject, str, bool)             # Wirt, Gast, wohin (vorn, hinten, Nummer eines Gastes), gleich zeigen?
    weiter = pyqtSignal(int, int)                           # Wirt, um wie viele Reiter
    springe = pyqtSignal(int, int)                          # Wirt, zu welchem Reiter
    schiebe = pyqtSignal(int, int)
    dazu = pyqtSignal(int, str, str)                        # Wirt, was dazukommt, Ordner
    mische = pyqtSignal(str, str, str, "QVariantList")      # Terminalfenster, was dazukommt, Ordner, Platz
    meldung = pyqtSignal(str, bool)

    def __init__(self, app):
        super().__init__()
        self.d = xdisplay.Display()
        self.d.set_error_handler(lambda *a: None)       # Fenster verschwinden jederzeit; Anfragen danach sind normal
        self.wurzel = self.d.screen().root
        self.rettung = Rettung(app)
        self.wirte, self.gaeste, self.marken, self.marke = {}, {}, {}, 0
        self.wartende = []                              # Browser, die gerade ein Fenster öffnen: (Gast, Fenster vorher, bis wann)
        self.wurzel.change_attributes(event_mask=X.PropertyChangeMask)
        self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
        self.horcher.activated.connect(self.ereignisse)
        self.warteuhr = QTimer(self, interval=250)
        self.warteuhr.timeout.connect(self.suche_browser)
        self.programme = None
        self.sprungtasten = {self.d.keysym_to_keycode(XK.string_to_keysym(n)): n for n in (*"123456789", "Prior", "Next")}
        self.sprungtasten.pop(0, None)

    # ---- Grundlagen
    def a(self, name):
        return self.d.get_atom(name)            # merkt sich die Antwort, anders als intern_atom

    def x(self, nr):
        return self.d.create_resource_object("window", nr)

    def lies(self, w, name):
        try:
            p = w.get_full_property(self.a(name), X.AnyPropertyType)
        except (error.XError, struct.error, ValueError):
            return None
        return p.value if p is not None else None

    def text(self, w, name):
        v = self.lies(w, name)
        return v.decode("utf-8", "replace").strip("\0") if isinstance(v, bytes) else ""

    def titel_von(self, nr):
        return self.text(self.x(nr), "_NET_WM_NAME") or self.text(self.x(nr), "WM_NAME")

    def klasse(self, nr):
        teile = self.text(self.x(nr), "WM_CLASS").split("\0")
        return {"instanz": teile[0], "klasse": teile[-1], "gtk": self.text(self.x(nr), "_GTK_APPLICATION_ID"), "nr": nr}

    def fensterliste(self, oben_zuerst=False):
        l = list(self.lies(self.wurzel, "_NET_CLIENT_LIST_STACKING" if oben_zuerst else "_NET_CLIENT_LIST") or [])
        return l[::-1] if oben_zuerst else l

    def lage(self, nr):
        """Platz eines Fensters auf dem Bildschirm, ohne Rahmen."""
        try:
            g = self.x(nr).get_geometry()
            p = self.wurzel.translate_coords(self.x(nr), 0, 0)
            return p.x, p.y, g.width, g.height
        except (error.XError, AttributeError):
            return None

    # ---- Browser finden
    def browser(self):
        """Der Standardbrowser, sonst irgendeiner: (Kennung, AppInfo) oder None."""
        self.programme = p = Programme()
        for art in ("x-scheme-handler/https", "x-scheme-handler/http", "text/html"):
            i = Gio.AppInfo.get_default_for_type(art, False)
            k = (i.get_id() or "")[:-8] if i else ""
            if k in p.alle and self.ist_browser(k):
                return k, p.alle[k]
        return next(((k, i) for k, i in p.alle.items() if self.ist_browser(k)), None)

    def ist_browser(self, k):
        i = self.programme.alle.get(k)
        return bool(i and "WebBrowser" in (i.get_categories() or "").split(";"))

    def browsernamen(self, k):
        i = self.programme.alle.get(k)
        roh = [k.split(".")[-1], i.get_startup_wm_class() or "", i.get_display_name(), Path((i.get_executable() or "").split(" ")[0]).name] if i else [k]
        return list(dict.fromkeys(n.casefold() for n in roh if len(n) > 2 and n not in ("env", "flatpak", "snap")))

    def gehoert(self, nr, k):
        """Ist das ein gewöhnliches Fenster dieses Browsers?"""
        w = self.x(nr)
        art = self.lies(w, "_NET_WM_WINDOW_TYPE")
        if self.lies(w, "WM_TRANSIENT_FOR") or art and self.a("_NET_WM_WINDOW_TYPE_NORMAL") not in art:
            return False
        f = self.klasse(nr)
        if self.programme.zu_fenster(f) == k:
            return True
        klasse = f["klasse"].casefold()         # „firefox-esr“ gehört auch zu einem Eintrag, der nur „firefox“ heißt
        return len(klasse) > 2 and any(klasse.startswith(n) or n.startswith(klasse) for n in self.browsernamen(k))

    # ---- Aufrufe aus QML
    @pyqtSlot(QObject, result=int)
    def melde_an(self, w):
        nr = int(w.winId())
        self.wirte[nr] = Wirt(w)
        self.x(nr).change_attributes(event_mask=X.StructureNotifyMask | X.FocusChangeMask)
        self.d.flush()
        return nr

    @pyqtSlot(int)
    def melde_ab(self, nr):
        self.wirte.pop(nr, None)

    @pyqtSlot(int, result=QObject)
    def fenster(self, nr):
        return self.wirte[nr].w if nr in self.wirte else None

    @pyqtSlot(int, int, int)
    def raender(self, nr, kopf, rand):
        if h := self.wirte.get(nr):
            h.kopf, h.rand = kopf, rand
            self.lege(nr)

    @pyqtSlot(str, str, result=QObject)
    def neu(self, art, ort):
        """Ein neuer Reiter. Er ist sofort da, sein Fenster kommt nach."""
        if art == "terminal":
            self.marke += 1
            g = self.marken[str(self.marke)] = Gast(self, art)
            self.ruf_terminal("neu", self.marke, ort)
            return g
        b = self.browser()
        if not b:
            self.meldung.emit("Hier ist noch kein Browser eingerichtet.", False)
            return None
        k, i = b
        g = Gast(self, "browser")
        g.eigen = self.browsernamen(k)
        self.wartende.append((g, k, set(self.fensterliste()), time.monotonic() + FRIST))
        self.warteuhr.start()
        aktion = neues_fenster_aktion(i.list_actions())
        os.chdir(Path.home())
        try:
            if aktion:
                i.launch_action(aktion, None)
            else:
                i.launch([], None)
        except GLib.Error as f:
            self.wartende.pop()
            self.meldung.emit(f"{i.get_display_name()} startet nicht: {f.message}", False)
            return None
        return g

    def ruf_terminal(self, was, *werte):
        """Läuft noch kein Terminal, startet eines und bekommt denselben Auftrag."""
        rufe(TERMINAL, GASTPFAD, was, *werte, sonst=lambda: subprocess.Popen(
            [*kniff(), "terminal", "--gast", was, *(str(w) for w in werte)], cwd=Path.home(), start_new_session=True))

    @pyqtSlot(result="QVariantList")
    def offene(self):
        """Fenster, die sich hereinholen lassen."""
        self.programme = Programme()
        browser, aus = [k for k in self.programme.alle if self.ist_browser(k)], []
        for nr in self.fensterliste(True):
            k = self.klasse(nr)["klasse"]
            if k.startswith(("kniff-terminal", "kniff-server-")):
                aus.append({"nr": nr, "art": "terminal", "titel": self.titel_von(nr) or "Terminal"})
            elif wer := next((b for b in browser if self.gehoert(nr, b)), None):
                aus.append({"nr": nr, "art": "browser", "titel": kurzer_titel(self.titel_von(nr), self.browsernamen(wer)) or "Browser", "wer": wer})
        return aus

    @pyqtSlot(int, "QVariant")
    def hole(self, wirt, o):
        """Holt ein offenes Fenster herein; ein Terminal bringt alle seine Reiter mit."""
        o = o.toVariant() if hasattr(o, "toVariant") else o
        nr = int(o["nr"])
        if o["art"] == "terminal":
            self.ruf_terminal("hinein", nr, wirt, o.get("wohin", "hinten"))
        elif nr in self.fensterliste():
            g = Gast(self, "browser")
            g.eigen = self.browsernamen(o["wer"])
            self.nimm(g, nr)
            self.kommt.emit(wirt, g, "hinten", True)

    @pyqtSlot(int)
    def hole_gezogenen(self, wirt):
        self.ruf_terminal("gezogen", wirt)

    @pyqtSlot(int, QObject)
    def zeige(self, wirt, g):
        """Dieser Gast ist jetzt vorn; None: ein Ordner."""
        h = self.wirte.get(wirt)
        if not h:
            return
        alt, h.jetzt = h.jetzt, g if isinstance(g, Gast) else None
        if h.jetzt:
            h.jetzt.wirt = wirt
            if h.jetzt.nr:
                self.haenge_ein(h.jetzt)
        if alt and alt is not h.jetzt and alt.nr and alt.wirt == wirt:
            self.verbirg(alt)
        self.greife(wirt, h)
        if h.jetzt or alt:
            self.gib_tasten(wirt)
        self.d.flush()

    @pyqtSlot(QObject)
    def schliesse(self, g):
        """Bittet den Gast zu gehen. Er darf vorher noch fragen; ist er weg, meldet er sich mit „weg“."""
        if not g.nr:
            self.vergiss(g)
            return
        w = self.x(g.nr)
        w.send_event(xevent.ClientMessage(window=w, client_type=self.a("WM_PROTOCOLS"), data=(32, [self.a("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0])))
        self.d.flush()

    @pyqtSlot(QObject, str)
    def tue(self, g, was):
        if g.nr:
            self.ruf_terminal("tue", g.nr, was)

    @pyqtSlot(QObject, "QVariantList")
    def dateien(self, g, uris):
        """Dateien, die jemand auf ein Terminal gezogen hat."""
        if g.nr and g.art_ == "terminal":
            self.ruf_terminal("dateien", g.nr, *(u.toString() if hasattr(u, "toString") else u for u in uris))

    # ---- Umziehen
    @pyqtSlot(result="QVariantList")
    def maus(self):
        p = self.wurzel.query_pointer()
        return [p.root_x, p.root_y]

    @pyqtSlot(int, result="QVariant")
    def ziel(self, wirt):
        """Worüber wird ein gezogener Reiter gerade losgelassen? Nur die Reihe der Reiter nimmt ihn auf, sonst wird er ein eigenes Fenster."""
        x, y = self.maus()
        for nr in self.fensterliste(True):
            if self.a("_NET_WM_STATE_HIDDEN") in (self.lies(self.x(nr), "_NET_WM_STATE") or []):
                continue
            r = self.lage(nr)
            if not r or not (r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]):
                continue
            if y < r[1] + 46 * self.faktor():
                if nr in self.wirte:
                    return {"art": "dateien", "nr": nr}
                if self.klasse(nr)["klasse"].startswith(("kniff-terminal", "kniff-server-")):
                    return {"art": "terminal", "nr": nr}
            break
        return {"art": "frei", "nr": 0}

    @pyqtSlot(int, result="QVariantList")
    def platz_von(self, nr):
        return [round(v / self.faktor()) for v in self.lage(nr) or ()]

    @staticmethod
    def faktor():
        return QGuiApplication.instance().devicePixelRatio()

    @pyqtSlot(QObject, int)
    def heraus(self, g, terminal=0):
        """Der Gast wird wieder ein eigenes Fenster, dort wo die Maus ist; ein Terminal darf auch in ein anderes Terminalfenster."""
        if not g.nr:
            return
        x, y = self.maus()
        x, y = x - 60, max(0, y - 16)
        if g.art_ == "terminal":
            self.ruf_terminal("heraus", g.nr, x, y, terminal)       # Es zieht selbst um, danach verschwindet sein Gastfenster.
            return
        w, nr = self.x(g.nr), g.nr
        r = self.lage(nr) or (0, 0, 1000, 700)
        w.change_attributes(event_mask=0)
        w.unmap()
        self.setze_zustand(w, 0)
        w.delete_property(self.a("_NET_WM_STATE"))
        w.reparent(self.wurzel, x, y)
        w.configure(x=x, y=y, width=max(500, r[2] - 40), height=max(360, r[3] - 40))
        w.map()
        self.wurzel.send_event(xevent.ClientMessage(window=w, client_type=self.a("_NET_ACTIVE_WINDOW"), data=(32, [2, X.CurrentTime, 0, 0, 0])),
                               event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        self.d.sync()
        self.rettung.merke(nr, False)
        self.vergiss(g)

    def nimm(self, g, nr):
        """Macht aus einem Fenster einen Gast."""
        w = self.x(nr)
        frei = self.lies(self.wurzel, "_NET_CLIENT_LIST")
        if frei is not None and nr in frei:
            # Erst muss die Fensterverwaltung loslassen (ICCCM 4.1.4), sonst holt sie sich das Fenster zurück.
            w.unmap()
            self.wurzel.send_event(xevent.UnmapNotify(event=self.wurzel, window=w, from_configure=0), event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            self.d.sync()
            ende = time.monotonic() + .5
            while time.monotonic() < ende and (z := self.lies(w, "WM_STATE")) and z[0] != 0:
                time.sleep(.004)
        w.change_attributes(event_mask=X.PropertyChangeMask | X.StructureNotifyMask)
        g.nr = nr
        self.gaeste[nr] = g
        self.rettung.merke(nr, True)
        self.neuer_titel(g)

    def haenge_ein(self, g):
        w, h = self.x(g.nr), self.wirte[g.wirt]
        x, y, b, t = self.platz(g.wirt, h)
        try:
            schon = w.query_tree().parent.id == g.wirt
        except (error.XError, AttributeError):
            return
        if not schon:
            w.unmap()
            w.reparent(self.x(g.wirt), x, y)
            if g.art_ == "terminal":
                self.ruf_terminal("wirt", g.nr, g.wirt)
        # „Bildschirmfüllend“ heißt hier: keine runden Ecken und kein eigener Schatten.
        w.change_property(self.a("_NET_WM_STATE"), Xatom.ATOM, 32, [self.a("_NET_WM_STATE_MAXIMIZED_VERT"), self.a("_NET_WM_STATE_MAXIMIZED_HORZ")])
        self.setze_zustand(w, 1)
        w.configure(x=x, y=y, width=b, height=t, border_width=0, stack_mode=X.Above)
        w.map()
        self.sage_ort(g, x, y, b, t)

    def verbirg(self, g):
        w = self.x(g.nr)
        w.unmap()
        self.setze_zustand(w, 3)

    def setze_zustand(self, w, z):
        w.change_property(self.a("WM_STATE"), self.a("WM_STATE"), 32, [z, 0])

    # ---- Platz
    def platz(self, nr, h):
        f = self.faktor()
        g = self.x(nr).get_geometry()
        k, r = round(h.kopf * f), round(h.rand * f)
        return r, k, max(1, g.width - 2 * r), max(1, g.height - k - r)

    def lege(self, nr):
        h = self.wirte.get(nr)
        if h and h.jetzt and h.jetzt.nr:
            try:
                x, y, b, t = self.platz(nr, h)
            except (error.XError, AttributeError):
                return
            self.x(h.jetzt.nr).configure(x=x, y=y, width=b, height=t)
            self.sage_ort(h.jetzt, x, y, b, t)

    def sage_ort(self, g, x, y, b, t):
        """Menüs des Gastes brauchen seinen Ort auf dem Bildschirm; den erfährt er sonst nur von der Fensterverwaltung."""
        p, w = self.wurzel.translate_coords(self.x(g.wirt), 0, 0), self.x(g.nr)
        if p:
            w.send_event(xevent.ConfigureNotify(event=w, window=w, x=p.x + x, y=p.y + y, width=b, height=t, border_width=0, above_sibling=X.NONE, override=0),
                         event_mask=X.StructureNotifyMask)
        self.d.flush()

    # ---- Tasten
    def greife(self, nr, h):
        """Solange ein Gast vorn ist, bekommt er alle Tasten. Nur der Wechsel zwischen den Reitern bleibt beim Wirt."""
        an = h.jetzt is not None
        if an == h.greift:
            return
        h.greift = an
        for code in self.sprungtasten:
            for s in SPERREN:
                if an:
                    self.x(nr).grab_key(code, X.Mod1Mask | s, True, X.GrabModeAsync, X.GrabModeAsync)
                else:
                    self.x(nr).ungrab_key(code, X.Mod1Mask | s)

    def gib_tasten(self, nr, sicher=False):
        """Die Tasten gehören dem Gast, wenn der Wirt das aktive Fenster ist, sonst bleibt alles beim Alten."""
        h = self.wirte.get(nr)
        if h and self.wurzel.query_pointer().mask & (X.Button1Mask | X.Button2Mask | X.Button3Mask):
            # Bei jedem Klick nimmt Qt sich die Tasten. Gäbe man sie sofort zurück, bräche das Ziehen eines Reiters ab.
            QTimer.singleShot(40, lambda: self.gib_tasten(nr))
        elif h and (sicher or list(self.lies(self.wurzel, "_NET_ACTIVE_WINDOW") or []) == [nr] and self.hat_tasten(nr)):
            self.d.set_input_focus(self.x(h.jetzt.nr if h.jetzt and h.jetzt.nr else nr), X.RevertToParent, X.CurrentTime)
            self.d.flush()

    def hat_tasten(self, nr):
        """Gehen die Tasten gerade in dieses Fenster oder einen Gast darin? Ein eben herausgezogener Reiter hat sie womöglich schon mitgenommen."""
        w = self.d.get_input_focus().focus
        try:
            while not isinstance(w, int):
                if w.id == nr:
                    return True
                w = w.query_tree().parent
        except (error.XError, AttributeError):
            pass
        return False

    # ---- Was auf dem Bildschirm geschieht
    def ereignisse(self):
        while self.d.pending_events():
            e = self.d.next_event()
            nr = getattr(getattr(e, "window", None), "id", 0)
            if e.type == X.KeyPress and nr in self.wirte:
                n = self.sprungtasten.get(e.detail, "")
                if n in ("Prior", "Next"):
                    self.weiter.emit(nr, 1 if n == "Next" else -1)
                elif n:
                    self.springe.emit(nr, int(n) - 1)
            elif e.type == X.PropertyNotify:
                if nr == self.wurzel.id:
                    if self.wartende and e.atom == self.a("_NET_CLIENT_LIST"):
                        self.suche_browser()
                elif nr in self.gaeste and e.atom in (self.a("_NET_WM_NAME"), self.a("WM_NAME")):
                    self.neuer_titel(self.gaeste[nr])
            elif e.type == X.ConfigureNotify and nr in self.wirte:
                self.lege(nr)
            elif e.type == X.FocusIn and nr in self.wirte and self.wirte[nr].jetzt and e.detail in (X.NotifyAncestor, X.NotifyInferior, X.NotifyNonlinear) and e.mode in (X.NotifyNormal, X.NotifyWhileGrabbed):
                self.gib_tasten(nr, True)       # _NET_ACTIVE_WINDOW hinkt hier noch hinterher
            elif e.type == X.DestroyNotify and nr in self.gaeste:
                self.vergiss(self.gaeste[nr])

    def neuer_titel(self, g):
        t = self.titel_von(g.nr)
        g.titel_ = kurzer_titel(t, g.eigen) if g.eigen else t
        g.geaendert.emit()

    def vergiss(self, g):
        self.gaeste.pop(g.nr, None)
        self.wartende = [w for w in self.wartende if w[0] is not g]
        self.marken = {k: v for k, v in self.marken.items() if v is not g}
        for h in self.wirte.values():
            if h.jetzt is g:
                h.jetzt = None
        g.nr = 0
        g.weg.emit()
        QTimer.singleShot(1500, g.deleteLater)

    def angekommen(self, g):
        """Das Fenster zu einem Reiter ist da. Er kann inzwischen vorn sein oder nicht."""
        for nr, h in self.wirte.items():
            if h.jetzt is g:
                self.haenge_ein(g)
                self.gib_tasten(nr)
                return
        self.verbirg(g)
        self.d.flush()

    def suche_browser(self):
        da = self.fensterliste()
        for eintrag in list(self.wartende):
            g, k, vorher, bis = eintrag
            nr = next((n for n in da if n not in vorher and n not in self.gaeste and self.gehoert(n, k)), 0)
            if nr:
                self.wartende.remove(eintrag)
                for andere in self.wartende:
                    andere[2].add(nr)
                self.nimm(g, nr)
                self.angekommen(g)
            elif time.monotonic() > bis:
                self.meldung.emit("Der Browser hat kein Fenster geöffnet.", False)
                self.vergiss(g)
        if not self.wartende:
            self.warteuhr.stop()

    # ---- Rufe vom Terminal
    def ruf(self, was, w):
        if was == "da" and len(w) == 2:
            g = self.marken.pop(w[0], None)
            if g:
                self.nimm(g, int(w[1]))
                self.angekommen(g)
            else:           # der Reiter wurde inzwischen geschlossen
                self.ruf_terminal("tue", w[1], "zu")
        elif was == "kommt" and len(w) > 3:
            nach = w[1]
            for nr in w[3:]:
                g = Gast(self, "terminal")
                self.nimm(g, int(nr))
                self.verbirg(g)
                self.kommt.emit(int(w[0]), g, nach, nr == w[2])
                nach = nr
        elif was in ("weiter", "schiebe") and len(w) == 2 and (g := self.gaeste.get(int(w[0]))):
            (self.weiter if was == "weiter" else self.schiebe).emit(g.wirt, int(w[1]))
        elif was == "dazu" and len(w) == 3 and (g := self.gaeste.get(int(w[0]))):
            self.dazu.emit(g.wirt, w[1], w[2])
        elif was == "mische" and len(w) == 7:
            self.mische.emit(w[0], w[1], w[2], [round(int(v) / self.faktor()) for v in w[3:]])
