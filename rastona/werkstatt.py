"""Für Experten: eigene Tasten, Fensterregeln, Bildschirmecken, Automatik, Sichern und Übertragen. Als „Werk“ in QML."""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage

from . import design, einstellungen, leuchttasten, programme, regeln, schirme, skins, tasten
from .fenster import platz_in

UMGEBUNG = """# Umgebungsvariablen für Programme, die in Rastona starten. Eine je Zeile: NAME=Wert
# Gilt nach der nächsten Anmeldung. Zeilen mit # zählen nicht.
#
# MOZ_USE_XINPUT2=1
# EDITOR=nano
# PATH=$HOME/bin:$PATH
"""


def lies_umgebung(text, bisher=None):
    """NAME=Wert je Zeile, mit $NAME, ${NAME} und ~ wie in der Shell. Was die Anmeldung selbst setzt oder zum Aussperren taugt, bleibt außen vor."""
    bisher = os.environ if bisher is None else bisher
    aus = {}

    def loese(w):
        w = re.sub(r"(^|(?<=:))~(?=/|:|$)", lambda _: bisher.get("HOME", "~"), w)
        return re.sub(r"\$(?:(\w+)|\{(\w+)\})", lambda m: aus.get(m[1] or m[2], bisher.get(m[1] or m[2], "")), w)
    for z in text.splitlines():
        m = re.fullmatch(r"\s*(?:export\s+)?([A-Za-z_]\w*)=(.*?)\s*", z)
        if m and m[1] not in ("DISPLAY", "XAUTHORITY", "HOME", "USER", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "DCONF_PROFILE", "PYTHONPATH", "PYTHONHOME", "LD_PRELOAD"):
            w = m[2]
            in_strichen = len(w) > 1 and w[0] == w[-1] and w[0] in "\"'"
            w = w[1:-1] if w[:1] == "'" and in_strichen else loese(w[1:-1] if in_strichen else w)
            if m[1] in ("PATH", "XDG_DATA_DIRS"):       # ohne die bisherigen Ordner fände die Sitzung ihre eigenen Programme nicht
                teile = [t for t in w.split(":") if t]
                w = ":".join(dict.fromkeys(teile + [t for t in bisher.get(m[1], "").split(":") if t]))
            aus[m[1]] = w
    return aus


def umgebungsdatei():
    return einstellungen.ordner() / "umgebung.conf"


def aussenecke(alle, x, y, spiel=1):
    """In welcher Ecke der ganzen Fläche steht die Maus? Innere Ecken zwischen zwei Bildschirmen zählen nicht."""
    def drin(px, py):
        return any(sx <= px < sx + b and sy <= py < sy + h for sx, sy, b, h in alle)
    for sx, sy, b, h in alle:
        for name, ex, ey, dx, dy in (("obenlinks", sx, sy, -1, -1), ("obenrechts", sx + b - 1, sy, 1, -1),
                                     ("untenlinks", sx, sy + h - 1, -1, 1), ("untenrechts", sx + b - 1, sy + h - 1, 1, 1)):
            if abs(x - ex) <= spiel and abs(y - ey) <= spiel and not drin(ex + dx, ey) and not drin(ex, ey + dy):
                return name
    return ""


def dazwischen(von, bis, punkt):
    """Lag eine Uhrzeit (Minuten) in der Spanne nach „von“ bis einschließlich „bis“? Auch über Mitternacht."""
    return 0 < (punkt - von) % 1440 <= (bis - von) % 1440


