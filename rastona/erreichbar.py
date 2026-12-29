"""Antwortet ein Rechner, eine Webseite, der Router? Für die Widgets „Internet“ und „Läuft alles?“. Ohne Qt; jeder Aufruf wartet höchstens FRIST.

Gemessen wird, wie lange der Aufbau einer TCP-Verbindung dauert. Anders als `ping` braucht das weder besondere Rechte noch ein Programm.
"""
import http.client
import ipaddress
import re
import socket
import ssl
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

FRIST = 4
UEBLICH = (443, 80, 22, 445, 53)       # ohne Angabe: Irgendeiner davon antwortet fast immer, und sei es mit „nein“


def zerlege(ziel):
    """„rechner“, „rechner:22“, „[::1]:80“ oder „https://…“ -> (Rechner, Anschluss oder 0, Adresse oder ""). None, wenn es nichts davon ist."""
    ziel = ziel.strip()
    if re.match(r"https?://", ziel, re.I):
        try:
            t = urllib.parse.urlsplit(ziel)
            return (t.hostname, t.port or (443 if t.scheme.lower() == "https" else 80), ziel) if t.hostname and not re.search(r"\s", ziel) else None
        except ValueError:
            return None
    try:
        ipaddress.IPv6Address(ziel)
        return ziel, 0, ""
    except ValueError:
        pass
    m = re.fullmatch(r"(?:\[([0-9a-fA-F:.%\w]+)\]|([\w.-]+))(?::(\d{1,5}))?", ziel)
    if not m or m[3] and not 0 < int(m[3]) < 65536:
        return None
    return m[1] or m[2], int(m[3] or 0), ""


def klopfe(rechner, anschluss, frist=FRIST):
    """Millisekunden bis zur Antwort und ob der Anschluss offen ist; None ohne Antwort."""
    los = time.monotonic()
    try:
        socket.create_connection((rechner, anschluss), frist).close()
        offen = True
    except ConnectionRefusedError:      # Der Rechner ist da, nur dieser Anschluss nicht.
        offen = False
    except (OSError, UnicodeError):
        return None
    return max(1, round((time.monotonic() - los) * 1000)), offen


class _BleibHier(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def als_ascii(adresse):
    """Umlaute und Ähnliches so umgeschrieben, wie es Browser tun. Schon Umgeschriebenes bleibt."""
    t = urllib.parse.urlsplit(adresse)
    rechner = t.hostname if t.hostname.isascii() else t.hostname.encode("idna").decode()
    rechner = f"[{rechner}]" if ":" in rechner else rechner
    sicher = "/%:@!$&'()*+,;=~?"
    return urllib.parse.urlunsplit((t.scheme, rechner + (f":{t.port}" if t.port else ""), urllib.parse.quote(t.path, sicher), urllib.parse.quote(t.query, sicher), ""))


def rufe_seite(adresse, frist=FRIST):
    """Fragt nur nach dem Kopf der Seite. Weiterleitungen und verlangte Anmeldungen gelten als Lebenszeichen."""
    try:
        adresse = als_ascii(adresse)
    except ValueError:      # auch UnicodeError: ein Name, den es so nicht geben kann
        return {"an": False, "ms": 0, "text": "Diese Adresse stimmt nicht"}
    anfrage = urllib.request.Request(adresse, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    los = time.monotonic()
    try:
        with urllib.request.build_opener(_BleibHier).open(anfrage, timeout=frist) as a:
            code = a.status
    except urllib.error.HTTPError as f:
        code = f.code
    except urllib.error.URLError as f:
        if isinstance(f.reason, ssl.SSLCertVerificationError):
            return {"an": True, "ms": round((time.monotonic() - los) * 1000), "text": "Zertifikat ungültig"}
        return {"an": False, "ms": 0, "text": "antwortet nicht"}
    except http.client.HTTPException:       # Es antwortet etwas, aber keine Webseite.
        return {"an": False, "ms": 0, "text": "antwortet seltsam"}
    except (OSError, ValueError):
        return {"an": False, "ms": 0, "text": "antwortet nicht"}
    ms = max(1, round((time.monotonic() - los) * 1000))
    return {"an": code < 500, "ms": ms, "text": f"Fehler {code}" if code >= 500 else ""}


def pruefe(ziel, frist=FRIST):
    z = zerlege(ziel)
    if not z:
        return {"an": False, "ms": 0, "text": "Diese Adresse stimmt nicht"}
    rechner, anschluss, adresse = z
    if adresse:
        return rufe_seite(adresse, frist)
    if anschluss:
        a = klopfe(rechner, anschluss, frist)
        return {"an": bool(a and a[1]), "ms": a[0] if a else 0, "text": "" if a and a[1] else "Anschluss zu" if a else "antwortet nicht"}
    with ThreadPoolExecutor(len(UEBLICH)) as faeden:
        zeiten = [a[0] for a in faeden.map(lambda p: klopfe(rechner, p, frist), UEBLICH) if a]
    return {"an": bool(zeiten), "ms": min(zeiten, default=0), "text": "" if zeiten else "antwortet nicht"}


def pruefe_sicher(ziel, frist):
    """Was bei einem Ziel schiefgeht, darf die anderen nicht mitnehmen."""
    try:
        return pruefe(ziel, frist)
    except Exception as f:      # noqa: BLE001
        print(f"rastona: {type(f).__name__} beim Prüfen eines Ziels", file=sys.stderr)
        return {"an": False, "ms": 0, "text": "lässt sich nicht prüfen"}


def pruefe_alle(ziele, frist=FRIST):
    ziele = list(dict.fromkeys(ziele))
    if not ziele:
        return {}
    with ThreadPoolExecutor(min(8, len(ziele))) as faeden:
        return dict(zip(ziele, faeden.map(lambda z: pruefe_sicher(z, frist), ziele)))


def router(tabelle="/proc/net/route"):
    """Adresse des Routers, "" ohne Verbindung zu einem Netz."""
    try:
        with open(tabelle) as f:
            for z in f.read().splitlines()[1:]:
                t = z.split()
                if t[1] == "00000000" and int(t[3], 16) & 2:
                    return socket.inet_ntoa(struct.pack("<L", int(t[2], 16)))
    except (OSError, ValueError, IndexError, struct.error):
        pass
    return ""


def lage(ziel, frist=FRIST):
    """Wie weit kommt man? Erst die Gegenstelle; antwortet sie nicht, hilft der Router bei der Erklärung."""
    a = pruefe(ziel, frist)
    if a["an"]:
        return {"da": True, "ms": a["ms"], "router": True, "text": ""}
    r = router()
    if not r:
        return {"da": False, "ms": 0, "router": False, "text": a["text"]}
    return {"da": False, "ms": 0, "router": pruefe(r, 1.5)["an"], "text": a["text"]}
