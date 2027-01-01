"""Prüft die Regeln der Fehlersuche ohne Bildschirm, Handy und besondere Rechte. Adressen stammen aus Bereichen für Beispiele."""
import http.server
import io
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import fehlersuche as f, handyhilfe as h, handyweb, iphone, netzlage as n  # noqa: E402
from rastona.handyhilfe import ACHTUNG, GUT, INFO, SCHLECHT  # noqa: E402


def netz(ip="192.168.1.10", netz="192.168.1.0/24", name="eth0", vpn=False):
    return {"name": name, "ip": ip, "netz": netz, "mac": "02:00:00:00:00:01", "funk": name.startswith("w"), "vpn": vpn}


def erstes(ergebnisse):
    """Name des ersten Ergebnisses, das nicht in Ordnung ist"""
    return next((e["name"] for e in ergebnisse if e["stand"] in (SCHLECHT, ACHTUNG)), "")


class Netzlage(unittest.TestCase):
    KOPF = "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"

    def test_wege(self):
        kabel, funk = "eth0\t00000000\t0101A8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0\n", "wlan0\t00000000\t0102A8C0\t0003\t0\t0\t600\t00000000\t0\t0\t0\n"
        self.assertEqual(n.standardweg(self.KOPF + funk + kabel), ("eth0", "192.168.1.1"))
        self.assertEqual(n.standardweg(self.KOPF), ("", ""))
        self.assertEqual(n.vpn_an(self.KOPF + kabel), "")
        self.assertEqual(n.vpn_an(self.KOPF + kabel + "tun0\t00000000\t00000000\t0001\t0\t0\t0\t00000080\t0\t0\t0\n"), "tun0")        # OpenVPN: 0.0.0.0/1
        self.assertEqual(n.vpn_an(self.KOPF + kabel + "wg0\t0000000A\t00000000\t0001\t0\t0\t0\t000000FF\t0\t0\t0\n"), "")       # nur ein Firmennetz

    def test_nachbarn(self):
        t = ("IP address       HW type     Flags       HW address            Mask     Device\n"
             "192.168.1.1      0x1         0x2         02:00:00:00:00:aa     *        eth0\n192.168.1.50     0x1         0x0         00:00:00:00:00:00     *        eth0\n172.17.0.2       0x1         0x2         02:00:00:00:00:bb     *        docker0\n")
        self.assertEqual(n.nachbarn(t), {"192.168.1.1": "02:00:00:00:00:aa", "192.168.1.50": ""})

    def test_doppelt(self):
        self.assertTrue(n.doppelt([netz(), netz("192.168.1.11", name="wlan0")]))
        self.assertFalse(n.doppelt([netz(), netz("192.168.2.11", "192.168.2.0/24", "wlan0")]))

    def test_suche(self):
        def art(ip, mac="", ping=False):
            return h.wo_ist(n.suche(ip, [netz(), netz("10.8.0.2", "10.8.0.0/24", "tun0", True)], lambda _ip: ping, lambda: {ip: mac}))["name"]
        self.assertEqual(art("quatsch"), "Das ist keine Adresse")
        self.assertEqual(art("192.168.1.10"), "Das ist die Adresse dieses Rechners")
        for mobil in ("100.70.1.2", "8.8.8.8"):
            self.assertEqual(art(mobil), "Das ist keine Adresse aus einem Heimnetz")
        self.assertEqual(art("169.254.3.4"), "Das Handy hat vom Router keine Adresse bekommen")
        self.assertEqual(art("192.168.1.77", "02:00:00:00:00:cc"), "Der Rechner sieht das Handy")
        self.assertEqual(art("192.168.1.77"), "Der Rechner sieht das Handy nicht")
        self.assertEqual(art("192.168.9.77", ping=True), "Handy und Rechner sind in getrennten Netzen")

    def test_echte_abfrage(self):
        for z in n.netze():
            self.assertRegex(z["netz"], r"^[\d.]+/\d+$")


