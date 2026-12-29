"""Bildschirm aufnehmen, auf Wunsch mit Ton und Kamerabild. Als „Film“ in QML.

Die Arbeit macht ffmpeg. Es schreibt zuerst eine .mkv: Fällt mittendrin der Strom aus, fehlen nur die letzten Sekunden.
Am Ende wird daraus ohne neues Rechnen eine .mp4 (oder .webm, wenn das System kein H.264 schreiben kann).
"""
import re
import subprocess
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QPoint, QProcess, QRect, QRectF, Qt, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRasterWindow, QRegion

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

from . import programme  # noqa: E402

# Der Reihe nach probiert: Fedora und openSUSE liefern ffmpeg ohne libx264 aus, manchmal auch ohne nutzbares openh264.
CODIERER = ("libx264", "libopenh264", "libvpx")
GUETE = {"klein": (30, .05), "normal": (23, .1), "scharf": (17, .2)}      # crf für x264, sonst Bits je Bildpunkt
GERAETE = Path("/sys/class/video4linux")
STARTFRIST = 10_000


def zeit(sekunden):
    h, m, s = sekunden // 3600, sekunden // 60 % 60, sekunden % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def schnitt(r, s):
    """Der gemeinsame Teil zweier Rechtecke, mit geraden Maßen: Andere kann H.264 nicht."""
    x, y = max(r[0], s[0]), max(r[1], s[1])
    b, h = min(r[0] + r[2], s[0] + s[2]) - x, min(r[1] + r[3], s[1] + s[3]) - y
    return x, y, max(b, 0) // 2 * 2, max(h, 0) // 2 * 2


def tonquellen(liste):
    """Aus „pactl list short sources“: Gibt es einen Mitschnitt des Rechners und ein Mikrofon?"""
    namen = [z.split("\t")[1] for z in liste.splitlines() if z.count("\t") >= 1]
    return any(n.endswith(".monitor") for n in namen), any(not n.endswith(".monitor") for n in namen)


def kameras(ort=GERAETE):
    """Angeschlossene Kameras als [Gerät, Name]. Viele melden ein zweites Gerät nur für Begleitdaten; das hat nicht die Nummer 0."""
    aus = []
    for g in sorted(ort.glob("video*"), key=lambda p: int(re.sub(r"\D", "", p.name) or 0)):
        try:
            if (g / "index").read_text().strip() == "0":
                aus.append(["/dev/" + g.name, (g / "name").read_text("utf-8", "replace").strip()])
        except OSError:
            pass
    return aus


def endung(codierer):
    return "webm" if codierer == "libvpx" else "mp4"


def gebunden(befehl):
    """Der Befehl endet mit der Oberfläche, siehe mitgehen.py."""
    return [sys.executable, "-I", "-S", str(Path(__file__).with_name("mitgehen.py")), *befehl]


def aufnahmebefehl(ziel, bildschirm, r, codierer, bilder=30, guete="normal", zeiger=True, ton=False, mikrofon=False):
    """r: Bereich in echten Bildpunkten."""
    crf, dichte = GUETE[guete]
    b = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-progress", "pipe:1",
         "-thread_queue_size", "512", "-f", "x11grab", "-draw_mouse", "1" if zeiger else "0", "-framerate", str(bilder),
         "-video_size", f"{r[2]}x{r[3]}", "-i", f"{bildschirm}+{r[0]},{r[1]}"]
    toene = ["@DEFAULT_MONITOR@"] * ton + ["@DEFAULT_SOURCE@"] * mikrofon
    for t in toene:
        b += ["-thread_queue_size", "1024", "-f", "pulse", "-name", "Rastona", "-i", t]
    b += ["-map", "0:v", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", codierer]
    rate = str(max(round(r[2] * r[3] * bilder * dichte), 300_000))
    b += {"libx264": ["-preset", "veryfast", "-crf", str(crf)], "libopenh264": ["-b:v", rate],
          "libvpx": ["-b:v", rate, "-deadline", "realtime", "-cpu-used", "8"]}[codierer]
    b += ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-g", str(bilder * 4)]
    if len(toene) == 2:     # normalize=0 gibt es erst ab ffmpeg 4.4; ohne würde beides halb so laut
        b += ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:normalize=0[a]", "-map", "[a]"]
    elif toene:
        b += ["-map", "1:a"]
    if toene:
        b += ["-c:a", "libopus" if codierer == "libvpx" else "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]
    return b + ["-flush_packets", "1", "-cluster_time_limit", "2000", "-f", "matroska", str(ziel)]


def umpacken(von, nach):
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-i", str(von), "-map", "0", "-c", "copy",
            *(["-movflags", "+faststart"] if str(nach).endswith(".mp4") else []), str(nach)]


def kamerabefehl(quelle, breite, hoehe, spiegeln=True):
    """Schickt das Bild fertig zugeschnitten als rohe Bildpunkte. quelle: Gerät, sonst Datei oder Adresse (etwa ein Handy im WLAN)."""
    if quelle.startswith("/dev/"):
        ein = ["-f", "v4l2", "-video_size", "640x480", "-i", quelle]
    elif "://" in quelle:
        ein = ["-i", quelle]
    else:
        ein = ["-re", "-stream_loop", "-1", "-i", str(Path(quelle).expanduser())]
    f = f"fps=25,scale={breite}:{hoehe}:force_original_aspect_ratio=increase,crop={breite}:{hoehe}" + (",hflip" if spiegeln else "")
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *ein, "-map", "0:v:0", "-vf", f, "-pix_fmt", "bgra", "-f", "rawvideo", "pipe:1"]


