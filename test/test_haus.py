"""„Mein Zuhause“: Adressen, WebSocket, Übersetzung der Zustände und der ganze Dienst gegen ein nachgebautes Home Assistant."""
import base64
import hashlib
import http.server
import json
import os
import queue
import struct
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import hausdienst, hausdinge, hausnetz, hausrede  # noqa: E402
from rastona.hausnetz import Abgewiesen, Fehler, Fremd, Ziel  # noqa: E402

DATEN = Path(__file__).resolve().parent.parent / "rastona" / "daten"
PNG = b"\x89PNG\r\n\x1a\n" + bytes(20)
JPG = b"\xff\xd8\xff\xe0" + bytes(20) + b"\xff\xd9"
SAUGER = {"s": "docked", "a": {"friendly_name": "Robbi", "supported_features": 4 | 8 | 16 | 32 | 512 | 8192 | 16384, "fan_speed": "quiet", "fan_speed_list": ["quiet", "turbo"]}, "lc": 1000}
LICHT = {"s": "on", "a": {"friendly_name": "Stehlampe", "brightness": 128, "supported_color_modes": ["brightness"], "color_mode": "brightness"}, "lc": 1000}


class Tresor:
    """Ein Schlüsselbund im Arbeitsspeicher"""
    inhalt = {}

    def __init__(self, fragen=False):
        pass

    def lies(self, konto):
        return dict(self.inhalt.get(konto) or {})

    def schreibe(self, konto, name, werte):
        self.inhalt[konto] = dict(werte)

    def vergiss(self, konto):
        self.inhalt.pop(konto, None)


class Nachbau(http.server.ThreadingHTTPServer):
    """So viel Home Assistant, wie das Widget braucht"""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Anfrage)
        self.adresse = f"http://127.0.0.1:{self.server_port}"
        self.zugang, self.auffrischung, self.probe = "zugang-1", "auffrischung-1", None
        self.dienste, self.webhooks, self.fremde, self.leitungen = [], [], [], []
        self.reden, self.zweiwege, self.lehnt_ab = [], True, False
        self.geloescht, self.strom, self.zuschauer = False, True, 0
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, *_):
        pass


