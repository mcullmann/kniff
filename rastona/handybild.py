"""Das Handy als Bildschirm, Webcam und Mikrofon.

  Android   scrcpy über das Kabel. Es braucht am Handy „USB-Debugging“. Für die Webcam schreibt scrcpy in eine virtuelle Kamera
            (Kernelmodul v4l2loopback), der Ton geht in ein virtuelles Mikrofon (pactl).
  iPhone    nur der Bildschirm, über „Bildschirmsynchronisierung“ (AirPlay) mit UxPlay.

Der obere Teil sieht nach und rechnet. main() begleitet eine laufende Übertragung in einem eigenen Vorgang: So bleibt das Bild stehen,
wenn das Fenster „Handy“ zugeht, und hinterher räumt jemand auf.
"""
import ctypes
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
from pathlib import Path

from . import start

FASSUNG, SUMME, GROESSE = "5.2", "b5a13b73dd82d39dd2816b68e28c2f1ef8944d116b29b21b7f0ffd4cda174a9d", 18213104
QUELLE = f"https://github.com/Genymobile/scrcpy/releases/download/v{FASSUNG}/scrcpy-linux-x86_64-v{FASSUNG}.tar.gz"
HOLEN = Path("/usr/share/rastona/handybild-holen")
KAMERANAME, MIKRONAME = "Handy-Kamera", "Handy-Mikrofon"
SENKE, MIKRO = "rastona_handy", "rastona_handymikrofon"
PORT = 1740         # und die zwei danach; liegt in der Freigabe von „handy-firewall“
ADBPORT = 5037
ARTEN = "schirm", "webcam", "iphone"


# ------------------------------------------------------------ Programme
def ordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/scrcpy"


def laufordner():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")


def eigenes():
    """Das von Rastona geladene Programm oder None."""
    p = ordner() / f"scrcpy-linux-x86_64-v{FASSUNG}" / "scrcpy"
    return p if p.is_file() else None


def neu_genug(text):
    """Die Kamera gibt es ab scrcpy 2.2. Mint 22 und Ubuntu 24.04 liefern 1.25."""
    m = re.search(r"scrcpy v?(\d+)\.(\d+)", text)
    return bool(m) and (int(m[1]), int(m[2])) >= (2, 2)


def programm():
    """Weg zu scrcpy: das eigene oder das der Distribution, wenn es neu genug ist."""
    if p := eigenes():
        return str(p)
    if not (p := shutil.which("scrcpy")):
        return ""
    try:
        return p if neu_genug(subprocess.run([p, "--version"], capture_output=True, text=True, timeout=10).stdout) else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def holbar():
    return platform.machine() == "x86_64"


