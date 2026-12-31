"""Hilfsprogramme und D-Bus, ohne die Oberfläche anzuhalten. Gehört auch zum Paket rastona-widgets (docs/widgets-paket.md)."""
import shutil

import gi
from PyQt6.QtCore import QByteArray, QObject, QProcess, QProcessEnvironment

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402


def englisch():
    """Hilfsprogramme antworten damit immer gleich, egal welche Sprache eingestellt ist."""
    u = QProcessEnvironment.systemEnvironment()
    u.insert("LC_ALL", "C.UTF-8")
    return u


class Befehle(QObject):
    """Startet Hilfsprogramme, ohne die Oberfläche anzuhalten."""

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.laufend = set()

    def los(self, befehl, fertig=None, eingabe=None):
        if not shutil.which(befehl[0]):
            if fertig:
                fertig(127, "", befehl[0] + " fehlt")
            return
        p = QProcess(self)
        p.setProcessEnvironment(englisch())
        self.laufend.add(p)

        def ende(code, _art=None):
            self.laufend.discard(p)
            aus = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            fehl = bytes(p.readAllStandardError()).decode("utf-8", "replace")
            p.deleteLater()
            if fertig:
                fertig(code, aus, fehl)
        p.finished.connect(ende)
        p.start(befehl[0], befehl[1:])
        if eingabe is not None:
            p.write(QByteArray(eingabe.encode()))
        p.closeWriteChannel()


def rufe(bus, name, pfad, schnittstelle, was, werte=None, fertig=None, frist=5000):
    def antwort(b, r):
        try:
            v = b.call_finish(r).unpack()
        except GLib.Error as e:
            v = None
            if fertig is None and "ServiceUnknown" not in e.message:
                print(f"rastona: {was}: {e.message}")
        if fertig:
            fertig(v)
    bus.call(name, pfad, schnittstelle, was, werte, None, Gio.DBusCallFlags.NONE, frist, None, antwort)
