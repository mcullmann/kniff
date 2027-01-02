"""Holt das Fenster mit der gerade geöffneten Datei nach vorn.

Läuft das Programm schon, öffnet es die Datei oft in einem seiner Fenster und lässt es liegen, wo es ist. Hinter „Dateien“ sähe es dann
aus, als sei nichts geschehen.
"""
import os

from PyQt6.QtCore import QTimer
from Xlib import X, Xatom, display, error
from Xlib.protocol import event

TAKT, VERSUCHE = 300, 30        # ms; neun Sekunden, solange lädt auch ein langsamer Rechner


def traegt(titel, name):
    """Nennt der Fenstertitel die Datei? Viele Programme lassen die Endung weg."""
    stamm = os.path.splitext(name)[0]
    return name in titel or len(stamm) > 2 and stamm in titel


class Vorholer:
    def __init__(self, eltern, klasse):
        self.klasse = klasse
        self.namen, self.d, self.noch = [], None, 0
        self.uhr = QTimer(eltern, interval=TAKT)
        self.uhr.timeout.connect(self.sieh_nach)

    def warte(self, namen):
        self.namen, self.noch = [n for n in namen if n], VERSUCHE
        try:
            self.d = self.d or display.Display()
        except (error.DisplayError, OSError):
            return
        self.d.set_error_handler(lambda *a: None)
        self.uhr.start()

    def ende(self):
        self.uhr.stop()
        if self.d:
            self.d.close()
            self.d = None

    def lies(self, w, name, art=X.AnyPropertyType):
        p = w.get_full_property(self.d.intern_atom(name), art)
        return p.value if p else ()

    def sieh_nach(self):
        try:
            self.noch -= 1
            wurzel = self.d.screen().root
            fenster = lambda n: self.d.create_resource_object("window", n)      # noqa: E731
            vorn = next(iter(self.lies(wurzel, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)), 0)
            # Liegt schon etwas anderes vorn, hat es sich selbst gezeigt, oder der Mensch ist weitergegangen.
            if self.noch < 0 or not vorn or self.klasse not in (fenster(vorn).get_wm_class() or ()):
                self.ende()
                return
            for n in reversed(self.lies(wurzel, "_NET_CLIENT_LIST_STACKING", Xatom.WINDOW)):
                w = fenster(n)
                titel = bytes(self.lies(w, "_NET_WM_NAME")).decode("utf-8", "replace")
                if titel and self.klasse not in (w.get_wm_class() or ()) and any(traegt(titel, name) for name in self.namen):
                    wurzel.send_event(event.ClientMessage(window=w, client_type=self.d.intern_atom("_NET_ACTIVE_WINDOW"), data=(32, [2, X.CurrentTime, 0, 0, 0])),
                                      event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
                    self.d.flush()
                    self.ende()
                    return
        except (error.XError, error.ConnectionClosedError, AttributeError, TypeError, OSError):
            self.ende()
