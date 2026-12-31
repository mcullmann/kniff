"""Windows-Programme: führt vom Doppelklick auf eine .exe bis zum laufenden Programm.

Die Arbeit macht Wine. Beim ersten Mal holt Rastona es aus den Quellen der Distribution (paket/windows-holen, mit Rückfrage).
Alle Programme liegen zusammen in ~/.local/share/rastona/windows, getrennt von einem Wine, das jemand selbst eingerichtet hat.
"""
import base64
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import einstellungen, system, windowsdatei

DATEN = Path(__file__).resolve().parent / "daten"
HOLEN = Path("/usr/share/rastona/windows-holen")
ENDUNGEN = (".exe", ".msi")
BOTTLES = "https://flathub.org/de/apps/com.usebottles.bottles"
WINEDB = "https://appdb.winehq.org"
NEBENSACHE = re.compile(r"uninstall|deinstall|entfernen|help|hilfe|readme|liesmich|website|homepage|web site|license|lizenz|documentation|manual|release notes|changelog", re.I)


# ------------------------------------------------------------ Ohne Bildschirm
def ordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/windows"


def starterordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications/wine"


def protokoll():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona/windows.log"


def kann(wurzeln=("/usr/lib", "/usr/lib64", "/usr/lib32", "/usr/lib/x86_64-linux-gnu", "/usr/lib/i386-linux-gnu", "/usr/lib64/wine-wow64", "/usr/lib/wine-wow64", "/usr/local/lib", "/usr/local/lib64")):
    """Für welche Programme das eingerichtete Wine taugt: {32, 64}. Debian verteilt beides auf eigene Pakete."""
    orte = [Path(w) / "wine" for w in wurzeln] + [Path(p) for p in Path("/opt").glob("wine*/lib*/wine")]
    aus = set()
    for o in orte:
        if (o / "x86_64-unix").is_dir():
            aus.add(64)
        if (o / "i386-windows/ntdll.dll").exists() and ((o / "i386-unix").is_dir() or (o / "x86_64-unix").is_dir()):
            aus.add(32)
    return aus


def bereit(bits=0, hat=shutil.which, faehig=None):
    """Kann es losgehen, oder muss Rastona erst Wine holen?"""
    if not hat("wine"):
        return False
    faehig = kann() if faehig is None else faehig
    # Unbekannter Aufbau, etwa selbst gebaut: Wine soll es versuchen.
    return not faehig or (bits in faehig if bits else {32, 64} <= faehig)


def rechner_taugt():
    return platform.machine() in ("x86_64", "AMD64")


def linuxfassung(info, dateiname, liste=None):
    """Der Eintrag aus windows.json, wenn es für dieses Programm einen besseren Weg gibt."""
    text = f"{info['produkt']}\n{info['text']}\n{dateiname}"
    for z in json.loads((DATEN / "windows.json").read_text("utf-8")) if liste is None else liste:
        if re.search(z["muster"], text, re.I):
            return z
    return None


def windowspfad(pfad):
    return "Z:" + str(pfad).replace("/", "\\")


def startbefehl(pfad, art):
    return ["wine", "msiexec", "/i", windowspfad(pfad)] if art == "msi" else ["wine", str(pfad)]


def umgebung(**mehr):
    u = {k: v for k, v in os.environ.items() if not k.startswith(("RASTONA_", "PYTHON", "QT_", "WINE")) or k == "WINEDEBUG"}
    return {**u, "WINEPREFIX": str(ordner()), "WINEDEBUG": u.get("WINEDEBUG", "fixme-all"), **mehr}


def eingerichtet():
    return (ordner() / "system.reg").exists() and (ordner() / "rastona-fertig").exists()


