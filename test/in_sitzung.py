#!/usr/bin/env python3
"""Prüft die Bedienung in einer laufenden Kniff-Sitzung mit echten Tastendrücken.

Nur in einer Testumgebung starten: Das Programm öffnet und schließt Fenster und tippt selbst.
Aufruf in der Sitzung:  python3 test/in_sitzung.py [NAME …]
Braucht: xterm, xdotool, xclip und den Befehl kniff
"""
import json
import shutil
import subprocess
import sys
import tempfile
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
    fenster(1)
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


@probe
def widgets_hinter_der_uhr():
    a, = fenster(1)
    taste("super+c")
    assert warte(lambda: offen("Kniff") and x.liste.get(x.aktiv, {}).get("klasse") == "kniff"), "Win+C öffnet die Widgets nicht"
    breit = x.rahmen(x.aktiv)[2]
    assert breit > 380, f"Die Fläche ist zu schmal: {breit}"
    taste("Escape")
    assert warte(lambda: x.aktiv == a), "Escape schließt die Widgets nicht"


def titel(n):
    return x.liste[n]["titel"]


def wahl_offen(ja=True):
    assert warte(lambda: offen("Kniff-Fensterwahl") == ja), f"Fensterwahl offen: {not ja}"
    if ja:
        assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Kniff-Fensterwahl"), "Fensterwahl hat keinen Fokus"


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
    assert not offen("Kniff-Fensterwahl"), "Liegt rechts schon ein Fenster, fragt Kniff nicht"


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
    assert warte(lambda: offen("Kniff-Reiter")), "Reiter fehlen"
    oben = lage[1] + 34
    assert warte(lambda: x.eigener_rahmen(b)[:2] == (lage[0], oben) and x.eigener_rahmen(c)[:2] == (lage[0], oben)), (x.eigener_rahmen(b), lage)
    taste("super+Next")
    assert warte(lambda: x.aktiv == c), "Bild ab blättert"
    taste("super+Right")
    assert warte(lambda: x.eigener_rahmen(c)[0] == x.eigener_rahmen(b)[0] > 700), "Der ganze Stapel zieht um"
    warte(lambda: offen("Kniff-Fensterwahl"), 1)
    taste("Escape")
    x.aktiviere(c)
    assert warte(lambda: x.aktiv == c)
    subprocess.run(["xdotool", "windowsize", str(c), "500", "400"], check=True)
    assert warte(lambda: abs(x.eigener_rahmen(b)[2] - x.eigener_rahmen(c)[2]) < 12 and x.eigener_rahmen(b)[2] < 520), "Andere folgen der Größe"
    taste("super+shift+g")
    assert warte(lambda: not offen("Kniff-Reiter")), "Zwei weniger eins ist kein Stapel mehr"


@probe
def schublade():
    a, b = fenster(2)
    taste("super+shift+49")
    assert warte(lambda: x.liste.get(x.aktiv, {}).get("klasse") == "kniff")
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
    zeige = subprocess.Popen(["xterm", "-T", "schrift", "-fa", "DejaVu Sans Mono", "-fs", "20", "-geometry", "40x6+100+100", "-e", "echo; echo ' Kniff kann lesen 123'; sleep 9"])
    try:
        assert warte(lambda: any(f["titel"] == "schrift" for f in x.programme()))
        n = next(f["nr"] for f in x.programme() if f["titel"] == "schrift")
        time.sleep(.5)
        rx, ry, rb, rh = x.rahmen(n)
        taste("super+shift+t")
        assert warte(lambda: offen("Kniff-Aufnahme"))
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
        assert "Kniff kann lesen 123" in text, repr(text)
    finally:
        zeige.kill()


@probe
def endlosband():
    try:
        subprocess.run(["kniff", "anpassen", "band=2"], check=True)
        a, b, c = fenster(3)
        assert warte(lambda: x.auf_platz(b) == "links" and x.auf_platz(c) == "rechts"), (x.rahmen(b), x.rahmen(c))
        taste("super+Left")
        assert warte(lambda: x.aktiv == b)
        taste("super+Left")
        assert warte(lambda: x.aktiv == a and x.auf_platz(a) == "links" and x.sichtbare().index(b) < x.sichtbare().index(c) and x.auf_platz(b) == "rechts"), [(titel(n), x.aktiv == n, x.rahmen(n)) for n in x.sichtbare()]
        taste("super+shift+Right")
        assert warte(lambda: x.auf_platz(a) == "rechts" and x.auf_platz(b) == "links")
    finally:
        subprocess.run(["kniff", "zuruecksetzen", "band"], check=True)


