"""Bildschirmzeit für Kinder: ein kleiner Dienst des Systems, der Tageszeit und Schlafenszeit durchsetzt.

Er zählt mit, was systemd-logind meldet, und gilt deshalb in jeder Oberfläche, nicht nur in Rastona. Ist die Zeit um, holt er das
Anmeldebild nach vorn; die Programme des Kindes bleiben offen. Geht das nicht, meldet er das Kind ab.

Drei Regeln gegen das Aussperren: Wer den Rechner verwalten darf, bekommt nie eine Grenze. Grenzen gelten nur, solange ein
Konto ohne Grenze und ein Zugang zur Verwaltung übrig bleiben. Und was der Dienst nicht lesen oder verstehen kann, gilt als
„keine Grenze“.

Läuft als root und benutzt deshalb nichts aus dem Rest von Rastona, nur die Standardbibliothek und PyGObject.

  rastona kinderzeit                          wer heute wie viel Zeit hat
  sudo rastona kinderzeit mehr NAME MINUTEN   Zeit nachlegen; 0 nimmt alles für heute Nachgelegte zurück
  sudo rastona kinderzeit aus [NAME]          Grenzen ausschalten, ohne Namen für alle
"""
import fcntl
import grp
import json
import os
import pwd
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

REGELN = Path("/etc/rastona/kinderzeit.json")
STAND = Path("/var/lib/rastona-kinderzeit/stand.json")
LAUF = Path("/run/rastona-kinderzeit")        # je Kind eine Datei NUMMER.json für die Anzeige, dazu Aufträge der Eltern
DIENST = "rastona-kinderzeit.service"
VERWALTER = ("root", "sudo", "wheel", "admin")
TAKT = 5            # Sekunden zwischen zwei Blicken auf die Uhr
FRIST = 30          # so lange bleibt nach dem Ende noch zum Speichern
BITTE = 60          # so lange darf ein Kind nach dem Ende wieder herein, damit ein Elternteil Zeit nachlegen kann …
BITTEN = 3          # … und so oft am Tag
GEDULD = 20         # klappt der Wechsel zum Anmeldebild so lange nicht, wird abgemeldet
HERRENLOS = 3       # so viele Blicke lang darf der Bildschirm keiner Sitzung gehören
ANLAUF = 10         # so lange braucht eine Oberfläche nach der Anmeldung, bis sie Meldungen zeigen kann
WARNUNGEN = (10, 5, 1)
ZEIT = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MEHR = 240          # höchstens so viele Minuten auf einmal
KURZ = 60           # … und so viele mit der Passwortfrage „Zeit nachlegen“
UMBRUCH = 1800      # so lange vor Mitternacht zählt schon mit, was der nächste Tag erlaubt
# Anmeldungen ohne Mensch davor. Den Namen des Anmeldedienstes trägt das System ein; die Klasse einer Sitzung („background“) kann
# ein Konto unter Umständen selbst bestimmen (~/.pam_environment) und taugt deshalb nicht zum Aussortieren.
OHNE_MENSCH = ("cron", "crond", "anacron", "atd", "systemd-user")


# ---------------------------------------------------------------- Regeln
def pruefe_konto(k):
    """Gibt die Regeln eines Kindes geprüft zurück oder meldet einen ValueError. Montag ist 0.

    minuten: je Tag 0 bis 1439 oder None (ohne Grenze); schlaf: je Abend [von, bis] oder None."""
    if not isinstance(k, dict) or not isinstance(k.get("an"), bool):
        raise ValueError("Die Angaben sind unvollständig.")
    minuten, schlaf = k.get("minuten"), k.get("schlaf")
    if not isinstance(minuten, list) or not isinstance(schlaf, list) or len(minuten) != 7 or len(schlaf) != 7:
        raise ValueError("Es braucht Angaben für sieben Tage.")
    for m in minuten:
        if m is not None and (type(m) is not int or not 0 <= m < 1440):
            raise ValueError(f"So viele Minuten hat kein Tag: {m}")
    for s in schlaf:
        if s is not None and (not isinstance(s, list) or len(s) != 2 or not all(isinstance(t, str) and ZEIT.fullmatch(t) for t in s) or s[0] == s[1]):
            raise ValueError(f"Diese Schlafenszeit geht nicht: {s}")
    return {"an": k["an"], "minuten": list(minuten), "schlaf": [s and list(s) for s in schlaf]}


