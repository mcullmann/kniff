"""Starter (.desktop-Dateien), die jemand auf den Schreibtisch oder in einen Ordner gelegt hat: Erst fragt Rastona, dann laufen sie.

Dass eine Datei „ausführbar“ ist, zeigt keine Zustimmung: Archive und viele Datenträger bringen das mit. Rastona merkt sich deshalb selbst,
was die Person erlaubt hat, und erkennt es am Inhalt. Ändert sich die Datei, fragt es wieder. Ohne Frage laufen nur Starter, die auch im
Startmenü eingerichtet sind, und Verknüpfungen zu bekannten Servern. Gleicht nur der Befehl einem Eintrag im Startmenü, etwa weil ein Update
den Eintrag geändert hat, läuft dieser Eintrag; aus der Datei gelten dann weder Name noch Bild noch Befehl.
"""
import hashlib
import json
import os
import shlex
import shutil
import signal
import stat
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import einstellungen, programme, server, zuruf  # noqa: E402
from .sichtbar import sichtbar  # noqa: E402

GRENZE = 1_000_000      # größere Dateien sind keine Starter
GRUPPE = "Desktop Entry"
SERVERSTART = "/usr/bin/rastona terminal --server %k"       # so schreibt sie server.schreibe_datei()
NEUTRAL = "application-x-executable"
# Startet in Rastona nicht mit: Die Begrüßung von Linux Mint läge über „Erste Schritte“ und erklärt Cinnamon; im Startmenü steht sie weiter.
RUHT = ("mintwelcome.desktop",)
# Starten nur etwas anderes; ihr Name sagt nicht, welches Programm gemeint ist.
HUELLEN = {"env", "sh", "bash", "dash", "zsh", "python", "python3", "perl", "flatpak", "snap", "wine", "pkexec", "sudo", "xdg-open", "gio", "gtk-launch"}


def aufruf(befehl):
    """Eine Startzeile als Liste, ohne vorangestellte Umgebungswerte und ohne Platzhalter wie %U"""
    try:
        w = shlex.split(befehl or "")
    except ValueError:
        return []
    return [x.replace("%%", "%") for x in w if not (len(x) == 2 and x[0] == "%" and x[1] != "%")]


def programm(w):
    """Woran man das Programm einer Startzeile erkennt: der volle Weg oder, bei einem Flatpak, dessen Kennung. Leer, wenn es offen bleibt."""
    if w and os.path.basename(w[0]) == "env":       # Snaps: env BAMF_DESKTOP_FILE_HINT=… /snap/bin/firefox
        w = w[1:]
        while w and "=" in w[0] and w[0][0] not in "-/":
            w = w[1:]
    if not w:
        return ""
    if os.path.basename(w[0]) == "flatpak" and w[1:2] == ["run"]:
        return next(("flatpak:" + x for x in w[2:] if not x.startswith(("-", "@@"))), "")
    return "" if os.path.basename(w[0]) in HUELLEN else shutil.which(w[0]) or ""


def menue():
    """Alle Einträge des Startmenüs, auch die dort nicht gezeigten"""
    return programme.brauchbar(Gio.AppInfo.get_all())


def datei():
    return einstellungen.ordner() / "starter.json"


def gemerkte():
    try:
        d = json.loads(datei().read_text("utf-8")).get("vertraut")
    except (OSError, ValueError, AttributeError, RecursionError):
        d = None
    return {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}


