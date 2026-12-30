"""Tastaturen von Keychron leuchten mit Rastona: Hält man Win, sind nur noch die Tasten hell, die gerade etwas tun.

Gesprochen wird über die Schnittstelle, die auch das Programm „VIA“ und der „Keychron Launcher“ benutzen (Raw HID, Seite FF60). Mit neuer
Firmware (Kennung A8, Quelltext: github.com/Keychron/qmk_firmware, keyboards/keychron/common) hat jede Taste ihre eigene Farbe, sonst alle dieselbe.
Rastona schreibt nur in den Arbeitsspeicher der Tastatur, nie in ihren festen: Nach dem Abstecken ist alles wie vorher.
"""
import colorsys
import errno
import json
import os
import re
import select
import threading
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtSignal
from Xlib import X

gi.require_version("Gio", "2.0")
from gi.repository import Gio  # noqa: E402

from . import design, einstellungen, server, tasten  # noqa: E402
from .rundgang import OFFEN  # noqa: E402

HERSTELLER = 0x3434
# Q6, Q6 Max und Q6 HE am Kabel. Bei allen drei haben die Lichtarten dieselben Nummern (Dateien via_json von Keychron); andere bitte erst nachsehen.
# Dahinter die Spalten ihrer Schaltmatrix. Eine falsche Zahl verschiebt ab der zweiten Zeile alle Tasten (MATRIX_COLS in Keychrons Quelltext).
MODELLE = {**dict.fromkeys((*range(0x0160, 0x0164), 0x0860, 0x0861), 20), **dict.fromkeys((0x0B60, 0x0B61, 0x0B62), 21)}
EINFARBIG, REAGIERT, EINZELN, GEMISCHT = 1, 18, 23, 24
ZEILEN = 6
ROHSEITE = bytes((0x06, 0x60, 0xFF))        # Anfang der Beschreibung: Usage Page FF60
ANLEITUNG = "https://github.com/mcullmann/rastona/blob/main/docs/leuchttasten.md"

# Nummer einer Taste auf USB (ab 4) -> Nummer im Kernel, wie in drivers/hid/hid-input.c; X zählt 8 weiter.
USB = dict(enumerate([
    30, 48, 46, 32, 18, 33, 34, 35, 23, 36, 37, 38, 50, 49, 24, 25, 16, 19, 31, 20, 22, 47, 17, 45, 21, 44, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
    28, 1, 14, 15, 57, 12, 13, 26, 27, 43, 43, 39, 40, 41, 51, 52, 53, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 87, 88, 99, 70, 119, 110,
    102, 104, 111, 107, 109, 106, 105, 108, 103, 69, 98, 55, 74, 78, 96, 79, 80, 81, 75, 76, 77, 71, 72, 73, 82, 83, 86, 127], 4))
USB |= dict(enumerate([29, 42, 56, 125, 97, 54, 100, 126], 0xE0))
F_REIHE = [c + 8 for c in (*range(59, 69), 87, 88)]
ZIFFERN = [c + 8 for c in range(2, 11)]
ZUSATZ = {X.ShiftMask: (50, 62), X.ControlMask: (37, 105), X.Mod1Mask: (64,)}
WIN = (133, 134)

# Farbton und Sättigung (0 bis 255) je Gruppe aus tasten.AKTIONEN
WEISS = (0, 0)
FARBEN = {"Fenster ordnen": (150, 255), "Fenster": (125, 255), "Arbeitsflächen": (195, 255), "Öffnen": (85, 255), "Leichter bedienen": (225, 200),
          "Aufnehmen": (20, 255), "Ton und Licht": (40, 255), "Rechner": (0, 255)}
GRUPPE = {a: g for g, l in tasten.AKTIONEN for a, _ in l}


def modell(name, wurzel="/"):
    """Die Nummer des Modells hinter einem Eintrag wie „hidraw3“, sonst None."""
    m = re.search(r"^HID_ID=0003:0*([0-9A-F]+):0*([0-9A-F]+)$", Path(wurzel, "sys/class/hidraw", name, "device/uevent").read_text("utf-8", "replace"), re.M | re.I)
    return int(m[2], 16) if m and int(m[1], 16) == HERSTELLER and int(m[2], 16) in MODELLE else None


