"""Kopieren, Verschieben, Löschen und Zurückholen von Dateien. Läuft im Hintergrund und kommt ohne Oberfläche aus.

Grundsatz: Eine Quelle verschwindet erst, wenn ihr Ziel vollständig geschrieben ist, und nichts wird ohne Antwort ersetzt.
Jeder Auftrag merkt sich, wie er sich rückgängig machen lässt.
"""
import errno
import os
import re
import socket
import threading
import time
from urllib.parse import unquote_to_bytes

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .grundlage import teile  # noqa: E402

FOLGE = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS
KOPIE = Gio.FileCopyFlags.NOFOLLOW_SYMLINKS | Gio.FileCopyFlags.ALL_METADATA
IOF = Gio.IOErrorEnum


class Abbruch(Exception):
    pass


def ist(e, *arten):
    return any(e.matches(Gio.io_error_quark(), a) for a in arten)


def art(f):
    return f.query_file_type(FOLGE, None)


def da(f):
    """Auch ein Verweis ins Leere belegt seinen Namen."""
    return art(f) != Gio.FileType.UNKNOWN


def kinder(f, halt=None):
    aus = []
    e = f.enumerate_children("standard::name,standard::type,standard::size", FOLGE, halt)
    while i := e.next_file(halt):
        aus.append((f.get_child(i.get_name()), i))
    e.close(None)
    return aus


def erreicht(ziel, port, frist=4):
    """"" wenn dort jemand annimmt, sonst „name“, „zu“ (abgelehnt) oder „still“ (keine Antwort)"""
    try:
        socket.create_connection((ziel, port), frist).close()
        return ""
    except socket.gaierror:
        return "name"
    except ConnectionRefusedError:
        return "zu"
    except (OSError, UnicodeError):
        return "still"


def klartext(e):
    """Was schiefging, in einem Satz, den auch ein Kind versteht; sonst die Meldung des Systems."""
    saetze = {IOF.PERMISSION_DENIED: "Das gehört jemand anderem oder ist geschützt. Du darfst es nicht ändern.",
              IOF.READ_ONLY: "Hier kann man nur lesen, nichts ändern.",
              IOF.NO_SPACE: "Hier ist kein Platz mehr. Lösche erst etwas anderes.",
              IOF.NOT_FOUND: "Das gibt es nicht mehr. Vielleicht wurde es schon verschoben oder gelöscht.",
              IOF.BUSY: "Ein anderes Programm benutzt das gerade. Schließe es und versuch es noch einmal.",
              IOF.FILENAME_TOO_LONG: "Der Name ist zu lang.",
              IOF.INVALID_FILENAME: "Dieser Name geht hier nicht.",
              IOF.TIMED_OUT: "Der andere Computer antwortet nicht.",
              IOF.HOST_NOT_FOUND: "Den anderen Computer gibt es im Netz gerade nicht.",
              IOF.HOST_UNREACHABLE: "Der andere Computer ist gerade nicht erreichbar.",
              IOF.CONNECTION_REFUSED: "Der andere Computer lässt keine Verbindung zu."}
    for k, satz in saetze.items():
        if ist(e, k):
            return satz
    # Der Papierkorb meldet fehlende Rechte nur als allgemeinen Fehler, der Grund steht allein im Text.
    grund = {os.strerror(n): k for n, k in ((errno.EACCES, IOF.PERMISSION_DENIED), (errno.EPERM, IOF.PERMISSION_DENIED), (errno.EROFS, IOF.READ_ONLY), (errno.ENOSPC, IOF.NO_SPACE))}
    return next((saetze[k] for text, k in grund.items() if text in e.message), e.message)


