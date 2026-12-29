"""Achtet in der Sitzung auf das Backup: sichert, wenn es Zeit ist und die Platte da ist, und erinnert, wenn es zu lange her ist.

Ab Werk läuft nichts von selbst. Erst wer beim Einrichten „jeden Tag“ oder „jede Woche“ wählt, bekommt Backups im Hintergrund.
"""
import contextlib
import subprocess
import threading
import time

from gi.repository import Gio, GLib
from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from . import backup, zuruf

BILD = "rastona-backup"
RUHE = 3 * 86400        # so lange bleibt Rastona nach einer Erinnerung still


def auf_akku():
    """Läuft der Rechner gerade ohne Netzteil?"""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        return bool(bus.call_sync("org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", ("org.freedesktop.UPower", "OnBattery")),
                                  GLib.VariantType("(v)"), Gio.DBusCallFlags.NO_AUTO_START, 3000).unpack()[0])
    except GLib.Error:
        return False


def erinnerung(e, st, gemerkt, jetzt):
    """Der Satz für eine Erinnerung oder None"""
    if not e["ziele"] or not e["erinnern"] or 0 <= jetzt - gemerkt < RUHE:
        return None
    z = max(e["ziele"], key=lambda z: st.get(z["id"], {}).get("zeit", 0))
    s = st.get(z["id"], {})
    letztes = s.get("zeit", 0)
    tage = int((jetzt - letztes) // 86400)
    if tage < e["erinnern"]:
        return None
    vorn = f"Dein letztes Backup ist {tage} Tage her." if letztes else "Dein Backup ist eingerichtet, aber noch nie gelungen."
    if s.get("ergebnis") == "fehler" and s.get("art") not in ("weg", "belegt") and s.get("text"):
        return f"{vorn} Zuletzt ging es schief: {s['text']}"
    return f"{vorn} " + (f"Stecke „{z['name']}“ an, dann sichert Rastona deine Dateien." if z["art"] == "laufwerk" else "Ein Klick, und Rastona sichert deine Dateien.")


def zweites(e, st, gemerkt, jetzt):
    """Ein weiteres Backup, das hinterherhinkt, während ein anderes frisch ist: (Kennung, Satz) oder None. Es darf doppelt so alt werden, weil die zweite Platte oft woanders liegt."""
    if len(e["ziele"]) < 2 or not e["erinnern"]:
        return None
    for z in e["ziele"]:
        letztes = st.get(z["id"], {}).get("zeit", 0)
        tage = int((jetzt - letztes) // 86400)
        if tage >= 2 * e["erinnern"] and not 0 <= jetzt - gemerkt.get("zweites:" + z["id"], 0) < e["erinnern"] * 86400:
            return z["id"], (f"Auf „{z['name']}“ ist das letzte Backup {tage} Tage her." if letztes else f"Auf „{z['name']}“ ist noch kein Backup gelungen.") + " Dein anderes Backup ist neuer."
    return None


def ergebnis(z, s, angesteckt, gemeldet, jetzt):
    """Was es nach einem Backup zu sagen gibt: (Art, Titel, Text) oder None. Klappt alles, bleibt Rastona still, außer die Platte kam eben erst."""
    if s.get("geschrumpft") and (s.get("schrumpfzeit", 0) >= gemeldet or not 0 <= jetzt - gemeldet < 7 * 86400):
        return "schrumpf", "Sind alle Dateien noch da?", "Im neuen Backup sind viel weniger Dateien als davor. Die alten Stände sind noch da."
    if s.get("ergebnis") == "fehler":
        if s.get("art") in ("weg", "belegt") or 0 <= jetzt - gemeldet < 86400:
            return None
        return "fehler", "Das Backup hat nicht geklappt", s.get("text") or "Öffne „Backup“ und sieh nach."
    if s.get("ergebnis") == "teil" and not 0 <= jetzt - gemeldet < 7 * 86400:
        return "teil", "Gesichert, aber nicht alles", "Einige Dateien ließen sich nicht lesen. „Backup“ zeigt dir, welche."
    if s.get("ergebnis") in ("gut", "teil") and angesteckt and z["art"] == "laufwerk":
        return "gut", "Deine Dateien sind gesichert", "Wirf die Platte aus, bevor du sie abziehst."
    return None


class Backupwache(QObject):
    _ruf = pyqtSignal(object)

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self._ruf.connect(lambda f: f())
        self.faden, self.angesteckt = None, 0
        self.gemerkt = {}       # falls sich nichts speichern lässt, weil der Rechner voll ist
        self.uhr = QTimer(self, interval=300000)
        self.uhr.timeout.connect(self.pruefe)
        self.uhr.start()
        self.bald = QTimer(self, singleShot=True, interval=120000)      # nicht gleich beim Anmelden
        self.bald.timeout.connect(self.pruefe)
        self.bald.start()
        self.platten = Gio.VolumeMonitor.get()
        for s in ("volume-added", "mount-added"):
            self.platten.connect(s, self.neue_platte)

    def neue_platte(self, *_):
        self.angesteckt = time.monotonic()
        self.bald.start(8000)       # das System hängt sie erst noch ein

    def pruefe(self):
        if self.faden and self.faden.is_alive():
            return
        self.faden = threading.Thread(target=self.arbeite, args=(bool(self.angesteckt) and time.monotonic() - self.angesteckt < 1800,), daemon=True)
        self.faden.start()

    def arbeite(self, angesteckt):
        """Im Hintergrund: Ein Netzlaufwerk, das nicht antwortet, darf die Oberfläche nicht anhalten."""
        merkort = backup.zwischenordner() / "backup-gemeldet.json"
        try:
            e, vorher = backup.lies(), backup.lies_json(merkort)
            gemerkt = {**vorher, **self.gemerkt}
            if e["ziele"]:
                self.sichere(e, gemerkt, angesteckt)
                if backup.lauf():
                    pass        # gerade ist jemand dabei
                elif satz := erinnerung(e, backup.stand(), gemerkt.get("erinnert", 0), time.time()):
                    gemerkt["erinnert"] = time.time()
                    self.melde("Zeit für ein Backup", satz)
                elif aus := zweites(e, backup.stand(), gemerkt, time.time()):
                    gemerkt["zweites:" + aus[0]] = time.time()
                    self.melde("Ein Backup ist alt", aus[1])
            self.rueckweg(gemerkt)
            self.gemerkt = gemerkt
            if gemerkt != vorher:
                backup.einstellungen.sichere(merkort, gemerkt)
        except Exception as f:      # noqa: BLE001  Die Wache darf die Oberfläche nie stören.
            print("rastona: Backup:", repr(f))

    def sichere(self, e, gemerkt, angesteckt):
        faellig = backup.faellig(e)
        if not faellig or backup.lauf() or not backup.vorhanden() or not e["akku"] and auf_akku():
            return
        for z in faellig:
            if not backup.erreichbar(z) or 0 <= time.time() - gemerkt.get("versuch:" + z["id"], 0) < min(3600, backup.WANN[e["wann"]]):
                continue
            seit = gemerkt["versuch:" + z["id"]] = time.time()
            with backup.ablage() as ab:
                code = subprocess.run([*zuruf.rastona(), "backup", "jetzt", z["id"], "--still"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=ab).returncode
                s = backup.nach_lauf(z["id"], code, backup.letzte_zeile(ab), seit)
            if aus := ergebnis(z, s, angesteckt, gemerkt.get(z["id"], 0), time.time()):
                art, titel, text = aus
                if art == "gut":
                    self._ruf.emit(lambda z=z, t=titel, x=text: self.k.selbstmeldung(t, x, "Platte auswerfen", lambda: self.wirf_aus(z), BILD, ueberall=False))
                    continue
                gemerkt[z["id"]] = time.time()
                self.melde(titel, text)

    def rueckweg(self, gemerkt):
        """Entstand vor dem letzten Update kein Sicherungspunkt?"""
        s = backup.lies_json("/var/lib/rastona-rueckweg/stand.json")
        l = s.get("letzter") if isinstance(s.get("letzter"), dict) else {}
        if s.get("an") is True and l.get("gut") is False and isinstance(l.get("zeit"), (int, float)) and l["zeit"] > gemerkt.get("rueckweg", 0):
            gemerkt["rueckweg"] = l["zeit"]
            self.melde("Vor dem Update entstand kein Sicherungspunkt", str(l.get("text") or "")[:200], "rueckweg")

    def melde(self, titel, text, *seite):
        self._ruf.emit(lambda: self.k.selbstmeldung(titel, text, "Öffnen", lambda: self.k.starte_rastona("backup", *seite), BILD))

    def wirf_aus(self, z):
        def arbeit():
            fehler = ""
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                fehler = backup.wirf_aus(z)
            self._ruf.emit(lambda: self.k.selbstmeldung("Backup", fehler or "Du kannst die Platte jetzt abziehen.", bild=BILD))
        threading.Thread(target=arbeit, daemon=True).start()
