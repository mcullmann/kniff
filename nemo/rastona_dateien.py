"""Erweiterung für den Dateiverwalter Nemo: der Schalter „Ordner | Pfad“ oben im Fenster.

Nemo bringt zwar einen Knopf dafür mit, er gilt aber nur bis zum nächsten Ordner. Dieser Schalter merkt sich die Wahl.
Wirkt nur in der Rastona-Sitzung; in anderen Oberflächen bleibt Nemo, wie es ist.
Nemo lädt die Datei über das Paket nemo-python.
"""
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Nemo", "3.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Nemo  # noqa: E402

IN_RASTONA = "Rastona" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
PFAD = "show-location-entry"


def alle(w):
    """Ein Element und alles, was darin liegt."""
    yield w
    if isinstance(w, Gtk.Container):
        for k in w.get_children():
            yield from alle(k)


class Schalter(Gtk.Box):
    """Zwei Knöpfe, von denen immer einer gedrückt ist."""

    def __init__(self, werte, aktion, ersatz):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, valign=Gtk.Align.CENTER)
        self.werte, self.aktion = werte, aktion
        self.get_style_context().add_class("rastona-weg")
        self.ordner = Gtk.RadioButton(label="Ordner", draw_indicator=False, can_focus=False,
                                      tooltip_text="Ordner oben zum Anklicken zeigen. Bleibt so, bis du es änderst.")
        self.pfad = Gtk.RadioButton(label="Pfad", draw_indicator=False, can_focus=False, group=self.ordner,
                                    tooltip_text="Oben immer den ganzen Pfad zeigen. Du kannst ihn kopieren und hineintippen.")
        for k in (self.ordner, self.pfad):
            self.add(k)
        self.richte()
        self.pfad.connect("toggled", self.geklickt)
        nummern = [werte.connect(f"changed::{PFAD}", lambda *_: self.richte()),
                   aktion.connect("toggled", lambda *_: GLib.idle_add(self.halte))]
        self.connect("destroy", lambda *_: (werte.disconnect(nummern[0]), aktion.disconnect(nummern[1])))
        # Nemo blendet seinen eigenen Knopf bei jeder geänderten Einstellung wieder ein.
        ersatz.hide()
        ersatz.connect("show", lambda k: k.hide())
        self.show_all()

    def geklickt(self, k):
        if k.get_active() != self.werte.get_boolean(PFAD):
            self.werte.set_boolean(PFAD, k.get_active())

    def richte(self):
        """Überträgt die gemerkte Wahl auf den Schalter und auf die Anzeige dieses Fensters."""
        an = self.werte.get_boolean(PFAD)
        (self.pfad if an else self.ordner).set_active(True)
        if self.aktion.get_active() != an:
            self.aktion.set_active(an)

    def halte(self):
        """Nach Esc zeigt Nemo die Ordner, auch wenn der Pfad immer zu sehen sein soll. Dann holt Rastona ihn zurück."""
        if self.get_toplevel().is_toplevel() and self.werte.get_boolean(PFAD) and not self.aktion.get_active():
            fenster = self.get_toplevel()
            fokus = fenster.get_focus()
            self.aktion.set_active(True)
            if fokus:
                fokus.grab_focus()
        return False


class Menues:
    """Menüs gehören zu keinem Fenster; ihr Aussehen lädt deshalb Nemo selbst aus dem Design von Rastona."""

    def __init__(self):
        self.regeln = None
        self.gtk = Gtk.Settings.get_default()
        self.gtk.connect("notify::gtk-theme-name", lambda *_: self.lies())
        self.lies()

    def lies(self):
        schirm = Gdk.Screen.get_default()
        if self.regeln:
            Gtk.StyleContext.remove_provider_for_screen(schirm, self.regeln)
            self.regeln = None
        name = self.gtk.get_property("gtk-theme-name") or ""
        for ort in GLib.get_system_data_dirs() if name.startswith("Rastona-") else ():
            datei = Path(ort) / "themes" / name / "gtk-3.0/nemo-menues.css"
            if datei.is_file():
                self.regeln = Gtk.CssProvider()
                try:
                    self.regeln.load_from_path(str(datei))
                except GLib.Error as e:
                    print("rastona:", e.message)
                    self.regeln = None
                    return
                Gtk.StyleContext.add_provider_for_screen(schirm, self.regeln, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                return


class RastonaDateien(GObject.GObject, Nemo.LocationWidgetProvider):
    def __init__(self):
        super().__init__()
        self.werte = Gio.Settings.new("org.nemo.preferences") if IN_RASTONA else None
        self.menues = Menues() if IN_RASTONA else None

    def get_widget(self, uri, window):
        """Nemo fragt bei jedem Ordner nach einer Zeile über den Dateien. Rastona nutzt nur die Gelegenheit, den Schalter einzubauen."""
        if IN_RASTONA:
            GLib.idle_add(self.baue_ein, window)
        return None

    def baue_ein(self, fenster):
        for w in list(alle(fenster)):       # bei geteilter Ansicht (F3) hat jede Hälfte ihre eigene Kopfzeile
            if not isinstance(w, Gtk.Button) or isinstance(w.get_parent(), Schalter):
                continue
            aktion = w.get_related_action()
            if aktion is None or aktion.get_name() != "Toggle Location Button":
                continue
            kasten = w.get_parent()
            if not any(isinstance(k, Schalter) for k in kasten.get_children()):
                s = Schalter(self.werte, aktion, w)
                kasten.pack_start(s, False, False, 0)
                kasten.reorder_child(s, 0)
        return False
