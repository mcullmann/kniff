"""Fehlersuche: „Etwas klappt nicht“ – für jede Funktion prüft Rastona der Reihe nach, woran es liegen kann, und sagt, was hilft.

Jede Prüfung liest nur nach. Eine Reparatur geschieht nie von selbst, sondern erst, wenn jemand auf ihren Knopf klickt.
Aufbau: `sammle_…` fragt das System, `regeln_…` macht daraus Ergebnisse (reine Funktionen, siehe test/test_fehlersuche.py).
Alles zum Handy steht in handyhilfe.py. Braucht bis auf das Fenster keinen Bildschirm.
"""
import concurrent.futures
import email.utils
import http.client
import os
import platform
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import auskunft, backup, diktat, einstellungen, handybild, handyhilfe, handyweb, ki, netzlage, server, system, windows  # noqa: E402
from .handyhilfe import ACHTUNG, GUT, INFO, SCHLECHT, p  # noqa: E402

PROBE = "example.org"       # Der Name ist genau für solche Zwecke da (RFC 2606). Dorthin gehen ein Aufruf ohne weitere Angaben und die Frage nach der Uhrzeit.
FESTE = ("9.9.9.9", 53)     # ein öffentlicher Namensdienst: Geht das ohne Namen, fehlt nur die Namensauflösung
TON = ("Ton öffnen", ["tue", "einstellungen-ton"])
NETZ = ("WLAN öffnen", ["tue", "einstellungen-netz"])


def lauf(*befehl, frist=8):
    """(Rückgabe, Ausgabe, Fehlertext); Rückgabe None: Das Programm gibt es nicht oder es antwortet nicht."""
    try:
        r = subprocess.run(befehl, capture_output=True, text=True, errors="replace", timeout=frist, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"})
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.SubprocessError):
        return None, "", ""


def erreicht(ziel, port, frist=4):
    """"" wenn dort jemand annimmt, sonst „name“, „zu“ (abgelehnt) oder „still“ (keine Antwort)"""
    try:
        socket.create_connection((ziel, port), frist).close()
        return ""
    except socket.gaierror:
        return "name"
    except ConnectionRefusedError:
        return "zu"
    except (OSError, UnicodeError):
        return "still"


def baustein(funktion):
    """Ergebnis, wenn für eine Funktion etwas fehlt, sonst None"""
    f = next(x for x in system.funktionen() if x["id"] == funktion)
    fehlt = [b for b in f["teile"] if not system.vorhanden(b["probe"]) and system.familie() not in b["nirgends"]]
    if not fehlt:
        return None
    warum = "Beim Einrichten von Rastona wurde es abgewählt." if f["stand"] == "weg" else "Gebraucht wird: " + ", ".join(b["wozu"] for b in fehlt) + "."
    return p(SCHLECHT, f"Für „{f['name']}“ fehlt noch etwas", warum, ["Öffne ein Terminal und füge diesen Befehl ein. Er fragt nach deinem Passwort."], befehl=system.befehl_fuer(fehlt))


# ------------------------------------------------------------ Internet
def probe_internet():
    """{name, fest, code, wohin, uhr, proxy, tor}: Klappt der Name, klappt eine feste Adresse, was antwortet die Probeseite, wie falsch geht die Uhr (Sekunden).

    proxy: "" ohne Vermittler, sonst „Rechner:Anschluss“ oder „?“ (eingetragen, aber nicht auswertbar); tor: Nimmt er Verbindungen an? Mit Proxy geht die
    Probeseite über ihn, denn der direkte Weg ist dort meist gesperrt."""
    aus = {"name": False, "fest": False, "code": 0, "wohin": "", "uhr": 0, "proxy": "", "tor": False}
    woher, rechner, port, ausweis = netzlage.proxy()
    if woher:
        aus["proxy"] = f"{rechner}:{port}" if rechner else "?"
        aus["tor"] = bool(rechner) and not erreicht(rechner, port)
    try:
        socket.getaddrinfo(PROBE, 80, socket.AF_UNSPEC, socket.SOCK_STREAM)
        aus["name"] = True
    except (OSError, UnicodeError):
        pass
    aus["fest"] = not erreicht(*FESTE)
    if aus["tor"] or aus["name"]:
        try:
            v = http.client.HTTPConnection(rechner, port, timeout=8) if aus["tor"] else http.client.HTTPConnection(PROBE, 80, timeout=5)
            v.request("HEAD", f"http://{PROBE}/" if aus["tor"] else "/", headers={"Proxy-Authorization": ausweis} if aus["tor"] and ausweis else {})
            a = v.getresponse()
            aus["code"], aus["wohin"] = a.status, a.headers.get("Location", "")
            if d := a.headers.get("Date"):
                aus["uhr"] = int(time.time() - email.utils.parsedate_to_datetime(d).timestamp())
            v.close()
        except (OSError, http.client.HTTPException, ValueError):
            pass
    return aus