def bereite_vor(log):
    """Legt den Ordner an, in dem alle Windows-Programme wohnen. Gibt zurück, ob es gelang."""
    o = ordner()
    o.mkdir(parents=True, exist_ok=True)
    # Ohne mitgelieferte Zusätze fragte Wine hier nach „Mono“ und „Gecko“; das kommt erst, wenn ein Programm sie braucht.
    ohne = [d for d, name in (("mscoree", "mono"), ("mshtml", "gecko")) if not any(Path(p, name).is_dir() for p in ("/usr/share/wine", "/usr/lib/wine", "/opt/wine-stable/share/wine"))]
    u = umgebung(**({"WINEDLLOVERRIDES": ",".join(ohne) + "="} if ohne else {}))
    server = shutil.which("wineserver")
    if server:
        u.pop("DISPLAY", None)      # sonst zeigt Wine dabei ein eigenes Fenster, das nichts erklärt
    punkte = 96 * max(1, int(os.environ.get("GDK_SCALE") or 1) if (os.environ.get("GDK_SCALE") or "1").isdigit() else 1)
    schritte = [["wineboot", "-i"] if shutil.which("wineboot") else ["wine", "wineboot", "-i"],
                # Sonst öffnete ein Doppelklick auf Textdateien plötzlich das Notepad von Wine, auch in anderen Oberflächen.
                ["wine", "reg", "add", r"HKCU\Software\Wine\FileOpenAssociations", "/v", "Enable", "/d", "N", "/f"],
                ["wine", "reg", "add", r"HKCU\Control Panel\Desktop", "/v", "LogPixels", "/t", "REG_DWORD", "/d", str(punkte), "/f"]]
    if server:      # Erst wenn Wine ganz beendet ist, sucht es beim nächsten Start wieder nach dem Bildschirm.
        schritte.append([server, "-w"])
    for s in schritte:
        try:
            if subprocess.run(s, env=u, stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=300).returncode:
                return False
        except (OSError, subprocess.TimeoutExpired) as f:
            print("rastona:", f, file=log, flush=True)
            return False
    (o / "rastona-fertig").write_text("Diesen Ordner hat Rastona angelegt. Darin liegen deine Windows-Programme.\n", "utf-8")
    return True


def schriftwerte():
    """Welche freie Schrift in Windows-Programmen eine fehlende ersetzt, als Datei für die Registrierung von Wine."""
    from . import schriften
    paare = "".join(f'"{a}"="{b}"\r\n' for a, b in schriften.DATEN["gleich"] + schriften.DATEN["mehr"])
    return "Windows Registry Editor Version 5.00\r\n\r\n[HKEY_CURRENT_USER\\Software\\Wine\\Fonts\\Replacements]\r\n" + paare


def schriften_fehlen():
    try:
        return (ordner() / "rastona-schriften.reg").read_bytes().decode("utf-8") != schriftwerte()
    except (OSError, UnicodeDecodeError):
        return True