class Handy(unittest.TestCase):
    def test_netz(self):
        def e(netze, vpn="", wlan="", fw=""):
            return erstes(h.regeln_netz(netze, vpn, wlan, fw))
        self.assertEqual(e([]), "Der Rechner ist in keinem Heimnetz")
        self.assertEqual(e([netz("169.254.1.1", "169.254.0.0/16")]), "Der Rechner hat keine Adresse bekommen")
        self.assertEqual(e([netz()]), "")
        self.assertEqual(e([netz()], vpn="wg0"), "Am Rechner ist ein VPN an")
        self.assertEqual(e([netz()], wlan="Hotel Guest"), "Der Rechner ist in einem Gäste-WLAN")
        self.assertEqual(e([netz()], fw="ufw"), "Die Firewall am Rechner lässt das Handy nicht herein")
        beide = h.regeln_netz([netz(), netz("192.168.1.11", name="wlan0")], "", "", "")
        self.assertIn("Der Rechner ist doppelt im selben Netz", [x["name"] for x in beide])
        self.assertEqual(erstes(beide), "")      # allein kein Fehler

    def test_diagnose(self):
        """Jede Stufe, bis zu der das Handy kommt, hat ihre eigene Erklärung; die sicherste gewinnt."""
        stufen = [({"klopf", "falsch", "da"}, []), ({"klopf", "tls"}, []), ({"klopf", "falsch"}, []), ({"klopf"}, ["x"]), (set(), ["x"]), (set(), [])]
        namen = [h.diagnose(*s)["name"] for s in stufen]
        self.assertEqual(len(set(namen)), 6)
        self.assertEqual([h.diagnose(*s)["stand"] for s in stufen], [GUT] + [SCHLECHT] * 5)
        self.assertIn("vermutlich", namen[4])       # ein anderes Gerät könnte gefragt haben

    def test_angaben_nennen_die_wirklichen_anschluesse(self):
        a = f.als_text(h.angaben_netz([netz(), netz("192.168.1.11", name="wlan0")], "192.168.9.5"))
        self.assertIn(f"192.168.9.5 → 192.168.1.10 oder 192.168.1.11: TCP {handyweb.PORTS[0]}–{handyweb.PORTS[-1]}", a)
        for wort in ("0x0806", "MAC-Adresse", "Quellport", "eth0 und wlan0", "keine Portweiterleitung"):
            self.assertIn(wort, a)

    def bluez(self, **g):
        a, p = "/org/bluez/hci0", "/org/bluez/hci0/dev_1"
        o = {a: {iphone.ADAPTER: {"Powered": g.pop("Powered", True)}, iphone.WERBUNG: {}}}
        if g:
            meldet = g.pop("meldet", False)
            o[p] = {iphone.GERAET: {"Paired": True, "Alias": "Omas iPhone", "UUIDs": [iphone.DIENST], **g}}
            o[p + "/service1/char1"] = {iphone.MERKMAL: {"UUID": iphone.ANKUENDIGUNG, "Notifying": meldet}}
        return o

    def test_iphone(self):
        def e(o, sperre="", an=True, rastona=True, stoert=True):
            return erstes(h.regeln_iphone(o, sperre, an, rastona, stoert))
        self.assertEqual(e(None), "Der Dienst für Bluetooth läuft nicht")
        self.assertEqual(e({}), "Dieser Rechner hat kein Bluetooth")
        self.assertEqual(e({}, "taste"), "Bluetooth ist am Gerät gesperrt")
        self.assertEqual(e(self.bluez(Powered=False)), "Bluetooth ist aus")
        self.assertEqual(e(self.bluez()), "Es ist noch kein iPhone gekoppelt")
        self.assertEqual(e(self.bluez(Connected=False)), "Das iPhone ist gerade nicht verbunden")
        self.assertEqual(e(self.bluez(Connected=True)), "Das iPhone teilt seine Mitteilungen noch nicht")
        gut = self.bluez(Connected=True, meldet=True)
        self.assertEqual(e(gut), "")
        self.assertEqual(e(gut, an=False), "Meldungen vom iPhone sind ausgeschaltet")
        self.assertEqual(e(gut, rastona=False), "Rastona läuft gerade nicht")
        self.assertEqual(e(gut, stoert=False), "Am Rechner ist gerade Ruhe eingestellt")
        del gut["/org/bluez/hci0"][iphone.WERBUNG]
        self.assertEqual(e(gut), "Dieses Bluetooth ist sehr alt")

    def test_anderer_rechner(self):
        g = {"id": "a", "name": "PC", "art": "desktop", "nah": True, "gekoppelt": True, "rechner": True}
        self.assertEqual(erstes(h.regeln_rechner(True, [g], False, {"kdeconnect_clipboard": True})), "")
        self.assertEqual(erstes(h.regeln_rechner(True, [g], False, {"kdeconnect_clipboard": False})), "Die Zwischenablage wird nicht geteilt")
        self.assertEqual(erstes(h.regeln_rechner(True, [], False, {})), "Kein anderer Rechner ist zu sehen")
        self.assertIn("lässt diesen Rechner aber nicht herein", erstes(h.regeln_rechner(True, [g | {"nah": False}], False, {}, ["PC"])))
        self.assertIn("nicht erreichbar", erstes(h.regeln_rechner(True, [g | {"nah": False}], False, {})))
        texte = str(h.neutral(h.regeln_netz([], "", "", "ufw") + h.regeln_netz([netz()], "tun0", "Gast", "ufw")))
        self.assertNotRegex(texte, "Handy(?! öffnen)(?!“)")

    def test_android(self):
        g = {"id": "a", "name": "Handy", "gekoppelt": True, "nah": True}
        self.assertEqual(erstes(h.regeln_android(False, None, False, {})), "KDE Connect ist am Rechner noch nicht eingerichtet")
        self.assertEqual(erstes(h.regeln_android(True, None, True, {})), "Ein anderes Programm belegt den Anschluss von KDE Connect")
        self.assertEqual(erstes(h.regeln_android(True, [], False, {})), "Der Rechner sieht kein Handy")
        self.assertIn("noch nicht verbunden", erstes(h.regeln_android(True, [g | {"gekoppelt": False}], False, {})))
        self.assertIn("nicht erreichbar", erstes(h.regeln_android(True, [g | {"nah": False}], False, {})))
        self.assertEqual(erstes(h.regeln_android(True, [g], False, {"kdeconnect_notifications": False})), "Meldungen sind am Rechner abgeschaltet")
        self.assertEqual(erstes(h.regeln_android(True, [g], False, {"kdeconnect_notifications": True})), "")

    def geraet(self, o, name, hersteller, produkt, *teile):
        d = o / name
        d.mkdir()
        (d / "idVendor").write_text(hersteller + "\n")
        (d / "product").write_text(produkt + "\n")
        for i, (klasse, unter, text) in enumerate(teile):
            t = d / f"{name}:1.{i}"
            t.mkdir()
            (t / "bInterfaceClass").write_text(klasse)
            (t / "bInterfaceSubClass").write_text(unter)
            (t / "interface").write_text(text)

    def test_kabel(self):
        with tempfile.TemporaryDirectory() as o:
            o = Path(o)
            self.assertEqual(h.am_usb(o), [])
            self.geraet(o, "1-1", "046d", "Maus", ("03", "01", ""))
            self.geraet(o, "1-2", "04e8", "Samsung-Drucker", ("07", "01", ""))
            self.geraet(o, "1-3", "05ac", "Apple Keyboard", ("03", "01", ""))
            self.assertEqual(h.am_usb(o), [])
            self.geraet(o, "1-4", "18d1", "Pixel", ("ff", "ff", "MTP"))
            self.geraet(o, "1-5", "05ac", "iPhone", ("06", "01", "PTP"))
            self.geraet(o, "1-6", "04e8", "Galaxy", ("0a", "00", ""))
            self.assertEqual([(x["name"], x["apfel"], x["dateien"]) for x in h.am_usb(o)], [("Pixel", False, True), ("iPhone", True, True), ("Galaxy", False, False)])
        alles = {"mtp", "afc", "gphoto2"}

        def e(usb, da=(), kann=alles, mux=True):
            return erstes(h.regeln_kabel(usb, list(da), kann, mux))
        android, apfel = {"name": "Pixel", "apfel": False, "dateien": False}, {"name": "iPhone", "apfel": True, "dateien": True}
        self.assertEqual(e([]), "Der Rechner bemerkt kein Handy am Kabel")
        self.assertEqual(e([android]), "Das Handy lädt nur")
        self.assertEqual(e([android | {"dateien": True}]), "Das Handy ist gesperrt oder noch nicht bereit")
        self.assertEqual(e([android], kann=set()), "Für Handys am Kabel fehlt ein Baustein")
        self.assertEqual(e([apfel]), "Das iPhone vertraut dem Rechner noch nicht")
        self.assertEqual(e([apfel], mux=False), "Für iPhones am Kabel fehlt ein Baustein")
        self.assertEqual(e([apfel], da=["iPhone"]), "")


