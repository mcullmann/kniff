"""Fernhilfe: Jemand, dem man vertraut, hilft über RustDesk am eigenen Rechner. Ein Klick erlaubt den Zugriff, ein Klick beendet ihn.

Geschaltet wird über zwei kleine Programme mit Verwaltungsrechten: „fernhilfe“ richtet ein und fragt nach dem Passwort,
„fernhilfe-schalter“ kann danach nur an und aus. Was gerade gilt, steht nicht in den Einstellungen, sondern wird an den laufenden
Vorgängen abgelesen. Aufbau und Abwägungen: docs/fernhilfe.md
"""
import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSignal, pyqtSlot

FASSUNG = "1.5.0"                       # dieselbe wie in paket/fernhilfe
ORT = Path("/var/lib/rastona-fernhilfe")
BEFRISTET = Path("/run/rastona-fernhilfe-an")
RUSTDESK = Path("/usr/share/rustdesk/rustdesk")
HELFER = [Path("/usr/share/rastona"), Path("/usr/share/rastona-widgets")]
STUNDEN = (1, 4, 12, 0)                 # 0: bis jemand ausschaltet
ZEICHEN = "abcdefghjkmnpqrstuvwxyz23456789"     # ohne l, 1, o und 0, die sich am Telefon schlecht vorlesen lassen
FEHLER = {2: "Das hat nicht geklappt.", 3: "Die Fernhilfe ist noch nicht eingerichtet.", 4: "RustDesk ließ sich nicht laden. Ist der Rechner im Internet?",
          5: "Für dieses Linux gibt es RustDesk nicht fertig.", 6: "RustDesk ließ sich nicht schalten. Starte den Rechner neu und versuch es noch einmal.",
          7: "RustDesk hat das Passwort nicht angenommen. Nimm ein anderes.", 126: "", 127: "Das ging nicht ohne Erlaubnis. Frag jemanden, der den Rechner verwaltet."}


def helfer(name):
    return next((str(o / name) for o in HELFER if (o / name).is_file()), "")


def zahlen(text):
    return [int(z) for z in re.findall(r"\d+", text)[:3]]


def lies(datei):
    try:
        return Path(datei).read_text("utf-8", "replace").strip()
    except OSError:
        return ""


def vorgaenge(proc="/proc"):
    """Die Aufrufe aller laufenden Vorgänge von RustDesk: „--server“, „--cm“ … oder leer für sein Fenster."""
    aus = []
    for p in Path(proc).iterdir():
        if p.name.isdigit() and lies(p / "comm") == "rustdesk":
            # Ohne Angaben ist es ein beendeter Vorgang, den nur noch niemand abgeholt hat.
            if a := [t for t in lies(p / "cmdline").split("\0") if t]:
                aus.append(a[1] if len(a) > 1 else "")
    return aus


def lage(da, bis, gesperrt):
    """(Stand, verbunden) aus den laufenden Vorgängen. bis: None aus, 0 ohne Frist, sonst Zeitpunkt.

    Ein offenes Fenster von RustDesk nimmt auch ohne Dienst Verbindungen an, wenn jemand ihn darin eingeschaltet hat. Auch das zählt als an.
    """
    if "--server" in da or da and bis is None and not gesperrt:
        return "an", "--cm" in da
    return ("startet" if bis is not None else "aus"), False


def sieh_nach(proc="/proc", ort=ORT, befristet=BEFRISTET, heim=None):
    bis = next((int(t) if (t := lies(f)).isdigit() else 0 for f in (befristet, ort / "an") if f.exists()), None)
    gesperrt = re.search(r"^stop-service\s*=\s*['\"]Y['\"]", lies((heim or Path.home()) / ".config/rustdesk/RustDesk2.toml"), re.M) is not None
    stand, verbunden = lage(vorgaenge(proc), bis, gesperrt)
    fassung = lies(ort / "fassung")
    return {"eingerichtet": (ort / "eingerichtet").exists() and RUSTDESK.exists(), "vorhanden": RUSTDESK.exists(), "stand": stand, "verbunden": verbunden,
            "frist": bool(bis), "um": time.strftime("%H:%M", time.localtime(bis)) if bis and bis > time.time() else "", "nummer": lies(ort / "nummer"), "alt": bool(fassung) and zahlen(fassung) < zahlen(FASSUNG)}