class Anfrage(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def antworte(self, code, ding, art="application/json"):
        daten = ding if isinstance(ding, bytes) else json.dumps(ding).encode()
        self.send_response(code)
        self.send_header("Content-Type", art)
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def erlaubt(self):
        return self.headers.get("Authorization") == "Bearer " + self.server.zugang

    def do_GET(self):
        weg = self.path.split("?")[0]
        if weg == "/api/websocket":
            return self.websocket()
        if weg == "/api/":
            return self.antworte(200, {}) if self.erlaubt() else self.antworte(401, b"401: Unauthorized", "text/plain")
        if weg == "/api/config":
            return self.antworte(200, {"location_name": "Beispielhaus", "external_url": "https://haus.example.org"}) if self.erlaubt() else self.antworte(401, b"")
        if weg == "/static/mdi/iconMetadata.json":
            return self.antworte(200, {"version": "7", "parts": [{"file": "aa"}, {"start": "lamp", "file": "bb"}]})
        if weg in ("/static/mdi/aa.json", "/static/mdi/bb.json"):
            return self.antworte(200, {"lightbulb": "M1 1z", "robot-vacuum": "M2 2z", "floor-plan": "<script>"})
        if weg == "/api/image_proxy/image.karte":
            return self.antworte(200, PNG, "image/png") if self.erlaubt() else self.antworte(401, b"")
        if weg == "/api/camera_proxy/camera.tuer":
            return self.antworte(200, JPG, "image/jpeg") if self.erlaubt() else self.antworte(401, b"")
        if weg == "/api/camera_proxy_stream/camera.tuer" and self.server.strom:
            return self.stroeme() if self.erlaubt() else self.antworte(401, b"")
        self.antworte(404, {})

    def stroeme(self):
        """So liefert Home Assistant ein Livebild: in Stücken, mit einem Trenner vor jedem Bild."""
        self.server.zuschauer += 1
        try:
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=--frameboundary")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for nr in range(400):
                teil = b"--frameboundary\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % (len(JPG) + 2) + JPG[:-2] + bytes([nr % 200, 1]) + JPG[-2:] + b"\r\n"
                for stueck in (teil[:50], teil[50:]):
                    self.wfile.write(b"%x\r\n" % len(stueck) + stueck + b"\r\n")
                self.wfile.flush()
                time.sleep(.02)
        finally:
            self.server.zuschauer -= 1

    def do_POST(self):
        roh = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        h = self.server
        if self.path.startswith("/auth/"):
            f = dict(urllib.parse.parse_qsl(roh.decode()))
            if self.path == "/auth/revoke":
                h.auffrischung = None
                return self.antworte(200, {})
            if f.get("grant_type") == "authorization_code":
                gut = f.get("code") == "code-1" and base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).rstrip(b"=").decode() == h.probe
                return self.antworte(200, {"access_token": h.zugang, "refresh_token": h.auffrischung, "expires_in": 1800}) if gut else self.antworte(400, {})
            return self.antworte(200, {"access_token": h.zugang, "expires_in": 1800}) if h.auffrischung and f.get("refresh_token") == h.auffrischung else self.antworte(400, {"error": "invalid_grant"})
        a = json.loads(roh)
        if self.path == "/api/mobile_app/registrations":
            return self.antworte(201, {"webhook_id": "haken-1"}) if self.erlaubt() else self.antworte(401, b"")
        if self.path == "/api/webhook/haken-1":
            if h.geloescht:
                return self.antworte(410, b"")
            h.webhooks.append(a)
            return self.antworte(201 if a["type"] == "register_sensor" else 200, {"success": True} if a["type"] == "register_sensor" else {s["unique_id"]: {"success": True} for s in a["data"]} if isinstance(a["data"], list) else {})
        self.antworte(404, {})

    # ---- WebSocket
    def sag(self, ding):
        d = json.dumps(ding).encode()
        self.connection.sendall(b"\x81" + (bytes([len(d)]) if len(d) < 126 else b"\x7e" + struct.pack(">H", len(d)) if len(d) < 65536 else b"\x7f" + struct.pack(">Q", len(d))) + d)

    def hoere(self):
        k = self.rfile.read(2)
        if len(k) < 2 or k[0] & 15 == 8:
            return None
        n = k[1] & 127
        n = struct.unpack(">H", self.rfile.read(2))[0] if n == 126 else struct.unpack(">Q", self.rfile.read(8))[0] if n == 127 else n
        assert k[1] & 128, "Der Client muss verschleiern"
        maske = self.rfile.read(4)
        return json.loads(bytes(b ^ maske[i % 4] for i, b in enumerate(self.rfile.read(n))))

    def websocket(self):
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", base64.b64encode(hashlib.sha1((self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode())
        self.end_headers()
        self.close_connection = True
        self.sag({"type": "auth_required"})
        if self.hoere() != {"type": "auth", "access_token": self.server.zugang}:
            return self.sag({"type": "auth_invalid"})
        self.sag({"type": "auth_ok"})
        self.server.leitungen.append(self)
        while (a := self.hoere()) is not None:
            art, nr = a["type"], a["id"]
            erg = {"get_config": {"location_name": "Beispielhaus"},
                   "config/entity_registry/list_for_display": {"entities": [{"ei": "vacuum.robbi", "di": "g1"}, {"ei": "sensor.robbi_akku", "di": "g1"}, {"ei": "light.steh", "ai": "wohnen"}]},
                   "config/device_registry/list": [{"id": "g1", "area_id": "flur", "name": "Robbi"}],
                   "config/area_registry/list": [{"area_id": "flur", "name": "Flur"}, {"area_id": "wohnen", "name": "Wohnzimmer"}],
                   "config/entity_registry/get_entries": {"vacuum.robbi": {"options": {"vacuum": {"area_mapping": {"wohnen": ["2"], "flur": []}}}}}}.get(art, {})
            if art == "call_service":
                self.server.dienste.append(a)
                if a["service"] == "toggle":
                    self.sag({"id": nr, "type": "result", "success": False, "error": {"message": "Lampe klemmt"}})
                    continue
            if art == "camera/capabilities":
                erg = {"frontend_stream_types": ["web_rtc"], "two_way_audio": self.server.zweiwege}
            if art == "camera/webrtc/get_client_config":
                erg = {"configuration": {"iceServers": []}, "dataChannel": "kanal"}
            if art.startswith("camera/webrtc/") or art == "unsubscribe_events":
                self.server.reden.append(a)
            if art == "ping":
                self.sag({"id": nr, "type": "pong"})
                continue
            self.sag({"id": nr, "type": "result", "success": True, "result": erg})
            if art == "camera/webrtc/offer":
                for e in ({"type": "session", "session_id": "s1"}, {"type": "answer", "answer": "v=0"}, {"type": "candidate", "candidate": {"candidate": "candidate:1", "sdpMLineIndex": 0}}):
                    self.sag({"id": nr, "type": "event", "event": e})
                if self.server.lehnt_ab:
                    self.sag({"id": nr, "type": "event", "event": {"type": "error", "code": "x", "message": "belegt"}})
            if art == "subscribe_entities":
                self.abo = nr
                self.sag({"id": nr, "type": "event", "event": {"a": {"vacuum.robbi": SAUGER, "light.steh": LICHT, "sensor.robbi_akku": {"s": "80", "a": {"device_class": "battery", "unit_of_measurement": "%"}, "lc": 1000},
                                                                      "camera.tuer": {"s": "idle", "a": {"friendly_name": "Haustür", "entity_picture": "/api/camera_proxy/camera.tuer?token=x"}, "lc": 1000},
                                                                      "image.karte": {"s": "2026", "a": {"entity_picture": "/api/image_proxy/image.karte?token=x"}, "lc": 1000}}}})
            if art == "mobile_app/push_notification_channel":
                for text in ("command_screen_off", "Die Wäsche ist fertig."):
                    self.sag({"id": nr, "type": "event", "event": {"message": text, "title": "Keller", "hass_confirm_id": "c1", "data": {"actions": [{"action": "OK", "title": "Gut"}, {"action": "URI", "title": "Auf", "uri": "file:///etc/passwd"}]}}})


