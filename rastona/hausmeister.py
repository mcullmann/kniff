"""Was Rastona auf Wunsch von selbst erledigt: Ton auf mehrere Geräte, Mikrofon entrauschen, Leistung und Helligkeit nach Stromquelle,
Handeln bei fast leerem Akku, alten Papierkorb leeren. Ab Werk ist alles davon aus."""
import datetime
import os
import re
import shutil
import stat
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer

import gi

gi.require_version("Gio", "2.0")
from gi.repository import GLib  # noqa: E402

from . import leuchttasten  # noqa: E402

PROFILE = ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles")
EIGEN = "org.freedesktop.DBus.Properties"
BEDENKZEIT = 30         # Sekunden zwischen der Ankündigung und dem Schlafen oder Ausschalten
TONWEGE = {     # Einstellung: (Modul, Name, Angaben, Art)
    "ton.alle": ("module-combine-sink", "rastona_alle", ["sink_name=rastona_alle", 'sink_properties=\'device.description="Alle Lautsprecher"\''], "sink"),
    # Links und rechts gemischt; geht an den Ausgang, der beim Einschalten der Standard ist.
    "hilfe.mono": ("module-remap-sink", "rastona_mono", ["sink_name=rastona_mono", "channels=2", "channel_map=mono,mono", 'sink_properties=\'device.description="Beide Ohren gleich"\''], "sink"),
    "ton.ruhig": ("module-echo-cancel", "rastona_ruhig", ["source_name=rastona_ruhig", "sink_name=rastona_ruhig_aus", "aec_method=webrtc",
                                                       'source_properties=\'device.description="Mikrofon ohne Rauschen"\'', 'sink_properties=\'device.description="Wiedergabe ohne Echo"\''], "source")}


# ---------------------------------------------------------------- Welche Geräte es gibt
def geraete(wurzel="/"):
    """Was dieser Rechner hat. Danach richtet sich, welche Einstellungen die einfache Ansicht zeigt."""
    w = Path(wurzel)

    def lies(p):
        try:
            return p.read_text("utf-8", "replace").strip()
        except OSError:
            return ""
    netzteile = list((w / "sys/class/power_supply").glob("*"))
    return {"akku": any(lies(p / "type") == "Battery" and lies(p / "scope") != "Device" for p in netzteile),
            "deckel": any((w / "proc/acpi/button/lid").glob("*")) or "Lid Switch" in lies(w / "proc/bus/input/devices"),
            "touchpad": re.search(r'^N: Name=".*(touchpad|trackpad|glidepoint|synaptics|bcm5974|elan\d{4})', lies(w / "proc/bus/input/devices"), re.M | re.I) is not None,
            "lichttastatur": leuchttasten.finde(wurzel) is not None}


# ---------------------------------------------------------------- Papierkorb
def altes(korb, tage, jetzt):
    """Zettel im Papierkorb, die älter als so viele Tage sind. Was kein lesbares Datum hat, bleibt liegen."""
    aus = []
    try:
        zettel = sorted((korb / "info").glob("*.trashinfo"))
    except OSError:
        return []
    for z in zettel:
        if z.name.removesuffix(".trashinfo") in ("", ".", ".."):       # träfe den Papierkorb selbst statt einer Datei darin
            continue
        try:
            m = re.search(r"^DeletionDate=(\S+)\s*$", z.read_text("utf-8", "replace"), re.M)
            wann = datetime.datetime.fromisoformat(m[1]).replace(tzinfo=None) if m else None
        except (OSError, ValueError):
            continue
        if wann and jetzt - wann > datetime.timedelta(days=tage):
            aus.append(z)
    return aus


def entferne(p):
    """Löscht eine Datei oder einen Ordner; Verweisen folgt es nicht."""
    if p.is_dir() and not p.is_symlink():
        for o, ordner, _d in os.walk(p):     # auch Ordner ohne Schreibrecht lassen sich leeren
            for n in [o] + [os.path.join(o, x) for x in ordner]:
                if not os.path.islink(n):
                    os.chmod(n, stat.S_IRWXU)
        shutil.rmtree(p)
    else:
        p.unlink(missing_ok=True)


def raeume_korb(korb, tage, jetzt=None):
    """Löscht endgültig, was länger als so viele Tage im eigenen Papierkorb liegt. Gibt die Anzahl zurück."""
    if tage < 1:
        return 0
    n = 0
    for z in altes(korb, tage, jetzt or datetime.datetime.now()):
        try:
            entferne(korb / "files" / z.name.removesuffix(".trashinfo"))
            z.unlink()          # der Zettel zuletzt, sonst wüsste niemand mehr, woher ein Rest kommt
            n += 1
        except OSError as f:
            print("rastona: Papierkorb:", f)
    return n


# ---------------------------------------------------------------- Ton
def module(text):
    """`pactl list short modules` -> {Einstellung: [Nummern]}"""
    aus = {k: [] for k in TONWEGE}
    for z in text.splitlines():
        nr, _, rest = z.partition("\t")
        for k, (modul, name, *_) in TONWEGE.items():
            if rest.startswith(modul) and re.search(rf"\b(sink|source)_name={name}\b", rest):
                aus[k].append(nr.strip())
    return aus


