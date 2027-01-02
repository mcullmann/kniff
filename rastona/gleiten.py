"""Fenster gleiten an ihren neuen Platz, statt zu springen.

Das echte Fenster bekommt Ort und Größe sofort, damit nichts wartet. Zu sehen ist solange sein bisheriges Bild: ein Fenster ohne
Inhalt, dessen Hintergrund die Kopie ist, die der Compositor ohnehin hat. Es wandert weich zum Ziel und vergeht, während das echte
dort erscheint. Alles bleibt im X-Server; kein Bild wird übertragen, daher reicht auch ein alter Rechner.
Läuft in einem eigenen Faden mit eigener Verbindung: Was die Oberfläche gerade tut, lässt die Bewegung nicht stocken.
"""
import contextlib
import os
import queue
import select
import sys
import threading
import time
from types import SimpleNamespace

from Xlib import X, Xatom, display, error
from Xlib.ext import composite, shape  # noqa: F401  (meldet die Anfragen an den Fenstern an)

MARKE = "_RASTONA_GLEITET"      # Der Rahmen trägt sie, solange er durchsichtig ist. picom blendet ihn dann nicht selbst (design.py).
KLASSE = "rastona-gleiten"
BILD = 1 / 60
AUSKLANG = 220                  # ms, die ein Programm nach seinem letzten Fenster noch bleibt, damit es ausblenden kann


def weich(t):
    """Fährt sanft an und klingt sanft aus."""
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (t * (6 * t - 15) + 10)


def klinge_aus(app):
    """Endet ein Programm im selben Augenblick wie sein letztes Fenster, reißt es das Bild mit, statt dass es vergeht."""
    from PyQt6.QtCore import QTimer
    app.setQuitOnLastWindowClosed(False)
    uhr = QTimer(app, singleShot=True, interval=AUSKLANG)
    uhr.timeout.connect(lambda: any(w.isVisible() for w in app.topLevelWindows()) or app.quit())
    app.lastWindowClosed.connect(uhr.start)


def stand(t, von, nach):
    """Zum Zeitpunkt t (0 bis 1): Lage des alten Bilds, seine Deckkraft und die des echten Fensters. Das echte ist voll da, bevor das
    Bild vergeht: Sonst schiene der Schreibtisch kurz durch."""
    p = weich(t)
    lage = tuple(round(a + (b - a) * p) for a, b in zip(von, nach))
    return lage, 1 - weich((t - .4) / .6), weich(t / .6)


