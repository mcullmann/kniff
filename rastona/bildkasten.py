"""Liest fremde Bilder in einem abgeschotteten Vorgang. Heraus kommen nur Bildpunkte.

Schon wer einen Ordner öffnet, lässt fremde Dateien lesen: Downloads, einen Stick, Anhänge. Bildformate sind verwickelt, und in ihren Lesern stecken immer
wieder Fehler, mit denen eine präparierte Datei Befehle ausführen kann. Hier liest deshalb ein eigener Vorgang ohne Netz, ohne Heimordner und ohne Verbindung
zur Sitzung, für jedes Bild ein neues Kind. Er bekommt die Datei als offenen Griff, nicht als Pfad. Auch das Ergebnis fremder Vorschauprogramme (PDF, Videos) wird
drinnen gelesen.

Zuerst dient bubblewrap als Kasten. Verbietet der Rechner das, wie Ubuntu ab Werk, verriegelt sich der Vorgang selbst (Landlock und seccomp, Linux ab 5.13).
Geht beides nicht, gibt es kein Bild; ungeschützt wird nicht gelesen.

Der untere Teil läuft im Kasten, nur mit der Standardbibliothek und Qt.
"""
import contextlib
import ctypes
import json
import os
import platform
import re
import resource
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading

GRENZE = 4096           # Punkte je Seite, die herauskommen dürfen
RIESIG = 400_000_000    # Punkte einer Datei, die noch jemand liest
ZEIT = 20


# ------------------------------------------------------------------ Verriegeln ohne bubblewrap
def landlock(lesen, schreiben=(), starten=()):
    """Beschränkt diesen Vorgang für immer auf diese Orte. False, wenn der Kern das nicht kann."""
    c = ctypes.CDLL(None, use_errno=True)
    fassung = c.syscall(444, None, ctypes.c_size_t(0), ctypes.c_uint32(1))
    if fassung < 1:
        return False
    alles = (1 << {1: 13, 2: 14, 3: 15, 4: 15}.get(fassung, 16)) - 1
    regel = struct.pack("QQQ", alles, 3 if fassung >= 4 else 0, 3 if fassung >= 6 else 0)[:8 if fassung < 4 else 16 if fassung < 6 else 24]
    satz = c.syscall(444, regel, ctypes.c_size_t(len(regel)), ctypes.c_uint32(0))
    if satz < 0:
        return False
    datei = 1 | 2 | 4 | 1 << 14 | 1 << 15       # Rechte, die es für einzelne Dateien gibt
    for orte, recht in ((lesen, 4 | 8), (starten, 1 | 4 | 8), (schreiben, alles & ~1)):
        for o in orte:
            try:
                g = os.open(o, os.O_PATH | os.O_CLOEXEC)
            except OSError:
                continue
            r = recht & alles if os.path.isdir(o) else recht & alles & datei
            schlecht = c.syscall(445, satz, 1, struct.pack("=Qi", r, g), 0)
            os.close(g)
            if schlecht:
                os.close(satz)
                return False
    if c.prctl(38, 1, 0, 0, 0) or c.syscall(446, satz, 0):
        return False
    os.close(satz)
    return True


def ohne_netz():
    """Verbietet Verbindungen und den Griff nach anderen Vorgängen (seccomp). False, wenn das hier nicht geht."""
    # socket, connect, ptrace, process_vm_readv, process_vm_writev, dazu pidfd_getfd und io_uring_setup
    art, nummern = {"x86_64": (0xc000003e, (41, 42, 101, 310, 311, 425, 438)), "aarch64": (0xc00000b7, (198, 203, 117, 270, 271, 425, 438))}.get(platform.machine(), (0, ()))
    if not art or struct.calcsize("P") != 8:
        return False
    n = len(nummern)
    p = [(0x20, 0, 0, 4), (0x15, 0, n + 3, art), (0x20, 0, 0, 0), (0x35, n + 1, 0, 0x40000000)]         # andere Bauart oder x32: verboten
    p += [(0x15, n - i, 0, w) for i, w in enumerate(nummern)] + [(0x06, 0, 0, 0x7fff0000), (0x06, 0, 0, 0x00050000 | 1)]
    puffer = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *z) for z in p))
    programm = ctypes.create_string_buffer(struct.pack("HxxxxxxP", len(p), ctypes.addressof(puffer)))
    c = ctypes.CDLL(None, use_errno=True)
    return c.prctl(38, 1, 0, 0, 0) == 0 and c.prctl(22, 2, programm, 0, 0) == 0