def lies_json(pfad):
    try:
        d = json.loads(Path(pfad).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def lies_regeln(pfad=None):
    """Alle gültigen Regeln. Unlesbares fehlt; dann gilt für dieses Konto keine Grenze."""
    konten = lies_json(pfad or REGELN).get("konten")
    aus = {}
    for name, k in (konten.items() if isinstance(konten, dict) else ()):
        try:
            aus[name] = pruefe_konto(k)
        except ValueError as f:
            print(f"kinderzeit: Regeln für {name} gelten nicht: {f}", file=sys.stderr, flush=True)
    return aus


def schreibe(pfad, daten, rechte=0o644):
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    nr, neu = tempfile.mkstemp(dir=pfad.parent, prefix=".neu-")
    try:
        with os.fdopen(nr, "w", encoding="utf-8") as f:
            os.fchmod(f.fileno(), rechte)
            json.dump(daten, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(neu, pfad)
    except BaseException:
        os.unlink(neu)
        raise


def verwalter(p):
    """Darf diese Person den Rechner verwalten?"""
    try:
        gruppen = os.getgrouplist(p.pw_name, p.pw_gid)
    except OSError:
        return True
    for g in gruppen:
        try:
            if grp.getgrgid(g).gr_name in VERWALTER:
                return True
        except KeyError:
            pass
    return p.pw_uid == 0


def person(p):
    """Ein Konto für einen Menschen, keines für einen Dienst."""
    return 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(("nologin", "false"))


def begrenzbar(p):
    """Nur gewöhnliche Konten ohne Verwaltungsrechte dürfen eine Grenze haben. Sonst käme womöglich niemand mehr heran."""
    return person(p) and not verwalter(p)


def gesperrte(pfad="/etc/shadow", heute=None):
    """Namen aller Konten, die sich nicht mit einem Passwort anmelden können. Ohne root ist das unbekannt, dann leer."""
    heute = time.time() // 86400 if heute is None else heute
    aus = set()
    try:
        zeilen = Path(pfad).read_text("utf-8", "replace").splitlines()
    except OSError:
        return aus
    for z in zeilen:
        f = z.split(":") + [""] * 8
        if f[1].startswith(("!", "*")) or f[7].isdecimal() and int(f[7]) <= heute:
            aus.add(f[0])
    return aus


def ohne_ausweg(begrenzt, konten=None, zu=None, verwaltet=verwalter):
    """Warum es nicht geht, genau diese Konten (Namen) zu begrenzen; leer, wenn sich niemand aussperrt.

    Übrig bleiben müssen ein Konto ohne Grenze, mit dem man sich anmelden kann, und jemand, der die Grenze wieder ausschalten
    darf: eine Person mit Verwaltungsrechten oder root mit eigenem Passwort (so bei Debian und openSUSE üblich)."""
    konten = pwd.getpwall() if konten is None else konten
    zu = gesperrte() if zu is None else zu
    frei = [p for p in konten if person(p) and p.pw_name not in begrenzt and p.pw_name not in zu]
    if not frei:
        return "Dann bliebe kein Konto ohne Grenze übrig, und niemand käme mehr an den Rechner. Lege zuerst ein eigenes Konto für das Kind an."
    if any(verwaltet(p) for p in frei) or any(p.pw_uid == 0 and p.pw_name not in zu for p in konten):
        return ""
    return "Kein anderes Konto könnte die Grenze wieder ausschalten. Es braucht zuerst ein Konto mit Verwaltungsrechten und Passwort."


def konto(name):
    try:
        return pwd.getpwnam(name)
    except KeyError:
        return None


# ---------------------------------------------------------------- Rechnen
def uhrzeit(tag, text):
    h, m = text.split(":")
    return datetime(tag.year, tag.month, tag.day, int(h), int(m))


def naechte(regel, jetzt):
    """Die Schlafenszeiten rund um jetzt als (Beginn, Ende). Eine Nacht gehört zu dem Tag, an dem sie beginnt."""
    for n in range(-1, 8):
        tag = jetzt.date() + timedelta(days=n)
        s = regel["schlaf"][tag.weekday()]
        if s:
            von, bis = uhrzeit(tag, s[0]), uhrzeit(tag, s[1])
            yield von, bis if bis > von else bis + timedelta(days=1)


def leer():
    return {"benutzt": 0.0, "dazu": 0.0, "bitten": 0}


def lage(regel, heute, frei_bis, jetzt):
    """Wie es um ein Kind steht: rest in Sekunden (None = ohne Grenze), grund („zeit“ oder „schlaf“) und bis (Ende der Schlafenszeit).

    heute: benutzt, dazu (nachgelegt) in Sekunden. frei_bis: bis dahin gilt keine Grenze, weil ein Elternteil es so wollte."""
    minuten = regel["minuten"][jetzt.weekday()]
    konto_ = None if minuten is None else max(0.0, minuten * 60 + heute["dazu"] - heute["benutzt"])
    mitternacht = (datetime(jetzt.year, jetzt.month, jetzt.day) + timedelta(days=1) - jetzt).total_seconds()
    if mitternacht <= UMBRUCH and (konto_ is None or konto_ >= mitternacht):    # reicht über den Tag hinaus: Dann entscheidet der nächste
        morgen = regel["minuten"][(jetzt.weekday() + 1) % 7]
        konto_ = None if morgen is None else mitternacht + morgen * 60
    frei = max(0.0, (frei_bis - jetzt).total_seconds()) if frei_bis else 0.0
    ab, bett, bis = jetzt + timedelta(seconds=frei), None, None
    for von, ende in naechte(regel, jetzt):
        if ende > ab:
            wann = max(0.0, (von - jetzt).total_seconds(), frei)
            if bett is None or wann < bett:
                bett, bis = wann, ende
    grenzen = [g for g in (konto_, bett) if g is not None]
    if not grenzen:
        return {"rest": None, "grund": "", "bis": ""}
    rest = max(frei, min(grenzen))
    grund = "schlaf" if bett is not None and (konto_ is None or bett <= konto_ or bett <= rest) else "zeit"
    return {"rest": rest, "grund": grund, "bis": bis.strftime("%H:%M") if grund == "schlaf" else ""}


def lege_nach(regel, heute, frei_bis, jetzt, minuten):
    """Ab jetzt so viele Minuten mehr als bisher, auch über die Schlafenszeit hinaus. Gibt (heute, frei_bis) neu zurück."""
    if minuten == 0:
        return {**heute, "dazu": 0.0}, None
    alt = lage(regel, heute, frei_bis, jetzt)["rest"]
    if alt is None or alt > 86400:
        return heute, frei_bis
    ziel = alt + minuten * 60
    neu = dict(heute)
    voll = regel["minuten"][jetzt.weekday()]
    if voll is not None:
        neu["dazu"] += max(0.0, ziel - (voll * 60 + heute["dazu"] - heute["benutzt"]))     # auch wer schon darüber liegt, bekommt die vollen Minuten
    ende = jetzt + timedelta(seconds=ziel)
    knapp = lage(regel, neu, frei_bis, jetzt)["rest"]
    if knapp is not None and knapp < ziel - 1 or ende.date() != jetzt.date():
        frei_bis = ende
    return neu, frei_bis


def dauer(sekunden):
    m = max(0, int(-(-sekunden // 60)))
    if m < 60:
        return "1 Minute" if m == 1 else f"{m} Minuten"
    return f"{m // 60} Std." + (f" {m % 60} Min." if m % 60 else "")


def worte(l):
    """Titel und Text für die Meldung an das Kind."""
    schlaf = l["grund"] == "schlaf"
    if l["rest"] <= 0:
        return ("Schlafenszeit" if schlaf else "Deine Zeit für heute ist um",
                (f"Ab {l['bis']} Uhr geht es weiter." if schlaf else "Morgen geht es weiter.") + " Speichere jetzt. Gleich kommt das Anmeldebild, deine Programme bleiben offen.")
    return (f"Noch {dauer(l['rest'])}", "Dann ist Schlafenszeit. Speichere rechtzeitig." if schlaf else "Dann ist deine Zeit für heute um. Speichere rechtzeitig.")


# ---------------------------------------------------------------- Dienst
def wartet_auf_anmeldung(proc=Path("/proc"), vorn=Path("/sys/class/tty/tty0/active")):
    """Steht im Vordergrund eine leere Textkonsole, die nach dem Namen fragt?"""
    try:
        geraet = os.makedev(4, int(vorn.read_text().strip().removeprefix("tty")))
    except (OSError, ValueError):
        return False
    for d in proc.iterdir():
        if d.name.isdecimal():
            try:
                name, rest = (d / "stat").read_text("utf-8", "replace").split("(", 1)[1].rsplit(")", 1)
                if name.endswith("getty") and int(rest.split()[4]) == geraet and d.stat().st_uid == 0:
                    return True
            except (OSError, ValueError, IndexError):
                pass        # inzwischen beendet
    return False


class Anmeldungen:
    """Wer gerade am Rechner sitzt, und wie er zum Anmeldebild kommt: logind und das Anmeldeprogramm über D-Bus."""
    LOGIN = "org.freedesktop.login1"
    SCHIRM = "org.freedesktop.DisplayManager"

    def __init__(self):
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        self.herrenlos = 0      # so viele Blicke lang gehörte der Bildschirm schon keiner Sitzung

    def ruf(self, name, pfad, schnitt, was, werte=None):
        return self.bus.call_sync(name, pfad, schnitt, was, werte, None, self.Gio.DBusCallFlags.NONE, 5000, None).unpack()

    def alle(self):
        """Sitzungen im Vordergrund oder aus der Ferne: [{id, uid, bild, desktop}]

        Klasse und Konsolennummer einer Sitzung können gefälscht sein (siehe OHNE_MENSCH). Deshalb zählt jede Klasse. Und gehört der
        Bildschirm länger keiner Sitzung, zählen auch die, die sich als „im Hintergrund“ ausgeben."""
        aus, hinten, vorn = [], [], False
        for nr, uid, _name, _platz, pfad in self.ruf(self.LOGIN, "/org/freedesktop/login1", self.LOGIN + ".Manager", "ListSessions")[0]:
            try:
                e = self.ruf(self.LOGIN, pfad, "org.freedesktop.DBus.Properties", "GetAll", self.GLib.Variant("(s)", (self.LOGIN + ".Session",)))[0]
            except self.GLib.Error:
                continue        # inzwischen abgemeldet
            am_platz = e.get("Seat", ("",))[0] == "seat0"
            vorn = vorn or am_platz and bool(e.get("Active"))
            if e.get("Service") in OHNE_MENSCH:
                continue
            s = {"id": nr, "uid": uid, "bild": e.get("Type") in ("x11", "wayland", "mir") and not e.get("Remote"), "desktop": e.get("Desktop", "")}
            if e.get("State") == "active":
                aus.append(s)
            elif e.get("State") == "online" and am_platz:
                hinten.append(s)
        self.herrenlos = 0 if vorn or not hinten or wartet_auf_anmeldung() else self.herrenlos + 1
        return aus + hinten if self.herrenlos >= HERRENLOS else aus       # beim Wechsel ist der Platz kurz leer, das zählt nicht

    def anmeldebild(self):
        """Holt das Anmeldebild nach vorn (LightDM, SDDM). Gibt False zurück, wenn das Anmeldeprogramm es nicht kann."""
        try:
            for platz in self.ruf(self.SCHIRM, "/org/freedesktop/DisplayManager", "org.freedesktop.DBus.Properties", "Get",
                                  self.GLib.Variant("(ss)", (self.SCHIRM, "Seats")))[0]:
                kann = self.ruf(self.SCHIRM, platz, "org.freedesktop.DBus.Properties", "Get", self.GLib.Variant("(ss)", (self.SCHIRM + ".Seat", "CanSwitch")))[0]
                if kann:
                    self.ruf(self.SCHIRM, platz, self.SCHIRM + ".Seat", "SwitchToGreeter")
                    return True
        except self.GLib.Error as f:
            print("kinderzeit: Anmeldebild:", f.message, file=sys.stderr, flush=True)
        return False

    def abmelden(self, nr):
        try:
            self.ruf(self.LOGIN, "/org/freedesktop/login1", self.LOGIN + ".Manager", "TerminateSession", self.GLib.Variant("(s)", (nr,)))
        except self.GLib.Error as f:
            print("kinderzeit: Abmelden:", f.message, file=sys.stderr, flush=True)

    def melde(self, p, titel, text, wichtig):
        """Meldung in der Sitzung des Kindes, mit dessen Rechten. In Rastona meldet sich die Oberfläche selbst."""
        weg = f"/run/user/{p.pw_uid}/bus"
        befehl = shutil.which("gdbus")
        if befehl and os.path.exists(weg):
            v = self.GLib.Variant
            try:
                subprocess.Popen([befehl, "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
                                  "--method", "org.freedesktop.Notifications.Notify", v("s", "Kinderzeit").print_(False), "uint32 0", v("s", "alarm-symbolic").print_(False),
                                  v("s", titel).print_(False), v("s", text).print_(False), "@as []", "{'urgency': <byte %d>}" % (2 if wichtig else 1), "int32 20000"],
                                 user=p.pw_uid, group=p.pw_gid, extra_groups=[], cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 env={"DBUS_SESSION_BUS_ADDRESS": f"unix:path={weg}", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
            except OSError as f:
                print("kinderzeit: Meldung:", f, file=sys.stderr, flush=True)


class Waechter:
    def __init__(self, anmeldungen, regeln=REGELN, stand=STAND, lauf=LAUF, uhr=datetime.now, takt=time.monotonic, nachsehen=konto, darf=begrenzbar, ausweg=ohne_ausweg):
        self.a, self.regelpfad, self.standpfad, self.lauf, self.uhr, self.takt, self.nachsehen, self.darf = anmeldungen, regeln, Path(stand), Path(lauf), uhr, takt, nachsehen, darf
        self.ausweg, self.gefahr, self.geprueft = ausweg, "", None      # warum gerade gar keine Grenze gelten darf
        self.kinder = {}            # Name -> {"tage": {"2026-12-26": {benutzt, dazu, bitten}}, "frei_bis": Zeitpunkt oder None}
        self.jetzt = {}             # Name -> was nur diesen Lauf betrifft: Fristen, Versuche, gezeigte Warnungen
        self.regeln, self.regelmarke = {}, None
        self.zuletzt = None
        self.gesichert, self.geaendert = 0.0, False
        for name, k in lies_json(self.standpfad).items():
            try:
                frei = datetime.fromisoformat(k["frei_bis"]) if k.get("frei_bis") else None
                tage = {datetime.fromisoformat(t).date().isoformat(): {"benutzt": float(d["benutzt"]), "dazu": float(d["dazu"]), "bitten": int(d["bitten"])} for t, d in k["tage"].items()}
                self.kinder[name] = {"tage": tage, "frei_bis": frei}
            except (KeyError, TypeError, ValueError, AttributeError):
                print(f"kinderzeit: Der Stand von {name} ist unlesbar und beginnt neu.", file=sys.stderr, flush=True)

    def lies_regeln(self):
        try:
            s = os.stat(self.regelpfad)
            marke = (s.st_mtime_ns, s.st_ino)
        except OSError:
            marke = None
        if marke != self.regelmarke:
            self.regelmarke, self.regeln, self.geprueft = marke, lies_regeln(self.regelpfad) if marke else {}, None

    def pruefe_ausweg(self, t):
        """Konten können sich auch nach dem Einschalten ändern. Kommt sonst niemand mehr herein, gilt keine Grenze."""
        if self.geprueft is None or t - self.geprueft >= 60:
            alt, self.geprueft = self.gefahr, t
            begrenzt = {n for n, k in self.regeln.items() if k["an"]}
            self.gefahr = self.ausweg(begrenzt) if begrenzt else ""
            if self.gefahr and self.gefahr != alt:
                print("kinderzeit: Es gilt keine Grenze.", self.gefahr, file=sys.stderr, flush=True)

    def kind(self, name):
        return self.kinder.setdefault(name, {"tage": {}, "frei_bis": None})

    def tag(self, name, jetzt):
        """Jeder Tag zählt für sich. Wird die Uhr verstellt und wieder richtig, ist die verbrauchte Zeit noch bekannt."""
        tage = self.kind(name)["tage"]
        heute = tage.setdefault(jetzt.date().isoformat(), leer())
        while len(tage) > 14:
            del tage[max(tage, key=lambda t: abs((datetime.fromisoformat(t).date() - jetzt.date()).days))]
        return heute

    def auftraege(self, jetzt):
        """Zeit nachlegen: Die Aufträge schreibt nur root (nach der Passwortfrage)."""
        for d in sorted((self.lauf / "auftrag").glob("*.json")):
            a = lies_json(d)
            name, minuten = a.get("name"), a.get("minuten")
            if name in self.regeln and type(minuten) is int and 0 <= minuten <= MEHR:
                k = self.kind(name)
                self.tag(name, jetzt)
                k["tage"][jetzt.date().isoformat()], k["frei_bis"] = lege_nach(self.regeln[name], self.tag(name, jetzt), k["frei_bis"], jetzt, minuten)
                if name in self.jetzt:
                    self.jetzt[name].update(gewarnt=10 ** 6, ende=None, versuch=None)
                self.gesichert = 0.0
                self.geaendert = True
            d.unlink(missing_ok=True)

    def schritt(self):
        jetzt, t = self.uhr(), self.takt()
        # Im Schlaf des Rechners steht die Uhr takt still. Ein Aussetzer des Dienstes zählt höchstens eine halbe Minute.
        vergangen = 0.0 if self.zuletzt is None else min(30.0, max(0.0, t - self.zuletzt))
        self.zuletzt = t
        self.lies_regeln()
        self.pruefe_ausweg(t)
        self.auftraege(jetzt)
        sitzungen = self.a.alle() if self.regeln else []
        gezeigt = set()
        for name, regel in self.regeln.items():
            p = self.nachsehen(name)
            if not regel["an"] or self.gefahr or p is None or not self.darf(p):
                self.jetzt.pop(name, None)
                continue
            eigene = [s for s in sitzungen if s["uid"] == p.pw_uid]
            heute = self.tag(name, jetzt)
            frei = self.kind(name)["frei_bis"]
            if frei and not -timedelta(days=1) < frei - jetzt < timedelta(days=2):      # vorbei, oder die Uhr ging falsch
                self.kind(name)["frei_bis"] = None
            if eigene and vergangen:
                heute["benutzt"] += vergangen
                self.geaendert = True
            l = lage(regel, heute, self.kind(name)["frei_bis"], jetzt)
            if eigene:
                self.begleite(name, p, eigene, heute, l, t)
            else:
                self.jetzt.pop(name, None)
            minuten = regel["minuten"][jetzt.weekday()]
            self.zeige(p.pw_uid, {**l, "name": name, "da": bool(eigene), "benutzt": round(heute["benutzt"]), "dazu": round(heute["dazu"]), "minuten": minuten,
                                  "frei": bool(self.kind(name)["frei_bis"] and self.kind(name)["frei_bis"] > jetzt),
                                  "rest": None if l["rest"] is None else round(l["rest"])})
            gezeigt.add(f"{p.pw_uid}.json")
        for d in self.lauf.glob("*.json"):
            if d.stem.isdecimal() and d.name not in gezeigt:
                d.unlink(missing_ok=True)
        if self.geaendert and (t - self.gesichert >= 60 or not self.gesichert):
            self.sichere(t)

    def begleite(self, name, p, sitzungen, heute, l, t):
        """Warnt vorher und beendet, wenn die Zeit um ist."""
        neu = name not in self.jetzt
        j = self.jetzt.setdefault(name, {"gewarnt": 10 ** 6, "ende": None, "versuch": None, "ab": t + ANLAUF})
        if l["rest"] is None or l["rest"] > 0:
            j["ende"] = j["versuch"] = None
            if l["rest"] is not None:
                stufe = min((w for w in WARNUNGEN if l["rest"] <= w * 60), default=None)
                if stufe is None:
                    j["gewarnt"] = 10 ** 6
                elif stufe < j["gewarnt"] and t >= j["ab"]:
                    j["gewarnt"] = stufe
                    self.melde(p, sitzungen, l, stufe == 1)
            return
        if j["ende"] is None:
            if not neu:
                frist = FRIST
            elif heute["bitten"] < BITTEN:      # wieder angemeldet, obwohl die Zeit um ist: kurz Gelegenheit, um mehr Zeit zu bitten
                heute["bitten"] += 1
                self.geaendert = True
                frist = BITTE
            else:
                frist = 0
            j["ende"], j["gewarnt"] = t + frist, 1
        if j["gewarnt"] and j["ab"] <= t < j["ende"]:
            j["gewarnt"] = 0
            self.melde(p, sitzungen, l, True)
        if t < j["ende"]:
            return
        if j["versuch"] is None:
            j["versuch"] = t
        ueberzogen = t - j["versuch"] >= GEDULD
        bild = [s for s in sitzungen if s["bild"]]
        for s in sitzungen:
            if not s["bild"] or ueberzogen:
                self.a.abmelden(s["id"])
        if bild and not ueberzogen and not self.a.anmeldebild():
            for s in bild:
                self.a.abmelden(s["id"])

    def melde(self, p, sitzungen, l, wichtig):
        if any(s["bild"] and s["desktop"].lower() != "rastona" for s in sitzungen):
            self.a.melde(p, *worte(l), wichtig)

    def zeige(self, uid, daten):
        """Der Stand für die Anzeige. Er steht in /run, das kostet keine Schreibvorgänge auf der Platte."""
        d = self.lauf / f"{uid}.json"
        neu = self.lauf / f".{uid}.neu"
        neu.write_text(json.dumps(daten), "utf-8")
        neu.chmod(0o644)
        neu.replace(d)

    def sichere(self, t=None):
        self.kinder = {n: k for n, k in self.kinder.items() if n in self.regeln or self.nachsehen(n)}
        schreibe(self.standpfad, {n: {"tage": k["tage"], "frei_bis": k["frei_bis"].isoformat() if k["frei_bis"] else None} for n, k in self.kinder.items()}, 0o600)
        self.gesichert, self.geaendert = t if t is not None else self.gesichert, False


def dienst():
    LAUF.mkdir(mode=0o755, exist_ok=True)
    (LAUF / "auftrag").mkdir(mode=0o700, exist_ok=True)
    w = Waechter(Anmeldungen())
    ende = []
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: ende.append(1))
    while not ende:
        try:
            w.schritt()
        except Exception as f:      # etwa logind startet gerade neu
            print(f"kinderzeit: {type(f).__name__}: {f}", file=sys.stderr, flush=True)
        for _ in range(TAKT * 2):
            if ende or any((LAUF / "auftrag").glob("*.json")):
                break
            time.sleep(.5)
    w.sichere()


# ---------------------------------------------------------------- Aufträge der Eltern (als root)
def systemctl(*was):
    return subprocess.run(["systemctl", *was], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


@contextmanager
def schloss():
    REGELN.parent.mkdir(parents=True, exist_ok=True)
    f = os.open(REGELN.parent, os.O_RDONLY)
    try:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield
    finally:
        os.close(f)


def setze(neue):
    """Übernimmt Regeln einzelner Kinder: {Name: Regeln oder None zum Entfernen}. Schaltet den Dienst passend ein oder aus."""
    geprueft = {}
    for name, k in neue.items():
        if k is not None:
            p = konto(name)
            k = pruefe_konto(k)
            if p is None and k["an"]:       # ausschalten geht immer
                raise ValueError(f"Dieses Konto gibt es nicht: {name}")
            if k["an"] and not begrenzbar(p):
                raise ValueError(f"{name} darf den Rechner verwalten. Dafür gibt es keine Grenze, sonst könnte sich jemand aussperren.")
        geprueft[name] = k
    with schloss():
        alle = {**lies_regeln(), **geprueft}
        alle = {n: k for n, k in alle.items() if k is not None}
        an = any(k["an"] for k in alle.values())
        if any(k and k["an"] for k in geprueft.values()):
            grund = ohne_ausweg({n for n, k in alle.items() if k["an"]})
            if grund:
                raise ValueError(grund)
        if an and not os.path.isdir("/run/systemd/system"):
            raise ValueError("Die Bildschirmzeit braucht systemd. Dieses Linux benutzt etwas anderes.")
        schreibe(REGELN, {"konten": alle})
        r = systemctl("enable", "--now", DIENST) if an else systemctl("disable", "--now", DIENST)
        if an and r.returncode:
            raise ValueError("Der Dienst startet nicht: " + r.stderr.strip()[-300:])


def mehr(name, minuten, hoechstens=MEHR):
    if name not in lies_regeln():
        raise ValueError(f"Für {name} gibt es keine Grenze.")
    if not 0 <= minuten <= hoechstens:
        raise ValueError(f"Auf einmal gehen höchstens {hoechstens} Minuten.")
    ort = LAUF / "auftrag"
    if not ort.is_dir():
        raise ValueError("Der Dienst läuft nicht. Dann gilt gerade auch keine Grenze.")
    d = ort / f"{time.time_ns()}.json"
    schreibe(d, {"name": name, "minuten": minuten}, 0o600)
    for _ in range(100):
        if not d.exists():
            return
        time.sleep(.1)
    d.unlink(missing_ok=True)
    raise ValueError("Der Dienst antwortet nicht.")


def uebersicht():
    regeln = lies_regeln()
    if not regeln:
        print("Für niemanden gilt eine Grenze.")
    gefahr = ohne_ausweg({n for n, k in regeln.items() if k["an"]}) if any(k["an"] for k in regeln.values()) else ""
    if gefahr:
        print("Gerade gilt keine Grenze.", gefahr)
    for name, k in regeln.items():
        p = konto(name)
        if not k["an"] or p is None:
            print(f"{name}: ausgeschaltet")
        elif not begrenzbar(p):
            print(f"{name}: keine Grenze, darf den Rechner verwalten")
        else:
            s = lies_json(LAUF / f"{p.pw_uid}.json")
            print(f"{name}: " + ("Der Dienst zählt nicht mit, deshalb gilt gerade keine Grenze." if not s else "heute ohne Grenze" if s["rest"] is None else
                                 f"noch {dauer(s['rest'])}, heute benutzt {dauer(s['benutzt'] // 60 * 60)}"))


def main(a):
    if a == ["dienst"]:
        dienst()
        return 0
    if not a:
        uebersicht()
        return 0
    if a[0] not in ("setze", "mehr", "nachlegen", "aus") or a[0] == "setze" and len(a) != 2 or a[0] in ("mehr", "nachlegen") and (len(a) != 3 or not a[2].isdecimal()) or a[0] == "aus" and len(a) > 2:
        print(__doc__.split("\n\n")[-1])
        return 1
    if os.geteuid():
        print("Das dürfen nur Eltern mit Verwaltungsrechten. Bitte sudo davorschreiben.", file=sys.stderr)
        return 1
    os.umask(0o022)
    try:
        if a[0] == "setze":
            neue = json.loads(a[1])
            if not isinstance(neue, dict):
                raise ValueError("Diese Angaben versteht Rastona nicht.")
            setze(neue)
        elif a[0] == "mehr":
            mehr(a[1], int(a[2]))
        elif a[0] == "nachlegen":       # hinter der eigenen Passwortfrage (paket/kinderzeit-mehr): nur mehr Zeit, nur wenig
            if int(a[2]) < 1:
                raise ValueError("Hier lässt sich nur Zeit nachlegen.")
            mehr(a[1], int(a[2]), KURZ)
        else:
            if len(a) == 2 and a[1] not in lies_regeln():
                raise ValueError(f"Für {a[1]} gibt es keine Grenze.")
            setze({n: {**k, "an": False} for n, k in lies_regeln().items() if len(a) == 1 or n == a[1]})
    except (ValueError, OSError) as f:
        print(f, file=sys.stderr)
        return 2
    return 0


def uebersetzt():
    """Diese Datei in der Sprache des Rechners, wenn es sie gibt. Gestartet wird immer die deutsche: Umgebung und Einstellungen der aufrufenden Person zählen hier nicht."""
    hier = Path(__file__).resolve().parent
    if (hier / "sprache").exists():
        return None
    for d in ("/etc/default/locale", "/etc/locale.conf", "/etc/sysconfig/language"):
        try:
            m = re.search(r'^(?:LANG|RC_LANG)="?([a-z]{2})_', Path(d).read_text("utf-8"), re.M)
        except (OSError, ValueError):
            continue
        if m:
            wege = [hier.parent / "sprachen" / s / "rastona/kinderzeit.py" for s in ([m[1], "en"] if m[1] != "de" else [])]
            return next((w for w in wege if w.exists()), None)
    return None


if __name__ == "__main__":
    if andere := uebersetzt():
        os.execv(sys.executable, [sys.executable, "-I", "-B", str(andere), *sys.argv[1:]])
    sys.exit(main(sys.argv[1:]))
