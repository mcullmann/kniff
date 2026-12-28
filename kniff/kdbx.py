"""Liest eine KeePassXC-Datenbank für das Widget „Passwörter“. Läuft als eigener Vorgang, solange sie aufgeschlossen ist.

Aufträge und Antworten sind je eine Zeile JSON auf stdin und stdout. Entschlüsselt wird allein mit keepassxc-cli, nur lesend. Das Masterpasswort steht
nie in einer Befehlszeile, Datei oder Meldung. Sperren heißt: Dieser Vorgang endet, und mit ihm alles, was er weiß. Nur Standardbibliothek.
"""
import base64
import ctypes
import hmac
import json
import os
import re
import resource
import shutil
import signal
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlsplit

FLATPAK = "org.keepassxc.KeePassXC"
FELDER = {"T": "Title", "U": "UserName", "P": "Password", "A": "URL"}
VERWEIS = re.compile(r"\{REF:([TUPA])@I:([0-9A-F]{32})\}", re.IGNORECASE)
STEAM = "23456789BCDFGHJKMNPQRTVWXY"


class Fehler(Exception):
    """Der Text sagt der Person, was los ist."""


class Falsch(Fehler):
    """Passwort, Schlüsseldatei und Stick gehören nicht zusammen zu dieser Datei. Was davon nicht passt, verrät KeePassXC nicht."""


def flatpak_da():
    return any(os.path.isdir(os.path.join(o, "app", FLATPAK)) for o in ("/var/lib/flatpak", os.path.expanduser("~/.local/share/flatpak")))


def werkzeug():
    """Der Aufruf von keepassxc-cli aus dem Paket, aus Snap oder Flatpak; leer, wenn KeePassXC fehlt."""
    for n in ("keepassxc-cli", "keepassxc.cli"):
        if shutil.which(n):
            return [n]
    return ["flatpak", "run", "--command=keepassxc-cli", FLATPAK] if shutil.which("flatpak") and flatpak_da() else []


