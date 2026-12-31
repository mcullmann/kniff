#!/usr/bin/python3
"""Findet Wörter auf Fotos, Bildschirmfotos und Scans: ein Verzeichnis der Texte in Bildern, nur auf diesem Rechner.

Drei Teile:
  finde()  fragt das Verzeichnis ab; für die Suche im Startmenü und in „Dateien“.
  lies()   liest neue Bilder ein. Läuft als eigener Vorgang, abgeschottet und nur, wenn sonst niemand rechnen will.
  Wache    startet und beendet diesen Vorgang aus der Oberfläche heraus: nicht im Akkubetrieb und nicht im Spielmodus.

Das Verzeichnis liegt in ~/.cache/rastona/bildtext und ist nur für die eigene Person lesbar. Bilder verändert Rastona nicht.
Andere Laufwerke bleiben außen vor. Das gilt auch für aufgeschlossene Tresore: Was darin steht, darf nicht unverschlüsselt im Verzeichnis landen.
"""
import contextlib
import fcntl
import os
import re
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
import zlib
from pathlib import Path
from urllib.parse import quote

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PyQt6.QtCore import QObject, QProcess, QTimer  # noqa: E402

from rastona import design  # noqa: E402
from rastona.programme import einfach  # noqa: E402

FASSUNG = 1                 # Aufbau des Verzeichnisses; eine andere Zahl legt es neu an
BILDER = ("jpg", "jpeg", "jpe", "png", "webp", "bmp", "tif", "tiff", "heic", "heif", "avif")
PUNKTE = 4_500_000          # so groß bekommt die Erkennung ein Bild; mehr kostet Zeit und bringt nichts
SEITEN = 10                 # so viele Seiten einer PDF-Datei
LESESPRACHEN = "deu eng"     # Sprachen für tesseract, die erste vorhandene gilt
ZEICHEN = 20_000            # so viel Text je Datei
VERSUCHE = 2                # so oft darf das Lesen einer Datei abstürzen
UNLESBAR = 9
ORTE = ("PICTURES", "DOCUMENTS", "DOWNLOAD", "DESKTOP")


def ordner():
    return design.ordner() / "bildtext"


# ------------------------------------------------------------ Abfragen
def _nur_lesen():
    return sqlite3.connect(f"file:{quote(str(ordner() / 'texte.db'))}?mode=ro", uri=True, timeout=.5)


def ausschnitt(text, worte, laenge=80):
    """Die Textstelle, beginnend mit dem ersten gesuchten Wort."""
    teile = text.split()
    ab = next((i for i, t in enumerate(teile) if any(w in einfach(t) for wort in worte for w in wort.split())), 0)
    if len(teile) - ab < 3:     # am Ende des Textes sagt erst das Wort davor, worum es geht
        ab = max(0, len(teile) - 3)
    aus = " ".join(teile[ab:ab + 20])
    return aus if len(aus) <= laenge else aus[:laenge - 1].rstrip() + "…"


def finde(worte, unter="", grenze=500):
    """[(Pfad, Textstelle)], neueste zuerst. Jedes Wort steht im Bild oder im Dateinamen, mindestens eines im Bild."""
    worte = [w for w in (" ".join(einfach(w).split()) for w in worte) if w]
    einzeln = [w for wort in worte for w in wort.split()]
    if not worte or not (ordner() / "texte.db").exists():
        return []
    aus, vorn = [], unter.rstrip("/") + "/" if unter else ""
    try:
        d = _nur_lesen()
        try:
            for pfad, such, text in d.execute("SELECT pfad, such, text FROM bild WHERE substr(pfad, 1, ?) = ? AND (" + " OR ".join(["instr(such, ?)"] * len(einzeln)) + ") ORDER BY zeit DESC",
                                              (len(vorn), vorn, *einzeln)):
                name = einfach(os.path.basename(pfad))
                if not all(w in such or w in name for w in einzeln):
                    continue
                text = zlib.decompress(text).decode()
                if any(" " in w and w not in name and w not in einfach(text) for w in worte):     # „in Anführungszeichen“: genau so
                    continue
                if os.path.exists(pfad):
                    aus.append((pfad, ausschnitt(text, worte)))
                    if len(aus) >= grenze:
                        break
        finally:
            d.close()
    except (sqlite3.Error, zlib.error, OSError) as f:
        print("rastona: Text in Bildern:", f, file=sys.stderr)
    return aus


