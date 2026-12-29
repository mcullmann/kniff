"""Fotos, Dateien und Texte zwischen Handy und Rechner, ohne App: Das Handy liest einen QR-Code und öffnet damit eine Seite, die dieser Rechner selbst zeigt.

Erreichbar ist sie nur, solange das Fenster „Handy“ sie zeigt, nur unter einer Adresse des Heimnetzes und nur mit dem zufälligen Schlüssel im QR-Code.
Die Übertragung ist unverschlüsselt (http): Für ein Zertifikat, dem Handys trauen, müsste der Rechner im Internet bekannt sein.
Braucht keinen Bildschirm.
"""
import fcntl
import hmac
import io
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import stat
import struct
import threading
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATEN = Path(__file__).resolve().parent / "daten"
# Liegt im Bereich von KDE Connect (1714 bis 1764). So genügt in der Firewall eine einzige Freigabe.
ZIPZEIT = 315619200, 4354646400        # ZIP kennt nur die Jahre 1980 bis 2107; an beiden Enden ein bis zwei Tage Abstand wegen der Zeitzonen
PORTS = range(1717, 1739)
RESERVE = 200 * 1024 * 1024     # so viel bleibt auf der Platte immer frei
TEXTGRENZE = 100_000
GLEICHZEITIG = 32       # Verbindungen; ein Handy braucht höchstens eine Handvoll
# Schnittstellen, hinter denen kein Handy im selben WLAN steckt
FREMD = re.compile(r"lo$|docker|veth|br-|virbr|tun|tap|wg|tailscale|zt|ppp|vnet|lxc|podman")


# ------------------------------------------------------------ Netz
def adressen():
    """Adressen dieses Rechners im Heimnetz, die wahrscheinlichste zuerst: [(Schnittstelle, Adresse)]"""
    aus = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for _, name in socket.if_nameindex():
            if FREMD.match(name):
                continue
            try:
                a = socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", name.encode()[:15]))[20:24])      # SIOCGIFADDR
            except OSError:         # ohne Adresse, zum Beispiel ausgeschaltet
                continue
            if ipaddress.ip_address(a).is_private:
                aus.append((name, a))
        try:
            s.connect(("192.0.2.1", 9))     # sendet nichts, zeigt aber, welche Adresse nach draußen führt
            haupt = s.getsockname()[0]
        except OSError:
            haupt = ""
    return sorted(aus, key=lambda x: (x[1] != haupt, x[1].startswith("169.254."), x[0]))


# ------------------------------------------------------------ Dateinamen
def sauber(name):
    """Der Name kommt vom Handy: nur der letzte Teil, ohne Steuerzeichen, nicht versteckt, nicht zu lang."""
    n = "".join(z if z.isprintable() else "_" for z in name.replace("\\", "/").rsplit("/", 1)[-1]).strip().lstrip(".").strip()
    stamm, punkt, endung = n.rpartition(".")
    if punkt and len(endung.encode()) <= 20:
        return (kuerze(stamm, 180) or "Datei") + "." + endung
    return kuerze(n, 200) or "Datei"


def kuerze(t, n):
    return t.encode()[:n].decode("utf-8", "ignore")