class Netz(unittest.TestCase):
    def test_adressen(self):
        self.assertEqual(hausnetz.adressen("homeassistant.local"), ["http://homeassistant.local:8123", "https://homeassistant.local:8123"])
        self.assertEqual(hausnetz.adressen("192.168.1.5")[0], "http://192.168.1.5:8123")
        self.assertEqual(hausnetz.adressen("haus.example.org")[0], "https://haus.example.org")
        self.assertEqual(hausnetz.adressen(" https://haus.example.org/lovelace/0/ "), ["https://haus.example.org"])
        for falsch in ("", "ftp://haus", "http://ich:geheim@haus", "zwei Worte", "http://haus:999999"):
            with self.assertRaises(Fehler, msg=falsch):
                hausnetz.adressen(falsch)

    def test_heimnetz(self):
        for ip, ja in (("192.168.1.1", True), ("10.0.0.1", True), ("100.70.1.1", True), ("fd00::1", True), ("fe80::1%eth0", True), ("::ffff:192.168.1.1", True), ("8.8.8.8", False), ("::ffff:8.8.8.8", False), ("0.0.0.0", False)):
            self.assertEqual(hausnetz.im_heimnetz(ip), ja, ip)

    def test_unverschluesselt_nur_im_eigenen_netz(self):
        z = Ziel("http://192.168.1.5:8123", ["zuhause"])
        with mock.patch.object(hausnetz, "netzkennung", return_value="anderes"), mock.patch.object(hausnetz.socket, "getaddrinfo") as frage:
            with self.assertRaises(Fremd):
                z.stecker()
            frage.assert_not_called()
        with mock.patch.object(hausnetz, "netzkennung", return_value=""), self.assertRaises(Fremd):
            z.stecker()

    def test_unverschluesselt_nie_ins_internet(self):
        with mock.patch.object(hausnetz.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("8.8.8.8", 8123))]), mock.patch.object(hausnetz.socket, "socket") as steck:
            with self.assertRaises(Fehler):
                Ziel("http://haus.example.org:8123").stecker()
            steck.assert_not_called()

    def test_avahi(self):
        zeile = '=;eth0;IPv4;Haus;_home-assistant._tcp;local;haus.local;192.168.1.7;8123;"internal_url=http://haus.local:8123" "version=2026.12"'
        self.assertEqual(hausnetz.aus_avahi(zeile + "\n+;eth0;IPv4;Haus;x;local\n"), ["http://haus.local:8123", "http://192.168.1.7:8123"])