def stand():
    """Für die Einstellungen: {gelesen, warten, unlesbar, byte, fehlt} oder None, solange es kein Verzeichnis gibt."""
    try:
        d = _nur_lesen()
        try:
            gelesen, unlesbar = d.execute("SELECT count(such), count(*) - count(such) FROM bild").fetchone()
            merk = dict(d.execute("SELECT k, v FROM merk"))
        finally:
            d.close()
        return {"gelesen": gelesen, "unlesbar": unlesbar, "warten": int(merk.get("warten", 0)), "fehlt": merk.get("fehlt", ""), "byte": (ordner() / "texte.db").stat().st_size}
    except (sqlite3.Error, OSError):
        return None


# ------------------------------------------------------------ Einlesen
def oeffne():
    o = ordner()
    o.mkdir(parents=True, exist_ok=True, mode=0o700)
    p = o / "texte.db"
    for versuch in (0, 1):
        d = sqlite3.connect(p, timeout=20, isolation_level=None)
        try:
            os.chmod(p, 0o600)
            fassung = d.execute("PRAGMA user_version").fetchone()[0]
            if fassung == FASSUNG:
                d.execute("PRAGMA secure_delete = ON")      # gelöschte Texte sind wirklich weg
                d.execute("PRAGMA synchronous = OFF")       # schont die SSD; schlimmstenfalls entsteht das Verzeichnis neu
                d.execute("SELECT count(*) FROM bild, merk").fetchone()
                return d
            if fassung == 0 and not d.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
                d.execute("PRAGMA auto_vacuum = FULL")
                # such: die verschiedenen Wörter, vereinfacht; leer = kein Text; NULL = noch nicht oder nicht lesbar. text: das Original, gepackt.
                d.executescript(f"""CREATE TABLE bild (pfad TEXT PRIMARY KEY, umfang INTEGER, zeit INTEGER, versuche INTEGER, such TEXT, text BLOB);
                                    CREATE TABLE merk (k TEXT PRIMARY KEY, v TEXT);
                                    PRAGMA user_version = {FASSUNG};""")
                d.close()
                continue
        except sqlite3.DatabaseError as f:
            print("rastona: Das Verzeichnis der Bildtexte war beschädigt und entsteht neu:", f, file=sys.stderr)
        d.close()
        for datei in o.glob("texte.db*"):
            datei.unlink()
    d = sqlite3.connect(p, timeout=20, isolation_level=None)
    d.close()
    return oeffne()


def orte(wo):
    """Welche Ordner gelesen werden. wo: „ordner“ für die üblichen vier oder „heim“ für alles."""
    heim = str(Path.home())
    if wo == "heim":
        return [heim]
    from rastona.holen import ordner_namens
    aus = []
    for o in (ordner_namens(n) for n in ORTE):
        if o and os.path.realpath(o) != os.path.realpath(heim) and not any((o + "/").startswith(a + "/") for a in aus):
            aus = [a for a in aus if not (a + "/").startswith(o + "/")] + [o]
    return aus


def ausgelassen(text):
    """„Privat, Dokumente/Arzt“ -> Prüfung, ob ein Ordner auszulassen ist: nach Namen oder nach Pfad."""
    namen, pfade = set(), []
    for t in (t.strip().rstrip("/") for t in text.split(",")):
        if "/" in t:
            pfade.append(str(Path.home() / Path(t).expanduser()))
        elif t:
            namen.add(einfach(t))
    return lambda pfad: einfach(os.path.basename(pfad)) in namen or pfad in pfade