def regeln_internet(netze, weg, router, vpn, funk_aus, probe):
    echte = [n for n in netze if not n["vpn"]]
    if funk_aus and not echte:
        return [p(SCHLECHT, "Das WLAN ist ausgeschaltet", "Am Rechner ist der Flugmodus an oder ein Schalter für den Funk umgelegt.", ["Schalte das WLAN ein.", "Manche Laptops haben dafür eine Taste mit Funk- oder Flugzeugzeichen."], NETZ)]
    if not echte:
        return [p(SCHLECHT, "Der Rechner ist mit keinem Netz verbunden", "", ["Wähle dein WLAN aus oder stecke ein Netzwerkkabel ein."], NETZ)]
    if all(n["ip"].startswith("169.254.") for n in echte):
        return [p(SCHLECHT, "Der Rechner hat vom Router keine Adresse bekommen", "", ["Schalte das WLAN aus und wieder ein oder stecke das Kabel neu ein.", "Hilft das nicht, starte den Router neu und warte drei Minuten."], NETZ)]
    aus = [p(GUT, "Der Rechner ist mit einem Netz verbunden")]
    gut = probe["code"] == 200
    if not weg:
        return aus + [p(SCHLECHT, "Das Netz führt nicht ins Internet", "Der Rechner kennt keinen Router.", ["Verbinde dich neu.", "Hast du die Adresse von Hand eingetragen? Dann fehlt dort das Feld „Router“."], NETZ)]
    if probe["proxy"] and not (probe["proxy"] == "?" and gut):
        aus.append(regel_proxy(probe, gut))
    elif not gut and not probe["fest"] and not router:
        aus.append(p(SCHLECHT, "Der Router antwortet nicht", "Vielleicht ist er aus, oder das WLAN ist zu schwach.", ["Gehe näher an den Router.", "Starte ihn neu und warte drei Minuten."], NETZ))
    elif 300 <= probe["code"] < 400 and PROBE not in probe["wohin"] or probe["code"] == 511:
        aus.append(p(SCHLECHT, "Dieses WLAN will zuerst eine Anmeldung", "Das ist in Hotels, Zügen und Cafés üblich.", ["Öffne den Browser und rufe http://example.org auf.", "Dann erscheint die Anmeldeseite des WLANs."]))
    elif not probe["name"] and probe["fest"]:
        aus.append(p(SCHLECHT, "Das Internet geht, aber Namen von Webseiten werden nicht gefunden", "Der Namensdienst (DNS) antwortet nicht.", ["Starte den Router neu.", "Hilft das nicht: Schalte in den Einstellungen „Für Experten: alles zeigen“ ein. Öffne dann „WLAN und Internet“ und trage bei „Namen auflösen mit“ 9.9.9.9 ein."], NETZ))
    elif not gut and not probe["fest"]:
        aus.append(p(SCHLECHT, "Der Router ist da, aber nicht mit dem Internet verbunden", "", ["Leuchtet am Router ein rotes Licht? Starte ihn neu und warte drei Minuten.", "Geht auch auf anderen Geräten kein Internet, frage deinen Anbieter nach einer Störung."]))
    else:
        aus.append(p(GUT, "Das Internet ist erreichbar"))
    if vpn:
        aus.append(p(INFO if gut else ACHTUNG, "Ein VPN ist an", f"Aller Verkehr läuft über „{vpn}“.", ["Gehen einzelne Seiten nicht, schalte das VPN kurz aus."], NETZ))
    if abs(probe["uhr"]) > 300:
        aus.append(p(SCHLECHT, "Die Uhr am Rechner geht falsch", f"Sie liegt etwa {dauer(abs(probe['uhr']))} daneben. Viele Webseiten melden dann, sie seien nicht sicher.", ["Schalte in den Einstellungen ein, dass sich die Uhr von selbst stellt."], ("Zeit öffnen", ["tue", "einstellungen-zeit"])))
    return aus


def regel_proxy(probe, gut):
    """In diesem Netz geht der Weg über einen Vermittler (Proxy). Router und Anbieter sind dann selten schuld."""
    wo, weg = f"Eingetragen ist: {probe['proxy']}", "Bist du nicht in der Schule oder Firma? Dann schalte ihn aus: in den Einstellungen „Für Experten: alles zeigen“ einschalten, „WLAN und Internet“ öffnen und bei „Proxy“ „Aus“ wählen."
    if probe["proxy"] == "?":
        return p(ACHTUNG, "Das Internet läuft über einen Proxy, den Rastona nicht prüfen kann", "Ein Proxy ist ein Vermittler, den manche Schulen und Firmen vorgeben.", ["Öffne eine Webseite im Browser. Geht sie auf, ist alles gut.", weg], NETZ)
    if not probe["tor"]:
        return p(SCHLECHT, "Der eingetragene Proxy antwortet nicht", f"Ein Proxy ist ein Vermittler, den manche Schulen und Firmen vorgeben. {wo}.", [weg, "Bist du dort, frage nach, ob die Adresse noch stimmt."], NETZ)
    if probe["code"] == 407:
        return p(SCHLECHT, "Der Proxy verlangt eine Anmeldung", wo + ".", ["Öffne eine Webseite im Browser. Er fragt nach Name und Passwort.", "Beides bekommst du von deiner Schule oder Firma."], NETZ)
    if 300 <= probe["code"] < 400 and PROBE not in probe["wohin"] or probe["code"] == 511:
        return p(SCHLECHT, "Dieses Netz will zuerst eine Anmeldung", wo + ".", ["Öffne den Browser und rufe http://example.org auf.", "Dann erscheint die Anmeldeseite."])
    if gut or 300 <= probe["code"] < 400:
        return p(GUT, "Das Internet ist über den Proxy erreichbar")
    if 400 <= probe["code"] < 500:
        return p(ACHTUNG, "Der Proxy ist da, sperrt aber die Probeseite", wo + ".", ["Öffne eine andere Webseite im Browser. Geht auch die nicht, frage deine Schule oder Firma."], NETZ)
    return p(SCHLECHT, "Der Proxy ist da, kommt aber selbst nicht ins Internet", wo + ".", ["Warte einen Moment und versuche es noch einmal.", "Bleibt es so, frage deine Schule oder Firma."], NETZ)


def dauer(s):
    return f"{s // 86400} Tage" if s >= 2 * 86400 else f"{s // 3600} Stunden" if s >= 7200 else f"{s // 60} Minuten"


def funk_aus(ort="/sys/class/rfkill"):
    zeiger = []
    for d in Path(ort).glob("*"):
        try:
            if (d / "type").read_text().strip() == "wlan":
                zeiger.append("1" in (d / "hard").read_text() or "1" in (d / "soft").read_text())
        except OSError:
            pass
    return bool(zeiger) and all(zeiger)


def suche_internet(_v="", _e=""):
    netze, (weg, router) = netzlage.netze(), netzlage.standardweg()
    return regeln_internet(netze, weg, bool(router) and (netzlage.antwortet(router, 1) or bool(netzlage.nachbarn().get(router))), netzlage.vpn_an(), funk_aus(), probe_internet())


# ------------------------------------------------------------ Ton und Mikrofon
def lies_ton():
    """{dienst, aus: (Name, stumm, laut) oder None, ein: dasselbe, mikros}"""
    code, text, _ = lauf("pactl", "info")
    if code != 0:
        return {"dienst": code is not None and "refused" not in _, "da": code is not None, "aus": None, "ein": None, "ausgaben": 0}

    def eines(art, standard):
        ein = re.search(rf"^{standard}: (.+)$", text, re.M)
        name = ein[1].strip() if ein else ""
        if not name or name == "auto_null" or name.endswith(".monitor") and art == "source":
            return None
        stumm = "yes" in lauf("pactl", f"get-{art}-mute", name)[1]
        laut = re.search(r"(\d+)%", lauf("pactl", f"get-{art}-volume", name)[1])
        return name, stumm, int(laut[1]) if laut else 100
    zeilen = [z.split("\t")[1] for z in lauf("pactl", "list", "short", "sinks")[1].splitlines() if z.count("\t")]
    return {"dienst": True, "da": True, "aus": eines("sink", "Default Sink"), "ein": eines("source", "Default Source"), "ausgaben": len([z for z in zeilen if z != "auto_null"])}


def regeln_dienst(t):
    if not t["da"]:
        return [p(SCHLECHT, "Das Programm „pactl“ fehlt", "Damit steuert Rastona den Ton.", befehl="rastona pruefen")]
    return [p(SCHLECHT, "Der Tondienst läuft nicht", "Ohne ihn kommt aus keinem Programm Ton.", ["Melde dich ab und wieder an.", "Hilft das nicht, starte den Rechner neu."])]


