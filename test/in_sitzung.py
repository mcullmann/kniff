#!/usr/bin/env python3
"""Prüft die Bedienung in einer laufenden Kniff-Sitzung mit echten Tastendrücken.

Nur in einer Testumgebung starten: Das Programm öffnet und schließt Fenster und tippt selbst.
Aufruf in der Sitzung:  python3 test/in_sitzung.py [NAME …]
Braucht: xterm, xdotool, xclip und den Befehl kniff
"""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PyQt6.QtCore import QCoreApplication  # noqa: E402

from kniff.fenster import Fenster, platz_in, welcher_platz  # noqa: E402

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
    """Ist ein Fenster von Kniff mit diesem Titel zu sehen?"""
    return any(f["klasse"] == "kniff" and f["titel"] == titel and not f["minimiert"] for f in x.liste.values())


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
    a, = fenster(1)
    ziel = Path("/tmp/kniff-ablage.txt")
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
def win_allein_oeffnet_start():
    a, = fenster(1)
    taste("Super_L")
    assert warte(lambda: x.aktiv in x.liste and x.liste[x.aktiv]["klasse"] == "kniff"), "Startmenü hat keinen Fokus"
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
            subprocess.run(["kniff", "setze", skin], check=True, stdout=subprocess.DEVNULL)
            assert warte(lambda: x.frei(0) != alt), "Die Leiste hat sich nicht verändert"
            for n, p in ((b, "links"), (a, "obenrechts")):
                # xterm wächst nur in ganzen Zeichen, daher das Spiel bei Breite und Höhe
                assert warte(lambda: all(abs(i - j) <= g for i, j, g in zip(x.rahmen(n), platz_in(p, x.frei(0)), (0, 0, 20, 20)))), (skin, x.rahmen(n), platz_in(p, x.frei(0)))
    finally:
        subprocess.run(["kniff", "setze", "lichtkante"], check=True, stdout=subprocess.DEVNULL)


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


if __name__ == "__main__":
    schlecht = 0
    for f in proben:
        if sys.argv[1:] and f.__name__ not in sys.argv[1:]:
            continue
        try:
            f()
            print("ok     ", f.__name__)
        except (AssertionError, subprocess.CalledProcessError, StopIteration) as e:
            schlecht += 1
            print("FEHLER ", f.__name__, "-", e)
    subprocess.run(["pkill", "-x", "xterm"], check=False)
    sys.exit(bool(schlecht))