class Starter:
    """Der Inhalt einer Datei zu genau einem Zeitpunkt. Gestartet wird dieser Inhalt, auch wenn die Datei inzwischen eine andere ist."""

    def __init__(self, pfad):
        self.pfad = os.path.abspath(pfad)
        self.info, self.roh, self.mit_ort, self.passend = None, "", False, None
        try:
            # Ohne O_NONBLOCK wartete das Öffnen einer Pipe, bis jemand hineinschreibt.
            with open(self.pfad, "rb", opener=lambda p, art: os.open(p, art | os.O_NONBLOCK)) as f:
                art = os.fstat(f.fileno()).st_mode
                if not stat.S_ISREG(art):
                    raise OSError("keine gewöhnliche Datei")
                self.inhalt = f.read(GRENZE + 1)
                self.darf = bool(art & 0o111) and os.access(self.pfad, os.X_OK)
        except (OSError, ValueError):
            self.inhalt, self.darf = b"", False
            return
        if len(self.inhalt) > GRENZE:
            return
        k = GLib.KeyFile()
        try:
            k.load_from_bytes(GLib.Bytes.new(self.inhalt), GLib.KeyFileFlags.KEEP_TRANSLATIONS)
            befehl = k.get_string(GRUPPE, "Exec")
            self.mit_ort = "%k" in befehl
            # Wie Gio selbst: %k ist der Weg zur Datei. Ohne Datei bliebe er leer.
            k.set_string(GRUPPE, "Exec", befehl.replace("%k", shlex.quote(self.pfad).replace("%", "%%")))
            self.info = Gio.DesktopAppInfo.new_from_keyfile(k)
        except (GLib.Error, TypeError, UnicodeError):      # auch ein Name in alter Zeichenkodierung: Den nimmt eine Startzeile nicht auf
            return
        self.roh = befehl

    def kennung(self):
        """Erkannt am Inhalt, damit Umbenennen und Verschieben nichts kosten. Greift der Befehl auf Nachbardateien zu, zählt der Ordner mit."""
        return hashlib.sha256(self.inhalt).hexdigest() + (":" + os.path.dirname(self.pfad) if self.mit_ort else "")

    def ist_server(self):
        """Eine Verknüpfung, wie Rastona sie anlegt, zu einem Server, den die Person schon hat. Nach Befehlen darin fragt das Terminal selbst."""
        if self.roh != SERVERSTART:
            return False
        s = server.fremde_datei(self.pfad)
        return s is not None and server.adresse(s) in {v["adresse"] for v in (server.lies()["vertraut"] or {}).values()} | {server.adresse(z) for z in server.liste(True)}

    def ist_eingerichtet(self):
        """Steht derselbe Starter auch im Startmenü? Dort kommt nur hinein, was eingerichtet wurde."""
        for o in (GLib.get_user_data_dir(), *GLib.get_system_data_dirs()):
            for wo, _ordner, dateien in os.walk(os.path.join(o, "applications")):       # übergeht Ordner, die sich nicht lesen lassen
                if os.path.basename(self.pfad) in dateien:
                    p = Path(wo, os.path.basename(self.pfad))
                    # Sucht der Starter Dateien neben sich, gilt die Kopie an einem anderen Ort als fremd.
                    if p.is_file() and not self.mit_ort:
                        try:
                            if p.read_bytes() == self.inhalt:
                                return True
                        except OSError:
                            pass
        return False

    def vertraut(self):
        """Gilt die Datei selbst, mit Name, Bild und Befehl darin?"""
        return self.info is not None and (self.kennung() in gemerkte() or self.ist_eingerichtet() or self.ist_server())

    def eintrag(self):
        """(Eintrag im Startmenü, gleicher Befehl?): welches eingerichtete Programm diese Datei startet, sonst (None, False)"""
        if self.passend is None:
            self.passend = None, False
            w = [] if self.info is None or self.mit_ort else aufruf(self.roh)
            p, beste = programm(w), -1
            for i in menue() if w else ():
                v = aufruf(i.get_commandline())
                if v == w:
                    self.passend = i, True
                    break
                # Sonst wenigstens dasselbe Programm; von mehreren Einträgen (LibreOffice) der mit den meisten gleichen Angaben.
                if p and programm(v) == p and (gleich := len(set(v) & set(w))) > beste:
                    self.passend, beste = (i, False), gleich
        return self.passend

    def bekannt(self):
        return self.vertraut() or self.eintrag()[1]

    def name(self):
        return self.info.get_display_name() if self.info else ""

    def bild(self):
        return symbol(self.info, "text-x-generic")

    def befehl(self):
        return sichtbar(self.info.get_commandline() or "")

    def merke(self):
        with einstellungen.allein(datei().parent):
            einstellungen.sichere(datei(), {"vertraut": {**gemerkte(), self.kennung(): sichtbar(os.path.basename(self.pfad))}})

    def starte(self):
        os.chdir(Path.home())
        if self.roh == SERVERSTART:
            subprocess.Popen([*zuruf.rastona(), "terminal", "--server", self.pfad], stdin=subprocess.DEVNULL, start_new_session=True)
        elif self.vertraut():
            self.info.launch([], None)
        else:       # nur der Befehl ist bekannt: Es läuft der Eintrag aus dem Startmenü
            self.eintrag()[0].launch([], None)