def regeln_ton(t):
    if not t["aus"] and not t["dienst"]:
        return regeln_dienst(t)
    aus = [p(GUT, "Der Tondienst läuft")]
    if not t["aus"]:
        return aus + [p(SCHLECHT, "Der Rechner findet keinen Lautsprecher", "", ["Stecke Kopfhörer oder Lautsprecher neu ein.", "Prüfe, ob ein Bluetooth-Gerät verbunden ist.", "Starte den Rechner neu."], TON)]
    name, stumm, laut = t["aus"]
    if stumm:
        aus.append(p(SCHLECHT, "Der Ton ist stumm geschaltet", "", ["Schalte ihn ein, zum Beispiel mit der Taste mit dem durchgestrichenen Lautsprecher."], ("Ton einschalten", ["tue", "stumm"])))
    elif laut < 5:
        aus.append(p(SCHLECHT, "Der Ton ist ganz leise gestellt", f"Er steht auf {laut} %.", ["Mache ihn lauter."], TON))
    else:
        aus.append(p(GUT, f"Der Ton ist an und steht auf {laut} %"))
    if re.search("hdmi|displayport", name, re.I):
        aus.append(p(ACHTUNG, "Der Ton geht gerade an den Bildschirm oder Fernseher", "Hat der keine Lautsprecher, hörst du nichts.", ["Wähle bei „Ton“ einen anderen Lautsprecher."], TON))
    elif t["ausgaben"] > 1:
        aus.append(p(INFO, f"Es gibt {t['ausgaben']} Wege für den Ton", "Vielleicht ist gerade der falsche gewählt.", ["Wähle bei „Ton“ den Lautsprecher, den du hören willst."], TON))
    return aus


def regeln_mikro(t):
    if not t["dienst"]:
        return regeln_dienst(t)
    if not t["ein"]:
        return [p(SCHLECHT, "Der Rechner findet kein Mikrofon", "", ["Stecke ein Mikrofon oder Headset ein.", "Manche Laptops haben eine Taste oder einen Schieber, der das Mikrofon abschaltet."], TON)]
    _, stumm, laut = t["ein"]
    if stumm:
        return [p(SCHLECHT, "Das Mikrofon ist stumm geschaltet", "", ["Schalte es bei „Ton“ ein."], TON)]
    return [p(ACHTUNG, "Das Mikrofon ist sehr leise gestellt", f"Es steht auf {laut} %.", ["Stelle es bei „Ton“ lauter."], TON) if laut < 20 else p(GUT, "Ein Mikrofon ist da und eingeschaltet")]


def suche_ton(v="", _e=""):
    t = lies_ton()
    return regeln_mikro(t) if v == "mikrofon" else regeln_ton(t)


# ------------------------------------------------------------ Bluetooth
def regeln_bluetooth(objekte, sperre):
    aus = handyhilfe.regeln_funk(objekte, sperre)
    if aus[-1]["stand"] != GUT:
        return aus
    knopf = ("Bluetooth öffnen", ["tue", "einstellungen-bluetooth"])
    alle = [o["org.bluez.Device1"] for o in objekte.values() if o.get("org.bluez.Device1", {}).get("Paired")]
    if not alle:
        return aus + [p(INFO, "Es ist noch kein Gerät gekoppelt", "", ["Schalte am Gerät den Kopplungsmodus ein. Oft musst du dafür eine Taste lange drücken, bis ein Licht blinkt.", "Suche es dann in den Einstellungen."], knopf)]
    for g in alle:
        name = g.get("Alias") or g.get("Name") or "Gerät"
        akku = next((o["org.bluez.Battery1"].get("Percentage") for q, o in objekte.items() if "org.bluez.Battery1" in o and o.get("org.bluez.Device1") is g), None)
        if g.get("Blocked"):
            aus.append(p(SCHLECHT, f"„{name}“ ist gesperrt", "", ["Entferne das Gerät und kopple es neu."], knopf))
        elif not g.get("Connected"):
            aus.append(p(ACHTUNG, f"„{name}“ ist gerade nicht verbunden", "", ["Schalte das Gerät ein und lege es neben den Rechner.", "Ist es noch mit einem Handy verbunden, trenne es dort zuerst.", "Hilft das nicht, entferne es und kopple es neu."], knopf))
        elif akku is not None and akku < 15:
            aus.append(p(ACHTUNG, f"Der Akku von „{name}“ ist fast leer", f"Er steht bei {akku} %.", ["Lade das Gerät auf."]))
        else:
            aus.append(p(GUT, f"„{name}“ ist verbunden"))
    return aus


# ------------------------------------------------------------ Drucker
def regeln_drucker(da, dienst, drucker, standard, auftraege, finder):
    knopf = ("Drucker öffnen", ["tue", "einstellungen-drucker"])
    if not da:
        return [p(SCHLECHT, "Das Drucksystem fehlt auf diesem Rechner", "Es heißt „CUPS“.", ["Hole in der Softwareverwaltung das Paket „cups“."])]
    if not dienst:
        return [p(SCHLECHT, "Das Drucksystem läuft nicht", "", ["Starte den Rechner neu.", "Hilft das nicht, startet es dieser Befehl im Terminal:"], befehl="sudo systemctl enable --now cups")]
    aus = [p(GUT, "Das Drucksystem läuft")]
    if not drucker:
        aus.append(p(SCHLECHT, "Es ist noch kein Drucker eingerichtet", "", ["Schalte den Drucker ein und verbinde ihn mit demselben WLAN oder mit einem USB-Kabel.", "Füge ihn dann in den Einstellungen hinzu."], knopf))
        if not finder:
            aus.append(p(ACHTUNG, "Drucker im WLAN findet der Rechner nicht von selbst", "Dafür fehlt der Dienst „Avahi“.", ["Hole in der Softwareverwaltung das Paket „avahi-daemon“ (auf manchen Systemen „avahi“)."]))
        return aus
    for name, zustand in drucker:
        n = name.replace("_", " ")
        if "disabled" in zustand:
            aus.append(p(SCHLECHT, f"„{n}“ ist angehalten", "Das passiert nach einem Fehler, etwa bei leerem Papierfach.", ["Prüfe Papier, Tinte und die Anzeige am Drucker.", "Dieser Befehl im Terminal lässt ihn weiterdrucken:"], befehl=f"sudo cupsenable {name}" if re.fullmatch(r"[\w.\-]+", name) else ""))
        else:
            aus.append(p(GUT, f"„{n}“ ist bereit"))
    if auftraege:
        aus.append(p(ACHTUNG, "Es wartet noch 1 Druckauftrag" if auftraege == 1 else f"Es warten noch {auftraege} Druckaufträge", "Ein alter Auftrag kann alle neuen aufhalten.", ["Ist der Drucker an und im selben Netz?", "Brich alte Aufträge in den Einstellungen ab."], knopf))
    if not standard and len(drucker) > 1:
        aus.append(p(INFO, "Kein Drucker ist als Standard gewählt", "Programme nehmen dann vielleicht den falschen.", (), knopf))
    return aus


