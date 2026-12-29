"""Maus, Tastatur und Bildschirmfoto für den KI-Helfer, dazu die Stelle, die jeden seiner Wünsche prüft. Ohne Qt.

Der Helfer hat selbst keinen Zugang zum Bildschirm. Er bittet über einen Socket, und erst hier wird entschieden und gehandelt.
"""
import base64
import json
import re
import struct
import threading
import time
import zlib

from Xlib import X, XK, Xatom, display, error
from Xlib.ext import xtest

TASTEN = {"ctrl": "Control_L", "strg": "Control_L", "alt": "Alt_L", "shift": "Shift_L", "umschalt": "Shift_L", "super": "Super_L", "win": "Super_L",
          "enter": "Return", "esc": "Escape", "tab": "Tab", "space": "space", "backspace": "BackSpace", "delete": "Delete",
          "up": "Up", "down": "Down", "left": "Left", "right": "Right", "pageup": "Prior", "pagedown": "Next", "home": "Home", "end": "End"}
KNOEPFE = {"links": 1, "mitte": 2, "rechts": 3}


def png(breite, hoehe, daten):
    """Aus Bildpunkten mit 4 Byte (B, G, R, –) wird eine PNG-Datei."""
    rgb = bytearray(breite * hoehe * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = daten[2::4], daten[1::4], daten[0::4]
    zeilen = b"".join(b"\0" + rgb[i:i + breite * 3] for i in range(0, len(rgb), breite * 3))

    def stueck(art, inhalt):
        return struct.pack(">I", len(inhalt)) + art + inhalt + struct.pack(">I", zlib.crc32(art + inhalt))
    return (b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0))
            + stueck(b"IDAT", zlib.compress(zeilen, 3)) + stueck(b"IEND", b""))


def zeichencode(z):
    """Der Tastenname (Keysym) eines Zeichens."""
    n = ord(z)
    if z in "\n\r":
        return XK.XK_Return
    if z == "\t":
        return XK.XK_Tab
    if n < 32 or n == 127:
        raise ValueError("Steuerzeichen lassen sich nicht tippen.")
    return n if n < 256 else 0x01000000 + n


