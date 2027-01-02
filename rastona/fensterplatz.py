"""Jedes Programm öffnet sich dort wieder, wo zuletzt eines seiner Fenster zuging.

Openbox vergibt den Platz neuer Fenster nur nach freier Fläche und merkt sich nichts. Rastona merkt sich je Programm und Fensterart Lage, Größe
und Platz (~/.cache/rastona/fensterplaetze.json) und legt ein neues Fenster gleich nach dem Öffnen dorthin, immer in die freie Fläche neben
Leisten und angedockten Widgets. Eine Liste von Programmen gibt es nicht. In Ruhe bleiben Fenster, deren Ort sich aus etwas anderem ergibt:
Dialoge, herausgezogene Reiter, was immer vorn liegt, Vollbild, Setups, Fensterregeln, selbstordnende Fenster, Schublade.
"""
import json
import re
import time

from PyQt6.QtCore import QObject, QTimer
from Xlib import Xutil, error
from Xlib.protocol import rq

from . import design, regeln, setups
from .fenster import PLAETZE, platz_in, schnitt, welcher_platz

NORMAL = "_NET_WM_WINDOW_TYPE_NORMAL"
EINRICHTEN = 2.5        # Sekunden nach dem Öffnen
HOECHSTENS = 300        # so viele Plätze; der am längsten nicht benutzte fällt weg
NUMMER = re.compile(r"([0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|#?\d+)$")      # manche Programme zählen ihre Fenster in der Rolle durch


def kennung(klasse, instanz="", rolle="", fest=False):
    """Unter diesem Namen merkt sich Rastona den Platz: Programm und Fensterart. „fest“ sind Fenster, deren Größe sich nicht ändern lässt."""
    rolle = "" if rolle.startswith(setups.ROLLE) or rolle == setups.OHNE_ORT else NUMMER.sub("", rolle)
    teile = [klasse, "" if instanz.casefold() == klasse.casefold() else instanz, rolle, "fest" if fest else ""]
    return "/".join(teile).rstrip("/")[:300]


def pruefe(daten):
    """Nur brauchbare Einträge: {Kennung: {"r": [x, y, Breite, Höhe], "platz": Name oder "", "eigen": Größe dem Programm überlassen}}"""
    aus = {}
    for k, v in daten.items() if isinstance(daten, dict) else ():
        r = v.get("r") if isinstance(v, dict) else None
        if (k and len(k) <= 300 and isinstance(r, list) and len(r) == 4 and all(type(z) is int and abs(z) < 100000 for z in r) and r[2] > 0 and r[3] > 0
                and isinstance(v.get("platz"), str) and (v["platz"] in ("", "gross") or v["platz"] in PLAETZE)):
            aus[k] = {"r": r, "platz": v["platz"], "eigen": v.get("eigen") is True}
    return dict(list(aus.items())[-HOECHSTENS:])


def einpassen(r, frei):
    """Rückt ein Rechteck ganz in die freie Fläche; was größer ist als sie, wird kleiner."""
    x, y, b, h = frei
    b, h = min(r[2], b), min(r[3], h)
    return max(x, min(r[0], x + frei[2] - b)), max(y, min(r[1], y + frei[3] - h)), b, h


def mittig(r, b, h):
    """Ein Rechteck dieser Größe mit derselben Mitte."""
    return r[0] + (r[2] - b) // 2, r[1] + (r[3] - h) // 2, b, h


def gleich(a, b, ort=8, groesse=8):
    return abs(a[0] - b[0]) <= ort and abs(a[1] - b[1]) <= ort and abs(a[2] - b[2]) <= groesse and abs(a[3] - b[3]) <= groesse


def letzter(name):
    """Wo ein eigenes Fenster zuletzt zuging (Rahmen), oder None. So öffnet es sich gleich dort, statt erst in der Mitte zu erscheinen."""
    if design.WAHL.get("fenster.wo", "zuletzt") != "zuletzt":
        return None
    try:
        p = pruefe(json.loads((design.ordner() / "fensterplaetze.json").read_text("utf-8"))).get(name)
    except (OSError, ValueError, RecursionError):
        return None
    return p["r"] if p and not p["eigen"] else None