def suche_drucker(_v="", _e=""):
    if not shutil.which("lpstat"):
        return regeln_drucker(False, False, [], "", 0, False)
    drucker, standard = auskunft.drucker_aus(lauf("lpstat", "-p", "-d")[1])
    return regeln_drucker(True, "is running" in lauf("lpstat", "-r")[1], drucker, standard, len(lauf("lpstat", "-o")[1].splitlines()), any(Path(o, "avahi-daemon/socket").exists() for o in ("/run", "/var/run")))


# ------------------------------------------------------------ Diktieren
def regeln_diktat(fehlt, modelle, modell, bereit, mikro, ram, frei):
    knopf = ("Diktieren öffnen", ["tue", "einstellungen-diktat"])
    if fehlt:
        return [fehlt]
    if not modelle:
        return [p(SCHLECHT, "Auf diesem Rechner läuft die Spracherkennung nicht", "Es gibt sie für seine Bauart oder sein System nicht fertig.")]
    aus = list(mikro)
    m = next((x for x in modelle if x["id"] == modell), modelle[0])
    if bereit:
        aus.append(p(GUT, f"Die Spracherkennung „{m['name']}“ ist geladen"))
        if ram and ram < m["ram"]:
            aus.append(p(ACHTUNG, "Der Arbeitsspeicher ist knapp", f"„{m['name']}“ möchte etwa {m['ram'] / 1000:.1f} GB für sich.".replace(".", ",", 1), ["Schließe andere Programme oder nimm die kleinere Spracherkennung."], knopf))
    else:
        aus.append(p(SCHLECHT, "Die Spracherkennung ist noch nicht geladen", f"Sie wird einmal aus dem Internet geholt, etwa {m['mb']} MB.", ["Drücke Win + H und folge der Frage.", "Dafür brauchst du kurz das Internet, danach nie wieder."], knopf))
        if frei < (m["mb"] + 200) << 20:
            aus.append(p(SCHLECHT, "Dafür ist zu wenig Platz frei", "", ["Räume etwas auf."], ("Zeigen, was Platz braucht", ["fresser"])))
    return aus


def suche_diktat(_v="", _e=""):
    gemerkt = einstellungen.Einstellungen()["system"]
    if "diktat" in system.abgewaehlt():
        return [p(SCHLECHT, "Diktieren wurde beim Einrichten abgewählt", "Deshalb tut Win + H nichts.", ["Willst du es doch, füge diesen Befehl in ein Terminal ein und setze das Häkchen bei „Diktieren“."], befehl=system.AENDERN)]
    if gemerkt.get("diktat.an") is False:
        return [p(SCHLECHT, "Diktieren ist ausgeschaltet", "Deshalb tut Win + H nichts.", ["Schalte es in den Einstellungen unter „Diktieren“ wieder ein."], ("Diktieren öffnen", ["tue", "einstellungen-diktat"]))]
    modell = diktat.wahl(str(gemerkt.get("diktat.modell", "")))
    return regeln_diktat(baustein("diktat"), diktat.modelle(), modell, diktat.bereit(modell), regeln_mikro(lies_ton()), diktat.arbeitsspeicher(), shutil.disk_usage(Path.home()).free)


# ------------------------------------------------------------ Bildschirm aufnehmen
def regeln_aufnahme(fehlt, frei, mitschnitt, kamera, x11=True):
    if fehlt:
        return [fehlt]
    aus = [p(GUT, "Alles zum Aufnehmen ist da")]
    if not x11:
        aus.append(p(SCHLECHT, "Aufnehmen geht nur, wenn du mit „Rastona“ angemeldet bist", "", ["Melde dich ab und wähle beim Anmelden „Rastona“."]))
    if frei < 2 << 30:
        aus.append(p(SCHLECHT if frei < 300 << 20 else ACHTUNG, "Auf dem Rechner ist wenig Platz", "Videos brauchen viel davon.", ["Räume etwas auf."], ("Zeigen, was Platz braucht", ["fresser"])))
    if not mitschnitt:
        aus.append(p(ACHTUNG, "Der Ton des Rechners lässt sich gerade nicht mitschneiden", "Das Video bleibt dann stumm.", ["Prüfe den Ton."], ("Ton prüfen", ["fehlersuche", "ton"])))
    return aus + [p(GUT, "Eine Kamera ist angeschlossen") if kamera else p(INFO, "Es ist keine Kamera angeschlossen", "Das stört nur, wenn du dich selbst im Video zeigen willst.")]


def suche_aufnahme(_v="", _e=""):
    quellen = [z.split("\t")[1] for z in lauf("pactl", "list", "short", "sources")[1].splitlines() if z.count("\t")]
    ziel = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or str(Path.home())
    return regeln_aufnahme(baustein("aufnahme"), shutil.disk_usage(ziel if Path(ziel).is_dir() else Path.home()).free, any(q.endswith(".monitor") for q in quellen),
                           any(Path("/sys/class/video4linux").glob("video*")), os.environ.get("XDG_SESSION_TYPE", "x11") != "wayland")


# ------------------------------------------------------------ Windows-Programme
def regeln_windows(taugt, wine, bits, eingerichtet, frei):
    if not taugt:
        return [p(SCHLECHT, "Auf diesem Prozessor laufen Windows-Programme nicht", f"Er ist von der Bauart „{platform.machine()}“, Windows-Programme sind meist für andere gemacht.", ["Suche in der Softwareverwaltung nach einer Fassung für Linux."])]
    aus = []
    if not wine:
        aus.append(p(SCHLECHT, "Der Helfer für Windows-Programme fehlt noch", "Er heißt „Wine“.", ["Doppelklicke auf ein Windows-Programm. Rastona holt Wine dann mit dir zusammen."], ("Windows-Programme öffnen", ["windows"])))
    elif bits and 32 not in bits:
        aus.append(p(ACHTUNG, "Alte Programme mit 32 Bit laufen noch nicht", "Neuere gehen schon.", ["Doppelklicke auf das alte Programm. Rastona holt den fehlenden Teil."], ("Windows-Programme öffnen", ["windows"])))
    else:
        aus.append(p(GUT, "Der Helfer für Windows-Programme ist da"))
    if wine and not eingerichtet:
        aus.append(p(INFO, "Es wurde noch kein Windows-Programm gestartet", "Der erste Start dauert ein paar Minuten länger."))
    if frei < 3 << 30:
        aus.append(p(ACHTUNG, "Auf dem Rechner ist wenig Platz", "Windows-Programme brauchen oft mehrere Gigabyte.", ["Räume etwas auf."], ("Zeigen, was Platz braucht", ["fresser"])))
    return aus


