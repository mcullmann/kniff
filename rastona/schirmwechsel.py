"""Was beim An- und Abstecken von Bildschirmen mit Fenstern und Maus geschieht."""
import struct

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer
from Xlib import display as xdisplay
from Xlib.ext import xinput

from . import schirme

ROH_BEWEGUNG = 17


def hat_stufen(alle):
    """Gibt es zwischen zwei Nachbarn Kanten, an denen die Maus hängen bleibt?"""
    for x, y, b, h in alle:
        for ax, ay, ab, ah in alle:
            if ax == x + b and min(y + h, ay + ah) > max(y, ay) and (y, h) != (ay, ah):
                return True
            if ay == y + h and min(x + b, ax + ab) > max(x, ax) and (x, b) != (ax, ab):
                return True
    return False


def ueberdeckt(a, b):
    return max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])) / (a[2] * a[3])


class Schirmwechsel(QObject):
    def __init__(self, kern, werte):
        super().__init__(kern)
        self.x, self.werte = kern.x, werte
        self.lage = ()
        self.lage = self.lies_lage()          # ((Name, x, y, Breite, Höhe), …), der Hauptbildschirm zuerst
        self.merk = {}              # Anordnung -> {Fenster: Zustand}
        self.klein = {}             # Fenster, die Rastona verkleinert hat, weil ihr Bildschirm fehlt: (sein Name, Lage darauf, gross, voll)
        self.takt = QTimer(self, singleShot=True, interval=700)
        self.takt.timeout.connect(self.sieh_nach)
        self.x.bewegt.connect(self.takt.start)
        kern.neue_lage.timeout.connect(self.takt.start)
        self.takt.start()
        self.pause = QTimer(self, singleShot=True, interval=10)     # Mäuse melden sich bis zu tausendmal je Sekunde
        self.pause.timeout.connect(lambda: self.horcher and (self.horcher.setEnabled(True), self.maus()))
        self.d = self.horcher = None
        self.achsen = {}
        self.richte_maus()

    def lies_lage(self):
        try:
            m = self.x.wurzel.xrandr_get_monitors().monitors
            return tuple((self.x.name(s.name), s.x, s.y, s.width_in_pixels, s.height_in_pixels) for s in sorted(m, key=lambda s: not s.primary)) or self.lage
        except Exception:       # RandR vor 1.5 oder ein Bildschirm verschwindet gerade
            return tuple((str(i), *s) for i, s in enumerate(self.x.schirme()))

    # ------------------------------------------------------------ Fenster
    def aufnahme(self):
        return {f["nr"]: (self.x.eigener_rahmen(f["nr"]), bool(f["gross"]), bool(f["voll"]), bool(f["minimiert"]))
                for f in self.x.programme() if f["nr"] not in self.klein}

    def sieh_nach(self):
        jetzt = self.lies_lage()
        if jetzt == self.lage:
            self.merk[jetzt] = {**{n: z for n, z in self.merk.get(jetzt, {}).items() if n in self.klein}, **self.aufnahme()}
            return
        alt, self.lage = self.lage, jetzt
        self.richte_maus()
        frueher = self.merk.get(jetzt, {}) if self.werte("schirm.fenster") else {}
        self.stelle_her(frueher)
        self.nimm_mit(alt, jetzt, frueher)      # Fenster, die es damals noch nicht gab
        QTimer.singleShot(400, self.hole_verirrte)
        while len(self.merk) > 12:
            del self.merk[next(iter(self.merk))]

    def nimm_mit(self, alt, jetzt, ohne):
        """Wandert ein Bildschirm auf der gemeinsamen Fläche, wandern seine Fenster mit; ist er weg, werden sie klein."""
        ziele = {s[0]: s[1:] for s in jetzt}
        for n, (r, gross, voll, minimiert) in self.merk.get(alt, {}).items():
            if n in ohne or n not in self.x.liste or not (r[2] and r[3]):
                continue
            s = max(alt, key=lambda s: ueberdeckt(r, s[1:]))
            if ueberdeckt(r, s[1:]) == 0:
                continue
            ziel = ziele.get(s[0])
            if ziel is None:
                if not minimiert and self.werte("schirm.klein"):
                    self.x.minimiere(n)
                    self.klein[n] = s[0], (r[0] - s[1], r[1] - s[2], r[2], r[3]), gross, voll
            elif ziel != s[1:] and not minimiert:
                if gross or voll:
                    if ueberdeckt(self.x.eigener_rahmen(n), ziel) > .5:
                        continue
                self.setze_auf(n, ziel, (r[0] - s[1], r[1] - s[2], r[2], r[3]), gross, voll)
        # Der Bildschirm ist wieder da, nur anders angeordnet als früher.
        for n, (name, r, gross, voll) in list(self.klein.items()):
            if n not in self.x.liste or name in ziele:
                del self.klein[n]
                if n in self.x.liste and self.werte("schirm.fenster"):
                    self.x.aktiviere(n)
                    self.setze_auf(n, ziele[name], r, gross, voll)

    def setze_auf(self, n, schirm, r, gross, voll):
        """r zählt ab der Ecke des Bildschirms; passt das Fenster dort nicht hin, rückt es herein und wird notfalls kleiner."""
        x, y, b, h = self.x.frei(self.x.schirm_von(schirm))
        nb, nh = min(r[2], b), min(r[3], h)
        self.x.setze_eines(n, (max(x, min(x + b - nb, r[0] + schirm[0])), max(y, min(y + h - nh, r[1] + schirm[1])), nb, nh))
        if gross:
            self.x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        if voll:
            self.x.zustand(n, True, "FULLSCREEN")

    def stelle_her(self, stand):
        aktiv, geholt = self.x.aktiv, False
        for n, (r, gross, voll, minimiert) in stand.items():
            f = self.x.liste.get(n)
            if not f:
                continue
            if n in self.klein and not minimiert:
                self.x.aktiviere(n)
                geholt = True
            self.klein.pop(n, None)
            if self.x.eigener_rahmen(n) == r and bool(f["gross"]) == gross:
                continue
            if r[2] and r[3]:
                self.x.setze_eines(n, r)
            if gross:
                self.x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
            if voll:
                self.x.zustand(n, True, "FULLSCREEN")
        if geholt and aktiv in self.x.liste:
            QTimer.singleShot(150, lambda: self.x.aktiviere(aktiv))

    def hole_verirrte(self):
        """Kein Fenster bleibt dort liegen, wo kein Bildschirm mehr ist."""
        alle = self.x.schirme()
        for f in self.x.programme():
            if f["minimiert"]:
                continue
            r = self.x.eigener_rahmen(f["nr"])
            if r[2] and r[3] and max(ueberdeckt(r, s) for s in alle) < .1:
                x, y, b, h = self.x.frei(0)
                self.x.setze_eines(f["nr"], (x + 40, y + 40, min(r[2], b - 80), min(r[3], h - 80)))

    # ------------------------------------------------------------ Maus
    def richte_maus(self):
        an = self.werte("schirm.kante") and hat_stufen([s[1:] for s in self.lage])
        if an and not self.d:
            try:
                self.d = xdisplay.Display()
                self.d.set_error_handler(lambda *a: None)
                self.d.xinput_query_version()
                self.d.screen().root.xinput_select_events([(xinput.AllMasterDevices, 1 << ROH_BEWEGUNG)])
                self.d.flush()
                self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
                self.horcher.activated.connect(self.maus)
            except Exception as e:
                print("rastona: Übergang der Maus zwischen Bildschirmen:", e)
                self.d = self.horcher = None
        elif not an and self.d:
            if self.horcher:
                self.horcher.setEnabled(False)
                self.horcher.deleteLater()
            self.d.close()
            self.d = self.horcher = None

    def relativ(self, geraet):
        """Grafiktabletts und Touchscreens melden Orte statt Wege."""
        if geraet not in self.achsen:
            try:
                k = self.d.xinput_query_device(geraet).devices[0].classes
                self.achsen[geraet] = any(c.type == xinput.ValuatorClass and c.number == 0 and c.mode == 0 for c in k)
            except Exception:
                self.achsen[geraet] = False
        return self.achsen[geraet]

    def maus(self):
        if not self.d:
            return
        dx = dy = 0
        while self.d.pending_events():
            e = self.d.next_event()
            if getattr(e, "evtype", 0) == ROH_BEWEGUNG and isinstance(e.data, bytes):
                g, wege = weg(e.data)
                if self.relativ(g):
                    dx, dy = dx + wege.get(0, 0), dy + wege.get(1, 0)
        if dx or dy:
            p = self.d.screen().root.query_pointer()
            ziel = schirme.sprung([s[1:] for s in self.lage], p.root_x, p.root_y, dx, dy)
            if ziel and not p.mask & 0x1F00:        # beim Ziehen mit gedrückter Taste bleibt alles, wie es ist
                self.d.screen().root.warp_pointer(*ziel)
                self.d.flush()
            self.horcher.setEnabled(False)
            self.pause.start()


def weg(daten):
    """Gerät und zurückgelegter Weg je Achse aus einer rohen Bewegungsmeldung (XInput 2)."""
    geraet, worte = struct.unpack_from("=10xHH", daten)
    maske = daten[22:22 + 4 * worte]
    achsen = [i for i in range(8 * len(maske)) if maske[i // 8] >> i % 8 & 1]
    aus, ort = {}, 22 + 4 * worte
    for a in achsen:
        ganz, bruch = struct.unpack_from("=iI", daten, ort)
        aus[a] = ganz + bruch / 2 ** 32
        ort += 8
    return geraet, aus
