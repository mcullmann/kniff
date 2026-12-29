"""Wischen mit drei und vier Fingern auf dem Touchpad.

Der Grafikserver erkennt diese Gesten selbst und meldet sie seinen Programmen (XInput 2.4: X.Org ab 21.1 mit dem Treiber
libinput ab 1.2). Rastona liest deshalb keine Eingabegeräte und braucht keine Rechte dafür. Zwei Finger bleiben den Programmen.
"""
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal
from Xlib import X
from Xlib import display as xdisplay
from Xlib.ext import xinput
from Xlib.protocol import rq

ANFANG, WEITER, ENDE = 30, 31, 32       # XI_GestureSwipeBegin, …Update, …End
WISCHGRIFF = 6                          # XIGrabtypeGestureSwipeBegin
GESTENKLASSE = 9                        # XIGestureClass
ABGEBROCHEN = 1
RICHTUNGEN = {"links": "←", "rechts": "→", "hoch": "↑", "runter": "↓"}
WISCHER = {(n, r): f"pad.wisch{n}{r}" for n in (3, 4) for r in RICHTUNGEN}


class Wisch:
    """Eine laufende Geste. Sie wirkt, sobald der Weg reicht, und danach nicht noch einmal; ein kurzer Schwung genügt auch."""
    def __init__(self, finger, zeit, weg):
        self.finger, self.zeit, self.weg = finger, zeit, weg
        self.x = self.y = 0.0
        self.fertig = False

    def richtung(self, weg):
        a, b = abs(self.x), abs(self.y)
        if max(a, b) < weg or max(a, b) < 1.4 * min(a, b):      # schräg: abwarten, wohin es geht
            return None
        self.fertig = True
        return ("links" if self.x < 0 else "rechts") if a > b else ("hoch" if self.y < 0 else "runter")

    def weiter(self, dx, dy):
        self.x, self.y = self.x + dx, self.y + dy
        return None if self.fertig else self.richtung(self.weg)

    def ende(self, zeit, abgebrochen):
        schwung = not self.fertig and not abgebrochen and (zeit - self.zeit) % 2 ** 32 < 300
        return self.richtung(self.weg / 2) if schwung else None


def lies(daten):
    """(Finger, Zeit, dx, dy, Merkmale) aus einer Wischmeldung ohne ihre ersten zehn Bytes. Der Weg zählt ohne Beschleunigung in 1/1000 Zoll."""
    zeit, finger = struct.unpack_from("=2xII", daten)
    dx, dy = struct.unpack_from("=ii", daten, 46)
    merkmale, = struct.unpack_from("=I", daten, 78)
    return finger, zeit, dx / 65536, dy / 65536, merkmale


class Griff(rq.ReplyRequest):
    """XIPassiveGrabDevice; python-xlib kennt die Art für Gesten noch nicht."""
    _request = rq.Struct(
        rq.Card8("opcode"), rq.Opcode(54), rq.RequestLength(), rq.Card32("time"), rq.Window("grab_window"), rq.Card32("cursor"), rq.Card32("detail"),
        rq.Card16("deviceid"), rq.LengthOf("modifiers", 2), rq.LengthOf("mask", 2), rq.Card8("grab_type"), rq.Card8("grab_mode"),
        rq.Card8("paired_device_mode"), rq.Bool("owner_events"), rq.Pad(2), rq.List("mask", rq.Card32Obj), rq.List("modifiers", rq.Card32Obj))
    _reply = xinput.XIPassiveGrabDevice._reply