def belege(ordner, name):
    """Legt eine leere Datei unter einem freien Namen an, damit nichts überschrieben wird, auch nicht bei zwei Übertragungen zugleich."""
    p = Path(name)
    for i in range(1, 10_000):
        ziel = ordner / (name if i == 1 else f"{p.stem} ({i}){p.suffix}")
        try:
            os.close(os.open(ziel, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
            return ziel
        except FileExistsError:
            pass
    raise OSError(0, "Kein freier Name")


# ------------------------------------------------------------ Die Seite
def oeffne(p):
    """Eine Datei zum Verschicken öffnen, sonst OSError. An ihrer Stelle kann inzwischen etwas anderes liegen: Eine benannte Pipe hielte den Abruf sonst für immer an."""
    d = open(os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC), "rb")
    if not stat.S_ISREG(os.fstat(d.fileno()).st_mode):
        d.close()
        raise OSError(f"keine Datei: {p}")
    return d


def trenne(verbindung):
    """Weckt den Faden, der sie bedient; schließen muss er sie selbst."""
    try:
        verbindung.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


class Dienst(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 16

    def __init__(self, *a):
        super().__init__(*a)
        self.wache, self.zu = threading.Lock(), False
        self.klopft = lambda _was: None
        self.offen = {}         # Verbindung -> hat sie schon den richtigen Schlüssel gezeigt? Die älteste steht vorn.

    def process_request(self, request, client_address):
        self.klopft("klopf")
        with self.wache:
            fremd = next((v for v, bekannt in self.offen.items() if not bekannt), None) if len(self.offen) >= GLEICHZEITIG else None
            if fremd:           # Wer nur dasteht, macht Platz. So sperrt niemand das Handy aus.
                trenne(fremd)
                del self.offen[fremd]
            frei = not self.zu and len(self.offen) < GLEICHZEITIG
            if frei:
                self.offen[request] = False
        if frei:
            super().process_request(request, client_address)
        else:
            self.shutdown_request(request)

    def shutdown_request(self, request):
        with self.wache:
            self.offen.pop(request, None)
        super().shutdown_request(request)

    def bekannt(self, request):
        """Diese Verbindung kennt den Schlüssel. Falsch, wenn sie nicht mehr bedient werden soll."""
        with self.wache:
            if self.zu or request not in self.offen:
                return False
            self.offen[request] = True
            return True

    def schliesse(self):
        """Beendet auch, was schon verbunden ist; sonst bediente es sein Faden weiter."""
        with self.wache:
            self.zu = True
            for v in self.offen:
                trenne(v)
        self.shutdown()
        self.server_close()

    def handle_error(self, *_):     # Das Handy ist weggegangen; das ist kein Fehler des Programms.
        pass


class Briefkasten:
    """melde(was, wert) kommt aus Hintergrundfäden: da, beginn, stand, datei, abbruch, text, voll, geholt.

    Für die Fehlersuche außerdem klopft(was): klopf (jemand hat sich verbunden), tls (der Browser verlangt https), falsch (Adresse ohne gültigen Schlüssel)."""

    def __init__(self, ordner, name="Rechner", akzent="#0067c0", akzenttext="#ffffff", melde=lambda *_: None, klopft=lambda _was: None):
        self.ordner, self.name, self.akzent, self.akzenttext, self.melde = Path(ordner), name, akzent, akzenttext, melde
        self.klopft = klopft
        self.schluessel = secrets.token_urlsafe(16)
        self.gaben, self.text = [], ""      # was für das Handy bereitliegt
        self.dienst, self.adresse = None, ""
        self.sperre = threading.Lock()
        self.laeuft, self.nummer = {}, 0

    def starte(self, ip, ports=PORTS):
        class Anfrage(Seite):
            kasten = self
        for port in ports:
            try:
                self.dienst = Dienst((ip, port), Anfrage)
                self.dienst.klopft = self.klopft
                break
            except OSError as f:
                letzter = f
        else:
            raise letzter
        self.rechner = f"{ip}:{self.dienst.server_port}"
        self.adresse = f"http://{self.rechner}/{self.schluessel}/"
        threading.Thread(target=self.dienst.serve_forever, kwargs={"poll_interval": .2}, daemon=True).start()
        return self.adresse

    def halte(self):
        if self.dienst:
            self.dienst.schliesse()
            self.dienst = None
            self.adresse = ""

    def biete(self, pfade):
        """Diese Dateien darf das Handy holen."""
        neu = [Path(p) for p in pfade]
        with self.sperre:
            self.gaben += [p for p in neu if p.is_file() and p not in self.gaben]

    def nimm_weg(self, i):
        with self.sperre:
            if 0 <= i < len(self.gaben):
                self.gaben[i] = None        # die Nummern der übrigen bleiben gültig

    def frei(self):
        """So viel darf das Handy noch schicken; auf ein Megabyte gerundet, weil die Seite bei jeder Änderung neu zeichnet."""
        o = next((o for o in (self.ordner, *self.ordner.parents) if o.is_dir()), Path.home())
        return max(0, (shutil.disk_usage(o).free - RESERVE) >> 20 << 20)

    def angebot(self):
        aus = []
        for i, p in enumerate(self.gaben):
            try:
                if p:
                    aus.append({"nr": i, "name": p.name, "groesse": p.stat().st_size})
            except OSError:
                pass
        return aus


class Stuecke(io.RawIOBase):
    """Schreibt, was hereinkommt, als „chunked“ weiter. Lässt sich nicht zurückspulen, darauf stellt sich zipfile ein."""

    def __init__(self, ziel):
        self.ziel, self.rest = ziel, bytearray()

    def writable(self):
        return True

    def write(self, b):
        self.rest += b
        if len(self.rest) >= 128 * 1024:
            self.flush()
        return len(b)

    def flush(self):
        if self.rest:
            self.ziel.write(b"%x\r\n%b\r\n" % (len(self.rest), self.rest))
            self.rest = bytearray()


class Seite(BaseHTTPRequestHandler):
    kasten = None
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "Rastona", ""
    timeout = 10        # bis zur ersten Anfrage mit Schlüssel, danach GEDULD
    GEDULD = 60

    def log_message(self, *_):
        pass

    def handle(self):
        # Eine verschlüsselte Verbindung beginnt mit 0x16 0x03. Nur ansehen: Auf eine Zeile wie bei http wartete der Rechner vergeblich.
        try:
            tls = self.request.recv(2, socket.MSG_PEEK) == b"\x16\x03"
        except OSError:
            return
        if tls:
            self.kasten.klopft("tls")
        else:
            super().handle()

    def weg(self):
        """Der Teil der Adresse hinter dem Schlüssel; None, wenn die Anfrage nicht vom QR-Code stammt."""
        # Fremde Webseiten könnten ihren Namen auf diesen Rechner zeigen lassen (DNS-Rebinding); dann stimmt „Host“ nicht.
        if self.headers.get("Host", "") != self.kasten.rechner:
            return None
        teile = urllib.parse.urlsplit(self.path).path.split("/", 2)
        if len(teile) < 3 or not hmac.compare_digest(teile[1].encode(), self.kasten.schluessel.encode()):
            return None
        if not self.server.bekannt(self.request):
            return None
        self.request.settimeout(self.GEDULD)
        return teile[2]

    def antworte(self, code, daten=b"", art="application/json", **kopf):
        self.send_response(code)
        self.send_header("Content-Type", art)
        self.send_header("Content-Length", str(len(daten)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in kopf.items():
            self.send_header(k.replace("_", "-"), v)
        if code >= 400:
            self.close_connection = True        # ein ungelesener Rest würde sonst als nächste Anfrage gelten
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(daten)

    def do_GET(self):
        w, k = self.weg(), self.kasten
        if w is None and self.path != "/favicon.ico":
            k.klopft("falsch")
        if w == "":
            marke = secrets.token_urlsafe(12)
            seite = (DATEN / "handy.html").read_text("utf-8").replace("@MARKE@", marke).replace("@AKZENT@", k.akzent).replace("@AKZENTTEXT@", k.akzenttext)
            k.melde("da", self.client_address[0])
            self.antworte(200, seite.encode(), "text/html; charset=utf-8", X_Frame_Options="DENY",
                          Content_Security_Policy=f"default-src 'none'; style-src 'nonce-{marke}'; script-src 'nonce-{marke}'; connect-src 'self'; base-uri 'none'; form-action 'none'")
        elif w == "stand":
            self.antworte(200, json.dumps({"name": k.name, "dateien": k.angebot(), "text": k.text, "frei": k.frei()}).encode())
        elif w == "alles.zip" and self.request_version != "HTTP/1.0" and k.angebot():
            self.gib_alles()
        elif w and re.fullmatch(r"datei/\d{1,6}", w):
            self.gib(int(w[6:]))
        else:
            self.antworte(404)

    do_HEAD = do_GET

    def gib(self, nr):
        p = self.kasten.gaben[nr] if nr < len(self.kasten.gaben) else None
        try:
            d = oeffne(p) if p else None
        except OSError:
            d = None
        if not d:
            self.antworte(404)
            return
        with d:
            n = os.fstat(d.fileno()).st_size
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(p.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(n))
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(p.name, safe="", errors="replace"))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command == "HEAD":
                return
            while n > 0 and (stueck := d.read(min(n, 256 * 1024))):
                self.wfile.write(stueck)
                n -= len(stueck)
            if n:       # die Datei wurde unterwegs kürzer
                self.close_connection = True
        self.kasten.melde("geholt", p.name)

    def gib_alles(self):
        """Alle Dateien in einer ZIP-Datei, die beim Senden entsteht: Sie braucht am Rechner keinen Platz, ihre Größe steht deshalb vorher nicht fest."""
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(f"Vom Rechner ({len(self.kasten.angebot())}).zip", safe=""))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        self.close_connection = True        # bricht es mittendrin ab, erkennt das Handy das am fehlenden Schluss
        namen, geholt = set(), []
        with zipfile.ZipFile(Stuecke(self.wfile), "w", zipfile.ZIP_DEFLATED) as z:
            for p in [p for p in self.kasten.gaben if p]:
                try:
                    d = oeffne(p)
                except OSError:         # inzwischen verschoben oder gelöscht
                    continue
                with d:
                    name, i = p.name.encode("utf-8", "replace").decode(), 1
                    while name.casefold() in namen:
                        i += 1
                        name = f"{p.stem} ({i}){p.suffix}".encode("utf-8", "replace").decode()
                    namen.add(name.casefold())
                    s = os.fstat(d.fileno())
                    info = zipfile.ZipInfo(name, time.localtime(min(max(s.st_mtime, ZIPZEIT[0]), ZIPZEIT[1]))[:6])
                    # Stufe 0: Fotos und Filme sind schon gepackt. Ganz ohne Packverfahren könnten manche Programme eine gesendete ZIP-Datei nicht lesen.
                    info.compress_type, info._compresslevel, info.external_attr = zipfile.ZIP_DEFLATED, 0, 0o644 << 16
                    # Auch die gepackte Größe zählt, und die ist auf Stufe 0 etwas größer als die Datei: deshalb deutlich vor der Grenze von 2 GiB umschalten.
                    n = s.st_size
                    with z.open(info, "w", force_zip64=n > 2_000_000_000) as ziel:
                        while n > 0 and (stueck := d.read(min(n, 256 * 1024))):       # nicht weiter, falls die Datei gerade wächst
                            ziel.write(stueck)
                            n -= len(stueck)
                geholt.append(p.name)
        self.wfile.write(b"0\r\n\r\n")
        for n in geholt:
            self.kasten.melde("geholt", n)

    def laenge(self):
        t = self.headers.get("Content-Length", "")
        return int(t) if t.isascii() and t.isdigit() and len(t) < 16 else -1

    def do_PUT(self):
        w, k, n = self.weg(), self.kasten, self.laenge()
        if w != "neu" or n < 0:
            self.antworte(404 if w != "neu" else 411)
            return
        frage = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        name = sauber(frage.get("name", ["Datei"])[0])
        teil = ziel = None
        with k.sperre:
            k.nummer += 1
            nr = k.nummer
            # Was gleichzeitig unterwegs ist, zählt mit.
            k.laeuft[nr] = n
            unterwegs = sum(k.laeuft.values())
        try:
            k.ordner.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(k.ordner).free < unterwegs + RESERVE:
                self.antworte(507)
                k.melde("voll", name)
                return
            k.melde("beginn", {"nr": nr, "name": name, "groesse": n})
            teil = k.ordner / f".rastona-{secrets.token_hex(6)}.teil"
            rest, gemeldet = n, 0
            with open(teil, "xb") as d:
                while rest:
                    stueck = self.rfile.read(min(rest, 256 * 1024))
                    if not stueck or self.server.zu:
                        raise ConnectionError
                    d.write(stueck)
                    rest -= len(stueck)
                    with k.sperre:
                        k.laeuft[nr] = rest
                    if (n - rest) * 50 // n > gemeldet:
                        gemeldet = (n - rest) * 50 // n
                        k.melde("stand", {"nr": nr, "anteil": (n - rest) / n})
            zeit = frage.get("zeit", [""])[0]
            if re.fullmatch(r"\d{12,13}", zeit):        # Aufnahmezeit, damit Fotos richtig sortiert bleiben
                os.utime(teil, (int(zeit) / 1000,) * 2)
            ziel = belege(k.ordner, name)
            try:
                os.replace(teil, ziel)
            except OSError:
                ziel.unlink(missing_ok=True)        # der freigehaltene Name, noch leer
                raise
            teil = None
            k.melde("datei", {"nr": nr, "pfad": str(ziel)})
            self.antworte(201, b"{}")
        except OSError as f:        # auch abgebrochene Verbindungen und Zeitüberschreitungen
            k.melde("abbruch", {"nr": nr, "name": name})
            if not isinstance(f, (ConnectionError, TimeoutError)):
                self.antworte(500)
            self.close_connection = True
        finally:
            with k.sperre:
                k.laeuft.pop(nr, None)
            if teil:
                teil.unlink(missing_ok=True)

    def do_POST(self):
        w, n = self.weg(), self.laenge()
        if w != "text":
            self.antworte(404)
        elif not 0 < n <= TEXTGRENZE:
            self.antworte(413)
        else:
            t = self.rfile.read(n)
            if len(t) < n or self.server.zu:
                self.close_connection = True
                return
            t = t.decode("utf-8", "replace")
            self.kasten.melde("text", "".join(z for z in t if z.isprintable() or z in "\n\t"))
            self.antworte(200, b"{}")