class Themen(unittest.TestCase):
    def test_internet(self):
        gut = {"name": True, "fest": True, "code": 200, "wohin": "", "uhr": 0, "proxy": "", "tor": False}

        def e(probe=gut, netze=None, weg="eth0", router=True, vpn="", aus=False):
            return erstes(f.regeln_internet([netz()] if netze is None else netze, weg, router, vpn, aus, probe))
        self.assertEqual(e(), "")
        self.assertEqual(e(router=False), "")       # manche Router antworten nie auf Ping
        self.assertEqual(e(netze=[], aus=True), "Das WLAN ist ausgeschaltet")
        self.assertEqual(e(netze=[]), "Der Rechner ist mit keinem Netz verbunden")
        self.assertEqual(e(netze=[netz("169.254.1.1", "169.254.0.0/16")]), "Der Rechner hat vom Router keine Adresse bekommen")
        self.assertEqual(e(weg=""), "Das Netz führt nicht ins Internet")
        nichts = gut | {"name": False, "fest": False, "code": 0}
        self.assertEqual(e(nichts, router=False), "Der Router antwortet nicht")
        self.assertEqual(e(nichts), "Der Router ist da, aber nicht mit dem Internet verbunden")
        self.assertEqual(e(gut | {"name": False, "code": 0}), "Das Internet geht, aber Namen von Webseiten werden nicht gefunden")
        self.assertEqual(e(gut | {"code": 302, "wohin": "http://portal.hotel/login"}), "Dieses WLAN will zuerst eine Anmeldung")
        self.assertEqual(e(gut | {"code": 301, "wohin": "https://example.org/"}), "")
        self.assertEqual(e(gut | {"uhr": -90000}), "Die Uhr am Rechner geht falsch")

    def test_proxy(self):
        def e(**probe):
            return erstes(f.regeln_internet([netz()], "eth0", False, "", False, {"name": False, "fest": False, "code": 0, "wohin": "", "uhr": 0, "proxy": "proxy.schule:3128", "tor": True} | probe))
        self.assertEqual(e(code=200), "")           # Namen und feste Adressen gehen hinter einem Proxy oft nicht; das ist kein Fehler
        self.assertEqual(e(code=301, wohin="https://example.org/"), "")
        self.assertEqual(e(tor=False), "Der eingetragene Proxy antwortet nicht")
        self.assertEqual(e(code=407), "Der Proxy verlangt eine Anmeldung")
        self.assertEqual(e(code=403), "Der Proxy ist da, sperrt aber die Probeseite")
        self.assertEqual(e(code=302, wohin="http://anmeldung.schule/"), "Dieses Netz will zuerst eine Anmeldung")
        self.assertEqual(e(code=502), "Der Proxy ist da, kommt aber selbst nicht ins Internet")
        self.assertEqual(e(proxy="?", tor=False), "Das Internet läuft über einen Proxy, den Rastona nicht prüfen kann")
        self.assertEqual(e(proxy="?", tor=False, name=True, fest=True, code=200), "")

    def test_probe_geht_ueber_den_proxy(self):
        gefragt = []

        class Vermittler(http.server.BaseHTTPRequestHandler):
            def do_HEAD(self):
                gefragt.append((self.path, self.headers["Proxy-Authorization"]))
                self.send_response(200)
                self.end_headers()

            def do_CONNECT(self):
                gefragt.append((self.path, self.headers["Proxy-Authorization"]))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_):
                pass
        d = http.server.HTTPServer(("127.0.0.1", 0), Vermittler)
        threading.Thread(target=d.serve_forever, daemon=True).start()
        self.addCleanup(d.server_close)
        self.addCleanup(d.shutdown)
        with mock.patch.dict(f.os.environ, {"https_proxy": f"http://anna:wort@127.0.0.1:{d.server_port}"}):
            probe = f.probe_internet()
            _, rechner, port, ausweis = f.netzlage.proxy()
        self.assertEqual((probe["code"], probe["proxy"], probe["tor"]), (200, f"127.0.0.1:{d.server_port}", True))      # ohne Kennwort
        self.assertTrue(f.tunnel(rechner, port, ausweis))
        self.assertEqual(gefragt, [("http://example.org/", "Basic YW5uYTp3b3J0"), ("example.org:443", "Basic YW5uYTp3b3J0")])
        self.assertEqual(f.netzlage.zerlege_proxy("socks5://127.0.0.1:1080"), ("", 0, ""))
        self.assertEqual(f.netzlage.zerlege_proxy("direct://"), ("", 0, ""))
        self.assertEqual(f.netzlage.zerlege_proxy("http://a:falsch"), ("", 0, ""))
        for boese in ("$(id).x.test:80", "a;b.x.test:80", "a`id`.x.test:80", "a'b.x.test:80"):
            self.assertEqual(f.netzlage.zerlege_proxy(boese), ("", 0, ""), boese)
        self.assertEqual(f.netzlage.zerlege_proxy("http://[::1]:80")[0], "::1")
        zeile = next(z["befehl"] for z in f.regeln_ki("reden", ("x", ""), "", [], True, False, proxy="$(id).x.test:80") if "HTTPS_PROXY" in str(z.get("befehl")))
        profil = subprocess.run(["sh", "-c", zeile.replace(">> ~/.profile", "")], capture_output=True, text=True).stdout
        self.assertEqual(subprocess.run(["sh", "-c", profil + 'printf %s "$HTTPS_PROXY"'], capture_output=True, text=True).stdout, "http://$(id).x.test:80")

    def test_genannte_felder_gibt_es(self):
        """Wohin ein Rat schickt, das muss in den Einstellungen so heißen."""
        seiten = Path(f.__file__).with_name("daten").joinpath("system.json").read_text("utf-8")
        for name in ("WLAN und Internet", "Für Experten: alles zeigen", "Proxy"):
            self.assertIn(f'"{name}"', seiten)
            self.assertIn(f"„{name}“", Path(f.__file__).read_text("utf-8"))
        self.assertEqual(f.auskunft.Auskunft.FEIN["dns"][1], "Namen auflösen mit")

    def test_ton(self):
        t = {"da": True, "dienst": True, "aus": ("alsa_output.pci", False, 60), "ein": ("alsa_input.pci", False, 80), "ausgaben": 1}
        self.assertEqual(erstes(f.regeln_ton(t)), "")
        self.assertEqual(erstes(f.regeln_ton(t | {"aus": None})), "Der Rechner findet keinen Lautsprecher")
        self.assertEqual(erstes(f.regeln_ton(t | {"aus": None, "dienst": False})), "Der Tondienst läuft nicht")
        self.assertEqual(erstes(f.regeln_ton(t | {"aus": ("a", True, 60)})), "Der Ton ist stumm geschaltet")
        self.assertEqual(erstes(f.regeln_ton(t | {"aus": ("a", False, 0)})), "Der Ton ist ganz leise gestellt")
        self.assertEqual(erstes(f.regeln_ton(t | {"aus": ("alsa_output.hdmi-stereo", False, 60)})), "Der Ton geht gerade an den Bildschirm oder Fernseher")
        self.assertEqual(erstes(f.regeln_mikro(t)), "")
        self.assertEqual(erstes(f.regeln_mikro(t | {"ein": None})), "Der Rechner findet kein Mikrofon")
        self.assertEqual(erstes(f.regeln_mikro(t | {"ein": ("a", True, 60)})), "Das Mikrofon ist stumm geschaltet")

    def test_bluetooth(self):
        o = {"/a": {iphone.ADAPTER: {"Powered": True}}, "/a/1": {iphone.GERAET: {"Paired": True, "Alias": "Kopfhörer", "Connected": True}, "org.bluez.Battery1": {"Percentage": 9}}}
        self.assertEqual(erstes(f.regeln_bluetooth(o, "")), "Der Akku von „Kopfhörer“ ist fast leer")
        o["/a/1"][iphone.GERAET]["Connected"] = False
        self.assertEqual(erstes(f.regeln_bluetooth(o, "")), "„Kopfhörer“ ist gerade nicht verbunden")

    def test_drucker(self):
        def e(*a):
            return erstes(f.regeln_drucker(*a))
        self.assertEqual(e(False, False, [], "", 0, True), "Das Drucksystem fehlt auf diesem Rechner")
        self.assertEqual(e(True, False, [], "", 0, True), "Das Drucksystem läuft nicht")
        self.assertEqual(e(True, True, [], "", 0, True), "Es ist noch kein Drucker eingerichtet")
        self.assertEqual(e(True, True, [("A", "disabled since")], "A", 0, True), "„A“ ist angehalten")
        self.assertEqual(e(True, True, [("A", "is idle")], "A", 3, True), "Es warten noch 3 Druckaufträge")
        self.assertEqual(e(True, True, [("A", "is idle")], "A", 0, True), "")
        self.assertEqual(f.regeln_drucker(True, True, [("a;rm", "disabled")], "", 0, True)[1]["befehl"], "")     # nur harmlose Namen in einen Befehl

    def test_diktat(self):
        m = [{"id": "whisper", "name": "Whisper", "mb": 200, "ram": 1000}]
        gut = [h.p(GUT, "Mikrofon")]
        self.assertEqual(erstes(f.regeln_diktat(None, m, "whisper", True, gut, 8000, 1 << 40)), "")
        self.assertEqual(erstes(f.regeln_diktat(None, m, "whisper", False, gut, 8000, 1 << 40)), "Die Spracherkennung ist noch nicht geladen")
        self.assertEqual(erstes(f.regeln_diktat(None, m, "whisper", True, gut, 500, 1 << 40)), "Der Arbeitsspeicher ist knapp")
        self.assertEqual(erstes(f.regeln_diktat(None, [], "", False, gut, 500, 0)), "Auf diesem Rechner läuft die Spracherkennung nicht")

    def test_diktat_weggelassen(self):
        for ohne, werte, grund in (({"diktat"}, {}, "Diktieren wurde beim Einrichten abgewählt"), (set(), {"diktat.an": False}, "Diktieren ist ausgeschaltet")):
            with mock.patch.object(f.system, "abgewaehlt", return_value=ohne), mock.patch.object(f.einstellungen, "Einstellungen", return_value={"system": werte}):
                self.assertEqual(erstes(f.suche_diktat()), grund)

    def test_windows(self):
        self.assertEqual(erstes(f.regeln_windows(False, True, {64}, True, 1 << 40)), "Auf diesem Prozessor laufen Windows-Programme nicht")
        self.assertEqual(erstes(f.regeln_windows(True, False, set(), False, 1 << 40)), "Der Helfer für Windows-Programme fehlt noch")
        self.assertEqual(erstes(f.regeln_windows(True, True, {64}, True, 1 << 40)), "Alte Programme mit 32 Bit laufen noch nicht")
        self.assertEqual(erstes(f.regeln_windows(True, True, {32, 64}, True, 1 << 40)), "")

    def test_backup(self):
        z, jetzt = [{"id": "a", "name": "Platte"}], time.time()

        def e(stand, da=True, ziele=z):
            return erstes(f.regeln_backup(True, ziele, stand, "tag", lambda _z: da, jetzt))
        self.assertEqual(e({}, ziele=[]), "Es ist noch kein Backup eingerichtet")
        self.assertEqual(e({}), "Auf „Platte“ wurde noch nie gesichert")
        self.assertEqual(e({"a": {"ergebnis": "gut", "zeit": jetzt - 60}}), "")
        self.assertEqual(e({"a": {"ergebnis": "gut", "zeit": jetzt - 60}}, da=False), "„Platte“ ist gerade nicht angeschlossen")
        self.assertIn("20 Tage alt", e({"a": {"ergebnis": "gut", "zeit": jetzt - 20 * 86400}}))
        self.assertIn("nicht geklappt", e({"a": {"ergebnis": "fehler", "zeit": jetzt, "text": "Platte voll."}}))

    def test_ki(self):
        def e(stufe="reden", helfer=("Helfer", ""), kasten="", ordner=(), netz=True, **mehr):
            return erstes(f.regeln_ki(stufe, helfer, kasten, ordner, None, netz, **mehr))
        self.assertEqual(e(), "")
        self.assertEqual(e("aus"), "Die KI ist ausgeschaltet")
        self.assertEqual(e(helfer=("", "fehlt")), "Der KI-Helfer fehlt noch")
        self.assertEqual(e(kasten="AppArmor"), "Die Absperrung für den Helfer geht nicht")
        self.assertEqual(e("alles", kasten="AppArmor"), "")       # dort gibt es keine Absperrung
        self.assertEqual(e(netz=False), "Der Rechner ist nicht im Internet")
        self.assertEqual(e(netz=False, proxy="proxy.schule:3128"), "Der KI-Helfer kennt den Proxy nicht")
        self.assertEqual(e(netz=True, proxy="proxy.schule:3128"), "")
        self.assertEqual(e("aus", hoechstens="aus"), "Die KI ist auf diesem Rechner nicht erlaubt")
        self.assertIn("Nur reden", e("aus", hoechstens="reden"))
        self.assertEqual(e(gesperrt=["example.com:443"]), "Rastona hat Internetadressen abgelehnt")

    def test_server(self):
        namen = {k: f.regel_server("nas", "nas.local", 22, k)["name"] for k in ("", "name", "zu", "still")}
        self.assertEqual(len(set(namen.values())), 4)
        with mock.patch.object(f.server, "liste", return_value=[]):
            self.assertEqual(f.suche_server("", "-oProxyCommand=x")[0]["stand"], INFO)     # nie ein Schalter für ssh

    def test_laufwerk(self):
        self.assertEqual(erstes(f.regeln_laufwerk(None, "nas", [], True)), "„nas“ bietet keinen Ordner an oder antwortet nicht")
        self.assertEqual(erstes(f.regeln_laufwerk(None, "nas", [], False)), "Den Namen „nas“ kennt niemand")
        self.assertEqual(erstes(f.regeln_laufwerk(None, "nas", [443], True)), "„nas“ hat nur eine Webseite")
        self.assertEqual(erstes(f.regeln_laufwerk(None, "nas", [445, 443], True)), "")
        self.assertIn("smb://nas", f.regeln_laufwerk(None, "nas", [445], True)[1]["text"])

    def test_nur_einer_hoert_zu(self):
        """Die Übersicht nennt nur „Handy“ und die Fernhilfe (RustDesk, ein fremdes Programm) als Funktionen, die Verbindungen annehmen. Das muss auch im Programm so sein."""
        lauscher = {p.name for p in (WURZEL / "rastona").glob("*.py") if re.search(r"HTTPServer|\.listen\(|create_server|SocketService|TCPServer", p.read_text("utf-8"))}
        self.assertLessEqual(lauscher, {"handyweb.py", "ki.py", "hausdienst.py"})
        self.assertEqual(re.findall(r"HTTPServer\((.*?),", (WURZEL / "rastona/hausdienst.py").read_text("utf-8")), ['("127.0.0.1"'])      # Rückweg der Anmeldung im Browser, nur von diesem Rechner aus
        self.assertNotRegex((WURZEL / "rastona/ki.py").read_text("utf-8"), r"AF_INET")       # nur Sockets auf der Platte
        self.assertEqual({z[0] for z in f.ANSCHLUESSE if z[1] == "herein" and "RustDesk" not in z[3]}, {"handy"})
        self.assertEqual({z[0] for z in f.ANSCHLUESSE}, {t[0] for t in f.THEMEN})

    def test_knoepfe_fuehren_irgendwohin(self):
        from rastona import regelung, tasten
        seiten = {s["id"] for s in regelung.SEITEN} if hasattr(regelung, "SEITEN") else set(re.findall(r'^\s*{"id": "(\w+)", "gruppe"', (WURZEL / "rastona/daten/system.json").read_text("utf-8"), re.M))
        text = "".join((WURZEL / "rastona" / d).read_text("utf-8") for d in ("fehlersuche.py", "handyhilfe.py"))
        for s in re.findall(r'"einstellungen-(\w+)"', text):
            self.assertIn(s, seiten)
        for t in re.findall(r'\["fehlersuche", "(\w+)"\]', text):
            self.assertTrue(f.thema(t))
        aktionen = {k for k, _ in (z for g in tasten.AKTIONEN for z in (g[1] if isinstance(g[1], (list, tuple)) else [g]))}
        self.assertIn("fehlersuche", aktionen)

    def test_im_terminal(self):
        def lauf(*a):
            with redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehl, mock.patch.dict(os.environ, DISPLAY=""):
                code = f.main(list(a))
            return code, aus.getvalue() + fehl.getvalue()
        self.assertIn("TCP 1717–1738", lauf("ports")[1])
        self.assertIn("drucker", lauf("hilfe")[1])
        self.assertEqual(lauf("quatsch")[0], 1)
        self.assertEqual(lauf("handy", "quatsch")[0], 1)
        self.assertIn("Angaben für Experten", lauf("handy", "kabel", "--text")[1])


if __name__ == "__main__":
    unittest.main()
