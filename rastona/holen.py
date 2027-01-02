"""Holt für die Widgets Daten aus dem Netz und von der Festplatte.

Läuft als eigener Vorgang, damit die Oberfläche nie wartet: Der Auftrag kommt als JSON über die Eingabe, die Antwort geht
als JSON in die Ausgabe. Zugangsdaten stehen nur im Schlüsselbund (tresor.py), nie in Aufträgen, Antworten oder Dateien;
einzige Ausnahme ist der Auftrag "verbinde", der sie einmalig dorthin bringt.
"""
import base64
import configparser
import fnmatch
import heapq
import ipaddress
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from xml.parsers import expat

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import messen  # noqa: E402
from rastona.kalender import Kalender  # noqa: E402

WETTER, ORTE = "https://api.open-meteo.com/v1/forecast", "https://geocoding-api.open-meteo.com/v1/search"
KDRIVE, KDRIVEWEB = "https://api.infomaniak.com", "https://kdrive.infomaniak.com/app/drive"
GOOGLE, GRAPH = "https://www.googleapis.com/drive/v3/files", "https://graph.microsoft.com/v1.0/me/drive/root/delta"
KURSE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
GRENZE = 25_000_000     # größere Antworten sind weder Kalender noch Wetter
FRIST = 20
KALENDERFRIST = 45      # Sekunden je Kalender, damit ein einzelner die anderen nicht aufhält
VIELE = 40              # so viele Dateien je Speicher merkt sich die Liste
D, C, OC = "{DAV:}", "{urn:ietf:params:xml:ns:caldav}", "{http://apple.com/ns/ical/}"


HTTP = {401: "Name oder Passwort stimmen nicht.", 403: "Der Zugang ist nicht erlaubt.", 404: "Unter dieser Adresse gibt es nichts.",
        429: "Zu viele Anfragen. Bitte später noch einmal."}


class Fehler(Exception):
    """Der Text ist für den Menschen vor dem Bildschirm."""


# ---------------------------------------------------------------- Netz
# Anbieter, die ein Konto auf mehrere eigene Rechner verteilen (caldav.icloud.com schickt zum Beispiel weiter zu p12-caldav.icloud.com).
# Hier dürfen nur Namen stehen, unter denen niemand sonst eigene Rechner betreibt. Eine Regel „gleiche Endung“ genügt nicht: Unter
# duckdns.org oder myfritz.net gehört jeder Name jemand anderem.
GESCHWISTER = ("icloud.com",)


def verwandt(a, b):
    """Dürfen Zugangsdaten für die Adresse a auch an die Adresse b gehen? Nur an denselben Rechner und Anschluss oder innerhalb von GESCHWISTER."""
    a, b = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
    if not a.hostname or not b.hostname:
        return False
    nr = lambda t: t.port or {"http": 80, "https": 443}.get(t.scheme)       # noqa: E731
    if a.hostname == b.hostname:
        return nr(a) == nr(b) or b.scheme == "https" and nr(b) == 443       # auch der Wechsel von http zu https
    return any(all(("." + t.hostname).endswith("." + g) for t in (a, b)) for g in GESCHWISTER) and b.scheme == "https"


def daheim(rechner):
    """Zeigt die Adresse auf diesen Rechner oder ins eigene Heimnetz?"""
    if rechner == "localhost":
        return True
    try:
        return ipaddress.ip_address(rechner or "").is_private
    except ValueError:
        return False


def draussen(adresse):
    """Liegt der Rechner dieser Adresse im Internet und nicht hier oder im Heimnetz? Lässt sich der Name nicht auflösen (etwa hinter einem Proxy), zählt nur er."""
    rechner = urllib.parse.urlsplit(adresse).hostname or ""
    if daheim(rechner) or "." not in rechner.strip(".") and ":" not in rechner:
        return False
    try:
        return all(ipaddress.ip_address(w[4][0].split("%")[0]).is_global for w in socket.getaddrinfo(rechner, 443, type=socket.SOCK_STREAM))
    except (OSError, ValueError):
        return not rechner.lower().endswith((".local", ".lan", ".home", ".internal", ".localdomain", ".home.arpa", ".localhost", ".box"))


def pruefe_adresse(adresse):
    a = re.sub(r"^webcals?://", "https://", adresse.strip(), flags=re.I)
    if "://" not in a:
        a = "https://" + a
    try:
        t = urllib.parse.urlsplit(a)
        t.port
    except ValueError:
        raise Fehler("Diese Adresse stimmt nicht.") from None
    if t.scheme not in ("http", "https") or not t.hostname or " " in a:
        raise Fehler("Diese Adresse stimmt nicht.")
    return a


