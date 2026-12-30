"""Terminal und Dateien öffnen sich dort wieder, wo zuletzt eines ihrer Fenster zuging.

Openbox vergibt den Platz neuer Fenster nur nach freier Fläche und merkt sich nichts. Rastona merkt sich je Fensterklasse Lage, Größe und
Platz (~/.cache/rastona/fensterplaetze.json) und legt ein neues Fenster gleich nach dem Öffnen dorthin, immer in die freie Fläche neben Leisten
und angedockten Widgets. Liegt dort schon eines ihrer Fenster, bleibt es bei der Wahl von Openbox. Einen vorgegebenen Ort lässt Rastona in Ruhe:
aus einem Fenster gezogene Reiter, Setups, Fensterregeln, selbstordnende Fenster, Schublade.
"""
import json

from PyQt6.QtCore import QObject, QTimer
from Xlib import Xutil, error

from . import design, setups
from .fenster import PLAETZE, platz_in, schnitt, welcher_platz

NORMAL = "_NET_WM_WINDOW_TYPE_NORMAL"


def gehoert_dazu(klasse):
    return klasse in ("rastona-terminal", "rastona-dateien") or klasse.startswith("rastona-server-")


def pruefe(daten):
    """Nur brauchbare Einträge: {Klasse: {"r": [x, y, Breite, Höhe], "platz": Name oder ""}}"""
    aus = {}
    for k, v in daten.items() if isinstance(daten, dict) else ():
        r = v.get("r") if isinstance(v, dict) else None
        if (gehoert_dazu(k) and isinstance(r, list) and len(r) == 4 and all(type(z) is int and abs(z) < 100000 for z in r) and r[2] > 50 and r[3] > 30
                and isinstance(v.get("platz"), str) and (v["platz"] in ("", "gross") or v["platz"] in PLAETZE)):
            aus[k] = {"r": r, "platz": v["platz"]}
    return aus


def einpassen(r, frei):
    """Rückt ein Rechteck ganz in die freie Fläche; was größer ist als sie, wird kleiner."""
    x, y, b, h = frei
    b, h = min(r[2], b), min(r[3], h)
    return max(x, min(r[0], x + frei[2] - b)), max(y, min(r[1], y + frei[3] - h)), b, h


class Fensterplatz(QObject):
    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.x = kern, kern.x
        self.datei = design.ordner() / "fensterplaetze.json"
        try:
            self.plaetze = pruefe(json.loads(self.datei.read_text("utf-8")))
        except (OSError, ValueError, RecursionError):
            self.plaetze = {}
        self.offen = {}         # Fenster -> (Klasse, letzter Platz oder None)
        for n, e in self.x.liste.items():
            if self.zaehlt(e):
                self.offen[n] = e["klasse"], self.platz(n)
        self.uhr = QTimer(self, singleShot=True, interval=150)      # erst wenn ein Fenster ruhig liegt
        self.uhr.timeout.connect(self.sieh_nach)
        self.x.bewegt.connect(self.uhr.start)
        self.x.geaendert.connect(self.geaendert)

    @staticmethod
    def zaehlt(e):
        return gehoert_dazu(e["klasse"]) and e["art"] == NORMAL

    def frei_beweglich(self, n):
        """Liegt das Fenster für sich, also nicht in Stapel, Band, Schublade oder Selbstordnung? Sonst sagt seine Lage nichts über das nächste."""
        x = self.x
        return n != x.schublade and not x.gruppe(n) and not x.band and not (x.ordner and x.ordner.wo(n))

    def platz(self, n):
        x, e = self.x, self.x.liste[n]
        if e["voll"] or e["minimiert"] or not self.frei_beweglich(n):
            return None
        r = x.rahmen(n)
        if r[2] <= 50 or r[3] <= 30:
            return None
        return {"r": list(r), "platz": "gross" if e["gross"] or x.fuellt(n) else welcher_platz(r, x.frei(x.schirm_von(r)), 16) or ""}

    def sieh_nach(self):
        for n, (klasse, alt) in self.offen.items():
            if n in self.x.liste:
                self.offen[n] = klasse, self.platz(n) or alt

    def geaendert(self):
        x = self.x
        for n in [n for n in self.offen if n not in x.liste]:
            klasse, p = self.offen.pop(n)
            if p:
                self.plaetze[klasse] = p
                try:
                    design.schreibe(self.datei, json.dumps(self.plaetze))
                except OSError:
                    pass
        for n, e in x.liste.items():
            if n not in self.offen and self.zaehlt(e):
                self.offen[n] = e["klasse"], None
                self.lege(n, e)
                self.uhr.start()

    def hat_ort(self, n, e):
        """Bestimmt schon jemand anderes, wo dieses Fenster liegt?"""
        x = self.x
        w = x.fenster(n)
        rolle = x.text(w, "WM_WINDOW_ROLE")
        if rolle.startswith(setups.ROLLE) or not self.frei_beweglich(n) or x.haengt_an_maus(n) or e["gross"] or e["voll"]:
            return True
        if self.k.werk.hat_platz(e) or x.ordner and x.ordner.an and x.ordner.darf(e):
            return True
        if rolle == setups.OHNE_ORT:    # „Dateien“ nennt immer einen Ort, auch wenn es nur die Mitte ist
            return False
        try:
            h = w.get_wm_normal_hints()
        except error.XError:        # schon wieder zu
            return True
        return bool(h and h.flags & (Xutil.USPosition | Xutil.PPosition))

    def lege(self, n, e):
        x, p = self.x, self.plaetze.get(e["klasse"])
        if design.WAHL.get("fenster.wo") == "maus":     # ausdrücklich so gewählt
            p = None
        if self.hat_ort(n, e):
            return
        ist = x.rahmen(n)
        if p:
            schirm = x.schirm_von(p["r"])
            frei = x.frei(schirm)
            ziel = frei if p["platz"] == "gross" else platz_in(p["platz"], frei) if p["platz"] else einpassen(p["r"], frei)
            if not self.belegt(n, ziel):
                if p["platz"] == "gross":
                    if x.schirm_von(ist) != schirm:
                        b, h = min(ist[2], frei[2]), min(ist[3], frei[3])
                        x.setze(n, (frei[0] + (frei[2] - b) // 2, frei[1] + (frei[3] - h) // 2, b, h))
                    x.mache_gross(n)
                    return
                if p["platz"]:
                    x.merke(n)      # Win+Pfeil nach unten gibt ihm die gewöhnliche Größe zurück
                x.setze(n, ziel)
                return
        # Von Leisten und Widgets an der Grenze zweier Bildschirme weiß Openbox nichts und legt Fenster darunter.
        ziel = einpassen(ist, x.frei(x.schirm_von(ist)))
        if ziel != tuple(ist):
            x.setze(n, ziel)

    def belegt(self, n, ziel):
        """Liegt genau dort schon eines dieser Fenster? Das neue würde es verdecken."""
        x = self.x
        for m in self.offen:
            e = x.liste.get(m)
            if m != n and e and x.hier(e) and not e["minimiert"]:
                r = x.rahmen(m)
                if schnitt(r, ziel) > .8 * max(r[2] * r[3], ziel[2] * ziel[3]):
                    return True
        return False