def suche_windows(_v="", _e=""):
    return regeln_windows(windows.rechner_taugt(), bool(shutil.which("wine")), windows.kann(), bool(windows.eingerichtet()), shutil.disk_usage(Path.home()).free)


# ------------------------------------------------------------ Server und Netzlaufwerke
def ssh_ziel(s):
    """(Rechner, Port, über einen anderen Rechner?) so, wie ssh es nach seiner eigenen Einstellung auflöst"""
    code, text, _ = lauf(*server.befehl(s | {"befehl": ""}, teilen=False)[:-2], "-G", "--", server.ziel(s))
    w = dict(z.partition(" ")[::2] for z in text.splitlines()) if code == 0 else {}
    port = w.get("port", "")
    return w.get("hostname") or s["rechner"], int(port) if port.isdigit() else s["port"] or 22, any(w.get(k, "none") != "none" for k in ("proxyjump", "proxycommand"))


def regel_server(name, ziel, port, fehler, umweg=False):
    if umweg:
        return p(INFO, f"„{name}“ läuft über einen anderen Rechner", "Das kann nur ssh selbst prüfen.", ["Öffne ihn im Terminal und lies die Meldung."])
    if not fehler:
        return p(GUT, f"„{name}“ ist erreichbar")
    return {"name": p(SCHLECHT, f"Den Namen von „{name}“ kennt niemand", f"Gesucht wird „{ziel}“.", ["Ist er richtig geschrieben?", "Rechner bei der Arbeit findest du oft nur, wenn das VPN an ist."]),
            "zu": p(SCHLECHT, f"„{name}“ ist an, nimmt aber keine Verbindung an", f"An Anschluss {port} hört niemand zu.", ["Läuft dort der Dienst für die Fernwartung (sshd)?", "Benutzt er vielleicht einen anderen Anschluss als 22?"]),
            "still": p(SCHLECHT, f"„{name}“ antwortet nicht", "Er ist aus, in einem anderen Netz, oder eine Firewall verschluckt die Anfrage.", ["Ist der Rechner an?", "Brauchst du dafür ein VPN?", f"Für Fachleute: Die Firewall dort muss TCP {port} hereinlassen."])}[fehler]


def suche_server(_v="", eingabe=""):
    if not shutil.which("ssh"):
        return [p(SCHLECHT, "Das Programm „ssh“ fehlt", "", ["Hole in der Softwareverwaltung das Paket „openssh-client“ (auf manchen Systemen „openssh“)."])]
    if eingabe:
        try:
            s = {"name": eingabe, "befehl": "", **server.pruefe_adresse(eingabe)}
        except ValueError as f:
            return [p(INFO, "Das ist keine Adresse", str(f))]
        alle = [s]
    else:
        alle = server.liste()[:20]
    if not alle:
        return [p(INFO, "Es ist noch kein Server eingetragen", "Trage oben eine Adresse ein, dann prüft Rastona sie sofort.", (), ("Terminal öffnen", ["terminal"]))]

    def eines(s):
        ziel, port, umweg = ssh_ziel(s)
        return regel_server(s["name"], ziel, port, "" if umweg else erreicht(ziel, port), umweg)
    with concurrent.futures.ThreadPoolExecutor(8) as f:
        return list(f.map(eines, alle))


LAUFWERKSARTEN = ((445, "Windows-Freigabe (SMB)", "smb"), (22, "SFTP über ssh", "sftp"), (2049, "NFS", "nfs"), (443, "WebDAV oder Weboberfläche", "davs"), (21, "FTP", "ftp"))


def regeln_laufwerk(fehlt, eingabe, offen, name_da):
    if fehlt:
        return [fehlt]
    if not eingabe:
        return [p(GUT, "Rastona kann Ordner von anderen Rechnern öffnen"), p(INFO, "Welcher Rechner klappt nicht?", "Trage oben seinen Namen oder seine Adresse ein. Rastona sieht dann nach, was er anbietet.")]
    if not name_da:
        return [p(SCHLECHT, f"Den Namen „{eingabe}“ kennt niemand", "", ["Hänge „.local“ an, zum Beispiel „nas.local“.", "Oder nimm die Adresse aus vier Zahlen. Sie steht im Router bei den Geräten."])]
    if not offen:
        return [p(SCHLECHT, f"„{eingabe}“ bietet keinen Ordner an oder antwortet nicht", "", ["Ist er an und im selben Netz?", "Ist dort die Freigabe eingeschaltet?", "In Windows heißt der Schalter „Datei- und Druckerfreigabe“."])]
    dateien = [(n, a) for port, n, a in LAUFWERKSARTEN if port in offen and a != "davs"]
    if not dateien:
        return [p(ACHTUNG, f"„{eingabe}“ hat nur eine Webseite", "Einen Ordner bietet er so nicht an, außer über WebDAV.", ["Schalte dort die Freigabe für Dateien ein."])]
    return [p(GUT, f"„{eingabe}“ ist erreichbar: {', '.join(n for n, _ in dateien)}"), p(INFO, "Klappt es trotzdem nicht?", f"Schreibe in „Dateien“ oben in die Adresse: {dateien[0][1]}://{eingabe}", ["Name und Passwort sind die vom anderen Rechner, nicht deine von hier."])]


def suche_laufwerk(_v="", eingabe=""):
    eingabe = re.sub(r"^\w+://|/.*$", "", eingabe.strip()).rpartition("@")[2]
    if not re.fullmatch(r"[\w.\-]{1,253}", eingabe):
        return regeln_laufwerk(baustein("netz"), "", (), True)
    with concurrent.futures.ThreadPoolExecutor(8) as f:
        e = dict(zip([a[0] for a in LAUFWERKSARTEN], f.map(lambda a: erreicht(eingabe, a[0], 3), LAUFWERKSARTEN)))
    return regeln_laufwerk(baustein("netz"), eingabe, [k for k, v in e.items() if not v], "name" not in e.values())


