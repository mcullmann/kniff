"""Setups in der laufenden Oberfläche: den jetzigen Stand aufnehmen und einen gemerkten wieder herstellen (QML: Setups).

Beim Herstellen zählt, was schon offen ist: Es wandert an seinen Platz, statt ein zweites Mal aufzugehen. Nur was fehlt, startet neu.
Fenster, die nicht dazugehören, landen in der Leiste. Verloren geht dabei nichts, und „Zurück“ stellt den Stand davor wieder her.
"""
import json
import os
import subprocess
import time

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import geheim, lesezeichen, setups, webseiten
from .anordnung import Teil, blaetter
from .dienste import rufe
from .fenster import PLAETZE, welcher_platz
from .zuruf import DATEIEN, DATEIENPFAD, GASTPFAD, TERMINAL

OHNE = {"kniff", "kniff-einstellungen", "kniff-rundgang", "Xephyr"}     # Hilfsfenster und der Bildschirm der KI gehören in kein Setup
FRIST = 40.             # so lange dürfen Programme zum Starten brauchen
ALLE = 0xFFFFFFFF
VORSCHLAEGE = ("Arbeit", "Privat", "Schule", "Spielen", "Lernen")


def schreibe_starter():
    try:
        setups.schreibe_starter(PLAETZE)
    except OSError as f:
        print("kniff: Setups:", f)


