"""Prüft QR-Code, Seite für das Handy und die Sprache des iPhones ohne Bildschirm, Handy und Bluetooth."""
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
sys.path.insert(0, str(WURZEL / "test"))
import iphone_nachgebaut  # noqa: E402
from gi.repository import Gio, GLib  # noqa: E402

from rastona import handy, handyweb, iphone, iphonemusik, qr  # noqa: E402


class QR(unittest.TestCase):
    def test_muster(self):
        """Die Prüfsummen stammen von Codes, die ein fremdes Programm (zbar) richtig gelesen hat."""
        for text, groesse, summe in MUSTER:
            m = qr.code(text)
            self.assertEqual((len(m), len(m[0])), (groesse, groesse))
            self.assertEqual(hashlib.sha256("\n".join("".join("#" if p else "." for p in z) for z in m).encode()).hexdigest()[:16], summe, text)

    def test_zu_lang(self):
        self.assertEqual(len(qr.code("x" * 666)), 97)
        self.assertRaises(ValueError, qr.code, "x" * 667)


class Web(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.o = Path(self.t.name)
        self.post = []
        self.k = handyweb.Briefkasten(self.o / "an", "Probe", melde=lambda *a: self.post.append(a))
        self.k.starte("127.0.0.1", range(0, 1))
        self.vor = "/" + self.k.schluessel + "/"

    def tearDown(self):
        self.k.halte()
        self.t.cleanup()

    def frage(self, art, weg, inhalt=None, **kopf):
        c = http.client.HTTPConnection("127.0.0.1", self.k.dienst.server_port, timeout=5)
        c.request(art, weg, inhalt, {k.replace("_", "-"): v for k, v in kopf.items()})
        a = c.getresponse()
        aus = a.status, a.read(), dict(a.getheaders())
        c.close()
        return aus

    def test_nur_mit_schluessel(self):
        self.assertEqual(self.frage("GET", self.vor)[0], 200)
        for weg in ("/", "/stand", "/falsch/", "/" + self.k.schluessel, self.vor + "../stand", self.vor + "neu", self.vor + "datei/0", self.vor + "datei/../../etc/passwd"):
            self.assertEqual(self.frage("GET", weg)[0], 404, weg)
        self.assertEqual(self.frage("PUT", "/falsch/neu?name=a", b"x")[0], 404)
        self.assertEqual(self.frage("GET", self.vor, Host="boese.example")[0], 404)     # DNS-Rebinding
        self.assertFalse((self.o / "an").exists())

    def test_seite_ist_abgeschottet(self):
        _, seite, kopf = self.frage("GET", self.vor)
        marke = re.search(r"script-src 'nonce-([\w-]+)'", kopf["Content-Security-Policy"])[1]
        self.assertIn(f'<script nonce="{marke}">'.encode(), seite)
        self.assertNotIn(b"@", re.sub(rb"@media", b"", seite))
        self.assertNotIn(b"innerHTML", seite)       # Dateinamen dürfen nie als HTML gelten

    def test_schicken(self):
        for name, erwartet in (("Foto%201.jpg", "Foto 1.jpg"), ("Foto%201.jpg", "Foto 1 (2).jpg"), ("..%2F..%2F.bashrc", "bashrc"), ("a%00b%0A.txt", "a_b_.txt"), ("%2F", "Datei"), ("C%3A%5Cx%5Cy.png", "y.png")):
            code, _, _ = self.frage("PUT", f"{self.vor}neu?name={name}&zeit=1700000000000", b"inhalt")
            self.assertEqual(code, 201)
            self.assertEqual((self.o / "an" / erwartet).read_bytes(), b"inhalt", erwartet)
            self.assertEqual((self.o / "an" / erwartet).stat().st_mtime, 1700000000)
        self.assertEqual(len(list((self.o / "an").iterdir())), 6)
        self.assertEqual([p[1]["pfad"] for p in self.post if p[0] == "datei"][0], str(self.o / "an/Foto 1.jpg"))
        lang = handyweb.sauber("ü" * 300 + ".jpeg")
        self.assertTrue(lang.endswith(".jpeg") and len(lang.encode()) < 250)

    def test_leere_datei(self):
        self.assertEqual(self.frage("PUT", self.vor + "neu?name=leer.txt", b"")[0], 201)
        self.assertEqual((self.o / "an/leer.txt").stat().st_size, 0)

    def test_abbruch_hinterlaesst_nichts(self):
        c = http.client.HTTPConnection("127.0.0.1", self.k.dienst.server_port, timeout=5)
        c.putrequest("PUT", self.vor + "neu?name=halb.mp4")
        c.putheader("Content-Length", "1000000")
        c.endheaders()
        c.send(b"x" * 5000)
        time.sleep(.2)
        c.close()
        ende = time.monotonic() + 5
        while not any(p[0] == "abbruch" for p in self.post) and time.monotonic() < ende:
            time.sleep(.02)
        self.assertIn(("abbruch", {"nr": 1, "name": "halb.mp4"}), self.post)
        self.assertEqual(list((self.o / "an").iterdir()), [])
        self.assertEqual(self.k.laeuft, {})

    def test_platte_voll(self):
        with mock.patch.object(handyweb.shutil, "disk_usage", return_value=mock.Mock(free=handyweb.RESERVE + 10)):
            self.assertEqual(self.frage("PUT", self.vor + "neu?name=a", b"x" * 11)[0], 507)
            self.assertEqual(json.loads(self.frage("GET", self.vor + "stand")[1])["frei"], 0)
            self.assertEqual(self.frage("PUT", self.vor + "neu?name=a", b"x" * 10)[0], 201)

    def test_schluss_gilt_auch_fuer_offene_verbindungen(self):
        (self.o / "g.txt").write_text("privat")
        self.k.biete([self.o / "g.txt"])
        port = self.k.dienst.server_port
        for art, weg, inhalt in (("GET", "datei/0", None), ("PUT", "neu?name=a", b"abc"), ("POST", "text", b"abc")):
            if not self.k.dienst:
                self.k.starte("127.0.0.1", range(port, port + 20))
            c = http.client.HTTPConnection("127.0.0.1", self.k.dienst.server_port, timeout=5)
            c.request("GET", self.vor + "stand")
            self.assertEqual(c.getresponse().read()[:1], b"{")
            c.auto_open = False         # dieselbe Verbindung, keine neue
            self.k.halte()
            with self.assertRaises((OSError, http.client.HTTPException), msg=art):
                c.request(art, self.vor + weg, inhalt)
                c.getresponse()
            c.close()
        self.assertFalse((self.o / "an").exists())
        self.assertNotIn("text", [w for w, _ in self.post])

    def test_schluss_bricht_eine_sendung_ab(self):
        s = socket.create_connection(("127.0.0.1", self.k.dienst.server_port), timeout=5)
        s.sendall(f"PUT {self.vor}neu?name=a HTTP/1.1\r\nHost: {self.k.rechner}\r\nContent-Length: 1000\r\n\r\nabc".encode())
        self.warte(lambda: "beginn" in [w for w, _ in self.post])
        self.k.halte()
        self.warte(lambda: "abbruch" in [w for w, _ in self.post] and not list((self.o / "an").iterdir()))
        s.close()

    def test_stumme_sperren_niemanden_aus(self):
        """Hundert Verbindungen ohne Schlüssel: Es bleiben wenige, und das Handy kommt trotzdem durch, auch auf seiner alten Verbindung."""
        c = http.client.HTTPConnection("127.0.0.1", self.k.dienst.server_port, timeout=5)
        c.request("GET", self.vor + "stand")
        c.getresponse().read()
        c.auto_open = False
        stumme = [socket.create_connection(("127.0.0.1", self.k.dienst.server_port), timeout=5) for _ in range(100)]
        self.assertEqual(self.frage("GET", self.vor + "stand")[0], 200)
        c.request("GET", self.vor + "stand")
        self.assertEqual(c.getresponse().status, 200)
        self.assertLessEqual(len(self.k.dienst.offen), handyweb.GLEICHZEITIG)
        self.warte(lambda: threading.active_count() < handyweb.GLEICHZEITIG + 10)
        for s in (*stumme, c):
            s.close()

    def warte(self, bedingung):
        ende = time.monotonic() + 5
        while not bedingung() and time.monotonic() < ende:
            time.sleep(.01)
        self.assertTrue(bedingung())

    def test_holen(self):
        (self.o / "Bericht „neu“.html").write_text("<script>")
        (self.o / "geheim").write_text("nein")
        self.k.biete([self.o / "Bericht „neu“.html", self.o, self.o / "fehlt"])
        s = json.loads(self.frage("GET", self.vor + "stand")[1])
        self.assertEqual(s["dateien"], [{"nr": 0, "name": "Bericht „neu“.html", "groesse": 8}])
        code, daten, kopf = self.frage("GET", self.vor + "datei/0")
        self.assertEqual((code, daten), (200, b"<script>"))
        self.assertTrue(kopf["Content-Disposition"].startswith("attachment;"))      # öffnet sich nie als Seite
        self.assertEqual(self.frage("GET", self.vor + "datei/1")[0], 404)
        self.k.nimm_weg(0)
        self.assertEqual(self.frage("GET", self.vor + "datei/0")[0], 404)

    def test_alles_auf_einmal(self):
        (self.o / "b").mkdir()
        inhalt = {self.o / "a ü.txt": b"eins", self.o / "b/a ü.txt": b"zwei", self.o / "gross.bin": os.urandom(700_000), self.o / "leer": b""}
        self.assertEqual(self.frage("GET", self.vor + "alles.zip")[0], 404)     # noch liegt nichts bereit
        for p, b in inhalt.items():
            p.write_bytes(b)
        self.k.biete([*inhalt])
        (self.o / "leer").unlink()          # inzwischen weg: Der Rest kommt trotzdem an
        code, daten, kopf = self.frage("GET", self.vor + "alles.zip")
        self.assertEqual((code, kopf["Transfer-Encoding"]), (200, "chunked"))
        self.assertTrue(kopf["Content-Disposition"].startswith("attachment;"))
        with zipfile.ZipFile(io.BytesIO(daten)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual({n: z.read(n) for n in z.namelist()}, {"a ü.txt": b"eins", "a ü (2).txt": b"zwei", "gross.bin": inhalt[self.o / "gross.bin"]})
        self.assertEqual(self.frage("GET", "/falsch/alles.zip")[0], 404)

    def test_schwieriges_bricht_die_zip_nicht_ab(self):
        jahre = {"neu": 4.42e9, "alt": -5e9, "fern": 2.5e11}
        for n, zeit in jahre.items():
            (self.o / n).write_text(n)
            os.utime(self.o / n, (zeit, zeit))
        (self.o / "rohr").write_text("x")
        self.k.biete([self.o / "rohr", *(self.o / n for n in jahre)])
        (self.o / "rohr").unlink()
        os.mkfifo(self.o / "rohr")          # hielte beim Öffnen an, bis jemand hineinschreibt
        self.assertEqual(self.frage("GET", self.vor + "datei/0")[0], 404)
        with zipfile.ZipFile(io.BytesIO(self.frage("GET", self.vor + "alles.zip")[1])) as z:
            self.assertEqual({n: z.read(n).decode() for n in z.namelist()}, {n: n for n in jahre})

    def test_was_die_fehlersuche_erfaehrt(self):
        gehoert = []
        k = handyweb.Briefkasten(self.o, klopft=gehoert.append)
        k.starte("127.0.0.1", range(self.k.dienst.server_port + 1, self.k.dienst.server_port + 20))
        try:
            with socket.create_connection(("127.0.0.1", k.dienst.server_port), timeout=5) as s:
                s.sendall(b"\x16\x03\x01\x02\x00\x01")      # Anfang einer verschlüsselten Verbindung, ohne Zeilenende
                self.warte(lambda: gehoert == ["klopf", "tls"])
                self.assertEqual(s.recv(10), b"")
            c = http.client.HTTPConnection("127.0.0.1", k.dienst.server_port, timeout=5)
            c.request("GET", "/alt/")
            self.assertEqual(c.getresponse().status, 404)
            self.assertEqual(gehoert[2:], ["klopf", "falsch"])
            c.close()
        finally:
            k.halte()

    def test_text(self):
        self.assertEqual(self.frage("POST", self.vor + "text", "Grüße\x1b[31m\nzwei".encode())[0], 200)
        self.assertIn(("text", "Grüße[31m\nzwei"), self.post)
        self.assertEqual(self.frage("POST", self.vor + "text", b"x" * (handyweb.TEXTGRENZE + 1))[0], 413)


# ------------------------------------------------------------ iPhone
def antwort(nr, **f):
    teile = [f.get(k, "") for k in ("app", "titel", "unter", "text", "ja", "nein")]
    return struct.pack("<BI", 0, nr) + b"".join(struct.pack("<BH", k, len(t.encode())) + t.encode() for (k, _), t in zip(iphone.VERLANGT, teile))


class Apfel(unittest.TestCase):
    def setUp(self):
        self.gefragt, self.gezeigt, self.zu = [], [], []
        self.s = iphone.Sitzung("/g", {}, lambda s, d, ab=None: self.gefragt.append((d, ab)), lambda s, m: (self.gezeigt.append((s.namen.get(m["felder"][0]), m["felder"][1], m["felder"][3])), m.update(gezeigt=True)),
                                lambda s, nr: self.zu.append(nr))

    def melde(self, nr, was=0, merkmale=0, art=4):
        self.s.ankuendigung(struct.pack("<BBBBI", was, merkmale, art, 1, nr))

    def stuecke(self, daten, n=20):
        for i in range(0, len(daten), n):
            self.s.antwort(daten[i:i + n])

    def test_ankuendigung(self):
        self.assertEqual(iphone.lies_ankuendigung(bytes([0, 0b11000, 6, 1, 4, 3, 2, 1])), {"was": "neu", "merkmale": 24, "art": 6, "nr": 0x01020304})
        for kaputt in (b"", b"\0" * 7, b"\x09" + b"\0" * 7):
            self.assertIsNone(iphone.lies_ankuendigung(kaputt))

    def test_fragen(self):
        self.assertEqual(iphone.frage_meldung(1), b"\0\1\0\0\0" + b"\0" + b"\1\xc8\0" + b"\2\xc8\0" + b"\3\xe8\3" + b"\6\7")
        self.assertEqual(iphone.frage_app("a.b"), b"\1a.b\0\0")
        self.assertEqual((iphone.tu(5, True), iphone.tu(5, False)), (b"\2\5\0\0\0\0", b"\2\5\0\0\0\1"))

    def test_in_stuecken(self):
        """Die Antwort kommt in kleinen Stücken, auch mitten in einem Umlaut geteilt; danach folgt die Frage nach dem Namen der App."""
        self.melde(7)
        self.stuecke(antwort(7, app="net.whatsapp.WhatsApp", titel="Jörg", text="Grüße 😀 " * 20), 7)
        self.assertEqual(self.gezeigt, [])
        self.assertEqual(self.gefragt[-1][0], iphone.frage_app("net.whatsapp.WhatsApp"))
        self.stuecke(b"\1net.whatsapp.WhatsApp\0\0" + struct.pack("<H", 8) + b"WhatsApp")
        self.assertEqual(self.gezeigt, [("WhatsApp", "Jörg", "Grüße 😀 " * 20)])

    def test_eine_frage_zugleich(self):
        self.s.namen["x"] = "X"
        for nr in (1, 2, 3):
            self.melde(nr)
        self.assertEqual(len(self.gefragt), 1)
        self.melde(2, was=2)        # inzwischen am iPhone weggewischt
        self.stuecke(antwort(1, app="x", titel="eins"))
        self.stuecke(antwort(3, app="x", titel="drei"))
        self.assertEqual([t for _, t, _ in self.gezeigt], ["eins", "drei"])
        self.assertEqual(self.zu, [2])

    def test_ohne_app_namen(self):
        self.melde(1)
        self.stuecke(antwort(1, app="com.apple.MobileSMS", titel="Oma"))
        self.gefragt[-1][1]()       # iPhone lehnt die Frage ab
        self.assertEqual(self.gezeigt, [("MobileSMS", "Oma", "")])

    def test_keine_antwort(self):
        """Bleibt eine Antwort aus, geht es nach zehn Sekunden mit der nächsten weiter."""
        self.melde(1)
        self.melde(2)
        self.s.seit -= 11
        self.s.weiter()
        self.assertEqual(self.gefragt[-1][0], iphone.frage_meldung(2))

    def test_unsinn(self):
        self.melde(1)
        for b in (b"\xff" * 30, b"", b"\0"):
            self.s.antwort(b)
        self.assertEqual(self.gezeigt, [])

    def test_lage(self):
        g, m = "/org/bluez/hci0/dev_1", iphone.MERKMAL
        o = {"/org/bluez/hci0": {iphone.ADAPTER: {"Powered": True, "Alias": "Laptop"}}, g: {iphone.GERAET: {"Paired": True, "Connected": True, "Alias": "Omas iPhone", "UUIDs": [iphone.DIENST.upper()]}},
             g + "/service1/char1": {m: {"UUID": iphone.ANKUENDIGUNG, "Notifying": True}}}
        self.assertEqual(iphone.lage(o), {"bluetooth": "an", "rechner": "Laptop", "name": "Omas iPhone", "verbunden": True, "meldet": True, "akku": -1, "musik": False})
        self.assertEqual(iphone.lage({})["bluetooth"], "fehlt")
        self.assertFalse(iphone.ist_iphone({"Paired": True, "Icon": "phone", "Modalias": "bluetooth:v0075p0100d0201"}))


@unittest.skipUnless(shutil.which("dbus-daemon"), "braucht dbus-daemon")
class FotoMitDemHandy(unittest.TestCase):
    """Ein nachgebauter Dienst von KDE Connect, der das Foto wie der echte erst nach einer Weile ablegt und meldet."""
    XML = """<node><interface name="org.kde.kdeconnect.device.photo"><method name="requestPhoto"><arg type="s" direction="in"/></method><signal name="photoReceived"><arg type="s"/></signal></interface></node>"""

    def test_foto(self):
        with tempfile.TemporaryDirectory() as t:
            adresse = f"unix:path={t}/bus"
            dienst = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nopidfile", f"--address={adresse}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                while not Path(t, "bus").exists():
                    time.sleep(.01)
                er, ort, ziel = iphone_nachgebaut.verbindung(adresse), "/modules/kdeconnect/devices/abc/photo", Path(t, "Foto.jpg")

                def ruf(_b, _w, _p, schnitt, _was, werte, antwort):
                    def fertig():
                        Path(werte.unpack()[0]).write_bytes(b"bild")
                        er.emit_signal(None, ort, schnitt, "photoReceived", GLib.Variant("(s)", (str(ziel),)))
                    antwort.return_value(None)
                    GLib.timeout_add(200, fertig)
                er.register_object(ort, Gio.DBusNodeInfo.new_for_xml(self.XML).interfaces[0], ruf, None, None)
                er.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", (handy.DIENST, 0)), None, 0, 2000)
                ergebnis = []
                f = threading.Thread(target=lambda: ergebnis.append(handy.fotografiere(iphone_nachgebaut.verbindung(adresse), "abc", ziel, 5)), daemon=True)
                f.start()
                ende = time.monotonic() + 8
                while f.is_alive() and time.monotonic() < ende:
                    GLib.MainContext.default().iteration(False)
                    time.sleep(.005)
                self.assertEqual((ergebnis, ziel.read_bytes()), ([True], b"bild"))
            finally:
                dienst.terminate()
                dienst.wait()


class Einmalcode(unittest.TestCase):
    def test_erkennt(self):
        for text, code in (("Dein Code lautet 123 456.", "123456"), ("G-482913 ist dein Google-Bestätigungscode.", "482913"), ("WhatsApp-Code: 123-456. Teile ihn nicht.", "123456"),
                           ("Ihre TAN für 250,00 EUR an DE1234 lautet 98765432", "98765432"), ("Sicherheitscode 5521. Gültig 10 Minuten bis 14:30", "5521"), ("123456 is your verification code", "123456"), ("Code: 2024", "2024"), ("Code:482913", "482913"), ("Neuer Login. Dein Code ist 2026", "2026"), ("PIN:5521 gilt 5 Minuten", "5521")):
            self.assertEqual(iphone.einmalcode(text), code, text)

    def test_laesst_anderes_in_ruhe(self):
        for text in ("Treffen um 1830 Uhr", "Code gültig bis 24. Dezember 2026", "Der Code kostet 2026 Euro", "Ruf an: 030 1234567", "Rabattcode SOMMER2026", "Dein Paket 12345678 kommt", "+491234567 Login", "Rufe 0800 1234567 an, um den Code zu erhalten", "Rufe 08001234 an, um den Code zu erhalten", "Tel.: 0800-1234567 Code", "Barcode 40071234",
                     "Neuer Login von 2026", "QR-Code 482913", "Login auf rechner:8080", ""):
            self.assertEqual(iphone.einmalcode(text), "", text)


@unittest.skipUnless(shutil.which("dbus-daemon"), "braucht dbus-daemon")
class Funkstrecke(unittest.TestCase):
    """Der ganze Weg über einen eigenen Bus: nachgebautes BlueZ mit iPhone auf der einen, Rastona auf der anderen Seite."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        adresse = f"unix:path={self.t.name}/bus"
        self.dienst = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nopidfile", f"--address={adresse}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.warte(lambda: (Path(self.t.name) / "bus").exists())
        self.handy = iphone_nachgebaut.IPhone(iphone_nachgebaut.verbindung(adresse))
        self.an, self.gezeigt, self.zu, self.ohne = True, [], [], []
        k = self.k = mock.Mock()
        k.regelung = mock.Mock(side_effect=lambda name: self.an)
        k.regelung.gemerkt = {}
        k.bus = iphone_nachgebaut.verbindung(adresse)       # der Bus der Sitzung
        self.adresse = adresse
        merk = mock.patch.dict("os.environ", XDG_CACHE_HOME=self.t.name)
        merk.start()
        self.addCleanup(merk.stop)
        k.handymeldung = lambda alt, *a: self.gezeigt.append((alt, *a)) or (alt or 100 + len(self.gezeigt))
        k.meldung_ohne_knoepfe = self.ohne.append
        k.meldungen_.schliesse = lambda n, _g: self.zu.append(n)
        self.i = iphone.IPhone(k, iphone_nachgebaut.verbindung(adresse))

    def tearDown(self):
        self.an = False
        self.i.richte()
        self.dienst.terminate()
        self.dienst.wait()
        self.t.cleanup()

    def warte(self, bedingung, frist=5):
        ende = time.monotonic() + frist
        while not bedingung() and time.monotonic() < ende:
            while GLib.MainContext.default().iteration(False):
                pass
            time.sleep(.01)
        self.assertTrue(bedingung())

    def test_ganzer_weg(self):
        h = self.handy
        self.warte(lambda: h.schild)        # macht sich bemerkbar, solange das iPhone fehlt
        h.verbinde()
        self.warte(lambda: len(h.hoert) == 2 and not h.schild)
        h.melde(1, "net.whatsapp.WhatsApp", "Oma", "Kuchen?")
        self.warte(lambda: self.gezeigt)
        alt, app, titel, text, knoepfe, still, wichtig = self.gezeigt[0]
        self.assertEqual((alt, app, titel, text, [k for k, _ in knoepfe], still, wichtig), (None, "WhatsApp", "Oma · WhatsApp", "Kuchen?", ["Löschen"], False, False))
        knoepfe[0][1]()
        self.warte(lambda: h.gestellt[-1] == b"\2\1\0\0\0\1")
        h.melde(1, "net.whatsapp.WhatsApp", "Oma", "Kuchen? Oder Torte?", was=1)
        self.warte(lambda: len(self.gezeigt) == 2)
        self.assertEqual(self.gezeigt[1][0], 101)       # ersetzt die erste, statt doppelt zu erscheinen
        h.entferne(1)
        self.warte(lambda: self.zu == [101])
        h.melde(2, "com.apple.mobilephone", "Papa", "", ja="Annehmen", nein="Ablehnen", art=1)
        self.warte(lambda: len(self.gezeigt) == 3)
        self.assertTrue(self.gezeigt[2][-1])
        h.melde(3, "net.whatsapp.WhatsApp", "Oma", "Bis gleich!")
        self.warte(lambda: len(self.gezeigt) == 4)
        h.verbinde(False)
        self.warte(lambda: self.ohne == [104] and h.schild)
        self.assertEqual(self.zu, [101, 103])       # Der Anruf klingelt nicht ohne Ende weiter, die Nachricht bleibt lesbar.
        self.assertEqual(self.i.sitzungen, {})

    def test_alte_meldungen_stoeren_nicht(self):
        self.handy.verbinde()
        self.warte(lambda: len(self.handy.hoert) == 2)
        self.handy.melde(1, "net.whatsapp.WhatsApp", "Oma", "von gestern", merkmale=iphone.SCHON_DA)
        self.warte(lambda: self.gezeigt)
        self.assertTrue(self.gezeigt[0][-2])

    def test_code_kopieren_und_stumme_apps(self):
        h = self.handy
        h.verbinde()
        self.warte(lambda: len(h.hoert) == 2)
        h.melde(1, "net.whatsapp.WhatsApp", "Bank", "Dein Code lautet 482 913.")
        self.warte(lambda: self.gezeigt)
        wort, tun = self.gezeigt[0][4][0]
        self.assertEqual(wort, "Code 482913 kopieren")
        tun()
        self.k.kopiere_geheim.assert_called_once_with("482913")
        self.assertEqual(iphone.bekannte_apps(), {"net.whatsapp.WhatsApp": "WhatsApp"})
        self.k.regelung.gemerkt = {"handy.stumm": ["net.whatsapp.WhatsApp"]}
        h.melde(2, "net.whatsapp.WhatsApp", "Oma", "Hallo")
        h.melde(3, "com.apple.mobilephone", "Papa", "", art=1)
        self.warte(lambda: len(self.gezeigt) == 2)
        self.assertEqual(self.gezeigt[1][1], "Telefon")

    def test_akku(self):
        h = self.handy
        h.akku = 40
        h.verbinde()
        self.warte(lambda: len(h.hoert) == 2)
        self.assertFalse(self.k.selbstmeldung.called)
        for p in (14, 13, 12):
            h.lade(p)
            self.warte(lambda: self.k.selbstmeldung.called)
        self.assertEqual(self.k.selbstmeldung.call_count, 1)        # einmal genügt
        self.assertEqual(iphone.lage({p: {s: {k: v.unpack() for k, v in w.items()} for s, w in o.items()} for p, o in h.objekte().items()})["akku"], 12)

    def test_musik(self):
        h, m = self.handy, iphonemusik
        h.musik = True
        titel = "Ein sehr langer Titel mit Umlauten: äöü und noch etwas mehr"
        h.lied = {(m.TITEL, m.NAME): titel, (m.TITEL, m.WER): "Die Band", (m.TITEL, m.DAUER): "200.5", (m.SPIELER, m.WIEDERGABE): "1,1.0,30.0", (m.SPIELER, 0): "Musik"}
        h.verbinde()
        andere = iphone_nachgebaut.verbindung(self.adresse)
        ergebnis = {}

        def frage(schnitt, was, werte):
            ergebnis.clear()

            def da(b, r):
                try:
                    ergebnis["v"] = b.call_finish(r).unpack()
                except GLib.Error as f:
                    ergebnis["v"] = f.message
            andere.call(m.RUFNAME, m.ORT, schnitt, was, werte, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None, da)
            self.warte(lambda: ergebnis)
            return ergebnis["v"]

        def alles():
            v = frage("org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (m.MPRIS + ".Player",)))
            return v[0] if isinstance(v, tuple) else {}
        self.warte(lambda: alles().get("Metadata", {}).get("xesam:title") == titel)     # der abgeschnittene Titel wurde nachgeholt
        a = alles()
        self.assertEqual((a["PlaybackStatus"], a["Metadata"]["xesam:artist"], a["Metadata"]["mpris:length"]), ("Playing", ["Die Band"], 200_500_000))
        self.assertTrue(30e6 <= a["Position"] < 40e6)
        for was in ("PlayPause", "Next", "Previous"):
            frage(m.MPRIS + ".Player", was, None)
        self.warte(lambda: h.befehle == [2, 3, 4])
        h.spiele(m.SPIELER, m.WIEDERGABE, "0,0.0,31.0")
        self.warte(lambda: alles()["PlaybackStatus"] == "Paused")
        self.assertEqual(alles()["Position"], 31_000_000)
        h.sende(iphone_nachgebaut.MUSIK[m.BEFEHLE], bytes([0, 1, 2, 4]))
        self.warte(lambda: alles()["CanGoNext"] is False)
        h.verbinde(False)
        self.warte(lambda: not alles())     # mit dem iPhone verschwindet auch der Spieler

    def test_noch_nicht_erlaubt(self):
        self.handy.erlaubt = False
        self.handy.verbinde()
        self.warte(lambda: ("StartNotify", iphone_nachgebaut.ORTE[iphone.ANTWORTEN]) in self.handy.taten and not self.i.sitzungen)
        self.handy.erlaubt = True
        self.i.bald_immer()
        self.warte(lambda: len(self.handy.hoert) == 2)

    def test_aus_heisst_aus(self):
        self.handy.verbinde()
        self.warte(lambda: len(self.handy.hoert) == 2)
        self.an = False
        self.i.richte()
        self.warte(lambda: not self.handy.hoert)
        self.handy.melde(1, "x.y", "a", "b")
        n = len(self.handy.taten)
        self.warte(lambda: True)
        time.sleep(.4)
        self.warte(lambda: True)
        self.assertEqual((len(self.handy.taten), self.gezeigt), (n, []))

    def test_koppeln(self):
        self.handy.gekoppelt = False
        self.i.kopple()
        self.warte(lambda: self.handy.werte.get("Discoverable") is True and self.handy.schild)
        self.assertEqual(self.handy.werte["DiscoverableTimeout"], 180)
        self.k.funk.zustaendig.assert_called_with(True)
        self.i.koppelt = time.monotonic() - 1
        self.i.kopplung_vorbei()
        self.warte(lambda: not self.handy.schild)


class Rechner(unittest.TestCase):
    def test_firewall(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_DATA_HOME": o}):
            (Path(o) / "ufw").mkdir()
            c = Path(o) / "ufw/ufw.conf"
            with mock.patch.object(handy.shutil, "which", lambda b, **_: "/usr/sbin/ufw" if b == "ufw" else None):
                self.assertEqual(handy.firewall(o), "")
                c.write_text("# ENABLED=yes\nENABLED=no\n")
                self.assertEqual(handy.firewall(o), "")
                c.write_text("ENABLED=yes\n")
                self.assertEqual(handy.firewall(o), "ufw")
                handy.marke().parent.mkdir(parents=True)
                handy.marke().touch()       # Freigabe von vor 0.82: in jedem privaten Netz
                self.assertEqual((handy.firewall(o), handy.geoeffnet()), ("", "alle"))
                handy.marke().write_text("192.168.178.0/24")
                with mock.patch.object(handy, "heimnetze", lambda: ["192.168.178.0/24"]):
                    self.assertEqual((handy.firewall(o), handy.geoeffnet()), ("", "hier"))
                with mock.patch.object(handy, "heimnetze", lambda: ["10.20.0.0/16"]):
                    self.assertEqual(handy.firewall(o), "ufw", "ein anderes Netz ist nicht mit freigegeben")

    def test_firewall_nur_auf_wunsch(self):
        """Das Skript tut ohne „auf“ oder „zu“ nichts und öffnet nichts für fremde Netze."""
        s = WURZEL / "paket/handy-firewall"
        self.assertEqual(subprocess.run(["sh", str(s)], capture_output=True).returncode, 2)
        t = s.read_text("utf-8")
        self.assertNotIn("0.0.0.0/0", t)
        self.assertNotRegex(t, r"ufw (disable|reset|--force)")
        self.assertTrue(1714 <= min(handyweb.PORTS) and max(handyweb.PORTS) < 1739)      # ab 1739 beginnt der Bereich, den KDE Connect für Dateien nimmt

    @unittest.skipUnless(os.geteuid() == 0, "braucht Verwaltungsrechte")
    def test_firewall_ganz_oder_gar_nicht(self):
        """Mit nachgebautem firewall-cmd: Scheitert eine Regel, verschwinden die neuen wieder; was vorher da war, bleibt."""
        with tempfile.TemporaryDirectory() as o:
            o = Path(o)
            (o / "firewall-cmd").write_text("""#!/bin/sh
d=jetzt; [ "$1" != --permanent ] || { d=immer; shift; }
r="$d ${1#*=}"
case "$1" in
    --list*) sed -n "s/^$d //p" "$ORT/regeln" ;;
    --query*) grep -qxF "$r" "$ORT/regeln" ;;
    --add*) case "$r" in "immer "*udp*) [ ! -e "$ORT/kaputt" ] || exit 1 ;; esac; echo "$r" >> "$ORT/regeln" ;;
    --remove*) [ ! -e "$ORT/klemmt" ] || exit 1; grep -vxF "$r" "$ORT/regeln" > "$ORT/neu"; mv "$ORT/neu" "$ORT/regeln" ;;