class Hausmeister(QObject):
    def __init__(self, kern, werte):
        super().__init__(kern)
        self.kern, self.werte = kern, werte
        self.hell_vorher = -1
        self.netz = None            # zuletzt behandelte Stromquelle
        self.gehandelt = False      # bei dieser Entladung schon geschlafen
        self.vorher = {}
        self.frist = QTimer(self, singleShot=True, interval=BEDENKZEIT * 1000)
        self.frist.timeout.connect(self.handle)
        self.korbuhr = QTimer(self, interval=6 * 3600 * 1000)
        self.korbuhr.timeout.connect(self.papierkorb)
        kern.system_.geaendert.connect(self.akkustand)

    def start(self):
        for k in TONWEGE:
            if self.werte(k):
                QTimer.singleShot(3000, lambda k=k: self.tonweg(k, True))     # erst dann sind Kopfhörer und Bildschirme gemeldet
        # Nicht gleich beim Anmelden: Da steht die Uhr mancher Rechner noch falsch.
        QTimer.singleShot(10 * 60 * 1000, self.papierkorb)
        self.korbuhr.start()

    def geaendert(self, namen):
        for k in TONWEGE:
            if k in namen:
                self.tonweg(k)
        if namen & {"strom.profil_netz", "strom.profil_akku", "strom.hell_akku"}:
            self.stromquelle(self.werte.akkubetrieb, True)
        if "speicher.papierkorb" in namen:
            QTimer.singleShot(60 * 1000, self.papierkorb)       # Zeit, es sich anders zu überlegen

    # ------------------------------------------------------------ Papierkorb
    def papierkorb(self):
        tage = self.werte("speicher.papierkorb")
        if tage:
            threading.Thread(target=raeume_korb, args=(Path(GLib.get_user_data_dir()) / "Trash", tage), daemon=True).start()

    # ------------------------------------------------------------ Ton
    def tonweg(self, k, beim_anmelden=False):
        """Lädt oder entfernt den Tonweg und macht ihn zum Standard."""
        modul, name, angaben, art = TONWEGE[k]
        los = self.kern.befehle.los

        def da(code, aus, _f):
            nummern = module(aus)[k]
            if code:
                return
            if self.werte(k) and not nummern:
                los(["pactl", "get-default-" + art], lambda _c, alt, _f: (self.vorher.__setitem__(k, alt.strip()), los(["pactl", "load-module", modul, *angaben], geladen)))
            elif not self.werte(k):
                for nr in nummern:
                    los(["pactl", "unload-module", nr], entladen)

        def geladen(code, _a, _f):
            if code and beim_anmelden:
                print("rastona: Ton:", k, "geht gerade nicht")     # vielleicht steckt das Mikrofon nur nicht; die Wahl bleibt
            elif code:
                self.kern.selbstmeldung("Ton", ("Dafür braucht es ein Mikrofon" if art == "source" else "Dafür braucht es Lautsprecher") + " und einen Ton-Dienst, der das kann. Die Einstellung ist wieder aus.")
                self.werte.setze(k, False)
            else:
                los(["pactl", f"set-default-{art}", name], lambda *_: None)

        def entladen(*_):
            if self.vorher.get(k):
                los(["pactl", f"set-default-{art}", self.vorher.pop(k)], lambda *_: None)
        los(["pactl", "list", "short", "modules"], da)

    # ------------------------------------------------------------ Strom
    def stromquelle(self, akku, immer=False):
        """Ladekabel ab oder an: Leistung und Helligkeit wie gewünscht."""
        if akku == self.netz and not immer:
            return
        self.netz = akku
        profil = self.werte("strom.profil_" + ("akku" if akku else "netz"))
        if profil and not self.kern.spiel.an and self.kern.system_.dbus:       # im Spielmodus entscheidet der
            self.kern.system_.dbus.call(*PROFILE, EIGEN, "Set", GLib.Variant("(ssv)", (PROFILE[0], "ActiveProfile", GLib.Variant("s", profil))), None, 0, 5000, None, self.still)
        s, ziel = self.kern.system_, self.werte("strom.hell_akku")
        s.lies_hell()
        if akku and ziel and s.werte["hell"] > ziel:        # nie heller als gerade
            if self.hell_vorher < 0:
                self.hell_vorher = s.werte["hell"]
            s.hell(ziel)
        elif self.hell_vorher >= 0 and not (akku and ziel):
            s.hell(self.hell_vorher)
            self.hell_vorher = -1

    @staticmethod
    def still(b, r):
        try:
            b.call_finish(r)
        except GLib.Error as f:
            print("rastona: Leistung:", f.message)

    def leer(self):
        w = self.kern.system_.werte
        return self.werte("strom.leer") != "nichts" and self.werte.akkubetrieb and not w["laedt"] and 0 <= w["akku"] <= self.werte("strom.leer_bei")

    def akkustand(self):
        if not self.leer():
            self.frist.stop()
            self.gehandelt = False
        elif not self.gehandelt and not self.frist.isActive():
            self.kern.selbstmeldung("Akku fast leer", f"In {BEDENKZEIT} Sekunden " + ("schläft der Rechner." if self.werte("strom.leer") == "schlaf" else "schaltet sich der Rechner aus.") + " Steck das Ladekabel an, dann bleibt er an.")
            self.frist.start()

    def handle(self):
        if self.leer():
            self.gehandelt = True
            self.kern.strom(self.werte("strom.leer"))
