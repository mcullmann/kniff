"""Nimmt Maus oder Tastatur zu sich, damit „Ruhige Hand“ und „Eine Taste“ vor allen Programmen entscheiden, was ankommt.

Der Grafikserver löst ein gegriffenes Gerät vom gemeinsamen Zeiger. Was weitergehen soll, löst der Aufrufer über XTEST neu aus. Anders als
bei einzelnen gegriffenen Tasten wirkt das auch, während ein Menü die Tastatur festhält. Endet der Vorgang, auch durch einen Absturz,
gibt der Server die Geräte von selbst zurück; hängt er, beendet ihn der Wachhund.
"""
import os
import threading
import time

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer
from Xlib import X
from Xlib import display as xdisplay
from Xlib.ext import xinput
from Xlib.protocol import rq

TASTE_UNTEN, TASTE_LOS, KNOPF_UNTEN, KNOPF_LOS, WEG = 2, 3, 4, 5, 6       # XI_KeyPress bis XI_Motion
WIEDERHOLT = 1 << 16        # XIKeyRepeat
BERUEHRUNG, GESTE = 8, 9    # Klassen für Touchscreens und Gesten
HAENGT = 4                  # Sekunden ohne Lebenszeichen


class Zeigersprung(rq.Request):
    """XIWarpPointer, das python-xlib nicht kennt"""
    _request = rq.Struct(rq.Card8("opcode"), rq.Opcode(41), rq.RequestLength(), rq.Window("src_window"), rq.Window("dst_window"), rq.Int32("src_x"), rq.Int32("src_y"),
                         rq.Card16("src_width"), rq.Card16("src_height"), rq.Int32("dst_x"), rq.Int32("dst_y"), rq.Card16("deviceid"), rq.Pad(2))


class Wachhund:
    """Beendet den Vorgang, wenn seine Schleife steht: Ein hängendes Programm darf niemandem Maus oder Tastatur wegnehmen."""

    def __init__(self, eltern):
        self.puls = time.monotonic()
        self.uhr = QTimer(eltern, interval=500)
        self.uhr.timeout.connect(self.lebt)
        self.uhr.start()
        threading.Thread(target=self.wache, daemon=True).start()

    def lebt(self):
        self.puls = time.monotonic()

    def wache(self):
        vorher = time.monotonic()
        while True:
            time.sleep(1)
            jetzt = time.monotonic()
            if jetzt - vorher > 3:          # der Rechner hat geschlafen oder war überlastet
                self.puls = jetzt
            vorher = jetzt
            if jetzt - self.puls > HAENGT:
                os._exit(4)


def taugt(g, arten):
    """Ist das ein Gerät, das Rastona zu sich nehmen darf? Touchscreens und Stifte zeigen auf einen Ort, die bleiben, wie sie sind."""
    if not g.enabled or "XTEST" in str(g.name):
        return None
    klassen = {c.type for c in g.classes}
    if BERUEHRUNG in klassen:
        touchpad = any(c.type == BERUEHRUNG and getattr(c, "mode", 1) == 2 for c in g.classes)       # XIDependentTouch
        if not touchpad:
            return None
    if "maus" in arten and g.use == xinput.SlavePointer and xinput.ButtonClass in klassen:
        achsen = [c for c in g.classes if c.type == xinput.ValuatorClass and c.number < 2]
        return "maus" if len(achsen) == 2 and all(c.mode == 0 for c in achsen) else None       # 0: bewegt sich, statt auf einen Ort zu zeigen
    if "tasten" in arten and g.use == xinput.SlaveKeyboard and xinput.KeyClass in klassen:
        return "tasten"
    return None


