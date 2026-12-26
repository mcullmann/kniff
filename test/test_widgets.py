"""Prüft Kalender, Datenabruf und Aufbau der Widgets ohne Bildschirm und ohne Internet."""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from kniff import holen, kalender  # noqa: E402

try:
    from kniff import widgets
except (ImportError, ValueError):
    widgets = None
BERLIN = ZoneInfo("Europe/Berlin")


def ics(*termine, kopf=""):
    return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + kopf + "".join(f"BEGIN:VEVENT\r\n{t}\r\nEND:VEVENT\r\n" for t in termine) + "END:VCALENDAR\r\n"


def zwischen(text, von=(2026, 1, 1), bis=(2027, 1, 1)):
    return kalender.Kalender(text).zwischen(datetime(*von), datetime(*bis), BERLIN)


class Kalender(unittest.TestCase):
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
        from kniff.kalender import LAENDER, feiertage, ostern
        self.assertEqual([str(ostern(j)) for j in (2000, 2026, 2027, 2038)], ["2000-04-23", "2026-04-05", "2027-03-28", "2038-04-25"])
        zahl = {k: len(feiertage(k, 2026)) for k in LAENDER}
        self.assertEqual((zahl[""], zahl["DE"], zahl["NW"], zahl["BB"], zahl["SN"], zahl["AT"]), (0, 9, 11, 12, 11, 13))
        self.assertIn((date(2026, 11, 18), "Buß- und Bettag"), feiertage("SN", 2026))
        self.assertIn((date(2027, 5, 27), "Fronleichnam"), feiertage("AT", 2027))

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
    do_GET = do_PROPFIND = do_REPORT = do_SEARCH = alles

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
        for a, b, ja in (("caldav.icloud.com", "p12-caldav.icloud.com", True), ("caldav.icloud.com", "icloud.com.boese.example", False),
                         ("a.co.uk", "b.co.uk", False), ("127.0.0.1", "1.0.0.1", False), ("beispiel.de", "anders.de", False)):
            self.assertEqual(holen.verwandt(a, b), ja, (a, b))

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

    def test_onedrive_merkt_sich_den_stand(self):
        seiten = [{"value": [{"id": "1", "name": "a.txt", "file": {}, "lastModifiedDateTime": "2026-12-01T10:00:00Z"}, {"id": "2", "name": "b", "folder": {}}], "@odata.nextLink": "https://g.example/2"},
                  {"value": [{"id": "3", "name": "c.txt", "file": {}, "lastModifiedDateTime": "2026-12-02T10:00:00Z"}], "@odata.deltaLink": "https://g.example/neu"},
                  {"value": [{"id": "1", "deleted": {}}], "@odata.deltaLink": "https://g.example/neu2"}]
        gefragt = []
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": o}), \
                mock.patch.object(holen, "json_von", lambda a, **_: (gefragt.append(a), seiten.pop(0))[1]):
            self.assertEqual([f["name"] for f in holen.onedrive("goa:1", "x")], ["c.txt", "a.txt"])
            self.assertEqual([f["name"] for f in holen.onedrive("goa:1", "x")], ["c.txt"])
            self.assertEqual(os.stat(Path(o, "kniff/onedrive-goa1.json")).st_mode & 0o77, 0)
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
        from kniff.rechnen import antwort
        for frage, wert in {"3,5 x (2+1)": "10,5", "15% von 80": "12", "1.000*2": "2.000", "0,1+0,2": "0,3", "10:4": "2,5", "√16": "4", "max(1;2,5)": "2,5",
                            "007+1": "8", "−3+3": "0", "1234567,891": "1.234.567,891", "2^10": "1.024", "200+10%": "220", "100−10%": "90", "200*2+10%": "440", "200*10%": "20", "10%+1": "1,1", "2(3+4)": "14", "(1+1)(2+3)": "10",
                            "2π": "6,28318531", "log2(8)": "3", "3√16": "12", "100+15% von 80": "112"}.items():
            self.assertEqual(antwort(frage)["wert"], wert, frage)
        self.assertEqual(antwort("0xff & 15", 8, True)["basis"], "0xf   0b1111")

    def test_nichts_ausfuehren_und_nichts_aufblasen(self):
        from kniff.rechnen import antwort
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
        from kniff.bilder import ZEICHEN
        for a in widgets.ARTEN:
            self.assertIn(a["bild"], ZEICHEN)
            self.assertTrue((WURZEL / f"kniff/qml/W{a['art'].capitalize()}.qml").is_file(), a["art"])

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
            datei.write_text(json.dumps({"kniff-widgets": 1, "spalten": [[{"id": "b", "art": "befehl", "o": {"befehl": "id", "an": True}}]]}))
            w = mock.MagicMock(datei=Path(o, "widgets.json"), d={**widgets.gueltig({}), "speicher": [{"id": "s"}]}, alle=lambda: [])
            widgets.Widgets.uebernimm(w, datei)
            self.assertEqual((w.d["spalten"][0][0]["o"]["befehl"], w.d["spalten"][0][0]["o"]["an"]), ("id", False))
            self.assertEqual(w.d["speicher"], [{"id": "s"}], "Verbundene Speicher bleiben")
            self.assertTrue(Path(o, "widgets.vorher.json").is_file())
            datei.write_text("{}")
            self.assertIn("kein gespeicherter Aufbau", widgets.Widgets.uebernimm(w, datei))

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

    def test_eigene_termine(self):
        t = widgets.eigene_termine([{"id": "1", "tag": "2016-02-29", "titel": "Geburtstag", "jedesjahr": True}, {"id": "2", "tag": "2026-05-01", "uhr": "10:00", "titel": "Los"}, {"id": "3", "tag": "??"}],
                                   date(2026, 1, 1), date(2028, 12, 31))
        self.assertEqual([x["von"] for x in t], ["2026-03-01T00:00", "2027-03-01T00:00", "2028-02-29T00:00", "2026-05-01T10:00"])

    def test_staedte_gibt_es(self):
        for _, z in widgets.STAEDTE:
            ZoneInfo(z)


if __name__ == "__main__":
    unittest.main()