def freier_name(ordner, name, ist_ordner=False, wort=""):
    """Der erste unbenutzte Name: „Bild (2).png“; mit wort: „Bild (Kopie).png“, „Bild (Kopie 2).png“."""
    if not da(ordner.get_child(name)):
        return name
    stamm, endung = teile(name, ist_ordner)
    m = re.fullmatch(r"(.+) \((?:Kopie ?)?(\d*)\)", stamm)
    if m and (wort or m[2]):
        stamm = m[1]
    n = 1 if wort else 2
    while True:
        zusatz = f"{wort} {n}".strip() if n > 1 else wort
        neu = f"{stamm} ({zusatz}){endung}"
        if not da(ordner.get_child(neu)):
            return neu
        n += 1


def name_erlaubt(name):
    """Leerer Text, wenn der Name geht; sonst der Grund."""
    if not name.strip():
        return "Der Name darf nicht leer sein."
    if name in (".", "..") or "/" in name:
        return "Ein Schrägstrich geht im Namen nicht." if "/" in name else "Dieser Name geht nicht."
    if len(name.encode()) > 255:
        return "Der Name ist zu lang."
    return ""


class Auftrag(threading.Thread):
    """Ein Vorgang. melde(self) kommt bei Fortschritt, frage(self, daten) bei Rückfragen, fertig(self) am Ende.

    Alle drei laufen im Hintergrundfaden; die Oberfläche reicht sie an ihren eigenen Faden weiter.
    Eine Rückfrage beantwortet sie mit antworte(was, fuer_alle).
    """
    nummer = 0

    def __init__(self, was, quellen, ziel=None, melde=None, frage=None, fertig=None):
        super().__init__(daemon=True)
        Auftrag.nummer += 1
        self.nr = Auftrag.nummer
        self.was = was                  # kopieren, verschieben, papierkorb, loeschen, zurueckholen, bewegen
        self.quellen = [Gio.File.new_for_uri(q) if isinstance(q, str) else q for q in quellen]
        self.ziel = Gio.File.new_for_uri(ziel) if isinstance(ziel, str) else ziel
        self.melde, self.frage, self.fertig = (x or (lambda *_: None) for x in (melde, frage, fertig))
        self.halt = Gio.Cancellable()
        self.gesamt = self.geschafft = self.stueck = self.stueckgesamt = 0
        self.name = ""
        self.abgebrochen = False
        self.fehler = ""
        self.neu = []                   # was entstanden ist, zum Markieren
        self.daneben = []               # was unter neuem Namen zurückkam, weil am alten Platz schon etwas liegt
        self.zurueck = []               # (Art, Datei, Ziel) zum Rückgängigmachen, in umgekehrter Reihenfolge anzuwenden
        self.antworten = {}
        self._antwort, self._da = None, threading.Event()
        self._zuletzt = 0

    # ---- Verständigung
    def antworte(self, was, fuer_alle=False):
        self._antwort = (was, fuer_alle)
        self._da.set()

    def brich_ab(self):
        self.abgebrochen = True
        self.halt.cancel()
        self._da.set()

    def frag(self, art_, **daten):
        if art_ in self.antworten:
            return self.antworten[art_]
        self._da.clear()
        if self.abgebrochen:
            raise Abbruch
        self.frage(self, {"art": art_, **daten})
        self._da.wait()
        if self.abgebrochen:
            raise Abbruch
        was, alle = self._antwort
        if alle:
            self.antworten[art_] = was
        return was

    def zeige(self, sofort=False):
        jetzt = time.monotonic()
        if sofort or jetzt - self._zuletzt > .1:
            self._zuletzt = jetzt
            self.melde(self)

    # ---- Ablauf
    def run(self):
        try:
            if self.was in ("kopieren", "verschieben"):
                self.uebertrage()
            else:
                self.stueckgesamt = len(self.quellen)
                for q in self.quellen:
                    self.name = q.get_parse_name().rsplit("/", 1)[-1]
                    self.zeige()
                    self.versuche(getattr(self, "_" + self.was), q)
                    self.stueck += 1
        except Abbruch:
            pass
        except Exception as e:      # jeder unerwartete Fehler beendet den Auftrag mit einer Meldung, nie still
            self.fehler = getattr(e, "message", None) or str(e) or type(e).__name__
        self.fertig(self)

    def versuche(self, tu, *werte):
        """Führt einen Schritt aus. Bei einem Fehler entscheidet die Person: nochmal, überspringen oder abbrechen."""
        while True:
            if self.abgebrochen:
                raise Abbruch
            try:
                return tu(*werte)
            except GLib.Error as e:
                if ist(e, IOF.CANCELLED):
                    raise Abbruch from None
                f = werte[0]
                if self.frag("fehler", name=f.get_basename() or "", text=klartext(e), genau="" if klartext(e) == e.message else e.message) != "nochmal":
                    return None

    # ---- Kopieren und Verschieben
    def zaehle(self, f, tief=0):
        i = f.query_info("standard::type,standard::size", FOLGE, self.halt)
        self.stueckgesamt += 1
        if i.get_file_type() == Gio.FileType.DIRECTORY:
            for k, _ in kinder(f, self.halt):
                self.zaehle(k, tief + 1)
        else:
            self.gesamt += i.get_size()

    def uebertrage(self):
        if art(self.ziel) != Gio.FileType.DIRECTORY and Gio.File.query_file_type(self.ziel, Gio.FileQueryInfoFlags.NONE, None) != Gio.FileType.DIRECTORY:
            self.fehler = "Der Zielordner ist nicht mehr da."
            return
        liste = []
        for q in self.quellen:
            if q.equal(self.ziel) or self.ziel.has_prefix(q):
                self.fehler = f"„{q.get_basename()}“ passt nicht in sich selbst."
                continue
            if self.was == "verschieben" and q.get_parent() and q.get_parent().equal(self.ziel):
                continue
            liste.append(q)
        rest = []
        if self.was == "verschieben":       # auf demselben Laufwerk genügt ein neuer Name
            for q in liste:
                n = self.ziel.get_child(q.get_basename())
                if da(n) or not self.umbenannt(q, n):
                    rest.append(q)
                else:
                    self.neu.append(n)
                    self.zurueck.append(("bewegen", n, q))
        else:
            rest = liste
        for q in rest:
            self.versuche(self.zaehle, q)
        self.zeige(True)
        for q in rest:
            wort = "Kopie" if self.was == "kopieren" and q.get_parent() and q.get_parent().equal(self.ziel) else ""
            n = self.ziel.get_child(q.get_basename())
            if wort:
                n = self.ziel.get_child(freier_name(self.ziel, q.get_basename(), art(q) == Gio.FileType.DIRECTORY, wort))
            war_da = da(n)
            fertig = self.uebertrage_eins(q, n)
            if fertig is not None:
                self.neu.append(fertig)
                if not war_da or not fertig.equal(n):
                    # Nur ganz neue Dateien lassen sich gefahrlos zurücknehmen, ersetzte oder zusammengeführte nicht.
                    self.zurueck.append(("bewegen", fertig, q) if self.was == "verschieben" else ("weg", fertig, None))
        self.zeige(True)

    def umbenannt(self, q, n):
        try:
            return q.move(n, KOPIE | Gio.FileCopyFlags.NO_FALLBACK_FOR_MOVE, self.halt, None, None)
        except GLib.Error as e:
            if ist(e, IOF.CANCELLED):
                raise Abbruch from None
            return False        # der langsame Weg meldet einen echten Fehler noch einmal genau

    def uebertrage_eins(self, q, n):
        """Überträgt eine Datei oder einen Ordner. Gibt zurück, was entstanden ist, oder None."""
        if self.abgebrochen:
            raise Abbruch
        self.name = q.get_basename()
        self.zeige()
        qa, na = art(q), art(n)
        ordner = qa == Gio.FileType.DIRECTORY
        ersetzen = False
        if na != Gio.FileType.UNKNOWN and not (ordner and na == Gio.FileType.DIRECTORY):
            gleich_art = ordner == (na == Gio.FileType.DIRECTORY)
            was = self.frag("doppelt" if gleich_art else "verschieden", name=q.get_basename(), alt=self.kurz(n), neu=self.kurz(q))
            if was == "beide":
                n = n.get_parent().get_child(freier_name(n.get_parent(), n.get_basename(), ordner))
            elif gleich_art and (was == "ersetzen" or was == "neuere" and self.sekunden(q) > self.sekunden(n)):
                ersetzen = True
            else:
                self.uebersprungen(q)
                return None
        elif na == Gio.FileType.DIRECTORY and ordner:
            was = self.frag("ordner", name=q.get_basename())
            if was == "beide":
                n = n.get_parent().get_child(freier_name(n.get_parent(), n.get_basename(), True))
            elif was != "ersetzen":
                self.uebersprungen(q)
                return None
        if ordner:
            return self.ordner(q, n)
        return self.versuche(self.datei, q, n, ersetzen)

    def uebersprungen(self, q):
        try:
            self.zaehler_vor(q)
        except GLib.Error:
            pass

    def zaehler_vor(self, q):
        i = q.query_info("standard::type,standard::size", FOLGE, None)
        self.stueck += 1
        if i.get_file_type() == Gio.FileType.DIRECTORY:
            for k, _ in kinder(q):
                self.zaehler_vor(k)
        else:
            self.geschafft += i.get_size()

    def sekunden(self, f):
        return f.query_info("time::modified", FOLGE, self.halt).get_attribute_uint64("time::modified")

    def kurz(self, f):
        try:
            i = f.query_info("standard::size,time::modified", FOLGE, None)
            return {"groesse": i.get_size(), "zeit": i.get_attribute_uint64("time::modified")}
        except GLib.Error:
            return {"groesse": 0, "zeit": 0}

    def ordner(self, q, n):
        def lege_an(n_):
            if art(n_) != Gio.FileType.DIRECTORY:
                n_.make_directory(self.halt)
            return True
        if not self.versuche(lege_an, n):
            return None
        self.stueck += 1
        for k, _ in self.versuche(lambda f: kinder(f, self.halt), q) or []:
            self.uebertrage_eins(k, n.get_child(k.get_basename()))
        try:                            # Rechte und Zeiten zuletzt, sonst ändert der Inhalt sie wieder
            q.copy_attributes(n, KOPIE, None)
        except GLib.Error:
            pass
        if self.was == "verschieben":
            try:
                q.delete(self.halt)     # klappt nur, wenn alles übertragen wurde und der Ordner leer ist
            except GLib.Error:
                pass
        return n

    def datei(self, q, n, ersetzen):
        vorher = self.geschafft

        def fort(jetzt, _ganz, *_):
            self.geschafft = vorher + jetzt
            self.zeige()
        # Beim Ersetzen entsteht erst eine zweite Datei; die alte weicht im letzten Schritt.
        ziel = n.get_parent().get_child(f".{n.get_basename()[:80]}.{os.getpid()}-{self.nr}.teil") if ersetzen else n
        try:
            q.copy(ziel, KOPIE, self.halt, fort, None)
            if ersetzen:
                ziel.move(n, Gio.FileCopyFlags.OVERWRITE | Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)
        except GLib.Error as e:
            self.geschafft = vorher
            if not ist(e, IOF.EXISTS):
                try:
                    ziel.delete(None)       # kein halb geschriebener Rest
                except GLib.Error:
                    pass
            raise
        try:
            self.geschafft = vorher + n.query_info("standard::size", FOLGE, None).get_size()
        except GLib.Error:
            pass
        self.stueck += 1
        if self.was == "verschieben":
            self.versuche(lambda f: f.delete(self.halt), q)
        return n

    # ---- Löschen
    def _papierkorb(self, q):
        start = int(time.time()) - 1
        try:
            q.trash(self.halt)
        except GLib.Error as e:
            if ist(e, IOF.NOT_SUPPORTED):
                if self.frag("endgueltig", name=q.get_basename()) == "loeschen":
                    self._loeschen(q)
                return
            raise
        self.zurueck.append(("korb", q, start))

    def _loeschen(self, q):
        if art(q) == Gio.FileType.DIRECTORY and not q.has_uri_scheme("trash"):
            for k, _ in kinder(q, self.halt):
                self.versuche(self._loeschen, k)
        q.delete(self.halt)

    def _zurueckholen(self, q):
        """Aus dem Papierkorb an den alten Platz."""
        pfad = alter_platz(q.query_info("trash::orig-path", FOLGE, self.halt))
        if not pfad:
            raise GLib.Error.new_literal(Gio.io_error_quark(), "Der alte Platz ist nicht bekannt.", IOF.FAILED)
        self.hole(q, Gio.File.new_for_path(pfad))

    def hole(self, q, n):
        eltern = n.get_parent()
        if not da(eltern):
            eltern.make_directory_with_parents(self.halt)
        if da(n):
            n = eltern.get_child(freier_name(eltern, n.get_basename(), art(q) == Gio.FileType.DIRECTORY))
            self.daneben.append(n.get_basename())
        try:
            q.move(n, KOPIE, self.halt, None, None)
        except GLib.Error as e:
            if not ist(e, IOF.WOULD_RECURSE, IOF.WOULD_MERGE):
                raise
            self.was = "verschieben"    # ein Ordner auf ein anderes Laufwerk: Stück für Stück
            self.ordner(q, n)
        self.neu.append(n)