def verschliesse():
    """Kein Speicherabzug nach einem Absturz, und andere Programme desselben Kontos dürfen nicht im Speicher lesen."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        c = ctypes.CDLL(None)
        c.prctl(4, 0, 0, 0, 0)                      # PR_SET_DUMPABLE
        c.prctl(1, signal.SIGKILL, 0, 0, 0)         # PR_SET_PDEATHSIG: endet mit der Oberfläche, auch nach deren Absturz
    except (OSError, AttributeError):
        pass


def deute(meldung):
    """Aus der englischen Meldung von keepassxc-cli wird ein Satz. Der Wortlaut selbst geht nicht weiter."""
    m = meldung.casefold()
    if "yubikey" in m or "hardware key" in m or "challenge" in m:
        return "Der Sicherheitsstick antwortet nicht. Steckt er, und hast du ihn berührt?"
    if "key file" in m:
        return "Die Schlüsseldatei lässt sich nicht lesen."
    if "not a keepass" in m or "signature" in m or "unsupported" in m or "corrupt" in m or "read database file" in m:
        return "Das ist keine Datei von KeePassXC, oder sie ist beschädigt."
    if "bwrap" in m or "not installed" in m:
        return "KeePassXC ist als Flatpak eingerichtet und startet nicht."
    return "KeePassXC konnte die Datei nicht öffnen."


def hole_xml(a):
    datei, passwort = a["datei"], a.get("passwort", "")
    if not os.path.isfile(datei):
        raise Fehler("Die Passwortdatei ist nicht mehr da, wo sie war.")
    befehl = werkzeug()
    if not befehl:
        raise Fehler("KeePassXC fehlt auf diesem Rechner.")
    befehl += ["export", "-f", "xml"]
    if a.get("schluessel"):
        befehl += ["-k", a["schluessel"]]
    if a.get("stick"):
        befehl += ["-y", a["stick"]]
    if not passwort:
        befehl.append("--no-password")
    umgebung = {**os.environ, "LC_ALL": "C.UTF-8", "LANGUAGE": "en", "QT_QPA_PLATFORM": "offscreen"}
    try:
        p = subprocess.run([*befehl, os.path.abspath(datei)], input=(passwort + "\n").encode(), capture_output=True, timeout=120, env=umgebung, check=False)
    except subprocess.TimeoutExpired:
        raise Fehler("Das Aufschließen hat zu lange gedauert.") from None
    except (OSError, ValueError):
        raise Fehler("KeePassXC lässt sich nicht starten.") from None
    if p.returncode:
        meldung = p.stderr.decode("utf-8", "replace")
        if any(t in meldung.casefold() for t in ("invalid credentials", "wrong key", "hmac mismatch")):
            raise Falsch("Das Passwort passt nicht.")
        raise Fehler(deute(meldung))
    return p.stdout


def eintraege(roh):
    """Alle Einträge ohne Papierkorb, frühere Fassungen, Notizen und Anhänge. Auch Gruppen, die KeePassXC nicht durchsuchen soll, bleiben weg."""
    try:
        wurzel = ET.fromstring(roh)
    except ET.ParseError:
        raise Fehler("KeePassXC hat etwas Unlesbares geliefert.") from None
    korb = wurzel.findtext("Meta/RecycleBinUUID") if wurzel.findtext("Meta/RecycleBinEnabled") == "True" else None
    alle, sichtbar = {}, []

    def gruppe(g, weg, suchen):
        suchen = {"true": True, "false": False}.get((g.findtext("EnableSearching") or "").casefold(), suchen)
        im_korb = bool(korb) and g.findtext("UUID") == korb
        for e in g.findall("Entry"):
            felder = {s.findtext("Key") or "": s.findtext("Value") or "" for s in e.findall("String")}
            nr = base64.b64decode(e.findtext("UUID") or "").hex()
            alle[nr] = {"gruppe": " / ".join(weg), **{k: felder.get(k, "") for k in (*FELDER.values(), "otp", "TOTP Seed", "TOTP Settings")}}
            if suchen and not im_korb:
                sichtbar.append(nr)
        for u in g.findall("Group"):
            gruppe(u, [*weg, u.findtext("Name") or ""], suchen and not im_korb)
    for g in wurzel.findall("Root/Group"):
        gruppe(g, [], True)
    return alle, sichtbar


def wert(alle, nr, feld, tiefe=5):
    """Ein Feld, Verweise auf andere Einträge aufgelöst."""
    text = alle.get(nr, {}).get(feld, "")
    if not tiefe:
        return text
    return VERWEIS.sub(lambda m: wert(alle, m[2].lower(), FELDER[m[1].upper()], tiefe - 1), text)


def einmalcode(e, jetzt=None):
    """Der sechsstellige Code zum Anmelden (RFC 6238) und wie viele Sekunden er noch gilt."""
    jetzt = time.time() if jetzt is None else jetzt
    if e["otp"].startswith("otpauth://"):
        q = {k: v[0] for k, v in parse_qs(urlsplit(e["otp"]).query).items()}
        geheim, takt, stellen = q.get("secret", ""), q.get("period", "30"), q.get("digits", "6")
        art, steam = q.get("algorithm", "SHA1"), q.get("encoder") == "steam"
    else:
        takt, _, stellen = (e["TOTP Settings"] or "30;6").partition(";")
        geheim, art, steam = e["TOTP Seed"], "SHA1", stellen == "S"
        stellen = "5" if steam else stellen
    try:
        takt, stellen, art = int(takt), int(stellen), art.casefold().replace("-", "")
        geheim = re.sub(r"[\s=-]", "", geheim).upper()
        schluessel = base64.b32decode(geheim + "=" * (-len(geheim) % 8))
        if not schluessel or not 1 <= takt <= 86400 or not 4 <= stellen <= 10 or art not in ("sha1", "sha256", "sha512"):
            raise ValueError
    except ValueError:
        raise Fehler("Den Code kann nur KeePassXC selbst zeigen.") from None
    summe = hmac.digest(schluessel, struct.pack(">Q", int(jetzt) // takt), art)
    ab = summe[-1] & 15
    zahl = struct.unpack(">I", summe[ab:ab + 4])[0] & 0x7FFFFFFF
    if steam:
        code = ""
        for _ in range(5):
            zahl, r = divmod(zahl, len(STEAM))
            code += STEAM[r]
    else:
        code = str(zahl % 10 ** stellen).zfill(stellen)
    return code, takt - int(jetzt) % takt


def seite(adresse):
    """Nur Webadressen lassen sich öffnen; ohne Vorsatz gilt https."""
    a = adresse.strip()
    if a and "://" not in a and re.fullmatch(r"[\w.-]+\.\w{2,}(:\d+)?(/\S*)?", a):
        a = "https://" + a
    return a if a.startswith(("https://", "http://")) else ""


class Zu(Fehler):
    """Danach endet der Vorgang; es gibt nichts mehr, was gelten dürfte."""


class Brett:
    """Der Inhalt einer aufgeschlossenen Datenbank."""

    def __init__(self, auftrag):
        self.auftrag = auftrag
        self.benutzt = []
        self.lies()

    def stand(self):
        try:
            s = os.stat(self.auftrag["datei"])
            return s.st_mtime_ns, s.st_size, s.st_ino
        except OSError:
            return None

    def lies(self):
        self.gelesen = self.stand()
        self.alle, self.sichtbar = eintraege(self.entschluessle())
        self.sichtbar.sort(key=lambda nr: wert(self.alle, nr, "Title").casefold())

    def entschluessle(self):
        """Versucht der Reihe nach, was zum Passwort dazugehören könnte. Was passt, gilt danach für jedes neue Lesen."""
        versuche = self.auftrag.get("versuche") or [{}]
        fehler = None
        for v in versuche:
            try:
                xml = hole_xml({**self.auftrag, **v})
            except Fehler as f:
                fehler = fehler or f         # der erste Versuch ist der gewollte, also zählt seine Meldung
                continue
            self.auftrag = {**self.auftrag, **v, "versuche": [v]}
            return xml
        raise fehler

    def nachsehen(self):
        """Hat jemand die Datei geändert, etwa KeePassXC oder die Cloud? Mit Sicherheitsstick nicht: Der müsste jedes Mal berührt werden."""
        neu = self.stand()
        if neu and neu != self.gelesen and not self.auftrag.get("stick"):
            try:
                self.lies()
            except Falsch:
                raise Zu("Diese Datei hat jetzt ein anderes Passwort. Bitte schließe sie neu auf.") from None
            except Fehler:          # gerade halb geschrieben: Das Alte gilt weiter, bis sich die Datei wieder ändert
                self.gelesen = neu

    def suche(self, text, hoechstens):
        self.nachsehen()
        worte = text.casefold().split()
        treffer = []
        for nr in self.sichtbar:
            titel, nutzer, url, gruppe = (*(wert(self.alle, nr, f) for f in ("Title", "UserName", "URL")), self.alle[nr]["gruppe"])
            heu = "\n".join((titel, nutzer, url, gruppe)).casefold()
            if all(w in heu for w in worte):
                rang = (0 if not worte or titel.casefold().startswith(worte[0]) else 1 if worte[0] in titel.casefold() else 2, self.benutzt.index(nr) if nr in self.benutzt else 999)
                e = self.alle[nr]
                treffer.append((rang if worte else rang[::-1], {"nr": nr, "titel": titel, "nutzer": nutzer, "gruppe": gruppe, "seite": bool(seite(url)), "passwort": bool(e["Password"]), "code": bool(e["otp"] or e["TOTP Seed"])}))
        treffer.sort(key=lambda t: t[0])
        return {"liste": [t[1] for t in treffer[:hoechstens]], "zahl": len(treffer), "alle": len(self.sichtbar)}

    def gib(self, nr, was):
        self.nachsehen()
        if nr not in self.sichtbar:
            raise Fehler("Diesen Eintrag gibt es nicht mehr.")
        rest = 0
        if was == "code":
            text, rest = einmalcode(self.alle[nr])
        else:
            text = wert(self.alle, nr, {"nutzer": "UserName", "passwort": "Password", "seite": "URL"}[was])
        if was == "seite":
            text = seite(text)
        if not text:
            raise Fehler("Hier ist nichts eingetragen.")
        if "{REF:" in text.upper():
            raise Fehler("Das kann nur KeePassXC selbst lesen.")
        self.benutzt = [nr, *(n for n in self.benutzt if n != nr)][:50]
        return {"text": text, "rest": rest}


def main():
    verschliesse()
    brett = None
    for zeile in sys.stdin:
        a = {}
        try:
            a = json.loads(zeile)
            if a["was"] == "auf":
                brett = Brett(a)
                antwort = {"offen": True, "stick": brett.auftrag.get("stick", "")}
            elif a["was"] == "suche":
                antwort = brett.suche(a["text"], a["zahl"])
            else:
                antwort = brett.gib(a["nr"], a["feld"])
        except Fehler as f:
            antwort = {"fehler": str(f), "falsch": isinstance(f, Falsch)}
            brett = None if isinstance(f, Zu) else brett
        except Exception as f:      # noqa: BLE001  Nur die Art des Fehlers: Der Text könnte Inhalt der Datenbank enthalten
            antwort = {"fehler": "Das hat nicht geklappt. (" + type(f).__name__ + ")"}
        print(json.dumps(antwort | {"was": a.get("was", ""), "nr": a.get("nr", ""), "feld": a.get("feld", "")}), flush=True)
        if brett is None:
            return


if __name__ == "__main__":
    main()
