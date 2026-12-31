"""Handy und Rechner verbinden. Vier Wege, für iPhone und Android:

  Fotos und Dateien   ohne App: QR-Code lesen, Seite im Browser des Handys (handyweb.py)
  Meldungen Android   mit der App „KDE Connect“; am Rechner erledigt das der Dienst kdeconnectd, Rastona bedient ihn nur
  Meldungen iPhone    über Bluetooth ohne App (iphone.py, läuft in der Oberfläche)
  Kabel               „Dateien“ zeigt das Handy wie einen USB-Stick (gvfs)

Dazu Bildschirm, Webcam und Mikrofon: handybild.py

Der obere Teil braucht keinen Bildschirm.
"""
import ipaddress
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.parse
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import eigenfenster, einstellungen, handybild, handyweb, iphone, qr, system, verbindung  # noqa: E402

DIENST, WURZEL = "org.kde.kdeconnect", "/modules/kdeconnect"
RUFNAME = DIENST + ".daemon"
GERAET = DIENST + ".device"
EINRICHTEN, FIREWALL = Path("/usr/share/rastona/handy-holen"), Path("/usr/share/rastona/handy-firewall")
RECHNER = "desktop", "laptop"
LAEDEN = {"android": "https://play.google.com/store/apps/details?id=org.kde.kdeconnect_tp", "fdroid": "https://f-droid.org/packages/org.kde.kdeconnect_tp/",
          "iphone": "https://apps.apple.com/app/kde-connect/id1580245991"}
# Was das Handy darf: (Baustein von KDE Connect, Wort, Erklärung)
RECHTE = (("kdeconnect_notifications", "Meldungen von dort hier zeigen", ""),
          ("kdeconnect_telephony", "Anrufe anzeigen", ""),
          ("kdeconnect_share", "Dateien und Links annehmen", "Sie landen im Ordner Downloads."),
          ("kdeconnect_clipboard", "Zwischenablage teilen", "Was du auf einem Gerät kopierst, kannst du auf dem anderen einfügen."),
          ("kdeconnect_sendnotifications", "Meldungen von hier dorthin schicken", ""),
          ("kdeconnect_pausemusic", "Musik anhalten, wenn das Handy klingelt", ""),
          ("kdeconnect_mpriscontrol", "Musik hier steuern", ""),
          ("kdeconnect_mousepad", "Maus und Tastatur steuern", "Wer das andere Gerät in der Hand hat, kann damit diesen Rechner bedienen."),
          ("kdeconnect_runcommand", "Befehle hier starten", "Nur Befehle, die du vorher in KDE Connect angelegt hast."))


# ------------------------------------------------------------ KDE Connect
def dienst_da():
    """Ist KDE Connect eingerichtet?"""
    orte = [Path(p) / "dbus-1/services" for p in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") + ["/usr/share"] if p]
    return any((o / (DIENST + ".service")).exists() for o in orte)


def rufe(bus, pfad, schnitt, was, werte=None, frist=4000):
    return bus.call_sync(DIENST, WURZEL + pfad, schnitt, was, werte, None, Gio.DBusCallFlags.NONE, frist, None).unpack()


def alles(bus, pfad, schnitt):
    try:
        return rufe(bus, pfad, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (schnitt,)))[0]
    except GLib.Error:
        return {}


def schluessel(bus, pfad, werte):
    """Der Code, den beide Geräte beim Koppeln zeigen. Ältere Fassungen liefern Bytes und nur auf Nachfrage."""
    w = werte.get("verificationKey")
    if not w:
        try:
            w = rufe(bus, pfad, GERAET, "verificationKey")[0]
        except GLib.Error:
            return ""
    w = w if isinstance(w, str) else bytes(w).decode("utf-8", "replace").rstrip("\0")
    return w[:8].upper() if w.isprintable() else ""     # so kurz zeigt ihn auch die App


def geraete(bus):
    """Alle Handys, die der Dienst kennt oder gerade sieht; gekoppelte und erreichbare stehen vorn."""
    aus = []
    for k in rufe(bus, "", RUFNAME, "devices", GLib.Variant("(bb)", (False, False)), 15000)[0]:
        if not re.fullmatch(r"\w+", k):
            continue
        p = "/devices/" + k
        w = alles(bus, p, GERAET)
        if not w:
            continue
        g = {"id": k, "name": str(w.get("name", "")), "art": str(w.get("type", "")), "nah": w.get("isReachable") is True, "gekoppelt": w.get("isPaired") is True,
             "fragt": w.get("isPairRequestedByPeer") is True, "wartet": w.get("isPairRequested") is True and w.get("isPairRequestedByPeer") is not True, "code": "", "akku": -1, "laedt": False, "foto": False, "sms": False, "rechner": str(w.get("type", "")) in RECHNER}
        if g["fragt"] or g["wartet"]:
            g["code"] = schluessel(bus, p, w)
        if not (g["nah"] or g["gekoppelt"]):
            continue
        if g["gekoppelt"] and g["nah"]:
            a = alles(bus, p + "/battery", GERAET + ".battery")
            g |= {"foto": "kdeconnect_photo" in w.get("supportedPlugins", []), "sms": "kdeconnect_sms" in w.get("supportedPlugins", []), "akku": a.get("charge", -1), "laedt": a.get("isCharging") is True}
        aus.append(g)
    return sorted(aus, key=lambda g: (not g["gekoppelt"], not g["nah"], g["art"] in RECHNER, g["name"].casefold()))