class Gesten(QObject):
    geaendert = pyqtSignal()        # Gesten sind jetzt möglich oder nicht mehr

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.werte = kern, kern.regelung
        self.d = self.horcher = self.wisch = None
        self.da = False             # gibt es ein Touchpad, das Gesten meldet?
        self.stand = None
        self.uhr = QTimer(self, singleShot=True, interval=700)
        self.uhr.timeout.connect(self.sieh_nach)
        self.werte.werteGeaendert.connect(self.richte)
        self.richte()

    def richte(self):
        an = self.werte("pad.an") and self.werte("pad.gesten")
        if an and not self.d:
            self.verbinde()
        elif not an and self.d:
            self.trenne()
        self.sieh_nach()

    def verbinde(self):
        try:
            self.d = xdisplay.Display()
            self.d.set_error_handler(lambda *a: None)
            wurzel, nummer = self.d.screen().root, self.d.display.get_extension_major(xinput.extname)
            v = xinput.XIQueryVersion(display=self.d.display, opcode=nummer, major_version=2, minor_version=4)
            if (v.major_version, v.minor_version) < (2, 4):
                raise RuntimeError(f"XInput {v.major_version}.{v.minor_version} meldet keine, nötig ist 2.4")
            # Ein Griff auf dem ganzen Bildschirm: Sonst schnappen sich Programme mit GTK die Geste über ihrem Fenster.
            # Hält ein Programm gerade selbst alles fest (Sperrbild, offenes Menü), bekommt es die Geste und Rastona nichts.
            r = Griff(display=self.d.display, opcode=nummer, time=X.CurrentTime, grab_window=wurzel, cursor=X.NONE, detail=0, deviceid=xinput.AllMasterDevices,
                      grab_type=WISCHGRIFF, grab_mode=X.GrabModeAsync, paired_device_mode=X.GrabModeAsync, owner_events=False,
                      mask=[1 << ANFANG | 1 << WEITER, 1 << ENDE - 32], modifiers=[xinput.AnyModifier])
            if r.modifiers:
                raise RuntimeError("Ein anderes Programm nimmt sie schon entgegen")
            wurzel.xinput_select_events([(xinput.AllDevices, xinput.HierarchyChangedMask)])
            self.d.flush()
            self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
            self.horcher.activated.connect(self.hoere)
        except Exception as e:      # ohne Gesten geht alles andere weiter
            print("rastona: Gesten auf dem Touchpad:", e, flush=True)
            self.trenne()

    def trenne(self):
        if self.horcher:
            self.horcher.setEnabled(False)
            self.horcher.deleteLater()
        if self.d:
            self.d.close()
        self.d = self.horcher = self.wisch = None

    def sieh_nach(self):
        """Ist ein passendes Touchpad da, und was tun die Gesten? Danach richten sich die Lerntipps."""
        self.da = False
        if self.horcher:
            try:
                alle = self.d.xinput_query_device(xinput.AllDevices).devices
                self.da = any(g.enabled and g.use == xinput.SlavePointer and any(c.type == GESTENKLASSE for c in g.classes) for g in alle)
            except Exception as e:
                print("rastona: Touchpad:", e, flush=True)
        stand = self.tipps()
        if stand != self.stand:
            self.stand = stand
            self.geaendert.emit()

    def tipps(self):
        """Für die Lerntipps: „geste:Aktion“ -> was zu tun ist. Leer ohne passendes Touchpad."""
        aus = {}
        if self.da:
            for (n, r), k in WISCHER.items():
                aus.setdefault("geste:" + self.werte(k), [f"{n} Finger", RICHTUNGEN[r]])
            aus.pop("geste:", None)
        return aus

    def hoere(self):
        try:
            while self.d and self.d.pending_events():
                e = self.d.next_event()
                art = getattr(e, "evtype", 0)
                if art == xinput.HierarchyChanged:
                    self.uhr.start()
                elif art in (ANFANG, WEITER, ENDE) and isinstance(e.data, bytes):
                    self.melde(art, *lies(e.data))
        except Exception as e:      # Verbindung weg: nicht endlos weiterhorchen
            print("rastona: Gesten auf dem Touchpad:", e, flush=True)
            self.trenne()

    def melde(self, art, finger, zeit, dx, dy, merkmale):
        if art == ANFANG:
            self.wisch = Wisch(finger, zeit, self.werte("pad.gestenweg"))
        if not self.wisch:
            return
        wohin = self.wisch.weiter(dx, dy)
        if art == ENDE:
            wohin = wohin or self.wisch.ende(zeit, merkmale & ABGEBROCHEN)
            self.wisch = None
        if wohin and (finger, wohin) in WISCHER:
            aktion = self.werte(WISCHER[finger, wohin])
            # Erst fertig lesen, dann handeln: Manche Aktion wartet selbst auf den Bildschirm.
            QTimer.singleShot(0, lambda: self.tue(aktion, wohin))

    def tue(self, aktion, wohin):
        if not aktion or self.k.gesperrt:
            return
        wahl = self.k.ideen.offene_wahl
        if wohin == "runter" and wahl and wahl[0] == "ueberblick":      # hoch und wieder runter hebt sich auf
            self.k.ideen.wahl_zu()
        elif aktion == "ueberblick" and self.k.x.schreibtisch_versteckt and not self.k.x.sichtbare(alle=True):      # runter und wieder hoch auch
            self.k.tue("schreibtisch")
        else:
            self.k.tue(aktion)
