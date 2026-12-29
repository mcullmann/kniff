"""Hält die Verbindung von KDE Connect zu Handys und anderen Rechnern am Leben und hilft beim ersten Finden.

KDE Connect macht sich nur beim Start und bei manchen Netzwechseln bemerkbar, mit einem Rundruf über UDP 1716. Geht der verloren, wechselt eine Adresse
oder schläft ein Gerät länger, bleibt die Verbindung weg, zum Teil steht sogar weiter „erreichbar“ da. Ein Anstoß von außen heilt das jedes Mal.
Hier steht, wann er nötig ist (Regler, reine Regeln), und der Faden, der in der Oberfläche läuft (Halter).

Der Halter hört außerdem die Rundrufe anderer Geräte mit. Das hilft bei Windows: Dessen Firewall lässt Fremde nicht herein, wohl aber für wenige Sekunden
die Antwort auf einen eigenen Rundruf. Wer sofort antwortet, wird von Windows selbst angerufen, und dieser Weg ist frei.
"""
import json
import os
import re
import select
import signal
import socket
import sys
import threading
import time
from pathlib import Path

HAFEN = 1716
RUNDRUF = "255.255.255.255"
SCHRITT = 5             # Sekunden zwischen zwei Blicken auf Uhr und Adressen; das fragt nur den Kern des Systems
FRAGE = 15              # so oft wird der Dienst gefragt, wer erreichbar ist
NACH_WECHSEL = 2, 10, 30
GEDULD = 30, 60, 120, 300, 900      # fehlt ein Gerät länger, ist es wohl aus oder unterwegs


class Regler:
    """Entscheidet, wann ein Anstoß nötig ist. Zeiten in Sekunden, beliebiger Nullpunkt."""

    def __init__(self):
        self.adressen, self.schlaf = None, None
        self.plan, self.zuletzt, self.stufe = [], -1e9, 0

    def netz(self, jetzt, adressen, schlaf):
        """adressen: eigene; schlaf: wie lange der Rechner seit dem Start insgesamt geschlafen hat"""
        neu = adressen and self.adressen is not None and set(adressen) != set(self.adressen)
        wach = self.schlaf is not None and schlaf - self.schlaf > 5
        if neu or wach:
            self.plan, self.stufe = [jetzt + s for s in NACH_WECHSEL], 0
        if adressen or self.adressen is None:       # ohne Netz bleibt die alte Adresse gemerkt: Kommt dieselbe wieder, war es nur ein kurzer Ausfall
            self.adressen = adressen
        self.schlaf = schlaf

    def noetig(self, jetzt, fehlt, tot, kopiert=False):
        """Warum jetzt ein Anstoß nötig ist, sonst "". fehlt: Ein gekoppeltes Gerät ist nicht erreichbar; tot: Gesendetes kommt nicht an;
        kopiert: In den letzten zwei Minuten wurde etwas kopiert, jemand wartet also womöglich darauf."""
        erster = len(self.plan) == len(NACH_WECHSEL)
        if not (fehlt or tot):
            self.stufe = 0
            if not erster:
                self.plan = []
        warum = ""
        if self.plan and jetzt >= self.plan[0]:     # der erste immer: Nach dem Aufwachen gilt oft noch als erreichbar, was längst weg ist
            self.plan = [t for t in self.plan if t > jetzt]
            warum = "wechsel"
        elif (fehlt or tot) and jetzt - self.zuletzt >= (GEDULD[0] if kopiert else GEDULD[self.stufe]):      # Jeder Anstoß verbindet auch alle anderen neu
            self.stufe = min(self.stufe + 1, len(GEDULD) - 1)
            warum = "tot" if tot else "fehlt"
        if warum:
            self.zuletzt = jetzt
        return warum


# ------------------------------------------------------------ Was das System verrät
def leitungen(texte=None):
    """TCP-Verbindungen von KDE Connect aus /proc/net/tcp: [(Zustand, fremde Adresse, eigener und fremder Anschluss, Wiederholungen)]"""
    aus = []
    if texte is None:
        texte = []
        for n in ("tcp", "tcp6"):
            try:
                texte.append(Path("/proc/net", n).read_text())
            except OSError:
                pass
    for t in texte:
        for z in t.splitlines()[1:]:
            f = z.split()
            if len(f) < 8 or f[7] != str(os.getuid()):
                continue
            (_, p1), (ip, p2) = f[1].split(":"), f[2].split(":")
            p1, p2 = int(p1, 16), int(p2, 16)
            if HAFEN in (p1, p2) and f[3] in ("01", "02"):
                try:
                    a = socket.inet_ntoa(int(ip[-8:], 16).to_bytes(4, sys.byteorder)) if len(ip) == 8 or ip[:24] == "0000000000000000FFFF0000" else ""
                except ValueError:
                    a = ""
                aus.append(("steht" if f[3] == "01" else "ruft", a, p1, p2, int(f[6], 16)))
    return aus