class Zuruecknehmen(Auftrag):
    """Macht einen fertigen Auftrag rückgängig."""

    def __init__(self, schritte, **mehr):
        super().__init__("zuruecknehmen", [s[1] for s in reversed(schritte)], **mehr)
        self.schritte = list(reversed(schritte))

    def run(self):
        try:
            self.stueckgesamt = len(self.schritte)
            for was, f, ziel in self.schritte:
                self.name = f.get_basename() or ""
                self.versuche(self.schritt, f, was, ziel)
                self.stueck += 1
        except Abbruch:
            pass
        except Exception as e:
            self.fehler = getattr(e, "message", None) or str(e) or type(e).__name__
        self.fertig(self)

    def schritt(self, f, was, ziel):
        if was == "weg":
            self._papierkorb(f)
        elif was == "bewegen":
            self.hole(f, ziel)
        elif was == "korb":
            fund = im_papierkorb(f, ziel)
            if fund is None:
                raise GLib.Error.new_literal(Gio.io_error_quark(), "Im Papierkorb ist es nicht mehr zu finden.", IOF.NOT_FOUND)
            zettel = zettel_von(fund)
            self.hole(fund, f)
            if zettel and not da(fund):     # sonst räumt gvfs ihn weg
                try:
                    os.unlink(zettel)
                except OSError:
                    pass


