"""Der Draht zu Home Assistant: Adressen, HTTP und WebSocket, nur mit der Standardbibliothek.

Unverschlüsselt (http://) geht es ausschließlich zu Rechnern im Heimnetz, und nur in Netzen, die jemand dafür freigegeben hat. Sonst könnte
in einem fremden WLAN jeder Rechner „homeassistant.local“ heißen und den Zugang abgreifen.
"""
import base64
import hashlib
import http.client
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import struct
import subprocess
import time
import urllib.parse

from . import netzlage

FRIST = 12
GRENZE = 64_000_000     # so groß ist auch der Zustand eines riesigen Hauses nicht
ANSCHLUSS = 8123


class Fehler(Exception):
    """Der Text ist für den Menschen vor dem Bildschirm."""


class Fremd(Fehler):
    """Das Netz ist nicht das, in dem Home Assistant eingerichtet wurde."""


class Abgewiesen(Fehler):
    """Der Zugang gilt nicht (mehr)."""


# ---------------------------------------------------------------- Adressen
def adressen(text):
    """Was jemand eintippt -> Adressen zum Versuchen. Ohne http davor kommt beides in Frage, zuhause meist http mit Anschluss 8123."""
    a = text.strip().rstrip("/")
    if not a or re.search(r"\s", a):
        raise Fehler("Diese Adresse stimmt nicht.")
    genau = "://" in a
    try:
        t = urllib.parse.urlsplit(a if genau else "http://" + a)
        nr = t.port
    except ValueError:
        raise Fehler("Diese Adresse stimmt nicht.") from None
    if t.scheme not in ("http", "https") or not t.hostname or t.username or t.password:
        raise Fehler("Diese Adresse stimmt nicht.")
    rechner = f"[{t.hostname}]" if ":" in t.hostname else t.hostname
    if genau:
        return [f"{t.scheme}://{rechner}{f':{nr}' if nr else ''}"]
    if nr:
        return [f"http://{rechner}:{nr}", f"https://{rechner}:{nr}"]
    daheim = "." not in t.hostname or t.hostname.endswith((".local", ".lan", ".home", ".box", ".internal", ".home.arpa")) or bool(re.fullmatch(r"[\d.]+|[0-9a-f:]+", t.hostname))
    return [f"http://{rechner}:{ANSCHLUSS}", f"https://{rechner}:{ANSCHLUSS}"] if daheim else [f"https://{rechner}", f"https://{rechner}:{ANSCHLUSS}", f"http://{rechner}:{ANSCHLUSS}"]