def lade(melde):
    """Lädt scrcpy samt adb von seinen Entwicklern, prüft die Prüfsumme und legt es in den eigenen Ordner."""
    o = ordner()
    o.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(o).free < 200_000_000:
        raise ValueError("Auf der Platte ist zu wenig Platz.")
    teil, neu = o / "laedt.tar.gz", o / "neu"
    h, da = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(QUELLE, timeout=30) as r, open(teil, "wb") as f:
            while stueck := r.read(1 << 18):
                f.write(stueck)
                h.update(stueck)
                da += len(stueck)
                melde(min(99, 100 * da // GROESSE))
        if h.hexdigest() != SUMME:
            raise ValueError("Die geladene Datei ist nicht die erwartete.")
        shutil.rmtree(neu, ignore_errors=True)
        with tarfile.open(teil) as t:
            t.extractall(neu, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))      # nichts außerhalb des Ordners
        fertig = o / f"scrcpy-linux-x86_64-v{FASSUNG}"
        shutil.rmtree(fertig, ignore_errors=True)
        (neu / fertig.name).rename(fertig)
    finally:
        teil.unlink(missing_ok=True)
        shutil.rmtree(neu, ignore_errors=True)


def adb():
    """Ein vorhandenes adb geht vor: Zwei verschiedene Fassungen beenden sich gegenseitig den Dienst."""
    if p := shutil.which("adb"):
        return p
    p = eigenes()
    return str(p.parent / "adb") if p else ""


def rufe_adb(*a, frist=15):
    try:
        return subprocess.run([adb(), *a], capture_output=True, text=True, errors="replace", timeout=frist, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def adb_laeuft():
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", ADBPORT)) == 0


def marke():
    """Liegt da, wenn Rastona den Dienst von adb gestartet hat. Nur dann beendet Rastona ihn auch."""
    return laufordner() / "rastona-adb"


def starte_adb():
    if adb() and not adb_laeuft():
        rufe_adb("start-server", frist=30)
        marke().touch()


def beende_adb():
    if marke().exists():
        marke().unlink(missing_ok=True)
        rufe_adb("kill-server")


# ------------------------------------------------------------ Nachsehen
def lies_liste(text):
    """„adb devices -l“ → [{id, zustand, name}]"""
    aus = []
    for z in text.splitlines():
        m = re.match(r"(\S+)\s+(device|unauthorized|offline|authorizing|connecting|recovery|sideload|bootloader|no permissions)\b(.*)", z)
        if m and not m[1].startswith("*"):
            n = re.search(r"model:(\S+)", m[3])
            aus.append({"id": m[1], "zustand": m[2], "name": n[1].replace("_", " ") if n else ""})
    return aus


def lage(liste, usb):
    """usb wie von handyhilfe.am_usb(). Woran es gerade liegt: da, frage, rechte, warte, aus (USB-Debugging fehlt), apfel oder kein."""
    zustaende = {g["zustand"] for g in liste}
    for z, wort in (("device", "da"), ("unauthorized", "frage"), ("no permissions", "rechte")):
        if z in zustaende:
            return wort
    if zustaende:
        return "warte"
    return "aus" if any(not h["apfel"] for h in usb) else "apfel" if usb else "kein"


def kamera(wurzel="/sys/class/video4linux"):
    """Die virtuelle Kamera, etwa /dev/video4. Eine fremde, zum Beispiel die von OBS, genügt auch."""
    andere = ""
    for p in sorted(Path(wurzel).glob("video*")):
        try:
            if (p / "max_openers").exists():       # diese Angabe hat nur v4l2loopback
                if (p / "name").read_text().strip() == KAMERANAME:
                    return "/dev/" + p.name
                andere = andere or "/dev/" + p.name
        except OSError:
            pass
    return andere


def stand():
    """Was gerade läuft: {} oder {pid, art, stand: startet|laeuft|fehler, text}"""
    p = laufordner() / "rastona-handybild.json"
    try:
        s = json.loads(p.read_text("utf-8"))
        lebt = b"handybild" in Path(f"/proc/{int(s['pid'])}/cmdline").read_bytes()
    except FileNotFoundError:
        lebt = False
        if not p.exists():
            return {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return s if lebt or s.get("stand") == "fehler" else {}


def merke_stand(art, wie, text="", pid=0):
    p = laufordner() / "rastona-handybild.json"
    neu = p.with_suffix(".neu")
    neu.write_text(json.dumps({"pid": pid or os.getpid(), "art": art, "stand": wie, "text": text}), "utf-8")
    neu.replace(p)


def vergiss_stand():
    (laufordner() / "rastona-handybild.json").unlink(missing_ok=True)


def beende(frist=6):
    """Beendet eine laufende Übertragung und wartet, bis aufgeräumt ist."""
    s = stand()
    if s and s["stand"] != "fehler":
        try:
            os.kill(s["pid"], signal.SIGTERM)
        except OSError:
            pass
        ende = time.monotonic() + frist
        while time.monotonic() < ende and (n := stand()) and n["pid"] == s["pid"] and n["stand"] != "fehler":
            time.sleep(.1)
    vergiss_stand()


def starte(auftrag):
    """auftrag: {art, geraet, seite, mikro, drehung, pin, titel}. Läuft weiter, auch wenn das Fenster „Handy“ zugeht."""
    beende()
    p = subprocess.Popen(start("rastona.handybild"), cwd=Path(__file__).parent.parent,
                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, start_new_session=True)
    with p.stdin:           # über die Eingabe, weil andere Konten Befehlszeilen lesen können
        p.stdin.write(json.dumps({**auftrag, "fenster": os.getpid()}).encode())
    threading.Thread(target=p.wait, daemon=True).start()        # sonst bleibt es nach seinem Ende als Zombie stehen
    merke_stand(auftrag["art"], "startet", pid=p.pid)       # sofort, damit das Fenster nicht kurz „nichts läuft“ zeigt


# ------------------------------------------------------------ Befehle
def befehl(a, scrcpy="scrcpy", video=""):
    """Der Aufruf für einen Auftrag."""
    if a["art"] == "iphone":
        return ["uxplay", "-n", a["titel"], "-nh", "-p", str(PORT)]        # Der Code steht nicht hier: Die Befehlszeile kann jedes Konto am Rechner lesen.
    b = [scrcpy, "--serial=" + a["geraet"]]
    if a["art"] == "schirm":
        return b + ["--window-title=" + a["titel"], "--stay-awake", "--shortcut-mod=ralt"]      # Alt links bleibt für Rastona frei
    b += ["--video-source=camera", "--camera-facing=" + a["seite"], "--camera-ar=16:9", "--max-size=1920", "--v4l2-sink=" + video, "--window-title=" + a["titel"], "--window-width=480", "--stay-awake"]
    if a["drehung"]:
        b.append(f"--capture-orientation={a['drehung']}")
    return b + (["--audio-source=mic", "--audio-buffer=40"] if a["mikro"] else ["--no-audio"])


def startdatei(pin):
    """Der Code für UxPlay in einer Datei, die nur das eigene Konto lesen kann."""
    p = laufordner() / "rastona-uxplayrc"
    p.unlink(missing_ok=True)
    with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(f"pin {pin}\n")
    return p


def stirb_mit():
    """Läuft im neuen Vorgang: Wird der Begleiter abgeschossen, endet auch das Programm mit der Kamera."""
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)       # PR_SET_PDEATHSIG


FEHLER = ((r"before Android 12|requires Android 12", "Für die Webcam braucht das Handy Android 12 oder neuer."),
          (r"No matching camera|Camera id not found", "Diese Kamera hat das Handy nicht. Nimm die andere."),
          (r"camera_?disabled|disabled by policy", "Das Handy erlaubt die Kamera gerade nicht. Schalte am Handy den Kamerazugriff ein."),
          (r"in use|Camera (error|disconnected|capture)|CameraAccess", "Die Kamera am Handy ist besetzt. Schließe dort alle Apps, die sie benutzen."),
          (r"Failed to open output device|Failed to write header", "Die virtuelle Kamera ist besetzt. Schließe das Programm, das sie gerade benutzt, und starte noch einmal."),
          (r"Device disconnected|device .*not found|Could not find any ADB device|device offline", "Das Handy ist weg. Steckt das Kabel noch?"),
          (r"unauthorized", "Das Handy hat diesen Rechner noch nicht erlaubt. Sieh auf seinen Bildschirm."),
          (r"Address already in use|raop_init2? failed", "Der Anschluss für das iPhone ist schon belegt. Läuft UxPlay schon?"),
          (r"dnssd|avahi|DNSServiceRegister", "Der Rechner kann sich im WLAN nicht bemerkbar machen. Dafür muss der Dienst „avahi-daemon“ laufen."))


def erklaere(ausgabe, code, art="schirm"):
    """Aus der Ausgabe des Programms ein Satz für Menschen; leer, wenn alles in Ordnung war."""
    if code == 0 and "*** ERROR" not in ausgabe:       # UxPlay meldet auch nach einem Fehler 0
        return ""
    for muster, satz in FEHLER:
        if re.search(muster, ausgabe, re.I):
            return satz
    if art == "iphone":
        return "Das Programm für den iPhone-Bildschirm ist abgebrochen. Versuche es noch einmal."
    return "Das Bild vom Handy ist abgebrochen. Zieh das Kabel ab, stecke es wieder an und versuche es noch einmal."


# ------------------------------------------------------------ Ton
def pactl(*a):
    try:
        return subprocess.run(["pactl", *a], capture_output=True, text=True, timeout=5, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return None


class Mikrofon:
    """Ein Ausgang, den niemand hört, und ein Mikrofon, das ihn weitergibt."""
    def __init__(self):
        r = pactl("list", "short", "modules")          # Reste, falls der letzte Begleiter abgestürzt ist
        self.module = [z.split("\t")[0] for z in (r.stdout.splitlines() if r else ()) if f"sink_name={SENKE}" in z or f"source_name={MIKRO}" in z]
        self.weg()
        for a in (("module-null-sink", "sink_name=" + SENKE, "sink_properties=device.description=" + MIKRONAME),
                  ("module-remap-source", f"master={SENKE}.monitor", "source_name=" + MIKRO, "source_properties=device.description=" + MIKRONAME)):
            r = pactl("load-module", *a)
            if r is None or r.returncode:
                self.weg()
                return
            self.module.append(r.stdout.strip())

    @staticmethod
    def umgebung():
        """Eigener Name, damit sich der Ton nicht den Ausgang für „Bildschirm zeigen“ merkt; die Verschiebung merkt sich das System je Name."""
        return {"SDL_AUDIO_DRIVER": "pulseaudio", "SDL_AUDIODRIVER": "pulseaudio", "PULSE_PROP_OVERRIDE": f"application.name='{MIKRONAME}' application.id='rastona.handymikrofon'"}

    def fange(self, pid):
        """Schiebt den Ton von scrcpy ins Mikrofon. scrcpy selbst nimmt immer die Lautsprecher."""
        r = pactl("-f", "json", "list", "sink-inputs")
        s = pactl("-f", "json", "list", "sinks")
        try:
            ziel = next(x["index"] for x in json.loads(s.stdout) if x["name"] == SENKE)
            for e in json.loads(r.stdout):
                if e["properties"].get("application.process.id") == str(pid):
                    return e["sink"] == ziel or pactl("move-sink-input", str(e["index"]), SENKE).returncode == 0
        except (AttributeError, KeyError, ValueError, StopIteration):
            pass
        return False

    def weg(self):
        for m in reversed(self.module):
            pactl("unload-module", m)
        self.module = []


# ------------------------------------------------------------ Begleiter
def main():
    a = json.load(sys.stdin)
    art = a["art"]
    merke_stand(art, "startet")
    mikro = kind = None
    zu_ende = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda *_: zu_ende.set())
    umgebung = {**os.environ}
    if art == "iphone":
        umgebung["UXPLAYRC"] = str(startdatei(a["pin"]))
    else:
        umgebung["ADB"] = adb()
    if art == "webcam" and a["mikro"]:
        mikro = Mikrofon()
        umgebung |= mikro.umgebung()
    zeilen, laeuft, stumm = [], False, False
    try:
        oben, unten = os.openpty()          # In eine Röhre schreiben die Programme erst nach vielen Kilobyte, in ein Terminal jede Zeile sofort.
        try:
            kind = subprocess.Popen(befehl(a, programm(), kamera()), env=umgebung, stdin=subprocess.DEVNULL, stdout=unten, stderr=unten, preexec_fn=stirb_mit)
        except OSError as f:
            merke_stand(art, "fehler", f"Das Programm ließ sich nicht starten: {f.strerror}")
            return 1
        finally:
            os.close(unten)

        def lies():
            try:
                with open(oben, encoding="utf-8", errors="replace") as f:
                    for z in f:
                        zeilen.append(z)
                        del zeilen[:-200]
            except OSError:         # So endet ein Terminal, wenn auf der anderen Seite niemand mehr ist.
                pass
        leser = threading.Thread(target=lies, daemon=True)
        leser.start()
        gefangen = mikro is None
        while kind.poll() is None and not zu_ende.is_set():
            text = "".join(zeilen)
            if not gefangen:
                gefangen = mikro.fange(kind.pid)
            if not laeuft and re.search(r"texture:|v4l2 sink started" if art != "iphone" else r"Initialized server socket", text, re.I):
                laeuft = True
                merke_stand(art, "laeuft")
            if laeuft and not stumm and mikro and re.search(r"Audio disabled|Failed to start audio capture|Audio capture error", text):
                stumm = True
                merke_stand(art, "laeuft", "Der Ton vom Handy fehlt. Mikrofon geht ab Android 11. Bei Android 11 muss das Handy beim Start entsperrt sein.")
            if art == "iphone" and not Path(f"/proc/{a.get('fenster', 0)}").exists():
                zu_ende.set()           # Das Fenster ist abgestürzt: Dann soll auch niemand mehr auf ein iPhone warten.
            zu_ende.wait(.05 if not gefangen else .3)
        if kind.poll() is None:
            kind.terminate()
            try:
                kind.wait(4)
            except subprocess.TimeoutExpired:
                kind.kill()
                kind.wait()
        leser.join(1)
        satz = "" if zu_ende.is_set() else erklaere("".join(zeilen), kind.returncode, art)
        if satz:
            print("rastona:", "".join(zeilen[-15:]), file=sys.stderr)
            merke_stand(art, "fehler", satz)
        else:
            vergiss_stand()
        return 0
    finally:
        if mikro:
            mikro.weg()
        if art == "iphone":
            (laufordner() / "rastona-uxplayrc").unlink(missing_ok=True)
        if art != "iphone" and not Path(f"/proc/{a.get('fenster', 0)}").exists():
            beende_adb()


if __name__ == "__main__":
    sys.exit(main())
