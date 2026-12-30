"""Tastatur auf dem Bildschirm. Sie drückt echte Tasten (XTEST) und zeigt, was die eingestellte Belegung daraus macht.

Umschalt, Strg, Alt, AltGr und Win rasten ein: einmal antippen gilt für die nächste Taste, zweimal bleibt, dreimal löst. Win zweimal
öffnet das Startmenü.
"""
import ctypes
import json

from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from .hilfsfenster import Helfer

HOEHE = {"klein": 40, "mittel": 52, "gross": 68}       # einer Taste, in vergrößerten Punkten
# Tastennummern einer gewöhnlichen Tastatur: (Nummer, Breite). Was darauf steht, sagt die Belegung.
REIHEN = (
    ((9, 1), (49, 1), *((n, 1) for n in range(10, 22)), (22, 2), (119, 1)),
    ((23, 1.5), *((n, 1) for n in range(24, 36)), (36, 2.5), (110, 1)),
    ((66, 1.75), *((n, 1) for n in range(38, 49)), (51, 1), (94, 1), (111, 1.25), (115, 1)),
    ((50, 2), *((n, 1) for n in range(52, 62)), (62, 2), (113, 1), (116, 1), (114, 1)),
    ((37, 1.5), (133, 1.5), (64, 1.5), (65, 6.5), (108, 1.5), (135, 1.5), (105, 1.5), (0, 1.5)),
)
NAMEN = {9: "Esc", 22: "⌫", 119: "Entf", 23: "Tab", 36: "Eingabe", 110: "Pos1", 66: "⇪", 115: "Ende", 50: "Umschalt", 62: "Umschalt", 37: "Strg", 105: "Strg",
         133: "Win", 64: "Alt", 108: "AltGr", 135: "Menü", 65: "Leertaste", 111: "↑", 113: "←", 114: "→", 116: "↓", 0: "Schließen"}
# Wie die Taste heißt, wenn eine Stimme sie nennt
GESPROCHEN = {22: "Rücktaste", 66: "Feststelltaste", 111: "Pfeil hoch", 113: "Pfeil links", 114: "Pfeil rechts", 116: "Pfeil runter", 65: "Leertaste"}
HALTER = {50: "umschalt", 62: "umschalt", 37: "strg", 105: "strg", 133: "win", 64: "alt", 108: "altgr"}
TASTE = {"umschalt": 50, "strg": 37, "win": 133, "alt": 64, "altgr": 108}
WIEDERHOLT = {22, 119, 111, 113, 114, 116, 65}
TOTE = {0xfe50: "`", 0xfe51: "´", 0xfe52: "^", 0xfe53: "~", 0xfe54: "¯", 0xfe55: "˘", 0xfe56: "˙", 0xfe57: "¨", 0xfe58: "°", 0xfe59: "˝", 0xfe5a: "ˇ", 0xfe5b: "¸", 0xfe5c: "˛"}


def _kenner():
    try:
        f = ctypes.CDLL("libxkbcommon.so.0").xkb_keysym_to_utf32
        f.argtypes, f.restype = [ctypes.c_uint32], ctypes.c_uint32
        return f
    except (OSError, AttributeError):
        return lambda k: k if 0x20 <= k < 0x7f or 0xa0 <= k <= 0xff else k - 0x1000000 if k > 0x1000000 else 0


_zeichen = _kenner()


def zeichen(k):
    """Was eine Taste schreibt, als sichtbares Zeichen; leer, wenn sie nichts schreibt."""
    if k in TOTE:
        return TOTE[k]
    n = _zeichen(k) if k else 0
    return chr(n) if n > 0x20 and n != 0x7f and chr(n).isprintable() else ""


def ebenen(symbole, gruppe=0):
    """(einfach, mit Umschalt, mit AltGr) aus den Zeichen einer Taste in der Reihenfolge des Grafikservers.

    Zuerst kommen je zwei für die erste und zweite Belegung, danach je zwei mit AltGr für beide."""
    def hol(i):
        return zeichen(symbole[i]) if i < len(symbole) else ""
    g = gruppe if gruppe < 2 and any(symbole[2 * gruppe:2 * gruppe + 2]) else 0
    klein, gross = hol(2 * g), hol(2 * g + 1)
    if klein and not gross:
        gross = klein.upper() if len(klein.upper()) == 1 else klein
    return klein, gross, hol(4 + 2 * g) if len(symbole) > 4 else ""


class Halter:
    """Einrasten der Zusatztasten."""

    def __init__(self):
        self.stand = dict.fromkeys(TASTE, 0)        # 0 frei, 1 für die nächste Taste, 2 fest

    def tippe(self, name):
        self.stand[name] = (self.stand[name] + 1) % 3

    def gedrueckt(self):
        return [n for n in ("strg", "win", "alt", "altgr", "umschalt") if self.stand[n]]

    def danach(self):
        """Eine Taste kam: Was nur für sie galt, ist wieder frei."""
        self.stand = {n: 0 if s == 1 else s for n, s in self.stand.items()}