def fotografiere(bus, k, ziel, frist=180):
    """Bittet das Handy um ein Foto. Es öffnet seine Kamera; das Bild kommt nach ziel. Wahr, sobald es da ist."""
    schnitt, ort = GERAET + ".photo", f"/devices/{k}/photo"
    kreis = GLib.MainContext.new()
    kreis.push_thread_default()         # eigene Schleife, damit das Warten nur diesen Hintergrundfaden aufhält
    try:
        schleife, da = GLib.MainLoop.new(kreis, False), []
        n = bus.signal_subscribe(DIENST, schnitt, "photoReceived", WURZEL + ort, None, 0, lambda *_: (da.append(1), schleife.quit()))
        uhr = GLib.timeout_source_new_seconds(frist)
        uhr.set_callback(lambda *_: schleife.quit())
        uhr.attach(kreis)
        try:
            rufe(bus, ort, schnitt, "requestPhoto", GLib.Variant("(s)", (str(ziel),)))
            schleife.run()
        finally:
            uhr.destroy()
            bus.signal_unsubscribe(n)
    finally:
        kreis.pop_thread_default()
    return bool(da) and ziel.is_file()


def rechte(bus, k):
    aus = []
    kann = alles(bus, "/devices/" + k, GERAET).get("supportedPlugins", [])
    for r, name, hilfe in RECHTE:
        if r in kann:
            aus.append({"id": r, "name": name, "hilfe": hilfe, "an": rufe(bus, "/devices/" + k, GERAET, "isPluginEnabled", GLib.Variant("(s)", (r,)))[0]})
    return aus


def schone_passwoerter(k):
    """Wahr, wenn dabei etwas geändert wurde. Ab Werk schickt KDE Connect auch Kopiertes ans Handy, das ein Passwortverwalter als geheim kennzeichnet. Wer selbst gewählt hat, behält seine Wahl."""
    d = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeconnect" / k / "kdeconnect_clipboard/config"
    try:
        alt = d.read_text("utf-8") if d.exists() else ""
        if "sendPassword" not in alt:
            d.parent.mkdir(parents=True, exist_ok=True)
            d.write_text(re.sub(r"(?m)^\[General\]$", "[General]\nsendPassword=false", alt, count=1) if "[General]" in alt else alt + "[General]\nsendPassword=false\n", "utf-8")
            return True
    except (OSError, ValueError) as f:
        print("rastona:", f, file=sys.stderr)
    return False


def richte_geraet(bus, k):
    """Vorgaben für ein neu gekoppeltes Gerät, auch wenn das Koppeln außerhalb dieses Fensters geschah. Läuft je Gerät nur einmal, danach zählt die eigene Wahl."""
    if not schone_passwoerter(k):
        return
    p = "/devices/" + k
    if alles(bus, p, GERAET).get("type") in RECHNER:        # Ein anderer Rechner soll Kopiertes teilen, nicht Maus und Tastatur übernehmen.
        rufe(bus, p, GERAET, "setPluginEnabled", GLib.Variant("(sb)", ("kdeconnect_mousepad", False)))
    if rufe(bus, p, GERAET, "isPluginEnabled", GLib.Variant("(s)", ("kdeconnect_clipboard",)))[0]:
        for an in (False, True):        # Der Baustein liest seine Einstellung nur beim Laden.
            rufe(bus, p, GERAET, "setPluginEnabled", GLib.Variant("(sb)", ("kdeconnect_clipboard", an)))


# ------------------------------------------------------------ Firewall
def marke():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/handy-firewall"


def heimnetze():
    """Die Netze, für die „auf“ die Firewall jetzt öffnen würde"""
    try:
        return subprocess.run(["sh", str(FIREWALL), "netze"], capture_output=True, text=True, timeout=5).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return []


def freigabe():
    """None: Rastona hat nichts geöffnet. []: jedes private Netz (bis 0.81.0). Sonst die geöffneten Netze."""
    try:
        return marke().read_text("utf-8").split()
    except OSError:
        return None


def geoeffnet():
    frei = freigabe()
    return "" if frei is None else "hier" if frei else "alle"


def firewall(etc="/etc"):
    """Hält eine Firewall Handys draußen? "" nein oder von Rastona schon geöffnet, sonst ihr Name"""
    frei = freigabe()
    if frei is not None and (not frei or set(heimnetze()) <= set(frei)):
        return ""
    try:
        if re.search(r"(?m)^ENABLED=yes", (Path(etc) / "ufw/ufw.conf").read_text("utf-8")) and shutil.which("ufw", path="/usr/sbin:/usr/bin:/sbin"):
            return "ufw"
    except OSError:
        pass
    if shutil.which("firewall-cmd"):
        def frage(*a):
            try:
                return subprocess.run(["firewall-cmd", *a], capture_output=True, text=True, timeout=5, env={**os.environ, "LC_ALL": "C"}).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                return ""
        if frage("--state") == "running" and "yes" not in (frage(f"--query-port={handyweb.PORTS[0]}/tcp"), frage("--query-service=kdeconnect")):
            return "firewalld"
    return ""


# ------------------------------------------------------------ Kabel
def am_kabel(wache):
    """Per USB angeschlossene Handys: [(Name, Volume oder Mount)]"""
    aus = []
    for m in wache.get_mounts():
        if m.get_root().get_uri_scheme() in ("mtp", "gphoto2", "afc") and not m.is_shadowed():
            aus.append((m.get_name(), m))
    for v in wache.get_volumes():
        o = v.get_activation_root()
        if v.get_mount() is None and o and o.get_uri_scheme() in ("mtp", "gphoto2", "afc"):
            aus.append((v.get_name(), v))
    return aus


