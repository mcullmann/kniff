"""Hält die Verbindung zu Home Assistant, in einem eigenen Vorgang neben der Oberfläche (haus.py).

  … hausdienst            läuft dauerhaft. Befehle und Antworten sind je eine Zeile JSON auf der Standardeingabe und -ausgabe.
  … hausdienst anmelden   öffnet den Weg über den Browser und legt den Zugang in den Schlüsselbund
  … hausdienst token      prüft ein langlebiges Zugriffstoken und legt es in den Schlüsselbund
  … hausdienst abmelden   gibt den Zugang in Home Assistant zurück und löscht ihn hier
  … hausdienst suche      sucht Home Assistant im Heimnetz

Der Zugang steht nur im Schlüsselbund, samt der Adressen, an die er gehen darf. Weder er noch die Kennung des Rechners erscheinen in einer Ausgabe.
"""
import base64
import hashlib
import http.client
import http.server
import json
import math
import os
import queue
import re
import secrets
import selectors
import shutil
import socket
import sys
import threading
import time
import urllib.parse
from pathlib import Path

from . import grundlage, hausdinge, tresor
from .hausnetz import Abgewiesen, Fehler, Fremd, Leitung, Ziel, adressen, einzelbilder, ist_haus, netzkennung, suche

KONTO, RECHNER = "haus", "haus-rechner"
PAUSEN = (2, 5, 10, 30, 60)         # Sekunden bis zum nächsten Versuch
BILDARTEN = ((b"\x89PNG\r\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF8", "gif"), (b"RIFF", "webp"))
BILDGRENZE = 10_000_000
LIVE = 4                            # so viele Livebilder laufen höchstens zugleich
ANMELDEFRIST = 600
AENDERBAR = {"light", "switch", "vacuum", "climate", "cover", "media_player", "fan", "lock", "alarm_control_panel", "scene", "script", "input_boolean", "lawn_mower", "humidifier", "water_heater", "valve",
             "camera", "siren", "button", "input_button", "select", "input_select", "number", "input_number", "timer", "counter", "text", "input_text", "remote", "automation", "update"}


def uhr():
    """Läuft auch weiter, während der Rechner schläft. Sonst gälte nach dem Aufwachen ein alter Zugang als frisch."""
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def bilderordner():
    return grundlage.lager() / "haus"


def liveordner():
    """Bewegte Bilder gehören in den Arbeitsspeicher: Zehn Dateien je Sekunde nutzten sonst die Platte ab. Nach dem Abmelden sind sie weg."""
    lauf = os.environ.get("XDG_RUNTIME_DIR")
    return Path(lauf) / "rastona-haus" if lauf and os.path.isdir(lauf) else bilderordner() / "live"


# ---------------------------------------------------------------- Anmeldung
def erreichbares(text):
    """Die erste Adresse, unter der Home Assistant antwortet, und das Ziel dazu"""
    grund = None
    for a in adressen(text):
        try:
            z = Ziel(a)
            if ist_haus(z):
                return z
            grund = grund or Fehler("Unter dieser Adresse antwortet kein Home Assistant.")
        except Fehler as f:
            grund = f
    raise grund


def seite(titel, text):
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>Rastona</title><style>body{{font:18px system-ui,sans-serif;display:grid;place-content:center;min-height:90vh;margin:0;text-align:center;'
            f'color-scheme:light dark}}h1{{font-size:28px}}</style></head><body><h1>{titel}</h1><p>{text}</p></body></html>').encode()


def hole_code(ziel, sag):
    """Lässt die Anmeldeseite von Home Assistant im Browser öffnen und wartet auf den Rückweg an diesen Rechner (OAuth mit PKCE)."""
    merk, pruef = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    fertig = {}

    class Empfang(http.server.BaseHTTPRequestHandler):
        timeout = 10

        def do_GET(self):
            t = urllib.parse.urlsplit(self.path)
            f = dict(urllib.parse.parse_qsl(t.query))
            gut = t.path == "/fertig" and secrets.compare_digest(f.get("state", ""), merk) and bool(f.get("code"))
            if gut:
                fertig["code"] = f["code"]
            inhalt = seite("Geschafft!", "Du kannst diese Seite schließen. Weiter geht es im Widget.") if gut else seite("Das hat nicht geklappt.", "Bitte fang im Widget noch einmal an.")
            self.send_response(200 if gut else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(inhalt)))
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(inhalt)

        def log_message(self, *_):
            pass            # die Zeile enthielte den Code
    with http.server.HTTPServer(("127.0.0.1", 0), Empfang) as dienst:
        ich = f"http://127.0.0.1:{dienst.server_port}/"
        probe = base64.urlsafe_b64encode(hashlib.sha256(pruef.encode()).digest()).rstrip(b"=").decode()
        sag({"oeffne": ziel.adresse + "/auth/authorize?" + urllib.parse.urlencode({"response_type": "code", "client_id": ich, "redirect_uri": ich + "fertig", "state": merk, "code_challenge": probe, "code_challenge_method": "S256"})})
        ende = uhr() + ANMELDEFRIST
        while not fertig and uhr() < ende:
            dienst.timeout = 2
            dienst.handle_request()
    if not fertig:
        raise Fehler("Die Anmeldung hat zu lange gedauert. Bitte noch einmal versuchen.")
    code, a = ziel.formular("/auth/token", grant_type="authorization_code", code=fertig["code"], client_id=ich, code_verifier=pruef)
    if code != 200 or not isinstance(a, dict) or not a.get("refresh_token"):
        raise Fehler("Home Assistant hat die Anmeldung nicht angenommen. Bitte noch einmal versuchen.")
    return {"art": "browser", "auffrischung": a["refresh_token"], "kennung": ich}, a["access_token"]


def hausname(ziel, zugang):
    code, a = ziel.json("/api/config", kopf={"Authorization": "Bearer " + zugang})
    if code == 401:
        raise Abgewiesen("Home Assistant kennt dieses Token nicht.")
    if code != 200 or not isinstance(a, dict):
        raise Fehler("Unter dieser Adresse antwortet kein Home Assistant.")
    return str(a.get("location_name") or "Home Assistant")[:80], aussen(a)