def finde(wurzel="/"):
    """Der Weg zur Schnittstelle einer passenden Tastatur oder None. Lesen darf das jeder, auch ohne Rechte am Gerät."""
    for o in sorted(Path(wurzel, "sys/class/hidraw").glob("*")):
        try:
            if modell(o.name, wurzel) and (o / "device/report_descriptor").read_bytes().startswith(ROHSEITE):
                return str(Path(wurzel, "dev", o.name))
        except OSError:
            continue
    return None


def ort(pfad):
    """Woran sich erkennen lässt, ob es noch dieselbe angesteckte Tastatur ist: Nach dem Anstecken legt der Kernel den Eintrag neu an."""
    try:
        return pfad, os.stat(pfad).st_ino
    except OSError:
        return pfad, None


def farbton(farbe):
    """„#rrggbb“ als Farbton und Sättigung für Leuchtdioden. Blasse Farben sähen dort weiß aus, deshalb werden sie kräftiger."""
    h, s, _ = colorsys.rgb_to_hsv(*(b / 255 for b in bytes.fromhex(farbe[-6:])))
    return round(h * 255), round(s ** .5 * 255) if s > .08 else 0


# ---------------------------------------------------------------- Sprache der Tastatur
class Fehler(OSError):
    pass


class Leitung:
    """Frage und Antwort zu je 32 Bytes. Dazwischen meldet sich die Tastatur auch ungefragt, etwa beim Umschalten einer Ebene."""

    def __init__(self, pfad):
        self.f = os.open(pfad, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)

    def frage(self, *b, kopf=2):
        while select.select([self.f], [], [], 0)[0]:
            if not os.read(self.f, 64):
                raise Fehler(errno.ENODEV, "Tastatur weg")
        os.write(self.f, bytes([0, *b]).ljust(33, b"\0"))
        ende = time.monotonic() + .5
        while (rest := ende - time.monotonic()) > 0:
            if select.select([self.f], [], [], rest)[0]:
                a = os.read(self.f, 64)
                if not a:
                    raise Fehler(errno.ENODEV, "Tastatur weg")
                if a[0] == 0xFF or a[:kopf] == bytes(b[:kopf]):
                    return a.ljust(32, b"\0")
        raise Fehler(errno.ETIMEDOUT, "Die Tastatur antwortet nicht")

    def zu(self):
        os.close(self.f)