# ------------------------------------------------------------ Backup
def regeln_backup(da, ziele, stand, wann, erreichbar, jetzt):
    knopf = ("Backup öffnen", ["backup"])
    if not da:
        return [baustein("backup") or p(SCHLECHT, "Das Programm „restic“ fehlt", befehl="rastona pruefen")]
    if not ziele:
        return [p(SCHLECHT, "Es ist noch kein Backup eingerichtet", "Geht der Rechner kaputt, sind deine Dateien weg.", ["Stecke eine USB-Platte an und richte es ein. Das dauert wenige Minuten."], knopf)]
    aus = []
    for z in ziele:
        s, n = stand.get(z["id"], {}), z["name"]
        if not erreichbar(z):
            aus.append(p(ACHTUNG, f"„{n}“ ist gerade nicht angeschlossen", "", ["Stecke die Platte an und entsperre sie, wenn Rastona danach fragt."], knopf))
        if s.get("ergebnis") == "fehler":
            aus.append(p(SCHLECHT, f"Das letzte Backup auf „{n}“ hat nicht geklappt", s.get("text", ""), ["Starte es noch einmal."], knopf))
        elif not s.get("zeit"):
            aus.append(p(ACHTUNG, f"Auf „{n}“ wurde noch nie gesichert", "", ["Starte das erste Backup."], knopf))
        elif jetzt - s["zeit"] > 14 * 86400:
            aus.append(p(ACHTUNG, f"Das letzte Backup auf „{n}“ ist {int((jetzt - s['zeit']) // 86400)} Tage alt", "", ["Starte ein neues."], knopf))
        else:
            aus.append(p(GUT, f"„{n}“ wurde zuletzt gesichert: {backup.wann_text(s['zeit'])}"))
    if not backup.WANN.get(wann):
        aus.append(p(INFO, "Rastona sichert nicht von selbst", "Du musst selbst daran denken.", (), knopf))
    return aus


def suche_backup(_v="", _e=""):
    e = backup.lies()
    return regeln_backup(backup.vorhanden(), e["ziele"], backup.stand(), e["wann"], backup.erreichbar, time.time())


# ------------------------------------------------------------ KI-Helfer
def regeln_ki(stufe, helfer, kasten, ordnerfehler, schirm, netz, hoechstens="alles", gesperrt=(), proxy=""):
    """helfer: (Name, "") oder ("", Grund); netz: Kommt der Helfer hinaus; proxy: Vermittler, den nur die Einstellungen kennen, der Helfer aber nicht; hoechstens: was die Verwaltung erlaubt; gesperrt: zuletzt abgelehnte Adressen"""
    knopf = ("KI-Helfer öffnen", ["tue", "einstellungen-ki"])
    aus = []
    if hoechstens == "aus":
        aus.append(p(SCHLECHT, "Die KI ist auf diesem Rechner nicht erlaubt", "Festgelegt hat das, wer ihn verwaltet. Nachsehen und ändern: rastona ki grenze"))
    elif stufe == "aus":
        if hoechstens != "alles":
            aus.append(p(ACHTUNG, f"Erlaubt ist höchstens „{ki.STUFEN[hoechstens]}“", "Festgelegt hat das, wer den Rechner verwaltet. Wählst du mehr, bleibt die KI aus."))
        aus.append(p(SCHLECHT, "Die KI ist ausgeschaltet", "So ist es ab Werk.", ["Wähle in den Einstellungen, wie viel sie darf."], knopf))
    aus.append(p(GUT, f"„{helfer[0]}“ ist installiert") if helfer[0] else p(SCHLECHT, "Der KI-Helfer fehlt noch", helfer[1], (), knopf))
    if stufe != "alles":
        aus.append(p(SCHLECHT, "Die Absperrung für den Helfer geht nicht", kasten) if kasten else p(GUT, "Die Absperrung für den Helfer funktioniert"))
    aus += [p(ACHTUNG, "Ein freigegebener Ordner geht nicht", f, (), knopf) for f in ordnerfehler]
    if gesperrt and stufe not in ("aus", "alles"):
        aus.append(p(ACHTUNG, "Rastona hat Internetadressen abgelehnt", ", ".join(gesperrt), ["Braucht der Helfer sie, erlaube sie unter „Zusätzliche Grenzen“."], knopf))
    if stufe == "programme" and schirm:
        aus.append(schirm)
    if not netz and proxy:
        aus.append(p(ACHTUNG, "Der KI-Helfer kennt den Proxy nicht", "Das Internet läuft hier über einen Vermittler. Browser finden ihn in den Einstellungen, KI-Helfer nicht." + ("" if proxy == "?" else " Der Befehl trägt ihn für alle Programme ein; danach neu anmelden."),
                     ["Frage deine Schule oder Firma, welchen Proxy Programme im Terminal brauchen."] if proxy == "?" else (), ("Internet prüfen", ["fehlersuche", "internet"]),
                     befehl="" if proxy == "?" else "echo " + shlex.quote(f"export HTTPS_PROXY={shlex.quote('http://' + proxy)} https_proxy={shlex.quote('http://' + proxy)}") + " >> ~/.profile"))
        return aus
    aus.append(p(GUT, "Das Internet ist erreichbar") if netz else p(SCHLECHT, "Der Rechner ist nicht im Internet", "Fast alle KI-Helfer brauchen es.", (), ("Internet prüfen", ["fehlersuche", "internet"])))
    return aus


def suche_ki(_v="", _e=""):
    e = ki.einstellung()
    try:
        helfer = ki.helfer(e)[0], ""
    except ki.Nein as f:
        helfer = "", str(f)
    fehler = ki.pruefe_alle(e["ordner"])[1] if e["stufe"] in ("ordner", "programme") else []
    begrenzt = e["netz"] != "frei" or e["gesperrt"]
    abgelehnt = list(dict.fromkeys(z["text"].partition("abgelehnt: Verbindung zu ")[2] for z in ki.protokollzeilen(200) if "abgelehnt: Verbindung zu " in z["text"]))[:5] if begrenzt else []
    woher, rechner, port, ausweis = netzlage.proxy()
    ueber = bool(rechner) and tunnel(rechner, port, ausweis)
    netz = ueber if woher == "umgebung" and rechner else not erreicht(PROBE, 443)
    nur_browser = (f"{rechner}:{port}" if ueber else "" if rechner else "?") if woher == "einstellung" else ""
    return regeln_ki(e["stufe"], helfer, ki.kasten_geht(), fehler, baustein("ki"), netz, ki.grenze(), abgelehnt, nur_browser)


def tunnel(rechner, port, ausweis=""):
    """Lässt der Proxy eine verschlüsselte Verbindung nach draußen zu?"""
    v = http.client.HTTPConnection(rechner, port, timeout=8)
    v.set_tunnel(PROBE, 443, {"Proxy-Authorization": ausweis} if ausweis else {})
    try:
        v.connect()
        return True
    except (OSError, http.client.HTTPException):
        return False
    finally:
        v.close()


