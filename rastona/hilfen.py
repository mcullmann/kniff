"""„Leichter bedienen“: startet und beendet Lupe, Leselineal, Verweilklick, Bildschirmtastatur und die Vorlesestimme, lässt den Bildschirm
aufleuchten. In QML „Hilfen“.

Lupe und Co. laufen als eigene Vorgänge (hilfsfenster.py): Hängt eines davon, bleibt der Schreibtisch bedienbar. Den Bildschirm liest
Orca vor; Rastona sagt nur dazu, was Orca nicht bemerkt, etwa Meldungen und die Treffer im Startmenü.
"""
import ctypes
import json
import math
import os
import shutil
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QProcess, QSocketNotifier, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QClipboard

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import diktat, skins, sperre, zuruf  # noqa: E402

FENSTER = {"hilfe.lupe": "lupe", "hilfe.lineal": "lineal", "hilfe.verweilen": "verweilen", "hilfe.bildtastatur": "bildtastatur",
           "hilfe.ruhigehand": "ruhigehand", "hilfe.eintaste": "eintaste", "hilfe.untertitel": "untertitel"}
KARTEN = json.loads((skins.DATEN / "hilfen.json").read_text("utf-8"))
A11Y = ("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties")
# Damit schalten Programme ihre Beschreibungen für Vorleseprogramme ein: Qt, Chromium, Firefox.
UMGEBUNG = {"QT_LINUX_ACCESSIBILITY_ALWAYS_ON": "1", "ACCESSIBILITY_ENABLED": "1", "GNOME_ACCESSIBILITY": "1"}
BLITZPAUSE = 1.0        # Sekunden; häufiges Blinken kann Anfälle auslösen, erlaubt wären höchstens drei je Sekunde
beschrieben = False     # die Fenster der Oberfläche beschreiben sich dem Vorleseprogramm
FREI = {"hilfe.lineal", "hilfe.verweilen", "hilfe.lupe", "hilfe.eintaste", "hilfe.untertitel"}       # liegen über allem und kämen auch vor das Sperrbild
SPERRFRIST = 15         # Sekunden bis zum Sperren, wenn dort die Tastatur fehlen wird
LAENGE = 20000          # so viele Zeichen liest Rastona höchstens vor
# Freiwillige Programme: Kennung -> (Prüfung, Pakete je Paketverwaltung)
PAKETE = {
    "vorleser": {"apt-get": ("orca", "speech-dispatcher-espeak-ng", "espeak-ng"), "dnf": ("orca", "speech-dispatcher-espeak-ng", "espeak-ng"),
                 "zypper": ("orca", "speech-dispatcher", "espeak-ng"), "pacman": ("orca", "speech-dispatcher", "espeak-ng")},
    "leseschrift": {"apt-get": ("fonts-opendyslexic",), "dnf": ("open-dyslexic-fonts",)}}


def genug(ist, soll):
    """Größen dürfen über dem liegen, was eine Karte braucht: Sonst verkleinerte eine die Schrift, die eine andere vergrößert hat."""
    return ist >= soll if type(soll) is int else ist == soll