def daneben(a):
    """Hinweis, wenn etwas nicht unter seinem alten Namen zurückkam, sonst ""."""
    if not a.daneben:
        return ""
    name = a.daneben[0].encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    return f"Am alten Platz liegt schon etwas Neues. Das Zurückgeholte heißt jetzt „{name}“." if len(a.daneben) == 1 else f"An {len(a.daneben)} alten Plätzen liegt schon etwas Neues. Das Zurückgeholte liegt mit einer Nummer daneben."


def alter_platz(i):
    """Woher etwas im Papierkorb stammt, oder "". Auch Namen, die kein UTF-8 sind: get_attribute_byte_string() scheitert an ihnen."""
    text = i.get_attribute_as_string("trash::orig-path") or ""      # alles außer einfachem ASCII steht darin als \\xNN
    return os.fsdecode(re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), text.encode("ascii", "replace")))


def im_papierkorb(f, seit):
    """Findet im Papierkorb, was seit einem Zeitpunkt von diesem Platz dorthin kam."""
    if "trash" not in (Gio.Vfs.get_default().get_supported_uri_schemes() or ()):
        return im_korbordner(f.get_path(), seit)
    pfad = f.get_path()
    beste, wann = None, ""
    korb = Gio.File.new_for_uri("trash:///")
    e = korb.enumerate_children("standard::name,trash::orig-path,trash::deletion-date", FOLGE, None)
    while i := e.next_file(None):
        if alter_platz(i) != pfad:
            continue
        d = i.get_attribute_string("trash::deletion-date") or ""
        if d >= wann and d >= time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(seit)):
            beste, wann = korb.get_child(i.get_name()), d
    return beste