class Dinge(unittest.TestCase):
    def haus(self, **zustand):
        h = hausdinge.Haus("de")
        h.nimm({"a": {k.replace("__", "."): v for k, v in zustand.items()}})
        return h

    def test_licht(self):
        h = self.haus(light__steh=LICHT)
        d = h.ding("light.steh")
        self.assertEqual((d["name"], d["an"], d["fuellung"], d["text"], d["haupt"][:2]), ("Stehlampe", True, 50, "50\u202f%", ["light", "turn_off"]))
        self.assertEqual(d["schieb"]["ruf"][1], "turn_on")

    def test_aenderung_kommt_verkuerzt(self):
        h = self.haus(light__steh=LICHT)
        neu, weg = h.nimm({"c": {"light.steh": {"+": {"s": "off", "a": {"brightness": None}}}}})
        self.assertEqual((neu, weg), ({"light.steh"}, set()))
        self.assertFalse(h.ding("light.steh")["an"])
        self.assertEqual(h.nimm({"r": ["light.steh"]})[1], {"light.steh"})
        self.assertFalse(h.ding("light.steh")["da"])

    def test_heikles_geht_nicht_mit_einem_klick(self):
        h = self.haus(lock__tuer={"s": "locked", "a": {}, "lc": 1}, cover__garage={"s": "closed", "a": {"device_class": "garage", "supported_features": 15}, "lc": 1},
                      alarm_control_panel__haus={"s": "armed_away", "a": {}, "lc": 1}, cover__rollo={"s": "closed", "a": {"device_class": "shutter", "supported_features": 15}, "lc": 1})
        for k in ("lock.tuer", "cover.garage", "alarm_control_panel.haus"):
            self.assertIsNone(h.haupt(k), k)
        self.assertEqual(h.haupt("cover.rollo")[1], "open_cover")

    def test_sauger(self):
        h = self.haus(vacuum__robbi=SAUGER)
        h.raeume = [{"id": "kueche", "name": "Küche"}, {"id": "bad", "name": "Bad"}]
        h.zuordnung["vacuum.robbi"] = ["kueche"]
        d = h.ding("vacuum.robbi")
        self.assertEqual([r["name"] for r in d["sauger"]["raeume"]], ["Küche"])
        self.assertIsNone(d["haupt"])

    def test_alle_bereiche_ohne_angaben(self):
        """Fremde Integrationen lassen gern etwas weg oder schicken Unsinn: Daran darf nichts scheitern."""
        for b in hausdinge.RANG:
            for s in ("on", "off", "unknown", "unavailable", "", "12.5", "nan", "Ä" * 300):
                for a in ({}, {"supported_features": 2 ** 31 - 1}, {"supported_features": None, "friendly_name": None, "icon": 5, "brightness": "hell", "hs_color": [None], "options": None, "min": None, "max": "x", "entity_picture": 7, "current_position": [], "fan_speed_list": "abc"}):
                    h = self.haus(**{f"{b}__x": {"s": s, "a": a, "lc": 1}})
                    json.dumps([h.ding(f"{b}.x"), h.liste(), h.ueberblick()], allow_nan=False)

    def test_einzelbilder(self):
        """Trenner, die anders heißen als angekündigt, und Bilder, in denen die Endmarke schon vorher vorkommt"""
        bild = b"\xff\xd8\xff\xe1" + b"klein\xff\xd9" + bytes(9) + b"\xff\xd9"
        strom = b"".join(b"\r\n----grenze\r\nContent-Type: image/jpeg\r\n\r\n" + bild for _ in range(3)) + b"\r\n----grenze"
        for n in (1, 7, 1000):
            stuecke = [strom[i:i + n] for i in range(0, len(strom), n)] + [b""]
            self.assertEqual(list(hausnetz.einzelbilder(iter(stuecke).__next__, '"--grenze"', 9999)), [bild] * 3)
        with self.assertRaises(Fehler):
            list(hausnetz.einzelbilder(lambda: bytes(1000), "x", 5000))

    def test_kameras(self):
        h = hausdinge.Haus("de")
        bild = {"entity_picture": "/x"}
        h.nimm({"a": {"vacuum.robbi": SAUGER, "camera.robbi_map": {"s": "idle", "a": dict(bild), "lc": 1}, "camera.garten": {"s": "idle", "a": dict(bild), "lc": 1}, "camera.ohne": {"s": "idle", "a": {}, "lc": 1}}})
        self.assertEqual(h.kameras(), ["camera.garten"])
        self.assertIn("camera.garten", h.vorschlag())

    def test_licht_an_der_kamera(self):
        def licht(**mehr):
            h = hausdinge.Haus("de")
            h.nimm({"a": {"camera.tor": {"s": "idle", "a": {"entity_picture": "/x"}, "lc": 1}, **{k.replace("__", "."): {"s": "off", "a": {}, "lc": 1} for k in mehr}}})
            h.eintrag = {"camera.tor": {"ei": "camera.tor", "di": "g"}, **{k.replace("__", "."): {"ei": k, **e} for k, e in mehr.items()}}
            return h.ding("camera.tor")["licht"]
        self.assertEqual(licht(light__tor_floodlight={"di": "g"}, light__tor_status_led={"di": "g", "ec": 0}), {"id": "light.tor_floodlight", "an": False, "ruf": ["light", "turn_on", "", {}]})
        self.assertEqual(licht(light__tor={"di": "g"})["id"], "light.tor")
        self.assertEqual(licht(switch__tor_x={"di": "g", "ec": 0, "tk": "white_light_switch"})["id"], "switch.tor_x")
        self.assertIsNone(licht(light__tor_infrared={"di": "g"}, switch__tor_ton={"di": "g"}, light__flur={"di": "anderes"}, light__tor_led={"di": "g", "ec": 0}))

    def test_angebot_und_antwort(self):
        rohr = "v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111 0\r\na=mid:0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=mid:1\r\n"
        ton, bild = hausrede.mit_kennung(rohr, 77).split("m=video")
        self.assertIn("a=ssrc:77 cname:rastona\r\n", ton)
        self.assertNotIn("ssrc", bild)
        ohne_bild = hausrede.mit_kennung("v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 0\r\n", 5)
        self.assertTrue(ohne_bild.endswith("msid:rastona ton\r\n"))
        def antwort(zeile, richtung="sendrecv"):
            return hausrede.vereinbart(f"v=0\r\n{zeile}\r\na=rtpmap:97 opus/48000/2\r\na={richtung}\r\n")
        self.assertEqual(antwort("m=audio 9 UDP/TLS/RTP/SAVPF 97 0"), ("OPUS", 97))
        self.assertEqual(antwort("m=audio 9 UDP/TLS/RTP/SAVPF 9 8", "recvonly"), ("PCMA", 8))
        self.assertIsNone(antwort("m=audio 9 UDP/TLS/RTP/SAVPF 97", "sendonly"))
        self.assertIsNone(antwort("m=audio 0 UDP/TLS/RTP/SAVPF 97"))
        self.assertIsNone(antwort("m=video 9 UDP/TLS/RTP/SAVPF 97"))

    def test_helfer_im_netz(self):
        self.assertEqual(hausrede.helfer([{"urls": ["stun:a.b:80", "stun:c.d:3478"]}, {"urls": "turn:e.f:3478?transport=udp", "username": "n@x", "credential": "g/h"}, {"urls": "turn:ohne.zugang"}, {"urls": "http://x"}]),
                         ("stun://a.b:80", ["turn://n%40x:g%2Fh@e.f:3478?transport=udp"]))
        self.assertEqual(hausrede.helfer(None), ("", []))

    def test_verlauf(self):
        p = hausdinge.verlauf([{"s": str(i % 50), "lu": i} for i in range(5000)])
        self.assertLessEqual(len(p), 130)
        self.assertEqual({min(w for _, w in p), max(w for _, w in p)}, {0, 49})
        self.assertEqual(hausdinge.verlauf([{"s": "unavailable", "lu": 1}, {"s": "3", "lu": 2}]), [[2, 3]])