class Tastatur:
    """Licht einer Tastatur. einzeln: Jede Taste kann ihre eigene Farbe haben. Die Tastatur prüft Nummern kaum, deshalb geschieht das hier."""

    def __init__(self, leitung, merkdatei=None, spalten=20):
        self.l, self.merkdatei, self.spalten = leitung, merkdatei, spalten
        a = leitung.frage(1, kopf=1)
        self.lenkbar = a[0] == 1 and a[1] << 8 | a[2] >= 11         # erst ab dieser Fassung von VIA lässt sich das Licht so stellen
        a = leitung.frage(0xA2, kopf=1)
        self.einzeln = self.lenkbar and a[0] == 0xA2 and bool(a[2] & 0x80)
        self.orte = {}              # Nummer der Taste in X -> [Lämpchen]
        self.spalte = {}            # Lämpchen -> Spalte, für die Welle
        self.an = False             # leuchtet gerade Rastona?
        self.gezeigt = None         # {Lämpchen: Farbe}, wie es in der Tastatur steht
        self.heim = {}
        if self.einzeln:
            self.zahl = self.rgb(5)[3]
            if not 60 <= self.zahl <= 128:
                raise Fehler(errno.EPROTO, f"{self.zahl} Lämpchen passen zu keiner Q6")
            self.lies_orte()
            self.lies_heim()
        elif self.lenkbar:
            self.lies_licht()

    def rgb(self, was, *b):
        a = self.l.frage(0xA8, was, *b)
        if a[0] != 0xA8 or a[2]:
            raise Fehler(errno.EPROTO, f"Die Tastatur lehnt ab: {was}")
        return a

    def licht(self, nr):
        return self.l.frage(8, 3, nr, kopf=3)[3:5]

    def stelle(self, nr, *w):
        self.l.frage(7, 3, nr, *w, kopf=3)

    def lies_licht(self):
        self.heim |= {"art": self.licht(2)[0], "hell": self.licht(1)[0], "tempo": self.licht(3)[0], "farbe": list(self.licht(4))}

    def lies_orte(self):
        """Welches Lämpchen unter welcher Taste sitzt: Lämpchen je Zeile und Spalte, dazu die Belegung, die in der Tastatur steht."""
        lampen = [self.rgb(6, z, *((1 << self.spalten) - 1).to_bytes(3, "little"))[3:3 + self.spalten] for z in range(ZEILEN)]
        ebene = self.l.frage(0xA3, kopf=1)[1]       # Schalter „Mac/Win“ an der Tastatur
        roh, groesse = b"", ZEILEN * self.spalten * 2
        while len(roh) < groesse:
            ab, n = (ebene if ebene < 4 else 0) * groesse + len(roh), min(28, groesse - len(roh))
            roh += self.l.frage(0x12, ab >> 8, ab & 255, n, kopf=4)[4:4 + n]
        self.orte, self.spalte = {}, {}
        for i in range(ZEILEN * self.spalten):
            nr, code = lampen[i // self.spalten][i % self.spalten], roh[2 * i] << 8 | roh[2 * i + 1]
            if nr < self.zahl:
                self.spalte[nr] = i % self.spalten
                if code in USB:
                    self.orte.setdefault(USB[code] + 8, []).append(nr)

    # ---- Was vorher war
    def lies_heim(self):
        """Merkt sich das Licht, das jemand selbst eingestellt hat. Nach einem Absturz steht noch das von Rastona da; dann gilt der Zettel."""
        self.lies_licht()
        arten = [list(self.rgb(14, g, a, n)[3:3 + 8 * n]) for g in (0, 1) for a, n in ((0, 3), (3, 2))]
        if self.heim["art"] == GEMISCHT and arten == self.eigene_arten():
            try:
                h = json.loads(self.merkdatei.read_text("utf-8"))
                if self.gueltig(h):
                    self.heim = h
                    return
            except (OSError, ValueError, AttributeError):
                pass
            self.heim["art"] = EINFARBIG
        farben, bereiche = [], []
        for a in range(0, self.zahl, 9):
            n = min(9, self.zahl - a)
            farben += self.rgb(9, a, n)[3:3 + 3 * n]
        for a in range(0, self.zahl, 28):
            n = min(28, self.zahl - a)
            bereiche += self.rgb(12, a, n)[3:3 + n]
        self.heim |= {"weise": self.rgb(7)[3], "arten": arten, "farben": farben, "bereiche": [b if b < 2 else 0 for b in bereiche]}

    def merke_heim(self):
        neu = json.dumps(self.heim)
        if self.merkdatei and neu != self.gemerkt:
            try:
                einstellungen.sichere(self.merkdatei, self.heim)
                self.gemerkt = neu
            except OSError as f:
                print("rastona: Leuchttasten:", f, flush=True)

    def gueltig(self, h):
        def bytes_(l, n):
            return isinstance(l, list) and len(l) == n and all(type(b) is int and 0 <= b < 256 for b in l)
        return (isinstance(h, dict) and bytes_([h.get(k) for k in ("art", "hell", "tempo", "weise")], 4) and bytes_(h.get("farbe"), 2) and bytes_(h.get("farben"), 3 * self.zahl)
                and bytes_(h.get("bereiche"), self.zahl) and isinstance(h.get("arten"), list) and [len(a) if isinstance(a, list) and bytes_(a, len(a)) else 0 for a in h["arten"]] == [24, 16, 24, 16])

    @staticmethod
    def eigene_arten():
        """Bereich 0 ist dunkel, bis man eine Taste drückt; Bereich 1 leuchtet in der Farbe jeder Taste. Ganz dunkle Tasten kennt die Tastatur sonst nicht."""
        def art(nr):
            return [nr, 0, 0, 200, 0x88, 0x13, 0, 0]
        return [a for nr in (REAGIERT, EINZELN) for a in (art(nr) + [0] * 16, [0] * 16)]

    def schreibe_arten(self, arten):
        for i, a in enumerate(arten):
            self.rgb(15, i // 2, i % 2 * 3, len(a) // 8, *a)

    def schreibe(self, nummern, farben, bereiche):
        """Färbt zusammenhängende Stücke; unveränderte Lämpchen schickt es nur mit, wo es Pakete spart."""
        offen = sorted(nummern)
        while offen:
            a = offen[0]
            n = min(9, self.zahl - a)
            self.rgb(10, a, n, *(b for i in range(a, a + n) for b in farben[i]))
            offen = [i for i in offen if i >= a + n]
        if bereiche is not None:
            for a in range(0, self.zahl, 28):
                n = min(28, self.zahl - a)
                self.rgb(13, a, n, *bereiche[a:a + n])

    # ---- Bilder
    def zeige(self, bild):
        """bild: {Lämpchen: (Farbton, Sättigung)}; was fehlt, bleibt dunkel."""
        bild = {i: tuple(f) for i, f in bild.items() if 0 <= i < self.zahl}
        jetzt = self.licht(2)[0]
        if self.an and jetzt != GEMISCHT:           # jemand hat an der Tastatur umgeschaltet: Das ist jetzt seine Wahl
            self.heim["art"], self.an = jetzt, False
        elif not self.an:
            if jetzt in (EINZELN, GEMISCHT):        # eigene Farben je Taste; vielleicht hat sie jemand seither geändert
                self.lies_heim()
            else:
                self.lies_licht()
        if not self.an:
            self.merke_heim()
        vorher = self.gezeigt if self.an else None
        if vorher == bild:
            return
        voll = [(*bild.get(i, WEISS), 255) for i in range(self.zahl)]
        neu = [i for i in bild if vorher is None or self.stand.get(i) != bild[i]]
        self.stand = (self.stand if vorher is not None else {}) | bild
        self.schreibe(neu, [(*self.stand.get(i, WEISS), 255) for i in range(self.zahl)] if vorher is not None else voll,
                      None if vorher is not None and set(vorher) == set(bild) else [int(i in bild) for i in range(self.zahl)])
        if vorher is None:
            self.schreibe_arten(self.eigene_arten())
            self.rgb(8, 0)
            self.stelle(2, GEMISCHT)
            if self.heim["hell"] < 90:              # beim Umschalten holt sich die Tastatur ihre Helligkeit zurück, deshalb danach
                time.sleep(.05)
                self.stelle(1, 160)
        self.an, self.gezeigt = True, bild

    stand, gemerkt = {}, ""

    def zeige_farbe(self, farbe):
        """Für Tastaturen, bei denen alle Tasten gleich leuchten."""
        if not self.an:
            self.lies_licht()
            self.stelle(2, EINFARBIG)
            time.sleep(.05)
        self.stelle(4, *farbe)
        self.an = True

    def zurueck(self):
        """Alles, wie es vorher war."""
        if not self.an:
            return
        h = self.heim
        if self.einzeln:
            jetzt = self.licht(2)[0]
            if jetzt != GEMISCHT:
                h["art"] = jetzt
            self.schreibe_arten(h["arten"])
            self.rgb(8, h["weise"])
            f = h["farben"]
            # Erst ganz zuletzt umschalten: Die Bereiche gelten sonst auch für andere Lichtarten, und Tasten blieben stehen.
            self.schreibe(range(self.zahl), [f[3 * i:3 * i + 3] for i in range(self.zahl)], h["bereiche"])
        elif (jetzt := self.licht(2)[0]) != EINFARBIG:
            h["art"] = jetzt
        self.stelle(2, h["art"])
        # Neue Firmware holt sich Farbe, Tempo und Helligkeit beim Umschalten selbst zurück. Alte nicht, und auch die neue nicht, wenn die Art bleibt.
        if not self.einzeln:
            self.stelle(4, *h["farbe"])
        elif h["art"] == GEMISCHT:
            self.stelle(1, h["hell"])
        self.an, self.gezeigt = False, None


# ---------------------------------------------------------------- Was leuchtet
def tastenbild(belegt, maske, gibt=lambda aktion: True):
    """{Nummer der Taste: Farbe} für alles, was mit den gerade gehaltenen Tasten etwas tut. belegt: {(Taste, Zusatztasten): Aktion}."""
    aus = {}
    for (code, m), aktion in belegt.items():
        if m == maske and gibt(aktion):
            aus[code] = FARBEN.get(GRUPPE.get(aktion), FARBEN["Öffnen"])
    if maske & X.Mod4Mask:
        for m, codes in ZUSATZ.items():         # Weiß heißt: Zusammen damit geht noch mehr
            if maske & m or any(b & m and b & maske == maske for _, b in belegt):
                aus |= dict.fromkeys(codes, WEISS)
        aus |= dict.fromkeys(WIN, WEISS)
    return aus


def balken(prozent, stumm=False):
    """Lautstärke auf F1 bis F12, von Grün über Gelb nach Rot."""
    n = 0 if stumm else min(12, -(-prozent * 12 // 100))
    return {F_REIHE[i]: (85 if i < 7 else 40 if i < 10 else 0, 255) for i in range(n)} if n else {F_REIHE[0]: (0, 255)}


def welle(alt, neu, spalte, schritte=12):
    """Bilder dazwischen: Die neue Farbe läuft von links nach rechts über die Tastatur, vorneweg ein weißer Streifen."""
    letzte = max(spalte.values(), default=0) + 2
    for s in range(schritte):
        kante = (s + 1) * letzte / schritte
        yield {i: neu[i] if spalte.get(i, 0) < kante - 2 else WEISS if spalte.get(i, 0) < kante else alt.get(i, neu[i]) for i in neu}


# ---------------------------------------------------------------- Im Hintergrund
class Faden(threading.Thread):
    """Spricht mit der Tastatur, damit die Oberfläche nie auf sie wartet. Es zählt immer nur der letzte Wunsch."""

    def __init__(self, pfad, merkdatei, melde):
        super().__init__(daemon=True)
        self.pfad, self.merkdatei, self.melde = pfad, merkdatei, melde
        self.ort = ort(pfad)
        self.neu = threading.Condition()
        self.wunsch, self.schluss, self.nummer = None, False, 0

    def zeige(self, wunsch):
        """wunsch: None (eigenes Licht der Tastatur) oder (Art, Tasten, Grundfarbe): „tasten“ über „grund“, „welle“ beim Wechsel der Farbe."""
        with self.neu:
            if wunsch == self.wunsch or wunsch and self.wunsch and {wunsch[0], self.wunsch[0]} == {"welle", "tasten"} and wunsch[1:] == self.wunsch[1:]:
                return              # dasselbe Bild; eine laufende Welle darf fertig werden
            self.wunsch, self.nummer = wunsch, self.nummer + 1
            self.neu.notify()

    def beende(self):
        with self.neu:
            self.schluss = True
            self.neu.notify()
        self.join(2)

    def run(self):
        leitung = None
        try:
            leitung = Leitung(self.pfad)
            t = Tastatur(leitung, self.merkdatei, MODELLE[modell(Path(self.pfad).name)])
            self.melde("einzeln" if t.einzeln else "einfarbig" if t.lenkbar else "alt")
            if not t.lenkbar:
                return
            fertig = 0
            while True:
                with self.neu:
                    self.neu.wait_for(lambda: self.schluss or self.nummer != fertig)
                    wunsch, fertig, schluss = self.wunsch, self.nummer, self.schluss
                if schluss or wunsch is None:
                    t.zurueck()
                    if schluss:
                        return
                else:
                    self.male(t, *wunsch, fertig)
        except PermissionError:
            self.melde("rechte")
        except OSError as f:
            if f.errno not in (errno.ENODEV, errno.EIO, errno.ENOENT):
                print("rastona: Leuchttasten:", f, flush=True)
            self.melde("weg")
        finally:
            if leitung:
                leitung.zu()

    def male(self, t, art, codes, grund, nummer):
        if not t.einzeln:
            t.zeige_farbe(grund) if grund else t.zurueck()
            return
        bild = {i: grund for i in range(t.zahl)} if grund else {}
        if art == "balken":         # die ungefüllten Tasten der Reihe bleiben dunkel, sonst sähe man nicht, wo der Balken endet
            for c in F_REIHE:
                for i in t.orte.get(c, ()):
                    bild.pop(i, None)
        for c, f in codes.items():
            bild |= dict.fromkeys(t.orte.get(c, ()), f)
        if art == "welle" and t.an and t.gezeigt:
            for z in welle(t.gezeigt, bild, t.spalte):
                if self.nummer != nummer:
                    return          # etwas Neueres wartet
                t.zeige(z)
                time.sleep(.02)
        t.zeige(bild)


class Leuchttasten(QObject):
    gemeldet = pyqtSignal(object, str)

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.faden, self.stand, self.versuche = None, "", 0
        self.farbe, self.maske, self.halten = None, None, False
        self.balken_ = None
        self.gemeldet.connect(self.melde)
        self.wache = QFileSystemWatcher(self)
        self.wache.directoryChanged.connect(lambda _: self.suchuhr.start(600))
        self.suchuhr = QTimer(self, singleShot=True)        # udev braucht nach dem Anstecken einen Moment für die Rechte
        self.suchuhr.timeout.connect(lambda: self.suche())
        self.halteuhr = QTimer(self, singleShot=True, interval=140)      # wer die Kürzel auswendig kann, soll kein Blitzen sehen
        self.halteuhr.timeout.connect(self.gehalten)
        self.modiuhr = QTimer(self, interval=60)
        self.modiuhr.timeout.connect(self.pruefe_modi)
        self.balkenuhr = QTimer(self, singleShot=True, interval=1300)
        self.balkenuhr.timeout.connect(self.balken_weg)

    def start(self):
        self.wache.addPath("/dev")
        self.r.werteGeaendert.connect(self.richte)
        self.k.skinGeaendert.connect(self.skin_gewechselt)
        self.k.offenGeaendert.connect(self.male)
        self.k.einblendung.connect(self.anzeige)
        self.k.x.wache.connect(self.taste)
        self.an = self.r("licht.an")
        self.suchuhr.start(0 if self.an else 5000)

    an = False

    def richte(self):
        if self.r("licht.an") != self.an:
            self.an = not self.an
            self.versuche = 0
            if self.an:
                self.suche(gefragt=True)
            else:
                self.trenne()
        else:
            self.male()

    def suche(self, gefragt=False):
        pfad = finde()
        if self.faden and (not pfad or not self.faden.is_alive() or self.faden.ort != ort(pfad)):       # auch kurz ab- und wieder angesteckt
            self.trenne()
        if not pfad:
            return
        if not self.an:
            if not self.k.e["lichtfrage"] and not self.k.e["anfang"]["start"] and self.k.e["rundgang"] != OFFEN:
                self.k.e["lichtfrage"] = True
                self.k.speichern.start()
                self.k.selbstmeldung("Deine Tastatur kann mitmachen", "Hältst du Win, leuchten nur die Tasten, die gerade etwas tun.", "Einschalten", lambda: self.r.setze("licht.an", True), ueberall=False)
            return
        if not self.faden:
            self.gefragt = gefragt or self.gefragt
            self.stand, self.farbe = "", None
            self.faden = f = Faden(pfad, design.ordner() / "tastaturlicht.json", lambda s: self.gemeldet.emit(f, s))
            f.start()
            self.male()

    gefragt, server = False, None

    def trenne(self):
        f, self.faden = self.faden, None
        self.modiuhr.stop()
        self.halteuhr.stop()
        if f:
            f.beende()

    def melde(self, faden, stand):
        if faden is not self.faden:
            return
        self.stand = stand
        if stand in ("weg", "rechte", "alt"):
            self.faden = None
        if stand in ("einzeln", "einfarbig"):
            self.versuche = 0
        if stand == "einzeln":
            self.gefragt = False
        elif stand in ("weg", "rechte") and self.versuche < 3:
            self.versuche += 1
            self.suchuhr.start(1000 * self.versuche)
        elif self.gefragt:
            self.gefragt = False
            titel, text = {
                "rechte": ("Die Tastatur lässt Rastona nicht hinein", "Zieh das Kabel der Tastatur einmal ab und steck es wieder an."),
                "einfarbig": ("Alle Tasten leuchten gleich", "Für einzelne Tasten braucht deine Tastatur eine neuere Firmware. Die Farbe des Skins hat sie schon."),
                "alt": ("Deine Tastatur braucht eine neuere Firmware", "Erst damit kann Rastona ihr Licht steuern."),
                "weg": ("Die Tastatur antwortet nicht", "Steck sie einmal ab und wieder an.")}[stand]
            self.k.selbstmeldung(titel, text, *(("So geht das", lambda: Gio.AppInfo.launch_default_for_uri(ANLEITUNG, None)) if stand in ("einfarbig", "alt") else ()), ueberall=False)

    # ---- Was gerade zu sehen sein soll
    def gibt(self, aktion):
        """Tut diese Aktion gerade wirklich etwas? Win+7 ohne siebtes Programm bleibt dunkel."""
        art, _, nr = aktion.rpartition("-")
        if art == "programm":
            return bool(self.k.leistenname(int(nr) - 1))
        if art == "einfuegen":
            return any(z["platz"] == int(nr) for z in self.k.ablagezeilen)
        if art == "server":
            if self.server is None:         # die Liste steht in Dateien: einmal je Halten genügt
                self.server = len(server.liste())
            return int(nr) <= self.server
        return True

    def male(self):
        if not self.faden:
            return
        grund = farbton(self.k.skin["farben"]["akzent"]) if self.r("licht.grund") == "skin" else None
        if self.halten and self.r("licht.hilfe") and self.maske:
            if self.stand != "einfarbig":
                self.faden.zeige(("tasten", tastenbild(self.k.x.belegt, self.maske, self.gibt), None))
        elif self.k.modus == "ablage" and self.r("licht.hilfe") and self.stand != "einfarbig" and (belegt := {z["platz"] for z in self.k.ablagezeilen}):
            self.faden.zeige(("tasten", {c: FARBEN["Öffnen"] for i, c in enumerate(ZIFFERN, 1) if i in belegt}, None))
        elif self.balken_ is not None and self.stand != "einfarbig":
            self.faden.zeige(("balken", self.balken_, grund))
        elif grund:
            self.faden.zeige(("welle" if self.farbe not in (None, grund) else "tasten", {}, grund))
            self.farbe = grund
        else:
            self.faden.zeige(None)
            self.farbe = None

    def skin_gewechselt(self):
        self.male()

    def taste(self, was):
        if not self.faden:
            return
        if was == "win-unten" and not self.k.spiel.gilt("wintaste"):
            self.halteuhr.start()
        elif was in ("win-allein", "win-oben"):
            self.lass_los()

    def lass_los(self):
        self.halteuhr.stop()
        self.modiuhr.stop()
        if self.halten:
            self.halten = False
            self.male()

    def modi(self):
        return self.k.x.wurzel.query_pointer().mask & (X.Mod4Mask | X.ShiftMask | X.ControlMask | X.Mod1Mask)

    def gehalten(self):
        self.server = None
        self.halten, self.maske = True, self.modi() | X.Mod4Mask
        self.modiuhr.start()
        self.male()

    def pruefe_modi(self):
        """Kommt Umschalt, Strg oder Alt dazu, leuchtet, was damit geht. Ging das Loslassen verloren, fällt es hier auf."""
        maske = self.modi()
        if not maske & X.Mod4Mask:
            self.lass_los()
        elif maske != self.maske:
            self.maske = maske
            self.male()

    def anzeige(self, was, prozent, _wort):
        if self.faden and was in ("ton", "stumm", "hell") and prozent >= 0 and self.r("licht.balken"):
            self.balken_ = balken(prozent, was == "stumm")
            self.balkenuhr.start()
            self.male()

    def balken_weg(self):
        self.balken_ = None
        self.male()