class OhneUmweg(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen verfolgt abruf() selbst, damit Passwörter nicht bei Fremden landen."""

    def redirect_request(self, *_):
        return None


def abruf(adresse, kopf=None, anmeldung=None, art="GET", inhalt=None, frist=FRIST, nur_draussen=False):
    """Holt eine Adresse und gibt (Inhalt, endgültige Adresse) zurück. anmeldung: Wert für den Kopf Authorization.
    nur_draussen: Die Adresse kommt von Fremden und darf nichts im Heimnetz ansprechen, auch nicht über eine Weiterleitung."""
    adresse = pruefe_adresse(adresse)
    erste = adresse
    oeffner = urllib.request.build_opener(OhneUmweg)
    for _ in range(6):
        t = urllib.parse.urlsplit(adresse)
        if nur_draussen and not draussen(adresse):
            raise Fehler("Diese Adresse stimmt nicht.")
        k = {"User-Agent": "Rastona", **(kopf or {})}
        if eigen := bool(anmeldung) and verwandt(erste, adresse):
            if t.scheme != "https" and not daheim(t.hostname):
                raise Fehler("Passwörter gehen nur über sichere Adressen. Die Adresse muss mit https:// anfangen.")
            k["Authorization"] = anmeldung
        ziel = urllib.parse.urlunsplit((t.scheme, t.netloc, urllib.parse.quote(t.path, safe="/%:@!$&'()*+,;=~-._"), t.query, ""))
        try:
            with oeffner.open(urllib.request.Request(ziel, inhalt, k, method=art), timeout=frist) as a:
                daten = a.read(GRENZE + 1)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                adresse = pruefe_adresse(urllib.parse.urljoin(adresse, e.headers["Location"]))
                continue
            if e.code in (401, 403) and anmeldung and not eigen:
                raise Fehler(f"Der Server schickt weiter zu {t.hostname}. Dorthin gibt Rastona dein Passwort nicht von allein. Gehört diese Adresse auch dir, dann trag sie ein.") from None
            raise Fehler(HTTP.get(e.code, f"Der Server meldet Fehler {e.code}.")) from None
        except (OSError, ValueError) as e:       # auch URLError und Zeitüberschreitung
            raise Fehler("Keine Verbindung. Ist das Internet an?" if not daheim(t.hostname) else "Der Rechner antwortet nicht.") from e
        if len(daten) > GRENZE:
            raise Fehler("Die Antwort ist zu groß.")
        return daten, adresse
    raise Fehler("Diese Adresse führt im Kreis.")


def json_von(*a, **b):
    try:
        return json.loads(abruf(*a, **b)[0])
    except ValueError:
        raise Fehler("Die Antwort ist nicht lesbar.") from None


def baum(daten):
    """Liest XML ohne eigene Abkürzungen (Entitäten), denn die könnten den Speicher füllen. Der Parser selbst meldet sie, damit keine Zeichenkodierung sie versteckt."""
    def halt(*_):
        raise ValueError
    p = expat.ParserCreate()
    p.EntityDeclHandler = halt
    try:
        p.Parse(daten, True)
        return ET.fromstring(daten)
    except (ValueError, expat.ExpatError, ET.ParseError):
        raise Fehler("Die Antwort ist nicht lesbar.") from None


def mit_passwort(nutzer, passwort):
    return "Basic " + base64.b64encode(f"{nutzer}:{passwort}".encode()).decode() if nutzer else None


def geheim(konto, fragen=False):
    from rastona.tresor import Tresor, Zu
    try:
        d = Tresor(fragen).lies(konto)
    except Zu as e:
        raise Fehler(str(e)) from None
    if not d:
        raise Fehler("Die Zugangsdaten fehlen. Bitte neu verbinden.")
    return d


# ---------------------------------------------------------------- Wetter und Schlagzeilen
def orte(a):
    d = json_von(ORTE + "?" + urllib.parse.urlencode({"name": a["name"], "count": 20, "language": "de"}))
    treffer = sorted(d.get("results") or [], key=lambda o: o.get("country_code") != heimat())      # „Kassel“ liegt auch in Südafrika
    return {"orte": ohne_doppelte([{"name": o["name"], "wo": ", ".join(x for x in (o.get("admin1"), o.get("country")) if x),
                      "breite": round(o["latitude"], 2), "laenge": round(o["longitude"], 2)} for o in treffer])[:6]}


def heimat():
    """Das Land aus der Spracheinstellung, etwa „DE“ aus de_DE.UTF-8"""
    return (os.environ.get("LC_ALL") or os.environ.get("LANG") or "").partition("_")[2][:2]


def ohne_doppelte(orte):
    """Manche Orte stehen mehrfach im Verzeichnis. Was gleich heißt, ließe sich in der Liste nicht unterscheiden."""
    return list({(o["name"], o["wo"]): o for o in reversed(orte)}.values())[::-1]


def wetter(a):
    schritt = a.get("schritt", 3)
    fragen = {
        "latitude": a["breite"], "longitude": a["laenge"], "timezone": "auto", "forecast_days": a.get("tage", 5) + 1,
        "temperature_unit": a.get("grad", "celsius"), "wind_speed_unit": a.get("wind", "kmh"),
        "current": "temperature_2m,apparent_temperature,weather_code,is_day,wind_speed_10m,relative_humidity_2m,pressure_msl,wind_gusts_10m,wind_direction_10m",
        "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,uv_index_max"}
    if a.get("modell"):
        fragen["models"] = a["modell"]
    d = json_von(WETTER + "?" + urllib.parse.urlencode(fragen))
    try:
        j, t, h = d["current"], d["daily"], d["hourly"]
        ab = next((i for i, z in enumerate(h["time"]) if z > j["time"]), 0)
        rund = lambda x: None if x is None else round(x)       # noqa: E731
        nass = next((h["time"][i][11:16] for i in range(ab, min(ab + 12, len(h["time"]))) if (h["precipitation_probability"][i] or 0) >= 50), "")
        richtung = j.get("wind_direction_10m")
        return {"jetzt": {"grad": rund(j["temperature_2m"]), "gefuehlt": rund(j["apparent_temperature"]), "code": j["weather_code"],
                          "tags": bool(j["is_day"]), "wind": rund(j["wind_speed_10m"])},
                "mess": {"feuchte": rund(j.get("relative_humidity_2m")), "druck": rund(j.get("pressure_msl")), "boeen": rund(j.get("wind_gusts_10m")),
                         "richtung": "" if richtung is None else ("N", "NO", "O", "SO", "S", "SW", "W", "NW")[round(richtung / 45) % 8],
                         "uv": rund((t.get("uv_index_max") or [None])[0])},
                "nass": nass,
                "stunden": [{"uhr": h["time"][i][11:16], "grad": rund(h["temperature_2m"][i]), "regen": h["precipitation_probability"][i],
                             "code": h["weather_code"][i], "tags": bool(h["is_day"][i])} for i in range(ab, min(ab + 6 * schritt, len(h["time"])), schritt)],
                "tage": [{"tag": t["time"][i], "code": t["weather_code"][i], "hoch": rund(t["temperature_2m_max"][i]),
                          "tief": rund(t["temperature_2m_min"][i]), "regen": t["precipitation_probability_max"][i]} for i in range(len(t["time"]))],
                "auf": t["sunrise"][0][11:16], "unter": t["sunset"][0][11:16]}
    except (KeyError, IndexError, TypeError):
        raise Fehler("Der Wetterdienst antwortet anders als erwartet.") from None


def kurse(_a):
    """Referenzkurse der Europäischen Zentralbank, einmal je Bankarbeitstag: wie viel ein Euro in anderem Geld wert ist."""
    aus, tag = {"EUR": 1.0}, ""
    for c in baum(abruf(KURSE)[0]).iter("{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube"):
        tag = c.get("time") or tag
        try:
            if c.get("currency") and float(c.get("rate")) > 0:
                aus[c.get("currency")] = float(c.get("rate"))
        except (TypeError, ValueError):
            pass
    if len(aus) < 2:
        raise Fehler("Die Kurse sind gerade nicht zu bekommen.")
    return {"tag": tag, "kurse": aus}


def nachrichten(a):
    """Schlagzeilen aus einer oder mehreren Adressen, das Neueste zuerst."""
    alle, fehler, namen = [], [], []
    for adresse in [a["adresse"], *a.get("weitere", [])]:
        try:
            n = feed(adresse)
        except Fehler as e:
            fehler.append(str(e))
            continue
        namen.append(n["name"])
        alle += [{**x, "quelle": n["name"]} for x in n["liste"]]
    if not alle:
        raise Fehler("\n".join(fehler))
    if len(namen) > 1:
        alle.sort(key=lambda x: -x["zeit"])
    return {"name": namen[0] if len(namen) == 1 else "", "liste": alle[:80], "warnung": "\n".join(fehler)}


def feed(adresse):
    """Schlagzeilen aus RSS oder Atom."""
    daten, adresse = abruf(adresse)
    w = baum(daten)
    ohne = lambda e: e.tag.split("}")[-1]       # noqa: E731
    aus, name = [], ""
    for e in w.iter():
        if ohne(e) in ("channel", "feed") and not name:
            name = next(("".join(k.itertext()).strip() for k in e if ohne(k) == "title"), "")
        if ohne(e) not in ("item", "entry"):
            continue
        m = {}
        for k in e:
            text = "".join(k.itertext()).strip()
            if ohne(k) == "link":
                if k.get("rel", "alternate") == "alternate":
                    m.setdefault("link", k.get("href") or text)
            else:
                m.setdefault(ohne(k), text)
        if m.get("title"):
            aus.append({"titel": re.sub(r"\s+", " ", m["title"]), "link": urllib.parse.urljoin(adresse, m.get("link", "")),
                        "zeit": sekunden(m.get("pubDate") or m.get("published") or m.get("updated") or m.get("date"))})
    if not aus:
        raise Fehler("Unter dieser Adresse gibt es keine Schlagzeilen (RSS).")
    return {"name": name, "liste": aus[:40]}


def sekunden(text):
    """Zeitangabe aus dem Netz -> Sekunden seit 1970; 0, wenn sie fehlt oder unlesbar ist."""
    if not text:
        return 0
    try:
        z = parsedate_to_datetime(text) if re.match(r"\s*(\w{3},|\d{1,2} \w{3} )", text) \
            else datetime.fromisoformat(re.sub(r"\.\d+", "", text.strip()).replace("Z", "+00:00"))
        return int((z if z.tzinfo else z.replace(tzinfo=timezone.utc)).timestamp())
    except (TypeError, ValueError):
        return 0


# ---------------------------------------------------------------- Kalender
def propfind(adresse, anmeldung, tiefe, was):
    inhalt = f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:a="http://apple.com/ns/ical/"><d:prop>{was}</d:prop></d:propfind>'
    return dav(adresse, anmeldung, "PROPFIND", inhalt, tiefe)


def dav(adresse, anmeldung, art, inhalt, tiefe="1", typ="application/xml; charset=utf-8"):
    daten, adresse = abruf(adresse, {"Content-Type": typ, "Depth": tiefe}, anmeldung, art, inhalt.encode())
    w = baum(daten)
    aus = []
    for r in w.iter(D + "response"):
        werte = {}
        for ps in r.iter(D + "propstat"):
            if " 200" in (ps.findtext(D + "status") or " 200"):
                for p in ps.iterfind(D + "prop/*"):
                    werte[p.tag] = p
        aus.append((urllib.parse.urljoin(adresse, r.findtext(D + "href") or ""), werte))
    return aus


def finde_kalender(adresse, anmeldung):
    """Sucht die Kalender eines CalDAV-Kontos, wie RFC 6764 es beschreibt."""
    def erster(url, was, tag):
        for _, werte in propfind(url, anmeldung, "0", was):
            if tag in werte and werte[tag].find(D + "href") is not None:
                return eigen(urllib.parse.urljoin(url, werte[tag].findtext(D + "href")))
        return None

    def eigen(ziel):
        """Auch Verweise in den Antworten dürfen das Passwort nicht zu fremden Rechnern führen."""
        if not verwandt(adresse, ziel):
            raise Fehler(f"Der Server schickt weiter zu {urllib.parse.urlsplit(ziel).hostname}. Dorthin gibt Rastona dein Passwort nicht von allein. Gehört diese Adresse auch dir, dann trag sie ein.")
        return ziel
    letzter = None
    for start in (adresse, urllib.parse.urljoin(adresse, "/.well-known/caldav")):
        try:
            ich = erster(start, "<d:current-user-principal/>", D + "current-user-principal") or start
            heim = erster(ich, "<c:calendar-home-set/>", C + "calendar-home-set") or start
            aus = []
            for url, w in propfind(heim, anmeldung, "1", "<d:resourcetype/><d:displayname/><a:calendar-color/><c:supported-calendar-component-set/>"):
                art = w.get(D + "resourcetype")
                kann = [k.get("name") for k in w.get(C + "supported-calendar-component-set", [])]
                if art is None or art.find(C + "calendar") is None or kann and "VEVENT" not in kann or not verwandt(adresse, url):
                    continue
                farbe = (w[OC + "calendar-color"].text or "").strip()[:7] if OC + "calendar-color" in w else ""
                name = w[D + "displayname"].text if D + "displayname" in w else ""
                aus.append({"url": url, "name": name or "Kalender", "farbe": farbe if re.fullmatch(r"#[0-9A-Fa-f]{6}", farbe) else ""})
            if aus:
                return aus
        except Fehler as e:
            letzter = letzter or e
    raise letzter or Fehler("Unter dieser Adresse gibt es keinen Kalender.")


def lies_caldav(url, anmeldung, von, bis):
    z = [(t + timedelta(days=d)).strftime("%Y%m%dT000000Z") for t, d in ((von, -1), (bis, 1))]
    frage = ('<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><c:calendar-data/></d:prop><c:filter>'
             f'<c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT"><c:time-range start="{z[0]}" end="{z[1]}"/></c:comp-filter></c:comp-filter>'
             '</c:filter></c:calendar-query>')
    aus = []
    for _, w in dav(url, anmeldung, "REPORT", frage):
        if C + "calendar-data" in w:
            aus += Kalender(w[C + "calendar-data"].text or "").zwischen(von, bis)
    return aus


def kalendertext(adresse, anmeldung=None):
    if adresse.startswith("/"):
        try:
            return Path(adresse).read_text("utf-8-sig", "replace")
        except OSError:
            raise Fehler("Diese Datei gibt es nicht.") from None
    return abruf(adresse, {"Accept": "text/calendar, */*;q=0.1"}, anmeldung)[0].decode("utf-8-sig", "replace")


def zeitraum(a):
    return datetime.fromisoformat(a["von"]), datetime.fromisoformat(a["bis"])


def kalender(a):
    """Termine aller eingetragenen Kalender. Fällt einer aus, stehen die anderen trotzdem da."""
    von, bis = zeitraum(a)
    termine, fehler, zugang = {}, {}, {}

    def zu_lange(*_):
        raise Fehler("Dieser Kalender braucht zu lange.")
    signal.signal(signal.SIGALRM, zu_lange)
    for k in a["liste"]:
        try:
            signal.alarm(KALENDERFRIST)
            if k["art"] == "datei":
                termine[k["id"]] = Kalender(kalendertext(k["pfad"])).zwischen(von, bis)
                continue
            if k["art"] == "goa":
                if k["konto"] not in zugang:
                    zugang[k["konto"]] = goa_anmeldung(k["konto"])
                termine[k["id"]] = lies_caldav(k["url"], zugang[k["konto"]], von, bis)
                continue
            z = zugang.setdefault(k["konto"], None) or geheim(k["konto"], a.get("fragen"))
            zugang[k["konto"]] = z
            signal.alarm(KALENDERFRIST)         # von vorn: Das Aufschließen des Schlüsselbunds zählt nicht mit
            anmeldung = mit_passwort(z.get("nutzer"), z.get("passwort"))
            if k["art"] == "caldav":
                termine[k["id"]] = lies_caldav(k["url"], anmeldung, von, bis)
            else:
                termine[k["id"]] = Kalender(kalendertext(z["adresse"], anmeldung)).zwischen(von, bis)
        except Fehler as e:
            fehler[k["id"]] = str(e)
        finally:
            signal.alarm(0)
    return {"termine": termine, "fehlerliste": fehler}


def verbinde_kalender(a):
    adresse, nutzer, passwort = a["adresse"].strip(), a.get("nutzer", "").strip(), a.get("passwort", "")
    konto = uuid.uuid4().hex[:12]
    if adresse.startswith(("/", "file:///")):
        pfad = urllib.parse.unquote(adresse.removeprefix("file://"))
        k = Kalender(kalendertext(pfad))
        return {"kalender": [{"id": konto, "art": "datei", "pfad": pfad, "name": k.name or Path(pfad).stem, "wo": "Datei"}]}
    adresse = pruefe_adresse(adresse)
    rechner = urllib.parse.urlsplit(adresse).hostname
    anmeldung = mit_passwort(nutzer, passwort)
    grund = None
    try:
        text = kalendertext(adresse, anmeldung)
    except Fehler as e:
        text, grund = "", e
    if "BEGIN:VCALENDAR" in text[:2000]:
        neu = [{"id": konto, "art": "ics", "konto": konto, "name": Kalender(text).name or rechner, "wo": rechner}]
    elif anmeldung:
        neu = [{"id": f"{konto}-{i}", "art": "caldav", "konto": konto, "wo": rechner, **k} for i, k in enumerate(finde_kalender(adresse, anmeldung))]
    else:
        raise grund or Fehler("Unter dieser Adresse gibt es keinen Kalender. Braucht er vielleicht Name und Passwort?")
    merke(konto, "Kalender " + rechner, {"adresse": adresse, "nutzer": nutzer, "passwort": passwort})
    return {"kalender": neu}


def merke(konto, name, daten):
    from rastona.tresor import Tresor, Zu
    try:
        Tresor(True).schreibe(konto, name, daten)
    except Zu as e:
        raise Fehler(str(e)) from None


def vergiss(a):
    from rastona.tresor import Tresor, Zu
    try:
        Tresor(True).vergiss(a["konto"])
    except Zu as e:
        raise Fehler(str(e)) from None
    return {}


# ---------------------------------------------------------------- Online-Konten des Systems (Google, Microsoft, Nextcloud)
def goa_ruf(pfad, schnitt, was, art=None, werte=None):
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        return bus.call_sync("org.gnome.OnlineAccounts", pfad, schnitt, was, GLib.Variant(art, werte) if art else None, None,
                             Gio.DBusCallFlags.NONE, 15000, None).unpack()
    except GLib.Error as e:
        raise Fehler("Das Online-Konto antwortet nicht. Bitte in den Online-Konten neu anmelden.") from e


def goa_konten():
    try:
        alle = goa_ruf("/org/gnome/OnlineAccounts", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
    except Fehler:
        return []
    o = "org.gnome.OnlineAccounts."
    aus = []
    for pfad, s in alle.items():
        k = s.get(o + "Account")
        if k:
            aus.append({"pfad": pfad, "anbieter": k.get("ProviderType", ""), "name": k.get("ProviderName", ""),
                        "wer": k.get("PresentationIdentity", ""), "nutzer": k.get("Identity", ""),
                        "dateien": o + "Files" in s and not k.get("FilesDisabled"), "dav": s.get(o + "Files", {}).get("Uri", ""),
                        "kalender": s.get(o + "Calendar", {}).get("Uri", "") if not k.get("CalendarDisabled") else "",
                        "oauth": o + "OAuth2Based" in s})
    return aus


def goa_konto(pfad):
    k = next((k for k in goa_konten() if k["pfad"] == pfad), None)
    if not k:
        raise Fehler("Dieses Online-Konto gibt es nicht mehr.")
    return k


def goa_anmeldung(pfad):
    k = goa_konto(pfad)
    goa_ruf(pfad, "org.gnome.OnlineAccounts.Account", "EnsureCredentials")
    if k["oauth"]:
        return "Bearer " + goa_ruf(pfad, "org.gnome.OnlineAccounts.OAuth2Based", "GetAccessToken")[0]
    return mit_passwort(k["nutzer"].split("@")[0] if k["anbieter"] == "owncloud" else k["nutzer"],
                        goa_ruf(pfad, "org.gnome.OnlineAccounts.PasswordBased", "GetPassword", "(s)", ("password",))[0])


def kalender_aus_konten(a):
    """Kalender aus den Online-Konten des Systems, zum Beispiel Google."""
    k = goa_konto(a["pfad"])
    adresse = k["kalender"]
    # CalDAV bei Google: Die Adresse zeigt auf die Person, nicht auf ihre Kalender.
    return {"kalender": [{"id": f"goa-{uuid.uuid4().hex[:8]}-{i}", "art": "goa", "konto": k["pfad"], "wo": k["name"], **x}
                         for i, x in enumerate(finde_kalender(adresse, goa_anmeldung(k["pfad"])))]}


# ---------------------------------------------------------------- Zuletzt geänderte Dateien
UNWICHTIG = {"node_modules", "__pycache__", "lost+found", "venv"}
RAUSCHEN = re.compile(r"^(\.|~\$)|(~|\.(tmp|part|crdownload|swp|lock))$|^(desktop\.ini|Thumbs\.db)$", re.I)


def ordner_namens(name):
    """Dokumente, Bilder und so weiter, wie sie auf diesem Rechner wirklich heißen."""
    from gi.repository import GLib
    return GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + name)) or ""


def gefundene_ordner():
    """Ordner, die ein Abgleichprogramm auf diesem Rechner aktuell hält."""
    heim, aus = Path.home(), []

    def dazu(name, pfad, art):
        p = Path(pfad)
        if p.is_dir() and p != heim and not any(x["pfad"] == str(p) for x in aus):
            doppelt = any(x["name"] == name for x in aus)
            aus.append({"id": "ordner:" + str(p), "art": "ordner", "name": f"{name} ({p.name})" if doppelt else name, "pfad": str(p), "dienst": art})
    try:
        for k in json.loads((heim / ".dropbox/info.json").read_text("utf-8")).values():
            dazu("Dropbox", k["path"], "dropbox")
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        pass
    for datei, name in ((".config/Nextcloud/nextcloud.cfg", "Nextcloud"), (".config/ownCloud/owncloud.cfg", "ownCloud")):
        try:
            for m in re.finditer(r"^\d+\\Folders\S*\\\w+\\localPath=(.+)$", (heim / datei).read_text("utf-8", "replace"), re.M):
                dazu(name, m[1].strip().rstrip("/"), name.lower())
        except OSError:
            pass
    try:
        kandidaten = sorted(p for p in heim.iterdir() if p.is_dir())
    except OSError:
        kandidaten = []
    for muster, name in ((r"kDrive\d*", "kDrive"), (r"Dropbox.*", "Dropbox"), (r"Nextcloud\d*", "Nextcloud"), (r"ownCloud.*", "ownCloud"),
                         (r"OneDrive.*", "OneDrive"), (r"Google ?Drive|Insync", "Google Drive"), (r"MEGA(sync)?", "MEGA"),
                         (r"pCloud ?Drive", "pCloud"), (r"Seafile", "Seafile"), (r"Sync", "Syncthing")):
        for p in kandidaten:
            if re.fullmatch(muster, p.name, re.I):
                dazu(name, p, name.lower().replace(" ", ""))
    return aus


def sieb(a):
    """Was die Einstellungen eines Widgets durchlassen: "nur" nennt Endungen, "ohne" Muster für Dateien und Ordner."""
    teile = lambda was: [x.strip().lower() for x in a.get(was, "").split(",") if x.strip()]       # noqa: E731
    nur, ohne = tuple("." + x.lstrip("*.") for x in teile("nur")), teile("ohne")

    def passt(name, ordner=False):
        n = name.lower()
        return not any(fnmatch.fnmatchcase(n, m) for m in ohne) and (ordner or not nur or n.endswith(nur))
    return passt


def durchsuche(wurzeln, passt=lambda name, ordner=False: True, frist=4):
    """Die neuesten Dateien unter einigen Ordnern. Versteckte Ordner und Verweise bleiben außen vor."""
    ende, haufen, offen, zahl = time.monotonic() + frist, [], [Path(w) for w in wurzeln], 0
    while offen and time.monotonic() < ende:
        o = offen.pop(0)        # erst die oberen Ebenen, falls die Zeit nicht für alles reicht
        try:
            with os.scandir(o) as inhalt:
                for e in inhalt:
                    if RAUSCHEN.search(e.name):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in UNWICHTIG and passt(e.name, True):
                            offen.append(Path(e.path))
                    elif e.is_file(follow_symlinks=False) and passt(e.name):
                        zahl += 1
                        eintrag = (e.stat(follow_symlinks=False).st_mtime, zahl, e.path)
                        if len(haufen) < VIELE:
                            heapq.heappush(haufen, eintrag)
                        elif eintrag > haufen[0]:
                            heapq.heapreplace(haufen, eintrag)
        except OSError:
            continue
    return [{"name": os.path.basename(p), "wo": os.path.basename(os.path.dirname(p)), "zeit": int(z), "pfad": p, "link": "", "wer": ""}
            for z, _, p in sorted(haufen, reverse=True)]


def dateien_ordner(q, a):
    if not Path(q["pfad"]).is_dir():
        raise Fehler("Den Ordner gibt es nicht mehr.")
    return durchsuche([q["pfad"]], sieb(a))


def dateien_hier(_q, a):
    cloud = [x["pfad"] for x in gefundene_ordner()]
    wege = {p for p in map(ordner_namens, ("DESKTOP", "DOCUMENTS", "DOWNLOAD", "PICTURES", "MUSIC", "VIDEOS")) if p and Path(p) != Path.home() and os.path.isdir(p)}
    return durchsuche(sorted(w for w in wege if not any(w == c or w.startswith(c + "/") for c in cloud)), sieb(a))


def dateien_kdrive(q, a, zugang=None):
    z = zugang or geheim(q["id"], a.get("fragen"))
    d = json_von(f"{KDRIVE}/3/drive/{int(q['nummer'])}/files/last_modified?with=path&limit={VIELE}", anmeldung="Bearer " + z["token"])
    if d.get("result") != "success":
        raise Fehler("kDrive hat die Anfrage nicht angenommen.")
    web = f"{KDRIVEWEB}/{int(q['nummer'])}/redirect/"
    return [{"name": f["name"], "wo": os.path.basename(os.path.dirname(f.get("path") or "")), "zeit": int(f.get("last_modified_at") or 0), "pfad": "",
             "link": web + str(int(f["id"])), "wer": ""} for f in d.get("data") or [] if f.get("type", "file") == "file"]


def dateien_nextcloud(q, a, zugang=None):
    z = zugang or geheim(q["id"], a.get("fragen"))
    return nextcloud(q["adresse"], z["nutzer"], mit_passwort(z["nutzer"], z["passwort"]))


def nextcloud(server, nutzer, anmeldung):
    wer = urllib.parse.quote(nutzer, safe="@")
    for u, w in propfind(server + "/remote.php/dav/", anmeldung, "0", "<d:current-user-principal/>"):
        p = w.get(D + "current-user-principal")
        if p is not None and p.findtext(D + "href"):        # Anmeldename und Kennung können sich unterscheiden
            wer = p.findtext(D + "href").rstrip("/").split("/")[-1]
    frage = ('<d:searchrequest xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns"><d:basicsearch><d:select><d:prop><oc:fileid/><d:getlastmodified/>'
             f'</d:prop></d:select><d:from><d:scope><d:href>/files/{wer}</d:href><d:depth>infinity</d:depth></d:scope></d:from>'
             '<d:where><d:not><d:is-collection/></d:not></d:where><d:orderby><d:order><d:prop><d:getlastmodified/></d:prop><d:descending/></d:order>'
             f'</d:orderby><d:limit><d:nresults>{VIELE}</d:nresults></d:limit></d:basicsearch></d:searchrequest>')
    aus = []
    for u, w in dav(server + "/remote.php/dav/", anmeldung, "SEARCH", frage, typ="text/xml"):
        pfad = urllib.parse.unquote(urllib.parse.urlsplit(u).path)
        nr = w.get("{http://owncloud.org/ns}fileid")
        name = os.path.basename(pfad)
        if RAUSCHEN.search(name):
            continue
        ordner = os.path.dirname(pfad).split(f"/files/{urllib.parse.unquote(wer)}", 1)[-1]
        aus.append({"name": name, "wo": os.path.basename(ordner), "zeit": sekunden(w[D + "getlastmodified"].text if D + "getlastmodified" in w else ""),
                    "pfad": "", "link": f"{server}/index.php/f/{nr.text}" if nr is not None else server, "wer": ""})
    return aus


def dateien_goa(q, a):
    k = goa_konto(q["pfad"])
    anmeldung = goa_anmeldung(q["pfad"])
    if k["anbieter"] == "google":
        d = json_von(GOOGLE + "?" + urllib.parse.urlencode({
            "orderBy": "modifiedTime desc", "pageSize": VIELE, "q": "trashed = false and mimeType != 'application/vnd.google-apps.folder'",
            "fields": "files(id,name,modifiedTime,webViewLink,lastModifyingUser(displayName,me))"}), anmeldung=anmeldung)
        return [{"name": f["name"], "wo": "", "zeit": sekunden(f.get("modifiedTime")), "pfad": "", "link": f.get("webViewLink", ""),
                 "wer": "" if f.get("lastModifyingUser", {}).get("me") else f.get("lastModifyingUser", {}).get("displayName", "")} for f in d.get("files", [])]
    if k["anbieter"] == "ms_graph":
        return onedrive(q["id"], anmeldung)
    m = re.match(r"dav(s?)://(?:[^@/]*@)?([^/]+)(.*?)/remote\.php", k["dav"])
    if not m:
        raise Fehler("Dieses Online-Konto kann keine Dateien zeigen.")
    return nextcloud(f"http{m[1]}://{m[2]}{m[3]}", k["nutzer"].split("@")[0], anmeldung)


def onedrive(kennung, anmeldung):
    """Microsoft hat die Liste "zuletzt benutzt" abgeschafft. Deshalb: einmal alles durchgehen, danach nur noch Änderungen."""
    merkdatei = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rastona" / f"onedrive-{re.sub('[^0-9A-Za-z]', '', kennung)}.json"
    try:
        stand = json.loads(merkdatei.read_text("utf-8"))
    except (OSError, ValueError):
        stand = {"weiter": GRAPH + "?$select=id,name,file,deleted,webUrl,lastModifiedDateTime,lastModifiedBy,parentReference&$top=1000", "dateien": {}}
    dateien, weiter, ende = stand["dateien"], stand["weiter"], time.monotonic() + 60
    while weiter and time.monotonic() < ende:
        d = json_von(weiter, anmeldung=anmeldung)
        for f in d.get("value", []):
            dateien.pop(f["id"], None)
            if "file" in f and "deleted" not in f:
                dateien[f["id"]] = {"name": f.get("name", ""), "wo": os.path.basename(urllib.parse.unquote(f.get("parentReference", {}).get("path", "")).split("root:")[-1]),
                                    "zeit": sekunden(f.get("lastModifiedDateTime")), "pfad": "", "link": f.get("webUrl", ""),
                                    "wer": f.get("lastModifiedBy", {}).get("user", {}).get("displayName", "")}
        dateien = dict(sorted(dateien.items(), key=lambda x: -x[1]["zeit"])[:200])
        stand = {"weiter": d.get("@odata.nextLink") or d.get("@odata.deltaLink"), "dateien": dateien}
        weiter = d.get("@odata.nextLink")
    merkdatei.parent.mkdir(parents=True, exist_ok=True)
    with open(os.open(merkdatei, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(stand, f)
    return list(dateien.values())[:VIELE]


def rclone(*befehl, frist=90):
    try:
        p = subprocess.run(["rclone", "--ask-password=false", *befehl], capture_output=True, text=True, timeout=frist, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        raise Fehler("Der Speicher antwortet nicht.") from None
    if p.returncode:
        raise Fehler("Der Speicher antwortet nicht. Vielleicht ist die Anmeldung abgelaufen.")
    return p.stdout


def dateien_rclone(q, _a):
    d = json.loads(rclone("lsjson", "-R", "--files-only", "--no-mimetype", "--fast-list", "--max-age", "60d", q["pfad"]) or "[]")
    aus = [{"name": f["Name"], "wo": os.path.basename(os.path.dirname(f["Path"])), "zeit": sekunden(f["ModTime"]), "pfad": "", "link": q.get("web", ""), "wer": ""}
           for f in d if not RAUSCHEN.search(f["Name"])]
    return sorted(aus, key=lambda f: -f["zeit"])[:VIELE]


RCLONE = {"dropbox": ("Dropbox", "https://www.dropbox.com/recents"), "drive": ("Google Drive", "https://drive.google.com/drive/recent"),
          "onedrive": ("OneDrive", "https://onedrive.live.com"), "kdrive": ("kDrive", "https://kdrive.infomaniak.com"),
          "pcloud": ("pCloud", "https://my.pcloud.com"), "box": ("Box", "https://app.box.com/recents"), "mega": ("MEGA", "https://mega.nz"),
          "protondrive": ("Proton Drive", "https://drive.proton.me")}


def quellen(a):
    """Alles, was sich ohne neue Anmeldung anzeigen lässt."""
    aus = [{"id": "hier", "art": "hier", "name": "Dieser Rechner", "dienst": "hier"}] + gefundene_ordner()
    konten = goa_konten()
    for k in konten:
        if k["dateien"]:
            aus.append({"id": "goa:" + k["pfad"].split("/")[-1], "art": "goa", "pfad": k["pfad"], "wer": k["wer"],
                        "name": {"google": "Google Drive", "ms_graph": "OneDrive", "owncloud": "Nextcloud"}.get(k["anbieter"], k["name"]), "dienst": k["anbieter"]})
    if shutil.which("rclone"):
        try:        # rclone kennt die Art jedes Speichers; Zugangsdaten bleiben bei rclone
            datei = rclone("config", "file", frist=8).strip().splitlines()[-1]
            c = configparser.ConfigParser(interpolation=None, strict=False)
            c.read(datei, "utf-8")
            for n in c.sections():
                name, web = RCLONE.get(c[n].get("type", ""), (n, ""))
                aus.append({"id": "rclone:" + n, "art": "rclone", "pfad": n + ":", "name": name, "wer": n, "web": web, "dienst": c[n].get("type", "")})
        except (Fehler, configparser.Error, IndexError, OSError, UnicodeError):
            pass
    return {"quellen": aus, "kalenderkonten": [{"pfad": k["pfad"], "name": k["name"], "wer": k["wer"]} for k in konten if k["kalender"]],
            "rclone": bool(shutil.which("rclone")), "onlinekonten": bool(online_konten())}


def online_konten():
    return next((b for b in ("gnome-online-accounts-gtk", "gnome-control-center") if shutil.which(b)), None)


ARTEN = {"hier": dateien_hier, "ordner": dateien_ordner, "kdrive": dateien_kdrive, "nextcloud": dateien_nextcloud, "goa": dateien_goa,
         "rclone": dateien_rclone}


def dateien(a):
    liste, fehler, passt = [], [], sieb(a)
    for q in a["liste"]:
        try:
            liste += [{**f, "quelle": q["name"]} for f in ARTEN[q["art"]](q, a) if passt(f["name"]) and passt(f["wo"], True)]
        except Fehler as e:
            fehler.append(f"{q['name']}: {e}")
        except (KeyError, TypeError, ValueError):
            fehler.append(f"{q['name']}: Die Antwort ist nicht lesbar.")
    if fehler and not liste:
        raise Fehler("\n".join(fehler))
    return {"liste": sorted(liste, key=lambda f: -f["zeit"])[:VIELE], "warnung": "\n".join(fehler)}


def verbinde_speicher(a):
    """Prüft neue Zugangsdaten mit einer echten Abfrage und legt sie erst danach in den Schlüsselbund."""
    kennung = uuid.uuid4().hex[:12]
    if a["art"] == "kdrive":
        m = re.search(r"drive/(\d+)", a["adresse"]) or re.fullmatch(r"\s*(\d+)\s*", a["adresse"])
        if not m:
            raise Fehler("In der Adresse fehlt die Nummer deines kDrive. Öffne kDrive im Browser und kopiere die ganze Adresse.")
        q, z = {"id": kennung, "art": "kdrive", "name": "kDrive", "nummer": int(m[1]), "dienst": "kdrive"}, {"token": a["passwort"].strip()}
        dateien_kdrive(q, a, z)
    else:
        server = re.sub(r"/(index\.php|apps|remote\.php)(/.*)?$|/$", "", pruefe_adresse(a["adresse"]))
        q = {"id": kennung, "art": "nextcloud", "name": "Nextcloud", "adresse": server, "dienst": "nextcloud"}
        z = {"nutzer": a["nutzer"].strip(), "passwort": a["passwort"]}
        dateien_nextcloud(q, a, z)
    merke(kennung, q["name"], z)
    return {"speicher": q}


# ---------------------------------------------------------------- Stand der Claude-Projekte aus Vikunja
CLAUDE = "claude"       # so heißt der Zugang im Schlüsselbund, einer für alle Widgets
SEITE = 50              # mehr Projekte gibt Vikunja je Anfrage nicht heraus
UEBERSCHRIFTEN = [(re.compile(m, re.I), was) for m, was in (
    (r"von \w+ als nächstes", "frage"), (r"offene (entscheidung|frage)", "offen"), (r"(zuletzt )?erledigt|fertig", "fertig"))]
LEER = re.compile(r"[\W_]*$|(\w+ ){0,3}(nichts|keine?)( (offen|nötig|weiter|weiteres|zu tun|entscheidung(en)?|fragen?|mehr|neues))*(, .*|\W*)$", re.I)


class Stand(HTMLParser):
    """Zerlegt die Beschreibung eines Projekts in ihre Abschnitte. Eine Überschrift ist fett und beginnt einen Absatz."""

    def __init__(self, text):
        super().__init__()
        self.teile = {"frage": "", "offen": "", "fertig": []}
        self.gefunden, self.wo, self.absatz, self.punkt, self.fett, self.betitelt = False, "", "", None, None, False
        self.feed(text)
        self.close()
        self.ende_punkt()
        self.ende_absatz()

    def handle_starttag(self, tag, _a):
        if tag == "li":
            self.ende_punkt()
            self.ende_absatz()
            self.punkt = ""
        elif tag in ("strong", "b") and self.punkt is None and not self.absatz.strip():
            self.fett = ""
        elif tag in ("p", "br", "ul", "ol", "div"):
            self.handle_data(" ")

    def handle_endtag(self, tag):
        if tag in ("strong", "b") and self.fett is not None:
            fett, self.fett = self.fett, None
            was = next((w for m, w in UEBERSCHRIFTEN if m.match(fett.strip())), "")
            if was or fett.strip().endswith(":"):
                self.wo, self.absatz, self.betitelt = was, "", True
                self.gefunden = self.gefunden or bool(was)
            else:
                self.absatz += fett
        elif tag == "li":
            self.ende_punkt()
        elif tag == "p" and self.punkt is None:
            self.ende_absatz()

    def handle_data(self, data):
        if self.fett is not None:
            self.fett += data
        elif self.punkt is not None:
            self.punkt += data
        else:
            self.absatz += data

    def nimm(self, text):
        text = re.sub(r"\s+", " ", text).strip()
        if self.wo and not LEER.match(text):
            if self.wo == "fertig":
                self.teile["fertig"].append(text)
            else:
                self.teile[self.wo] = (self.teile[self.wo] + " " + text).strip()

    def ende_punkt(self):
        if self.punkt is not None:
            self.nimm(self.punkt)
            self.punkt = None

    def ende_absatz(self):
        text, self.absatz = self.absatz.strip().removeprefix(":"), ""
        if self.betitelt or not re.match(r"Stand\b", text):     # „Stand 30.12.2026“ gehört zu keinem Abschnitt
            self.nimm(text)
        self.betitelt = False


def claude(a, zugang=None):
    """Je Projekt, was Claude wissen will und was fertig ist, so wie Claude es in die Beschreibung schreibt."""
    z = zugang or geheim(CLAUDE, a.get("fragen"))
    aus = []
    for seite in range(1, 21):
        d = json_von(f"{z['adresse']}/api/v1/projects?per_page={SEITE}&page={seite}", anmeldung="Bearer " + z["token"])
        if not isinstance(d, list):
            raise Fehler("Unter dieser Adresse antwortet kein Vikunja.")
        for p in d:
            if not isinstance(p, dict) or not isinstance(p.get("id"), int) or p["id"] <= 0 or p.get("is_archived"):
                continue
            s = Stand(str(p.get("description") or ""))
            if s.gefunden:
                aus.append({"nr": p["id"], "name": str(p.get("title") or ""), "zeit": sekunden(p.get("updated")), "link": f"{z['adresse']}/projects/{p['id']}", **s.teile})
        if len(d) < SEITE:
            break
    return {"projekte": aus}


def verbinde_claude(a):
    """Prüft Adresse und Token mit einer echten Abfrage, erst danach kommen sie in den Schlüsselbund."""
    adresse = re.sub(r"/(api|projects|user|login)(/.*)?$|/+$", "", pruefe_adresse(a["adresse"]).split("?")[0].split("#")[0])
    z = {"adresse": adresse, "token": a["passwort"].strip()}
    try:
        d = claude(a, z)
    except Fehler as e:
        raise Fehler("Vikunja nimmt das Token nicht an. Hast du es ganz kopiert, und darf es Projekte lesen?") if str(e) in (HTTP[401], HTTP[403]) else e from None
    merke(CLAUDE, "Vikunja", z)
    return {"adresse": adresse, **d}


# ---------------------------------------------------------------- Fotos
def fotos(a):
    """Bilder eines Ordners, in zufälliger Reihenfolge."""
    import random
    ort = a.get("ordner") or ordner_namens("PICTURES")
    if not ort or not Path(ort).is_dir() or Path(ort) == Path.home():
        raise Fehler("Bitte einen Ordner mit Bildern auswählen.")
    ende, aus = time.monotonic() + 3, []
    for wo, unter, namen in os.walk(ort):
        unter[:] = [u for u in unter if not u.startswith(".") and u != "Bildschirmfotos"]
        aus += [os.path.join(wo, n) for n in namen if n.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and not n.startswith(".")]
        if time.monotonic() > ende or len(aus) > 20000:
            break
    if not aus:
        raise Fehler("In diesem Ordner sind noch keine Bilder.")
    return {"bilder": random.sample(aus, min(len(aus), 60))}


def fresser(a):
    """Was in einem Ordner am meisten Platz braucht."""
    ort = os.path.expanduser(a.get("ordner") or "~")
    if not os.path.isdir(ort):
        raise Fehler("Diesen Ordner gibt es nicht.")
    return messen.ueberblick(ort)


MONATE = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()       # so schreibt Claude Code sie
NUTZUNG = re.compile(r"^(.+?): (\d+)% used(?: · resets (?:([A-Z][a-z]{2}) (\d+),? )?(?:at )?(\d+)(?::(\d\d))?(am|pm) \(UTC\))?\s*$", re.M)


def lies_nutzung(text, jetzt):
    """Zeilen wie „Current session: 42% used · resets Jan 1, 10:26pm (UTC)“. art: sitzung, woche, modell (die Woche eines einzelnen Modells) oder sonst."""
    aus = []
    for name, anteil, monat, tag, stunde, minute, halb in NUTZUNG.findall(text):
        neu = 0
        if stunde:
            d = jetzt.replace(hour=int(stunde) % 12 + 12 * (halb == "pm"), minute=int(minute or 0), second=0, microsecond=0)
            try:
                if monat:
                    d = d.replace(month=MONATE.index(monat) + 1, day=int(tag))
                    if d < jetzt - timedelta(days=180):       # über Silvester
                        d = d.replace(year=d.year + 1)
                elif d < jetzt:
                    d += timedelta(days=1)
                neu = int(d.timestamp())
            except ValueError:
                pass
        modell = re.fullmatch(r"Current week \((.+?)(?: only)?\)", name)
        art = "sitzung" if name == "Current session" else "woche" if name in ("Current week", "Current week (all models)") else "modell" if modell else "sonst"
        aus.append({"art": art, "name": modell[1][:40] if art == "modell" else name[:40] if art == "sonst" else "", "anteil": min(int(anteil), 999), "neu": neu})
    return aus[:8]


def claude_nutzung(a):
    """Fragt Claude Code mit seinem eigenen Befehl /usage nach den Grenzen des Abos. Das kostet nichts, und Rastona bekommt die Anmeldung nie zu sehen.
    abo: angemeldet mit einem Abo. alt: Diese Fassung kennt den Befehl so noch nicht und hat ein Modell gefragt, also nicht wieder rufen."""
    wo = shutil.which("claude", path=a["pfad"])
    if not wo:
        return {"abo": False, "alt": False, "liste": []}
    umgebung = {k: w for k, w in os.environ.items() if not k.startswith("CLAUDE_CODE_ENTRY") and k != "CLAUDECODE"}
    try:
        # Ohne Hooks, Zusatzserver, Werkzeuge und Eintrag im Verlauf: Es soll nur diese Auskunft geben.
        p = subprocess.run([wo, "-p", "/usage", "--output-format", "json", "--no-session-persistence", "--strict-mcp-config", "--tools", "", "--settings", '{"disableAllHooks": true}'],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60, cwd=a["ordner"], env={**umgebung, "PATH": a["pfad"], "TZ": "UTC", "DISABLE_AUTOUPDATER": "1"})
        d = json.loads(p.stdout)
        text, runden = str(d.get("result") or ""), d.get("num_turns")
    except subprocess.TimeoutExpired as e:
        raise Fehler("Claude Code antwortet nicht.") from e
    except (OSError, ValueError, AttributeError) as e:
        raise Fehler("Claude Code antwortet nicht verständlich. Hilft ein Update davon?") from e
    return {"abo": "using your subscription" in text, "alt": bool(runden), "liste": [] if runden else lies_nutzung(text, datetime.now(timezone.utc))}


AUFTRAEGE = {f.__name__: f for f in (orte, wetter, kurse, nachrichten, kalender, verbinde_kalender, kalender_aus_konten, quellen, dateien, verbinde_speicher, claude, verbinde_claude, claude_nutzung, vergiss, fotos, fresser)}


def main():
    a = json.load(sys.stdin)
    try:
        aus = AUFTRAEGE[a["was"]](a)
    except Fehler as e:
        aus = {"fehler": str(e)}
    json.dump(aus, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