class Dienst(unittest.TestCase):
    def setUp(self):
        self.h = Nachbau()
        self.addCleanup(self.h.server_close)
        self.addCleanup(self.h.shutdown)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        Tresor.inhalt = {"haus": {"art": "browser", "auffrischung": "auffrischung-1", "kennung": "http://127.0.0.1:1/", "adresse": self.h.adresse, "aussen": ""}}
        for p in (mock.patch.object(hausdienst.tresor, "Tresor", Tresor), mock.patch.object(hausdienst, "bilderordner", return_value=Path(self.tmp.name) / "haus"), mock.patch.object(hausdienst, "liveordner", return_value=Path(self.tmp.name) / "live"), mock.patch.object(hausdienst, "netzkennung", return_value="netz1")):
            p.start()
            self.addCleanup(p.stop)

    def starte(self, **mehr):
        self.aus, (lies, self.schreib) = queue.Queue(), os.pipe()
        self.faden = threading.Thread(target=lambda: hausdienst.Dienst(self.aus.put).laufe(lies), daemon=True)
        self.faden.start()
        self.addCleanup(self.beende)
        self.tu(tu="an", sprache="de", netze=[], **mehr)

    def beende(self):
        if self.schreib is not None:
            os.close(self.schreib)
            self.schreib = None
            self.faden.join(5)

    def tu(self, **b):
        os.write(self.schreib, json.dumps(b).encode() + b"\n")

    def bis(self, passt, frist=8):
        """Die erste Ausgabe, auf die das zutrifft"""
        ende = time.monotonic() + frist
        gesehen = []
        while (rest := ende - time.monotonic()) > 0:
            try:
                a = self.aus.get(timeout=rest)
            except queue.Empty:
                break
            if passt(a):
                return a
            gesehen.append(a)
        self.fail(f"kam nicht; gesehen: {str(gesehen)[:1500]}")

    def an(self):
        self.starte()
        self.bis(lambda a: a.get("lage") == "an")

    def test_zustaende_bilder_zeichen(self):
        self.starte()
        self.tu(tu="schau", ids=["vacuum.robbi", "image.karte"], eilig=[])
        name, sauger, z, bild = "", {}, {}, None

        def alles(a):
            nonlocal name, sauger, bild
            name = a.get("name") or name
            sauger = a.get("dinge", {}).get("vacuum.robbi") or sauger
            z.update(a.get("zeichen", {}))
            bild = a.get("datei") or bild
            return name and bild and z and sauger.get("sauger", {}).get("raeume")
        self.bis(alles)
        self.assertEqual((name, sauger["raumname"], [r["name"] for r in sauger["sauger"]["raeume"]]), ("Beispielhaus", "Flur", ["Wohnzimmer"]))
        self.assertEqual(z.get("lightbulb"), "M1 1z")
        self.assertNotIn("floor-plan", z)       # kein Pfad, sondern Markup
        self.assertEqual(Path(bild).read_bytes(), PNG)

    def test_kamera_live(self):
        self.an()
        self.tu(tu="schau", ids=["camera.tuer"], eilig=["camera.tuer"], live=["camera.tuer"])
        bilder = []
        for _ in range(4):
            datei = Path(self.bis(lambda a: a["art"] == "live" and a["datei"])["datei"])
            bilder.append(datei.read_bytes())
        self.assertEqual(len(set(bilder)), 4)
        self.assertTrue(all(b.startswith(b"\xff\xd8\xff") and b.endswith(b"\xff\xd9") for b in bilder))
        self.assertEqual(datei.parent.stat().st_mode & 0o777, 0o700)
        self.assertLessEqual(len(list(datei.parent.iterdir())), 5)      # Alte Bilder bleiben nicht liegen.
        # Sieht niemand mehr hin, endet der Strom, und die Dateien sind weg.
        self.tu(tu="schau", ids=[], eilig=[], live=[])
        self.bis(lambda a: a["art"] == "live" and a["datei"] == "")
        ende = time.monotonic() + 5
        while (self.h.zuschauer or list(datei.parent.iterdir())) and time.monotonic() < ende:
            time.sleep(.05)
        self.assertEqual((self.h.zuschauer, list(datei.parent.iterdir())), (0, []))

    def test_kamera_ohne_livebild(self):
        self.h.strom = False
        self.an()
        self.tu(tu="schau", ids=["camera.tuer"], eilig=["camera.tuer"], live=["camera.tuer"])
        a = self.bis(lambda a: a["art"] == "bild")
        self.assertEqual(Path(a["datei"]).read_bytes(), JPG)

    def test_sprechen_nur_wenn_die_kamera_es_kann(self):
        for kann in (True, False):
            self.h.zweiwege = kann
            self.an()
            self.tu(tu="schau", ids=["camera.tuer"], eilig=[], live=[])
            self.bis(lambda a: a["art"] == "dinge" and a["dinge"].get("camera.tuer", {}).get("sprechen") is kann)
            self.beende()

    def test_gespraech(self):
        self.an()
        self.tu(tu="rede", id="camera.tuer")
        self.assertEqual(self.bis(lambda a: a["art"] == "rede")["kanal"], "kanal")
        self.tu(tu="rede_kandidat", candidate="candidate:frueh", sdpMLineIndex=0)       # wartet auf die Sitzung
        self.tu(tu="rede_angebot", sdp="v=0 angebot")
        self.assertEqual([self.bis(lambda a: a["art"] == "rede")["was"] for _ in range(2)], ["antwort", "kandidat"])
        self.tu(tu="rede_kandidat", candidate="candidate:spaet", sdpMLineIndex=0)
        self.tu(tu="rede_aus")
        self.tu(tu="verlauf", id="sensor.robbi_akku")       # danach ist alles davor angekommen
        self.bis(lambda a: a["art"] == "verlauf")
        angebot = next(a for a in self.h.reden if a["type"] == "camera/webrtc/offer")
        self.assertEqual((angebot["entity_id"], angebot["offer"]), ("camera.tuer", "v=0 angebot"))
        self.assertEqual([(a["session_id"], a["candidate"]["candidate"]) for a in self.h.reden if a["type"] == "camera/webrtc/candidate"], [("s1", "candidate:frueh"), ("s1", "candidate:spaet")])
        self.assertEqual([a["subscription"] for a in self.h.reden if a["type"] == "unsubscribe_events"], [angebot["id"]])

    def test_kamera_lehnt_das_gespraech_ab(self):
        self.h.lehnt_ab = True
        self.an()
        self.tu(tu="rede", id="camera.tuer")
        self.tu(tu="rede_angebot", sdp="v=0")
        self.assertEqual(self.bis(lambda a: a["art"] == "rede" and a["was"] == "fehler")["text"], "belegt")

    def test_der_fruehere_termin_gilt(self):
        d = hausdienst.Dienst(lambda _a: None)
        d.bald("bilder", 30)
        d.bald("bilder", .05)
        self.assertLess(d.faellig["bilder"], hausdienst.uhr() + 1)

    def test_schalten(self):
        self.an()
        self.tu(tu="ruf", bereich="light", dienst="turn_on", ziel="light.steh", daten={"brightness_pct": 40})
        self.bis(lambda a: a["art"] == "getan" and a["id"] == "light.steh")
        self.assertEqual({k: v for k, v in self.h.dienste[-1].items() if k != "id"}, {"type": "call_service", "domain": "light", "service": "turn_on", "service_data": {"brightness_pct": 40}, "target": {"entity_id": "light.steh"}})
        self.tu(tu="ruf", bereich="light", dienst="toggle", ziel="light.steh", daten={})
        self.assertEqual(self.bis(lambda a: a["art"] == "fehler")["text"], "Lampe klemmt")

    def test_verbotene_dienste(self):
        self.an()
        for b, d in (("homeassistant", "restart"), ("shell_command", "x"), ("light", "../x"), ("hassio", "host_shutdown")):
            self.tu(tu="ruf", bereich=b, dienst=d, ziel="", daten={})
            self.bis(lambda a: a["art"] == "fehler")
        self.assertEqual(self.h.dienste, [])

    def test_abriss_und_wiederkehr(self):
        self.an()
        with mock.patch.object(hausdienst, "PAUSEN", (.2,)):
            self.h.leitungen[-1].connection.shutdown(2)
            self.bis(lambda a: a.get("lage") == "aus")
            self.bis(lambda a: a.get("lage") == "an")

    def test_zugang_entzogen(self):
        self.h.auffrischung = "eine andere"
        self.starte()
        self.bis(lambda a: a.get("lage") == "anmelden")

    def test_fremdes_netz(self):
        Tresor.inhalt["haus"]["adresse"] = "http://192.168.99.99:8123"
        with mock.patch.object(hausnetz, "netzkennung", return_value="fremd"):
            self.starte()
            self.bis(lambda a: a.get("lage") == "fremd")

    def test_rechner_meldet(self):
        self.an()
        f = [{"unique_id": "an", "type": "binary_sensor", "name": "An", "state": True, "icon": "mdi:laptop"}]
        ich = {"kennung": "k", "fassung": "1", "name": "Laptop", "hersteller": "", "modell": "", "system": "Linux"}
        self.tu(tu="rechner", werte={"ich": ich, "meldungen": True, "fuehler": f})
        self.bis(lambda a: a["art"] == "rechner" and a["lage"] == "an")
        m = self.bis(lambda a: a["art"] == "meldung")       # der Befehl davor bleibt unbeachtet
        self.assertEqual((m["text"], [k["weg"] for k in m["knoepfe"]]), ("Die Wäsche ist fertig.", ["", ""]))
        self.assertEqual(Tresor.inhalt["haus-rechner"]["webhook"], "haken-1")
        self.beende()
        self.assertEqual(self.h.webhooks[0]["type"], "register_sensor")
        self.assertEqual(self.h.webhooks[-1]["data"][0], {"unique_id": "an", "type": "binary_sensor", "state": False})

    def test_rechner_in_home_assistant_geloescht(self):
        self.h.geloescht = True
        Tresor.inhalt["haus-rechner"] = {"webhook": "haken-1", "haus": self.h.adresse}
        self.an()
        self.tu(tu="rechner", werte={"ich": {}, "meldungen": False, "fuehler": [{"unique_id": "an", "type": "binary_sensor", "name": "An", "state": True}]})
        self.bis(lambda a: a["art"] == "rechner" and a["lage"] == "weg")

    def test_anmeldung_im_browser(self):
        Tresor.inhalt, sagt = {}, []

        def browser(weg):
            sagt.append(weg)
            if "oeffne" not in weg:
                return
            f = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(weg["oeffne"]).query))
            self.h.probe = f["code_challenge"]
            auf = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def zurueck():
                with self.assertRaises(urllib.error.HTTPError):
                    auf.open(f["redirect_uri"] + "?code=falsch&state=falsch", timeout=5)
                auf.open(f["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "code-1", "state": f["state"]}), timeout=5).read()
            threading.Thread(target=zurueck, daemon=True).start()
        hausdienst.melde_an({"adresse": self.h.adresse}, browser)
        self.assertEqual(sagt[-1], {"fertig": {"adresse": self.h.adresse, "name": "Beispielhaus", "netz": "netz1"}})
        self.assertEqual((Tresor.inhalt["haus"]["auffrischung"], Tresor.inhalt["haus"]["aussen"]), ("auffrischung-1", "https://haus.example.org"))
        self.assertNotIn("auffrischung-1", json.dumps(sagt))
        hausdienst.melde_ab({}, sagt.append)
        self.assertEqual((Tresor.inhalt, self.h.auffrischung, sagt[-1]), ({}, None, {"fertig": {"zurueck": True, "token": False}}))

    def test_falsches_token_wird_nicht_gespeichert(self):
        Tresor.inhalt = {}
        with self.assertRaises(Abgewiesen):
            hausdienst.melde_an({"adresse": self.h.adresse, "token": "x" * 40}, lambda _: None)
        self.assertEqual(Tresor.inhalt, {})


class Angaben(unittest.TestCase):
    def test_fuehler(self):
        f = json.loads((DATEN / "hausfuehler.json").read_text("utf-8"))
        self.assertEqual(len({x["id"] for x in f}), len(f))
        for x in f:
            self.assertIn(x["typ"], ("sensor", "binary_sensor"))
            if x.get("privat"):
                self.assertFalse(x["vorgabe"], x["id"])


if __name__ == "__main__":
    unittest.main()