def trage_schriften_ein(log):
    """Einmal je Fassung der Liste. Klappt es nicht, starten Programme trotzdem, nur mit anderer Schrift."""
    datei, neu = ordner() / "rastona-schriften.reg", ordner() / "rastona-schriften.neu.reg"
    neu.write_bytes(schriftwerte().encode("utf-8"))
    try:
        if subprocess.run(["wine", "regedit", "/S", windowspfad(neu)], env=umgebung(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=120).returncode == 0:
            neu.replace(datei)
    except (OSError, subprocess.TimeoutExpired) as f:
        print("rastona:", f, file=log, flush=True)


def mono_fehlt():
    """Programme für .NET brauchen „Mono“. Fedora, Arch und Void bringen es mit, sonst lädt Wine es von seiner eigenen Seite."""
    return not (ordner() / "drive_c/windows/mono").is_dir()


def monodatei(wurzeln=("/usr/lib/x86_64-linux-gnu/wine", "/usr/lib/i386-linux-gnu/wine", "/usr/lib/wine", "/usr/lib64/wine", "/usr/lib64/wine-wow64/wine", "/opt/wine-stable/lib/wine", "/opt/wine-stable/lib64/wine")):
    """Name der Datei mit „Mono“, die genau zu diesem Wine gehört, etwa wine-mono-8.1.0-x86.msi. Er steht in Wine selbst."""
    for w in wurzeln:
        for p in Path(w).glob("*-windows/appwiz.cpl"):
            if m := re.search(rb"wine-mono-[\d.]+-x86\.msi", p.read_bytes().replace(b"\0", b"")):
                return m[0].decode()
    return ""


def lade_mono(melde):
    """Lädt „Mono“ in den Zwischenspeicher von Wine. Ob die Datei echt ist, prüft Wine vor dem Einrichten an ihrer Prüfsumme."""
    name = monodatei()
    if not name:
        raise OSError("Fassung von Mono unbekannt")
    ziel = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "wine" / name
    if ziel.exists():
        return ziel
    nummer = name.split("-")[2]
    fehler = None
    ziel.parent.mkdir(parents=True, exist_ok=True)
    for quelle in (f"https://dl.winehq.org/wine/wine-mono/{nummer}/{name}", f"https://github.com/wine-mono/wine-mono/releases/download/wine-mono-{nummer}/{name}"):
        halb = ziel.with_suffix(".rastona")
        try:
            with urllib.request.urlopen(quelle, timeout=20) as r, open(halb, "wb") as d:
                ganz, da = int(r.headers.get("Content-Length") or 0), 0
                while stueck := r.read(1 << 18):
                    d.write(stueck)
                    da += len(stueck)
                    if ganz:
                        melde(da * 100 // ganz)
            if ganz and da != ganz:
                raise OSError("unvollständig geladen")
            halb.replace(ziel)
            return ziel
        except (OSError, http.client.HTTPException) as f:     # URLError gehört dazu
            fehler = f
            halb.unlink(missing_ok=True)
    raise OSError(f"Mono ließ sich nicht laden: {fehler}")


def starterliste():
    """{Datei: Zeitpunkt} aller Einträge, die Wine ins Startmenü gelegt hat."""
    aus = {}
    for p in starterordner().rglob("*.desktop") if starterordner().is_dir() else ():
        try:
            aus[str(p)] = p.stat().st_mtime_ns
        except OSError:
            pass
    return aus


def neue_starter(vorher):
    """Was seitdem dazukam, ohne Hilfe, Lizenz und Deinstallation; das Wichtigste zuerst."""
    neu = [p for p, t in starterliste().items() if vorher.get(p) != t]
    namen = {}
    for p in neu:
        m = re.search(r"^Name=(.+)$", Path(p).read_text("utf-8", "replace") if Path(p).exists() else "", re.M)
        if m and not NEBENSACHE.search(m[1]):
            namen.setdefault(m[1].strip(), p)
    return [{"name": n, "datei": p} for n, p in sorted(namen.items(), key=lambda t: len(t[0]))]


class Vertraut:
    """Programme, die schon einmal bestätigt wurden, erkannt am Inhalt und an den Bausteinen (.dll) daneben, die Windows-Programme von allein mitladen.
    Eine ausgetauschte Datei oder ein neuer Baustein fragt wieder."""
    def __init__(self):
        self.datei = einstellungen.ordner() / "windows.json"
        try:
            alt = json.loads(self.datei.read_text("utf-8"))
        except (OSError, ValueError):
            alt = {}
        d = alt.get("vertraut") if isinstance(alt, dict) else None
        self.alle = {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}

    @staticmethod
    def kennung(pfad):
        h = hashlib.sha256()
        with open(pfad, "rb") as d:
            while stueck := d.read(1 << 20):
                h.update(stueck)
        daneben = []
        with os.scandir(os.path.dirname(os.path.abspath(pfad))) as ordner:
            for e in ordner:
                if e.name.lower().endswith((".dll", ".drv", ".local", ".manifest")):
                    s = e.stat()
                    daneben.append((e.name, s.st_size, s.st_mtime_ns))
        if daneben:         # Größe und Zeit genügen und dauern auch bei großen Spielen nicht
            h.update(repr(sorted(daneben)).encode("utf-8", "surrogateescape"))
        return h.hexdigest()

    def merke(self, kennung, name):
        self.alle[kennung] = name
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        einstellungen.sichere(self.datei, {"vertraut": self.alle})


def ist_fertig_geladen(pfad, jetzt=None):
    """Liegt hier eine frische, vollständige .exe oder .msi? Browser legen den Namen oft schon vor dem Laden leer an."""
    p = Path(pfad)
    try:
        s = p.stat()
        if p.suffix.lower() not in ENDUNGEN or not p.is_file() or s.st_size < 512 or (jetzt or time.time()) - max(s.st_ctime, s.st_mtime) > 120:
            return False
        if any(Path(str(p) + e).exists() for e in (".part", ".crdownload", ".download", ".opdownload")):
            return False
        return windowsdatei.ist_windowsdatei(p)
    except OSError:
        return False


# ------------------------------------------------------------ Mit Fenster
def helfer_klasse():
    from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
    from gi.repository import Gio, GLib

    from . import dateiverwalter, design, programme, skins

    class Helfer(QObject):
        """Die Schritte: start, frage, holen, vorbereiten, mono, laeuft, fertig, fehler; dazu geht_nicht."""
        geaendert = pyqtSignal()
        schluss = pyqtSignal()
        _ruf = pyqtSignal(object)

        def __init__(self, pfad=""):
            super().__init__()
            self._ruf.connect(lambda f: f())
            self.werte_ = {"stand": "start", "name": "", "hersteller": "", "datei": "", "einrichter": False, "bild": "", "linux": None, "fortschritt": -1, "zeile": "", "text": "",
                           "befehl": "", "programme": [], "bereit": bereit(), "netz": False, "wo": "", "erster": False, "leer": not eingerichtet()}
            self.schrift = design.schriftart()
            self.farben_ = self.lies_skin()
            self.vertraut, self.pfad, self.info, self.kennung = Vertraut(), None, None, ""
            self.p, self.start, self.vorher, self.still, self.mono_versucht, self.stelle = None, 0.0, {}, False, False, 0
            self.uhr = QTimer(self, interval=300)
            self.uhr.timeout.connect(self.sieh_nach)
            if pfad:
                self.nimm(pfad)

        def rufe(self, f):
            self._ruf.emit(f)

        def setze(self, **neu):
            self.werte_ = {**self.werte_, **neu}
            self.geaendert.emit()

        def lies_skin(self):
            e = einstellungen.Einstellungen()
            alle = skins.alle_skins()
            grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
            try:
                s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
            except (ValueError, TypeError, KeyError):
                s = skins.fertig(grund, {}, skins.stark(e))
            self.bastler = e["system"].get("rastona.erweitert") is True
            f = dateiverwalter.farben(s)
            return {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": s["werte"]["tempo"], "schrift": self.schrift, "ordner": f["akzent"]}

        farben = pyqtProperty("QVariant", lambda s: s.farben_, constant=True)
        w = pyqtProperty("QVariant", lambda s: s.werte_, notify=geaendert)
        erweitert = pyqtProperty(bool, lambda s: s.bastler, constant=True)

        # ---- Welche Datei?
        def nimm(self, pfad):
            self.pfad = Path(pfad).absolute()
            leer = {"name": self.pfad.name, "datei": self.pfad.name, "wo": str(self.pfad.parent), "linux": None, "bild": "", "hersteller": "", "befehl": ""}
            try:
                self.info = i = windowsdatei.lies(self.pfad)
            except OSError as f:
                self.setze(**leer, stand="geht_nicht", text=f"Diese Datei lässt sich nicht lesen: {f.strerror}")
                return
            linux = linuxfassung(i, self.pfad.name)
            if linux:
                da = next((k for k in (*linux.get("da", []), linux.get("flathub", "")) if k and programme_da(k)), "")
                ziel = linux.get("web") or linux.get("netz") or ("https://flathub.org/de/apps/" + linux["flathub"] if linux.get("flathub") else "")
                linux = {"name": linux["name"], "da": da, "ziel": "" if da else ziel, "web": "web" in linux, "geht": linux.get("geht", True),
                         "text": f"{linux['name']} ist auf diesem Rechner schon da." if da and not linux.get("text") else linux.get("text") or f"{linux['name']} gibt es auch für Linux. Das läuft besser und bekommt Updates."}
            self.setze(**{**leer, "name": windowsdatei.name(i), "hersteller": i["hersteller"], "einrichter": i["einrichter"], "netz": i["netz"], "linux": linux,
                          "bild": "data:image/x-icon;base64," + base64.b64encode(i["bild"]).decode() if i["bild"] else "", "stand": "frage"})
            grund = ("Das ist keine Datei für Windows." if i["art"] == "kein" else "Dieses Programm ist für ganz alte Rechner gebaut. Dafür gibt es „DOSBox“." if i["art"] == "dos"
                     else "Dieses Programm ist für Rechner mit ARM-Prozessor gebaut. Lade die Fassung für „x64“ herunter." if i["bits"] == "arm"
                     else "Das ist ein Baustein für Windows selbst und kein Programm, das sich öffnen lässt." if i["treiber"]
                     else "Windows-Programme laufen nur auf Rechnern mit Intel- oder AMD-Prozessor. Deiner hat einen anderen." if not rechner_taugt()
                     else linux["text"] if linux and not linux["geht"] else "")
            if grund:
                self.setze(stand="geht_nicht", text=grund)
                return
            if self.vertraut.alle and self.werte_["bereit"] and eingerichtet():
                self.setze(stand="pruefe")
                threading.Thread(target=self.pruefe, daemon=True).start()

        def pruefe(self):
            try:
                k = self.vertraut.kennung(self.pfad)
            except OSError:
                k = ""

            def da():
                self.kennung = k
                if k in self.vertraut.alle and not self.info["einrichter"]:
                    self.still = True
                    self.vorbereiten()
                else:
                    self.setze(stand="frage")
            self.rufe(da)

        @pyqtSlot(result=bool)
        def still_(self):
            """Startet ein schon bestätigtes Programm, zeigt sich der Assistent nur, wenn es schiefgeht."""
            return self.still

        @pyqtSlot()
        def waehle(self):
            """Auswahlfenster für die Startseite."""
            def arbeit():
                o = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or str(Path.home())
                try:
                    r = subprocess.run(["zenity", "--file-selection", "--title=Windows-Programm aussuchen", f"--filename={o}/", "--file-filter=Windows-Programme | *.exe *.EXE *.msi *.MSI"],
                                       capture_output=True, text=True)
                except OSError:
                    self.rufe(lambda: self.setze(zeile="Öffne „Dateien“ und klicke das Programm dort doppelt an."))
                    return
                p = r.stdout.rstrip("\n")
                if r.returncode == 0 and p:
                    self.rufe(lambda: self.nimm(p))
            threading.Thread(target=arbeit, daemon=True).start()

        # ---- Wine holen und vorbereiten
        @pyqtSlot(bool)
        def los(self, merken=False):
            if self.werte_["stand"] not in ("frage", "fehler", "fertig", "start"):
                return
            self.merken = merken
            self.setze(erster=not (self.werte_["bereit"] and eingerichtet()))
            bits = self.info["bits"] if self.info and self.info["bits"] in (32, 64) else 0
            if system.unveraenderlich() and not bereit(bits):
                self.setze(stand="fehler", text="Bei deinem Linux ist das Grundsystem gesperrt. Hole dir „Bottles“. Danach klickst du die Datei mit der rechten Maustaste an und wählst „Öffnen mit“ und „Bottles“.", befehl="")
            elif bereit(bits):
                self.vorbereiten()
            else:
                self.hole()

        def hole(self):
            self.setze(stand="holen", fortschritt=-1, zeile="", befehl="")

            def arbeit():
                ende, letzte = 127, ""
                if shutil.which("pkexec") and HOLEN.exists():
                    protokoll().parent.mkdir(parents=True, exist_ok=True)
                    # Ausgabe in eine Datei statt in ein Rohr: Endet Rastona vorzeitig, richtet die Paketverwaltung trotzdem zu Ende ein.
                    with open(protokoll(), "w", encoding="utf-8") as log, open(protokoll(), encoding="utf-8", errors="replace") as mit:
                        p = subprocess.Popen(["pkexec", str(HOLEN)], stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                        rest, lebt = "", True
                        while lebt:
                            lebt = p.poll() is None
                            *zeilen, rest = (rest + mit.read()).split("\n")
                            stand = [int(z[12:]) for z in zeilen if re.fullmatch(r"fortschritt \d+", z)]
                            texte = [z.strip() for z in zeilen if z.strip() and not z.startswith("fortschritt ")]
                            letzte = texte[-1] if texte else letzte
                            if zeilen:
                                self.rufe(lambda n=stand[-1:], z=letzte: self.setze(zeile=z[:120], **({"fortschritt": min(n[0], 100)} if n else {})))
                            time.sleep(.3 if lebt else 0)
                        ende = p.returncode
                self.rufe(lambda: self.geholt(ende, letzte))
            threading.Thread(target=arbeit, daemon=True).start()

        def geholt(self, code, letzte):
            bits = self.info["bits"] if self.info and self.info["bits"] in (32, 64) else 0
            self.setze(bereit=bereit(bits), fortschritt=-1, zeile="")
            if self.werte_["bereit"]:
                self.vorbereiten()
            elif code == 126:       # Passwortfenster geschlossen
                self.setze(stand="frage" if self.pfad else "start", zeile="Ohne Passwort kann Rastona die Windows-Hilfe nicht einrichten.")
            else:
                hinweis = "" if code == 127 or not letzte else f"\nLetzte Meldung: {letzte[:200]}"
                self.setze(stand="fehler", text="Die Windows-Hilfe „Wine“ ließ sich nicht einrichten. Dieser Befehl versucht es im Terminal noch einmal." + hinweis,
                           befehl=("doas " if system.familie() == "alpine" else "sudo ") + str(HOLEN))

        def vorbereiten(self):
            if eingerichtet() and not schriften_fehlen():
                self.starte()
                return
            self.setze(stand="vorbereiten", zeile="")

            def arbeit():
                protokoll().parent.mkdir(parents=True, exist_ok=True)
                with open(protokoll(), "a", encoding="utf-8") as log:
                    gut = eingerichtet() or bereite_vor(log)
                    if gut:
                        trage_schriften_ein(log)
                self.rufe(lambda: self.starte() if gut else self.setze(stand="fehler", text="Der Platz für Windows-Programme ließ sich nicht anlegen. Ist die Festplatte voll? Rastona braucht etwa 2 GB.", befehl=""))
            threading.Thread(target=arbeit, daemon=True).start()

        # ---- Starten und zusehen
        def starte(self):
            self.setze(leer=not eingerichtet())
            if self.pfad is None:       # von der Startseite aus eingerichtet
                self.setze(stand="start", bereit=True)
                return
            if self.info["netz"] and mono_fehlt() and not self.mono_versucht:
                self.hole_mono()
                return
            if getattr(self, "merken", False):
                self.merke()
            self.vorher = starterliste()
            protokoll().parent.mkdir(parents=True, exist_ok=True)
            with open(protokoll(), "a", encoding="utf-8") as log:
                print(f"\n== {time.strftime('%F %T')} {self.pfad.name}", file=log, flush=True)
                self.stelle = log.tell()
                try:
                    self.p = subprocess.Popen(startbefehl(self.pfad, self.info["art"]), cwd=self.pfad.parent, env=umgebung(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
                except OSError as f:
                    self.setze(stand="fehler", text=f"Wine startet nicht: {f.strerror}", befehl="")
                    return
            self.start = time.monotonic()
            self.ende = None
            self.setze(stand="laeuft", programme=[], befehl="")
            self.uhr.start()

        def hole_mono(self):
            """Holt den Baustein für .NET und startet danach das Programm. Wine selbst bietet das unter Debian, Ubuntu und Mint nicht an."""
            self.mono_versucht, self.still = True, False
            self.setze(stand="mono", fortschritt=0, zeile="")

            def arbeit():
                gut = False
                with open(protokoll(), "a", encoding="utf-8") as log:
                    try:
                        datei = lade_mono(lambda n: self.rufe(lambda: self.setze(fortschritt=n)))
                        self.rufe(lambda: self.setze(fortschritt=-1))
                        subprocess.run(["wine", "control.exe", "appwiz.cpl", "install_mono"], env=umgebung(), cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=600)
                        gut = not mono_fehlt()
                        if not gut:         # beschädigt? Dann beim nächsten Mal neu laden
                            datei.unlink(missing_ok=True)
                    except (OSError, subprocess.TimeoutExpired) as f:
                        print("rastona:", f, file=log)
                self.rufe(self.starte if gut else self.ohne_mono)
            threading.Thread(target=arbeit, daemon=True).start()

        def ohne_mono(self):
            self.mono_versucht = False      # „Noch einmal“ versucht es wieder
            self.setze(stand="fehler", befehl="", text="Dieses Programm braucht den Baustein „Mono“. Er ließ sich nicht laden. Hast du Internet?")

        def merke(self):
            pfad, name = self.pfad, self.werte_["name"]

            def arbeit():
                try:
                    k = self.kennung or self.vertraut.kennung(pfad)
                    self.vertraut.merke(k, name)
                except OSError as f:
                    print("rastona: nicht gemerkt:", f, file=sys.stderr)
            self.merker = threading.Thread(target=arbeit)       # kein Dämon: Das Merken soll auch zu Ende gehen, wenn das Fenster zugeht
            self.merker.start()

        def sieh_nach(self):
            seit = time.monotonic() - self.start
            code = self.p.poll()
            if not self.info["einrichter"]:
                if code is None:
                    if seit > 6:        # läuft; ab hier stört der Assistent nur
                        self.uhr.stop()
                        self.schluss.emit()
                    return
                self.uhr.stop()
                if code and seit < 20:
                    self.misslungen()
                else:
                    self.schluss.emit()
                return
            neu = neue_starter(self.vorher)
            if neu != self.werte_["programme"]:
                self.setze(programme=neu)
            if code is None:
                return
            if self.ende is None:
                self.ende = time.monotonic()
            if self.werte_["stand"] == "laeuft":
                # Manche Installationsprogramme reichen die Arbeit weiter und enden selbst sofort; Wine legt Einträge erst danach an.
                if neu and time.monotonic() - self.ende > 1 or not code and time.monotonic() - self.ende > 5:
                    self.setze(stand="fertig")
                elif code and time.monotonic() - self.ende > 3:
                    self.uhr.stop()
                    self.misslungen()

        def fehlt_mono(self):
            try:
                with open(protokoll(), encoding="utf-8", errors="replace") as d:
                    d.seek(self.stelle)
                    return "Wine Mono is not installed" in d.read(1 << 20)
            except OSError:
                return False

        def misslungen(self):
            self.still = False
            if mono_fehlt() and not self.mono_versucht and self.fehlt_mono():
                self.hole_mono()
                return
            self.setze(stand="fehler", befehl="", text="Das Programm hat sich gleich wieder beendet." if not self.info["einrichter"] else "Es wurde nichts eingerichtet. Vielleicht hast du abgebrochen, oder das Programm verträgt sich nicht mit Linux.")

        # ---- Danach
        @pyqtSlot(str)
        def oeffne(self, datei):
            i = programme.starter(datei)
            if i:
                i.launch([], None)
                self.schluss.emit()

        @pyqtSlot(str)
        def oeffneProgramm(self, kennung):
            try:
                Gio.DesktopAppInfo.new(kennung + ".desktop").launch([], None)
                self.schluss.emit()
            except (TypeError, GLib.Error) as f:
                self.setze(zeile=str(f))

        @pyqtSlot(str)
        def adresse(self, a):
            ziel = {"bottles": BOTTLES, "winedb": WINEDB, "anleitung": system.ANLEITUNG + "#11-windows-programme"}.get(a, a)
            try:
                Gio.AppInfo.launch_default_for_uri(ziel, None)
            except GLib.Error:
                self.setze(zeile=f"Kein Internetprogramm gefunden. Die Adresse: {ziel}")

        @pyqtSlot()
        def zeigeProtokoll(self):
            programme.oeffne(protokoll())

        @pyqtSlot(str)
        def kopiere(self, text):
            from PyQt6.QtGui import QGuiApplication
            QGuiApplication.clipboard().setText(text)

        @pyqtSlot(str)
        def werkzeug(self, was):
            """uninstaller = Liste der eingerichteten Programme, winecfg = Einstellungen von Wine"""
            if was in ("uninstaller", "winecfg") and eingerichtet() and shutil.which("wine"):
                subprocess.Popen(["wine", was], env=umgebung(), cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def programme_da(kennung):
        try:
            return Gio.DesktopAppInfo.new(kennung + ".desktop") is not None
        except TypeError:
            return False
    return Helfer


def main(a):
    if a[:1] == ["--entfernen"] and eingerichtet() and shutil.which("wine"):
        os.execvpe("wine", ["wine", "uninstaller"], umgebung())
    pfad = next((x for x in a if not x.startswith("--")), "")
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder, design
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-windows"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-windows")
    app.setDesktopFileName("rastona-windows")
    app.setQuitOnLastWindowClosed(False)
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-windows.svg"), Path(__file__).parent.parent / "paket/rastona-windows.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    h = helfer_klasse()(pfad)
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    h.schluss.connect(app.quit)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/windows/Windows.qml")))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    del maschine        # vor dem Helfer, auf den die Oberfläche zugreift
    return code