def tot(l):
    """Steht laut System eine Verbindung, auf der seit mehreren Sekunden nichts mehr bestätigt wird?"""
    return any(z == "steht" and n >= 5 for z, _, _, _, n in l)


def ausgesperrt(l):
    """Adressen von Geräten, die sich gemeldet haben, den Rechner aber nicht hereinlassen: Fast immer ist das die Firewall dort."""
    return {a for z, a, _, p, n in l if z == "ruft" and p == HAFEN and n >= 1 and a}


def ordner():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeconnect"


def gekoppelte():
    """Kennungen aller gekoppelten Geräte, ohne den Dienst zu wecken"""
    try:
        return set(re.findall(r"(?m)^\[(\w+)\]\s*$", (ordner() / "trusted_devices").read_text("utf-8", "replace"))) - {"General"}
    except OSError:
        return set()


def teilt_von_selbst(k):
    """Hat jemand für dieses Gerät abgeschaltet, dass Kopiertes von selbst hinübergeht?"""
    try:
        return not re.search(r"(?m)^autoShare=false\s*$", (ordner() / k / "kdeconnect_clipboard/config").read_text("utf-8", "replace"))
    except OSError:
        return True


def ausweis(daten):
    """Rundruf eines Geräts: {id, name, art, hafen} oder None. Der Inhalt kommt aus dem Netz, jeder könnte ihn schicken."""
    try:
        j = json.loads(daten.decode("utf-8"))
        b = j["body"]
        k, name = str(b["deviceId"]), str(b.get("deviceName", ""))
        if j["type"] != "kdeconnect.identity" or not re.fullmatch(r"[\w-]{1,64}", k):
            return None
        return {"id": k.replace("-", "_"), "name": "".join(z for z in name if z.isprintable())[:40], "art": str(b.get("deviceType", ""))[:20]}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def horcher():
    """Hört nur Rundrufe mit. Die Bindung an die Rundrufadresse sorgt dafür, dass dem Dienst nichts weggeschnappt wird, was an ihn allein gerichtet ist."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM | socket.SOCK_CLOEXEC | socket.SOCK_NONBLOCK)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((RUNDRUF, HAFEN))
        return s
    except OSError:
        s.close()
        return None


def wer_sperrt(ohr, gehoert=None):
    """Namen oder Adressen der Geräte, die sich melden, diesen Rechner aber nicht hereinlassen. gehoert: {Kennung: Ausweis mit ip}, wird ergänzt"""
    gehoert = {} if gehoert is None else gehoert
    for _ in range(50 if ohr else 0):
        try:
            daten, (ip, _p) = ohr.recvfrom(65535)
        except OSError:
            break
        if a := ausweis(daten):
            gehoert[a["id"]] = {**a, "ip": ip, "wann": time.monotonic()}
    namen = {a["ip"]: a["name"] for a in gehoert.values()}
    return sorted(namen.get(ip) or ip for ip in ausgesperrt(leitungen()))


def im_eigenen_netz(ip, text=None):
    """Gehört die Adresse zu einem Netz, an dem der Rechner selbst hängt? Den Absender eines Rundrufs kann jeder fälschen."""
    try:
        wert = int.from_bytes(socket.inet_aton(ip), sys.byteorder)
        zeilen = (Path("/proc/net/route").read_text() if text is None else text).splitlines()[1:]
        for z in zeilen:
            _, ziel, weiter, _, _, _, _, maske = z.split()[:8]
            if int(weiter, 16) == 0 and int(maske, 16) and wert & int(maske, 16) == int(ziel, 16):
                return True
    except (OSError, ValueError):
        pass
    return False


def merkliste():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona/geraete.json"


def adressbuch():
    """{Kennung: zuletzt gesehene Adresse}"""
    try:
        d = json.loads(merkliste().read_text("utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------ Dienst
def stosse_an(bus, dazu=(), bleibt=False, warte=time.sleep):
    """Lässt den Dienst neu rufen, zusätzlich zum Rundruf gezielt an bekannte Adressen: Manche WLANs verschlucken Rundrufe.
    Der Dienst kennt dafür nur seine Geräteliste. Mit „bleibt“ stehen die Adressen auf Dauer darin (von Hand eingetragen), sonst nur für diesen Ruf."""
    from gi.repository import GLib

    from . import handy

    def setze(liste):
        handy.rufe(bus, "", "org.freedesktop.DBus.Properties", "Set", GLib.Variant("(ssv)", (handy.RUFNAME, "customDevices", GLib.Variant("as", liste))))
    alt = neu = None
    if dazu:
        try:
            alt = handy.alles(bus, "", handy.RUFNAME).get("customDevices")
            if alt is not None and (neu := [a for a in dazu if a not in alt]):
                setze(alt + neu)
        except GLib.Error:
            neu = None        # ältere Fassungen kennen das nicht
    try:
        handy.rufe(bus, "", handy.RUFNAME, "forceOnNetworkChange", None, 8000)
        if neu and not bleibt:
            warte(1)          # der Dienst ruft erst kurz danach
    finally:
        if neu and not bleibt:
            jetzt = handy.alles(bus, "", handy.RUFNAME).get("customDevices")
            setze([a for a in alt if jetzt is None or a in jetzt] + [a for a in jetzt or [] if a not in alt and a not in neu])


class Halter(threading.Thread):
    """Läuft neben der Oberfläche. Ohne gekoppelte Geräte sieht er nur alle paar Sekunden nach einer Datei."""

    def __init__(self, will=lambda: True, darf_starten=lambda: True, kopiertes=lambda: "", uhr=time.monotonic):
        super().__init__(daemon=True, name="verbindung")
        self.will, self.darf_starten, self.kopiertes, self.uhr = will, darf_starten, kopiertes, uhr
        self.regler, self.halt = Regler(), threading.Event()
        self.bus = self.ohr = None
        self.gefragt, self.lief, self.starts, self.stumm = -1e9, False, [], 0
        self.fehlt, self.eingerichtet, self.beantwortet = False, set(), {}

    def run(self):
        while not self.halt.is_set():
            try:
                self.runde()
            except Exception as f:      # noqa: BLE001 – ein Fehler hier darf nie die Oberfläche mitreißen
                print("rastona: Verbindung:", type(f).__name__, f, file=sys.stderr)
                self.halt.wait(SCHRITT)

    def schliesse(self):
        self.halt.set()

    def runde(self):
        kennt = gekoppelte() if self.will() else set()
        if not kennt:
            if self.ohr:
                self.ohr.close()
                self.ohr = None
            self.halt.wait(SCHRITT)
            return
        self.ohr = self.ohr or horcher()
        if self.lausche(kennt):
            return
        from . import handyweb
        jetzt = self.uhr()
        self.regler.netz(jetzt, [a for _, a in handyweb.adressen()], time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic())
        if jetzt - self.gefragt >= FRAGE or self.regler.plan:
            self.gefragt = jetzt
            if not self.frage(kennt):
                return
        if warum := self.regler.noetig(jetzt, self.fehlt, tot(leitungen()), bool(self.kopiertes())):
            wem = kennt if warum == "tot" else set(self.fehlende)
            self.stosse(kennt, warum)
            self.schicke_nach(kennt, wem)

    def schicke_nach(self, kennt, wem):
        """Was in eine tote Leitung kopiert wurde, holt der Dienst nicht nach, und beim Neuverbinden geht es manchmal unter. Deshalb geht es danach noch einmal los."""
        from gi.repository import GLib

        from . import handy
        if not wem or not self.kopiertes():
            return
        self.halt.wait(2.5)
        if not (text := self.kopiertes()) or not self.frage(kennt):
            return
        for k in wem - self.fehlende:
            if not teilt_von_selbst(k):
                continue
            try:
                handy.rufe(self.bus, f"/devices/{k}/clipboard", handy.GERAET + ".clipboard", "sendClipboard", GLib.Variant("(s)", (text,)))
            except GLib.Error:
                pass        # Teilen ist für dieses Gerät ausgeschaltet

    def verbunden(self):
        from gi.repository import Gio
        self.bus = self.bus or Gio.bus_get_sync(Gio.BusType.SESSION)
        return self.bus

    def lausche(self, kennt):
        """Wartet einen Schritt lang auf Rundrufe und beantwortet die eigener Geräte, zu denen noch keine Verbindung steht. Wahr, wenn er angestoßen hat."""
        if not self.ohr:
            self.halt.wait(SCHRITT)
            return False
        if not select.select([self.ohr], [], [], SCHRITT)[0]:
            return False
        gesehen = {}
        for _ in range(50):
            try:
                daten, (ip, _p) = self.ohr.recvfrom(65535)
            except OSError:
                break
            if (a := ausweis(daten)) and a["id"] in kennt and im_eigenen_netz(ip):
                gesehen[a["id"]] = ip
        jetzt = self.uhr()
        neu = {k: ip for k, ip in gesehen.items() if jetzt - self.beantwortet.get(k, -1e9) >= 10}
        if not neu:
            self.halt.wait(.2)          # Wer das Netz mit Rundrufen flutet, soll den Rechner nicht beschäftigen
            return False
        self.halt.wait(.7)              # meist verbindet der Dienst sich von selbst
        self.beantwortet |= {k: jetzt for k in neu}
        if self.frage(kennt) and (offen := {k: ip for k, ip in neu.items() if k in self.fehlende}):
            self.stosse(kennt, "ruf", offen)
            self.schicke_nach(kennt, set(offen))
            return True
        return False

    fehlende = frozenset()

    def frage(self, kennt):
        """Fragt den Dienst nach dem Stand. Falsch, wenn er nicht läuft oder hängt."""
        from gi.repository import GLib

        from . import handy, handyhilfe
        bus = self.verbunden()
        if not handyhilfe.name_da(bus, handy.DIENST):
            if self.lief and self.darf_starten():       # war da und ist weg: abgestürzt. Höchstens dreimal je Stunde, sonst ist etwas Größeres kaputt.
                jetzt = self.uhr()
                self.starts = [t for t in self.starts if jetzt - t < 3600]
                if len(self.starts) < 3:
                    self.starts.append(jetzt)
                    print("rastona: KDE Connect ist weg und wird neu gestartet", file=sys.stderr)
                    bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "StartServiceByName", GLib.Variant("(su)", (handy.DIENST, 0)), None, 0, 15000)
            return False
        self.lief = True
        try:
            da = set(handy.rufe(bus, "", handy.RUFNAME, "devices", GLib.Variant("(bb)", (True, True)), 8000)[0])
            self.stumm = 0
        except GLib.Error as f:
            if f.matches(GLib.quark_from_string("g-io-error-quark"), 24):       # Zeit abgelaufen
                self.stumm += 1
                if self.stumm >= 3:
                    self.stumm = 0
                    self.beende_haenger(bus)
            return False
        self.fehlende = kennt - da
        self.fehlt = bool(self.fehlende)
        for k in da - self.eingerichtet:
            self.eingerichtet.add(k)
            handy.richte_geraet(bus, k)
        self.merke(da)
        return True

    def beende_haenger(self, bus):
        """Der Dienst antwortet seit drei Anfragen nicht. Beendet wird nur er; danach startet ihn die nächste Frage neu."""
        from gi.repository import GLib

        from . import handy
        try:
            nr = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (handy.DIENST,)), None, 0, 2000).unpack()[0]
            if Path(f"/proc/{nr}/comm").read_text().startswith("kdeconnectd") and self.darf_starten():
                print("rastona: KDE Connect antwortet nicht und wird neu gestartet", file=sys.stderr)
                os.kill(nr, signal.SIGKILL)
        except (GLib.Error, OSError):
            pass

    def merke(self, da):
        """Bei genau einem erreichbaren Gerät und einer Leitung ist klar, welche Adresse zu ihm gehört; sonst zählen nur Rundrufe."""
        orte = {a for z, a, *_ in leitungen() if z == "steht" and a}
        if len(da) == len(orte) == 1:
            self.notiere({next(iter(da)): next(iter(orte))})

    def notiere(self, neu):
        """Merkt sich Adressen gekoppelter Geräte"""
        buch = adressbuch()
        if all(buch.get(k) == ip for k, ip in neu.items()):
            return
        from . import einstellungen
        buch |= neu
        kennt = gekoppelte()
        buch = {k: v for k, v in buch.items() if k in kennt}
        try:
            merkliste().parent.mkdir(parents=True, exist_ok=True)
            einstellungen.sichere(merkliste(), buch)
        except OSError as f:
            print("rastona:", f, file=sys.stderr)

    def stosse(self, kennt, warum, gesehen=None):
        from gi.repository import GLib
        if gesehen:
            self.notiere(gesehen)
        self.regler.zuletzt, self.gefragt = self.uhr(), -1e9        # gleich danach nachsehen, ob es geholfen hat
        try:
            stosse_an(self.verbunden(), [ip for k, ip in adressbuch().items() if k in kennt], warte=self.halt.wait)
        except GLib.Error as f:
            print("rastona: KDE Connect:", f.message, file=sys.stderr)