@probe
def startknopf_in_der_ecke():
    """Der Startknopf füllt in jedem Skin die Ecke unten links; liegt die Leiste oben oder rechts, die nächstgelegene Ecke."""
    fenster(1)
    sx, sy, sb, sh = x.schirme()[0]

    def start_offen():
        return x.liste.get(x.aktiv, {}).get("klasse") == "kniff"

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
            subprocess.run(["kniff", "setze", str(nummer)], check=True)
            pruefe(f"Skin {nummer}")
        for seite, ex, ey in (("oben", 0, 0), ("rechts", 1, 1), ("links", 0, 1)):
            subprocess.run(["kniff", "anpassen", f"seite={seite}"], check=True)
            pruefe(f"Lichtkante {seite}", ex, ey)
    finally:
        subprocess.run(["kniff", "zuruecksetzen", "seite"], check=True)
        subprocess.run(["kniff", "setze", "lichtkante"], check=True)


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
        return next((n for n, e in x.liste.items() if e["klasse"] == "kniff-dateien"), None)
    taste("super+e")
    assert warte(unserer, 10), "Dateien geht nicht auf"
    with tempfile.TemporaryDirectory() as t:
        wo = Path(t)
        (wo / "alt.txt").write_text("1")
        subprocess.run(["kniff", "dateien", t], check=True)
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
def dateimanager_erweitert():
    """Werkzeuge für Bastler: Fenster teilen, in die andere Hälfte kopieren, Befehlspalette, Befehlszeile."""
    def unserer():
        return next((n for n, e in x.liste.items() if e["klasse"] == "kniff-dateien"), None)
    datei = Path.home() / ".config/kniff/dateien.json"
    vorher = datei.read_text("utf-8") if datei.exists() else "{}"
    try:
        time.sleep(1)       # der letzte Vorgang schreibt beim Beenden noch
        datei.write_text(json.dumps({**json.loads(vorher), "bastler": True, "befehlszeile": False, "ansicht": "liste", "tasten": {}}), "utf-8")
        with tempfile.TemporaryDirectory() as t:
            wo = Path(t)
            (wo / "ziel").mkdir()
            (wo / "zettel.txt").write_text("1")
            subprocess.Popen(["kniff", "dateien", t], stderr=subprocess.DEVNULL)      # der erste Aufruf bleibt offen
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


@probe
def einstellungsfenster():
    """Win+I öffnet das Fenster, die Suche springt zur Einstellung, ein zweiter Aufruf öffnet kein zweites Fenster."""
    fenster(1)

    def offene():
        return [f for f in x.programme() if f["klasse"] == "kniff-einstellungen"]
    taste("super+i")
    assert warte(lambda: offene() and x.aktiv == offene()[0]["nr"]), "Win+I öffnet die Einstellungen nicht"
    subprocess.run(["kniff", "tue", "einstellungen-ton"], check=True)
    time.sleep(.5)
    lies()
    assert len(offene()) == 1
    taste("super+Left")
    assert warte(lambda: x.auf_platz(offene()[0]["nr"]) == "links"), "Das Fenster lässt sich nicht anordnen"
    taste("alt+F4")
    assert warte(lambda: not offene()), "Das Fenster schließt nicht"


@probe
def einstellen_im_terminal():
    """Werte wirken sofort und gehen wieder auf die Vorgabe zurück."""
    def verzug():
        return subprocess.run(["xset", "q"], capture_output=True, text=True).stdout
    try:
        subprocess.run(["kniff", "einstellen", "tastatur.verzug=300"], check=True)
        assert warte(lambda: "repeat delay:  300" in verzug()), "Der Verzug der Tastatur ändert sich nicht"
        assert subprocess.run(["kniff", "einstellen", "tastatur.verzug=1"], capture_output=True).returncode == 1
    finally:
        subprocess.run(["kniff", "einstellen", "tastatur.verzug="], check=True)


@probe
def diktieren():
    """Spielt gesprochenen Text in ein stummes Tongerät, dessen Mitschnitt als Mikrofon dient."""
    from kniff import diktat
    if not (diktat.bereit() and all(map(shutil.which, ("espeak-ng", "pactl", "paplay")))):
        print("        ausgelassen: Spracherkennung, espeak-ng oder PulseAudio fehlt")
        return
    fenster(1)
    ziel = Path(tempfile.gettempdir()) / "kniff-diktat.txt"
    ziel.unlink(missing_ok=True)
    subprocess.Popen(["xterm", "-T", "Brief", "-e", f"cat > {ziel}"], stderr=subprocess.DEVNULL)
    assert warte(lambda: x.liste.get(x.aktiv, {}).get("titel") == "Brief")
    modul = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=probe"], capture_output=True, text=True, check=True).stdout.strip()
    vorher = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip()
    try:
        subprocess.run(["pactl", "set-default-source", "probe.monitor"], check=True)
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["espeak-ng", "-v", "de", "-s", "140", "-w", t + "/s.wav", "Hallo Oma, wir kommen am Sonntag."], check=True)
            subprocess.run(["xdotool", "keydown", "super", "keydown", "h"], check=True)
            time.sleep(.6)
            subprocess.run(["paplay", "--device=probe", t + "/s.wav"], check=True)
            subprocess.run(["xdotool", "keyup", "h", "keyup", "super"], check=True)
        time.sleep(1)
        ende = time.monotonic() + 15
        text = ""
        while "Oma" not in text and time.monotonic() < ende:
            time.sleep(.3)
            text = subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, text=True).stdout
        assert "Hallo Oma" in text, repr(text)
        time.sleep(.8)
        taste("Return")
        assert warte(lambda: "Hallo Oma" in ziel.read_text("utf-8")), "Der Text kommt nicht im Fenster an"
    finally:
        subprocess.run(["pactl", "set-default-source", vorher], check=False)
        subprocess.run(["pactl", "unload-module", modul], check=False)
        ziel.unlink(missing_ok=True)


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