def verriegle(lesen=("/usr", "/lib", "/lib64", "/bin", "/etc", "/dev", "/opt"), schreiben=(), starten=()):
    return landlock(lesen, schreiben, starten) and ohne_netz()


# ------------------------------------------------------------------ Auf der Seite von Rastona
def _box():
    """Aufruf von bubblewrap ohne Befehl oder None"""
    from . import grundlage
    if grundlage.kasten_geht():
        return None
    b = [shutil.which("bwrap"), "--unshare-user", "--unshare-pid", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--unshare-cgroup-try", "--new-session", "--cap-drop", "ALL",
         *(["--disable-userns"] if grundlage.ohne_verschachteln() else []), "--ro-bind", "/usr", "/usr"]
    for o in ("bin", "sbin", "lib", "lib32", "lib64", "libx32"):
        if os.path.islink("/" + o):
            b += ["--symlink", os.readlink("/" + o), "/" + o]
        elif os.path.isdir("/" + o):
            b += ["--ro-bind", "/" + o, "/" + o]
    for n in ("alternatives", "fonts", "ld.so.cache", "ld.so.conf", "ld.so.conf.d", "localtime"):
        b += ["--ro-bind-try", "/etc/" + n, "/etc/" + n]
    return b + ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/run", "--ro-bind", os.path.abspath(__file__), "/run/bildkasten.py", "--chdir", "/tmp"]


_kasten = [False, None]
_wache = threading.Lock()


def box():
    with _wache:
        if not _kasten[0]:
            _kasten[:] = [True, _box()]
        return _kasten[1]


def python():
    return sys.executable if sys.executable.startswith("/usr/") else "/usr/bin/python3"