class Hand:
    def __init__(self, anzeige):
        self.d = display.Display(anzeige)
        self.d.set_error_handler(lambda *a: None)
        self.w = self.d.screen().root

    def groesse(self):
        g = self.w.get_geometry()
        return g.width, g.height

    def bild(self):
        b, h = self.groesse()
        teile = []
        for y in range(0, h, 200):      # in Streifen, weil eine Antwort des X-Servers begrenzt ist
            teile.append(self.w.get_image(0, y, b, min(200, h - y), X.ZPixmap, 0xffffffff).data)
        return png(b, h, b"".join(t if isinstance(t, bytes) else t.encode("latin-1") for t in teile))

    def hin(self, x, y):
        b, h = self.groesse()
        if not (0 <= x < b and 0 <= y < h):
            raise ValueError(f"Der Bildschirm ist {b} x {h} groß, {x},{y} liegt daneben.")
        xtest.fake_input(self.d, X.MotionNotify, x=x, y=y)
        self.d.sync()

    def knopf(self, nr, runter):
        xtest.fake_input(self.d, X.ButtonPress if runter else X.ButtonRelease, nr)
        self.d.sync()

    def klick(self, x, y, wie="links"):
        if wie not in KNOEPFE and wie != "doppelt":
            raise ValueError("Möglich sind links, rechts, mitte und doppelt.")
        self.hin(x, y)
        for _ in range(2 if wie == "doppelt" else 1):
            for r in (True, False):
                self.knopf(KNOEPFE.get(wie, 1), r)
                time.sleep(.03)

    def ziehe(self, x1, y1, x2, y2):
        self.hin(x1, y1)
        self.knopf(1, True)
        try:
            for i in range(1, 13):
                self.hin(x1 + (x2 - x1) * i // 12, y1 + (y2 - y1) * i // 12)
                time.sleep(.02)
        finally:
            self.knopf(1, False)

    def rolle(self, x, y, zeilen):
        self.hin(x, y)
        for _ in range(min(abs(zeilen), 100)):
            for r in (True, False):
                self.knopf(5 if zeilen > 0 else 4, r)

    def _taste(self, code, runter):
        xtest.fake_input(self.d, X.KeyPress if runter else X.KeyRelease, code)
        self.d.sync()

    def freie_taste(self):
        """Eine Taste ohne Belegung; sie nimmt für einen Moment Zeichen an, die es auf der Tastatur nicht gibt."""
        unten, oben = self.d.display.info.min_keycode, self.d.display.info.max_keycode
        plan = self.d.get_keyboard_mapping(unten, oben - unten + 1)
        for i in range(len(plan) - 1, -1, -1):
            if not any(plan[i]):
                return unten + i
        raise ValueError("Auf dieser Tastatur ist kein Platz für weitere Zeichen.")

    def tippe(self, text):
        if len(text) > 5000:
            raise ValueError("Bitte höchstens 5000 Zeichen auf einmal.")
        codes = [zeichencode(z) for z in text]
        frei, umschalt = None, self.d.keysym_to_keycode(XK.XK_Shift_L)
        try:
            for sym in codes:
                stellen = {i: c for c, i in reversed(list(self.d.keysym_to_keycodes(sym)))}
                if 0 in stellen or 1 in stellen:
                    ebene = 0 if 0 in stellen else 1
                    code = stellen[ebene]
                else:
                    frei = frei or self.freie_taste()
                    self.d.change_keyboard_mapping(frei, [(sym, sym)])
                    self.d.sync()
                    time.sleep(.06)     # das Programm muss die neue Belegung erst lesen
                    code, ebene = frei, 0
                if ebene:
                    self._taste(umschalt, True)
                self._taste(code, True)
                self._taste(code, False)
                if ebene:
                    self._taste(umschalt, False)
                time.sleep(.06 if code == frei else .008)
        finally:
            if frei:
                self.d.change_keyboard_mapping(frei, [(0, 0)])
                self.d.sync()

    def taste(self, kombi):
        namen = [t for t in kombi.split("+") if t] or ["plus"]
        codes = []
        for n in namen:
            sym = XK.string_to_keysym(TASTEN.get(n.lower(), n))
            code = self.d.keysym_to_keycode(sym) if sym else 0
            if not code:
                raise ValueError(f"Diese Taste gibt es nicht: {n}")
            codes.append(code)
        gedrueckt = []
        try:
            for c in codes:
                self._taste(c, True)
                gedrueckt.append(c)
        finally:
            for c in reversed(gedrueckt):
                self._taste(c, False)

    def fenster(self):
        liste = self.w.get_full_property(self.d.get_atom("_NET_CLIENT_LIST"), Xatom.WINDOW)
        aus = []
        for n in liste.value if liste else []:
            w = self.d.create_resource_object("window", n)
            try:
                t = w.get_full_property(self.d.get_atom("_NET_WM_NAME"), X.AnyPropertyType)
                titel = t.value.decode("utf-8", "replace") if t and isinstance(t.value, bytes) else str(t.value if t else w.get_wm_name() or "")
                g, o = w.get_geometry(), w.translate_coords(self.w, 0, 0)
                aus.append(f"{abs(o.x)},{abs(o.y)} {g.width}x{g.height} {titel}")
            except (error.XError, AttributeError):
                continue
        return aus


class Stelle:
    """Nimmt die Wünsche des Helfers an, prüft sie und führt sie aus.

    programme(): {Kennung: Name}, jetzt erlaubt. oeffne(kennung, datei) startet eines davon.
    hand(): die Hand auf dem Bildschirm, der dem Helfer gehört. melde(text) schreibt ins Protokoll, genau(text) nur ins genaue.
    darf(was): „sehen“ (Bildschirmfotos, Fenstertitel) und „handeln“ (Maus und Tastatur) lassen sich einzeln verbieten.
    """

    def __init__(self, horcher, programme, oeffne, hand, melde, genau=None, darf=lambda was: True):
        self.horcher, self.programme, self.oeffne, self.hand, self.melde, self.genau, self.darf = horcher, programme, oeffne, hand, melde, genau or melde, darf
        self.schloss = threading.Lock()

    def laufe(self):
        while True:
            try:
                s, _ = self.horcher.accept()
            except OSError:
                return
            threading.Thread(target=self.bediene, args=(s,), daemon=True).start()

    def bediene(self, s):
        try:
            s.settimeout(20)
            da = b""
            while not da.endswith(b"\n") and len(da) < 100_000:
                neu = s.recv(65536)
                if not neu:
                    break
                da += neu
            try:
                wunsch = json.loads(da)
                if not isinstance(wunsch, list) or not wunsch or not all(isinstance(t, str) for t in wunsch):
                    raise ValueError("Das ist kein Befehl.")
                with self.schloss:
                    antwort = self.tue(*wunsch)
            except (ValueError, TypeError, OSError, RecursionError) as f:
                antwort = {"fehler": str(f) if type(f) is ValueError else "Das hat nicht geklappt. „rastona-ki hilfe“ zeigt, was geht."}
            except (error.XError, error.ConnectionClosedError, error.DisplayError):
                antwort = {"fehler": "Der Bildschirm für die KI ist geschlossen."}
            s.settimeout(20)
            s.sendall(json.dumps(antwort).encode())
        except OSError:
            pass
        finally:
            s.close()

    def tue(self, was, *a):
        braucht = "sehen" if was in ("bild", "fenster") else "handeln" if was in ("klick", "ziehe", "rolle", "tippe", "taste") else ""
        if braucht and not self.darf(braucht):
            self.melde("abgelehnt: " + ("auf den Bildschirm sehen" if braucht == "sehen" else "Maus und Tastatur"))
            raise ValueError("Das hat die Person in Rastona verboten.")
        if was == "liste":
            return {"text": "\n".join(f"{k}  {n}" for k, n in self.programme().items()) or "Es ist kein Programm freigegeben."}
        if was == "oeffne" and 1 <= len(a) <= 2:
            frei = self.programme()
            k = next((k for k, n in frei.items() if a[0].casefold() in (k.casefold(), k.casefold().removesuffix(".desktop"), n.casefold())), None)
            if k is None:
                self.melde(f"abgelehnt: Programm {a[0][:80]!r}")
                raise ValueError("Dieses Programm ist nicht freigegeben. Erlaubt sind: " + (", ".join(frei.values()) or "keine"))
            self.oeffne(k, a[1] if len(a) > 1 else "")
            self.melde(f"öffnet {frei[k]}" + (f" mit {a[1]!r}" if len(a) > 1 else ""))
            return {"text": f"{frei[k]} startet."}
        if was == "bild" and len(a) <= 1:
            self.melde("macht ein Bildschirmfoto")
            return {"png": base64.b64encode(self.hand().bild()).decode()}
        if was == "fenster" and not a:
            return {"text": "\n".join(self.hand().fenster()) or "Kein Fenster offen."}
        zahlen = [int(z) for z in a if re.fullmatch(r"-?\d{1,5}", z)]
        if was == "klick" and len(zahlen) == 2 and len(a) in (2, 3):
            self.hand().klick(*zahlen, *a[2:])
        elif was == "ziehe" and len(zahlen) == len(a) == 4:
            self.hand().ziehe(*zahlen)
        elif was == "rolle" and len(zahlen) == len(a) == 3:
            self.hand().rolle(*zahlen)
        elif was == "tippe" and len(a) == 1:
            self.hand().tippe(a[0])
            self.genau(f"tippt {len(a[0])} Zeichen")        # der Text selbst könnte geheim sein
            return {"text": ""}
        elif was == "taste" and len(a) == 1:
            self.hand().taste(a[0])
        else:
            raise ValueError("Diesen Befehl gibt es nicht. „rastona-ki hilfe“ zeigt, was geht.")
        self.genau(f"{was} {' '.join(a)}")
        return {"text": ""}
