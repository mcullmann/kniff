"""Windows-Laufwerke finden, nur lesend öffnen und mit BitLocker verschlüsselte aufschließen. Die Arbeit macht der Systemdienst UDisks.

Alle Aufrufe warten auf Antwort und gehören deshalb in einen Hintergrundfaden. Der Schlüssel für BitLocker geht nur an UDisks und wird nirgends abgelegt.
"""
import re
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

DIENST, WURZEL = "org.freedesktop.UDisks2", "/org/freedesktop/UDisks2"
BLOCK, DATEISYSTEM, SCHLOSS, TEIL, LAUFWERK = (f"{DIENST}.{x}" for x in ("Block", "Filesystem", "Encrypted", "Partition", "Drive"))
NEBENSACHE = re.compile(r"system[- ]reserviert|system reserved|recovery|wiederherstellung|winre.*|.*recovery image.*|restore|windows re tools", re.I)
WIEDERHERSTELLUNG = "de94bba4-06d1-4d40-a16a-bfd50179d6ac"
KEINS = "/"


class Fehler(Exception):
    """Mit einem Satz für die Oberfläche; art: abgebrochen, schluessel, dienst, sonst"""

    def __init__(self, text, art="sonst"):
        super().__init__(text)
        self.art = art


def rufe(pfad, schnittstelle, was, werte=None, antwort=None, frist=300000):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        return bus.call_sync(DIENST, pfad, schnittstelle, was, werte, GLib.VariantType(antwort) if antwort else None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, frist, None)
    except GLib.Error as f:
        raise uebersetze(f) from None


def uebersetze(f):
    name = Gio.DBusError.get_remote_error(f) or ""
    text = re.sub(r"^GDBus\.Error:[\w.]+: ", "", f.message)
    if name.endswith((".NotAuthorizedDismissed", ".Cancelled")):
        return Fehler("Ohne Passwort darf Rastona die Platte nicht öffnen.", "abgebrochen")
    if ".NotAuthorized" in name:
        return Fehler("Du darfst diese Platte nicht öffnen. Frag jemanden, der den Rechner verwaltet.", "abgebrochen")
    if name.endswith((".ServiceUnknown", ".NameHasNoOwner")) or not name and "connect" in text.lower():
        return Fehler("Diesem Linux fehlt der Dienst „udisks2“. Damit öffnet es Platten.", "dienst")
    if any(t in text for t in ("Incorrect passphrase", "No key available", "Failed to activate device: Operation not permitted")):
        return Fehler("Dieser Schlüssel passt nicht zu dieser Platte.", "schluessel")
    if "wrong fs type" in text or "unknown filesystem type" in text:
        return Fehler("Linux kann diese Platte nicht lesen. Sie ist beschädigt, oder es fehlt der Baustein „ntfs-3g“.")
    return Fehler(f"Die Platte lässt sich nicht öffnen: {text}")


def wort(v):
    return bytes(v).rstrip(b"\0").decode("utf-8", "surrogateescape")


def objekte():
    return rufe(WURZEL, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, "(a{oa{sa{sv}}})", 20000).unpack()[0]


def liste(alle=None):
    """Alle Laufwerke von Windows: [{id, name, groesse, geraet, zu, ort}]. zu = mit BitLocker verschlossen, ort = schon geöffnet unter"""
    alle = objekte() if alle is None else alle
    aus = []
    for pfad, teile in alle.items():
        b = teile.get(BLOCK)
        if not b or b.get("HintIgnore") or b.get("IdType") not in ("ntfs", "BitLocker"):
            continue
        if NEBENSACHE.fullmatch(b.get("IdLabel", "")) or teile.get(TEIL, {}).get("Type", "").lower() == WIEDERHERSTELLUNG:
            continue
        zu = b["IdType"] == "BitLocker"
        if zu and (SCHLOSS not in teile or teile[SCHLOSS].get("CleartextDevice", KEINS) != KEINS):
            continue            # schon aufgeschlossen: Dann steht der Inhalt als eigenes Laufwerk in der Liste
        if not zu and DATEISYSTEM not in teile:
            continue
        traeger = alle.get(b.get("CryptoBackingDevice", KEINS), {}).get(BLOCK, b)
        l = alle.get(traeger.get("Drive", KEINS), {}).get(LAUFWERK, {})
        orte = teile.get(DATEISYSTEM, {}).get("MountPoints", [])
        aus.append({"id": pfad, "name": b.get("IdLabel") or ("Verschlossene Platte" if zu else "Windows-Platte"), "groesse": b.get("Size", 0), "geraet": wort(traeger.get("Device", b"")),
                    "platte": " ".join(f"{l.get('Vendor', '')} {l.get('Model', '')}".split()), "aussen": bool(l.get("Removable") or l.get("ConnectionBus") == "usb"), "zu": zu, "ort": wort(orte[0]) if orte else ""})
    return sorted(aus, key=lambda p: (-p["groesse"], p["geraet"]))


