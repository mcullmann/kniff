"""Wo steht dieser Rechner im Netz, und wen sieht er dort? Grundlage der Fehlersuche. Liest nur nach, ändert nichts, braucht keine besonderen Rechte.

Die Nachbartabelle (ARP) ist dabei der wichtigste Zeuge: Bevor ein Gerät im selben Netz auch nur ein Paket schicken kann, fragt es nach der
Hardware-Adresse des Rechners. Kommt diese Frage an, trägt Linux den Fragenden ein, auch wenn eine Regel im Netz danach alles andere verschluckt.
"""
import base64
import fcntl
import ipaddress
import os
import re
import shutil
import socket
import struct
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

VPN = re.compile(r"tun|tap|wg|ppp|tailscale|zt|proton|nordlynx|mullvad|ipsec|gpd")
INNEN = re.compile(r"lo$|docker|veth|br-|virbr|vnet|lxc|podman")


def netze():
    """Alle Anschlüsse mit IPv4-Adresse: [{name, ip, netz, mac, funk, vpn}]. Netze, die nur innerhalb dieses Rechners bestehen, fehlen."""
    aus = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        def lies(name, was):
            return fcntl.ioctl(s.fileno(), was, struct.pack("256s", name.encode()[:15]))
        for _, name in socket.if_nameindex():
            if INNEN.match(name):
                continue
            try:
                ip, maske = (socket.inet_ntoa(lies(name, w)[20:24]) for w in (0x8915, 0x891b))      # SIOCGIFADDR, SIOCGIFNETMASK
                mac = lies(name, 0x8927)[18:24].hex(":")        # SIOCGIFHWADDR
            except OSError:
                continue
            aus.append({"name": name, "ip": ip, "netz": str(ipaddress.ip_network(f"{ip}/{maske}", strict=False)), "mac": mac if mac != "00:00:00:00:00:00" else "",
                        "funk": Path(f"/sys/class/net/{name}/wireless").is_dir(), "vpn": bool(VPN.match(name))})
    return aus


def proxy():
    """Der Vermittler (Proxy), den Schule oder Firma vorgibt: (Woher, Rechner, Anschluss, Ausweis).

    Woher: "" = keiner; „umgebung“ = https_proxy, gilt für alle Programme; „einstellung“ = eingetragen, daran halten sich Browser und viele Fenster, aber
    kaum Programme im Terminal. Rechner "" trotz Eintrag: Er lässt sich nicht auswerten (automatische Einrichtung, SOCKS). Ausweis: Kennwort für den Proxy, nie anzeigen.
    """
    for k in ("https_proxy", "HTTPS_PROXY", "http_proxy"):
        if wert := os.environ.get(k):
            return "umgebung", *zerlege_proxy(wert)
    from gi.repository import Gio, GLib
    quelle = Gio.SettingsSchemaSource.get_default()
    if not quelle or not quelle.lookup("org.gnome.system.proxy", True):
        return "", "", 0, ""
    e = Gio.Settings.new("org.gnome.system.proxy")
    art = e.get_string("mode")
    if art == "manual":
        for k in ("https", "http"):
            u = e.get_child(k)
            if u.get_string("host") and u.get_int("port"):
                return "einstellung", *zerlege_proxy(f"http://{u.get_string('host')}:{u.get_int('port')}")
        return ("einstellung", "", 0, "") if e.get_child("socks").get_string("host") else ("", "", 0, "")
    if art == "auto":
        halt = Gio.Cancellable()
        uhr = threading.Timer(5, halt.cancel)
        uhr.start()
        try:
            wege = Gio.ProxyResolver.get_default().lookup("https://example.org", halt)
        except GLib.Error:
            wege = []
        finally:
            uhr.cancel()
        return "einstellung", *(zerlege_proxy(wege[0]) if wege else ("", 0, ""))
    return "", "", 0, ""


def zerlege_proxy(adresse):
    """„http://name:wort@rechner:3128“ -> (Rechner, Anschluss, Ausweis); anderes als HTTP lässt sich nicht prüfen: ("", 0, "")"""
    try:
        u = urllib.parse.urlsplit(adresse if "://" in adresse else "http://" + adresse)
        if u.scheme != "http" or not re.fullmatch(r"[A-Za-z0-9._:-]+", u.hostname or ""):     # Der Name steht später in einem Befehl zum Kopieren
            return "", 0, ""
        wer = f"{urllib.parse.unquote(u.username)}:{urllib.parse.unquote(u.password or '')}" if u.username else ""
        return u.hostname, u.port or 80, "Basic " + base64.b64encode(wer.encode()).decode() if wer else ""
    except ValueError:
        return "", 0, ""