class Setups(QObject):
    geaendert = pyqtSignal()
    arbeitet = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.x, self.r = kern, kern.x, kern.regelung
        self.jetzt = ""             # das zuletzt hergestellte oder gemerkte Setup
        self.auftrag = None         # was gerade hergestellt wird
        self.davor = None           # Lage aller Fenster vor dem letzten Wechsel
        self.netz = ""
        self.gesichert = None
        self.tongeraet = ""
        self.uhr = QTimer(self, interval=200)
        self.uhr.timeout.connect(self.sieh_nach)
        self.sitzungsuhr = QTimer(self, singleShot=True, interval=6000)
        self.sitzungsuhr.timeout.connect(self.merke_sitzung)
        for s in (self.x.geaendert, self.x.bewegt):
            s.connect(self.bewegt)
        kern.system_.geaendert.connect(self.netz_gewechselt)

    # ------------------------------------------------------------ Für QML
    @pyqtProperty(str, notify=geaendert)
    def liste(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps([self.karte(s) for s in setups.liste()])

    def karte(self, s):
        """Was die Oberfläche von einem Setup wissen muss."""
        fenster = [{"marke": f["marke"], "name": self.name(f), "bild": self.bild(f), "text": self.inhalt(f), "wo": f["flaeche"], "ort": setups.anteile(f, PLAETZE), "schirm": f["schirm"],
                    "klein": f["zustand"] == "klein", "adressen": f.get("adressen", []), "browser": f["art"] == "programm" and self.ist_browser(f["prog"])} for f in s["fenster"]]
        flaechen = sorted({f["flaeche"] for f in s["fenster"] if f["flaeche"] >= 0})
        return {"id": s["id"], "name": s["name"], "text": setups.zaehle(s), "vorn": s["vorn"], "flaechen": flaechen, "nur": s["flaechen"], "fenster": fenster, "andere": s["andere"], "hier": s["hier"],
                "netz": s["netz"], "zeit": time.strftime("%d.%m.%Y, %H:%M", time.localtime(s["zeit"])) if s["zeit"] else "", "vorher": bool(s["vorher"] and s["vorher"]["fenster"]),
                "dazu": {k: self.beschreibe(k, v) for k, v in s["dazu"].items()}, "fest": s["id"] in (self.k.e["leiste"] or []), "jetzt": s["id"] == self.jetzt}

    @pyqtProperty(str, constant=True)
    def moeglich(self):
        return json.dumps([{"id": k, "name": n, "bild": b, "fein": f} for k, (n, b, f) in setups.DAZU.items()])

    @pyqtProperty("QVariantList", notify=geaendert)
    def vorschlaege(self):
        da = {s["name"].casefold() for s in setups.liste()}
        return [v for v in VORSCHLAEGE if v.casefold() not in da][:4]

    @pyqtProperty(bool, notify=geaendert)
    def gibtZurueck(self):
        return self.davor is not None

    @pyqtProperty(str, notify=arbeitet)
    def laeuft(self):
        return self.auftrag["s"]["name"] if self.auftrag else ""

    @pyqtProperty(str, notify=geaendert)
    def wlan(self):
        w = self.k.system_.werte
        return w["netz"] if w.get("netzart") == "wlan" else ""

    @pyqtSlot(result="QVariant")
    def offen(self):
        """Wie viel sich jetzt merken ließe: Fenster hier und insgesamt."""
        alle = [e for e in self.x.programme() if self.taugt(e)]
        weg = [e for e in alle if self.weggelegt(e)]
        alle = [e for e in alle if e not in weg]
        return {"klein": len(weg), "kleinhier": sum(self.x.hier(e) for e in weg), "hier": sum(self.x.hier(e) for e in alle), "alle": len(alle), "flaechen": len({e["flaeche"] for e in alle} - {ALLE})}

    def weggelegt(self, e):
        """Liegt in der Leiste. Verdeckte Fenster eines Stapels zählen nicht dazu."""
        return e["minimiert"] and not self.x.gruppe(e["nr"])

    def name(self, f):
        z = self.k.programme.zeile(f["prog"]) if f["prog"] in self.k.programme.alle else None
        return z["name"] if z else f["name"] or f["klasse"]

    def bild(self, f):
        return self.k.programme.zeile(f["prog"])["bild"] if f["prog"] in self.k.programme.alle else "application-x-executable"

    @staticmethod
    def inhalt(f):
        """Ein kurzer Satz, was dieses Fenster zeigt."""
        if f["art"] == "programm":
            seiten = [a.split("/")[2].removeprefix("www.") for a in f["adressen"]]
            return ", ".join(dict.fromkeys(seiten)) or ", ".join(os.path.basename(d) for d in f["dateien"]) or f["titel"]

        def wort(b):
            if b["art"] == "ordner":
                return "Start" if b["uri"].startswith("kniff:") else setups.unquote(b["uri"].rstrip("/").rpartition("/")[2]) or b["uri"]
            if b["art"] == "browser":
                return "Browser"
            if b["art"] == "konsole":
                return ", ".join(map(wort, setups.blaetter(b["baum"])))
            return b["name"] if b["art"] == "server" else b["befehl"] or os.path.basename(b["ordner"].rstrip("/")) or "Terminal"
        return ", ".join(wort(b) for r in f["reiter"] for b in setups.blaetter(r))

    def beschreibe(self, k, v):
        """Der gemerkte Wert in Worten."""
        if isinstance(v, bool):
            return "an" if v else "aus"
        if k == "skin":
            return next((s["name"] for s in self.k.skins if s["id"] == v), v)
        if k == "grund":
            return os.path.basename(v["bild"]) if v["wahl"] == "bleibt" and v["bild"] else "vom Skin"
        if k == "leiste":
            return f"{len(v['leiste'])} in der Leiste, {len(v['kacheln'])} im Startmenü"
        if k == "ton":
            return f"{v} %"
        if k == "ki":
            return "wird ausgeschaltet"
        return str(v)

    # ------------------------------------------------------------ Aufnehmen
    def taugt(self, e):
        return (self.x.normal(e) and e["art"] == "_NET_WM_WINDOW_TYPE_NORMAL" and e["klasse"] not in OHNE and e["nr"] != self.x.schublade
                and not self.x.lese(self.x.fenster(e["nr"]), "WM_TRANSIENT_FOR"))

    def frage(self, fertig):
        """Holt von „Terminal“ und „Dateien“, was in ihren Fenstern steckt; läuft eines nicht, fehlt seine Antwort."""
        aus = {}

        def da(wer, v):
            try:
                aus[wer] = json.loads(v[0]) if v else {}
            except ValueError:
                aus[wer] = {}
            if len(aus) == 2:
                fertig(aus)
        rufe(self.k.bus, TERMINAL, GASTPFAD, TERMINAL, "Stand", None, lambda v: da("terminal", v), 1500)
        rufe(self.k.bus, DATEIEN, DATEIENPFAD, DATEIEN, "Stand", None, lambda v: da("dateien", v), 1500)

    def frage_sofort(self):
        """Dasselbe ohne Umweg, für den Augenblick vor dem Abmelden."""
        from gi.repository import Gio, GLib
        aus = {}
        for wer, name, pfad in (("terminal", TERMINAL, GASTPFAD), ("dateien", DATEIEN, DATEIENPFAD)):
            try:
                aus[wer] = json.loads(self.k.bus.call_sync(name, pfad, name, "Stand", None, None, Gio.DBusCallFlags.NO_AUTO_START, 800, None).unpack()[0])
            except (GLib.Error, ValueError):
                aus[wer] = {}
        return aus

    def ist_browser(self, k):
        i = self.k.programme.alle.get(k)
        return bool(i and "WebBrowser" in (i.get_categories() or "").split(";"))

    def seiten(self):
        """Fragt die Sitzungsdateien der Browser erst, wenn ein Fenster danach verlangt, und jede nur einmal."""
        gelesen, alle = {}, {b["id"]: b for b in webseiten.browser()}

        def von(k, titel):
            b = alle.get(k)
            if not b:
                return []
            if k not in gelesen:
                orte = lesezeichen.basen(b["id"], b["befehl"], b["art"])
                p = lesezeichen.fuchsprofil(orte) if b["art"] == "fuchs" else None
                gelesen[k] = setups.fuchsfenster([p] if p else []) if b["art"] == "fuchs" else setups.chromfenster(orte)
            return setups.seiten_von(titel, gelesen[k])

        def irgendeiner(titel):
            return next((s for s in (von(k, titel) for k in alle) if s), [])
        return von, irgendeiner

    def nimm_auf(self, stand, flaechen=(), weggelegte=lambda n: True):
        """Der Stand aller Fenster auf diesen Arbeitsflächen (leer: auf allen), von unten nach oben. Was in der Leiste liegt, kommt mit, wenn weggelegte(n) es sagt."""
        x = self.x
        x.lies()
        von, irgendeiner = self.seiten()
        faecher = [f["offen"] + "/" for f in geheim.liste() if f["offen"]]
        fenster, marken, stapel = [], {}, {}
        reihe = [n for n in x.stapel if n in x.liste] + [n for n in x.reihe if n not in x.stapel]
        for n in reihe:
            e = x.liste.get(n)
            if not e or not self.taugt(e) or flaechen and e["flaeche"] not in flaechen and e["flaeche"] != ALLE or self.weggelegt(e) and not weggelegte(n):
                continue
            f = self.beschreibe_fenster(e, stand, von, irgendeiner, faecher)
            f = f and setups.pruefe_fenster(f)
            if not f:
                continue
            g = x.gruppe(n)
            if g:
                f["stapel"] = stapel.setdefault(g["id"], len(stapel) + 1)
            marken[n] = f["marke"]
            fenster.append(f)
        paare = 0
        nach_marke = {f["marke"]: f for f in fenster}
        for a, b in x.paare.items():
            if a in marken and b in marken and not nach_marke[marken[a]]["paar"]:
                paare += 1
                nach_marke[marken[a]]["paar"] = nach_marke[marken[b]]["paar"] = paare
        ordnung = {}
        if x.ordner and x.ordner.an:
            def baum(t):
                if not isinstance(t, Teil):
                    return marken.get(t)
                a, b = baum(t.a), baum(t.b)
                return {"quer": bool(t.quer), "anteil": t.anteil, "a": a, "b": b} if a and b else a or b
            ordnung = {f"{f}/{s}": b for (f, s), p in x.ordner.plaene.items() if p.wurzel is not None and (b := baum(p.wurzel))}
        return {"fenster": fenster, "flaechen": list(flaechen), "vorn": x.flaeche, "ordnung": ordnung, "zeit": int(time.time())}, marken

    def beschreibe_fenster(self, e, stand, von, irgendeiner, faecher):
        x, n, p = self.x, e["nr"], self.k.programme
        k = p.zu_fenster(e)
        rahmen = x.rahmen(n)
        zustand = "klein" if self.weggelegt(e) else "voll" if e["voll"] else "gross" if e["gross"] else ""
        if e["gross"] and n in x.vorher:
            rahmen = x.vorher[n]
        s = x.schirm_von(rahmen)
        fx, fy, fb, fh = frei = x.frei(s)
        lage = welcher_platz(rahmen, frei, 12) or ("ganz" if x.fuellt(n) else [(rahmen[0] - fx) / fb, (rahmen[1] - fy) / fh, rahmen[2] / fb, rahmen[3] / fh])
        aus = {"prog": k if k in p.alle else "", "name": p.zeile(k)["name"] if k in p.alle else e["klasse"], "klasse": e["klasse"], "titel": e["titel"][:380],
               "flaeche": setups.UEBERALL if e["flaeche"] == ALLE else e["flaeche"], "schirm": s, "lage": lage, "zustand": zustand}
        innen = stand["dateien"].get(str(n))
        if innen:
            return {**aus, "art": "dateien", "reiter": setups.verschmelze(innen, stand["terminal"], irgendeiner), "aktuell": innen.get("aktuell", 0)}
        innen = stand["terminal"].get(str(n))
        if innen:
            return {**aus, "art": "terminal", **innen}
        aufruf = setups.lies_aufruf(e["pid"])
        aus |= {"art": "programm", "dateien": [], "adressen": [], "aufruf": []}
        if self.ist_browser(k):
            aus["adressen"] = von(k, e["titel"])
        elif fern := setups.fernaufruf(aufruf, e["titel"]):
            aus["aufruf"] = fern
        else:
            # Was in einem Geheimfach liegt, soll auch dem Namen nach nirgends sonst stehen.
            aus["dateien"] = [d for d in setups.dokumente(e["titel"], aufruf) if not d.startswith(tuple(faecher))] if faecher else setups.dokumente(e["titel"], aufruf)
            if k not in p.alle and aufruf and setups.harmlos(aufruf[1:]):       # steht in keinem Startmenü
                aus["aufruf"] = aufruf
        if any(d in e["titel"] for d in map(os.path.basename, faecher and self.dateien_im_fach(aufruf, faecher))):
            aus["titel"] = ""
        return aus

    @staticmethod
    def dateien_im_fach(aufruf, faecher):
        return [a for a in aufruf[1:] if a.removeprefix("file://").startswith(tuple(faecher))]

    def kennzeichne(self, marken):
        """Fenster tragen ihre Marke. So erkennt sie ein Setup wieder, solange sie offen sind."""
        for n, marke in marken.items():
            alt = self.marken_von(n)
            w = self.x.fenster(n)
            w.change_property(self.x.a("_KNIFF_SETUP"), self.x.a("UTF8_STRING"), 8, " ".join([marke, *alt][:20]).encode())
        self.x.d.flush()

    def marken_von(self, n):
        w = self.x.fenster(n)
        rolle = self.x.text(w, "WM_WINDOW_ROLE")
        return self.x.text(w, "_KNIFF_SETUP").split() + ([rolle.removeprefix(setups.ROLLE)] if rolle.startswith(setups.ROLLE) else [])

    # ------------------------------------------------------------ Merken
    @pyqtSlot(str, bool, bool)
    def merke(self, name, nur_hier=False, weggelegte=False):
        """Der jetzige Stand unter einem neuen Namen. Was in der Leiste liegt, gehört meist zu etwas anderem und kommt nur auf Wunsch mit."""
        flaechen = [self.x.flaeche] if nur_hier else []

        def da(stand):
            inhalt, marken = self.nimm_auf(stand, flaechen, lambda _n: weggelegte)
            try:
                s = setups.merke(name, inhalt)
            except (ValueError, OSError) as f:
                self.k.selbstmeldung("Setup", f.strerror if isinstance(f, OSError) else str(f))
                return
            self.kennzeichne(marken)
            self.jetzt = s["id"]
            self.neu()
            self.k.einblendung.emit("haken", -1, f"„{s['name']}“ gemerkt")
        self.frage(da)

    @pyqtSlot(str)
    def uebernimm(self, id):
        """Das Setup soll künftig so aussehen wie jetzt; der alte Stand bleibt für „Vorigen Stand zurückholen“."""
        s = setups.finde(id)
        if not s:
            return

        def da(stand):
            flaechen = [self.x.flaeche] if s["hier"] and s["flaechen"] else s["flaechen"]
            klein = {f["marke"] for f in s["fenster"] if f["zustand"] == "klein"}
            inhalt, marken = self.nimm_auf(stand, flaechen, lambda n: not klein.isdisjoint(self.marken_von(n)))
            if not setups.uebernimm(id, inhalt):
                self.k.selbstmeldung(f"Setup „{s['name']}“", "Gerade ist nichts offen, was sich merken lässt. Es bleibt, wie es ist.")
                return
            self.kennzeichne(marken)
            self.jetzt = id
            for k in s["dazu"]:
                self.setzeDazu(id, k, True)
            self.neu()
            self.k.einblendung.emit("haken", -1, f"„{s['name']}“ ist auf dem neuen Stand")
        self.frage(da)

    def neu(self):
        schreibe_starter()
        self.geaendert.emit()
        self.r.werteGeaendert.emit()

    @pyqtSlot(str)
    def alterStand(self, id):
        if setups.alter_stand(id):
            self.neu()

    @pyqtSlot(str, str)
    def benenne(self, id, name):
        try:
            setups.benenne(id, name)
        except ValueError:
            pass
        self.neu()

    @pyqtSlot(str)
    def entferne(self, id):
        setups.entferne(id)
        for wo in ("leiste", "kacheln"):
            self.k._hefte(wo, id, False)
        if self.r("setup.anmelden") == id:
            self.r.zuruecksetzen("setup.anmelden")
        self.neu()
        self.k.lies_fenster()

    @pyqtSlot(str, str)
    def ohneFenster(self, id, marke):
        """Nimmt ein einzelnes Fenster aus einem Setup; das letzte bleibt."""
        s = setups.finde(id)
        if s and len(s["fenster"]) > 1:
            setups.uebernimm(id, {k: s[k] for k in ("flaechen", "vorn", "ordnung", "zeit")} | {"fenster": [f for f in s["fenster"] if f["marke"] != marke]})
            self.neu()

    @pyqtSlot(str, str, str)
    def setzeSeiten(self, id, marke, text):
        """Die Webseiten eines Browserfensters, mit Leerzeichen oder Komma getrennt."""
        s = setups.finde(id)
        if s:
            seiten = [t if "://" in t else "https://" + t for t in text.replace(",", " ").split()]
            setups.aendere(id, fenster=[{**f, "adressen": seiten} if f["marke"] == marke else f for f in s["fenster"]])
            self.neu()

    @pyqtSlot(str, str, "QVariant")
    def setze(self, id, was, wert):
        if was in ("andere", "hier", "netz"):
            setups.aendere(id, **{was: wert})
            self.neu()

    @pyqtSlot(str, bool)
    def hefteAn(self, id, an):
        """In die Leiste oder heraus. Ein eben erst gemerktes Setup kennt die Programmliste vielleicht noch nicht."""
        if an and id not in self.k.programme.alle:
            self.k.programme.lies()
        self.k.hefteAn(id, an)
        self.geaendert.emit()

    # ------------------------------------------------------------ Was noch dazugehört
    def wert(self, k):
        """Wie es gerade ist, in der Form, in der ein Setup es sich merkt; None, wenn es hier nichts zu merken gibt."""
        e, w = self.k.e, self.k.system_.werte
        if k == "skin":
            return e["skin"]
        if k == "grund":
            return {"wahl": self.k.skin_["werte"]["hintergrund"], "bild": e["eigenesBild"]}
        if k == "leiste":
            return {"leiste": list(e["leiste"]), "kacheln": list(e["kacheln"])}
        if k == "ton":
            return w["ton"] if w["ton"] >= 0 else None
        if k == "tongeraet":
            try:
                return subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, timeout=2, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout.strip() or None
            except (OSError, subprocess.TimeoutExpired):
                return None
        if k == "anordnung":
            return self.anordnung() or None
        if k == "spiel":
            return self.k.spiel.an
        if k == "ki":
            return "aus"
        return self.r({"still": "meldung.still", "nacht": "nacht.an", "namen": "flaeche.namen", "ordnen": "fenster.ordnen"}[k])

    def anordnung(self):
        """Der Name der gemerkten Anordnung, die gerade gilt."""
        a = self.k.anzeige
        from . import schirme
        jetzt = schirme.kern([s for s in a.schirme_ if s["da"]])
        return next((n for n, v in a.merk.get("namen", {}).items() if v["lage"] == jetzt), "")

    @pyqtSlot(str, str, bool)
    def setzeDazu(self, id, k, an):
        """Nimmt eine Einstellung so auf, wie sie jetzt ist, oder lässt sie wieder weg."""
        s = setups.finde(id)
        if not s or k not in setups.DAZU:
            return
        dazu = {a: b for a, b in s["dazu"].items() if a != k}
        if an:
            v = self.wert(k)
            if v is None:
                self.k.selbstmeldung("Setup", "Speichere zuerst unter Einstellungen, Bildschirme eine Anordnung mit Namen." if k == "anordnung" else "Das lässt sich auf diesem Rechner nicht merken.")
                self.geaendert.emit()
                return
            dazu[k] = v
        setups.aendere(id, dazu=dazu)
        self.geaendert.emit()

    def stelle_ein(self, dazu):
        """Schaltet um, was ein Setup außer den Fenstern mitbringt. Gibt zurück, wie es vorher war."""
        alt = {}
        for k, v in dazu.items():
            if k == "ki":           # nur abschalten; mehr Rechte gibt der KI immer der Mensch selbst, auch bei „Zurück“
                if self.r("ki.stufe") != "aus":
                    self.k.ki.setzeStufe("aus")
                continue
            jetzt = self.wert(k)
            if jetzt == v:
                continue
            if jetzt is not None:
                alt[k] = jetzt
            if k == "skin":
                self.k.skinSetzen(v)
            elif k == "grund":
                if v["wahl"] != "bleibt" or v["bild"] and os.path.exists(v["bild"]):
                    if v["wahl"] == "bleibt":
                        self.k.e["eigenesBild"] = v["bild"]
                    self.k.anpassen("hintergrund", v["wahl"])
            elif k == "leiste":
                # Angeheftete Setups bleiben: Sonst fehlte der Knopf zurück zum anderen.
                self.k.e["leiste"] = v["leiste"] + [p for p in jetzt["leiste"] if p.startswith(setups.VORNE) and p not in v["leiste"]]
                self.k.e["kacheln"] = list(v["kacheln"])
                self.k.speichern.start()
                self.k.lies_fenster()
                self.k.kachelnGeaendert.emit()
            elif k == "ton":
                self.k.system_.ton(v)
            elif k == "tongeraet":
                self.k.befehle.los(["pactl", "set-default-sink", v])
            elif k == "anordnung":
                self.k.anzeige.nimmAnordnung(v)
            elif k == "spiel":
                self.k.spiel.setze(v)
            else:
                self.r.setze({"still": "meldung.still", "nacht": "nacht.an", "namen": "flaeche.namen", "ordnen": "fenster.ordnen"}[k], v)
        return alt

    # ------------------------------------------------------------ Herstellen
    @pyqtSlot(str)
    def stelleHer(self, id):
        s = setups.finde(id)
        if not s:
            self.k.selbstmeldung("Setup", "Dieses Setup gibt es nicht mehr.")
            return
        self.k.klappe_zu()
        self.uhr.stop()
        self.auftrag = {"s": s, "offen": None}
        self.arbeitet.emit()
        self.k.einblendung.emit("stapel", -1, s["name"])
        self.frage(lambda stand: self.auftrag and self.auftrag["s"] is s and self.beginne(s, stand))

    def beginne(self, s, stand):
        x = self.x
        x.lies()
        lage = {n: (x.rahmen(n), e["gross"], e["voll"], e["minimiert"], e["flaeche"]) for n, e in x.liste.items() if x.normal(e)}
        davor = {"lage": lage, "stapel": list(x.stapel), "flaeche": x.flaeche, "aktiv": x.aktiv, "jetzt": self.jetzt, "name": s["name"]}
        davor["dazu"] = self.stelle_ein(s["dazu"])
        self.davor = davor
        um = x.flaeche - s["flaechen"][0] if s["hier"] and len(s["flaechen"]) == 1 else 0
        flaechen = {f + um for f in s["flaechen"]}
        for f in s["fenster"]:
            if f["flaeche"] != setups.UEBERALL:
                f["flaeche"] = min(max(0, f["flaeche"] + um), x.flaechen - 1)
        vorn = min(s["vorn"] + um, x.flaechen - 1)
        da = self.erkenne(s["fenster"], stand)
        dazu = set(da.values())
        for e in x.programme():
            n = e["nr"]
            if n in dazu or not self.taugt(e) or e["flaeche"] == ALLE or flaechen and e["flaeche"] not in flaechen or e["minimiert"]:
                continue
            if s["andere"] == "zu":
                x.schliesse(n)
            elif s["andere"] == "klein":
                x.minimiere(n)
        self.auftrag = {"s": s, "da": da, "offen": [f for f in s["fenster"] if f["marke"] not in da], "vorher": set(x.liste), "bis": time.monotonic() + FRIST, "fertig": 0., "vorn": vorn, "fehlt": [], "seit": {}, "zuletzt": time.monotonic(), "steht": False, "gezeigt": False}
        x.gehe(vorn)
        for f in s["fenster"]:
            if f["marke"] in da:
                self.lege(da[f["marke"]], f)
        for i, f in enumerate(self.auftrag["offen"]):       # nacheinander, damit gleiche Programme ihre Fenster in dieser Reihenfolge öffnen
            QTimer.singleShot(i * 180, lambda f=f, a=self.auftrag: self.auftrag is a and self.starte(f))
        self.uhr.start()

    def erkenne(self, fenster, stand):
        """Welches offene Fenster gehört zu welchem Eintrag? Erst nach der Marke, dann nach dem Inhalt. Gibt {Marke: Fenster} zurück."""
        x, aus, frei = self.x, {}, {}
        for e in x.programme():
            if self.taugt(e):
                frei[e["nr"]] = e
        for n in list(frei):
            for m in self.marken_von(n):
                if any(f["marke"] == m for f in fenster) and m not in aus:
                    aus[m] = n
                    frei.pop(n)
                    break
        programm = {n: self.k.programme.zu_fenster(e) for n, e in frei.items()}

        def nimm(f, passt):
            n = next((n for n, e in frei.items() if passt(n, e)), None) if f["marke"] not in aus else None
            if n:
                aus[f["marke"]] = n
                frei.pop(n)
        for f in fenster:
            if f["art"] != "programm":
                def passt(n, _e, f=f):
                    innen = stand[f["art"]].get(str(n))
                    if not innen:
                        return False
                    reiter = setups.verschmelze(innen, stand["terminal"], lambda _t: []) if f["art"] == "dateien" else innen["reiter"]
                    jetzt = setups.pruefe_fenster({**f, "reiter": reiter})
                    return bool(jetzt) and setups.abdruck(jetzt) == setups.abdruck(f)
                nimm(f, passt)
        gleich = lambda n, e, f: programm[n] == f["prog"] or not f["prog"] and e["klasse"] == f["klasse"]      # noqa: E731
        for f in [f for f in fenster if f["art"] == "programm"]:
            nimm(f, lambda n, e, f=f: gleich(n, e, f) and e["titel"] == f["titel"])
        for f in [f for f in fenster if f["art"] == "programm" and not f["adressen"] and not f["aufruf"]]:
            if f["dateien"]:
                nimm(f, lambda n, e, f=f: gleich(n, e, f) and any(setups.steht_im_titel(os.path.basename(d), e["titel"]) for d in f["dateien"]))
            else:
                nimm(f, lambda n, e, f=f: gleich(n, e, f))
        return aus

    def starte(self, f):
        p = self.k.programme
        marke, id = f["marke"], self.auftrag["s"]["id"]
        gut = True
        if f["art"] == "terminal":
            self.k.starte_kniff("terminal", "--setup", id, marke)
        elif f["art"] == "dateien":
            self.k.starte_kniff("dateien", "--setup", id, marke)
        elif f["adressen"] and (b := next((b for b in webseiten.browser() if b["id"] == f["prog"]), None)):
            gut = self.rufe_auf(setups.browseraufruf(b["befehl"], b["art"], f["adressen"]))
        elif f["aufruf"]:
            gut = self.rufe_auf(f["aufruf"]) or p.starte(f["prog"])
        elif self.ist_browser(f["prog"]) and (b := next((b for b in webseiten.browser() if b["id"] == f["prog"]), None)):
            gut = self.rufe_auf([*b["befehl"], "--new-window"])
        else:
            gut = p.starte(f["prog"], [d for d in f["dateien"] if os.path.exists(d)])
        if not gut:
            self.auftrag["offen"] = [o for o in self.auftrag["offen"] if o is not f]
            self.auftrag["fehlt"].append(f)

    @staticmethod
    def rufe_auf(argumente):
        try:
            subprocess.Popen(argumente, cwd=os.path.expanduser("~"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True
        except OSError as f:
            print("kniff:", f)
            return False

    def sieh_nach(self):
        """Neue Fenster ihren Einträgen zuordnen, bis alle da sind."""
        a = self.auftrag
        if not a or a["offen"] is None:
            self.uhr.stop()
            return
        x, jetzt = self.x, time.monotonic()
        for n, e in list(x.liste.items()):
            if n in a["vorher"] or n in a["da"].values() or not self.taugt(e):
                continue
            marken = self.marken_von(n)
            f = next((f for f in a["offen"] if f["marke"] in marken), None)
            if not f and not marken:
                k = self.k.programme.zu_fenster(e)
                passend = [f for f in a["offen"] if f["art"] == "programm" and (f["prog"] == k or f["klasse"].casefold() == e["klasse"].casefold())]
                f = next((f for f in passend if f["titel"] == e["titel"] or any(setups.steht_im_titel(os.path.basename(d), e["titel"]) for d in f["dateien"])), None)
                # Kommen mehrere in Frage, zählt der Titel. Den tragen manche Programme erst nach, darauf wartet Kniff einen Augenblick.
                if not f and passend and (len(passend) == 1 or jetzt - a["seit"].setdefault(n, jetzt) > 3):
                    f = passend[0]
            if f:
                a["da"][f["marke"]] = n
                a["offen"].remove(f)
                a["zuletzt"], a["steht"] = jetzt, False
                self.lege(n, f)
        if a["offen"] and not a["steht"] and jetzt - a["zuletzt"] > 3:     # ein Programm lässt sich Zeit: Alles andere ist trotzdem schon fertig
            self.stelle_auf(a)
        if not a["offen"] or jetzt > a["bis"]:
            if not a["fertig"]:
                a["fertig"] = jetzt + .7
            elif jetzt > a["fertig"]:
                self.uhr.stop()
                self.schliesse_ab(a)

    def rechteck(self, f):
        """Die gemerkte Lage auf dem Bildschirm, wie er jetzt ist. Fehlt der zweite, kommt alles auf den ersten."""
        x = self.x
        schirm = f["schirm"] if f["schirm"] < len(x.schirme()) else 0
        frei = x.frei(schirm)
        if isinstance(f["lage"], str):
            from .fenster import platz_in
            return platz_in(f["lage"], frei) if f["lage"] in PLAETZE else frei if f["lage"] == "ganz" else None
        ax, ay, ab, ah = f["lage"]
        fx, fy, fb, fh = frei
        b, h = min(round(ab * fb), fb), min(round(ah * fh), fh)
        # Ein kleinerer Bildschirm als damals: Die Titelleiste bleibt immer zu greifen.
        return max(fx - b // 2, min(fx + round(ax * fb), fx + fb - 80)), max(fy, min(fy + round(ay * fh), fy + fh - 60)), b, h

    def lege(self, n, f, noch=2):
        """Arbeitsfläche, Lage und Zustand. Manche Programme rücken sich nach dem Öffnen selbst zurecht, deshalb sieht Kniff noch zweimal nach."""
        x = self.x
        e = x.liste.get(n)
        if not e:
            return
        if noch == 2:
            self.kennzeichne({n: f["marke"]})
            x.trenne(n)
            if x.gruppe(n):
                x.nimm_heraus(n, still=True)
        ziel = ALLE if f["flaeche"] == setups.UEBERALL else f["flaeche"]
        if e["flaeche"] != ziel:
            if ziel == ALLE:
                x.melde(x.fenster(n), "_NET_WM_DESKTOP", [ALLE, 2])
            else:
                x.bringe(n, ziel)
        geordnet = x.ordner and x.ordner.an and x.ordner.darf(e)
        r = self.rechteck(f)
        if r and not geordnet:
            ist = x.rahmen(n)
            if (e["gross"] or e["voll"]) != (f["zustand"] in ("gross", "voll")) or f["zustand"] not in ("gross", "voll") and any(abs(a - b) > 8 for a, b in zip(ist, r)) or noch == 2 and x.schirm_von(ist) != x.schirm_von(r):
                x.setze(n, r)
        if f["zustand"] == "gross" and not e["gross"]:
            x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        elif f["zustand"] == "voll" and not e["voll"]:
            x.zustand(n, True, "FULLSCREEN")
        if f["zustand"] == "klein":
            if not e["minimiert"]:
                x.minimiere(n)
        elif e["minimiert"]:
            x.hole(n)
        if noch:
            QTimer.singleShot(500 if noch == 2 else 1300, lambda a=self.auftrag: a and (self.auftrag is a or a.get("zu")) and self.lege(n, f, noch - 1))

    def stelle_auf(self, a):
        """Stapel, Paare, Reihenfolge und das aktive Fenster. Nach vorn holt es nur einmal: Wer schon arbeitet, während ein Nachzügler startet, behält sein Fenster."""
        a["steht"] = True
        x, s, da = self.x, a["s"], a["da"]
        fenster = [f for f in s["fenster"] if f["marke"] in da and da[f["marke"]] in x.liste]
        if x.ordner and x.ordner.an:
            self.ordne(s, {f["marke"]: da[f["marke"]] for f in fenster}, a["vorn"] - s["vorn"])
        for nr in {f["stapel"] for f in fenster} - {0}:
            teile = [da[f["marke"]] for f in fenster if f["stapel"] == nr]
            for n in teile[1:]:
                x.staple(teile[0], n)
        for nr in {f["paar"] for f in fenster} - {0}:
            zwei = [da[f["marke"]] for f in fenster if f["paar"] == nr]
            if len(zwei) == 2:
                x.verbinde(*zwei)
        if a["gezeigt"]:
            return
        a["gezeigt"] = True
        sichtbar = [da[f["marke"]] for f in fenster if f["zustand"] != "klein"]
        for n in sichtbar:
            x.hebe(n)
        x.gehe(a["vorn"])
        oben = next((n for n in reversed(sichtbar) if x.liste[n]["flaeche"] in (a["vorn"], ALLE)), 0)
        if oben:
            QTimer.singleShot(60, lambda: x.aktiviere(oben))

    def schliesse_ab(self, a):
        """Alle Fenster sind da, oder die Frist ist um."""
        if not a["steht"]:
            self.stelle_auf(a)
        s = a["s"]
        a["zu"] = True
        self.auftrag = None
        if s["id"] != setups.LETZTE:
            self.jetzt = s["id"]
        self.arbeitet.emit()
        self.geaendert.emit()
        fehlt = list(dict.fromkeys(self.name(f) for f in a["offen"] + a["fehlt"]))
        weg = [os.path.basename(d) for f in s["fenster"] for d in f.get("dateien", []) if not os.path.exists(d)]
        if fehlt or weg:
            text = (f"Nicht aufgegangen: {', '.join(fehlt)}. " if fehlt else "") + (f"Nicht gefunden: {', '.join(weg)}. " if weg else "") + "Alles andere liegt an seinem Platz."
        else:
            text = "Alles liegt an seinem Platz."
        if s["id"] != setups.LETZTE or fehlt or weg:
            self.k.selbstmeldung(f"Setup „{s['name']}“" if s["id"] != setups.LETZTE else "Weiter wie letztes Mal", text, "Zurück", self.zurueck, kurz=not fehlt)

    def ordne(self, s, da, um):
        """Selbstordnende Fenster bekommen dieselbe Aufteilung wie damals; was sonst noch offen ist, kommt daneben."""
        o = self.x.ordner

        def baum(k):
            if isinstance(k, str):
                return da.get(k)
            a, b = baum(k["a"]), baum(k["b"])
            return Teil(k["quer"], k["anteil"], a, b) if a and b else a or b
        for wo, k in s["ordnung"].items():
            f, schirm = map(int, wo.split("/"))
            p = o.plaene.get((f + um, schirm))
            neu = baum(k)
            if not p or neu is None:
                continue
            soll, ist = blaetter(neu), p.fenster()
            if set(soll) <= set(ist):
                for n in ist:
                    if n not in soll:
                        neu = Teil(True, .5, neu, n)
                p.wurzel = neu
        o.soll.clear()
        o.neu()

    # ------------------------------------------------------------ Zurück
    @pyqtSlot()
    def zurueck(self):
        """Der Stand vor dem letzten Wechsel. Was dabei neu aufging, bleibt offen und liegt in der Leiste."""
        d, x = self.davor, self.x
        if not d:
            return
        self.uhr.stop()
        self.auftrag = self.davor = None
        self.arbeitet.emit()
        x.lies()
        self.stelle_ein(d["dazu"])
        for e in x.programme():
            n = e["nr"]
            if n not in d["lage"]:
                if self.taugt(e) and not e["minimiert"]:
                    x.minimiere(n)
                continue
            r, gross, voll, klein, flaeche = d["lage"][n]
            if e["flaeche"] != flaeche:
                x.melde(x.fenster(n), "_NET_WM_DESKTOP", [flaeche, 2])
            if klein:
                if not e["minimiert"]:
                    x.minimiere(n)
                continue
            if e["minimiert"]:
                x.hole(n)
            if not (x.ordner and x.ordner.an and x.ordner.darf(e)):
                x.setze(n, r)
            if gross or voll:
                x.zustand(n, True, *(["FULLSCREEN"] if voll else ["MAXIMIZED_VERT", "MAXIMIZED_HORZ"]))
        for n in d["stapel"]:
            if n in x.liste and n in d["lage"] and not d["lage"][n][3]:
                x.hebe(n)
        x.gehe(d["flaeche"])
        if d["aktiv"] in x.liste:
            QTimer.singleShot(80, lambda: x.aktiviere(d["aktiv"]))
        self.jetzt = d["jetzt"]
        self.geaendert.emit()
        self.k.einblendung.emit("widerruf", -1, "Alles wie vorher")

    # ------------------------------------------------------------ Von selbst: Anmelden, WLAN, letzte Sitzung
    def angemeldet(self):
        """Nach dem Anmelden: nichts, ein bestimmtes Setup oder dort weiter, wo die Sitzung zuletzt stand."""
        was = self.r("setup.anmelden")
        if was == "weiter" and setups.letzte():
            self.stelleHer(setups.LETZTE)
        elif was not in ("", "weiter"):
            self.stelleHer(was)
        self.angefangen = True

    angefangen = False          # vorher wäre die gemerkte Sitzung gleich wieder leer

    def bewegt(self):
        if self.angefangen and not self.auftrag and self.r("setup.anmelden") == "weiter" and not self.sitzungsuhr.isActive():
            self.sitzungsuhr.start()

    def merke_sitzung(self):
        if self.auftrag or not any(self.taugt(e) for e in self.x.programme()):      # Beim Ausschalten verschwinden alle Fenster; das soll nichts überschreiben.
            return
        self.frage(lambda stand: self.schreibe_sitzung(self.nimm_auf(stand)[0]))

    def schreibe_sitzung(self, inhalt):
        stand = [{k: v for k, v in f.items() if k not in ("marke", "titel")} for f in inhalt["fenster"]], inhalt["vorn"]
        if stand == self.gesichert:
            return
        self.gesichert = stand
        try:
            setups.merke_sitzung(inhalt)
        except OSError as f:
            print("kniff: Sitzung:", f)

    def vor_dem_ende(self):
        """Abmelden oder Ausschalten in der Oberfläche: der genaue letzte Stand, auch wenn nichts mehr offen ist."""
        self.sitzungsuhr.stop()
        if self.r("setup.anmelden") == "weiter" and self.angefangen and not self.auftrag:
            self.schreibe_sitzung(self.nimm_auf(self.frage_sofort())[0])
            self.angefangen = False

    def netz_gewechselt(self):
        """In einem bekannten WLAN bietet Kniff das passende Setup an. Es stellt nichts ungefragt um."""
        neu = self.wlan
        if neu == self.netz:
            return
        self.netz = neu
        self.geaendert.emit()
        s = next((s for s in setups.liste() if neu and s["netz"] == neu and s["id"] != self.jetzt), None)
        if s:
            self.k.selbstmeldung(f"Du bist im WLAN „{neu}“", f"Möchtest du das Setup „{s['name']}“ öffnen?", "Öffnen", lambda: self.stelleHer(s["id"]), ueberall=False)

    # ------------------------------------------------------------ Aktionen
    def tue(self, a):
        if a == "setup-zurueck":
            self.zurueck()
        elif a.startswith("setup-merke:"):
            self.merke(a.partition(":")[2])
        elif a.startswith("setup:"):
            self.stelleHer(a[6:])
        else:
            return False
        return True

    @staticmethod
    def kennt(a):
        return a == "setup-zurueck" or a.startswith("setup-merke:") and a[12:].strip() != "" or a.startswith("setup:") and setups.finde(a[6:]) is not None
