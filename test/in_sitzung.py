#!/usr/bin/env python3
"""Prüft die Bedienung in einer laufenden Rastona-Sitzung mit echten Tastendrücken.

Nur in einer Testumgebung starten: Das Programm öffnet und schließt Fenster und tippt selbst.
Aufruf in der Sitzung:  python3 test/in_sitzung.py [NAME …]
Braucht: xterm, xdotool, xclip und den Befehl rastona
"""
import ctypes
import json
import math
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gi  # noqa: E402
from PyQt6.QtCore import QCoreApplication  # noqa: E402

gi.require_version("Gio", "2.0")
from gi.repository import Gio  # noqa: E402
from Xlib import X  # noqa: E402
from Xlib.protocol import event  # noqa: E402

import rastona  # noqa: E402
from rastona.dateien import merke_bastler  # noqa: E402
from rastona.einstellungen import Einstellungen, ordner  # noqa: E402
from rastona.fenster import Fenster, platz_in, welcher_platz  # noqa: E402
from rastona.regelung import OPTIONEN  # noqa: E402

app = QCoreApplication([])
x = Fenster()
proben = []


def probe(f):
    proben.append(f)
    return f


def lies():
    x.d.sync()
    x.ereignisse()
    x.lies()


def warte(bedingung, frist=4):
    ende = time.monotonic() + frist
    while time.monotonic() < ende:
        lies()
        if bedingung():
            return True
        time.sleep(.05)
    return False


def taste(*t):
    subprocess.run(["xdotool", "key", *t], check=True)


def fenster(n):
    """Genau n Terminalfenster mit den Titeln eins, zwei, …"""
    subprocess.run(["pkill", "-x", "xterm"], check=False)
    warte(lambda: not x.programme())
    aus = []
    for name in ("eins", "zwei", "drei", "vier")[:n]:
        subprocess.Popen(["xterm", "-T", name, "-e", "cat"], stderr=subprocess.DEVNULL)
        assert warte(lambda: any(f["titel"] == name for f in x.programme())), f"{name} öffnet sich nicht"
        aus.append(next(f["nr"] for f in x.programme() if f["titel"] == name))
        warte(lambda: x.aktiv == aus[-1])
    return aus


def platz(n):
    r = x.rahmen(n)
    return welcher_platz(r, x.frei(x.schirm_von(r)), 16)


def erwarte(n, p):
    assert warte(lambda: platz(n) == p), f"{x.liste[n]['titel']}: {platz(n)} {x.rahmen(n)} statt {p}"


def offen(titel):
    """Ist ein Fenster von Rastona mit diesem Titel zu sehen?"""
    return any(f["klasse"] == "rastona" and f["titel"] == titel and not f["minimiert"] for f in x.liste.values())


@probe
def haelften_und_viertel():
    a, = fenster(1)
    vorher = x.rahmen(a)
    for t, p in (("super+Left", "links"), ("super+Right", "rechts"), ("super+Up", "obenrechts"), ("super+Left", "obenlinks"),
                 ("super+Down", "links"), ("super+Down", "untenlinks"), ("super+q", "obenlinks"), ("super+w", "obenrechts"),
                 ("super+a", "untenlinks"), ("super+s", "untenrechts")):
        taste(t)
        erwarte(a, p)
    taste("super+Down")
    assert warte(lambda: all(abs(i - j) < 6 for i, j in zip(x.rahmen(a), vorher))), f"alte Größe fehlt: {x.rahmen(a)} statt {vorher}"
    taste("super+Up")
    assert warte(lambda: x.liste[a]["gross"]), "nicht groß"
    taste("super+Down")
    assert warte(lambda: not x.liste[a]["gross"]), "noch groß"


@probe
def zwei_oder_vier():
    a, b, c, d = fenster(4)
    taste("super+z")
    for n, p in ((d, "obenlinks"), (c, "obenrechts"), (b, "untenlinks"), (a, "untenrechts")):
        erwarte(n, p)
    assert warte(lambda: x.aktiv == d), "falsches Fenster aktiv"
    taste("super+z")
    erwarte(d, "links")
    erwarte(c, "rechts")
    taste("super+z")
    assert warte(lambda: x.liste[d]["gross"] and x.aktiv == d), "Win+Z zeigt nicht nur ein Fenster"
    taste("super+z")
    for n, p in ((d, "obenlinks"), (c, "obenrechts"), (b, "untenlinks"), (a, "untenrechts")):
        erwarte(n, p)
    a, = fenster(1)
    taste("super+z")
    erwarte(a, "obenlinks")
    taste("super+z")
    erwarte(a, "links")
    taste("super+z")
    assert warte(lambda: x.liste[a]["gross"]), "Win+Z macht ein einzelnes Fenster nicht groß"


@probe
def tauschen():
    a, b = fenster(2)
    taste("super+z")
    erwarte(b, "obenlinks")
    taste("super+z")
    erwarte(b, "links")
    erwarte(a, "rechts")
    taste("super+shift+Right")
    erwarte(b, "rechts")
    erwarte(a, "links")


@probe
def schreibtisch_und_programme():
    a, b = fenster(2)
    taste("super+d")
    assert warte(lambda: x.liste[a]["minimiert"] and x.liste[b]["minimiert"]), "Fenster noch da"
    taste("super+d")
    assert warte(lambda: not x.liste[a]["minimiert"] and not x.liste[b]["minimiert"]), "Fenster fehlen"
    vorn = x.aktiv
    taste("alt+Tab")
    assert warte(lambda: x.aktiv != vorn), "Alt+Tab wechselt nicht"


@probe
def ablage_fuegt_ein():
    fenster(1)
    ziel = Path("/tmp/rastona-ablage.txt")
    ziel.unlink(missing_ok=True)
    subprocess.run(["pkill", "-x", "xterm"], check=False)
    warte(lambda: not x.programme())
    subprocess.Popen(["xterm", "-T", "ablage", "-xrm", "XTerm*VT100.Translations: #override Shift <Key>Insert: insert-selection(CLIPBOARD)",
                      "-e", "sh", "-c", f"cat > {ziel}"])
    assert warte(lambda: any(f["titel"] == "ablage" and f["nr"] == x.aktiv for f in x.programme()))
    for t in ("erster", "zweiter", "dritter"):
        subprocess.run(["xclip", "-selection", "clipboard"], input=t, text=True, check=True)
        time.sleep(.3)
    taste("super+v")
    time.sleep(.5)
    taste("3")
    time.sleep(.8)
    taste("Return", "ctrl+d")
    time.sleep(.4)
    text = ziel.read_text()
    assert text == "erster\n", repr(text)


