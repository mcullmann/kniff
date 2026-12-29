"""Zugangsdaten im Schlüsselbund des Systems (Secret Service von freedesktop, etwa gnome-keyring oder KWallet).

Rastona schreibt Passwörter, Tokens und geheime Adressen nur hierhin, nie in eigene Dateien.
"""
import json

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

NAME, PFAD, S = "org.freedesktop.secrets", "/org/freedesktop/secrets", "org.freedesktop.Secret."
SCHEMA, FRUEHER = "io.github.mcullmann.Rastona", "io.github.mcullmann.Kniff"      # so hieß Rastona bis 0.62


class Zu(Exception):
    """Es gibt keinen Schlüsselbund, oder er ist abgeschlossen."""


class Tresor:
    def __init__(self, fragen=False):
        """fragen: Darf der Schlüsselbund nach seinem Passwort fragen, wenn er abgeschlossen ist?"""
        self.fragen = fragen
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            self.sitzung = self.ruf(PFAD, "Service", "OpenSession", "(sv)", ("plain", GLib.Variant("s", "")))[1]
        except GLib.Error as e:
            raise Zu("Auf diesem Rechner fehlt der Schlüsselbund. Bitte das Paket gnome-keyring installieren.") from e

    def ruf(self, pfad, schnitt, was, art=None, werte=None, frist=20000):
        return self.bus.call_sync(NAME, pfad, S + schnitt, was, GLib.Variant(art, werte) if art else None, None,
                                  Gio.DBusCallFlags.NONE, frist, None).unpack()

    def frage(self, pfad):
        """Zeigt das Fenster des Schlüsselbunds und wartet auf die Antwort."""
        if pfad == "/":
            return None
        if not self.fragen:
            raise Zu("Der Schlüsselbund ist abgeschlossen. Drücke auf „Neu laden“, um ihn aufzuschließen.")
        schleife, antwort = GLib.MainLoop(), [True, None]

        def fertig(_b, _w, _p, _s, _n, werte):
            antwort[:] = werte.unpack()
            schleife.quit()
        nr = self.bus.signal_subscribe(NAME, S + "Prompt", "Completed", pfad, None, Gio.DBusSignalFlags.NONE, fertig)
        self.ruf(pfad, "Prompt", "Prompt", "(s)", ("",))
        uhr = GLib.timeout_add_seconds(120, schleife.quit)
        schleife.run()
        GLib.source_remove(uhr) if antwort[1] is not None else None
        self.bus.signal_unsubscribe(nr)
        if antwort[0]:
            raise Zu("Der Schlüsselbund ist abgeschlossen geblieben.")
        return antwort[1]

    def suche(self, konto, schema=SCHEMA):
        offen, zu = self.ruf(PFAD, "Service", "SearchItems", "(a{ss})", ({"xdg:schema": schema, "konto": konto},))
        if zu and not offen:
            self.frage(self.ruf(PFAD, "Service", "Unlock", "(ao)", (zu,))[1])
        return offen + zu

    def lies(self, konto):
        """Die Zugangsdaten eines Kontos als dict; leer, wenn es keine gibt."""
        try:
            for pfad in self.suche(konto) or self.suche(konto, FRUEHER):
                return json.loads(bytes(self.ruf(pfad, "Item", "GetSecret", "(o)", (self.sitzung,))[0][2]))
        except GLib.Error as e:
            raise Zu("Der Schlüsselbund antwortet nicht.") from e
        return {}

    def schreibe(self, konto, name, daten):
        try:
            sammlung = self.ruf(PFAD, "Service", "ReadAlias", "(s)", ("default",))[0]
            if sammlung == "/":     # noch nie benutzt: Der Schlüsselbund legt sich an und fragt nach einem Passwort
                neu, frage = self.ruf(PFAD, "Service", "CreateCollection", "(a{sv}s)",
                                      ({S + "Collection.Label": GLib.Variant("s", "Login")}, "default"))
                sammlung = neu if neu != "/" else self.frage(frage)
            self.frage(self.ruf(PFAD, "Service", "Unlock", "(ao)", ([sammlung],))[1])
            eigen = {S + "Item.Label": GLib.Variant("s", f"Rastona: {name}"),
                     S + "Item.Attributes": GLib.Variant("a{ss}", {"xdg:schema": SCHEMA, "konto": konto})}
            geheim = (self.sitzung, b"", json.dumps(daten).encode(), "application/json")
            self.frage(self.ruf(sammlung, "Collection", "CreateItem", "(a{sv}(oayays)b)", (eigen, geheim, True))[1])
            for pfad in self.suche(konto, FRUEHER):     # sonst bliebe ein altes Passwort liegen
                self.frage(self.ruf(pfad, "Item", "Delete")[0])
        except GLib.Error as e:
            raise Zu("Der Schlüsselbund hat die Zugangsdaten nicht angenommen.") from e

    def vergiss(self, konto):
        try:
            for pfad in self.suche(konto) + self.suche(konto, FRUEHER):
                self.frage(self.ruf(pfad, "Item", "Delete")[0])
        except GLib.Error as e:
            raise Zu("Der Schlüsselbund antwortet nicht.") from e