def sammle(wurzeln, aus=lambda _p: False):
    """{Pfad: (Größe, Zeit)} aller Bilder und PDF-Dateien. Verstecktes, Verweise und andere Laufwerke zählen nicht."""
    funde = {}
    for w in wurzeln:
        try:
            geraet = os.stat(w).st_dev
        except OSError:
            continue
        if aus(w):
            continue
        for wo, unter, dateien in os.walk(w):
            def hier(o, wo=wo, geraet=geraet):
                try:
                    p = os.path.join(wo, o)
                    return o[0] != "." and not aus(p) and os.lstat(p).st_dev == geraet
                except OSError:
                    return False
            unter[:] = [o for o in unter if hier(o)]
            for n in dateien:
                if n[0] != "." and n.rsplit(".", 1)[-1].lower() in (*BILDER, "pdf"):
                    p = os.path.join(wo, n)
                    try:
                        s = os.lstat(p)
                        p.encode()
                    except (OSError, UnicodeEncodeError):
                        continue
                    if s.st_size and os.path.isfile(p) and not os.path.islink(p):
                        funde[p] = (s.st_size, s.st_mtime_ns)
    return funde


def gleiche_ab(d, funde, wurzeln):
    """Streicht Verschwundenes, zieht Verschobenes um und gibt zurück, was noch zu lesen ist, Neues zuerst."""
    alt = {p: (u, z, v, fertig) for p, u, z, v, fertig in d.execute("SELECT pfad, umfang, zeit, versuche, such IS NOT NULL FROM bild")}
    fehlend = tuple(w.rstrip("/") + "/" for w in wurzeln if not os.path.isdir(w))      # gerade nicht eingehängt: nichts vergessen
    weg = {p for p in alt if p not in funde and not (fehlend and p.startswith(fehlend))}
    verschoben = {alt[p][:2]: p for p in weg if alt[p][3]}
    d.execute("BEGIN")
    offen = []
    for p, (umfang, zeit) in funde.items():
        a = alt.get(p)
        if a and a[:2] == (umfang, zeit):
            if not a[3] and a[2] < VERSUCHE:
                offen.append(p)
            continue
        von = verschoben.pop((umfang, zeit), None)
        if von:
            d.execute("DELETE FROM bild WHERE pfad = ?", (p,))
            d.execute("UPDATE bild SET pfad = ? WHERE pfad = ?", (p, von))
            weg.discard(von)
        else:
            d.execute("INSERT OR REPLACE INTO bild VALUES (?, ?, ?, 0, NULL, NULL)", (p, umfang, zeit))
            offen.append(p)
    d.executemany("DELETE FROM bild WHERE pfad = ?", [(p,) for p in weg])
    d.execute("COMMIT")
    return sorted(offen, key=lambda p: -funde[p][1])


def zahm():
    """Schranken für die Programme, die fremde Bilder lesen."""
    resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def los(befehl, eingabe=None, frist=120):
    r = subprocess.run(befehl, input=eingabe, stdin=subprocess.DEVNULL if eingabe is None else None, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=frist,
                       preexec_fn=zahm, env={**os.environ, "OMP_THREAD_LIMIT": "1", "LC_ALL": "C.UTF-8"})
    return r.returncode, r.stdout


def aus_tsv(tsv):
    """Nur, was die Erkennung sicher gelesen hat: Auf Fotos sieht sie sonst in jedem Grashalm Buchstaben."""
    aus, zeile = [], None
    for z in tsv.splitlines()[1:]:
        t = z.split("\t")
        if len(t) != 12 or t[0] != "5":
            continue
        wort, sicher = t[11].strip(), float(t[10])
        kern = sum(c.isalnum() for c in wort)
        if sicher < 55 or kern < 2 or kern == 2 and sicher < 85 or kern * 2 < len(wort):
            continue
        if zeile not in (None, t[1:5]):
            aus.append("\n")
        zeile = t[1:5]
        aus.append(wort)
    return re.sub(r" ?\n ?", "\n", " ".join(aus))


