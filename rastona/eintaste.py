"""Eine Taste genügt: Ein Rahmen wandert von selbst über Knöpfe, Buchstaben und Programme. Ein Druck auf die eine Taste wählt, was gerade
umrahmt ist.

Unten liegt dafür ein Streifen mit Kacheln. Knöpfe anderer Programme findet knoepfe.py; wo ein Programm seine Knöpfe nicht verrät, teilt
„Irgendwo klicken“ den Bildschirm so oft in drei Teile, bis die Stelle klein genug ist. Getippt und geklickt wird mit XTEST.
"""
import json
import math
import time
from functools import partial

from gi.repository import Gio
from PyQt6.QtCore import QProcess, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from Xlib import X, Xutil, error
from Xlib.protocol import event

import rastona

from . import einstellungen, zuruf
from .bildtastatur import TASTE, Bildtastatur, ebenen
from .geraete import Fang, Wachhund
from .hilfen import Ansager
from .hilfsfenster import Helfer

TASTEN = {"leer": {65}, "eingabe": {36, 104}, "maus": set()}      # „jede“ steht nicht darin
ESC = 9
GRUPPE = 6              # so viele Stationen hat eine Runde höchstens, dann fasst der Rahmen mehrere zusammen
RUNDEN = 3              # so oft wandert er vergebens, dann ruht er
PRELL = .25             # Sekunden: Ein zweiter Druck gleich danach ist Zittern
WARTE = 900             # Millisekunden, bis ein Programm auf einen Klick geantwortet hat
# Häufige Buchstaben zuerst: Der Rahmen kommt dann früher hin
HAEUFIG = "enisratdhulcgmobwfkzpväüößjyxq"
ZEICHEN = ".,?!-:@/()'\"+=%€&;_#*1234567890"


def teile(liste, hoechstens=GRUPPE):
    """Zerlegt eine lange Liste in höchstens so viele etwa gleich große Stücke; eine kurze in lauter einzelne."""
    if len(liste) <= hoechstens:
        return [[z] for z in liste]
    lang = math.ceil(len(liste) / hoechstens)
    return [liste[i:i + lang] for i in range(0, len(liste), lang)]


def huelle(rechtecke):
    """Das kleinste Rechteck um alle: (x, y, Breite, Höhe)"""
    l, o = min(r[0] for r in rechtecke), min(r[1] for r in rechtecke)
    return l, o, max(r[0] + r[2] for r in rechtecke) - l, max(r[1] + r[3] for r in rechtecke) - o