class Kamerafenster(QRasterWindow):
    """Das Kamerabild liegt als kleines Fenster auf dem Bildschirm und kommt so mit aufs Video. Mit der Maus lässt es sich verschieben."""

    def __init__(self, rund, durchsichtig, farbe):
        super().__init__()
        self.rund, self.durchsichtig, self.farbe = rund, durchsichtig, QColor(farbe)
        self.setFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.BypassWindowManagerHint
                      | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setTitle("Rastona-Kamera")
        f = self.format()
        f.setAlphaBufferSize(8)
        self.setFormat(f)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.bild, self.griff = None, None

    def zeige(self, bild):
        self.bild = bild
        self.update()

    def umriss(self, rand=0.):
        p = QPainterPath()
        r = QRectF(0, 0, self.width(), self.height()).adjusted(rand, rand, -rand, -rand)
        if self.rund:
            p.addEllipse(r)
        else:
            p.addRoundedRect(r, 12, 12)
        return p

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.durchsichtig:       # ohne picom wären die Ecken schwarz
            self.setMask(QRegion(self.umriss().toFillPolygon().toPolygon()))

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(QRect(0, 0, self.width(), self.height()), QColor(0, 0, 0, 0))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipPath(self.umriss(1))
        p.fillRect(QRect(0, 0, self.width(), self.height()), QColor("#20262c"))
        if self.bild is not None:
            p.drawImage(QRect(0, 0, self.width(), self.height()), self.bild)
        p.setClipping(False)
        p.setPen(QPen(self.farbe, 3))
        p.drawPath(self.umriss(2))
        p.end()

    def mousePressEvent(self, e):
        self.griff = e.globalPosition().toPoint() - self.position()

    def mouseMoveEvent(self, e):
        if self.griff is not None:
            self.setPosition(e.globalPosition().toPoint() - self.griff)

    def mouseReleaseEvent(self, _e):
        self.griff = None


