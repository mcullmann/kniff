"""Musik auf dem iPhone vom Rechner aus steuern, über Bluetooth und ohne App.

Apple bietet dafür neben den Mitteilungen den „Apple Media Service“ (AMS). Rastona meldet das, was am iPhone läuft, am Rechner als gewöhnlichen
Spieler an (MPRIS). Dadurch funktionieren die Medientasten, das Musik-Widget und alle Programme, die Spieler steuern, ohne vom iPhone zu wissen.
Der Ton bleibt am iPhone. Beschreibung von Apple: „Apple Media Service Specification“.
"""
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

BEFEHLE = "9b3c81d8-57b1-4a8a-b8df-0e56f7ca51c2"
NEUES = "2f7cabce-808d-411f-9a0c-bb92ba96c102"
GANZES = "c6b2f38c-23ab-46d8-a6ab-a3a870bbd5d7"
SPIELER, TITEL = 0, 2                   # Entity: Player, Track
WIEDERGABE = 1                          # Player: „Zustand,Tempo,Stelle“
WER, ALBUM, NAME, DAUER = 0, 1, 2, 3    # Track
AN, HALT, WECHSEL, VOR, ZURUECK = 0, 1, 2, 3, 4
WUENSCHE = (bytes([TITEL, WER, ALBUM, NAME, DAUER]), bytes([SPIELER, 0, WIEDERGABE]))
RUFNAME, ORT, MPRIS = "org.mpris.MediaPlayer2.rastona_iphone", "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2"
XML = """<node><interface name="org.mpris.MediaPlayer2"><method name="Raise"/><method name="Quit"/>
<property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/><property name="HasTrackList" type="b" access="read"/>
<property name="Identity" type="s" access="read"/><property name="DesktopEntry" type="s" access="read"/>
<property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/></interface>
<interface name="org.mpris.MediaPlayer2.Player"><method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/><method name="Stop"/><method name="Play"/>
<method name="Seek"><arg type="x" direction="in"/></method><method name="SetPosition"><arg type="o" direction="in"/><arg type="x" direction="in"/></method>
<method name="OpenUri"><arg type="s" direction="in"/></method>
<property name="PlaybackStatus" type="s" access="read"/><property name="Rate" type="d" access="read"/><property name="MinimumRate" type="d" access="read"/><property name="MaximumRate" type="d" access="read"/>
<property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="read"/><property name="Position" type="x" access="read"/>
<property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/><property name="CanPlay" type="b" access="read"/>
<property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/><property name="CanControl" type="b" access="read"/></interface></node>"""
TASTEN = {"PlayPause": WECHSEL, "Play": AN, "Pause": HALT, "Stop": HALT, "Next": VOR, "Previous": ZURUECK}


def lies_neues(b):
    """(Entity, Attribut, Text, abgeschnitten?) oder None"""
    return (b[0], b[1], b[3:].decode("utf-8", "ignore"), bool(b[2] & 1)) if len(b) >= 3 else None


def lies_wiedergabe(text):
    """„1,1.0,42.5“ -> (läuft?, Tempo, Sekunden)"""
    teile = text.split(",")
    try:
        return teile[0] in ("1", "2", "3"), float(teile[1] or 1), max(0., float(teile[2] or 0))
    except (IndexError, ValueError):
        return False, 1., 0.


