"""Verschlüsselte Laufwerke: welche es gibt, ob das System selbst verschlüsselt ist, öffnen und schließen.

Gelesen wird mit lsblk, geöffnet und geschlossen über udisks2 (beides ohne Verwaltungsrechte). Was Verwaltungsrechte braucht,
erledigt paket/laufwerk-schloss über pkexec.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

import rastona  # noqa: E402

FELDER = "NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,MODEL,VENDOR,SERIAL,TRAN,RM,HOTPLUG,RO,MOUNTPOINTS,FSVER,UUID,PTUUID,PARTUUID"
UD, UDPFAD = "org.freedesktop.UDisks2", "/org/freedesktop/UDisks2"
WECHSELORTE = ("/media/", "/run/media/", "/mnt/")
SCHLOESSER = {"crypto_LUKS": "LUKS", "BitLocker": "BitLocker"}


class Fehler(Exception):
    """Der Text ist für den Menschen vor dem Bildschirm."""


class Falsch(Fehler):
    pass


def helfer():
    return next((str(p) for p in (Path("/usr/share/rastona/laufwerk-schloss"), Path(__file__).parent.parent / "paket/laufwerk-schloss") if p.exists()), "")


def geht():
    pfad = os.environ.get("PATH", "") + ":/usr/sbin:/sbin"
    return bool(shutil.which("cryptsetup", path=pfad) and shutil.which("lsblk", path=pfad) and shutil.which("pkexec") and helfer())


# ---------------------------------------------------------------- Lesen
def lsblk(*a):
    try:
        r = subprocess.run(["lsblk", "-J", "-b", "-o", FELDER, *a], capture_output=True, text=True, timeout=15, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return json.loads(r.stdout or "{}").get("blockdevices", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def alle(k):
    yield k
    for u in k.get("children") or ():
        yield from alle(u)


def kennung(k):
    """Woran sich ein Laufwerk nach einem Wechsel verrät, auch ohne Seriennummer: Der Kern zählt jedes eingelegte Medium (diskseq),
    dazu kommt, was darauf liegt. Dieselbe Funktion steht in paket/laufwerk-schloss."""
    try:
        with open(f"/sys/class/block/{k['name']}/diskseq", encoding="ascii") as f:
            nr = f.read().strip()
    except OSError:         # Linux vor 5.15
        nr = ""
    inhalt = [[t["name"], t["type"], int(t["size"] or 0), t.get("fstype") or "", t.get("uuid") or "", t.get("ptuuid") or "", t.get("partuuid") or ""] for t in alle(k) if t["type"] in ("disk", "loop", "part")]
    return json.dumps([nr, sorted(inhalt)])


def ja(v):
    return v in (True, "1", 1)


def benannt(k):
    """Ein Name, unter dem man das Laufwerk wiedererkennt."""
    marke = " ".join(dict.fromkeys(" ".join(filter(None, (k.get("vendor"), k.get("model")))).replace("_", " ").split()))
    return marke or {"usb": "USB-Laufwerk", "mmc": "Speicherkarte"}.get(k.get("tran"), "Laufwerk")


def deute(geraete):
    """Aus der Ausgabe von lsblk: alle Laufwerke, auf die sich etwas Eigenes legen lässt, und ob sie verschlüsselt sind."""
    aus = []
    for k in geraete:
        if k["type"] != "disk" or not int(k["size"] or 0) or re.match(r"zram|ram|fd|sr|nbd", k["name"]):
            continue
        teile = list(alle(k))
        orte = [m for t in teile for m in t.get("mountpoints") or () if m]
        system = any(not (m + "/").startswith(WECHSELORTE) for m in orte)
        verbund = any(t["type"] not in ("disk", "part", "crypt") or (t["fstype"] or "") in ("LVM2_member", "linux_raid_member", "zfs_member") for t in teile)
        wechsel = ja(k.get("rm")) or ja(k.get("hotplug")) or k.get("tran") in ("usb", "mmc")
        schloesser = []
        for t in teile:
            if (t["fstype"] or "") in SCHLOESSER:
                offen = next((u for u in t.get("children") or () if u["type"] == "crypt"), None)
                innen = list(alle(offen)) if offen else []
                ort = next((m for u in innen for m in u.get("mountpoints") or () if m), "")
                schloesser.append({"teil": t["path"], "version": t.get("fsver") or "", "art": SCHLOESSER[t["fstype"]], "offen": bool(offen), "ort": ort, "name": t.get("label") or (offen or {}).get("label") or "",
                                   "system": bool(offen) and any(not (m + "/").startswith(WECHSELORTE) for u in innen for m in u.get("mountpoints") or () if m)})
        inhalt = [{"name": t.get("label") or t["name"], "art": t["fstype"], "ort": next((m for m in t.get("mountpoints") or () if m), "")} for t in teile
                  if t["fstype"] and t["fstype"] not in SCHLOESSER and t["type"] != "crypt"]
        aus.append({"geraet": k["path"], "name": benannt(k), "groesse": int(k["size"]), "seriennummer": k.get("serial") or "", "kennung": kennung(k), "usb": k.get("tran") == "usb", "wechsel": wechsel, "system": system, "verbund": verbund,
                    "nurlesen": ja(k.get("ro")), "schloesser": schloesser, "inhalt": inhalt, "waehlbar": not system and not verbund and not ja(k.get("ro"))})
    return aus


def liste():
    return deute(lsblk())


def schicht(quelle):
    """(verschlüsselt?, Gerät mit LUKS) für ein Gerät und alles, worauf es liegt. None, wenn es sich nicht sagen lässt."""
    if not quelle.startswith("/dev/"):
        return None, ""
    k = lsblk("-s", quelle)
    if not k:
        return None, ""
    teile = [t for x in k for t in alle(x)]
    return any(t["type"] == "crypt" for t in teile), next((t["path"] for t in teile if t["fstype"] == "crypto_LUKS"), "")


def quelle_von(ort):
    try:
        z = subprocess.run(["findmnt", "-n", "-o", "SOURCE,FSTYPE", "-T", ort], capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return "", ""
    return (z[0].split("[")[0], z[1]) if len(z) == 2 else ("", "")


def rechner():
    """Sind System, eigene Dateien und Auslagerung verschlüsselt? stand: ja, teils, nein, unklar."""
    aus, geraet = [], ""
    for name, ort in (("System", "/"), ("Deine Dateien", str(Path.home()))):
        quelle, art = quelle_von(ort)
        v, g = (True, "") if art == "ecryptfs" else schicht(quelle)
        geraet = geraet or g
        aus.append({"name": name, "an": v})
    try:
        for z in Path("/proc/swaps").read_text().splitlines()[1:]:
            pfad, art = z.split()[:2]
            if "zram" in pfad:
                continue        # liegt nur im Arbeitsspeicher
            v, _ = schicht(pfad if art == "partition" else quelle_von(pfad)[0])
            aus.append({"name": "Auslagerung", "an": v})
            break
    except OSError:
        pass
    werte = [t["an"] for t in aus]
    stand = "unklar" if None in werte[:2] else "ja" if all(werte) else "teils" if any(werte) else "nein"
    version = next((t.get("fsver") or "" for k in lsblk(geraet) for t in alle(k) if t["path"] == geraet), "") if geraet else ""
    return {"stand": stand, "teile": aus, "geraet": geraet, "version": version}


# ---------------------------------------------------------------- Öffnen und schließen über udisks2
def klartext(e):
    t = e.message or ""
    if "NotAuthorized" in t or "Dismissed" in t:
        return Fehler("Das ist nicht erlaubt worden.")
    if re.search(r"passphrase|incorrect|No key available|Operation not permitted|wrong", t, re.I):
        return Falsch("Das passt nicht. Achte auf große und kleine Buchstaben.")
    if "DeviceBusy" in t or "busy" in t:
        return Fehler("Auf dem Laufwerk ist noch etwas offen. Speichere und schließe dort alles.")
    if "ServiceUnknown" in t or "NameHasNoOwner" in t:
        return Fehler("Dafür fehlt der Baustein „udisks2“.")
    return Fehler(re.sub(r"^GDBus\.Error:[\w.]+: ", "", t))


def ruf(pfad, schnitt, was, art=None, werte=None, frist=120000):
    try:
        return Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(UD, pfad, schnitt if "." in schnitt else f"{UD}.{schnitt}", was, GLib.Variant(art, werte) if art else None, None,
                                                              Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, frist).unpack()
    except GLib.Error as e:
        raise klartext(e) from None


def eigenschaft(pfad, schnitt, was):
    return ruf(pfad, "org.freedesktop.DBus.Properties", "Get", "(ss)", (f"{UD}.{schnitt}", was))[0]


def objekt(geraet):
    pfade = ruf(UDPFAD + "/Manager", "Manager", "ResolveDevice", "(a{sv}a{sv})", ({"path": GLib.Variant("s", geraet)}, {}))[0]
    if not pfade:
        raise Fehler("Das Laufwerk ist nicht mehr angesteckt.")
    return pfade[0]


def oeffne(teil, passwort):
    """Schließt ein verschlüsseltes Laufwerk auf und hängt es ein. Gibt den Ordner zurück."""
    o = objekt(teil)
    innen = eigenschaft(o, "Encrypted", "CleartextDevice")
    if innen == "/":
        innen = ruf(o, "Encrypted", "Unlock", "(sa{sv})", (passwort, {}))[0]
    if orte := eigenschaft(innen, "Filesystem", "MountPoints"):
        return bytes(orte[0]).rstrip(b"\0").decode("utf-8", "replace")
    return ruf(innen, "Filesystem", "Mount", "(a{sv})", ({},))[0]


def schliesse(teil, abziehen=True):
    """Hängt aus und schließt ab. abziehen: danach darf das Laufwerk weg; gibt zurück, ob es ausgeschaltet ist."""
    o = objekt(teil)
    innen = eigenschaft(o, "Encrypted", "CleartextDevice")
    if innen != "/":
        for _ in eigenschaft(innen, "Filesystem", "MountPoints"):
            ruf(innen, "Filesystem", "Unmount", "(a{sv})", ({},))
        ruf(o, "Encrypted", "Lock", "(a{sv})", ({},))
    if not abziehen:
        return False
    try:
        platte = eigenschaft(o, "Block", "Drive")
        if platte != "/" and eigenschaft(platte, "Drive", "CanPowerOff"):
            ruf(platte, "Drive", "PowerOff", "(a{sv})", ({},))
            return True
    except Fehler:
        pass        # abgeschlossen ist es trotzdem
    return False


# ---------------------------------------------------------------- Mit Verwaltungsrechten
class Auftrag:
    """Ein Aufruf des Helfers. melde bekommt jede Zeile mit dem Fortschritt."""

    def __init__(self, was, geraet, melde=lambda z: None, **werte):
        self.auftrag, self.melde, self.p, self.geloescht = {"was": was, "geraet": geraet, **werte}, melde, None, False

    def lauf(self):
        self.p = subprocess.Popen([*self.vorweg(), helfer()], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.p.stdin.write(json.dumps(self.auftrag).encode() + b"\n")
            self.p.stdin.flush()
        except BrokenPipeError:
            pass
        letzte = {}
        for z in self.p.stdout:
            try:
                letzte = json.loads(z)
            except ValueError:
                continue
            self.geloescht = self.geloescht or bool(letzte.get("geloescht"))
            if "schritt" in letzte:
                self.melde({**letzte, "schritt": rastona.meldung(letzte["schritt"])})
        self.halt()
        code = self.p.wait()
        if "ok" in letzte:
            return letzte["ok"]
        if letzte.get("fehler"):
            raise (Falsch if "Passwort passt nicht" in letzte["fehler"] else Fehler)(rastona.meldung(letzte["fehler"]))
        raise Fehler("Ohne das Passwort für den Rechner geht das nicht. Es ist nichts verändert." if code in (126, 127) and not self.geloescht else "Das hat nicht geklappt.")

    @staticmethod
    def vorweg():
        return [] if os.geteuid() == 0 else ["pkexec"]

    def halt(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