def im_korbordner(pfad, seit):
    """Dasselbe ohne gvfs: die Ordner selbst lesen, so wie der Standard von freedesktop.org sie beschreibt."""
    koerbe = [(os.path.join(GLib.get_user_data_dir(), "Trash"), "/")]
    oben = os.path.dirname(pfad)
    while True:         # Papierkörbe auf Datenträgern liegen in deren oberstem Ordner, Pfade gelten von dort aus
        koerbe += [(os.path.join(oben, ".Trash", str(os.getuid())), oben), (os.path.join(oben, f".Trash-{os.getuid()}"), oben)]
        if oben == os.path.dirname(oben):
            break
        oben = os.path.dirname(oben)
    beste, wann = None, time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(seit))
    for korb, start in koerbe:
        try:
            zettel = [z for z in os.listdir(os.path.join(korb, "info")) if z.endswith(".trashinfo")]
        except OSError:
            continue
        for z in zettel:
            try:
                with open(os.path.join(korb, "info", z), "rb") as d:
                    werte = dict(x.split(b"=", 1) for x in d.read().splitlines() if b"=" in x)
                alt, d = os.path.join(start, os.fsdecode(unquote_to_bytes(werte[b"Path"]))), werte[b"DeletionDate"].decode("ascii")
            except (OSError, KeyError, ValueError):
                continue
            stueck = os.path.join(korb, "files", z.removesuffix(".trashinfo"))
            if alt == pfad and d >= wann and os.path.lexists(stueck):
                beste, wann = stueck, d
    return Gio.File.new_for_path(beste) if beste else None