class Bildtastatur(Helfer):
    vorgaben = {"tastengroesse": "mittel", "langsam": False, "prellen": False}
    tastenGeaendert = pyqtSignal()
    haltGeaendert = pyqtSignal()
    lageGeaendert = pyqtSignal()

    def __init__(self, hand):
        super().__init__(hand)
        self.halter, self.roh, self.gruppe, self.reihen = Halter(), None, 0, "[]"
        self.oben, self.platz = False, None
        self.unten = 0          # gehaltene Taste
        self.wiederholer = QTimer(self, interval=60)
        self.wiederholer.timeout.connect(lambda: self.drueck(self.unten, False))
        self.erst = QTimer(self, singleShot=True, interval=500)
        self.erst.timeout.connect(self.wiederholer.start)
        self.wechseluhr = QTimer(self, interval=1500)
        self.wechseluhr.timeout.connect(lambda: (self.lies_belegung(), self.richte()))
        self.xkb = self.lade_xkb()

    # ------------------------------------------------------------ Belegung
    @staticmethod
    def lade_xkb():
        try:
            x = ctypes.CDLL("libX11.so.6")
            x.XOpenDisplay.restype = ctypes.c_void_p
            x.XkbGetState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]
            x.XkbChangeEnabledControls.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
            x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
            d = x.XOpenDisplay(None)
            return (x, d) if d else None
        except (OSError, AttributeError):
            return None

    def lies_gruppe(self):
        if not self.xkb:
            return 0
        s = (ctypes.c_ubyte * 32)()
        return s[0] if self.xkb[0].XkbGetState(self.xkb[1], 0x100, s) == 0 else 0

    def lies_belegung(self):
        d = self.hand.d
        von, bis = d.display.info.min_keycode, d.display.info.max_keycode
        roh, gruppe = [list(z) for z in d.get_keyboard_mapping(von, bis - von + 1)], self.lies_gruppe()
        if (roh, gruppe) == (self.roh, self.gruppe):
            return
        self.roh, self.gruppe = roh, gruppe
        aus = []
        for reihe in REIHEN:
            zeile = []
            for code, breite in reihe:
                klein, gross, dritte = ("", "", "") if code in NAMEN else ebenen(roh[code - von] if code - von < len(roh) else [], gruppe)
                zeile.append({"code": code, "breite": breite, "name": NAMEN.get(code, ""), "sagt": GESPROCHEN.get(code, NAMEN.get(code, klein)), "halter": HALTER.get(code, ""),
                              "klein": klein, "gross": gross, "dritte": dritte})
            aus.append(zeile)
        self.reihen = json.dumps(aus)
        self.tastenGeaendert.emit()

    tasten = pyqtProperty(str, lambda s: s.reihen, notify=tastenGeaendert)
    halt = pyqtProperty("QVariant", lambda s: s.halter.stand, notify=haltGeaendert)
    liegtOben = pyqtProperty(bool, lambda s: s.oben, notify=lageGeaendert)

    # ------------------------------------------------------------ Lage
    def beginne(self):
        self.nummer = int(self.fenster.winId())
        self.lies_belegung()
        self.richte()
        self.fenster.show()
        self.wechseluhr.start()

    def richte(self):
        s = self.schirm()
        ro, ru = self.hand.raender(s, self.nummer)
        h = round((HOEHE.get(self.w["tastengroesse"], 52) * len(REIHEN) + 16) * self.dichte)
        neu = (s, ro, ru, h, self.oben)
        if neu == self.platz:
            return
        self.platz = neu
        self.lege(self.fenster, s[0], s[1] + ro if self.oben else s[1] + s[3] - ru - h, s[2], h)
        self.hand.docke_an(self.nummer, s, **({"oben": ro + h} if self.oben else {"unten": ru + h}))

    @pyqtSlot()
    def wechsleSeite(self):
        self.oben = not self.oben
        self.lageGeaendert.emit()
        self.richte()

    # ------------------------------------------------------------ Drücken
    @pyqtSlot(int)
    def druecke(self, code):
        if code == 0:
            from PyQt6.QtGui import QGuiApplication
            QGuiApplication.exit(0)
            return
        name = HALTER.get(code)
        if name:
            self.halter.tippe(name)
            if name == "win" and self.halter.stand["win"] == 2:     # allein: Startmenü
                self.halter.stand["win"] = 0
                self.hand.taste(code, True)
                self.hand.taste(code, False)
            self.haltGeaendert.emit()
            return
        self.drueck(code, True)
        if code in WIEDERHOLT:
            self.unten = code
            self.erst.start()

    @pyqtSlot()
    def lasse(self):
        self.erst.stop()
        self.wiederholer.stop()

    def filtere(self, an):
        """„Kurze Berührungen“ und „Doppelte Anschläge übergehen“ gelten für echte Tasten. Hier verschluckten sie jeden Anschlag."""
        maske = self.w["langsam"] << 1 | self.w["prellen"] << 2
        if maske and self.xkb:
            x, d = self.xkb
            x.XkbChangeEnabledControls(d, 0x100, maske, maske if an else 0)
            x.XSync(d, 0)

    def drueck(self, code, zuletzt):
        self.filtere(False)
        gehalten = [TASTE[n] for n in self.halter.gedrueckt()]
        for c in gehalten:
            self.hand.taste(c, True)
        self.hand.taste(code, True)
        self.hand.taste(code, False)
        for c in reversed(gehalten):
            self.hand.taste(c, False)
        self.filtere(True)
        if zuletzt and any(self.halter.stand.values()):
            self.halter.danach()
            self.haltGeaendert.emit()

    def ende(self):
        self.lasse()