esac
""")
            (o / "ip").write_text("""#!/bin/sh
case "$*" in
    *default*) echo "default via 192.168.178.1 dev wlgibtsnicht proto dhcp metric 600" ;;
    *) printf '%s\\n' "172.17.0.0/16 dev docker0 proto kernel scope link src 172.17.0.1" "192.168.178.0/24 dev wlgibtsnicht proto kernel scope link src 192.168.178.20 metric 600" "169.254.0.0/16 dev wlgibtsnicht scope link" ;;
esac
""")
            for n in ("ip", "firewall-cmd"):
                (o / n).chmod(0o755)
            skript = o / "skript"
            skript.write_text((WURZEL / "paket/handy-firewall").read_text("utf-8").replace("PATH=/usr/sbin", f"PATH={o}:/usr/sbin").replace("/etc/ufw", str(o)), "utf-8")
            regeln = o / "regeln"
            vorher = 'jetzt rule family="ipv4" source address="192.168.0.0/16" port port="1714-1764" protocol="tcp" accept\n'

            def lauf(was):
                return subprocess.run(["sh", str(skript), was], capture_output=True, env={**os.environ, "ORT": str(o)}).returncode
            regeln.write_text(vorher)
            (o / "kaputt").touch()
            self.assertEqual((lauf("auf"), regeln.read_text()), (1, vorher))
            (o / "kaputt").unlink()
            self.assertEqual(lauf("auf"), 0)
            eng = {f'{d} rule family="ipv4" source address="192.168.178.0/24" port port="1714-1764" protocol="{p}" accept' for d in ("jetzt", "immer") for p in ("tcp", "udp")}
            self.assertEqual(set(regeln.read_text().splitlines()), eng, "nur dieses Netz; die weite Regel von früher ist weg")
            (o / "klemmt").touch()
            self.assertEqual(lauf("zu"), 1)     # sonst hielte Rastona sie für geschlossen
            (o / "klemmt").unlink()
            self.assertEqual((lauf("zu"), regeln.read_text()), (0, ""))

    def test_passwoerter_bleiben_hier(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": o}):
            d = Path(o) / "kdeconnect/abc/kdeconnect_clipboard/config"
            handy.schone_passwoerter("abc")
            self.assertEqual(d.read_text(), "[General]\nsendPassword=false\n")
            d.write_text("[General]\nautoShare=true\n")
            handy.schone_passwoerter("abc")
            self.assertEqual(d.read_text(), "[General]\nsendPassword=false\nautoShare=true\n")
            d.write_text("[General]\nsendPassword=true\n")      # selbst so gewählt
            handy.schone_passwoerter("abc")
            self.assertEqual(d.read_text(), "[General]\nsendPassword=true\n")


MUSTER = (("Grüße aus Köln, schöne Straße!", 29, "61796340c87fab1f"),
          ("x" * 666, 97, "444723e60be05924"),
          ("a", 21, "0b2a5ded825360b8"),
          ("http://192.168.178.34:1717/AbCdEfGhIjKlMnOpQrStUv/", 33, "152ed45a816a1dbf"),
          ("https://play.google.com/store/apps/details?id=org.kde.kdeconnect_tp", 37, "9e82dd912c6f5f98"),
          ("x" * 150, 49, "bbe6b068fd583d23"),
          ("x" * 213, 57, "5b61c982b56d2523"))


if __name__ == "__main__":
    unittest.main()