def erkenne(bild, programm, sprache):
    code, aus = los([programm, "-", "-", "--psm", "11", "-l", sprache, "-c", "tessedit_create_tsv=1"], bild)
    if code < 0:
        raise ValueError("Die Erkennung brach ab.")
    return aus_tsv(aus.decode("utf-8", "replace"))


def lade(pfad):
    """Das Bild in Graustufen und passender Größe als PGM. Leer, wenn es für Schrift zu klein ist."""
    from PyQt6.QtCore import QSize, Qt
    from PyQt6.QtGui import QImage, QImageReader, QPainter
    l = QImageReader(pfad)
    l.setDecideFormatFromContent(True)
    l.setAutoTransform(True)
    g = l.size()
    if g.isValid():
        if min(g.width(), g.height()) < 24 or max(g.width(), g.height()) < 100:
            return b""
        f = (PUNKTE / (g.width() * g.height())) ** .5
        if f < 1:
            l.setScaledSize(QSize(max(1, round(g.width() * f)), max(1, round(g.height() * f))))
    b = l.read()
    if b.isNull():
        raise ValueError(l.errorString())
    f = (PUNKTE / (b.width() * b.height())) ** .5
    if f < 1 or b.width() * b.height() < 700_000:       # kleine Schrift erkennt Tesseract vergrößert viel besser
        f = min(f, 2)
        b = b.scaled(max(1, round(b.width() * f)), max(1, round(b.height() * f)), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    if b.hasAlphaChannel():     # durchsichtig heißt weiß, sonst stünde schwarze Schrift auf Schwarz
        weiss = QImage(b.size(), QImage.Format.Format_RGB32)
        weiss.fill(0xffffffff)
        m = QPainter(weiss)
        m.drawImage(0, 0, b)
        m.end()
        b = weiss
    b = b.convertToFormat(QImage.Format.Format_Grayscale8)
    breit, hoch, zeile = b.width(), b.height(), b.bytesPerLine()
    roh = b.constBits().asstring(b.sizeInBytes())
    return b"P5 %d %d 255\n" % (breit, hoch) + (roh if zeile == breit else b"".join(roh[y * zeile:y * zeile + breit] for y in range(hoch)))


def lies_bild(pfad, programm, sprache):
    try:
        bild = lade(pfad)
    except ValueError:
        if not pfad.lower().endswith((".tif", ".tiff")):       # dafür braucht Qt ein eigenes Paket, Tesseract nicht
            raise
        bild = Path(pfad).read_bytes()
    return erkenne(bild, programm, sprache) if bild else ""


def lies_pdf(pfad, programm, sprache):
    """Hat die Datei eine Textebene, genügt sie. Sonst ist es ein Scan, und die Seiten werden wie Bilder gelesen."""
    code, aus = los(["pdftotext", "-q", "-l", str(SEITEN), pfad, "-"])
    text = aus.decode("utf-8", "replace")
    if code:
        raise ValueError("Diese PDF-Datei lässt sich nicht lesen.")       # etwa mit Passwort
    if sum(c.isalnum() for c in text) >= 20:
        return text
    seiten = []
    for n in range(1, SEITEN + 1):
        code, bild = los(["pdftoppm", "-q", "-gray", "-scale-to", "2500", "-f", str(n), "-l", str(n), pfad])
        if code or not bild:
            break
        seiten.append(erkenne(bild, programm, sprache))
    return "\n".join(seiten)


def ablegen(d, pfad, text):
    text = re.sub(r"(\w)[-\u00ad]\n(?=[a-zß-öø-ÿ])", r"\1", text[:ZEICHEN * 2])       # Ge-\ntrenntes
    text = " ".join(text.split())[:ZEICHEN]
    such = " ".join(dict.fromkeys(einfach(text).split()))
    d.execute("UPDATE bild SET such = ?, text = ?, versuche = 0 WHERE pfad = ?", (such, zlib.compress(text.encode("utf-8", "replace"), 9), pfad))


def lies(wo="ordner", ohne="", zuegig=False):
    """Bringt das Verzeichnis auf den Stand. Rückgabewert für die Oberfläche: 0 fertig, 3 Baustein fehlt."""
    os.umask(0o077)
    d = oeffne()
    with open(ordner() / "sperre", "w") as sperre:
        try:
            fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0        # liest schon, zum Beispiel in einer zweiten Sitzung

        def merke(k, v):
            d.execute("INSERT OR REPLACE INTO merk VALUES (?, ?)", (k, str(v)))
        programm = shutil.which("tesseract") or shutil.which("tesseract-ocr")      # so heißt es auf Void
        if not programm:
            merke("fehlt", "tesseract")
            return 3
        r = subprocess.run([programm, "--list-langs"], capture_output=True, text=True, timeout=30)
        sprachen = (r.stdout + r.stderr).split()
        # Eine Sprache genügt: Das deutsche Modell liest auch englische Wörter, zwei brauchen ein Drittel mehr Strom.
        sprache = next((s for s in LESESPRACHEN.split() if s in sprachen), "")
        if not sprache:
            merke("fehlt", "sprache")
            return 3
        merke("fehlt", "")
        pdf = shutil.which("pdftotext") and shutil.which("pdftoppm")
        wurzeln = orte(wo)
        funde = sammle(wurzeln, ausgelassen(ohne))
        if not pdf:
            funde = {p: v for p, v in funde.items() if not p.lower().endswith(".pdf")}
        offen = gleiche_ab(d, funde, wurzeln)
        merke("warten", len(offen))
        for n, p in enumerate(offen, 1):
            beginn = time.monotonic()
            # Erst zählen, dann lesen: Bringt eine Datei das Lesen zum Absturz, ist sie nach zwei Versuchen übersprungen.
            d.execute("UPDATE bild SET versuche = versuche + 1 WHERE pfad = ?", (p,))
            try:
                ablegen(d, p, (lies_pdf if p.lower().endswith(".pdf") else lies_bild)(p, programm, sprache))
            except (ValueError, OSError, subprocess.TimeoutExpired) as f:
                d.execute("UPDATE bild SET versuche = ? WHERE pfad = ?", (UNLESBAR, p))
                print(f"rastona: {p}: {f}", file=sys.stderr)
            merke("warten", len(offen) - n)
            if not zuegig:
                time.sleep(min(time.monotonic() - beginn, 20))      # höchstens ein halber Kern, damit der Lüfter still bleibt
    return 0


def aufruf(wo, ohne, zuegig):
    """Der Vorgang, der liest. Geht es, dann im Kasten: ohne Internet, ohne Verbindung zu Programmen, schreiben nur im Verzeichnis.

    Bilder aus dem Netz sind fremde Daten; ein Fehler in einem der Bildleser soll niemandem nützen."""
    befehl = [sys.executable, "-I", os.path.abspath(__file__), wo, ohne, "zuegig" if zuegig else "sparsam"]
    from rastona import ki
    if ki.kasten_geht():
        return [*befehl, "riegel"]      # ohne bubblewrap verriegelt er sich selbst; geht auch das nicht, liest er nicht
    o = str(ordner())
    kasten = [shutil.which("bwrap"), "--unshare-user", "--unshare-pid", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
              "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/run"]
    if os.path.isdir("/tmp/.X11-unix"):
        kasten += ["--tmpfs", "/tmp/.X11-unix"]
    return [*kasten, "--bind", o, o, "--chdir", "/", "--", *befehl]


# ------------------------------------------------------------ In der Oberfläche
class Wache(QObject):
    """Liest nach dem Anmelden und danach alle zwanzig Minuten, was neu ist."""

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.vorgang, self.gewollt = None, False
        self.uhr = QTimer(self, singleShot=True)
        self.uhr.timeout.connect(self.lies)
        self.war, self.durfte = self.wahl(), self.darf()
        self.r.werteGeaendert.connect(self.richte)
        kern.spiel.geaendert.connect(self.richte)
        self.uhr.start(180_000)         # erst soll nach dem Anmelden alles andere fertig sein

    def wahl(self):
        return tuple(self.r("bildtext." + k) for k in ("an", "wo", "ohne"))

    def darf(self):
        """gewollt: „Jetzt lesen“ gilt auch im Akkubetrieb, bis alles gelesen ist."""
        return self.r("bildtext.an") and not self.k.spiel.an and (self.gewollt or not self.r.akkubetrieb or self.r("bildtext.akku"))

    def richte(self):
        """Einstellung, Ladekabel oder Spielmodus haben sich geändert."""
        neu, self.war = self.wahl() != self.war, self.wahl()
        darf, vorher = self.darf(), self.durfte
        self.durfte = darf
        if self.vorgang and (neu or not darf):
            self.halte()
        if not self.r("bildtext.an"):
            self.uhr.stop()
            self.gewollt = False
            if neu:
                shutil.rmtree(ordner(), ignore_errors=True)
        elif neu:
            self.uhr.start(2000)
        elif darf and not vorher:
            self.uhr.start(60_000)

    def halte(self):
        p, self.vorgang = self.vorgang, None
        if p:
            p.kill()
            p.waitForFinished(1000)
            try:        # Diese Unterbrechung war kein Absturz und zählt nicht als Versuch.
                d = sqlite3.connect(ordner() / "texte.db", timeout=.5)
                with d:
                    d.execute("UPDATE bild SET versuche = 0 WHERE such IS NULL AND versuche < ?", (UNLESBAR,))
                d.close()
            except sqlite3.Error:
                pass

    def sofort(self):
        self.gewollt = True
        self.halte()
        self.lies()

    def lies(self):
        if self.vorgang or not self.darf():
            return
        ordner().mkdir(parents=True, exist_ok=True, mode=0o700)
        p = self.vorgang = QProcess(self)
        p.setStandardOutputFile(QProcess.nullDevice())
        p.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        p.finished.connect(lambda *_: self.fertig(p))
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and self.fertig(p))
        b = aufruf(self.r("bildtext.wo"), self.r("bildtext.ohne"), self.gewollt)
        p.start(b[0], b[1:])

    def fertig(self, p):
        if self.vorgang is p:
            self.vorgang, self.gewollt = None, False
            self.uhr.start(1_200_000)
        p.deleteLater()


def riegel():
    """Dieser Vorgang darf ab jetzt nur noch lesen, sein Verzeichnis beschreiben und die Leseprogramme des Systems starten."""
    from rastona import bildkasten
    ordner().mkdir(parents=True, exist_ok=True, mode=0o700)
    return bildkasten.verriegle(("/",), (str(ordner()), "/dev/null"), ("/usr", "/bin", "/lib", "/lib64"))


if __name__ == "__main__":
    if sys.argv[4:] == ["riegel"] and not riegel():
        with contextlib.suppress(sqlite3.Error, OSError), oeffne() as d:
            d.execute("INSERT OR REPLACE INTO merk VALUES ('fehlt', 'kasten')")
        print("rastona: Bilder werden nicht nach Text durchsucht, weil sich dieser Rechner nicht abschotten lässt (bubblewrap, Landlock).", file=sys.stderr)
        sys.exit(3)
    try:
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))      # rechnet nur, wenn sonst niemand will
    except (OSError, AttributeError):
        os.nice(19)
    sys.exit(lies(sys.argv[1], sys.argv[2], sys.argv[3] == "zuegig"))