# ------------------------------------------------------------ Mit Fenster
def bilddaten(text):
    """QR-Code als Bild in einer Adresse, die QML direkt lädt; der helle Rand gehört dazu."""
    m = qr.code(text)
    g = len(m) + 8
    weg = "".join(f"M{x + 4} {y + 4}h1v1h-1z" for y, r in enumerate(m) for x, an in enumerate(r) if an)
    return "data:image/svg+xml;utf8," + urllib.parse.quote(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {g}" width="{g * 8}" height="{g * 8}" shape-rendering="crispEdges"><rect width="{g}" height="{g}" fill="#fff"/><path d="{weg}" fill="#000"/></svg>')


def zielordner():
    e = einstellungen.Einstellungen()["system"].get("handy.ordner")
    if e:
        return Path(e).expanduser()
    d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    return (Path(d) if d else Path.home()) / "Vom Handy"


def helfer_klasse():
    from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSignal, pyqtSlot
    from PyQt6.QtGui import QGuiApplication

    class Helfer(eigenfenster.grundklasse()):
        """Die Seiten: start, teilen, kde, iphone, geraet, code, schirm, webcam."""
        geraeteGeaendert = pyqtSignal()

        def __init__(self, dateien=(), seite="start", text=""):
            super().__init__()
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            try:
                self.sysbus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
            except GLib.Error:
                self.sysbus = None
            self.kasten, self.empfangen, self.liest, self.nochmal = None, [], False, False
            self.wache = Gio.VolumeMonitor.get()
            for s in ("mount-added", "mount-removed", "volume-added", "volume-removed"):
                self.wache.connect(s, lambda *_: self.lies_kabel())
            self.werte_ = {"seite": "start", "zeile": "", "dienst": dienst_da(), "holt": False, "befehl": "", "firewall": "", "netz": True, "adresse": "", "code": "", "orte": [], "ip": "",
                           "da": False, "laeuft": "", "anteil": 0.0, "angekommen": [], "text": "", "gaben": [], "gabetext": "", "ordner": str(zielordner()), "kabel": [], "welches": "android",
                           "ziel": "", "rechte": [], "bluetooth": {"bluetooth": "fehlt", "rechner": "", "name": "", "verbunden": False, "meldet": False, "akku": -1, "musik": False}, "iphonean": False, "koppelt": False,
                           "codetext": "", "codebild": "", "rechner": os.uname().nodename, "geoeffnet": geoeffnet()}
            self.werte_ |= {"smsda": shutil.which("kdeconnect-sms") is not None, "fotografiert": False, "musikan": True, "apps": [], "link": False}
            self.werte_ |= {"gesperrt": []}
            self.werte_ |= {"bild": {"programm": False, "holbar": handybild.holbar(), "handys": [], "lage": "kein", "kamera": False, "uxplay": False}, "laedt": -1, "bildlauf": {}, "pin": "",
                            "kameraseite": "front", "mikro": True, "drehung": 0, "secureboot": False}
            self.sieht = False
            self.bilduhr = QTimer(self, interval=1500)
            self.bilduhr.timeout.connect(self.lies_bild)
            self.geraete_, self.runde = [], 0
            self.eingerichtet, self.gehoert, self.ohr = set(), {}, None
            self.lies_kabel()
            self.uhr = QTimer(self, interval=3000)
            self.uhr.timeout.connect(self.lies)
            self.uhr.start()
            self.bald = QTimer(self, singleShot=True, interval=200)
            self.bald.timeout.connect(self.lies)
            self.bus.signal_subscribe(DIENST, None, None, None, None, 0, lambda *_: self.bald.isActive() or self.bald.start())
            self.vorgemerkt = [str(p) for p in dateien]
            self.lies()
            if seite == "code":
                self.zeigeCode(text or self.kopiertes())
                return
            if seite == "rechner":
                self.waehle(seite)
                return
            self.oeffne("teilen" if dateien else seite if seite in ("teilen", "kde", "iphone", "schirm", "webcam") else "start")

        # ---- Grundlagen
        @pyqtSlot(str, result=str)
        def freigabe(self, variante):
            from . import handyhilfe
            return "\n".join(f"{a}: {b}." for a, b in handyhilfe.angaben(variante))

        geraete = pyqtProperty(str, lambda s: json.dumps(s.geraete_), notify=geraeteGeaendert)
        laeden = pyqtProperty("QVariant", lambda s: {k: {"adresse": a, "bild": bilddaten(a)} for k, a in LAEDEN.items()}, constant=True)

        def lies(self):
            """Fragt den Dienst und Bluetooth nach dem Stand."""
            if self.liest:
                self.nochmal = True
                return
            self.liest = True
            self.runde = (self.runde + 1) % 4
            # Unverbundene Handys verschwinden nach kurzer Zeit wieder aus der Liste. Solange die Seite offen ist, macht sich der Rechner deshalb immer wieder bemerkbar.
            ruf = self.runde == 1 and self.werte_["seite"] == "kde" and not any(g["wartet"] or g["fragt"] or g["nah"] for g in self.geraete_)
            kde = self.werte_["dienst"] and (self.werte_["seite"] == "kde" or self.laeuft_schon())

            def arbeit():
                liste, blau, zu = None, None, None
                if kde:
                    try:
                        if ruf:
                            rufe(self.bus, "", RUFNAME, "forceOnNetworkChange", None, 15000)
                        liste = geraete(self.bus)
                        for k in {g["id"] for g in liste if g["gekoppelt"] and g["nah"]} - self.eingerichtet:
                            self.eingerichtet.add(k)
                            richte_geraet(self.bus, k)
                        zu = self.sieh_hin(liste)
                    except GLib.Error as f:
                        print("rastona: KDE Connect:", f.message, file=sys.stderr)
                if self.sysbus:
                    try:
                        blau = iphone.lage(self.sysbus.call_sync("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, None, Gio.DBusCallFlags.NONE, 3000).unpack()[0])
                    except GLib.Error:
                        pass
                e = einstellungen.Einstellungen()["system"]
                stumm = e.get("handy.stumm") or []
                apps = [{"id": k, "name": n, "an": k not in stumm} for k, n in sorted(iphone.bekannte_apps().items(), key=lambda a: a[1].casefold())]
                return liste, blau, e.get("handy.iphone") is True, e.get("handy.musik") is not False, apps, zu

            def da(e):
                self.liest = False
                liste, blau, an, musik, apps, zu = e
                if zu is not None:
                    self.setze(gesperrt=zu)
                if liste is not None and liste != self.geraete_:
                    self.geraete_ = liste
                    self.geraeteGeaendert.emit()
                self.setze(iphonean=an, musikan=musik, apps=apps, bluetooth=blau or {**self.werte_["bluetooth"], "bluetooth": "fehlt"})
                if self.werte_["koppelt"] and blau and blau["name"]:
                    self.setze(koppelt=False)
                if self.nochmal:
                    self.nochmal = False
                    self.bald.start()
            self.hinten(arbeit, da)

        def sieh_hin(self, liste):
            """Namen von Geräten, die sich gerade gemeldet haben, den Rechner aber nicht hereinlassen. Läuft im Hintergrundfaden."""
            if self.werte_["seite"] != "kde":
                return []
            self.ohr = self.ohr or verbindung.horcher()
            jetzt = time.monotonic()
            self.gehoert = {k: a for k, a in self.gehoert.items() if jetzt - a["wann"] < 180}
            return verbindung.wer_sperrt(self.ohr, self.gehoert)

        def laeuft_schon(self):
            """Der Dienst startet nur, wenn jemand ihn braucht, nicht schon beim Öffnen des Fensters."""
            try:
                return self.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (DIENST,)), None, 0, 1000).unpack()[0]
            except GLib.Error:
                return False

        def lies_kabel(self):
            self.setze(kabel=[n for n, _ in am_kabel(self.wache)])

        @pyqtSlot(str)
        def oeffne(self, seite):
            if seite != "teilen":
                self.halte()
            self.setze(seite=seite, zeile="", befehl="")
            if seite == "teilen":
                self.teile()
            elif seite == "kde":
                self.setze(ip=next((a for _, a in handyweb.adressen()), ""))
                self.hinten(firewall, lambda f: self.setze(firewall=f or ""))
                self.lies()
            if seite in ("schirm", "webcam"):
                self.beginne_bild()
            else:
                self.bilduhr.stop()

        @pyqtSlot(str)
        def rufeAn(self, adresse):
            """Ein Gerät gezielt ansprechen, das der Rundruf nicht erreicht."""
            try:
                a = str(ipaddress.IPv4Address(adresse.strip()))
            except ValueError:
                self.setze(zeile="So sieht keine Adresse aus. Sie besteht aus vier Zahlen mit Punkten, zum Beispiel 192.168.1.20.")
                return
            self.setze(zeile="Ruft an …")

            def arbeit():
                try:
                    verbindung.stosse_an(self.bus, [a], bleibt=True)
                    return True
                except GLib.Error as f:
                    print("rastona:", f.message, file=sys.stderr)
                    return False
            self.hinten(arbeit, lambda gut: self.setze(zeile="" if gut else "KDE Connect antwortet nicht. Melde dich ab und wieder an."))

        @pyqtSlot(str)
        def waehle(self, welches):
            self.setze(welches=welches)
            self.oeffne("kde")

        # ---- ohne App
        def halte(self):
            if self.kasten:
                k, self.kasten = self.kasten, None
                k.melde = lambda *_: None
                threading.Thread(target=k.halte, daemon=True).start()
                self.setze(adresse="", code="", da=False, laeuft="")

        def teile(self, ip=""):
            self.halte()
            alle = handyweb.adressen()
            ip = ip if ip in [a for _, a in alle] else alle[0][1] if alle else ""
            self.setze(orte=[{"name": n, "ip": a} for n, a in alle], ip=ip, netz=bool(ip), da=False, firewall="")
            if not ip:
                return
            k = handyweb.Briefkasten(self.werte_["ordner"], os.uname().nodename, self.farben_["akzent"], self.farben_["akzenttext"], lambda was, wert: self.rufe(lambda: self.kasten is k and self.post(was, wert)))
            try:
                k.starte(ip)
            except OSError as f:
                self.setze(netz=False, zeile=f"Der Rechner kann hier gerade nichts bereitstellen: {f.strerror}")
                return
            k.biete(self.vorgemerkt)
            k.text = self.werte_["gabetext"]
            self.kasten = k
            self.setze(adresse=k.adresse, code=bilddaten(k.adresse), gaben=k.angebot())
            self.hinten(firewall, lambda f: self.setze(firewall=f or ""))

        def post(self, was, wert):
            """Was das Handy gerade getan hat"""
            if was == "da":
                self.setze(da=True)
            elif was == "beginn":
                self.setze(da=True, laeuft=wert["name"], anteil=0.0)
            elif was == "stand":
                self.setze(anteil=wert["anteil"])
            elif was == "datei":
                self.empfangen.append(wert["pfad"])
                self.setze(laeuft="", angekommen=[Path(p).name for p in self.empfangen])
            elif was == "abbruch":
                self.setze(laeuft="", zeile=f"„{wert['name']}“ kam nicht ganz an. Schicke es bitte noch einmal.")
            elif was == "voll":
                self.setze(laeuft="", zeile="Auf dem Rechner ist zu wenig Platz frei.")
            elif was == "text":
                self.setze(da=True, text=wert, link=bool(re.fullmatch(r"https?://[^\s\"<>]+", wert.strip())))

        @pyqtSlot()
        def oeffneLink(self):
            """Nur auf Knopfdruck und nur http oder https: Das Handy soll am Rechner nichts von selbst öffnen."""
            if self.werte_["link"]:
                Gio.AppInfo.launch_default_for_uri(self.werte_["text"].strip(), None)

        @pyqtSlot(str)
        def anderesNetz(self, ip):
            self.teile(ip)

        @pyqtSlot()
        def andererOrdner(self):
            def da(p):
                if p:
                    e = einstellungen.Einstellungen()
                    e["system"]["handy.ordner"] = p
                    e.speichern()
                    self.setze(ordner=p)
                    if self.kasten:
                        self.kasten.ordner = Path(p)
            self.waehle_dateien(da, "--directory", "--title=Wohin mit den Sachen vom Handy?")

        def waehle_dateien(self, danach, *mehr):
            def arbeit():
                try:
                    r = subprocess.run(["zenity", "--file-selection", f"--filename={Path.home()}/", *mehr], capture_output=True, text=True)
                    return r.stdout.rstrip("\n") if r.returncode == 0 else ""
                except OSError:
                    self.rufe(lambda: self.setze(zeile="Dafür fehlt das Programm „zenity“."))
                    return ""
            self.hinten(arbeit, danach)

        @pyqtSlot()
        def gibDateien(self):
            self.waehle_dateien(lambda p: p and self.nimmDazu(p.split("\n")), "--multiple", "--separator=\n", "--title=Was soll aufs Handy?")

        def nimmDazu(self, pfade):
            self.vorgemerkt += [p for p in pfade if p not in self.vorgemerkt]
            if self.kasten:
                self.kasten.biete(pfade)
                self.setze(gaben=self.kasten.angebot())

        @pyqtSlot("QVariantList")
        def gezogen(self, adressen):
            self.nimmDazu([p for p in (Gio.File.new_for_uri(str(u)).get_path() for u in adressen) if p and os.path.isfile(p)])

        @pyqtSlot(int)
        def nimmWeg(self, nr):
            if self.kasten and nr < len(self.kasten.gaben) and (p := self.kasten.gaben[nr]):
                self.vorgemerkt = [v for v in self.vorgemerkt if v != str(p)]
                self.kasten.nimm_weg(nr)
                self.setze(gaben=self.kasten.angebot())

        # ---- Text als Code
        @staticmethod
        def kopiertes():
            """Zuletzt kopierter Text; was ein Passwortverwalter als geheim kennzeichnet, bleibt außen vor."""
            m = QGuiApplication.clipboard().mimeData()
            return "" if m is None or m.hasFormat("x-kde-passwordManagerHint") else m.text()[:handyweb.TEXTGRENZE]

        @pyqtSlot(result=str)
        def kopiertesJetzt(self):
            return self.kopiertes()

        @pyqtSlot(str)
        def zeigeCode(self, text):
            text = text.strip()
            try:
                bild = bilddaten(text) if text else ""
            except ValueError:
                bild = ""
            self.oeffne("code")
            self.setze(codetext=text, codebild=bild)

        @pyqtSlot()
        def codeStattdessen(self):
            """Zu lang für einen Code: Der Text liegt dann auf der Seite für das Handy bereit."""
            self.setze(gabetext=self.werte_["codetext"])
            self.oeffne("teilen")

        @pyqtSlot()
        def gibText(self):
            """Legt den zuletzt kopierten Text für das Handy bereit; ein zweiter Klick nimmt ihn wieder weg."""
            t = "" if self.werte_["gabetext"] else self.kopiertes()
            self.setze(gabetext=t, zeile="" if t or self.werte_["gabetext"] else "Kopiere zuerst einen Text, zum Beispiel mit Strg + C.")
            if self.kasten:
                self.kasten.text = t

        @pyqtSlot(str)
        def kopiere(self, text):
            QGuiApplication.clipboard().setText(text)

        @pyqtSlot()
        def oeffneOrdner(self):
            eigenfenster.starte("dateien", *(self.empfangen[-1:] and [str(Path(self.empfangen[-1]).parent)] or [self.werte_["ordner"]]))

        # ---- Verwaltungsaufgaben
        def mit_rechten(self, *befehl):
            """Rückgabewert von pkexec: 126 heißt abgelehnt, 127 nicht möglich."""
            if not shutil.which("pkexec") or not Path(befehl[0]).exists():
                return 127
            return subprocess.run(["pkexec", *befehl], stdin=subprocess.DEVNULL).returncode

        def von_hand(self, *befehl):
            return ("doas " if system.familie() == "alpine" else "sudo ") + " ".join(befehl)

        @pyqtSlot()
        def richteEin(self):
            if self.werte_["holt"]:
                return
            if system.unveraenderlich():
                self.setze(zeile="Bei deinem Linux ist das Grundsystem gesperrt. Fotos und Dateien gehen trotzdem ohne App.")
                return
            self.setze(holt=True, zeile="", befehl="")

            def da(code):
                gut = dienst_da()
                self.setze(holt=False, dienst=gut, zeile="" if gut else "Ohne Passwort geht es nicht weiter." if code == 126 else "Das Einrichten hat nicht geklappt. Dieser Befehl versucht es im Terminal:",
                           befehl="" if gut or code == 126 else self.von_hand(str(EINRICHTEN)))
                self.lies()
            self.hinten(lambda: self.mit_rechten(str(EINRICHTEN)), da)

        @pyqtSlot(bool)
        def firewallAuf(self, auf):
            """Nur auf ausdrücklichen Knopfdruck."""
            was = "auf" if auf else "zu"

            netze = sorted({*heimnetze(), *(freigabe() or [])})

            def da(code):
                if code == 0:
                    if auf and netze:
                        marke().parent.mkdir(parents=True, exist_ok=True)
                        marke().write_text("\n".join(netze), "utf-8")
                    elif not auf:
                        marke().unlink(missing_ok=True)
                    self.hinten(firewall, lambda f: self.setze(firewall=f or "", geoeffnet=geoeffnet(), zeile="", befehl=""))
                elif code == 4:
                    self.setze(zeile="Dieser Rechner ist gerade in keinem WLAN und an keinem Netzwerkkabel. Verbinde ihn erst mit deinem Heimnetz.", befehl="")
                elif code != 126:
                    self.setze(zeile="Das hat nicht geklappt. Dieser Befehl versucht es im Terminal:", befehl=self.von_hand(str(FIREWALL), was))
            self.hinten(lambda: self.mit_rechten(str(FIREWALL), was), da)

        # ---- KDE Connect
        def geraet(self, k, was, schnitt=GERAET, teil="", werte=None, sonst="Das Gerät antwortet nicht. Ist es im selben WLAN?", danach=""):
            def arbeit():
                try:
                    return rufe(self.bus, f"/devices/{k}{teil}", schnitt, was, werte, 30000)
                except GLib.Error as f:
                    print("rastona:", f.message, file=sys.stderr)
                    return None

            def da(e):
                if e is None or danach:
                    self.setze(zeile=sonst if e is None else danach)
                self.bald.start()
            self.setze(zeile="")
            self.hinten(arbeit, da)

        @pyqtSlot(str)
        def kopple(self, k):
            self.geraet(k, "requestPairing")

        @pyqtSlot(str, bool)
        def antworte(self, k, ja):
            self.geraet(k, "acceptPairing" if ja else "cancelPairing")

        @pyqtSlot(str)
        def trenne(self, k):
            self.geraet(k, "unpair")
            self.oeffne("start")

        @pyqtSlot(str)
        def klingle(self, k):
            self.geraet(k, "ring", GERAET + ".findmyphone", "/findmyphone", sonst="Dieses Handy kann Rastona nicht klingeln lassen.")

        @pyqtSlot(str)
        def schicke(self, k):
            self.waehle_dateien(lambda p: p and self.schicke_alle(k, p.split("\n")), "--multiple", "--separator=\n", "--title=Was möchtest du schicken?")

        def schicke_alle(self, k, pfade):
            for p in pfade:
                self.geraet(k, "shareUrl", GERAET + ".share", "/share", GLib.Variant("(s)", (GLib.filename_to_uri(p, None),)))
            self.setze(zeile="Wird geschickt. Das andere Gerät zeigt, wenn es fertig ist.")

        @pyqtSlot(str)
        def durchsuche(self, k):
            """Zeigt die Dateien eines Android-Handys in „Dateien“."""
            self.setze(zeile="Handy wird geöffnet …")

            def arbeit():
                ort = f"/devices/{k}/sftp"
                try:
                    if rufe(self.bus, ort, GERAET + ".sftp", "mountAndWait", None, 40000)[0]:
                        return rufe(self.bus, ort, GERAET + ".sftp", "mountPoint")[0], ""
                    return "", rufe(self.bus, ort, GERAET + ".sftp", "getMountError")[0]
                except GLib.Error as f:
                    return "", f.message

            def da(e):
                ort, fehler = e
                if fehler:
                    print("rastona: Handy öffnen:", fehler, file=sys.stderr)
                self.setze(zeile="" if ort else "Das ging nicht. Erlaube in der App am Handy unter „Dateisystem freigeben“ einen Ordner.")
                if ort:
                    eigenfenster.starte("dateien", ort)
            self.hinten(arbeit, da)

        @pyqtSlot(str)
        def zeigeRechte(self, k):
            def arbeit():
                try:
                    return rechte(self.bus, k)
                except GLib.Error:
                    return []
            self.hinten(arbeit, lambda r: self.setze(rechte=r))

        @pyqtSlot(str)
        def zeigeGeraet(self, k):
            self.setze(ziel=k, rechte=[])
            self.oeffne("geraet")
            self.zeigeRechte(k)

        @pyqtSlot(str, str, bool)
        def erlaube(self, k, recht, an):
            def arbeit():
                rufe(self.bus, "/devices/" + k, GERAET, "setPluginEnabled", GLib.Variant("(sb)", (recht, an)))
                return True
            self.hinten(arbeit, lambda _e: self.zeigeRechte(k))

        @pyqtSlot(str)
        def gibKopiertes(self, k):
            """Schickt das Kopierte an ein Android-Handy; dort lässt es sich gleich einfügen."""
            if not (t := self.kopiertes()):
                self.setze(zeile="Kopiere zuerst einen Text, zum Beispiel mit Strg + C.")
                return
            self.geraet(k, "sendClipboard", GERAET + ".clipboard", "/clipboard", GLib.Variant("(s)", (t,)), danach="Geschickt. Dort kannst du es jetzt einfügen.")

        @pyqtSlot(str)
        def leseSms(self, k):
            try:
                subprocess.Popen(["kdeconnect-sms", "--device", k], cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                self.setze(zeile="Dafür fehlt das Programm „kdeconnect-sms“.")

        @pyqtSlot(str)
        def macheFoto(self, k):
            if self.werte_["fotografiert"]:
                return
            self.setze(fotografiert=True, zeile="Nimm das Handy und mache das Foto. Es erscheint dann hier.")

            def arbeit():
                o = zielordner()
                name = time.strftime("Foto %Y-%m-%d %H-%M-%S.jpg")
                try:
                    o.mkdir(parents=True, exist_ok=True)
                    return str(o / name) if fotografiere(self.bus, k, o / name) else ""
                except (GLib.Error, OSError) as f:
                    print("rastona: Foto:", f, file=sys.stderr)
                    return ""

            def da(p):
                self.setze(fotografiert=False, zeile="" if p else "Es ist kein Foto angekommen. Erlaube der App am Handy, die Kamera zu benutzen.")
                if p:
                    eigenfenster.starte("dateien", "--zeige", p)
            self.hinten(arbeit, da)

        # ---- iPhone über Bluetooth
        def merke(self, **neu):
            """Ändert Einstellungen und sagt der Oberfläche Bescheid; None stellt die Vorgabe wieder her."""
            e = einstellungen.Einstellungen()
            for k, v in neu.items():
                k = "handy." + k
                e["system"].pop(k, None)
                if v is not None:
                    e["system"][k] = v
            e.speichern()
            self.sage("NeuLesen")

        @pyqtSlot(bool)
        def musikAn(self, an):
            self.merke(musik=None if an else False)
            self.setze(musikan=an)

        @pyqtSlot(str, bool)
        def appAn(self, k, an):
            stumm = [s for s in einstellungen.Einstellungen()["system"].get("handy.stumm") or [] if s != k] + ([] if an else [k])
            self.merke(stumm=stumm or None)
            self.setze(apps=[{**a, "an": an} if a["id"] == k else a for a in self.werte_["apps"]])

        @pyqtSlot(str)
        def suche(self, variante):
            eigenfenster.starte("fehlersuche", *(["handy", variante] if variante else ["handy"]))

        @pyqtSlot(bool)
        def iphoneAn(self, an):
            self.merke(iphone=an or None)
            self.setze(iphonean=an, koppelt=False)

        @pyqtSlot()
        def kopplePhone(self):
            self.iphoneAn(True)
            if self.sage("Tue", "iphone-koppeln"):
                self.setze(koppelt=True)
                QTimer.singleShot(180_000, lambda: self.setze(koppelt=False))
            else:
                self.setze(zeile="Das geht nur, wenn du mit Rastona angemeldet bist.")

        def sage(self, was, *werte):
            from .__main__ import rufe as sage
            return sage(was, *werte)

        # ---- Bildschirm, Webcam und Mikrofon
        def beginne_bild(self):
            e = einstellungen.Einstellungen()["system"]
            d = e.get("handy.drehung")
            self.setze(kameraseite="back" if e.get("handy.kamera") == "back" else "front", mikro=e.get("handy.mikro") is not False, drehung=d if d in (90, 180, 270) else 0, secureboot=False)
            if self.werte_["welches"] == "rechner" or self.werte_["seite"] == "webcam":
                self.setze(welches="android")
            self.hinten(firewall, lambda f: self.setze(firewall=f or ""))
            self.bilduhr.start()
            self.lies_bild()

        @pyqtSlot(str)
        def bildVon(self, welches):
            self.setze(welches=welches, zeile="", befehl="")
            self.lies_bild()

        def lies_bild(self):
            """Sieht nach, was angesteckt ist und was gerade läuft. adb startet erst, wenn die Seite offen ist und das Programm da."""
            if self.sieht:
                return
            self.sieht = True
            android = self.werte_["welches"] != "iphone"

            def arbeit():
                from . import handyhilfe
                da, handys = bool(handybild.programm()), []
                if da and android:
                    handybild.starte_adb()
                    handys = handybild.lies_liste(handybild.rufe_adb("devices", "-l"))
                return {"programm": da, "holbar": handybild.holbar(), "handys": handys, "lage": handybild.lage(handys, handyhilfe.am_usb()), "kamera": bool(handybild.kamera()), "uxplay": shutil.which("uxplay") is not None}, handybild.stand()

            def fertig(e):
                self.sieht = False
                if e:
                    self.setze(bild=e[0], bildlauf=e[1])
            self.hinten(arbeit, fertig)

        @pyqtSlot()
        def holeBild(self):
            """Lädt scrcpy, das Programm für Bild und Kamera von Android."""
            if self.werte_["laedt"] >= 0:
                return
            self.setze(laedt=0, zeile="")

            def arbeit():
                try:
                    handybild.lade(lambda n: self.rufe(lambda: self.setze(laedt=n)))
                    return ""
                except ValueError as f:
                    return str(f)
                except (OSError, tarfile.TarError) as f:
                    print("rastona: scrcpy:", f, file=sys.stderr)
                    return "Das Laden hat nicht geklappt. Ist das Internet da?"

            def da(fehler):
                self.setze(laedt=-1, zeile=fehler or "")
                self.lies_bild()
            self.hinten(arbeit, da)

        @pyqtSlot(str)
        def richteBildEin(self, was):
            """was: webcam (virtuelle Kamera), iphone (UxPlay) oder weg (virtuelle Kamera zurücknehmen)"""
            if self.werte_["holt"]:
                return
            if was == "iphone" and system.unveraenderlich():
                self.setze(zeile="Bei deinem Linux ist das Grundsystem gesperrt. Dort kann Rastona das nicht einrichten.")
                return
            self.setze(holt=True, zeile="", befehl="", secureboot=False)

            def da(code):
                texte = {0: "", 126: "Ohne Passwort geht es nicht weiter.", 5: "Dein Linux bietet das leider nicht fertig an.", 6: ""}
                self.setze(holt=False, secureboot=code == 6, zeile=texte.get(code, "Das Einrichten hat nicht geklappt. Dieser Befehl versucht es im Terminal:"),
                           befehl="" if code in texte else self.von_hand(str(handybild.HOLEN), was))
                self.lies_bild()
            self.hinten(lambda: self.mit_rechten(str(handybild.HOLEN), was), da)

        @pyqtSlot(str)
        def zeigeBild(self, art):
            """art: schirm, webcam oder iphone"""
            if art not in handybild.ARTEN or self.werte_["bildlauf"].get("stand") == "startet":
                return
            handy = next((g for g in self.werte_["bild"]["handys"] if g["zustand"] == "device"), None)
            if art != "iphone" and not handy:
                return
            pin = f"{random.SystemRandom().randrange(1000, 10000)}" if art == "iphone" else ""
            titel = {"schirm": (handy or {}).get("name") or "Handy", "webcam": "Das sehen die anderen (Schließen beendet die Webcam)", "iphone": os.uname().nodename}[art]
            auftrag = {"art": art, "geraet": (handy or {}).get("id", ""), "seite": self.werte_["kameraseite"], "mikro": self.werte_["mikro"], "drehung": self.werte_["drehung"], "pin": pin, "titel": titel}
            self.setze(zeile="", pin=pin, bildlauf={"art": art, "stand": "startet", "text": ""})
            self.hinten(lambda: handybild.starte(auftrag), lambda _e: self.lies_bild())

        @pyqtSlot()
        def beendeBild(self):
            self.setze(bildlauf={})
            self.hinten(handybild.beende, lambda _e: self.lies_bild())

        def neu_wenn_webcam(self):
            """Kamera, Ton und Drehung wirken erst mit einem neuen Start."""
            if self.werte_["bildlauf"].get("art") == "webcam" and self.werte_["bildlauf"].get("stand") == "laeuft":
                self.zeigeBild("webcam")

        @pyqtSlot(str)
        def nimmKamera(self, seite):
            self.merke(kamera="back" if seite == "back" else None)
            self.setze(kameraseite=seite)
            self.neu_wenn_webcam()

        @pyqtSlot(bool)
        def mikroAn(self, an):
            self.merke(mikro=None if an else False)
            self.setze(mikro=an)
            self.neu_wenn_webcam()

        @pyqtSlot()
        def drehe(self):
            d = (self.werte_["drehung"] + 90) % 360
            self.merke(drehung=d or None)
            self.setze(drehung=d)
            self.neu_wenn_webcam()

        # ---- Kabel
        @pyqtSlot(int)
        def oeffneKabel(self, i):
            alle = am_kabel(self.wache)
            if i >= len(alle):
                return
            v = alle[i][1]

            def zeige(m):
                if m:
                    eigenfenster.starte("dateien", m.get_root().get_uri())
            if isinstance(v, Gio.Mount):
                zeige(v)
                return

            def da(v, erg):
                try:
                    v.mount_finish(erg)
                except GLib.Error as f:
                    if not f.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED):
                        print("rastona:", f.message, file=sys.stderr)
                        self.setze(zeile="Das Handy lässt sich noch nicht öffnen. Entsperre es und tippe auf „Vertrauen“ (iPhone) oder „Dateien übertragen“ (Android). Dann noch einmal versuchen.")
                        return
                self.setze(zeile="")
                zeige(v.get_mount())
            v.mount(Gio.MountMountFlags.NONE, None, None, da)

        def ende(self):
            if self.kasten:
                self.kasten.halte()
            lauf = handybild.stand()
            if lauf.get("art") == "iphone" or lauf.get("stand") == "fehler":
                handybild.beende()          # Ohne das Fenster sähe niemand mehr, dass der Rechner auf ein iPhone wartet.
                lauf = {}
            if not lauf:
                handybild.beende_adb()

    return Helfer


def main(a):
    seite = a[0][2:] if a and a[0] in ("--teilen", "--kde", "--rechner", "--iphone", "--code", "--schirm", "--webcam") else "start"
    # Der Text kommt über die Eingabe: Als Argument könnten ihn andere Personen am Rechner in der Liste der Vorgänge lesen.
    text = sys.stdin.read(handyweb.TEXTGRENZE) if a == ["--code", "-"] else ""
    if a == ["--code", "-"]:
        a = a[:1]
    dateien = [Path(p).absolute() for p in a if not p.startswith("--")]
    if fehlt := [p for p in dateien if not p.is_file()]:
        print(f"Keine Datei: {fehlt[0]}", file=sys.stderr)
        return 1
    return eigenfenster.zeige("rastona-handy", "handy/Handy.qml", lambda: helfer_klasse()(dateien, seite, text))