# ------------------------------------------------------------ Bausteine
def suche_rastona(_v="", _e=""):
    alle = system.bausteine()
    if grund := system.falsches_python(alle):
        return [p(SCHLECHT, "Rastona läuft mit dem falschen Python", grund)]
    ohne = system.abgewaehlt()
    fehlt = [b for b in system.fehlende() if b["funktion"] not in ohne and system.familie() not in b["nirgends"]]
    frei = shutil.disk_usage(Path.home()).free
    aus = [p(SCHLECHT if any(b["rang"] == "muss" for b in fehlt) else ACHTUNG, "Ein Baustein fehlt" if len(fehlt) == 1 else f"Es fehlen {len(fehlt)} Bausteine", "Gebraucht für: " + ", ".join(dict.fromkeys(b["wozu"] for b in fehlt)) + ".",
             ["Öffne ein Terminal und füge diesen Befehl ein. Er fragt nach deinem Passwort."], befehl=system.befehl_fuer(fehlt)) if fehlt else p(GUT, "Alle Bausteine von Rastona sind da")]
    if frei < 2 << 30:
        aus.append(p(SCHLECHT if frei < 300 << 20 else ACHTUNG, "Auf dem Rechner ist kaum noch Platz", "Dann stürzen Programme ab und Einstellungen gehen verloren.", ["Räume etwas auf."], ("Zeigen, was Platz braucht", ["fresser"])))
    else:
        aus.append(p(GUT, "Es ist genug Platz frei"))
    aus.append(p(INFO, "Die Oberfläche hängt oder sieht komisch aus?", "Offene Programme bleiben dabei offen.", (), ("Rastona neu laden", ["neustart"])))
    return aus


# ------------------------------------------------------------ Welche Anschlüsse?
AUSGANG = "hinaus"
# Funktion, Richtung, Anschlüsse, Erläuterung. Eingehend hören nur „Handy“ und die Fernhilfe zu; test/test_fehlersuche.py vergleicht die Zahlen mit dem Programm.
ANSCHLUESSE = (
    ("handy", "herein", f"TCP {handyweb.PORTS[0]}–{handyweb.PORTS[-1]}", "Handy → Rechner, nur solange der QR-Code zu sehen ist. Aus dem Internet nie nötig"),
    ("handy", "beide", "UDP 1716, TCP 1716–1764", "KDE Connect (Android, weitere Rechner), nur im Heimnetz"),
    ("handy", "herein", f"TCP und UDP {handybild.PORT}–{handybild.PORT + 2}, UDP 5353", "Bildschirm vom iPhone (AirPlay), nur solange „Handy“ darauf wartet, nur im Heimnetz"),
    ("handy", "keine", "keine", "Bildschirm und Webcam von Android laufen über das USB-Kabel"),
    ("internet", AUSGANG, "TCP 443, TCP 80", "Webseiten, Updates, Wetter, Kalender, Programme laden"),
    ("internet", AUSGANG, "UDP und TCP 53", "Namen auflösen (DNS), meist nur bis zum Router"),
    ("internet", AUSGANG, "UDP 123", "Uhr stellen (NTP)"),
    ("internet", AUSGANG, "TCP 8123", "Widget „Mein Zuhause“ zu Home Assistant im Heimnetz, oder der Anschluss aus dessen Adresse"),
    ("internet", AUSGANG, "TCP 21115–21117, UDP 21116", "Fernhilfe (RustDesk) zu dessen Vermittlung, nur solange der Zugriff erlaubt ist. Am Router ist nichts freizugeben"),
    ("internet", "herein", "UDP 21119", "Fernhilfe (RustDesk): antwortet im Heimnetz auf die Suche nach Geräten, nur solange der Zugriff erlaubt ist"),
    ("server", AUSGANG, "TCP 22", "SSH, oder der Anschluss, der beim Server eingetragen ist"),
    ("laufwerk", AUSGANG, "TCP 445", "Windows-Freigaben und NAS (SMB)"),
    ("laufwerk", AUSGANG, "TCP 22, 2049, 21, 443", "SFTP, NFS, FTP, WebDAV"),
    ("drucker", AUSGANG, "TCP 631, 9100, 515", "Drucker im Netz (IPP, JetDirect, LPD), je nach Modell"),
    ("drucker", "beide", "UDP 5353", "Drucker finden (mDNS), nur im selben Netz"),
    ("backup", AUSGANG, "TCP 22 oder 443", "nur bei einem Backup auf einem Server oder im Internet; mit USB-Platte nichts"),
    ("ki", AUSGANG, "TCP 443", "der gewählte KI-Dienst"),
    ("diktat", AUSGANG, "TCP 443", "nur einmal, um die Spracherkennung zu laden"),
    ("windows", AUSGANG, "TCP 443, TCP 80", "nur, um Wine zu holen; einzelne Programme und Spiele brauchen eigene Anschlüsse"),
    ("bluetooth", "keine", "keine", "Bluetooth benutzt kein Netzwerk, auch nicht für die Meldungen vom iPhone"),
    ("ton", "keine", "keine", ""),
    ("aufnahme", "keine", "keine", "außer bei einer Kamera im WLAN: der Anschluss aus deren Adresse"),
    ("rastona", "keine", "keine", ""),
)

# Kennung, Name, Frage, Zeichen, Varianten, Eingabefeld, Prüfung, „Das kann nur ein Mensch sehen“
THEMEN = (
    ("handy", "Handy", "Fotos, Meldungen oder Kabel gehen nicht", "handy", handyhilfe.VARIANTEN, "", None, ()),
    ("internet", "Internet", "Webseiten öffnen sich nicht", "welt", (), "", suche_internet, ("Geht das Internet auf anderen Geräten? Dann liegt es am Rechner, sonst am Router oder Anbieter.",)),
    ("ton", "Ton und Mikrofon", "Ich höre nichts oder niemand hört mich", "ton", (("ton", "Ich höre nichts"), ("mikrofon", "Niemand hört mich")), "", suche_ton,
     ("Sind Lautsprecher oder Kopfhörer eingeschaltet und eingesteckt?", "Ist das Programm selbst leise gestellt? In Videos gibt es dafür einen eigenen Regler.")),
    ("bluetooth", "Bluetooth", "Kopfhörer, Maus oder Tastatur verbinden sich nicht", "bluetooth", (), "", lambda *_: regeln_bluetooth(handyhilfe.bluez(), handyhilfe.gesperrter_funk()), ("Ist das Gerät geladen und eingeschaltet?",)),
    ("drucker", "Drucker", "Es kommt kein Papier heraus", "drucker", (), "", suche_drucker, ("Ist der Drucker an, und zeigt er einen Fehler?", "Sind Papier und Tinte drin?", "Ist er im selben WLAN wie der Rechner?")),
    ("laufwerk", "Netzlaufwerke", "Der Ordner vom anderen Rechner oder NAS öffnet sich nicht", "ordner", (), "Name oder Adresse, zum Beispiel nas.local", suche_laufwerk, ()),
    ("diktat", "Diktieren", "Win + H schreibt nichts", "mikrofon", (), "", suche_diktat, ("Sprich nah am Mikrofon und erst, wenn das Zeichen zu sehen ist.",)),
    ("aufnahme", "Bildschirm aufnehmen", "Das Video fehlt oder ist stumm", "film", (), "", suche_aufnahme, ()),
    ("windows", "Windows-Programme", "Eine .exe startet nicht", "fenster", (), "", suche_windows, ("Manche Programme laufen gar nicht außerhalb von Windows, zum Beispiel viele Spiele mit Schutz gegen Schummeln.",)),
    ("server", "Server", "Die Verbindung im Terminal klappt nicht", "terminal", (), "Adresse, zum Beispiel name@rechner", suche_server, ("Stimmen Name und Passwort? Beim Tippen ist das Passwort nicht zu sehen.",)),
    ("backup", "Backup", "Es wurde nicht gesichert", "schild", (), "", suche_backup, ()),
    ("ki", "KI-Helfer", "Der Helfer startet nicht", "ki", (), "", suche_ki, ("Bist du beim Anbieter angemeldet, und ist dein Guthaben noch nicht aufgebraucht?",)),
    ("rastona", "Rastona selbst", "Etwas fehlt oder sieht komisch aus", "zahnrad", (), "", suche_rastona, ()),
)