class Fang(QObject):
    """melde(art, wert): „weg“ (dx, dy), „unten“ und „los“ (Knopf), „taste“ und „tastelos“ (Tastencode)"""

    def __init__(self, eltern, arten, melde):
        super().__init__(eltern)
        self.arten, self.melde = arten, melde
        self.d = xdisplay.Display()
        self.d.set_error_handler(lambda *a: None)
        self.d.xinput_query_version()
        self.wurzel = self.d.screen().root
        self.haelt, self.orte, self.bewegt, self.fest = {}, {}, 0.0, False       # Gerät -> Art; Gerät -> (x, y) seines eigenen Zeigers
        self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
        self.horcher.activated.connect(self.lies)
        self.suchuhr = QTimer(self, interval=2000)          # neu angesteckt, oder ein anderes Programm hielt es gerade
        self.suchuhr.timeout.connect(self.suche)

    def halte(self):
        self.fest = True
        self.suche()
        self.suchuhr.start()

    def lass(self):
        self.fest = False
        self.suchuhr.stop()
        for g in list(self.haelt):
            self.d.xinput_ungrab_device(g, X.CurrentTime)
        self.haelt.clear()
        self.d.sync()

    def gib(self, art):
        """Gibt nur die Geräte dieser Art zurück."""
        for g in [g for g, a in self.haelt.items() if a == art]:
            self.d.xinput_ungrab_device(g, X.CurrentTime)
            del self.haelt[g]
        self.d.sync()

    def ruht(self):
        return time.monotonic() - self.bewegt > .15

    def suche(self):
        if not self.fest:
            return
        da = {g.deviceid: g for g in self.d.xinput_query_device(xinput.AllDevices).devices}
        for weg in [n for n in self.haelt if n not in da or not da[n].enabled]:
            del self.haelt[weg]
        for n, g in da.items():
            art = None if n in self.haelt else taugt(g, self.arten)
            if not art or art == "maus" and self.gedrueckt(n):
                continue
            maske = 1 << KNOPF_UNTEN | 1 << KNOPF_LOS | 1 << WEG if art == "maus" else 1 << TASTE_UNTEN | 1 << TASTE_LOS
            try:
                a = self.wurzel.xinput_grab_device(n, X.CurrentTime, X.GrabModeAsync, X.GrabModeAsync, False, maske)
            except Exception:       # noqa: BLE001  gerade abgezogen
                continue
            if a.status == 0:
                self.haelt[n] = art
                self.orte.pop(n, None)
        self.lies()

    def gedrueckt(self, _n):
        """Mitten im Ziehen nähme das Greifen dem Programm das Loslassen weg."""
        return bool(self.wurzel.query_pointer().mask & 0x1F00)

    def lies(self):
        wege = [0.0, 0.0]
        while self.d.pending_events():
            e = self.d.next_event()
            art, w = getattr(e, "evtype", 0), getattr(e, "data", None)
            if w is None or getattr(w, "deviceid", None) not in self.haelt:
                continue
            if art == WEG:
                x, y = w.root_x, w.root_y
                vorher = self.orte.get(w.deviceid)
                self.orte[w.deviceid] = x, y
                if vorher:
                    wege[0] += x - vorher[0]
                    wege[1] += y - vorher[1]
                self.bewegt = time.monotonic()
            elif art in (KNOPF_UNTEN, KNOPF_LOS, TASTE_UNTEN, TASTE_LOS):
                if any(wege):
                    self.melde("weg", tuple(wege))
                    wege = [0.0, 0.0]
                if not w.flags & WIEDERHOLT or art not in (TASTE_UNTEN, TASTE_LOS):
                    self.melde({KNOPF_UNTEN: "unten", KNOPF_LOS: "los", TASTE_UNTEN: "taste", TASTE_LOS: "tastelos"}[art], w.detail)
        if any(wege):
            self.melde("weg", tuple(wege))

    def gleiche_an(self, x, y):
        """Jedes gegriffene Gerät hat einen eigenen, unsichtbaren Zeiger. Stieße der am Rand an, käme von dort keine Bewegung mehr."""
        for g, ort in self.orte.items():
            if g in self.haelt and abs(ort[0] - x) + abs(ort[1] - y) > 2:
                Zeigersprung(display=self.d.display, opcode=self.d.display.get_extension_major(xinput.extname), src_window=X.NONE, dst_window=self.wurzel, src_x=0, src_y=0, src_width=0, src_height=0,
                             dst_x=round(x * 65536), dst_y=round(y * 65536), deviceid=g)
                self.orte[g] = float(x), float(y)
        self.d.flush()