def zettel_von(f):
    """Der Zettel mit dem alten Platz, wenn die Datei ohne gvfs unmittelbar aus dem Ordner des Papierkorbs kommt; sonst None."""
    pfad = f.get_path() if f.has_uri_scheme("file") else None
    return os.path.join(os.path.dirname(os.path.dirname(pfad)), "info", os.path.basename(pfad) + ".trashinfo") if pfad else None


def umbenennen(uri, name):
    """Gibt (neue Adresse, Fehlertext) zurück."""
    f = Gio.File.new_for_uri(uri)
    if grund := name_erlaubt(name):
        return "", grund
    if f.get_parent() and name != f.get_basename() and da(f.get_parent().get_child(name)):
        return "", "Diesen Namen gibt es hier schon."
    try:
        return f.set_display_name(name, None).get_uri(), ""
    except GLib.Error as e:
        return "", klartext(e)


def neuer_ordner(ordner, name="Neuer Ordner"):
    o = Gio.File.new_for_uri(ordner)
    n = o.get_child(freier_name(o, name, True))
    n.make_directory(None)
    return n


def neue_datei(ordner, name, vorlage=None):
    o = Gio.File.new_for_uri(ordner)
    n = o.get_child(freier_name(o, name))
    if vorlage:
        Gio.File.new_for_path(vorlage).copy(n, Gio.FileCopyFlags.TARGET_DEFAULT_PERMS, None, None, None)
    else:
        n.create(Gio.FileCreateFlags.NONE, None).close(None)
    return n