@probe
def ablage_trifft_ausklappterminal():
    """Guake steht nicht in der Leiste. Trotzdem kommt Kopiertes dort an und nicht im Fenster dahinter."""
    if not shutil.which("guake"):
        print("ausgelassen: Guake fehlt")
        return
    vorn = Path(tempfile.mkstemp(prefix="rastona-guake-")[1])

    def guake():
        return next((n for n, f in x.liste.items() if f["klasse"] == "Guake" and f["ohne_leiste"]), 0)
    subprocess.run(["pkill", "-f", "/usr/bin/guake"], check=False)
    try:
        with Schreibfeld() as hinten:
            warte(lambda: not guake())
            subprocess.Popen(["guake", "--show"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            assert warte(lambda: guake() and x.aktiv == guake(), 10), "Guake klappt nicht auf"
            time.sleep(1)
            subprocess.run(["xdotool", "type", f"cat > {vorn}"], check=True)
            taste("Return")
            kopiere("für vorn")
            taste("super+v")
            assert warte(klappe_offen), "die Liste geht nicht auf"
            taste("1")
            time.sleep(1)
            assert x.liste and warte(lambda: x.aktiv == guake()), "Guake ist nicht mehr vorn"
            taste("Return")
            assert warte(lambda: vorn.read_text() == "für vorn\n"), f"in Guake steht {vorn.read_text()!r}"
            assert not hinten.ziel.read_text(), "der Text landete im Fenster dahinter"
    finally:
        subprocess.run(["pkill", "-f", "/usr/bin/guake"], check=False)
        vorn.unlink(missing_ok=True)


ALTES_PROGRAMM = """
import sys
from Xlib import X, display
from Xlib.protocol import event
d = display.Display()
s = d.screen()
w = s.root.create_window(0, 0, 16, 16, 0, s.root_depth, background_pixmap=X.ParentRelative, event_mask=X.ExposureMask | X.ButtonPressMask)
w.set_wm_class("altes", "Altes")
o = d.get_selection_owner(d.intern_atom("_NET_SYSTEM_TRAY_S0"))
o.send_event(event.ClientMessage(window=o, client_type=d.intern_atom("_NET_SYSTEM_TRAY_OPCODE"), data=(32, [0, 0, w.id, 0, 0])))
farbe = w.create_gc(foreground=0xFF00FE)
d.flush()
while True:
    e = d.next_event()
    if e.type == X.Expose:
        w.fill_rectangle(farbe, 0, 0, 32, 32)
        d.flush()
    elif e.type == X.ButtonPress:
        print(e.detail, flush=True)
"""


@probe
def altes_symbol_neben_der_uhr():
    """Ein Programm mit altem Symbol (XEmbed): Es erscheint in der Leiste, nimmt Klicks an und geht mit dem Programm."""
    def fleck():
        g = x.wurzel.get_geometry()
        roh = x.wurzel.get_image(0, 0, g.width, g.height, 2, 0xFFFFFFFF).data
        i = -1
        while (i := roh.find(b"\xfe\x00\xff", i + 1)) >= 0:
            if i % 4 == 0:
                return i // 4 % g.width, i // 4 // g.width
        return None
    with tempfile.TemporaryFile("w+") as aus:
        p = subprocess.Popen([sys.executable, "-c", ALTES_PROGRAMM], stdout=aus)
        try:
            assert warte(fleck, 6), "das Symbol fehlt"
            time.sleep(.5)
            links, oben = fleck()
            for knopf in ("1", "3"):
                subprocess.run(["xdotool", "mousemove", str(links + 5), str(oben + 5), "click", knopf], check=True)
                time.sleep(.6)
            aus.seek(0)
            assert aus.read().split() == ["1", "3"], "Klicks kommen nicht an"
        finally:
            p.kill()
            p.wait()
            subprocess.run(["xdotool", "mousemove", "400", "300"], check=False)
    assert warte(lambda: not fleck()), "das Symbol bleibt stehen"


class Schreibfeld:
    """Ein Terminal, in das Rastona einfügt. gelesen() liefert, was bis dahin ankam."""
    def __enter__(self):
        self.ziel = Path(tempfile.mkstemp(prefix="rastona-ablage-")[1])
        subprocess.run(["pkill", "-x", "xterm"], check=False)
        warte(lambda: not x.programme())
        subprocess.Popen(["xterm", "-T", "ablage", "-xrm", "XTerm*VT100.Translations: #override Shift <Key>Insert: insert-selection(CLIPBOARD)",
                          "-e", "sh", "-c", f"cat > {self.ziel}"])
        assert warte(lambda: any(f["titel"] == "ablage" and f["nr"] == x.aktiv for f in x.programme()))
        return self

    def __exit__(self, *_):
        subprocess.run(["pkill", "-x", "xterm"], check=False)
        self.ziel.unlink(missing_ok=True)

    def erwarte(self, soll):
        time.sleep(.7)
        taste("Return")
        assert warte(lambda: self.ziel.read_text().endswith("\n")), f"{soll} kommt nicht an"
        ist = self.ziel.read_text()
        assert ist == soll + "\n", f"{ist!r} statt {soll!r}"
        subprocess.run(["pkill", "-x", "xterm"], check=False)
        warte(lambda: not x.programme())


def kopiere(*texte):
    for t in texte:
        subprocess.run(["xclip", "-selection", "clipboard"], input=t, text=True, check=True)
        time.sleep(.3)


def klappe_offen():
    return x.aktiv in x.liste and x.liste[x.aktiv]["klasse"] == "rastona"


def festtexte():
    try:
        return {e["platz"]: e["text"] for e in json.loads((ordner() / "ablage.json").read_text("utf-8"))["fest"]}
    except FileNotFoundError:
        return {}


@probe
def ablage_haelt_fest():
    """F legt den gewählten Eintrag dauerhaft auf seine Ziffer; Win+Alt+Ziffer fügt ihn ohne Liste ein. Noch einmal F löst ihn wieder."""
    assert not festtexte(), "Hier liegen schon feste Texte"

    def druecke_f():
        taste("super+v")
        assert warte(klappe_offen)
        taste("Down", "f")
        time.sleep(.3)
        taste("Escape")
        assert warte(lambda: not klappe_offen())
    try:
        with Schreibfeld() as s:
            kopiere("bleibt hier", "anderes")
            druecke_f()
            assert festtexte() == {2: "bleibt hier"}, festtexte()
            kopiere("neu eins", "neu zwei", "neu drei")
            taste("super+alt+2")
            s.erwarte("bleibt hier")
        with Schreibfeld():
            druecke_f()
            assert not festtexte(), festtexte()
    finally:
        if festtexte():     # sonst lägen sie den übrigen Proben im Weg
            (ordner() / "ablage.json").unlink()
            subprocess.run(["rastona", "tue", "neustart"], check=False)
            time.sleep(6)


@probe
def ablage_blaettert():
    """Win halten, V dreimal: Loslassen fügt den dritten Eintrag ein. Einmal V und loslassen lässt die Liste offen."""
    with Schreibfeld() as s:
        kopiere("dritter", "zweiter", "erster")
        subprocess.run(["xdotool", "keydown", "super", "key", "v", "sleep", ".4", "key", "v", "sleep", ".2", "key", "v", "sleep", ".2", "keyup", "super"], check=True)
        s.erwarte("dritter")
    with Schreibfeld(), Eingestellt(ablage_wechsel="liste"):
        subprocess.run(["xdotool", "keydown", "super", "key", "v", "sleep", ".5", "key", "v", "sleep", ".3", "keyup", "super"], check=True)
        assert warte(lambda: not klappe_offen()), "die Liste geht nicht zu"
    with Schreibfeld() as s:
        taste("super+v")
        assert warte(klappe_offen)
        time.sleep(.5)
        lies()
        assert klappe_offen(), "die Liste bleibt nicht offen"
        taste("super+v")
        assert warte(lambda: not klappe_offen()), "Win+V schließt die Liste nicht"
        s.erwarte("")       # schließen fügt nichts ein


@probe
def ablage_sucht():
    with Schreibfeld() as s:
        kopiere("birne 7", "apfel", "kirsche")
        taste("super+v")
        assert warte(klappe_offen)
        taste("Tab", "b", "i", "r", "7")
        time.sleep(.2)
        taste("BackSpace", "Delete", "Return")
        s.erwarte("birne 7")


@probe
def win_allein_oeffnet_start():
    a, = fenster(1)
    taste("Super_L")
    assert warte(lambda: x.aktiv in x.liste and x.liste[x.aktiv]["klasse"] == "rastona"), "Startmenü hat keinen Fokus"
    taste("Super_L")
    assert warte(lambda: x.aktiv == a), "Startmenü geht nicht zu oder Fokus fehlt"
    taste("super+Left")     # Win mit anderer Taste darf es nicht öffnen
    time.sleep(.5)
    lies()
    assert x.aktiv == a


@probe
def skinwechsel_rueckt_nach():
    a, b = fenster(2)
    taste("super+Left")
    erwarte(b, "links")
    x.aktiviere(a)
    assert warte(lambda: x.aktiv == a)
    taste("super+w")
    erwarte(a, "obenrechts")
    try:
        for skin in (("werkbank", "lichtkante")):
            alt = x.frei(0)
            subprocess.run(["rastona", "setze", skin], check=True, stdout=subprocess.DEVNULL)
            assert warte(lambda: x.frei(0) != alt), "Die Leiste hat sich nicht verändert"
            for n, p in ((b, "links"), (a, "obenrechts")):
                # xterm wächst nur in ganzen Zeichen, daher das Spiel bei Breite und Höhe
                assert warte(lambda: all(abs(i - j) <= g for i, j, g in zip(x.rahmen(n), platz_in(p, x.frei(0)), (0, 0, 20, 20)))), (skin, x.rahmen(n), platz_in(p, x.frei(0)))
    finally:
        subprocess.run(["rastona", "setze", "lichtkante"], check=True, stdout=subprocess.DEVNULL)


@probe
def ziehen_an_den_rand():
    a, = fenster(1)
    fx, fy, fb, fh = x.rahmen(a)
    s = x.schirme()[0]
    subprocess.run(["xdotool", "mousemove", str(fx + fb // 2), str(fy + 12), "mousedown", "1"], check=True)
    for i in range(1, 9):
        subprocess.run(["xdotool", "mousemove", str(round((fx + fb // 2) * (1 - i / 8))), str(s[3] // 2)], check=True)
        time.sleep(.06)
    time.sleep(.25)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    erwarte(a, "links")


@probe
def widgets_hinter_der_uhr():
    a, = fenster(1)
    taste("super+c")
    assert warte(lambda: offen("Rastona") and x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "Win+C öffnet die Widgets nicht"
    breit = x.rahmen(x.aktiv)[2]
    assert breit > 380, f"Die Fläche ist zu schmal: {breit}"
    taste("Escape")
    assert warte(lambda: x.aktiv == a), "Escape schließt die Widgets nicht"


def lege_widgets(inhalt):
    """Startet die Oberfläche mit diesem Aufbau der Widgets neu; None: ohne eigenen."""
    datei = ordner() / "widgets.json"
    warte(lambda: False, .8)        # Was die Oberfläche noch zu speichern hat, käme sonst danach
    if inhalt is None:
        datei.unlink(missing_ok=True)
    else:
        datei.write_bytes(inhalt)
    vorher = subprocess.run(["pgrep", "-f", "rastona.shell"], capture_output=True, text=True).stdout.split()
    subprocess.run(["rastona", "neustart"], check=True)
    assert warte(lambda: subprocess.run(["pgrep", "-f", "rastona.shell"], capture_output=True, text=True).stdout.split() not in (vorher, []), 6)


@probe
def widget_am_rand():
    """Ein angedocktes Widget nimmt Fenstern seinen Streifen weg, und wer es wegnimmt, gibt ihn zurück."""
    datei = ordner() / "widgets.json"
    alt = datei.read_bytes() if datei.is_file() else None
    a, = fenster(1)
    breit = x.frei(0)[2]
    o = {"immer": True, "ebene": "platz", "ecke": "ro", "dx": 8, "dy": 8, "kbreite": 300, "text": "Hallo"}
    try:
        lege_widgets(json.dumps({"spalten": [[{"id": "rand", "art": "notiz", "o": o}, {"id": "vorn", "art": "ablage", "o": {**o, "ebene": "vorn", "ecke": "lu"}}], [], []]}).encode())
        assert warte(lambda: x.frei(0)[2] == breit - 308, 8), ("Kein Platz gelassen", x.frei(0), breit)
        x.aktiviere(a)
        assert warte(lambda: x.aktiv == a)
        taste("super+Up")
        assert warte(lambda: x.rahmen(a)[2] <= breit - 308), ("Das große Fenster liegt unter dem Widget", x.rahmen(a))
        taste("super+shift+w")
        assert warte(lambda: x.frei(0)[2] == breit and x.rahmen(a)[2] > breit - 308), ("Versteckt gibt das Widget seinen Platz nicht her", x.frei(0), x.rahmen(a))
        taste("super+shift+w")
        assert warte(lambda: x.frei(0)[2] == breit - 308 and x.rahmen(a)[2] <= breit - 308), ("Das Widget kommt nicht zurück", x.frei(0), x.rahmen(a))
        assert x.aktiv == a, "Das Zurückholen nimmt dem Fenster den Fokus"
    finally:
        lege_widgets(alt)
    assert warte(lambda: x.frei(0)[2] == breit, 8), ("Der Rand bleibt belegt", x.frei(0))
    warte(lambda: False, 3)     # erst dann hat die neu gestartete Oberfläche auch ihre Tasten wieder


@probe
def rechtsklick_hinter_der_uhr():
    """Rechtsklick auf ein Widget hinter der Uhr: Das Menü geht auf, die Fläche bleibt, und Escape schließt erst das Menü, dann die Fläche."""
    datei = ordner() / "widgets.json"
    alt = datei.read_bytes() if datei.is_file() else None
    a, = fenster(1)
    try:
        lege_widgets(json.dumps({"spalten": [[{"id": "n", "art": "notiz", "o": {"text": "Hallo"}}], [], []], "allgemein": {"spalten": 1}}).encode())
        warte(lambda: False, 3)
        taste("super+c")
        assert warte(lambda: offen("Rastona") and x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "Win+C öffnet die Widgets nicht"
        flaeche = x.aktiv
        warte(lambda: False, .8)
        r, f = x.rahmen(flaeche), x.frei(0)
        subprocess.run(["xdotool", "mousemove", str(r[0] + r[2] - 120), str(f[1] + f[3] - 50), "click", "3"], check=True)
        assert warte(lambda: offen("Rastona-Menü") and x.aktiv != flaeche), ("Der Rechtsklick öffnet kein Menü", r, f)
        assert flaeche in x.liste, "Das Menü schließt die Widgets"
        taste("Escape")
        assert warte(lambda: x.aktiv == flaeche), "Nach dem Menü ist die Fläche nicht wieder vorn"
        taste("Escape")
        assert warte(lambda: x.aktiv == a), "Escape schließt die Widgets nicht"
    finally:
        lege_widgets(alt)
    warte(lambda: False, 3)


@probe
def widgets_oben_und_auf_zwei_bildschirmen():
    """Angedockt wird auch oben und an der Grenze zwischen zwei Bildschirmen; der andere Bildschirm bleibt jeweils frei."""
    b, h = x.flaechenmass()
    m = b // 2
    datei = ordner() / "widgets.json"
    alt = datei.read_bytes() if datei.is_file() else None
    subprocess.run(["xrandr", "--setmonitor", "L", f"{m}/300x{h}/200+0+0", "screen"], check=True)
    subprocess.run(["xrandr", "--setmonitor", "R", f"{b - m}/300x{h}/200+{m}+0", "none"], check=True)
    o = {"immer": True, "ebene": "platz", "dx": 8, "dy": 8, "kbreite": 300, "khoehe": 120, "text": "Hallo"}
    try:
        assert warte(lambda: len(x.schirme()) == 2)
        warte(lambda: False, 2)     # bis die Leiste auf ihren Bildschirm gerückt ist
        links, rechts = x.frei(0), x.frei(1)
        lege_widgets(json.dumps({"spalten": [[{"id": "oben", "art": "notiz", "o": {**o, "oben": True, "ecke": "lo", "schirm": "R"}},
                                     {"id": "grenze", "art": "notiz", "o": {**o, "ecke": "ro", "schirm": "L"}}], [], []]}).encode())
        assert warte(lambda: x.frei(1) == (m, 128, rechts[2], rechts[3] - 128), 8), ("Oben auf dem rechten Bildschirm kein Platz", x.frei(1), rechts)
        assert warte(lambda: x.frei(0) == (0, links[1], links[2] - 308, links[3]), 8), ("An der Grenze kein Platz", x.frei(0), links)
        a, = fenster(1)
        for start, frei in ((m + 100, lambda: x.frei(1)), (100, lambda: x.frei(0))):
            x.setze(a, (start, 300, 400, 300))
            assert warte(lambda: abs(x.rahmen(a)[0] - start) < 5)
            x.aktiviere(a)
            assert warte(lambda: x.aktiv == a)
            taste("super+Up")
            f = frei()
            assert warte(lambda: all(abs(i - j) < 14 for i, j in zip(x.rahmen(a), f))), ("Das große Fenster füllt die freie Fläche nicht", x.rahmen(a), f)
            taste("super+Down")
            warte(lambda: False, .5)
    finally:
        lege_widgets(alt)
        for n in "RL":
            subprocess.run(["xrandr", "--delmonitor", n], check=False)
        warte(lambda: len(x.schirme()) == 1)
    warte(lambda: False, 3)


def titel(n):
    return x.liste[n]["titel"]


def wahl_offen(ja=True):
    assert warte(lambda: offen("Rastona-Fensterwahl") == ja), f"Fensterwahl offen: {not ja}"
    if ja:
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Rastona-Fensterwahl"), "Fensterwahl hat keinen Fokus"


@probe
def ueberblick():
    a, b, c = fenster(3)
    taste("super+Tab")
    wahl_offen()
    taste("Return")
    assert warte(lambda: x.aktiv == b), "Eingabe geht zum vorigen Fenster"
    taste("super+Tab")
    wahl_offen()
    taste("3")
    assert warte(lambda: x.aktiv == a), titel(x.aktiv)
    x.minimiere(a)
    x.bringe(c, 2)
    assert warte(lambda: x.liste[a]["minimiert"] and x.liste[c]["flaeche"] == 2)
    taste("super+Tab")
    wahl_offen()
    taste("3")
    assert warte(lambda: x.aktiv == c and x.flaeche == 2), ("Fenster auf einer anderen Fläche", titel(x.aktiv), x.flaeche, x.liste[c]["flaeche"])
    x.gehe(0)
    warte(lambda: x.flaeche == 0)
    taste("super+Tab")
    wahl_offen()
    taste("Escape")
    wahl_offen(False)


@probe
def fensterpaare():
    a, b, c = fenster(3)
    taste("super+Left")
    erwarte(c, "links")
    wahl_offen()
    taste("2")      # b liegt zuoberst, a darunter
    erwarte(a, "rechts")
    wahl_offen(False)
    x.aktiviere(b)
    assert warte(lambda: x.aktiv == b)
    x.setze(b, (0, 0, 1500, 800))
    x.aktiviere(c)
    assert warte(lambda: x.sichtbare()[:2] == [c, a]), "Das Paar kommt gemeinsam nach vorn"
    taste("super+Up")
    taste("super+Left")
    erwarte(c, "links")
    time.sleep(.4)
    assert not offen("Rastona-Fensterwahl"), "Liegt rechts schon ein Fenster, fragt Rastona nicht"


@probe
def fensterstapel():
    a, b, c = fenster(3)
    taste("super+Left")
    wahl_offen()
    taste("Escape")
    wahl_offen(False)
    lage = x.rahmen(c)
    x.aktiviere(c)
    assert warte(lambda: x.aktiv == c)
    taste("super+g")
    wahl_offen()
    taste("1")
    assert warte(lambda: x.aktiv == b), "Das neue Fenster liegt vorn"
    assert warte(lambda: offen("Rastona-Reiter")), "Reiter fehlen"
    oben = lage[1] + 34
    assert warte(lambda: x.eigener_rahmen(b)[:2] == (lage[0], oben) and x.eigener_rahmen(c)[:2] == (lage[0], oben)), (x.eigener_rahmen(b), lage)
    taste("super+Next")
    assert warte(lambda: x.aktiv == c), "Bild ab blättert"
    taste("super+Right")
    assert warte(lambda: x.eigener_rahmen(c)[0] == x.eigener_rahmen(b)[0] >= x.schirme()[0][2] // 2 - 20), "Der ganze Stapel zieht um"
    warte(lambda: offen("Rastona-Fensterwahl"), 1)
    taste("Escape")
    x.aktiviere(c)
    assert warte(lambda: x.aktiv == c)
    subprocess.run(["xdotool", "windowsize", str(c), "500", "400"], check=True)
    assert warte(lambda: abs(x.eigener_rahmen(b)[2] - x.eigener_rahmen(c)[2]) < 12 and x.eigener_rahmen(b)[2] < 520), "Andere folgen der Größe"
    taste("super+shift+g")
    assert warte(lambda: not offen("Rastona-Reiter")), "Zwei weniger eins ist kein Stapel mehr"


@probe
def schublade():
    a, b = fenster(2)
    taste("super+shift+49")
    assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona")
    time.sleep(.2)
    taste("Return")     # "Dieses Fenster"
    s = x.schirme()[0]
    assert warte(lambda: x.aktiv == b and x.rahmen(b)[1] == s[1] and x.rahmen(b)[2] > s[2] * .6), x.rahmen(b)
    time.sleep(.3)
    taste("super+49")
    assert warte(lambda: x.liste[b]["minimiert"] and x.aktiv == a), ("Die Schublade geht zu", x.liste[b]["minimiert"], x.aktiv, a, b, x.rahmen(b))
    taste("super+49")
    assert warte(lambda: x.aktiv == b and not x.liste[b]["minimiert"] and x.rahmen(b)[1] == s[1]), "Die Schublade geht auf"


@probe
def text_aus_bild():
    fenster(1)
    zeige = subprocess.Popen(["xterm", "-T", "schrift", "-fa", "DejaVu Sans Mono", "-fs", "20", "-geometry", "40x6+100+100", "-e", "echo; echo; echo '    Rastona kann lesen 123'; sleep 9"])
    try:
        assert warte(lambda: any(f["titel"] == "schrift" for f in x.programme()))
        n = next(f["nr"] for f in x.programme() if f["titel"] == "schrift")
        time.sleep(.5)
        rx, ry, rb, rh = x.rahmen(n)
        taste("super+shift+t")
        assert warte(lambda: offen("Rastona-Aufnahme"))
        time.sleep(.4)
        for t in (["mousemove", str(rx + 6), str(ry + 40), "mousedown", "1"], ["mousemove", str(rx + rb // 2), str(ry + 90)],
                  ["mousemove", str(rx + rb - 6), str(ry + rh - 6), "mouseup", "1"]):
            subprocess.run(["xdotool", *t], check=True)
            time.sleep(.1)
        ende = time.monotonic() + 8
        text = ""
        while "lesen" not in text and time.monotonic() < ende:
            time.sleep(.3)
            text = subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout
        assert "Rastona kann lesen 123" in text, repr(text)
    finally:
        zeige.kill()


@probe
def endlosband():
    try:
        subprocess.run(["rastona", "anpassen", "band=2"], check=True)
        a, b, c = fenster(3)
        assert warte(lambda: x.auf_platz(b) == "links" and x.auf_platz(c) == "rechts"), (x.rahmen(b), x.rahmen(c))
        taste("super+Left")
        assert warte(lambda: x.aktiv == b)
        taste("super+Left")
        assert warte(lambda: x.aktiv == a and x.auf_platz(a) == "links" and x.sichtbare().index(b) < x.sichtbare().index(c) and x.auf_platz(b) == "rechts"), [(titel(n), x.aktiv == n, x.rahmen(n)) for n in x.sichtbare()]
        taste("super+shift+Right")
        assert warte(lambda: x.auf_platz(a) == "rechts" and x.auf_platz(b) == "links")
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "band"], check=True)


def daneben(*n):
    """Liegen diese Fenster an den Plätzen, die sie sich beim Ordnen teilen? n: (Fenster, Platz), "ganz" für alles"""
    def passt(f, p):
        r, frei = x.rahmen(f), x.frei(x.schirm_von(x.rahmen(f)))
        soll = frei if p == "ganz" else platz_in(p, frei)
        return abs(r[0] - soll[0]) < 5 and abs(r[1] - soll[1]) < 5 and -40 < r[2] - soll[2] < 5 and -40 < r[3] - soll[3] < 5
    assert warte(lambda: all(passt(f, p) for f, p in n)), [(titel(f), p, x.rahmen(f)) for f, p in n]
    time.sleep(.4)      # und dort bleiben sie auch
    lies()
    assert all(passt(f, p) for f, p in n), "wieder verrutscht"


def geordnet(an=True, *mehr):
    subprocess.run(["rastona", "einstellen", f"fenster.ordnen={'an' if an else ''}", *mehr], check=True)
    time.sleep(.3)


@probe
def platz_mit_der_maus_waehlen():
    def zieh(px, py):
        subprocess.run(["xdotool", "mousemove", str(px), str(py), "sleep", ".2"], check=True)
    a, = fenster(1)
    x.setze(a, (300, 300, 600, 400))
    assert warte(lambda: x.rahmen(a)[1] == 300)
    from rastona import platzwahl
    from rastona.fenster import PLAETZE
    wahl = platzwahl.auswahl(x.frei(0), PLAETZE)
    mitte = wahl["lage"][0] + wahl["lage"][2] // 2
    for karte, platz_ in ((1, "zweidrittel-links"), (3, "drittel-mitte"), (5, "untenrechts")):
        fx, fy, fb, fh = next(r for n, r in wahl["karten"][karte][1] if n == platz_)
        r = x.rahmen(a)
        subprocess.run(["xdotool", "mousemove", str(r[0] + r[2] // 2), str(r[1] + 12), "mousedown", "1", "sleep", ".25"], check=True)
        zieh(mitte, 300)        # Openbox zieht erst ab der zweiten Bewegung mit
        zieh(mitte, 400)
        zieh(mitte, 20)
        zieh(fx + fb // 2, fy + fh // 2)
        subprocess.run(["xdotool", "sleep", ".2", "mouseup", "1"], check=True)
        erwarte(a, platz_)
    taste("super+Down")
    taste("super+Down")
    r = x.rahmen(a)
    subprocess.run(["xdotool", "mousemove", str(r[0] + r[2] // 2), str(r[1] + 12), "mousedown", "1", "sleep", ".25"], check=True)
    zieh(mitte, 300)
    zieh(mitte, 0)
    subprocess.run(["xdotool", "sleep", ".2", "mouseup", "1"], check=True)
    assert warte(lambda: x.liste[a]["gross"]), "am Rand losgelassen wird es nicht mehr groß"


@probe
def reiter_eines_browsers_ziehen():
    """Ein Browser macht aus einem Reiter noch beim Ziehen ein Fenster und bewegt es selbst. Es dockt in derselben Bewegung an,
    verschwindet es unterwegs in einem anderen Fenster, bleibt alles liegen."""
    fenster(0)
    browser = subprocess.Popen([sys.executable, "-c", """
import os
import re
from Xlib import X, Xatom, display
d = display.Display()
w = d.screen().root
def neu(name, x, y):
    f = w.create_window(x, y, 600, 400, 0, d.screen().root_depth, event_mask=X.ButtonPressMask | X.ButtonReleaseMask | X.ButtonMotionMask)
    f.set_wm_name(name)
    f.set_wm_class('probe', 'Probebrowser')
    f.set_wm_normal_hints(flags=1, min_width=0, min_height=0)
    f.change_property(d.intern_atom('_NET_WM_PID'), Xatom.CARDINAL, 32, [os.getpid()])
    f.change_property(d.intern_atom('_MOTIF_WM_HINTS'), d.intern_atom('_MOTIF_WM_HINTS'), 32, [2, 0, 0, 0, 0])
    f.map()
    return f
haupt, zug = neu('haupt', 300, 300), None
while True:
    e = d.next_event()
    if e.type == X.MotionNotify:
        p = w.query_pointer()
        if zug is None and p.root_y > 420:
            zug = neu('reiter', p.root_x - 60, p.root_y - 15)
            d.sync()
            d.set_input_focus(zug, X.RevertToParent, X.CurrentTime) if zug.get_attributes().map_state == X.IsViewable else None
        elif zug and p.root_y == 333:       # hier nimmt das andere Fenster den Reiter auf
            zug.destroy()
            zug = 0
        elif zug:
            zug.configure(x=p.root_x - 60, y=p.root_y - 15)
        d.flush()
    elif e.type == X.ButtonRelease:
        zug = None
"""])

    def finde(name):
        return next((f["nr"] for f in x.programme() if f["titel"] == name), None)

    def zieh(*punkte):
        r = x.rahmen(finde("haupt"))
        subprocess.run(["xdotool", "mousemove", str(r[0] + 100), str(r[1] + 15), "sleep", ".1", "mousedown", "1", "sleep", ".2"], check=True)
        for px, py in punkte:
            subprocess.run(["xdotool", "mousemove", str(px), str(py), "sleep", ".4"], check=True)
        subprocess.run(["xdotool", "mouseup", "1"], check=True)
    try:
        assert warte(lambda: finde("haupt"))
        x.setze(finde("haupt"), (300, 300, 600, 400))
        assert warte(lambda: x.rahmen(finde("haupt"))[:2] == (300, 300))
        b = x.flaechenmass()[0]
        zieh((500, 500), (520, 520), (b - 1, 500))
        assert warte(lambda: finde("reiter"))
        erwarte(finde("reiter"), "rechts")
        x.schliesse(finde("reiter"))
        x.fenster(finde("reiter")).destroy()
        x.d.flush()
        assert warte(lambda: not finde("reiter"))
        vorher = x.rahmen(finde("haupt"))
        zieh((500, 500), (520, 520), (b // 2, 0), (500, 333), (500, 334))
        time.sleep(.5)
        assert not finde("reiter") and x.rahmen(finde("haupt")) == vorher, "Der eingefügte Reiter lässt ein Fenster springen"
    finally:
        browser.kill()


@probe
def gross_auf_dem_bildschirm_der_maus():
    """Oben nahe der Grenze losgelassen, wird ein Fenster dort groß, wo die Maus ist, auch wenn das meiste von ihm nebenan liegt."""
    b, h = x.flaechenmass()
    m = b // 2
    subprocess.run(["xrandr", "--setmonitor", "L", f"{m}/300x{h}/200+0+0", "screen"], check=True)
    subprocess.run(["xrandr", "--setmonitor", "R", f"{b - m}/300x{h}/200+{m}+0", "none"], check=True)
    try:
        assert warte(lambda: len(x.schirme()) == 2)
        time.sleep(1)
        a, = fenster(1)
        for start, griff, ziel, links in ((m + 100, 60, m - 60, 0), (100, 340, m + 60, m)):
            x.setze(a, (start, 300, 500, 300))
            assert warte(lambda: not x.liste[a]["gross"] and abs(x.rahmen(a)[0] - start) < 5)
            r = x.rahmen(a)
            subprocess.run(["xdotool", "mousemove", str(r[0] + griff), str(r[1] + 12), "mousedown", "1", "sleep", ".25"], check=True)
            for px, py in ((r[0] + griff, 400), (ziel, 400), (ziel, 200), (ziel, 0)):
                subprocess.run(["xdotool", "mousemove", str(px), str(py), "sleep", ".2"], check=True)
            subprocess.run(["xdotool", "mouseup", "1"], check=True)
            assert warte(lambda: x.liste[a]["gross"]), f"wird nicht groß: {x.rahmen(a)}, Maus bei {ziel}"
            assert warte(lambda: abs(x.rahmen(a)[0] - links) < 5), f"groß auf dem falschen Bildschirm: {x.rahmen(a)}, Maus bei {ziel}"
    finally:
        for n in "RL":
            subprocess.run(["xrandr", "--delmonitor", n], check=False)
        warte(lambda: len(x.schirme()) == 1)


@probe
def ordnen_sich_selbst():
    """Aufgehen, schließen, verkleinern, groß machen, Tasten, wieder ausschalten."""
    a, = fenster(1)
    vorher = x.rahmen(a)
    try:
        taste("super+o")
        daneben((a, "ganz"))
        a, b, c = fenster(3)
        daneben((a, "links"), (b, "obenrechts"), (c, "untenrechts"))
        taste("super+q")
        daneben((c, "links"), (b, "obenrechts"), (a, "untenrechts"))
        taste("super+Right")
        daneben((b, "links"), (c, "obenrechts"), (a, "untenrechts"))
        taste("super+alt+Left")
        assert warte(lambda: x.aktiv == b), "Win+Alt+← wechselt nicht nach links"
        taste("super+Up")
        assert warte(lambda: x.liste[b]["gross"]), "nicht groß"
        taste("super+Down")
        daneben((b, "links"), (c, "obenrechts"), (a, "untenrechts"))
        x.minimiere(c)
        daneben((b, "links"), (a, "rechts"))
        x.aktiviere(c)
        daneben((b, "links"), (c, "obenrechts"), (a, "untenrechts"))
        taste("super+z")
        assert warte(lambda: x.rahmen(c)[1] == x.rahmen(a)[1] and x.rahmen(c)[0] < x.rahmen(a)[0]), "Win+Z dreht nicht"
        taste("super+z")
        daneben((c, "obenrechts"), (a, "untenrechts"))
        taste("super+d")
        assert warte(lambda: all(x.liste[n]["minimiert"] for n in (a, b, c)))
        taste("super+d")
        daneben((b, "links"), (c, "obenrechts"), (a, "untenrechts"))
        x.aktiviere(c)
        assert warte(lambda: x.aktiv == c)
        taste("super+shift+o")
        daneben((b, "links"), (a, "rechts"))
        assert not x.auf_platz(c), "das freie Fenster liegt noch auf seinem Platz"
        taste("super+shift+o")
        assert warte(lambda: x.rahmen(c)[2] < x.frei(0)[2] * .6)
        x.schliesse(b)
        x.schliesse(c)
        daneben((a, "ganz"))
    finally:
        geordnet(False)
    a, = fenster(1)
    geordnet()
    daneben((a, "ganz"))
    geordnet(False)
    assert warte(lambda: all(abs(i - j) < 6 for i, j in zip(x.rahmen(a), vorher))), f"nicht zurück: {x.rahmen(a)} statt {vorher}"


@probe
def ordnen_mit_der_maus():
    def ziehen(von, nach):
        subprocess.run(["xdotool", "mousemove", *map(str, von), "sleep", ".1", "mousedown", "1", "sleep", ".25"], check=True)
        for i in range(1, 9):
            subprocess.run(["xdotool", "mousemove", *(str(round(p + (q - p) * i / 8)) for p, q in zip(von, nach)), "sleep", ".04"], check=True)
        subprocess.run(["xdotool", "sleep", ".3", "mouseup", "1"], check=True)
    try:
        geordnet()
        a, b = fenster(2)
        daneben((a, "links"), (b, "rechts"))
        ra, rb = x.rahmen(a), x.rahmen(b)
        ziehen((rb[0] + 150, rb[1] + 12), (ra[0] + 200, ra[1] + 300))
        daneben((b, "links"), (a, "rechts"))
        rb = x.rahmen(b)
        ziehen((rb[0] + 150, rb[1] + 12), (rb[0] + 190, rb[1] + 90))       # auf den eigenen Platz gezogen: zurück
        daneben((b, "links"), (a, "rechts"))
        ra = x.rahmen(a)
        ziehen((ra[0], ra[1] + 300), (ra[0] - 200, ra[1] + 300))
        assert warte(lambda: abs(x.rahmen(a)[0] - ra[0] + 200) < 20 and abs(x.rahmen(b)[0] + x.rahmen(b)[2] - x.rahmen(a)[0]) < 20), (ra, x.rahmen(a), x.rahmen(b))
    finally:
        geordnet(False)


@probe
def ordnen_arten_und_ausnahmen():
    try:
        geordnet(True, "fenster.ordnen_art=haupt")
        a, b, c = fenster(3)
        assert warte(lambda: abs(x.rahmen(a)[2] - x.frei(0)[2] * .6) < 25 and x.rahmen(b)[0] == x.rahmen(c)[0] and x.rahmen(b)[1] < x.rahmen(c)[1]), [x.rahmen(n) for n in (a, b, c)]
        geordnet(True, "fenster.ordnen_art=spalten")
        daneben((a, "drittel-links"), (b, "drittel-mitte"), (c, "drittel-rechts"))
        geordnet(True, "fenster.ordnen_art=", "fenster.ordnen_ohne=xterm")
        assert warte(lambda: x.auf_platz(a) is None), "ausgenommenes Programm wird geordnet"
        subprocess.run(["rastona", "anpassen", "band=2"], check=True)
        assert warte(lambda: "an" not in subprocess.run(["rastona", "einstellen", "fenster.ordnen"], capture_output=True, text=True).stdout.split()), "Band und Ordnen zugleich an"
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "band"], check=True)
        geordnet(False, "fenster.ordnen_ohne=", "fenster.ordnen_art=")


@probe
def ordnen_und_stapel():
    try:
        geordnet()
        a, b, c = fenster(3)
        daneben((a, "links"), (b, "obenrechts"), (c, "untenrechts"))
        taste("super+g")
        wahl_offen()
        taste("1")
        # Zwei liegen jetzt als Reiter auf einem Platz, das dritte hat den Rest.
        assert warte(lambda: len(x.sichtbare(alle=True)) == 3 and sorted(round(x.rahmen(n)[2] / x.frei(0)[2] * 2) for n in (a, b, c)) == [1, 1, 1])
        time.sleep(1)
        lies()
        lagen = [x.eigener_rahmen(n) for n in (a, b, c)]
        assert len({(l[0], l[1]) for l in lagen}) == 2, lagen
    finally:
        geordnet(False)


@probe
def terminal_verliert_nichts():
    """Kurz nach einem Befehl speichert die Oberfläche. Der nächste Befehl darf dabei nicht untergehen, gleich wie eng er folgt."""
    datei = Path.home() / ".config/rastona/einstellungen.json"
    for an, aus in ((["anpassen", "tippminuten=7"], ["zuruecksetzen", "tippminuten"]), (["einstellen", "foto.art=jpg"], ["einstellen", "foto.art="])):
        name = an[1].partition("=")[0]
        for ms in range(280, 430, 10):
            subprocess.run(["rastona", *an], check=True)
            time.sleep(ms / 1000)
            subprocess.run(["rastona", *aus], check=True)
            time.sleep(.55)
            assert f'"{name}"' not in datei.read_text("utf-8"), f"{' '.join(aus)} ging nach {ms} ms verloren"


@probe
def startknopf_in_der_ecke():
    """Der Startknopf füllt die Ecke unten links; liegt die Leiste oben oder rechts, die nächstgelegene Ecke. Nur Ampel hat stattdessen ein Dock."""
    fenster(1)
    sx, sy, sb, sh = x.schirme()[0]

    def start_offen():
        return x.liste.get(x.aktiv, {}).get("klasse") == "rastona"

    def pruefe(wo, ex=0, ey=1):
        time.sleep(1)
        subprocess.run(["xdotool", "mousemove", str(sx + sb // 2), str(sy + sh // 2)], check=True)
        time.sleep(.1)
        subprocess.run(["xdotool", "mousemove", str(sx + ex * (sb - 1)), str(sy + ey * (sh - 1))], check=True)
        time.sleep(.25)
        subprocess.run(["xdotool", "click", "1"], check=True)
        assert warte(start_offen, 2), f"{wo}: Startmenü bleibt zu"
        taste("Escape")
        assert warte(lambda: not start_offen(), 2), f"{wo}: Startmenü bleibt offen"
    try:
        for nummer in range(1, 12):
            subprocess.run(["rastona", "setze", str(nummer)], check=True)
            pruefe(f"Skin {nummer}")
        for seite, ex, ey in (("oben", 0, 0), ("rechts", 1, 1), ("links", 0, 1)):
            subprocess.run(["rastona", "anpassen", f"seite={seite}"], check=True)
            pruefe(f"Lichtkante {seite}", ex, ey)
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "seite"], check=True)
        subprocess.run(["rastona", "setze", "lichtkante"], check=True)


@probe
def leiste_an_jeder_kante():
    """Ein ganz großes Fenster endet an jeder Leiste, wo und wie sie auch steht; angelegte Fenster rücken nach."""
    a, b = fenster(2)
    sx, sy, sb, sh = x.schirme()[0]
    namen = ("seite", "zweitleiste", "zweithoehe", "hoehe", "schwebend", "leistenabstand", "leistenlaenge", "fensterplatz")

    def stelle(**w):
        subprocess.run(["rastona", "anpassen", *(f"{k}={v}" for k, v in w.items())], check=True)
    try:
        x.aktiviere(b)
        assert warte(lambda: x.aktiv == b)
        taste("super+Right")
        time.sleep(.5)
        taste("Escape")
        x.aktiviere(a)
        assert warte(lambda: x.aktiv == a)
        taste("super+Up")
        assert warte(lambda: x.liste[a]["gross"]), "nicht groß"
        for seite in ("unten", "links", "oben", "rechts"):
            for zweit, schwebt, art in (("aus", "aus", "voll"), ("oben", "an", "inhalt"), ("rechts", "aus", "inhalt")):
                stelle(seite=seite, zweitleiste=zweit, zweithoehe=30, hoehe=60, schwebend=schwebt, leistenabstand=10, leistenlaenge=art)
                r = dict.fromkeys(("links", "oben", "rechts", "unten"), 0)
                r[seite] += 80 if schwebt == "an" else 60
                if zweit != "aus":
                    r[zweit] += 30
                soll = (sx + r["links"], sy + r["oben"], sb - r["links"] - r["rechts"], sh - r["oben"] - r["unten"])
                wo = f"{seite}, zweite {zweit}, {art}"
                assert warte(lambda: x.frei(0) == soll), f"{wo}: frei ist {x.frei(0)} statt {soll}"
                assert warte(lambda: x.rahmen(a) == soll), f"{wo}: das große Fenster liegt auf {x.rahmen(a)} statt {soll}"
                assert warte(lambda: platz(b) == "rechts"), f"{wo}: das rechte Fenster liegt auf {x.rahmen(b)}"
        stelle(fensterplatz="darunter")
        assert warte(lambda: x.rahmen(a) == (sx, sy, sb, sh)), "das große Fenster lässt noch Platz"
    finally:
        for n in namen:
            subprocess.run(["rastona", "zuruecksetzen", n], check=True)


@probe
def leiste_verdeckt_keine_titelleiste():
    """Kommt eine Leiste dorthin, wo ein frei liegendes Fenster steht, rückt es gerade so weit, dass es wieder ganz zu sehen ist."""
    a, b = fenster(2)
    sx, sy, sb, sh = x.schirme()[0]
    try:
        for werte, ort in (({"zweitleiste": "oben", "zweithoehe": 30}, (0, 30)), ({"seite": "links", "hoehe": 60}, (60, 0)), ({"seite": "oben", "hoehe": 60}, (0, 60))):
            x.setze(a, (sx, sy, 500, 300))
            x.setze(b, (sx + 700, sy + 200, 500, 300))
            time.sleep(.6)
            fern, da = x.rahmen(b), x.rahmen(a)
            assert da[:2] == (sx, sy), da
            subprocess.run(["rastona", "anpassen", *(f"{k}={v}" for k, v in werte.items())], check=True)
            assert warte(lambda: x.rahmen(a) == (sx + ort[0], sy + ort[1], *da[2:])), f"{werte}: Fenster auf {x.rahmen(a)}"
            assert x.rahmen(b) == fern, "ein freies Fenster hat sich bewegt"
            subprocess.run(["rastona", "zuruecksetzen", *werte], check=True)
            time.sleep(.6)
        # Mit zweiter Leiste oben muss die senkrechte Leiste trotzdem in der Ecke beginnen.
        subprocess.run(["rastona", "anpassen", "zweitleiste=oben"], check=True)
        time.sleep(.6)
        subprocess.run(["rastona", "anpassen", "seite=links"], check=True)

        def senkrechte():
            aus = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Rastona-Leiste$", "getwindowgeometry", "--shell", "%@"], capture_output=True, text=True).stdout
            lagen = [dict(z.split("=") for z in teil.split() if "=" in z) for teil in aus.split("WINDOW=")[1:]]
            return [(int(w["X"]), int(w["Y"])) for w in lagen if int(w["HEIGHT"]) > int(w["WIDTH"])]
        assert warte(lambda: senkrechte() == [(sx, sy)]), f"die senkrechte Leiste steht bei {senkrechte()}"
    finally:
        for n in ("seite", "hoehe", "zweitleiste", "zweithoehe"):
            subprocess.run(["rastona", "zuruecksetzen", n], check=True)


@probe
def programme_enden_im_dock():
    """Eine Leiste, die so lang ist wie ihr Inhalt, wächst und schrumpft mit den Programmen, ohne dass die Oberfläche abstürzt."""
    def shell():
        return subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "rastona.shell"], capture_output=True, text=True).stdout
    vorher = shell()
    subprocess.run(["rastona", "anpassen", "leistenlaenge=inhalt"], check=True)
    try:
        for runde in range(5):
            for i in range(3):
                subprocess.Popen(["xterm", "-class", f"Dock{runde}{i}", "-e", "cat"], stderr=subprocess.DEVNULL)
            assert warte(lambda: sum(f["klasse"].startswith("Dock") for f in x.programme()) == 3), "Fenster fehlen"
            time.sleep(.4)
            subprocess.run(["pkill", "-x", "xterm"], check=False)
            time.sleep(.6)
        assert shell() == vorher, "die Oberfläche ist abgestürzt"
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "leistenlaenge"], check=True)


@probe
def schreibtisch_in_der_ecke():
    """Der letzte Bildpunkt unten rechts zeigt den Schreibtisch, ein zweiter Klick holt die Fenster zurück."""
    a, = fenster(1)
    sx, sy, sb, sh = x.schirme()[0]
    for klein in (True, False):
        subprocess.run(["xdotool", "mousemove", str(sx + sb - 1), str(sy + sh - 1), "sleep", ".2", "click", "1"], check=True)
        assert warte(lambda: x.liste[a]["minimiert"] == klein), f"minimiert ist nicht {klein}"
        time.sleep(.4)


@probe
def dateimanager():
    """Win+E öffnet „Dateien“; anlegen, umbenennen, löschen und zurücknehmen wirken auf echte Dateien."""
    def unserer():
        return next((n for n, e in x.liste.items() if e["klasse"] == "rastona-dateien"), None)
    taste("super+e")
    assert warte(unserer, 10), "Dateien geht nicht auf"
    with tempfile.TemporaryDirectory() as t:
        wo = Path(t)
        (wo / "alt.txt").write_text("1")
        subprocess.run(["rastona", "dateien", t], check=True)
        assert warte(lambda: any(e["titel"] == wo.name for e in x.liste.values()), 6), "Ordner geht nicht auf"
        time.sleep(1)
        taste("ctrl+shift+n")
        assert warte(lambda: (wo / "Neuer Ordner").is_dir()), "kein neuer Ordner"
        time.sleep(1)
        subprocess.run(["xdotool", "type", "Ferien"], check=True)
        taste("Return")
        assert warte(lambda: (wo / "Ferien").is_dir()), "nicht umbenannt"
        time.sleep(1)
        taste("ctrl+a")
        taste("ctrl+c")
        taste("ctrl+v")
        assert warte(lambda: (wo / "alt (Kopie).txt").exists() and (wo / "Ferien (Kopie)").is_dir()), "nicht kopiert"
        time.sleep(1)
        taste("ctrl+z")
        assert warte(lambda: not (wo / "alt (Kopie).txt").exists()), "nicht zurückgenommen"
        taste("alt+F4")
    while n := unserer():
        x.schliesse(n)
        assert warte(lambda: n not in x.liste), "Fenster bleibt offen"


@probe
def fresser():
    """„Fresser“ zeigt einen Ordner; Entf wirft in den Papierkorb, Strg+Z holt zurück, ein zweiter Aufruf nimmt dasselbe Fenster."""
    def unserer():
        return next((n for n, e in x.liste.items() if e["titel"] == "Fresser"), None)
    with tempfile.TemporaryDirectory(dir=Path.home()) as t:     # im eigenen Ordner, sonst gibt es keinen Papierkorb
        dick = Path(t) / "dick.bin"
        dick.write_bytes(b"x" * 3_000_000)
        subprocess.Popen(["rastona", "fresser", "platte", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert warte(unserer, 10), "Fresser geht nicht auf"
        assert warte(lambda: x.aktiv == unserer()), "Fresser ist nicht vorn"
        time.sleep(2)
        taste("Right")
        time.sleep(.3)
        taste("Delete")
        assert warte(lambda: not dick.exists(), 6), "nicht im Papierkorb"
        time.sleep(1)
        taste("ctrl+z")
        assert warte(dick.exists, 6), "nicht zurückgeholt"
        time.sleep(1)
        zweites = Path(t) / "zweites.bin"
        zweites.write_bytes(b"y" * 2_000_000)
        taste("F5")
        time.sleep(1.5)
        for _ in range(2):
            taste("Right")
            time.sleep(.3)
            taste("Delete")
            time.sleep(1.2)
        assert warte(lambda: not dick.exists() and not zweites.exists(), 6), "nicht beide im Papierkorb"
        taste("ctrl+z")
        taste("ctrl+z")
        assert warte(lambda: dick.exists() and zweites.exists(), 6), "nicht beide zurückgeholt"
        assert dick.stat().st_size == 3_000_000
        subprocess.run(["rastona", "tue", "fresser-cpu"], check=True)
        time.sleep(1.5)
        assert sum(e["titel"] == "Fresser" for e in x.liste.values()) == 1, "zweites Fenster statt des ersten"
        taste("alt+2")
        time.sleep(1)
        taste("ctrl+w")
        assert warte(lambda: not unserer()), "Fenster bleibt offen"


@probe
def dateimanager_erweitert():
    """Werkzeuge für Experten: Fenster teilen, in die andere Hälfte kopieren, Befehlspalette, Befehlszeile."""
    def unserer():
        return next((n for n, e in x.liste.items() if e["klasse"] == "rastona-dateien"), None)
    datei = Path.home() / ".config/rastona/dateien.json"
    vorher = datei.read_text("utf-8") if datei.exists() else "{}"
    bastler = Einstellungen()["system"].get("rastona.erweitert") is True
    try:
        time.sleep(1)       # der letzte Vorgang schreibt beim Beenden noch
        datei.write_text(json.dumps({**json.loads(vorher), "bastler": True, "befehlszeile": False, "ansicht": "liste", "tasten": {}}), "utf-8")
        with tempfile.TemporaryDirectory() as t:
            wo = Path(t)
            (wo / "ziel").mkdir()
            (wo / "zettel.txt").write_text("1")
            subprocess.Popen(["rastona", "dateien", t], stderr=subprocess.DEVNULL)      # der erste Aufruf bleibt offen
            assert warte(lambda: any(e["titel"] == wo.name for e in x.liste.values()), 10), "Ordner geht nicht auf"
            time.sleep(1)
            taste("F3")         # rechte Hälfte ist jetzt vorn
            time.sleep(.6)
            taste("Home")
            taste("Return")
            time.sleep(.8)
            taste("F6")
            time.sleep(.3)
            taste("End")
            taste("shift+F5")
            assert warte(lambda: (wo / "ziel/zettel.txt").exists()), "nicht in die andere Hälfte kopiert"
            assert Einstellungen()["system"].get("rastona.erweitert") is True, "gemeinsamer Schalter nicht gesetzt"
            taste("ctrl+shift+p")
            time.sleep(.6)
            subprocess.run(["xdotool", "type", "befehlszeile"], check=True)
            taste("Return")
            time.sleep(.8)
            taste("ctrl+period")
            time.sleep(.4)
            subprocess.run(["xdotool", "type", "touch gemacht"], check=True)
            taste("Return")
            assert warte(lambda: (wo / "gemacht").exists()), "Befehl nicht ausgeführt"
            taste("alt+F4")
            while n := unserer():
                x.schliesse(n)
                assert warte(lambda: n not in x.liste), "Fenster bleibt offen"
    finally:
        time.sleep(1.5)
        datei.write_text(vorher, "utf-8")
        merke_bastler(bastler)


@probe
def einstellungsfenster():
    """Win+I öffnet das Fenster, die Suche springt zur Einstellung, ein zweiter Aufruf öffnet kein zweites Fenster."""
    fenster(1)

    def offene():
        return [f for f in x.programme() if f["klasse"] == "rastona-einstellungen"]
    taste("super+i")
    assert warte(lambda: offene() and x.aktiv == offene()[0]["nr"]), "Win+I öffnet die Einstellungen nicht"
    subprocess.run(["rastona", "tue", "einstellungen-ton"], check=True)
    time.sleep(.5)
    lies()
    assert len(offene()) == 1
    taste("super+Left")
    assert warte(lambda: x.auf_platz(offene()[0]["nr"]) == "links"), "Das Fenster lässt sich nicht anordnen"
    taste("alt+F4")
    assert warte(lambda: not offene()), "Das Fenster schließt nicht"


@probe
def erste_schritte():
    """Startseite, eine Anleitung, Einrichten und zurück, abwählen, dann das Tutorial: schreiben, am echten Fenster üben, aufhören und dort weitermachen."""
    datei = Path.home() / ".config/rastona/einstellungen.json"
    protokoll = Path.home() / ".cache/rastona/sitzung.log"
    vorher = protokoll.read_text("utf-8", "replace").count(".qml:") if protokoll.exists() else 0
    alt = Einstellungen()["anfang"]

    def da(klasse="rastona-anfang"):
        return next((f["nr"] for f in x.programme() if f["klasse"] == klasse), 0)

    def ort():
        a = json.loads(datei.read_text("utf-8"))["anfang"]
        return a["kapitel"], a["seite"]

    def beginne(kapitel, seite):
        e = Einstellungen()
        e["anfang"] = {"fertig": ["maus"], "kapitel": kapitel, "seite": seite, "gross": False} if kapitel == "tastatur" else {"fertig": ["maus", "tastatur", "bildschirm"], "kapitel": kapitel, "seite": seite, "gross": False}
        e.speichern()
        rufe("NeuLesen")
        time.sleep(.6)
        subprocess.run(["rastona", "tue", "erste-schritte"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "das Tutorial öffnet sich nicht"
        time.sleep(.6)
        taste("Return")         # „Ich bin neu am Computer“
        time.sleep(.5)
        taste("Return")         # „Weitermachen“
        time.sleep(.6)
    from rastona.__main__ import rufe
    fenster(0)
    try:
        e = Einstellungen()
        e["anfang"] = {**e["anfang"], "start": True, "gelesen": []}
        e.speichern()
        rufe("NeuLesen")
        time.sleep(.6)
        subprocess.run(["rastona", "tue", "erste-schritte"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "die Startseite öffnet sich nicht"
        time.sleep(.6)
        taste("Tab", "Return")          # „Ich kenne Computer, aber nicht Rastona“
        time.sleep(.5)
        subprocess.run(["xdotool", "type", "--delay", "60", "tastaturkarte"], check=True)
        taste("Return")                 # der beste Treffer
        assert warte(lambda: "tasten" in Einstellungen()["anfang"]["gelesen"]), "die Anleitung öffnet sich nicht"
        time.sleep(.5)
        taste("shift+Tab", "Return")    # „Ausprobieren“
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "der Knopf der Anleitung zeigt die Tastaturkarte nicht"
        taste("Escape")
        assert warte(lambda: x.aktiv == da()), "nach dem Ausprobieren ist das Fenster nicht wieder vorn"
        taste("alt+F4")
        assert warte(lambda: not da()), "das Fenster schließt nicht"
        assert Einstellungen()["anfang"]["start"], "Schließen allein wählt das Fenster nicht ab"

        subprocess.run(["rastona", "tue", "erste-schritte"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "die Startseite öffnet sich nicht noch einmal"
        time.sleep(.6)
        taste("Tab", "Tab", "Tab", "Tab", "Return")   # „Computer einrichten“
        assert warte(lambda: da("rastona-rundgang") and not da()), "„Computer einrichten“ führt nicht in den Rundgang"
        time.sleep(.5)
        taste("alt+F4")
        assert warte(lambda: da() and not da("rastona-rundgang")), "nach dem Rundgang kommt die Startseite nicht wieder"
        time.sleep(.6)
        taste(*["Tab"] * 7, "space")      # der Schalter ganz unten
        assert warte(lambda: not Einstellungen()["anfang"]["start"]), "das Fenster lässt sich nicht abwählen"
        taste("alt+F4")
        assert warte(lambda: not da()), "das Fenster schließt nicht"

        beginne("tastatur", 0)
        subprocess.run(["xdotool", "type", "--delay", "60", "hallo"], check=True)
        time.sleep(.5)
        taste("Return")         # Fertig geschrieben, also liegt die Tastatur auf „Weiter“
        assert warte(lambda: ort() == ("tastatur", 1)), f"nach dem Wort geht es nicht weiter: {ort()}"
        taste("alt+F4")
        assert warte(lambda: not da()), "das Tutorial schließt nicht"

        beginne("fenster", 2)
        taste("Tab", "Tab", "Tab", "Return")       # Übersicht, Schrift, dann „Fenster öffnen“
        assert warte(lambda: da("rastona-uebung")), "das Übungsfenster öffnet sich nicht"
        n = da("rastona-uebung")
        time.sleep(1)
        r = x.rahmen(n)
        subprocess.run(["xdotool", "windowmove", str(n), str(r[0] + 90), str(r[1] + 60)], check=True)
        time.sleep(.5)
        taste("super+Up")
        assert warte(lambda: x.liste[n]["gross"]), "das Übungsfenster wird nicht groß"
        taste("super+Down")
        assert warte(lambda: not x.liste[n]["gross"]), "das Übungsfenster bleibt groß"
        time.sleep(.4)
        x.minimiere(n)
        assert warte(lambda: x.liste[n]["minimiert"]), "das Übungsfenster lässt sich nicht weglegen"
        time.sleep(.4)
        x.aktiviere(n)
        assert warte(lambda: not x.liste[n]["minimiert"] and x.aktiv == n), "das Übungsfenster kommt nicht zurück"
        time.sleep(.4)
        taste("alt+F4")
        assert warte(lambda: not da("rastona-uebung") and x.aktiv == da()), "nach dem Üben ist das Tutorial nicht vorn"
        time.sleep(.4)
        taste("Return")         # „Weiter“ hat die Tastatur nur, wenn alle sechs Schritte zählen
        assert warte(lambda: ort() == ("fenster", 3)), f"die Übung am Fenster zählt nicht: {ort()}"
        assert any(g.startswith("fenster/") for g in json.loads(datei.read_text("utf-8"))["anfang"]["geloest"]), "die gelöste Übung ist nicht gemerkt"
        taste("alt+F4")
        assert warte(lambda: not da()), "das Tutorial schließt nicht"
    finally:
        subprocess.run(["rastona", "tue", "rundgang-zu"], check=True)
        e = Einstellungen()
        e["anfang"] = alt
        e.speichern()
        rufe("NeuLesen")
    if protokoll.exists():
        assert protokoll.read_text("utf-8", "replace").count(".qml:") == vorher, "QML meldet Fehler, siehe Protokoll"


@probe
def klassenzimmer():
    """Lehrkraft schaltet ein, ein Schüler legt sich an, löst eine Übung und hört auf. Sein Stand liegt in der Klasse, nicht im Konto."""
    from rastona.__main__ import rufe
    alt = Einstellungen()["anfang"]
    fenster(0)

    def da():
        return next((f["nr"] for f in x.programme() if f["klasse"] == "rastona-anfang"), 0)

    def oeffne():
        subprocess.run(["rastona", "tue", "erste-schritte"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "das Fenster öffnet sich nicht"
        time.sleep(.8)
    with tempfile.TemporaryDirectory() as t:
        ordner = Path(t) / "klasse"

        def stand():
            return [json.loads(p.read_text("utf-8")) for p in ordner.glob("schueler-*.json")]
        try:
            e = Einstellungen()
            e["anfang"] = {**e["anfang"], "fertig": [], "geloest": [], "kapitel": "", "seite": 0, "klasse": str(ordner)}
            e.speichern()
            rufe("NeuLesen")
            time.sleep(.6)
            oeffne()
            taste("Return")         # „Ich bin neu“
            time.sleep(.4)
            subprocess.run(["xdotool", "type", "--delay", "60", "Mia"], check=True)
            taste("Return")
            assert warte(lambda: [s["name"] for s in stand()] == ["Mia"]), "der Schüler ist nicht angelegt"
            time.sleep(.8)
            taste("Return")         # „Anfangen“
            time.sleep(.6)
            taste("Return")         # „Weiter“
            assert warte(lambda: stand()[0]["stand"]["seite"] == 1), "der Ort ist nicht beim Schüler gemerkt"
            assert Einstellungen()["anfang"]["kapitel"] == "", "der Stand des Schülers steht im Konto"
            taste("alt+F4")
            assert warte(lambda: not da()), "das Fenster schließt nicht"
            oeffne()
            taste("Return")         # wieder die Frage, wer da sitzt; das erste Feld ist Mia
            time.sleep(.8)
            taste("Return")         # „Weitermachen“
            time.sleep(.6)
            taste("Return")         # von Seite 2 weiter auf Seite 3
            assert warte(lambda: stand()[0]["stand"]["seite"] == 2), "es geht nicht dort weiter, wo der Schüler aufgehört hat"
            taste("alt+F4")
            assert warte(lambda: not da()), "das Fenster schließt nicht"
        finally:
            subprocess.run(["rastona", "tue", "rundgang-zu"], check=True)
            e = Einstellungen()
            e["anfang"] = alt
            e.speichern()
            rufe("NeuLesen")


@probe
def rundgang():
    """Öffnet sich über „Computer einrichten“; Üben mit echten Tasten, Skinwechsel, Schließen. Danach kommt er nicht wieder."""
    datei = Path.home() / ".config/rastona/einstellungen.json"
    protokoll = Path.home() / ".cache/rastona/sitzung.log"
    vorher = protokoll.read_text("utf-8", "replace").count(".qml:") if protokoll.exists() else 0
    skin = json.loads(datei.read_text("utf-8"))["skin"]

    def da():
        return next((f["nr"] for f in x.programme() if f["klasse"] == "rastona-rundgang"), 0)

    def merkt(k, wert):
        return warte(lambda: json.loads(datei.read_text("utf-8"))[k] == wert)
    fenster(0)
    subprocess.run(["rastona", "tue", "rundgang"], check=True)
    assert warte(lambda: da() and x.aktiv == da()), "der Rundgang öffnet sich nicht"
    n, r = da(), x.rahmen(da())
    try:
        subprocess.run(["rastona", "setze", "papier"], check=True)
        time.sleep(1.5)
        lies()
        assert da() == n, "der Rundgang übersteht den Skinwechsel nicht"
        x.aktiviere(n)
        time.sleep(.3)
        taste("Return")     # weiter zu den Tasten; hat der Rechner WLAN ohne Verbindung, liegt eine Seite dazwischen
        time.sleep(.5)
        taste("super+Left")
        assert warte(lambda: x.auf_platz(n) == "links"), "Win + ← bewegt den Rundgang nicht"
        taste("super+Right")
        assert warte(lambda: x.auf_platz(n) == "rechts"), "Win + → bewegt den Rundgang nicht"
        taste("Super_L")
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "das Startmenü bleibt zu"
        taste("Super_L")
        assert warte(lambda: x.aktiv == n), "der Rundgang ist nach dem Startmenü nicht mehr vorn"
        for _ in range(6):
            if da():
                taste("Return")
                time.sleep(.5)
                lies()
        assert warte(lambda: not da()), "der Rundgang endet nicht"
        assert merkt("rundgang", "fertig"), "das Ende ist nicht gemerkt"
        subprocess.run(["rastona", "tue", "rundgang"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "der Rundgang öffnet sich kein zweites Mal"
        neu = x.rahmen(da())       # senkrecht hängt alles an der Leiste des Skins, der inzwischen ein anderer ist
        assert all(abs(neu[i] - r[i]) < 6 for i in (0, 2)), f"steht nicht wieder in der Mitte: {neu} statt {r}"
        taste("alt+F4")
        assert warte(lambda: not da()), "der Rundgang lässt sich nicht schließen"
    finally:
        subprocess.run(["rastona", "tue", "rundgang-zu"], check=True)
        subprocess.run(["rastona", "setze", skin], check=True)
    if protokoll.exists():
        assert protokoll.read_text("utf-8", "replace").count(".qml:") == vorher, "QML meldet Fehler, siehe Protokoll"


@probe
def einstellen_im_terminal():
    """Werte wirken sofort und gehen wieder auf die Vorgabe zurück."""
    def verzug():
        return subprocess.run(["xset", "q"], capture_output=True, text=True).stdout
    try:
        subprocess.run(["rastona", "einstellen", "tastatur.verzug=300"], check=True)
        assert warte(lambda: "repeat delay:  300" in verzug()), "Der Verzug der Tastatur ändert sich nicht"
        assert subprocess.run(["rastona", "einstellen", "tastatur.verzug=1"], capture_output=True).returncode == 1
    finally:
        subprocess.run(["rastona", "einstellen", "tastatur.verzug="], check=True)


@probe
def diktieren():
    """Spielt gesprochenen Text in ein stummes Tongerät, dessen Mitschnitt als Mikrofon dient. Prüft jede geladene Spracherkennung."""
    from rastona import diktat
    da = [m["id"] for m in diktat.modelle() if diktat.bereit(m["id"])]
    if not (da and all(map(shutil.which, ("espeak-ng", "pactl", "paplay")))):
        print("        ausgelassen: Spracherkennung, espeak-ng oder PulseAudio fehlt")
        return
    helfer = lambda: subprocess.run(["pgrep", "-fa", "diktat.py bleibe"], capture_output=True, text=True).stdout     # noqa: E731
    vorgabe = subprocess.run(["rastona", "einstellen", "diktat.modell"], capture_output=True, text=True).stdout.strip()
    modul = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=probe"], capture_output=True, text=True, check=True).stdout.strip()
    vorher = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip()
    ziel = Path(tempfile.gettempdir()) / "rastona-diktat.txt"
    try:
        subprocess.run(["pactl", "set-default-source", "probe.monitor"], check=True)
        for modell in da:
            fenster(1)
            ziel.unlink(missing_ok=True)
            subprocess.run(["rastona", "einstellen", f"diktat.modell={modell}"], check=True)
            time.sleep(.5)
            subprocess.Popen(["xterm", "-T", "Brief", "-e", f"cat > {ziel}"], stderr=subprocess.DEVNULL)
            assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Brief")
            subprocess.run(["xclip", "-selection", "clipboard"], input="leer", text=True, check=True)
            with tempfile.TemporaryDirectory() as t:
                subprocess.run(["espeak-ng", "-v", "de", "-s", "140", "-w", t + "/s.wav", "Hallo Oma, wir kommen am Sonntag."], check=True)
                subprocess.run(["xdotool", "keydown", "super", "keydown", "h"], check=True)
                time.sleep(.6)
                assert modell in helfer(), "Das Laden beginnt nicht schon beim Sprechen"
                subprocess.run(["paplay", "--device=probe", t + "/s.wav"], check=True)
                subprocess.run(["xdotool", "keyup", "h", "keyup", "super"], check=True)
            ende = time.monotonic() + 20
            text = "leer"
            while text == "leer" and time.monotonic() < ende:
                time.sleep(.3)
                text = subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout
            assert "Hallo Oma" in text, (modell, text)      # die Computerstimme ist undeutlich
            time.sleep(.8)
            assert ("parakeet" in helfer()) == (modell == "parakeet"), "Nur Parakeet bleibt bereit"
            taste("Return")
            assert warte(lambda: "Hallo Oma" in ziel.read_text("utf-8")), "Der Text kommt nicht im Fenster an"
        subprocess.run(["rastona", "einstellen", "diktat.modell=whisper"], check=True)
        assert warte(lambda: not helfer()), "Nach dem Wechsel liegt Parakeet noch im Arbeitsspeicher"
    finally:
        subprocess.run(["rastona", "einstellen", f"diktat.modell={vorgabe if vorgabe in da else ''}"], check=False)
        subprocess.run(["pactl", "set-default-source", vorher], check=False)
        subprocess.run(["pactl", "unload-module", modul], check=False)
        ziel.unlink(missing_ok=True)


@probe
def diktieren_mit_antippen():
    """Einmal drücken nimmt auf, auch nach dem Loslassen; noch einmal drücken beendet. Eine gehaltene Taste zählt nur einmal."""
    from rastona import diktat
    if not any(diktat.bereit(m["id"]) for m in diktat.modelle()) or not all(map(shutil.which, ("espeak-ng", "pactl", "paplay"))):
        print("        ausgelassen: Spracherkennung, espeak-ng oder PulseAudio fehlt")
        return
    nimmt_auf = lambda: not subprocess.run(["pgrep", "-x", diktat.AUFNAHME[0]], capture_output=True).returncode     # noqa: E731
    ablage = lambda: subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout     # noqa: E731
    modul = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=probe"], capture_output=True, text=True, check=True).stdout.strip()
    vorher = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip()
    ziel = Path(tempfile.gettempdir()) / "rastona-diktat.txt"
    ziel.unlink(missing_ok=True)
    try:
        subprocess.run(["pactl", "set-default-source", "probe.monitor"], check=True)
        subprocess.run(["rastona", "einstellen", "diktat.taste=tippen"], check=True)
        fenster(0)
        subprocess.Popen(["xterm", "-T", "Brief", "-e", f"cat > {ziel}"], stderr=subprocess.DEVNULL)
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Brief")
        subprocess.run(["xclip", "-selection", "clipboard"], input="leer", text=True, check=True)
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["espeak-ng", "-v", "de", "-s", "140", "-w", t + "/s.wav", "Hallo Oma, wir kommen am Sonntag."], check=True)
            subprocess.run(["xdotool", "keydown", "super", "keydown", "h"], check=True)
            time.sleep(1.5)             # lang genug, dass sich die Taste von selbst wiederholt
            assert nimmt_auf(), "Die gehaltene Taste beendet die Aufnahme"
            subprocess.run(["xdotool", "keyup", "h", "keyup", "super"], check=True)
            time.sleep(.6)
            assert nimmt_auf(), "Loslassen beendet die Aufnahme"
            subprocess.run(["paplay", "--device=probe", t + "/s.wav"], check=True)
            subprocess.run(["xdotool", "keydown", "super", "keydown", "h"], check=True)
            assert warte(lambda: ablage() != "leer", 25), "Das zweite Drücken beendet nicht"
            time.sleep(1)
            assert not nimmt_auf(), "Die gehaltene Taste beginnt eine neue Aufnahme"
            subprocess.run(["xdotool", "keyup", "h", "keyup", "super"], check=True)
        assert "Hallo Oma" in ablage(), ablage()
        time.sleep(.8)
        taste("Return")
        assert warte(lambda: "Hallo Oma" in ziel.read_text("utf-8")), "Der Text kommt nicht im Fenster an"
        for soll in (True, False):      # ohne Taste, wie von einer Ecke oder einem Mausknopf aus
            subprocess.run(["rastona", "tue", "diktieren"], check=True)
            assert warte(lambda: nimmt_auf() == soll), "Ohne Taste beginnt oder endet die Aufnahme nicht"
    finally:
        subprocess.run(["xdotool", "keyup", "h", "keyup", "super"], check=False)
        subprocess.run(["rastona", "einstellen", "diktat.taste="], check=False)
        subprocess.run(["pactl", "set-default-source", vorher], check=False)
        subprocess.run(["pactl", "unload-module", modul], check=False)
        ziel.unlink(missing_ok=True)


@probe
def sprachsteuerung():
    """Ein gesprochener Satz öffnet ein Programm, ohne KI und ohne dass der Satz in der Zwischenablage landet. Ausgeschaltet tut die Taste nichts."""
    from rastona import diktat
    if not any(diktat.bereit(m["id"]) for m in diktat.modelle()) or not all(map(shutil.which, ("espeak-ng", "pactl", "paplay"))):
        print("        ausgelassen: Spracherkennung, espeak-ng oder PulseAudio fehlt")
        return
    nimmt_auf = lambda: not subprocess.run(["pgrep", "-x", diktat.AUFNAHME[0]], capture_output=True).returncode     # noqa: E731
    dateien = lambda: [n for n, d in x.liste.items() if "dateien" in d.get("klasse", "").lower()]       # noqa: E731
    modul = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=probe"], capture_output=True, text=True, check=True).stdout.strip()
    vorher = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip()
    try:
        subprocess.run(["pactl", "set-default-source", "probe.monitor"], check=True)
        subprocess.run(["rastona", "einstellen", "sprache.an=ja", "sprache.antwortet=nein"], check=True)
        subprocess.run(["xclip", "-selection", "clipboard"], input="bleibt", text=True, check=True)
        fenster(0)
        da = set(dateien())
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["espeak-ng", "-v", "de", "-s", "130", "-w", t + "/s.wav", "Öffne Dateien."], check=True)
            subprocess.run(["xdotool", "keydown", "super", "keydown", "shift", "keydown", "space"], check=True)
            assert warte(nimmt_auf, 4), "Win+Umschalt+Leertaste hört nicht zu"
            time.sleep(.5)
            subprocess.run(["paplay", "--device=probe", t + "/s.wav"], check=True)
            time.sleep(.4)
            subprocess.run(["xdotool", "keyup", "space", "keyup", "shift", "keyup", "super"], check=True)
        assert warte(lambda: set(dateien()) - da, 20), "„Öffne Dateien“ öffnet nichts"
        assert subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout == "bleibt", "Der Satz liegt in der Zwischenablage"
        for n in set(dateien()) - da:
            x.schliesse(n)
        subprocess.run(["rastona", "einstellen", "sprache.an=nein"], check=True)
        assert warte(lambda: not nimmt_auf()), "Ausgeschaltet läuft die Aufnahme weiter"
    finally:
        subprocess.run(["xdotool", "keyup", "space", "keyup", "shift", "keyup", "super"], check=False)
        subprocess.run(["rastona", "einstellen", "sprache.an=", "sprache.antwortet="], check=False)
        subprocess.run(["pactl", "set-default-source", vorher], check=False)
        subprocess.run(["pactl", "unload-module", modul], check=False)


@probe
def diktieren_aus():
    """Ausgeschaltet fragt Win+H nicht mehr, die Taste ist frei, und nach dem Einschalten geht alles wieder."""
    from rastona import diktat
    if any(diktat.bereit(m["id"]) for m in diktat.modelle()):
        print("        ausgelassen: Mit geladener Spracherkennung öffnet sich keine Nachfrage")
        return
    fenster(1)
    auf = lambda: offen("Rastona")       # noqa: E731
    try:
        taste("super+h")
        assert warte(auf), "Keine Nachfrage beim ersten Win+H"
        subprocess.run(["rastona", "einstellen", "diktat.an=aus"], check=True)
        assert warte(lambda: not auf()), "Die Nachfrage bleibt offen"
        time.sleep(.5)
        taste("super+h")
        subprocess.run(["rastona", "tue", "diktieren"], check=False)
        assert not warte(auf, 1.5), "Win+H fragt noch"
        vergeben = x.anmelden({"Win+h": "probe"})
        x.anmelden({})
        assert not vergeben, "Win+H ist nicht frei"
        subprocess.run(["rastona", "einstellen", "diktat.an="], check=True)
        time.sleep(.8)
        taste("super+h")
        assert warte(auf), "Nach dem Einschalten keine Nachfrage"
        taste("Escape")
    finally:
        subprocess.run(["rastona", "einstellen", "diktat.an="], check=False)


def maus(px, py, *mehr):
    subprocess.run(["xdotool", "mousemove", str(round(px)), str(round(py)), *mehr], check=True)


def leiste():
    """Lage der Leiste (unten) und die Mitte des i-ten Programms: der Startknopf ist 1,12-mal so breit wie die Leiste hoch, ein Programm 70."""
    sx, sy, sb, sh = x.schirme()[0]
    fx, fy, fb, fh = x.frei(0)
    dick = sy + sh - fy - fh
    return lambda i: (sx + round(dick * 1.12) + 35 + 70 * i, sy + sh - dick // 2)


def eintraege():
    return json.loads((Path.home() / ".config/rastona/einstellungen.json").read_text("utf-8"))["leiste"]


def vorschaufenster():
    """Lage der Vorschau. Sie läuft am Fensterverwalter vorbei und steht deshalb nicht in dessen Liste."""
    aus = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Rastona-Vorschau$", "getwindowgeometry", "--shell"], capture_output=True, text=True).stdout
    w = dict(z.split("=") for z in aus.split() if "=" in z)
    return tuple(int(w[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")) if "WIDTH" in w else None


@probe
def vorschau_ueber_der_leiste():
    """Die Maus über einem offenen Programm zeigt sein Fenster; ein Klick auf das kleine Bild holt es nach vorn."""
    a, b = fenster(2)
    xterm = [i for i, k in enumerate(eintraege()) if "xterm" in k.lower()]     # angeheftet steht es weiter links
    wo = leiste()(xterm[0] if xterm else len(eintraege()))
    maus(wo[0], wo[1] - 300)
    time.sleep(.3)
    maus(*wo)
    assert warte(vorschaufenster), "keine Vorschau"
    time.sleep(.5)
    vx, vy, vb, vh = vorschaufenster()
    vorn = x.aktiv
    maus(wo[0], vy + vh - 30)
    time.sleep(.3)
    # Beide Karten nacheinander: Eine davon zeigt das Fenster, das gerade hinten liegt.
    for anteil in (.28, .72):
        maus(vx + vb * anteil, vy + vh * .6)
        time.sleep(.25)
        subprocess.run(["xdotool", "click", "1"], check=True)
        if warte(lambda: x.aktiv != vorn, 1.2):
            break
        maus(wo[0], wo[1] - 300)
        time.sleep(.6)
        maus(*wo)
        time.sleep(1)
        maus(wo[0], vy + vh - 30)
        time.sleep(.2)
    assert x.aktiv in (a, b) and x.aktiv != vorn, "das andere Fenster kommt nicht nach vorn"
    maus(wo[0], wo[1] - 500)
    assert warte(lambda: not vorschaufenster()), "Vorschau bleibt stehen"


def fahre(von, nach, dauer=.45, bogen=(0, 0)):
    """Die Maus fährt von einem Punkt zum anderen, wie mit der Hand geführt; mit `bogen` weicht sie unterwegs so weit aus und fährt sanft an."""
    beginn = time.monotonic()
    while (t := min(1, (time.monotonic() - beginn) / dauer)) < 1:
        if any(bogen):
            t = t * t * (3 - 2 * t)
        maus(*(a + (b - a) * t + um * math.sin(math.pi * t) for a, b, um in zip(von, nach, bogen)))
        time.sleep(.012)
    maus(*nach)


@probe
def schraeg_zur_vorschau():
    """Der direkte Weg vom Knopf zum äußersten Bild streift die Nachbarknöpfe; die Bilder bleiben trotzdem stehen."""
    fenster(3)
    n = [i for i, k in enumerate(eintraege()) if "xterm" in k.lower()]
    n = n[0] if n else len(eintraege())
    nachbar = subprocess.Popen(["xterm", "-class", "Nachbar", "-name", "nachbar", "-T", "nachbar", "-e", "cat"], stderr=subprocess.DEVNULL)
    try:
        assert warte(lambda: any(f["titel"] == "nachbar" for f in x.programme())), "kein Nachbar"
        sx, sy, sb, sh = x.schirme()[0]
        entlang = leiste()(n)[0]
        for seite in ("unten", "oben", "links", "rechts"):
            quer = seite in ("unten", "oben")
            with Leistenwerte(seite=seite):
                wo = {"unten": (entlang, sy + sh - 30), "oben": (entlang, sy + 30), "links": (sx + 30, sy + 37 + 74 * n), "rechts": (sx + sb - 30, sy + 37 + 74 * n)}[seite]
                daneben = lambda um: (wo[0] + um, wo[1]) if quer else (wo[0], wo[1] + um)
                for hinten in (False, True):        # davor steht ein geschlossenes Programm, dahinter ein offenes
                    for dauer in (.25, .6, 1.2):
                        maus(sx + sb // 2, sy + sh // 2)
                        assert warte(lambda: not vorschaufenster()), "Vorschau bleibt stehen"
                        maus(*wo)
                        assert warte(vorschaufenster), "keine Vorschau"
                        time.sleep(.3)
                        vx, vy, vb, vh = da = vorschaufenster()
                        ziel = {"unten": (vx + (vb - 40 if hinten else 40), vy + vh - 40), "oben": (vx + (vb - 40 if hinten else 40), vy + 40),
                                "links": (vx + 40, vy + (vh - 30 if hinten else 30)), "rechts": (vx + vb - 40, vy + (vh - 30 if hinten else 30))}[seite]
                        fahre(wo, ziel, dauer)
                        time.sleep(.5)
                        assert vorschaufenster() == da, f"springt weg: {seite}, {'dahinter' if hinten else 'davor'}, {dauer} s"
                # Langsame Bögen: erst flach an der Leiste entlang über ein geschlossenes Programm oder leere Leiste, dann zu den Bildern
                for dauer in (1.6, 2.6):
                    maus(sx + sb // 2, sy + sh // 2)
                    assert warte(lambda: not vorschaufenster()), "Vorschau bleibt stehen"
                    maus(*wo)
                    assert warte(vorschaufenster), "keine Vorschau"
                    time.sleep(.3)
                    vx, vy, vb, vh = da = vorschaufenster()
                    ziel = {"unten": (vx + 60, vy + vh - 70), "oben": (vx + 60, vy + 70), "links": (vx + 70, vy + 60), "rechts": (vx + vb - 70, vy + 60)}[seite]
                    fahre(wo, ziel, dauer, {"unten": (0, 30), "oben": (0, -30), "links": (-30, 0), "rechts": (30, 0)}[seite])
                    time.sleep(.5)
                    assert vorschaufenster() == da, f"springt im Bogen weg: {seite}, {dauer} s"
                # Wer an der Leiste entlangfährt, will den Nachbarn sehen; wer dort stehen bleibt, auch.
                maus(sx + sb // 2, sy + sh // 2)
                assert warte(lambda: not vorschaufenster())
                maus(*wo)
                assert warte(vorschaufenster)
                time.sleep(.3)
                breit = vorschaufenster()[2]
                fahre(wo, daneben(74), .15)
                assert warte(lambda: (vorschaufenster() or (0, 0, breit))[2] < breit, 1), "der Nachbar kommt nicht dran"
                fahre(daneben(74), daneben(-74), .2)
                assert warte(lambda: not vorschaufenster(), 1), "über einem geschlossenen Programm bleiben Bilder stehen"
    finally:
        nachbar.kill()


@probe
def leiste_versteckt_sich():
    fenster(1)
    sx, sy, sb, sh = x.schirme()[0]
    try:
        maus(sx + sb // 2, sy + sh // 3)
        subprocess.run(["rastona", "anpassen", "verstecken=an"], check=True)
        assert warte(lambda: x.frei(0)[3] >= sh - 3, 5), f"Fenster bekommen den Platz nicht: {x.frei(0)}"
        time.sleep(1)
        maus(sx, sy + sh - 1)
        time.sleep(.6)
        subprocess.run(["xdotool", "click", "1"], check=True)
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "Die Leiste kommt nicht hervor"
        taste("Escape")
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "verstecken"], check=True)
        assert warte(lambda: x.frei(0)[3] < sh - 20), "Die Leiste nimmt ihren Platz nicht zurück"


class Leistenwerte:
    """Optionen des Skins für die Dauer einer Probe."""
    def __init__(self, **werte):
        self.werte = werte

    def __enter__(self):
        self.setze(**self.werte)

    def setze(self, **werte):
        self.werte.update(werte)
        subprocess.run(["rastona", "anpassen", *(f"{k}={v}" for k, v in werte.items())], check=True)
        time.sleep(1.2)

    def __exit__(self, *_):
        taste("Escape")
        subprocess.run(["rastona", "zuruecksetzen", *self.werte], check=True)
        time.sleep(1)


def klick(wo, knopf="1", *mehr):
    maus(*wo)
    time.sleep(.15)
    subprocess.run(["xdotool", "click", *mehr, knopf], check=True)


@probe
def leiste_umordnen():
    """Bausteine stehen dort, wo die Option es sagt: hier zwei Knöpfe ganz links, der Startknopf fehlt."""
    fenster(2)
    sx, sy, sb, sh = x.schirme()[0]
    y = leiste()(0)[1]
    with Leistenwerte(inhalt="schreibtisch,uhr,luft,programme"):
        klick((sx + 12, y))
        assert warte(lambda: all(f["minimiert"] for f in x.programme())), "der Knopf links zeigt nicht den Schreibtisch"
        klick((sx + 90, y))
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "die Uhr steht nicht daneben"
        taste("Escape")
        time.sleep(.4)
        klick((sx + sb - 35, y))
        assert warte(lambda: any(not f["minimiert"] for f in x.programme())), "das letzte Programm steht nicht ganz rechts"


@probe
def zweite_leiste_bestuecken():
    """Die zweite Leiste hat eigene Bausteine; was dort steht, fehlt in der ersten."""
    fenster(2)
    sx, sy, sb, sh = x.schirme()[0]
    unten = leiste()(0)
    alle_zu = lambda: all(f["minimiert"] for f in x.programme())
    with Leistenwerte(zweitleiste="oben", zweitinhalt="schreibtisch,luft,programme", schreibtischstreifen="aus"):
        klick((sx + 12, sy + 12))
        assert warte(alle_zu), "der Knopf oben links zeigt nicht den Schreibtisch"
        klick((unten[0] + 70 * len(eintraege()), unten[1]))
        time.sleep(.6)
        assert alle_zu(), "die Programme stehen noch in der ersten Leiste"
        klick((sx + sb - 20, sy + 12))
        assert warte(lambda: not alle_zu()), "das letzte Programm steht nicht oben rechts"


@probe
def papierkorb_fragt_nach():
    """Ein Doppelklick auf „Papierkorb leeren“ öffnet nur die Rückfrage und beantwortet sie nicht gleich mit."""
    korb = Path.home() / ".local/share/Trash"
    neu = [korb / "files/rastona-probe", korb / "info/rastona-probe.trashinfo"]
    for f in neu:
        f.parent.mkdir(parents=True, exist_ok=True)
    neu[0].write_text("Probe")
    neu[1].write_text("[Trash Info]\nPath=/tmp/rastona-probe\nDeletionDate=2026-01-01T00:00:00\n")
    sx, sy, sb, sh = x.schirme()[0]
    y = leiste()(0)[1]
    try:
        with Leistenwerte(inhalt="papierkorb,luft,programme"):
            klick((sx + 30, y), "3")
            assert warte(lambda: offen("Rastona-Menü")), "kein Menü"
            time.sleep(.4)
            n = next(f["nr"] for f in x.liste.values() if f["titel"] == "Rastona-Menü")
            mx, my, mb, mh = x.rahmen(n)
            maus(mx + mb // 2, my + mh - 24 - 6 - 17)       # die letzte Zeile
            time.sleep(.2)
            subprocess.run(["xdotool", "click", "--repeat", "2", "--delay", "180", "1"], check=True)
            time.sleep(.6)
            assert offen("Rastona-Menü"), "der Doppelklick hat die Rückfrage beantwortet"
            assert neu[0].exists(), "der Papierkorb ist leer"
    finally:
        for f in neu:
            f.unlink(missing_ok=True)


@probe
def fenster_einzeln_in_der_leiste():
    """Ein Knopf je Fenster: Jeder holt genau seines."""
    fenster(0)
    n = [i for i, k in enumerate(eintraege()) if "xterm" in k.lower()]
    a, b = fenster(2)
    n = n[0] if n else len(eintraege())
    with Leistenwerte(gruppieren="nie"):
        for i, f in ((0, a), (1, b), (0, a)):
            klick(leiste()(n + i))
            assert warte(lambda: x.aktiv == f), f"Knopf {i} holt {x.liste.get(x.aktiv, {}).get('titel')}"


@probe
def mausrad_auf_programm():
    a, b = fenster(2)
    n = [i for i, k in enumerate(eintraege()) if "xterm" in k.lower()]
    wo = leiste()(n[0] if n else len(eintraege()))
    with Leistenwerte(radprogramm="fenster"):
        for knopf in "554":
            vorn = x.aktiv
            klick(wo, knopf)
            assert warte(lambda: x.aktiv in (a, b) and x.aktiv != vorn), "blättert nicht"
        # Schnell gedreht darf keine Raste verloren gehen: Mit drei Fenstern führen drei Rasten zum Ausgangspunkt, vier eins weiter.
        fenster(3)
        klick(wo, "5")
        time.sleep(1)
        lies()
        vorn = x.aktiv
        klick(wo, "5", "--repeat", "3", "--delay", "25")
        time.sleep(1)
        lies()
        assert x.aktiv == vorn, "schnelles Drehen verliert Rasten"
        klick(wo, "5", "--repeat", "4", "--delay", "25")
        time.sleep(1)
        lies()
        assert x.aktiv != vorn, "vier Rasten bei drei Fenstern stehen am Anfang"
        a, b = fenster(2)
        subprocess.run(["rastona", "anpassen", "radprogramm=klein"], check=True)
        time.sleep(1)
        klick(wo, "5")
        assert warte(lambda: all(x.liste[n]["minimiert"] for n in (a, b))), "verkleinert nicht"
        klick(wo, "4")
        assert warte(lambda: any(not x.liste[n]["minimiert"] for n in (a, b))), "holt nicht zurück"


@probe
def klick_zeigt_fensterbilder():
    """Auch wenn die Bilder unter der Maus abgeschaltet sind, öffnet ein Klick sie sofort."""
    fenster(2)
    n = [i for i, k in enumerate(eintraege()) if "xterm" in k.lower()]
    wo = leiste()(n[0] if n else len(eintraege()))
    maus(wo[0], wo[1] - 400)
    assert warte(lambda: not vorschaufenster())
    with Leistenwerte(klickmehrere="vorschau", vorschau="aus"):
        maus(*wo)
        time.sleep(1)
        assert not vorschaufenster(), "die Bilder sind abgeschaltet"
        klick(wo)
        assert warte(vorschaufenster, 1), "keine Bilder nach dem Klick"
        klick(wo)
        assert warte(lambda: not vorschaufenster(), 1), "der zweite Klick schließt sie nicht"


@probe
def leiste_weicht_aus():
    """Die Leiste bleibt stehen, bis ein Fenster ihren Platz braucht."""
    (a,) = fenster(1)
    sx, sy, sb, sh = x.schirme()[0]
    maus(sx + sb // 2, sy + sh // 3)

    def da():       # Klickt man auf den Startknopf, geht nur bei sichtbarer Leiste das Startmenü auf.
        klick((sx + 20, sy + sh - 20))
        auf = warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona", 1)
        if auf:
            taste("Escape")
        maus(sx + sb // 2, sy + sh // 3)
        time.sleep(.3)
        return auf
    with Leistenwerte(verstecken="an", versteckwann="beruehrt", versteckwarten=100, zeigwarten=1000):
        x.setze(a, (sx + 200, sy + 100, 500, 300))
        time.sleep(1)
        assert da(), "Die Leiste ist weg, obwohl nichts im Weg ist"
        x.setze(a, (sx, sy + sh - 400, 600, 400))
        time.sleep(1.2)
        assert not da(), "Die Leiste liegt auf dem Fenster"
        x.setze(a, (sx + 200, sy + 100, 500, 300))
        time.sleep(1.2)
        assert da(), "Die Leiste kommt nicht zurück"


@probe
def viele_programme():
    """Bei 24 Programmen bleiben Startknopf und Uhr erreichbar, der Rest steckt hinter „Mehr“."""
    fenster(0)
    for i in range(24):
        subprocess.Popen(["xterm", "-name", f"p{i}", "-class", f"P{i}", "-T", f"p{i}", "-e", "cat"], stderr=subprocess.DEVNULL)
    assert warte(lambda: sum(f["klasse"].startswith("P") for f in x.programme()) == 24, 12)
    time.sleep(1.5)
    sx, sy, sb, sh = x.schirme()[0]
    y = leiste()(0)[1]
    maus(sx + sb - 50, y)
    time.sleep(.2)
    subprocess.run(["xdotool", "click", "1"], check=True)
    assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "rastona"), "Die Uhr ist nicht erreichbar"
    taste("Escape")
    time.sleep(.5)
    # Der Knopf „Mehr“ liegt links neben dem Infobereich; der Reihe nach suchen, bis das Menü aufgeht.
    for px in range(sx + sb - 140, sx + sb - 420, -20):
        maus(px, y)
        time.sleep(.1)
        subprocess.run(["xdotool", "click", "1"], check=True)
        if warte(lambda: offen("Rastona-Menü"), .6):
            break
        taste("Escape")
        time.sleep(.3)
    assert offen("Rastona-Menü"), "„Mehr“ fehlt"

    def menue_bei():
        lies()
        n = next((n for n, f in x.liste.items() if f["klasse"] == "rastona" and f["titel"] == "Rastona-Menü" and not f["minimiert"]), None)
        return x.eigener_rahmen(n)[0] + 24 if n else None
    # Abwechselnd mit einem zweiten Menü anderer Breite: Jedes gehört an seinen Knopf.
    for wo, knopf in ((leiste()(6)[0], "3"), (px, "1"), (leiste()(8)[0], "3"), (px, "1")):
        taste("Escape")
        time.sleep(.4)
        maus(wo, y)
        time.sleep(.2)
        subprocess.run(["xdotool", "click", knopf], check=True)
        assert warte(lambda: menue_bei() is not None and abs(menue_bei() - wo) < 60, 2), f"Menü bei {menue_bei()} statt {wo}"
    vorn = x.aktiv
    taste("Down", "Return")
    assert warte(lambda: x.aktiv != vorn and x.liste.get(x.aktiv, {}).get("titel", "").startswith("p")), "Auswahl holt kein Fenster"


@probe
def vorschau_geht_mit_dem_programm():
    """Endet das Programm, während die Maus auf seinem Knopf steht, verschwindet die Vorschau. Endet nur eines von zweien, bleibt ein Bild."""
    fenster(0)
    a, b = (subprocess.Popen(["xterm", "-name", "allein", "-class", "Allein", "-T", t, "-e", "cat"], stderr=subprocess.DEVNULL) for t in ("a", "b"))
    assert warte(lambda: sum(f["klasse"] == "Allein" for f in x.programme()) == 2)
    time.sleep(1)
    wo = leiste()(len(eintraege()))
    maus(wo[0], wo[1] - 300)
    time.sleep(.3)
    maus(*wo)
    assert warte(vorschaufenster), "keine Vorschau"
    time.sleep(.5)
    breit = vorschaufenster()[2]
    a.terminate()
    assert warte(lambda: vorschaufenster() and vorschaufenster()[2] < breit - 100), "Das Bild des beendeten Fensters bleibt"
    b.terminate()
    assert warte(lambda: not vorschaufenster()), "Die Vorschau bleibt stehen"


@probe
def programm_ziehen():
    fenster(0)
    time.sleep(1.5)     # Nach vielen geschlossenen Fenstern rückt die Leiste noch zusammen.
    vorher, offene = eintraege(), len(x.programme())
    ort = leiste()

    def ziehe(von, um):
        maus(*ort(von))
        time.sleep(.2)
        subprocess.run(["xdotool", "mousedown", "1"], check=True)
        for i in range(1, 16):
            maus(ort(von)[0] + um * i / 15, ort(von)[1])
            time.sleep(.04)
        subprocess.run(["xdotool", "mouseup", "1"], check=True)
    ziehe(0, 150)
    gezogen = warte(lambda: eintraege() == [*vorher[1:3], vorher[0], *vorher[3:]])      # bei nur zwei Einträgen ans Ende
    danach = eintraege()
    if danach != vorher:        # von dort zurück, wo es wirklich liegt
        ziehe(danach.index(vorher[0]), -70 * danach.index(vorher[0]) - 10)
    assert gezogen, f"{vorher} wurde {danach}"
    assert len(x.programme()) == offene, "Ziehen hat ein Programm geöffnet"
    assert warte(lambda: eintraege() == vorher), "nicht zurück"


@probe
def luecke_zwischen_fenstern():
    a, = fenster(1)
    taste("super+Left")
    erwarte(a, "links")
    try:
        subprocess.run(["rastona", "anpassen", "luecke=20"], check=True)
        fx, fy, *_ = x.frei(0)
        assert warte(lambda: tuple(x.rahmen(a)[:2]) == (fx + 20, fy + 20)), x.rahmen(a)
    finally:
        subprocess.run(["rastona", "zuruecksetzen", "luecke"], check=True)
    assert warte(lambda: tuple(x.rahmen(a)[:2]) == tuple(x.frei(0)[:2])), "rückt nicht zurück"


@probe
def smiley_einsetzen():
    fenster(0)
    ziel = Path(tempfile.gettempdir()) / "rastona-smiley.txt"
    ziel.unlink(missing_ok=True)
    subprocess.run(["xclip", "-selection", "clipboard"], input="vorher", text=True, check=True)
    subprocess.Popen(["xterm", "-u8", "-T", "Brief", "-xrm", "XTerm*VT100.Translations: #override Shift <Key>Insert: insert-selection(CLIPBOARD)",
                      "-e", f"cat > {ziel}"], stderr=subprocess.DEVNULL)
    assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Brief")
    time.sleep(.4)
    taste("super+period")
    time.sleep(1)
    subprocess.run(["xdotool", "type", "pinguin"], check=True)
    time.sleep(.4)
    taste("Return")
    time.sleep(.9)
    taste("Return")
    assert warte(lambda: "🐧" in ziel.read_text("utf-8")), repr(ziel.read_text("utf-8"))
    assert warte(lambda: subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout == "vorher"), "Zwischenablage nicht zurück"


@probe
def neu_laden():
    """„rastona neustart“ lädt die Oberfläche neu; Fenster und Sitzung bleiben."""
    a, = fenster(1)
    alt = subprocess.run(["pgrep", "-f", "rastona.shell"], capture_output=True, text=True).stdout.split()
    subprocess.run(["rastona", "neustart"], check=True)
    assert warte(lambda: subprocess.run(["pgrep", "-f", "rastona.shell"], capture_output=True, text=True).stdout.split() not in (alt, []), 6), "nicht neu gestartet"
    assert warte(lambda: subprocess.run(["rastona", "tue", "gibtsnicht"], capture_output=True, text=True).stderr.startswith("Diese Aktion"), 12), "Oberfläche meldet sich nicht"
    lies()
    assert a in x.liste
    time.sleep(1.5)
    taste("super+Left")
    erwarte(a, "links")


@probe
def eigene_belegung():
    """Eigene Tasten, Fensterregeln und Automatik gelten sofort nach „rastona laden“, und der alte Stand kommt vollständig zurück."""
    def oberflaeche():
        return subprocess.run(["pgrep", "-f", "rastona[.]shell"], capture_output=True, text=True).stdout
    vorher = oberflaeche()
    with tempfile.TemporaryDirectory() as t:
        alt, neu, spur = Path(t) / "alt.json", Path(t) / "neu.json", Path(t) / "spur"
        subprocess.run(["rastona", "sichern", str(alt)], check=True)
        stand = json.loads(alt.read_text("utf-8"))
        neu.write_text(json.dumps({**stand, "tasten": {"Win+j": "links", "Win+Left": "", "Win+b": f"befehl:touch {spur}"},
                                   "regeln": [{"klasse": "XTerm", "titel": "zwei", "lage": "rechts"}]}), "utf-8")
        try:
            subprocess.run(["rastona", "laden", str(neu), "--mit-befehlen"], check=True)
            time.sleep(1.5)
            a, b = fenster(2)
            erwarte(b, "rechts")
            x.aktiviere(a)
            assert warte(lambda: x.aktiv == a)
            taste("super+Left")
            time.sleep(.5)
            assert platz(a) != "links", "die alte Taste gilt noch"
            taste("super+j")
            erwarte(a, "links")
            taste("super+b")
            assert warte(spur.exists), "der Befehl läuft nicht"
        finally:
            subprocess.run(["rastona", "laden", str(alt)], check=True)
            time.sleep(1.5)
        assert json.loads((Path.home() / ".config/rastona/einstellungen.json").read_text("utf-8"))["tasten"] == stand["tasten"]
        c, = fenster(1)
        taste("super+Left")
        erwarte(c, "links")
        subprocess.run(["xdotool", "keydown", "super"], check=True)     # zeigt die Tastenhilfe; nach geänderten Tasten stürzte sie einmal ab
        time.sleep(1.2)
        subprocess.run(["xdotool", "keyup", "super"], check=True)
    assert oberflaeche() == vorher, "die Oberfläche ist abgestürzt"


@probe
def skin_bringt_bedienung_mit():
    """Skin 12 setzt die Fensterknöpfe nach links und dreht das Rollen um; der nächste Skin nimmt beides zurück, die eigene Wahl bleibt."""
    def wert(k):
        return subprocess.run(["rastona", "einstellen", k], capture_output=True, text=True, check=True).stdout.strip()

    def leiste_ist(folge):
        rc = Path.home() / ".cache/rastona/openbox.xml"
        assert warte(lambda: f"<titleLayout>{folge}</titleLayout>" in rc.read_text("utf-8")), f"Fensterknöpfe nicht {folge}"
    vorher = {k: Einstellungen()["system"].get(k) for k in ("fenster.knoepfe", "maus.natuerlich", "skin.bedienung")}
    skin = Einstellungen()["skin"]
    try:
        subprocess.run(["rastona", "einstellen", *(f"{k}=" for k in vorher)], check=True)
        subprocess.run(["rastona", "setze", "ampel"], check=True)
        leiste_ist("CIML")
        assert wert("maus.natuerlich") == "an"
        a, = fenster(1)
        r = x.rahmen(a)
        maus(r[0] + 18, r[1] + 15, "click", "1")
        assert warte(lambda: a not in x.liste), "der linke Punkt schließt nicht"
        subprocess.run(["rastona", "einstellen", "fenster.knoepfe=rechts"], check=True)
        leiste_ist("LIMC")
        subprocess.run(["rastona", "einstellen", "fenster.knoepfe=", "skin.bedienung=aus"], check=True)
        leiste_ist("LIMC")
        assert wert("maus.natuerlich") == "aus"
        subprocess.run(["rastona", "einstellen", "skin.bedienung="], check=True)
        leiste_ist("CIML")
        subprocess.run(["rastona", "setze", "vertraut"], check=True)
        leiste_ist("NLIMC")
        assert wert("maus.natuerlich") == "aus"
    finally:
        subprocess.run(["rastona", "setze", skin], check=True)
        subprocess.run(["rastona", "einstellen", *(f"{k}=" + ("" if v is None else {True: "an", False: "aus"}.get(v, v)) for k, v in vorher.items())], check=True)
        time.sleep(1.5)


@probe
def jede_seite_der_einstellungen():
    """Jeder Bereich öffnet sich und bleibt stehen, auch wenn Expertenseiten verborgen sind."""
    katalog = json.loads((Path(__file__).resolve().parent.parent / "rastona/daten/system.json").read_text("utf-8"))
    protokoll = Path.home() / ".cache/rastona/sitzung.log"
    vorher = protokoll.read_text("utf-8", "replace").count(".qml:") if protokoll.exists() else 0
    for s in katalog:
        subprocess.run(["rastona", "tue", "einstellungen-" + s["id"]], check=True)
        time.sleep(.5)
    assert warte(lambda: any(f["titel"] == "Einstellungen" for f in x.liste.values())), "Einstellungen gehen nicht auf"
    if protokoll.exists():
        assert protokoll.read_text("utf-8", "replace").count(".qml:") == vorher, "QML meldet Fehler, siehe Protokoll"
    x.aktiviere(next(n for n, f in x.liste.items() if f["titel"] == "Einstellungen"))
    time.sleep(.3)
    taste("alt+F4")
    assert warte(lambda: not any(f["titel"] == "Einstellungen" and not f["minimiert"] for f in x.liste.values()))


@probe
def skinwechsel_ohne_schwarz():
    """picom setzt beim Wechsel kurz aus. Neben der Leiste, wo ihr Schatten liegt, darf dabei nie ein schwarzer Streifen stehen."""
    fenster(0)
    sx, sy, sb, sh = x.schirme()[0]
    leer = 0

    def schattenzeichner():
        return subprocess.run(["pgrep", "-x", "picom"], capture_output=True, text=True).stdout

    def grund():
        e = x.wurzel.get_full_property(x.a("_XROOTPMAP_ID"), 0)
        return e and list(e.value)
    vorher, grund_vorher = schattenzeichner(), grund()
    try:
        for i, nummer in enumerate((8, 9, 8, 9, 4, 11, 1, 2, 11)):
            subprocess.run(["rastona", "setze", str(nummer)], check=True)
            ende, bilder = time.monotonic() + (1.8 if i % 3 else .6), 0         # mal in Ruhe, mal dicht hintereinander
            while time.monotonic() < ende:
                fx, fy, fb, fh = x.frei(0)
                for px, py in ((sx + sb // 2, fy + fh - 4), (fx + 4, sy + sh // 2)):
                    punkt = bytes(x.wurzel.get_image(px, py, 1, 1, 2, 0xffffffff).data)[:3]
                    leer += punkt == bytes(3)
                bilder += 1
            assert bilder > 20, f"zu wenige Aufnahmen: {bilder}"
        assert not leer, f"{leer} schwarze Bildpunkte beim Wechsel"
        rest = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Rastona-Vorhang$"], capture_output=True, text=True).stdout.split()
        assert not rest, "Das Standbild bleibt stehen"
        assert grund() == grund_vorher, "Das Standbild bleibt als Hintergrund eingetragen"
        assert vorher and schattenzeichner() == vorher, "picom ist beim Wechsel abgestürzt"
    finally:
        subprocess.run(["rastona", "setze", "lichtkante"], check=True)


@probe
def windows_programm():
    """Ein Doppelklick auf eine .exe öffnet den Assistenten; Eingabe startet nichts ungefragt, Esc schließt."""
    from test_windows import exe
    fenster(0)
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "Mein Spiel & $(x).exe"
        p.write_bytes(exe(werte={"ProductName": "Rastonaprobe"}))
        subprocess.Popen(["gio", "open", str(p)], env={**os.environ, "XDG_CURRENT_DESKTOP": "Rastona:GTK"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def da():
            return [f for f in x.programme() if f["klasse"] == "rastona-windows"]
        assert warte(da, 8), "der Assistent öffnet sich nicht"
        n = da()[0]["nr"]
        assert warte(lambda: x.aktiv == n)
        taste("Return")
        time.sleep(1)
        lies()
        assert [f["nr"] for f in x.programme()] == [n], "Eingabe hat etwas gestartet"
        taste("Escape")
        assert warte(lambda: not da()), "Esc schließt nicht"


@probe
def geheimfach():
    """Ein Geheimfach öffnet sich mit dem Passwort, zeigt sich in „Dateien“, behält Gelöschtes und Vorschauen bei sich und schließt sich beim Sperren."""
    from rastona import geheim
    fenster(0)
    p = "Rastona Probe 4711"
    with tempfile.TemporaryDirectory() as t:
        ort = geheim.lege_an("Rastonaprobe", p, wo=t)
        try:
            geheim.merke(ort, beim_sperren=True)
            los = subprocess.Popen(["rastona", "verschluesseln", "--oeffne", ort], stderr=subprocess.DEVNULL)

            def da():
                return [f for f in x.programme() if f["klasse"] == "rastona-verschluesseln"]
            assert warte(da, 8), "das Fenster öffnet sich nicht"
            assert warte(lambda: x.aktiv == da()[0]["nr"])
            time.sleep(1)
            subprocess.run(["xdotool", "type", "--delay", "15", "falsch"], check=True)
            taste("Return")
            time.sleep(2.5)
            assert not geheim.finde(ort)["offen"], "ein falsches Passwort öffnet"
            taste("ctrl+a")
            subprocess.run(["xdotool", "type", "--delay", "15", p], check=True)
            taste("Return")
            assert warte(lambda: geheim.finde(ort)["offen"], 10), "das richtige Passwort öffnet nicht"
            offen = Path(geheim.finde(ort)["offen"])
            assert warte(lambda: los.poll() == 0, 6), "nach dem Öffnen bleibt das Fenster stehen"
            assert warte(lambda: any(f["klasse"] == "rastona-dateien" for f in x.programme()), 8), "„Dateien“ zeigt das Fach nicht"
            (offen / "geheim.txt").write_text("x")
            Gio.File.new_for_path(str(offen / "geheim.txt")).trash(None)
            assert list(offen.glob(".Trash-*/files/geheim.txt")), "Gelöschtes verlässt das Fach"
            from rastona.dateibilder import vorschau
            bild = Path(__file__).resolve().parent.parent / "docs/bilder"
            shutil.copy(next(bild.glob("*.png")), offen / "bild.png")
            v = vorschau((offen / "bild.png").as_uri(), str(offen / "bild.png"), 1, "image/png")
            assert v.startswith(os.environ["XDG_RUNTIME_DIR"]), f"die Vorschau liegt auf der Festplatte: {v}"
            subprocess.run(["rastona", "verschluesseln", "--sperren"], check=True)
            assert not geheim.finde(ort)["offen"] and not offen.exists() and not Path(v).exists(), "beim Sperren bleibt es offen"
        finally:
            o = (geheim.finde(ort) or {}).get("offen")
            if o:
                geheim.schliesse(o, True)
            geheim.vergiss(ort)
            for f in x.programme():
                x.schliesse(f["nr"])


@probe
def umzug_von_windows():
    """Der Umzugshelfer holt mit der Tastatur Dateien aus der Kopie eines Windows-Kontos und ersetzt dabei nichts."""
    fenster(0)
    with tempfile.TemporaryDirectory() as t:
        for w in ("Users/Probe/NTUSER.DAT", "Users/Probe/Rastonaprobe/a.txt"):
            (Path(t) / w).parent.mkdir(parents=True, exist_ok=True)
            (Path(t) / w).write_text("neu")
        ziel = Path.home() / "Von Windows/Rastonaprobe"
        ziel.mkdir(parents=True)
        (ziel / "a.txt").write_text("alt")
        try:
            subprocess.Popen(["rastona", "umzug", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            def da():
                return [f for f in x.programme() if f["klasse"] == "rastona-umzug"]
            assert warte(da, 8), "der Umzugshelfer öffnet sich nicht"
            assert warte(lambda: x.aktiv == da()[0]["nr"])
            time.sleep(1)
            taste("Return")
            assert warte(lambda: (ziel / "a (2).txt").exists(), 6), "nichts kopiert"
            assert (ziel / "a.txt").read_text() == "alt" and (ziel / "a (2).txt").read_text() == "neu"
            time.sleep(1)
            taste("Escape")
            assert warte(lambda: not da()), "Esc schließt nicht"
        finally:
            shutil.rmtree(ziel)
            if not any(ziel.parent.iterdir()):
                ziel.parent.rmdir()


def terminals():
    return [f for f in x.programme() if f["klasse"].startswith(("rastona-terminal", "rastona-server-"))]


class Tippe:
    """Tippt im Terminal von Rastona und liest, was die Shell darin sieht."""
    def __enter__(self):
        subprocess.run(["pkill", "-f", "start.py rastona terminal"], check=False)
        fenster(0)
        assert warte(lambda: not terminals()), "altes Terminal bleibt offen"
        self.ort = tempfile.TemporaryDirectory()
        return self

    def __exit__(self, *_):
        subprocess.run(["pkill", "-f", "start.py rastona terminal"], check=False)
        warte(lambda: not terminals())
        self.ort.cleanup()

    nummer = 0

    def frage(self, befehl):
        """Führt einen Befehl im Feld aus, das gerade die Tasten bekommt, und gibt seine Ausgabe zurück."""
        self.nummer += 1
        ziel = Path(self.ort.name) / str(self.nummer)
        time.sleep(.6)
        subprocess.run(["xdotool", "type", "--delay", "8", f"{befehl} > {ziel}.x; mv {ziel}.x {ziel}\n"], check=True)
        assert warte(ziel.exists, 6), f"keine Antwort auf: {befehl}"
        return ziel.read_text().strip()


def neue_fenster(wo):
    """Die übrigen Proben rechnen mit frei liegenden Fenstern; nur wer den gemerkten Platz prüft, stellt die Vorgabe („“) ein."""
    subprocess.run(["rastona", "einstellen", f"fenster.wo={wo}"], check=True)
    warte(lambda: False, .8)


@probe
def programme_kommen_an_ihren_platz():
    """Ohne Liste gilt es für jedes Programm. Ein nie bewegtes Extrafenster verdirbt dem Hauptfenster den Platz nicht."""
    def auf(titel, *mehr):
        subprocess.Popen(["xterm", "-class", "Beispiel", "-T", titel, *mehr, "-e", "cat"], stderr=subprocess.DEVNULL)
        assert warte(lambda: any(f["titel"] == titel for f in x.programme())), f"{titel} öffnet sich nicht"
        warte(lambda: False, 2.6)        # vorher gilt eine Bewegung ohne Maus und Win-Taste als Eigenheit des Programms
        return next(f["nr"] for f in x.programme() if f["titel"] == titel)

    def zu(n):
        warte(lambda: False, .4)
        x.schliesse(n)
        assert warte(lambda: n not in x.liste)

    nah = lambda n, r: all(abs(i - j) <= 20 for i, j in zip(x.rahmen(n), r))     # noqa: E731    xterm wächst nur in ganzen Zeichen
    fenster(0)
    neue_fenster("")
    try:
        n = auf("haupt")
        ziel = (70, 90, 700, 480)
        x.setze(n, ziel)
        zu(n)
        n = auf("haupt")
        assert nah(n, ziel), ("öffnet sich woanders", x.rahmen(n))
        m = auf("zweites")
        assert not nah(m, ziel), "Das zweite verdeckt das erste"
        zu(m)
        zu(n)
        n = auf("haupt")
        assert nah(n, ziel), ("Das nie bewegte zweite hat den Platz verändert", x.rahmen(n))
        for taste_, p in (("super+Right", "rechts"), ("super+Up", "obenrechts")):
            x.aktiviere(n)
            assert warte(lambda: x.aktiv == n)
            taste(taste_)
            erwarte(n, p)
            zu(n)
            n = auf("haupt")
            erwarte(n, p)
        x.mache_gross(n)
        assert warte(lambda: x.liste[n]["gross"])
        zu(n)
        n = auf("haupt")
        assert warte(lambda: x.liste[n]["gross"]), "öffnet sich nicht wieder ganz groß"
        zu(n)
    finally:
        neue_fenster("mitte")
        fenster(0)


@probe
def fenster_kommen_an_ihren_platz():
    """Terminal und Dateien gehen dort wieder auf, wo sie zugingen, auch neben einem angedockten Widget; ein zweites verdeckt das erste nicht."""
    neue_fenster("")
    def auf(was):
        vorher = {f["nr"] for f in x.programme()}
        subprocess.Popen(["rastona", was], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        neu = lambda: [f["nr"] for f in x.programme() if f["nr"] not in vorher and f["klasse"] == "rastona-" + was]
        assert warte(neu, 12), f"{was} öffnet sich nicht"
        warte(lambda: False, 2.6)
        return neu()[0]

    def liegt(n, r):
        return warte(lambda: all(abs(i - j) <= 2 for i, j in zip(x.rahmen(n), r)))

    def zu(n):
        warte(lambda: False, .4)
        x.schliesse(n)
        assert warte(lambda: n not in x.liste)

    datei = ordner() / "widgets.json"
    alt = datei.read_bytes() if datei.is_file() else None
    with Tippe():
        try:
            for was in ("terminal", "dateien"):
                n = auf(was)
                for r in ((60, 200, 900, 560), (90, 60, 860, 600)):
                    warte(lambda: False, .6)
                    x.setze(n, r)
                    assert liegt(n, r), (was, x.rahmen(n), r)
                    zu(n)
                    n = auf(was)
                    assert liegt(n, r), (was, "öffnet sich woanders", x.rahmen(n), r)
                x.lege(n, "rechts")
                assert warte(lambda: platz(n) == "rechts")
                zu(n)
            o = {"immer": True, "ebene": "platz", "ecke": "ro", "dx": 8, "dy": 8, "kbreite": 300, "text": "Hallo"}
            breit = x.frei(0)[2]
            lege_widgets(json.dumps({"spalten": [[{"id": "rand", "art": "notiz", "o": o}], [], []]}).encode())
            assert warte(lambda: x.frei(0)[2] == breit - 308, 8), "Kein Platz für das Widget"
            warte(lambda: False, 2)
            for was in ("terminal", "dateien"):
                n = auf(was)
                assert warte(lambda: platz(n) == "rechts"), (was, "liegt nicht rechts neben dem Widget", x.rahmen(n), x.frei(0))
                m = auf(was)
                warte(lambda: False, .5)
                assert platz(m) != "rechts", (was, "Das zweite verdeckt das erste", x.rahmen(m))
                zu(m)
                zu(n)
        finally:
            lege_widgets(alt)
    neue_fenster("mitte")
    warte(lambda: False, 3)


@probe
def terminal_teilen_und_reiter():
    """Halbieren, vierteln und zurück; herausnehmen und zurücklegen. Die Shells laufen dabei weiter."""
    with Tippe() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8), "Win+T öffnet kein Terminal"
        erste = t.frage("echo $$")
        _z, breit = map(int, t.frage("stty size").split())
        taste("ctrl+shift+2")
        zweite = t.frage("echo $$")
        assert zweite != erste, "kein neues Feld"
        halb = int(t.frage("stty size").split()[1])
        assert abs(halb - breit / 2) < 6, f"{halb} statt {breit / 2} Spalten"
        taste("alt+Left")
        assert t.frage("echo $$") == erste, "Alt+Links wechselt nicht"
        taste("ctrl+shift+4")
        assert t.frage("echo $$") == erste
        zeilen = int(t.frage("stty size").split()[0])
        assert zeilen < _z * .55, f"{zeilen} Zeilen im Viertel, vorher {_z}"
        taste("ctrl+shift+1")
        assert t.frage("echo $$") == erste and int(t.frage("stty size").split()[1]) == breit, "nicht wieder ganz"
        taste("alt+2")
        assert t.frage("echo $$") == zweite, "die zweite Hälfte ist kein Reiter geworden"
        taste("ctrl+shift+o")
        assert warte(lambda: len(terminals()) == 2), "kein eigenes Fenster"
        assert t.frage("echo $$") == zweite, "die Shell überlebt den Umzug nicht"
        taste("ctrl+shift+o")
        assert warte(lambda: len(terminals()) == 1), "nicht zurück"
        assert t.frage("echo $$") == zweite
        n = terminals()[0]["nr"]
        taste("super+Left")
        erwarte(n, "links")


@probe
def vierteln_fragt_nach_offenen():
    """Sind mehrere Reiter offen, fragt das Vierteln: alle nehmen, einzeln wählen oder alles neu. Keine Shell geht dabei verloren."""
    def frage_da():
        return any(f["titel"] == "Vierteln" for f in x.programme())

    def viertel(*tasten):
        taste("ctrl+shift+4")
        assert warte(frage_da), "Vierteln fragt nicht"
        time.sleep(.4)
        for k in tasten:
            taste(k)
            time.sleep(.3)
        assert warte(lambda: not frage_da()), "die Frage bleibt stehen"
    with Tippe() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8)
        shells = [t.frage("echo $$")]
        for _ in range(3):
            taste("ctrl+shift+t")
            shells.append(t.frage("echo $$"))
        taste("alt+1")
        viertel("Escape")
        assert t.frage("echo $$") == shells[0]
        viertel("1")                                    # alle: vier Reiter werden vier Felder
        assert t.frage("echo $$") == shells[0]
        for richtung, i in (("Right", 1), ("Down", 3), ("Left", 2)):
            taste("alt+" + richtung)
            assert t.frage("echo $$") == shells[i], f"Reiter {i + 1} liegt nicht an seinem Platz"
        taste("alt+Up")
        taste("ctrl+shift+1")
        taste("ctrl+shift+4")                           # eben erst weggelegt: kommt ohne Frage zurück
        time.sleep(.5)
        assert not frage_da(), "fragt, obwohl nur die eigenen Felder zurückkommen"
        assert t.frage("echo $$") == shells[0]
        taste("ctrl+shift+1")
        taste("ctrl+shift+t")                           # ein fünfter; von ihm aus einzeln wählen: nur Reiter 2
        fuenf = t.frage("echo $$")
        viertel("2", "Tab", "space", "Return")          # die Tasten bleiben im ersten Feld; ein Alt+Pfeil ohne Nachbarn ginge an die Shell
        assert t.frage("echo $$") == fuenf
        taste("alt+Right")
        assert t.frage("echo $$") == shells[1], "der angehakte Reiter fehlt"
        taste("alt+Down")
        assert t.frage("echo $$") not in shells, "ein nicht gewählter Reiter wurde genommen"
        for i, s in enumerate((0, 2, 3)):               # die übrigen sind weiter Reiter
            taste(f"alt+{i + 1}")
            assert t.frage("echo $$") == shells[s], f"Reiter {s + 1} ging verloren"
        viertel("3")
        taste("alt+Right")
        assert t.frage("echo $$") not in shells, "„Alles neu“ nimmt einen offenen Reiter"


@probe
def letzte_ausgabe_kopieren():
    """Strg+Umschalt+A kopiert, was der letzte Befehl geschrieben hat: auch Gerolltes, Umbrochenes und in einem Programm mit eigener Eingabezeile."""
    def kopiert(was, *tun):
        subprocess.run(["xclip", "-selection", "clipboard"], input="leer", text=True, check=True)
        for t in tun:
            subprocess.run(["xdotool", "type", "--delay", "8", t + "\n"], check=True)
            time.sleep(.7)
        taste("ctrl+shift+a")

        def da():
            return subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout
        assert warte(lambda: da() == was), f"{tun}: {da()[:200]!r} statt {was[:200]!r}"
    with Tippe() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8)
        t.frage("echo $$")
        kopiert("\n".join(map(str, range(1, 301))), "seq 300")
        kopiert("hallo", "echo davor", "echo hallo", "cd .", "")
        kopiert("ohne Ende", "printf 'ohne Ende'")
        kopiert("x" * 400, "printf 'x%.0s' $(seq 400); echo")
        taste("super+Left")         # andere Breite: Die Zeilen liegen nun woanders
        time.sleep(.8)
        kopiert("x" * 400)
        kopiert("eins\nja\nzwei", "echo eins; read a; echo zwei", "ja")
        kopiert("42", "python3 -q", "6*7")
        kopiert("rest", "exit()", "clear; echo rest")


@probe
def terminal_mit_der_maus():
    """Ein Reiter lässt sich ins Freie ziehen und wieder in die Reihe des ersten Fensters legen."""
    with Tippe() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8)
        time.sleep(.6)
        taste("super+q")
        a = terminals()[0]["nr"]
        erwarte(a, "obenlinks")
        taste("ctrl+shift+t")
        shell = t.frage("echo $$")
        ax, ay, ab, ah = x.rahmen(a)
        taste("alt+1")
        time.sleep(.3)
        ziehe((ax + 40, ay + 22), (ax + ab + 200, ay + ah + 100))
        assert warte(lambda: len(terminals()) == 2), "Herausziehen öffnet kein Fenster"
        b = next(f["nr"] for f in terminals() if f["nr"] != a)
        time.sleep(.8)
        bx, by, _b, _h = x.rahmen(b)
        ziehe((bx + 40, by + 22), (ax + ab // 2, ay + 22))
        assert warte(lambda: len(terminals()) == 1), "Zurücklegen klappt nicht"
        taste("ctrl+shift+Tab")
        taste("alt+1")
        assert t.frage("echo $$") == shell


def dateifenster():
    return [f for f in x.programme() if f["klasse"] == "rastona-dateien"]


def ziehe(a, b):
    """Mit gedrückter Maustaste von a nach b, in kleinen Schritten wie eine Hand."""
    subprocess.run(["xdotool", "mousemove", *map(str, a), "sleep", ".2", "mousedown", "1", "sleep", ".2"], check=True)
    for i in range(1, 13):
        subprocess.run(["xdotool", "mousemove", *(str(round(p + (q - p) * i / 12)) for p, q in zip(a, b)), "sleep", ".04"], check=True)
    subprocess.run(["xdotool", "sleep", ".3", "mouseup", "1"], check=True)


class Gemischt(Tippe):
    """Ein Fenster von „Dateien“ für gemischte Reiter, dazu ein Browser aus Pappe: ein xterm, das sich als Browser ausgibt."""
    EINTRAG = Path.home() / ".local/share/applications/rastonaprobe-browser.desktop"
    ART = "x-scheme-handler/https"

    def __enter__(self):
        super().__enter__()
        self.zu()
        self.EINTRAG.parent.mkdir(parents=True, exist_ok=True)
        self.EINTRAG.write_text("[Desktop Entry]\nType=Application\nName=Probebrowser\nExec=xterm -class Rastonaprobe -T \"Wetter - Probebrowser\"\nStartupWMClass=Rastonaprobe\n"
                                f"Categories=Network;WebBrowser;\nMimeType={self.ART};\n")
        self.vorher = Gio.AppInfo.get_default_for_type(self.ART, False)
        Gio.DesktopAppInfo.new_from_filename(str(self.EINTRAG)).set_as_default_for_type(self.ART)
        return self

    def __exit__(self, *a):
        self.zu()
        Gio.AppInfo.reset_type_associations(self.ART)
        if self.vorher:
            self.vorher.set_as_default_for_type(self.ART)
        self.EINTRAG.unlink(missing_ok=True)
        super().__exit__(*a)

    @staticmethod
    def zu():
        subprocess.run(["pkill", "-f", "start.py rastona dateien"], check=False)
        assert warte(lambda: not dateifenster()), "altes Fenster von „Dateien“ bleibt offen"
        subprocess.run(["pkill", "-x", "xterm"], check=False)

    def oeffne(self):
        subprocess.Popen(["rastona", "dateien", self.ort.name], stderr=subprocess.DEVNULL)
        assert warte(lambda: len(dateifenster()) == 1, 8), "„Dateien“ öffnet sich nicht"
        n = dateifenster()[0]["nr"]
        assert warte(lambda: x.aktiv == n)
        time.sleep(.5)
        return n

    def terminal_dazu(self, n):
        taste("alt+t")
        assert warte(lambda: x.liste[n]["titel"] != Path(self.ort.name).name, 8), "kein Reiter für das Terminal"
        time.sleep(1.5)
        return self.frage("echo $$")

    def browser_dazu(self, n):
        taste("ctrl+shift+b")           # im Terminal; vor einem Ordner wäre es Alt+B
        assert warte(lambda: x.liste[n]["titel"] == "Wetter", 8), f"kein Browser im Reiter: {x.liste[n]['titel']}"
        assert warte(lambda: not any(f["klasse"] == "Rastonaprobe" for f in x.programme())), "der Browser steht noch daneben"
        time.sleep(.5)
        return self.frage("echo $$")


@probe
def reiter_mischen():
    """Ordner, Terminal und Browser in einem Fenster: wechseln, andocken, teilen, schließen."""
    with Gemischt() as t:
        n, ordner = t.oeffne(), Path(t.ort.name).name
        shell = t.terminal_dazu(n)
        assert t.frage("pwd") == t.ort.name, "das Terminal beginnt nicht im Ordner"
        netz = t.browser_dazu(n)
        assert not terminals() and len(dateifenster()) == 1, "es sind mehrere Fenster"
        taste("alt+1")
        assert warte(lambda: x.liste[n]["titel"] == ordner), "Alt+1 zeigt nicht den Ordner"
        taste("alt+2")
        assert t.frage("echo $$") == shell, "Alt+2 führt nicht zum Terminal"
        taste("alt+Next")
        assert t.frage("echo $$") == netz, "Alt+Bild ab führt nicht zum Browser"
        taste("alt+2")
        taste("super+Up")
        assert warte(lambda: x.liste[n]["gross"]), "nicht groß"
        breit = int(t.frage("stty size").split()[1])
        taste("super+Down")
        assert warte(lambda: not x.liste[n]["gross"])
        taste("super+Left")
        erwarte(n, "links")
        assert int(t.frage("stty size").split()[1]) < breit, "der Gast folgt der Größe des Fensters nicht"
        subprocess.Popen(["xterm", "-T", "davor", "-e", "cat"], stderr=subprocess.DEVNULL)
        assert warte(lambda: any(f["titel"] == "davor" and x.aktiv == f["nr"] for f in x.programme()))
        x.aktiviere(n)
        assert warte(lambda: x.aktiv == n)
        assert t.frage("echo $$") == shell, "nach dem Zurückkehren gehen die Tasten nicht ins Terminal"
        taste("ctrl+shift+2")
        zweite = t.frage("echo $$")
        taste("ctrl+shift+1")
        assert t.frage("echo $$") == zweite
        taste("alt+3")
        assert t.frage("echo $$") == shell, "die andere Hälfte ist kein Reiter geworden"
        taste("alt+4")
        assert t.frage("echo $$") == netz, "der Browser ist nicht nach hinten gerückt"
        subprocess.run(["xdotool", "type", "exit\n"], check=True)
        assert warte(lambda: x.liste[n]["titel"] != "Wetter"), "der Reiter des Browsers bleibt stehen"
        taste("alt+F4")
        assert warte(lambda: not dateifenster()), "das Fenster schließt nicht mit seinen Gästen"
        time.sleep(.5)
        assert not Path(f"/proc/{shell}").exists(), "die Shell läuft ohne Fenster weiter"


@probe
def reiter_ziehen():
    """Terminal und Browser aus der Reihe ziehen und zurücklegen; beide laufen dabei weiter."""
    with Gemischt() as t:
        n = t.oeffne()
        taste("super+q")
        erwarte(n, "obenlinks")
        shell = t.terminal_dazu(n)
        rx, ry, rb, rh = x.rahmen(n)
        reiter = lambda i: (rx + 40 + i * round(min(214, (rb - 238 - 61) / k - 4) + 4), ry + 22)     # noqa: E731
        k = 2
        ziehe(reiter(1), (rx + rb + 200, ry + rh + 60))
        assert warte(lambda: len(terminals()) == 1), "Herausziehen öffnet kein Terminalfenster"
        time.sleep(.8)
        assert t.frage("echo $$") == shell, "die Shell überlebt den Umzug nicht"
        tx, ty, _b, _h = x.rahmen(terminals()[0]["nr"])
        ziehe((tx + 40, ty + 22), (rx + rb - 200, ry + 22))
        assert warte(lambda: not terminals()), "Zurücklegen in „Dateien“ klappt nicht"
        time.sleep(.5)
        x.aktiviere(n)
        taste("alt+2")
        assert t.frage("echo $$") == shell
        netz = t.browser_dazu(n)
        k = 3
        ziehe(reiter(2), (rx + rb + 200, ry + rh + 60))
        assert warte(lambda: any(f["klasse"] == "Rastonaprobe" for f in x.programme())), "der Browser wird kein eigenes Fenster"
        x.aktiviere(next(f["nr"] for f in x.programme() if f["klasse"] == "Rastonaprobe"))
        assert t.frage("echo $$") == netz
        # Das Terminal ist der letzte Reiter und zieht in ein zweites Fenster um; das erste verschwindet.
        x.aktiviere(n)
        assert warte(lambda: x.aktiv == n)
        taste("alt+1")
        time.sleep(.2)      # sonst geht Strg+W noch ins Terminal
        taste("ctrl+w")
        subprocess.run(["rastona", "dateien", "/"], check=True)
        assert warte(lambda: len(dateifenster()) == 2 and x.aktiv in [f["nr"] for f in dateifenster() if f["nr"] != n]), "kein zweites Fenster"
        m = x.aktiv
        taste("super+s")
        erwarte(m, "untenrechts")
        mx, my, mb, _h = x.rahmen(m)
        ziehe(reiter(0), (mx + mb - 200, my + 22))
        assert warte(lambda: [f["nr"] for f in dateifenster()] == [m]), "das leere Fenster bleibt stehen"
        assert t.frage("echo $$") == shell


@probe
def terminalfenster_mischen():
    """Ein Terminalfenster nimmt einen Ordner dazu: Es entsteht ein gemeinsames Fenster an derselben Stelle."""
    with Gemischt() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8), "Win+T öffnet kein Terminal"
        erste = t.frage("echo $$")
        taste("ctrl+shift+t")
        zweite = t.frage("echo $$")
        platz_ = x.rahmen(terminals()[0]["nr"])
        taste("ctrl+shift+e")
        assert warte(lambda: len(dateifenster()) == 1 and not terminals(), 10), "kein gemeinsames Fenster"
        n = dateifenster()[0]["nr"]
        assert warte(lambda: all(abs(a - b) < 8 for a, b in zip(x.rahmen(n), platz_))), f"{x.rahmen(n)} statt {platz_}"
        time.sleep(.5)
        for i, shell in ((1, erste), (2, zweite)):
            taste(f"alt+{i}")
            assert t.frage("echo $$") == shell, f"Reiter {i} ist nicht mitgekommen"


@probe
def browser_auf_terminalfenster():
    """Ein Browserreiter, in die Reihe eines Terminalfensters gelegt, macht daraus ein gemischtes Fenster."""
    with Gemischt() as t:
        n = t.oeffne()
        taste("super+q")
        erwarte(n, "obenlinks")
        taste("alt+b")
        assert warte(lambda: x.liste[n]["titel"] == "Wetter", 8), "kein Browser im Reiter"
        netz = t.frage("echo $$")
        taste("alt+1")
        time.sleep(.3)      # sonst geht Strg+W noch in den Browser
        taste("ctrl+w")
        subprocess.Popen(["rastona", "terminal"], stderr=subprocess.DEVNULL)
        assert warte(lambda: len(terminals()) == 1 and x.aktiv == terminals()[0]["nr"], 8)
        taste("super+s")
        erwarte(x.aktiv, "untenrechts")
        shell = t.frage("echo $$")
        tx, ty, tb, _h = x.rahmen(x.aktiv)
        rx, ry, _b, _h = x.rahmen(n)
        ziehe((rx + 40, ry + 22), (tx + tb // 2 - 60, ty + 22))
        assert warte(lambda: not terminals() and len(dateifenster()) == 1 and dateifenster()[0]["nr"] != n), "kein gemeinsames Fenster"
        time.sleep(.5)
        for i, wer in ((1, shell), (2, netz)):
            taste(f"alt+{i}")
            assert t.frage("echo $$") == wer, f"Reiter {i} fehlt"


@probe
def dateien_teilen():
    """„Dateien“ halbieren und vierteln: in jedem Feld Ordner, Terminal oder Browser, wechseln mit Tasten und Maus, zurück zu Reitern."""
    with Gemischt() as t:
        n, wo = t.oeffne(), Path(t.ort.name)
        (wo / "eins").mkdir()
        taste("super+Up")
        assert warte(lambda: x.liste[n]["gross"])
        titel = lambda: x.liste[n]["titel"]      # noqa: E731
        taste("ctrl+shift+2")
        assert warte(lambda: titel() == "Start"), f"das neue Feld ist nicht vorn: {titel()}"
        taste("F6")
        assert warte(lambda: titel() == wo.name), "F6 führt nicht zum ersten Feld"
        taste("F6")
        taste("ctrl+l")
        time.sleep(.2)
        subprocess.run(["xdotool", "type", f"{wo}/eins"], check=True)
        time.sleep(.5)
        taste("Return")
        assert warte(lambda: titel() == "eins"), "der zweite Ordner öffnet sich nicht"
        taste("F6")
        assert warte(lambda: titel() == wo.name), "beide Felder zeigen denselben Ordner"
        taste("ctrl+shift+4")
        time.sleep(.6)
        taste("F6")
        taste("F6")
        assert warte(lambda: titel() == "Start"), "Vierteln bringt keine freien Felder"
        taste("ctrl+w")
        time.sleep(.3)
        taste("ctrl+shift+1")
        time.sleep(.3)
        assert len(dateifenster()) == 1


@probe
def terminal_neben_ordner():
    """Terminal und Browser neben einem Ordner: Der Klick holt die Tasten, Alt+Pfeil wechselt, Reiter lassen sich neben ein Feld ziehen."""
    with Gemischt() as t:
        n, ordner = t.oeffne(), Path(t.ort.name).name
        taste("super+Up")
        assert warte(lambda: x.liste[n]["gross"])
        titel = lambda: x.liste[n]["titel"]      # noqa: E731
        shell = t.terminal_dazu(n)
        rx, ry, rb, rh = x.rahmen(n)
        ziehe((rx + 260, ry + 22), (rx + rb - 60, ry + rh // 2))        # an den rechten Rand der Fläche
        time.sleep(1)
        assert len(dateifenster()) == 1 and not terminals(), "aus dem Reiter wurde ein eigenes Fenster"
        assert t.frage("echo $$") == shell, "das Terminal hat nach dem Ablegen keine Tasten"
        taste("alt+Left")
        assert warte(lambda: titel() == ordner), "Alt+Pfeil führt nicht zum Ordner daneben"
        maus(rx + round(rb * .7), ry + rh // 2, "click", "1")
        assert warte(lambda: titel() != ordner), "ein Klick holt das Terminal nicht nach vorn"
        assert t.frage("echo $$") == shell
        breit = int(t.frage("stty size").split()[1])
        assert 20 < breit < 110, f"das Terminal füllt das ganze Fenster: {breit} Spalten"
        taste("ctrl+shift+4")
        time.sleep(1.5)
        assert t.frage("echo $$") == shell, "beim Vierteln wechselt das vordere Feld"
        taste("alt+Down")
        dritte = t.frage("echo $$")
        assert dritte not in ("", shell), "Alt+Pfeil führt nicht zum Terminal darunter"
        maus(rx + 300, ry + 300, "click", "1")
        assert warte(lambda: titel() == ordner), "ein Klick holt den Ordner nicht nach vorn"
        taste("alt+b")
        assert warte(lambda: titel() == "Wetter", 8), "kein Browser im Reiter"
        time.sleep(.5)
        netz = t.frage("echo $$")
        taste("ctrl+shift+2")
        assert warte(lambda: titel() == "Start"), "neben dem Browser entsteht kein Feld"
        time.sleep(.3)      # der Titel wechselt einen Augenblick vor den Tasten
        taste("F6")
        assert warte(lambda: titel() == "Wetter")
        assert t.frage("echo $$") == netz
        taste("F6")
        assert warte(lambda: titel() == "Start"), "F6 führt nicht aus dem Browser heraus"
        taste("alt+1")
        taste("alt+F4")
        assert warte(lambda: not dateifenster(), 6), "das Fenster schließt nicht mit seinen Gästen"
        assert warte(lambda: not any(Path(f"/proc/{p}").exists() for p in (shell, dritte)), 4), "eine Shell läuft ohne Fenster weiter"


@probe
def abbrechen_laesst_alles_stehen():
    """Läuft im Terminal noch etwas und jemand antwortet „Abbrechen“, bleiben Reiter und Fenster, wie sie sind, auch später."""
    with Gemischt() as t:
        n, ordner = t.oeffne(), Path(t.ort.name).name
        t.terminal_dazu(n)
        rx, ry, rb, rh = x.rahmen(n)
        ziehe((rx + 260, ry + 22), (rx + rb - 60, ry + rh // 2))
        time.sleep(1)
        titel = lambda: x.liste[n]["titel"]      # noqa: E731
        for schliesse in (lambda: taste("alt+F4"), lambda: maus(rx + 60, ry + 22, "click", "2")):
            time.sleep(.5)
            subprocess.run(["xdotool", "type", "--delay", "8", "sleep 300\n"], check=True)
            time.sleep(.6)
            schliesse()
            time.sleep(1.2)
            taste("Escape")
            time.sleep(.6)
            assert n in x.liste, "das Fenster ist trotz „Abbrechen“ zu"
            taste("ctrl+c")
            assert t.frage("echo da") == "da", "das Terminal ist trotz „Abbrechen“ weg"
        taste("alt+Left")
        assert warte(lambda: titel() == ordner), "der Ordner daneben ist weg"
        taste("F6")
        time.sleep(.4)
        taste("ctrl+d")
        time.sleep(1.5)
        assert n in x.liste and titel() == ordner, "mit der Shell ging auch das Fenster zu"
        taste("alt+F4")
        assert warte(lambda: not dateifenster()), "das Fenster schließt nicht mehr"


@probe
def ordner_neben_terminal():
    """Im Terminalfenster „Ordner daneben“: Ordner und Terminal teilen sich danach einen Reiter."""
    with Gemischt() as t:
        taste("super+t")
        assert warte(lambda: len(terminals()) == 1, 8)
        shell = t.frage("echo $$")
        f = terminals()[0]["nr"]
        r = x.rahmen(f)
        subprocess.Popen(["rastona", "dateien", "--mische", str(f), "daneben-ordner", Path(t.ort.name).as_uri(), *map(str, r)], stderr=subprocess.DEVNULL)
        assert warte(lambda: len(dateifenster()) == 1 and not terminals(), 10), "kein gemeinsames Fenster"
        n = dateifenster()[0]["nr"]
        assert warte(lambda: x.aktiv == n)
        name = Path(t.ort.name).name
        assert warte(lambda: x.liste[n]["titel"] == name), "der Ordner ist nicht vorn"
        time.sleep(.5)
        taste("F6")
        assert t.frage("echo $$") == shell, "neben dem Ordner steht nicht das Terminal"
        taste("alt+Right")
        assert warte(lambda: x.liste[n]["titel"] == name), "der Ordner steht nicht rechts daneben"


@probe
def gaeste_ueberleben_absturz():
    """Endet „Dateien“ unerwartet, stehen Terminal und Browser wieder als eigene Fenster da."""
    with Gemischt() as t:
        n = t.oeffne()
        shell, netz = t.terminal_dazu(n), t.browser_dazu(n)
        subprocess.run(["pkill", "-9", "-f", "start.py rastona dateien"], check=True)
        assert warte(lambda: terminals() and any(f["klasse"] == "Rastonaprobe" for f in x.programme())), "ein Gast ist verschwunden"
        for f, wer in ((terminals()[0], shell), (next(f for f in x.programme() if f["klasse"] == "Rastonaprobe"), netz)):
            x.aktiviere(f["nr"])
            assert warte(lambda: x.aktiv == f["nr"])
            assert t.frage("echo $$") == wer


def stand_von(wer):
    """Was „Terminal“ oder „Dateien“ über ihre Fenster sagen."""
    from gi.repository import GLib
    from rastona.zuruf import DATEIEN, DATEIENPFAD, GASTPFAD, TERMINAL
    name, pfad = {"terminal": (TERMINAL, GASTPFAD), "dateien": (DATEIEN, DATEIENPFAD)}[wer]
    try:
        return json.loads(Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(name, pfad, name, "Stand", None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()[0])
    except GLib.Error:
        return {}


class Setupprobe(Gemischt):
    """Räumt gemerkte Setups vorher und nachher weg."""
    def __enter__(self):
        from rastona import setups
        self.setups = setups
        self.alt = setups.datei().read_bytes() if setups.datei().exists() else None
        setups.schreibe([])
        return super().__enter__()

    def __exit__(self, *a):
        super().__exit__(*a)
        subprocess.run(["pkill", "-x", "xterm"], check=False)
        subprocess.run(["rastona", "setup", "--zurueck"], check=False)       # beendet auch, was noch auf ein Fenster wartet
        self.setups.schreibe([])
        time.sleep(6)       # bis die letzte Meldung weg ist; sie läge der nächsten Probe im Weg
        if self.alt:
            self.setups.datei().write_bytes(self.alt)
        x.gehe(0)

    def merke(self, name):
        subprocess.run(["rastona", "setup", "--merke", name], check=True)
        assert warte(lambda: self.setups.finde(name), 5), f"„{name}“ ist nicht gemerkt"
        return self.setups.finde(name)

    def stelle_her(self, name, frist=30):
        """Öffnet ein Setup und wartet, bis die Oberfläche fertig ist: Dann ist das letzte Fenster aktiv und nichts rückt mehr."""
        subprocess.run(["rastona", "setup", name], check=True)
        soll = self.setups.finde(name)["fenster"]
        assert warte(lambda: all(self.wo(f["marke"]) for f in soll), frist), f"Es fehlt: {[f['name'] for f in soll if not self.wo(f['marke'])]}"
        time.sleep(3)
        lies()
        return {f["marke"]: self.wo(f["marke"]) for f in soll}

    @staticmethod
    def wo(marke):
        """Das Fenster, das diese Marke trägt; zwei wären ein Fehler."""
        da = [n for n in x.liste if marke in x.text(x.fenster(n), "_RASTONA_SETUP").split()]
        assert len(da) < 2, f"zwei Fenster für einen Eintrag: {[x.liste[n]['titel'] for n in da]}"
        return da[0] if da else 0


@probe
def setup_stellt_alles_wieder_her():
    """Merken, alles durcheinanderbringen und schließen, mit einem Aufruf wieder herstellen: Plätze, Arbeitsflächen, Ordner und geteiltes Terminal."""
    with Setupprobe() as t:
        wo = Path(t.ort.name)
        for o in ("eins", "zwei"):
            (wo / o).mkdir()
        eins, zwei = fenster(2)
        x.lege(eins, "obenlinks")
        x.lege(zwei, "untenlinks")
        subprocess.Popen(["rastona", "dateien", str(wo / "eins")])
        assert warte(lambda: len(dateifenster()) == 1, 10)
        ordner = dateifenster()[0]["nr"]
        x.lege(ordner, "rechts")
        subprocess.Popen(["rastona", "terminal"], cwd=wo / "zwei")
        assert warte(lambda: len(terminals()) == 1, 10)
        konsole = terminals()[0]["nr"]
        time.sleep(1)
        taste("ctrl+shift+2")
        time.sleep(1)
        x.bringe(konsole, 1)
        x.gehe(0)
        assert warte(lambda: x.liste[konsole]["flaeche"] == 1 and x.flaeche == 0)
        for n, p in ((eins, "obenlinks"), (zwei, "untenlinks"), (ordner, "rechts")):
            erwarte(n, p)
        s = t.merke("Arbeit")
        nach = {f["art"]: f for f in s["fenster"]}
        assert len(s["fenster"]) == 4, [f["name"] for f in s["fenster"]]
        assert nach["dateien"]["reiter"] == [{"art": "ordner", "uri": (wo / "eins").as_uri()}], nach["dateien"]["reiter"]
        assert len(t.setups.blaetter(nach["terminal"]["reiter"][0])) == 2, nach["terminal"]["reiter"]

        # Erst nur verschoben: Dieselben Fenster rücken zurück, nichts geht doppelt auf.
        x.lege(eins, "rechts")
        x.minimiere(zwei)
        x.bringe(ordner, 2)
        x.gehe(2)
        warte(lambda: x.flaeche == 2)
        da = t.stelle_her("Arbeit")
        assert set(da.values()) == {eins, zwei, ordner, konsole}, "andere Fenster als vorher"
        assert x.flaeche == 0 and x.liste[ordner]["flaeche"] == 0 and x.liste[konsole]["flaeche"] == 1
        for n, p in ((eins, "obenlinks"), (zwei, "untenlinks"), (ordner, "rechts")):
            erwarte(n, p)
        assert not x.liste[zwei]["minimiert"], "das weggelegte Fenster bleibt weg"

        # Jetzt alles geschlossen und etwas anderes offen.
        for n in (ordner, zwei):
            x.schliesse(n)
        subprocess.run(["pkill", "-f", "start.py rastona terminal"], check=False)     # vor dem Schließen zweier Felder fragt es
        assert warte(lambda: not terminals() and not dateifenster() and zwei not in x.liste, 8), f"schließt nicht: {[f['titel'] for f in x.programme()]}"
        subprocess.Popen(["xterm", "-name", "fremd", "-class", "Fremd", "-T", "fremd", "-e", "cat"], stderr=subprocess.DEVNULL)
        assert warte(lambda: any(f["titel"] == "fremd" for f in x.programme()))
        fremd = next(f["nr"] for f in x.programme() if f["titel"] == "fremd")
        x.lege(eins, "rechts")
        da = t.stelle_her("Arbeit")
        nach = {f["art"]: da[f["marke"]] for f in s["fenster"]}
        assert eins in da.values() and fremd not in da.values()
        assert x.liste[fremd]["minimiert"], "das fremde Fenster liegt noch im Weg"
        erwarte(eins, "obenlinks")
        erwarte(nach["dateien"], "rechts")
        erwarte(next(n for n in da.values() if n not in (eins, nach["dateien"], nach["terminal"])), "untenlinks")
        assert x.liste[nach["terminal"]]["flaeche"] == 1, "das Terminal liegt auf der falschen Arbeitsfläche"
        baum = stand_von("terminal")[str(nach["terminal"])]["reiter"][0]
        assert [Path(b["ordner"]).name for b in t.setups.blaetter(baum)] == ["zwei", "zwei"], baum
        assert stand_von("dateien")[str(nach["dateien"])]["reiter"] == [{"art": "ordner", "uri": (wo / "eins").as_uri()}]

        subprocess.run(["rastona", "setup", "--zurueck"], check=True)
        assert warte(lambda: not x.liste[fremd]["minimiert"] and platz(eins) == "rechts"), "„Zurück“ stellt den Stand davor nicht her"


@probe
def setups_wechseln():
    """Zwei Setups mit eigenem Skin und einem Fensterstapel: hin und her, ohne dass etwas doppelt aufgeht; Tasten und Karte in der Oberfläche."""
    with Setupprobe() as t:
        skin = Einstellungen()["skin"]
        eins, zwei, drei = fenster(3)
        x.lege(eins, "links")
        x.lege(zwei, "rechts")
        warte(lambda: platz(zwei) == "rechts")
        x.schliesse(drei)
        warte(lambda: drei not in x.liste)
        a = t.merke("Arbeit")
        x.minimiere(eins)
        x.lege(zwei, "links")
        warte(lambda: platz(zwei) == "links" and x.liste[eins]["minimiert"])
        subprocess.Popen(["rastona", "dateien", t.ort.name])
        assert warte(lambda: len(dateifenster()) == 1, 10)
        ordner = dateifenster()[0]["nr"]
        x.lege(ordner, "rechts")
        erwarte(ordner, "rechts")
        b = t.merke("Privat")
        t.setups.aendere(b["id"], dazu={"skin": "papier"})
        t.setups.aendere(a["id"], dazu={"skin": skin})
        try:
            for name, anders in (("Arbeit", skin), ("Privat", "papier"), ("Arbeit", skin)):
                t.stelle_her(name)
                assert len(x.programme()) == 3, [f["titel"] for f in x.programme()]
                erwarte(zwei, "rechts" if name == "Arbeit" else "links")
                assert x.liste[eins]["minimiert"] == (name == "Privat") and x.liste[ordner]["minimiert"] == (name == "Arbeit"), name
                assert warte(lambda: Einstellungen()["skin"] == anders), f"{name}: falscher Skin"
            # Win+U und die Ziffer
            taste("super+u")
            assert warte(lambda: offen("Rastona")), "Win+U zeigt nichts"
            time.sleep(.5)
            taste("2")
            assert warte(lambda: not x.liste[ordner]["minimiert"] and x.liste[eins]["minimiert"], 8), "die Ziffer öffnet das zweite Setup nicht"
        finally:
            time.sleep(2)
            subprocess.run(["rastona", "setze", skin], check=True)


@probe
def sitzung_geht_weiter():
    """„Mit allem, was zuletzt offen war“: Rastona merkt sich den Stand von selbst und überschreibt ihn nicht, wenn alles zu ist."""
    with Setupprobe() as t, Eingestellt(setup_anmelden="weiter"):
        t.setups.sitzungsdatei().unlink(missing_ok=True)
        eins, zwei = fenster(2)
        x.lege(eins, "links")
        x.lege(zwei, "rechts")
        assert warte(lambda: (s := t.setups.letzte()) and {f["lage"] for f in s["fenster"] if isinstance(f["lage"], str)} == {"links", "rechts"}, 20), "die Sitzung ist nicht gemerkt"
        fenster(0)
        time.sleep(8)
        assert len(t.setups.letzte()["fenster"]) >= 1, "der leere Schreibtisch überschreibt die Sitzung"
        subprocess.run(["rastona", "tue", "setup:setup--"], check=True)
        assert warte(lambda: len(x.programme()) >= 1, 15), "die Sitzung kommt nicht wieder"
        t.setups.sitzungsdatei().unlink(missing_ok=True)


@probe
def foto_bemalen():
    """Win+Umschalt+M: Bereich markieren, Pfeil malen, zuschneiden, speichern; danach „Gleich bemalen“ für jedes Foto."""
    def unserer():
        return next((n for n, e in x.liste.items() if e["klasse"] == "rastona-bemalen"), None)

    def zieh(a, b):
        maus(*a, "mousedown", "1")
        for i in (1, 2, 3):
            time.sleep(.05)
            maus(a[0] + (b[0] - a[0]) * i / 3, a[1] + (b[1] - a[1]) * i / 3)
        subprocess.run(["xdotool", "mouseup", "1"], check=True)
        time.sleep(.2)

    from PyQt6.QtGui import QImage
    fenster(0)
    with tempfile.TemporaryDirectory(dir=Path.home()) as t:
        subprocess.run(["rastona", "einstellen", f"foto.ordner={t}"], check=True)
        try:
            time.sleep(1)
            taste("super+shift+m")
            assert warte(lambda: offen("Rastona-Aufnahme")), "das Markieren beginnt nicht"
            time.sleep(.5)
            zieh((200, 150), (800, 550))
            assert warte(unserer, 12), "Bemalen geht nicht auf"
            assert warte(lambda: x.aktiv == unserer()), "Bemalen ist nicht vorn"
            time.sleep(1)
            foto, = Path(t).glob("*.png")
            vorher = foto.read_bytes()
            fx, fy, fb, fh = x.rahmen(unserer())
            mx, my = fx + fb / 2 + 50, fy + fh / 2 + 25
            taste("p")
            zieh((mx - 100, my - 50), (mx + 100, my + 50))
            taste("ctrl+s")
            bemalt = foto.with_name(foto.stem + " bemalt.png")
            assert warte(bemalt.exists), "nicht gespeichert"
            time.sleep(.5)
            a, b = QImage(str(foto)), QImage(str(bemalt))
            assert a.size() == b.size() and a != b, "es ist nichts gemalt"
            taste("z")
            zieh((mx - 120, my - 70), (mx + 120, my + 70))
            taste("Return")
            taste("ctrl+s")
            assert warte(lambda: QImage(str(bemalt)).width() < a.width(), 6), "nicht zugeschnitten"
            assert foto.read_bytes() == vorher, "das Original hat sich geändert"
            taste("ctrl+w")
            assert warte(lambda: not unserer()), "Fenster bleibt offen"
            subprocess.run(["rastona", "einstellen", "foto.bemalen=an"], check=True)
            time.sleep(1)
            subprocess.run(["rastona", "tue", "foto"], check=True)
            assert warte(unserer, 12), "„Gleich bemalen“ wirkt nicht"
            time.sleep(1)
            taste("ctrl+w")
            assert warte(lambda: not unserer()), "Fenster ohne Änderung fragt nach"
        finally:
            subprocess.run(["rastona", "einstellen", "foto.ordner=", "foto.bemalen="], check=True)


def sichtbar(titel):
    """Wie offen(), aber auch für Flächen, die an der Fensterverwaltung vorbeigehen"""
    return subprocess.run(["xdotool", "search", "--onlyvisible", "--name", f"^{titel}$"], capture_output=True).returncode == 0


def bildpunkt(px, py):
    r = x.wurzel.get_image(round(px), round(py), 1, 1, 2, 0xffffffff).data
    return tuple(r[2::-1])


@probe
def auf_dem_bildschirm_malen():
    """Win+Umschalt+P: malen, durch die Fläche hindurch bedienen, weitermalen, mit derselben Taste beenden."""
    a, b = fenster(2)
    taste("super+Left")
    wahl_offen()
    taste("Escape")
    wahl_offen(False)
    x.aktiviere(a)
    assert warte(lambda: x.aktiv == a)
    taste("super+Right")
    erwarte(a, "rechts")
    x.aktiviere(b)
    assert warte(lambda: x.aktiv == b)
    time.sleep(1)       # Fenster blenden ein

    def bus():
        return subprocess.run(["pgrep", "-f", "rastona schirmmalen"], capture_output=True).returncode == 0
    fx, fy, fb, fh = x.rahmen(a)
    mx, my = fx + fb / 2, fy + fh / 2 + 30
    vorher = bildpunkt(mx, my)
    taste("super+shift+p")
    assert warte(lambda: sichtbar("Rastona-Malen"), 12), "die Malfläche erscheint nicht"
    time.sleep(1)
    taste("s")      # Stift
    maus(mx - 80, my, "mousedown", "1")
    for i in range(9):
        time.sleep(.03)
        maus(mx - 80 + 20 * i, my)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    maus(mx, my + 90)
    assert warte(lambda: bildpunkt(mx, my) != vorher), "der Strich ist nicht zu sehen"
    gemalt = bildpunkt(mx, my)
    taste("b")
    time.sleep(.4)
    klick((mx, my + 60))
    assert warte(lambda: x.aktiv == a), "der Klick geht nicht hindurch"
    assert bildpunkt(mx, my) == gemalt, "das Gemalte ist weg"
    taste("super+shift+p")
    time.sleep(.6)
    assert bus(), "statt weiterzumalen ist Schluss"
    taste("Delete")
    assert warte(lambda: bildpunkt(mx, my) != gemalt), "Entf wischt nicht weg"
    taste("super+shift+p")
    assert warte(lambda: not bus()), "die Taste beendet es nicht"
    assert warte(lambda: bildpunkt(mx, my) == vorher), "auf dem Bildschirm bleibt etwas zurück"


@probe
def zeiger_beim_schuetteln():
    fenster(0)

    def schuettle():
        for i in range(24):     # nur die Bewegung um ein Stück sieht für den Grafikserver aus wie eine echte Maus
            subprocess.run(["xdotool", "mousemove_relative", "--", str(-60 if i // 4 % 2 else 60), "0"], check=True)
            time.sleep(.012)

    def riesig():
        return sichtbar("Rastona-Zeiger")
    maus(640, 420)
    time.sleep(1)
    schuettle()
    assert warte(riesig, 2), "der Zeiger wird nicht riesig"
    time.sleep(.25)
    assert warte(lambda: not riesig(), 3), "der Zeiger bleibt riesig"
    subprocess.run(["rastona", "einstellen", "maus.schuetteln=aus"], check=True)
    try:
        time.sleep(1)
        schuettle()
        assert not warte(riesig, 1), "abgeschaltet und trotzdem riesig"
    finally:
        subprocess.run(["rastona", "einstellen", "maus.schuetteln="], check=True)


def film_laeuft():
    return subprocess.run(["pgrep", "-f", "ffmpeg.*x11grab"], capture_output=True).returncode == 0


def filmdaten(datei):
    aus = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", str(datei)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(aus)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    return v["width"], v["height"], float(d["format"]["duration"]), sum(s["codec_type"] == "audio" for s in d["streams"])


@probe
def bildschirm_aufnehmen():
    """Ganzer Bildschirm mit Kamerabild, dann ein Fenster; statt einer Kamera dient ein grünes Video."""
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("        ausgelassen: ffmpeg fehlt")
        return
    a, = fenster(1)
    with tempfile.TemporaryDirectory() as t:
        ordner, kamera = Path(t) / "filme", f"{t}/kamera.mkv"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=0x00ff00:s=320x240:d=2", "-c:v", "ffv1", kamera], check=True)
        werte = {"film.ordner": str(ordner), "film.warten": "1", "film.kamera": "an", "film.geraet": kamera, "film.ton": "aus", "film.mikrofon": "aus"}
        subprocess.run(["rastona", "einstellen", *(f"{k}={v}" for k, v in werte.items())], check=True)
        try:
            time.sleep(1)
            taste("super+shift+r")
            time.sleep(1)
            taste("1")
            assert warte(film_laeuft, 12), "die Aufnahme beginnt nicht"
            time.sleep(3)
            taste("super+shift+r")
            assert warte(lambda: list(ordner.glob("*.mp4")) + list(ordner.glob("*.webm")) and not list(ordner.glob("*.mkv")), 12), "kein fertiges Video"
            film = next(p for p in ordner.iterdir())
            sb, sh = x.schirme()[0][2:]
            b, h, dauer, toene = filmdaten(film)
            assert (b, h, toene) == (sb // 2 * 2, sh // 2 * 2, 0) and 1.5 < dauer < 8, (b, h, dauer, toene)
            bild = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "1", "-i", str(film), "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                                  capture_output=True, check=True).stdout
            gruen = sum(bild[i] < 60 and bild[i + 1] > 200 and bild[i + 2] < 60 for i in range(0, len(bild), 3 * 97))
            assert gruen > 200, f"das Kamerabild fehlt im Video ({gruen})"
            film.unlink()
            subprocess.run(["rastona", "einstellen", "film.kamera=aus"], check=True)
            time.sleep(.5)
            x.aktiviere(a)
            rb, rh = x.rahmen(a)[2:]
            subprocess.run(["rastona", "tue", "film-fenster"], check=True)
            assert warte(film_laeuft, 12), "das Fenster wird nicht aufgenommen"
            time.sleep(2)
            subprocess.run(["rastona", "tue", "film"], check=True)
            assert warte(lambda: ordner.exists() and [p for p in ordner.iterdir() if p.suffix != ".mkv"] and not list(ordner.glob("*.mkv")), 12), "kein Video vom Fenster"
            b, h = filmdaten(next(ordner.iterdir()))[:2]
            assert (b, h) == (rb // 2 * 2, rh // 2 * 2), (b, h, rb, rh)
        finally:
            subprocess.run(["rastona", "einstellen", *(f"{k}=" for k in werte)], check=True)


@probe
def server_mit_einer_taste():
    """Ein eigener Server steht als Programm bereit; Win+Strg+Ziffer öffnet ihn und holt ihn wieder nach vorn."""
    from rastona import server
    k = server.merke("Rastonaprobe", "niemand@127.0.0.1:1")
    try:
        nummer = [s["id"] for s in server.liste()].index(k) + 1
        assert nummer < 10, "zu viele Server für diese Probe"
        time.sleep(1)
        with Tippe():
            taste(f"super+ctrl+{nummer}")
            assert warte(lambda: any(f["klasse"] == server.VORNE + k for f in terminals()), 8), "kein Fenster für den Server"
            n = terminals()[0]["nr"]
            assert warte(lambda: x.liste[n]["titel"] == "Rastonaprobe"), x.liste[n]["titel"]
            subprocess.Popen(["xterm", "-T", "davor", "-e", "cat"], stderr=subprocess.DEVNULL)
            assert warte(lambda: any(f["titel"] == "davor" and x.aktiv == f["nr"] for f in x.programme()))
            taste(f"super+ctrl+{nummer}")
            assert warte(lambda: x.aktiv == n), "kommt nicht nach vorn"
            assert len(terminals()) == 1
            taste("Escape")         # die Verbindung kommt nicht zustande, Esc räumt das Fenster weg
            assert warte(lambda: not terminals()), "Esc schließt nicht"
    finally:
        server.entferne(k)


@probe
def server_teilen_und_ordner():
    """Neben einem Server fragt ein neues Feld, was hinein soll. Im eigenen Ordner bestimmt die Datei, welche Server es gibt."""
    from rastona import design, server
    vorher = server.lies()
    with tempfile.TemporaryDirectory() as ordner, Tippe() as t:
        server.schreibe({**vorher, "ordner": ""})
        try:
            k = server.merke("Rastonaprobe", "niemand@127.0.0.1:1")
            server.nutze_ordner(ordner)
            taste("super+t")
            assert warte(lambda: len(terminals()) == 1, 8)
            subprocess.Popen(["rastona", "terminal", "--server", k])
            assert warte(lambda: any(f["klasse"] == server.VORNE + k for f in terminals()), 8), "kein Fenster für den Server"
            n = next(f["nr"] for f in terminals() if f["klasse"] == server.VORNE + k)
            assert warte(lambda: x.aktiv == n)
            taste("ctrl+shift+4")
            assert warte(lambda: any(f["titel"] == "Vierteln" for f in x.programme())), "fragt nicht nach dem anderen Fenster"
            time.sleep(.4)
            taste("Return")             # liegt auf „Alles neu“
            time.sleep(.6)
            taste("Return")
            shell = t.frage("echo $$")
            taste("ctrl+shift+1")       # die zwei leeren Felder verschwinden, der Server wird ein Reiter
            assert t.frage("echo $$") == shell
            taste("alt+2")
            taste("Escape")
            time.sleep(.6)
            assert t.frage("echo $$") == shell, "es blieb mehr als ein Reiter übrig"
            starter = design.ordner() / "daten/applications" / f"{server.VORNE}{k}.desktop"
            assert warte(lambda: starter.exists())
            os.rename(f"{ordner}/Rastonaprobe.desktop", f"{ordner}/Anders.desktop")
            assert warte(lambda: "Name=Anders" in starter.read_text("utf-8")), "der neue Dateiname kommt nicht an"
            os.unlink(f"{ordner}/Anders.desktop")
            assert warte(lambda: not starter.exists()), "die gelöschte Datei bleibt ein Server"
        finally:
            server.schreibe(vorher)


@probe
def arbeitsplatz_mit_einem_klick():
    """„Beginnt mit“ teilt das neue Fenster; ein Arbeitsplatz öffnet seine Felder am gemerkten Ort und kommt beim zweiten Mal nur nach vorn."""
    from rastona import arbeitsplatz, server
    vorher = arbeitsplatz.liste()
    with tempfile.TemporaryDirectory() as ordner, Tippe() as t:
        k = ""
        try:
            subprocess.run(["rastona", "einstellen", "terminal.start=zwei"], check=True)
            taste("super+t")
            assert warte(lambda: len(terminals()) == 1, 8)
            erste = t.frage("echo $$")
            taste("alt+Right")
            assert t.frage("echo $$") != erste, "beginnt nicht halbiert"
            feld = {"art": "terminal", "ordner": ordner, "befehl": "", "weiter": False}
            k = arbeitsplatz.merke("Rastonaprobe", [{"teil": "rechts", "bei": .3, "a": feld, "b": {**feld, "ordner": "/", "befehl": "PROBE=da"}}])
            subprocess.run(["rastona", "einstellen", "terminal.start=" + k], check=True)
            time.sleep(1)
            taste("super+t")
            klasse = server.VORNE + k
            assert warte(lambda: any(f["klasse"] == klasse for f in terminals()), 8), "Win+T öffnet den Arbeitsplatz nicht"
            n = next(f["nr"] for f in terminals() if f["klasse"] == klasse)
            assert warte(lambda: x.aktiv == n)
            assert os.path.realpath(t.frage("pwd")) == os.path.realpath(ordner)
            taste("alt+Right")
            assert t.frage("echo $PWD $PROBE") == "/ da", "das zweite Feld beginnt anders als gespeichert"
            subprocess.run(["rastona", "terminal", "--arbeitsplatz", "rastonaprobe"], check=True)
            time.sleep(1)
            assert len(terminals()) == 2, "der offene Arbeitsplatz öffnet sich doppelt"
        finally:
            subprocess.run(["rastona", "einstellen", "terminal.start="], check=True)
            if k:
                arbeitsplatz.entferne(k)
            assert arbeitsplatz.liste() == vorher


@probe
def webseite_als_programm():
    """Adresse angeben, zweimal Eingabe: Die Seite steht in der Leiste und öffnet sich in einem Fenster, das zu ihrem Eintrag gehört."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from rastona import design, webseiten
    umgebung = {**os.environ, "XDG_CURRENT_DESKTOP": "Rastona:GTK", "XDG_DATA_DIRS": f"{design.ordner()}/daten:/usr/local/share:/usr/share"}     # wie in der Sitzung

    class Seite(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/probe/" else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<title>Start - Rastonaprobe</title><meta name='application-name' content='Rastonaprobe'>Hallo")

        def log_message(self, *_):
            pass
    fenster(0)
    dienst = HTTPServer(("127.0.0.1", 0), Seite)
    threading.Thread(target=dienst.serve_forever, daemon=True).start()
    vorher = {s["id"] for s in webseiten.liste()}

    def neue():
        return [s for s in webseiten.liste() if s["id"] not in vorher]

    def helfer():
        return [f["nr"] for f in x.programme() if f["klasse"] == "rastona-webseiten"]
    try:
        subprocess.Popen(["rastona", "webseite", f"localhost:{dienst.server_port}/probe/"], env=umgebung, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert warte(helfer, 8), "der Assistent öffnet sich nicht"
        n = helfer()[0]
        assert warte(lambda: x.aktiv == n)
        time.sleep(1.5)
        taste("Return")
        assert warte(neue, 5), "nichts angelegt"
        s = neue()[0]
        assert (s["name"], s["adresse"]) == ("Rastonaprobe", f"http://localhost:{dienst.server_port}/probe/"), s
        k = webseiten.VORNE + s["id"]
        assert warte(lambda: k in eintraege(), 5), "steht nicht in der Leiste"
        taste("Return")
        assert warte(lambda: not helfer(), 5), "der Assistent bleibt offen"
        assert warte(lambda: any("Rastonaprobe" in f["titel"] for f in x.programme()), 40), "die Seite öffnet sich nicht"
        time.sleep(1)
        lies()
        f = next(f for f in x.programme() if "Rastonaprobe" in f["titel"])
        frage = "import json, sys; from rastona.programme import Programme; print(Programme().zu_fenster(json.loads(sys.argv[1])))"
        wer = subprocess.run([sys.executable, "-c", frage, json.dumps({w: f[w] for w in ("gtk", "klasse", "instanz", "nr")})], env={**umgebung, "PYTHONPATH": sys.path[0]},
                             capture_output=True, text=True).stdout.strip()
        assert wer == k, f"das Fenster gehört zu {wer}"
        x.schliesse(f["nr"])
        assert warte(lambda: not x.programme(), 8), "die Seite schließt nicht"
        webseiten.hefte(s["id"], False)
        assert warte(lambda: k not in eintraege(), 5), "bleibt in der Leiste"
    finally:
        for s in neue():
            webseiten.entferne(s["id"])
        webseiten.raeume_bilder()
        dienst.shutdown()
        subprocess.run(["pkill", "-f", "rastona webseite"], check=False)


@probe
def handy_und_code():
    """Das Fenster „Handy“ öffnet sich auf Zuruf; Kopiertes wird mit Win+V und Q zum QR-Code."""
    fenster(0)

    def offen_():
        return [f["nr"] for f in x.programme() if f["klasse"] == "rastona-handy"]
    try:
        subprocess.run(["rastona", "tue", "handy"], check=True)
        assert warte(offen_, 8), "das Fenster öffnet sich nicht"
        assert warte(lambda: x.aktiv == offen_()[0])
        time.sleep(.5)
        taste("Escape")
        assert warte(lambda: not offen_(), 5), "Esc schließt nicht"
        subprocess.run(["xclip", "-selection", "clipboard"], input="https://example.org/probe", text=True, check=True)
        time.sleep(.8)
        taste("super+v")
        time.sleep(1)
        taste("q")
        assert warte(offen_, 8), "Q zeigt keinen Code"
    finally:
        subprocess.run(["pkill", "-f", "rastona handy"], check=False)


@probe
def fehlersuche_fenster():
    """Die Fehlersuche öffnet sich auf Zuruf und beim gewünschten Thema; Esc führt erst zur Übersicht und schließt dann."""
    fenster(0)

    def offen_():
        return [f["nr"] for f in x.programme() if f["klasse"] == "rastona-fehlersuche"]
    try:
        subprocess.run(["rastona", "tue", "fehlersuche"], check=True)
        assert warte(offen_, 8), "das Fenster öffnet sich nicht"
        assert warte(lambda: x.aktiv == offen_()[0])
        time.sleep(.5)
        taste("Escape")
        assert warte(lambda: not offen_(), 5), "Esc schließt nicht"
        subprocess.Popen(["rastona", "fehlersuche", "handy", "teilen"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert warte(offen_, 8), "das Thema öffnet sich nicht"
        assert warte(lambda: x.aktiv == offen_()[0])
        time.sleep(1)
        taste("Escape")
        time.sleep(.7)
        assert offen_(), "Esc überspringt die Übersicht"
        taste("Escape")
        assert warte(lambda: not offen_(), 5), "Esc schließt nicht"
    finally:
        subprocess.run(["pkill", "-f", "rastona fehlersuche"], check=False)


@probe
def backup_fenster():
    """Das Fenster „Backup“ öffnet sich auf Zuruf, ein zweiter Aufruf nimmt dasselbe Fenster, Esc schließt es."""
    fenster(0)

    def offen_():
        return [f["nr"] for f in x.programme() if f["klasse"] == "rastona-backup"]
    try:
        subprocess.run(["rastona", "tue", "backup"], check=True)
        assert warte(offen_, 8), "das Fenster öffnet sich nicht"
        assert warte(lambda: x.aktiv == offen_()[0])
        subprocess.run(["rastona", "backup", "rueckweg"], check=True, timeout=10)
        time.sleep(1)
        assert len(offen_()) == 1, "zweites Fenster statt des ersten"
        taste("Escape")
        assert warte(lambda: not offen_(), 5), "Esc schließt nicht"
    finally:
        subprocess.run(["pkill", "-f", "rastona backup"], check=False)


@probe
def terminal_kommt_nach_vorn():
    """Auch wenn eben noch in ein anderes Fenster geklickt wurde, liegt ein neues Terminal vorn und hat die Tastatur."""
    vorn = lambda: x.liste.get(x.aktiv, {}).get("klasse")     # noqa: E731
    neu = lambda: subprocess.Popen(["rastona", "terminal"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)      # noqa: E731
    try:
        neu()       # Der Vorgang läuft danach schon, das nächste Fenster kommt schnell.
        assert warte(lambda: vorn() == "rastona-terminal", 12), "kein Terminal"
        nr, = fenster(1)
        assert warte(lambda: x.aktiv == nr), "das andere Fenster kommt nicht nach vorn"
        g = x.rahmen(nr)
        klick((g[0] + g[2] // 2, g[1] + g[3] // 2))
        neu()
        assert warte(lambda: vorn() == "rastona-terminal", 6), "das Terminal bleibt hinten"
    finally:
        subprocess.run(["pkill", "-f", "rastona terminal"], check=False)


@probe
def ki_starten_und_not_aus():
    """Win+J startet den Helfer abgeschottet, Win+Esc beendet auch, was er im Hintergrund laufen lässt."""
    from rastona import ki
    if ki.kasten_geht():
        print("        ausgelassen: " + ki.kasten_geht())
        return
    marke = "7391.25"       # so lange schläft nur diese Probe
    lebt = lambda: subprocess.run(["pgrep", "-xf", f"sleep {marke}"], capture_output=True).returncode == 0  # noqa: E731
    geheim = Path.home() / "rastona-probe-geheim.txt"
    geheim.write_text("geheim")
    try:
        subprocess.run(["rastona", "einstellen", "ki.helfer=eigener", f"ki.befehl=sh -c 'ls {geheim} && exit; sleep {marke} & wait'"], check=True)
        taste("super+j")        # noch ist die KI aus
        time.sleep(1)
        assert not lebt() and not ki.laufende(), "startet, obwohl die KI aus ist"
        taste("Escape")
        subprocess.run(["rastona", "ki", "stufe", "reden"], check=True)
        time.sleep(.5)
        taste("super+j")
        assert warte(lebt, 8), "der Helfer startet nicht oder sieht persönliche Dateien"
        assert [z["stufe"] for z in ki.laufende()] == ["reden"]
        taste("super+Escape")
        assert warte(lambda: not lebt()), "der Hintergrundprozess überlebt den Not-Aus"
        assert warte(lambda: ki.einstellung()["stufe"] == "aus"), "die KI bleibt an"
        taste("Escape")
        assert warte(lambda: not terminals()), "das Fenster bleibt offen"
        # Ein offenes Menü hat die Tastatur für sich; der Not-Aus gilt trotzdem.
        subprocess.run(["rastona", "ki", "stufe", "reden"], check=True)
        time.sleep(.5)
        taste("super+j")
        assert warte(lebt, 8), "der Helfer startet kein zweites Mal"
        from Xlib import X, display
        d = display.Display()
        try:
            assert d.screen().root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime) == X.GrabSuccess
            d.sync()
            taste("super+Escape")
            assert warte(lambda: not lebt()), "der Not-Aus kommt bei belegter Tastatur nicht an"
        finally:
            d.close()
        assert warte(lambda: ki.einstellung()["stufe"] == "aus"), "die KI bleibt an"
        taste("Escape")
        assert warte(lambda: not terminals()), "das Fenster bleibt offen"
    finally:
        geheim.unlink()
        subprocess.run(["rastona", "ki", "aus"], check=False)
        subprocess.run(["rastona", "einstellen", "ki.helfer=", "ki.befehl="], check=True)


@probe
def ki_dazu_fragen():
    """Rechtsklick auf markierten Text im Terminal, „KI dazu fragen“: Erst die Frage verschickt ihn. Bei ausgeschalteter KI fehlt der Eintrag."""
    from rastona import ki
    if ki.kasten_geht():
        print("        ausgelassen: " + ki.kasten_geht())
        return
    steht = lambda s: any(s in z["text"] for z in ki.protokollzeilen(20))  # noqa: E731
    try:
        with Tippe() as t:
            taste("super+t")
            assert warte(lambda: len(terminals()) == 1, 8), "Win+T öffnet kein Terminal"
            subprocess.run(["rastona", "einstellen", "ki.helfer=claude", "ki.protokoll=normal"], check=True)
            subprocess.run(["rastona", "ki", "stufe", "reden"], check=True)
            ki.leere_protokoll()
            t.frage("echo Kuchen")
            g = x.rahmen(x.aktiv)
            wo = (g[0] + 60, g[1] + 82)
            klick(wo, "1", "--repeat", "3", "--delay", "60")
            klick(wo, "3")
            time.sleep(.6)
            taste("Down", "Return")
            assert warte(lambda: offen("Rastona"), 8), "die Klappe geht nicht auf"
            time.sleep(1)
            assert not steht("eine Frage"), "schon verschickt, ohne zu fragen"
            if shutil.which("claude", path=ki.suchpfad()):
                subprocess.run(["xdotool", "type", "Wann?"], check=True)
                taste("Return")
                assert warte(lambda: steht("eine Frage zu markiertem Text"), 10), "die Frage geht nicht hinaus"
            taste("Escape")
            assert warte(lambda: not offen("Rastona")), "Esc schließt nicht"
            subprocess.run(["rastona", "ki", "stufe", "aus"], check=True)
            klick(wo, "3")
            time.sleep(.6)
            taste("Down", "Return")     # jetzt steht hier „Einfügen“
            time.sleep(1.5)
            assert not offen("Rastona"), "der Eintrag ist trotz ausgeschalteter KI da"
    finally:
        taste("Escape")
        subprocess.run(["rastona", "ki", "aus"], check=False)
        subprocess.run(["rastona", "einstellen", "ki.helfer="], check=False)


@probe
def ereignisse_bleiben_nicht_liegen():
    """Kommt eine Meldung von X zusammen mit der Antwort auf eine Frage an, wird sie trotzdem gleich beachtet."""
    a, = fenster(1)
    code = f"""
import sys
from PyQt6.QtCore import QCoreApplication, QTimer
from Xlib import Xatom, display
from rastona.fenster import Fenster
app = QCoreApplication([])
x, andere = Fenster(), display.Display()
def stoere():
    andere.create_resource_object("window", {a}).change_text_property(andere.intern_atom("_GTK_APPLICATION_ID"), andere.intern_atom("UTF8_STRING"), "Nachgeholt")
    andere.sync()
    x.d.sync()      # holt die Meldung mit ab
    assert x.d.display.event_queue, "die Probe stellt den Fall nicht her"
QTimer.singleShot(500, stoere)
QTimer.singleShot(1200, app.quit)
app.exec()
sys.exit(x.liste[{a}]["gtk"] != "Nachgeholt")
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15, env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent)})
    assert r.returncode == 0, "die Meldung blieb liegen " + r.stderr[-300:]


@probe
def neues_fenster_mit_alter_nummer():
    """X gibt die Nummer eines geschlossenen Fensters gleich weiter. Das neue erbt nichts vom alten, und seine Änderungen kommen an."""
    fenster(0)
    code = """
import sys, time
from PyQt6.QtCore import QCoreApplication
from Xlib import X, display
from Xlib.protocol import request
from rastona.fenster import Fenster
app = QCoreApplication([])
x, d = Fenster(), display.Display()
nr = d.display.allocate_resource_id()
def oeffne(titel):
    request.CreateWindow(display=d.display, depth=X.CopyFromParent, wid=nr, parent=d.screen().root.id, x=100, y=100, width=400, height=300,
                         border_width=0, window_class=X.InputOutput, visual=X.CopyFromParent, attrs={})
    w = d.create_resource_object("window", nr)
    w.set_wm_name(titel)
    w.map()
    d.sync()
    time.sleep(.6)      # der Fensterverwalter nimmt es auf, ohne dass x etwas liest
    return w
def lies():
    x.d.sync()
    x.ereignisse()
    x.lies()
    return x.liste.get(nr, {})
w = oeffne("alt")
lies()
x.mache_gross(nr)
time.sleep(.5)
e = lies()
bild = e["bildstand"]
assert e["titel"] == "alt" and e["gross"], e
x.vorher[nr] = (1, 2, 3, 4)
w.destroy()
d.sync()
time.sleep(.3)
w = oeffne("neu")
e = lies()
assert e["titel"] == "neu" and not e["gross"] and nr not in x.vorher, e
assert e["bildstand"] != bild, "es behält das Symbol des alten"
w.set_wm_name("neuer")
d.sync()
time.sleep(.3)
assert lies()["titel"] == "neuer", "Änderungen am neuen Fenster kommen nicht an"
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20, cwd=Path(__file__).resolve().parent.parent)
    assert r.returncode == 0, r.stderr[-300:]


@probe
def spielmodus_und_zurueck():
    """Win+F schaltet Effekte und Bildschirmschoner ab und leiht die Leistungsstufe; danach steht alles wieder wie vorher."""
    from Xlib import X, display
    from rastona import design

    def stand():
        schoner = subprocess.run(["xset", "q"], capture_output=True, text=True).stdout.partition("Screen Saver:")[2].partition("Colors:")[0]
        stufen = subprocess.run(["busctl", "--system", "get-property", "net.hadess.PowerProfiles", "/net/hadess/PowerProfiles", "net.hadess.PowerProfiles", "ActiveProfile"],
                                capture_output=True, text=True).stdout.strip() if shutil.which("busctl") else ""
        return {"picom": (design.ordner() / "picom.conf").read_text("utf-8"), "schoner": schoner, "dpms": "DPMS is Enabled" in subprocess.run(["xset", "q"], capture_output=True, text=True).stdout,
                "stufe": stufen}

    def an():
        s = stand()
        return "\nshadow = false;" in s["picom"] and "timeout:  0" in s["schoner"] and not s["dpms"] and (not s["stufe"] or "performance" in s["stufe"])
    fenster(0)
    datei = Einstellungen().datei
    gemerkt = datei.read_bytes() if datei.exists() else b""
    vorher = stand()
    assert not an(), "war schon vor der Probe an"
    d = display.Display()
    try:
        taste("super+f")
        assert warte(an, 8), f"geht nicht an: {stand()}"
        time.sleep(1)
        taste("super+f")
        assert warte(lambda: stand() == vorher, 8), "danach ist nicht alles wie vorher"
        # Viele Spiele nehmen die Tastatur ganz für sich; die Taste gilt trotzdem.
        time.sleep(1)
        assert d.screen().root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime) == X.GrabSuccess
        d.sync()
        taste("super+f")
        assert warte(an, 8), "geht bei belegter Tastatur nicht an"
        time.sleep(1)
        taste("super+f")
        assert warte(lambda: stand() == vorher, 8), "geht bei belegter Tastatur nicht aus"
        d.ungrab_keyboard(X.CurrentTime)
        d.sync()
        assert (datei.read_bytes() if datei.exists() else b"") == gemerkt, "der Spielmodus hat Einstellungen verändert"
        subprocess.run(["rastona", "einstellen", "spiel.selbst=an"], check=True)
        time.sleep(.5)
        for mal in (1, 2, 3):       # das nächste Spiel bekommt oft dieselbe Fensternummer
            subprocess.Popen(["xterm", "-class", "steam_app_1", "-fullscreen", "-e", "cat"], stderr=subprocess.DEVNULL)
            assert warte(an, 10), f"ein Spiel im Vollbild schaltet ihn beim {mal}. Mal nicht ein"
            for f in x.programme():
                x.schliesse(f["nr"])
            assert warte(lambda: stand() == vorher, 12), f"nach dem {mal}. Spiel bleibt er an"
            time.sleep(1)
    finally:
        d.close()
        subprocess.run(["rastona", "einstellen", "spiel.selbst="], check=True)
        subprocess.run(["rastona", "tue", "spiel-aus"], check=False)


@probe
def spielmodus_skin_und_programme():
    """Der Skin zum Spielen liegt nur darüber, eine eigene Wahl geht vor, und ein gemerktes Programm startet einmal mit."""
    from rastona.__main__ import rufe
    fenster(0)
    ordner = Path.home() / ".local/share/applications"
    ordner.mkdir(parents=True, exist_ok=True)
    eintrag = ordner / "rastona-probespiel.desktop"

    def bildschirm():
        """Ein Stück Hintergrund und eins vom Rand der Leiste, ohne die Uhr."""
        g = x.wurzel.get_geometry()
        return bytes(x.wurzel.get_image(g.width // 3, g.height // 3, 200, 200, 2, 0xffffffff).data) + bytes(x.wurzel.get_image(g.width // 2, g.height - 8, 40, 8, 2, 0xffffffff).data)

    def proben():
        return [f for f in x.programme() if f["klasse"] == "Probespiel"]
    e = Einstellungen()
    alt, neu = e["skin"], "papier" if e["skin"] != "papier" else "graphit"
    try:
        eintrag.write_text("[Desktop Entry]\nType=Application\nName=Probespiel\nExec=xterm -class Probespiel -e cat\nStartupWMClass=Probespiel\n", "utf-8")
        time.sleep(2)
        subprocess.run(["rastona", "einstellen", f"spiel.skin={neu}", "spiel.zu=an"], check=True)
        e = Einstellungen()
        e["system"]["spiel.programme"] = ["rastona-probespiel"]
        e.speichern()
        rufe("NeuLesen")
        time.sleep(1.5)
        vorher, gemerkt = bildschirm(), e.datei.read_bytes()
        subprocess.run(["rastona", "tue", "spiel-an"], check=True)
        assert warte(lambda: len(proben()) == 1, 8), "das Programm startet nicht mit"
        time.sleep(1.5)
        assert bildschirm() != vorher, "der Skin zum Spielen erscheint nicht"
        assert Einstellungen()["skin"] == alt and e.datei.read_bytes() == gemerkt, "der Spielmodus hat Einstellungen verändert"
        subprocess.run(["rastona", "tue", "spiel-aus"], check=True)
        assert warte(lambda: not proben(), 8), "das Programm bleibt offen"
        assert warte(lambda: bildschirm() == vorher, 8), "danach sieht nicht alles aus wie vorher"
    finally:
        subprocess.run(["rastona", "tue", "spiel-aus"], check=False)
        eintrag.unlink(missing_ok=True)
        e = Einstellungen()
        for k in ("spiel.programme", "spiel.skin", "spiel.zu"):
            e["system"].pop(k, None)
        e.speichern()
        rufe("NeuLesen")


@probe
def text_in_bildern_finden():
    """Die Oberfläche liest ein neues Bild ein, findet das Wort darauf und vergisst beim Ausschalten alles."""
    from rastona import bildtext
    if not shutil.which("tesseract"):
        return
    ordner = Path(tempfile.mkdtemp(prefix="bildtext-", dir=Path.home()))
    maler = f"""
from PyQt6.QtGui import QFont, QGuiApplication, QImage, QPainter
a = QGuiApplication([])
b = QImage(900, 300, QImage.Format.Format_RGB32)
b.fill(0xffffffff)
m = QPainter(b)
m.setFont(QFont("DejaVu Sans", 28))
m.drawText(40, 150, "Wunderkerzen im Keller")
m.end()
b.save({str(ordner / 'zettel.png')!r})
"""
    try:
        subprocess.run([sys.executable, "-c", maler], check=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        subprocess.run(["rastona", "einstellen", "bildtext.an=an", "bildtext.wo=heim"], check=True)
        assert warte(lambda: bildtext.finde(["wunderkerze"], str(ordner)), 40), "das Wort auf dem Bild wird nicht gefunden"
        subprocess.run(["rastona", "einstellen", "bildtext.an=aus"], check=True)
        assert warte(lambda: not bildtext.ordner().exists(), 5), "das Verzeichnis bleibt nach dem Ausschalten liegen"
    finally:
        shutil.rmtree(ordner)
        subprocess.run(["rastona", "einstellen", "bildtext.an=", "bildtext.wo="], check=True)


class Touchpad:
    """Bedient das nachgebaute Touchpad aus test/touchpad.conf; Xorg reicht die Gesten weiter wie die eines echten."""
    def __init__(self, pfad):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(5)
        self.s.connect(pfad)
        self.s.sendall(struct.pack("=IIHH", 12, 0, 1, 1))
        self.s.recv(12)

    def melde(self, art, finger, dx=0, dy=0, abgebrochen=False):
        self.s.sendall(struct.pack("=IIHHI4d", 48, 8, art, finger, abgebrochen, dx, dy, dx, dy))
        self.s.sendall(struct.pack("=II", 8, 1))        # warten, bis Xorg alles verarbeitet hat
        self.s.recv(8)

    def wische(self, finger, dx, dy, abgebrochen=False, dauer=.4):
        self.melde(30, finger)
        for _ in range(10):
            self.melde(31, finger, dx / 10, dy / 10)
            time.sleep(dauer / 10)
        self.melde(32, finger, abgebrochen=abgebrochen)


@probe
def gesten():
    """Nur unter Xorg mit test/touchpad.conf; Xvfb kennt keine Touchpads."""
    pfad = os.environ.get("RASTONA_PROBE_TOUCHPAD", "/tmp/rastona-touchpad")
    if not Path(pfad).is_socket() or "Touchpad" not in subprocess.run(["xinput", "list", "--name-only"], capture_output=True, text=True).stdout.splitlines():
        print("        ausgelassen: kein nachgebautes Touchpad")
        return
    pad = Touchpad(pfad)
    a, b = fenster(2)
    stand = lambda: [x.liste[n]["minimiert"] for n in (a, b)]       # noqa: E731
    x.gehe(0)
    assert warte(lambda: x.flaeche == 0)
    pad.wische(3, -400, 30)
    assert warte(lambda: x.flaeche == 1), "drei Finger nach links wechseln nicht"
    time.sleep(.5)
    lies()
    assert x.flaeche == 1, "eine Geste wirkt mehrfach"
    pad.wische(3, 400, 0)
    assert warte(lambda: x.flaeche == 0), "drei Finger nach rechts gehen nicht zurück"
    pad.wische(3, -160, 0, dauer=.05)
    assert warte(lambda: x.flaeche == 1), "kurzer Schwung wirkt nicht"
    pad.wische(3, 160, 0, dauer=.05)
    assert warte(lambda: x.flaeche == 0)
    for dx, dy, wie in ((-160, 0, {"dauer": .6}), (-160, 0, {"dauer": .05, "abgebrochen": True}), (-400, 380, {})):
        pad.wische(3, dx, dy, **wie)
        time.sleep(.4)
        lies()
        assert x.flaeche == 0 and stand() == [False, False], f"{dx}, {dy}, {wie} dürfte nichts tun"
    x.aktiviere(b)
    warte(lambda: x.aktiv == b)
    pad.wische(4, -400, 0)
    erwarte(b, "links")
    pad.wische(4, 400, 0)
    erwarte(b, "rechts")
    taste("Escape")
    pad.wische(3, 0, 400)
    assert warte(lambda: stand() == [True, True]), "Schreibtisch erscheint nicht"
    pad.wische(3, 0, -400)
    assert warte(lambda: stand() == [False, False]), "hoch holt die Fenster nicht zurück"
    pad.wische(3, 0, -400)
    wahl_offen()
    pad.wische(3, 0, 400)
    wahl_offen(False)
    assert stand() == [False, False], "runter soll nur den Überblick schließen"
    from Xlib import X, display
    d = display.Display()       # wer selbst alles festhält, etwa das Sperrbild, behält auch die Gesten
    try:
        assert d.screen().root.grab_pointer(False, 0, X.GrabModeAsync, X.GrabModeAsync, 0, 0, X.CurrentTime) == X.GrabSuccess
        d.sync()
        pad.wische(3, -400, 0)
        time.sleep(.5)
        lies()
        assert x.flaeche == 0, "Geste wirkt trotz Sperrbild"
    finally:
        d.close()
    try:
        subprocess.run(["rastona", "einstellen", "pad.gesten=aus"], check=True)
        time.sleep(1)
        pad.wische(3, -400, 0)
        time.sleep(.5)
        lies()
        assert x.flaeche == 0, "abgeschaltet und wirkt doch"
        subprocess.run(["rastona", "einstellen", "pad.gesten=", "pad.wisch3links=flaeche-3"], check=True)
        time.sleep(1)
        pad.wische(3, -400, 0)
        assert warte(lambda: x.flaeche == 2), "eigene Belegung wirkt nicht"
    finally:
        subprocess.run(["rastona", "einstellen", "pad.gesten=", "pad.wisch3links="], check=True)
        x.gehe(0)


@probe
def tastaturkarte_erklaert_jede_ziffer():
    """Beim Weitergehen von Taste zu Taste ändert sich jedes Mal die Erklärung."""
    fenster(0)
    subprocess.run(["rastona", "tue", "karte"], check=True)
    time.sleep(1)
    l, o, b, h = x.frei(0)
    gesehen = set()
    try:
        for ziffer in "123456789":
            taste(ziffer)
            time.sleep(.3)
            x.d.sync()
            bild = x.wurzel.get_image(l, o + h // 2, b, h // 4, 2, 0xffffffff).data
            gesehen.add(bytes(bild))
    finally:
        taste("Escape")
    assert len(gesehen) == 9, f"nur {len(gesehen)} verschiedene Erklärungen für neun Ziffern"


class Eingestellt:
    """Systemeinstellungen für die Dauer einer Probe; danach gilt wieder, was vorher galt."""
    def __init__(self, **werte):
        self.werte = werte

    def __enter__(self):
        self.vorher, self.skin = Einstellungen()["system"], Einstellungen()["skin"]
        self.angefasst = set()
        self(**self.werte)
        return self

    def __call__(self, **werte):
        werte = {k.replace("_", ".", 1): v for k, v in werte.items()}
        self.angefasst |= set(werte)
        subprocess.run(["rastona", "einstellen", *(f"{k}={v}" for k, v in werte.items())], check=True)

    def __exit__(self, *_):
        alt = {k: self.vorher.get(k, OPTIONEN[k]["vor"]) for k in self.angefasst}
        self(**{k.replace(".", "_", 1): {True: "an", False: "aus"}[v] if isinstance(v, bool) else v for k, v in alt.items()})
        subprocess.run(["rastona", "setze", self.skin], check=True)


def tischbild():
    """Ein Streifen vom Schreibtisch, an dem keine Dateien liegen."""
    l, o, b, h = x.frei(0)
    return bytes(x.wurzel.get_image(l + b // 3, o + h // 4, b // 3, h // 2, 2, 0xffffffff).data)


def bewegt_sich(dauer=1.2):
    x.d.sync()
    vorher = tischbild()
    time.sleep(dauer)
    return tischbild() != vorher


def rechenzeit(dauer=2.5):
    """Wie viel vom Prozessor die Oberfläche braucht, 1 ist ein ganzer Kern."""
    nr = subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "start.py rastona[.]shell"], capture_output=True, text=True, check=True).stdout.split()[0]

    def verbraucht():
        return sum(map(int, Path(f"/proc/{nr}/stat").read_text().rpartition(")")[2].split()[11:13])) / os.sysconf("SC_CLK_TCK")
    a = verbraucht()
    time.sleep(dauer)
    return (verbraucht() - a) / dauer


def leistenbild():
    """Die untere Leiste ohne die Uhr am rechten Rand."""
    sx, sy, sb, sh = x.schirme()[0]
    return bytes(x.wurzel.get_image(sx, sy + sh - 60, sb // 2, 60, 2, 0xffffffff).data)


@probe
def leiste_ruht():
    """Wenn nichts geschieht, zeichnet die Leiste nicht. Ruft ein Programm, leuchtet sein Knopf, danach ist wieder Ruhe."""
    nr = fenster(2)[0]
    sx, sy, sb, sh = x.schirme()[0]
    maus(sx + sb // 2, sy + sh // 3)

    def ruft(an):
        x.wurzel.send_event(event.ClientMessage(window=x.d.create_resource_object("window", nr), client_type=x.d.intern_atom("_NET_WM_STATE"),
                                                data=(32, [an, x.d.intern_atom("_NET_WM_STATE_DEMANDS_ATTENTION"), 0, 1, 0])),
                            event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        x.d.sync()

    def leuchtet():
        a = leistenbild()
        time.sleep(.3)
        return leistenbild() != a
    with Leistenwerte(ruf="leuchten"):
        try:
            time.sleep(2)
            assert (last := rechenzeit(4)) < .1, f"zeichnet ohne Anlass: {last:.0%} eines Kerns"
            ruft(1)
            assert warte(leuchtet), "der Knopf eines rufenden Programms leuchtet nicht"
            time.sleep(1.5)
            assert leuchtet(), "das Leuchten hört von selbst auf"
        finally:
            ruft(0)
        time.sleep(1.5)
        assert not leuchtet(), "leuchtet weiter, obwohl niemand mehr ruft"
        assert (last := rechenzeit(4)) < .1, f"kommt nach dem Leuchten nicht zur Ruhe: {last:.0%} eines Kerns"


@probe
def hintergrund_bewegt_sich():
    """Er bewegt sich nur auf Wunsch und nur, solange jemand etwas davon hat."""
    fenster(0)
    time.sleep(1.5)
    assert not bewegt_sich(), "bewegt sich ohne Auftrag"
    ruhe = rechenzeit()
    with Eingestellt(grund_bewegt="bild", grund_tempo="300") as stelle:
        for motiv in ("bild", "wellen", "polarlicht", "sterne", "funken", "blasen", "schnee", "blaetter"):
            stelle(grund_bewegt=motiv)
            assert warte(lambda: bewegt_sich(.6), 8), f"{motiv} steht still"
        stelle(hilfe_ruhe="an")
        assert warte(lambda: not bewegt_sich(), 9), "bewegt sich trotz „Bewegungen aus“"
        stelle(hilfe_ruhe="aus")
        assert warte(lambda: bewegt_sich(.6), 9), "läuft nicht wieder an"
        taste("super+f")
        assert warte(lambda: not bewegt_sich(), 9), "bewegt sich trotz Spielmodus"
        taste("super+f")
        assert warte(lambda: bewegt_sich(.6), 9), "läuft nach dem Spielmodus nicht wieder an"
        frei = rechenzeit()
        a, = fenster(1)
        taste("super+Up", "super+Up")
        assert warte(lambda: x.liste[a]["gross"])
        time.sleep(2)
        zu = rechenzeit()
        assert zu - ruhe < max(.05, (frei - ruhe) / 3), f"rechnet hinter dem Fenster weiter: {zu:.2f}, davor {frei:.2f}, ohne Bewegung {ruhe:.2f}"


@probe
def skin_nach_tageszeit():
    fenster(0)
    jetzt = time.localtime()
    vor, nach = (f"{(jetzt.tm_hour + d) % 24:02}:00" for d in (-2, 3))
    skin = lambda: (time.sleep(.5), Einstellungen()["skin"])[1]
    with Eingestellt(skin_wann="uhr", skin_von=nach, skin_bis=vor, skin_tag="papier", skin_nacht="graphit") as stelle:
        subprocess.run(["rastona", "setze", "graphit"], check=True)
        stelle(skin_tageszeit="an")
        time.sleep(1)
        assert skin() == "graphit", "abends nicht der dunkle Skin"
        stelle(skin_von=vor, skin_bis=nach)
        assert warte(lambda: skin() == "papier", 9), "tagsüber nicht der helle Skin"
        subprocess.run(["rastona", "setze", "ampel"], check=True)      # selbst gewählt: gilt ab jetzt für den Tag
        time.sleep(7)
        assert skin() == "ampel" and Einstellungen()["system"]["skin.tag"] == "ampel", "die eigene Wahl zählt nicht"
        stelle(skin_von=nach, skin_bis=vor)
        assert warte(lambda: skin() == "graphit", 9), "der Abend kommt nicht"


@probe
def farben_aus_dem_bild():
    """Ein neues Foto färbt die Oberfläche; wer selbst eine Farbe wählt, behält das letzte Wort."""
    from PyQt6.QtGui import QColor, QImage
    from rastona import bildfarben
    from rastona.__main__ import rufe
    fenster(0)
    e = Einstellungen()
    vorher, eigenes = e["anpassungen"], e["eigenesBild"]
    winkel = lambda f: bildfarben.zerlegt(f)[2]
    vom_bild = lambda: Einstellungen()["anpassungen"].get("bild", {})
    with tempfile.TemporaryDirectory() as t, Eingestellt(grund_farben="alles"):
        try:
            for farbe in ("#c02040", "#2060c0"):
                b = QImage(640, 400, QImage.Format.Format_RGB32)
                b.fill(QColor(farbe))
                b.save(f"{t}/{farbe[1:]}.png")
                e = Einstellungen()
                e["eigenesBild"] = f"{t}/{farbe[1:]}.png"
                e["anpassungen"].setdefault(e["skin"], {})["hintergrund"] = "bleibt"
                e.speichern()
                rufe("NeuLesen")
                assert warte(lambda: "akzent" in vom_bild() and bildfarben.abstand(winkel(vom_bild()["akzent"]), winkel(farbe)) < 12, 6), f"{farbe} kommt nicht an: {vom_bild()}"
            subprocess.run(["rastona", "anpassen", "akzent=#118833"], check=True)
            assert warte(lambda: not vom_bild(), 6), "das Bild überstimmt die eigene Wahl"
            e = Einstellungen()
            assert e["anpassungen"][e["skin"]]["akzent"] == "#118833" and "grund.farben" not in e["system"], "die eigene Farbe gilt nicht"
        finally:
            e = Einstellungen()
            e["anpassungen"], e["eigenesBild"] = vorher, eigenes
            e.speichern()
            rufe("NeuLesen")


def hilfsfenster(name):
    """Lage eines Fensters von „Leichter bedienen“ oder None"""
    r = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", f"^Rastona-{name}$", "getwindowgeometry", "--shell"], capture_output=True, text=True).stdout
    z = dict(l.split("=") for l in r.split() if "=" in l)
    return {k: int(z[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")} if "HEIGHT" in z else None


def ruhe_auf(px, py):
    """Fährt die Maus hin und lässt sie dort liegen."""
    for dx in (25, 0):
        subprocess.run(["xdotool", "mousemove", str(px + dx), str(py)], check=True)
        time.sleep(.15)


@probe
def lupe_an_und_aus():
    """Win und + zeigt die Lupe und hält ihr den Rand frei, Win und - nimmt sie wieder weg."""
    a, = fenster(1)
    with Eingestellt(hilfe_lupenkraft=200, hilfe_lupe="aus", hilfe_lupenform="streifen"):
        taste("super+Up")
        assert warte(lambda: x.rahmen(a)[1] <= 2), "das Fenster ist nicht groß"
        taste("super+plus")
        assert warte(lambda: hilfsfenster("Lupe"), 8), "die Lupe kommt nicht"
        unten = lambda: (lambda l: l["Y"] + l["HEIGHT"])(hilfsfenster("Lupe"))
        assert warte(lambda: x.rahmen(a)[1] >= unten() - 2, 6), "das große Fenster liegt unter der Lupe"
        taste("super+minus")
        assert warte(lambda: Einstellungen()["system"].get("hilfe.lupenkraft") == 150), "Win und - verkleinert nicht"
        taste("super+minus")
        assert warte(lambda: not hilfsfenster("Lupe"), 5), "die Lupe bleibt stehen"
        assert warte(lambda: x.rahmen(a)[1] <= 2, 6), "der Rand bleibt frei, obwohl die Lupe weg ist"


@probe
def tastatur_auf_dem_bildschirm():
    """Angetippte Tasten kommen im Fenster an, auch groß und auch, wenn kurze Berührungen nicht zählen."""
    with tempfile.TemporaryDirectory() as t, Eingestellt(hilfe_bildtastatur="an", hilfe_langsam="an"):
        fenster(0)
        assert warte(lambda: hilfsfenster("Bildschirmtastatur"), 8), "die Tastatur kommt nicht"
        p = subprocess.Popen(["xterm", "-T", "schreib", "-e", f"cat > {t}/text"], stderr=subprocess.DEVNULL)
        assert warte(lambda: any(f["titel"] == "schreib" for f in x.programme()))
        time.sleep(.6)
        l = hilfsfenster("Bildschirmtastatur")
        def tippe(reihe, spalte):
            subprocess.run(["xdotool", "mousemove", str(round(l["X"] + 6 + (l["WIDTH"] - 12) * spalte / 16)), str(round(l["Y"] + 8 + (l["HEIGHT"] - 16) * (reihe + .5) / 5)), "sleep", ".1", "click", "1"], check=True)
            time.sleep(.2)
        for wo in ((1, 4), (1, 4), (3, 1), (1, 4), (1, 13.9)):        # e e Umschalt e Eingabe
            tippe(*wo)
        assert warte(lambda: Path(t, "text").read_text() == "eeE\n"), f"es kommt an: {Path(t, 'text').read_text()!r}"
        p.terminate()
        assert warte(lambda: not any(f["titel"] == "schreib" for f in x.programme()))
        # Das Startmenü liegt neben der Tastatur, nicht darauf: Die Suche lässt sich mit ihr füllen.
        subprocess.run(["rastona", "tue", "start"], check=True)
        assert warte(klappe_offen), "das Startmenü kommt nicht"
        time.sleep(.6)
        _, sy, _, sh = x.rahmen(x.aktiv)
        assert sy + sh <= l["Y"] + 1, f"das Startmenü verdeckt die Tastatur: {sy + sh} statt {l['Y']}"
        for wo in ((1, 6), (1, 4), (1, 5), (3, 8), (1, 13.9)):      # t e r m Eingabe
            tippe(*wo)
        assert warte(lambda: any("terminal" in (f["titel"] + f["klasse"]).lower() for f in x.programme()), 8), "die Suche im Startmenü bekommt die Tasten nicht"
        tippe(4, 15.2)      # „Schließen“
        assert warte(lambda: not hilfsfenster("Bildschirmtastatur"), 6), "sie schließt sich nicht"
        assert warte(lambda: not Einstellungen()["system"].get("hilfe.bildtastatur")), "die Einstellung bleibt an"
        p.terminate()


@probe
def klicken_durch_stillhalten():
    """Wer stillhält, klickt: Das hintere Fenster kommt nach vorn. „Ziehen“ verschiebt eines."""
    a, b = fenster(2)
    with Eingestellt(hilfe_verweilen="an", hilfe_verweilzeit=700):
        assert warte(lambda: hilfsfenster("Klickwahl"), 8), "die Klickwahl kommt nicht"
        x.setze(a, (80, 80, 500, 300))
        x.setze(b, (700, 80, 500, 300))
        x.aktiviere(b)
        assert warte(lambda: x.aktiv == b)
        time.sleep(.5)
        ruhe_auf(300, 250)
        assert warte(lambda: x.aktiv == a, 4), "Stillhalten klickt nicht"
        w = hilfsfenster("Klickwahl")
        ruhe_auf(w["X"] + w["WIDTH"] // 2, w["Y"] + round(w["HEIGHT"] * .7))
        time.sleep(1.4)
        vorher = x.rahmen(a)
        ruhe_auf(300, 92)
        time.sleep(1.2)
        for i in range(1, 9):
            subprocess.run(["xdotool", "mousemove", str(300 + 15 * i), str(92 + 10 * i)], check=True)
            time.sleep(.04)
        assert warte(lambda: x.rahmen(a)[0] > vorher[0] + 60, 4), "„Ziehen“ verschiebt das Fenster nicht"
        time.sleep(1.4)
    assert warte(lambda: not hilfsfenster("Klickwahl"), 5), "die Klickwahl bleibt stehen"


class Echt:
    """Bewegt Maus und Tastatur dort, wo es die Hand täte: am Gerät selbst. xdotool träfe nur das Ersatzgerät, das „Ruhige Hand“ und „Eine Taste“ nicht anfassen."""

    def __init__(self):
        xi, self.t, self.x = ctypes.CDLL("libXi.so.6"), ctypes.CDLL("libXtst.so.6"), ctypes.CDLL("libX11.so.6")
        self.x.XOpenDisplay.restype = xi.XOpenDevice.restype = ctypes.c_void_p
        self.d = ctypes.c_void_p(self.x.XOpenDisplay(None))
        liste = subprocess.run(["xinput", "list", "--short"], capture_output=True, text=True).stdout.splitlines()
        nr = lambda art: next((int(z.split("id=")[1].split()[0]) for z in liste if "slave" in z and art in z and "XTEST" not in z), None)      # noqa: E731
        nummern = nr("pointer"), nr("keyboard")
        self.da = None not in nummern
        if not self.da:
            print("        ausgelassen: Hier gibt es keine Maus und Tastatur")
            return
        self.maus, self.tasten = (ctypes.c_void_p(xi.XOpenDevice(self.d, ctypes.c_ulong(n))) for n in nummern)

    def bewege(self, dx, dy):
        self.t.XTestFakeDeviceMotionEvent(self.d, self.maus, 1, 0, (ctypes.c_int * 2)(dx, dy), 2, 0)
        self.x.XSync(self.d, 0)

    def klick(self):
        for unten in (1, 0):
            self.t.XTestFakeDeviceButtonEvent(self.d, self.maus, 1, unten, None, 0, 0)
            self.x.XSync(self.d, 0)
            time.sleep(.04)

    def taste(self, code):
        for unten in (1, 0):
            self.t.XTestFakeDeviceKeyEvent(self.d, self.tasten, code, unten, None, 0, 0)
            self.x.XSync(self.d, 0)
            time.sleep(.04)


@probe
def ruhige_hand():
    """Zittert die Maus, bleibt der Zeiger fast stehen; ein Weg kommt an; danach gehört die Maus wieder allen."""
    hand = Echt()
    if not hand.da:
        return
    frei = lambda: "floating" not in subprocess.run(["xinput", "list", "--short"], capture_output=True, text=True).stdout
    ort = lambda: (lambda q: (q.root_x, q.root_y))(x.wurzel.query_pointer())

    def zittere():
        alt, orte, los = (0, 0), [], time.monotonic()
        while (t := time.monotonic() - los) < 2.4:
            neu = round(20 * math.sin(31 * t)), round(20 * math.sin(28 * t))
            hand.bewege(neu[0] - alt[0], neu[1] - alt[1])
            alt = neu
            if t > 1:
                orte.append(ort())
            time.sleep(.008)
        return max(max(o[i] for o in orte) - min(o[i] for o in orte) for i in (0, 1))
    subprocess.run(["xdotool", "mousemove", "600", "300"], check=True)
    ohne = zittere()
    with Eingestellt(hilfe_ruhigehand="an"):
        assert warte(lambda: not frei(), 8), "Rastona nimmt die Maus nicht"
        subprocess.run(["xdotool", "mousemove", "600", "300"], check=True)
        time.sleep(.5)
        mit = zittere()
        assert mit < ohne / 3, f"der Zeiger zittert noch: {mit} statt {ohne}"
        subprocess.run(["xdotool", "mousemove", "300", "300"], check=True)
        time.sleep(.5)
        hand.bewege(400, 100)
        assert warte(lambda: abs(ort()[0] - 700) < 4 and abs(ort()[1] - 400) < 4, 3), f"der Weg kommt nicht an: {ort()}"
    assert warte(frei, 6), "die Maus bleibt gegriffen"


@probe
def alles_mit_einer_taste():
    """Nur mit der Leertaste: schreiben und das Fenster wechseln. Dreimal Esc gibt die Tastatur zurück."""
    hand = Echt()
    if not hand.da:
        return

    def station():
        r = subprocess.run(["xdotool", "search", "--name", "^Rastona-Eine-Taste$"], capture_output=True, text=True).stdout.split()
        r = r and subprocess.run(["xprop", "-id", r[-1], "-notype", "-f", "_RASTONA_STATION", "8u", "_RASTONA_STATION"], capture_output=True, text=True).stdout
        return r.split('"')[1] if r and '"' in r else ""

    def waehle(anfang):
        assert warte(lambda: station().startswith(anfang), 25), f"{anfang} kommt nicht dran, zuletzt {station()!r}"
        hand.taste(65)
        time.sleep(.45)
    with tempfile.TemporaryDirectory() as t:
        p = subprocess.Popen(["xterm", "-T", "schreib", "-e", "sh", "-c", f"cat > {t}/text"])
        assert warte(lambda: any(f["titel"] == "schreib" for f in x.programme()))
        try:
            with Eingestellt(hilfe_ohnesperre="an", hilfe_eintasteschritt=700, hilfe_eintaste="an"):
                assert warte(lambda: station(), 25), "der Rahmen kommt nicht"       # beim ersten Mal startet die Oberfläche einmal neu
                time.sleep(4)
                x.aktiviere(next(f["nr"] for f in x.programme() if f["titel"] == "schreib"))
                waehle("Schreiben")
                for z in ("e", "e", "h", "h", "Leer", "Eingabe", "Leer", "Fertig"):        # je Zeichen: erst die Zeile, dann das Feld
                    waehle(z)
                assert warte(lambda: Path(t, "text").read_text() == "eh\n"), f"es kommt an: {Path(t, 'text').read_text()!r}"
                for _ in range(3):
                    hand.taste(9)
                assert warte(lambda: Einstellungen()["system"].get("hilfe.eintaste") is not True, 6), "dreimal Esc beendet es nicht"
                assert warte(lambda: not hilfsfenster("Eine-Taste"), 6), "der Streifen bleibt stehen"
        finally:
            p.terminate()


@probe
def untertitel_zum_mitlesen():
    """Spricht der Rechner, erscheint Text; ist es still, verschwindet er. Nach dem Ausschalten hört nichts mehr zu."""
    from rastona import diktat
    if not (diktat.bereit(diktat.wahl(Einstellungen()["system"].get("diktat.modell") or "")) and all(map(shutil.which, ("espeak-ng", "pactl", "paplay")))):
        print("        ausgelassen: Spracherkennung, espeak-ng oder PulseAudio fehlt")
        return
    laeuft = lambda: subprocess.run(["pgrep", "-u", str(os.getuid()), "-fa", "diktat.py bleibe|^/usr/bin/parec|^parec"], capture_output=True, text=True).stdout     # noqa: E731
    vorher = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True).stdout.strip()
    modul = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=mitlesen"], capture_output=True, text=True, check=True).stdout.strip()
    try:
        subprocess.run(["pactl", "set-default-sink", "mitlesen"], check=True)
        with Eingestellt(hilfe_untertitel="an"), tempfile.TemporaryDirectory() as t:
            assert warte(lambda: hilfsfenster("Untertitel"), 10), "die Untertitel kommen nicht"
            assert warte(lambda: not hilfsfenster("Untertitel"), 15), "bei Stille bleibt das Feld stehen"
            subprocess.run(["espeak-ng", "-v", "de", "-s", "140", "-w", t + "/s.wav", "Guten Tag und willkommen zu den Nachrichten. Heute scheint die Sonne."], check=True)
            subprocess.Popen(["paplay", "--device=mitlesen", t + "/s.wav"])
            assert warte(lambda: hilfsfenster("Untertitel"), 20), "Gesprochenes erscheint nicht als Text"
            assert warte(lambda: not hilfsfenster("Untertitel"), 30), "der Text verschwindet nicht wieder"
        assert warte(lambda: not laeuft(), 6), f"es hört noch etwas zu: {laeuft()}"
    finally:
        subprocess.run(["pactl", "set-default-sink", vorher], check=False)
        subprocess.run(["pactl", "unload-module", modul], check=False)


@probe
def sperrt_trotz_menue():
    """Ein offenes Fenstermenü hält Tastatur und Maus fest. Gesperrt wird trotzdem, und ein abgestürztes Sperrbild kommt wieder. Auch ohne Oberfläche sperrt der Rechner."""
    nr = lambda: subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "i3lock"], capture_output=True, text=True).stdout.split()
    lage = lambda: subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); from rastona import sperre; print(sperre.lage())", str(rastona.WURZEL)], capture_output=True, text=True).stdout.strip()
    auf = lambda: subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "rastona[.]sperre halte"], check=False)
    a, = fenster(1)
    shell = subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "start.py rastona[.]shell"], capture_output=True, text=True).stdout.split()
    try:
        links, oben, breit, _hoch = x.rahmen(a)
        subprocess.run(["xdotool", "mousemove", str(links + breit // 3), str(oben + 12), "click", "3"], check=True)
        time.sleep(.7)
        assert x.wurzel.grab_pointer(False, 0, X.GrabModeAsync, X.GrabModeAsync, X.NONE, X.NONE, X.CurrentTime) == X.AlreadyGrabbed, "das Fenstermenü ist nicht offen"
        subprocess.run(["rastona", "tue", "sperren"], check=True)
        assert warte(lambda: lage() == "steht", 12), f"mit offenem Menü bleibt der Bildschirm offen: {lage()}"
        alt = nr()
        subprocess.run(["kill", "-9", *alt], check=True)
        assert warte(lambda: lage() == "steht" and nr() and not set(nr()) & set(alt), 8), "ein abgestürztes Sperrbild kommt nicht wieder"
        auf()
        assert warte(lambda: lage() == "auf" and not nr(), 6)
        time.sleep(1)
        subprocess.run(["kill", "-STOP", *shell], check=True)
        subprocess.run([sys.executable, "-I", "-B", str(rastona.WURZEL / "rastona/start.py"), "rastona.sperre", "selbst"], check=True, timeout=15)
        assert lage() == "steht", "hängt die Oberfläche, sperrt niemand"
        subprocess.run(["kill", "-CONT", *shell], check=True)
        time.sleep(2)
        assert lage() == "steht", "die Oberfläche nimmt das Sperrbild wieder weg"
    finally:
        subprocess.run(["kill", "-CONT", *shell], check=False)
        auf()
        time.sleep(1)


@probe
def sperrbild_und_hilfen():
    """Lineal und Klickwahl verschwinden vor dem Sperrbild und kommen wieder. Mit Bildschirmtastatur bleibt Zeit zum Abbrechen, und wer es will, wird nie von selbst gesperrt."""
    gesperrt = lambda: subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "i3lock"], capture_output=True).returncode == 0
    auf = lambda: subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "rastona[.]sperre halte"], check=False)
    tue = lambda a: subprocess.run(["rastona", "tue", a], check=True)
    ablauf = lambda: subprocess.run(["xset", "q"], capture_output=True, text=True).stdout.split("timeout:")[1].split()[0]
    fenster(0)
    try:
        with Eingestellt(hilfe_lineal="an", hilfe_verweilen="an"):
            beide = lambda: [bool(hilfsfenster(n)) for n in ("Leselineal", "Klickwahl")]
            assert warte(lambda: all(beide()), 8), "die Hilfen kommen nicht"
            tue("sperren")
            assert warte(gesperrt, 6), "es sperrt nicht"
            assert warte(lambda: not any(beide()), 4), "die Hilfen liegen über dem Sperrbild"
            time.sleep(2)
            assert not any(beide()), "die Hilfen kommen vor dem Entsperren wieder"
            auf()
            assert warte(lambda: all(beide()), 8), "nach dem Entsperren fehlen die Hilfen"
            # Stürzt die Oberfläche hinter dem Sperrbild ab, weiß die neue noch davon.
            tue("sperren")
            assert warte(gesperrt, 6)
            time.sleep(2)
            shell = lambda: subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "start.py rastona[.]shell"], capture_output=True, text=True).stdout.split()
            alt = shell()
            subprocess.run(["kill", "-9", *alt], check=True)
            assert warte(lambda: shell() and shell() != alt, 10), "die Oberfläche startet nicht neu"
            time.sleep(6)
            assert gesperrt() and not any(beide()), "nach einem Absturz liegen die Hilfen über dem Sperrbild"
            auf()
            assert warte(lambda: all(beide()), 8), "nach Absturz und Entsperren fehlen die Hilfen"
        with Eingestellt(hilfe_bildtastatur="an"):
            assert warte(lambda: hilfsfenster("Bildschirmtastatur"), 8)
            assert ablauf() != "0", "die Sperre ist ohne Zustimmung aus"
            tue("sperren")
            time.sleep(2)
            assert not gesperrt(), "es sperrt ohne Vorwarnung"
            tue("sperren")
            assert warte(gesperrt, 6), "das zweite Mal sperrt nicht"
            auf()
            assert warte(lambda: not gesperrt())
            time.sleep(1)
            tue("sperren-selbst")
            assert warte(gesperrt, 6), "ohne Zustimmung muss sich der Rechner weiter von selbst sperren"
            auf()
            assert warte(lambda: not gesperrt())
            subprocess.run(["rastona", "einstellen", "hilfe.ohnesperre=an"], check=True)
            assert warte(lambda: ablauf() == "0"), "die Zeit läuft weiter"
            tue("sperren-selbst")
            time.sleep(2)
            assert not gesperrt(), "es sperrt trotzdem von selbst"
        assert warte(lambda: ablauf() != "0"), "ohne Bildschirmtastatur gilt die Sperre nicht wieder"
    finally:
        auf()
        subprocess.run(["rastona", "einstellen", "hilfe.ohnesperre=aus"], check=False)


@probe
def warnton_leuchtet_auf():
    """Statt eines Warntons leuchtet einmal der Rand auf."""
    fenster(0)
    with Eingestellt(hilfe_blitz="an"):
        time.sleep(.5)
        subprocess.Popen(["xterm", "-T", "eins", "-e", "sleep 1; printf '\\a'; sleep 2"], stderr=subprocess.DEVNULL)
        assert warte(lambda: hilfsfenster("Blitz"), 6), "der Rand leuchtet nicht auf"
        assert warte(lambda: not hilfsfenster("Blitz"), 4), "der Rand leuchtet weiter"


def kurs_mit_tasten(kapitel, kachel):
    """Von der Startseite über die Lernkarte ins erste Kapitel eines Kurses, das Quiz allein mit den Tasten A, B, C lösen, Kapitel geschafft."""
    from rastona.__main__ import rufe
    datei = Path.home() / ".config/rastona/einstellungen.json"
    alt = Einstellungen()["anfang"]

    def da():
        return next((f["nr"] for f in x.programme() if f["klasse"] == "rastona-anfang"), 0)

    def stand():
        return json.loads(datei.read_text("utf-8"))["anfang"]
    fenster(0)
    try:
        e = Einstellungen()
        e["anfang"] = {**alt, "fertig": [], "geloest": [], "quiz": [], "gefeiert": [], "kapitel": kapitel, "seite": 3, "gross": False, "start": False, "klasse": ""}
        e.speichern()
        rufe("NeuLesen")
        time.sleep(.6)
        subprocess.run(["rastona", "tue", "erste-schritte"], check=True)
        assert warte(lambda: da() and x.aktiv == da()), "die Startseite öffnet sich nicht"
        time.sleep(.6)
        taste(*["Tab"] * (kachel - 1), "Return")
        time.sleep(.6)
        taste("Return")                                         # „Weitermachen“ oder „Anfangen“
        time.sleep(.8)
        assert (stand()["kapitel"], stand()["seite"]) == (kapitel, 3), f"die Kachel führt nicht ins Quiz des ersten Kapitels: {stand()['kapitel']}, {stand()['seite']}"
        for _ in range(3):                                      # drei Fragen; die Reihenfolge der Antworten ist gemischt, also alle drei Tasten
            taste("a", "b", "c")
            time.sleep(.3)
            taste("Return")                                     # „Nächste Frage“, zuletzt „Weiter“
            time.sleep(.5)
        assert warte(lambda: kapitel in stand()["fertig"]), "nach dem Quiz ist das Kapitel nicht geschafft"
        assert kapitel + "/Quiz" in stand()["geloest"], f"das Quiz zählt nicht als gelöst: {stand()['geloest']}"
        taste("alt+F4")
        assert warte(lambda: not da()), "das Fenster schließt nicht"
    finally:
        subprocess.run(["rastona", "tue", "rundgang-zu"], check=True)
        e = Einstellungen()
        e["anfang"] = alt
        e.speichern()
        rufe("NeuLesen")


@probe
def internetkurs():
    """Der Kurs „Internet“, dritte Kachel der Startseite."""
    kurs_mit_tasten("netz-netz", 3)


@probe
def kikurs():
    """Der Kurs „KI und Betrug“, vierte Kachel der Startseite."""
    kurs_mit_tasten("ki-klug", 4)


@probe
def neues_nach_dem_update():
    """Die Karte erscheint nach einem Update einmal, nimmt niemandem die Tastatur weg, und die Liste geht mit Tasten auf und zu."""
    from rastona.__main__ import rufe
    alt = Einstellungen()["neues"]
    fassung = (Path(rastona.__file__).resolve().parent.parent / "paket/fassung").read_text("utf-8").strip()

    def karte():
        r = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^Neu in Rastona$"], capture_output=True, text=True, check=False)
        return [int(n) for n in r.stdout.split()]

    def stelle(stand):
        e = Einstellungen()
        e["neues"] = stand
        e.speichern()
        rufe("NeuLesen")
    a, = fenster(1)
    try:
        stelle(fassung)
        assert warte(lambda: not karte()), "die Karte steht da, obwohl alles angesehen ist"
        stelle("0.70.0")
        assert warte(karte), "die Karte erscheint nicht"
        assert x.aktiv == a, "die Karte nimmt dem Fenster die Tastatur weg"
        subprocess.run(["rastona", "tue", "neues"], check=True)
        assert warte(lambda: Einstellungen()["neues"] == fassung), "die Liste gilt nicht als angesehen"
        taste("Escape")
        time.sleep(.5)
        assert not karte(), "die Karte kommt nach der Liste wieder"
    finally:
        stelle(alt)


if __name__ == "__main__":
    schlecht = 0
    subprocess.run(["rastona", "tue", "rundgang-zu"], check=False)     # sonst liegt er bei einem frischen Konto über allem
    neue_fenster(os.environ.get("RASTONA_PROBE_WO", "mitte"))
    for f in proben:
        if sys.argv[1:] and f.__name__ not in sys.argv[1:]:
            continue
        try:
            f()
            print("ok     ", f.__name__)
        except Exception as e:      # eine gescheiterte Probe soll die übrigen nicht verhindern
            schlecht += 1
            print("FEHLER ", f.__name__, "-", str(e) if isinstance(e, AssertionError) else repr(e))
    subprocess.run(["pkill", "-x", "xterm"], check=False)
    sys.exit(bool(schlecht))