def drittel(r, quer):
    """Drei Streifen eines Rechtecks: nebeneinander (quer) oder untereinander"""
    x, y, b, h = r
    return [(x + b * i // 3, y, b * (i + 1) // 3 - b * i // 3, h) if quer else (x, y + h * i // 3, b, h * (i + 1) // 3 - h * i // 3) for i in range(3)]


class Wanderer:
    """Welche Station gerade dran ist. Rechnet nur, damit es sich ohne Bildschirm prüfen lässt."""

    def __init__(self):
        self.setze(0)

    def setze(self, zahl):
        self.zahl, self.ort, self.runde, self.ruht = zahl, 0, 0, zahl == 0

    def weiter(self):
        if self.ruht:
            return
        self.ort += 1
        if self.ort >= self.zahl:
            self.ort, self.runde = 0, self.runde + 1
            self.ruht = self.runde >= RUNDEN

    def druck(self):
        """Die Nummer der gewählten Station; None, wenn der Druck nur weckt."""
        if self.ruht:
            self.ruht, self.ort, self.runde = self.zahl == 0, 0, 0
            return None
        self.runde = 0
        return self.ort


class Druckmesser:
    """Ob ein Druck zählt: nicht gleich nach dem vorigen, und nicht, während die Taste noch unten ist."""

    def __init__(self):
        self.zuletzt = -9.0

    def zaehlt(self, t):
        gut = t - self.zuletzt >= PRELL
        self.zuletzt = t
        return gut


class Dreimal:
    """Dreimal schnell hintereinander Esc beendet alles, auch wenn jemand anderes hilft."""

    def __init__(self):
        self.zeiten = []

    def neu(self, t):
        self.zeiten = [z for z in self.zeiten if t - z < 2] + [t]
        return len(self.zeiten) >= 3


class Eintaste(Helfer):
    vorgaben = {"eintastetaste": "leer", "eintasteschritt": 1200, "eintastestimme": False}
    standGeaendert = pyqtSignal()

    def __init__(self, hand):
        super().__init__(hand)
        self.wanderer, self.messer, self.esc = Wanderer(), Druckmesser(), Dreimal()
        self.titel, self.kacheln, self.stationen, self.weg = "", [], [], []      # Station: (Nummern der Kacheln, Rechteck, Name, was sie tut)
        self.gross, self.seite, self.frage, self.platz, self.gehoben = False, "buchstaben", None, None, 0.0
        self.ansager = Ansager(self, lambda: 110)
        self.fang = Fang(self, {"tasten"}, self.geraet)
        self.uhr = QTimer(self, singleShot=True)
        self.uhr.timeout.connect(self.takt)
        self.hebuhr = QTimer(self, interval=1000)
        self.hebuhr.timeout.connect(self.hebe)
        self.xkb = Bildtastatur.lade_xkb()
        self.gruppe = 0

    # ------------------------------------------------------------ Für QML
    @pyqtProperty(str, notify=standGeaendert)
    def stand(self):
        an, rahmen = [], None
        if self.stationen and not self.wanderer.ruht:
            an, rahmen = self.stationen[self.wanderer.ort][:2]
        if rahmen:
            ex, ey = self.schirm()[:2]
            x, y, b, h = rahmen
            sx, sy, sb, sh = self.schirm()
            d = round(7 * self.dichte)          # so dick ist der Rahmen; er bliebe am Rand sonst unsichtbar
            r, u = min(x + b, sx + sb - d), min(y + h, sy + sh - d)
            x, y = max(x, sx + d), max(y, sy + d)
            b, h = max(1, r - x), max(1, u - y)
            rahmen = {"x": ex + (x - ex) / self.dichte, "y": ey + (y - ey) / self.dichte, "b": b / self.dichte, "h": h / self.dichte}
        return json.dumps({"titel": self.titel, "kacheln": self.kacheln, "an": an, "rahmen": rahmen, "ruht": self.wanderer.ruht,
                           "name": self.stationen[self.wanderer.ort][2] if self.stationen else ""})

    # ------------------------------------------------------------ Anfang und Ende
    def beginne(self):
        self.richte()
        self.fenster.show()
        self.hund = Wachhund(self)
        self.hebuhr.start()
        self.haupt()

    def richte(self):
        """Ganz unten, über der Leiste. Das Fenster liegt auch über Filmen im Vollbild; den Platz hält ein zweites, flaches frei."""
        maus = self.w["eintastetaste"] == "maus"
        self.fang.arten = {"tasten", "maus"} if maus else {"tasten"}
        if not maus:
            self.fang.gib("maus")
        self.fang.halte()
        s = self.schirm()
        halter = next(f for f in QGuiApplication.allWindows() if f.title() == "Rastona-Eine-Taste-Platz")
        _, unten = self.hand.raender(s, int(halter.winId()), hilfen=False)
        h = round(self.fenster.height() * self.dichte)
        neu = s[0], s[1] + s[3] - unten - h, s[2], h, unten
        if neu != self.platz:
            self.platz = neu
            self.lege(self.fenster, *neu[:4])
            self.lege(halter, s[0], s[1] + s[3] - unten - 1, s[2], 1)
            self.hand.docke_an(int(halter.winId()), s, unten=unten + h)
            halter.show()

    def hebe(self):
        self.richte()
        self.fenster.raise_()

    def ende(self):
        self.fang.lass()
        self.ansager.still()

    # ------------------------------------------------------------ Die eine Taste
    def geraet(self, art, wert):
        if art == "weg":
            x, y, _ = self.hand.maus()
            b, h = self.hand.groesse()
            x, y = max(0, min(b - 1, x + wert[0])), max(0, min(h - 1, y + wert[1]))
            self.hand.bewege(round(x), round(y))
            self.fang.gleiche_an(round(x), round(y))
            return
        gemeint = self.w["eintastetaste"]
        if art in ("unten", "los"):
            if wert == 1:
                art == "unten" and self.druck()
            else:
                self.hand.knopf(wert, art == "unten")
            return
        if wert == ESC and art == "taste" and self.esc.neu(time.monotonic()):
            QGuiApplication.exit(0)         # hilfen.py schaltet daraufhin die Einstellung aus
            return
        if wert in TASTEN.get(gemeint, ()) or gemeint == "jede" and wert != ESC:
            art == "taste" and self.druck()
        else:
            self.hand.taste(wert, art == "taste")

    def druck(self):
        if not self.messer.zaehlt(time.monotonic()):
            return
        n = self.wanderer.druck()
        if n is None:
            if self.wanderer.zahl:
                self.zeige_station(erste=True)
            return
        self.uhr.stop()
        self.stationen[n][3]()

    # ------------------------------------------------------------ Wandern
    def ebene(self, titel, kacheln, stationen):
        """Eine neue Auswahl. kacheln: [{"name", "zeile", "zeichen"}]"""
        self.titel, self.kacheln, self.stationen = titel, kacheln, stationen
        self.wanderer.setze(len(stationen))
        self.zeige_station(erste=True)

    def flach(self, titel, wahl):
        """Lauter einzelne Kacheln in einer Zeile. wahl: [(Name, Zeichen, was geschieht)]"""
        self.ebene(titel, [{"name": n, "zeichen": z, "zeile": 0} for n, z, _ in wahl], [([i], None, n, t) for i, (n, _, t) in enumerate(wahl)])

    def zeige_station(self, erste=False):
        self.standGeaendert.emit()
        name = "" if self.wanderer.ruht else self.stationen[self.wanderer.ort][2]       # für die Probe in test/in_sitzung.py
        self.hand.d.create_resource_object("window", int(self.fenster.winId())).change_property(self.hand.a("_RASTONA_STATION"), self.hand.a("UTF8_STRING"), 8, name.encode())
        self.hand.d.flush()
        if self.wanderer.ruht:
            return
        if self.w["eintastestimme"]:
            self.ansager.sage(self.stationen[self.wanderer.ort][2], sofort=True)
        self.uhr.start(round(max(400, self.w["eintasteschritt"]) * (1.6 if erste else 1)))

    def takt(self):
        self.wanderer.weiter()
        self.zeige_station()

    def melde(self, text, danach, ms=2200):
        """Ein Satz im Streifen, dann geht es weiter."""
        self.titel, self.kacheln, self.stationen = text, [], []
        self.wanderer.setze(0)
        self.uhr.stop()
        self.standGeaendert.emit()
        if self.w["eintastestimme"]:
            self.ansager.sage(text, sofort=True)
        QTimer.singleShot(ms, danach)

    # ------------------------------------------------------------ Auswahl
    def haupt(self):
        self.flach("Was möchtest du tun?", [
            ("Knöpfe im Fenster", "▣", self.knoepfe), ("Irgendwo klicken", "✛", self.punkt), ("Schreiben", "A", self.schreibe), ("Blättern", "⇅", self.blaettere),
            ("Programm öffnen", "▶", self.programme), ("Fenster wechseln", "❐", self.fensterwahl), ("Mehr", "…", self.mehr), ("Pause", "Ⅱ", self.ruhe)])

    def ruhe(self):
        self.haupt()
        self.uhr.stop()
        self.wanderer.ruht = True
        self.standGeaendert.emit()

    def mehr(self):
        taste = lambda code: partial(self.druecke, code, self.mehr)       # noqa: E731
        wahl = [("Abbrechen (Esc)", "⎋", taste(ESC)), ("Eingabe", "⏎", taste(36)), ("Nächstes Feld (Tab)", "⇥", taste(23)), ("Fenster schließen", "✕", self.fenster_zu),
                ("Lauter", "+", partial(self.rufe, "lauter")), ("Leiser", "−", partial(self.rufe, "leiser")), ("Jemanden rufen", "!", self.hilferuf), ("Zurück", "↩", self.haupt)]
        self.flach("Mehr", wahl)

    def druecke(self, code, danach):
        self.hand.taste(code, True)
        self.hand.taste(code, False)
        danach()

    def rufe(self, aktion, danach=None):
        b = [*zuruf.rastona(), "tue", aktion]
        QProcess.startDetached(b[0], b[1:])
        (danach or self.mehr)()

    def hilferuf(self):
        self.ansager.sage("Hallo! Ich brauche bitte Hilfe. Kannst du kurz zu mir kommen?", sofort=True)
        for i in range(3):
            QTimer.singleShot(1500 * i, lambda: self.hand.d.bell(100) or self.hand.d.flush())
        self.melde("Ich rufe: Bitte komm zu mir!", self.haupt, 5000)

    # ------------------------------------------------------------ Knöpfe im vorderen Fenster
    def knoepfe(self):
        """Fragt in einem eigenen Vorgang: Ein hängendes Programm hielte sonst auch den Rahmen an."""
        if self.frage:
            return
        self.titel, self.kacheln, self.stationen = "Ich sehe nach …", [], []
        self.wanderer.setze(0)
        self.standGeaendert.emit()
        p = self.frage = QProcess(self)
        b = rastona.start("rastona.knoepfe")
        p.finished.connect(lambda *_: self.knoepfe_da(p))
        p.errorOccurred.connect(lambda *_: self.knoepfe_da(p))
        QTimer(p, singleShot=True, timeout=p.kill).start(5000)
        # Ein verschobenes Fenster braucht einen Augenblick, bis es seine neuen Plätze nennt
        QTimer(p, singleShot=True, timeout=lambda: p.start(b[0], b[1:])).start(400 if self.raeume() else 0)

    def raeume(self):
        """Holt das vordere Fenster hinter dem Streifen hervor: Was er verdeckt, erreicht mit einer Taste niemand. True: Es hat sich bewegt."""
        f, d = self.vorderes(), self.hand.d
        if not f or not self.platz:
            return False
        x, y, b, h = f
        grenze, s = self.platz[1], self.schirm()
        if y + h <= grenze or not s[0] <= x + b // 2 < s[0] + s[2]:
            return False
        w = d.create_resource_object("window", self.vorne())
        try:
            z = w.get_full_property(self.hand.a("_NET_WM_STATE"), X.AnyPropertyType)
            if z and self.hand.a("_NET_WM_STATE_FULLSCREEN") in z.value:
                return False
            r = w.get_full_property(self.hand.a("_NET_FRAME_EXTENTS"), X.AnyPropertyType)
            hinweis = w.get_wm_normal_hints()
        except error.XError:
            return False
        links, _, kopf, fuss = r.value[:4] if r and len(r.value) >= 4 else (0, 0, 0, 0)
        oben = max(s[1], min(y - kopf, grenze - h - kopf - fuss))
        # Programme mit Qt nennen die Lage ihres Inhalts (10), andere die ihres Rahmens (1), siehe Fenster.setze_eines; Bit 8 bis 11: Ort und Größe; Bit 13: im Auftrag des Nutzers
        fest = bool(hinweis and hinweis.flags & Xutil.PWinGravity and hinweis.win_gravity == X.StaticGravity)
        daten = [(10 if fest else 1) | 0xf << 8 | 2 << 12, x if fest else x - links, oben + kopf * fest, b, min(h, grenze - oben - kopf - fuss)]
        self.hand.wurzel.send_event(event.ClientMessage(window=w, client_type=self.hand.a("_NET_MOVERESIZE_WINDOW"), data=(32, daten)),
                                    event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        d.flush()
        return True

    def knoepfe_da(self, p):
        if self.frage is not p:
            return
        self.frage = None
        try:
            liste = json.loads(bytes(p.readAllStandardOutput()).decode("utf-8", "replace") or "[]")
        except ValueError:
            liste = []
        p.deleteLater()
        if liste:
            self.knopfwahl(liste)
        else:
            self.melde("Dieses Fenster verrät mir seine Knöpfe nicht. Ich teile den Bildschirm für dich auf.", self.punkt)

    def knopfwahl(self, liste, weiter_oben=None):
        ort = lambda k: (k["x"], k["y"], k["b"], k["h"])      # noqa: E731
        stationen = []
        for g in teile(liste):
            if len(g) == 1:
                stationen.append(([], ort(g[0]), g[0]["name"] or "Knopf ohne Namen", partial(self.klicke_knopf, g[0])))
            else:
                stationen.append(([], huelle([ort(k) for k in g]), f"{g[0]['name']} … {g[-1]['name']}", partial(self.knopfwahl, g, partial(self.knopfwahl, liste, weiter_oben))))
        stationen.append(([0], None, "Zurück", weiter_oben or self.haupt))
        self.ebene("Was möchtest du anklicken?", [{"name": "Zurück", "zeichen": "↩", "zeile": 0}], stationen)

    def klicke_knopf(self, k):
        self.klicke(k["x"] + k["b"] // 2, k["y"] + k["h"] // 2)
        danach = self.schreibe if k["rolle"] == "feld" else self.knoepfe
        self.melde(k["name"] or "Geklickt", danach, WARTE)

    def klicke(self, x, y, nr=1, mal=1):
        self.hand.bewege(x, y)
        for _ in range(mal):
            self.hand.knopf(nr, True)
            self.hand.knopf(nr, False)

    # ------------------------------------------------------------ Irgendwo klicken
    def punkt(self, r=None, quer=False, tiefe=0):
        r = r or self.schirm()
        if r[2] <= 30 * self.dichte and r[3] <= 30 * self.dichte:
            self.klickart(r[0] + r[2] // 2, r[1] + r[3] // 2)
            return
        namen = ("Links", "Mitte", "Rechts") if quer else ("Oben", "Mitte", "Unten")
        stationen = [([], t, n, partial(self.punkt, t, not quer, tiefe + 1)) for t, n in zip(drittel(r, quer), namen)]
        # Nah genug: Der Knopf liegt meist schon in der Mitte
        kacheln = [{"name": "Hier klicken", "zeichen": "✓", "zeile": 0}] if tiefe >= 4 else []
        if kacheln:
            stationen.append(([0], r, "Hier klicken", partial(self.klickart, r[0] + r[2] // 2, r[1] + r[3] // 2)))
        stationen.append(([len(kacheln)], None, "Zurück", self.haupt))
        self.ebene("Wo möchtest du klicken?", [*kacheln, {"name": "Zurück", "zeichen": "↩", "zeile": 0}], stationen)

    def klickart(self, x, y):
        self.hand.bewege(x, y)
        tue = lambda nr, mal: lambda: (self.klicke(x, y, nr, mal), self.melde("Geklickt", self.haupt, WARTE))      # noqa: E731
        self.flach("Wie möchtest du klicken?", [("Klick", "1", tue(1, 1)), ("Doppelklick", "2", tue(1, 2)), ("Rechtsklick", "R", tue(3, 1)), ("Nochmal zielen", "✛", self.punkt), ("Zurück", "↩", self.haupt)])

    # ------------------------------------------------------------ Blättern
    def blaettere(self):
        def rolle(nr, mal):
            f = self.vorderes()
            if f:
                x, y, b, h = f
                self.hand.bewege(x + b // 2, y + h // 2)
            for _ in range(mal):
                self.hand.knopf(nr, True)
                self.hand.knopf(nr, False)
            self.blaettere_ab(1 if nr == 4 else 0)
        self.rolle = rolle
        self.blaettere_ab(0)

    def blaettere_ab(self, ort):
        """Bleibt auf der Richtung stehen: Wer liest, will meist noch einmal dorthin."""
        self.flach("Blättern", [("Nach unten", "↓", lambda: self.rolle(5, 4)), ("Nach oben", "↑", lambda: self.rolle(4, 4)), ("Ganz nach oben", "⤒", lambda: self.rolle(4, 60)), ("Zurück", "↩", self.haupt)])
        self.wanderer.ort = ort
        self.zeige_station(erste=True)

    # ------------------------------------------------------------ Schreiben
    def belegung(self):
        """Zeichen -> (Tastennummer, Zusatztaste) nach der eingestellten Tastatur"""
        d = self.hand.d
        von, bis = d.display.info.min_keycode, d.display.info.max_keycode
        gruppe, aus = Bildtastatur.lies_gruppe(self), {}
        for i, z in enumerate(d.get_keyboard_mapping(von, bis - von + 1)):
            if not 10 <= von + i <= 61 and von + i != 94:
                continue
            for zeichen, halter in zip(ebenen(list(z), gruppe), ("", "umschalt", "altgr")):
                if zeichen:
                    aus.setdefault(zeichen, (von + i, halter))
        return aus

    def schreibe(self):
        b = self.belegung()
        if self.seite == "buchstaben":
            haeufig = [z for z in HAEUFIG if z in b]
            rest = sorted(z for z, (_, h) in b.items() if z.isalpha() and z == z.lower() and not h and z not in haeufig)
            zeichen = haeufig + rest
        else:
            zeichen = [z for z in ZEICHEN if z in b]
        fest = [("Leer", "␣", partial(self.tippe, 65)), ("Löschen", "⌫", partial(self.tippe, 22)), ("Eingabe", "⏎", partial(self.tippe, 36)),
                ("Groß" if not self.gross else "Klein", "⇧", self.wechsle_gross), ("Ziffern und Zeichen" if self.seite == "buchstaben" else "Buchstaben", "1?" if self.seite == "buchstaben" else "ab", self.wechsle_seite),
                ("Fertig", "↩", self.haupt)]
        zeilen = [fest]
        for i in range(0, len(zeichen), 8):
            zeilen.append([(z.upper() if self.gross and len(z.upper()) == 1 else z, "", partial(self.tippe, *b[z])) for z in zeichen[i:i + 8]])
        kacheln, stationen = [], []
        for i, zeile in enumerate(zeilen):
            nummern = list(range(len(kacheln), len(kacheln) + len(zeile)))
            kacheln += [{"name": n, "zeichen": z, "zeile": i} for n, z, _ in zeile]
            name = "Leer, Löschen und mehr" if i == 0 else " ".join(n for n, *_ in zeile)
            stationen.append((nummern, None, name, partial(self.zeile, zeile, nummern)))
        self.ebene("Schreiben: erst die Zeile, dann das Zeichen", kacheln, stationen)
        if len(stationen) > 1:          # Buchstaben braucht man öfter als Löschen
            self.wanderer.ort = 1
            self.zeige_station(erste=True)

    def zeile(self, zeile, nummern):
        stationen = [([n], None, name, tun) for n, (name, _, tun) in zip(nummern, zeile)]
        stationen.append((nummern, None, "Andere Zeile", self.schreibe))
        self.ebene("Schreiben: erst die Zeile, dann das Zeichen", self.kacheln, stationen)

    def wechsle_gross(self):
        self.gross = not self.gross
        self.schreibe()

    def wechsle_seite(self):
        self.seite = "zeichen" if self.seite == "buchstaben" else "buchstaben"
        self.schreibe()

    def tippe(self, code, halter=""):
        buchstabe = code not in (65, 22, 36)
        halten = [TASTE[halter]] if halter else [TASTE["umschalt"]] if self.gross and buchstabe and self.seite == "buchstaben" else []
        for c in halten:
            self.hand.taste(c, True)
        self.hand.taste(code, True)
        self.hand.taste(code, False)
        for c in halten:
            self.hand.taste(c, False)
        if buchstabe:
            self.gross = False
        self.schreibe()

    # ------------------------------------------------------------ Programme und Fenster
    def auswahl(self, titel, wahl, zurueck=None):
        """Beliebig viele Kacheln, zu sechst in einer Zeile."""
        if len(wahl) < 8:
            self.flach(titel, [*wahl, ("Zurück", "↩", zurueck or self.haupt)])
            return
        kacheln = [{"name": n, "zeichen": z, "zeile": i // GRUPPE} for i, (n, z, _) in enumerate(wahl)]
        stationen = []
        for i in range(0, len(wahl), GRUPPE):
            teil = wahl[i:i + GRUPPE]
            stationen.append((list(range(i, i + len(teil))), None, ", ".join(n for n, *_ in teil), partial(self.auswahl, titel, teil, partial(self.auswahl, titel, wahl, zurueck))))
        kacheln.append({"name": "Zurück", "zeichen": "↩", "zeile": (len(wahl) - 1) // GRUPPE + 1})
        stationen.append(([len(wahl)], None, "Zurück", zurueck or self.haupt))
        self.ebene(titel, kacheln, stationen)

    def programme(self):
        e = einstellungen.Einstellungen()
        da = {i.get_id()[:-8]: i.get_display_name() for i in Gio.AppInfo.get_all() if i.get_id() and i.should_show()}
        kennungen = [k for k in dict.fromkeys([*(e["leiste"] or []), *(e["kacheln"] or [])]) if k in da]
        if not kennungen:
            kennungen = sorted(da, key=lambda k: da[k].casefold())
        self.auswahl("Welches Programm?", [(da[k], da[k][:1].upper(), partial(self.starte, k, da[k])) for k in kennungen[:30]])

    def starte(self, k, name):
        self.rufe("start:" + k, lambda: self.melde(f"{name} geht auf …", self.haupt, 3000))

    def fensterliste(self):
        d, h = self.hand.d, self.hand
        p = h.wurzel.get_full_property(h.a("_NET_CLIENT_LIST"), X.AnyPropertyType)
        aus = []
        for n in p.value if p else ():
            w = d.create_resource_object("window", n)
            try:
                art = w.get_full_property(h.a("_NET_WM_WINDOW_TYPE"), X.AnyPropertyType)
                stand = w.get_full_property(h.a("_NET_WM_STATE"), X.AnyPropertyType)
                if art and {h.a("_NET_WM_WINDOW_TYPE_DOCK"), h.a("_NET_WM_WINDOW_TYPE_DESKTOP")} & set(art.value) or stand and h.a("_NET_WM_STATE_SKIP_TASKBAR") in stand.value:
                    continue
                t = w.get_full_property(h.a("_NET_WM_NAME"), X.AnyPropertyType)
                titel = (t.value.decode("utf-8", "replace") if isinstance(t.value, bytes) else str(t.value)) if t else w.get_wm_name() or ""
            except (error.XError, AttributeError):
                continue
            if titel:
                aus.append((n, titel))
        return aus

    def fensterwahl(self):
        offen = self.fensterliste()
        if not offen:
            self.melde("Es ist kein Fenster offen.", self.haupt)
            return
        self.auswahl("Welches Fenster?", [(t[:40], "❐", partial(self.hole, n, t[:40])) for n, t in offen[:30]])

    def sende(self, nummer, was, werte):
        w = self.hand.d.create_resource_object("window", nummer)
        m = event.ClientMessage(window=w, client_type=self.hand.a(was), data=(32, (werte + [0] * 5)[:5]))
        self.hand.wurzel.send_event(m, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        self.hand.d.flush()

    def hole(self, nummer, titel):
        self.sende(nummer, "_NET_ACTIVE_WINDOW", [2])
        self.melde(titel, self.haupt, WARTE)

    def vorne(self):
        p = self.hand.wurzel.get_full_property(self.hand.a("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
        return p.value[0] if p and len(p.value) else 0

    def vorderes(self):
        """Wo das vordere Fenster liegt: (x, y, Breite, Höhe) oder None"""
        n = self.vorne()
        if not n:
            return None
        w = self.hand.d.create_resource_object("window", n)
        try:
            g, o = w.get_geometry(), self.hand.wurzel.translate_coords(w, 0, 0)
            return o.x, o.y, g.width, g.height
        except (error.XError, AttributeError):
            return None

    def fenster_zu(self):
        n = self.vorne()
        if n:
            self.sende(n, "_NET_CLOSE_WINDOW", [X.CurrentTime, 2])
        self.melde("Ich schließe das Fenster." if n else "Es ist kein Fenster offen.", self.haupt, 1500)
