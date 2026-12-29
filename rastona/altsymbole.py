"""Symbole älterer Programme neben der Uhr (Verfahren „System Tray“ mit XEmbed).

Guake, Java- und Windows-Programme bringen dafür ein kleines Fenster mit, das die Leiste aufnehmen soll. In die Leiste aus QML passt
kein fremdes Fenster. Deshalb liegt jedes unsichtbar in einem Halter; Rastona zeichnet sein Bild ab und reicht Klicks weiter.
"""
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal
from Xlib import X, Xatom, error
from Xlib import display as xdisplay
from Xlib.ext import composite, damage, shape, xtest
from Xlib.protocol import event as xevent

DOCKEN = 0              # _NET_SYSTEM_TRAY_OPCODE
EINGEBETTET = 0         # _XEMBED
SICHTBAR = 1            # _XEMBED_INFO
ABSEITS = -200          # Lage der Halter, bis jemand klickt
GRUND = 0x202428        # Hintergrund für Symbole, die keine Durchsichtigkeit kennen; er wird beim Abzeichnen entfernt


def ohne_grund(daten, grund=GRUND):
    """Bild ohne Alphawerte: Nur der Hintergrund, der vom Halter stammt, wird durchsichtig."""
    werte = struct.unpack(f"={len(daten) // 4}I", daten)
    return struct.pack(f"={len(werte)}I", *(0 if w & 0xFFFFFF == grund else w | 0xFF000000 for w in werte))


