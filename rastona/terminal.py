"""„Terminal“: Reiter wie im Browser, geteilte Flächen und die eigenen Server mit einem Klick.

Ein Vorgang für alle Fenster. Nur deshalb kann ein laufendes Terminal zwischen Reitern, Flächen und Fenstern umziehen, ohne neu zu starten.
Die Anzeige selbst übernimmt VTE (GTK 3), derselbe Baustein wie im GNOME-Terminal.

  Fenster   ein Fenster mit einer Reihe Reiter
  Blatt     der Inhalt eines Reiters: ein bis vier Felder, für Experten auch mehr
  Feld      ein Terminal

Eine Aufteilung lässt sich als Arbeitsplatz speichern (siehe arbeitsplatz.py).

Gemischte Reiter: In einem Fenster von „Dateien“ stehen Terminals neben Ordnern und Browser. Dort steckt je Reiter ein „Gastfenster“,
das keinen Rahmen hat und dem Fenster von „Dateien“ gehört (siehe gaeste.py). Umziehen heißt auch hier nur: Das Blatt wechselt das Fenster.
"""
import copy
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, GdkX11, Gio, GLib, GObject, Gtk, Pango, Vte  # noqa: E402
from Xlib import X, display  # noqa: E402
from Xlib.protocol import event as xevent  # noqa: E402

from . import arbeitsplatz, ausgabe, dateiverwalter, design, einstellungen, kifrage, regelung, server, setups, skins  # noqa: E402
from .zuruf import DATEIEN, DATEIENPFAD, GASTPFAD, STANDXML, TERMINAL, TUEXML, rastona, rufe  # noqa: E402

KENNUNG, KLASSE = TERMINAL, "rastona-terminal"
REITERZIEL = "GTK_NOTEBOOK_TAB"       # so nennt GTK einen gezogenen Reiter
# Schwarz, Rot, Grün, Gelb, Blau, Lila, Türkis, Weiß; danach dieselben heller. Vor dem Gebrauch auf Lesbarkeit gebracht.
PALETTE = {True: "#3b4252 #f0616d #7bd88f #f2c063 #61a8ff #c792ea #56d4dd #d5dae3 #667085 #ff8b94 #a0e8af #ffd68a #8fc2ff #ddb4f6 #8be9ef #ffffff",
           False: "#20242c #c4232f #1d7a3a #8f6200 #1f5fc4 #8437b0 #0b7285 #5d6675 #4b5563 #d92d3a #22883f #9a6700 #2a6fdb #9a4bc6 #0d8091 #3a4150"}
LINK = r"https?://[^\s<>\"'`]*[^\s<>\"'`.,;:!?)\]}]"
HILFE = (("Reiter", (("Strg+Umschalt+T", "neuer Reiter"), ("Strg+Tab", "nächster Reiter"), ("Alt+1 … 9", "zu diesem Reiter"), ("Strg+Umschalt+O", "herausnehmen und zurücklegen"), ("Strg+Umschalt+N", "neues Fenster"), ("Strg+Umschalt+E", "Ordner als Reiter dazu"), ("Strg+Umschalt+B", "Browser als Reiter dazu"))),
         ("Teilen", (("Strg+Umschalt+2", "halbieren"), ("Strg+Umschalt+4", "vierteln"), ("Strg+Umschalt+1", "wieder eins, der Rest wird zu Reitern"), ("Alt+Pfeil", "zum Nachbarn"), ("Strg+Umschalt+→ ↓", "nur dieses Feld teilen"))),
         ("Server", (("Win+Strg+1 … 9", "Server öffnen, von überall"), ("1 … 9", "Server für ein neues, leeres Feld wählen"), ("Strg+Umschalt+S", "Liste der Server"))),
         ("Text", (("Strg+Umschalt+C, V", "kopieren, einfügen"), ("Strg+Umschalt+A", "letzte Ausgabe kopieren"), ("Strg+Umschalt+F", "suchen"), ("Strg und +, −, 0", "größer, kleiner, normal"), ("Strg+Umschalt+W", "schließen"))))


def nummer(f):
    """Unter dieser Nummer kennt der Bildschirm das Fenster."""
    return f.get_window().get_xid() if f.get_window() else 0


def rgba(c, deck=1.0):
    r = Gdk.RGBA()
    r.parse(skins.farbe(c)[0])
    r.alpha = deck
    return r


def knopf(inhalt, hilfe, tun, *klassen):
    b = Gtk.Button(relief=Gtk.ReliefStyle.NONE, focus_on_click=False, can_focus=False, tooltip_text=hilfe, valign=Gtk.Align.CENTER)
    b.add(Gtk.Label(label=inhalt) if isinstance(inhalt, str) else inhalt)
    b.get_accessible().set_name(hilfe)
    for k in ("flach", *klassen):
        b.get_style_context().add_class(k)
    b.connect("clicked", lambda *_: tun())
    return b


def kurzer_weg(p):
    t, h = str(p), str(Path.home())
    return "~" + t[len(h):] if t.startswith(h + "/") else t


def lagen(baum):
    """[(Ort in Worten, Feld)] in Leserichtung, etwa „oben links“."""
    aus = []

    def lauf(b, x, y, breit, hoch):
        if "teil" not in b:
            senkrecht = "" if hoch > .99 else "oben" if y + hoch / 2 < .5 else "unten" if y + hoch / 2 > .5 else "Mitte"
            waagrecht = "" if breit > .99 else "links" if x + breit / 2 < .5 else "rechts" if x + breit / 2 > .5 else "Mitte"
            aus.append((f"{senkrecht} {waagrecht}".strip(), b))
        elif b["teil"] == "rechts":
            lauf(b["a"], x, y, breit * b["bei"], hoch)
            lauf(b["b"], x + breit * b["bei"], y, breit * (1 - b["bei"]), hoch)
        else:
            lauf(b["a"], x, y, breit, hoch * b["bei"])
            lauf(b["b"], x, y + hoch * b["bei"], breit, hoch * (1 - b["bei"]))
    lauf(baum, 0, 0, 1, 1)
    return aus