class Musik:
    """rufe(pfad, schnitt, was, werte, fertig) spricht mit BlueZ; bus ist der Bus der Sitzung, auf dem der Spieler erscheint."""

    def __init__(self, rufe, orte, bus, merkmal):
        self.rufe, self.orte, self.bus, self.merkmal = rufe, orte, bus, merkmal
        self.werte, self.kann, self.stand = {}, set(), time.monotonic()
        self.name, self.nummern, self.wartet, self.lied, self.vorbei = 0, [], 0, 0, False

        def horcht(_v, f):
            if not f and not self.vorbei:
                for w in WUENSCHE:
                    self.schreibe(NEUES, w)
        self.rufe(orte[NEUES], merkmal, "StartNotify", None, horcht)
        self.rufe(orte[BEFEHLE], merkmal, "StartNotify", None, None)

    def schreibe(self, wohin, daten, fertig=None):
        self.rufe(self.orte[wohin], self.merkmal, "WriteValue", GLib.Variant("(aya{sv})", (daten, {"type": GLib.Variant("s", "request")})), fertig)

    def signal(self, pfad, b):
        if pfad == self.orte[BEFEHLE]:
            self.kann = set(b)
            self.bald()
        elif pfad == self.orte[NEUES] and (n := lies_neues(b)):
            art, was, text, gekuerzt = n
            self.setze(art, was, text)
            if gekuerzt and GANZES in self.orte:        # Lange Titel kommen abgeschnitten und müssen eigens geholt werden.
                def da(v, f):
                    if v and not f and self.werte.get((art, was)) == text and (ganz := bytes(v[0]).decode("utf-8", "replace")).startswith(text):
                        self.setze(art, was, ganz)
                self.schreibe(GANZES, bytes([art, was]), lambda _v, f: f or self.rufe(self.orte[GANZES], self.merkmal, "ReadValue", GLib.Variant("(a{sv})", ({},)), da))

    def setze(self, art, was, text):
        if art == TITEL and was == NAME and text != self.werte.get((art, was)):
            self.lied += 1
        if (art, was) == (SPIELER, WIEDERGABE):
            self.stand = time.monotonic()
        self.werte[art, was] = text
        self.bald()

    def bald(self):
        """Titel, Album und Dauer kommen einzeln; am Rechner soll daraus eine Änderung werden."""
        if not self.wartet and not self.vorbei:
            self.wartet = GLib.timeout_add(150, self.melde)

    # ---- am Rechner als Spieler
    def melde(self):
        self.wartet = 0
        da = bool(self.werte.get((TITEL, NAME)))
        if da and not self.nummern:
            for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
                try:
                    self.nummern.append(self.bus.register_object(ORT, i, self.ruf, self.wert, None))
                except GLib.Error as f:
                    print("rastona: Musik vom iPhone:", f.message)
                    return False
            self.name = Gio.bus_own_name_on_connection(self.bus, RUFNAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, None)
        elif not da and self.nummern:
            self.ab()
        if da:
            self.bus.emit_signal(None, ORT, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                 GLib.Variant("(sa{sv}as)", (MPRIS + ".Player", {k: self.wert(None, None, None, None, k) for k in ("PlaybackStatus", "Metadata", "CanGoNext", "CanGoPrevious")}, [])))
        return False

    def ab(self):
        if self.name:
            Gio.bus_unown_name(self.name)
        for n in self.nummern:
            self.bus.unregister_object(n)
        self.name, self.nummern = 0, []

    def schliesse(self, abmelden=False):
        self.vorbei = True
        if self.wartet:
            GLib.source_remove(self.wartet)
            self.wartet = 0
        if abmelden:
            for u in (NEUES, BEFEHLE):
                self.rufe(self.orte[u], self.merkmal, "StopNotify", None, None)
        self.ab()

    def ruf(self, _b, _wer, _pfad, _schnitt, was, _werte, antwort):
        if was in TASTEN:
            self.schreibe(BEFEHLE, bytes([TASTEN[was]]))
        antwort.return_value(None)

    def stelle(self):
        """Sekunden im Lied; zwischen zwei Nachrichten des iPhones rechnet Rastona weiter."""
        laeuft, tempo, s = lies_wiedergabe(self.werte.get((SPIELER, WIEDERGABE), ""))
        s += (time.monotonic() - self.stand) * tempo if laeuft else 0
        return min(s, self.dauer()) if self.dauer() else s

    def dauer(self):
        try:
            return max(0., float(self.werte.get((TITEL, DAUER)) or 0))
        except ValueError:
            return 0.

    def wert(self, _b, _w, _p, _s, k):
        v, t = GLib.Variant, self.werte
        if k == "Metadata":
            m = {"mpris:trackid": v("o", f"{ORT}/lied{self.lied}"), "xesam:title": v("s", t.get((TITEL, NAME), "")), "mpris:length": v("x", int(self.dauer() * 1e6))}
            if t.get((TITEL, WER)):
                m["xesam:artist"] = v("as", [t[TITEL, WER]])
            if t.get((TITEL, ALBUM)):
                m["xesam:album"] = v("s", t[TITEL, ALBUM])
            return v("a{sv}", m)
        if k == "PlaybackStatus":
            return v("s", "Playing" if lies_wiedergabe(t.get((SPIELER, WIEDERGABE), ""))[0] else "Paused")
        if k == "Position":
            return v("x", int(self.stelle() * 1e6))
        if k in ("CanGoNext", "CanGoPrevious"):
            return v("b", not self.kann or (VOR if k == "CanGoNext" else ZURUECK) in self.kann)
        if k in ("Rate", "MinimumRate", "MaximumRate", "Volume"):
            return v("d", 1.)
        if k in ("SupportedUriSchemes", "SupportedMimeTypes"):
            return v("as", [])
        if k == "Identity":
            return v("s", "iPhone" + (f" ({t[SPIELER, 0]})" if t.get((SPIELER, 0)) else ""))
        if k == "DesktopEntry":
            return v("s", "rastona-handy")
        return v("b", k in ("CanPlay", "CanPause", "CanControl"))