class Offen:
    """Was Rastona über ein offenes Fenster weiß."""
    def __init__(self, k, fest=False):
        self.k, self.fest = k, fest
        self.platz = None           # zuletzt gesehen
        self.anfang = []            # Lagen, die nicht der Mensch gewählt hat
        self.ziel, self.noch = None, 2
        self.eingeholt = False
        self.bis = time.monotonic() + EINRICHTEN        # so lange kann sich ein Programm noch selbst zurechtschieben


class Fensterplatz(QObject):
    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.x = kern, kern.x
        self.datei = design.ordner() / "fensterplaetze.json"
        try:
            self.plaetze = pruefe(json.loads(self.datei.read_text("utf-8")))
        except (OSError, ValueError, RecursionError):
            self.plaetze = {}
        self.druck, self.fallen_gelassen = None, 0.
        self.offen = {}         # Fensternummer -> Offen, None: geht Rastona nichts an
        for n, e in self.x.liste.items():
            if e["klasse"]:
                o = self.offen[n] = self.lerne_kennen(n, e)
                if o:
                    o.platz = self.platz(n)
        self.uhr = QTimer(self, singleShot=True, interval=150)      # erst wenn die Fenster ruhig liegen
        self.uhr.timeout.connect(self.sieh_nach)
        self.x.bewegt.connect(self.uhr.start)
        self.x.geaendert.connect(self.geaendert)
        self.x.wache.connect(self.bedient)

    # ---- Fenster erkennen
    def rolle(self, n):
        return self.x.text(self.x.fenster(n), "WM_WINDOW_ROLE")

    def hinweise(self, n):
        try:
            return self.x.fenster(n).get_wm_normal_hints()
        except (error.XError, rq.BadDataError, ValueError):
            return None

    def lerne_kennen(self, n, e):
        """Ein Fenster, dessen Platz zählt, sonst None."""
        rolle = self.rolle(n)
        if (e["art"] != NORMAL or not self.x.normal(e) or e["schwebt"] or rolle == "pop-up" or self.x.lese(self.x.fenster(n), "WM_TRANSIENT_FOR") is not None):
            return None
        h = self.hinweise(n)
        fest = bool(h and h.flags & Xutil.PMinSize and h.flags & Xutil.PMaxSize and h.min_width and (h.min_width, h.min_height) == (h.max_width, h.max_height))
        return Offen(kennung(e["klasse"], e["instanz"], rolle, fest), fest)

    def liegt_frei(self, n):
        """Liegt das Fenster für sich, also nicht in Stapel, Band, Schublade oder Selbstordnung? Sonst sagt seine Lage nichts über das nächste."""
        x = self.x
        return n != x.schublade and not x.gruppe(n) and not x.band and not (x.ordner and x.ordner.wo(n))

    def fuellt_schirm(self, r):
        """So groß wie der ganze Bildschirm, etwa ein Spiel oder ein Film."""
        s = self.x.schirme()[self.x.schirm_von(r)]
        return r[2] >= s[2] and r[3] >= s[3]

    def frei(self, schirm, n):
        """Die freie Fläche. Der Schatten, den manche Programme selbst um ihr Fenster zeichnen, darf darüber hinausragen."""
        x, y, b, h = self.x.frei(schirm)
        s = self.x.lese(self.x.fenster(n), "_GTK_FRAME_EXTENTS")
        l, r, o, u = (int(v) for v in s[:4]) if s is not None and len(s) >= 4 else (0, 0, 0, 0)
        return x - l, y - o, b + l + r, h + o + u

    # ---- Merken
    def platz(self, n):
        x, e = self.x, self.x.liste[n]
        if e["voll"] or e["minimiert"] or e.get("gerollt") or not self.liegt_frei(n):
            return None
        r = x.rahmen(n)
        gross = e["gross"] or x.fuellt(n)
        if r[2] <= 0 or r[3] <= 0 or not gross and self.fuellt_schirm(r):
            return None
        return {"r": [int(v) for v in r], "platz": "gross" if gross else welcher_platz(r, x.frei(x.schirm_von(r)), 16) or ""}

    def bedient(self, was):
        """Maus oder Win-Taste: Was sich ab jetzt bewegt, bewegt der Mensch."""
        if was in ("maus-unten", "maus-oben"):
            p = self.x.wurzel.query_pointer()
            if was == "maus-unten":
                self.druck = p.root_x, p.root_y
            elif self.druck and abs(p.root_x - self.druck[0]) + abs(p.root_y - self.druck[1]) > 60:
                self.fallen_gelassen = time.monotonic()
        if was in ("maus-unten", "win-unten"):
            for o in self.offen.values():
                if o:
                    o.bis = 0

    def sieh_nach(self):
        jetzt = time.monotonic()
        for n, o in self.offen.items():
            if not o or n not in self.x.liste or not (p := self.platz(n)):
                continue
            o.platz = p
            if jetzt <= o.bis and not p["platz"] and not o.eingeholt:
                # Manche Programme brauchen mehr Platz, als ihnen zugedacht war. Ihre Knöpfe dürfen trotzdem nicht aus dem Bild ragen.
                frei = self.frei(self.x.schirm_von(p["r"]), n)
                ziel = einpassen(p["r"], frei)
                if ziel[:2] != tuple(p["r"][:2]) and not self.x.wurzel.query_pointer().mask & 0x1F00:
                    o.eingeholt = True
                    o.anfang.append(ziel)
                    with self.x.gleiter.einzug():
                        self.x.setze(n, ziel)
                    continue
            if jetzt > o.bis or any(gleich(p["r"], a) for a in o.anfang):
                continue
            # Das Programm hat sein Fenster nach dem Öffnen selbst zurechtgeschoben. Rastona legt es wieder hin, höchstens zweimal.
            o.anfang.append(p["r"])
            if o.ziel and o.noch and not gleich(p["r"], o.ziel, groesse=40) and not self.x.wurzel.query_pointer().mask & 0x1F00:
                o.noch -= 1
                with self.x.gleiter.einzug():
                    self.x.setze(n, o.ziel)
                self.uhr.start()

    def geaendert(self):
        x = self.x
        for n in [n for n in self.offen if n not in x.liste]:
            o = self.offen.pop(n)
            if o and o.platz:
                self.merke(o)
        for n, e in list(x.liste.items()):
            if n not in self.offen and e["klasse"]:     # manche Programme nennen sich erst nach dem Öffnen
                o = self.offen[n] = self.lerne_kennen(n, e)
                if o:
                    with x.gleiter.einzug():
                        self.lege(n, e, o)
                    self.uhr.start()

    def merke(self, o):
        """Ein Fenster ist zu. Hat es niemand bewegt, zählt nur sein Ort, und auch der nur, solange es nichts Besseres gibt: Sonst
        verdürbe ein kleines Anmeldefenster dem Hauptfenster den Platz."""
        unberuehrt = not o.platz["platz"] and any(gleich(o.platz["r"], a) for a in o.anfang)
        if unberuehrt and o.k in self.plaetze:
            return
        self.plaetze.pop(o.k, None)
        self.plaetze[o.k] = {**o.platz, "eigen": unberuehrt or o.fest}
        while len(self.plaetze) > HOECHSTENS:
            del self.plaetze[next(iter(self.plaetze))]
        try:
            design.schreibe(self.datei, json.dumps(self.plaetze, ensure_ascii=False))
        except OSError:
            pass

    # ---- Hinlegen
    def hat_ort(self, n, e):
        """Bestimmt schon jemand anderes, wo dieses Fenster liegt?"""
        x = self.x
        rolle = self.rolle(n)
        if rolle.startswith(setups.ROLLE) or getattr(self.k, "setups", None) and self.k.setups.auftrag:
            return True
        if e["voll"] or e["minimiert"] or not x.hier(e) or not self.liegt_frei(n) or x.haengt_an_maus(n) or time.monotonic() - self.fallen_gelassen < 1.5 or x.ordner and x.ordner.an and x.ordner.darf(e):
            return True
        if any((r["lage"] or r["schirm"]) and regeln.passt(r, e["klasse"], e["titel"]) for r in self.k.werk.regeln_):
            return True
        if rolle == setups.OHNE_ORT:    # „Dateien“ nennt immer einen Ort, auch wenn es nur die Mitte ist
            return False
        # „Terminal“ nennt einen Ort nur, wenn ein Reiter zu einem Fenster wird.
        # Nennt ein weiteres Fenster eines offenen Programms seinen Ort, hat das einen Grund, etwa ein herausgezogener Reiter.
        # Beim ersten ist es nur die Lage, die das Programm selbst sich gemerkt hat.
        h = self.hinweise(n)
        return bool(h and h.flags & (Xutil.USPosition | Xutil.PPosition)) and (e["klasse"].startswith(("rastona-terminal", "rastona-server-")) or any(m != n and f["klasse"] == e["klasse"] and x.normal(f) for m, f in x.liste.items()))

    def lege(self, n, e, o):
        x = self.x
        ist = x.rahmen(n)
        if not e["gross"]:
            o.anfang.append(ist)
        if self.hat_ort(n, e) or ist[2] <= 0 or self.fuellt_schirm(ist) and not e["gross"]:
            return
        p = self.plaetze.get(o.k) if design.WAHL.get("fenster.wo", "zuletzt") == "zuletzt" else None
        if p:
            schirm = x.schirm_von(p["r"])
            frei = self.frei(schirm, n)
            if p["platz"] == "gross":
                ziel = x.frei(schirm)
            elif p["platz"] and not o.fest:
                ziel = platz_in(p["platz"], x.frei(schirm))
            else:
                ziel = einpassen(mittig(p["r"], ist[2], ist[3]) if p["eigen"] or o.fest else p["r"], frei)
            if p["eigen"] and e["gross"]:       # das Programm will es ganz groß, und niemand hat etwas anderes gewählt
                return
            if not self.belegt(n, ziel):
                if p["platz"] == "gross":
                    if x.schirm_von(ist) != schirm:
                        x.setze(n, einpassen(mittig(frei, ist[2], ist[3]), frei))
                    if not e["gross"] or x.schirm_von(ist) != schirm:
                        x.mache_gross(n)
                    return
                if p["platz"]:
                    x.merke(n)      # Win+Pfeil nach unten gibt ihm die gewöhnliche Größe zurück
                o.ziel = ziel
                o.anfang.append(ziel)
                x.setze(n, ziel)
                return
        if e["gross"]:
            return
        # Von Leisten und Widgets an der Grenze zweier Bildschirme weiß Openbox nichts und legt Fenster darunter.
        ziel = einpassen(ist, self.frei(x.schirm_von(ist), n))
        if o.fest:
            ziel = *ziel[:2], ist[2], ist[3]
        if ziel != tuple(ist):
            o.anfang.append(ziel)
            x.setze(n, ziel)

    def belegt(self, n, ziel):
        """Liegt genau dort schon ein Fenster desselben Programms? Das neue würde es verdecken."""
        x, klasse = self.x, self.x.liste[n]["klasse"]
        for m, e in x.liste.items():
            if m != n and e["klasse"] == klasse and x.normal(e) and x.hier(e) and not e["minimiert"]:
                r = x.rahmen(m)
                if schnitt(r, ziel) > .8 * max(r[2] * r[3], ziel[2] * ziel[3]):
                    return True
        return False