def teilbild(n, breite=16, hoehe=12):
    """Kleines Bild einer Aufteilung aus umrandeten Kästchen: Das braucht keine Bilddatei und folgt den Farben."""
    g = Gtk.Grid(row_spacing=0, column_spacing=0, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    spalten, reihen = {1: (1, 1), 2: (2, 1), 4: (2, 2)}[n]
    for i in range(spalten * reihen):
        k = Gtk.Box()
        k.set_size_request(breite // spalten, hoehe // reihen)
        k.get_style_context().add_class("teil")
        g.attach(k, i % spalten, i // spalten, 1, 1)
    return g


def zeichen():
    """Sieht aus wie das Zeichen für ein Terminal in „Dateien“. Aus Schrift und Rahmen, denn deren Bilder kommen aus Qt."""
    z = Gtk.Label(label=">_", valign=Gtk.Align.CENTER)
    z.get_style_context().add_class("zeichen")
    return z


def punkt(farbe):
    """Ein Farbtupfer, an dem man den Server wiedererkennt."""
    p = Gtk.Label(use_markup=True, label=f'<span foreground="{farbe}">●</span>')
    p.get_style_context().add_class("punkt")
    return p


def nach_vorn(fenster):
    """Holt ein Fenster nach vorn, das von außen bestellt wurde, etwa mit einem Klick in den Einstellungen.

    Openbox hält es sonst für aufdringlich, wenn in der letzten Sekunde ein anderes Fenster bedient wurde, und lässt es dahinter. Die Bitte verpufft,
    solange Openbox das Fenster noch nicht führt; deshalb geht sie erst danach hinaus, und wenn sie nichts bewirkt, noch höchstens zweimal."""
    nr = nummer(fenster)
    if not nr:
        return
    d = display.Display()
    wurzel, aktiv, alle = d.screen().root, d.intern_atom("_NET_ACTIVE_WINDOW"), d.intern_atom("_NET_CLIENT_LIST")
    stand = {"runde": 0, "gebeten": 0, "weg": False}
    fenster.connect("destroy", lambda *_: stand.update(weg=True))

    def werte(name):
        w = wurzel.get_full_property(name, X.AnyPropertyType)
        return list(w.value) if w else []

    def runde():
        stand["runde"] += 1
        weiter = False
        try:
            if not stand["weg"] and stand["runde"] <= 100 and nr not in werte(aktiv):
                if nr in werte(alle) and stand["runde"] >= stand.get("naechste", 0):
                    w = d.create_resource_object("window", nr)
                    wurzel.send_event(xevent.ClientMessage(window=w, client_type=aktiv, data=(32, [2, X.CurrentTime, 0, 0, 0])),
                                      event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
                    d.flush()
                    stand["gebeten"] += 1
                    stand["naechste"] = stand["runde"] + 8
                weiter = stand["gebeten"] < 3
        finally:
            if not weiter:
                d.close()
        return weiter
    if runde():
        GLib.timeout_add(30, runde)


class Feld(Gtk.Box):
    """Ein Terminal. Es kennt seinen Server und den Vorgang darin, aber nicht, wo es gerade liegt."""

    def __init__(self, app, was=None, ordner=None, befehl=None, frei=False, start=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app, self.server, self.ordner, self.befehl = app, was, ordner, befehl
        self.pid, self.wartet, self.seit, self.laeuft = 0, False, 0.0, ""
        self.start = start or {}        # aus einem Arbeitsplatz: Befehl beim Öffnen, Weiterlaufen mit tmux
        self.frei = None        # die Auswahl, solange hier noch nichts gestartet ist
        self.vte = Vte.Terminal(hexpand=True, vexpand=True, allow_hyperlink=True, pointer_autohide=True, scroll_on_output=False, scroll_on_keystroke=True)
        self.get_style_context().add_class("feld")
        # Namenszeile, nur bei geteilter Fläche zu sehen
        self.kopf = Gtk.Box(spacing=4, no_show_all=True)
        self.kopf.get_style_context().add_class("feldkopf")
        self.name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, hexpand=True)
        self.tupfer = Gtk.Box()
        self.kopf.pack_start(self.tupfer, False, False, 0)
        self.kopf.pack_start(self.name, True, True, 0)
        self.kopf.pack_end(knopf("×", "Schließen (Strg+Umschalt+W)", self.schliesse, "mini"), False, False, 0)
        self.kopf.pack_end(knopf("↗", "Als eigenen Reiter", lambda: self.blatt.fenster.als_reiter(self), "mini"), False, False, 0)
        mitte = Gtk.Box()
        rolle = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.vte.get_vadjustment())
        mitte.pack_start(self.vte, True, True, 0)
        mitte.pack_start(rolle, False, False, 0)
        self.pack_start(self.kopf, False, False, 0)
        self.flaeche = Gtk.Overlay()
        self.flaeche.add(mitte)
        self.pack_start(self.flaeche, True, True, 0)
        if was:
            self.tupfer.pack_start(punkt(was["farbe"]), False, False, 0)
        for k in self.kopf.get_children():
            k.show_all()
        self.vte.connect("window-title-changed", lambda *_: self.neuer_titel())
        self.vte.connect("child-exited", self.zu_ende)
        self.merker = ausgabe.Merker(self.zeilentext, lambda: (int(self.vte.get_vadjustment().get_lower()), self.vte.get_cursor_position()[1]))
        self.zettel = None
        self.vte.connect("commit", self.schreibt)
        self.vte.connect("button-press-event", self.maus)
        self.vte.connect("focus-in-event", lambda *_: self.blatt and self.blatt.aktiviere(self))
        self.vte.connect("key-press-event", self.taste)
        self.vte.connect("bell", lambda *_: self.klingelt())
        try:
            nr = self.vte.match_add_regex(Vte.Regex.new_for_match(LINK, -1, 0x00000400 | 0x00080000), 0)     # PCRE2_MULTILINE | PCRE2_UTF
            self.vte.match_set_cursor_name(nr, "pointer")
        except GLib.Error as f:
            print("rastona:", f.message)
        self.male()
        self.neuer_titel()
        self.show_all()
        if frei:
            self.zeige_auswahl()
        else:
            self.starte()

    # ---- Auswahl: Neben einem Server soll meist etwas anderes stehen als derselbe Server noch einmal
    def zeige_auswahl(self):
        """Liegt über dem leeren Terminal. Das behält die Tasten, deshalb wirken hier auch alle übrigen Tasten des Fensters."""
        if self.frei:
            self.frei.destroy()
        liste = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin=10)
        for s, taste in [(None, "Eingabe"), *((s, str(i + 1) if i < 9 else "") for i, s in enumerate(self.app.server))]:
            z = Gtk.Box(spacing=8)
            z.pack_start(punkt(s["farbe"] if s else self.app.farben["feldtext"]), False, False, 0)
            z.pack_start(Gtk.Label(label=s["name"] if s else "Dieser Rechner", xalign=0, ellipsize=Pango.EllipsizeMode.END, width_chars=16, max_width_chars=22), True, True, 0)
            t = Gtk.Label(label=taste)
            t.get_style_context().add_class("ziffer")
            z.pack_end(t, False, False, 0)
            liste.pack_start(knopf(z, s["zusatz"] if s else "Ein Terminal auf diesem Rechner", lambda s=s: self.waehle(s), "auswahl"), False, False, 0)
        rolle = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        rolle.get_style_context().add_class("auswahlgrund")
        rolle.add(liste)
        self.frei = rolle
        self.flaeche.add_overlay(rolle)
        rolle.show_all()
        self.neuer_titel()

    def waehle(self, s=None):
        if not self.frei:
            return
        auswahl, self.frei, self.server = self.frei, None, s
        self.app.nach(auswahl.destroy)      # nicht sofort: Der gedrückte Knopf liegt darin
        auswahl.hide()
        if s:
            self.tupfer.pack_start(punkt(s["farbe"]), False, False, 0)
            self.tupfer.show_all()
        self.starte()
        self.neuer_titel()
        self.vte.grab_focus()

    @property
    def blatt(self):
        w = self.get_parent()
        while w is not None and not isinstance(w, Blatt):
            w = w.get_parent()
        return w

    # ---- Vorgang
    def starte(self):
        self.wartet, self.seit = False, time.monotonic()
        if self.server and self.server.get("ungefragt") and not self.start.get("befehl"):
            self.fraglich = True
            self.vte.feed(("\r\n\x1b[1m Vorsicht: In der Datei steht ein Befehl.\x1b[0m\r\n"
                           f" Er würde gleich auf {server.klar(server.adresse(self.server))} laufen:\r\n\r\n   {server.klar(self.server['befehl'])}\r\n\r\n"
                           " Du kennst ihn nicht? Dann nimm die Eingabetaste.\r\n\r\n Eingabe: nur verbinden\r\n J: Befehl immer erlauben\r\n Esc: schließen\r\n").encode())
            return
        umgebung = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE", "DESKTOP_STARTUP_ID", "WINDOWID")}
        if self.server:
            befehl = server.befehl({**self.server, "befehl": arbeitsplatz.fernbefehl(self.server, self.start)})
        elif self.start.get("weiter"):
            befehl = arbeitsplatz.aufruf(self.start["befehl"], True, self.start["sitzung"])
        else:
            befehl = self.befehl or [Vte.get_user_shell() or os.environ.get("SHELL") or "/bin/sh"]
        ort = self.ordner if self.ordner and os.path.isdir(self.ordner) else str(Path.home())
        try:
            self.vte.spawn_async(Vte.PtyFlags.DEFAULT, ort, befehl, [f"{k}={v}" for k, v in umgebung.items()], GLib.SpawnFlags.SEARCH_PATH,
                                 None, None, -1, None, self.gestartet, None)
        except GLib.Error as f:
            self.gestartet(self.vte, -1, f)

    fraglich = False        # wartet auf eine Antwort, ob der Befehl aus der Datei laufen darf

    def entscheide(self, ja):
        self.fraglich = False
        s = self.server
        self.server = {**s, "ungefragt": False} if ja else {**s, "ungefragt": False, "befehl": ""}
        self.vte.reset(True, True)
        self.starte()
        if ja:
            self.app.aendere_server(server.erlaube, s)

    def gestartet(self, _vte, pid, fehler, *_):
        if fehler or pid <= 0:
            self.sage(f"{(self.server or {}).get('name') or 'Das'} startet nicht: {getattr(fehler, 'message', '')}")
            self.wartet = True
            return
        self.pid = pid
        if self.start.get("befehl") and not self.start["weiter"] and not self.server:       # wie selbst getippt: steht im Verlauf, danach bleibt die Shell
            self.vte.feed_child((self.start["befehl"] + "\n").encode())

    def zu_ende(self, _vte, stand):
        self.pid = 0
        if stand == 0 or not (self.server or self.befehl) and time.monotonic() - self.seit > 2:
            self.app.nach(self.schliesse)
            return
        self.wartet = True
        if self.server:
            self.sage(f"Die Verbindung zu {self.server['name']} ist zu Ende.")
        else:
            self.sage("Der Befehl ist zu Ende.")

    def sage(self, text):
        self.vte.feed(f"\r\n\x1b[1m {server.klar(text)}\x1b[0m\r\n Eingabe: noch einmal    Esc: schließen\r\n".encode())

    def taste(self, _w, e):
        if self.frei:
            z = Gdk.keyval_to_unicode(e.keyval)
            if e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
                return False
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self.waehle()
            elif e.keyval == Gdk.KEY_Escape:
                self.schliesse()
            elif 49 <= z <= 57 and z - 49 < len(self.app.server):
                self.waehle(self.app.server[z - 49])
            return True
        if self.fraglich:
            if e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
                return False
            if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self.entscheide(False)
            elif e.keyval in (Gdk.KEY_j, Gdk.KEY_J):
                self.entscheide(True)
            elif e.keyval == Gdk.KEY_Escape:
                self.schliesse()
            return True
        if self.wartet and e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.starte()
            return True
        if self.wartet and e.keyval == Gdk.KEY_Escape:
            self.schliesse()
            return True
        return False

    def arbeitet(self):
        """Läuft hier außer der Shell noch etwas? Bei Servern lässt sich das von hier aus nicht sehen."""
        pty = self.vte.get_pty()
        if not self.pid or not pty or self.server:
            return False
        try:
            return self.befehl is not None or os.tcgetpgrp(pty.get_fd()) != self.pid
        except OSError:
            return False

    def programm(self):
        """Name des Programms, das gerade in der Shell läuft, sonst leer."""
        pty = self.vte.get_pty()
        try:
            vorn = os.tcgetpgrp(pty.get_fd()) if self.pid and pty and not self.server and not self.befehl else 0
            return "" if vorn in (0, self.pid) else server.klar(Path(f"/proc/{vorn}/comm").read_text("utf-8", "replace"))
        except OSError:
            return ""

    def pruefe_programm(self):
        neu = self.programm()
        if neu != self.laeuft:
            self.laeuft = neu
            self.neuer_titel()

    def wo(self):
        """Der Ordner, in dem die Shell gerade steht."""
        try:
            return os.readlink(f"/proc/{self.pid}/cwd") if self.pid else self.ordner
        except OSError:
            return self.ordner

    def zwilling(self):
        """Ein neues Terminal am selben Ort: gleicher Server oder gleicher Ordner."""
        return Feld(self.app, self.server, None if self.server else self.wo(), frei=bool(self.frei))

    def merkmal(self):
        """Was ein Arbeitsplatz sich von diesem Feld merkt."""
        aus = {"befehl": "", "weiter": False, "sitzung": "", **self.start}
        if self.server:
            return {"art": "server", "server": self.server["id"], "adresse": server.adresse(self.server), "name": self.server["name"], **aus}
        return {"art": "terminal", "ordner": self.wo() or "", **aus}

    def stand(self):
        """Wie merkmal(), dazu die Anmeldung auf einem Server oder die Anzeige, die jemand hier selbst gestartet hat (für Setups)."""
        aus = self.merkmal()
        pty = self.vte.get_pty()
        if self.laeuft and pty and not self.server and not aus["weiter"]:
            try:
                aus["befehl"] = setups.wiederholbar(setups.lies_aufruf(os.tcgetpgrp(pty.get_fd()))) or aus["befehl"]
            except OSError:
                pass
        return aus

    def nachbar(self):
        """Womit ein neues Feld daneben beginnt: neben einem Server mit der Auswahl, sonst mit einem Terminal im selben Ordner."""
        return Feld(self.app, frei=True) if self.server or self.frei else self.zwilling()

    def schliesse(self, fragen=True):
        if not self.blatt:
            return
        if fragen and self.arbeitet() and not self.app.frage(self.get_toplevel(), "Hier läuft noch etwas. Trotzdem schließen?", "Schließen"):
            return
        self.blatt.nimm(self)
        self.beende()

    def beende(self):
        if self.pid:
            try:
                os.killpg(self.pid, signal.SIGHUP)
            except OSError:
                pass
        self.app.vergiss(self)
        self.destroy()

    # ---- Aussehen
    def titel(self):
        t = server.klar(self.vte.get_window_title() or "")
        if self.frei:
            return "Was soll hierhin?"
        if self.server:
            return self.server["name"]
        if self.befehl:
            return t or self.befehl[0].split("/")[-1]
        if self.laeuft:
            return self.laeuft
        m = re.fullmatch(r"[^@\s]+@[^:\s]+:\s*(.+)", t)        # „name@rechner: ~/Bilder“: der Ordner genügt
        return m[1] if m else t or "Terminal"

    def neuer_titel(self):
        self.name.set_text(self.titel())
        self.kopf.set_tooltip_text(server.klar(self.vte.get_window_title() or "") or None)
        if self.blatt:
            self.blatt.neuer_titel()

    def klingelt(self):
        f = self.get_toplevel()
        if isinstance(f, Fenster) and not f.is_active():
            f.set_urgency_hint(True)

    def male(self):
        c, w = self.app.farben, self.app.werte
        self.vte.set_colors(rgba(c["feldtext"]), rgba(c["feldgrund"]), [rgba(x) for x in c["palette"]])
        self.vte.set_color_cursor(rgba(c["zeiger"]))
        self.vte.set_color_cursor_foreground(rgba(c["feldgrund"]))
        self.vte.set_color_highlight(rgba(c["marke"]))
        self.vte.set_color_highlight_foreground(rgba(c["feldtext"]))
        self.vte.set_font(Pango.FontDescription(f"{w['schrift.fest'] or 'monospace'} {w['terminal.groesse']}"))
        self.vte.set_scrollback_lines(w["terminal.zeilen"])
        self.vte.set_cursor_blink_mode(Vte.CursorBlinkMode.ON if w["terminal.blinken"] else Vte.CursorBlinkMode.OFF)
        self.vte.set_cursor_shape({"block": Vte.CursorShape.BLOCK, "strich": Vte.CursorShape.IBEAM, "unten": Vte.CursorShape.UNDERLINE}[w["terminal.zeiger"]])
        self.vte.set_audible_bell(w["terminal.ton"])

    # ---- Maus
    def link(self, e):
        return self.vte.hyperlink_check_event(e) or self.vte.match_check_event(e)[0]

    def frage_ki(self):
        """Der markierte Text geht über die Eingabe an Rastona, nicht über die Befehlszeile; die können alle Personen am Rechner sehen."""
        def da(_c, text):
            if text:
                p = subprocess.Popen([*rastona(), "ki", "frage", "-"], cwd=Path.home(), stdin=subprocess.PIPE, start_new_session=True)
                threading.Thread(target=p.communicate, args=(text.encode("utf-8", "replace")[:kifrage.BYTES * 4],), daemon=True).start()
        self.vte.copy_primary()
        Gtk.Clipboard.get(Gdk.SELECTION_PRIMARY).request_text(da)

    def maus(self, _w, e):
        if e.type != Gdk.EventType.BUTTON_PRESS:
            return False
        if e.button == 1 and e.state & Gdk.ModifierType.CONTROL_MASK and (l := self.link(e)):
            self.oeffne(l)
            return True
        if e.button == 3 and not e.state & Gdk.ModifierType.SHIFT_MASK:
            self.vte.grab_focus()
            l, f = self.link(e), self.blatt.fenster
            self.app.menue([("Link öffnen", lambda: self.oeffne(l)) if l else None, ("Link kopieren", lambda: self.app.kopiere(l)) if l else None, "-" if l else None,
                            ("Kopieren", self.kopiere) if self.vte.get_has_selection() else None, ("KI dazu fragen …", self.frage_ki) if self.vte.get_has_selection() and kifrage.moeglich() else None, ("Letzte Ausgabe kopieren", self.kopiere_ausgabe), ("Einfügen", self.vte.paste_clipboard), ("Suchen …", self.blatt.suche), "-",
                            ("Daneben noch eins", lambda: self.blatt.teile(self, "rechts")), ("Darunter noch eins", lambda: self.blatt.teile(self, "unten")), "-",
                            ("Als eigener Reiter", lambda: f.als_reiter(self)) if len(self.blatt.felder()) > 1 or f.klein else None,
                            ("Als eigenes Fenster", lambda: f.als_fenster(self)) if f.mehrere() else None,
                            ("Zurück als Reiter in das andere Fenster", f.zurueck) if f.allein() and self.app.anderes(f) else None,
                            ("Schließen", self.schliesse)], e)
            return True
        return False

    @staticmethod
    def oeffne(l):
        if re.match(r"(https?|mailto):", l):        # was ein Server schickt, darf hier nichts anderes starten
            try:
                Gio.AppInfo.launch_default_for_uri(l, None)
            except GLib.Error as f:
                print("rastona:", f.message)

    def kopiere(self):
        self.vte.copy_clipboard_format(Vte.Format.TEXT)

    # ---- Letzte Ausgabe
    def zeilentext(self, von, bis):
        n = self.vte.get_column_count()
        if hasattr(self.vte, "get_text_range_format"):
            return self.vte.get_text_range_format(Vte.Format.TEXT, von, 0, bis, n)[0] or ""
        return self.vte.get_text_range(von, 0, bis, n, None, None)[0] or ""       # VTE vor 0.72

    def schreibt(self, _vte, text, _n):
        """Jede Eingabetaste kann ein Befehl sein. Eingefügtes mit Zeilenwechseln führt die Shell dagegen erst nach der Eingabetaste aus."""
        if ("\r" in text or "\n" in text) and not text.startswith("\x1b[200~"):
            m = self.merker.eingabe(not self.server and not self.arbeitet())
            GLib.timeout_add(250, lambda: bool(self.get_parent() and self.merker.nachtrag(m)))

    def kopiere_ausgabe(self):
        zeile, aus, ganz, laeuft = self.merker.letzte(bool(self.server), self.arbeitet())
        if not aus:
            self.zeige_zettel("Hier gibt es noch keine Ausgabe.")
            return
        self.app.kopiere("\n".join(aus))
        befehl = server.klar(ausgabe.befehl_in(zeile))
        if len(befehl) > 40:
            befehl = befehl[:39] + "…"
        zettel = [f"Ausgabe von „{befehl}“ kopiert" if befehl else "Letzte Ausgabe kopiert", "1 Zeile" if len(aus) == 1 else f"{len(aus)} Zeilen"]
        if laeuft:
            zettel.append("Der Befehl läuft noch. Kopiert ist alles bis jetzt.")
        elif not ganz:
            zettel.append("Der Anfang fehlt vielleicht.")
        self.zeige_zettel("\n".join(zettel))

    def zeige_zettel(self, text):
        """Kurze Rückmeldung unten im Feld, verschwindet von selbst."""
        if self.zettel:
            self.zettel.destroy()
        z = self.zettel = Gtk.Label(label=text, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin=14, wrap=True, justify=Gtk.Justification.CENTER)
        z.get_style_context().add_class("zettel")
        self.flaeche.add_overlay(z)
        self.flaeche.set_overlay_pass_through(z, True)
        z.show()

        def weg():
            if self.zettel is z:
                self.zettel = None
                z.destroy()
            return False
        GLib.timeout_add(2600, weg)

    def nimm_dateien(self, uris):
        wege = [Gio.File.new_for_uri(u).get_path() for u in uris]
        text = " ".join(shlex.quote(w) for w in wege if w and w.isprintable())
        if text:
            self.vte.paste_text(text + " ")


class Blatt(Gtk.Box):
    """Der Inhalt eines Reiters. Die Aufteilung ist ein Baum aus Gtk.Paned, dessen Blätter Felder sind."""

    def __init__(self, app, feld):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app, self.aktiv, self.gefaehrten, self.plaetze = app, feld, [], []
        self.platz = ""         # Kennung des Arbeitsplatzes, aus dem dieser Reiter stammt
        self.leiste = Gtk.Box()
        self.buehne = Gtk.Overlay()
        self.grund = Gtk.Box()
        self.grund.get_style_context().add_class("buehne")
        self.buehne.add(self.grund)
        self.marke = Gtk.Box(no_show_all=True, halign=Gtk.Align.START, valign=Gtk.Align.START)       # zeigt beim Ziehen, wohin der Reiter käme
        self.marke.get_style_context().add_class("ablage")
        self.buehne.add_overlay(self.marke)
        self.buehne.set_overlay_pass_through(self.marke, True)
        self.sucher = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        self.wort = Gtk.Entry(placeholder_text="Suchen, Eingabe springt weiter", hexpand=True)
        zeile = Gtk.Box(spacing=6)
        zeile.get_style_context().add_class("sucher")
        zeile.pack_start(self.wort, True, True, 0)
        zeile.pack_start(knopf("×", "Suche schließen (Esc)", self.suche_zu), False, False, 0)
        self.sucher.add(zeile)
        self.wort.connect("activate", lambda *_: self.suche_weiter())
        self.wort.connect("key-press-event", self.suchtaste)
        for k, dehnen in ((self.leiste, False), (self.buehne, True), (self.sucher, False)):
            self.pack_start(k, dehnen, dehnen, 0)
        # Ein gezogener Reiter teilt die Fläche, gezogene Dateien werden zu ihrem Pfad
        ziele = Gtk.TargetList.new([])
        ziele.add(Gdk.Atom.intern(REITERZIEL, False), Gtk.TargetFlags.SAME_APP, 1)
        ziele.add_uri_targets(2)
        self.buehne.drag_dest_set(0, [], Gdk.DragAction.MOVE | Gdk.DragAction.COPY)
        self.buehne.drag_dest_set_target_list(ziele)
        self.buehne.connect("drag-motion", self.zieht)
        self.buehne.connect("drag-leave", lambda *_: self.marke.hide())
        self.buehne.connect("drag-drop", self.faellt)
        self.buehne.connect("drag-data-received", self.kommt_an)
        # Schild des Reiters
        self.schild = Gtk.Box(spacing=6)
        self.farbtupfer = Gtk.Box()         # die Farbe des Servers, sonst das Zeichen für ein Terminal
        self.text = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.schild.pack_start(self.farbtupfer, False, False, 0)
        self.schild.pack_start(self.text, True, True, 0)
        self.schild.pack_start(knopf("×", "Reiter schließen", lambda: self.fenster.schliesse_reiter(self), "mini"), False, False, 0)
        self.schild.get_style_context().add_class("reiterschild")
        self.schildrahmen = Gtk.EventBox(visible_window=False, above_child=False)
        self.schildrahmen.add(self.schild)
        self.schildrahmen.connect("button-press-event", self.schildmaus)
        self.schildrahmen.show_all()
        self.setze([feld])
        self.serverleiste()
        self.show_all()

    @property
    def fenster(self):
        w = self.get_toplevel()
        return w if isinstance(w, Fenster) else None

    # ---- Aufteilung
    def felder(self):
        """Alle Felder in Leserichtung."""
        def lauf(w):
            if isinstance(w, Feld):
                return [w]
            return [f for k in w.get_children() for f in lauf(k)] if isinstance(w, Gtk.Container) else []
        return lauf(self.grund)

    def setze(self, felder):
        """Ordnet bis zu vier Felder neu an: eins, zwei nebeneinander, drei oder vier im Quadrat."""
        # Auch was nicht bleibt, muss vorher heraus: Mit einem Gtk.Paned verschwände sonst jedes Terminal darin.
        for f in {*felder, *self.felder()}:
            if f.get_parent():
                f.get_parent().remove(f)
        for k in self.grund.get_children():
            self.grund.remove(k)
        if len(felder) < 2:
            baum = felder[0]
        elif len(felder) == 2:
            baum = self.paar("rechts", *felder)
        elif len(felder) == 3:
            baum = self.paar("rechts", felder[0], self.paar("unten", *felder[1:]))
        else:
            oben, unten = self.paar("rechts", *felder[:2]), self.paar("rechts", *felder[2:4])
            # Die senkrechte Fuge läuft durch: Zieht man oben, geht sie unten mit.
            oben.bind_property("position", unten, "position", GObject.BindingFlags.BIDIRECTIONAL)
            baum = self.paar("unten", oben, unten)
        self.grund.pack_start(baum, True, True, 0)
        self.nach_umbau()

    def baue(self, baum, felder):
        """Stellt eine gespeicherte Aufteilung her; felder: für jedes Blatt des Baums ein Feld, in Leserichtung. Nur für ein neues Blatt."""
        for k in self.grund.get_children():
            self.grund.remove(k)
        rest = iter(felder)

        def lauf(b):
            if "teil" not in b:
                return next(rest)
            a, c = lauf(b["a"]), lauf(b["b"])
            if b["teil"] == "unten" and all(k.get("teil") == "rechts" for k in (b["a"], b["b"])) and abs(b["a"]["bei"] - b["b"]["bei"]) < .02:
                a.bind_property("position", c, "position", GObject.BindingFlags.BIDIRECTIONAL)
            return self.paar(b["teil"], a, c, b["bei"])
        self.grund.pack_start(lauf(baum), True, True, 0)
        self.nach_umbau(felder[0])

    def baum(self, was=Feld.merkmal):
        """Die Aufteilung, wie ein Arbeitsplatz oder mit Feld.stand ein Setup sie sich merkt."""
        def lauf(w):
            if isinstance(w, Feld):
                return was(w)
            waagrecht = w.get_orientation() == Gtk.Orientation.HORIZONTAL
            ganz = w.get_allocated_width() if waagrecht else w.get_allocated_height()
            return {"teil": "rechts" if waagrecht else "unten", "bei": round((w.get_position() + 3) / ganz, 3) if ganz > 20 else .5, "a": lauf(w.get_child1()), "b": lauf(w.get_child2())}
        return lauf(self.grund.get_children()[0])

    def paar(self, richtung, a, b, bei=.5):
        p = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL if richtung == "rechts" else Gtk.Orientation.VERTICAL, wide_handle=True)
        p.pack1(a, True, False)
        p.pack2(b, True, False)

        def mitte(w, r):        # die Größe steht erst fest, wenn das Paar zum ersten Mal Platz bekommt
            w.disconnect(nr)
            self.app.nach(lambda: w.set_position(round(((r.width if richtung == "rechts" else r.height) - 6) * bei)))
        nr = p.connect("size-allocate", mitte)
        p.show()
        return p

    def teile(self, feld, richtung, neu=None):
        """Teilt den Platz eines Feldes; neu: vorhandene Felder, sonst entsteht ein Zwilling."""
        if not neu and self.wirt_teilt("teile", richtung):
            return
        neu = neu or feld.nachbar()
        eltern = feld.get_parent()
        erstes = isinstance(eltern, Gtk.Paned) and eltern.get_child1() is feld
        eltern.remove(feld)
        a, b = (feld, neu) if richtung in ("rechts", "unten") else (neu, feld)
        p = self.paar("rechts" if richtung in ("rechts", "links") else "unten", a, b)
        if isinstance(eltern, Gtk.Paned):
            (eltern.pack1 if erstes else eltern.pack2)(p, True, False)
        else:
            eltern.pack_start(p, True, True, 0)
        self.nach_umbau(neu)

    def wirt_teilt(self, was, wert):
        """In „Dateien“ teilt sich das Fenster dort, denn neben ein Terminal darf auch ein Ordner. Nur eine mitgebrachte Aufteilung bleibt hier."""
        f = self.fenster
        if not f or not f.gast or not f.wirt or len(self.felder()) > 1:
            return False
        self.app.ruf_dateien(was, nummer(f), wert)
        return True

    def nimm(self, feld):
        """Nimmt ein Feld heraus; der Nachbar bekommt den Platz. Ist keins mehr da, verschwindet der Reiter."""
        eltern = feld.get_parent()
        eltern.remove(feld)
        if isinstance(eltern, Gtk.Paned):
            rest = eltern.get_child1() or eltern.get_child2()
            eltern.remove(rest)
            gross = eltern.get_parent()
            erstes = isinstance(gross, Gtk.Paned) and gross.get_child1() is eltern
            gross.remove(eltern)
            if isinstance(gross, Gtk.Paned):
                (gross.pack1 if erstes else gross.pack2)(rest, True, False)
            else:
                gross.pack_start(rest, True, True, 0)
            self.nach_umbau()
        elif self.fenster:
            self.fenster.buch.remove(self)

    def offene(self):
        """Terminals, die ein neuer Platz aufnehmen könnte: (aus anderen Reitern dieses Fensters, aus anderen Fenstern)."""
        f, hier, woanders = self.fenster, [], []
        for g in self.app.fensterliste():
            eigen = g is f or f.wirt and g.wirt == f.wirt
            if eigen or not g.gast:
                (hier if eigen else woanders).extend(x for b in g.blaetter() if b is not self for x in b.felder() if not x.frei)
        return hier, woanders

    def ordne(self, n, womit=None):
        """Halbieren, vierteln und zurück. Es geht nichts verloren: Was keinen Platz hat, wird ein eigener Reiter und kommt beim nächsten Teilen wieder.
        womit: offene Terminals für die neuen Plätze, der Rest beginnt neu. Ohne Angabe kommt das zuletzt Weggelegte zurück; füllt es nicht alles, entscheidet die Einstellung."""
        if self.wirt_teilt("ordne", n):
            return
        f, felder = self.fenster, self.felder()
        if n < len(felder):
            if self.aktiv.frei:
                self.aktiv = next((x for x in felder if not x.frei), self.aktiv)
            behalten = ([self.aktiv] + sorted((x for x in felder if x is not self.aktiv), key=lambda x: bool(x.frei)))[:n]
            behalten.sort(key=felder.index)
            weg = [x for x in felder if x not in behalten]
            aktiv = self.aktiv
            self.setze(behalten)
            for x in [x for x in weg if x.frei]:        # darin war noch nichts
                weg.remove(x)
                x.beende()
            for i, x in enumerate(weg):
                f.dazu(Blatt(self.app, x), hinter=self, versatz=i, zeigen=False)
            self.gefaehrten, self.plaetze = weg, felder
            self.nach_umbau(aktiv)
            return
        zurueck = [x for x in self.gefaehrten if x.blatt and x.blatt is not self and (x.blatt.fenster is f or f.wirt and x.blatt.fenster.wirt == f.wirt) and len(x.blatt.felder()) == 1][:n - len(felder)]
        if womit is None and len(zurueck) < n - len(felder):
            hier, woanders = self.offene()
            wunsch = self.app.werte["terminal.teilen"]
            if wunsch == "fragen" and (hier or woanders):
                self.app.frage_teilen(self, n, hier, woanders)
                return
            if wunsch == "offene":
                womit = hier
        if womit is not None:       # in der gewählten Reihenfolge; inzwischen Geschlossenes fällt weg
            zurueck, self.plaetze = [x for x in womit if x.blatt and x.blatt is not self][:n - len(felder)], []
        for x in zurueck:
            x.blatt.nimm(x)
        neu = [self.aktiv.nachbar() for _ in range(n - len(felder) - len(zurueck))]
        self.gefaehrten = []
        aktiv = self.aktiv
        alle = felder + zurueck
        if all(x in self.plaetze for x in alle):        # jedes zurück an seinen alten Platz
            alle.sort(key=self.plaetze.index)
        self.setze(alle + neu)
        self.nach_umbau(neu[0] if neu and (n == 2 or neu[0].frei) else aktiv)

    def nach_umbau(self, aktiv=None):
        felder = self.felder()
        for f in felder:
            f.kopf.set_visible(len(felder) > 1)
        if aktiv or self.aktiv not in felder:
            self.aktiv = aktiv or felder[0]
        self.aktiviere(self.aktiv)
        # Erst nach dem Umbau, sonst holt sich ein Feld ohne Platz die Tasten nicht
        self.app.nach(lambda: self.fenster and self.fenster.blatt is self and self.aktiv.vte.grab_focus())

    def aktiviere(self, feld):
        self.aktiv = feld
        viele = len(self.felder()) > 1
        for f in self.felder():
            c = f.get_style_context()
            (c.add_class if viele and f is feld else c.remove_class)("aktiv")
        self.neuer_titel()

    def nachbar(self, wohin):
        """Das Feld in dieser Richtung, das am nächsten liegt."""
        def mitte(f):
            a = f.get_allocation()
            x, y = f.translate_coordinates(self.grund, 0, 0) or (0, 0)
            return x + a.width / 2, y + a.height / 2
        x0, y0 = mitte(self.aktiv)
        aus = []
        for f in self.felder():
            x, y = mitte(f)
            vor, quer = {"links": (x0 - x, y - y0), "rechts": (x - x0, y - y0), "oben": (y0 - y, x - x0), "unten": (y - y0, x - x0)}[wohin]
            if f is not self.aktiv and vor > 20:
                aus.append((abs(quer) * 2 + vor, id(f), f))
        return min(aus)[2] if aus else None

    # ---- Reiterschild
    def neuer_titel(self):
        n = len(self.felder())
        haupt = self.aktiv if not self.aktiv.frei else next((x for x in self.felder() if not x.frei), self.aktiv)
        t = kurz = haupt.titel()
        if t.startswith(("/", "~/")):       # Auf dem Reiter genügt der letzte Ordner, der ganze Weg steht im Hinweis.
            kurz = t.rstrip("/").rsplit("/", 1)[-1] or "/"
        self.text.set_text(kurz + (f"  +{n - 1}" if n > 1 else ""))
        self.schildrahmen.set_tooltip_text(t)
        farbe = haupt.server["farbe"] if haupt.server else ""
        if getattr(self, "tupfer", None) != farbe:
            self.tupfer = farbe
            for k in self.farbtupfer.get_children():
                k.destroy()
            p = punkt(farbe) if farbe else zeichen()
            p.show()
            self.farbtupfer.add(p)
        if self.fenster and self.fenster.blatt is self:
            self.fenster.set_title(t)
            self.fenster.zeige_teiler(self)

    def schildmaus(self, _w, e):
        f = self.fenster
        if e.type == Gdk.EventType.BUTTON_PRESS and e.button == 2:
            f.schliesse_reiter(self)
            return True
        if e.type == Gdk.EventType.BUTTON_PRESS and e.button == 3:
            andere = [x for x in self.app.fensterliste() if x is not f]
            self.app.menue([("Als eigenes Fenster", lambda: f.blatt_als_fenster(self)) if f.buch.get_n_pages() > 1 else None,
                            *[(f"In das Fenster „{x.get_title()[:40]}“", lambda x=x: x.uebernimm(self)) for x in andere[:8]], "-",
                            ("Halbieren", lambda: self.ordne(2)) if len(self.felder()) < 2 else None, ("Vierteln", lambda: self.ordne(4)) if len(self.felder()) < 4 else None,
                            ("Wieder eins, der Rest wird zu Reitern", lambda: self.ordne(1)) if len(self.felder()) > 1 else None, "-",
                            ("Neuer Reiter hier", lambda: f.dazu(Blatt(self.app, self.aktiv.zwilling()), hinter=self)),
                            ("Reiter schließen", lambda: f.schliesse_reiter(self))], e)
            return True
        return False

    # ---- Ziehen und ablegen
    def ziel(self, x, y):
        """Auf welche Seite welchen Feldes zeigt die Maus?"""
        for f in self.felder():
            a = f.get_allocation()
            fx, fy = f.translate_coordinates(self.buehne, 0, 0)
            if fx <= x <= fx + a.width and fy <= y <= fy + a.height:
                u, v = (x - fx) / max(a.width, 1), (y - fy) / max(a.height, 1)
                seite = min((u, "links"), (1 - u, "rechts"), (v, "oben"), (1 - v, "unten"))[1]
                return f, seite, (fx, fy, a.width, a.height)
        return None

    def zieht(self, w, ctx, x, y, zeit):
        art = w.drag_dest_find_target(ctx, None)
        reiter = art and art.name() == REITERZIEL
        z = self.ziel(x, y)
        if not art or art.name() == "NONE" or not z or reiter and self.app.gezogen in (None, self):
            self.marke.hide()
            return False        # dann ist das Reiterbuch darunter zuständig
        if reiter:
            fx, fy, b, h = z[2]
            halb = {"links": (fx, fy, b // 2, h), "rechts": (fx + b // 2, fy, b // 2, h), "oben": (fx, fy, b, h // 2), "unten": (fx, fy + h // 2, b, h // 2)}[z[1]]
            self.marke.set_margin_start(halb[0])
            self.marke.set_margin_top(halb[1])
            self.marke.set_size_request(halb[2], halb[3])
            self.marke.show()
        Gdk.drag_status(ctx, Gdk.DragAction.MOVE if reiter else Gdk.DragAction.COPY, zeit)
        return True

    def faellt(self, w, ctx, x, y, zeit):
        art = w.drag_dest_find_target(ctx, None)
        if not art or art.name() == "NONE":
            return False
        if art.name() != REITERZIEL:
            w.drag_get_data(ctx, art, zeit)
            return True
        z, von = self.ziel(x, y), self.app.gezogen
        self.marke.hide()
        if not z or von in (None, self):
            return False
        # Erst wenn GTK mit dem Ziehen fertig ist, darf der Reiter aus seinem Fenster verschwinden.
        self.app.nach_dem_ziehen = lambda: self.nimm_auf(von, z[0], z[1])
        Gtk.drag_finish(ctx, True, False, zeit)
        return True

    def nimm_auf(self, von, feld, seite):
        """Legt alle Felder eines anderen Reiters neben ein Feld von hier."""
        if feld not in self.felder():
            feld = self.aktiv
        for f in von.felder():
            von.nimm(f)
            self.teile(feld, seite, f)
            feld, seite = f, "unten" if seite in ("links", "rechts") else "rechts"
        self.fenster.zeige(self)

    def kommt_an(self, _w, ctx, x, y, daten, _art, zeit):
        z = self.ziel(x, y)
        if z and daten.get_uris():
            z[0].nimm_dateien(daten.get_uris())
            z[0].vte.grab_focus()
        Gtk.drag_finish(ctx, True, False, zeit)

    # ---- Suche
    def suche(self):
        self.sucher.set_reveal_child(True)
        self.wort.grab_focus()

    def suche_zu(self):
        self.sucher.set_reveal_child(False)
        self.aktiv.vte.grab_focus()

    def suche_weiter(self, zurueck=True):
        """Neuestes zuerst: Im Terminal steht das Gesuchte meist kurz über der Eingabe."""
        t, v = self.wort.get_text(), self.aktiv.vte
        if not t:
            return
        v.search_set_regex(Vte.Regex.new_for_search(re.escape(t), -1, 0x00000008 | 0x00000400 | 0x00080000), 0)      # PCRE2_CASELESS dazu
        v.search_set_wrap_around(True)
        gefunden = v.search_find_previous() if zurueck else v.search_find_next()
        c = self.wort.get_style_context()
        (c.remove_class if gefunden else c.add_class)("nichts")

    def suchtaste(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            self.suche_zu()
        elif e.keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.suche_weiter(e.keyval == Gdk.KEY_Up)
        else:
            return False
        return True

    # ---- Server
    def serverleiste(self):
        """Die eigenen Server als Knöpfe unter den Reitern, wie Lesezeichen im Browser: ein Klick öffnet."""
        for k in self.leiste.get_children():
            k.destroy()
        alle = self.app.server
        an = self.app.werte["terminal.server"] and not (self.fenster and self.fenster.klein)      # Neben anderen Feldern ist der Platz knapp, Strg+Umschalt+S zeigt die Liste.
        self.leiste.set_no_show_all(not an)
        self.leiste.set_visible(an)
        if not an:
            return
        reihe = Gtk.Box(spacing=4)
        reihe.get_style_context().add_class("serverleiste")
        for p in self.app.plaetze:
            inhalt = Gtk.Box(spacing=6)
            inhalt.pack_start(teilbild({1: 1, 2: 2}.get(len(arbeitsplatz.felder(p["reiter"][0])), 4), 14, 10), False, False, 0)
            inhalt.pack_start(Gtk.Label(label=p["name"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=22), False, False, 0)
            b = knopf(inhalt, f"Arbeitsplatz „{p['name']}“ öffnen\nRechtsklick: mehr", lambda p=p: self.app.oeffne_platz(p, self.fenster), "server")
            b.connect("button-press-event", lambda _b, e, p=p: self.platzmaus(p, e))
            reihe.pack_start(b, False, False, 0)
        for i, s in enumerate(alle):
            inhalt = Gtk.Box(spacing=5)
            inhalt.pack_start(punkt(s["farbe"]), False, False, 0)
            inhalt.pack_start(Gtk.Label(label=s["name"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=22), False, False, 0)
            if i < 9:
                z = Gtk.Label(label=str(i + 1))
                z.get_style_context().add_class("ziffer")
                inhalt.pack_start(z, False, False, 0)
            b = knopf(inhalt, s["zusatz"] + (f"\nStartet dort: {server.klar(s['befehl'])[:200]}" if s["befehl"] else "") + (f"\nVon überall: Win+Strg+{i + 1}" if i < 9 else "") + "\nRechtsklick: mehr", lambda s=s: self.fenster.oeffne_server(s), "server")
            b.connect("button-press-event", lambda _b, e, s=s: self.servermaus(s, e))
            reihe.pack_start(b, False, False, 0)
        reihe.pack_start(knopf("+" if alle else "+ Server eintragen", "Server eintragen", lambda: self.app.server_dialog(self.fenster), "server"), False, False, 0)
        rolle = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL, hexpand=True)
        rolle.add(reihe)

        def rad(_w, e):
            ja, dx, dy = e.get_scroll_deltas()
            um = dx + dy if ja else {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.LEFT: -1}.get(e.direction, 1)
            a = rolle.get_hadjustment()
            a.set_value(a.get_value() + 60 * um)
            return True
        rolle.connect("scroll-event", rad)
        self.leiste.pack_start(rolle, True, True, 0)
        rolle.show_all()

    def platzmaus(self, p, e):
        if e.type != Gdk.EventType.BUTTON_PRESS or e.button != 3:
            return False
        f, app = self.fenster, self.app
        beginnt = app.werte["terminal.start"] == p["id"]
        app.menue([("Öffnen", lambda: app.oeffne_platz(p, f)), ("Als eigenes Fenster", lambda: app.platz_als_fenster(p)), "-",
                   ("Ändern …", lambda: app.platz_dialog(f, p["reiter"], p)),
                   ("Aufteilung von jetzt übernehmen …", lambda: app.platz_dialog(f, f.baeume(), p)),
                   ("Nicht mehr damit beginnen" if beginnt else "Neue Fenster damit beginnen", lambda: app.setze_wert("terminal.start", "eins" if beginnt else p["id"])), "-",
                   ("Entfernen", lambda: app.entferne_platz(f, p))], e)
        return True

    def servermaus(self, s, e):
        if e.type == Gdk.EventType.BUTTON_PRESS and e.button == 2:
            self.teile(self.aktiv, "rechts", Feld(self.app, s))
            return True
        if e.type == Gdk.EventType.BUTTON_PRESS and e.button == 3:
            f = self.fenster
            self.app.menue([("Als Reiter öffnen", lambda: f.oeffne_server(s)), ("Daneben öffnen", lambda: self.teile(self.aktiv, "rechts", Feld(self.app, s))),
                            ("Als eigenes Fenster", lambda: self.app.neues_fenster(Feld(self.app, s))), "-",
                            ("Ohne Passwort anmelden …", lambda: f.dazu(Blatt(self.app, Feld(self.app, befehl=server.schluesselbefehl(s))))),
                            ("Adresse kopieren", lambda: self.app.kopiere(server.adresse(s))), "-",
                            ("Weiter nach links", lambda: self.app.aendere_server(server.verschiebe, s["id"], -1)), ("Weiter nach rechts", lambda: self.app.aendere_server(server.verschiebe, s["id"], 1)),
                            ("Ändern …", lambda: self.app.server_dialog(f, s)) if s["quelle"] != "ssh" else None,
                            ("Entfernen", lambda: self.app.entferne_server(f, s)) if s["quelle"] != "ssh" else ("Ausblenden", lambda: self.app.aendere_server(server.entferne, s["id"])), "-",
                            *self.app.ordnermenue(f)], e)
            return True
        return False


class Fenster(Gtk.ApplicationWindow):
    RAND = 5
    klein = False               # teilt sich einen Reiter von „Dateien“ mit anderen Feldern
    gast, wirt = False, 0       # wirt: Nummer des Fensters von „Dateien“, in dem dieses hier als Reiter steckt

    def __init__(self, app, klasse=KLASSE):
        super().__init__(application=app, title="Terminal", decorated=False)
        self.app = app
        # Server bekommen eine eigene Klasse: So steht jeder als eigenes Programm in der Leiste.
        self.set_wmclass(klasse, klasse)
        self.set_icon_name("rastona-terminal")
        self.set_default_size(*app.groesse)
        self.get_style_context().add_class("rastona-terminal")
        self.buch = Gtk.Notebook(scrollable=True, show_border=False, group_name="rastona-terminal", can_focus=False)
        self.buch.connect("switch-page", self.gewechselt)
        self.buch.connect("page-added", self.seite_da)
        self.buch.connect("page-removed", self.seite_weg)
        self.buch.connect("create-window", self.herausgezogen)
        self.buch.connect_after("drag-begin", self.zieht_los)
        self.buch.connect_after("drag-end", self.zieht_aus)
        self.buch.connect("button-press-event", self.kopfmaus)
        self.buch.connect("size-allocate", lambda *_: self.reiterbreite())
        self.zuletzt = []
        self.breite_ = 0
        kopf = Gtk.Box(spacing=1)
        kopf.get_style_context().add_class("kopfknoepfe")
        self.teiler = {}
        for n, t in ((1, "Nur eins, der Rest wird zu Reitern (Strg+Umschalt+1)"), (2, "Halbieren (Strg+Umschalt+2)"), (4, "Vierteln (Strg+Umschalt+4)")):
            self.teiler[n] = knopf(teilbild(n), t, lambda n=n: self.blatt.ordne(n), "teiler")
            kopf.pack_start(self.teiler[n], False, False, 0)
        self.mehrknopf = knopf("⋯", "Mehr", self.mehr)
        kopf.pack_start(self.mehrknopf, False, False, 0)
        self.rahmenknoepfe = Gtk.Box(spacing=1)
        self.rahmenknoepfe.get_style_context().add_class("rahmenknoepfe")
        for t, h, tun, k in (("–", "Verkleinern", self.iconify, "klein"), (teilbild(1, 10, 9), "Vergrößern", self.gross, "gross"), ("×", "Schließen", self.close, "zu")):
            self.rahmenknoepfe.pack_start(knopf(t, h, tun, "rahmenknopf", k), False, False, 0)
        self.kopf = kopf
        kopf.show_all()
        self.rahmenknoepfe.show_all()
        self.zeige_teiler()
        self.buch.set_action_widget(kopf, Gtk.PackType.END)
        self.vorne = Gtk.Box()          # bleibt immer stehen: Ein Notebook gibt seinen Zusatz nicht wieder her
        self.vorne.show()
        self.buch.set_action_widget(self.vorne, Gtk.PackType.START)
        self.links = None
        self.setze_rahmenknoepfe()
        self.buch.set_margin_start(self.RAND)
        self.buch.set_margin_end(self.RAND)
        self.buch.set_margin_bottom(self.RAND)
        # Wie im Browser steht das Plus gleich hinter dem letzten Reiter. GTK hat dort keinen Platz für Knöpfe, deshalb liegt es darüber.
        self.plus = knopf("+", "Neuer Reiter (Strg+Umschalt+T)", self.neuer_reiter, "plus")
        self.plus.set_halign(Gtk.Align.START)
        self.plus.set_valign(Gtk.Align.START)
        self.plus.set_margin_top(7)
        lage = Gtk.Overlay()
        lage.add(self.buch)
        lage.add_overlay(self.plus)
        self.dazu_ = knopf("▾", "Ordner, Terminal oder Browser dazu", lambda: self.app.menue(self.mischmenue(), None, self.dazu_), "dazu")
        self.dazu_.set_halign(Gtk.Align.START)
        self.dazu_.set_valign(Gtk.Align.START)
        self.dazu_.set_margin_top(7)
        lage.add_overlay(self.dazu_)
        lage.show()
        self.plus.show_all()
        self.dazu_.show_all()
        self.add(lage)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("button-press-event", self.randmaus)
        self.connect("motion-notify-event", self.randzeiger)
        self.connect("key-press-event", self.taste)
        self.connect("delete-event", lambda *_: self.darf_nicht_zu())
        self.connect("window-state-event", self.zustand)
        self.connect("configure-event", lambda *_: self.app.merke_groesse(self))
        self.connect("notify::is-active", lambda *_: self.is_active() and self.vorn())
        self.buch.show()

    @property
    def blatt(self):
        return self.buch.get_nth_page(self.buch.get_current_page())

    def blaetter(self):
        return [self.buch.get_nth_page(i) for i in range(self.buch.get_n_pages())]

    def setze_rahmenknoepfe(self):
        """Rechts wie bei Windows oder links wie beim Mac; Schließen liegt immer außen."""
        links = design.WAHL.get("fenster.knoepfe") == "links"
        if links == self.links:
            return
        self.links, k = links, self.rahmenknoepfe
        if k.get_parent():
            k.get_parent().remove(k)
        klein, gross, zu = sorted(k.get_children(), key=lambda b: next(i for i, n in enumerate(("klein", "gross", "zu")) if b.get_style_context().has_class(n)))
        for i, b in enumerate((zu, klein, gross) if links else (klein, gross, zu)):
            k.reorder_child(b, i)
        if links:
            self.vorne.pack_start(k, False, False, 0)
        else:
            self.kopf.pack_end(k, False, False, 0)
        self.breite_ = 0
        self.app.nach(self.reiterbreite)

    def zeige_teiler(self, blatt=None):
        """Nur Knöpfe, die gerade etwas tun."""
        n = len(blatt.felder()) if blatt else 1
        for k, b in self.teiler.items():
            b.set_visible(n > 1 if k == 1 else n != k and n <= 4)

    def vorn(self):
        self.set_urgency_hint(False)
        self.app.reihenfolge = [self] + [f for f in self.app.reihenfolge if f is not self]

    # ---- Reiter
    def dazu(self, blatt, hinter=None, versatz=0, zeigen=True):
        platz = self.buch.page_num(hinter) + 1 + versatz if hinter else -1
        i = self.buch.insert_page(blatt, blatt.schildrahmen, platz)
        if zeigen:
            self.buch.set_current_page(i)
            blatt.aktiv.vte.grab_focus()
        return blatt

    def zeige(self, blatt):
        self.buch.set_current_page(self.buch.page_num(blatt))
        blatt.aktiv.vte.grab_focus()

    def neuer_reiter(self):
        self.dazu(Blatt(self.app, Feld(self.app, ordner=self.blatt.aktiv.wo() if self.blatt and not self.blatt.aktiv.server else None)))

    def mischmenue(self):
        return [("Terminal", self.neuer_reiter), ("Ordner", lambda: self.mische("ordner")), ("Browser", lambda: self.mische("browser")), "-",
                ("Terminal daneben", lambda: self.blatt.teile(self.blatt.aktiv, "rechts")), ("Ordner daneben", lambda: self.mische("daneben-ordner")),
                ("Browser daneben", lambda: self.mische("daneben-browser"))]

    def ordner(self):
        ort = (self.blatt.aktiv.wo() if not self.blatt.aktiv.server else None) or str(Path.home())
        return Gio.File.new_for_path(ort).get_uri()

    def mische(self, art):
        """Ordner und Browser kann nur „Dateien“ zeigen. Dort geht an derselben Stelle ein Fenster auf und nimmt alle Reiter von hier mit."""
        x, y = self.get_window().get_origin()[1:]
        f = self.get_scale_factor()
        werte = (nummer(self), art, self.ordner(), x * f, y * f, self.get_allocated_width() * f, self.get_allocated_height() * f)
        self.app.ruf_dateien("mische", *werte, sonst=lambda: subprocess.Popen([*rastona(), "dateien", "--mische", *map(str, werte)], start_new_session=True))

    def baeume(self):
        return [b.baum() for b in self.blaetter()]

    def oeffne_server(self, s):
        """Ein Feld, das noch auf eine Wahl wartet, nimmt den Server auf; sonst kommt ein neuer Reiter."""
        b = self.blatt
        frei = b and next((f for f in [b.aktiv, *b.felder()] if f.frei), None)
        if frei:
            frei.waehle(s)
            return
        self.dazu(Blatt(self.app, Feld(self.app, s)))

    def seite_da(self, buch, blatt, _i):
        buch.set_tab_reorderable(blatt, True)
        buch.set_tab_detachable(blatt, True)
        buch.child_set_property(blatt, "tab-expand", False)
        self.breite_ = 0
        self.app.nach(self.reiterbreite)
        self.app.nach(blatt.neuer_titel)

    def seite_weg(self, buch, blatt, _i):
        self.zuletzt = [b for b in self.zuletzt if b is not blatt]
        if buch.get_n_pages() == 0:
            self.app.nach(self.destroy)
            self.hide()
        self.breite_ = 0
        self.app.nach(self.reiterbreite)

    def gewechselt(self, _buch, blatt, _i):
        self.zuletzt = ([blatt] + [b for b in self.zuletzt if b is not blatt])[:20]
        self.set_title(blatt.aktiv.titel())
        self.zeige_teiler(blatt)
        self.app.nach(lambda: self.blatt is blatt and not self.app.gezogen and blatt.aktiv.vte.grab_focus())

    def reiterbreite(self):
        """Reiter sind gleich breit und werden schmaler, wenn viele da sind. Rechts bleibt immer etwas Platz zum Anfassen des Fensters."""
        n = self.buch.get_n_pages()
        if not n:
            return
        platz = self.buch.get_allocated_width() - self.kopf.get_preferred_width()[1] - self.vorne.get_preferred_width()[1] - 78
        b = max(64, min(190, platz // n - 22))
        if b != self.breite_:
            self.breite_ = b
            for s in self.blaetter():
                s.schildrahmen.set_size_request(b, -1)
        rechts = [t.translate_coordinates(self.buch, t.get_allocated_width(), 0)[0] for t in (s.schildrahmen for s in self.blaetter())
                  if t.get_mapped() and t.get_toplevel() is self]       # ein gezogenes Schild hängt an der Maus
        x = self.buch.get_allocated_width() - self.kopf.get_allocated_width() + 8
        if len(rechts) == n:        # sonst stehen Pfeile zum Blättern neben den Reitern, und das „+“ rückt dahinter
            x = min(max(rechts) + self.RAND + 10, x)
        if rechts and x != self.plus.get_margin_start():
            self.app.nach(lambda: (self.plus.set_margin_start(max(0, x)), self.dazu_.set_margin_start(max(0, x) + 32)))

    def schliesse_reiter(self, blatt):
        if any(f.arbeitet() for f in blatt.felder()) and not self.app.frage(self, "In diesem Reiter läuft noch etwas. Trotzdem schließen?", "Schließen"):
            return
        for f in blatt.felder():
            f.schliesse(False)

    def darf_nicht_zu(self):
        felder = [f for b in self.blaetter() for f in b.felder()]
        lebt = [f for f in felder if f.pid]
        if any(f.arbeitet() for f in felder) or len(lebt) > 1:
            text = f"Hier sind noch {len(lebt)} Terminals offen. Alle schließen?" if len(lebt) > 1 else "Hier läuft noch etwas. Trotzdem schließen?"
            if not self.app.frage(self, text, "Schließen"):
                if self.gast:
                    self.app.ruf_dateien("bleibt", nummer(self))
                return True
        for f in felder:
            f.beende()
        return False

    # ---- Herausnehmen und zurücklegen
    def mehrere(self):
        return self.buch.get_n_pages() > 1 or len(self.blatt.felder()) > 1

    def allein(self):
        return not self.mehrere()

    def als_reiter(self, feld):
        von = feld.blatt
        if len(von.felder()) > 1:
            von.nimm(feld)
            self.dazu(Blatt(self.app, feld), hinter=von)
        elif self.klein:
            self.app.ruf_dateien("alsreiter", nummer(self))

    def als_fenster(self, feld):
        if len(feld.blatt.felder()) == 1:
            self.blatt_als_fenster(feld.blatt)
            return
        feld.blatt.nimm(feld)
        self.app.neues_fenster(feld, neben=self)

    def blatt_als_fenster(self, blatt):
        if self.buch.get_n_pages() > 1:
            self.app.neues_fenster(blatt, neben=self)

    def uebernimm(self, blatt):
        """Holt einen Reiter aus einem anderen Fenster hierher."""
        von = blatt.fenster
        if von and von is not self:
            blatt.gefaehrten = []
            von.buch.detach_tab(blatt)
        self.dazu(blatt)
        self.present()

    def zurueck(self):
        """Legt alle Reiter dieses Fensters in das Fenster, das zuletzt vorn war."""
        ziel = self.app.anderes(self)
        for b in self.blaetter() if ziel else []:
            ziel.uebernimm(b)

    def zieht_los(self, _w, _ctx):
        self.app.gezogen = blatt = self.blatt
        self.app.nach_dem_ziehen = None
        # Der Reiter hängt jetzt an der Maus. Dahinter erscheint der vorige, damit man ihn dort zum Teilen ablegen kann.
        andere = [b for b in self.zuletzt + self.blaetter() if b is not blatt and b.get_parent() is self.buch]
        if andere:
            self.app.nach(lambda: self.app.gezogen is blatt and self.buch.set_current_page(self.buch.page_num(andere[0])))

    def zieht_aus(self, _w, _ctx):
        tun, blatt = self.app.nach_dem_ziehen, self.app.gezogen
        self.app.zuletzt_gezogen = blatt
        self.app.gezogen = self.app.nach_dem_ziehen = None
        self.app.nach(tun or (lambda: blatt and blatt.fenster and blatt.fenster.zeige(blatt)))

    def herausgezogen(self, _buch, blatt, x, y):
        """GTK fragt: Der Reiter wurde im Freien losgelassen, welches Fenster soll ihn bekommen?"""
        if self.buch.get_n_pages() < 2:
            return None
        f = Fenster(self.app, self.app.klasse_fuer(blatt.aktiv))
        f.stelle(x - 60, y - 16)
        f.show()
        self.app.nach(f.present)
        return f.buch

    def stelle(self, x, y):
        """Setzt ein neues Fenster an diesen Ort, aber nie halb hinter die Leiste."""
        g = self.get_display().get_monitor_at_point(int(x), int(y)).get_workarea()
        b, h = self.app.groesse
        self.move(max(g.x, min(int(x), g.x + g.width - b)), max(g.y, min(int(y), g.y + g.height - h)))

    # ---- Fensterrahmen
    def kopfmaus(self, _w, e):
        """Freie Stellen neben den Reitern bewegen das Fenster."""
        x, y = self.buch.translate_coordinates(self, 0, 0)
        ox, oy = e.window.get_origin()[1:]
        wx, wy = self.get_window().get_origin()[1:]
        px, py = ox + e.x - wx, oy + e.y - wy
        a = self.kopf.get_allocation()
        kx, _ky = self.kopf.translate_coordinates(self, 0, 0)
        if py > y + max(a.height, 34) + 4 or px >= kx or px < x + self.vorne.get_allocated_width():
            return False
        for b in self.blaetter():
            t = b.schildrahmen
            if t.get_mapped():
                tx, _ty = t.translate_coordinates(self, 0, 0)
                if tx - 12 <= px <= tx + t.get_allocated_width() + 12:
                    return False
        if e.type == Gdk.EventType._2BUTTON_PRESS and e.button == 1:
            self.gross()
        elif e.type == Gdk.EventType.BUTTON_PRESS and e.button == 1:
            self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time)
        elif e.type == Gdk.EventType.BUTTON_PRESS and e.button == 2:
            self.neuer_reiter()
        elif e.type == Gdk.EventType.BUTTON_PRESS and e.button == 3:
            self.mehr(e)
        return True

    def kante(self, e):
        if self.is_maximized() or e.window is not self.get_window():
            return None
        b, h, r = self.get_allocated_width(), self.get_allocated_height(), self.RAND
        l, re_, o, u = e.x < r, e.x >= b - r, e.y < r, e.y >= h - r
        if not (l or re_ or o or u):
            return None
        l, re_, o, u = e.x < 14, e.x >= b - 14, e.y < 14, e.y >= h - 14
        k = ("NORTH" if o else "SOUTH" if u else "") + ("_" if (o or u) and (l or re_) else "") + ("WEST" if l else "EAST" if re_ else "")
        return k or None

    def randmaus(self, _w, e):
        k = self.kante(e)
        if k and e.button == 1:
            self.begin_resize_drag(getattr(Gdk.WindowEdge, k), e.button, int(e.x_root), int(e.y_root), e.time)
            return True
        return False

    def randzeiger(self, _w, e):
        if e.window is not self.get_window():
            return False
        k = self.kante(e)
        name = {"NORTH": "n", "SOUTH": "s", "WEST": "w", "EAST": "e", "NORTH_WEST": "nw", "NORTH_EAST": "ne", "SOUTH_WEST": "sw", "SOUTH_EAST": "se"}.get(k)
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name + "-resize") if name else None)
        return False

    def gross(self):
        self.unmaximize() if self.is_maximized() else self.maximize()

    def zustand(self, _w, e):
        voll = bool(e.new_window_state & (Gdk.WindowState.MAXIMIZED | Gdk.WindowState.FULLSCREEN))
        self.vollbild = bool(e.new_window_state & Gdk.WindowState.FULLSCREEN)
        for setze in (self.buch.set_margin_start, self.buch.set_margin_end, self.buch.set_margin_bottom):
            setze(0 if voll else self.RAND)
        return False

    vollbild = False

    # ---- Menüs
    def mehr(self, e=None):
        schmal = self.app.werte["terminal.server"]
        self.app.menue([("Arbeitsplatz speichern …", lambda: self.app.platz_dialog(self, self.baeume())),
                        *[(f"Arbeitsplatz „{p['name']}“", lambda p=p: self.app.oeffne_platz(p, self)) for p in self.app.plaetze[:9]], "-",
                        ("Neues Fenster", self.app.neues), ("Ordner als Reiter dazu", lambda: self.mische("ordner")), ("Browser als Reiter dazu", lambda: self.mische("browser")), "-",
                        ("Als eigenes Fenster", lambda: self.als_fenster(self.blatt.aktiv)) if self.mehrere() else None,
                        ("Zurück als Reiter in das andere Fenster", self.zurueck) if self.app.anderes(self) else None, "-",
                        ("Letzte Ausgabe kopieren", lambda: self.blatt.aktiv.kopiere_ausgabe()), ("Suchen …", lambda: self.blatt.suche()), ("Schrift größer", lambda: self.app.zoome(1)), ("Schrift kleiner", lambda: self.app.zoome(-1)), "-",
                        ("Server eintragen …", lambda: self.app.server_dialog(self)),
                        ("Serverleiste ausblenden" if schmal else "Serverleiste zeigen", lambda: self.app.setze_wert("terminal.server", not schmal)),
                        ("Ausgeblendete Server zeigen", lambda: self.app.aendere_server(server.zeige_alle)) if server.lies()["weg"] and not server.ordner() else None, *self.app.ordnermenue(self), "-",
                        ("Alle Tasten", lambda: self.app.zeige_tasten(self))], e, self.mehrknopf)

    def serverliste(self):
        if not self.app.server:
            self.app.server_dialog(self)
            return
        self.app.menue([(f"_{i + 1}  {s['name']}" if i < 9 else s["name"], lambda s=s: self.oeffne_server(s), i < 9) for i, s in enumerate(self.app.server)]
                       + ["-", ("Server eintragen …", lambda: self.app.server_dialog(self)), *self.app.ordnermenue(self)], None, self.blatt.leiste if self.blatt.leiste.get_visible() else self.mehrknopf)

    # ---- Tasten
    def taste(self, _w, e):
        if self.blatt is None:
            return False
        m = e.state & Gtk.accelerator_get_default_mod_mask()
        strg, um, alt = Gdk.ModifierType.CONTROL_MASK, Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK
        # Was ohne Umschalt auf der Taste steht: Sonst hieße Umschalt+2 je nach Tastatur anders.
        ja, k, *_ = Gdk.Keymap.get_for_display(self.get_display()).translate_keyboard_state(e.hardware_keycode, Gdk.ModifierType(0), e.group)
        n = Gdk.keyval_name(k if ja else e.keyval) or ""
        n = {"KP_Add": "plus", "KP_Subtract": "minus", "KP_0": "0", "equal": "plus", "Page_Up": "Prior", "Page_Down": "Next"}.get(n, n)
        b, feld = self.blatt, self.blatt.aktiv
        pfeil = {"Left": "links", "Right": "rechts", "Up": "oben", "Down": "unten"}.get(n)
        if m == strg | um:
            tun = {"t": self.neuer_reiter, "n": self.app.neues, "w": feld.schliesse, "c": feld.kopiere, "a": feld.kopiere_ausgabe, "v": feld.vte.paste_clipboard, "f": b.suche,
                   "o": lambda: self.als_fenster(feld) if self.mehrere() else self.zurueck(), "s": self.serverliste, "plus": lambda: self.app.zoome(1),
                   "e": lambda: self.mische("ordner"), "b": lambda: self.mische("browser"), "1": lambda: b.ordne(1), "2": lambda: b.ordne(2), "4": lambda: b.ordne(4), "Tab": lambda: self.blaettere(-1), "ISO_Left_Tab": lambda: self.blaettere(-1),
                   "Prior": lambda: self.schiebe(-1), "Next": lambda: self.schiebe(1)}.get(n)
            if pfeil:
                def tun():
                    b.teile(feld, pfeil)
        elif m == strg:
            tun = {"Tab": lambda: self.blaettere(1), "Prior": lambda: self.blaettere(-1), "Next": lambda: self.blaettere(1), "plus": lambda: self.app.zoome(1),
                   "minus": lambda: self.app.zoome(-1), "0": lambda: self.app.zoome(0)}.get(n)
        elif m == alt and pfeil:
            ziel = b.nachbar(pfeil)
            tun = ziel and ziel.vte.grab_focus      # ohne Nachbarn gehört die Taste dem Programm im Terminal
            if not ziel and self.klein:
                def tun():
                    self.app.ruf_dateien("nachbar", nummer(self), pfeil)
        elif m == alt and n in "123456789" and n and int(n) <= self.buch.get_n_pages() > 1:
            def tun():
                self.buch.set_current_page(int(n) - 1)
        elif m == 0 and n == "F11":
            tun = self.unfullscreen if self.vollbild else self.fullscreen
        else:
            tun = None
        if tun:
            tun()
            return True
        # Alles andere bekommt zuerst das Terminal, nicht die Tastensteuerung von GTK.
        return False

    def blaettere(self, um):
        self.buch.set_current_page((self.buch.get_current_page() + um) % self.buch.get_n_pages())

    def schiebe(self, um):
        self.buch.reorder_child(self.blatt, max(0, min(self.buch.get_n_pages() - 1, self.buch.get_current_page() + um)))


class Gastfenster(Fenster):
    """Ein Fenster mit genau einem Blatt, das als Reiter in „Dateien“ steckt. Um Reiter, Rahmen und Platz kümmert sich dort der Wirt."""
    RAND, gast = 0, True

    def __init__(self, app, wirt):
        super().__init__(app)
        self.wirt = wirt
        self.get_style_context().add_class("gast")
        self.buch.set_show_tabs(False)
        for w in (self.plus, self.dazu_):
            w.set_no_show_all(True)
            w.hide()
        # Die Fensterverwaltung soll es nie sehen; bis der Wirt es holt, liegt es weit außerhalb.
        self.realize()
        self.get_window().set_override_redirect(True)
        self.move(-9000, -9000)

    def dazu(self, blatt, hinter=None, versatz=0, zeigen=True):
        if self.buch.get_n_pages():
            f = self.app.mach_gast(blatt, self.wirt)
            self.app.ruf_dateien("kommt", self.wirt, nummer(self), nummer(f) if zeigen else "", nummer(f))
            return blatt
        return super().dazu(blatt)

    def reiterbreite(self):
        pass

    def mehrere(self):
        return True

    def mische(self, art):
        self.app.ruf_dateien("dazu", nummer(self), art, self.ordner())

    def blatt_als_fenster(self, blatt):
        self.app.neues_fenster(blatt).stelle(*(v + 48 for v in self.get_window().get_origin()[1:]))

    def blaettere(self, um):
        self.app.ruf_dateien("weiter", nummer(self), um)

    def schiebe(self, um):
        self.app.ruf_dateien("schiebe", nummer(self), um)

    def serverliste(self):
        if self.app.server and not self.blatt.leiste.get_visible():
            self.mehrknopf = self.buch
        super().serverliste()

    def kopfmaus(self, _w, _e):
        return False

    def kante(self, _e):
        return None

    def gross(self):
        pass

    def zustand(self, _w, _e):
        return False


class Terminal(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=KENNUNG, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.gezogen = self.zuletzt_gezogen = self.nach_dem_ziehen = None
        self.reihenfolge, self.server, self.werte, self.farben = [], [], {}, {}
        self.groesse = (960, 600)
        self.serverordner = self.ordnerwache = None
        self.plaetze = []

    # ---- Gäste in „Dateien“
    def ruf_dateien(self, was, *werte, sonst=None):
        rufe(DATEIEN, DATEIENPFAD, was, *werte, sonst=sonst)

    def mach_gast(self, blatt, wirt):
        """Steckt ein Blatt in ein Fenster, das „Dateien“ sich holen kann. Die Shell merkt davon nichts."""
        von = blatt.fenster
        f = Gastfenster(self, wirt)
        if von:
            blatt.gefaehrten = []
            von.buch.detach_tab(blatt)
        f.dazu(blatt)
        f.show()
        return f

    def finde(self, nr):
        return next((f for f in self.reihenfolge if f.blatt and nummer(f) == int(nr)), None)

    def tue(self, was, w):
        """Aufträge von „Dateien“, siehe gaeste.py."""
        if was == "neu" and len(w) == 2:
            f = self.mach_gast(Blatt(self, Feld(self, ordner=w[1] or None)), 0)
            self.ruf_dateien("da", w[0], nummer(f))
            return
        if was == "setup" and len(w) == 4:        # ein Terminal in einem Fenster von „Dateien“, siehe setups.konsolen()
            f = setups.eintrag(w[1], w[2])
            baeume = setups.konsolen(f) if f and f["art"] == "dateien" else []
            i = int(w[3]) if w[3].isdigit() else 0
            f = self.mach_gast(self.blatt_aus(baeume[i]) if i < len(baeume) else Blatt(self, Feld(self)), 0)
            self.ruf_dateien("da", w[0], nummer(f))
            return
        if was == "zwilling" and len(w) == 2:
            von = self.finde(w[1])
            f = self.mach_gast(Blatt(self, von.blatt.aktiv.nachbar() if von else Feld(self)), 0)
            self.ruf_dateien("da", w[0], nummer(f))
            return
        if was in ("hinein", "gezogen"):
            von = self.finde(w[0]) if was == "hinein" else None
            blaetter = von.blaetter() if von else [self.zuletzt_gezogen] if self.zuletzt_gezogen and self.zuletzt_gezogen.fenster else []
            vorn = von.blatt if von else blaetter and blaetter[0]
            gaeste = [(b, self.mach_gast(b, int(w[1] if von else w[0]))) for b in blaetter]
            if gaeste:
                self.ruf_dateien("kommt", w[1] if von else w[0], w[2] if von else "hinten", next(nummer(f) for b, f in gaeste if b is vorn) if not von or w[2] != "vorn" else "",
                                 *(nummer(f) for _, f in gaeste))
            return
        f = self.finde(w[0]) if w else None
        if not f:
            return
        if was == "wirt":
            f.wirt = int(w[1])
        elif was == "heraus":
            ziel = self.finde(w[3])
            if ziel and not ziel.gast:
                ziel.uebernimm(f.blatt)
            else:
                s = f.get_scale_factor()
                neu = self.neues_fenster(f.blatt)
                neu.stelle(int(w[1]) / s, int(w[2]) / s)
                # Der Auftrag kam von außen. Ohne Zeitangabe hielte die Fensterverwaltung das neue Fenster für aufdringlich und gäbe ihm keine Tasten.
                neu.present_with_time(GdkX11.x11_get_server_time(neu.get_window()))
        elif was == "dateien":
            f.blatt.aktiv.nimm_dateien(w[1:])
        elif was == "feld":
            f.klein = w[1] == "1"
            f.blatt.serverleiste()
        elif was == "tue" and w[1] == "zu":
            f.schliesse_reiter(f.blatt)
        elif was == "tue" and w[1] in ("1", "2", "4"):
            f.blatt.ordne(int(w[1]))

    def ohne_wirt(self, *_):
        """„Dateien“ ist weg, ohne sich zu verabschieden. Kein Terminal soll damit verschwinden: Jedes bekommt wieder ein eigenes Fenster."""
        for f in [f for f in self.reihenfolge if f.gast and f.blatt]:
            self.neues_fenster(f.blatt)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_prgname(KLASSE)
        self.stand = design.ordner() / "terminal.json"
        try:
            b, h = json.loads(self.stand.read_text("utf-8"))
            self.groesse = (max(420, min(int(b), 4000)), max(260, min(int(h), 3000)))
        except (OSError, ValueError, TypeError, RecursionError):
            pass
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.lies_werte()
        self.lies_server()
        self.wachen, self.uhren = [], {}
        for o, name, tun in ((einstellungen.ordner(), "einstellungen.json", self.neu_malen), (einstellungen.ordner(), "server.json", self.lies_server), (einstellungen.ordner(), arbeitsplatz.datei().name, self.lies_server), (server.ssh_ordner(), "config", self.lies_server)):
            if o == einstellungen.ordner():
                o.mkdir(parents=True, exist_ok=True)
            if o.is_dir():
                w = Gio.File.new_for_path(str(o)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                w.connect("changed", lambda _m, a, b, _e, name=name, tun=tun: any(x and x.get_basename() == name for x in (a, b)) and self.bald(tun))
                self.wachen.append(w)

        def ruf(_b, _s, _o, _i, was, werte, antwort):
            if was == "Stand":
                antwort.return_value(GLib.Variant("(s)", (json.dumps(self.stand_aller()),)))
                return
            antwort.return_value(None)
            self.nach(lambda w=werte.unpack(): self.tue(*w))
        self.get_dbus_connection().register_object(GASTPFAD, Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{KENNUNG}">{TUEXML}{STANDXML}</interface></node>').interfaces[0], ruf, None, None)
        Gio.bus_watch_name_on_connection(self.get_dbus_connection(), DATEIEN, Gio.BusNameWatcherFlags.NONE, None, self.ohne_wirt)
        GLib.timeout_add(700, self.puls)

    def stand_aller(self):
        """Für Setups: Fensternummer -> Reiter. Auch Gäste stehen darin; wo sie stecken, weiß „Dateien“."""
        for f in self.reihenfolge:
            for b in f.blaetter():
                for x in b.felder():
                    x.pruefe_programm()
        return {str(nummer(f)): {"reiter": [b.baum(Feld.stand) for b in f.blaetter()], "aktuell": f.buch.get_current_page()} for f in self.reihenfolge if f.blatt and f.get_window()}

    def aus_setup(self, id, marke):
        """Öffnet ein Fenster so, wie ein Setup es sich gemerkt hat. An der Marke erkennt die Oberfläche es wieder und legt es an seinen Platz."""
        s = setups.eintrag(id, marke)
        if not s or s["art"] != "terminal":
            return False
        platz = s["klasse"].removeprefix(server.VORNE)
        platz = platz if arbeitsplatz.KENNUNG.fullmatch(platz) else ""
        erstes, *rest = [self.blatt_aus(b, platz) for b in s["reiter"]]
        f = Fenster(self, server.VORNE + platz if platz else self.klasse_fuer(erstes.aktiv))
        f.set_role(setups.ROLLE + marke)
        self.melde_an(f)
        f.dazu(erstes)
        alle = [erstes, *(f.dazu(b, zeigen=False) for b in rest)]
        f.zeige(alle[s["aktuell"]])
        self.zeige_vorn(f)
        return True

    def puls(self):
        """Der Reiter heißt nach dem Programm, das darin läuft. VTE meldet das nicht, also sieht Rastona nach."""
        for f in self.reihenfolge:
            for b in f.blaetter():
                for x in b.felder():
                    x.pruefe_programm()
        return True

    def nach(self, tun):
        """Gleich danach, wenn GTK mit dem laufenden Ereignis fertig ist."""
        def los():
            tun()
            return False
        GLib.idle_add(los)

    def bald(self, tun):
        """Fasst mehrere Meldungen über dieselbe Datei zusammen."""
        if tun in self.uhren:
            GLib.source_remove(self.uhren[tun])

        def los():
            del self.uhren[tun]
            tun()
            return False
        self.uhren[tun] = GLib.timeout_add(200, los)

    # ---- Aufruf
    def do_command_line(self, zeile):
        a = zeile.get_arguments()[1:]
        ort = zeile.get_cwd() or str(Path.home())
        if a[:1] == ["--gast"] and len(a) > 2:
            self.tue(a[1], a[2:])
            return 0
        s, feld = None, None
        if a[:1] == ["--neuer-server"]:
            f = self.reihenfolge[0] if self.reihenfolge else self.neues_fenster()
            f.present()
            self.server_dialog(f)
            return 0
        if a[:1] == ["--setup"] and len(a) == 3:
            if not self.aus_setup(a[1], a[2]) and not self.reihenfolge:
                self.neues_fenster()
            return 0
        if a[:1] == ["--arbeitsplatz"] and len(a) == 2:
            p = arbeitsplatz.finde(a[1])
            if p:
                self.oeffne_platz(p)
                return 0
            print(f"Diesen Arbeitsplatz gibt es nicht: {a[1]}", file=sys.stderr)
            if not self.reihenfolge:
                self.neues_fenster()
            return 1
        if not a:
            self.neues_nach_wunsch(ort)
            return 0
        if a[:1] == ["--server"] and len(a) == 2:
            s = server.finde(a[1])
            if not s:
                zeile.printerr_literal(f"Diesen Server gibt es nicht: {a[1]}\n") if hasattr(zeile, "printerr_literal") else print(f"Diesen Server gibt es nicht: {a[1]}", file=sys.stderr)
                if not self.reihenfolge:
                    self.neues_fenster()
                return 1
            feld = Feld(self, s)
        elif a[:1] in (["--"], ["-e"]) and len(a) > 1:
            feld = Feld(self, ordner=ort, befehl=a[1:])
        elif a:
            ort = os.path.join(ort, os.path.expanduser(a[0]))
        self.neues_fenster(feld or Feld(self, ordner=ort))
        return 0

    # ---- Fenster
    def fensterliste(self):
        return [f for f in self.reihenfolge if f.buch.get_n_pages() and not f.gast]

    def anderes(self, fenster):
        return next((f for f in self.fensterliste() if f is not fenster), None)

    @staticmethod
    def klasse_fuer(feld):
        return server.VORNE + feld.server["id"] if feld.server else KLASSE

    def melde_an(self, f):
        self.reihenfolge.insert(0, f)
        f.connect("destroy", lambda *_: self.reihenfolge.remove(f) if f in self.reihenfolge else None)

    def neues_fenster(self, was=None, neben=None):
        """was: ein Feld oder ein ganzes Blatt, sonst ein neues Terminal"""
        if was is None:
            f0 = self.reihenfolge[0] if self.reihenfolge else None
            was = Feld(self, ordner=f0.blatt.aktiv.wo() if f0 and f0.blatt and not f0.blatt.aktiv.server else None)
        f = Fenster(self, self.klasse_fuer(was.aktiv if isinstance(was, Blatt) else was))
        self.melde_an(f)
        if neben:
            x, y = neben.get_position()
            f.stelle(x + 48, y + 48)
        if isinstance(was, Blatt):
            f.uebernimm(was)
        else:
            f.dazu(Blatt(self, was))
        self.zeige_vorn(f)
        return f

    def zeige_vorn(self, f):
        zeit = Gtk.get_current_event_time()
        f.present_with_time(zeit or Gdk.CURRENT_TIME)
        if not zeit:        # von außen bestellt, nicht mit einem Klick oder einer Taste hier im Terminal
            self.nach(lambda: nach_vorn(f))

    def do_window_added(self, f):
        Gtk.Application.do_window_added(self, f)
        if isinstance(f, Fenster) and f not in self.reihenfolge:
            self.reihenfolge.insert(0, f)
            f.connect("destroy", lambda *_: self.reihenfolge.remove(f) if f in self.reihenfolge else None)

    def merke_groesse(self, f):
        """Angedockte und bildschirmfüllende Fenster zählen nicht als Wunschgröße."""
        if f.gast or f.is_maximized() or f.vollbild:
            return
        g = f.get_display().get_monitor_at_window(f.get_window()).get_workarea() if f.get_window() else None
        neu = tuple(f.get_size())
        if g and neu[1] < g.height / 2 - 20 or g and g.height / 2 + 20 < neu[1] < g.height - 60:
            if neu != self.groesse:
                self.groesse = neu
                self.bald(self.schreibe_groesse)

    def schreibe_groesse(self):
        try:
            design.schreibe(self.stand, json.dumps(self.groesse))
        except OSError:
            pass

    def vergiss(self, feld):
        for f in self.reihenfolge:
            for b in f.blaetter():
                b.gefaehrten = [x for x in b.gefaehrten if x is not feld]
                b.plaetze = [x for x in b.plaetze if x is not feld]

    # ---- Werte und Farben
    def lies_werte(self):
        e = einstellungen.Einstellungen()
        g = regelung.gueltige(e["system"])
        self.werte = {k: g.get(k, o["vor"]) for k, o in regelung.OPTIONEN.items() if k.startswith("terminal.") or k == "schrift.fest"}
        alle = skins.alle_skins()
        design.waehle(skins.bedienung(e, alle))
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        c = dateiverwalter.farben(s)
        grund_, text = c["karte"], c["text"]
        if self.werte["terminal.farben"] == "dunkel" and not s["dunkel"]:
            grund_, text = "#1b1f27", "#e6e9ef"
        dunkel = skins.helligkeit(grund_) < .3
        self.farben = {**c, "feldgrund": grund_, "feldtext": text, "palette": [skins.abgesetzt(x, grund_, 1.6 if i == 0 else 4.5) for i, x in enumerate(PALETTE[dunkel].split())],
                       "zeiger": skins.abgesetzt(c["akzent"], grund_, 3), "marke": skins.getoent(grund_, c["akzent"], .35, text),
                       "kante": skins.misch(c["rahmen"], text if s["dunkel"] else c["text"], .22)}
        r = dateiverwalter.ecken(s)
        k = max(r - 4, 3)
        ampel = self.ampelstil(self.farben) if s["werte"]["knopfstil"] == "ampel" else ""
        zettel = {"background": c["akzent"], "color": c["akzenttext"], "padding": "8px 16px", "border-radius": f"{k}px", "font-weight": "bold"}
        zettel = ".rastona-terminal .zettel {" + "".join(f"{w}:{x};" for w, x in zettel.items()) + "}"
        self.css.load_from_data((self.stil(self.farben, r, k) + ampel + zettel).encode())
        for f in self.reihenfolge:
            f.setze_rahmenknoepfe()

    @staticmethod
    def ampelstil(c):
        """Fensterknöpfe als bunte Punkte; das Zeichen erscheint unter der Maus."""
        w = ".rastona-terminal"
        aus = f'''
{w} .rahmenknoepfe {{ padding: 0 7px; }}
{w} button.rahmenknopf {{ min-width: 14px; min-height: 14px; margin: 9px 3px; border-radius: 50%; }}
{w} button.rahmenknopf label {{ font-size: 11px; font-weight: bold; margin: -6px 0; }}
{w} button.rahmenknopf .teil {{ border-color: #1c1c1e; margin: 0 1px; }}
{w} button.rahmenknopf > * {{ opacity: 0; color: #1c1c1e; }}
{w} .rahmenknoepfe:hover button.rahmenknopf > *, {w} button.rahmenknopf:hover > * {{ opacity: 1; }}
'''
        for name, ton in zip(("zu", "klein", "gross"), design.AMPEL.values()):
            aus += (f"{w} button.rahmenknopf.{name}, {w} button.rahmenknopf.{name}:hover {{ background: {ton}; }}\n"
                    f"{w} button.rahmenknopf.{name}:backdrop {{ background: {skins.misch(c['rahmen'], c['text'], .22)}; }}\n")
        return aus

    def stil(self, c, r, k):
        w = ".rastona-terminal"
        return f'''
window{w} {{ background-color: {c["rahmen"]}; background-image: linear-gradient(to bottom, alpha({c["akzent"]}, {.16 if skins.helligkeit(c["rahmen"]) < .3 else .12}), alpha({c["akzent"]}, 0) 190px); color: {c["text"]}; border: 1px solid {c["kante"]}; }}
window{w}.maximized, window{w}.fullscreen, window{w}.gast {{ border: none; }}
{w} notebook, {w} notebook > stack, {w} notebook > header, {w} notebook > header > tabs {{ background: none; border: none; box-shadow: none; margin: 0; padding: 0; }}
{w} notebook > header {{ padding: 6px 0 0 5px; }}
{w} notebook > header > tabs > tab {{ min-height: 32px; min-width: 0; padding: 0 5px 0 11px; margin: 0 4px 6px 0; border: 1px solid transparent; border-radius: {k + 1}px;
    background: alpha({c["text"]}, .035); color: {c["neben"]}; box-shadow: none; outline: none; }}
{w} notebook > header > tabs > tab:hover {{ background: alpha({c["text"]}, .1); }}
{w} notebook > header > tabs > tab:checked {{ background-color: {c["karte"]}; background-image: linear-gradient({c["akzent"]}, {c["akzent"]}); background-size: 26px 3px; background-position: center bottom; background-repeat: no-repeat;
    border-color: {c["linie"]}; color: {c["text"]}; }}
{w} notebook > header > tabs > tab label.zeichen {{ font-family: monospace; font-size: 8px; font-weight: bold; min-width: 14px; min-height: 11px; padding: 0; border: 1px solid; border-radius: 3px; }}
{w} notebook > header > tabs > tab:checked label.zeichen {{ color: {c["akzentwort"]}; }}
.reiterschild {{ background: {c["karte"]}; color: {c["text"]}; padding: 8px 10px; border-top: 2px solid {c["akzent"]}; }}
.reiterschild button {{ background: none; border: none; box-shadow: none; min-width: 20px; min-height: 20px; padding: 0; color: {c["neben"]}; }}
{w} .reiterschild {{ background: none; color: inherit; padding: 0; border: none; }}
{w} notebook > header > tabs > tab label {{ color: inherit; }}
{w} notebook > header > tabs > tab:checked label {{ font-weight: bold; }}
{w} notebook > header > tabs > arrow {{ color: {c["text"]}; min-width: 18px; }}
{w} button.flach {{ background: none; border: none; box-shadow: none; text-shadow: none; min-width: 32px; min-height: 28px; padding: 0; margin: 0; border-radius: {k}px; color: {c["text"]}; outline: none; }}
{w} button.flach label {{ color: inherit; }}
{w} button.flach:hover {{ background: {c["hauch"]}; }}
{w} button.flach:active {{ background: {c["druck"]}; }}
{w} button.plus label {{ font-size: 17px; }}
{w} button.dazu {{ min-width: 22px; color: {c["neben"]}; }}
{w} button.mini {{ min-width: 20px; min-height: 20px; color: {c["neben"]}; }}
{w} button.rahmenknopf {{ min-width: 38px; }}
{w} button.rahmenknopf label {{ font-size: 16px; }}
{w} .kopfknoepfe .rahmenknoepfe {{ margin-left: 10px; }}
{w} button.zu:hover {{ background: #c42b1c; color: #ffffff; }}
{w} .teil {{ border: 1px solid {c["text"]}; margin: 0; }}
{w} .kopfknoepfe {{ padding: 0 3px 6px 46px; }}
{w} .serverleiste {{ background: {c["karte"]}; padding: 5px 7px; }}
{w} button.server {{ min-height: 25px; padding: 0 9px; background: {c["kartenhauch"]}; }}
{w} button.server:hover {{ background: {c["wahl"]}; }}
{w} .auswahlgrund {{ background: {c["feldgrund"]}; color: {c["feldtext"]}; }}
{w} button.auswahl {{ min-height: 34px; padding: 0 12px; background: {skins.misch(c["feldgrund"], c["feldtext"], .07)}; color: {c["feldtext"]}; }}
{w} button.auswahl:hover {{ background: {skins.misch(c["feldgrund"], c["feldtext"], .16)}; }}
{w} .ziffer {{ color: {c["neben"]}; font-size: 11px; }}
{w} .punkt {{ font-size: 11px; }}
{w} .buehne, {w} .feld {{ background: {c["feldgrund"]}; }}
{w} .feld vte-terminal, {w} vte-terminal {{ padding: 4px 6px; }}
{w} paned > separator {{ background: {c["rahmen"]}; background-image: none; min-width: 8px; min-height: 8px; margin: 0; padding: 0; border: none; box-shadow: none; }}
{w} paned > separator:hover {{ background: {c["akzent"]}; }}
{w} paned > .feld {{ border: 1px solid {c["linie"]}; border-radius: 3px; }}
{w} paned > .feld.aktiv {{ border-color: {c["akzent"]}; box-shadow: 0 0 0 1px {c["akzent"]}; }}
{w} .feldkopf {{ min-height: 26px; background: {skins.misch(c["feldgrund"], c["feldtext"], .07)}; color: {skins.misch(c["feldgrund"], c["feldtext"], .7)}; padding: 1px 4px 1px 9px; font-size: 12px; }}
{w} .feldkopf label, {w} .feldkopf button.mini {{ color: inherit; }}
{w} .aktiv .feldkopf {{ background: {c["akzent"]}; color: {c["akzenttext"]}; font-weight: bold; }}
{w} .ablage {{ background: alpha({c["akzent"]}, .35); border: 2px solid {c["akzent"]}; border-radius: {k}px; }}
{w} .sucher {{ background: {c["rahmen"]}; padding: 6px; }}
{w} entry {{ background: {c["feld"]}; color: {c["text"]}; border: 1px solid {c["linie"]}; border-radius: {k}px; min-height: 30px; padding: 0 10px; box-shadow: none; caret-color: {c["akzentwort"]}; }}
{w} entry:focus {{ border-color: {c["akzent"]}; }}
{w} entry.nichts {{ border-color: #e5484d; }}
{w} scrollbar {{ background: {c["feldgrund"]}; border: none; }}
{w} scrollbar trough {{ background: none; border: none; }}
{w} scrollbar slider {{ background: alpha({c["feldtext"]}, .28); border-radius: 8px; border: 2px solid transparent; min-width: 5px; min-height: 24px; }}
{w} scrollbar slider:hover {{ background: alpha({c["feldtext"]}, .5); background-clip: padding-box; }}
dialog{w} > box, {w} .kasten {{ background: {c["rahmen"]}; }}
{w} .kasten {{ padding: 18px; color: {c["text"]}; }}
{w} .kasten .gross {{ font-size: 17px; font-weight: bold; }}
{w} .kasten .leise {{ color: {c["neben"]}; }}
{w} .kasten .fehler {{ color: {skins.abgesetzt("#e5484d", c["rahmen"], 4.5)}; }}
{w} .kasten button {{ background: {c["druck"]}; background-image: none; color: {c["text"]}; border: none; box-shadow: none; text-shadow: none; border-radius: {k}px; min-height: 32px; padding: 0 16px; }}
{w} .kasten button label {{ color: inherit; }}
{w} .kasten button:focus {{ box-shadow: inset 0 0 0 2px {c["akzentwort"]}; }}
{w} .kasten button.weg {{ padding: 9px 14px; }}
{w} .kasten button.weg:hover {{ background: {c["wahl"]}; }}
{w} .kasten .fett {{ font-weight: bold; }}
{w} .kasten .ort {{ color: {c["akzentwort"]}; font-weight: bold; }}
{w} .kasten checkbutton {{ padding: 4px 2px; color: {c["text"]}; }}
{w} .kasten label.zeichen {{ font-family: monospace; font-size: 8px; font-weight: bold; min-width: 14px; min-height: 11px; padding: 0; border: 1px solid; border-radius: 3px; }}
{w} .kasten button.haupt {{ background: {c["akzent"]}; color: {c["akzenttext"]}; }}
menu.rastona-menue {{ background-color: {c["karte"]}; background-image: none; color: {c["text"]}; border: 1px solid {c["linie"]}; border-radius: 0; padding: 6px; }}
menu.rastona-menue menuitem {{ min-height: 20px; padding: 6px 12px; border-radius: {k}px; color: {c["text"]}; }}
menu.rastona-menue menuitem:hover {{ background: {c["wahl"]}; color: {c["text"]}; }}
menu.rastona-menue menuitem label {{ color: inherit; }}
menu.rastona-menue separator {{ background: {c["linie"]}; min-height: 1px; margin: 5px 8px; }}
'''

    def neu_malen(self):
        self.lies_werte()
        for f in self.reihenfolge:
            for b in f.blaetter():
                b.serverleiste()
                for x in b.felder():
                    x.male()

    def setze_wert(self, k, v):
        """Merkt sich eine Einstellung dort, wo auch das Einstellungsfenster sie zeigt."""
        e = einstellungen.Einstellungen()
        e["system"].pop(k, None)
        if v != regelung.OPTIONEN[k]["vor"]:
            e["system"][k] = v
        e.speichern()
        self.neu_malen()
        self.bald(self.sage_bescheid)

    @staticmethod
    def sage_bescheid():
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION).call("io.github.mcullmann.Rastona", "/io/github/mcullmann/Rastona", "io.github.mcullmann.Rastona", "NeuLesen", None, None,
                                                       Gio.DBusCallFlags.NO_AUTO_START, 5000, None, None)
        except GLib.Error:
            pass

    def zoome(self, um):
        o = regelung.OPTIONEN["terminal.groesse"]
        self.setze_wert("terminal.groesse", max(o["von"], min(o["bis"], self.werte["terminal.groesse"] + um)) if um else o["vor"])

    # ---- Server
    def lies_server(self):
        neu, plaetze = server.liste(), arbeitsplatz.liste()
        if neu != self.server or plaetze != self.plaetze:
            self.server, self.plaetze = neu, plaetze
            for f in self.reihenfolge:
                for b in f.blaetter():
                    b.serverleiste()
                    for x in b.felder():
                        if x.frei:
                            x.zeige_auswahl()
        self.achte_auf_ordner()

    def achte_auf_ordner(self):
        """Eine neue, umbenannte oder gelöschte Datei im Ordner für die Server gilt sofort."""
        o = server.ordner()
        o = o and (o if o.is_dir() else o.parent)
        if o == self.serverordner:
            return
        self.serverordner = o
        if self.ordnerwache:
            self.ordnerwache.cancel()
        self.ordnerwache = Gio.File.new_for_path(str(o)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None) if o and o.is_dir() else None
        if self.ordnerwache:
            self.ordnerwache.connect("changed", lambda *_: self.bald(self.lies_server))

    # ---- Arbeitsplätze
    def blatt_aus(self, baum, platz=""):
        felder = []
        for f in arbeitsplatz.felder(baum):
            start = {k: f[k] for k in ("befehl", "weiter", "sitzung")}
            if f["art"] == "server":
                felder.append(Feld(self, arbeitsplatz.server_von(f, self.server), start=start))
            else:
                felder.append(Feld(self, ordner=f["ordner"], start=start))
        b = Blatt(self, felder[0])
        b.baue(baum, felder)
        b.platz = platz
        return b

    def offener_platz(self, p):
        return next(((f, b) for f in self.fensterliste() for b in f.blaetter() if b.platz == p["id"]), None)

    def oeffne_platz(self, p, fenster=None):
        """Ist der Arbeitsplatz schon offen, kommt er nach vorn. Sonst öffnen sich seine Reiter, im genannten oder in einem eigenen Fenster."""
        da = self.offener_platz(p)
        if da:
            da[0].zeige(da[1])
            self.zeige_vorn(da[0])
        elif fenster:
            neu = [fenster.dazu(self.blatt_aus(b, p["id"]), zeigen=False) for b in p["reiter"]]
            if not fenster.gast:
                fenster.zeige(neu[0])
        else:
            self.platz_als_fenster(p)

    def platz_als_fenster(self, p):
        erstes, *rest = [self.blatt_aus(b, p["id"]) for b in p["reiter"]]
        f = Fenster(self, server.VORNE + p["id"])
        self.melde_an(f)
        f.dazu(erstes)
        for b in rest:
            f.dazu(b, zeigen=False)
        self.zeige_vorn(f)
        return f

    def neues_nach_wunsch(self, ort):
        """Ein neues Fenster, wie es unter „Beginnt mit“ eingestellt ist. In einem bestimmten Ordner zählt nur die Aufteilung."""
        wunsch = self.werte["terminal.start"]
        p = next((p for p in self.plaetze if p["id"] == wunsch), None)
        if p and os.path.realpath(ort) == os.path.realpath(Path.home()) and not self.offener_platz(p):
            return self.platz_als_fenster(p)
        f = self.neues_fenster(Feld(self, ordner=ort))
        n = {"zwei": 2, "vier": 4}.get(wunsch, 1)
        if n > 1:
            f.blatt.ordne(n, [])
            f.blatt.nach_umbau(f.blatt.felder()[0])
        return f

    def neues(self):
        f = self.reihenfolge[0] if self.reihenfolge else None
        self.neues_nach_wunsch((f.blatt.aktiv.wo() if f and f.blatt and not f.blatt.aktiv.server else None) or str(Path.home()))

    def entferne_platz(self, fenster, p):
        if self.frage(fenster, f"Den Arbeitsplatz „{p['name']}“ entfernen? Offene Terminals und die Server bleiben, wie sie sind.", "Entfernen"):
            self.aendere_server(arbeitsplatz.entferne, p["id"])
            if self.werte["terminal.start"] == p["id"]:
                self.setze_wert("terminal.start", "eins")

    def platz_dialog(self, fenster, baeume, p=None):
        """Speichert eine Aufteilung. Für jedes Feld: wohin, was gleich starten soll und ob es nach dem Schließen weiterläuft."""
        d, k = self.kasten(fenster, "Arbeitsplatz ändern" if p else "Arbeitsplatz speichern")
        baeume = copy.deepcopy(baeume)
        name = Gtk.Entry(placeholder_text="Name, zum Beispiel: Alle Server", activates_default=True, width_chars=44, text=p["name"] if p else "")
        name.get_accessible().set_name("Name")
        k.pack_start(self.schrift("Wie soll der Arbeitsplatz heißen?", "gross"), False, False, 0)
        k.pack_start(name, False, False, 0)
        g = Gtk.Grid(column_spacing=10, row_spacing=8)
        for i, t in enumerate(("Feld", "Ziel", "Gleich starten", "Läuft weiter")):
            l = self.schrift(t, "leise")
            l.set_line_wrap(False)
            g.attach(l, i, 0, 1, 1)
        zeilen, z = [], 1
        for r, baum in enumerate(baeume):
            for ort, f in lagen(baum):
                wo = (f"Reiter {r + 1}" + (f", {ort}" if ort else "")) if len(baeume) > 1 else ort or "ganze Fläche"
                ziel = Gtk.ComboBoxText()
                ziel.append("", "Dieser Rechner" + (f": {kurzer_weg(f['ordner'])}" if f["art"] == "terminal" and f["ordner"] not in ("", str(Path.home())) else ""))
                for s in self.server:
                    ziel.append(s["id"], s["name"])
                if f["art"] == "server":
                    s = arbeitsplatz.server_von(f, self.server)
                    if s not in self.server:
                        ziel.append(s["id"], s["name"])
                ziel.set_active_id(s["id"] if f["art"] == "server" else "")
                befehl = Gtk.Entry(placeholder_text="darf leer bleiben", text=f["befehl"], activates_default=True, width_chars=22)
                weiter = Gtk.CheckButton(active=f["weiter"], halign=Gtk.Align.CENTER)
                for w, t in ((ziel, "Ziel"), (befehl, "Gleich starten"), (weiter, "Läuft weiter")):
                    w.get_accessible().set_name(f"{t}, {wo}")
                l = self.schrift(wo)
                l.set_line_wrap(False)
                for i, w in enumerate((l, ziel, befehl, weiter)):
                    g.attach(w, i, z, 1, 1)
                zeilen.append((f, ziel, befehl, weiter))
                z += 1
        rolle = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=300)
        rolle.add(g)
        k.pack_start(rolle, True, True, 0)
        k.pack_start(self.schrift("Mit „Läuft weiter“ arbeiten Programme nach dem Schließen weiter, und du machst genau dort weiter. Dafür muss auf dem Ziel das Programm tmux da sein. "
                                  "Ohne Haken beginnt das Feld jedes Mal neu.", "leise"), False, False, 0)
        beginn = Gtk.CheckButton(label="Neue Terminalfenster immer damit beginnen", active=bool(p) and self.werte["terminal.start"] == p["id"])
        k.pack_start(beginn, False, False, 0)
        fehler = self.schrift("", "fehler")
        fehler.set_no_show_all(True)
        k.pack_start(fehler, False, False, 0)
        zeile = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        ab, ja = Gtk.Button(label="Abbrechen"), Gtk.Button(label="Sichern", can_default=True)
        ja.get_style_context().add_class("haupt")
        zeile.pack_start(ab, False, False, 0)
        zeile.pack_start(ja, False, False, 0)
        k.pack_start(zeile, False, False, 0)
        ab.connect("clicked", lambda *_: d.destroy())

        def sichern(*_):
            for f, ziel, befehl, weiter in zeilen:
                f.update(befehl=befehl.get_text().strip(), weiter=weiter.get_active())
                s = next((s for s in self.server if s["id"] == ziel.get_active_id()), None)
                if s:
                    f.update(art="server", server=s["id"], adresse=server.adresse(s), name=s["name"])
                elif not ziel.get_active_id():
                    f.update(art="terminal", ordner=f.get("ordner", ""))
            try:
                id = arbeitsplatz.merke(name.get_text(), baeume, p["id"] if p else "")
            except (ValueError, OSError) as f:
                fehler.set_text(str(f))
                fehler.show()
                name.grab_focus()
                return
            d.destroy()
            if beginn.get_active() != (self.werte["terminal.start"] == id):
                self.setze_wert("terminal.start", id if beginn.get_active() else "eins")
            self.nach(self.lies_server)
        ja.connect("clicked", sichern)
        d.show_all()
        ja.grab_default()
        name.grab_focus()

    # ---- Ein Ordner für die Server
    def ordnermenue(self, fenster):
        o = server.ordner()
        if not o:
            return [("Eigener Ordner für die Server …", lambda: self.ordner_dialog(fenster))]
        fehlt = server.fehlende()
        return [("Ordner mit den Servern öffnen", lambda: self.zeige_ordner(o)),
                ("1 weiteren Server dazuholen" if len(fehlt) == 1 else f"{len(fehlt)} weitere Server dazuholen", lambda: self.aendere_server(server.hole_fehlende)) if fehlt else None,
                ("Ordner für die Server ändern …", lambda: self.ordner_dialog(fenster))]

    def zeige_ordner(self, o):
        try:
            o.mkdir(parents=True, exist_ok=True)
            subprocess.Popen([*rastona(), "dateien", str(o)], start_new_session=True)
        except OSError as f:
            print("rastona:", f)

    def ordner_dialog(self, fenster):
        jetzt = server.ordner()
        vorschlag = Path.home() / "Server"
        d, k = self.kasten(fenster, "Ordner für die Server")
        k.pack_start(self.schrift("Wo sollen deine Server liegen?", "gross"), False, False, 0)
        k.pack_start(self.schrift("Jeder Server wird eine Datei in diesem Ordner. Benennst du sie um, heißt auch der Knopf anders. Löschst du sie, ist der Knopf weg.\n"
                                  "Die Server von jetzt kommen gleich mit hinein. Sonst ändert sich nichts.", "leise"), False, False, 0)
        if jetzt:
            k.pack_start(self.schrift(f"Jetzt: {kurzer_weg(jetzt)}"), False, False, 0)
        fehler = self.schrift("", "fehler")
        fehler.set_no_show_all(True)
        k.pack_start(fehler, False, False, 0)
        zeile = Gtk.Box(spacing=8, halign=Gtk.Align.END)

        def nimm(o):
            try:
                server.nutze_ordner(o)
            except OSError as f:
                fehler.set_text(f"In diesen Ordner kann Rastona nicht schreiben: {f.strerror or f}")
                fehler.show()
                return
            d.destroy()
            self.lies_server()
            self.zeige_ordner(server.ordner())

        def anderer():
            w = Gtk.FileChooserNative(title="Ordner für die Server", transient_for=d, action=Gtk.FileChooserAction.SELECT_FOLDER, accept_label="Diesen Ordner nehmen", cancel_label="Abbrechen")
            w.set_current_folder(str(jetzt if jetzt and jetzt.is_dir() else Path.home()))
            o = w.get_filename() if w.run() == Gtk.ResponseType.ACCEPT else None
            w.destroy()
            if o:
                nimm(o)

        def selbst():
            d.destroy()
            self.aendere_server(server.ohne_ordner)
        knoepfe = [("Abbrechen", d.destroy), ("Ohne Ordner", selbst) if jetzt else None, ("Anderer Ordner …", anderer),
                   (f"„{kurzer_weg(vorschlag)}“ nehmen", lambda: nimm(vorschlag)) if jetzt != vorschlag else None]
        for text, tun in filter(None, knoepfe):
            b = Gtk.Button(label=text)
            b.connect("clicked", lambda _b, tun=tun: tun())
            zeile.pack_start(b, False, False, 0)
        b.get_style_context().add_class("haupt")
        k.pack_start(zeile, False, False, 0)
        d.show_all()
        b.grab_focus()

    def aendere_server(self, tun, *werte):
        try:
            tun(*werte)
        except OSError as f:
            print("rastona:", f)
        self.nach(self.lies_server)     # nicht sofort: Der Knopf, der dazu gedrückt wurde, verschwindet dabei

    def entferne_server(self, fenster, s):
        if self.frage(fenster, f"„{s['name']}“ aus der Liste nehmen? Der Server selbst bleibt, wie er ist.", "Entfernen"):
            self.aendere_server(server.entferne, s["id"])

    def kasten(self, fenster, titel):
        d = Gtk.Dialog(title=titel, transient_for=fenster, modal=True, resizable=False, use_header_bar=0)
        d.get_style_context().add_class("rastona-terminal")
        d.set_wmclass(KLASSE, KLASSE)
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        k.get_style_context().add_class("kasten")
        d.get_content_area().set_border_width(0)
        d.get_content_area().add(k)
        return d, k

    def schrift(self, text, *klassen):
        l = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=52)
        for k in klassen:
            l.get_style_context().add_class(k)
        return l

    def server_dialog(self, fenster, s=None):
        d, k = self.kasten(fenster, "Server ändern" if s else "Server eintragen")
        k.pack_start(self.schrift("Wohin soll es gehen?", "gross"), False, False, 0)
        wo = Gtk.Entry(placeholder_text="name@rechner", width_chars=44, activates_default=True, text=server.adresse(s) if s else "")
        name = Gtk.Entry(placeholder_text="Name, zum Beispiel: Zuhause", activates_default=True, text=s["name"] if s else "")
        dann = Gtk.Entry(placeholder_text="Danach gleich ausführen (darf leer bleiben)", activates_default=True, text=s["befehl"] if s else "")
        fehler = self.schrift("", "fehler")
        fehler.set_no_show_all(True)
        for w, t in ((wo, "Adresse"), (name, "Name"), (dann, "Befehl nach dem Anmelden")):
            w.get_accessible().set_name(t)
            k.pack_start(w, False, False, 0)
        k.pack_start(fehler, False, False, 0)
        k.pack_start(self.schrift("Das Passwort trägst du hier nicht ein. Danach fragt der Server selbst.\n" + ("Der Server kommt als Datei in deinen Ordner." if server.ordner() else "Server aus ~/.ssh/config stehen schon in der Liste."), "leise"), False, False, 0)
        zeile = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        ab, ja = Gtk.Button(label="Abbrechen"), Gtk.Button(label="Sichern" if s else "Sichern und verbinden", can_default=True)
        ja.get_style_context().add_class("haupt")
        zeile.pack_start(ab, False, False, 0)
        zeile.pack_start(ja, False, False, 0)
        k.pack_start(zeile, False, False, 0)
        ab.connect("clicked", lambda *_: d.destroy())

        def sichern(*_):
            try:
                id = server.merke(name.get_text(), wo.get_text(), dann.get_text(), s["id"] if s else "")
            except (ValueError, OSError) as f:
                fehler.set_text(str(f))
                fehler.show()
                wo.grab_focus()
                return
            d.destroy()
            self.lies_server()
            neu = server.finde(id)
            if not s and neu and fenster in self.reihenfolge:
                fenster.oeffne_server(neu)
        ja.connect("clicked", sichern)
        d.show_all()
        ja.grab_default()
        wo.grab_focus()

    # ---- Kleinigkeiten
    def frage(self, fenster, text, ja):
        d, k = self.kasten(fenster, "Terminal")
        k.pack_start(self.schrift(text), False, False, 0)
        zeile = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        for t, antwort in (("Abbrechen", Gtk.ResponseType.CANCEL), (ja, Gtk.ResponseType.OK)):
            b = Gtk.Button(label=t)
            b.connect("clicked", lambda _b, a=antwort: d.response(a))
            zeile.pack_start(b, False, False, 0)
        b.get_style_context().add_class("haupt")
        k.pack_start(zeile, False, False, 0)
        d.show_all()
        b.grab_focus()
        antwort = d.run()
        d.destroy()
        return antwort == Gtk.ResponseType.OK

    def frage_teilen(self, blatt, n, hier, woanders):
        """Was kommt in die neuen Plätze? Offene Terminals, einzeln gewählte oder lauter neue."""
        fenster = blatt.fenster
        belegt = len(blatt.felder())
        orte = (["links", "rechts"] if n == 2 else ["oben links", "oben rechts", "unten links", "unten rechts"])[belegt:]
        d, k = self.kasten(fenster, "Halbieren" if n == 2 else "Vierteln")
        k.pack_start(self.schrift("Was soll in den neuen Platz?" if len(orte) == 1 else f"Was soll in die {len(orte)} neuen Plätze?", "gross"), False, False, 0)

        def fertig(womit):
            d.destroy()
            if blatt.fenster and len(blatt.felder()) < n:
                blatt.ordne(n, womit)

        def heisst(x):
            return "Persönlicher Ordner" if x.titel().rstrip("/") == "~" else x.titel()

        def namen(felder):
            worte = [heisst(x) for x in felder]
            if len({*worte}) < len(worte) and all(x.blatt.fenster is fenster for x in felder):      # dreimal derselbe Name hilft nicht
                worte = [str(i) for i in dict.fromkeys(fenster.buch.page_num(x.blatt) + 1 for x in felder)]
                worte[0] = "Reiter " + worte[0]
            t = ", ".join(worte[:-1]) + " und " + worte[-1] if len(worte) > 1 else worte[0]
            leer, mehr = len(orte) - len(felder), len(hier or woanders) - len(felder)
            return t + (f". Dazu {'ein neues' if leer == 1 else f'{leer} neue'}." if leer else f". {'Ein weiteres bleibt' if mehr == 1 else f'{mehr} weitere bleiben'}, wo {'es ist' if mehr == 1 else 'sie sind'}." if mehr else "")
        nimm = (hier or woanders)[:len(orte)]
        wege = [("Offene Terminals nehmen" if hier else "Offene aus anderen Fenstern nehmen", namen(nimm), lambda: fertig(nimm)),
                ("Alles neu", "Danach wählst du, wohin es gehen soll." if blatt.aktiv.server or blatt.aktiv.frei else "Die offenen Terminals bleiben, wo sie sind.", lambda: fertig([]))]
        if len(hier + woanders) > 1:
            wege.insert(1, ("Einzeln wählen …", "Du hakst an, was hierher soll. Der Rest beginnt neu.", lambda: einzeln()))
        auswahl = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        knoepfe, haupt = [], []
        for i, (t, klein, tun) in enumerate(wege):
            z = Gtk.Box(spacing=14)
            worte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            worte.pack_start(self.schrift(t, "fett"), False, False, 0)
            worte.pack_start(self.schrift(klein, "leise"), False, False, 0)
            z.pack_start(worte, True, True, 0)
            z.pack_end(self.schrift(str(i + 1), "leise"), False, False, 0)
            b = Gtk.Button()
            b.add(z)
            b.get_accessible().set_name(t)
            b.get_style_context().add_class("weg")
            b.connect("clicked", lambda _b, tun=tun: tun())
            auswahl.pack_start(b, False, False, 0)
            knoepfe.append(b)
        k.pack_start(auswahl, False, False, 0)

        def einzeln():
            auswahl.destroy()
            knoepfe.clear()
            gewaehlt = []
            liste = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            zeilen = []

            def male():
                for x, b, ort in zeilen:
                    da = x in gewaehlt
                    ort.set_text(orte[gewaehlt.index(x)] if da else "")
                    b.set_sensitive(da or len(gewaehlt) < len(orte))
                leer = len(orte) - len(gewaehlt)
                rest.set_text("Alle Plätze sind vergeben." if not leer else "Ein Platz beginnt neu." if leer == 1 else f"{leer} Plätze beginnen neu.")

            def hake(b, x):
                if b.get_active():
                    gewaehlt.append(x)
                else:
                    gewaehlt.remove(x)
                male()
            for x in hier + woanders:
                b = Gtk.CheckButton()
                z = Gtk.Box(spacing=8)
                z.pack_start(punkt(x.server["farbe"]) if x.server else zeichen(), False, False, 0)
                name = Gtk.Label(label=heisst(x), xalign=0, ellipsize=Pango.EllipsizeMode.END, width_chars=20, max_width_chars=30)
                z.pack_start(name, True, True, 0)
                woher = f"Reiter {fenster.buch.page_num(x.blatt) + 1}" if x.blatt.fenster is fenster else "anderer Reiter" if x in hier else "anderes Fenster"
                ort = self.schrift("", "ort")
                ort.set_width_chars(12)
                daher = self.schrift(woher, "leise")
                for l in (daher, ort):
                    l.set_line_wrap(False)
                z.pack_start(daher, False, False, 0)
                z.pack_start(ort, False, False, 0)
                b.add(z)
                b.get_accessible().set_name(f"{heisst(x)}, {woher}")
                b.connect("toggled", hake, x)
                b.show_all()
                liste.pack_start(b, False, False, 0)
                zeilen.append((x, b, ort))
            if len(zeilen) > 10:
                rolle = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=320)
                rolle.add(liste)
                liste = rolle
            k.pack_start(liste, True, True, 0)
            rest = self.schrift("", "leise")
            k.pack_start(rest, False, False, 0)
            unten = Gtk.Box(spacing=8, halign=Gtk.Align.END)
            ab, ja = Gtk.Button(label="Abbrechen"), Gtk.Button(label="Halbieren" if n == 2 else "Vierteln", can_default=True)
            ja.get_style_context().add_class("haupt")
            ab.connect("clicked", lambda *_: d.destroy())
            ja.connect("clicked", lambda *_: fertig(gewaehlt))
            unten.pack_start(ab, False, False, 0)
            unten.pack_start(ja, False, False, 0)
            k.pack_start(unten, False, False, 0)
            male()
            haupt.append(ja)
            k.show_all()
            zeilen[0][1].grab_focus()

        def taste(_w, e):
            z = Gdk.keyval_name(e.keyval) or ""
            z = z[3:] if z.startswith("KP_") else z
            if z.isdigit() and 0 < int(z) <= len(knoepfe):
                knoepfe[int(z) - 1].clicked()
                return True
            if haupt and z in ("Return", "Enter") and isinstance(d.get_focus(), Gtk.CheckButton):       # angehakt wird mit der Leertaste
                haupt[0].clicked()
                return True
            return False
        d.connect("key-press-event", taste)
        d.show_all()
        knoepfe[0 if hier else -1].grab_focus()     # liegt nur in anderen Fenstern etwas, soll die Eingabetaste dort nichts wegnehmen

    def zeige_tasten(self, fenster):
        d, k = self.kasten(fenster, "Tasten im Terminal")
        g = Gtk.Grid(column_spacing=22, row_spacing=5)
        i = 0
        for gruppe, zeilen in HILFE:
            g.attach(self.schrift(gruppe, "gross"), 0, i, 2, 1)
            i += 1
            for taste, text in zeilen:
                g.attach(self.schrift(taste, "leise"), 0, i, 1, 1)
                g.attach(self.schrift(text), 1, i, 1, 1)
                i += 1
        k.pack_start(g, False, False, 0)
        k.pack_start(self.schrift("Reiter lassen sich auch mit der Maus herausziehen, in ein anderes Fenster legen oder neben ein Terminal.", "leise"), False, False, 0)
        d.show_all()

    def menue(self, eintraege, e=None, an=None):
        m = Gtk.Menu()
        m.get_style_context().add_class("rastona-menue")
        vorher = "-"
        for z in eintraege:
            if z is None or z == vorher == "-":
                continue
            if z == "-":
                w = Gtk.SeparatorMenuItem()
            else:
                w = Gtk.MenuItem(label=z[0], use_underline=len(z) > 2 and z[2])
                w.connect("activate", lambda _w, tun=z[1]: self.nach(tun))
            m.append(w)
            vorher = z
        m.show_all()
        self.offenes_menue = m      # sonst räumt Python es sofort wieder weg
        if e is not None or an is None:
            m.popup_at_pointer(e)
        else:
            m.popup_at_widget(an, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        m.select_first(False)

    def kopiere(self, text):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)


def main(a):
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    # Zählt vor dem ersten Fenster; das Bild in der Leiste richtet sich danach.
    GLib.set_prgname(KLASSE)
    GLib.set_application_name("Terminal")
    if a[:1] == ["--"]:     # GLib verschluckt das „--“, übrig bliebe ein Ordnername
        a = ["-e", *a[1:]]
    return Terminal().run([KLASSE, *a])
