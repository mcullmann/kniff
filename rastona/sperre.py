"""Hält das Sperrbild (i3lock), bis jemand sein Passwort eingetippt hat.

i3lock braucht Tastatur und Maus für sich allein. Ist gerade ein Menü offen oder hält ein Spiel die Tastatur fest, gibt es nach etwa zwei Sekunden auf,
und stürzt es ab, ist der Bildschirm offen. Deshalb startet nie die Oberfläche selbst i3lock, sondern ein eigener Vorgang: Er schließt offene Menüs, löst fremde Griffe,
versucht es so lange, bis das Bild steht, und stellt es wieder hin, wenn es ohne Passwort verschwindet oder Tastatur und Maus verliert. Er hängt nicht an der Oberfläche; stürzt die ab,
bleibt der Rechner gesperrt.

  halte [BILD]    der Wächter
  selbst          für xss-lock: Zeit abgelaufen oder der Rechner schläft ein. Fragt die Oberfläche und sperrt selbst, wenn sie nicht antwortet.

Dieser Teil kommt ohne Qt aus: Er muss auch dann sperren, wenn die Oberfläche es nicht mehr kann.
"""
import contextlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import rastona

AUFRUF = ["i3lock", "--nofork", "--ignore-empty-password", "--show-failed-attempts", "--color", "101418"]
OFFEN_NACH = 3          # so viele vergebliche Versuche, dann erfährt es der Mensch
NACHSEHEN = 2           # so oft (Sekunden) prüft der Wächter, ob dem Sperrbild Tastatur und Maus noch gehören
EINSCHLAFEN = 8         # so viele Sekunden darf das Einschlafen auf das Sperrbild warten; logind wartet ab Werk ohnehin nur fünf


def laeuft_noch(nr, name, proc=Path("/proc")):
    """Läuft unter dieser Nummer noch das Programm dieses Namens? Ein beendeter, noch nicht abgeholter Vorgang zählt nicht."""
    try:
        kopf, _, rest = (proc / str(nr) / "stat").read_text("utf-8", "replace").rpartition(")")
    except OSError:
        return False
    return kopf.partition("(")[2] == name and rest.split()[:1] not in (["Z"], ["X"])