def melde_bereitschaft(an, stimme):
    """Sagt allen Programmen, dass ein Hilfsprogramm mitliest. Qt fragt nur beim Start danach."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        for name, wert in (("IsEnabled", an), ("ScreenReaderEnabled", stimme)):
            bus.call_sync(A11Y[0], A11Y[1], A11Y[2], "Set", GLib.Variant("(ssv)", ("org.a11y.Status", name, GLib.Variant("b", wert))), None, 0, 3000)
        return True
    except GLib.Error as f:
        print("rastona: Hilfsprogramme:", f.message)
        return False


def vor_dem_start(system):
    """Vor dem ersten Fenster der Oberfläche: Nur wer es hier schon weiß, beschreibt sich später dem Vorleseprogramm."""
    global beschrieben
    stimme_an = system.get("hilfe.vorleser") is True and shutil.which("orca") is not None
    if stimme_an or system.get("hilfe.eintaste") is True:
        os.environ.update(UMGEBUNG)
        melde_bereitschaft(True, stimme_an)
        beschrieben = True      # auch wenn das scheiterte; sonst startete die Oberfläche immer wieder neu


def stimme(tempo, sprache):
    """Befehl, der Text aus der Eingabe spricht; None, wenn es keine Stimme gibt. Der Text steht nie im Befehl: Den könnten andere Konten lesen."""
    if shutil.which("espeak-ng"):
        return ["espeak-ng", "-v", sprache, "-s", str(round(165 * tempo / 100)), "--stdin"]
    if shutil.which("spd-say"):
        return ["spd-say", "-l", sprache, "-r", str(max(-100, min(100, tempo - 100))), "-e"]
    return None


def sprache():
    """Die Stimme spricht die Sprache der Oberfläche."""
    import rastona
    f = getattr(rastona, "sprache", None)
    return f() if callable(f) else "de"


def sprich(eltern, text, tempo, fertig):
    befehl = stimme(tempo, sprache())
    if not befehl:
        return None
    p = QProcess(eltern)
    p.finished.connect(lambda *_: (p.deleteLater(), fertig(p)))
    p.start(befehl[0], befehl[1:])
    p.write(text[:LAENGE].encode("utf-8", "replace") + b"\n")
    p.closeWriteChannel()
    return p


class Ansager(QObject):
    """Spricht kurze Ansagen. Was die Hand gerade auswählt, unterbricht; Meldungen warten, bis die Stimme fertig ist."""

    def __init__(self, eltern, tempo):
        super().__init__(eltern)
        self.tempo, self.vorgang, self.wartet = tempo, None, None       # tempo: Funktion, Prozent

    def sage(self, text, sofort=False):
        if not text.strip():
            return
        if sofort:
            self.still()
        if self.vorgang:
            self.wartet = text
            return
        self.vorgang = sprich(self, text, self.tempo(), self.fertig)

    def fertig(self, _p):
        self.vorgang = None
        if self.wartet:
            text, self.wartet = self.wartet, None
            self.sage(text)

    def still(self):
        self.wartet = None
        if self.vorgang:
            p, self.vorgang = self.vorgang, None
            p.finished.disconnect()
            p.kill()
            p.deleteLater()


class Glocke:
    """Hört den Warnton des Grafikservers mit, den Terminals und ältere Programme auslösen."""

    def __init__(self, eltern, melde):
        self.x = self.d = self.horcher = None
        try:
            x = ctypes.CDLL("libX11.so.6")
            x.XOpenDisplay.restype = ctypes.c_void_p
            for f in ("XConnectionNumber", "XPending", "XFlush", "XCloseDisplay"):
                getattr(x, f).argtypes = [ctypes.c_void_p]
            x.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            x.XkbSelectEvents.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
            d = x.XOpenDisplay(None)
            if not d:
                return
            zahlen = [ctypes.c_int() for _ in range(3)] + [ctypes.c_int(1), ctypes.c_int(0)]
            if not x.XkbQueryExtension(ctypes.c_void_p(d), *[ctypes.byref(z) for z in zahlen]):
                x.XCloseDisplay(d)
                return
            x.XkbSelectEvents(d, 0x100, 1 << 8, 1 << 8)      # XkbBellNotifyMask
            x.XFlush(d)
        except (OSError, AttributeError) as f:
            print("rastona: Warnton:", f)
            return
        self.x, self.d, self.melde, self.art = x, d, melde, zahlen[1].value
        self.horcher = QSocketNotifier(x.XConnectionNumber(d), QSocketNotifier.Type.Read, eltern)
        self.horcher.activated.connect(self.lies)

    def lies(self):
        e, gab = (ctypes.c_long * 24)(), False
        while self.d and self.x.XPending(self.d):
            self.x.XNextEvent(self.d, e)
            gab = gab or ctypes.cast(e, ctypes.POINTER(ctypes.c_int))[0] == self.art
        if gab:
            self.melde()

    def ende(self):
        if self.d:
            self.horcher.setEnabled(False)
            self.horcher.deleteLater()
            self.x.XCloseDisplay(self.d)
            self.d = None


class Hilfen(QObject):
    geaendert = pyqtSignal()
    blitzt = pyqtSignal()
    randGeaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.laeuft = {}            # Fenster -> Vorgang
        self.stuerze = {}           # Fenster -> Zeitpunkte
        self.orca = self.sprecher = self.glocke = None
        self.ansager = Ansager(self, lambda: self.r("hilfe.sprechtempo"))
        self.geblitzt = 0.0
        self.davor, self.darunter = {}, {}      # siehe raeume_platz
        self.frist = QTimer(self, singleShot=True, interval=SPERRFRIST * 1000)
        self.frist.timeout.connect(self.k.sperre)
        self.zettel = {}            # Nummern eigener Meldungen; eine neue ersetzt die alte
        self.rand_ = {}
        self.randuhr = QTimer(self, interval=500)       # Die Tastatur wechselt auch von sich aus die Seite.
        self.randuhr.timeout.connect(self.miss_rand)
        self.richtet = ""           # was gerade eingerichtet wird

    # ------------------------------------------------------------ An und aus
    def start(self):
        self.stelle(set(FENSTER) | {"hilfe.blitz", "hilfe.vorleser"}, beim_anmelden=True)

    def stelle(self, namen, beim_anmelden=False):
        """Bringt alles auf den Stand der Einstellungen."""
        for k in namen & set(FENSTER):
            self.stuerze.pop(k, None)
            (self.oeffne if self.r(k) else self.schliesse)(k)
        if "hilfe.eintaste" in namen:
            self.stelle_eintaste(beim_anmelden)
        if namen & {"hilfe.bildtastatur", "hilfe.eintaste", "hilfe.ohnesperre"} and not beim_anmelden:
            self.r.energie()
            self.raeume("frage")
            if namen & {"hilfe.bildtastatur", "hilfe.eintaste"}:
                self.frage_nach_sperre()
        if "hilfe.blitz" in namen:
            if self.r("hilfe.blitz") and not self.glocke:
                self.glocke = Glocke(self, self.blitze)
            elif not self.r("hilfe.blitz") and self.glocke:
                self.glocke.ende()
                self.glocke = None
        if "hilfe.vorleser" in namen:
            self.stelle_vorleser(beim_anmelden)
        elif namen & {"hilfe.lupe", "hilfe.lupefolgt"}:
            self.melde_an()
        if "hilfe.lupe" in namen and not beim_anmelden:
            self.raeume_platz()
        self.geaendert.emit()

    def raeume_platz(self):
        """Der Streifen der Lupe drückt Fenster nach unten. Ist er weg, kehren sie zurück, außer jemand hat sie inzwischen bewegt."""
        x = self.k.x
        if self.r("hilfe.lupe"):
            self.davor, self.darunter = x.lagen(), {}
            QTimer.singleShot(1500, lambda: self.darunter.update(x.lagen()))
            return

        def heim():
            jetzt = x.lagen()
            for n, r in self.davor.items():
                if n in jetzt and r != self.darunter.get(n) == jetzt[n]:
                    x.setze(n, r)
            self.davor = {}
        QTimer.singleShot(700, heim)

    def melde_an(self):
        folgt = self.r("hilfe.lupe") and self.r("hilfe.lupefolgt")
        if folgt or self.r("hilfe.vorleser") or self.r("hilfe.eintaste"):
            melde_bereitschaft(True, self.r("hilfe.vorleser"))

    def stelle_eintaste(self, beim_anmelden):
        """Der Rahmen findet nur Knöpfe, die sich beschreiben; die eigenen Fenster lernen das erst bei einem neuen Start."""
        if self.r("hilfe.eintaste"):
            self.melde_an()
            os.environ.update(UMGEBUNG)
            if not beschrieben and not beim_anmelden:
                QTimer.singleShot(2500, lambda: self.r("hilfe.eintaste") and self.k.tue("neustart"))
        elif not beim_anmelden:
            # Solange die Tastatur gegriffen war, gingen Änderungen an der Belegung an ihr vorbei.
            QTimer.singleShot(1500, self.r.tastatur)

    def oeffne(self, k):
        if k in self.laeuft or k in FREI and self.k.gesperrt or k == "hilfe.untertitel" and not self.kann_untertitel():
            return
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedChannels)
        p.finished.connect(lambda *_: self.beendet(k, p))
        self.laeuft[k] = p
        self.ruecke_nach()
        befehl = [*zuruf.rastona(), "hilfsfenster", FENSTER[k]]
        p.start(befehl[0], befehl[1:])

    def kann_untertitel(self):
        """Ohne geladene Spracherkennung gibt es noch keine Untertitel. Sobald sie da ist, geht es von selbst los."""
        if diktat.bereit(diktat.wahl(self.r("diktat.modell"))):
            return True
        if not diktat.modelle() or "diktat" in self.r.abgewaehlt or not self.r("diktat.an"):
            self.r.setze("hilfe.untertitel", False)
            self.k.selbstmeldung("Live-Untertitel", "Dafür braucht Rastona die Spracherkennung. Schalte zuerst das Diktieren ein." if diktat.modelle() else "Für diesen Rechner gibt es noch keine Spracherkennung.",
                                 *(("Zum Diktieren", lambda: self.k.tue("einstellungen-diktat")) if diktat.modelle() else ()))
            return False
        self.raeume("untertitel")
        self.zettel["untertitel"] = self.k.selbstmeldung("Live-Untertitel", "Dafür muss Rastona erst die Spracherkennung laden. Danach geht es ohne Internet.", "Ansehen und laden", lambda: self.k.zeige("diktat"), wichtig=True)
        return False

    def diktat_da(self):
        if self.r("hilfe.untertitel") and "hilfe.untertitel" not in self.laeuft and self.k.ideen.d["lage"] == "bereit":
            self.raeume("untertitel")
            self.oeffne("hilfe.untertitel")

    def schliesse(self, k):
        p = self.laeuft.pop(k, None)
        if p:
            self.ruecke_nach()
            p.terminate()
            QTimer(p, singleShot=True, timeout=p.kill).start(2000)

    def beendet(self, k, p):
        p.deleteLater()
        if self.laeuft.get(k) is not p:
            return
        del self.laeuft[k]
        self.miss_rand()
        if p.exitStatus() == QProcess.ExitStatus.NormalExit and p.exitCode() == 0:      # von Hand geschlossen
            self.r.setze(k, False)
            return
        jetzt = time.monotonic()
        self.stuerze[k] = [t for t in self.stuerze.get(k, []) if jetzt - t < 60] + [jetzt]
        if len(self.stuerze[k]) > 3:
            self.r.setze(k, False)
            self.k.selbstmeldung("Leichter bedienen", "Diese Hilfe läuft hier nicht. Rastona hat sie wieder ausgeschaltet.")
            return
        QTimer.singleShot(500, lambda: self.r(k) and self.oeffne(k))

    # ------------------------------------------------------------ Sperrbild
    def ohne_sperre(self):
        """Soll sich der Rechner nicht von selbst sperren? Gilt auf einem Startmedium, sonst nur, solange Bildschirmtastatur oder Eine-Taste-Modus an ist, denn auf dem Sperrbild fehlen beide."""
        return sperre.startmedium() or (self.r("hilfe.bildtastatur") or self.r("hilfe.eintaste")) and self.r("hilfe.ohnesperre")

    def raeume(self, art):
        """Nimmt eine eigene Meldung weg, die nicht mehr gilt."""
        n = self.zettel.pop(art, None)
        if n is not None:
            self.k.meldungen_.schliesse(n)

    def frage_nach_sperre(self):
        """Wer nur mit der Maus tippt, käme am Sperrbild nicht mehr herein. Entscheiden muss das der Mensch: Ohne Sperre ist der Rechner offen."""
        if self.r("hilfe.eintaste") and not self.r("hilfe.ohnesperre"):
            self.zettel["frage"] = self.k.selbstmeldung("Kommst du wieder herein?", "Auf dem Sperrbild hilft dir die eine Taste nicht. Soll sich der Rechner nicht mehr von selbst sperren? Dann kann ihn aber jeder benutzen, der davorsitzt.",
                                                        "Nicht mehr von selbst sperren", lambda: self.r.setze("hilfe.ohnesperre", True), ueberall=False, wichtig=True)
        elif self.r("hilfe.bildtastatur") and not self.r("hilfe.ohnesperre"):
            self.zettel["frage"] = self.k.selbstmeldung("Kommst du wieder herein?", "Auf dem Sperrbild fehlt die Tastatur auf dem Bildschirm. Soll sich der Rechner nicht mehr von selbst sperren? Dann kann ihn aber jeder benutzen, der davorsitzt.",
                                                        "Nicht mehr von selbst sperren", lambda: self.r.setze("hilfe.ohnesperre", True), ueberall=False, wichtig=True)

    def sperre_gleich(self):
        """Jemand will sperren. Mit Bildschirmtastatur bleibt etwas Zeit, es sich anders zu überlegen; ein zweites Mal sperrt sofort."""
        if sperre.startmedium():
            self.k.selbstmeldung("Sperren geht hier nicht", "Rastona läuft vom USB-Stick und hat kein Passwort. Nach der Installation geht es.", ueberall=False)
            return
        if not (self.r("hilfe.bildtastatur") or self.r("hilfe.eintaste")) or self.frist.isActive() or self.k.gesperrt:
            self.k.sperre()
            return
        self.frist.start()
        self.raeume("gleich")
        self.zettel["gleich"] = self.k.selbstmeldung("Gleich wird gesperrt", "Zum Entsperren musst du dein Passwort mit einer richtigen Tastatur eintippen.", "Nicht sperren", self.frist.stop, ueberall=False, wichtig=True)

    def sperrbild(self, da):
        """Vor dem Sperren und nach dem Entsperren: Dort verdunkelte das Lineal das Passwortfeld, und niemand soll mithören."""
        if da:
            self.frist.stop()
            self.raeume("gleich")
            self.ansager.still()
            if self.sprecher:
                self.lies_markiertes()
        for k in FREI:
            if da:
                self.schliesse(k)
            elif self.r(k):
                self.oeffne(k)

    def miss_rand(self):
        """Wie viel Lupe und Tastatur oben und unten auf dem Hauptbildschirm belegen. Startmenü, Klappen und Meldungen bleiben davon weg."""
        neu = {}
        if self.laeuft.keys() & {"hilfe.lupe", "hilfe.bildtastatur", "hilfe.eintaste"}:
            self.randuhr.isActive() or self.randuhr.start()
            s, x, f = self.k.lage["schirm"], self.k.x, self.k.faktor
            nr = x.schirm_von((s["x"], s["y"], s["width"] * f, s["height"] * f))
            (_, oy, _, oh), (_, fy, _, fh) = x.schirme()[nr], x.frei(nr, nur_hilfen=True)
            oben, unten = math.ceil((fy - oy) / f), math.ceil((oy + oh - fy - fh) / f)
            if oben or unten:
                neu = {"x": s["x"], "y": s["y"], "oben": oben, "unten": unten}
        else:
            self.randuhr.stop()
        if neu != self.rand_:
            self.rand_ = neu
            self.randGeaendert.emit()

    rand = pyqtProperty("QVariant", lambda s: s.rand_, notify=randGeaendert)

    def ruecke_nach(self):
        """Lupe und Tastatur halten einen Rand frei. Angeordnete Fenster rücken nach, sobald er da oder wieder weg ist."""
        self.miss_rand()
        x = self.k.x
        angelegt = x.angelegte()
        lose = x.lose(angelegt)
        for ms in (900, 2500):
            QTimer.singleShot(ms, lambda: (x.ordne_neu(angelegt), x.hole_hervor(lose)))

    def schluss(self):
        self.ansager.still()
        for p in [*self.laeuft.values(), self.orca, self.sprecher]:
            if p:
                p.finished.disconnect()
                p.terminate()
        self.laeuft.clear()

    # ------------------------------------------------------------ Tasten
    def tue(self, aktion):
        if aktion == "lupe":
            self.r.setze(*("hilfe.lupenkraft", min(800, self.r("hilfe.lupenkraft") + 50)) if self.r("hilfe.lupe") else ("hilfe.lupe", True))
        elif aktion == "lupe-kleiner":
            if self.r("hilfe.lupe"):
                kraft = self.r("hilfe.lupenkraft") - 50
                self.r.setze(*("hilfe.lupenkraft", kraft) if kraft >= 150 else ("hilfe.lupe", False))
        elif aktion == "vorlesen":
            self.lies_markiertes()
        else:
            self.r.setze("hilfe." + aktion, not self.r("hilfe." + aktion))

    # ------------------------------------------------------------ „Was fällt dir schwer?“
    @pyqtProperty(str, constant=True)
    def karten(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(KARTEN)

    @pyqtSlot(str)
    def waehle(self, kennung):
        """Schaltet alles einer Karte ein. Ist es das schon, kommen die Vorgaben zurück, außer eine andere eingeschaltete Karte braucht den Wert."""
        karte = next(z for z in KARTEN if z["id"] == kennung)
        an = lambda z: all(genug(self.r(k), v) for k, v in z["werte"].items())      # noqa: E731
        if not an(karte):
            for k, v in karte["werte"].items():
                if not genug(self.r(k), v):
                    self.r.setze(k, v)
            if self.k.skin_["werte"]["textgroesse"] < karte.get("knoepfe", 0):      # Auch die Oberfläche selbst wird größer, nicht nur die Programme.
                self.k.anpassen("textgroesse", karte["knoepfe"])
            return
        groesse = max((z.get("knoepfe", 0) for z in KARTEN if z is not karte and an(z)), default=0)
        if self.k.skin_["werte"]["textgroesse"] == karte.get("knoepfe") and groesse < karte["knoepfe"]:
            self.k.anpassen("textgroesse", groesse) if groesse else self.k.zuruecksetzen("textgroesse")
        bleibt = {k for z in KARTEN if z is not karte and an(z) for k in z["werte"]}
        for k in karte["werte"]:
            if k not in bleibt and self.r(k) == karte["werte"][k]:
                self.r.zuruecksetzen(k)

    # ------------------------------------------------------------ Aufleuchten
    def blitze(self):
        jetzt = time.monotonic()
        if self.r("hilfe.blitz") and jetzt - self.geblitzt >= BLITZPAUSE and not self.k.gesperrt:
            self.geblitzt = jetzt
            self.blitzt.emit()

    # ------------------------------------------------------------ Vorlesen
    def stelle_vorleser(self, beim_anmelden=False):
        if not self.r("hilfe.vorleser"):
            if self.orca:
                p, self.orca = self.orca, None
                p.terminate()
                if self.r("hilfe.eintaste"):
                    self.melde_an()
                    return
                self.melde_an() if self.r("hilfe.lupe") and self.r("hilfe.lupefolgt") else melde_bereitschaft(False, False)
                for k in UMGEBUNG:
                    os.environ.pop(k, None)
            return
        if not shutil.which("orca"):
            self.r.setze("hilfe.vorleser", False)
            self.k.selbstmeldung("Vorlesen", "Dafür fehlt noch ein Programm. Rastona kann es für dich holen.", "Einrichten", lambda: self.richteEin("vorleser"), wichtig=True)
            return
        if self.orca:
            return
        if not beschrieben:       # die eigenen Fenster können sich erst nach einem neuen Start beschreiben
            self.sage("Rastona liest jetzt vor. Einen Moment noch.", immer=True)
            QTimer.singleShot(2500, lambda: self.r("hilfe.vorleser") and self.k.tue("neustart"))
            return
        os.environ.update(UMGEBUNG)
        p = self.orca = QProcess(self)
        p.setStandardOutputFile(QProcess.nullDevice())
        p.setStandardErrorFile(QProcess.nullDevice())
        p.finished.connect(lambda *_: self.orca_weg(p))
        p.start("orca", ["--replace"])

    def orca_weg(self, p):
        p.deleteLater()
        if self.orca is p:          # abgestürzt oder von Hand beendet
            self.orca = None
            jetzt = time.monotonic()
            self.stuerze["orca"] = [t for t in self.stuerze.get("orca", []) if jetzt - t < 60] + [jetzt]
            if len(self.stuerze["orca"]) <= 3:
                QTimer.singleShot(1000, self.stelle_vorleser)

    def lies_markiertes(self):
        """Liest markierten Text vor. Dieselbe Taste hört auf."""
        if self.sprecher:
            p, self.sprecher = self.sprecher, None
            p.kill()
            return
        text = self.k.zwischenablage.text(QClipboard.Mode.Selection).strip()
        if not text:
            self.k.selbstmeldung("Vorlesen", "Markiere zuerst einen Text mit der Maus. Dann drück die Tasten noch einmal.")
            return

        def fertig(p):
            if self.sprecher is p:
                self.sprecher = None
        self.sprecher = sprich(self, text, self.r("hilfe.sprechtempo"), fertig)
        if not self.sprecher:
            self.k.selbstmeldung("Vorlesen", "Dafür fehlt noch eine Stimme. Rastona kann sie für dich holen.", "Einrichten", lambda: self.richteEin("vorleser"))

    def probe(self):
        self.sprecher and self.lies_markiertes()
        self.sprecher = sprich(self, "So klingt die Stimme. Markiere einen Text, dann liest sie ihn dir vor.", self.r("hilfe.sprechtempo"), lambda _p: setattr(self, "sprecher", None))

    @pyqtProperty(bool, notify=geaendert)
    def liestVor(self):
        return self.orca is not None

    @pyqtSlot(str)
    def zeige(self, text):
        """Sagt, was gerade ausgewählt ist."""
        self.sage(text, sofort=True)

    def sage(self, text, immer=False, sofort=False):
        """Sagt etwas, das Orca nicht bemerkt; nur, wenn das Vorlesen an ist."""
        if (immer or self.orca) and not self.k.gesperrt:
            self.ansager.sage(text, sofort)

    # ------------------------------------------------------------ Freiwillige Programme
    def fehlt(self, was):
        if was == "vorleser":
            return not shutil.which("orca") or stimme(100, "de") is None
        return not any(n == "OpenDyslexic" for n, _ in self.schriften())

    def schriften(self):
        from .regelung import listen
        return listen("schriften")

    @staticmethod
    def pakete(was):
        """(Paketverwaltung, Pakete) oder None, wenn es hier nicht von allein geht."""
        return next(((b, p) for b, p in PAKETE[was].items() if shutil.which(b)), None)

    @pyqtSlot(str)
    def richteEin(self, was):
        """Holt ein freiwilliges Programm aus den Paketquellen; das System fragt vorher nach dem Passwort."""
        from .widgets import einrichter
        if self.richtet or was not in PAKETE:
            return
        wahl = self.pakete(was)
        aufruf = einrichter((wahl[0],)) if wahl else None
        if not aufruf or not shutil.which("pkexec"):
            self.k.selbstmeldung("Einrichten", "Das geht hier nicht von allein. Bitte hol dir über die Programmverwaltung: " + ("orca und espeak-ng" if was == "vorleser" else "OpenDyslexic"))
            return

        def da(code, _a, _f):
            self.richtet = ""
            self.k.auskunft.auffrischen("hilfsprogramme")
            if code:
                self.k.selbstmeldung("Einrichten", "Das hat nicht geklappt.")
            elif was == "vorleser":
                self.r.setze("hilfe.vorleser", True)
            else:
                self.r.setze("schrift.art", "OpenDyslexic")
                self.k.selbstmeldung("Gut lesbare Schrift", "Fertig. Programme benutzen sie jetzt, Rastona selbst nach der nächsten Anmeldung.")
        self.richtet = was
        self.k.auskunft.auffrischen("hilfsprogramme")
        self.k.befehle.los(["pkexec", *aufruf, *wahl[1]], da)