UMGEBUNG = {"HOME": "/tmp", "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "QT_QPA_PLATFORM": "offscreen", "XDG_RUNTIME_DIR": "/tmp", "XDG_CACHE_HOME": "/tmp", "PYTHONDONTWRITEBYTECODE": "1"}


class Leser:
    """Ein Vorgang im Kasten, der Bilder liest. Er endet, wenn eine Weile niemand etwas will."""
    RUHE = 40

    def __init__(self):
        self.schloss, self.s, self.p, self.uhr = threading.Lock(), None, None, None

    def starte(self):
        b = box()
        hier, dort = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        hier.settimeout(ZEIT + 15)
        art = "kasten" if b else "riegel"
        self.p = subprocess.Popen([*(b or []), *(["--"] if b else []), python(), "-I", "/run/bildkasten.py" if b else os.path.abspath(__file__), "diener", art, str(dort.fileno())],
                                  env=UMGEBUNG, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(dort.fileno(),))
        dort.close()
        self.s = hier

    def schliesse(self):
        if self.s:
            self.s.close()      # Das Ende der Verbindung beendet den Vorgang
            self.s = None
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.p.wait(1)

    def ruhe(self):
        with self.schloss:
            self.schliesse()

    def frage(self, griff, auftrag):
        """(Antwort, Bildpunkte)"""
        with self.schloss:
            if self.uhr:
                self.uhr.cancel()
            for versuch in (1, 2):
                aus = os.memfd_create("bild", os.MFD_CLOEXEC)
                try:
                    if not self.s:
                        self.starte()
                    socket.send_fds(self.s, [json.dumps(auftrag).encode()], [griff, aus])
                    da = self.s.recv(4096)
                    if da:
                        return pruefe(da, aus)
                    raise OSError("weg")
                except OSError:
                    self.schliesse()
                    if versuch == 2:
                        return {}, b""
                finally:
                    os.close(aus)
                    self.uhr = threading.Timer(self.RUHE, self.ruhe)
                    self.uhr.daemon = True
                    self.uhr.start()


def pruefe(da, aus):
    """Der Antwort ist nicht zu trauen: Nur Zahlen in den erlaubten Grenzen zählen, und es müssen genug Bildpunkte da sein."""
    try:
        a = json.loads(da)
        b, h, vb, vh = (a.get(k, 0) for k in ("b", "h", "vb", "vh"))
        if any(type(x) is not int or x < 0 for x in (b, h, vb, vh)) or max(b, h) > GRENZE or max(vb, vh) > 1 << 31:
            return {}, b""
    except (ValueError, AttributeError, RecursionError):
        return {}, b""
    punkte = b""
    if b and h:
        n, teile = b * h * 4, []
        while n > 0 and (t := os.pread(aus, min(n, 1 << 24), b * h * 4 - n)):
            teile.append(t)
            n -= len(t)
        if n:
            return {}, b""
        punkte = b"".join(teile)
    return {"b": b, "h": h, "vb": vb, "vh": vh, "geht": a.get("geht") is True}, punkte


LESER = [Leser(), Leser()]
_reihe = [0]


def _bild(a, punkte):
    from PyQt6.QtGui import QImage
    return QImage(punkte, a["b"], a["h"], a["b"] * 4, QImage.Format.Format_ARGB32).copy() if punkte else QImage()


def _frage(pfad, auftrag):
    try:
        griff = os.open(pfad, os.O_RDONLY | os.O_CLOEXEC | os.O_NONBLOCK)
    except OSError:
        return {}, b""
    try:
        _reihe[0] += 1
        l = next((l for l in LESER if not l.schloss.locked()), LESER[_reihe[0] % 2])
        return l.frage(griff, auftrag | {"endung": re.sub(r"[^a-z0-9]", "", os.path.splitext(str(pfad))[1].lower())[:8]})
    finally:
        os.close(griff)


def geht():
    """Gibt es hier überhaupt einen Schutz, unter dem Bilder gelesen werden dürfen?"""
    if _geht[0] is None:
        g = os.open(os.devnull, os.O_RDONLY)
        try:
            _geht[0] = LESER[0].frage(g, {"art": "probe"})[0].get("geht", False)
        finally:
            os.close(g)
    return _geht[0]


_geht = [None]


def lies(pfad, groesse=512, art="bild"):
    """Das Bild als QImage, höchstens so groß. art „symbol“: aus einer Datei mit mehreren Größen die größte. Ein leeres QImage, wenn es nicht lesbar ist."""
    return _bild(*_frage(pfad, {"art": art, "groesse": groesse}))


def masse(pfad):
    """(Breite, Höhe) in Punkten oder None"""
    a, _ = _frage(pfad, {"art": "masse"})
    return (a["vb"], a["vh"]) if a.get("vb") and a.get("vh") else None


def fremdes(befehl, pfad, groesse=512):
    """Lässt ein Vorschauprogramm des Systems (für PDF, Videos …) im Kasten laufen. Ohne bubblewrap gibt es dafür keinen Ersatz. Gibt ein QImage zurück."""
    from PyQt6.QtGui import QImage
    b, wo = box(), shutil.which(befehl[0])
    if not b or not wo:
        return QImage()
    echt = os.path.realpath(wo)
    drin = "/run/ein/datei" + re.sub(r"[^A-Za-z0-9.]", "", os.path.splitext(str(pfad))[1])[:12]
    mehr = ["--die-with-parent", "--ro-bind", str(pfad), drin]
    if not wo.startswith(("/usr/", "/bin/")) or not echt.startswith("/usr/"):
        mehr += ["--ro-bind", echt, "/run/programm"]
        wo = "/run/programm"
    ersatz = {"%i": drin, "%u": "file://" + drin, "%o": "/tmp/bild.png", "%s": str(groesse)}
    aus = os.memfd_create("bild", os.MFD_CLOEXEC)
    try:
        r = subprocess.run([*b, *mehr, "--", python(), "-I", "/run/bildkasten.py", "programm", str(aus), str(groesse), wo, *[ersatz.get(t, t) for t in befehl[1:]]], env=UMGEBUNG,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, pass_fds=(aus,), timeout=ZEIT + 15)
        return _bild(*pruefe(r.stdout[-4096:], aus))
    except (OSError, subprocess.TimeoutExpired):
        return QImage()
    finally:
        os.close(aus)


# ------------------------------------------------------------------ Im Kasten
def arbeite(griff, aus, auftrag):
    """Liest ein Bild und schreibt seine Punkte nach aus. Gibt die Antwort zurück."""
    from PyQt6.QtCore import QFile, QIODevice, QSize, Qt
    from PyQt6.QtGui import QImage, QImageReader
    datei = QFile()         # über den Griff: Den Pfad darf hier niemand mehr öffnen
    datei.open(griff, QIODevice.OpenModeFlag.ReadOnly)
    l = QImageReader(datei, auftrag.get("endung", "").encode())
    symbol = auftrag["art"] == "symbol"
    if symbol:
        l.setDecideFormatFromContent(True)
    l.setAutoTransform(True)
    g = l.size()
    if auftrag["art"] == "masse":
        return {"vb": g.width(), "vh": g.height()} if g.isValid() else {}
    if g.isValid() and g.width() * g.height() > RIESIG:
        return {}
    ziel = QSize(min(auftrag["groesse"], GRENZE), min(auftrag["groesse"], GRENZE))
    svg = bytes(l.format()) in (b"svg", b"svgz")
    if svg or g.isValid() and max(g.width(), g.height()) > ziel.width():
        l.setScaledSize(g.scaled(ziel, Qt.AspectRatioMode.KeepAspectRatio) if g.isValid() else ziel)
    b = l.read()
    for i in range(1, min(l.imageCount(), 20) if symbol else 1):        # .ico enthält mehrere Größen
        if not l.jumpToImage(i):
            break
        n = l.read()
        b = n if n.width() > b.width() else b
    if b.isNull():
        return {}
    if max(b.width(), b.height()) > ziel.width():
        b = b.scaled(ziel, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    b = b.convertToFormat(QImage.Format.Format_ARGB32)
    p = b.constBits()
    p.setsize(b.sizeInBytes())
    with os.fdopen(os.dup(aus), "wb") as f:
        f.write(p)
    return {"b": b.width(), "h": b.height(), "vb": max(0, g.width()), "vh": max(0, g.height())}


def im_kind(griff, aus, auftrag, zu=()):
    """Jedes Bild bekommt ein eigenes Kind: Ein Absturz oder Schlimmeres betrifft nur dieses eine."""
    r, w = os.pipe()
    kind = os.fork()
    if not kind:
        try:
            for f in (r, *zu):
                os.close(f)
            resource.setrlimit(resource.RLIMIT_CPU, (ZEIT, ZEIT))
            resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            os.write(w, json.dumps(arbeite(griff, aus, auftrag)).encode())
        finally:
            os._exit(0)
    os.close(w)
    signal.signal(signal.SIGALRM, lambda *_: os.kill(kind, signal.SIGKILL))
    signal.alarm(ZEIT)
    da = os.read(r, 4096)
    signal.alarm(0)
    os.kill(kind, signal.SIGKILL)
    os.waitpid(kind, 0)
    os.close(r)
    return da or b"{}"


def bereit():
    """Lädt Qt vorab. Für Text in SVG-Bildern braucht es eine Anwendung."""
    from PyQt6.QtGui import QGuiApplication, QImageReader
    app = QGuiApplication(["bildkasten"])
    QImageReader.supportedImageFormats()
    return app


def diener(art, nummer):
    s = socket.socket(fileno=nummer)
    app = bereit()      # noqa: F841 – muss bleiben
    geschuetzt = verriegle() or art == "kasten"
    while True:
        da, griffe, _, _ = socket.recv_fds(s, 4096, 2)
        if not da or len(griffe) != 2:
            return
        auftrag = json.loads(da)
        s.send(json.dumps({"geht": True}).encode() if geschuetzt and auftrag["art"] == "probe" else im_kind(*griffe, auftrag, [nummer]) if geschuetzt else b"{}")
        for g in griffe:
            os.close(g)


def programm(aus, groesse, *befehl):
    app = None
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        subprocess.run(befehl, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=ZEIT - 4, close_fds=True)
    with contextlib.suppress(OSError):
        griff = os.open("/tmp/bild.png", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        app = bereit()
        verriegle()
        sys.stdout.buffer.write(im_kind(griff, int(aus), {"art": "bild", "groesse": int(groesse), "endung": "png"}))
    return app


if __name__ == "__main__":
    if sys.argv[1] == "diener":
        diener(sys.argv[2], int(sys.argv[3]))
    else:
        programm(*sys.argv[2:])