def sperrbild_da(anzeige, proc=Path("/proc")):
    """Die Nummer eines i3lock dieses Kontos auf dieser Anzeige oder None"""
    for p in proc.glob("[0-9]*"):
        try:
            if p.stat().st_uid != os.getuid() or not laeuft_noch(p.name, "i3lock", proc):
                continue
            umgebung = (p / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        if b"DISPLAY=" + os.fsencode(anzeige) in umgebung:
            return int(p.name)
    return None


# ------------------------------------------------------------------ Stand, den Wächter, Oberfläche und xss-lock teilen
def datei():
    ort = Path(os.environ.get("XDG_RUNTIME_DIR") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")) / "rastona"
    return ort / f"sperre-{re.sub('[^A-Za-z0-9]', '-', os.environ.get('DISPLAY', ''))}.json"


def schreibe(lage):
    d = datei()
    d.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    neu = d.with_suffix(f".{os.getpid()}")
    neu.write_text(json.dumps({"nr": os.getpid(), "lage": lage}))
    neu.replace(d)


def lies():
    try:
        d = json.loads(datei().read_text("utf-8"))
        return int(d["nr"]), str(d["lage"])
    except (OSError, ValueError, TypeError, KeyError):
        return 0, ""


def waechter():
    """Die Nummer des laufenden Wächters oder 0"""
    nr, was = lies()
    if was in ("auf", "fehlt"):     # Er ist fertig, auch wenn sein Vorgang noch einen Augenblick da ist
        return 0
    try:
        p = Path("/proc", str(nr))
        teile = (p / "cmdline").read_bytes().split(b"\0")
        return nr if nr and p.stat().st_uid == os.getuid() and b"rastona.sperre" in teile and b"halte" in teile else 0
    except OSError:
        return 0


def lage():
    """„versucht“, „offen“ (klappt noch nicht, versucht es weiter), „steht“; danach „auf“ oder „fehlt“ (i3lock). „weg“: Der Wächter ist ohne Ergebnis verschwunden."""
    was = lies()[1]
    if waechter() or was in ("auf", "fehlt"):
        return was
    if sperrbild_da(os.environ.get("DISPLAY", "")) is not None:     # Wächter weg oder ein Bild von einer älteren Fassung
        return "steht"
    return "weg" if was else ""


def starte(bild=""):
    """Startet den Wächter, unabhängig vom Aufrufenden. Läuft schon einer, bleibt es bei dem."""
    if waechter():
        return
    with contextlib.suppress(OSError):
        datei().unlink()
    subprocess.Popen(rastona.start("rastona.sperre", "halte", str(bild)), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, start_new_session=True, cwd="/",
                     env={k: v for k, v in os.environ.items() if k != "XSS_SLEEP_LOCK_FD"})


def oeffne():
    """Im Anmeldebild steht das richtige Passwort schon: Das Sperrbild darf weg."""
    nr = waechter() or sperrbild_da(os.environ.get("DISPLAY", ""))
    if nr:
        with contextlib.suppress(OSError):
            os.kill(nr, signal.SIGTERM)


# ------------------------------------------------------------------ was Tastatur und Maus festhält
LOEST = re.compile(rb"interpret XF86_?(?:Ungrab|ClearGrab)[^{]*\{[^}]*\};")        # Steht das in der Belegung, löst ein Tastendruck jeden Griff


class Bildschirm:
    """Die wenigen Griffe am X-Server, die der Wächter braucht"""

    def __init__(self):
        from Xlib import X, XK, display, protocol
        from Xlib.ext import xtest
        self.X, self.XK, self.protocol, self.xtest = X, XK, protocol, xtest
        self.d = display.Display()
        self.wurzel = self.d.screen().root

    def griffe(self):
        """Was der X-Server antwortet, wenn der Wächter selbst Tastatur und Maus für einen Augenblick nehmen will. Wer sie hält, sagt er nicht."""
        X = self.X
        t = self.wurzel.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
        m = self.wurzel.grab_pointer(False, 0, X.GrabModeAsync, X.GrabModeAsync, X.NONE, X.NONE, X.CurrentTime)
        self.d.ungrab_keyboard(X.CurrentTime)
        self.d.ungrab_pointer(X.CurrentTime)
        self.d.sync()
        return t, m

    def belegt(self):
        """Hält ein Programm Tastatur oder Maus fest?"""
        return self.X.AlreadyGrabbed in self.griffe()

    def frei(self):
        """Lässt sich Tastatur oder Maus nehmen? Solange ein Sperrbild sie hält, geht das nicht."""
        return self.X.GrabSuccess in self.griffe()

    def schliesse_menue(self):
        taste = self.d.keysym_to_keycode(self.XK.XK_Escape)
        self.xtest.fake_input(self.d, self.X.KeyPress, taste)
        self.xtest.fake_input(self.d, self.X.KeyRelease, taste)
        self.d.sync()

    def zeige_schreibtisch(self, an):
        """Ein Fenster, das nicht mehr zu sehen ist, verliert Tastatur und Maus. Danach liegt alles wieder da wie vorher."""
        art = self.d.intern_atom("_NET_SHOWING_DESKTOP")
        self.wurzel.send_event(self.protocol.event.ClientMessage(window=self.wurzel, client_type=art, data=(32, [int(an), 0, 0, 0, 0])),
                               event_mask=self.X.SubstructureRedirectMask | self.X.SubstructureNotifyMask)
        self.d.sync()

    def nimm_erlaubnis(self):
        """Erlaubt die Tastaturbelegung, Griffe per Tastendruck zu lösen, bliebe ein Sperrbild wirkungslos. Dann verliert sie nur diese Erlaubnis, für die ganze Sitzung."""
        anzeige, regeln = self.d.get_display_name(), self.d.intern_atom("_XKB_RULES_NAMES")
        jetzt = subprocess.run(["xkbcomp", "-w0", anzeige, "-"], capture_output=True, timeout=2, check=True).stdout
        if not LOEST.search(jetzt):
            return
        namen = self.wurzel.get_full_property(regeln, self.X.AnyPropertyType)
        subprocess.run(["xkbcomp", "-w0", "-", anzeige], input=LOEST.sub(b"", jetzt), capture_output=True, timeout=5, check=True)
        if namen:       # setxkbmap liest hier nach, was gilt
            teile = bytes(namen.value).split(b"\0")
            teile[4:5] = [b",".join(o for o in t.split(b",") if not o.startswith(b"grab:")) for t in teile[4:5]]
            self.wurzel.change_property(regeln, namen.property_type, namen.format, b"\0".join(teile))
            self.d.sync()

    def loese_griff(self):
        """Der letzte Weg: Xorg lässt auf Strg + Alt + ÷ (Ziffernblock) jeden Griff los, wenn die Tastaturbelegung das erlaubt. Ab Werk tut sie es nicht, weil
        sich damit auch ein Sperrbild lösen ließe. Deshalb gilt die Erlaubnis nur für diesen einen Tastendruck; danach ist die Belegung wieder die alte.
        Der X-Server löst jeden Griff, gleich wem er gehört: nie aufrufen, solange ein Sperrbild läuft."""
        anzeige, regeln = self.d.get_display_name(), self.d.intern_atom("_XKB_RULES_NAMES")
        vorher = subprocess.run(["xkbcomp", "-w0", anzeige, "-"], capture_output=True, timeout=5, check=True).stdout
        namen = self.wurzel.get_full_property(regeln, self.X.AnyPropertyType)
        gedrueckt = []
        try:
            subprocess.run(["setxkbmap", "-display", anzeige, "-option", "grab:break_actions"], capture_output=True, timeout=5, check=True)
            for name in ("Control_L", "Alt_L", "KP_Divide"):
                taste = self.d.keysym_to_keycode(self.XK.string_to_keysym(name))
                self.xtest.fake_input(self.d, self.X.KeyPress, taste)
                gedrueckt.insert(0, taste)
        finally:
            for taste in gedrueckt:
                self.xtest.fake_input(self.d, self.X.KeyRelease, taste)
            self.d.sync()
            self.belegung_zurueck(anzeige, vorher, bytes(namen.value) if namen else b"")
            if namen:
                self.wurzel.change_property(regeln, namen.property_type, namen.format, namen.value)
                self.d.sync()

    @staticmethod
    def belegung_zurueck(anzeige, vorher, namen):
        """Stellt die gemerkte Belegung wieder her und sieht nach, ob die Erlaubnis wirklich weg ist. Sonst richtet setxkbmap die Belegung aus ihren Regeln neu ein."""
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(["xkbcomp", "-w0", "-", anzeige], input=vorher, capture_output=True, timeout=5, check=True)
            jetzt = subprocess.run(["xkbcomp", "-w0", anzeige, "-"], capture_output=True, timeout=5, check=True).stdout
            if len(LOEST.findall(jetzt)) <= len(LOEST.findall(vorher)):
                return
        teile = [t.decode("utf-8", "replace") for t in namen.split(b"\0")] + [""] * 5
        befehl = ["setxkbmap", "-display", anzeige, *(w for n, t in zip(("-rules", "-model", "-layout", "-variant"), teile) if t for w in (n, t)), "-option", ""]
        for o in teile[4].split(","):
            if o and not o.startswith("grab:"):
                befehl += ["-option", o]
        try:
            subprocess.run(befehl, capture_output=True, timeout=5, check=True)
        except (OSError, subprocess.SubprocessError) as f:
            print("rastona: Die Tastaturbelegung ließ sich nicht zurücksetzen:", f, file=sys.stderr)


def bildschirm():
    try:
        return Bildschirm()
    except Exception as f:      # python-xlib meldet eine fehlende Anzeige je nach Fassung verschieden
        print("rastona: Sperre ohne Verbindung zum Bildschirm:", f, file=sys.stderr)
        return None


class Waechter:
    def __init__(self, bild="", aufruf=None, schirm=bildschirm, melde=schreibe, pause=.4):
        self.bild, self.aufruf, self.schirm, self.melde, self.pause = bild, aufruf or AUFRUF, schirm, melde, pause
        self.p, self.beendet, self.weggeraeumt, self.verloren = None, False, False, False

    def schluss(self, *_):
        self.beendet = True
        if self.p and self.p.poll() is None:
            self.p.terminate()

    def einmal(self, mit_bild):
        """Ein Versuch. Ergebnis: (Rückgabewert, stand das Bild?)"""
        lesen, schreiben = os.pipe()
        # i3lock schließt diesen Griff, sobald sein Bild steht und Tastatur und Maus ihm gehören.
        self.p = subprocess.Popen([*self.aufruf, *(["--image", self.bild] if mit_bild else [])], pass_fds=(schreiben,), env={**os.environ, "XSS_SLEEP_LOCK_FD": str(schreiben)})
        os.close(schreiben)
        if self.beendet:            # Das Signal kam, bevor es etwas zu beenden gab
            self.p.terminate()
        beginn, stand, schritt, self.verloren = time.monotonic(), False, 0, False
        while self.p.poll() is None:
            if stand:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    self.p.wait(NACHSEHEN)
                    break
                if not self.pruefe_griff():
                    break
                continue
            if select.select([lesen], [], [], .1)[0]:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    self.p.wait(.1)         # Der Griff ist auch zu, wenn i3lock gerade scheitert
                    break
                if not self.pruefe_griff():
                    break
                if self.p.poll() in (None, 0):
                    stand = True
                    self.melde("steht")
                continue
            if time.monotonic() - beginn > (schritt + 1) * self.pause and schritt < 2:
                schritt += 1
                self.mach_frei(schritt)
        os.close(lesen)
        return self.p.returncode or int(self.verloren), stand       # Hat der Wächter es selbst beendet, ist niemand angemeldet, was i3lock auch meldet

    def pruefe_griff(self):
        """Gehören dem Sperrbild Tastatur und Maus wirklich? Sonst sieht der Rechner nur gesperrt aus: Dann endet das Bild, und halte() stellt ein neues hin."""
        try:
            s = self.schirm()
            for _ in range(2):          # Nach dem richtigen Passwort ist beides kurz vor dem Ende von i3lock frei
                if s is None or not s.frei():
                    return True
                with contextlib.suppress(subprocess.TimeoutExpired):
                    self.p.wait(.3)
                    return True
        except Exception as f:          # Ohne Antwort des X-Servers bleibt das Bild, wo es ist
            print("rastona: Der Griff des Sperrbilds ließ sich nicht prüfen:", f, file=sys.stderr)
            return True
        print("rastona: Dem Sperrbild gehören Tastatur und Maus nicht, es kommt neu", file=sys.stderr)
        self.verloren = True
        self.p.terminate()
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.p.wait(1)
            return False
        self.p.kill()
        self.p.wait()
        return False

    def nimm_erlaubnis(self):
        with contextlib.suppress(Exception):        # etwa ohne xkbcomp: gesperrt wird trotzdem
            self.schirm().nimm_erlaubnis()

    def loese_fremde(self):
        """Nur zwischen zwei Versuchen, wenn kein Sperrbild läuft: Sonst träfe es dessen Griff, und der Bildschirm sähe nur noch gesperrt aus."""
        with contextlib.suppress(Exception):
            s = self.schirm()
            if s and s.belegt() and sperrbild_da(os.environ.get("DISPLAY", "")) is None:
                s.loese_griff()

    def mach_frei(self, schritt):
        s = self.schirm()
        with contextlib.suppress(Exception):
            if s and s.belegt():
                if schritt == 1:
                    s.schliesse_menue()
                else:
                    self.weggeraeumt = True
                    s.zeige_schreibtisch(True)

    def abgemeldet(self):
        """Antwortet der X-Server auf mehrere Versuche nicht? Ein einzelner kann auch scheitern, solange die Sitzung noch läuft."""
        for i in range(5):
            if i:
                time.sleep(self.pause)
            if self.schirm() is not None:
                return False
        return True

    def halte(self):
        fehlschlaege = 0
        self.melde("versucht")
        while True:
            if not shutil.which(self.aufruf[0]):
                self.melde("fehlt")
                return 127
            if not fehlschlaege:
                self.nimm_erlaubnis()
            code, stand = self.einmal(bool(self.bild) and os.path.isfile(self.bild) and fehlschlaege % 2 == 0)      # ein kaputtes Bild darf das Sperren nicht verhindern
            if code == 0 and stand or self.beendet:
                break
            if self.abgemeldet():
                break
            fehlschlaege = 0 if stand else fehlschlaege + 1
            print(f"rastona: i3lock endete mit {code}, {'das Sperrbild kommt wieder' if stand else 'neuer Versuch'}", file=sys.stderr)
            self.melde("offen" if fehlschlaege >= OFFEN_NACH else "versucht")
            time.sleep(self.pause)
            if self.weggeraeumt and fehlschlaege or fehlschlaege > 1:       # erst Menü schließen und Fenster wegräumen, dann das hier
                self.loese_fremde()
        if self.weggeraeumt:
            with contextlib.suppress(Exception):
                self.schirm().zeige_schreibtisch(False)
        self.melde("auf")
        return 0


def halte(bild):
    if waechter():
        return 0
    da = sperrbild_da(os.environ.get("DISPLAY", ""))
    w = Waechter(bild)
    if da is not None:          # von einer älteren Fassung oder von einem beendeten Wächter
        signal.signal(signal.SIGTERM, lambda *_: os.kill(da, signal.SIGTERM))
        schreibe("steht")
        while laeuft_noch(da, "i3lock"):
            time.sleep(.3)
        schreibe("auf")
        return 0
    signal.signal(signal.SIGTERM, w.schluss)
    return w.halte()


def startmedium(zeile=Path("/proc/cmdline")):
    """Läuft das System vom USB-Stick zum Ausprobieren? Dort hat niemand ein Passwort bekommen: Aus dem Sperrbild käme keiner mehr heraus."""
    try:
        teile = zeile.read_text("utf-8", "replace").split()
    except OSError:
        return False
    return any(t in ("boot=casper", "boot=live", "rd.live.image") or t.startswith("archisobasedir=") for t in teile)


# ------------------------------------------------------------------ für xss-lock
def ohne_sperre():
    """Dieselbe Regel wie Hilfen.ohne_sperre, hier ohne die Oberfläche"""
    if startmedium():
        return True
    from .einstellungen import ordner
    try:
        s = json.loads((ordner() / "einstellungen.json").read_text("utf-8"))["system"]
        return bool((s.get("hilfe.bildtastatur") or s.get("hilfe.eintaste")) and s.get("hilfe.ohnesperre"))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def warte(frist, fertig=("steht",)):
    ende = time.monotonic() + frist
    while time.monotonic() < ende:
        if lage() in fertig:
            return True
        time.sleep(.1)
    return False


def selbst():
    """Endet erst, wenn das Bild steht: So lange hält xss-lock das Einschlafen auf."""
    if ohne_sperre():
        return 0
    if lage() == "steht":
        return 0
    try:
        ja = subprocess.run(rastona.start("rastona", "tue", "sperren-selbst"), timeout=2, stdin=subprocess.DEVNULL, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ja = False
    if not (ja and warte(2, ("steht", "versucht", "offen"))):
        from . import design
        starte(design.ordner() / "sperrbild.png")
    return 0 if warte(EINSCHLAFEN) else 1


def main(a):
    if a[:1] == ["halte"]:
        return halte(a[1] if len(a) > 1 else "")
    return selbst()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