def ungerechnet(daten):
    """X liefert Farben, die schon mit der Deckkraft malgenommen sind; der Bildspeicher erwartet sie ohne."""
    aus = bytearray(daten)
    for i in range(0, len(aus) - 3, 4):
        a = aus[i + 3]
        if 0 < a < 255:
            for j in range(i, i + 3):
                aus[j] = min(255, aus[j] * 255 // a)
    return bytes(aus)


def beschnitten(daten, seite):
    """(Seite, Bild): schneidet einen breiten leeren Rand ab, sonst wäre etwa das Symbol von Guake nur halb so groß wie die anderen."""
    voll = [i for i, a in enumerate(daten[3::4]) if a > 8]
    if not voll:
        return seite, daten
    x, y = [i % seite for i in voll], [i // seite for i in voll]
    rand = min(min(x), min(y), seite - 1 - max(x), seite - 1 - max(y), seite * 3 // 8)
    if rand < seite // 8:
        return seite, daten
    neu = seite - 2 * rand
    return neu, b"".join(daten[((z + rand) * seite + rand) * 4:((z + rand) * seite + rand + neu) * 4] for z in range(neu))


class Altsymbole(QObject):
    geaendert = pyqtSignal()

    def __init__(self, groesse=32, eltern=None):
        super().__init__(eltern)
        self.groesse = groesse
        self.eintraege = {}         # Fensternummer -> {"halter", "tiefe", "bild", "name", "klasse", "schaden", "da"}
        self.da = False
        self.d = xdisplay.Display()         # eigene Verbindung: Fehler fremder Fenster stören die übrige Oberfläche nicht
        self.d.set_error_handler(lambda *a: None)
        s = self.d.screen()
        self.wurzel = s.root
        if not all(self.d.has_extension(e) for e in ("Composite", "DAMAGE", "SHAPE")):
            print("rastona: Symbole älterer Programme gehen hier nicht: Composite, DAMAGE oder SHAPE fehlt")
            return
        self.d.composite_query_version()
        self.d.damage_query_version()
        self.a = {n: self.d.intern_atom(n) for n in ("_NET_SYSTEM_TRAY_OPCODE", "_XEMBED", "_XEMBED_INFO", "MANAGER", "_NET_WM_NAME", "UTF8_STRING")}
        self.auswahl = self.d.intern_atom(f"_NET_SYSTEM_TRAY_S{self.d.get_default_screen()}")
        self.sicht = {s.root_depth: s.root_visual}
        for t in s.allowed_depths:
            if t["depth"] == 32:
                v = next((v for v in t["visuals"] if v["visual_class"] == X.TrueColor), None)
                if v:
                    self.sicht[32] = v["visual_id"]
        self.farben = {}
        self.uhr = QTimer(self, singleShot=True, interval=60)
        self.uhr.timeout.connect(self.zeichne_ab)
        self.offen = set()
        self.weglegen = QTimer(self, singleShot=True, interval=150)
        self.weglegen.timeout.connect(self.lege_weg)
        self.oben = set()
        self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
        self.horcher.activated.connect(self.ereignisse)
        self.melde_an()
        self.ereignisse()

    def melde_an(self):
        w = self.wurzel.create_window(-10, -10, 1, 1, 0, X.CopyFromParent, override_redirect=True, event_mask=X.PropertyChangeMask)
        self.fenster = w
        w.change_property(self.d.intern_atom("_NET_SYSTEM_TRAY_ORIENTATION"), Xatom.CARDINAL, 32, [0])
        w.change_property(self.d.intern_atom("_NET_SYSTEM_TRAY_VISUAL"), Xatom.VISUALID, 32, [self.sicht.get(32, self.sicht[self.d.screen().root_depth])])
        self.d.sync()
        zeit = X.CurrentTime
        while self.d.pending_events():      # die Zeit des Servers steht in der Meldung über die eben gesetzten Angaben
            e = self.d.next_event()
            if e.type == X.PropertyNotify:
                zeit = e.time
        if self.d.get_selection_owner(self.auswahl) != X.NONE:
            print("rastona: Ein anderes Programm zeigt schon die Symbole älterer Programme")
            return
        w.set_selection_owner(self.auswahl, zeit)
        self.d.sync()
        self.da = getattr(self.d.get_selection_owner(self.auswahl), "id", 0) == w.id
        if self.da:
            e = xevent.ClientMessage(window=self.wurzel, client_type=self.a["MANAGER"], data=(32, [zeit, self.auswahl, w.id, 0, 0]))
            self.wurzel.send_event(e, event_mask=X.StructureNotifyMask)
            self.d.flush()

    # ------------------------------------------------------------ Ereignisse
    def ereignisse(self):
        while self.d.pending_events():
            e = self.d.next_event()
            if e.type == X.ClientMessage:
                if e.client_type == self.a["_NET_SYSTEM_TRAY_OPCODE"] and e.data[0] == 32 and e.data[1][1] == DOCKEN:
                    self.nimm_auf(e.data[1][2])
            elif e.type == X.SelectionClear and e.atom == self.auswahl:
                self.gib_ab()
            elif e.type == X.DestroyNotify:
                self.entferne(e.window.id)
            elif e.type == X.ReparentNotify:
                n = e.window.id
                if n in self.eintraege and e.parent.id != self.eintraege[n]["halter"].id:
                    self.entferne(n)
            elif e.type == X.PropertyNotify and e.window.id in self.eintraege:
                if e.atom == self.a["_XEMBED_INFO"]:
                    self.zeige(e.window.id)
                elif e.atom in (self.a["_NET_WM_NAME"], Xatom.WM_NAME):
                    self.benenne(e.window.id)
                    self.geaendert.emit()
            elif e.type in (X.MapNotify, X.UnmapNotify) and e.window.id in self.eintraege:
                self.eintraege[e.window.id]["da"] = e.type == X.MapNotify
                self.merke(e.window.id)
                self.geaendert.emit()
            elif e.type == X.ConfigureNotify and e.window.id in self.eintraege:
                if (e.width, e.height) != (self.groesse,) * 2:
                    e.window.configure(x=0, y=0, width=self.groesse, height=self.groesse)
            elif e.type == self.d.extension_event.DamageNotify:
                n = getattr(e.drawable, "id", e.drawable)
                if n in self.eintraege:
                    self.merke(n)
        self.d.flush()

    def merke(self, n):
        self.offen.add(n)
        if not self.uhr.isActive():
            self.uhr.start()

    # ------------------------------------------------------------ Aufnehmen und Entfernen
    def nimm_auf(self, n):
        if n in self.eintraege or not n:
            return
        w = self.d.create_resource_object("window", n)
        try:
            g = w.get_geometry()
            art = w.get_attributes()
        except error.XError:
            return
        tiefe, sicht = g.depth, art.visual
        if (tiefe, sicht) not in self.farben:
            self.farben[(tiefe, sicht)] = self.wurzel.create_colormap(sicht, X.AllocNone)
        s = self.groesse
        halter = self.wurzel.create_window(
            ABSEITS, ABSEITS, s, s, 0, tiefe, X.InputOutput, sicht, override_redirect=True, border_pixel=0,
            background_pixel=0 if tiefe == 32 else GRUND, colormap=self.farben[(tiefe, sicht)], event_mask=X.SubstructureNotifyMask)
        halter.change_property(self.d.intern_atom("_NET_WM_WINDOW_OPACITY"), Xatom.CARDINAL, 32, [0])
        halter.set_wm_class("rastona-altsymbol", "rastona")
        halter.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])     # fängt keine Mausklicks ab
        halter.configure(stack_mode=X.Below)
        w.change_attributes(event_mask=X.PropertyChangeMask | X.StructureNotifyMask)
        w.change_save_set(X.SetModeInsert)      # überlebt einen Neustart der Oberfläche
        w.reparent(halter, 0, 0)
        w.composite_redirect_window(composite.RedirectManual)       # erst hier: Kinder der Wurzel gehören picom
        w.configure(x=0, y=0, width=s, height=s, border_width=0)
        self.eintraege[n] = {"halter": halter, "fenster": w, "tiefe": tiefe, "bild": None, "name": "", "klasse": "", "da": False,
                             "schaden": w.damage_create(damage.DamageReportNonEmpty)}
        halter.map()
        self.benenne(n)
        w.send_event(xevent.ClientMessage(window=w, client_type=self.a["_XEMBED"], data=(32, [X.CurrentTime, EINGEBETTET, 0, halter.id, 0])))
        self.zeige(n)
        self.d.sync()

    def benenne(self, n):
        e = self.eintraege[n]
        try:
            k = e["fenster"].get_wm_class() or ("", "")
            p = e["fenster"].get_full_property(self.a["_NET_WM_NAME"], X.AnyPropertyType)
            titel = p.value if p else e["fenster"].get_wm_name() or ""
        except (error.XError, ValueError):
            return
        e["klasse"] = k[1] or k[0]
        e["instanz"] = k[0]
        e["name"] = titel.decode("utf-8", "replace") if isinstance(titel, bytes) else str(titel)

    def zeige(self, n):
        """Ob ein Symbol zu sehen sein soll, sagt das Programm in _XEMBED_INFO."""
        w = self.eintraege[n]["fenster"]
        try:
            p = w.get_full_property(self.a["_XEMBED_INFO"], X.AnyPropertyType)
        except error.XError:
            return
        if p is None or len(p.value) < 2 or p.value[1] & SICHTBAR:
            w.map()
        else:
            w.unmap()
        self.d.flush()

    def entferne(self, n):
        e = self.eintraege.pop(n, None)
        if e:
            self.offen.discard(n)
            self.oben.discard(n)
            e["halter"].destroy()
            self.d.flush()
            self.geaendert.emit()

    def gib_ab(self):
        """Ein anderes Programm übernimmt die Symbole."""
        self.da = False
        for n in list(self.eintraege):
            e = self.eintraege[n]
            e["fenster"].composite_unredirect_window(composite.RedirectManual)
            e["fenster"].unmap()
            e["fenster"].reparent(self.wurzel, 0, 0)
            self.d.sync()
            self.entferne(n)

    # ------------------------------------------------------------ Bild
    def zeichne_ab(self):
        neu = False
        s = self.groesse
        for n in list(self.offen):
            e = self.eintraege.get(n)
            if not e:
                continue
            self.d.damage_subtract(e["schaden"])
            if not e["da"]:
                continue
            fehler = error.CatchError()
            try:
                bild = e["fenster"].composite_name_window_pixmap(onerror=fehler)
                self.d.sync()
                if fehler.get_error():
                    continue
                daten = bild.get_image(0, 0, s, s, X.ZPixmap, 0xFFFFFFFF).data
                bild.free()
            except error.XError:        # noch nicht so groß wie verlangt oder schon wieder fort
                continue
            if isinstance(daten, str):
                daten = daten.encode("latin-1")
            if len(daten) != s * s * 4:
                continue
            daten = ungerechnet(daten) if e["tiefe"] == 32 else ohne_grund(daten)
            if daten != e["bild"]:
                e["bild"], neu = daten, True
        self.offen.clear()
        self.ereignisse()
        if neu:
            self.geaendert.emit()

    def faerbe(self, farbe):
        """Einfarbige Symbole zeichnen GTK-Programme in der Schriftfarbe der Leiste, wenn sie ihnen jemand nennt: "#rrggbb"."""
        if self.da:
            schrift = [int(farbe[i:i + 2], 16) * 257 for i in (1, 3, 5)]
            warnfarben = [0xCCCC, 0x3333, 0x3333, 0xF5F5, 0x7979, 0x3E3E, 0x4E4E, 0x9A9A, 0x0606]      # Fehler, Warnung, Erfolg
            self.fenster.change_property(self.d.intern_atom("_NET_SYSTEM_TRAY_COLORS"), Xatom.CARDINAL, 32, schrift + warnfarben)
            self.d.flush()

    def zeilen(self):
        """[(Nummer, Name, Klasse, (Seite, Bild))] aller Symbole, die gerade etwas zeigen."""
        return [(n, e["name"], e["klasse"], beschnitten(e["bild"], self.groesse)) for n, e in self.eintraege.items() if e["da"] and e["bild"] and any(e["bild"][3::4])]

    # ------------------------------------------------------------ Klicks
    def klick(self, n, taste):
        """Hebt den Halter kurz unter den Mauszeiger und klickt wirklich: Programme mit XInput 2 übergehen nachgemachte Ereignisse."""
        e = self.eintraege.get(n)
        if not e:
            return
        p = self.wurzel.query_pointer()
        s = self.groesse
        self.lege_weg()
        e["halter"].shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [(0, 0, s, s)])
        e["halter"].configure(x=p.root_x - s // 2, y=p.root_y - s // 2, stack_mode=X.Above)
        self.d.sync()
        self.oben.add(n)
        xtest.fake_input(self.d, X.ButtonPress, taste)
        xtest.fake_input(self.d, X.ButtonRelease, taste)
        self.d.sync()
        self.weglegen.start()

    def lege_weg(self):
        """Der Halter bleibt an der Stelle, damit das Programm sein Menü dort öffnet, aber unter allen Fenstern und ohne Mausfläche."""
        for n in self.oben:
            e = self.eintraege.get(n)
            if e:
                e["halter"].shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
                e["halter"].configure(stack_mode=X.Below)
        self.oben.clear()
        self.d.flush()