def oeffne(pfad):
    """Bindet nur lesend ein; gibt (Ort, selbst eingebunden) zurück. Ein schon geöffnetes Laufwerk bleibt, wie es ist."""
    orte = objekte().get(pfad, {}).get(DATEISYSTEM, {}).get("MountPoints", [])
    if orte:
        return wort(orte[0]), False
    return rufe(pfad, DATEISYSTEM, "Mount", GLib.Variant("(a{sv})", ({"options": GLib.Variant("s", "ro")},)), "(s)").unpack()[0], True


def schliesse_auf(pfad, schluessel):
    """Öffnet BitLocker nur lesend; gibt das Laufwerk mit dem Inhalt zurück."""
    innen = rufe(pfad, SCHLOSS, "Unlock", GLib.Variant("(sa{sv})", (schluessel, {"read-only": GLib.Variant("b", True)})), "(o)").unpack()[0]
    ende = time.monotonic() + 15
    while time.monotonic() < ende:      # Bis Linux den Inhalt erkennt, vergeht ein Moment.
        if DATEISYSTEM in objekte().get(innen, {}):
            return innen
        time.sleep(.2)
    schliesse_zu(pfad)
    raise Fehler("Die Platte ist offen, aber Linux erkennt ihren Inhalt nicht.")


def schliesse_zu(pfad):
    rufe(pfad, SCHLOSS, "Lock", GLib.Variant("(a{sv})", ({},)))


def melde_ab(pfad):
    rufe(pfad, DATEISYSTEM, "Unmount", GLib.Variant("(a{sv})", ({},)))


def pruefe_schluessel(text):
    """(Schlüssel, Hinweis). Der Wiederherstellungsschlüssel hat 8 Blöcke zu 6 Ziffern; jeder Block ist durch 11 teilbar, ein Tippfehler fällt so sofort auf."""
    t = text.strip()
    if re.fullmatch(r"[\d\s\-\u2010-\u2015]+", t) and len(ziffern := re.sub(r"\D", "", t)) > 24:
        if len(ziffern) != 48:
            return "", f"Der Schlüssel hat 48 Ziffern, hier stehen {len(ziffern)}."
        bloecke = [ziffern[i:i + 6] for i in range(0, 48, 6)]
        falsch = [n for n, b in enumerate(bloecke, 1) if int(b) % 11 or int(b) >= 720896]
        if falsch:
            return "", f"In Block {' und '.join(map(str, falsch))} steckt ein Tippfehler." if len(falsch) < 3 else "Da stecken mehrere Tippfehler drin. Vergleiche noch einmal jeden Block."
        return "-".join(bloecke), ""
    return t, "" if t else "Bitte den Schlüssel eintippen."


def beobachte(ruf):
    """Ruft ruf(), wenn ein Laufwerk dazukommt oder verschwindet. Braucht eine laufende GLib-Schleife."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    except GLib.Error:
        return None
    for s in ("InterfacesAdded", "InterfacesRemoved"):
        bus.signal_subscribe(DIENST, "org.freedesktop.DBus.ObjectManager", s, WURZEL, None, Gio.DBusSignalFlags.NONE, lambda *_: ruf())
    return bus
