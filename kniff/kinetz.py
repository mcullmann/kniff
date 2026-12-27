"""Der einzige Weg ins Internet für einen abgeschotteten KI-Helfer: ein kleiner Vermittler (HTTP-Proxy) auf einem Unix-Socket.

Er verbindet nur mit öffentlichen Adressen. Der eigene Rechner und das Heimnetz bleiben für den Helfer unerreichbar.
Ohne Qt; braucht nur die Standardbibliothek.
"""
import base64
import ipaddress
import os
import select
import socket
import threading
import urllib.parse

HAEFEN = (80, 443)
NAT64 = ipaddress.ip_network("64:ff9b::/96")


def eigene_netze(datei="/proc/net/if_inet6"):
    """Im Heimnetz haben Geräte oft auch öffentliche IPv6-Adressen. Das eigene Netz gehört deshalb mit gesperrt."""
    aus = []
    try:
        with open(datei, encoding="ascii") as f:
            for z in f:
                a, _, laenge = z.split()[:3]
                n = ipaddress.ip_network((int(a, 16).to_bytes(16, "big"), min(int(laenge, 16), 64)), strict=False)
                if n.prefixlen and n.is_global:
                    aus.append(n)
    except (OSError, ValueError):
        pass
    return aus


def erlaubt(adresse, eigene=()):
    """Nur öffentliche Adressen, auch wenn eine private in einer IPv6-Adresse steckt."""
    try:
        a = ipaddress.ip_address(adresse.split("%")[0])
    except ValueError:
        return False
    if a.version == 6:
        if a in NAT64:
            a = ipaddress.ip_address(int(a) & 0xffffffff)
        else:
            a = a.ipv4_mapped or a.sixtofour or a
    return a.is_global and not a.is_multicast and not any(a.version == n.version and a in n for n in eigene)