def aussen(a):
    """Die Adresse für unterwegs, wie sie in Home Assistant eingetragen ist; nur verschlüsselt."""
    u = str(a.get("external_url") or "").rstrip("/")
    return u if re.fullmatch(r"https://[^\s/@?#]+", u) else ""


def melde_an(auftrag, sag):
    """Beide Wege zum Zugang. Er wird erst gespeichert, wenn er sich bewährt hat."""
    ziel = erreichbares(auftrag.get("adresse", ""))
    netz = netzkennung()
    if auftrag.get("token"):
        z, zugang = {"art": "token", "token": auftrag["token"].strip()}, auftrag["token"].strip()
        if not re.fullmatch(r"[\x21-\x7e]{20,4000}", zugang):
            raise Fehler("Das ist kein Token.")
    else:
        z, zugang = hole_code(ziel, sag)
    name, draussen = hausname(ziel, zugang)
    t = tresor.Tresor(True)
    t.vergiss(RECHNER)
    t.schreibe(KONTO, "Home Assistant", {**z, "adresse": ziel.adresse, "aussen": draussen if draussen != ziel.adresse else ""})
    sag({"fertig": {"adresse": ziel.adresse, "name": name, "netz": netz}})


def melde_ab(auftrag, sag):
    t = tresor.Tresor(True)
    z = t.lies(KONTO)
    zurueck = False
    if z.get("auffrischung"):       # danach gilt der Zugang auch dann nicht mehr, wenn ihn jemand abgeschrieben hat
        for a in filter(None, (z.get("adresse"), z.get("aussen"))):
            try:
                zurueck = Ziel(a, auftrag.get("netze") or []).formular("/auth/revoke", token=z["auffrischung"])[0] == 200
                break
            except Fehler:
                pass
    t.vergiss(KONTO)
    t.vergiss(RECHNER)
    shutil.rmtree(bilderordner(), ignore_errors=True)
    shutil.rmtree(liveordner(), ignore_errors=True)
    sag({"fertig": {"zurueck": zurueck, "token": z.get("art") == "token"}})


# ---------------------------------------------------------------- Livebild
class Strom(threading.Thread):
    """Liest den Bilderstrom einer Kamera und legt jedes Bild als Datei ab. Was schneller kommt als takt, fällt weg.

    Kameras ohne eigenen Bilderstrom übersetzt Home Assistant: Dann kommen etwa zwei Bilder je Sekunde, und nur, wenn sich etwas ändert.
    """

    def __init__(self, dienst, k):
        super().__init__(daemon=True)
        self.dienst, self.k, self.ziel = dienst, k, dienst.ziel
        self.stecker = None
        self.halt, self.takt, self.da, self.beginn = threading.Event(), .1, False, uhr()
        self.start()

    def beende(self):
        """Der Faden wartet vielleicht gerade auf ein Bild, das lange nicht kommt."""
        self.halt.set()
        try:
            self.stecker.shutdown(socket.SHUT_RDWR)
        except (AttributeError, OSError):
            pass

    def melde(self, tu):
        self.dienst.ergebnis.put((lambda _a, _f: tu(), None, None))
        os.write(self.dienst.schreib_weck, b"x")

    def run(self):
        dateien, letztes = [], 0
        try:
            weg = "/api/camera_proxy_stream/" + urllib.parse.quote(self.k)
            for frisch in (False, True):
                self.stecker, a = self.ziel.strom(weg, {"Authorization": "Bearer " + self.dienst.zugang(frisch)}, frist=90)
                if a.status != 401:
                    break
                a.close()
                self.stecker.close()
            try:
                if a.status != 200 or not a.headers.get_content_type().startswith("multipart/"):
                    return
                ordner = liveordner()
                ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
                stamm = hashlib.sha256(self.k.encode()).hexdigest()[:12] + "-live-" + secrets.token_hex(3)
                for nr, bild in enumerate(einzelbilder(lambda: b"" if self.halt.is_set() else a.read1(65536), a.headers.get_param("boundary") or "", BILDGRENZE)):
                    if self.halt.is_set():
                        break
                    if uhr() - letztes < self.takt:
                        continue
                    letztes = uhr()
                    datei = ordner / f"{stamm}-{nr}.jpg"
                    datei.write_bytes(bild)
                    dateien.append(datei)
                    while len(dateien) > 4:         # die Oberfläche liest vielleicht noch das vorletzte
                        dateien.pop(0).unlink(missing_ok=True)
                    self.da = True
                    self.melde(lambda d=str(datei): self.dienst.live_da(self, d))
            finally:
                a.close()
                self.stecker.close()
        except (Fehler, OSError, ValueError, http.client.HTTPException, AttributeError):
            pass
        finally:
            self.melde(lambda: self.dienst.live_aus(self))
            self.halt.wait(1)
            for d in dateien:
                d.unlink(missing_ok=True)