def standardweg(text=None):
    """(Anschluss, Adresse des Routers), über die es ins Internet geht; ("", "") ohne."""
    try:
        text = Path("/proc/net/route").read_text() if text is None else text
    except OSError:
        return "", ""
    wege = []
    for z in text.splitlines()[1:]:
        t = z.split()
        if len(t) > 7 and t[1] == t[7] == "00000000" and int(t[3], 16) & 1:
            wege.append((int(t[6]), t[0], socket.inet_ntoa(struct.pack("<I", int(t[2], 16)))))
    return min(wege)[1:] if wege else ("", "")


def vpn_an(text=None):
    """Name des VPN, das allen Verkehr an sich zieht; "" ohne. WireGuard und OpenVPN teilen den Weg dafür in zwei Hälften."""
    try:
        text = Path("/proc/net/route").read_text() if text is None else text
    except OSError:
        return ""
    for z in text.splitlines()[1:]:
        t = z.split()
        if len(t) > 7 and VPN.match(t[0]) and (t[1] == t[7] == "00000000" or t[7] == "00000080"):
            return t[0]
    return ""


def nachbarn(text=None):
    """Wen der Rechner im eigenen Netz kennt: {Adresse: Hardware-Adresse}; "" heißt: gefragt, aber keine Antwort."""
    try:
        text = Path("/proc/net/arp").read_text() if text is None else text
    except OSError:
        return {}
    aus = {}
    for z in text.splitlines()[1:]:
        t = z.split()
        if len(t) >= 6 and not INNEN.match(t[5]):
            aus[t[0]] = t[3] if int(t[2], 16) & 2 and t[3] != "00:00:00:00:00:00" else ""
    return aus


def doppelt(alle):
    """Zwei Anschlüsse im selben Netz, meist Kabel und WLAN: dann ist nicht sicher, über welchen der Rechner antwortet."""
    for i, a in enumerate(alle):
        for b in alle[i + 1:]:
            if a["netz"] == b["netz"] and not (a["vpn"] or b["vpn"]):
                return a, b
    return None


def wlanname():
    """Name des WLANs, mit dem der Rechner verbunden ist."""
    try:
        r = subprocess.run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi", "list", "--rescan", "no"], capture_output=True, text=True, timeout=5, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return ""
    return next((z[4:].replace("\\:", ":") for z in r.stdout.splitlines() if z.startswith("yes:")), "")


def antwortet(ip, frist=2):
    """Ein Ping, zwei Versuche. Ohne das Programm „ping“ genügt ein Paket ins Leere, damit Linux nach dem Nachbarn fragt."""
    if shutil.which("ping"):
        try:
            return subprocess.run(["ping", "-n", "-c", "2", "-i", "0.5", "-W", str(frist), ip], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=frist * 3 + 2).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(b"", (ip, 9))
        time.sleep(frist)
    except OSError:
        pass
    return False


def suche(text, alle=None, ping=antwortet, tabelle=nachbarn):
    """Wo steht ein Gerät mit dieser Adresse? {art, ip, ping, mac}. art: unsinn, selbst, mobil, ohne, innen (selbes Netz), getrennt"""
    alle = [n for n in (netze() if alle is None else alle) if not n["vpn"]]
    try:
        ip = ipaddress.IPv4Address(text.strip())
    except ValueError:
        return {"art": "unsinn", "ip": text.strip(), "ping": False, "mac": ""}
    aus = {"ip": str(ip), "ping": False, "mac": ""}
    if str(ip) in [n["ip"] for n in alle]:
        return aus | {"art": "selbst"}
    if ip.is_link_local:
        return aus | {"art": "ohne"}
    if ip in ipaddress.ip_network("100.64.0.0/10") or not ip.is_private or ip.is_loopback or ip.is_unspecified:
        return aus | {"art": "mobil"}
    innen = any(ip in ipaddress.ip_network(n["netz"]) for n in alle)
    aus["ping"] = ping(str(ip))
    return aus | {"art": "innen" if innen else "getrennt", "mac": tabelle().get(str(ip), "") if innen else ""}