def symbol(info, sonst):
    b = info.get_icon() if info else None
    return b.to_string() if b else sonst


def ansicht(pfad):
    """(Name, Symbol) für den Schreibtisch. Was noch niemand erlaubt hat, steht dort mit seinem Dateinamen und dem Symbol, das
    sein Programm im Startmenü hat, sonst mit einem für Programme: Name und Bild aus der Datei könnten ein Dokument vortäuschen."""
    name = os.path.basename(pfad)
    try:
        s = Starter(pfad)
        if s.info is None:
            return name, "text-x-generic"
        if s.vertraut():
            return s.name(), s.bild()
        i, gleich = s.eintrag()
        return i.get_display_name() if gleich else name, symbol(i, NEUTRAL)
    except Exception as f:      # noqa: BLE001  Auf dem Schreibtisch kann alles liegen; keine Datei darf ihn verhindern.
        print("rastona: Starter", ascii(name), "ist nicht lesbar:", repr(f), file=sys.stderr)
        return name, "text-x-generic"


def oeffne(pfad):
    """Startet Bekanntes sofort und fragt sonst in einem eigenen Fenster. Nein, wenn die Datei kein Starter oder nicht ausführbar ist."""
    s = Starter(pfad)
    if s.info is None or not s.darf:
        return False
    if s.bekannt():
        s.starte()
    else:
        subprocess.Popen([*zuruf.rastona(), "starter", s.pfad], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)
    return True


# ------------------------------------------------------------ Das Fenster mit der Frage
def helfer_klasse():
    from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

    from . import dateiverwalter, design, skins

    class Helfer(QObject):
        geaendert = pyqtSignal()
        schluss = pyqtSignal()

        def __init__(self, pfad):
            super().__init__()
            self.s = Starter(pfad)
            self.fehler_ = ""
            e = einstellungen.Einstellungen()
            alle = skins.alle_skins()
            grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
            try:
                s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
            except (ValueError, TypeError, KeyError):
                s = skins.fertig(grund, {}, skins.stark(e))
            f = dateiverwalter.farben(s)
            self.schrift = design.schriftart()
            self.farben_ = {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": s["werte"]["tempo"], "schrift": self.schrift, "ordner": f["akzent"]}

        farben = pyqtProperty("QVariant", lambda s: s.farben_, constant=True)
        datei = pyqtProperty(str, lambda s: sichtbar(os.path.basename(s.s.pfad)), constant=True)
        ordner = pyqtProperty(str, lambda s: sichtbar(os.path.dirname(s.s.pfad)), constant=True)
        name = pyqtProperty(str, lambda s: sichtbar(s.s.name()), constant=True)
        befehl = pyqtProperty(str, lambda s: s.s.befehl(), constant=True)
        fehler = pyqtProperty(str, lambda s: s.fehler_, notify=geaendert)

        @pyqtSlot()
        def starte(self):
            """Merkt sich den gezeigten Inhalt und startet genau ihn."""
            try:
                self.s.merke()
                self.s.starte()
            except (OSError, GLib.Error) as f:
                self.fehler_ = f.message if isinstance(f, GLib.Error) else f.strerror or str(f)
                self.geaendert.emit()
                return
            self.schluss.emit()
    return Helfer


def main(a):
    if len(a) != 1 or Starter(a[0]).info is None:
        print("Aufruf: rastona starter DATEI.desktop", file=sys.stderr)
        return 2
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder, design
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-starter"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):     # sonst erbte sie das gestartete Programm
        os.environ.pop(v, None)
    app.setApplicationName("rastona-starter")
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    h = helfer_klasse()(a[0])
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    h.schluss.connect(app.quit)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/starter/Starter.qml")))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    del maschine
    return code