def thema(k):
    return next((t for t in THEMEN if t[0] == k), None)


def pruefe(k, variante="", eingabe=""):
    """Alle Ergebnisse zu einem Thema: erst die Ursachen, dann Hinweise, zuletzt, was in Ordnung ist."""
    t = thema(k)
    if k == "handy":
        aus = handyhilfe.pruefe(variante or "teilen")
    else:
        aus = t[6](variante or (t[4][0][0] if t[4] else ""), eingabe)
    return sorted(aus, key=lambda e: (SCHLECHT, ACHTUNG, INFO, GUT).index(e["stand"]))


def urteil(ergebnisse):
    arg = [e["stand"] for e in ergebnisse]
    if SCHLECHT in arg:
        return "Daran liegt es wahrscheinlich"
    return "Das könnte der Grund sein" if ACHTUNG in arg else "Rastona hat keinen Fehler gefunden"


def angaben(k, variante="", eingabe=""):
    """Für Experten: [(Bezeichnung, Wert)]"""
    if k == "handy":
        return handyhilfe.angaben(variante or "teilen", eingabe)
    aus = [({"herein": "Herein", "beide": "Beide Richtungen", AUSGANG: "Nur hinaus", "keine": "Netz"}[r], (f"{a}: {t}" if t else a) if r != "keine" else "keine Freigabe nötig" + (f"; {t}" if t else "")) for f, r, a, t in ANSCHLUESSE if f == k]
    if k in ("internet", "server", "laufwerk", "drucker"):
        aus += [("Rechner", f"{n['ip']}, Netz {n['netz']}, {n['name']}") for n in netzlage.netze()] + [("Router", netzlage.standardweg()[1] or "keiner")]
    if any(r == AUSGANG for f, r, *_ in ANSCHLUESSE if f == k):
        aus.append(("Router", "Verbindungen nach draußen lässt er üblicherweise ohne Regel zu. Eine Portweiterleitung braucht keine davon"))
    return aus


def als_text(paare):
    return "\n".join(f"{a}: {b}" for a, b in paare)


def liste_anschluesse():
    return [{"name": (thema(f) or ("", f))[1], "richtung": {"herein": "herein", "beide": "beide Richtungen", AUSGANG: "hinaus", "keine": ""}[r], "was": a, "text": t} for f, r, a, t in ANSCHLUESSE if r != "keine"]


# ------------------------------------------------------------ Terminal
ZEICHEN = {GUT: "✓", ACHTUNG: "!", SCHLECHT: "✗", INFO: "·"}


def zeige(k, variante="", eingabe=""):
    e = pruefe(k, variante, eingabe)
    print(f"{thema(k)[1]}: {urteil(e)}")
    for x in e:
        print(f"  {ZEICHEN[x['stand']]} {x['name']}" + (("" if x["name"].endswith("?") else ".") + f" {x['text']}" if x["text"] else ""))
        for s in x["schritte"]:
            print(f"      - {s}")
        if x["befehl"]:
            print(f"      Befehl: {x['befehl']}")
        if x["tun"]:
            print(f"      {x['tun']['name']}: rastona {' '.join(x['tun']['was'])}")
    print("  Angaben für Experten:")
    for a, b in angaben(k, variante, eingabe):
        print(f"      {a}: {b}")
    return 1 if any(x["stand"] == SCHLECHT for x in e) else 0


def hilfe():
    print("rastona fehlersuche                      öffnet das Fenster\nrastona fehlersuche THEMA [VARIANTE]     öffnet es beim Thema\nrastona fehlersuche THEMA … --text       prüft im Terminal; --adresse ADRESSE prüft einen bestimmten Rechner\n"
          "rastona fehlersuche ports                welche Anschlüsse Rastona im Netz braucht\n\nThemen:")
    for t in THEMEN:
        print(f"  {t[0]:10} {t[1]}: {t[2]}" + (f" ({', '.join(v for v, _ in t[4])})" if t[4] else ""))
    return 0


def main(a):
    a, text, adresse = list(a), "--text" in a, ""
    if text:
        a.remove("--text")
    if "--adresse" in a:
        i = a.index("--adresse")
        adresse = a[i + 1] if i + 1 < len(a) else ""
        del a[i:i + 2]
        text = True
    if a[:1] == ["ports"]:
        for z in liste_anschluesse():
            print(f"{z['name']:18} {z['richtung']:17} {z['was']:26} {z['text']}")
        print("\nHerein hört nur „Handy“ zu. Aus dem Internet braucht Rastona nirgends eine Freigabe.")
        return 0
    if a[:1] in (["hilfe"], ["--hilfe"], ["--help"]) or text and not a:
        return hilfe()
    t = thema(a[0]) if a else None
    if a and (not t or len(a) > 2 or len(a) == 2 and a[1] not in [v for v, _ in t[4]]):
        print("Das kennt die Fehlersuche nicht. Alle Themen zeigt: rastona fehlersuche hilfe", file=sys.stderr)
        return 1
    if text or not os.environ.get("DISPLAY"):
        return zeige(a[0], a[1] if len(a) > 1 else "", adresse) if a else hilfe()
    from . import eigenfenster
    from .fehlerfenster import helfer_klasse
    return eigenfenster.zeige("rastona-fehlersuche", "fehlersuche/Fehlersuche.qml", lambda: helfer_klasse()(*a))
