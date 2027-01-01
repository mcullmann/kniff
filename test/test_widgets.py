"""Prüft Kalender, Datenabruf und Aufbau der Widgets ohne Bildschirm und ohne Internet."""
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import erreichbar, holen, kalender, widgetwerk  # noqa: E402

try:
    from rastona import widgets
except (ImportError, ValueError):
    widgets = None
BERLIN = ZoneInfo("Europe/Berlin")


def ics(*termine, kopf=""):
    return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + kopf + "".join(f"BEGIN:VEVENT\r\n{t}\r\nEND:VEVENT\r\n" for t in termine) + "END:VCALENDAR\r\n"


def zwischen(text, von=(2026, 1, 1), bis=(2027, 1, 1)):
    return kalender.Kalender(text).zwischen(datetime(*von), datetime(*bis), BERLIN)


class Kalender(unittest.TestCase):
    def test_boshafter_kalender_dauert_nicht(self):
        """Läuft als eigener Vorgang: Ein hängender Ausdruck ließe sich hier sonst nicht abbrechen."""
        probe = """if True:
            from datetime import datetime
            from rastona.kalender import Kalender, zerlege
            assert zerlege("X;A=" + "," * 5000) is None
            assert zerlege("X;A=a,b,\\"c:d e\\",f;B=:w:x") == ("X", {"A": 'a,b,"c:d e",f', "B": ""}, "w:x"), zerlege("X;A=a,b,\\"c:d e\\",f;B=:w:x")
            t = "BEGIN:VCALENDAR\\n" + "BEGIN:VEVENT\\nDTSTART:00010101T000000\\nRRULE:FREQ=DAILY;COUNT=99999999\\nEND:VEVENT\\n" * 20 + "BEGIN:VEVENT\\nDTSTART:20200101T100000\\nRRULE:FREQ=DAILY;COUNT=5000\\nSUMMARY:Echt\\nEND:VEVENT\\nEND:VCALENDAR"
            assert [x["titel"] for x in Kalender(t).zwischen(datetime(2026, 3, 1), datetime(2026, 3, 2))] == ["Echt"]
        """
        subprocess.run([sys.executable, "-c", probe], check=True, timeout=8, cwd=WURZEL)

    def test_einzelne_termine(self):
        t = zwischen(ics("UID:1\r\nSUMMARY:Zahnarzt\\, Dr. Weiß\r\nLOCATION:Haus\r\n  tür\r\nDTSTART;TZID=Europe/Berlin:20260310T143000\r\nDTEND;TZID=Europe/Berlin:20260310T150000",
                         "UID:2\r\nSUMMARY:Ferien\r\nDTSTART;VALUE=DATE:20260706\r\nDTEND;VALUE=DATE:20260815",
                         "UID:3\r\nSUMMARY:Anruf\r\nDTSTART:20260701T100000Z\r\nDURATION:PT1H30M",
                         "UID:4\r\nSUMMARY:Abgesagt\r\nSTATUS:CANCELLED\r\nDTSTART:20260701T100000Z",
                         "UID:5\r\nDTSTART:kaputt"))
        self.assertEqual([(x["titel"], x["tag"], x["letzter"], x["uhr"], x["ende"]) for x in t], [
            ("Zahnarzt, Dr. Weiß", "2026-03-10", "2026-03-10", "14:30", "15:00"),
            ("Anruf", "2026-07-01", "2026-07-01", "12:00", "13:30"),
            ("Ferien", "2026-07-06", "2026-08-14", "", "")])
        self.assertEqual(t[0]["ort"], "Haus tür")

    def test_zeitzonen(self):
        t = zwischen(ics("UID:1\r\nDTSTART;TZID=\"W. Europe Standard Time\":20260310T090000", "UID:2\r\nDTSTART;TZID=/mozilla.org/20050126_1/America/New_York:20260310T090000",
                         "UID:3\r\nDTSTART;TZID=Unbekannt:20260311T090000"))
        self.assertEqual([x["uhr"] for x in t], ["09:00", "14:00", "09:00"])

    def test_reihe_mit_ausnahmen(self):
        t = zwischen(ics("UID:1\r\nSUMMARY:Training\r\nDTSTART;TZID=Europe/Berlin:20260302T180000\r\nDTEND;TZID=Europe/Berlin:20260302T193000\r\n"
                         "RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20260413T160000Z\r\nEXDATE;TZID=Europe/Berlin:20260309T180000",
                         "UID:1\r\nSUMMARY:Training (verlegt)\r\nRECURRENCE-ID;TZID=Europe/Berlin:20260316T180000\r\nDTSTART;TZID=Europe/Berlin:20260317T170000",
                         "UID:1\r\nSTATUS:CANCELLED\r\nRECURRENCE-ID;TZID=Europe/Berlin:20260323T180000\r\nDTSTART;TZID=Europe/Berlin:20260323T180000"))
        self.assertEqual([x["von"] for x in t], ["2026-03-02T18:00", "2026-03-17T17:00", "2026-03-30T18:00", "2026-04-06T18:00", "2026-04-13T18:00"],
                         "Die Uhrzeit bleibt auch nach der Zeitumstellung gleich")

    def test_feiertage(self):
        from rastona.kalender import LAENDER, feiertage, ostern
        self.assertEqual([str(ostern(j)) for j in (2000, 2026, 2027, 2038)], ["2000-04-23", "2026-04-05", "2027-03-28", "2038-04-25"])
        zahl = {k: len(feiertage(k, 2026)) for k in LAENDER}
        self.assertEqual((zahl[""], zahl["DE"], zahl["NW"], zahl["BB"], zahl["SN"], zahl["AT"]), (0, 9, 11, 12, 11, 13))
        self.assertIn((date(2026, 11, 18), "Buß- und Bettag"), feiertage("SN", 2026))
        self.assertIn((date(2027, 5, 27), "Fronleichnam"), feiertage("AT", 2027))
        self.assertEqual([len(feiertage(k, 2026)) for k in ("FR", "ES", "IT", "PL", "TR", "US")], [11, 10, 13, 14, 14, 11])
        self.assertEqual([str(t) for t, _ in feiertage("US", 2026)], ["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-04", "2026-09-07",
                                                                      "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25"])
        self.assertEqual([str(t) for t, _ in feiertage("GB", 2027)], ["2027-01-01", "2027-03-26", "2027-03-29", "2027-05-03", "2027-05-31", "2027-08-30", "2027-12-25",
                                                                      "2027-12-26", "2027-12-27", "2027-12-28"])
        self.assertIn((date(2027, 5, 19), "Opferfest"), feiertage("TR", 2027))
        self.assertNotIn("Ramadanfest", [n for _, n in feiertage("TR", 2035)], "Unbekannte Termine nicht erfinden")

    def test_heimat(self):
        from rastona.kalender import heimat
        self.assertEqual([heimat(*x) for x in (("de", "de_DE.UTF-8"), ("de", "de_AT.UTF-8"), ("fr", "fr_FR.UTF-8"), ("en", "en_GB.UTF-8"), ("en", "en_IN"), ("de", ""), ("fr", "C"),
                                               ("de", "de_CH.UTF-8"))], ["DE", "AT", "FR", "GB", "", "DE", "FR", ""])

    def test_lange_reihe_ist_schnell(self):
        text = ics(*[f"UID:{i}\r\nDTSTART:19900101T{i % 24:02}0000\r\nRRULE:FREQ=DAILY" for i in range(100)])
        los = time.monotonic()
        t = zwischen(text, (2026, 5, 1), (2026, 5, 31))
        self.assertEqual(len(t), 3000)
        self.assertLess(time.monotonic() - los, 5)

    def test_regeln_wie_dateutil(self):
        """Vergleicht mit einer anderen Umsetzung desselben Standards, sofern sie da ist."""
        try:
            from dateutil.rrule import rrulestr
        except ImportError:
            self.skipTest("python3-dateutil fehlt")
        start, ab, bis = datetime(2020, 1, 31, 9), datetime(2026, 1, 1), datetime(2029, 1, 1)
        for regel in ("FREQ=DAILY;INTERVAL=3", "FREQ=DAILY;COUNT=2500", "FREQ=DAILY;BYDAY=MO,FR;BYMONTH=2,7", "FREQ=WEEKLY", "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,SU;WKST=SU",
                      "FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,SU", "FREQ=WEEKLY;INTERVAL=3;BYDAY=MO,WE,FR;COUNT=400", "FREQ=MONTHLY", "FREQ=MONTHLY;INTERVAL=5;BYMONTHDAY=-1", "FREQ=MONTHLY;BYDAY=2TU",
                      "FREQ=MONTHLY;BYDAY=-1FR;COUNT=90", "FREQ=MONTHLY;BYDAY=FR;BYMONTHDAY=13", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", "FREQ=YEARLY",
                      "FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU", "FREQ=YEARLY;BYMONTH=1,6;BYMONTHDAY=1,15", "FREQ=YEARLY;INTERVAL=2;BYMONTH=11;BYDAY=TH;BYSETPOS=4",
                      "FREQ=YEARLY;BYYEARDAY=1,100,-1", "FREQ=YEARLY;BYDAY=20MO", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=29", "FREQ=MONTHLY;UNTIL=20270615T000000"):
            soll = [t for t in rrulestr(regel, dtstart=start).between(ab, bis, inc=True)]
            ist = [t for t in kalender.wiederhole(start, regel, ab, min(bis, datetime(2027, 6, 15)) if "UNTIL" in regel else bis) if t >= ab]
            self.assertEqual(ist, soll, regel)


# ---------------------------------------------------------------- ein kleiner Server, der alle Dienste nachmacht
DAV = '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:oc="http://owncloud.org/ns" xmlns:a="http://apple.com/ns/ical/">{}</d:multistatus>'
ANTWORT = "<d:response><d:href>{}</d:href><d:propstat><d:prop>{}</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>"
RICHTIG = "Basic " + "bWltaTpnZWhlaW0="       # mimi:geheim, nur für diesen Test


# So steht es in der Datei der Europäischen Zentralbank, eine Zeile davon absichtlich kaputt
KURSE = """<?xml version="1.0" encoding="UTF-8"?><gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
<gesmes:subject>Reference rates</gesmes:subject><Cube><Cube time='2026-12-24'><Cube currency='USD' rate='1.25'/><Cube currency='CHF' rate='0.93'/><Cube currency='XXX' rate='kaputt'/></Cube></Cube></gesmes:Envelope>"""


VIKUNJA = [
    {"id": 98, "title": "Garten", "updated": "2026-12-30T16:32:35+01:00", "description": "<p><strong>Claude macht gerade:</strong> Beete planen.</p><p><strong>Offene Entscheidungen:</strong> Rosen &amp; Tulpen?</p> "
     "<p><strong>Von dir als Nächstes:</strong> <strong>Erde</strong> kaufen.</p><p><strong>In Arbeit:</strong></p><ul><li>nichts</li></ul>"
     "<p><strong>Zuletzt erledigt:</strong></p><ul><li><p><strong>Zaun:</strong> gestrichen</p></li><li>Rasen gemäht</li></ul><p>Stand 30.12.2026</p>"},
    {"id": 99, "title": "Haus", "updated": "kaputt", "description": "<p><strong>Von dir als Nächstes:</strong> Derzeit nichts.</p><p><strong>Offene Entscheidungen:</strong></p><ul><li>Farbe?</li><li>Tür?</li></ul><p><strong>Zuletzt erledigt:</strong></p>"},
    {"id": 100, "title": "Alt", "is_archived": True, "description": "<p><strong>Von dir als Nächstes:</strong> x</p>"}]


class Server(http.server.BaseHTTPRequestHandler):
    gesehen = []

    def antworte(self, code, inhalt="", **kopf):
        self.send_response(code)
        for k, v in kopf.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(inhalt.encode())

    def alles(self):
        frage = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        an, p = self.headers.get("Authorization"), self.path
        Server.gesehen.append((self.command, p, an, self.headers.get("Host")))
        if p == "/umweg.ics":
            return self.antworte(302, Location="/k.ics")
        if p == "/fremd.ics":
            return self.antworte(302, Location=f"http://localhost:{self.server.server_port}/k.ics")
        if p == "/weiter/":
            return self.antworte(302, Location=f"http://localhost:{self.server.server_port}/offen/")
        if p == "/offen/":          # ein fremder Rechner, der ohne Anmeldung antwortet und zu sich selbst weiterschickt
            return self.antworte(207, DAV.format(ANTWORT.format(p, f"<d:current-user-principal><d:href>http://localhost:{self.server.server_port}/dav/wer/mimi%201/</d:href></d:current-user-principal>")))
        if p == "/nachbar.ics":
            return self.antworte(302, Location=f"http://localhost:{self.server.server_port}/geschuetzt.ics")
        if p == "/k.ics":
            return self.antworte(200, ics("UID:1\r\nSUMMARY:Probe\r\nDTSTART:20260310T090000Z", kopf="X-WR-CALNAME:Klasse 5b\r\n"))
        if p == "/rss":
            return self.antworte(200, '<rss><channel><title>Blatt</title><item><title>Erste &amp; beste</title><link>/a</link><pubDate>Fri, 25 Dec 2026 10:00:00 +0100</pubDate></item></channel></rss>')
        if p == "/atom":
            return self.antworte(200, '<feed xmlns="http://www.w3.org/2005/Atom"><title>Blog</title><entry><title>Neu</title><link href="http://x.example/b"/><updated>2026-12-25T09:00:00Z</updated></entry></feed>')
        if p == "/bombe":
            return self.antworte(200, '<!DOCTYPE x [<!ENTITY a "aaaa">]><rss>&a;</rss>')
        if p.startswith("/wetter"):
            return self.antworte(200, json.dumps({
                "current": {"time": "2026-12-25T10:15", "temperature_2m": 2.6, "apparent_temperature": -1.2, "weather_code": 71, "is_day": 1, "wind_speed_10m": 11.4},
                "hourly": {"time": [f"2026-12-{25 + i // 24}T{i % 24:02}:00" for i in range(48)], "temperature_2m": list(range(48)), "precipitation_probability": [None] * 48, "weather_code": [3] * 48, "is_day": [0] * 48},
                "daily": {"time": ["2026-12-25"], "weather_code": [71], "temperature_2m_max": [3.4], "temperature_2m_min": [-2.5], "precipitation_probability_max": [80],
                          "sunrise": ["2026-12-25T08:16"], "sunset": ["2026-12-25T15:58"]}}))
        if p.startswith("/3/drive/77/files/last_modified"):
            if an != "Bearer marke":
                return self.antworte(401)
            return self.antworte(200, json.dumps({"result": "success", "data": [
                {"id": 5, "name": "Plan.odt", "type": "file", "path": "/Common documents/Schule/Plan.odt", "last_modified_at": 1766650000}, {"id": 6, "name": "Schule", "type": "dir"}]}))
        if p.startswith("/api/v1/projects?"):
            if an != "Bearer marke":
                return self.antworte(401)
            seite = int(p.rpartition("=")[2])
            alle = [{"id": i, "title": f"Leer {i}", "description": "<p>Nur Text</p>"} for i in range(1, 51)] + VIKUNJA
            return self.antworte(200, json.dumps(alle[50 * seite - 50:50 * seite]))
        if p == "/kurse":
            return self.antworte(200, KURSE)
        if p == "/geht":
            return self.antworte(200)
        if p == "/kaputt":
            return self.antworte(503)
        if an != RICHTIG:
            return self.antworte(401)
        if self.command == "PROPFIND" and p == "/.well-known/caldav":
            return self.antworte(301, Location="/dav/")
        if self.command == "PROPFIND" and p in ("/dav/", "/remote.php/dav/"):
            return self.antworte(207, DAV.format(ANTWORT.format(p, "<d:current-user-principal><d:href>/dav/wer/mimi%201/</d:href></d:current-user-principal>")))
        if self.command == "PROPFIND" and p == "/dav/wer/mimi%201/":
            return self.antworte(207, DAV.format(ANTWORT.format(p, "<c:calendar-home-set><d:href>/dav/k/</d:href></c:calendar-home-set>")))
        if self.command == "PROPFIND" and p == "/dav/k/":
            return self.antworte(207, DAV.format(ANTWORT.format("/dav/k/", "<d:resourcetype><d:collection/></d:resourcetype>") + ANTWORT.format(
                "/dav/k/privat/", "<d:resourcetype><d:collection/><c:calendar/></d:resourcetype><d:displayname>Privat</d:displayname><a:calendar-color>#FF8800FF</a:calendar-color>")
                + ANTWORT.format("/dav/k/todo/", '<d:resourcetype><c:calendar/></d:resourcetype><c:supported-calendar-component-set><c:comp name="VTODO"/></c:supported-calendar-component-set>')))
        if self.command == "REPORT" and "calendar-query" in frage:
            return self.antworte(207, DAV.format(ANTWORT.format("/dav/k/privat/1.ics", f"<c:calendar-data>{ics('UID:9' + chr(10) + 'SUMMARY:Aus CalDAV' + chr(10) + 'DTSTART:20260401T080000Z')}</c:calendar-data>")))
        if self.command == "SEARCH" and "/files/mimi%201<" in frage:
            return self.antworte(207, DAV.format(ANTWORT.format("/remote.php/dav/files/mimi%201/Fotos/Zoo%20Tag.jpg", "<oc:fileid>42</oc:fileid><d:getlastmodified>Fri, 25 Dec 2026 09:00:00 GMT</d:getlastmodified>")))
        self.antworte(404)
    do_GET = do_HEAD = do_PROPFIND = do_REPORT = do_SEARCH = alles

    def log_message(self, *_):
        pass


class Holen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.a = f"http://127.0.0.1:{cls.server.server_port}"
        cls.umgebung = mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1,localhost"})
        cls.umgebung.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.umgebung.stop()

    def setUp(self):
        Server.gesehen.clear()
        self.tresor = {}
        for n, f in (("merke", lambda k, n, d: self.tresor.__setitem__(k, d)), ("geheim", lambda k, fragen=False: self.tresor[k])):
            p = mock.patch.object(holen, n, f)
            p.start()
            self.addCleanup(p.stop)

    zeit = {"von": "2026-01-01", "bis": "2027-01-01"}

    def test_ical_adresse(self):
        k, = holen.verbinde_kalender({"adresse": self.a + "/umweg.ics"})["kalender"]
        self.assertEqual((k["name"], k["art"], k["wo"]), ("Klasse 5b", "ics", "127.0.0.1"))
        self.assertNotIn("umweg", json.dumps(k), "Die geheime Adresse steht nur im Schlüsselbund")
        self.assertEqual(self.tresor[k["konto"]]["adresse"], self.a + "/umweg.ics")
        t = holen.kalender({"liste": [k], **self.zeit})
        self.assertEqual([x["titel"] for x in t["termine"][k["id"]]], ["Probe"])

    def test_caldav(self):
        neu = holen.verbinde_kalender({"adresse": self.a, "nutzer": "mimi", "passwort": "geheim"})["kalender"]
        self.assertEqual([(k["name"], k["farbe"], k["art"]) for k in neu], [("Privat", "#FF8800", "caldav")])
        self.assertNotIn("geheim", json.dumps(neu))
        t = holen.kalender({"liste": neu, **self.zeit})
        self.assertEqual([x["titel"] for x in t["termine"][neu[0]["id"]]], ["Aus CalDAV"])
        with self.assertRaisesRegex(holen.Fehler, "Passwort"):
            holen.verbinde_kalender({"adresse": self.a, "nutzer": "mimi", "passwort": "falsch"})
        self.assertEqual(len(self.tresor), 1, "Falsche Zugangsdaten werden nicht gespeichert")

    def test_ein_kaputter_kalender_stoert_die_anderen_nicht(self):
        with tempfile.TemporaryDirectory() as o:
            d = Path(o, "a.ics")
            d.write_text(ics("UID:1\r\nDTSTART:20260310T090000Z"))
            t = holen.kalender({"liste": [{"id": "a", "art": "datei", "pfad": str(d)}, {"id": "b", "art": "datei", "pfad": o + "/weg.ics"}], **self.zeit})
        self.assertEqual((len(t["termine"]["a"]), list(t["fehlerliste"])), (1, ["b"]))

    def test_passwort_geht_nicht_an_fremde(self):
        holen.abruf(self.a + "/fremd.ics", anmeldung=RICHTIG)
        self.assertEqual([g[2] for g in Server.gesehen], [RICHTIG, None])
        with self.assertRaisesRegex(holen.Fehler, "https"):
            holen.abruf("http://beispiel.example/", anmeldung=RICHTIG)
        for a, b, ja in (("caldav.icloud.com", "p12-caldav.icloud.com", True), ("caldav.icloud.com", "icloud.com.boese.example", False), ("caldav.icloud.com", "boeseicloud.com", False),
                         ("meins.duckdns.org", "fremd.duckdns.org", False), ("a.firma.example", "b.firma.example", False), ("a.co.uk", "b.co.uk", False),
                         ("127.0.0.1", "1.0.0.1", False), ("beispiel.de", "anders.de", False), ("nas.example:8443", "nas.example:8443", True), ("nas.example:8443", "nas.example:9000", False)):
            self.assertEqual(holen.verwandt(f"https://{a}/x", f"https://{b}/y"), ja, (a, b))
        self.assertTrue(holen.verwandt("http://nas.example/", "https://nas.example/"))
        self.assertFalse(holen.verwandt("https://nas.example/", "http://nas.example/"))
        self.assertFalse(holen.verwandt("https://caldav.icloud.com/", "http://p12-caldav.icloud.com/"))

    def test_fremder_rechner_wird_genannt(self):
        with self.assertRaisesRegex(holen.Fehler, "localhost"):
            holen.abruf(self.a + "/nachbar.ics", anmeldung=RICHTIG)

    def test_auch_verweise_in_antworten_fuehren_nicht_zu_fremden(self):
        holen.finde_kalender(self.a + "/weiter/", RICHTIG)       # findet sie danach auf dem eigenen Rechner über /.well-known
        self.assertEqual({g[2] for g in Server.gesehen if g[3].startswith("localhost")}, {None})

    def test_keine_eigenen_entitaeten(self):
        """In jeder Zeichenkodierung; eine bloße DOCTYPE-Zeile, wie sie alte Schlagzeilen haben, ist erlaubt."""
        text = '<!DOCTYPE r [<!ENTITY a "b">]><r>&a;</r>'
        for daten in (text.encode(), text.encode("utf-16"), text.replace("<!ENTITY", "<!ENTITY % p 'x'><!ENTITY").encode("utf-16")):
            with self.assertRaises(holen.Fehler):
                holen.baum(daten)
        self.assertEqual(holen.baum(b'<!DOCTYPE rss PUBLIC "-//N//DTD RSS 0.91//EN" "http://x.example/rss.dtd"><rss>a</rss>').text, "a")

    def test_langsamer_kalender_haelt_die_anderen_nicht_auf(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.object(holen, "KALENDERFRIST", 1):
            d = Path(o, "a.ics")
            d.write_text(ics("UID:1\r\nDTSTART:20260310T090000Z"))
            echt = holen.kalendertext

            def text(p, *a):
                if p.endswith("ewig"):
                    while True:
                        pass
                return echt(p, *a)
            with mock.patch.object(holen, "kalendertext", text):
                t = holen.kalender({"liste": [{"id": "e", "art": "datei", "pfad": "/ewig"}, {"id": "a", "art": "datei", "pfad": str(d)}], **self.zeit})
        self.assertEqual((len(t["termine"]["a"]), t["fehlerliste"]), (1, {"e": "Dieser Kalender braucht zu lange."}))

    def test_adressen(self):
        self.assertEqual(holen.pruefe_adresse("webcal://a.example/x.ics"), "https://a.example/x.ics")
        for a in ("file:///etc/passwd", "ftp://x.example", "http://", "javascript:alert(1)"):
            with self.assertRaises(holen.Fehler, msg=a):
                holen.pruefe_adresse(a)

    def test_kdrive(self):
        with mock.patch.object(holen, "KDRIVE", self.a):
            q = holen.verbinde_speicher({"art": "kdrive", "adresse": "https://ksuite.infomaniak.com/12/kdrive/app/drive/77/files/9", "passwort": " marke "})["speicher"]
            self.assertNotIn("marke", json.dumps(q))
            f, = holen.dateien({"liste": [q]})["liste"]
            self.assertEqual((f["name"], f["wo"], f["link"], f["quelle"]), ("Plan.odt", "Schule", "https://kdrive.infomaniak.com/app/drive/77/redirect/5", "kDrive"))
            with self.assertRaises(holen.Fehler):
                holen.verbinde_speicher({"art": "kdrive", "adresse": "77", "passwort": "falsch"})

    def test_nextcloud(self):
        q = holen.verbinde_speicher({"art": "nextcloud", "adresse": self.a + "/index.php/apps/files/", "nutzer": "mimi", "passwort": "geheim"})["speicher"]
        self.assertEqual(q["adresse"], self.a)
        f, = holen.dateien({"liste": [q]})["liste"]
        self.assertEqual((f["name"], f["wo"], f["link"], f["zeit"]), ("Zoo Tag.jpg", "Fotos", self.a + "/index.php/f/42", int(datetime(2026, 12, 25, 9, tzinfo=timezone.utc).timestamp())))

    def test_claude(self):
        d = holen.verbinde_claude({"adresse": self.a + "/projects/98?x=1", "passwort": " marke "})
        self.assertEqual((d["adresse"], self.tresor), (self.a, {"claude": {"adresse": self.a, "token": "marke"}}))
        self.assertNotIn("marke", json.dumps(d))
        garten, haus = holen.claude({})["projekte"]
        self.assertEqual(garten, {"nr": 98, "name": "Garten", "zeit": 1798644755, "link": self.a + "/projects/98", "frage": "Erde kaufen.", "offen": "Rosen & Tulpen?",
                                  "fertig": ["Zaun: gestrichen", "Rasen gemäht"]})
        self.assertEqual((haus["frage"], haus["offen"], haus["fertig"], haus["zeit"]), ("", "Farbe? Tür?", [], 0))
        self.assertTrue(all(g[0] == "GET" for g in Server.gesehen))
        with self.assertRaisesRegex(holen.Fehler, "Token"):
            holen.verbinde_claude({"adresse": self.a, "passwort": "falsch"})
        self.assertEqual(list(self.tresor), ["claude"])

    def test_leere_fragen(self):
        for text in ("Nichts.", "Derzeit nichts", "Zurzeit nichts zu tun.", "Keine offen", "–", "Keine Entscheidungen offen", "Nichts, Claude arbeitet weiter."):
            self.assertTrue(holen.LEER.match(text), text)
        for text in ("Nichts Neues kaufen, bevor der Test läuft", "Keine Sorge: Bitte Erde kaufen", "Den Test starten"):
            self.assertFalse(holen.LEER.match(text), text)

    def test_wetter_und_schlagzeilen(self):
        with mock.patch.object(holen, "WETTER", self.a + "/wetter"):
            w = holen.wetter({"breite": 52, "laenge": 9})
        self.assertEqual((w["jetzt"]["grad"], w["jetzt"]["gefuehlt"], w["stunden"][0]["uhr"], w["auf"]), (3, -1, "11:00", "08:16"))
        n = holen.nachrichten({"adresse": self.a + "/rss"})
        self.assertEqual((n["name"], n["liste"][0]["titel"], n["liste"][0]["link"]), ("Blatt", "Erste & beste", self.a + "/a"))
        self.assertGreater(n["liste"][0]["zeit"], 0)
        self.assertEqual(holen.nachrichten({"adresse": self.a + "/atom"})["liste"][0]["link"], "http://x.example/b")
        for p in ("/bombe", "/k.ics"):
            with self.assertRaises(holen.Fehler):
                holen.nachrichten({"adresse": self.a + p})

    def test_kurse(self):
        with mock.patch.object(holen, "KURSE", self.a + "/kurse"):
            self.assertEqual(holen.kurse({}), {"tag": "2026-12-24", "kurse": {"EUR": 1.0, "USD": 1.25, "CHF": .93}})
        with mock.patch.object(holen, "KURSE", self.a + "/rss"), self.assertRaises(holen.Fehler):
            holen.kurse({})

    def test_erreichbar(self):
        nr = self.server.server_port
        frei = socket.socket()
        frei.bind(("127.0.0.1", 0))
        zu = frei.getsockname()[1]
        frei.close()
        a = erreichbar.pruefe_alle([f"127.0.0.1:{nr}", f"127.0.0.1:{zu}", self.a + "/geht", self.a + "/kaputt", self.a + "/umweg.ics", "zwei worte", f"http://127.0.0.1:{zu}/"])
        self.assertEqual([(v["an"], v["text"]) for v in a.values()], [(True, ""), (False, "Anschluss zu"), (True, ""), (False, "Fehler 503"), (True, ""), (False, "Diese Adresse stimmt nicht"), (False, "antwortet nicht")])
        self.assertEqual(erreichbar.zerlege("[::1]:80"), ("::1", 80, ""))
        self.assertEqual(erreichbar.zerlege("nas:22"), ("nas", 22, ""))
        for unsinn in ("", "a b", "nas:0", "nas:99999", "https://", "-x;y", "file:///etc/passwd"):
            self.assertIsNone(erreichbar.zerlege(unsinn), unsinn)

    def test_seltsame_antwort_stoert_die_anderen_nicht(self):
        s = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(s.close)

        def antworte():
            for _ in range(2):
                v, _a = s.accept()
                v.sendall(b"SSH-2.0-x\r\n" if _ == 0 else b"HTTP/1.1 200 OK\r\nX: " + b"x" * 70000 + b"\r\n\r\n")
                v.recv(4096)
                v.close()
        threading.Thread(target=antworte, daemon=True).start()
        seltsam = f"http://127.0.0.1:{s.getsockname()[1]}/"
        a = erreichbar.pruefe_alle([seltsam, self.a + "/geht"])
        self.assertEqual([(v["an"], v["text"]) for v in a.values()], [(False, "antwortet seltsam"), (True, "")])
        self.assertEqual(erreichbar.pruefe(seltsam)["text"], "antwortet seltsam", "Kopfzeile ohne Ende")
        echt = erreichbar.pruefe
        with mock.patch.object(erreichbar, "pruefe", lambda z, f: 1 / 0 if z == "boese" else echt(z, f)):
            self.assertEqual([v["an"] for v in erreichbar.pruefe_alle(["boese", self.a + "/geht"]).values()], [False, True])

    def test_umlaute_in_adressen(self):
        self.assertEqual(erreichbar.als_ascii("https://de.wikipedia.org/wiki/Käse?q=ö&a=%20#x"), "https://de.wikipedia.org/wiki/K%C3%A4se?q=%C3%B6&a=%20")
        self.assertEqual(erreichbar.als_ascii("http://müller.example:8080/"), "http://xn--mller-kva.example:8080/")
        self.assertEqual(erreichbar.als_ascii("http://[::1]:80/"), "http://[::1]:80/")
        self.assertTrue(erreichbar.pruefe(self.a + "/Käse")["an"])
        self.assertEqual(erreichbar.pruefe("http://" + "ü" * 80 + ".de/")["text"], "Diese Adresse stimmt nicht")

    def test_kein_internet_wird_erklaert(self):
        with tempfile.TemporaryDirectory() as o:
            t = Path(o) / "route"
            t.write_text("Iface\tDestination\tGateway\tFlags\nwlan0\t00000000\t0102A8C0\t0003\n")
            self.assertEqual(erreichbar.router(t), "192.168.2.1")
            self.assertEqual(erreichbar.router(Path(o) / "fehlt"), "")
        weg = {"an": False, "ms": 0, "text": "antwortet nicht"}
        with mock.patch.object(erreichbar, "router", lambda: "192.168.2.1"), mock.patch.object(erreichbar, "pruefe", lambda z, f: {**weg, "an": z == "192.168.2.1"}):
            self.assertEqual({k: v for k, v in erreichbar.lage("x:443").items() if k != "text"}, {"da": False, "ms": 0, "router": True})

    def test_onedrive_merkt_sich_den_stand(self):
        seiten = [{"value": [{"id": "1", "name": "a.txt", "file": {}, "lastModifiedDateTime": "2026-12-01T10:00:00Z"}, {"id": "2", "name": "b", "folder": {}}], "@odata.nextLink": "https://g.example/2"},
                  {"value": [{"id": "3", "name": "c.txt", "file": {}, "lastModifiedDateTime": "2026-12-02T10:00:00Z"}], "@odata.deltaLink": "https://g.example/neu"},
                  {"value": [{"id": "1", "deleted": {}}], "@odata.deltaLink": "https://g.example/neu2"}]
        gefragt = []
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": o}), \
                mock.patch.object(holen, "json_von", lambda a, **_: (gefragt.append(a), seiten.pop(0))[1]):
            self.assertEqual([f["name"] for f in holen.onedrive("goa:1", "x")], ["c.txt", "a.txt"])
            self.assertEqual([f["name"] for f in holen.onedrive("goa:1", "x")], ["c.txt"])
            self.assertEqual(os.stat(Path(o, "rastona/onedrive-goa1.json")).st_mode & 0o77, 0)
        self.assertEqual(gefragt[1:], ["https://g.example/2", "https://g.example/neu"])

    def test_dateien_auf_diesem_rechner(self):
        with tempfile.TemporaryDirectory() as o:
            for i, n in enumerate(("kDrive/alt.txt", "kDrive/Schule/neu.txt", "kDrive/.versteckt/x.txt", "kDrive/~$offen.docx", "kDrive/node_modules/y.js", "Cloud/z.txt")):
                p = Path(o, n)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x")
                os.utime(p, (1000 + i, 1000 + i))
            Path(o, ".dropbox").mkdir()
            Path(o, ".dropbox/info.json").write_text(json.dumps({"personal": {"path": o + "/Cloud"}}))
            with mock.patch.object(Path, "home", lambda: Path(o)):
                q = holen.gefundene_ordner()
            self.assertEqual([x["name"] for x in q], ["Dropbox", "kDrive"])
            self.assertEqual([(f["name"], f["quelle"]) for f in holen.dateien({"liste": q})["liste"]], [("z.txt", "Dropbox"), ("neu.txt", "kDrive"), ("alt.txt", "kDrive")])

    def test_dateien_sieben(self):
        with tempfile.TemporaryDirectory() as o:
            for n in ("a.pdf", "b.txt", "c.PDF", "Papierkorb/d.pdf", "e.log.pdf"):
                p = Path(o, n)
                p.parent.mkdir(exist_ok=True)
                p.write_text("x")
            q = [{"id": "x", "art": "ordner", "name": "O", "pfad": o}]
            namen = lambda **a: sorted(f["name"] for f in holen.dateien({"liste": q, **a})["liste"])       # noqa: E731
            self.assertEqual(namen(nur="pdf", ohne="papierkorb, *.log.*"), ["a.pdf", "c.PDF"])
            self.assertEqual(len(namen(nur="", ohne="")), 5)

    def test_mehrere_schlagzeilen(self):
        n = holen.nachrichten({"adresse": self.a + "/rss", "weitere": [self.a + "/atom", self.a + "/k.ics"]})
        self.assertEqual({x["quelle"] for x in n["liste"]} >= {"Blatt"}, True)
        self.assertGreater(len(n["liste"]), 1)
        self.assertTrue(n["warnung"], "Die kaputte Adresse wird genannt, stört die anderen aber nicht")

    def test_als_eigener_vorgang(self):
        import subprocess
        p = subprocess.run([sys.executable, "-I", holen.__file__], input=json.dumps({"was": "nachrichten", "adresse": self.a + "/rss"}), capture_output=True, text=True)
        self.assertEqual(json.loads(p.stdout)["name"], "Blatt", p.stderr)


class Rechnen(unittest.TestCase):
    def test_aufgaben(self):
        from rastona.rechnen import antwort
        for frage, wert in {"3,5 x (2+1)": "10,5", "15% von 80": "12", "1.000*2": "2.000", "0,1+0,2": "0,3", "10:4": "2,5", "√16": "4", "max(1;2,5)": "2,5",
                            "007+1": "8", "−3+3": "0", "1234567,891": "1.234.567,891", "2^10": "1.024", "200+10%": "220", "100−10%": "90", "200*2+10%": "440", "200*10%": "20", "10%+1": "1,1", "2(3+4)": "14", "(1+1)(2+3)": "10",
                            "2π": "6,28318531", "log2(8)": "3", "3√16": "12", "100+15% von 80": "112"}.items():
            self.assertEqual(antwort(frage)["wert"], wert, frage)
        self.assertEqual(antwort("0xff & 15", 8, True)["basis"], "0xf   0b1111")

    def test_nichts_ausfuehren_und_nichts_aufblasen(self):
        from rastona.rechnen import antwort
        for frage in ("__import__('os')", "(1).real", "9**9**9**9", "1/0", "[1]*9", "lambda: 1", "wurzel(-1)", "(" * 200, "1" * 400, "1e99999", "2**"):
            a = antwort(frage)
            self.assertTrue(a["fehler"] and not a["wert"], frage)


@unittest.skipIf(widgets is None, "PyQt6 oder PyGObject fehlt")
class Aufbau(unittest.TestCase):
    def test_anfang_und_kaputte_datei(self):
        self.assertEqual([[w["art"] for w in s] for s in widgets.gueltig({})["spalten"]], widgets.ANFANG)
        d = widgets.gueltig({"spalten": [[{"id": "a", "art": "notiz", "o": {"text": 5, "fremd": 1}}, {"id": "b", "art": "gibtsnicht"}, 7], "x"], "kalender": "x", "eigene": [{"id": "t", "tag": "2026-01-01", "titel": "x"}, {"id": "u"}, 3]})
        self.assertEqual(d["spalten"], [[{"id": "a", "art": "notiz", "o": {**widgets.widget("notiz")["o"], "text": ""}}], [], [], [], []])
        self.assertEqual((d["kalender"], d["eigene"]), ([], [{"id": "t", "tag": "2026-01-01", "titel": "x", "uhr": "", "wieder": ""}]))
        self.assertEqual(widgets.gueltig({"spalten": [[], [], []]})["spalten"], [[]] * 5, "Wer alles wegnimmt, bekommt es nicht zurück")

    def test_jede_art_hat_bild_und_datei(self):
        from rastona.bilder import ZEICHEN
        for a in widgets.ARTEN:
            self.assertIn(a["bild"], ZEICHEN)
            self.assertTrue(a["fuer"], a["art"])
            self.assertIn(a["waechst"], ("bild", "liste", "raum", ""))
            self.assertTrue((WURZEL / f"rastona/qml/W{a['art'].capitalize()}.qml").is_file(), a["art"])

    def test_optionen_passen_zur_vorgabe(self):
        for a in widgets.ARTEN:
            for m in a["mehr"]:
                v = a["vorgabe"][m["id"]]
                with self.subTest(a["art"], option=m["id"]):
                    self.assertIs(type(v), {"schalter": bool, "regler": int, "text": str, "wahl": int if m.get("zahl") else str}[m["art"]])
                    if m["art"] == "regler":
                        self.assertTrue(m["von"] <= v <= m["bis"])
                    if m["art"] == "wahl":
                        self.assertIn(str(v), m["werte"])

    def test_alter_stand_bleibt(self):
        """Ein Aufbau aus Fassung 0.3.3 kannte weder zwei Hälften noch Optionen für Experten."""
        d = widgets.gueltig({"spalten": [[{"id": "d", "art": "dateien", "o": {"quelle": "ordner:/x"}}], [], []], "eigene": [{"id": "1", "tag": "2020-05-01", "titel": "a", "jedesjahr": True}]})
        o = d["spalten"][0][0]["o"]
        self.assertEqual((o["quelle"], o["zwei"], o["anzahl"]), ("ordner:/x", False, 6))
        self.assertEqual(d["allgemein"], widgets.ALLGEMEIN)
        self.assertEqual(len(widgets.eigene_termine(d["eigene"], date(2026, 1, 1), date(2027, 12, 31))), 2)

    def test_mein_rechner_uebernimmt_alte_schalter(self):
        """Bis 0.63 gab es feste Zeilen und Schalter. Was an war, bleibt; die Temperatur kommt dazu."""
        def zeilen(**o):
            w = widgets.gueltig({"spalten": [[{"id": "r", "art": "rechner", "o": o}]]})["spalten"][0][0]["o"]
            return [z["was"] or z["art"] for z in w["zeilen"]], w["prozesse"]
        self.assertEqual(zeilen(verlauf=False, prozesse=0), (["cpu", "grad", "ram", "platte"], 5))
        self.assertEqual(zeilen(verlauf=True, netz=True, temperatur=True, laufwerke="/mnt/a, quatsch", prozesse=3),
                         (["cpu", "grad", "ram", "platte", "/mnt/a", "verlauf", "netz", "prozesse"], 3))
        self.assertEqual(zeilen(zeilen=[{"art": "ram", "was": ""}, {"art": "gibtsnicht"}, {"art": "ram"}, {"art": "cpu"}]), (["ram", "cpu"], 5), "Eigene Reihenfolge bleibt, Fremdes und Doppeltes fällt weg")
        self.assertEqual(zeilen(zeilen=[])[0], [], "Wer alles herausnimmt, bekommt es nicht zurück")

    def test_mein_rechner_kennt_jede_zeile(self):
        text = (WURZEL / "rastona/qml/WRechner.qml").read_text("utf-8")
        for z in widgets.NACH_ART["rechner"]["zeilen"]:
            self.assertIn(f'case "{z["art"]}":', text)

    def test_grenzen_der_flaeche(self):
        a = widgets.gueltig({"allgemein": {"spalten": 99, "breite": 1, "abstand": True, "fremd": 1}})["allgemein"]
        self.assertEqual((a["spalten"], a["breite"], a["abstand"], a["fremd"]), (5, 280, 12, False))

    def test_wiederholungen(self):
        tage = lambda *a: [str(t)[5:] for t in widgets.wiederholt(*a)]       # noqa: E731
        self.assertEqual(tage(date(2026, 1, 1), "woche", date(2026, 3, 1), date(2026, 3, 14)), ["03-05", "03-12"])
        self.assertEqual(tage(date(2026, 1, 31), "monat", date(2026, 1, 1), date(2026, 5, 2)), ["01-31", "03-01", "03-31", "05-01"])
        self.assertEqual(tage(date(2026, 3, 9), "woche", date(2026, 1, 1), date(2026, 3, 20)), ["03-09", "03-16"])
        self.assertEqual(tage(date(2026, 3, 9), "", date(2026, 1, 1), date(2026, 3, 8)), [])

    def test_fremde_befehle_warten_auf_erlaubnis(self):
        with tempfile.TemporaryDirectory() as o:
            datei = Path(o, "aufbau.json")
            datei.write_text(json.dumps({"rastona-widgets": 1, "spalten": [[{"id": "b", "art": "befehl", "o": {"befehl": "id", "an": True}}]]}))
            w = mock.MagicMock(datei=Path(o, "widgets.json"), d={**widgets.gueltig({}), "speicher": [{"id": "s"}]}, alle=lambda: [])
            widgets.Widgets.uebernimm(w, datei)
            self.assertEqual((w.d["spalten"][0][0]["o"]["befehl"], w.d["spalten"][0][0]["o"]["an"]), ("id", False))
            self.assertEqual(w.d["speicher"], [{"id": "s"}], "Verbundene Speicher bleiben")
            self.assertTrue(Path(o, "widgets.vorher.json").is_file())
            datei.write_text("{}")
            self.assertIn("kein gespeicherter Aufbau", widgets.Widgets.uebernimm(w, datei))

    def test_schnellstart_startet_nur_programme(self):
        """Hinter einem Knopf aus einem geladenen Aufbau könnte sonst ein Befehl stecken."""
        w = mock.MagicMock()
        w.k.programme.alle = {"firefox": None}
        for ziel in ("firefox", "tue:befehl:x", "datei:/x", "fehlt"):
            widgets.Widgets.starte(w, "prog", ziel)
        self.assertEqual([c.args for c in w.k.starte.call_args_list], [("firefox",)])
        self.assertEqual(w.k.selbstmeldung.call_count, 3)

    def test_unsinn_an_jeder_stelle(self):
        """Ersetzt nacheinander jeden Wert eines vollen Aufbaus durch falsche Arten; nichts davon darf die Anmeldung verhindern."""
        import copy
        voll = {"spalten": [[widgets.widget(a["art"]) for a in widgets.ARTEN]], "allgemein": dict(widgets.ALLGEMEIN),
                "kalender": [{"id": "k", "art": "ics", "name": "K", "farbe": "#fff", "an": True}], "speicher": [{"id": "s", "art": "ordner", "name": "S", "pfad": "/"}],
                "eigene": [{"id": "e", "tag": "2026-05-01", "uhr": "10:00", "titel": "T", "wieder": "woche"}]}

        def wege(x, weg=()):
            yield weg
            for k in x if isinstance(x, dict) else range(len(x)) if isinstance(x, list) else ():
                yield from wege(x[k], (*weg, k))
        for weg in list(wege(voll))[1:]:
            for unsinn in ([], {}, 7, -1, 10 ** 30, "x", None, True, 1.5, [[]], {"a": []}):
                d = copy.deepcopy(voll)
                o = d
                for k in weg[:-1]:
                    o = o[k]
                o[weg[-1]] = unsinn
                with self.subTest(weg=weg, wert=unsinn):
                    g = widgets.gueltig(d)
                    widgets.eigene_termine(g["eigene"], date(2026, 1, 1), date(2026, 12, 31))
                    json.dumps(g)
                    for w in g["spalten"][0]:
                        widgets.Widgets.auftraege(mock.MagicMock(), w)

    def test_kaputte_datei_bleibt_als_kopie(self):
        with tempfile.TemporaryDirectory() as o:
            datei = Path(o, "widgets.json")
            self.assertEqual([[w["art"] for w in s] for s in widgets.lade_aufbau(datei)["spalten"]], widgets.ANFANG)
            self.assertEqual(list(Path(o).iterdir()), [])
            for inhalt in ("{", "[1]", "[" * 100000, "\udcff"):
                datei.write_text(inhalt, "utf-8", "surrogateescape")
                with mock.patch("sys.stderr"):
                    self.assertEqual([[w["art"] for w in s] for s in widgets.lade_aufbau(datei)["spalten"]], widgets.ANFANG)
                self.assertEqual(Path(o, "widgets.defekt.json").read_bytes(), datei.read_bytes())

    def test_kaputter_zwischenspeicher(self):
        gut = {"titel": "a", "ort": "", "von": "2026-01-01T00:00", "tag": "2026-01-01", "letzter": "2026-01-01", "uhr": "", "ende": ""}
        daten, fremd = widgets.gemerktes({"daten": {"a": 5, "b": {"stand": "x"}, "c": {"stand": 1}}, "termine": {"k": {"stand": 1, "liste": [gut, 3, {"titel": 1}]}, "l": [], "m": {"liste": 4}}})
        self.assertEqual((list(daten), fremd), (["c"], {"k": {"stand": 1, "liste": [gut]}, "m": {"liste": []}}))
        self.assertEqual(widgets.gemerktes({"daten": [], "termine": 3}), ({}, {}))

    def test_aufbau_ueberschreibt_nichts(self):
        with tempfile.TemporaryDirectory() as o:
            w = mock.MagicMock(d={**widgets.gueltig({}), "speicher": [{"id": "s"}]})
            for _ in range(3):
                self.assertIn("Gespeichert", widgets.Widgets.lege_ab(w, Path(o)))
            dateien = sorted(Path(o).iterdir())
            self.assertEqual(len(dateien), 3)
            self.assertNotIn("speicher", json.loads(dateien[0].read_text()))
            self.assertIn("nicht geklappt", widgets.Widgets.lege_ab(w, dateien[0] / "x"))

    def test_claude_meldet(self):
        w = mock.MagicMock(claude_={"projekte": {}, "liste": []})
        w.alle.return_value = [widgets.widget("claude", zeigen="fragen")]
        w.melde_claude = lambda neu: widgets.Widgets.melde_claude(w, neu)
        p = {"nr": 1, "name": "Garten", "zeit": 1, "link": "https://x/1", "frage": "", "offen": "", "fertig": []}
        da = lambda *projekte: widgets.Widgets.claude_da(w, list(projekte))      # noqa: E731
        da(p)
        da({**p, "frage": "Erde?", "fertig": ["Zaun"]})
        w.k.selbstmeldung.assert_called_once()
        titel, text, _, tun = w.k.selbstmeldung.call_args.args
        self.assertEqual((titel, text), ("Frage: Garten", "Erde?"))
        tun()
        w.oeffne.assert_called_once_with("", "https://x/1")
        w.k.selbstmeldung.reset_mock()
        da(*({**p, "nr": n, "frage": "neu"} for n in range(1, 8)))
        w.k.selbstmeldung.assert_called_once()
        w.alle.return_value[0]["o"]["melden"] = False
        da({**p, "frage": "noch neuer"})
        w.k.selbstmeldung.assert_called_once()

    def test_claude_von_hier(self):
        zettel = lambda was, ns, text="", s="a", **k: {"sitzung": s, "projekt": "garten", "verlauf": "/v", "text": text, "werkzeug": "", "was": was, "ns": ns, "kette": [7], **k}      # noqa: E731
        rechne = widgetwerk.neues_von_hier
        l1, neu = rechne([], [zettel("erlaubnis", 1, "Farbe?")])
        self.assertEqual((l1[0]["art"], l1[0]["text"], l1[0]["erlaubnis"], neu), ("frage", "Farbe?", False, []))        # vielleicht ist die Antwort schon da
        l2, neu = rechne(l1, [zettel("wartet", 2)])
        self.assertEqual((l2, neu), (l1, l1))
        self.assertEqual(rechne(l2, [zettel("ende", 3)]), ([], []))
        self.assertEqual(rechne(l2, [zettel("weiter", 3)]), ([], []))
        l3, neu = rechne(l2, [zettel("fertig", 4, "Gegossen."), zettel("frage", 5, "Und jetzt?", "b")])
        self.assertEqual([(m["art"], m["text"], m["verlauf"]) for m in l3], [("frage", "Und jetzt?", ""), ("fertig", "Gegossen.", "")])
        self.assertEqual(len(neu), 2)
        self.assertEqual(rechne(l3, [zettel("ende", 6), zettel("erlaubnis", 3, "alt")]), (l3, []))      # Fertiges bleibt stehen, Verspätetes zählt nicht
        self.assertEqual(rechne([], [zettel("fertig", 1, "x"), zettel("weiter", 2)]), ([], []))
        self.assertTrue(rechne([], [zettel("erlaubnis", 1, werkzeug="Bash")])[0][0]["erlaubnis"])
        self.assertTrue(widgetwerk.beantwortet(l1[0], 5 * 10 ** 9))
        self.assertFalse(widgetwerk.beantwortet(l1[0], 10 ** 9))
        self.assertFalse(widgetwerk.beantwortet(l3[0], 9 * 10 ** 9))
        self.assertEqual(widgetwerk.hier_gemerkt(json.loads(json.dumps(l3))), l3)
        for unsinn in (None, {}, [1], [{**l3[0], "kette": 1}], [{**l3[0], "art": "x"}]):
            self.assertEqual(widgetwerk.hier_gemerkt(unsinn), [])

    def test_claude_nutzung(self):
        jetzt = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        text = ("You are currently using your subscription to power your Claude Code usage\n\nCurrent session: 42% used · resets Dec 30, 9:26pm (UTC)\nCurrent week (all models): 100% used · resets Jan 2, 9am (UTC)\n"
                "Current week (Sonnet only): 0% used\nCurrent week (Fable): 7% used · resets 12:30am (UTC)\nSomething new: 3% used · resets Foo 99, 9pm (UTC)\n50% of your usage came from x")
        z = lambda *a: int(datetime(*a, tzinfo=timezone.utc).timestamp())      # noqa: E731
        self.assertEqual([tuple(n.values()) for n in holen.lies_nutzung(text, jetzt)], [
            ("sitzung", "", 42, z(2026, 12, 30, 21, 26)), ("woche", "", 100, z(2027, 1, 2, 9)), ("modell", "Sonnet", 0, 0), ("modell", "Fable", 7, z(2026, 12, 31, 0, 30)), ("sonst", "Something new", 3, 0)])
        with tempfile.TemporaryDirectory() as o:
            ruf = lambda: holen.claude_nutzung({"pfad": f"{o}:/usr/bin:/bin", "ordner": o})      # noqa: E731
            self.assertEqual(ruf(), {"abo": False, "alt": False, "liste": []})
            p = Path(o, "claude")

            def antwort(**d):
                p.write_text("#!/bin/sh\necho \"$TZ $*\" > ruf\ncat <<'X'\n" + json.dumps(d) + "\nX\n")
                p.chmod(0o755)
            antwort(num_turns=0, result=text)
            a = ruf()
            self.assertEqual((a["abo"], a["alt"], len(a["liste"])), (True, False, 5))
            self.assertRegex(Path(o, "ruf").read_text(), r"^UTC -p /usage .*--no-session-persistence .*disableAllHooks")
            antwort(num_turns=0, result="Estimated cost: $0.0000")
            self.assertEqual(ruf(), {"abo": False, "alt": False, "liste": []})
            antwort(num_turns=1, result="Current session: 42% used")
            self.assertEqual(ruf(), {"abo": False, "alt": True, "liste": []})
            p.write_text("#!/bin/sh\necho kaputt")
            with self.assertRaises(holen.Fehler):
                ruf()

    def test_claude_nutzung_takt(self):
        w = mock.MagicMock(nutzung={"abo": False, "alt": False, "liste": [], "zeit": 0, "fehler": ""}, nutzung_versucht=0)
        w.sichtbare.return_value = [widgets.widget("claude")]
        hole = lambda *a: widgets.Widgets.hole_nutzung(w, *a)      # noqa: E731
        with mock.patch("time.time", return_value=10000) as uhr, mock.patch.object(widgets.grundlage, "lager"):
            hole()
            hole()
            w.auftrag.assert_called_once()
            da = w.auftrag.call_args.args[2]
            voll = {"abo": True, "alt": False, "liste": [{"art": "sitzung", "name": "", "anteil": 5, "neu": 10100}]}
            da(voll)
            self.assertEqual(w.nutzung, {**voll, "zeit": 10000, "fehler": ""})
            uhr.return_value = 10090
            hole()
            da({"abo": True, "alt": False, "liste": []})        # der Dienst schweigt: alter Stand samt alter Zeit
            da({"fehler": "x"})
            self.assertEqual(w.nutzung, {**voll, "zeit": 10000, "fehler": "x"})
            w.auftrag.assert_called_once()
            uhr.return_value = 10101        # zurückgesetzt, also gleich noch einmal fragen
            hole()
            self.assertEqual(w.auftrag.call_count, 2)
            da({"abo": False, "alt": True, "liste": []})
            uhr.return_value = 99999
            hole()
            w.nutzung["alt"] = False
            w.sichtbare.return_value = [widgets.widget("claude", nutzung=False)]
            hole()
            self.assertEqual(w.auftrag.call_count, 2)

    def test_claude_im_browser(self):
        lies = lambda programm, titel, text: widgetwerk.meldung_von_claude({"id": 3, "programm": programm, "titel": titel, "text": text}, 100.5)      # noqa: E731
        m = lies("Google Chrome", "Urlaub", "claude.ai\n\nHier ist der Reiseplan.")
        self.assertEqual((m["projekt"], m["text"], m["art"], m["link"]), ("Urlaub", "Hier ist der Reiseplan.", "fertig", "https://claude.ai"))
        self.assertEqual(lies("Firefox", "Urlaub", "via claude.ai\nWohin?")["art"], "frage")
        self.assertEqual(lies("Claude", "Claude", "Claude needs your input")["art"], "frage")
        self.assertEqual(lies("KDE Connect", "Claude: Fertig", "Der Bericht steht.")["art"], "fertig")
        for fremd in (("Rastona", "Fertig: x", "claude.ai"), ("Thunderbird", "Claude Monet", "Ausstellung über claude.ai"), ("Firefox", "Claude", "example.org\nHallo"), ("Signal", "Claude", "Kommst du?")):
            self.assertIsNone(lies(*fremd))
        self.assertEqual(widgetwerk.hier_gemerkt([m]), [m])

    def test_claude_im_titel(self):
        for titel, ist in (("✳ Claude Code", True), ("⠐ Beete planen", True), ("garten – Visual Studio Code", True), ("root@server", False), ("", False)):
            self.assertEqual(widgetwerk.claude_im_titel(titel, "garten"), ist)
        self.assertFalse(widgetwerk.claude_im_titel("Bilder", ""))

    def test_claude_adresse_bleibt_hier(self):
        with tempfile.TemporaryDirectory() as o:
            w = mock.MagicMock(d=widgets.gueltig({"allgemein": {"claude": "https://geheim.example"}}), datei=Path(o, "widgets.json"))
            widgets.Widgets.lege_ab(w, Path(o))
            datei, = Path(o).iterdir()
            self.assertNotIn("geheim", datei.read_text())
            widgets.Widgets.uebernimm(w, datei)
            self.assertEqual(w.d["allgemein"]["claude"], "https://geheim.example")

    def test_rand_zu(self):
        """Ein Aufruf versteckt alles am Rand, der nächste holt es unverändert zurück; der Rest bleibt, wo er ist."""
        W = widgets.Widgets

        class W2:
            verborgen, zeigeRand, randUm, sichtbare, alle = W.verborgen, W.zeigeRand, W.randUm, W.sichtbare, W.alle
            amRand, randZu = property(lambda s: W.amRand.fget(s)), property(lambda s: W.randZu.fget(s))
            offen, geaendert, frische_auf, stelle_uhr = False, mock.Mock(), mock.Mock(), mock.Mock()
        w = W2()
        w.d = widgets.gueltig({"spalten": [[{"id": "a", "art": "notiz", "o": {"immer": True, "ebene": "platz", "ecke": "ro"}}, {"id": "b", "art": "notiz", "o": {"immer": True, "ebene": "vorn", "ecke": "ro"}}]]})
        vorher = json.dumps(w.d, sort_keys=True)
        self.assertTrue(w.randUm())
        self.assertEqual([x["id"] for x in w.sichtbare()], ["b"])
        self.assertTrue(widgets.gueltig(w.d)["allgemein"]["randzu"], "übersteht die Abmeldung")
        self.assertTrue(w.randUm())
        self.assertEqual(json.dumps(w.d, sort_keys=True), vorher)
        w.d["spalten"][0].pop(0)
        self.assertFalse(w.randUm(), "Am Rand liegt nichts")
        self.assertFalse(w.randZu)

    def test_andocken(self):
        w = mock.MagicMock(masse={"a": (344, 300)})
        d = widgets.gueltig({"spalten": [[{"id": "a", "art": "kalender"}, {"id": "b", "art": "notiz"}]]})["spalten"][0]
        w.alle.return_value = d
        w.finde.side_effect = lambda k: (0, 0, next((x for x in d if x["id"] == k), None))
        docke = lambda *a: widgets.Widgets.docke(w, *a)     # noqa: E731
        docke("a", "rechts"), docke("b", "rechts")
        self.assertEqual([(x["o"]["ebene"], x["o"]["ecke"], x["o"]["dy"]) for x in d], [("platz", "ro", 8), ("platz", "ro", 316)], "untereinander")
        docke("b", "oben"), docke("a", "oben")
        self.assertEqual([(x["o"]["oben"], x["o"]["ecke"], x["o"]["dx"], x["o"]["dy"]) for x in d], [(True, "lo", 8 + 344 + 8, 8), (True, "lo", 8, 8)], "nebeneinander")
        docke("a", "rechts")
        self.assertEqual((d[0]["o"]["oben"], d[0]["o"]["ecke"], d[0]["o"]["dy"]), (False, "ro", 8), "Was oben liegt, zählt am rechten Rand nicht mit")
        w.schirmname.side_effect = lambda o: o["schirm"] or "A"
        d[1]["o"]["schirm"] = "B"
        docke("b", "rechts")
        self.assertEqual((d[1]["o"]["schirm"], d[1]["o"]["dy"]), ("B", 8), "bleibt auf seinem Bildschirm, auch wenn auf dem anderen schon etwas angedockt ist")
        w.docke.side_effect = docke
        widgets.Widgets.dockeBei(w, "b", "oben", "A", {"ecke": "ro", "dx": 90.0, "dy": 8, "text": "fremd"})
        self.assertEqual([d[1]["o"][k] for k in ("schirm", "oben", "ecke", "dx", "text")], ["A", True, "ro", 90, ""])
        docke("b", "tisch")
        self.assertEqual((d[1]["o"]["ebene"], d[1]["o"]["ecke"]), ("tisch", ""), "sucht sich vom Rand weg einen eigenen Platz")
        docke("a", "")
        self.assertFalse(d[0]["o"]["immer"])
        docke("fehlt", "links")
        widgets.Widgets.lege(w, "b", {"ecke": "lu", "dx": 40.0, "dy": 10 ** 9, "ebene": "quatsch", "text": "fremd"})
        o = d[1]["o"]
        self.assertEqual((o["immer"], o["ecke"], o["dx"], o["ebene"], o["text"]), (True, "lu", 40, "tisch", ""))
        self.assertLess(o["dy"], 10 ** 6)

    def test_loeschen_und_zurueckholen(self):
        w = mock.MagicMock(entfernt=None, offen=False)
        w.d = widgets.gueltig({"spalten": [[{"id": "a", "art": "kalender"}, {"id": "b", "art": "notiz", "o": {"text": "wichtig", "immer": True}}]]})
        w.finde.side_effect = lambda k: widgets.Widgets.finde(w, k)
        w.setze_ein.side_effect = lambda *a: widgets.Widgets.setze_ein(w, *a)
        ids = lambda: [x["id"] for x in w.d["spalten"][0]]       # noqa: E731
        widgets.Widgets.weg(w, "b")
        self.assertEqual(ids(), ["a"])
        titel, text, knopf, tun = w.k.selbstmeldung.call_args.args
        self.assertIn("Notiz", text)
        widgets.Widgets.weg(w, "a")
        tun(), tun()
        self.assertEqual((ids(), w.d["spalten"][0][0]["o"]["text"]), (["b"], "wichtig"), "Der Knopf holt genau dieses zurück, und nur einmal")
        widgets.Widgets.zurueckholen(w)
        self.assertEqual(ids(), ["a", "b"])
        w.k.selbstmeldung.reset_mock()
        w.offen = True
        widgets.Widgets.weg(w, "a")
        w.k.selbstmeldung.assert_not_called()

    def test_eigene_termine(self):
        t = widgets.eigene_termine([{"id": "1", "tag": "2016-02-29", "titel": "Geburtstag", "jedesjahr": True}, {"id": "2", "tag": "2026-05-01", "uhr": "10:00", "titel": "Los"}, {"id": "3", "tag": "??"}],
                                   date(2026, 1, 1), date(2028, 12, 31))
        self.assertEqual([x["von"] for x in t], ["2026-03-01T00:00", "2027-03-01T00:00", "2028-02-29T00:00", "2026-05-01T10:00"])

    def test_staedte_gibt_es(self):
        for _, z in widgets.STAEDTE:
            ZoneInfo(z)


class Werk(unittest.TestCase):
    """Was einzelne Widgets rechnen, auch wenn sie niemand sieht."""
    def o(self, art, **werte):
        return {**widgets.widget(art)["o"], **werte}

    def test_dateibild(self):
        """Dieselben Blätter wie in „Dateien“, nicht die Symbole des Systems: Manche davon malt Qt mit schwarzem Kasten."""
        for name, bild in (("rastona_0.72.0_all.deb", "blatt:archiv/DEB"), ("Fotos.tar.gz", "blatt:archiv/GZ"), ("Brief.odt", "blatt:dokument/ODT"), ("ohne", "blatt:sonst/")):
            self.assertEqual(widgets.Widgets.dateibild(None, name), bild)

    def test_reine_liste(self):
        f = {"text": "", "zahl": 1, "an": False, "tage": []}
        self.assertEqual(widgetwerk.reine_liste([{"text": "a", "zahl": 3.0, "an": 1, "tage": ["x", 5]}, {"text": ""}, 7, {"zahl": 2}, {"text": "b", "zahl": 2 ** 99}], f),
                         [{"text": "a", "zahl": 3, "an": False, "tage": ["x"]}, {"text": "b", "zahl": widgetwerk.GROSS, "an": False, "tage": []}])
        self.assertEqual(widgetwerk.reine_liste("x", f), [])
        self.assertEqual(len(widgetwerk.reine_liste([{"text": "a"}] * 9999, f)), widgetwerk.VIELE)

    def test_neues_von_claude(self):
        def p(nr=1, frage="", offen="", fertig=(), zeit=10):
            return {"nr": nr, "name": f"P{nr}", "zeit": zeit, "link": f"https://x/{nr}", "frage": frage, "offen": offen, "fertig": list(fertig)}
        neues, leer = widgetwerk.neues_von_claude, {"projekte": {}, "liste": []}
        kurz = lambda liste: [(m["nr"], m["art"], m["text"]) for m in liste]        # noqa: E731
        a, neu = neues(leer, [p(1, "Erde?", "Rosen?", ["b", "a"]), p(2, zeit=20)])
        self.assertEqual((kurz(a["liste"]), neu), ([("1", "frage", "Erde?"), ("1", "fertig", "b")], []), "Am Anfang nur der jetzige Stand, ohne Meldung")
        b, neu = neues(a, [p(1, "Erde?", "Rosen?", ["b", "a"], 30), p(2)])
        self.assertEqual((b["liste"], neu), (a["liste"], []))
        c, neu = neues(b, [p(1, "Erde?", "Rosen?", ["d", "c", "b, umformuliert", "a"], 40), p(2, "Farbe?", zeit=50)])
        self.assertEqual(kurz(neu), [("1", "fertig", "d"), ("1", "fertig", "c"), ("1", "fertig", "b, umformuliert"), ("2", "frage", "Farbe?")])
        self.assertEqual(kurz(c["liste"])[:2], [("2", "frage", "Farbe?"), ("1", "frage", "Erde?")])
        c["liste"] = [m for m in c["liste"] if m["nr"] != "2"]
        d, neu = neues(c, [p(1, "", "Rosen?", ["d", "c"], 60), p(2, "Farbe?", zeit=70)])
        self.assertEqual((neu, kurz(d["liste"])[0]), ([], ("1", "frage", "Rosen?")), "Beantwortetes geht, Weggeklicktes bleibt weg")
        e, neu = neues(d, [p(1, fertig=[]), p(2, "Farbe?")])
        self.assertEqual((neu, [m for m in e["liste"] if m["art"] == "frage"]), ([], []))
        self.assertEqual(neues(e, [p(1, fertig=["d", "c"])])[1], [], "Fehlt die Liste kurz, ist danach nicht alles neu")
        self.assertEqual(neues(e, [])[0], leer, "Das Projekt gibt es nicht mehr")
        self.assertEqual(widgetwerk.claude_gemerkt(json.loads(json.dumps(e))), e)
        for unsinn in (None, 3, {}, {"projekte": [], "liste": []}, {"projekte": {"1": 3}, "liste": []}, {"projekte": {}, "liste": [{"id": 1}]}):
            self.assertEqual(widgetwerk.claude_gemerkt(unsinn), leer)

    def test_muellabfuhr(self):
        w = {"art": "muell", "o": self.o("muell", liste=[{"text": "Papier", "tag": "2026-01-07", "wochen": 2, "farbe": ""}, {"text": "Bio", "tag": "2026-01-14", "wochen": 1, "farbe": ""}])}
        self.assertEqual(widgetwerk.tonnen_am(w["o"]["liste"], date(2026, 1, 21)), ["Papier", "Bio"])
        self.assertEqual(widgetwerk.tonnen_am(w["o"]["liste"], date(2026, 1, 1)), [])
        self.assertEqual(widgetwerk.erinnerungen(w, datetime(2026, 1, 20, 12)), [], "erst am Abend")
        self.assertIn("Papier und Bio", widgetwerk.erinnerungen(w, datetime(2026, 1, 20, 18))[0][1])
        self.assertEqual(widgetwerk.erinnerungen(w, datetime(2026, 1, 20, 19)), [], "nur einmal")

    def test_geburtstage(self):
        liste = [{"text": "Mia", "tag": "02-29", "jahr": 2016}, {"text": "Opa", "tag": "03-04", "jahr": 0}, {"text": "?", "tag": "99-99", "jahr": 1}]
        self.assertEqual(widgetwerk.geburtstage_am(liste, date(2026, 3, 1)), [("Mia", 10)])
        self.assertEqual(widgetwerk.geburtstage_am(liste, date(2028, 2, 29)), [("Mia", 12)])
        a = widgetwerk.erinnerungen({"art": "geburtstage", "o": self.o("geburtstage", liste=liste)}, datetime(2026, 3, 1, 9))
        self.assertEqual([t for t, _ in a], ["Mia hat heute Geburtstag", "Bald hat Opa Geburtstag"])

    def test_lernzeit(self):
        o, t = self.o("konzentration", arbeit=25, pause=5, lang=15, runden=2), 1_800_000_000
        widgetwerk.lernzeit(o, "los", t)
        self.assertEqual(o["ende"], t + 1500)
        widgetwerk.lernzeit(o, "pause", t + 100)
        self.assertEqual((o["rest"], o["ende"]), (1400, 0))
        widgetwerk.lernzeit(o, "los", t + 500)
        self.assertEqual(o["ende"], t + 1900)
        widgetwerk.lernzeit(o, "um", t + 1900)
        self.assertEqual((o["phase"], o["geschafft"], o["ende"]), ("pause", 1, t + 2200))
        widgetwerk.lernzeit(o, "weiter", t + 1950)
        widgetwerk.lernzeit(o, "um", t + 3450)
        self.assertEqual((o["phase"], o["geschafft"]), ("lang", 2), "nach der letzten Runde eine lange Pause")
        widgetwerk.lernzeit(o, "stopp", t + 3500)
        self.assertEqual((o["phase"], o["ende"], o["geschafft"]), ("arbeit", 0, 2))

    def test_stempeluhr(self):
        abend = datetime(2026, 5, 4, 23, 0)
        o = self.o("arbeitszeit", projekte=True, was="=1+1", seit=int(abend.timestamp()))
        widgetwerk.verbuche(o, int((abend + timedelta(hours=2, minutes=30)).timestamp()))
        self.assertEqual([(t["tag"], t["sekunden"]) for t in o["tage"]], [("2026-05-04", 3600), ("2026-05-05", 5400)])
        self.assertIn("2026-05-05;1,50;'=1+1", widgetwerk.zeiten_tabelle(o))
        widgetwerk.buche(o, "2026-05-04", -9000)
        self.assertEqual(len(o["tage"]), 1, "weniger als nichts gibt es nicht")


def js(datei):
    """Eine der Rechenvorschriften aus qml/ ohne Oberfläche"""
    from PyQt6.QtCore import QCoreApplication
    from PyQt6.QtQml import QJSEngine
    app = QCoreApplication.instance() or QCoreApplication([])
    e = QJSEngine()
    e.app = app
    e.evaluate("var Qt = { rect: (x, y, width, height) => ({ x: x, y: y, width: width, height: height }) };")

    def rufe(ausdruck):
        w = e.evaluate(f"JSON.stringify({ausdruck})")
        if w.isError():
            raise AssertionError(w.toString())
        return json.loads(w.toString()) if not w.isUndefined() else None
    a = e.evaluate((WURZEL / "rastona/qml" / datei).read_text("utf-8").replace(".pragma library", ""))
    assert not a.isError(), a.toString()
    return rufe


@unittest.skipUnless(widgets, "PyQt6 fehlt")
class Vorschriften(unittest.TestCase):
    def test_umrechnen(self):
        r = js("Masse.js")
        k = '{"EUR": 1, "USD": 1.25, "CHF": 0.5}'
        for ausdruck, soll in (('rechne("laenge", 1, "km", "mi")', "0,62"), ('rechne("grad", 100, "c", "f")', "212"), ('rechne("grad", 0, "k", "c")', "−273,15"), ('rechne("tempo", 100, "kmh", "ms")', "27,78"),
                               (f'rechne("geld", 10, "USD", "CHF", {k})', "4"), ("1234567.5", "1.234.567,5"), ("0.0000123", "0,0000123"), ("NaN", ""), ("-0.001", "−0,001")):
            self.assertEqual(r(f"schreibe({ausdruck}, 2)"), soll, ausdruck)
        for text, soll in (("1.234,5", 1234.5), ("1234.5", 1234.5), ("1.234", 1234), ("2,5", 2.5), ("-3", -3), (".5", .5), ("a", None), ("", None), ("1,2,3", None)):
            self.assertEqual(r(f"lies({json.dumps(text)})"), soll, text)
        for art in ("laenge", "gewicht", "kochen", "grad", "tempo", "flaeche", "zeit", "daten", "druck"):
            e = [x["kennung"] for x in r(f'einheiten("{art}")')]
            self.assertEqual(len(set(e)), len(e), art)
            for x in e:
                self.assertEqual(r(f'schreibe(rechne("{art}", rechne("{art}", 5, "{x}", "{e[0]}"), "{e[0]}", "{x}"), 4)'), "5", (art, x))
        self.assertEqual([x["kennung"] for x in r(f'einheiten("geld", {k})')], ["EUR", "USD", "CHF"])

    def test_regale(self):
        r = js("Laden.js")
        for text, soll in (("Äpfel", "Obst und Gemüse"), ("2 Liter Milch", "Kühlregal"), ("Vollmilchschokolade", "Süßes und Knabbern"), ("Klopapier", "Drogerie und Haushalt"), ("Luftballons", "Sonst noch"), ("Eis", "Tiefkühl"),
                           ("Reis", "Vorräte"), ("Tomatensauce", "Obst und Gemüse"), ("Vollkornbrot", "Brot und Gebäck")):
            self.assertEqual(r(f"regal({json.dumps(text)})"), soll, text)

    S = """[{name:"A",echtx:0,echty:0,width:1920,height:1080,frei:{x:0,y:0,width:1920,height:1030}},{name:"B",echtx:1920,echty:0,width:1280,height:1024,frei:{x:1920,y:0,width:1280,height:1024}}]"""

    def test_platz_und_ecke(self):
        r = js("Lage.js")
        ort = r(f'platz({{schirm:"B",ecke:"ru",dx:20,dy:30}}, 300, 200, {self.S}, 0)')
        self.assertEqual(ort, {"x": 2880, "y": 794, "width": 300, "height": 200})
        self.assertEqual(r(f"ecke({json.dumps(ort)}, {self.S}, 0)"), {"schirm": "B", "ecke": "ru", "dx": 20, "dy": 30}, "hin und zurück")
        weg = r(f'platz({{schirm:"C",ecke:"lo",dx:9000,dy:9000}}, 300, 200, {self.S}, 0)')
        self.assertEqual((weg["x"], weg["y"]), (1620, 830), "Ein abgezogener Bildschirm nimmt kein Widget mit")

    def test_einrasten(self):
        r = js("Lage.js")
        l = 'linien([{x:500,y:100,width:200,height:100}], {x:0,y:0,width:1920,height:1030}, 12)'
        self.assertEqual(r(f'raste({{x:8,y:300,width:100,height:50}}, "lrou", {l})')["x"], 14)
        self.assertEqual(r(f'raste({{x:705,y:95,width:100,height:50}}, "lrou", {l})'), {"x": 712, "y": 100, "width": 100, "height": 50}, "neben das andere, oben bündig")
        self.assertEqual(r(f'raste({{x:300,y:300,width:395,height:50}}, "r", {l})'), {"x": 300, "y": 300, "width": 400, "height": 50}, "beim Ziehen an der Kante bleibt die andere stehen")
        self.assertEqual(r('zieh({x:0,y:0,width:300,height:200}, "l", 1000, 0, 140, 60)'), {"x": 160, "y": 0, "width": 140, "height": 200})

    def test_andocken_beim_beruehren_des_randes(self):
        r = js("Lage.js")
        rand = lambda x, maus, i=0: r(f'randVon({{x:{x},y:300,width:300,height:200}}, {{x:{maus},y:310}}, {self.S}[{i}], {self.S})')     # noqa: E731
        self.assertEqual((rand(3, 100), rand(-40, 60), rand(20, 100)), ("links", "links", ""))
        self.assertEqual((rand(1700, 1800), rand(1500, 1918)), ("", "rechts"), "Zum zweiten Bildschirm hinüber zählt nur die Maus")
        self.assertEqual((rand(2900, 3000, 1), rand(1900, 2100, 1)), ("rechts", ""))

    def test_andocken_oben_und_zwischen_bildschirmen(self):
        r = js("Lage.js")
        rand = lambda x, y, mx, my, i=0, S=self.S: r(f'randVon({{x:{x},y:{y},width:300,height:200}}, {{x:{mx},y:{my}}}, {S}[{i}], {S})')     # noqa: E731
        self.assertEqual((rand(500, 3, 600, 60), rand(500, -50, 600, 9), rand(500, 14, 600, 60), rand(500, 300, 600, 1)), ("oben", "oben", "", "oben"))
        self.assertEqual((rand(1616, 300, 1700, 310), rand(1925, 300, 2000, 310, 1), rand(1880, 300, 2000, 310, 1)), ("rechts", "links", ""), "Genau an der Grenze dockt es an, beim Hinüberziehen nicht")
        self.assertEqual(rand(2000, 0, 2100, 20, 1), "oben")
        S = '[{name:"O",echtx:0,echty:0,width:1920,height:1080,frei:{x:0,y:0,width:1920,height:1080}},{name:"U",echtx:0,echty:1080,width:1920,height:1080,frei:{x:0,y:1120,width:1920,height:1040}}]'
        self.assertEqual((rand(500, 1118, 600, 1200, 1, S), rand(500, 1060, 600, 1200, 1, S)), ("oben", ""), "Eine Leiste oben zählt als Rand")
        self.assertEqual(r(f'randVon(null, {{x:600,y:300}}, {self.S}[0], {self.S})'), "")

    def test_reihe_am_oberen_rand(self):
        r = js("Lage.js")
        f = "f:{x:100,y:0,width:1000,height:700}"
        a = r(f'reihe([{{id:"b",wo:200,r:{{x:300,y:8,width:344,height:100}},{f}}},{{id:"a",wo:8,r:{{x:108,y:8,width:344,height:250}},{f}}}], 8)')
        self.assertEqual(a, {"a": {"x": 108, "b": 344}, "b": {"x": 460, "b": 344}})
        eng = r(f'reihe([1,2,3,4].map(i => ({{id:"w"+i,wo:i,r:{{x:108,y:8,width:344,height:100}},{f}}})), 8)')
        self.assertLessEqual(eng["w4"]["x"] + eng["w4"]["b"], 1100, "Reicht die Breite nicht, werden alle schmaler")

    def test_von_allein_ohne_ueberdecken(self):
        r = js("Lage.js")
        aus = list(r('vonAllein([["a",300,400],["b",420,400],["c",300,400],["d",300,900]], [{x:1600,y:0,width:300,height:300}], {x:0,y:0,width:1920,height:1030}, 12)').values())
        alle = [*aus, {"x": 1600, "y": 0, "width": 300, "height": 300}]
        for i, a in enumerate(alle):
            for b in alle[:i]:
                self.assertFalse(a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"], (a, b))

    def test_stapel_am_rand(self):
        r = js("Lage.js")
        f = "f:{x:0,y:0,width:1366,height:696}"
        a = r(f'stapel([{{id:"kal",wo:8,r:{{x:1014,y:8,width:344,height:460}},{f}}},{{id:"ter",wo:600,r:{{x:1014,y:0,width:344,height:482}},{f}}},{{id:"klein",wo:700,r:{{x:1014,y:600,width:300,height:90}},{f}}},{{id:"links",wo:50,r:{{x:8,y:50,width:344,height:100}},{f}}}], 8)')
        self.assertEqual(a["links"], {"y": 50, "h": 100})
        self.assertEqual(a["klein"]["h"], 90, "Wer wenig braucht, gibt nichts ab")
        reihe = [a["kal"], a["ter"], a["klein"]]
        self.assertEqual(reihe[0]["y"], 8)
        for o, u in zip(reihe, reihe[1:]):
            self.assertGreaterEqual(u["y"], o["y"] + o["h"] + 8)
        self.assertLessEqual(reihe[2]["y"] + reihe[2]["h"], 696)
        self.assertEqual(r(f'stapel([{{id:"a",wo:300,r:{{x:0,y:300,width:344,height:200}},{f}}}], 8)'), {"a": {"y": 300, "h": 200}})

    def test_neben_angedockten(self):
        f = js("Lage.js")(f'neben({self.S}, [{{x:0,y:0,seite:"rechts",dicke:352}},{{x:0,y:0,seite:"rechts",dicke:300}},{{x:1920,y:0,seite:"links",dicke:200}}]).map(s => s.frei)')
        self.assertEqual([(x["x"], x["width"]) for x in f], [(0, 1568), (2120, 1080)])
        f = js("Lage.js")(f'neben({self.S}, [{{x:1920,y:0,seite:"oben",dicke:150}}]).map(s => s.frei)')
        self.assertEqual([(x["y"], x["height"]) for x in f], [(0, 1030), (150, 874)])


class Haushalt(unittest.TestCase):
    def test_kassenmonat(self):
        m = lambda t, b: tuple(str(x) for x in widgetwerk.kassenmonat(date(*t), b))      # noqa: E731
        self.assertEqual(m((2027, 1, 1), 1), ("2027-01-01", "2027-01-31"))
        self.assertEqual(m((2027, 1, 14), 15), ("2026-12-15", "2027-01-14"))
        self.assertEqual(m((2027, 2, 28), 28), ("2027-02-28", "2027-03-27"))

    def test_tabelle_rechnet_nicht_selbst(self):
        """Ein Text mit „=“ am Anfang wäre in LibreOffice eine Formel."""
        t = widgetwerk.ausgaben_tabelle({"posten": [{"tag": "2027-01-02", "cent": 1250, "topf": "Essen", "text": "=1+1"}, {"tag": "2027-01-01", "cent": 5, "topf": "", "text": "Brot; frisch"}]})
        self.assertEqual(t.splitlines()[1:], ['2027-01-01;0,05;;"Brot; frisch"', "2027-01-02;12,50;Essen;'=1+1"])

    @unittest.skipUnless(widgets, "PyQt6 fehlt")
    def test_erinnerungen(self):
        jetzt = datetime(2027, 1, 1, 18, 30)
        sag = lambda art, liste, **o: widgetwerk.erinnerungen({"art": art, "o": {**widgets.widget(art)["o"], "liste": liste, "erinnern": True, **o}}, jetzt)      # noqa: E731
        self.assertEqual(sag("aufgaben", [{"text": "Steuer", "fertig": False, "bis": "2026-12-31"}, {"text": "Später", "fertig": False, "bis": "2027-01-02"}, {"text": "Ohne", "fertig": False, "bis": ""}], stunde=8), [("Heute zu erledigen", "Steuer")])
        self.assertEqual(sag("hausaufgaben", [{"text": "Seite 12", "fach": "Mathe", "bis": "2027-01-02", "fertig": False}, {"text": "fertig", "fach": "", "bis": "2027-01-02", "fertig": True}], stunde=16, vorher=1), [("Hausaufgaben", "Mathe: Seite 12")])
        self.assertEqual(sag("hausaufgaben", [{"text": "x", "fach": "", "bis": "2027-01-02", "fertig": False}], stunde=19, vorher=1), [])
        self.assertEqual(sag("dran", [{"text": "Bad", "wer": "Ben", "tage": 7, "zuletzt": "2026-12-25"}, {"text": "Küche", "wer": "Anna", "tage": 7, "zuletzt": "2026-12-26"}], stunde=8), [("Heute ist dran", "Ben: Bad")])

    @unittest.skipUnless(widgets, "PyQt6 fehlt")
    def test_mein_tag_erinnert_einmal(self):
        w = {"art": "tagesplan", "o": {**widgets.widget("tagesplan")["o"], "erinnern": True, "liste": [{"text": "Tabletten", "uhr": "18:00", "tage": "", "erledigt": [], "gesagt": ""}]}}
        self.assertEqual(widgetwerk.erinnerungen(w, datetime(2027, 1, 1, 17, 59)), [])
        self.assertEqual(len(widgetwerk.erinnerungen(w, datetime(2027, 1, 1, 18, 1))), 1)
        self.assertEqual(widgetwerk.erinnerungen(w, datetime(2027, 1, 1, 18, 2)), [])

    def test_geld_und_daten_lesen(self):
        """Was jemand eintippt, etwa „12,50 Brot“ oder „Steuer 31.7.“"""
        r = js("Worte.js")
        for t, soll in PROBEN:
            self.assertEqual(r(t), json.loads(soll), t)


PROBEN = [('cent("12,50 €")', "1250"), ('cent("1.234,5")', "123450"), ('cent("1,234.50")', "123450"), ('cent("7")', "700"), ('cent("1.234")', "123400"), ('cent("12,3,4")', "null"), ('cent("Brot")', "null"),
          ("betrag(1250)", '"12,50"'), ("betrag(-123400)", '"−1.234"'), ("betrag(123456789)", '"1.234.567,89"'), ("betrag(5)", '"0,05"'),
          ('bis("2027-01-01", "2027-01-01")', '"heute"'), ('bis("2026-12-29", "2027-01-01")', '"seit 3 Tagen"'), ('plus("2026-12-31", 1)', '"2027-01-01"')]


@unittest.skipUnless(widgets, "PyQt6 fehlt")
class Zusammenstellungen(unittest.TestCase):
    def lager(self, *arten):
        class Probe(widgets.widgetlager.Lager):
            offen, entfernt, geaendert, erzeuge = True, None, lambda _s: None, staticmethod(widgets.Widgets.erzeuge)
            alle, finde, setze_ein = widgets.Widgets.alle, widgets.Widgets.finde, widgets.Widgets.setze_ein
            lies_quellen = stelle_uhr = lambda _s: None
            sichtbare, frische_auf, gezeigtesNeu = lambda _s: [], lambda _s, _w: None, mock.Mock()
        p = Probe()
        p.d = widgets.gueltig({"spalten": [[{"id": a, "art": a} for a in arten]]})
        return p

    def da(self, p):
        return [w["id"] for s in p.d["spalten"] for w in s]

    def test_wechseln_behaelt_inhalt_und_platz(self):
        p = self.lager("notiz", "timer")
        p.finde("notiz")[2]["o"].update(text="wichtig", immer=True, ebene="platz")
        p.neuerSatz("Schule", "zeitung", "hausaufgaben,notiz")
        schule = p.d["satz"]
        self.assertEqual([s["name"] for s in p.d["saetze"]], ["Zuhause", "Schule"])
        self.assertEqual([w["art"] for w in p.alle()], ["hausaufgaben", "notiz"], "die Notiz wird mitbenutzt, nicht neu angelegt")
        p.finde("notiz")[2]["o"].update(text="neu", immer=False)
        p.waehleSatz(p.d["saetze"][0]["id"])
        self.assertEqual(self.da(p), ["notiz", "timer"])
        o = p.finde("notiz")[2]["o"]
        self.assertEqual((o["text"], o["immer"], o["ebene"]), ("neu", True, "platz"), "Text gilt überall, der Platz je Zusammenstellung")
        self.assertEqual(len(p.alle_da()), 3, "was gerade fehlt, erinnert trotzdem weiter")
        wieder = widgets.gueltig(json.loads(json.dumps(p.d)))
        self.assertEqual((wieder["saetze"], wieder["lager"], wieder["satz"]), (p.d["saetze"], p.d["lager"], p.d["satz"]))
        p.satzWeg(schule)
        self.assertEqual((p.d["saetze"], p.d["lager"], [k["art"] for k in p.d["korb"]]), ([], [], ["hausaufgaben"]))
        p.ausDemKorb(p.d["korb"][0]["id"])
        self.assertEqual((len(p.alle()), p.d["korb"]), (3, []))

    def test_papierkorb_vergisst_nach_einem_monat(self):
        tag = 86400
        korb = [{"id": "a", "am": 0}, {"id": "b", "am": 5 * tag}, {"id": "z", "am": 99 * tag}]
        self.assertEqual([k["id"] for k in widgets.widgetlager.frischer_korb(korb, 31 * tag)], ["b"])

    def test_kaputte_datei(self):
        d = widgets.gueltig({"spalten": [[{"id": "a", "art": "notiz"}]], "lager": [{"id": "b", "art": "timer"}, 7, {"id": "c", "art": "gibtsnicht"}],
                             "saetze": [{"id": "1", "name": "Eins", "plan": [[{"id": "a", "ebene": "mond", "dx": -4}, {"id": "weg"}, {"id": "a"}], "x"]}, {"name": 3}, None], "satz": "1", "korb": [{"id": "k", "art": "uhr", "i": 99, "j": 0, "am": int(time.time())}, {"id": "l"}]})
        self.assertEqual(d["saetze"][0]["plan"], [[{"id": "a"}], []])
        self.assertEqual(d["lager"], [])
        self.assertEqual([(k["id"], k["i"]) for k in d["korb"]], [("k", 4), ("b", 0)], "ein Widget, das keine Zusammenstellung mehr zeigt, landet im Papierkorb")
        self.assertEqual(widgets.gueltig({"saetze": [{"id": "1", "name": "x"}], "satz": "anders"})["saetze"], [])


@unittest.skipUnless(widgets, "PyQt6 fehlt")
class Nachsehen(unittest.TestCase):
    def test_ordner(self):
        q = widgets.widgetquellen
        with tempfile.TemporaryDirectory() as o:
            for i, n in enumerate(("b.pdf", "A.txt", ".versteckt", "laedt.part")):
                (Path(o) / n).write_bytes(b"x" * (i + 1))
                os.utime(Path(o) / n, (1000 - i, 1000 - i))
            (Path(o) / "Zoo").mkdir()
            os.utime(Path(o) / "Zoo", (1, 1))
            namen = lambda *a: [x["name"] for x in q.sieh_in_ordner(o, *a, lambda _n: "x")["liste"]]      # noqa: E731
            self.assertEqual(namen("neu", "", 9), ["b.pdf", "A.txt", "Zoo"])
            self.assertEqual(namen("name", "", 9), ["Zoo", "A.txt", "b.pdf"])
            self.assertEqual(namen("groesse", "PDF, *.txt", 1), ["A.txt"])

    def test_alles_in_ordnung(self):
        q = widgets.widgetquellen
        platte = mock.Mock(total=100, used=96, free=4 * 10 ** 9)
        with mock.patch.object(q.shutil, "disk_usage", return_value=platte):
            self.assertEqual((q.ordnung_platz(90, ["/"])["gut"], q.ordnung_platz(97, ["/"])["gut"], q.ordnung_platz(90, ["/gibt/es/nicht/"])), (2, 0, None))
        self.assertEqual([q.ordnung_strom(w) and q.ordnung_strom(w)["gut"] for w in ({}, {"akku": 80}, {"akku": 15}, {"akku": 5}, {"akku": 5, "laedt": True})], [None, 0, 1, 2, 0])

    def test_dienste(self):
        """Ein Name mit Strich am Anfang wäre für systemctl eine Option."""
        q, rufe = widgets.widgetquellen, []

        def lauf(*b, frist=60):
            rufe.append(b)
            return (0, "Id=ssh.service\nActiveState=active\nLoadState=loaded") if "show" in b else (0, "kaputt.service loaded failed failed Etwas" if "--user" not in b else "")
        with mock.patch.object(q, "lauf", lauf):
            d = q.sieh_dienste([{"ziel": "ssh.service", "bereich": "system"}, {"ziel": "--root=/x", "bereich": "system"}])
        self.assertEqual(d, {"lage": {"system:ssh.service": "active"}, "kaputt": [{"ziel": "kaputt.service", "bereich": "system"}]})
        self.assertFalse([b for b in rufe if "--root=/x" in b])

    def test_arten_haben_suchworte_und_datei(self):
        for a in widgets.ARTEN:
            self.assertTrue(a["worte"], a["art"])
            self.assertTrue((WURZEL / f"rastona/qml/W{a['art'].capitalize()}.qml").exists(), a["art"])


if __name__ == "__main__":
    unittest.main()