def im_heimnetz(ip):
    """Private Adressen; 100.64.0.0/10 benutzen VPN wie Tailscale."""
    ip = ipaddress.ip_address(ip.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_private and not ip.is_unspecified or ip.is_link_local or ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10")


def dieser_rechner(adresse):
    r = urllib.parse.urlsplit(adresse).hostname or ""
    try:
        return r == "localhost" or ipaddress.ip_address(r).is_loopback
    except ValueError:
        return False


def netzkennung():
    """Woran Rastona dieses Netz wiedererkennt: ein Fingerabdruck der Hardware-Adresse des Routers. Leer: kein Netz oder kein Router zu sehen."""
    name, router = netzlage.standardweg()
    if not name:
        return ""
    if router == "0.0.0.0":         # Durch ein VPN gibt es keinen Router, aber einen festen Namen.
        return "vpn:" + name
    for _ in range(2):
        if mac := netzlage.nachbarn().get(router):
            return hashlib.sha256(b"rastona" + mac.encode()).hexdigest()[:16]
        netzlage.antwortet(router, 1)
    return ""


# ---------------------------------------------------------------- Verbindung
def einzelbilder(lies, trenner, grenze):
    """Zerlegt den Bilderstrom einer Kamera (multipart) in einzelne JPEG-Bilder. lies() gibt das nächste Stück, leer am Ende.

    Manche Kameras schreiben ihren Trenner anders, als sie ihn ankündigen. Gesucht wird deshalb nur sein Kern, und das Bild reicht von seiner
    Anfangs- bis zu seiner letzten Endmarke.
    """
    marke = trenner.strip().strip('"').strip("-").encode() or b"Content-Type:"
    puffer, ab = bytearray(), 0
    while neu := lies():
        puffer += neu
        while (i := puffer.find(marke, ab)) >= 0:
            teil = bytes(puffer[:i])
            del puffer[:i + len(marke)]
            ab = 0
            a, e = teil.find(b"\xff\xd8\xff"), teil.rfind(b"\xff\xd9")
            if 0 <= a < e:
                yield teil[a:e + 2]
        ab = max(0, len(puffer) - len(marke))
        if len(puffer) > grenze:
            raise Fehler("Das Bild ist zu groß.")


class Ziel:
    """Eine Adresse von Home Assistant. netze: Kennungen der Netze, in denen es unverschlüsselt sein darf; None: noch wird nichts Geheimes geschickt."""

    def __init__(self, adresse, netze=None):
        t = urllib.parse.urlsplit(adresse)
        self.adresse, self.sicher, self.rechner = adresse, t.scheme == "https", t.hostname
        self.nr, self.netze = t.port or (443 if self.sicher else 80), netze

    def stecker(self, frist=FRIST):
        # bei jeder Verbindung aufs Neue: Zwischen zwei Bildern kann der Laptop in ein anderes WLAN gewandert sein
        if not self.sicher and self.netze is not None and not dieser_rechner(self.adresse) and netzkennung() not in self.netze:
            raise Fremd("Dieses Netz ist neu. Zur Sicherheit verbindet sich Rastona hier nicht von allein.")
        try:
            wege = socket.getaddrinfo(self.rechner, self.nr, type=socket.SOCK_STREAM)
        except OSError:
            raise Fehler("Dieser Name ist im Netz nicht bekannt. Stimmt die Adresse, und ist Home Assistant an?") from None
        if not self.sicher and not all(im_heimnetz(w[4][0]) for w in wege):
            raise Fehler("Außerhalb vom Heimnetz geht es nur verschlüsselt. Die Adresse muss mit https:// anfangen.")
        letzter = None
        for art, form, proto, _, ort in wege:       # genau diese geprüften Adressen, kein zweites Nachschlagen
            s = socket.socket(art, form, proto)
            s.settimeout(min(frist, 6))
            try:
                s.connect(ort)
                s.settimeout(frist)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                if self.sicher:
                    s = ssl.create_default_context().wrap_socket(s, server_hostname=self.rechner)
                return s
            except ssl.SSLCertVerificationError:
                s.close()
                raise Fehler("Dem Zertifikat dieser Adresse vertraut dein Rechner nicht. Nimm die Adresse, die im Browser ohne Warnung aufgeht.") from None
            except (OSError, ValueError) as f:
                s.close()
                letzter = f
        raise Fehler("Home Assistant antwortet nicht. Ist es an, und bist du im selben Netz?") from letzter

    def http(self, weg, art="GET", inhalt=None, kopf=None, grenze=GRENZE, frist=FRIST):
        """(Code, Kopf, Inhalt). Weiterleitungen folgt es nicht: Zugangsdaten gehen nur an die gewählte Adresse."""
        v = http.client.HTTPConnection(self.rechner, self.nr, timeout=frist)
        v.sock = self.stecker(frist)
        wirt = f"[{self.rechner}]" if ":" in self.rechner else self.rechner
        k = {"Host": wirt if self.nr in (80, 443) else f"{wirt}:{self.nr}", "User-Agent": "Rastona", **(kopf or {})}
        if isinstance(inhalt, dict) and "Content-Type" not in k:
            inhalt, k["Content-Type"] = json.dumps(inhalt).encode(), "application/json"
        try:
            v.request(art, weg, inhalt, k)
            a = v.getresponse()
            daten = a.read(grenze + 1)
        except (OSError, http.client.HTTPException, ValueError) as f:
            raise Fehler("Home Assistant antwortet nicht. Ist es an, und bist du im selben Netz?") from f
        finally:
            v.close()
        if len(daten) > grenze:
            raise Fehler("Die Antwort ist zu groß.")
        return a.status, a.headers, daten

    def strom(self, weg, kopf, frist=FRIST):
        """Eine Antwort, die nicht endet. Gibt (Stecker, Antwort) zurück; schließen muss der Aufrufer."""
        v = http.client.HTTPConnection(self.rechner, self.nr, timeout=frist)
        v.sock = s = self.stecker(frist)
        wirt = f"[{self.rechner}]" if ":" in self.rechner else self.rechner
        try:
            v.request("GET", weg, None, {"Host": wirt if self.nr in (80, 443) else f"{wirt}:{self.nr}", "User-Agent": "Rastona", **kopf})
            return s, v.getresponse()
        except (OSError, http.client.HTTPException, ValueError) as f:
            v.close()
            raise Fehler("Home Assistant antwortet nicht. Ist es an, und bist du im selben Netz?") from f

    def json(self, weg, **a):
        code, _, daten = self.http(weg, **a)
        try:
            return code, json.loads(daten) if daten else None
        except ValueError:
            return code, None

    def formular(self, weg, **felder):
        return self.json(weg, art="POST", inhalt=urllib.parse.urlencode(felder).encode(), kopf={"Content-Type": "application/x-www-form-urlencoded"})


def ist_haus(ziel):
    """Antwortet dort wirklich Home Assistant? Die Schnittstelle weist Fremde mit einem festen Text ab."""
    code, _, daten = ziel.http("/api/", grenze=100_000, frist=6)
    return code == 401 and b"401" in daten


# ---------------------------------------------------------------- WebSocket (RFC 6455)
class Leitung:
    """Ein WebSocket. lies() gibt den nächsten Text zurück oder None, wenn gerade keiner fertig ist."""

    def __init__(self, ziel, weg="/api/websocket"):
        self.s, self.puffer, self.teile, self.zu = ziel.stecker(), bytearray(), [], False
        schluessel = base64.b64encode(os.urandom(16)).decode()
        wirt = f"[{ziel.rechner}]" if ":" in ziel.rechner else ziel.rechner
        self.s.sendall((f"GET {weg} HTTP/1.1\r\nHost: {wirt}:{ziel.nr}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nUser-Agent: Rastona\r\n"
                        f"Sec-WebSocket-Key: {schluessel}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in self.puffer:
            self.fuelle()
            if self.zu or len(self.puffer) > 65536:
                raise Fehler("Unter dieser Adresse antwortet kein Home Assistant.")
        kopf, rest = bytes(self.puffer).split(b"\r\n\r\n", 1)
        self.puffer = bytearray(rest)
        erwartet = base64.b64encode(hashlib.sha1((schluessel + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        if not kopf.startswith(b"HTTP/1.1 101") or erwartet not in kopf:
            raise Fehler("Unter dieser Adresse antwortet kein Home Assistant. Steht ein Vermittler davor, muss er WebSockets durchlassen.")

    def fileno(self):
        return self.s.fileno()

    def fuelle(self):
        try:
            neu = self.s.recv(262144)
        except (socket.timeout, ssl.SSLWantReadError):
            raise Fehler("Home Assistant antwortet nicht. Ist es an, und bist du im selben Netz?") from None
        except OSError:
            neu = b""
        self.zu = self.zu or not neu
        self.puffer += neu
        if len(self.puffer) > GRENZE:
            raise Fehler("Die Antwort ist zu groß.")

    def steht_an(self):
        """Liegt schon etwas bereit, von dem select() nichts weiß?"""
        return isinstance(self.s, ssl.SSLSocket) and self.s.pending() > 0

    def rahmen(self):
        """(letzter Teil, Art, Inhalt) oder None, wenn noch etwas fehlt."""
        p = self.puffer
        if len(p) < 2:
            return None
        n, ab = p[1] & 127, 2
        if n >= 126:
            ab = 4 if n == 126 else 10
            if len(p) < ab:
                return None
            n = struct.unpack(">H" if n == 126 else ">Q", p[2:ab])[0]
        if p[1] & 128 or p[0] & 0x70 or n > GRENZE:      # Ein Server darf nicht verschleiern, und Erweiterungen sind nicht vereinbart.
            raise Fehler("Die Antwort ist nicht lesbar.")
        if len(p) < ab + n:
            return None
        aus = bool(p[0] & 128), p[0] & 15, bytes(p[ab:ab + n])
        del p[:ab + n]
        return aus

    def lies(self):
        while (r := self.rahmen()) is not None:
            ende, art, inhalt = r
            if art == 8:
                self.zu = True
            elif art == 9:
                self.schicke_roh(10, inhalt)
            elif art in (0, 1, 2):
                self.teile.append(inhalt)
                if sum(map(len, self.teile)) > GRENZE:
                    raise Fehler("Die Antwort ist zu groß.")
                if ende:
                    ganz, self.teile = b"".join(self.teile), []
                    return ganz.decode("utf-8", "replace")
        return None

    def warte(self, frist=FRIST):
        """Der nächste Text; für die Anmeldung, bei der es ohnehin nichts anderes zu tun gibt."""
        ende = time.monotonic() + frist
        while (t := self.lies()) is None:
            if self.zu or time.monotonic() > ende:
                raise Fehler("Home Assistant hat aufgelegt. Bitte noch einmal versuchen.")
            self.fuelle()
        return json.loads(t)

    def schicke(self, ding):
        self.schicke_roh(1, json.dumps(ding).encode())

    def schicke_roh(self, art, inhalt):
        n = len(inhalt)
        laenge = bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n) if n < 65536 else bytes([255]) + struct.pack(">Q", n)
        maske = os.urandom(4)
        ganz = int.from_bytes(inhalt, "big") ^ int.from_bytes((maske * (n // 4 + 1))[:n], "big") if n else 0
        try:
            self.s.sendall(bytes([128 | art]) + laenge + maske + ganz.to_bytes(n, "big"))
        except OSError:
            self.zu = True

    def schliesse(self):
        if not self.zu:
            self.schicke_roh(8, b"")
        try:
            self.s.close()
        except OSError:
            pass


# ---------------------------------------------------------------- Suche im Heimnetz
def aus_avahi(text):
    """Zeilen von avahi-browse -rpt -> Adressen. Home Assistant nennt seine eigene im Feld internal_url oder base_url."""
    aus = []
    for z in text.splitlines():
        t = z.split(";", 9)
        if len(t) < 10 or t[0] != "=":
            continue
        felder = dict(re.findall(r'"([a-z_]+)=([^"]*)"', t[9]))
        eigen = felder.get("internal_url") or felder.get("base_url") or ""
        if re.fullmatch(r"https?://[^\s/]+/?", eigen):
            aus.append(eigen.rstrip("/"))
        if t[2] == "IPv4" and re.fullmatch(r"[\d.]+", t[7]) and t[8].isdigit():
            aus.append(f"http://{t[7]}:{t[8]}")
    return aus


def suche():
    """Adressen, unter denen im Heimnetz ein Home Assistant antwortet. Fragt nur, schickt nichts Geheimes."""
    wege = []
    if shutil.which("avahi-browse"):
        try:
            wege = aus_avahi(subprocess.run(["avahi-browse", "-rpt", "_home-assistant._tcp"], capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL).stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    aus = []
    for a in dict.fromkeys(["http://homeassistant.local:8123", *wege, "http://homeassistant:8123", "http://localhost:8123"]):
        try:
            if ist_haus(Ziel(a)):
                aus.append(a)
                if len(aus) > 2 or not wege:
                    break
        except (Fehler, ValueError):
            pass
    return aus
