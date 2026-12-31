"""Die Anmeldung: startet alle Bausteine in der richtigen Reihenfolge und räumt beim Abmelden auf.

Nichts davon verändert die Einstellungen anderer Oberflächen. Dateien liegen in ~/.cache/rastona,
und GNOME-Einstellungen (Hell/Dunkel für GTK 4) landen in einer eigenen dconf-Datenbank.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

import rastona

from . import anzeige, design, einstellungen, geheim, skins, werkstatt
from .einstellungen import Einstellungen
from .system import RECHTEFRAGE

HIER = rastona.WURZEL        # nicht der Ordner einer Übersetzung: Jeder Start sucht die Sprache neu aus
WEITERGEBEN = ("DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION", "XDG_SESSION_TYPE",
               "DCONF_PROFILE", "GTK_THEME", "QT_QPA_PLATFORMTHEME", "GDK_SCALE", "LANG", "LANGUAGE", "XCURSOR_SIZE", "XCURSOR_THEME",
               "XDG_DATA_DIRS")      # ohne den eigenen Ordner fänden über D-Bus gestartete Programme das Design nicht


def still(*befehl, **mehr):
    """Führt einen kurzen Befehl aus; fehlt er oder scheitert er, geht es ohne ihn weiter."""
    try:
        return subprocess.run(befehl, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=10, **mehr).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def groesse_aus_xrandr(text):
    """1 oder 2: Auf sehr feinen Bildschirmen wäre alles sonst winzig."""
    for m in re.finditer(r" connected (primary )?(\d+)x(\d+)\+\d+\+\d+.*? (\d+)mm x (\d+)mm", text):
        b, _h, mm, _ = (int(x) for x in m.groups()[1:])
        if mm > 100 and b / (mm / 25.4) >= 180 and b >= 2500:
            return 2
    return 1


def beschleunigt():
    """Malt eine Grafikkarte mit? Ohne sie (etwa in einer VM) zeigt picom mit OpenGL nur schwarze Fenster."""
    if os.environ.get("RASTONA_PICOM") in ("glx", "xrender"):     # zum Ausprobieren von Hand
        return os.environ["RASTONA_PICOM"] == "glx"
    if not shutil.which("glxinfo"):
        return any(Path("/dev/dri").glob("renderD*"))
    aus = still("glxinfo", "-B")
    return "Accelerated: yes" in aus and not re.search("llvmpipe|softpipe|swrast|SWR", aus) or "NVIDIA Corporation" in aus


class Sitzung:
    def __init__(self):
        self.teile = {}         # Name -> (Befehl, Prozess, Startzeiten)
        self.ende = False
        self.dazu = {}          # eigene Umgebungsvariablen
        self.vorher = {}        # deren Werte vor der Anmeldung
        self.beiseite = []      # im Notstart: [(Datei, wohin sie kam)]
        self.notstufe, self.notzeit = 0, 0.0
        self.log = None
        self.datenorte = os.environ.get("XDG_DATA_DIRS")

    def starte(self, name, befehl, umgebung=None):
        alt = self.teile.get(name)
        zeiten = (alt[2] if alt else [])[-4:] + [time.monotonic()]
        try:
            p = subprocess.Popen(befehl, stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log, env=umgebung)
        except OSError as e:
            print(f"rastona: {name} startet nicht: {e}", flush=True)
            return
        self.teile[name] = (befehl, p, zeiten, umgebung)

    def umgebung(self):
        e = os.environ
        e["XDG_CURRENT_DESKTOP"] = "Rastona:GTK"
        e["XDG_SESSION_DESKTOP"] = e["DESKTOP_SESSION"] = "rastona"
        e["XDG_SESSION_TYPE"] = "x11"
        e.pop("WAYLAND_DISPLAY", None)
        if shutil.which("dconf") or Path("/usr/share/dbus-1/services/ca.desrt.dconf.service").exists():
            profil = design.ordner() / "dconf-profil-rastona"
            # Geschrieben wird nur in "rastona"; alles andere liest weiter die gewohnten Einstellungen.
            design.schreibe(profil, "user-db:rastona\nuser-db:user\n")
            e["DCONF_PROFILE"] = str(profil)
        bei = str(design.ordner() / "daten")
        orte = [bei] + (e.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
        # Nicht jedes Anmeldebild nennt diese Orte; ohne sie fehlten Programme aus Flatpak und Snap im Startmenü.
        for o in (str(Path.home() / ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share", "/var/lib/snapd/desktop"):
            if o not in [x.rstrip("/") for x in orte]:
                orte.append(o)
        e["XDG_DATA_DIRS"] = ":".join(orte)

    def eigenes(self, faktor, system):
        """Mauszeiger und Sprache gelten für alles, was danach startet."""
        sprache = system.get("sprache")
        if isinstance(sprache, str) and re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}\.UTF-8", sprache):
            os.environ["LANG"] = sprache
            os.environ["LANGUAGE"] = sprache[:2]
            os.environ.pop("LC_ALL", None)
        formate = system.get("formate")
        if isinstance(formate, str) and re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}\.UTF-8", formate):
            for k in ("TIME", "NUMERIC", "MONETARY", "PAPER", "MEASUREMENT", "ADDRESS", "TELEPHONE"):
                os.environ["LC_" + k] = formate
            os.environ.pop("LC_ALL", None)
        w = design.WAHL
        if "maus.groesse" in w or "maus.bild" in w:
            groesse = w.get("maus.groesse", 24) * faktor
            os.environ["XCURSOR_SIZE"] = str(groesse)
            text = f"Xcursor.size: {groesse}\n"
            if w.get("maus.bild"):
                os.environ["XCURSOR_THEME"] = w["maus.bild"]
                text += f"Xcursor.theme: {w['maus.bild']}\n"
            still("xrdb", "-merge", input=text)
            still("xsetroot", "-cursor_name", "left_ptr")

    def geraete(self, e):
        """Tippen auf dem Touchpad, Nachtruhe des Bildschirms, mehrere Bildschirme nebeneinander."""
        for nr in re.findall(r"id=(\d+)", still("xinput", "list")):
            werte = still("xinput", "list-props", nr)
            if "libinput Tapping Enabled (" in werte:
                still("xinput", "set-prop", nr, "libinput Tapping Enabled", "1")
        gemerkt = anzeige.beim_anmelden(e, still)
        aus = still("xrandr", "--query")
        namen = re.findall(r"^(\S+) connected", aus, re.M)
        lagen = re.findall(r"^\S+ connected (?:primary )?\d+x\d+\+(\d+)\+(\d+)", aus, re.M)
        if not gemerkt and len(namen) > 1 and len(set(lagen)) < len(namen):     # sonst zeigen beide dasselbe
            innen = next((n for n in namen if n.startswith(("eDP", "LVDS", "DSI"))), namen[0])
            befehl, links = ["xrandr", "--output", innen, "--auto", "--primary"], innen
            for n in namen:
                if n != innen:
                    befehl += ["--output", n, "--auto", "--right-of", links]
                    links = n
            still(*befehl)
        elif namen and " primary " not in aus:
            still("xrandr", "--output", namen[0], "--primary")
        still("xset", "s", "600", "5")
        still("xset", "+dpms")
        still("xset", "dpms", "660", "900", "0")
        still("xsetroot", "-cursor_name", "left_ptr")
        if e["system"].get("hilfe.doppelt") in ("1", "2"):
            return int(e["system"]["hilfe.doppelt"])
        return groesse_aus_xrandr(still("xrandr", "--query"))

    def lauf(self):
        o = design.ordner()
        o.mkdir(parents=True, exist_ok=True)
        logdatei = o / "sitzung.log"
        if logdatei.exists():
            logdatei.replace(o / "sitzung.alt.log")
        self.log = open(logdatei, "w", buffering=1)
        os.dup2(self.log.fileno(), 1)
        os.dup2(self.log.fileno(), 2)
        self.umgebung()
        try:
            self.bereite_vor()
        except Exception:       # lieber eine Anmeldung mit Vorgaben als gar keine
            traceback.print_exc()
            if not self.notstart():
                raise
            try:
                self.bereite_vor()
            except Exception:
                self.lege_zurueck()
                raise
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(s, lambda *_: setattr(self, "ende", True))
        self.wache()
        self.raeume_auf()

    def notstart(self):
        """Legt beiseite, was den Start verhindern könnte: erst die Einstellungen, hilft das nicht, stattdessen die Widgets.

        Gibt False zurück, wenn nichts mehr zu versuchen ist; dann liegt alles wieder an seinem Platz.
        """
        if self.beiseite and time.monotonic() - self.notzeit > 120:     # der vorige Notstart half; was seitdem entstand, bleibt
            self.beiseite, self.notstufe = [], 0
        self.lege_zurueck()
        o = einstellungen.ordner()
        stufen = [[o / "einstellungen.json"], [o / "widgets.json", design.ordner() / "widgets.json"]]
        while self.notstufe < len(stufen):
            dateien = stufen[self.notstufe]
            self.notstufe += 1
            self.beiseite = [(d, z) for d, z in ((d, einstellungen.lege_beiseite(d)) for d in dateien if d.exists()) if z]
            if self.beiseite:
                self.notzeit = time.monotonic()
                print("rastona: Notstart ohne", ", ".join(f"{d} (liegt in {z})" for d, z in self.beiseite), flush=True)
                return True
        return False

    def lege_zurueck(self):
        for datei, ziel in self.beiseite:
            ziel.replace(datei)
        self.beiseite = []

    def bereite_vor(self):
        """Von den Einstellungen bis zu den laufenden Teilen."""
        o = design.ordner()
        e = Einstellungen()
        alle = skins.alle_skins()
        design.waehle(skins.bedienung(e, alle), e["regeln"])
        faktor = self.geraete(e)
        self.eigenes(faktor, e["system"])
        if faktor > 1:
            os.environ["GDK_SCALE"] = str(faktor)
        if not self.dazu and werkstatt.umgebungsdatei().is_file():
            self.dazu = werkstatt.lies_umgebung(werkstatt.umgebungsdatei().read_text("utf-8", "replace"))
            self.vorher = {k: os.environ[k] for k in self.dazu if k in os.environ}
        os.environ.update({k: v for k, v in self.dazu.items() if not k.startswith(("RASTONA_", "PYTHON"))})
        still("dbus-update-activation-environment", "--systemd", *[v for v in (*WEITERGEBEN, *self.dazu) if v in os.environ])
        still("xdg-user-dirs-update")       # legt bei neuen Konten Dokumente, Bilder usw. an; braucht die Sprache von oben
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            skin = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            skin = skins.fertig(grund, {}, skins.stark(e))
        glx = beschleunigt() if not design.WAHL.get("bild.art") else design.WAHL["bild.art"] == "glx"
        os.environ["RASTONA_PICOM"] = "glx" if glx else "xrender"
        design.anwenden(skin, faktor, design.schriftart(), glx)

        self.starte("openbox", ["openbox", "--config-file", str(o / "openbox.xml")])
        self.starte("xsettingsd", ["xsettingsd", "-c", str(o / "xsettingsd.conf")])
        self.starte("picom", ["picom", "--config", str(o / "picom.conf")])
        agent = next((a for a in RECHTEFRAGE if os.access(a, os.X_OK)), None)
        if agent and not Path("/run/systemd/seats").exists():      # weder systemd-logind noch elogind
            print("rastona: Ohne Anmeldedienst (logind) gibt es keine Rechteabfrage.", flush=True)
        elif agent:
            self.starte("rechtefrage", [agent])
        # Die Oberfläche malt selbst; Qt-Designs für Programme würden dabei nur stören. shell.py gibt sie an Programme weiter.
        # Feste Punktdichte: Sonst käme die Verdopplung aus xsettings noch einmal dazu und die Textgröße der Programme vergrößerte die Leiste.
        shell = {**{k: v for k, v in os.environ.items() if not k.startswith(("QT_", "RASTONA_BUS"))},
                 **{"RASTONA_" + k: v for k, v in os.environ.items() if k.startswith("QT_")}, "QT_SCALE_FACTOR": str(faktor), "QT_FONT_DPI": "96", "QT_QPA_PLATFORM": "xcb",
                 "RASTONA_AUTOSTART": "1"}
        self.starte("oberflaeche", [sys.executable, "-u", *rastona.start("rastona.shell")[1:]], shell)
        if shutil.which("xss-lock"):
            self.starte("sperre", ["xss-lock", "--transfer-sleep-lock", "--", *rastona.start("rastona.sperre", "selbst")])

    def wache(self):
        """Startet abgestürzte Teile neu. Beendet sich die Oberfläche von selbst, ist das die Abmeldung."""
        while not self.ende:
            time.sleep(.3)
            for name, (befehl, p, zeiten, umgebung) in list(self.teile.items()):
                if p.poll() is None:
                    continue
                if name == "oberflaeche" and p.returncode == 0 or name == "openbox" and p.returncode == 0:
                    self.ende = True
                    break
                del self.teile[name]
                if name == "oberflaeche" and p.returncode == 9:      # „neu laden“ ist kein Absturz
                    zeiten = []
                if name == "picom" and p.returncode == -signal.SIGUSR1:     # beim Neuladen von einem Signal getroffen: einfach neu starten
                    zeiten = [float("-inf")]
                oft = len(zeiten) >= 4 and time.monotonic() - zeiten[-4] < 40
                print(f"rastona: {name} endete mit {p.returncode}", flush=True)
                if name == "picom" and "xrender" not in befehl and time.monotonic() - zeiten[-1] < 15:
                    # Ohne brauchbare Grafikbeschleunigung geht es mit dem einfachen Verfahren weiter.
                    befehl = befehl + ["--backend", "xrender"]
                    oft = False
                elif name in ("rechtefrage", "sperre") and p.returncode == 0:
                    continue
                if oft and name == "oberflaeche" and self.notstart():
                    self.starte(name, befehl, {**umgebung, "RASTONA_NOTSTART": self.beiseite[0][1].name})
                    continue
                if oft:
                    print(f"rastona: {name} bleibt aus", flush=True)
                    if name in ("oberflaeche", "openbox"):
                        self.ende = True
                    continue
                self.teile[name] = (befehl, p, zeiten, umgebung)
                if umgebung:
                    umgebung = {k: v for k, v in umgebung.items() if k not in ("RASTONA_AUTOSTART", "RASTONA_NOTSTART")}
                self.starte(name, befehl, umgebung)

    def raeume_auf(self):
        still("systemctl", "--user", "unset-environment", "DCONF_PROFILE", "GDK_SCALE", "XDG_CURRENT_DESKTOP", *self.dazu,
              *([] if self.datenorte else ["XDG_DATA_DIRS"]))
        for k, v in self.vorher.items():
            still("systemctl", "--user", "set-environment", f"{k}={v}")
        if self.datenorte:
            still("systemctl", "--user", "set-environment", f"XDG_DATA_DIRS={self.datenorte}")
        for name in ("sperre", "oberflaeche", "rechtefrage", "picom", "xsettingsd", "openbox"):
            t = self.teile.get(name)
            if t and t[1].poll() is None:
                t[1].terminate()
                try:
                    t[1].wait(3)
                except subprocess.TimeoutExpired:
                    t[1].kill()
        if geheim.schliesse_alle():         # was noch benutzt wird, geht zu, sobald das Programm endet
            geheim.schliesse_alle(trotzdem=True)


def lege_ordner_an():
    """Bei einem neuen Konto fehlen diese Ordner. Papierkorb (gvfsd-trash) und Oberfläche suchen sie nur beim Start und bemerkten sie später nicht mehr."""
    for o in (Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"), einstellungen.ordner()):
        try:
            o.mkdir(parents=True, exist_ok=True)
        except OSError as f:        # Eine Anmeldung ohne sie ist besser als keine.
            print("rastona:", f, file=sys.stderr)


def main():
    if not os.environ.get("DISPLAY"):
        sys.exit("Rastona ist eine Oberfläche: bitte im Anmeldebild als Sitzung „Rastona“ wählen.")
    lege_ordner_an()        # bevor D-Bus Dienste startet
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") and not os.environ.get("RASTONA_BUS") and shutil.which("dbus-run-session"):
        os.environ["RASTONA_BUS"] = "1"
        os.execvp("dbus-run-session", ["dbus-run-session", "--", *rastona.start("rastona", "sitzung")])
    Sitzung().lauf()