class Aufnehmer(QObject):
    standGeaendert = pyqtSignal()

    def __init__(self, k):
        super().__init__(k)
        self.k = k
        self.d = {"lage": "bereit", "zahl": 0, "zeit": "0:00", "rahmen": None, "ort": None, "ton": False, "mikrofon": False, "kamera": "", "schirme": 1}
        self.codierer = None        # steht nach der ersten Probe fest
        self.lauf = self.kameralauf = self.fenster = None
        self.r, self.datei, self.beginn, self.meldung = None, None, 0, 0
        self.uhr = QTimer(self, interval=1000)
        self.uhr.timeout.connect(self.sekunde)
        self.frist = QTimer(self, singleShot=True, interval=STARTFRIST)
        self.frist.timeout.connect(lambda: self.lauf and self.lauf.kill())

    @pyqtProperty("QVariant", notify=standGeaendert)
    def stand(self):
        return self.d

    def merke(self, **neu):
        self.d = {**self.d, **neu}
        self.standGeaendert.emit()

    @property
    def laeuft(self):
        return self.d["lage"] == "laeuft"

    # ------------------------------------------------------------ Bedienung
    def tue(self, aktion):
        """Dieselbe Taste öffnet die Auswahl und beendet eine laufende Aufnahme."""
        if self.d["lage"] != "bereit":
            self.stopp()
        elif aktion == "film":
            self.schau()
            self.k.zeige("film")
        else:
            self.schau(lambda: self.los(aktion.partition("-")[2]))

    @pyqtSlot()
    def schau(self, dann=None):
        """Sieht nach, was angeschlossen ist."""
        k = kameras()
        eigene = self.k.regelung("film.geraet").strip()
        self.merke(kamera=eigene or (k[0][1] if k else ""), schirme=len(self.k.x.schirme()))

        def da(_c, aus, _f):
            ton, mikrofon = tonquellen(aus)
            self.merke(ton=ton, mikrofon=mikrofon)
            if dann:
                dann()
        self.k.befehle.los(["pactl", "list", "short", "sources"], da)

    @pyqtSlot(str)
    def los(self, ziel):
        """ziel: "schirm", "schirm-2", "fenster" oder "bereich"."""
        if self.d["lage"] != "bereit":
            return
        x = self.k.x
        art, _, nr = ziel.partition("-")
        schirme = x.schirme()
        if art == "bereich":
            self.k.klappe_zu()
            QTimer.singleShot(250, lambda: self.k.fotografiere("film"))     # die Klappe soll nicht mit auf das Standbild
            return
        if art == "fenster":
            n = x.ziel()
            if not n:
                self.k.selbstmeldung("Bildschirm aufnehmen", "Es ist kein Fenster offen.")
                return
            r = x.rahmen(n)
            r = schnitt(r, schirme[x.schirm_von(r)])
        else:
            i = int(nr) - 1 if nr.isdigit() else 0
            if not nr:      # der Bildschirm, auf dem die Maus steht
                p = x.wurzel.query_pointer()
                i = x.schirm_von((p.root_x, p.root_y, 1, 1))
            r = schirme[min(max(i, 0), len(schirme) - 1)]
        self.k.klappe_zu()
        self.beginne(r)

    def beginne(self, r):
        """r: Bereich in echten Bildpunkten. Zählt herunter und nimmt dann auf."""
        if self.d["lage"] != "bereit":
            return
        schirme = self.k.x.schirme()
        s = self.k.x.schirm_von(r)
        self.r = schnitt(r, schirme[s])
        if min(self.r[2:]) < 32:
            self.k.selbstmeldung("Bildschirm aufnehmen", "Der Bereich ist zu klein. Zieh ihn etwas größer.")
            return
        if self.meldung:        # die Meldung zur vorigen Aufnahme soll nicht im Bild stehen
            self.k.meldungSchliessen(self.meldung)
            self.meldung = 0
        self.merke(lage="zaehlt", zahl=self.k.regelung("film.warten"), rahmen=None if self.r == schnitt(schirme[s], schirme[s]) or not self.k.durchsichtig else self.k.rechteck(self.r),
                   ort=self.k.rechteck(self.r))
        if self.k.regelung("film.kamera"):
            self.kamera_an(schnitt(self.r, self.k.x.frei(s)))
        self.suche_codierer(self.zaehle)

    def suche_codierer(self, dann, rest=CODIERER):
        """Was ffmpeg nennt, muss nicht gehen. Deshalb wird jeder Weg kurz ausprobiert."""
        if self.codierer or not rest:
            dann()
            return

        def da(code, _a, fehl):
            if code == 0:
                self.codierer = rest[0]
            else:
                print(f"rastona: {rest[0]} geht hier nicht:", fehl.strip()[-300:])
            self.suche_codierer(dann, () if code == 127 else rest[1:])
        self.k.befehle.los(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i", "color=black:s=320x240:d=0.2",
                            "-pix_fmt", "yuv420p", "-c:v", rest[0], "-f", "null", "-"], da)

    def zaehle(self):
        if self.d["lage"] != "zaehlt":
            return
        if not self.codierer:
            self.aufraeumen()
            self.k.selbstmeldung("Bildschirm aufnehmen", "Dafür fehlt noch das Programm ffmpeg. „rastona pruefen“ im Terminal nennt den Befehl, der es holt.")
        elif self.d["zahl"] > 0:
            self.uhr.start()
        else:
            QTimer.singleShot(400, self.starte)     # bis die Klappe wirklich weg ist

    def sekunde(self):
        if self.d["lage"] == "zaehlt":
            self.merke(zahl=max(self.d["zahl"] - 1, 0))
            if not self.d["zahl"]:
                self.uhr.stop()
                QTimer.singleShot(150, self.starte)     # die Eins soll nicht mit aufs Video
        elif self.laeuft:
            self.merke(zeit=zeit(int(time.monotonic() - self.beginn)))
            if self.fenster:
                self.fenster.raise_()

    # ------------------------------------------------------------ Aufnahme
    def starte(self):
        if self.d["lage"] != "zaehlt" or self.lauf:
            return
        r = self.k.regelung
        ort = Path.home() / Path(r("film.ordner").strip() or Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or Path.home()) / "Bildschirmaufnahmen").expanduser()
        name = time.strftime(r("film.name")).replace("/", "-").strip(" .") or time.strftime("Aufnahme %Y-%m-%d %H-%M-%S")
        try:
            ort.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.aufraeumen()
            self.k.selbstmeldung("Bildschirm aufnehmen", f"In {ort} lässt sich nichts speichern.")
            return
        self.datei, i = ort / f"{name}.mkv", 2
        while any((ort / f"{self.datei.stem}.{e}").exists() for e in ("mkv", "mp4", "webm")):
            self.datei, i = ort / f"{name} {i}.mkv", i + 1
        befehl = gebunden(aufnahmebefehl(self.datei, self.k.x.d.get_display_name(), self.r, self.codierer, r("film.bilder"), r("film.guete"), r("film.zeiger"),
                                r("film.ton") and self.d["ton"], r("film.mikrofon") and self.d["mikrofon"]))
        p = self.lauf = QProcess(self)
        p.readyReadStandardOutput.connect(lambda: self.fortschritt(bytes(p.readAllStandardOutput())))
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and self.fertig(p))
        p.finished.connect(lambda *_: self.fertig(p))
        p.start(befehl[0], befehl[1:])
        p.closeWriteChannel()
        self.frist.start()

    def fortschritt(self, text):
        """Die erste Meldung kommt eine halbe Sekunde nach dem ersten Bild. Wie viele Bilder schon fertig gerechnet sind, sagt darüber nichts."""
        if self.d["lage"] == "zaehlt" and b"progress=" in text:
            self.frist.stop()
            self.beginn = time.monotonic() - .5
            self.merke(lage="laeuft", zeit="0:00")
            self.uhr.start()
            self.k.regelung.hemmer[-2] = "Bildschirmaufnahme"       # nicht mitten im Film sperren
            self.k.regelung.energie()

    @pyqtSlot()
    def stopp(self):
        if self.d["lage"] == "schreibt":
            return
        if self.lauf:
            self.uhr.stop()
            self.merke(lage="schreibt")
            self.lauf.terminate()       # ffmpeg schreibt die Datei dann ordentlich zu Ende
        else:
            self.aufraeumen()

    def fertig(self, p):
        if p is not self.lauf:
            return
        von_selbst = self.d["lage"] != "schreibt"
        fehl = bytes(p.readAllStandardError()).decode("utf-8", "replace").strip()
        self.lauf = None
        p.deleteLater()
        self.frist.stop()
        if fehl:
            print("rastona: Aufnahme:", fehl[-600:])
        roh = self.datei
        if not roh.exists() or not roh.stat().st_size:
            self.nichts_da(von_selbst)
            return
        self.uhr.stop()
        self.merke(lage="schreibt")
        ziel = roh.with_suffix("." + endung(self.codierer))

        def da(code, _a, fehler):
            if code and roh.stat().st_size < 4096:      # nur der Kopf, noch kein Bild
                ziel.unlink(missing_ok=True)
                self.nichts_da(von_selbst)
                return
            gut = ziel if code == 0 else roh
            if code == 0:
                roh.unlink(missing_ok=True)
            else:
                print("rastona: Aufnahme:", fehler.strip()[-600:])
                ziel.unlink(missing_ok=True)
            self.aufraeumen()
            self.k.selbstmeldung("Die Aufnahme brach ab" if von_selbst else "Aufnahme fertig",
                                 f"{'Was da ist, liegt' if von_selbst else 'Sie liegt'} im Ordner „{gut.parent.name}“.", "Ansehen", lambda: programme.oeffne(gut))
            self.meldung = self.k.meldungen_.nummer
        self.k.befehle.los(umpacken(roh, ziel), da)

    def nichts_da(self, von_selbst):
        self.datei.unlink(missing_ok=True)
        self.aufraeumen()
        self.k.selbstmeldung("Bildschirm aufnehmen", "Das hat nicht geklappt. Der Grund steht im Protokoll." if von_selbst else "Das war zu kurz.")

    def aufraeumen(self):
        self.uhr.stop()
        self.frist.stop()
        self.kamera_aus()
        if self.k.regelung.hemmer.pop(-2, None):
            self.k.regelung.energie()
        self.merke(lage="bereit", rahmen=None, ort=None, zahl=0, zeit="0:00")

    def schluss(self):
        """Beim Abmelden und beim Neuladen: erst die Datei zu Ende schreiben."""
        self.kamera_aus()
        p, self.lauf = self.lauf, None
        if not p:
            return
        p.terminate()
        p.waitForFinished(5000)
        try:
            ziel = self.datei.with_suffix("." + endung(self.codierer))
            if subprocess.run(umpacken(self.datei, ziel), timeout=20, check=False).returncode == 0:
                self.datei.unlink()
            else:
                ziel.unlink(missing_ok=True)
        except (OSError, subprocess.SubprocessError) as f:
            print("rastona: Aufnahme:", f)

    # ------------------------------------------------------------ Kamera
    def kamera_an(self, platz):
        r = self.k.regelung
        da = kameras()
        quelle = r("film.geraet").strip() or (da[0][0] if da else "")
        if not quelle:
            return
        n = self.k.app.primaryScreen().devicePixelRatio()
        rund = r("film.form") == "rund"
        h = max(round(min(platz[2], platz[3]) * r("film.groesse") / 100), 80) // 2 * 2
        b = h if rund else h * 4 // 3 // 2 * 2
        rand = round(20 * n)
        w = self.fenster = Kamerafenster(rund, self.k.durchsichtig, self.k.skin_["leiste"]["akzent"])
        w.resize(round(b / n), round(h / n))
        x = platz[0] + (rand if r("film.ecke").endswith("links") else platz[2] - b - rand)
        y = platz[1] + (rand if r("film.ecke").startswith("oben") else platz[3] - h - rand)
        schirm = next((s for s in self.k.app.screens() if s.geometry().contains(QPoint(platz[0], platz[1]))), self.k.app.primaryScreen())
        g = schirm.geometry()       # Qt gibt die Ecke in echten, alles darin in vergrößerten Punkten an
        w.setScreen(schirm)
        w.setPosition(g.x() + round((x - g.x()) / n), g.y() + round((y - g.y()) / n))
        w.show()
        p = self.kameralauf = QProcess(self)
        laenge, puffer = b * h * 4, bytearray()

        def lies():
            if p is not self.kameralauf:
                return
            puffer.extend(bytes(p.readAllStandardOutput()))
            ganze = len(puffer) // laenge
            if ganze:     # nur das neueste Bild zählt
                w.zeige(QImage(bytes(puffer[(ganze - 1) * laenge:ganze * laenge]), b, h, b * 4, QImage.Format.Format_RGB32).copy())
            del puffer[:ganze * laenge]

        def ende(*_):
            if p is self.kameralauf:
                print("rastona: Kamera:", bytes(p.readAllStandardError()).decode("utf-8", "replace").strip()[-400:])
                self.kamera_aus()
                self.k.selbstmeldung("Kein Kamerabild", "Vielleicht benutzt gerade ein anderes Programm die Kamera. Der Bildschirm wird trotzdem aufgenommen.")
        p.readyReadStandardOutput.connect(lies)
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and ende())
        p.finished.connect(ende)
        p.finished.connect(p.deleteLater)
        befehl = gebunden(kamerabefehl(quelle, b, h, r("film.spiegeln")))
        p.start(befehl[0], befehl[1:])
        p.closeWriteChannel()

    def kamera_aus(self):
        p, w, self.kameralauf, self.fenster = self.kameralauf, self.fenster, None, None
        if p:
            p.terminate()
        if w:
            w.close()
            w.deleteLater()