class Werkstatt(QObject):
    tastenGeaendert = pyqtSignal()
    fangGeaendert = pyqtSignal()
    regelnGeaendert = pyqtSignal()
    automatikGeaendert = pyqtSignal()
    geaendertGeaendert = pyqtSignal()
    profileGeaendert = pyqtSignal()
    fremdGeaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.x, self.r = kern, kern.x, kern.regelung
        self.versuch = 0
        self.nochmal = QTimer(self, singleShot=True)
        self.nochmal.timeout.connect(lambda: self.melde_tasten(self.versuch))
        self.diktierweise = self.r("diktat.taste")
        self.fang_ = {}
        self.x.gefangen.connect(self.gefangen)
        self.gesehen = set(self.x.liste)
        self.x.geaendert.connect(self.neue_fenster)
        self.eckuhr = QTimer(self, interval=60)
        self.eckuhr.timeout.connect(self.ecke)
        self.in_ecke, self.seit = "", 0.0
        self.zeituhr = QTimer(self, interval=20000)
        self.zeituhr.timeout.connect(self.uhrzeit)
        self.zuletzt = schirme.jetzt_in_minuten()
        self.schirmzahl = None
        kern.anzeige.geaendert.connect(self.schirme_gezaehlt)
        self.wachgehalten = False
        self.fremd_ = None          # geladene Datei, die noch auf eine Antwort wartet
        self.r.werteGeaendert.connect(self.geaendertGeaendert)
        self.r.werteGeaendert.connect(self.funktion_geaendert)
        self.lies()

    def lies(self):
        self.fehlt = {"diktieren", "diktat", "sprachsteuerung", "zuhoeren", "sprache"} if self.r.ohne_diktat else set()     # Aktionen, deren Funktion aus ist
        self.ganzer_plan = tasten.plan(self.k.e["tasten"])        # auch ihre Tasten bleiben gemerkt
        self.plan = {k: a for k, a in self.ganzer_plan.items() if a not in self.fehlt}
        self.regeln_ = regeln.gueltige(self.k.e["regeln"], regeln.regel)
        self.automatik_ = regeln.gueltige(self.k.e["automatik"], regeln.automatik)
        (self.zeituhr.start if any(a["wann"] in ("uhrzeit", "sonnenaufgang", "sonnenuntergang") for a in self.automatik_) else self.zeituhr.stop)()

    def funktion_geaendert(self):
        """Wurde eine Funktion ein- oder ausgeschaltet, kommen oder gehen auch ihre Tasten."""
        if self.r.ohne_diktat != bool(self.fehlt):
            self.lies()
            self.melde_tasten()
            self.tastenGeaendert.emit()
        elif self.r("diktat.taste") != self.diktierweise:
            self.diktierweise = self.r("diktat.taste")
            self.tastenGeaendert.emit()

    def wirksam(self):
        """Die Belegung ohne die Tasten der KI, wenn sie ganz ausgeblendet ist."""
        return {k: a for k, a in self.plan.items() if a not in ("ki", "ki-start", "ki-frage", "ki-einfach", "ki-bild", "ki-aus")} if self.k.ki.weg() else self.plan

    def neu_lesen(self):
        self.lies()
        self.melde_tasten()
        self.richte_ecken()
        for s in (self.tastenGeaendert, self.regelnGeaendert, self.automatikGeaendert):
            s.emit()

    def melde_tasten(self, versuch=0):
        """Belegt die Tasten. Hat sie schon ein anderes Programm, versucht Rastona es noch einige Male und sagt es dann."""
        if versuch:
            self.x.angemeldet = None
        vergeben = self.x.anmelden(self.wirksam())
        eigene = [k for k in vergeben if k in self.k.e["tasten"]]
        if not vergeben:
            return
        print("rastona: schon vergeben:", ", ".join(vergeben), flush=True)
        if versuch < 3:
            self.versuch = versuch + 1
            self.nochmal.start(4000 * self.versuch)
        elif eigene:
            self.k.selbstmeldung("Taste schon vergeben", "Ein anderes Programm benutzt " + ", ".join(" + ".join(tasten.zeige(k)) for k in eigene) + ".")
        else:
            self.k.selbstmeldung("Einige Tasten wirken gerade nicht", "Ein anderes Programm benutzt schon: " + ", ".join(" + ".join(tasten.zeige(k)) for k in vergeben[:4]) + (" und weitere." if len(vergeben) > 4 else "."))

    def start(self):
        """Wenn die Oberfläche steht."""
        self.melde_tasten()
        self.richte_ecken()

    # ------------------------------------------------------------ Aktionen
    def tue(self, a):
        """Führt eine Aktion aus, die es ohne Werkstatt nicht gäbe."""
        x, k = self.x, self.k
        art, _, rest = a.partition("-")
        if a.startswith("befehl:"):
            self.befehl(a[7:])
        elif a.startswith("start:"):
            k.starte(a[6:])
        elif art == "flaeche" and rest.isdigit():
            neu = int(rest) - 1
            if neu < x.flaechen:
                x.gehe(neu)
                k.zeige_flaeche(neu)
        elif art == "bringe" and rest.isdigit():
            n = x.ziel()
            if n and int(rest) <= x.flaechen:
                x.bringe(n, int(rest) - 1)
                k.einblendung.emit("flaeche", -1, f"Fenster liegt auf Fläche {rest}")
        elif art == "fenster":
            n = x.ziel()
            if n:
                self.fenster(n, rest)
        elif a == "fensterfoto":
            n = x.ziel()
            roh = x.bild(n) if n else None
            if roh:
                b, h, daten = roh
                k.speichere_foto(QImage(daten, b, h, b * 4, QImage.Format.Format_RGB32).copy())
        elif a == "farbe":
            k.fotografiere("farbe")
        elif a == "mikrofon":
            def da(_c, aus, _f):
                k.einblendung.emit("mikrofon", -1, "Mikrofon aus" if "yes" in aus or "ja" in aus else "Mikrofon an")
            k.befehle.los(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"], lambda *_: k.befehle.los(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"], da))
        elif a == "nachtlicht":
            self.r.setze("nacht.an", not self.r("nacht.an"))
        elif a == "nicht-stoeren":
            self.r.setze("meldung.still", not self.r("meldung.still"))
            k.einblendung.emit("glocke", -1, "Meldungen sind still" if self.r("meldung.still") else "Meldungen sind an")
        elif a == "schlafen":
            k.strom("schlaf")
        elif a == "wach":
            self.wachgehalten = not self.wachgehalten
            if self.wachgehalten:
                self.r.hemmer[-1] = "Rastona"
            else:
                self.r.hemmer.pop(-1, None)
            self.r.energie()
            k.einblendung.emit("sonne", -1, "Bleibt wach" if self.wachgehalten else "Darf schlafen")
        else:
            return False
        return True

    def fenster(self, n, was):
        x, f = self.x, self.x.liste[n]
        stand = {x.name(a) for a in x.lese(x.fenster(n), "_NET_WM_STATE") or []}
        if was == "zu":
            x.schliesse(n)
        elif was == "klein":
            x.minimiere(n)
        elif was == "vollbild":
            x.zustand(n, not f["voll"], "FULLSCREEN")
        elif was == "vorn":
            an = "_NET_WM_STATE_ABOVE" not in stand
            x.zustand(n, an, "ABOVE")
            self.k.einblendung.emit("fenster", -1, "Bleibt immer vorn" if an else "Wieder wie die anderen")
        elif was == "ueberall":
            jetzt = (x.lese(x.fenster(n), "_NET_WM_DESKTOP") or [0])[0]
            ueberall = jetzt == 0xFFFFFFFF
            x.melde(x.fenster(n), "_NET_WM_DESKTOP", [x.flaeche if ueberall else 0xFFFFFFFF, 2])
            self.k.einblendung.emit("fenster", -1, "Nur noch hier" if ueberall else "Auf allen Flächen")
        elif was == "lose":
            self.k.einblendung.emit("fenster", -1, "Erst Ordnen einschalten")
        elif was == "rollen":
            x.zustand(n, "_NET_WM_STATE_SHADED" not in stand, "SHADED")
        elif was == "rahmen":
            x.melde(x.fenster(n), "_NET_WM_STATE", [2, x.a("_OB_WM_STATE_UNDECORATED"), 0, 2])
        elif was == "mitte":
            x.merke(n)
            self.lege(n, "mitte", None)
        elif was == "schirm":
            alle = x.schirme()
            if len(alle) > 1:
                r, i = x.rahmen(n), x.schirm_von(x.rahmen(n))
                a, b = x.frei(i), x.frei((i + 1) % len(alle))
                br, h = min(r[2], b[2]), min(r[3], b[3])
                gross = f["gross"]
                x.setze(n, (min(b[0] + max(0, r[0] - a[0]), b[0] + b[2] - br), min(b[1] + max(0, r[1] - a[1]), b[1] + b[3] - h), br, h))
                if gross:
                    x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
        elif was == "abschiessen":
            x.fenster(n).kill_client()
            x.d.flush()

    def befehl(self, zeile, **mehr):
        try:
            subprocess.Popen(["sh", "-c", zeile], stdin=subprocess.DEVNULL, start_new_session=True, cwd=Path.home(), env={**os.environ, **mehr})
        except OSError as e:
            self.k.selbstmeldung("Befehl startet nicht", str(e))

    @pyqtProperty("QVariant", notify=tastenGeaendert)
    def aktionen(self):
        """Zur Auswahl: [[Aktion, Text], …]"""
        return [["", "Nichts"]] + [[k, f"{g}: {n}" if g != n else n] for g, l in tasten.AKTIONEN for k, n in l if k not in self.fehlt]

    @pyqtProperty("QVariant", constant=True)
    def programmwahl(self):
        return [["", "Auswählen …"]] + [[p["id"], p["name"]] for p in self.k.programme.liste()]

    @pyqtSlot(str, result=str)
    def aktionsname(self, a):
        if a.startswith("befehl:"):
            return "Befehl: " + a[7:]
        if a.startswith("start:"):
            return ("Öffnet " + self.k.programme.zeile(a[6:])["name"]) if a[6:] in self.k.programme.alle else "Programm fehlt: " + a[6:]
        return tasten.NAMEN.get(a, "Nichts")

    # ------------------------------------------------------------ Tasten
    @pyqtProperty("QVariant", notify=tastenGeaendert)
    def tasten(self):
        """Aktion -> Tasten, wie sie in Tipps und Hilfen stehen."""
        aus = tasten.tipptasten(self.wirksam()) | self.k.gesten.tipps()
        if "diktieren" in aus:      # Halten und Antippen erklären sich verschieden
            aus["diktat:" + self.r("diktat.taste")] = aus["diktieren"]
        if leuchttasten.finde():
            aus["lichttastatur"] = ["Win"]
        return aus

    @pyqtProperty(int, notify=tastenGeaendert)
    def eigeneTasten(self):
        return len(self.k.e["tasten"])

    @pyqtProperty("QVariant", notify=tastenGeaendert)
    def tastenliste(self):
        """[{gruppe, zeilen: [{aktion, name, tasten: [{kombi, zeigt}], anders}]}]"""
        je, je_vor = {}, {}
        for p, d in ((self.plan, je), (tasten.VORGABE, je_vor)):
            for k, a in p.items():
                d.setdefault(a, []).append(k)
        gruppen = [(g, [z for z in l if z[0] not in self.fehlt]) for g, l in tasten.AKTIONEN]
        eigene = [(a, self.aktionsname(a)) for a in je if a not in tasten.NAMEN]
        if eigene:
            gruppen.insert(0, ("Deine eigenen", eigene))
        return [{"gruppe": g, "zeilen": [{"aktion": a, "name": n, "anders": sorted(je.get(a, [])) != sorted(je_vor.get(a, [])),
                                          "tasten": [{"kombi": k, "zeigt": tasten.zeige(k)} for k in je.get(a, [])]} for a, n in l]} for g, l in gruppen]

    @pyqtProperty("QVariant", notify=fangGeaendert)
    def fang(self):
        """Läuft gerade eine Belegung? {aktion, alt, kombi, zeigt, hinweis, frage}"""
        return self.fang_

    @pyqtSlot(str, str)
    def fange(self, aktion, alt=""):
        self.fang_ = {"aktion": aktion, "alt": alt, "kombi": "", "zeigt": [], "hinweis": "", "frage": False}
        self.fangGeaendert.emit()
        self.x.fange(True)

    @pyqtSlot()
    def fangeNicht(self):
        self.x.fange(False)
        self.fang_ = {}
        self.fangGeaendert.emit()

    def gefangen(self, kombi):
        if not self.fang_:
            return
        if not kombi:
            self.fangeNicht()
            return
        f = {**self.fang_, "kombi": kombi, "zeigt": tasten.zeige(kombi)}
        try:
            f["kombi"] = tasten.pruefe_kombi(kombi)
        except ValueError as e:
            f["hinweis"], f["kombi"] = str(e), ""
        belegt = self.plan.get(f["kombi"])
        if belegt == f["aktion"] and f["kombi"] == f["alt"]:
            self.fangeNicht()
            return
        self.fang_ = f
        if f["kombi"] and belegt:
            f["frage"], f["hinweis"] = True, f"Macht bisher: {self.aktionsname(belegt)}. Ersetzen?"
        elif f["kombi"]:
            self.belege()
            return
        self.fangGeaendert.emit()

    @pyqtSlot()
    def belege(self):
        """Übernimmt die gefangene Kombination."""
        f, self.fang_ = self.fang_, {}
        if f.get("kombi"):
            neu = {k: a for k, a in self.ganzer_plan.items() if k != f["alt"]}
            neu[f["kombi"]] = f["aktion"]
            self.setze_plan(neu)
        self.fangGeaendert.emit()

    @pyqtSlot(str)
    def loese(self, kombi):
        self.setze_plan({k: a for k, a in self.ganzer_plan.items() if k != kombi})

    @pyqtSlot(str)
    def tastenZurueck(self, aktion):
        """Stellt die Vorgabe für eine Aktion wieder her, ohne Aktion für alle."""
        if aktion:
            vor = {k: a for k, a in tasten.VORGABE.items() if a == aktion}
            self.setze_plan({**{k: a for k, a in self.ganzer_plan.items() if a != aktion}, **vor})
        else:
            self.setze_plan(dict(tasten.VORGABE))

    def setze_plan(self, neu):
        self.k.e["tasten"] = tasten.abweichung(neu)
        self.k.speichern.start()
        self.lies()
        self.melde_tasten()
        self.tastenGeaendert.emit()

    # ------------------------------------------------------------ Fensterregeln
    @pyqtProperty("QVariant", notify=regelnGeaendert)
    def regeln(self):
        return self.regeln_

    @pyqtProperty("QVariant", constant=True)
    def regelwahl(self):
        return {"lage": [[k, n] for k, n in regeln.LAGEN.items()], "ebene": [[k, n] for k, n in regeln.EBENEN.items()],
                "schirm": [[0, "Wie immer"], [1, "Hauptbildschirm"], [2, "Zweiter Bildschirm"], [3, "Dritter Bildschirm"]]}

    @pyqtSlot(result="QVariant")
    def offeneProgramme(self):
        """Fenster, für die es noch keine Regel gibt: [[Klasse, Name], …]"""
        da = {r["klasse"] for r in self.regeln_ if not r["titel"]}
        aus = {}
        for f in self.x.programme():
            if f["klasse"] and f["klasse"] not in da and not f["klasse"].startswith("rastona"):
                p = self.k.programme.zu_fenster(f)
                aus.setdefault(f["klasse"], self.k.programme.zeile(p)["name"] if p in self.k.programme.alle else f["klasse"])
        return [["", "Programm wählen …"]] + sorted(([k, n if n == k else f"{n} ({k})"] for k, n in aus.items()), key=lambda z: z[1].casefold()) + [["*", "Ein anderes: selbst eintippen"]]

    def merke_regeln(self):
        self.k.e["regeln"] = self.regeln_
        self.k.speichern.start()
        design.waehle(skins.bedienung(self.k.e, self.k.skins), self.regeln_)
        self.k.auftragen.start()
        self.regelnGeaendert.emit()

    @pyqtSlot(str)
    def neueRegel(self, klasse):
        if klasse:
            self.regeln_ = self.regeln_ + [{**regeln.VORGABE, "klasse": klasse}]
            self.merke_regeln()

    @pyqtSlot(int, str, "QVariant")
    def setzeRegel(self, i, feld, wert):
        if 0 <= i < len(self.regeln_):
            neu = regeln.regel({**self.regeln_[i], feld: wert})
            if neu:
                self.regeln_ = [neu if j == i else r for j, r in enumerate(self.regeln_)]
                self.merke_regeln()

    @pyqtSlot(int)
    def wegRegel(self, i):
        self.regeln_ = [r for j, r in enumerate(self.regeln_) if j != i]
        self.merke_regeln()

    def hat_platz(self, f):
        """Bestimmt eine Regel, wo dieses Fenster liegt? Dann ordnet es sich nicht selbst ein."""
        r = next((r for r in self.regeln_ if (r["schirm"] or r["lage"]) and regeln.passt(r, f["klasse"], f["titel"])), None)
        return bool(r and r["lage"])

    def neue_fenster(self):
        """Lage und Bildschirm neuer Fenster; den Rest erledigt Openbox beim Öffnen."""
        neu = set(self.x.liste) - self.gesehen
        self.gesehen = set(self.x.liste)
        for n in neu if self.regeln_ else ():
            f = self.x.liste[n]
            for r in self.regeln_:
                if (r["schirm"] or r["lage"] not in ("", "gross", "voll")) and regeln.passt(r, f["klasse"], f["titel"]):
                    QTimer.singleShot(120, lambda n=n, r=r: n in self.x.liste and self.lege(n, r["lage"], r["schirm"]))
                    break

    def lege(self, n, lage, schirm):
        x = self.x
        r = x.rahmen(n)
        alle = [s[1:] for s in self.k.schirmwechsel.lage]
        ziel = x.schirm_von(alle[schirm - 1] if schirm and schirm <= len(alle) else r)
        if not lage and x.ordner.wo(n):
            if ziel != x.ordner.wo(n)[1]:
                x.ordner.wechsle(n, ziel)
            return
        frei = x.frei(ziel)
        if lage in ("", "mitte", "gross", "voll"):
            b, h = min(r[2], frei[2]), min(r[3], frei[3])
            x.setze(n, (frei[0] + (frei[2] - b) // 2, frei[1] + (frei[3] - h) // 2, b, h))
            if lage == "gross":
                x.zustand(n, True, "MAXIMIZED_VERT", "MAXIMIZED_HORZ")
            elif lage == "voll":
                x.zustand(n, True, "FULLSCREEN")
        else:
            x.merke(n)
            x.setze(n, platz_in(lage, frei))

    # ------------------------------------------------------------ Bildschirmecken
    def richte_ecken(self):
        self.ecken = {e: self.r("ecke." + e) for e in ("obenlinks", "obenrechts", "untenlinks", "untenrechts")}
        (self.eckuhr.start if any(self.ecken.values()) else self.eckuhr.stop)()

    def ecke(self):
        p = self.x.wurzel.query_pointer()
        e = aussenecke(self.x.schirme(), p.root_x, p.root_y)
        if e != self.in_ecke:
            self.in_ecke, self.seit = e, time.monotonic()
        a = self.ecken.get(e)
        if a and self.seit and time.monotonic() - self.seit >= self.r("ecke.warten") / 1000 and not p.mask & 0x1F00:
            self.seit = 0       # erst wieder, wenn die Maus die Ecke verlassen hat
            if not self.x.vollbild() and not self.k.gesperrt:
                self.k.tue(a)

    # ------------------------------------------------------------ Automatik
    @pyqtProperty("QVariant", notify=automatikGeaendert)
    def automatik(self):
        return self.automatik_

    @pyqtProperty("QVariant", constant=True)
    def ereignisse(self):
        return [[k, n] for k, n in regeln.EREIGNISSE.items()]

    def merke_automatik(self):
        self.k.e["automatik"] = self.automatik_
        self.k.speichern.start()
        self.lies()
        self.automatikGeaendert.emit()

    @pyqtSlot(str)
    def neueAutomatik(self, wann):
        a = regeln.automatik({"wann": wann})
        if a:
            self.automatik_ = self.automatik_ + [a]
            self.merke_automatik()

    @pyqtSlot(int, str, "QVariant")
    def setzeAutomatik(self, i, feld, wert):
        if 0 <= i < len(self.automatik_):
            neu = regeln.automatik({**self.automatik_[i], feld: wert})
            if neu:
                self.automatik_ = [neu if j == i else a for j, a in enumerate(self.automatik_)]
                self.merke_automatik()

    @pyqtSlot(int)
    def wegAutomatik(self, i):
        self.automatik_ = [a for j, a in enumerate(self.automatik_) if j != i]
        self.merke_automatik()

    @pyqtSlot(int)
    def probiere(self, i):
        if 0 <= i < len(self.automatik_):
            self.loese_aus(self.automatik_[i])

    def loese_aus(self, a):
        if a["was"].startswith("befehl:"):
            self.befehl(a["was"][7:], RASTONA_EREIGNIS=a["wann"], KNIFF_EREIGNIS=a["wann"])      # der zweite Name für Befehle von vor 0.63
        elif a["was"]:
            self.k.tue(a["was"])

    def geschieht(self, was):
        """Ein Ereignis ist eingetreten."""
        for a in self.automatik_:
            if a["an"] and a["wann"] == was:
                QTimer.singleShot(a["nach"] * 1000, lambda a=a: self.loese_aus(a))

    def uhrzeit(self):
        von, self.zuletzt = self.zuletzt, schirme.jetzt_in_minuten()
        if (self.zuletzt - von) % 1440 > 60:        # aus dem Schlaf aufgewacht: Versäumtes nicht nachholen
            return
        auf, unter = self.k.anzeige.sonnenzeiten()
        for a in self.automatik_:
            punkt = {"uhrzeit": schirme.minuten(a["um"]), "sonnenaufgang": auf, "sonnenuntergang": unter}.get(a["wann"])
            if a["an"] and punkt is not None and dazwischen(von, self.zuletzt, punkt):
                self.loese_aus(a)

    def schirme_gezaehlt(self):
        n = sum(1 for s in self.k.anzeige.schirme_ if s["da"])
        if self.schirmzahl not in (None, n) and n:
            self.geschieht("schirme")
        self.schirmzahl = n or self.schirmzahl

    # ------------------------------------------------------------ Von dir geändert
    @pyqtProperty("QVariant", notify=geaendertGeaendert)
    def geaendert(self):
        """Alle Systemeinstellungen, die von der Vorgabe abweichen: [{id, name, seite, wert}]"""
        aus = []
        for s in self.r.katalog():
            for t in s["teile"]:
                for o in t.get("optionen", []):
                    k = o.get("id")
                    if "wie" not in o and k in self.r.eigene:
                        v = self.r.eigene[k]
                        werte = o.get("werte")
                        wert = ("an" if v else "aus") if isinstance(v, bool) else self.aktionsname(v) if o["art"] == "aktion" else dict(map(tuple, werte)).get(v, v) if isinstance(werte, list) else v
                        aus.append({"id": k, "name": o["name"], "seite": s["id"], "bild": s["bild"], "bereich": s["name"], "wert": f"{wert} {o.get('einheit', '')}".strip()})
        return aus

    # ------------------------------------------------------------ Profile: benannte Stände zum Umschalten
    @property
    def profilordner(self):
        return einstellungen.ordner() / "profile"

    @pyqtProperty("QVariant", notify=profileGeaendert)
    def profile(self):
        return sorted((p.stem for p in self.profilordner.glob("*.json")), key=str.casefold) if self.profilordner.is_dir() else []

    @pyqtSlot(str)
    def merkeProfil(self, name):
        """Ein neues Profil. Einen Namen, den es schon gibt, ergänzt eine Zahl."""
        name = re.sub(r"[^\w -]", "", name).strip()[:40].strip()
        if name:
            da = {p.casefold() for p in self.profile}
            self.schreibeProfil(next(n for n in [name, *(f"{name} {i}" for i in range(2, 10000))] if n.casefold() not in da), True)

    @pyqtSlot(str)
    def schreibeProfil(self, name, neu=False):
        """Legt den jetzigen Stand unter diesem Namen ab, auch über einen vorhandenen."""
        if neu or name in self.profile:
            einstellungen.sichere(self.profilordner / f"{name}.json", self.k.e)
            self.profileGeaendert.emit()

    @pyqtSlot(str)
    def ladeProfil(self, name):
        if name in self.profile:
            self.uebernimm(self.profilordner / f"{name}.json")

    @pyqtSlot(str)
    def wegProfil(self, name):
        if name in self.profile:
            (self.profilordner / f"{name}.json").unlink(missing_ok=True)
            self.profileGeaendert.emit()

    # ------------------------------------------------------------ Sichern und übertragen
    @pyqtSlot()
    def sichere(self):
        """Fragt nur nach dem Ordner: Einen Namen schlägt zenity 4.0.1 beim Speichern nicht vor."""
        def da(code, aus, _f):
            o = Path(aus.strip())
            if code or not aus.strip():
                return
            stamm = "rastona-" + time.strftime("%Y-%m-%d")
            pfad = next(p for p in (o / f"{stamm}{'-%d' % i if i > 1 else ''}.json" for i in range(1, 10000)) if not p.exists())
            try:
                einstellungen.sichere(pfad, self.k.e)
                self.k.selbstmeldung("Gesichert", f"Alle Einstellungen stehen in {pfad.name} im Ordner {o.name or '/'}.")
            except OSError as e:
                self.k.selbstmeldung("Sichern klappt nicht", e.strerror or str(e))
        self.k.befehle.los(["zenity", "--file-selection", "--directory", "--title=Wohin mit der Sicherung?", f"--filename={Path.home()}/"], da)

    @pyqtSlot()
    def lade(self):
        def da(code, aus, _f):
            if code == 0 and aus.strip():
                self.pruefe_fremde(aus.strip())
        self.k.befehle.los(["zenity", "--file-selection", "--title=Gesicherte Einstellungen öffnen", "--file-filter=Einstellungen | *.json"], da)

    def lies_datei(self, pfad):
        try:
            return einstellungen.lies_sicherung(pfad)
        except (OSError, ValueError) as e:
            self.k.selbstmeldung("Laden klappt nicht", str(e) if type(e) is ValueError else "Diese Datei kann Rastona nicht lesen.")

    def pruefe_fremde(self, pfad):
        """Bringt eine Datei neue Befehle mit oder ändert sie, was den Rechner schützt, entscheidet erst der Mensch."""
        neu = self.lies_datei(pfad)
        if neu is None:
            return
        fremde = [list(z) for z in einstellungen.heikles(neu, self.k.e)]
        if fremde:
            self.fremd_ = {"name": Path(pfad).name, "befehle": fremde, "daten": neu}
            self.fremdGeaendert.emit()
        else:
            self.uebernimm(neu)

    @pyqtProperty("QVariant", notify=fremdGeaendert)
    def fremd(self):
        """Wartet eine Datei mit Befehlen oder geändertem Schutz? {name, befehle: [[wo, was]]}"""
        return {k: self.fremd_[k] for k in ("name", "befehle")} if self.fremd_ else None

    @pyqtSlot(str)
    def fremdeAntwort(self, was):
        """„mit“ oder „ohne“ das Gezeigte übernehmen, sonst gar nicht."""
        f, self.fremd_ = self.fremd_, None
        self.fremdGeaendert.emit()
        if f and was in ("mit", "ohne"):
            self.uebernimm(f["daten"] if was == "mit" else einstellungen.ohne_heikles(f["daten"], self.k.e))

    def uebernimm(self, neu, grenzen=False):
        """Übernimmt einen Stand oder eine eigene Datei von Rastona. Die Grenzen für die KI ändert nur der eigene letzte Stand oder „Alles auf Anfang“."""
        if not isinstance(neu, dict):
            neu = self.lies_datei(neu)
        if neu is None:
            return
        self.k.speichern.stop()
        try:
            self.k.e.uebernimm(neu, grenzen)
        except OSError as e:
            self.k.selbstmeldung("Laden klappt nicht", e.strerror or str(e))
            return
        self.k.neu_lesen()
        self.k.selbstmeldung("Übernommen", "Alle Einstellungen sind geladen. Der Stand davor liegt in einstellungen.vorher.json.")

    @pyqtProperty(bool, notify=automatikGeaendert)
    def gibtVorher(self):
        return self.k.e.datei.with_name("einstellungen.vorher.json").exists()

    @pyqtSlot()
    def ladeVorher(self):
        self.uebernimm(self.k.e.datei.with_name("einstellungen.vorher.json"), True)
        self.automatikGeaendert.emit()

    @pyqtSlot()
    def allesZurueck(self):
        """Wie am ersten Tag; Gelerntes und die Programme in der Leiste bleiben."""
        leer = json.loads(json.dumps(einstellungen.VORGABEN)) | {k: self.k.e[k] for k in ("leiste", "kacheln", "gelernt", "rundgang", "anfang", "neues", "dateien", "mitgenommen", "bildschirme")}
        einstellungen.sichere(design.ordner() / "leer.json", leer)
        self.uebernimm(design.ordner() / "leer.json", True)
        self.automatikGeaendert.emit()

    # ------------------------------------------------------------ Unter der Haube (Listen in auskunft.py)
    def oeffne_text(self, pfad, vorlage=""):
        pfad = Path(pfad)
        if not pfad.exists():
            einstellungen.ordner().mkdir(parents=True, exist_ok=True)
            pfad.write_text(vorlage, "utf-8")
        programme.oeffne(pfad)

    def neu(self, teil):
        if teil == "oberflaeche":
            self.k.tue("neustart")
        elif teil in ("picom", "openbox") and shutil.which(teil):
            self.k.befehle.los(["openbox", "--restart"] if teil == "openbox" else ["pkill", "-U", str(os.getuid()), "-x", "picom"])