def geht():
    """Nur mit systemd und einer Passwortfrage lässt sich der Dienst von RustDesk schalten."""
    return bool(helfer("fernhilfe") and helfer("fernhilfe-schalter") and shutil.which("pkexec") and os.path.isdir("/run/systemd/system"))


def wortvorschlag():
    """Vier Gruppen zu drei Zeichen, gut 59 Bit."""
    return "-".join("".join(secrets.choice(ZEICHEN) for _ in range(3)) for _ in range(4))


class Fernhilfe:
    """Teil von Widgets."""
    fernhilfeGeaendert = pyqtSignal()
    _fernhilfe_da = pyqtSignal(object)

    def richte_fernhilfe_ein(self):
        self.fern = {"geht": geht(), **sieh_nach()}
        self.fern_tut, self.fern_fehler, self.fern_sieht = "", "", False
        self._fernhilfe_da.connect(self.fernhilfe_da)
        self.fernuhr = QTimer(self, interval=3000)
        self.fernuhr.timeout.connect(self.fernhilfe_blick)
        self.aufbauGeaendert.connect(self.stelle_fernhilfe)
        self.stelle_fernhilfe()

    def fernhilfen(self):
        return [w for w in self.alle() if w["art"] == "fernhilfe"]

    def stelle_fernhilfe(self):
        """Nachgesehen wird, solange es das Widget gibt: Eine neue Verbindung meldet sich auch dann, wenn es gerade verdeckt ist."""
        an = bool(self.fernhilfen())
        if an != self.fernuhr.isActive():
            self.fernuhr.start() if an else self.fernuhr.stop()
            if an:
                self.fernhilfe_blick()

    def fernhilfe_blick(self):
        if self.fern_sieht:
            return
        self.fern_sieht = True

        def arbeit():
            try:
                neu = {"geht": geht(), **sieh_nach()}
            except OSError:
                neu = None
            self._fernhilfe_da.emit(neu)
        threading.Thread(target=arbeit, daemon=True).start()

    def fernhilfe_da(self, neu):
        self.fern_sieht = False
        if not neu or neu == self.fern:
            return
        alt, self.fern = self.fern, neu
        if neu["verbunden"] and not alt["verbunden"] and any(w["o"]["melden"] for w in self.fernhilfen()):
            self.k.selbstmeldung("Fernhilfe", "Jemand verbindet sich gerade mit deinem Rechner.", "Zugriff beenden", lambda: self.fernhilfeSchalte(False, 0), ueberall=False)
        self.fernhilfeGeaendert.emit()

    @pyqtProperty(str, notify=fernhilfeGeaendert)
    def fernhilfe(self):
        return json.dumps({**self.fern, "tut": self.fern_tut, "fehler": self.fern_fehler})

    def fernhilfe_los(self, tut, befehl, eingabe=""):
        if self.fern_tut or not self.fern["geht"]:
            return
        self.fern_tut, self.fern_fehler = tut, ""
        self.fernhilfeGeaendert.emit()

        def da(code, _aus, fehler):
            self.fern_tut = ""
            self.fern_fehler = FEHLER.get(code, FEHLER[2]) if code else ""
            if code and fehler.strip():
                print("rastona: Fernhilfe:", fehler.strip().splitlines()[-1][:300])
            self.fernhilfeGeaendert.emit()
            self.fernhilfe_blick()
        self.k.befehle.los(["pkexec", *befehl], da, eingabe)

    @pyqtSlot(bool, int)
    def fernhilfeSchalte(self, an, stunden):
        self.fernhilfe_los("an" if an else "aus", [helfer("fernhilfe-schalter"), *(["an", str(stunden if stunden in STUNDEN else STUNDEN[1])] if an else ["aus"])])

    @pyqtSlot(str)
    def fernhilfeEinrichten(self, wort):
        """Das Passwort geht über die Eingabe an den Helfer. Rastona speichert es nirgends."""
        wort = wort.strip()
        if not wort and not self.fern["vorhanden"] or wort and (len(wort) < 8 or not wort.isprintable()):
            return
        self.fernhilfe_los("einrichten", [helfer("fernhilfe"), "einrichten"], wort + "\n")

    @pyqtSlot()
    def fernhilfeErneuern(self):
        self.fernhilfe_los("neu", [helfer("fernhilfe"), "neu"])

    @pyqtSlot(result=str)
    def fernhilfeWort(self):
        return wortvorschlag()