class Vermittler:
    """bedient einen lauschenden Socket; melde(text) erfährt, was abgelehnt wurde.

    darf(rechner) entscheidet zusätzlich nach dem Namen. verbunden(ziel) meldet den Beginn einer Verbindung, verbunden(ziel, hin, her) ihr Ende mit den
    Datenmengen in Byte. Was darin steht, bleibt verborgen, weil es verschlüsselt ist."""

    def __init__(self, horcher, melde=lambda t: None, oben=None, darf=lambda r: True, verbunden=lambda *a: None):
        self.horcher, self.melde, self.darf, self.verbunden = horcher, melde, darf, verbunden
        self.offen = {}         # Socket des Helfers -> (Rechner, Socket des Ziels)
        oben = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or "" if oben is None else oben
        self.oben = urllib.parse.urlsplit(oben) if oben.startswith("http://") else None
        self.gemeldet = set()

    def laufe(self):
        while True:
            try:
                s, _ = self.horcher.accept()
            except OSError:
                return
            threading.Thread(target=self.bediene, args=(s,), daemon=True).start()

    def verbinde(self, rechner, hafen):
        """Eine Verbindung zum Ziel oder PermissionError. Verbunden wird genau mit der Adresse, die geprüft wurde."""
        if hafen not in HAEFEN or not self.darf(rechner):       # vor der Namensauflösung: Auch die Frage nach einem Namen verlässt den Rechner
            raise PermissionError
        eigene = eigene_netze()
        try:
            orte = list(dict.fromkeys(a[4][0] for a in socket.getaddrinfo(rechner, hafen, type=socket.SOCK_STREAM)))
        except (OSError, UnicodeError):
            if not self.oben or "." not in rechner or rechner.endswith((".local", ".localdomain", ".lan", ".internal", ".home", ".box", ".arpa")):
                raise PermissionError from None
            orte = []       # nur der Proxy des Netzes kennt den Namen
        if not all(erlaubt(o, eigene) for o in orte):
            raise PermissionError
        if self.oben:
            s = socket.create_connection((self.oben.hostname, self.oben.port or 80), 20)
            ausweis = ""
            if self.oben.username:
                wer = f"{urllib.parse.unquote(self.oben.username)}:{urllib.parse.unquote(self.oben.password or '')}"
                ausweis = f"Proxy-Authorization: Basic {base64.b64encode(wer.encode()).decode()}\r\n"
            s.sendall(f"CONNECT {rechner}:{hafen} HTTP/1.1\r\nHost: {rechner}:{hafen}\r\n{ausweis}\r\n".encode())
            if b" 200" not in kopf(s)[0].split(b"\r\n")[0]:
                s.close()
                raise OSError("Der Proxy des Netzes lehnt ab")
            return s
        fehler = OSError("keine Adresse")
        for o in orte:
            try:
                return socket.create_connection((o, hafen), 20)
            except OSError as f:
                fehler = f
        raise fehler

    def trenne(self):
        """Beendet offene Verbindungen, die nicht mehr erlaubt sind."""
        for s, (rechner, ziel) in list(self.offen.items()):
            if not self.darf(rechner):
                for x in (s, ziel):
                    try:
                        x.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass

    def bediene(self, s):
        ziel = name = None
        zahl = [0, 0]
        try:
            s.settimeout(30)
            k, rest = kopf(s)
            art, wohin, *_ = k.split(b"\r\n")[0].decode("latin-1").split(" ") + ["", ""]
            u = urllib.parse.urlsplit("//" + wohin if art == "CONNECT" else wohin)
            rechner, hafen = u.hostname, u.port or (443 if art == "CONNECT" else 80)
            if not rechner or art != "CONNECT" and u.scheme != "http":
                raise ValueError
            try:
                ziel = self.verbinde(rechner, hafen)
            except PermissionError:
                if (rechner, hafen) not in self.gemeldet and len(self.gemeldet) < 200:
                    self.gemeldet.add((rechner, hafen))
                    self.melde(f"{rechner[:200]}:{hafen}")
                antworte(s, "403 Forbidden", "Kniff erlaubt dem KI-Helfer diese Adresse nicht. Ändern kann das nur die Person in den Einstellungen unter „KI-Helfer“.")
                return
            name = f"{rechner[:200]}:{hafen}"
            self.offen[s] = (rechner, ziel)
            if not self.darf(rechner):      # gerade eben entzogen
                return
            self.verbunden(name)
            if art == "CONNECT":
                s.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            else:       # unverschlüsselt: eine Anfrage, danach ist Schluss
                zeilen = [z for z in k.split(b"\r\n")[1:] if z and not z.lower().startswith((b"proxy-", b"connection:"))]
                pfad = urllib.parse.urlunsplit(("", "", u.path or "/", u.query, ""))
                ziel.sendall(b"\r\n".join([f"{art} {pfad} HTTP/1.1".encode("latin-1"), *zeilen, b"Connection: close", b"", b""]))
            if rest:
                ziel.sendall(rest)
                zahl[0] += len(rest)
            leite(s, ziel, zahl)
        except (OSError, ValueError):
            try:
                antworte(s, "502 Bad Gateway", "Keine Verbindung.")
            except OSError:
                pass
        finally:
            self.offen.pop(s, None)
            for x in (s, ziel):
                if x:
                    x.close()
            if name:
                self.verbunden(name, *zahl)


def antworte(s, stand, text):
    t = text.encode()
    s.sendall(f"HTTP/1.1 {stand}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(t)}\r\nConnection: close\r\n\r\n".encode() + t)


def kopf(s):
    """Liest bis zur Leerzeile: (Kopf, was schon danach kam)"""
    da = b""
    while b"\r\n\r\n" not in da:
        neu = s.recv(8192)
        if not neu or len(da) > 65536:
            raise ValueError("kein Kopf")
        da += neu
    k, _, rest = da.partition(b"\r\n\r\n")
    return k, rest


def leite(a, b, zahl=None):
    """Reicht Daten in beide Richtungen weiter, bis beide Seiten fertig sind. zahl: [von a nach b, von b nach a] wird hochgezählt."""
    zahl = [0, 0] if zahl is None else zahl
    for s in (a, b):
        s.settimeout(None)
    offen = {a: b, b: a}
    while offen:
        for s in select.select(list(offen), [], [])[0]:
            z = offen[s]
            da = s.recv(65536)
            if da:
                z.sendall(da)
                zahl[s is b] += len(da)
            else:
                del offen[s]
                try:
                    z.shutdown(socket.SHUT_WR)
                except OSError:
                    return