# ---------------------------------------------------------------- Dauerverbindung
class Dienst:
    def __init__(self, sag):
        self.sag_ = sag
        self.wahl = {}              # zuletzt gewünschte Verbindung
        self.haus = hausdinge.Haus()
        self.leitung = self.ziel = None
        self.zugangsdaten, self.rechner_ = {}, None
        self.zugang_, self.gilt = "", 0
        self.schloss = threading.Lock()
        self.nr, self.wartet = 0, {}
        self.naechstes, self.versuch = None, 0      # wann der nächste Versuch dran ist
        self.lebt = 0                               # wann zuletzt etwas kam
        self.ping = 0
        self.gesehen, self.eilig = set(), set()     # was die Oberfläche zeigt; davon mit schnellen Bildern
        self.schmutzig, self.gemeldet = set(), {}
        self.zeichen, self.zeichenplan, self.zeichenteile = set(), None, {}
        self.faellig = {}                           # Name -> wann
        self.bildstand, self.bildweg, self.bildlaeuft = {}, {}, set()
        shutil.rmtree(liveordner(), ignore_errors=True)     # was ein Absturz übrig gelassen hat
        self.live, self.stroeme, self.livepause = [], {}, {}    # gewünschte Livebilder, laufende, und wann es wieder versucht wird
        self.werte, self.gesendet, self.angemeldet = None, {}, set()
        self.kanal = 0
        self.rede = None                            # laufendes Gespräch über eine Kamera: {"id", "abo", "sitzung", "wartend"}
        self.arbeit, self.ergebnis = queue.Queue(), queue.Queue()
        self.lies_weck, self.schreib_weck = os.pipe()
        for _ in range(3):
            threading.Thread(target=self.arbeite, daemon=True).start()

    def sag(self, art, **mehr):
        self.sag_({"art": art, **mehr})

    # ---- Arbeit im Hintergrund: HTTP darf dauern, ohne dass die Verbindung stockt
    def arbeite(self):
        while True:
            tu, danach = self.arbeit.get()
            try:
                a, f = tu(), None
            except Exception as e:       # noqa: BLE001  Ein kaputtes Bild darf den Dienst nicht beenden
                a, f = None, e
            self.ergebnis.put((danach, a, f))
            os.write(self.schreib_weck, b"x")

    def im_hintergrund(self, tu, danach):
        self.arbeit.put((tu, danach))

    # ---- Zugang
    def zugang(self, frisch=False):
        """Zugangsschlüssel für die nächsten Minuten. Aufrufbar aus jedem Faden."""
        with self.schloss:
            z = self.zugangsdaten
            if z.get("art") == "token":
                return z["token"]
            if frisch or uhr() > self.gilt:
                code, a = self.ziel.formular("/auth/token", grant_type="refresh_token", refresh_token=z.get("auffrischung", ""), client_id=z.get("kennung", ""))
                if code in (400, 401, 403):
                    raise Abgewiesen("Home Assistant kennt diesen Rechner nicht mehr. Bitte noch einmal anmelden.")
                if code != 200 or not isinstance(a, dict) or not a.get("access_token"):
                    raise Fehler("Home Assistant antwortet nicht. Ist es an, und bist du im selben Netz?")
                self.zugang_, self.gilt = a["access_token"], uhr() + max(60, int(a.get("expires_in") or 1800) - 120)
            return self.zugang_

    def verbinde(self):
        """Erst die Adresse zuhause, dann die für unterwegs."""
        self.trenne()
        self.sag("stand", lage="sucht", text="")
        try:
            if not self.zugangsdaten:
                self.zugangsdaten = tresor.Tresor(bool(self.wahl.get("fragen"))).lies(KONTO)
                if not self.zugangsdaten:
                    raise Abgewiesen("")
            netze = [*(self.wahl.get("netze") or []), *([netzkennung()] if self.wahl.pop("einmal", False) else [])]
            grund = None
            for a in filter(None, (self.zugangsdaten.get("adresse"), self.zugangsdaten.get("aussen"))):
                try:
                    self.ziel, self.gilt = Ziel(a, netze), 0
                    self.oeffne()
                    return
                except Abgewiesen:
                    raise
                except Fehler as f:
                    grund = f if grund is None or not isinstance(f, Fremd) else grund
                    self.trenne()
            raise grund
        except tresor.Zu as f:
            self.gib_auf("zu", str(f))
        except Fremd as f:
            self.gib_auf("fremd", str(f), 60)
        except Abgewiesen as f:
            self.zugangsdaten = {}
            self.gib_auf("anmelden", str(f))
        except Fehler as f:
            self.gib_auf("aus", str(f), PAUSEN[min(self.versuch, len(PAUSEN) - 1)])
            self.versuch += 1

    def gib_auf(self, lage, text, nach=None):
        self.trenne()
        self.naechstes = uhr() + nach if nach else None
        self.sag("stand", lage=lage, text=text)

    def oeffne(self):
        for versuch in (0, 1):
            zugang = self.zugang(frisch=versuch > 0)
            l = Leitung(self.ziel)
            try:
                if l.warte().get("type") != "auth_required":
                    raise Fehler("Unter dieser Adresse antwortet kein Home Assistant.")
                l.schicke({"type": "auth", "access_token": zugang})
                a = l.warte()
            except (ValueError, AttributeError):
                l.schliesse()
                raise Fehler("Unter dieser Adresse antwortet kein Home Assistant.") from None
            except Fehler:
                l.schliesse()
                raise
            if a.get("type") == "auth_ok":
                break
            l.schliesse()
            if versuch or self.zugangsdaten.get("art") == "token":      # Weitere Versuche könnten diesen Rechner aussperren.
                raise Abgewiesen("Home Assistant kennt diesen Rechner nicht mehr. Bitte noch einmal anmelden.")
        self.leitung, self.lebt, self.ping, self.nr, self.wartet = l, uhr(), 0, 0, {}
        self.naechstes, self.versuch, self.gemeldet = None, 0, {}
        self.haus = hausdinge.Haus(self.wahl.get("sprache") or "de")
        self.rufe({"type": "get_config"}, self.da_config)
        self.lies_verzeichnis()
        for wo in ("entity_component", "entity"):
            self.rufe({"type": "frontend/get_translations", "language": self.wahl.get("sprache") or "de", "category": wo}, self.da_worte)
            self.rufe({"type": "frontend/get_icons", "category": wo}, lambda a, wo=wo: self.da_zeichen(wo, a))
        for was in ("entity_registry_updated", "area_registry_updated", "device_registry_updated"):
            self.rufe({"type": "subscribe_events", "event_type": was}, None, lambda _e: self.bald("verzeichnis", 1.5))
        self.rufe({"type": "subscribe_entities"}, self.steht, self.nimm)
        self.frage_kameras(self.gesehen)
        self.stelle_rechner()

    def trenne(self):
        if self.leitung:
            self.leitung.schliesse()
        self.leitung, self.wartet, self.kanal = None, {}, 0
        if self.rede:
            self.rede = None
            self.sag("rede", was="aus")
        self.faellig.clear()
        self.stelle_live()

    # ---- Fragen und Antworten
    def rufe(self, was, da=None, ereignis=None, fehler=None):
        """da: bekommt das Ergebnis; ereignis: alles, was danach zu diesem Auftrag kommt"""
        if not self.leitung:
            if fehler:
                fehler("Home Assistant ist gerade nicht erreichbar.")
            return 0
        self.nr += 1
        self.wartet[self.nr] = (da, ereignis, fehler)
        self.leitung.schicke({"id": self.nr, **was})
        return self.nr

    def verarbeite(self, text):
        try:
            a = json.loads(text)
        except ValueError:
            return
        for x in a if isinstance(a, list) else [a]:
            da, ereignis, fehler = self.wartet.get(x.get("id"), (None, None, None))
            art = x.get("type")
            if art == "event":
                if ereignis:
                    ereignis(x.get("event") or {})
            elif art in ("result", "pong"):
                if not ereignis:
                    self.wartet.pop(x.get("id"), None)
                if art == "result" and x.get("success") and da:
                    da(x.get("result"))
                elif art == "result" and not x.get("success") and fehler:
                    fehler(str((x.get("error") or {}).get("message") or "")[:300])

    def da_config(self, a):
        z, u = self.zugangsdaten, aussen(a or {})
        u = "" if u == z.get("adresse") else u
        self.name = str((a or {}).get("location_name") or "Home Assistant")[:80]
        self.sag("name", name=self.name)
        if u and u != z.get("aussen"):      # Zugeklappt lassen: Dafür fragt niemand nach einem Passwort.
            self.zugangsdaten = {**z, "aussen": u}
            try:
                tresor.Tresor().schreibe(KONTO, "Home Assistant", self.zugangsdaten)
            except tresor.Zu:
                pass

    def lies_verzeichnis(self):
        self.rufe({"type": "config/entity_registry/list_for_display"}, self.da_eintraege)
        self.rufe({"type": "config/device_registry/list"}, lambda a: self.da_liste("geraete", a))
        self.rufe({"type": "config/area_registry/list"}, lambda a: self.da_liste("raeume", a))

    def da_eintraege(self, a):
        self.haus.eintrag = {e["ei"]: e for e in (a or {}).get("entities") or [] if isinstance(e.get("ei"), str)}
        sauger = [k for k in self.haus.eintrag if k.startswith("vacuum.")]
        if sauger:
            self.rufe({"type": "config/entity_registry/get_entries", "entity_ids": sauger[:50]}, self.da_sauger)
        self.alles_neu()

    def da_sauger(self, a):
        for k, e in (a or {}).items():
            plan = ((e or {}).get("options") or {}).get("vacuum", {}).get("area_mapping")
            if isinstance(plan, dict):
                self.haus.zuordnung[k] = [r for r, teile in plan.items() if teile]
                self.schmutzig.add(k)
        self.bald("dinge", .05)

    def da_liste(self, was, a):
        if was == "geraete":
            self.haus.geraete = {g["id"]: {"area_id": g.get("area_id"), "name": str(g.get("name_by_user") or g.get("name") or "")} for g in a or [] if "id" in g}
        else:
            self.haus.raeume = [{"id": r["area_id"], "name": str(r.get("name") or "")} for r in a or [] if r.get("area_id")]
        self.alles_neu()

    def da_worte(self, a):
        self.haus.worte.update((a or {}).get("resources") or {})
        self.alles_neu()

    def da_zeichen(self, wo, a):
        self.haus.zeichen[wo] = (a or {}).get("resources") or {}
        self.alles_neu()

    def steht(self, _):
        self.sag("stand", lage="an", text="")

    def nimm(self, e):
        neu, weg = self.haus.nimm(e)
        self.schmutzig |= {k for k in self.betroffene(neu | weg)}
        if self.schmutzig:
            self.bald("dinge", .1)
        if e.get("a") or weg:
            self.bald("liste", .3)
        self.bald("raeume", .4)

    def betroffene(self, kennungen):
        """Zur Kachel gehört auch, was am selben Gerät hängt, etwa der Akku des Saugers."""
        geraete = {self.haus.geraet(k) for k in kennungen} - {""}
        return {k for k in self.gesehen if k in kennungen or self.haus.geraet(k) in geraete}

    def alles_neu(self):
        self.schmutzig |= self.gesehen
        for was, nach in (("dinge", .15), ("liste", .2), ("raeume", .2)):
            self.bald(was, nach)

    # ---- Ausgaben, gebündelt
    def bald(self, was, nach):
        """Der frühere Termin gilt. Sonst käme das Bild einer eben geöffneten Kamera erst, wenn das einer anderen dran ist."""
        self.faellig[was] = min(self.faellig.get(was, math.inf), uhr() + nach)

    def tue_faelliges(self):
        jetzt = uhr()
        for was in [w for w, t in self.faellig.items() if t <= jetzt]:
            del self.faellig[was]
            {"dinge": self.sag_dinge, "liste": self.sag_liste, "raeume": self.sag_raeume, "verzeichnis": self.lies_verzeichnis, "bilder": self.hole_bilder, "live": self.stelle_live, "zeichen": self.hole_zeichen, "rechner": self.sende_werte}[was]()
        if self.naechstes and jetzt >= self.naechstes:
            self.naechstes = None
            self.verbinde()
        if self.leitung:
            if self.leitung.zu or jetzt - self.lebt > 75:
                self.gib_auf("aus", "Die Verbindung ist abgerissen.", PAUSEN[0])
            elif jetzt - max(self.lebt, self.ping) > 30:
                self.ping = jetzt
                self.rufe({"type": "ping"})

    def naechster_termin(self):
        t = [*self.faellig.values(), *([self.naechstes] if self.naechstes else []), *([max(self.lebt, self.ping) + 30.1] if self.leitung else [])]
        return max(0, min(t) - uhr()) if t else None

    def sag_dinge(self):
        neu = {}
        for k in self.schmutzig & self.gesehen:
            d = self.haus.ding(k)
            if self.gemeldet.get(k) != d:
                neu[k] = self.gemeldet[k] = d
        self.schmutzig.clear()
        if neu and self.haus.zustand:
            self.sag("dinge", dinge=neu)
            if self.live:
                self.stelle_live()
            self.bald("zeichen", .05)
            self.bald("bilder", .05)

    def sag_liste(self):
        if self.haus.zustand:
            self.sag_einmal("liste", self.haus.liste())
            self.bald("zeichen", .05)

    def sag_raeume(self):
        if self.haus.zustand:
            self.sag_einmal("raeume", self.haus.ueberblick())

    def sag_einmal(self, was, inhalt):
        if self.gemeldet.get("/" + was) != inhalt:
            self.gemeldet["/" + was] = inhalt
            self.sag(was, **{was: inhalt})

    # ---- Bilder
    def hole_bilder(self):
        """Holt Bilder, die sich geändert haben. Kameras liefern Standbilder: alle vier Sekunden, wenn jemand genau hinsieht, sonst jede halbe Minute."""
        jetzt, bald = uhr(), []
        for k in self.gesehen:
            if k not in self.haus.zustand or hausdinge.bereich(k) not in ("camera", "image", "media_player", "person"):
                continue
            weg = self.haus.a(k).get("entity_picture")
            if not isinstance(weg, str) or not weg or self.haus.s(k) == "unavailable":
                continue
            kamera = k.startswith("camera.")
            wann, was = self.bildstand.get(k, (0, None))
            merkmal = self.haus.s(k) if k.startswith("image.") else "" if kamera else weg
            frist = (4 if k in self.eilig and not (k in self.stroeme and self.stroeme[k].da) else 30) if kamera else 2
            if was == merkmal and not kamera:
                continue
            if wann and jetzt - wann < frist:
                bald.append(frist - (jetzt - wann))
            elif k not in self.bildlaeuft:
                self.bildstand[k] = (jetzt, merkmal)
                self.bildlaeuft.add(k)
                self.im_hintergrund(lambda k=k, weg=weg: self.lade_bild(k, weg), lambda a, f, k=k: self.bild_da(k, a, f))
                if kamera:
                    bald.append(frist)
        if bald:
            self.bald("bilder", max(.2, min(bald)))

    def lade_bild(self, k, weg):
        ziel = self.ziel
        if weg.startswith("/") and not weg.startswith("//"):
            # /local/ und Ähnliches braucht keinen Zugang; mitgeschickt geht er nur an Home Assistant selbst.
            code, _, daten = ziel.http(weg, kopf={"Authorization": "Bearer " + self.zugang()}, grenze=BILDGRENZE, frist=10)
        elif weg.startswith("https://"):
            t = urllib.parse.urlsplit(weg)
            code, _, daten = Ziel(f"https://{t.netloc}").http(t.path + (f"?{t.query}" if t.query else ""), grenze=BILDGRENZE, frist=10)
        else:
            return None
        art = next((e for m, e in BILDARTEN if daten.startswith(m)), "")
        if code != 200 or not art or art == "webp" and daten[8:12] != b"WEBP":
            return None
        ordner = bilderordner()
        ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
        datei = ordner / f"{hashlib.sha256(k.encode()).hexdigest()[:12]}-{hashlib.sha256(daten).hexdigest()[:12]}.{art}"
        if not datei.exists():
            neu = ordner / (secrets.token_hex(8) + ".teil")
            neu.write_bytes(daten)
            neu.replace(datei)
        return datei

    def bild_da(self, k, datei, _fehler):
        self.bildlaeuft.discard(k)
        if not datei or datei == self.bildweg.get(k):
            return
        alt, self.bildweg[k] = self.bildweg.get(k), datei
        self.haus.bilder[k] = str(datei)
        self.sag("bild", id=k, datei=str(datei))
        if alt:
            alt.unlink(missing_ok=True)

    # ---- Bewegte Bilder
    def stelle_live(self):
        """Startet und beendet Livebilder, so wie die Oberfläche sie gerade zeigt."""
        jetzt = uhr()
        darf = [k for k in self.live if self.leitung and k.startswith("camera.") and k in self.haus.zustand and self.haus.a(k).get("entity_picture") and self.haus.s(k) != "unavailable"][:LIVE]
        for k in set(self.stroeme) - set(darf):
            self.stroeme.pop(k).beende()
            self.sag("live", id=k, datei="")
        for k in darf:
            if k not in self.stroeme:
                if jetzt >= self.livepause.get(k, 0):
                    self.stroeme[k] = Strom(self, k)
                else:
                    self.bald("live", self.livepause[k] - jetzt)
        for s in self.stroeme.values():
            s.takt = max(.1, .1 * len(self.stroeme))

    def live_da(self, strom, datei):
        if self.stroeme.get(strom.k) is strom:
            self.sag("live", id=strom.k, datei=datei)

    def live_aus(self, strom):
        """Der Strom ist zu Ende. Bis zum nächsten Versuch gibt es wieder einzelne Bilder; lief er eine Weile, geht es gleich weiter."""
        if self.stroeme.get(strom.k) is strom:
            del self.stroeme[strom.k]
            lief = strom.da and uhr() - strom.beginn > 10
            self.livepause[strom.k] = uhr() + (1 if lief else 60)
            if not lief:
                self.sag("live", id=strom.k, datei="")
            self.bald("live", 1 if lief else 60)
            self.bald("bilder", .05)

    # ---- Sprechen: Home Assistant vermittelt nur, der Ton läuft über hausrede.py
    def frage_kameras(self, kennungen):
        """Ob man durch eine Kamera sprechen kann, weiß nur Home Assistant (ab 2026.11). Ältere Fassungen kennen die Frage nicht, dann geht es nicht."""
        for k in kennungen:
            if k.startswith("camera."):
                self.rufe({"type": "camera/capabilities", "entity_id": k}, lambda a, k=k: self.da_faehigkeit(k, a))

    def da_faehigkeit(self, k, a):
        kann = isinstance(a, dict) and a.get("two_way_audio") is True
        if kann != (k in self.haus.sprechend):
            (self.haus.sprechend.add if kann else self.haus.sprechend.discard)(k)
            self.schmutzig.add(k)
            self.bald("dinge", .05)

    def beginne_rede(self, k):
        self.beende_rede()
        r = self.rede = {"id": k, "abo": 0, "sitzung": "", "wartend": []}

        def da(a):
            if self.rede is r:
                a = a if isinstance(a, dict) else {}
                self.sag("rede", was="netz", netz=a.get("configuration") or {}, kanal=a.get("dataChannel") or "")
        self.rufe({"type": "camera/webrtc/get_client_config", "entity_id": k}, da, None, lambda t: self.rede is r and self.rede_weg(t))

    def rede_weg(self, text):
        self.beende_rede()
        self.sag("rede", was="fehler", text=text)

    def beende_rede(self):
        r, self.rede = self.rede, None
        if r and r["abo"]:
            self.wartet.pop(r["abo"], None)
            self.rufe({"type": "unsubscribe_events", "subscription": r["abo"]})

    def biete_an(self, sdp):
        r = self.rede
        if not r or r["abo"]:
            return

        def ereignis(e):
            was = e.get("type")
            if self.rede is not r:
                return
            if was == "session":
                r["sitzung"] = str(e.get("session_id") or "")
                wartend, r["wartend"] = r["wartend"], []
                for k in wartend:
                    self.sende_kandidat(k)
            elif was == "answer":
                self.sag("rede", was="antwort", sdp=str(e.get("answer") or ""))
            elif was == "candidate":
                self.sag("rede", was="kandidat", kandidat=e.get("candidate") or {})
            elif was == "error":
                self.rede_weg(str(e.get("message") or "")[:300])
        r["abo"] = self.rufe({"type": "camera/webrtc/offer", "entity_id": r["id"], "offer": sdp}, None, ereignis, lambda t: self.rede is r and self.rede_weg(t))

    def sende_kandidat(self, k):
        r = self.rede
        if r and r["sitzung"]:
            self.rufe({"type": "camera/webrtc/candidate", "entity_id": r["id"], "session_id": r["sitzung"], "candidate": k})
        elif r:
            r["wartend"].append(k)

    # ---- Zeichen: Home Assistant bringt die „Material Design Icons“ selbst mit, zerlegt in Dateien nach dem Alphabet
    def hole_zeichen(self):
        fehlen = {self.haus.zeichenname(k) for k in self.haus.zustand if hausdinge.bereich(k) in hausdinge.RANG} - self.zeichen
        if not fehlen or "/zeichen" in self.bildlaeuft:
            return
        self.bildlaeuft.add("/zeichen")

        def tu():
            aus = {}
            if self.zeichenplan is None:
                code, a = self.ziel.json("/static/mdi/iconMetadata.json", grenze=1_000_000)
                if code != 200:
                    raise Fehler("Diese Fassung von Home Assistant hat keine Zeichen zum Holen.")
                self.zeichenplan = a["parts"]
            for n in fehlen:
                datei = next((t["file"] for t in reversed(self.zeichenplan) if t.get("start", "") <= n), "")
                if not re.fullmatch(r"[0-9a-f]+", datei):
                    continue
                if datei not in self.zeichenteile:
                    self.zeichenteile[datei] = self.ziel.json(f"/static/mdi/{datei}.json", grenze=5_000_000)[1] or {}
                pfad = self.zeichenteile[datei].get(n)
                if isinstance(pfad, str) and re.fullmatch(r"[\sa-zA-Z0-9.,-]+", pfad):
                    aus[n] = pfad
            return aus

        def danach(a, f):
            self.bildlaeuft.discard("/zeichen")
            self.zeichen |= fehlen          # Unbekannte Namen kein zweites Mal suchen
            if a:
                self.sag("zeichen", zeichen=a)
        self.im_hintergrund(tu, danach)

    # ---- Dieser Rechner als Gerät in Home Assistant
    def stelle_rechner(self):
        if self.leitung and self.werte is not None:
            self.gesendet, self.angemeldet = {}, set()
            self.bald("rechner", .1)

    def webhook(self, art, daten, kennung=None):
        code, a = self.ziel.json("/api/webhook/" + (kennung or self.rechner_["webhook"]), art="POST", inhalt={"type": art, "data": daten}, frist=10)
        return code, a

    def lege_rechner_an(self):
        """Einmalig: Rastona meldet sich an wie eine Handy-App von Home Assistant (Integration „mobile_app“)."""
        i = self.werte["ich"]
        code, a = self.ziel.json("/api/mobile_app/registrations", art="POST", kopf={"Authorization": "Bearer " + self.zugang()}, inhalt={
            "device_id": i["kennung"], "app_id": "io.github.mcullmann.rastona", "app_name": "Rastona", "app_version": i["fassung"], "device_name": i["name"], "manufacturer": i["hersteller"] or "Linux", "model": i["modell"] or "PC",
            "os_name": "Linux", "os_version": i["system"], "supports_encryption": False, "app_data": {"push_websocket_channel": True}})
        if code == 404:
            raise Fehler("In Home Assistant fehlt der Baustein „mobile_app“. Er gehört zu „default_config“.")
        if code != 201 or not isinstance(a, dict) or not a.get("webhook_id"):
            raise Fehler("Home Assistant hat diesen Rechner nicht aufgenommen.")
        r = {"webhook": a["webhook_id"], "haus": self.zugangsdaten.get("adresse")}
        tresor.Tresor(True).schreibe(RECHNER, "Home Assistant, dieser Rechner", r)
        return r

    def sende_werte(self):
        """Schickt, was sich seit dem letzten Mal geändert hat. Läuft im Hintergrund, immer nur einmal gleichzeitig."""
        if not self.leitung or self.werte is None or "/rechner" in self.bildlaeuft:
            return
        self.bildlaeuft.add("/rechner")
        w, angemeldet, gesendet = self.werte, set(self.angemeldet), dict(self.gesendet)

        def tu():
            if not self.rechner_:
                r = tresor.Tresor().lies(RECHNER)
                self.rechner_ = r if r.get("webhook") and r.get("haus") == self.zugangsdaten.get("adresse") else self.lege_rechner_an()
            for s in w["fuehler"]:
                if s["unique_id"] not in angemeldet:
                    code, a = self.webhook("register_sensor", s)
                    if code == 410:
                        raise Abgewiesen("In Home Assistant hat jemand diesen Rechner gelöscht. Die Daten sind deshalb aus.")
                    if code != 201 or not isinstance(a, dict):
                        raise Fehler("Home Assistant nimmt die Daten gerade nicht an.")
                    angemeldet.add(s["unique_id"])
                    gesendet[s["unique_id"]] = s["state"], s.get("attributes")
            neu = [s for s in w["fuehler"] if not s.get("disabled") and gesendet.get(s["unique_id"]) != (s["state"], s.get("attributes"))]
            if neu:
                code, a = self.webhook("update_sensor_states", [{k: s[k] for k in ("unique_id", "type", "state", "icon", "attributes") if k in s} for s in neu])
                if code == 410:
                    raise Abgewiesen("In Home Assistant hat jemand diesen Rechner gelöscht. Die Daten sind deshalb aus.")
                if code != 200 or not isinstance(a, dict):
                    raise Fehler("Home Assistant nimmt die Daten gerade nicht an.")
                for s in neu:
                    if (a.get(s["unique_id"]) or {}).get("success") is False and "not_registered" in json.dumps(a[s["unique_id"]]):
                        angemeldet.discard(s["unique_id"])
                    else:
                        gesendet[s["unique_id"]] = s["state"], s.get("attributes")
            return angemeldet, gesendet

        def danach(a, f):
            self.bildlaeuft.discard("/rechner")
            if self.werte is None:
                return
            if a:
                self.angemeldet, self.gesendet = a
                self.sag("rechner", lage="an", text="")
                if w is not self.werte:
                    self.bald("rechner", .5)
                self.oeffne_kanal()
            elif isinstance(f, Abgewiesen):
                self.werte, self.rechner_ = None, None
                self.im_hintergrund(lambda: tresor.Tresor().vergiss(RECHNER), lambda *_: None)
                self.sag("rechner", lage="weg", text=str(f))
            else:
                self.sag("rechner", lage="fehler", text=str(f) if isinstance(f, (Fehler, tresor.Zu)) else "Home Assistant nimmt die Daten gerade nicht an.")
                self.bald("rechner", 60)
        self.im_hintergrund(tu, danach)

    def oeffne_kanal(self):
        """Nachrichten an diesen Rechner, sofern gewünscht: notify.mobile_app_…"""
        if self.kanal or not self.werte or not self.werte.get("meldungen") or not self.rechner_:
            return
        self.kanal = self.rufe({"type": "mobile_app/push_notification_channel", "webhook_id": self.rechner_["webhook"], "support_confirm": True}, None, self.nachricht, lambda _t: setattr(self, "kanal", 0))

    def schliesse_kanal(self):
        if self.kanal:
            self.wartet.pop(self.kanal, None)
            self.rufe({"type": "unsubscribe_events", "subscription": self.kanal})
            self.kanal = 0

    def nachricht(self, e):
        if e.get("hass_confirm_id") and self.rechner_:
            self.rufe({"type": "mobile_app/push_notification_confirm", "webhook_id": self.rechner_["webhook"], "confirm_id": e["hass_confirm_id"]})
        d = e.get("data") if isinstance(e.get("data"), dict) else {}
        text = str(e.get("message") or "")
        if text.startswith("command_") or text in ("request_location_update", "delete_alert", "remove_channel"):      # Befehle an Handys führt Rastona nie aus.
            return
        knoepfe = [{"tun": str(a.get("action") or "")[:200], "name": str(a["title"])[:60], "weg": netzadresse(a.get("uri"))} for a in d.get("actions") or [] if isinstance(a, dict) and a.get("title")][:4]
        self.sag("meldung", titel=str(e.get("title") or "")[:200], text=text[:2000], marke=str(d.get("tag") or "")[:200], knoepfe=knoepfe, weg=netzadresse(d.get("clickAction") or d.get("url")),
                 wichtig=d.get("importance") in ("high", "max") or d.get("priority") == "high")

    # ---- Befehle der Oberfläche
    def befehl(self, b):
        was = b.get("tu")
        if was == "an":
            self.zeichen = set(b.pop("zeichen", None) or [])
            self.wahl, self.zugangsdaten, self.rechner_, self.versuch = b, {}, None, 0
            if b.get("einmal") and (netz := netzkennung()):
                b["netze"] = [*(b.get("netze") or []), netz]
                self.sag("netz", netz=netz)
            self.verbinde()
        elif was == "jetzt":
            if not self.leitung and self.naechstes:
                self.naechstes, self.versuch = uhr(), 0
        elif was == "schau":
            neu = {str(k) for k in b.get("ids") or []}
            self.schmutzig |= neu - self.gesehen
            self.frage_kameras(neu - self.gesehen)
            for k in self.gesehen - neu:
                self.gemeldet.pop(k, None)
            self.gesehen, self.eilig = neu, set(b.get("eilig") or [])
            self.live = [str(k) for k in b.get("live") or []]
            self.stelle_live()
            if self.leitung:
                self.bald("dinge", 0)
                self.bald("bilder", .05)
        elif was == "ruf":
            self.dienst(b)
        elif was == "verlauf":
            self.verlauf(b)
        elif was == "rede":
            self.beginne_rede(str(b.get("id") or ""))
        elif was == "rede_angebot":
            self.biete_an(str(b.get("sdp") or ""))
        elif was == "rede_kandidat":
            self.sende_kandidat({"candidate": str(b.get("candidate") or ""), "sdpMLineIndex": int(b.get("sdpMLineIndex") or 0)})
        elif was == "rede_aus":
            self.beende_rede()
        elif was == "rechner":
            self.stelle_werte(b.get("werte"))
        elif was == "antwort":
            if self.rechner_:
                self.im_hintergrund(lambda: self.webhook("fire_event", {"event_type": "mobile_app_notification_action", "event_data": {"action": str(b.get("aktion") or ""), "tag": str(b.get("marke") or "")}}), lambda *_: None)

    def dienst(self, b):
        """Löst eine Aktion aus. Nur in den Bereichen, für die es Regler gibt: Neustart, Shell-Befehle und Ähnliches von Home Assistant bleiben außen vor."""
        ziel, daten = str(b.get("ziel") or ""), b.get("daten") if isinstance(b.get("daten"), dict) else {}
        def fehler(t):
            self.sag("fehler", id=ziel, text=t)
        if b.get("bereich") not in AENDERBAR or not re.fullmatch(r"[a-z_]+", str(b.get("dienst"))):
            return fehler("Das geht hier nicht.")
        wo = {"area_id": b["raum"]} if b.get("raum") else {"entity_id": ziel}
        self.rufe({"type": "call_service", "domain": b["bereich"], "service": b["dienst"], "service_data": daten, "target": wo}, lambda _a: self.sag("getan", id=ziel), None, fehler)

    def verlauf(self, b):
        k, stunden = str(b.get("id") or ""), min(max(int(b.get("stunden") or 24), 1), 240)
        zahlen = hausdinge.bereich(k) != "binary_sensor"
        merkmal = "current_temperature" if k.startswith("climate.") else ""
        ab = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - stunden * 3600))

        def da(a):
            roh = (a or {}).get(k) or []
            if merkmal:
                roh = [{**z, "s": (z.get("a") or {}).get(merkmal)} for z in roh]
            self.sag("verlauf", id=k, punkte=hausdinge.verlauf(roh, zahlen), ab=int(time.time() - stunden * 3600), bis=int(time.time()))
        self.rufe({"type": "history/history_during_period", "start_time": ab, "entity_ids": [k], "minimal_response": not merkmal, "no_attributes": not merkmal, "significant_changes_only": False},
                  da, None, lambda _t: self.sag("verlauf", id=k, punkte=[], ab=0, bis=0))

    def stelle_werte(self, werte):
        vorher, self.werte = self.werte, werte
        if werte is None:
            self.schliesse_kanal()
            return
        if not werte.get("meldungen"):
            self.schliesse_kanal()
        if vorher is None:
            self.stelle_rechner()
        elif self.leitung:
            self.bald("rechner", 0)
            self.oeffne_kanal()

    def sag_tschuess(self):
        """Der Rechner geht aus oder die Sitzung endet. Klappt es nicht, bleibt in Home Assistant der letzte Stand stehen."""
        s = next((s for s in (self.werte or {}).get("fuehler", []) if s["unique_id"] == "an" and not s.get("disabled")), None)
        if s and self.leitung and self.rechner_:
            try:
                self.ziel.json(f"/api/webhook/{self.rechner_['webhook']}", art="POST", inhalt={"type": "update_sensor_states", "data": [{"unique_id": "an", "type": "binary_sensor", "state": False}]}, frist=2)
            except Fehler:
                pass

    # ---- Schleife
    def laufe(self, eingang):
        rest = b""
        os.set_blocking(eingang, False)
        while True:
            with selectors.DefaultSelector() as w:
                w.register(eingang, selectors.EVENT_READ, "ein")
                w.register(self.lies_weck, selectors.EVENT_READ, "weck")
                if self.leitung:
                    w.register(self.leitung, selectors.EVENT_READ, "netz")
                bereit = {k.data for k, _ in w.select(self.naechster_termin())}
            if "ein" in bereit:
                neu = os.read(eingang, 1 << 20)
                if not neu:
                    self.sag_tschuess()
                    self.trenne()
                    return
                *zeilen, rest = (rest + neu).split(b"\n")
                for z in filter(None, zeilen):
                    self.befehl(json.loads(z))
            if "weck" in bereit:
                os.read(self.lies_weck, 4096)
                while not self.ergebnis.empty():
                    danach, a, f = self.ergebnis.get()
                    danach(a, f)
            if "netz" in bereit and self.leitung:
                try:
                    self.leitung.fuelle()
                    while self.leitung and self.leitung.steht_an():
                        self.leitung.fuelle()
                    while self.leitung and (t := self.leitung.lies()) is not None:
                        self.lebt = uhr()
                        self.verarbeite(t)
                    if self.leitung:
                        self.lebt = uhr()
                except Fehler as f:
                    self.gib_auf("aus", str(f), PAUSEN[0])
            self.tue_faelliges()


def netzadresse(x):
    """Nur Webseiten; „app://“ und „/lovelace“ sind für Handys gedacht."""
    return x if isinstance(x, str) and re.match(r"https?://", x) else ""


def main():
    schloss = threading.Lock()

    def sag(ding):
        with schloss:
            sys.stdout.write(json.dumps(ding, ensure_ascii=False, separators=(",", ":")) + "\n")
            sys.stdout.flush()
    was = sys.argv[1] if len(sys.argv) > 1 else ""
    if not was:
        try:
            Dienst(sag).laufe(sys.stdin.fileno())
        except BrokenPipeError:
            os._exit(0)
        return
    try:
        auftrag = json.loads(sys.stdin.readline() or "{}")
        if was == "suche":
            sag({"fertig": suche()})
        else:
            {"anmelden": melde_an, "token": melde_an, "abmelden": melde_ab}[was](auftrag, sag)
    except (Fehler, tresor.Zu) as f:
        sag({"fehler": str(f)})


if __name__ == "__main__":
    main()
