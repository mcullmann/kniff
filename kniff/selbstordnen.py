"""Fenster ordnen sich selbst: Jedes neue Fenster bekommt einen Platz, die übrigen rücken zusammen. Ab Werk aus.

Je Arbeitsfläche und Bildschirm gibt es eine Anordnung. Kleine Fenster, Rückfragen und alles, was „immer vorn“ bleibt, schweben frei darüber.
"""
import time

from PyQt6.QtCore import QObject, QTimer
from Xlib import X, Xutil, error

from . import fenster
from .anordnung import GRENZE, KLEINSTES, Anordnung

TASTEN = X.Button1Mask | X.Button2Mask | X.Button3Mask
ALLE = 0xFFFFFFFF


def flaechen_aus(text):
    """„1, 3“ -> {0, 2}; leer oder Unsinn heißt: alle."""
    return {int(t) - 1 for t in text.replace(",", " ").split() if t.isdigit() and int(t) > 0}


class Selbstordner(QObject):
    def __init__(self, x):
        super().__init__(x)
        self.x = x
        self.an = False
        self.art, self.haupt, self.nur, self.ohne = "teilen", 60, set(), set()
        self.regel = lambda f: False    # hat dieses Fenster eine Regel, die ihm einen eigenen Platz gibt?
        self.plaene = {}                # (Arbeitsfläche, Bildschirm) -> Anordnung
        self.zuletzt = {}               # ebenso -> Fenster, neben dem das nächste aufgeht
        self.lose = set()               # von Hand herausgenommen
        self.soll, self.ist, self.gesetzt, self.versuche = {}, {}, {}, {}
        self.vorher = {}                # Lage vor dem Ordnen: (Rahmen, war ganz groß)
        self.gezogen = None             # Mauszeiger, solange jemand ein Fenster bewegt
        self.uhr = QTimer(self, singleShot=True, interval=120)
        self.uhr.timeout.connect(self.sieh_nach)

    # ------------------------------------------------------------ Einstellen
    def stelle(self, an, art, haupt, flaechen, ohne):
        """Übernimmt die Einstellungen."""
        neu = an, art, haupt, flaechen_aus(flaechen), {t.strip().casefold() for t in ohne.split(",") if t.strip()}
        if neu == (self.an, self.art, self.haupt, self.nur, self.ohne):
            return
        war = self.an
        self.an, self.art, self.haupt, self.nur, self.ohne = neu
        for p in self.plaene.values():
            p.stelle_um(art, haupt)
        if an:
            for p in self.plaene.values():
                for n in p.fenster():
                    if n in self.x.liste and not self.darf(self.x.liste[n]):       # jetzt ausgenommen: zurück an den alten Ort
                        p.weg(n)
                        self.vergiss(n)
                        self.gib_frei(n)
            self.pflege()
        elif war:
            self.aus()

    def aus(self):
        """Alles liegt wieder da, wo es vor dem Ordnen lag."""
        for n in [n for p in self.plaene.values() for n in p.fenster()]:
            self.gib_frei(n)
        self.plaene, self.zuletzt, self.lose = {}, {}, set()
        for d in (self.soll, self.ist, self.gesetzt, self.versuche, self.vorher):
            d.clear()
        self.uhr.stop()

    def gib_frei(self, n):
        r, gross = self.vorher.pop(n, (None, False))
        e = self.x.liste.get(n)
        if e and r and r[2] and not e["voll"]:
            self.x.setze(n, r)
            if gross:
                self.x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")

    # ------------------------------------------------------------ Was mitmacht
    def grenzen(self, e):
        """Kleinste Größe samt Rahmen und ob das Fenster von sich aus schwebt; das ändert sich praktisch nie."""
        if "grenzen" not in e:
            w = self.x.fenster(e["nr"])
            b, h, fest = 0, 0, False
            try:
                g = w.get_wm_normal_hints()
                fest = w.get_wm_transient_for() is not None
            except (error.XError, AttributeError, TypeError, ValueError):
                g = None
            if g and g.flags & Xutil.PMinSize:
                b, h = max(g.min_width, 0), max(g.min_height, 0)
                fest |= bool(g.flags & Xutil.PMaxSize) and 0 < g.max_width <= b and 0 < g.max_height <= h
            l, r, o, u = self.x.rand(e["nr"])
            e["grenzen"] = (b + l + r, h + o + u), fest
        return e["grenzen"]

    def darf(self, e):
        n = e["nr"]
        return (self.x.normal(e) and e["art"] == "_NET_WM_WINDOW_TYPE_NORMAL" and e["flaeche"] != ALLE and (not self.nur or e["flaeche"] in self.nur)
                and n != self.x.schublade and n not in self.lose and not e.get("schwebt") and (self.x.gruppe(n) or {}).get("vorn", n) == n
                and e["klasse"].casefold() not in self.ohne and e["instanz"].casefold() not in self.ohne and not self.regel(e) and not self.grenzen(e)[1])

    def ruht(self, n):
        """Ganz große und eingerollte Fenster lässt das Ordnen in Ruhe; ihr Platz bleibt ihnen."""
        e = self.x.liste[n]
        return e["gross"] or e["voll"] or e.get("gerollt") or n in self.x.wandelt or n in self.x.gefuellt and self.x.fuellt(n)

    def wo(self, n):
        return next((k for k, p in self.plaene.items() if n in p), None) if self.an else None

    def sichtbar(self, p):
        return {n for n in p.fenster() if n in self.x.liste and not self.x.liste[n]["minimiert"]}

    # ------------------------------------------------------------ Ordnen
    def pflege(self):
        """Nach jeder Änderung der Fensterliste: Neues aufnehmen, Fehlendes streichen, alle an ihren Platz."""
        if not self.an:
            return
        x = self.x
        machen_mit = {e["nr"]: e for e in x.programme() if self.darf(e)}
        zahl = len(x.schirme())
        for k in [k for k in self.plaene if k[1] >= zahl]:      # Bildschirm abgesteckt
            for n in self.plaene.pop(k).fenster():
                self.vergiss(n)
        for k, p in self.plaene.items():
            for n in p.fenster():
                if n in machen_mit and machen_mit[n]["flaeche"] == k[0]:
                    continue
                g = x.gruppe(n)
                if g and g["vorn"] in machen_mit and self.wo(g["vorn"]) is None:       # im Stapel liegt jetzt ein anderes vorn
                    p.ersetze(n, g["vorn"])
                    self.vorher.setdefault(g["vorn"], self.vorher.get(n, (None, False)))
                else:
                    p.weg(n)
                self.vergiss(n)
        for n in [n for n in self.vorher if n not in x.liste]:
            del self.vorher[n]
        self.lose &= set(x.liste)
        k = self.wo(x.aktiv)
        if k:
            self.zuletzt[k] = x.aktiv
        self.frei_ = {}
        da = {n for p in self.plaene.values() for n in p.fenster()}
        for n in reversed(x.stapel):
            if n in machen_mit and n not in da and n != x.abgerissen and not machen_mit[n]["minimiert"]:
                r = x.rahmen(n)
                self.nimm_auf(n, (machen_mit[n]["flaeche"], x.schirm_von(r)), r)
        self.lege()

    def vergiss(self, n):
        for d in (self.soll, self.ist, self.gesetzt, self.versuche):
            d.pop(n, None)

    def frei(self, schirm):
        if schirm not in self.frei_:
            self.frei_[schirm] = self.x.frei(schirm)
        return self.frei_[schirm]

    frei_ = {}

    def mindest(self, p):
        reiter = self.x.reiterhoehe
        return {n: (g[0], g[1] + (reiter if self.x.gruppe(n) else 0)) for n in p.fenster() if n in self.x.liste for g in [self.grenzen(self.x.liste[n])[0]]}

    def nimm_auf(self, n, k, rahmen=None, bei=None):
        p = self.plaene.setdefault(k, Anordnung(self.art, self.haupt))
        sicht, mass = self.sichtbar(p), self.x.reiterhoehe / fenster.REITER
        p.grenze = tuple(g * mass for g in GRENZE)
        mindest = {**self.mindest(p), n: self.grenzen(self.x.liste[n])[0]}
        if not p.dazu(n, bei or self.zuletzt.get(k), self.frei(k[1]), sicht, mindest, fenster.luecke[0], [m * mass for m in KLEINSTES]):
            return False        # zu voll: Das Fenster schwebt, bis wieder Platz ist
        self.zuletzt[k] = n
        e = self.x.liste[n]
        if rahmen and n not in self.vorher:
            self.vorher[n] = self.x.vorher.get(n, rahmen) if e["gross"] else rahmen, e["gross"]
        self.x.trenne(n)
        for f in {*sicht, n}:       # sonst läge das neue unter oder über einem ganz großen
            if self.x.liste[f]["gross"] or f in self.x.gefuellt:
                self.x.gefuellt.discard(f)
                self.soll.pop(f, None)
                self.x.liste[f]["gross"] = False
                self.x.zustand(f, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        return True

    def lege(self):
        """Schickt jedes Fenster an seinen Platz, sofern der sich geändert hat."""
        for (_flaeche, schirm), p in self.plaene.items():
            lagen = p.lagen(self.frei(schirm), fenster.luecke[0], self.sichtbar(p), self.mindest(p))
            for n in p.fenster():
                if n not in lagen:
                    self.vergiss(n)     # verkleinert; kommt es wieder, braucht es seinen Platz neu
                elif lagen[n] != self.soll.get(n) and not self.ruht(n):
                    self.versuche[n] = 0
                    self.setze(n, lagen[n])

    def setze(self, n, r):
        self.soll[n] = r
        self.ist.pop(n, None)
        self.gesetzt[n] = time.monotonic()
        self.x.setze(n, r)
        self.uhr.start()

    def neu(self):
        self.frei_ = {}
        self.lege()

    # ------------------------------------------------------------ Was sich ohne uns bewegt hat
    def bewegt(self, n):
        if self.an and n in self.soll and not self.uhr.isActive():
            self.uhr.start()

    def zeiger(self):
        p = self.x.wurzel.query_pointer()
        return p.root_x, p.root_y, bool(p.mask & TASTEN)

    def halte_fest(self):
        """Jemand zieht gerade; Openbox meldet das Verschieben erst nach dem Loslassen."""
        self.gezogen = self.zeiger()[:2]

    def sieh_nach(self):
        """Hat jemand ein Fenster gezogen oder vergrößert, passt sich die Anordnung an. Bewegt sich ein Fenster von selbst, kommt es zurück."""
        if not self.an:
            return
        px, py, unten = self.zeiger()
        jetzt = time.monotonic()
        if unten:
            # Nur wer wirklich etwas bewegt hat, zählt; ein Klick allein ändert keine Lage.
            if self.liegt_anders():
                self.gezogen = px, py
            self.uhr.start()
            return
        maus, self.gezogen = self.gezogen, None
        self.frei_ = {}
        noch = False
        for n, r in self.liegt_anders(alle=True).items():
            if n not in self.soll or self.ruht(n):
                continue
            if jetzt - self.gesetzt.get(n, 0) < .25:
                noch = True
                continue
            alt = self.ist.get(n)
            if alt is None or not maus:
                if self.x.schirm_von(r) != self.wo(n)[1] and alt is not None:
                    self.wechsle(n, self.x.schirm_von(r))
                    break
                # Programme runden ihre Größe, etwa Terminals auf ganze Zeilen; das ist in Ordnung.
                s = self.soll[n]
                weit = abs(r[0] - s[0]) > 8 or abs(r[1] - s[1]) > 8 or not (-64 < r[2] - s[2] < 8 and -64 < r[3] - s[3] < 8)
                if weit and self.versuche.get(n, 0) < 2:
                    self.versuche[n] = self.versuche.get(n, 0) + 1
                    self.setze(n, s)
                else:
                    self.ist[n] = r
            elif r != alt:
                self.von_hand(n, alt, r, maus)
                break       # die übrigen Lagen gelten danach nicht mehr
        if noch:
            self.uhr.start()

    def liegt_anders(self, alle=False):
        """Fenster, die nicht mehr da liegen, wo sie zuletzt zur Ruhe kamen: {Fenster: Rahmen}"""
        aus = {}
        for n in list(self.soll):
            e = self.x.liste.get(n)
            if e and not e["minimiert"] and self.wo(n):
                r = self.x.rahmen(n)
                if r[2] and r != self.ist.get(n) and (alle or n in self.ist):
                    aus[n] = r
        return aus

    def von_hand(self, n, alt, r, maus):
        """Nach dem Loslassen der Maus: verschoben heißt tauschen, größer oder kleiner heißt, die Nachbarn geben nach."""
        k = self.wo(n)
        p = self.plaene[k]
        if abs(r[2] - alt[2]) <= 2 and abs(r[3] - alt[3]) <= 2:
            schirm = self.x.schirm_von((*maus, 1, 1))
            if schirm != k[1]:
                self.wechsle(n, schirm, maus)
                return
            ziel = self.unter(maus, n)
            if ziel:
                p.tausche(n, ziel)
        else:
            s, sicht = self.frei(k[1]), self.sichtbar(p)
            for kante, um in (("links", r[0] - alt[0]), ("rechts", r[0] + r[2] - alt[0] - alt[2]),
                              ("oben", r[1] - alt[1]), ("unten", r[1] + r[3] - alt[1] - alt[3])):
                if abs(um) > 2:
                    p.ziehe_kante(n, kante, um, s, sicht, self.mindest(p))
        self.soll.pop(n, None)      # auch wenn sich nichts geändert hat: zurück an den Platz
        self.lege()

    def unter(self, punkt, n):
        """Welches andere Fenster hat hier seinen Platz?"""
        k = self.wo(n)
        return next((f for f in self.plaene[k].fenster() if f != n and f in self.soll and fenster.schnitt((*punkt, 1, 1), self.soll[f])), None) if k else None

    def zielplatz(self, n):
        """Für die Vorschau beim Ziehen: der Platz unter der Maus oder None."""
        x, y, _ = self.zeiger()
        f = self.unter((x, y), n)
        return self.soll[f] if f else None

    def wechsle(self, n, schirm, punkt=None):
        """Auf einen anderen Bildschirm."""
        k = self.wo(n)
        neu = k[0], schirm
        self.frei_ = {}
        ziel = self.plaene.get(neu)
        lagen = ziel.lagen(self.frei(schirm), 0, self.sichtbar(ziel)) if ziel else {}
        bei = next((f for f, r in lagen.items() if punkt and fenster.schnitt((*punkt, 1, 1), r)), None)
        if self.nimm_auf(n, neu, None, bei):
            self.plaene[k].weg(n)
        self.soll.pop(n, None)
        self.lege()

    # ------------------------------------------------------------ Tasten
    def wenn_es_passt(self, n, aendere):
        k = self.wo(n)
        p = self.plaene[k]
        self.eng = not p.wenn_es_passt(aendere, self.frei(k[1]), fenster.luecke[0], self.sichtbar(p), self.mindest(p))

    eng = False         # ging die letzte Taste nicht, weil ein Fenster zu klein geworden wäre?

    def schiebe(self, n, richtung):
        """Tauscht mit dem Nachbarn; ohne Nachbarn geht es an die Kante oder auf den nächsten Bildschirm. Gibt zurück, ob etwas geschah."""
        k = self.wo(n)
        p, eigen = self.plaene[k], self.soll.get(n)
        if not eigen:
            return False
        sicht = self.sichtbar(p) - {n}
        f = fenster.nachbar(eigen, {f: self.soll[f] for f in p.fenster() if f in sicht and f in self.soll}, richtung)
        if f:
            p.tausche(n, f)
        elif richtung in ("links", "rechts") and p.art == "teilen" and sicht and eigen[3] < self.frei(k[1])[3] - 2 * fenster.luecke[0] - 2:
            self.wenn_es_passt(n, lambda: p.an_kante(n, richtung == "links"))
        else:
            s = self.x.schirme()
            j = fenster.nachbar(s[k[1]], {i: r for i, r in enumerate(s) if i != k[1]}, richtung)
            if j is None:
                return False
            self.wechsle(n, j)
            return True
        self.neu()
        return True

    def ecke(self, n, platz):
        """Win+Q, W, A, S: tauscht mit dem Fenster, das in dieser Ecke liegt."""
        k = self.wo(n)
        x, y, b, h = self.frei(k[1])
        punkt = (x + 12 + fenster.luecke[0] if "links" in platz else x + b - 13 - fenster.luecke[0],
                 y + 12 + fenster.luecke[0] if "oben" in platz else y + h - 13 - fenster.luecke[0])
        f = self.unter(punkt, n)
        if f:
            self.plaene[k].tausche(n, f)
            self.neu()

    def anteil(self, n, um):
        """Gibt dem Fenster mehr oder weniger Platz, in Hundertsteln."""
        k = self.wo(n)
        p, s = self.plaene[k], self.frei(k[1])
        getan = False
        for paar, laenge in ((("rechts", "links"), s[2]), (("unten", "oben"), s[3])):
            for kante in paar:
                if p.ziehe_kante(n, kante, round(laenge * um / 100) * (1 if kante in ("rechts", "unten") else -1), s, self.sichtbar(p), self.mindest(p)):
                    getan = True
                    break
        self.neu()
        return getan

    def tue(self, aktion):
        """Tasten, die beim Ordnen etwas anderes bedeuten. None: nicht zuständig, sonst Text für die Einblendung oder leer."""
        x = self.x
        if not self.an:
            return None
        n = x.ziel()
        if aktion == "fenster-lose" and n:
            if n in self.lose:
                self.lose.discard(n)
                self.pflege()
                return "Ordnet sich wieder ein"
            if self.wo(n):
                self.lose.add(n)
                self.plaene[self.wo(n)].weg(n)
                self.vergiss(n)
                self.gib_frei(n)
                self.neu()
                x.aktiviere(n)
                return "Dieses Fenster ist frei"
            return "Es ist schon frei"
        if not n or not self.wo(n):
            return None
        self.frei_, self.eng = {}, False
        art, _, rest = aktion.partition("-")
        e = x.liste[n]
        if aktion in ("oben", "unten") and e["gross"]:
            if aktion == "unten":
                x.zustand(n, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
            return ""
        if e["gross"] and (aktion in fenster.PLAETZE or art == "tausche" or aktion in ("zwei-vier", "platz-mehr", "platz-weniger")):
            x.zustand(n, False, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
            e["gross"] = False
            self.soll.setdefault(n, self.x.rahmen(n))
        if aktion in ("links", "rechts", "oben", "unten"):
            if not self.schiebe(n, aktion) and aktion == "oben":
                x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        elif art == "tausche":
            self.schiebe(n, rest)
        elif aktion in fenster.VIERTEL:
            self.ecke(n, aktion)
        elif aktion == "zwei-vier":
            self.wenn_es_passt(n, lambda: self.plaene[self.wo(n)].drehe(n))
            self.neu()
        elif art == "platz":
            self.anteil(n, 5 if rest == "mehr" else -5)
        elif aktion in fenster.PLAETZE or aktion == "fenster-mitte":
            return "Fenster ordnen sich"
        else:
            return None
        return "Dafür ist es zu eng" if self.eng else ""