class Gleiter:
    def __init__(self, dauer=lambda: 0):
        self.dauer = dauer          # Millisekunden; 0 schaltet die Bewegung ab
        self.auftraege = queue.SimpleQueue()
        self.faden = None
        self.laufend = {}           # nur im Faden benutzt: Rahmen -> Bewegung
        self.schleier = []          # ebenso: Standbilder, die gerade vergehen
        self.d = None
        self.neu = False
        self.geachtet = None
        self.vorn = None            # ebenso: das vordere Fenster, wie es nach dem Schließen noch zu sehen sein soll
        self.klingel = os.pipe()

    @contextlib.contextmanager
    def einzug(self):
        """Was hier umgelegt wird, ist gerade erst aufgegangen: Es wandert nicht, sondern erscheint gleich an seinem Platz."""
        self.neu = True
        try:
            yield
        finally:
            self.neu = False

    def beginne(self, nummer, ziel):
        """Vor dem Umlegen rufen. Kommt zurück, sobald das alte Bild steht, spätestens nach einem Augenblick."""
        dauer = self.dauer()
        if dauer <= 0:
            return
        steht = threading.Event()
        self.gib((lambda: self.komme(nummer, ziel, dauer / 1000)) if self.neu else (lambda: self.stelle_auf(nummer, ziel, dauer / 1000)), steht)
        steht.wait(.06)

    def verklinge(self, nummer, programm=False):
        """Vor dem Schließen rufen: Was der Betrachter sieht, vergeht weich an Ort und Stelle; das Fenster selbst ist sofort weg."""
        dauer = self.dauer()
        steht = threading.Event()
        self.gib(lambda: self.nachbild(nummer, .6 * dauer / 1000, KLASSE if programm else "rastona"), steht)
        steht.wait(.06)

    def vergehe(self, fenster, bild):
        """Blendet ein Standbild des Bildschirms weich aus und räumt es weg. False: Das geht gerade nicht, es bleibt, wie es ist."""
        dauer = self.dauer()
        if dauer <= 0:
            return False
        self.gib(lambda: self.schleier.append({"fenster": self.d.create_resource_object("window", fenster), "bild": self.d.create_resource_object("pixmap", bild),
                                               "beginn": None, "dauer": 1.5 * dauer / 1000}))
        return True

    def achte(self, nummer, darunter):
        """Nennt das vordere Fenster und alle, die unter ihm liegen können. Schließt es sich, vergeht es, statt schlagartig weg zu sein:
        Openbox schiebt ein Fenster vor dem Ende ganz nach unten, unter den Schreibtisch, wo picom es vergebens ausblendet."""
        if self.dauer() > 0 and (nummer, darunter) != self.geachtet:
            self.geachtet = nummer, darunter
            self.gib(lambda: self.praege_ein(nummer, darunter))

    def laeuft(self):
        """Ist gerade etwas unterwegs, das auf einem Bildschirmfoto nichts zu suchen hat?"""
        return bool(self.laufend or self.schleier or self.auftraege.qsize())

    def gib(self, was, steht=None):
        if self.faden is None:
            sys.setswitchinterval(.001)     # Ab Werk wartet der Faden bis zu 5 ms, wenn das Programm rechnet; das wären sichtbare Lücken.
            self.faden = threading.Thread(target=self.laufe, daemon=True, name="gleiten")
            self.faden.start()
        self.auftraege.put((was, steht))
        os.write(self.klingel[1], b"x")

    # ------------------------------------------------------------ im Faden
    def laufe(self):
        try:
            self.d = display.Display()
        except Exception as e:
            print("rastona: Fenster gleiten nicht:", e)
            self.dauer = lambda: 0
            return
        self.d.set_error_handler(lambda *a: None)      # Fenster verschwinden jederzeit
        self.wurzel = self.d.screen().root
        self.marke, self.deckung = self.d.intern_atom(MARKE), self.d.intern_atom("_NET_WM_WINDOW_OPACITY")
        self.cm = self.d.intern_atom(f"_NET_WM_CM_S{self.d.get_default_screen()}")
        while True:
            try:
                while self.laufend or self.schleier or not self.auftraege.empty():
                    self.nimm()
                    self.beachte()
                    self.schritt()
                self.beachte()
                if self.auftraege.empty() and not self.schleier and not self.d.pending_events():
                    select.select([self.klingel[0], self.d.fileno()], [], [])
            except (error.ConnectionClosedError, OSError):
                return
            except Exception as e:
                print("rastona: Gleiten abgebrochen:", e)
                self.raeume_auf()

    def nimm(self):
        try:
            was, steht = self.auftraege.get_nowait()
            os.read(self.klingel[0], 1)
        except queue.Empty:
            return
        try:
            was()
        except (error.XError, AttributeError, TypeError):
            pass
        finally:
            self.d.sync()
            if steht:
                steht.set()

    def rahmen_von(self, nummer):
        w = self.d.create_resource_object("window", nummer)
        while True:
            eltern = w.query_tree().parent
            if eltern.id == self.wurzel.id:
                return w
            w = eltern

    def stelle_auf(self, nummer, ziel, dauer):
        if not self.d.get_selection_owner(self.cm):     # ohne Compositor gibt es weder Bild noch Durchsicht
            return
        rahmen = self.rahmen_von(nummer)
        alt = self.laufend.pop(rahmen.id, None)
        g = rahmen.get_geometry()
        if rahmen.get_attributes().map_state != X.IsViewable:
            if alt:
                self.beende(alt)
            return
        if alt and alt["bild"]:         # Mittendrin anders entschieden: Das Bild wandert von dort weiter, wo es gerade ist.
            bild, von, mass = alt["bild"], alt["lage"], alt["mass"]
        else:
            von, mass = (g.x, g.y), (g.width, g.height)
            if von == tuple(ziel[:2]) and mass == tuple(ziel[2:]):
                if alt:
                    self.beende(alt)
                return
            bild = self.male(rahmen, g, KLASSE)
        self.laufend[rahmen.id] = {"rahmen": rahmen, "bild": bild, "von": von, "lage": von, "mass": mass, "nach": tuple(ziel[:2]), "beginn": None, "dauer": dauer,
                                   "ab": alt["da"] if alt else 0, "da": alt["da"] if alt else 0}
        rahmen.change_property(self.marke, Xatom.CARDINAL, 32, [1])
        self.deck(bild, 1)
        if not alt:         # picom beachtet die Marke erst im nächsten Bild und die Deckkraft eines später. Ohne Pausen blitzte das Fenster am Ziel auf.
            self.d.sync()
            time.sleep(1.1 * BILD)
        self.deck(rahmen, self.laufend[rahmen.id]["da"])
        if not alt:
            self.d.sync()
            time.sleep(1.1 * BILD)

    def komme(self, nummer, ziel, dauer):
        if self.d.get_selection_owner(self.cm):
            rahmen = self.rahmen_von(nummer)
            g = rahmen.get_geometry()
            if max(abs(a - b) for a, b in zip((g.x, g.y, g.width, g.height), ziel)) <= 4:      # liegt schon richtig
                return
            rahmen.change_property(self.marke, Xatom.CARDINAL, 32, [1])
            self.deck(rahmen, 0)
            self.laufend[rahmen.id] = {"rahmen": rahmen, "bild": None, "von": (g.x, g.y), "lage": (g.x, g.y), "mass": (g.width, g.height), "nach": (g.x, g.y),
                                       "beginn": time.perf_counter() + .05,      # so lange zeichnet das Programm noch in der neuen Größe
                                       "dauer": dauer, "ab": 0, "da": 0}

    def male(self, rahmen, g, klasse):
        """Ein Fenster genau davor, das aussieht wie dieses und keine Klicks annimmt."""
        kopie, a = rahmen.composite_name_window_pixmap(), rahmen.get_attributes()
        bild = self.wurzel.create_window(g.x, g.y, g.width, g.height, 0, g.depth, X.InputOutput, a.visual, override_redirect=1,
                                         background_pixmap=kopie, border_pixel=0, colormap=a.colormap, event_mask=0)
        kopie.free()
        bild.set_wm_class(klasse, klasse)
        bild.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        bild.configure(sibling=rahmen, stack_mode=X.Above)
        bild.map()
        self.d.sync()
        return bild

    def nachbild(self, nummer, dauer, klasse):
        if self.d.get_selection_owner(self.cm):
            rahmen = self.rahmen_von(nummer)
            if rahmen.get_attributes().map_state == X.IsViewable:
                # Beides in einem Zug, sonst lägen Fenster und Nachbild ein Bild lang übereinander und der Schatten würde doppelt so dunkel.
                self.d.grab_server()
                try:
                    bild = dauer > 0 and self.male(rahmen, rahmen.get_geometry(), klasse)
                    rahmen.unmap()      # auch ohne Bewegung: Sonst sähe man einen Augenblick lang, wie sich das Fenster leert
                finally:
                    self.d.ungrab_server()
                if self.vorn and self.vorn["rahmen"].id == rahmen.id:       # sonst käme es ein zweites Mal
                    self.lege_ab(self.vorn)
                    self.vorn = None
                if bild:
                    self.schleier.append({"fenster": bild, "bild": None, "beginn": None, "dauer": dauer})

    def praege_ein(self, nummer, darunter):
        self.beachte()      # Das bisherige geht vielleicht gerade zu: erst das zu Ende bringen
        if self.vorn:
            self.lege_ab(self.vorn)
            self.vorn = None
        self.wurzel.change_attributes(event_mask=X.SubstructureNotifyMask if nummer else 0)
        if nummer and self.d.get_selection_owner(self.cm):
            rahmen = self.rahmen_von(nummer)
            a = rahmen.get_attributes()
            self.d.create_resource_object("window", nummer).change_attributes(event_mask=X.StructureNotifyMask)
            # Ist es noch nicht zu sehen, folgt die Kopie mit MapNotify.
            self.vorn = {"rahmen": rahmen, "a": a, "g": rahmen.get_geometry(), "darunter": self.darunter(darunter), "inhalt": nummer,
                         "kopie": rahmen.composite_name_window_pixmap() if a.map_state == X.IsViewable else None}

    def lege_ab(self, v):
        if v["kopie"]:
            v["kopie"].free()
            v["kopie"] = None

    def beachte(self):
        """Hält die Kopie des vorderen Fensters aktuell und zeigt sie, sobald das Fenster geht. Der Inhalt verschwindet zuerst; wartete
        man auf den Rahmen, fehlte es ein Bild lang."""
        while self.d.pending_events():
            e, v = self.d.next_event(), self.vorn
            nr = getattr(getattr(e, "window", None), "id", None)
            if v and nr == v["inhalt"] and e.type in (X.UnmapNotify, X.DestroyNotify):
                self.vorn = None
                if self.dauer() > 0 and v["kopie"]:
                    self.nachruf(v)
                    self.d.flush()
                self.lege_ab(v)
                continue
            if not v or nr != v["rahmen"].id:
                continue
            if e.type == X.UnmapNotify:     # Der Rahmen zuerst: Das Programm blendet selbst aus, oder picom tut es beim Verkleinern.
                self.lege_ab(v)
            elif e.type == X.ConfigureNotify:
                neu = (e.width, e.height) != (v["g"].width, v["g"].height)
                v["g"] = SimpleNamespace(x=e.x, y=e.y, width=e.width, height=e.height, depth=v["g"].depth)
                if neu and v["kopie"]:
                    self.lege_ab(v)
                    v["kopie"] = v["rahmen"].composite_name_window_pixmap()
            elif e.type == X.MapNotify:
                self.lege_ab(v)
                v["kopie"] = v["rahmen"].composite_name_window_pixmap()
        self.d.flush()

    def darunter(self, nummern):
        """Der oberste Rahmen dieser Fenster. Vorher bestimmt, denn nach dem Schließen zählt jede Rückfrage beim X-Server."""
        unten = set()
        for n in nummern:
            try:
                unten.add(self.rahmen_von(n).id)
            except (error.XError, AttributeError):
                pass
        return next((w for w in reversed(self.wurzel.query_tree().children) if w.id in unten), None)

    def nachruf(self, v):
        g, a = v["g"], v["a"]
        bild = self.wurzel.create_window(g.x, g.y, g.width, g.height, 0, g.depth, X.InputOutput, a.visual, override_redirect=1,
                                         background_pixmap=v["kopie"], border_pixel=0, colormap=a.colormap, event_mask=0)
        bild.set_wm_class(KLASSE, KLASSE)
        bild.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        if v["darunter"]:
            bild.configure(sibling=v["darunter"], stack_mode=X.Above)
        bild.map()
        self.schleier.append({"fenster": bild, "bild": None, "beginn": None, "dauer": .6 * self.dauer() / 1000})

    def deck(self, w, anteil):
        w.change_property(self.deckung, Xatom.CARDINAL, 32, [round(min(max(anteil, 0), 1) * 0xFFFFFFFF)])

    def schritt(self):
        jetzt = time.perf_counter()
        for k, b in list(self.laufend.items()):
            b["beginn"] = b["beginn"] or jetzt
            t = (jetzt - b["beginn"]) / b["dauer"]
            if t >= 1:
                del self.laufend[k]
                self.beende(b)
                continue
            b["lage"], bild, da = stand(t, b["von"], b["nach"])
            b["da"] = max(b["ab"], da)
            if b["bild"]:
                b["bild"].configure(x=b["lage"][0], y=b["lage"][1])
                self.deck(b["bild"], bild)
            self.deck(b["rahmen"], b["da"])
        for s in self.schleier[:]:
            s["beginn"] = s["beginn"] or jetzt
            t = (jetzt - s["beginn"]) / s["dauer"]
            if t < 1:
                self.deck(s["fenster"], 1 - weich(t))
            else:
                self.lueften(s)
        self.d.sync()
        time.sleep(max(0, BILD - (time.perf_counter() - jetzt)))

    def beende(self, b):
        b["rahmen"].delete_property(self.deckung)
        b["rahmen"].delete_property(self.marke)
        if b["bild"]:
            b["bild"].destroy()
        self.d.flush()

    def lueften(self, s):
        self.schleier.remove(s)
        s["fenster"].destroy()
        if s["bild"]:
            s["bild"].free()

    def raeume_auf(self):
        for s in self.schleier[:]:
            self.lueften(s)
        for b in self.laufend.values():
            self.beende(b)
        self.laufend = {}


def raeume_reste(d):
    """Nach einem Absturz mitten in der Bewegung bliebe ein Fenster unsichtbar. Beim Start wird deshalb nachgesehen."""
    marke, deckung = d.intern_atom(MARKE), d.intern_atom("_NET_WM_WINDOW_OPACITY")
    for rahmen in d.screen().root.query_tree().children:
        try:
            if rahmen.get_full_property(marke, X.AnyPropertyType):
                rahmen.delete_property(deckung)
                rahmen.delete_property(marke)
        except error.XError:
            pass
    d.flush()
