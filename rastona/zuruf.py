"""Wie „Dateien“ und „Terminal“ einander rufen, wenn ihre Reiter gemischt werden: über D-Bus, „Tue“ mit einem Wort und einer Liste von Texten.

Das Terminal zeichnet mit GTK, „Dateien“ mit Qt. Was beide brauchen, steht deshalb hier, ohne eines von beiden zu laden.
"""
import shutil
import sys
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

DATEIEN, DATEIENPFAD = "io.github.mcullmann.Rastona.Dateien", "/io/github/mcullmann/Rastona/Dateien"
TERMINAL, GASTPFAD = "io.github.mcullmann.Rastona.Terminal", "/io/github/mcullmann/Rastona/Terminal/Gaeste"
TUEXML = '<method name="Tue"><arg type="s" direction="in"/><arg type="as" direction="in"/></method>'
STANDXML = '<method name="Stand"><arg type="s" direction="out"/></method>'       # was jedes Fenster zeigt, als JSON; siehe setups.py


def rastona():
    """Der Befehl rastona; aus dem Quellordner heraus geht es auch ohne Einrichtung."""
    k = shutil.which("rastona")
    return [k] if k else [sys.executable, str(Path(__file__).parent / "__main__.py")]


def rufe(name, pfad, was, *werte, sonst=None):
    """Ruft das andere Programm, ohne zu warten. „sonst“ läuft, wenn es gar nicht da ist."""
    def fertig(bus, erg):
        try:
            bus.call_finish(erg)
        except GLib.Error as f:
            if sonst:
                sonst()
            else:
                print("rastona:", f.message, file=sys.stderr)
    Gio.bus_get_sync(Gio.BusType.SESSION).call(name, pfad, name, "Tue", GLib.Variant("(sas)", (was, [str(w) for w in werte])), None,
                                               Gio.DBusCallFlags.NO_AUTO_START, 10000, None, fertig)
