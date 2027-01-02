"""„Dateien“, der Dateimanager von Rastona: ein eigenes Programm mit Reitern, Vorschau und den Farben des Skins.

Alles, was dauern kann (Ordner lesen, kopieren, Vorschaubilder), läuft in Hintergrundfäden; das Fenster bleibt bedienbar.
In QML heißt dieses Objekt „D“; jeder Reiter ist ein „Blick“ auf einen Ordner.
"""
import errno
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
import traceback
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

import gi
from PyQt6.QtCore import QAbstractListModel, QByteArray, QKeyCombination, QMimeData, QModelIndex, QObject, QPoint, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QDrag, QGuiApplication, QIcon, QImage, QKeySequence, QPainter, QPixmap
from PyQt6.QtQml import QJSValue, QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import bilder, bildkasten, bildtext, dateiarbeit, dateibilder, dateiverwalter, dateiwerkzeuge, design, einstellungen, fremdstarter, gaeste, geheim, gleiten, hilfen, kifrage, programme, setups, skins, vorholen, zuruf  # noqa: E402

BUSNAME, BUSPFAD = zuruf.DATEIEN, zuruf.DATEIENPFAD
BUSXML = f"""<node><interface name="{BUSNAME}"><method name="Oeffne"><arg type="as" direction="in"/><arg type="as" direction="in"/></method>{zuruf.TUEXML}{zuruf.STANDXML}</interface></node>"""
START = "rastona:start"
FELDER = ("standard::name,standard::display-name,standard::type,standard::size,standard::fast-content-type,standard::content-type,standard::is-hidden,"
          "standard::is-symlink,standard::target-uri,time::modified,time::created,unix::mode,owner::user,access::can-write,trash::orig-path,trash::deletion-date")
VORGABEN = {"pfadzeile": False, "ansicht": "kacheln", "groesse": 96, "spalte": "name", "absteigend": False, "versteckte": False, "blick": True,
            "leiste": 214, "favoriten": [], "farben": {}, "fenster": [1120, 700],
            # ab hier: „Erweitert“
            "bastler": False, "einklick": False, "endungen": True, "ordnerzuerst": True, "dichte": "normal", "binaer": False, "zeitgenau": False, "ordnergroessen": False,
            "spalten": ["zeit", "typ", "umfang"], "elternspalten": False, "befehlszeile": False, "git": False, "gitvertraut": [], "jeordner": False, "ansichten": {}, "startort": START,
            "wiederoeffnen": False, "reiter": [], "loeschfrage": False, "grundstaerke": 18, "vorschaubilder": True, "aktionen": [], "tasten": {}, "etiketten": {}, "terminal": "", "linknamen": {}, "wortmerken": False}
SPALTEN = ("zeit", "erstellt", "typ", "endung", "umfang", "rechte", "besitzer", "etikett")
ETIKETT = "rastona:etikett/"
NETZARTEN = {"smb": 445, "sftp": 22, "ssh": 22, "ftp": 21, "ftps": 990, "dav": 80, "davs": 443, "nfs": 2049, "afp": 548}       # Art der Adresse und üblicher Anschluss
ORDNERFARBEN = {"rot": "#e5484d", "orange": "#f0872c", "gelb": "#e9b320", "gruen": "#2f9e62", "tuerkis": "#17a2a8", "blau": "#3b7ff0", "lila": "#8a5cf0", "rosa": "#e0559a", "grau": "#7b8794"}
BESONDERE = (("DIRECTORY_DESKTOP", "Schreibtisch", "monitor", "#17a2a8"), ("DIRECTORY_DOCUMENTS", "Dokumente", "blatt", "#3b7ff0"),
             ("DIRECTORY_DOWNLOAD", "Downloads", "runterladen", "#2f9e62"), ("DIRECTORY_PICTURES", "Bilder", "bild", "#e0559a"),
             ("DIRECTORY_MUSIC", "Musik", "note", "#f0872c"), ("DIRECTORY_VIDEOS", "Videos", "film", "#8a5cf0"))
MONATE = ("Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez.")
UEBERTRAGEN = {"kopieren": "Kopieren", "verschieben": "Verschieben", "papierkorb": "In den Papierkorb legen", "loeschen": "Endgültig löschen",
               "zurueckholen": "Zurückholen", "zuruecknehmen": "Rückgängig machen"}


ZWEIMAL = "Hier läuft der Befehl nicht. Er steckt den Dateinamen in einen zweiten Befehl, und dann könnte ein Dateiname selbst etwas starten. So geht es sicher: sh -c 'cat \"$1\"' _ %f"
ANZEIGE = {"binaer": False, "zeitgenau": False}      # gilt für alle Fenster, siehe „Erweitert“


def groesse(n):
    stufe = 1024 if ANZEIGE["binaer"] else 1000
    if n < stufe:
        return f"{n} Byte"
    for e in ("KiB", "MiB", "GiB", "TiB") if ANZEIGE["binaer"] else ("KB", "MB", "GB", "TB"):
        n /= stufe
        if n < stufe - .5 or e[0] == "T":
            return f"{n:.0f} {e}" if n >= 100 else f"{n:.1f} {e}".replace(".", ",")


def zeitwort(t):
    if not t:
        return ""
    d = datetime.fromtimestamp(t)
    if ANZEIGE["zeitgenau"]:
        return f"{d:%Y-%m-%d %H:%M:%S}"
    tage = (date.today() - d.date()).days
    if tage in (0, 1):
        return f"{'Heute' if tage == 0 else 'Gestern'}, {d:%H:%M}"
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}" + (f", {d:%H:%M}" if 0 < tage < 7 else "")


def ordnung(name):
    """Sortiert wie Menschen: „Bild 2“ vor „Bild 10“, „Äpfel“ bei A."""
    return [(0, int(t), "") if t.isdecimal() else (1, 0, t) for t in re.split(r"(\d+)", programme.einfach(name)) if t]


def zahl(n, eins, viele):
    return f"{n:,} {eins if n == 1 else viele}".replace(",", ".")


def lokal(uri):
    return Gio.File.new_for_uri(uri).get_path() or ""


def ist_netz(uri):
    return uri.split(":", 1)[0] in NETZARTEN


def teile_netz(uri):
    """(Rechner, Anschluss, erster Ordner) einer Adresse im Netz; der Ordner ist bei Windows-Freigaben die Freigabe."""
    try:
        u = urlsplit(uri)
        return u.hostname or "", u.port or NETZARTEN[u.scheme], unquote(u.path.strip("/").split("/")[0])
    except (ValueError, KeyError):
        return "", 0, ""


def merkadresse(uri):
    """Die Adresse, wie sie als Link gespeichert wird: nie mit Passwort, bei Windows-Freigaben auch ohne Namen."""
    if not ist_netz(uri):
        return uri
    art, rest = Gio.File.new_for_uri(uri).get_uri().split("://", 1)
    ort, strich, weg = rest.partition("/")
    wer, _, rechner = ort.rpartition("@")
    wer = "" if art == "smb" else wer.split(":")[0]
    return f"{art}://{wer + '@' if wer else ''}{rechner}{strich}{weg}"


def netzadresse(text):
    """Macht aus „nas/Bilder“ oder „\\\\nas\\Bilder“ eine Adresse; leer, wenn kein Rechner darin steht."""
    text = text.strip().replace("\\", "/")
    if not re.match(r"[a-z][a-z0-9+.-]*://", text):
        text = "smb://" + text.lstrip("/")
    uri = GLib.uri_escape_string(text, "/:@?&=%[]", True)
    return uri if ist_netz(uri) and teile_netz(uri)[0] else ""


def anzeigename(uri):
    if uri == START:
        return "Start"
    if uri.startswith(ETIKETT):
        return GLib.uri_unescape_string(uri[len(ETIKETT):], None) or "Etikett"
    f = Gio.File.new_for_uri(uri)
    if f.get_path() == str(Path.home()):
        return "Persönlicher Ordner"
    if f.get_path() == "/":
        return "Dieser Rechner"
    if uri.rstrip("/") in ("trash:", "trash://"):
        return "Papierkorb"
    if uri.startswith("network:") and not f.get_parent():
        return "Netzwerk"
    if uri.startswith("smb:") and not f.get_parent() and (ordner := teile_netz(uri)[2]):     # gvfs schreibt Freigaben klein und nennt als Namen die ganze Adresse
        return ordner[:1].upper() + ordner[1:]
    return f.get_basename() if f.get_basename() not in (None, "", "/") else f.get_parse_name()


def netzgrund(uri, grund, fehler):
    """(Satz, Hilfe), warum eine Verbindung scheiterte. grund: siehe dateiarbeit.erreicht"""
    rechner, _, ordner = teile_netz(uri)
    if grund == "name":
        return f"Den Computer „{rechner}“ findet dein Rechner nicht. Ist der Name richtig geschrieben? Sonst nimm seine Adresse aus vier Zahlen, zum Beispiel smb://192.168.1.20/Bilder.", "nochmal"
    if grund:
        return f"Der Computer „{rechner}“ antwortet nicht. Ist er an und im selben Netz wie du?", "nochmal"
    if not uri.startswith("smb:"):
        return dateiarbeit.klartext(fehler), "nochmal"
    if not ordner:
        return f"Der Computer „{rechner}“ verrät nicht, welche Ordner er hat. Kennst du den Namen von einem? Dann tipp ihn hier ein.", "ordner"
    if os.strerror(errno.ENOENT) in fehler.message:
        return f"Einen Ordner „{ordner}“ gibt es auf „{rechner}“ nicht. Tipp den richtigen Namen ein.", "ordner"
    if os.strerror(errno.EINVAL) in fehler.message:
        return f"„{rechner}“ hat die Anmeldung nicht angenommen. Versuch es noch einmal mit Name und Passwort, nicht als Gast.", "nochmal"
    return dateiarbeit.klartext(fehler), "nochmal"


def gib(faeden, arbeit):
    """Gibt eine Arbeit an Hintergrundfäden. Ein Fehler darin landet im Protokoll statt unbemerkt zu verschwinden."""
    def los():
        try:
            arbeit()
        except Exception:
            traceback.print_exc()
    faeden.submit(los)


class Liste(QAbstractListModel):
    """Die Einträge eines Ordners. Auswahl und Markierung stehen hier, damit auch große Ordner flink bleiben."""
    ROLLEN = ("uri", "name", "ordner", "umfang", "zeit", "typ", "gruppe", "endung", "farbe", "zeichen", "vorschau", "inhalt", "gewaehlt", "blass", "verweis", "ort", "fokus",
              "erstellt", "rechte", "besitzer", "etikett", "git", "fund")

    def __init__(self, blick):
        super().__init__(blick)
        self.blick, self.zeilen, self.auswahl = blick, [], set()

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(r.encode()) for i, r in enumerate(self.ROLLEN)}

    def rowCount(self, _eltern=QModelIndex()):
        return len(self.zeilen)

    def data(self, wo, rolle=0):
        i = rolle - Qt.ItemDataRole.UserRole
        if not (0 <= wo.row() < len(self.zeilen) and 0 <= i < len(self.ROLLEN)):
            return None
        z, r = self.zeilen[wo.row()], self.ROLLEN[i]
        if r == "gewaehlt":
            return z["uri"] in self.auswahl
        if r == "fokus":
            return wo.row() == self.blick.fokus_
        if r == "name" and not self.blick.d.e["endungen"] and not z["ordner"]:
            return dateiarbeit.teile(z["name"])[0] or z["name"]
        if r == "blass":
            return z["versteckt"] or z["uri"] in self.blick.d.ausgeschnitten
        return z.get(r)

    def neu(self, zeilen):
        """Übernimmt einen neuen Stand. Bei kleinen Unterschieden wandern nur die betroffenen Zeilen."""
        alt = self.zeilen
        wer = {z["uri"] for z in zeilen}
        weg = [i for i, z in enumerate(alt) if z["uri"] not in wer]
        if not alt or len(weg) + abs(len(zeilen) - len(alt) + len(weg)) > 60:
            self.beginResetModel()
            self.zeilen = zeilen
            self.endResetModel()
            return
        for i in reversed(weg):
            self.beginRemoveRows(QModelIndex(), i, i)
            del alt[i]
            self.endRemoveRows()
        umzuege = 0
        for i, z in enumerate(zeilen):
            if i < len(alt) and alt[i]["uri"] == z["uri"]:
                anders = alt[i] != z
                alt[i] = z          # auch bei gleichem Inhalt: Größe und Git-Stand trägt der Blick später in genau diese Zeile ein
                if anders:
                    self.dataChanged.emit(self.index(i), self.index(i))
                continue
            j = next((k for k in range(i + 1, len(alt)) if alt[k]["uri"] == z["uri"]), -1)
            if j < 0:
                self.beginInsertRows(QModelIndex(), i, i)
                alt.insert(i, z)
                self.endInsertRows()
                continue
            umzuege += 1
            if umzuege > 30:
                self.beginResetModel()
                self.zeilen = zeilen
                self.endResetModel()
                return
            self.beginMoveRows(QModelIndex(), j, j, QModelIndex(), i)
            alt.insert(i, alt.pop(j))
            alt[i] = z
            self.endMoveRows()
            self.dataChanged.emit(self.index(i), self.index(i))

    def male_alles(self):
        if self.zeilen:
            self.dataChanged.emit(self.index(0), self.index(len(self.zeilen) - 1))

    def male(self, *zeilen):
        rollen = [Qt.ItemDataRole.UserRole + self.ROLLEN.index(r) for r in ("gewaehlt", "fokus", "blass", "vorschau", "inhalt")]
        if zeilen:
            for i in zeilen:
                if 0 <= i < len(self.zeilen):
                    self.dataChanged.emit(self.index(i), self.index(i), rollen)
        elif self.zeilen:
            self.dataChanged.emit(self.index(0), self.index(len(self.zeilen) - 1), rollen)


class Blick(QObject):
    """Was ein Reiter zeigt: Ort, Verlauf, Sortierung, Suche und Auswahl."""
    ortGeaendert = pyqtSignal()
    standGeaendert = pyqtSignal()
    auswahlGeaendert = pyqtSignal()
    zeige = pyqtSignal(int)             # diese Zeile soll zu sehen sein
    umbenennen = pyqtSignal(int)

    def __init__(self, d, uri):
        super().__init__(d)
        self.d, self.uri_, self.liste_ = d, uri, Liste(self)
        self.alle, self.verlauf, self.stelle = [], [], -1
        self.laeuft, self.fehler_, self.suche_, self.lauf, self.fokus_, self.anker = False, "", "", 0, -1, -1
        self.halt, self.wacht, self.schreibbar_ = None, None, False
        self.merke_auswahl, self.merke_umbenennen = [], False
        self.angefragt = set()
        self.filter_, self.sonder, self.zweig_, self.gitfremd_, self.netzhilfe_ = "", False, "", "", ""
        self.uhr = QTimer(self, singleShot=True, interval=220)
        self.uhr.timeout.connect(lambda: self.lies(True))
        self.suchuhr = QTimer(self, singleShot=True, interval=260)
        self.suchuhr.timeout.connect(self.suche_tief)
        self.gehe(uri)

    # ---- Eigenschaften
    uri = pyqtProperty(str, lambda s: s.uri_, notify=ortGeaendert)
    titel = pyqtProperty(str, lambda s: anzeigename(s.uri_), notify=ortGeaendert)
    start = pyqtProperty(bool, lambda s: s.uri_ == START, notify=ortGeaendert)
    papierkorb = pyqtProperty(bool, lambda s: s.uri_.startswith("trash:"), notify=ortGeaendert)
    zurueckMoeglich = pyqtProperty(bool, lambda s: s.stelle > 0, notify=ortGeaendert)
    vorMoeglich = pyqtProperty(bool, lambda s: s.stelle < len(s.verlauf) - 1, notify=ortGeaendert)
    hochMoeglich = pyqtProperty(bool, lambda s: s.eltern() != "", notify=ortGeaendert)
    liste = pyqtProperty(QObject, lambda s: s.liste_, constant=True)
    laedt = pyqtProperty(bool, lambda s: s.laeuft, notify=standGeaendert)
    fehler = pyqtProperty(str, lambda s: s.fehler_, notify=standGeaendert)
    netzhilfe = pyqtProperty(str, lambda s: s.netzhilfe_, notify=standGeaendert)     # Verbindung gescheitert: „ordner“ fragt nach dem Namen der Freigabe, „nochmal“ nicht
    schreibbar = pyqtProperty(bool, lambda s: s.schreibbar_, notify=standGeaendert)
    anzahl = pyqtProperty(int, lambda s: len(s.liste_.zeilen), notify=standGeaendert)
    suche = pyqtProperty(str, lambda s: s.suche_, notify=standGeaendert)
    fokus = pyqtProperty(int, lambda s: s.fokus_, notify=auswahlGeaendert)
    filter = pyqtProperty(str, lambda s: s.filter_, notify=standGeaendert)
    sonderliste = pyqtProperty(bool, lambda s: s.sonder, notify=standGeaendert)
    etikett = pyqtProperty(bool, lambda s: s.uri_.startswith(ETIKETT), notify=ortGeaendert)
    gitfremd = pyqtProperty(str, lambda s: s.gitfremd_, notify=standGeaendert)      # Ablage, der noch niemand zugestimmt hat
    zweig = pyqtProperty(str, lambda s: s.zweig_, notify=standGeaendert)
    auswahlzahl = pyqtProperty(int, lambda s: len(s.liste_.auswahl), notify=auswahlGeaendert)

    @pyqtProperty(str, notify=ortGeaendert)
    def pfad(self):
        """So, wie man ihn auch eintippen kann."""
        if self.uri_.startswith("rastona:"):
            return ""
        return lokal(self.uri_) if self.uri_.startswith("file:") else GLib.uri_unescape_string(self.uri_, None) or self.uri_

    @pyqtProperty("QVariant", notify=ortGeaendert)
    def krumen(self):
        """Der Weg zum Ordner als anklickbare Stücke."""
        if self.uri_ == START:
            return [{"name": "Start", "uri": START, "zeichen": "heim"}]
        if self.uri_.startswith(ETIKETT):
            return [{"name": anzeigename(self.uri_), "uri": self.uri_, "zeichen": "fahne"}]
        aus, f, heim = [], Gio.File.new_for_uri(self.uri_), Gio.File.new_for_path(str(Path.home()))
        while f:
            z = "person" if f.equal(heim) else "monitor" if f.get_path() == "/" else "muell" if f.has_uri_scheme("trash") and not f.get_parent() else ""
            aus.insert(0, {"name": anzeigename(f.get_uri()), "uri": f.get_uri(), "zeichen": z})
            if f.equal(heim):
                break
            f = f.get_parent()
        if aus and not aus[0]["zeichen"]:
            aus[0]["zeichen"] = "welt"
        return aus

    @pyqtProperty(str, notify=auswahlGeaendert)
    def zeile(self):
        """Der Satz in der Fußzeile."""
        zs = self.gewaehlte()
        if not zs:
            n = len(self.liste_.zeilen)
            return zahl(n, "Treffer", "Treffer") if self.suche_ else zahl(n, "Element", "Elemente")
        dateien = [z for z in zs if not z["ordner"]]
        text = zahl(len(zs), "ausgewählt", "ausgewählt")
        return text + (f"  ·  {groesse(sum(z['byte'] for z in dateien))}" if dateien else "")

    # ---- Orte
    def eltern(self):
        if self.uri_.startswith("rastona:"):
            return ""
        e = Gio.File.new_for_uri(self.uri_).get_parent()
        return e.get_uri() if e else ""

    @pyqtSlot(str)
    def gehe(self, uri):
        if uri.endswith(geheim.ENDUNG) and geheim.ist_fach(lokal(uri) or "/"):       # Doppelklick auf ein Geheimfach
            self.d.verschluessle("--oeffne", lokal(uri))
            return
        if self.stelle >= 0 and uri == self.verlauf[self.stelle]:
            self.setzeSuche("")
            self.lies(True)
            return
        self.verlauf = self.verlauf[:self.stelle + 1] + [uri]
        self.stelle += 1
        self._oeffne()

    def _oeffne(self, waehle=""):
        self.uri_ = self.verlauf[self.stelle]
        self.suche_, self.fehler_, self.alle, self.filter_, self.sonder, self.zweig_, self.gitfremd_ = "", "", [], "", False, "", ""
        self.liste_.auswahl = {waehle} if waehle else set()
        self.merke_auswahl = [waehle] if waehle else []
        self.fokus_ = self.anker = -1
        self.liste_.neu([])
        self.ortGeaendert.emit()
        self.auswahlGeaendert.emit()
        self.beobachte()
        self.lies()

    @pyqtSlot()
    def zurueck(self):
        if self.stelle > 0:
            von = self.uri_
            self.stelle -= 1
            self._oeffne(von)

    @pyqtSlot()
    def vor(self):
        if self.stelle < len(self.verlauf) - 1:
            self.stelle += 1
            self._oeffne()

    @pyqtSlot()
    def hoch(self):
        e = self.eltern()
        if e:
            von = self.uri_
            self.verlauf = self.verlauf[:self.stelle + 1] + [e]
            self.stelle += 1
            self._oeffne(von)

    @pyqtSlot(str, result=str)
    def geheZuText(self, text):
        """Öffnet, was jemand in die Pfadzeile getippt hat. Gibt sonst einen Satz zurück, woran es liegt."""
        text = text.strip()
        if not text or text.casefold() == "start":
            self.gehe(START)
            return ""
        if text.startswith("\\\\"):        # so schreibt Windows Freigaben: \\rechner\ordner
            text = netzadresse(text) or text
        if re.match(r"[a-z][a-z0-9+.-]*:/", text) and not text.startswith("file:"):
            f = Gio.File.new_for_uri(GLib.uri_escape_string(text, "/:@?&=%[]", True))
        else:
            text = GLib.filename_from_uri(text)[0] if text.startswith("file:") else os.path.expanduser(text)
            f = Gio.File.new_for_path(text if text.startswith("/") else os.path.join(lokal(self.uri_) or str(Path.home()), text))
            a = f.query_file_type(Gio.FileQueryInfoFlags.NONE, None)
            if a == Gio.FileType.UNKNOWN:
                return "Diesen Ort gibt es nicht."
            if a != Gio.FileType.DIRECTORY:
                self.gehe(f.get_parent().get_uri())
                self.merke_auswahl = [f.get_uri()]
                return ""
        self.gehe(f.get_uri())
        return ""

    @pyqtSlot(str, result=str)
    def oeffneFreigabe(self, ordner):
        """Öffnet auf demselben Rechner den Ordner, dessen Namen jemand eingetippt hat."""
        ordner = ordner.strip().strip("/\\")
        if not ordner:
            return ""
        u = urlsplit(self.uri_)
        return self.geheZuText(f"{u.scheme}://{u.netloc}/{GLib.uri_escape_string(ordner, '/', True)}")

    # ---- Lesen
    def beobachte(self):
        if self.wacht:
            self.wacht.cancel()
            self.wacht = None
        if not self.uri_.startswith("rastona:"):
            try:
                self.wacht = Gio.File.new_for_uri(self.uri_).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                self.wacht.connect("changed", lambda *_: self.uhr.isActive() or self.uhr.start())
            except GLib.Error:
                pass

    @pyqtSlot()
    def neuLaden(self):
        self.lies(True)

    def lies(self, still=False):
        if self.sonder:         # eine Trefferliste liest nicht neu, sie verliert nur, was es nicht mehr gibt
            self.liste_.neu([z for z in self.liste_.zeilen if dateiarbeit.da(Gio.File.new_for_uri(z["uri"]))])
            self.nach_wechsel()
            return
        if self.halt:
            self.halt.cancel()
        self.lauf += 1
        if self.uri_ == START:
            self.laeuft = False
            self.standGeaendert.emit()
            return
        halt, lauf, uri = Gio.Cancellable(), self.lauf, self.uri_
        self.halt, self.netzhilfe_ = halt, ""
        self.laeuft = not still
        self.standGeaendert.emit()

        if uri.startswith(ETIKETT):
            name, etiketten = anzeigename(uri), {u: list(n) for u, n in self.d.e["etiketten"].items()}

            def sammle():
                aus = []
                for u, namen in etiketten.items():
                    f = Gio.File.new_for_uri(u)
                    if name in namen:
                        try:
                            aus.append({**self.d.zeile(f, f.query_info(FELDER, 0, halt)), "ort": anzeigename(f.get_parent().get_uri())})
                        except GLib.Error:
                            continue
                self.d.rufe(lambda: self.gelesen(lauf, aus, False, None))
            gib(self.d.leser, sammle)
            return

        def arbeit():
            try:
                f = Gio.File.new_for_uri(uri)
                aus = [self.d.zeile(f.get_child(i.get_name()), i) for i in self.infos(f, halt)]
                try:
                    i = f.query_info("access::can-write", 0, halt)
                    # Zur obersten Ebene einer Freigabe sagt gvfs nichts. Dann gilt sie als beschreibbar; lehnt der andere Rechner ab, steht das in der Meldung.
                    schreibbar = i.get_attribute_boolean("access::can-write") if i.has_attribute("access::can-write") else bool(teile_netz(uri)[2])
                except GLib.Error:
                    schreibbar = False
                self.d.rufe(lambda: self.gelesen(lauf, aus, schreibbar, None))
            except GLib.Error as e:
                self.d.rufe(lambda e=e: self.gelesen(lauf, [], False, e))
        gib(self.d.leser, arbeit)

    @staticmethod
    def infos(f, halt):
        e = f.enumerate_children(FELDER, Gio.FileQueryInfoFlags.NONE, halt)
        while i := e.next_file(halt):
            yield i
        e.close(None)

    def gelesen(self, lauf, zeilen, schreibbar, fehler):
        if lauf != self.lauf:
            return
        self.laeuft, self.schreibbar_ = False, schreibbar and not self.uri_.startswith("trash:")
        if fehler is not None:
            if dateiarbeit.ist(fehler, Gio.IOErrorEnum.NOT_MOUNTED):
                self.d.binde_ein(self.uri_, self)
                return
            if dateiarbeit.ist(fehler, Gio.IOErrorEnum.NOT_FOUND):
                self.fehler_ = "Diesen Ordner gibt es nicht mehr."
            elif dateiarbeit.ist(fehler, Gio.IOErrorEnum.PERMISSION_DENIED):
                self.fehler_ = "Diesen Ordner darfst du nicht öffnen."
            else:
                self.fehler_ = dateiarbeit.klartext(fehler)
        else:
            self.fehler_ = ""
        alt = {z["uri"]: z for z in self.alle}
        for z in zeilen:            # schon geladene Vorschaubilder bleiben stehen
            a = alt.get(z["uri"])
            z["git"] = a["git"] if a and self.d.e["git"] else ""
            if a and a["sek"] == z["sek"] and self.d.e["vorschaubilder"]:
                z["vorschau"], z["inhalt"] = a["vorschau"], a["inhalt"]
            else:
                self.angefragt.discard(z["uri"])
        self.alle = zeilen
        if self.suche_ and self.suchuhr.isActive() is False:
            self.suchuhr.start()
        self.ordne()
        self.vertiefe()

    def vertiefe(self):
        """Was länger dauert und nur auf Wunsch erscheint: Größe der Ordner und Stand von Git."""
        lauf, pfad = self.lauf, lokal(self.uri_) if self.uri_.startswith("file:") else ""
        if not pfad:
            return
        if self.d.e["ordnergroessen"]:
            for z in [z for z in self.alle if z["ordner"] and not z["umfang"]]:
                def miss(z=z):
                    n = dateiwerkzeuge.ordnergroesse(lokal(z["uri"]), lambda: lauf == self.lauf)
                    if n is not None:
                        self.d.rufe(lambda: self.gemessen(z["uri"], n))
                gib(self.d.messer, miss)
        if self.d.e["git"] and shutil.which("git"):
            gib(self.d.leser, lambda: self.lies_git(lauf, pfad))

    def gemessen(self, uri, n):
        for z in self.alle:
            if z["uri"] == uri:
                z["byte"], z["umfang"] = n, groesse(n)
                self.liste_.male_alles()
                break

    def lies_git(self, lauf, pfad):
        # Eine Ablage kann über ihre Einstellungen Programme starten lassen (fsmonitor, Filter). Deshalb läuft git nur nach
        # Zustimmung und nur mit genau dieser Ablage, nicht mit einer anderen, die weiter unten versteckt liegt. Ein KI-Helfer kann die
        # Einstellungen auch nach der Zustimmung ändern; wo es geht, läuft git deshalb abgeschottet.
        wurzel = dateiwerkzeuge.git_wurzel(pfad)
        if not wurzel:
            return
        if wurzel not in self.d.e["gitvertraut"]:
            def fremd():
                if lauf == self.lauf:
                    self.gitfremd_ = wurzel
                    self.standGeaendert.emit()
            self.d.rufe(fremd)
            return
        git = ["git", f"--git-dir={wurzel}/.git", f"--work-tree={wurzel}", "-C", pfad, "-c", "core.fsmonitor=false"]
        kasten, umgebung = dateiwerkzeuge.git_kasten(wurzel)
        e = subprocess.run([*kasten, *git, "--no-optional-locks", "status", "--porcelain=v1", "--branch", "-z", "--ignored=no", "--ignore-submodules=dirty", "."],
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=20, env=umgebung)
        if e.returncode:
            return
        teile = e.stdout.decode("utf-8", "replace").split("\0")
        davor = os.path.relpath(os.path.realpath(pfad), wurzel) + "/"
        davor = "" if davor == "./" else davor
        stand, i = {}, 1
        while i < len(teile):
            t = teile[i]
            if len(t) > 3 and t[3:].startswith(davor):
                stand.setdefault(t[3:][len(davor):].split("/")[0], "neu" if t[:2] == "??" else "geändert")
            i += 2 if t[:1] in "RC" and t else 1

        def fertig():
            if lauf == self.lauf:
                self.zweig_ = teile[0][3:].split("...")[0]
                for z in self.alle:
                    z["git"] = stand.get(Gio.File.new_for_uri(z["uri"]).get_basename(), "")
                self.liste_.male_alles()
                self.standGeaendert.emit()
        self.d.rufe(fertig)

    @pyqtSlot(str)
    def setzeFilter(self, text):
        """Blendet im gezeigten Ordner aus, was nicht passt; anders als die Suche ohne Unterordner."""
        self.filter_ = text
        self.ordne()

    @pyqtSlot(str, result=int)
    def waehleMuster(self, text):
        s = dateiwerkzeuge.Suche(text)
        treffer = [] if s.leer else [i for i, z in enumerate(self.liste_.zeilen) if s.zeile(z)]
        self.waehleMehrere(treffer, False)
        if treffer:
            self.zeige.emit(treffer[0])
        return len(treffer)

    @pyqtSlot()
    def findeDoppelte(self):
        pfad = lokal(self.uri_)
        if not pfad:
            return
        self.uhr.stop()
        self.suchuhr.stop()
        self.lauf += 1
        lauf, versteckte = self.lauf, self.d.e["versteckte"]
        self.sonder, self.suche_, self.laeuft = True, "Doppelte Dateien", True
        self.liste_.neu([])
        self.standGeaendert.emit()

        def arbeit():
            zeilen, wahl = [], []
            for g in dateiwerkzeuge.doppelte(pfad, lambda: lauf == self.lauf, versteckte):
                for n, p in enumerate(g):
                    f = Gio.File.new_for_path(p)
                    try:
                        z = self.d.zeile(f, f.query_info(FELDER, 0, None))
                    except GLib.Error:
                        continue
                    z["ort"] = anzeigename(f.get_parent().get_uri()) if os.path.dirname(p) != pfad else "diesem Ordner"
                    zeilen.append(z)
                    if n:
                        wahl.append(z["uri"])

            def fertig():
                if lauf == self.lauf:
                    self.laeuft = False
                    self.liste_.neu(zeilen)
                    self.liste_.auswahl = set(wahl)
                    self.liste_.male()
                    self.nach_wechsel()
            self.d.rufe(fertig)
        gib(self.d.leser, arbeit)

    # ---- Ansicht, auf Wunsch je Ordner
    ansicht = pyqtProperty(str, lambda s: s.d.e["ansichten"].get(s.uri_, s.d.e["ansicht"]) if s.d.e["jeordner"] else s.d.e["ansicht"], notify=standGeaendert)

    @pyqtSlot(str)
    def setzeAnsicht(self, a):
        if self.d.e["jeordner"]:
            alle = self.d.e["ansichten"]
            alle.pop(self.uri_, None)
            alle[self.uri_] = a
            while len(alle) > 500:
                del alle[next(iter(alle))]
            self.d.speichern.start()
        else:
            self.d.setze("ansicht", a)
        for b in self.d.blicke:
            b.standGeaendert.emit()

    def ordne(self):
        """Filtert und sortiert die gelesenen Einträge und zeigt sie."""
        if self.suche_:
            return
        d = self.d
        zeilen = [z for z in self.alle if d.e["versteckte"] or not z["versteckt"]]
        if self.filter_:
            s = dateiwerkzeuge.Suche(self.filter_)
            zeilen = [z for z in zeilen if s.leer or s.zeile(z)]
        self.liste_.neu(self.sortiert(zeilen))
        self.nach_wechsel()

    def sortiert(self, zeilen):
        spalte, ab = self.d.e["spalte"], self.d.e["absteigend"]
        zeilen.sort(key=lambda z: z["ordnung"])
        if spalte != "name" or ab:
            zeilen.sort(key={"name": lambda z: z["ordnung"], "zeit": lambda z: z["sek"], "umfang": lambda z: z["byte"], "typ": lambda z: (z["typ"], z["endung"]),
                             "erstellt": lambda z: z["erstelltsek"], "endung": lambda z: z["endung"], "rechte": lambda z: z["rechte"], "besitzer": lambda z: z["besitzer"], "etikett": lambda z: z["etikett"] or "\uffff"}[spalte], reverse=ab)
        if self.d.e["ordnerzuerst"]:
            zeilen.sort(key=lambda z: not z["ordner"])
        return zeilen

    def nach_wechsel(self):
        l = self.liste_
        da = {z["uri"] for z in l.zeilen}
        if self.merke_auswahl and da & set(self.merke_auswahl):
            l.auswahl = da & set(self.merke_auswahl)
            i = next(i for i, z in enumerate(l.zeilen) if z["uri"] in l.auswahl)
            self.fokus_ = self.anker = i
            l.male()
            self.zeige.emit(i)
            if self.merke_umbenennen:
                self.umbenennen.emit(i)
            self.merke_auswahl, self.merke_umbenennen = [], False
        elif not l.auswahl <= da:
            l.auswahl &= da
        if self.fokus_ >= len(l.zeilen):
            self.fokus_ = self.anker = len(l.zeilen) - 1
        self.standGeaendert.emit()
        self.auswahlGeaendert.emit()

    @pyqtSlot(str)
    def setzeSuche(self, text):
        if text == self.suche_:
            return
        self.suche_, self.sonder = text, False
        self.liste_.auswahl = set()
        self.fokus_ = self.anker = -1
        if text.strip():
            s = dateiwerkzeuge.Suche(text)
            self.liste_.neu(self.sortiert([z for z in self.alle if s.zeile(z) and not s.inhalt and (self.d.e["versteckte"] or not z["versteckt"])]))
            self.suchuhr.start()
            self.nach_wechsel()
        else:
            self.suche_ = ""
            self.suchuhr.stop()
            self.lauf += 1
            self.laeuft = False
            self.ordne()

    def suche_tief(self):
        """Sucht auch in allen Unterordnern, höchstens 500 Treffer."""
        pfad = str(Path.home()) if self.uri_ == START else lokal(self.uri_)
        s = dateiwerkzeuge.Suche(self.suche_)
        if not pfad or s.leer or self.sonder:
            return
        self.lauf += 1
        lauf, versteckte = self.lauf, self.d.e["versteckte"]
        self.laeuft = True
        self.standGeaendert.emit()

        def arbeit():
            aus, geraet, ende = [], os.stat(pfad).st_dev, time.monotonic() + 25
            # Wörter auf Fotos und Scans: Sie stehen im Verzeichnis und sind sofort da, der Gang durch die Ordner dauert länger.
            bild = dict(bildtext.finde([s.inhalt] if s.inhalt else s.worte, pfad))
            for p, fund in bild.items():
                f = Gio.File.new_for_path(p)
                try:
                    z = self.d.zeile(f, f.query_info(FELDER, 0, None))
                except GLib.Error:
                    continue
                if s.neben(z) and (not s.inhalt or s.zeile(z)):
                    wo = os.path.dirname(p)
                    aus.append({**z, "fund": fund, "ort": os.path.relpath(wo, pfad) if wo != pfad.rstrip("/") else ""})
            schon = {z["uri"] for z in aus}
            if aus:
                self.d.rufe(lambda erste=aus[:]: self.gefunden(lauf, erste, False))
            for wo, ordner, dateien in os.walk(pfad):
                if lauf != self.lauf:
                    return
                if not versteckte:
                    ordner[:] = [o for o in ordner if o[0] != "."]
                if pfad == "/":     # nicht in /proc und andere Laufwerke laufen
                    ordner[:] = [o for o in ordner if os.lstat(os.path.join(wo, o)).st_dev == geraet]
                for n in ordner + dateien:
                    if s.name(n) and (versteckte or n[0] != "."):
                        f = Gio.File.new_for_path(os.path.join(wo, n))
                        try:
                            z = self.d.zeile(f, f.query_info(FELDER, 0, None))
                        except GLib.Error:
                            continue
                        if z["uri"] in schon or not s.zeile(z) or s.inhalt and (lauf != self.lauf or not s.text(os.path.join(wo, n))):
                            continue
                        z["ort"] = os.path.relpath(wo, pfad) if wo != pfad else ""
                        aus.append(z)
                if len(aus) >= 500 or time.monotonic() > ende:
                    break
            self.d.rufe(lambda: self.gefunden(lauf, aus[:500]))
        gib(self.d.leser, arbeit)

    def gefunden(self, lauf, zeilen, fertig=True):
        if lauf == self.lauf and self.suche_:
            if not fertig:      # was nach dem Namen passt, steht schon da und soll nicht kurz verschwinden
                neu = {z["uri"] for z in zeilen}
                zeilen = [z for z in self.liste_.zeilen if z["uri"] not in neu] + zeilen
            self.laeuft = not fertig
            self.liste_.neu(self.sortiert(zeilen))
            self.nach_wechsel()

    # ---- Auswahl
    def gewaehlte(self):
        return [z for z in self.liste_.zeilen if z["uri"] in self.liste_.auswahl]

    @pyqtProperty("QVariant", notify=auswahlGeaendert)
    def gewaehlt(self):
        """Näheres zur Auswahl, bei sehr vielen nur zu den ersten. Alle Adressen stehen in „uris“."""
        return [{k: z[k] for k in ("uri", "name", "ordner", "typ", "mime", "gruppe", "endung")} for z in self.gewaehlte()[:200]]

    uris = pyqtProperty("QVariantList", lambda s: [z["uri"] for z in s.gewaehlte()], notify=auswahlGeaendert)

    @pyqtSlot(int, str)
    def waehle(self, i, art):
        """art: allein, um (Strg), bis (Umschalt), rechts (behält eine Auswahl, zu der die Zeile gehört), nur (Fokus)."""
        l = self.liste_
        if not 0 <= i < len(l.zeilen):
            if art != "um":
                l.auswahl = set()
            i = -1
        elif art == "um":
            l.auswahl ^= {l.zeilen[i]["uri"]}
            self.anker = i
        elif art == "bis":
            a = self.anker if self.anker >= 0 else 0
            l.auswahl = {z["uri"] for z in l.zeilen[min(a, i):max(a, i) + 1]}
        elif art == "allein" or art == "rechts" and l.zeilen[i]["uri"] not in l.auswahl:
            l.auswahl = {l.zeilen[i]["uri"]}
            self.anker = i
        self.fokus_ = i
        if i >= 0 and self.d.vorlesen:
            z = l.zeilen[i]
            self.d.ansage.sage(", ".join(x for x in (z["name"], "Ordner" if z["ordner"] else "", "ausgewählt" if art == "um" and z["uri"] in l.auswahl else "") if x), sofort=True)
        l.male()
        self.auswahlGeaendert.emit()

    @pyqtSlot("QVariantList", bool)
    def waehleMehrere(self, nummern, dazu):
        l = self.liste_
        neu = {l.zeilen[int(i)]["uri"] for i in nummern if 0 <= i < len(l.zeilen)}
        l.auswahl = l.auswahl | neu if dazu else neu
        l.male()
        self.auswahlGeaendert.emit()

    @pyqtSlot()
    def waehleAlle(self):
        self.waehleMehrere(range(len(self.liste_.zeilen)), False)

    @pyqtSlot()
    def kehreUm(self):
        self.liste_.auswahl = {z["uri"] for z in self.liste_.zeilen} - self.liste_.auswahl
        self.liste_.male()
        self.auswahlGeaendert.emit()

    @pyqtSlot(str, result=int)
    def beginntMit(self, text):
        """Die nächste Zeile, deren Name so anfängt; für das Lostippen ohne Suchfeld."""
        zs, wort = self.liste_.zeilen, programme.einfach(text)
        ab = max(self.fokus_, 0) + (1 if len(text) == 1 else 0)
        for k in range(len(zs)):
            i = (ab + k) % len(zs)
            if programme.einfach(zs[i]["name"]).startswith(wort):
                return i
        return -1

    @pyqtSlot(int, result="QVariant")
    def eintrag(self, i):
        zs = self.liste_.zeilen
        return {k: zs[i][k] for k in ("uri", "name", "ordner", "typ", "mime", "gruppe", "endung", "farbe", "zeichen", "vorschau")} if 0 <= i < len(zs) else None

    @pyqtSlot(int, result=bool)
    def istGewaehlt(self, i):
        zs = self.liste_.zeilen
        return 0 <= i < len(zs) and zs[i]["uri"] in self.liste_.auswahl

    @pyqtSlot(str)
    def zeigeImOrdner(self, uri):
        """Vom Suchtreffer in den Ordner, in dem er liegt."""
        self.gehe(Gio.File.new_for_uri(uri).get_parent().get_uri())
        self.merke_auswahl = [uri]

    # ---- Vorschaubilder
    @pyqtSlot(str)
    def brauchtVorschau(self, uri):
        """Eine Kachel ist zu sehen und hätte gern ihr Bild."""
        z = next((z for z in self.liste_.zeilen if z["uri"] == uri), None)
        pfad = lokal(uri) if z else ""
        if not pfad or uri in self.angefragt or z["ordner"] and self.uri_.startswith("trash:"):
            return
        self.angefragt.add(uri)
        if not self.d.e["vorschaubilder"]:
            return

        def arbeit():
            if z["ordner"]:
                inhalt = [QUrl.fromLocalFile(b).toString() for b in dateibilder.ordnerinhalt(pfad)]
                bild = ""
            else:
                b = dateibilder.vorschau(uri, pfad, z["sek"], z["mime"])
                inhalt, bild = [], QUrl.fromLocalFile(b).toString() + f"?{z['sek']}" if b else ""
            if inhalt or bild:
                self.d.rufe(lambda: self.vorschau_da(uri, bild, inhalt))
        gib(self.d.maler, arbeit)

    def vorschau_da(self, uri, bild, inhalt):
        for i, z in enumerate(self.liste_.zeilen):
            if z["uri"] == uri:
                z["vorschau"], z["inhalt"] = bild, inhalt
                self.liste_.male(i)
        for z in self.alle:
            if z["uri"] == uri:
                z["vorschau"], z["inhalt"] = bild, inhalt

    def ende(self):
        self.lauf += 1
        if self.wacht:
            self.wacht.cancel()
        if self.halt:
            self.halt.cancel()
        self.uhr.stop()
        self.suchuhr.stop()


def merke_bastler(an):
    """Der Schalter „Für Experten“ gilt für ganz Rastona und steht deshalb bei den gemeinsamen Einstellungen."""
    e = einstellungen.Einstellungen()
    if (e["system"].get("rastona.erweitert") is True) == an:
        return
    if an:
        e["system"]["rastona.erweitert"] = True
    else:
        e["system"].pop("rastona.erweitert", None)
    e.speichern()
    from .__main__ import rufe
    rufe("NeuLesen")


class Dateien(QObject):
    skinGeaendert = pyqtSignal()
    werteGeaendert = pyqtSignal()
    ki_an = False
    orteGeaendert = pyqtSignal()
    ablageGeaendert = pyqtSignal()
    auftraegeGeaendert = pyqtSignal()
    auskunftDa = pyqtSignal(str, "QVariant")
    meldung = pyqtSignal(str, bool)         # Text; lässt es sich rückgängig machen?
    anmeldung = pyqtSignal("QVariant")
    neuesFenster = pyqtSignal(str, "QVariant")
    fensterAusSetup = pyqtSignal(str)           # ein gemerktes Fenster als JSON, siehe setups.py
    standGefragt = pyqtSignal()                 # QML antwortet sofort mit merkeStand()
    neuesFensterMit = pyqtSignal(QObject, "QVariantList", str)     # ein Reiter, der umzieht, sein Platz [x, y, Breite, Höhe] und ein Terminalfenster, das darin aufgeht
    _ruf = pyqtSignal(object)

    def __init__(self, app, maler):
        super().__init__()
        self.app, self.bildquelle = app, maler
        self.messer = ThreadPoolExecutor(2)
        self.leser, self.maler = ThreadPoolExecutor(4), ThreadPoolExecutor(max(2, min(4, (os.cpu_count() or 2) - 1)))
        self._ruf.connect(self._tu)
        self.datei = einstellungen.ordner() / "dateien.json"
        self.e = json.loads(json.dumps(VORGABEN))
        try:
            for k, v in json.loads(self.datei.read_text("utf-8")).items():
                if k in VORGABEN and isinstance(v, type(VORGABEN[k])):
                    self.e[k] = v
        except (OSError, ValueError, AttributeError):
            pass
        if self.e["ansicht"] not in ("kacheln", "liste", "galerie"):
            self.e["ansicht"] = "kacheln"
        if self.e["spalte"] not in ("name", *SPALTEN):
            self.e["spalte"] = "name"
        self.e["spalten"] = [x for x in self.e["spalten"] if x in SPALTEN]
        ANZEIGE.update({k: self.e[k] for k in ANZEIGE})
        if self.e["bastler"]:       # bis 0.9 hatte „Dateien“ einen eigenen Schalter
            merke_bastler(True)
        self.speichern = QTimer(self, singleShot=True, interval=500)
        self.speichern.timeout.connect(self.speichere)
        self.schrift = design.schriftart()
        self.grund_, self.grundstand, self.fensterbild = None, 0, VORGABEN["grundstaerke"]
        self.lies_skin()
        ordner = einstellungen.ordner()
        ordner.mkdir(parents=True, exist_ok=True)
        self.skinwache = Gio.File.new_for_path(str(ordner)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.skinwache.connect("changed", lambda _m, f, g, *_: any(x and x.get_basename() == "einstellungen.json" for x in (f, g)) and self.skinuhr.start())
        self.skinuhr = QTimer(self, singleShot=True, interval=250)
        self.skinuhr.timeout.connect(self.lies_skin)
        self.orte = {}
        for art, name, zeichen, farbe in BESONDERE:
            p = GLib.get_user_special_dir(getattr(GLib.UserDirectory, art))
            if p and os.path.isdir(p) and Path(p) != Path.home():
                self.orte[Gio.File.new_for_path(p).get_uri()] = (name, zeichen, farbe)
        self.laufwerke = Gio.VolumeMonitor.get()
        self.laufwerkuhr = QTimer(self, singleShot=True, interval=300)
        self.laufwerkuhr.timeout.connect(self.orteGeaendert)
        for s in ("mount-added", "mount-removed", "mount-changed", "volume-added", "volume-removed", "volume-changed"):
            self.laufwerke.connect(s, lambda *_: self.laufwerkuhr.start())
        self.einhaenger = Gio.UnixMountMonitor.get() if hasattr(Gio, "UnixMountMonitor") else None      # Geheimfächer, die sich von selbst schließen
        if self.einhaenger:
            self.einhaenger.connect("mounts-changed", lambda *_: self.laufwerkuhr.start())
        self.ausgeschnitten = set()
        self.ablage = app.clipboard()
        self.ablage.dataChanged.connect(self.ablage_neu)
        self.auftraege_, self.ruecknahmen, self.vorgaenge, self.blicke = [], [], {}, []
        self.auftraguhr = QTimer(self, singleShot=True, interval=350)     # kurze Vorgänge zeigen gar nichts erst an
        self.auftraguhr.timeout.connect(self.auftraegeGeaendert)
        self.lauf_befehl = None
        self.vorholer = vorholen.Vorholer(self, "rastona-dateien")
        self.gleiter = gleiten.Gleiter(lambda: round(2.6 * self.farben_["tempo"]))
        self.ansage = hilfen.Ansager(self, lambda: self.sprechtempo)        # Pfeiltasten in der Liste bemerkt ein Vorleseprogramm nicht
        self.nachspiel, self.zieht, self.fenster, self.schluss_gesperrt = None, False, 0, False

    # ---- Hintergrundfäden
    def rufe(self, f):
        """Führt f im Faden der Oberfläche aus."""
        self._ruf.emit(f)

    @pyqtSlot(object)
    def _tu(self, f):
        f()

    # ---- Skin und eigene Werte
    def lies_skin(self):
        e = einstellungen.Einstellungen()
        alle = skins.alle_skins()
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        f = dateiverwalter.farben(s)
        w = s["fenster"]
        self.farben_ = {**f, "dunkel": s["dunkel"], "titel": w["titelTextAktiv"], "ecke": dateiverwalter.ecken(s), "flach": s["fenster"]["radius"] == 0,
                        "fensterecke": w["radius"] if os.environ.get("RASTONA_PICOM", "glx") == "glx" else 0,
                        "licht": skins.farbe(w["lichtkante"])[0] if w.get("lichtkante") else "", "lichtdeckung": skins.farbe(w["lichtkante"])[1] if w.get("lichtkante") else 0,
                        "kante": skins.misch(f["rahmen"], f["text"], .22), "schatten": .5 if s["dunkel"] else .16, "tempo": skins.tempo(s, e), "schrift": self.schrift,
                        "ordner": self.ordnerton(f["akzent"]),
                        "links": skins.bedienung(e, alle).get("fenster.knoepfe") == "links", "ampel": list(design.AMPEL.values()) if s["werte"]["knopfstil"] == "ampel" else []}
        wahl = s["werte"]["hintergrund"]
        pfad = e["eigenesBild"] if wahl == "bleibt" and e["eigenesBild"] and os.path.isfile(e["eigenesBild"]) else skins.DATEN / f"skins/hintergrund/{wahl if wahl != 'bleibt' else s.get('basis', s['id'])}.svg"
        if self.grund_ != str(pfad):
            self.grund_ = str(pfad)
            bild = bilder.lies_bild(pfad, 480, 300)
            self.bildquelle.grund = bilder.weich(bild, 20) if not bild.isNull() else QImage()
            self.grundstand += 1
        self.vorlesen, self.sprechtempo = e["system"].get("hilfe.vorleser") is True, e["system"].get("hilfe.sprechtempo") or 100
        if self.fensterbild != (neu := s.get("fensterbild", VORGABEN["grundstaerke"])):
            self.fensterbild = neu
            self.werteGeaendert.emit()
        if self.e["bastler"] != (an := e["system"].get("rastona.erweitert") is True):
            self.e["bastler"] = an
            self.werteGeaendert.emit()
            self.orteGeaendert.emit()
        if self.ki_an != (an := kifrage.moeglich()):
            self.ki_an = an
            self.werteGeaendert.emit()
        self.farben_["grund"] = self.grundstand if not self.bildquelle.grund.isNull() else 0
        self.skinGeaendert.emit()
        for b in getattr(self, "blicke", []):
            b.neuLaden()

    @staticmethod
    def ordnerton(akzent):
        """Ordner tragen den Akzent, aber nie so blass oder dunkel, dass sie untergehen."""
        c = QColor(akzent)
        h, s, v = max(c.hsvHueF(), 0), c.hsvSaturationF(), c.valueF()
        return QColor.fromHsvF(h, min(s, .82) if s > .1 else s, min(max(v, .78), .93)).name()

    def grundstaerke(self):
        """Wie stark das Bild durch die Fenster schimmert, darf ein Skin vorschlagen („fensterbild“). Wer es selbst einstellt, hat Vorrang."""
        return self.fensterbild if self.e["grundstaerke"] == VORGABEN["grundstaerke"] else self.e["grundstaerke"]

    farben = pyqtProperty("QVariant", lambda s: s.farben_, notify=skinGeaendert)
    kiDa = pyqtProperty(bool, lambda s: s.ki_an, notify=werteGeaendert)
    werte = pyqtProperty("QVariant", lambda s: {**{k: v for k, v in s.e.items() if k not in ("ansichten", "etiketten", "reiter")}, "grundstaerke": s.grundstaerke()}, notify=werteGeaendert)
    ordnerfarben = pyqtProperty("QVariant", lambda s: ORDNERFARBEN, constant=True)

    @pyqtSlot(str, "QVariant")
    def setze(self, k, v):
        if k not in VORGABEN:
            return
        v = v.toVariant() if isinstance(v, QJSValue) else v
        if isinstance(VORGABEN[k], int) and not isinstance(VORGABEN[k], bool):
            v = int(v)
        if k == "grundstaerke" and v == VORGABEN[k] != self.fensterbild:
            v += 1          # Genau die Vorgabe hieße „wie der Skin will“, hier ist aber der Wert selbst gemeint.
        if self.e[k] == v:
            return
        self.e[k] = v
        if k == "bastler":
            merke_bastler(v)
        self.speichern.start()
        self.werteGeaendert.emit()
        if k in ANZEIGE:
            ANZEIGE[k] = v
        if k in ("spalte", "absteigend", "versteckte", "ordnerzuerst"):
            for b in self.blicke:
                b.ordne()
        elif k in ("binaer", "zeitgenau", "ordnergroessen", "git", "bastler", "vorschaubilder"):
            for b in self.blicke:
                b.neuLaden()
            self.orteGeaendert.emit()
        elif k == "endungen":
            for b in self.blicke:
                b.liste_.male_alles()
        if k in ("ansicht", "jeordner"):
            for b in self.blicke:
                b.standGeaendert.emit()

    def speichere(self):
        try:
            einstellungen.sichere(self.datei, {k: v for k, v in self.e.items() if k != "bastler"})
        except OSError as e:
            print("rastona: Einstellungen von Dateien nicht gespeichert:", e)

    # ---- Reiter
    @pyqtSlot(str, result=QObject)
    def blick(self, uri):
        b = Blick(self, uri or Gio.File.new_for_path(str(Path.home())).get_uri())
        self.blicke.append(b)
        return b

    @pyqtSlot(QObject)
    def schliesse(self, b):
        if b in self.blicke:
            self.blicke.remove(b)
            b.ende()
            QTimer.singleShot(1500, b.deleteLater)

    # ---- Einträge
    def zeile(self, f, i):
        """Eine Datei als Zeile der Liste. Läuft in Hintergrundfäden und liest deshalb nur."""
        uri, name = f.get_uri(), i.get_display_name()
        if i.get_file_type() == Gio.FileType.MOUNTABLE or i.get_file_type() == Gio.FileType.SHORTCUT:
            uri = i.get_attribute_string("standard::target-uri") or uri
        ist_ordner = i.get_file_type() in (Gio.FileType.DIRECTORY, Gio.FileType.MOUNTABLE, Gio.FileType.SHORTCUT)
        mime = "inode/directory" if ist_ordner else i.get_attribute_string("standard::fast-content-type") or i.get_content_type() or ""
        if mime in ("", "application/octet-stream"):
            mime = i.get_content_type() or mime
        g = dateibilder.gruppe(mime)
        endung = "" if ist_ordner else dateiarbeit.teile(name)[1].rsplit(".", 1)[-1].upper()[:5]
        sek = i.get_attribute_uint64("time::modified")
        besonders = self.orte.get(uri)
        eigen = ORDNERFARBEN.get(self.e["farben"].get(uri, ""))
        return {"uri": uri, "name": besonders[0] if besonders else name, "ordner": ist_ordner, "byte": 0 if ist_ordner else i.get_size(), "umfang": "" if ist_ordner else groesse(i.get_size()),
                "sek": sek, "zeit": zeitwort(sek), "mime": mime, "typ": dateibilder.GRUPPEN[g][2], "gruppe": g, "endung": endung, "versteckt": i.get_attribute_boolean("standard::is-hidden"),
                "farbe": eigen or (besonders[2] if besonders else ""), "zeichen": besonders[1] if besonders else "", "vorschau": "", "inhalt": [],
                "verweis": i.get_attribute_boolean("standard::is-symlink"), "erstelltsek": (erst := i.get_attribute_uint64("time::created")), "erstellt": zeitwort(erst),
                "rechte": stat.filemode(i.get_attribute_uint32("unix::mode"))[1:] if i.has_attribute("unix::mode") else "", "besitzer": i.get_attribute_string("owner::user") or "",
                "etikett": ", ".join(self.lies_etiketten(f)), "git": "", "ort": "", "fund": "", "ordnung": ordnung(besonders[0] if besonders else name)}

    # ---- Seitenleiste und Startseite
    @pyqtProperty("QVariant", notify=orteGeaendert)
    def seitenleiste(self):
        heim = Gio.File.new_for_path(str(Path.home())).get_uri()
        aus = [{"kopf": "", "eintraege": [{"name": "Start", "uri": START, "zeichen": "heim", "farbe": ""},
                                          {"name": "Persönlicher Ordner", "uri": heim, "zeichen": "person", "farbe": "#64748b"}]
                + [{"name": n, "uri": u, "zeichen": z, "farbe": f} for u, (n, z, f) in self.orte.items()]}]
        fav = [{"name": self.linkname(u), "uri": u, "zeichen": "stern", "farbe": "#e9b320", "favorit": True} for u in self.e["favoriten"]
               if not ist_netz(u) and (not lokal(u) or os.path.isdir(lokal(u)))]
        if fav:
            aus.append({"kopf": "Lieblingsordner", "eintraege": fav})
        # Links ins Netz stehen auch da, wenn sie nicht verbunden sind. Nachgesehen wird nur in der Liste der Laufwerke, nie im Netz.
        offen = {merkadresse(m.get_root().get_uri()): m for m in self.laufwerke.get_mounts() if not m.is_shadowed()}
        links = []
        for u in (merkadresse(u) for u in self.e["favoriten"] if ist_netz(u)):
            m = offen.get(u)
            links.append({"name": self.linkname(u), "uri": m.get_root().get_uri() if m else u, "zeichen": "welt", "farbe": "#17a2a8" if m else "#94a3b8", "favorit": True, "netz": True,
                          "raus": bool(m and m.can_unmount()), "adresse": GLib.uri_unescape_string(u, None) or u})
        if links:
            aus.append({"kopf": "Netzlaufwerke", "eintraege": links})
        namen = sorted({n for ns in self.e["etiketten"].values() for n in ns}, key=ordnung)
        if namen and self.e["bastler"]:
            aus.append({"kopf": "Etiketten", "eintraege": [{"name": n, "uri": ETIKETT + GLib.uri_escape_string(n, None, True), "zeichen": "fahne", "farbe": self.etikettfarbe(n)} for n in namen]})
        if faecher := [f for f in geheim.liste() if f["da"]]:
            aus.append({"kopf": "Geheimfächer", "eintraege": [{"name": f["name"], "uri": Gio.File.new_for_path(f["offen"]).get_uri() if f["offen"] else "geheim:" + f["ort"], "zeichen": "schloss",
                                                               "farbe": "#2f9e62" if f["offen"] else "#7b8794", "raus": bool(f["offen"]), "zu": not f["offen"], "geheim": True} for f in faecher]})
        aus.append({"kopf": "Laufwerke", "eintraege": [z for z in self.laufwerkliste() if z["uri"] not in {n["uri"] for n in links}]})
        netz = [{"name": "Netzwerk", "uri": "network:///", "zeichen": "welt", "farbe": "#3b7ff0", "netzdazu": True}] if "network" in (Gio.Vfs.get_default().get_supported_uri_schemes() or ()) else []
        korb = [{"name": "Papierkorb", "uri": "trash:///", "zeichen": "muell", "farbe": "#64748b"}] if "trash" in (Gio.Vfs.get_default().get_supported_uri_schemes() or ()) else []
        aus.append({"kopf": "", "eintraege": netz + korb})
        return aus

    def linkname(self, uri):
        return self.e["linknamen"].get(uri) or anzeigename(uri)

    def platz(self, f):
        try:
            i = f.query_filesystem_info("filesystem::size,filesystem::free", None)
            ganz, frei = i.get_attribute_uint64("filesystem::size"), i.get_attribute_uint64("filesystem::free")
            return {"voll": 1 - frei / ganz, "frei": f"{groesse(frei)} von {groesse(ganz)} frei"} if ganz else {}
        except GLib.Error:
            return {}

    def laufwerkliste(self):
        aus = [{"name": "Dieser Rechner", "uri": "file:///", "zeichen": "platte", "farbe": "#64748b", **self.platz(Gio.File.new_for_path("/"))}]
        self.vorgaenge, offen = {}, geheim.mounts()
        for m in self.laufwerke.get_mounts():
            if m.is_shadowed() or geheim.im_fach(m.get_root().get_path() or "", offen):
                continue
            uri = m.get_root().get_uri()
            raus = m.can_eject() or m.can_unmount()
            self.vorgaenge[uri] = m
            fern = not uri.startswith("file:")
            aus.append({"name": anzeigename(uri) if uri.startswith("smb:") else m.get_name(), "uri": uri, "zeichen": "welt" if fern else "stick" if m.can_eject() else "platte", "farbe": "#17a2a8" if fern else "#f0872c",
                        "raus": raus, "windows": not fern and os.path.isdir(os.path.join(m.get_root().get_path() or "/", "Windows/System32")), **({} if fern else self.platz(m.get_root()))})
        for n, v in enumerate(self.laufwerke.get_volumes()):
            if v.get_mount() is None and v.can_mount():
                kennung = f"laufwerk:{n}:{v.get_name()}"
                self.vorgaenge[kennung] = v
                aus.append({"name": v.get_name(), "uri": kennung, "zeichen": "stick", "farbe": "#94a3b8", "zu": True})
        return aus

    @pyqtSlot(str, QObject)
    def bindeEin(self, kennung, blick):
        """Ein angestecktes, noch nicht geöffnetes Laufwerk oder ein geschlossenes Geheimfach öffnen."""
        if kennung.startswith("geheim:"):
            self.verschluessle("--oeffne", kennung[7:])
            return
        v = self.vorgaenge.get(kennung)
        if not v:
            return

        def da(v, erg):
            try:
                v.mount_finish(erg)
                if v.get_mount():
                    blick.gehe(v.get_mount().get_root().get_uri())
            except GLib.Error as e:
                self._mountfehler(e)
            self.orteGeaendert.emit()
        v.mount(Gio.MountMountFlags.NONE, self.anmelder(), None, da)

    def _mountfehler(self, e):
        if not dateiarbeit.ist(e, Gio.IOErrorEnum.FAILED_HANDLED, Gio.IOErrorEnum.CANCELLED, Gio.IOErrorEnum.ALREADY_MOUNTED):
            self.meldung.emit(dateiarbeit.klartext(e), False)

    def binde_ein(self, uri, blick):
        f, lauf = Gio.File.new_for_uri(uri), blick.lauf
        blick.laeuft = True         # sonst stünde bis zur Antwort „Hier ist noch nichts“ da
        blick.standGeaendert.emit()

        def fertig(text, hilfe):
            if blick.lauf == lauf:          # inzwischen woanders
                blick.laeuft, blick.fehler_, blick.netzhilfe_ = False, text, hilfe
                blick.standGeaendert.emit()

        def nachsehen(e):
            rechner, anschluss, _ = teile_netz(uri)
            satz = netzgrund(uri, dateiarbeit.erreicht(rechner, anschluss, 3), e)
            self.rufe(lambda: fertig(*satz))

        def da(f, erg):
            try:
                f.mount_enclosing_volume_finish(erg)
            except GLib.Error as e:
                if dateiarbeit.ist(e, Gio.IOErrorEnum.ALREADY_MOUNTED):
                    pass
                elif dateiarbeit.ist(e, Gio.IOErrorEnum.FAILED_HANDLED, Gio.IOErrorEnum.CANCELLED, Gio.IOErrorEnum.PERMISSION_DENIED) and ist_netz(uri):
                    fertig("Du bist nicht angemeldet.", "nochmal")
                    return
                elif dateiarbeit.ist(e, Gio.IOErrorEnum.FAILED_HANDLED, Gio.IOErrorEnum.CANCELLED):
                    fertig("Verbindung abgebrochen.", "")
                    return
                elif not ist_netz(uri):
                    fertig(dateiarbeit.klartext(e), "")
                    return
                else:       # Was das System meldet, hilft niemandem („Das Argument ist ungültig“). Also selbst nachsehen, woran es liegt.
                    gib(self.leser, lambda e=e: nachsehen(e))
                    return
            if blick.lauf == lauf:
                blick.beobachte()       # vorher gab es hier noch nichts zu beobachten
                blick.lies()
        f.mount_enclosing_volume(Gio.MountMountFlags.NONE, self.anmelder(), None, da)

    def anmelder(self):
        """Fragt nach Name und Passwort, wenn ein Laufwerk oder Server es verlangt."""
        o, gefragt = Gio.MountOperation(), []

        def frage(o, text, name, bereich, arten):
            o.stop_emission_by_name("ask-password")       # sonst antwortet Gio gleich selbst mit „nicht behandelt“, und die Verbindung bricht ab, während jemand tippt
            self.nachspiel = o
            nochmal = bool(gefragt) and not o.get_anonymous()
            gefragt.append(text)
            self.anmeldung.emit({"text": text, "nochmal": nochmal, "name": nochmal and o.get_username() or name, "bereich": bereich, "mitName": bool(arten & Gio.AskPasswordFlags.NEED_USERNAME),
                                 "mitBereich": bool(arten & Gio.AskPasswordFlags.NEED_DOMAIN), "gast": bool(arten & Gio.AskPasswordFlags.ANONYMOUS_SUPPORTED),
                                 "merkbar": bool(arten & Gio.AskPasswordFlags.SAVING_SUPPORTED)})
        o.connect("ask-password", frage)

        def auswahl(o, text, wahl):
            o.stop_emission_by_name("ask-question")
            self.nachspiel = o
            self.anmeldung.emit({"text": text, "wahl": list(wahl)})
        o.connect("ask-question", auswahl)
        return o

    @pyqtSlot("QVariant")
    def anmeldungFertig(self, a):
        o, self.nachspiel = self.nachspiel, None
        a = a.toVariant() if isinstance(a, QJSValue) else a
        if not o:
            return
        if a is None:
            o.reply(Gio.MountOperationResult.ABORTED)
            return
        if "nummer" in a:
            o.set_choice(int(a["nummer"]))
        else:
            o.set_anonymous(bool(a.get("gast")))
            o.set_username(a.get("name", ""))
            o.set_domain(a.get("bereich", ""))
            o.set_password(a.get("wort", ""))
            o.set_password_save(Gio.PasswordSave.FOR_SESSION if a.get("merken") else Gio.PasswordSave.NEVER)
            if "merken" in a:
                self.setze("wortmerken", bool(a["merken"]))
        o.reply(Gio.MountOperationResult.HANDLED)

    @staticmethod
    def verschluessle(*a):
        subprocess.Popen([*zuruf.rastona(), "verschluesseln", *a], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot("QVariantList")
    def verschluesseln(self, uris):
        self.verschluessle(*(lokal(u) for u in uris))

    def schliesse_fach(self, offen):
        """Schließt ein Geheimfach. Eigene Fenster gehen vorher hinaus, sonst hielten sie es selbst offen."""
        uri = Gio.File.new_for_path(offen).get_uri()
        for b in self.blicke:
            if b.uri_ == uri or b.uri_.startswith(uri + "/"):
                b.gehe(START)

        def arbeit():
            try:
                geheim.schliesse(offen)
                text = f"„{os.path.basename(offen)}“ ist geschlossen."
            except (geheim.Fehler, OSError) as e:
                text = str(e)
            self.rufe(lambda: (self.meldung.emit(text, False), self.orteGeaendert.emit()))
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtSlot(str)
    def wirfAus(self, uri):
        if lokal(uri) in geheim.mounts():
            self.schliesse_fach(lokal(uri))
            return
        m = self.vorgaenge.get(uri)
        if not m:
            return
        name, eject = self.linkname(merkadresse(uri)) if ist_netz(uri) else m.get_name(), m.can_eject()

        def da(m, erg):
            try:
                (m.eject_with_operation_finish if eject else m.unmount_with_operation_finish)(erg)
                self.meldung.emit(f"„{name}“ kannst du jetzt abziehen." if eject else f"„{name}“ ist getrennt.", False)
            except GLib.Error as e:
                self._mountfehler(e)
        for b in self.blicke:
            if b.uri_ == uri or b.uri_.startswith(uri.rstrip("/") + "/"):
                b.gehe(START)
        (m.eject_with_operation if eject else m.unmount_with_operation)(Gio.MountUnmountFlags.NONE, self.anmelder(), None, da)

    @pyqtProperty("QVariant", notify=orteGeaendert)
    def startkarten(self):
        aus = []
        for u, (n, z, f) in self.orte.items():
            try:
                k = sum(1 for e in os.scandir(lokal(u)) if e.name[0] != ".")
            except OSError:
                k = 0
            aus.append({"name": n, "uri": u, "zeichen": z, "farbe": f, "text": zahl(k, "Element", "Elemente") if k else "Leer"})
        return aus

    laufwerksliste = pyqtProperty("QVariant", lambda s: s.laufwerkliste(), notify=orteGeaendert)

    @pyqtProperty(str, constant=True)
    def gruss(self):
        import pwd
        p = pwd.getpwuid(os.getuid())
        name = p.pw_gecos.split(",")[0].split(" ")[0] or p.pw_name
        h = datetime.now().hour
        return f"{'Guten Morgen' if 4 < h < 11 else 'Hallo' if h <= 4 else 'Guten Abend' if h >= 18 else 'Guten Tag'}, {name[:1].upper()}{name[1:]}!"

    @pyqtSlot(result="QVariant")
    def zuletzt(self):
        """Zuletzt benutzte Dateien aus der gemeinsamen Liste aller Programme."""
        datei = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "recently-used.xbel"
        fund = []
        try:
            for b in ET.parse(datei).getroot().iter("bookmark"):
                fund.append((b.get("visited") or b.get("modified") or "", b.get("href") or ""))
        except (OSError, ET.ParseError):
            return []
        aus = []
        for wann, uri in sorted(fund, reverse=True):
            p = lokal(uri) if uri.startswith("file:") else ""
            if p and os.path.isfile(p) and "/." not in p:
                f = Gio.File.new_for_uri(uri)
                try:
                    z = self.zeile(f, f.query_info(FELDER, 0, None))
                except GLib.Error:
                    continue
                try:
                    sek = datetime.fromisoformat(wann.replace("Z", "+00:00")).timestamp()
                except ValueError:
                    sek = z["sek"]
                bild = dateibilder.vorschau(uri, p, z["sek"], z["mime"]) if z["gruppe"] == "bild" else ""
                aus.append({"uri": uri, "name": z["name"], "gruppe": z["gruppe"], "endung": z["endung"], "zeit": zeitwort(sek), "ort": anzeigename(f.get_parent().get_uri()),
                            "vorschau": QUrl.fromLocalFile(bild).toString() if bild else ""})
            if len(aus) == 8:
                break
        return aus

    @pyqtSlot(str, bool)
    def favorit(self, uri, an):
        uri = merkadresse(uri)
        if an != self.gemerkt(uri):
            self.e["favoriten"] = [u for u in self.e["favoriten"] if merkadresse(u) != uri] + [uri] * an
            if not an:
                self.e["linknamen"].pop(uri, None)
            self.speichern.start()
            self.werteGeaendert.emit()
            self.orteGeaendert.emit()

    @pyqtSlot(str, result=bool)
    def gemerkt(self, uri):
        return merkadresse(uri) in map(merkadresse, self.e["favoriten"])

    @pyqtSlot(str, str, result=str)
    def nenneLink(self, uri, name):
        """Ein eigener Name für einen Lieblingsordner. Der Ordner selbst heißt weiter wie bisher."""
        self.e["linknamen"][merkadresse(uri)] = name
        self.speichern.start()
        self.orteGeaendert.emit()
        return ""

    @pyqtSlot(QObject, str, result=str)
    def neuerNetzlink(self, blick, text):
        uri = netzadresse(text)
        if not uri:
            return "Schreib erst den Computer, dann einen Schrägstrich, dann den Ordner."
        self.favorit(uri, True)
        blick.gehe(Gio.File.new_for_uri(uri).get_uri())
        return ""

    @pyqtSlot()
    def fehlersuche(self):
        subprocess.Popen([*zuruf.rastona(), "fehlersuche", "laufwerk"], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot("QVariantList", str)
    def faerbe(self, uris, farbe):
        for u in uris:
            if farbe:
                self.e["farben"][u] = farbe
            else:
                self.e["farben"].pop(u, None)
        self.speichern.start()
        for b in self.blicke:
            b.neuLaden()

    @pyqtSlot(str, str, result="QVariant")
    def ergaenze(self, text, hier):
        """Ordner, die zu einem angefangenen Pfad passen."""
        p = os.path.expanduser(text)
        if not p.startswith("/"):
            return []
        wo, anfang = os.path.split(p)
        try:
            return [os.path.join(wo, n) + "/" for n in sorted((e.name for e in os.scandir(wo) if e.is_dir() and (e.name[0] != "." or anfang[:1] == ".")
                                                                and programme.einfach(e.name).startswith(programme.einfach(anfang))), key=ordnung)[:8]]
        except OSError:
            return []

    # ---- Öffnen
    @pyqtSlot("QVariantList")
    def oeffne(self, uris):
        nach = {}
        for u in uris:
            p = lokal(u)
            if p.endswith(".desktop"):
                try:
                    if not fremdstarter.oeffne(p):
                        self.meldung.emit("Dieser Starter ist gesperrt. Unter „Eigenschaften“ kannst du ihn erlauben.", False)
                except GLib.Error as e:
                    self.meldung.emit(dateiarbeit.klartext(e), False)
                continue
            f = Gio.File.new_for_uri(u)
            try:
                mime = f.query_info("standard::content-type", 0, None).get_content_type()
                a = programme.standard(mime, not p)
            except GLib.Error as e:
                self.meldung.emit(dateiarbeit.klartext(e), False)
                continue
            if a is None:
                self.meldung.emit(f"Für „{f.get_basename()}“ ist kein Programm eingestellt. Rechtsklick, dann „Öffnen mit“.", False)
                continue
            nach.setdefault(a.get_id(), (a, []))[1].append(f)
        for a, fs in nach.values():
            self._starte(a, fs)

    def _starte(self, a, fs):
        os.chdir(Path.home())
        try:
            a.launch_uris([f.get_uri() for f in fs], None) if a.supports_uris() else a.launch(fs, None)
            self.vorholer.warte([f.get_basename() for f in fs])
        except GLib.Error as e:
            self.meldung.emit(f"{a.get_display_name()} startet nicht: {e.message}", False)

    @pyqtSlot(str, bool, result="QVariant")
    def programmeFuer(self, mime, alle):
        passend = programme.brauchbar(Gio.AppInfo.get_recommended_for_type(mime))
        liste = programme.brauchbar(Gio.AppInfo.get_all()) if alle else passend
        aus, namen = [], set()
        for a in liste:
            if (alle and not a.should_show()) or a.get_display_name() in namen or not a.get_id():
                continue
            namen.add(a.get_display_name())
            bild = a.get_icon()
            aus.append({"id": a.get_id(), "name": a.get_display_name(), "bild": bild.to_string() if bild else ""})
        return sorted(aus, key=lambda z: ordnung(z["name"])) if alle else aus

    @pyqtSlot("QVariantList")
    def ansHandy(self, uris):
        """Legt die Dateien im Fenster „Handy“ bereit, wo das Handy sie per QR-Code abholt."""
        pfade = [p for p in (Gio.File.new_for_uri(u).get_path() for u in uris) if p and os.path.isfile(p)]
        if pfade:
            subprocess.Popen([shutil.which("rastona") or "/usr/bin/rastona", "handy", *pfade], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot("QVariantList")
    def frageKi(self, uris):
        """Zeigt den Text der Dateien in der Klappe der KI. Dort steht, was sie bekäme, und dort fragt man sie."""
        if pfade := [p for p in map(lokal, uris) if p]:
            subprocess.Popen([*zuruf.rastona(), "ki", "frage", *pfade], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def fruehere(self, uri):
        """Frühere Fassungen aus dem Backup"""
        if p := Gio.File.new_for_uri(uri).get_path():
            subprocess.Popen([*zuruf.rastona(), "backup", "fassungen", p], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot("QVariantList", str, str, bool)
    def oeffneMit(self, uris, kennung, mime, immer):
        try:
            a = Gio.DesktopAppInfo.new(kennung)
        except TypeError:
            return
        if immer and mime:
            try:
                programme.merke_standard(kennung, [mime])
            except GLib.Error as e:
                self.meldung.emit(dateiarbeit.klartext(e), False)
        self._starte(a, [Gio.File.new_for_uri(u) for u in uris])

    @pyqtSlot(str)
    def bemale(self, uri):
        """Öffnet ein Bild zum Bemalen und Zuschneiden."""
        if p := lokal(uri):
            subprocess.Popen([*zuruf.rastona(), "bemalen", p], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def fresser(self, uri):
        """Zeigt als Bild, was in diesem Ordner den Platz füllt."""
        if p := lokal(uri):
            subprocess.Popen([*zuruf.rastona(), "fresser", "platte", p], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def umzug(self, uri):
        """Holt Dateien und Lesezeichen von dieser Windows-Platte."""
        if p := lokal(uri):
            subprocess.Popen([*zuruf.rastona(), "umzug", p], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def terminal(self, uri):
        p = lokal(uri)
        for k in (self.e["terminal"], *programme.WUNSCH_NAMEN[0]):
            try:
                a = Gio.DesktopAppInfo.new(k + ".desktop")
                befehl = shutil.which((a.get_executable() or "").split("/")[-1])
            except TypeError:
                continue
            if befehl and p:
                subprocess.Popen([befehl, "terminal"] if k == "rastona-terminal" else [befehl], cwd=p, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
        self.meldung.emit("Hier geht kein Terminal auf.", False)

    @pyqtProperty("QVariantList", constant=True)
    def terminals(self):
        return [[(i.get_id() or "")[:-8], i.get_display_name()] for i in programme.brauchbar(Gio.AppInfo.get_all()) if "TerminalEmulator" in (i.get_categories() or "").split(";") and i.get_id()]

    @pyqtProperty(bool, constant=True)
    def packen(self):
        return bool(shutil.which("file-roller"))

    @pyqtSlot("QVariantList", bool)
    def archiv(self, uris, aus):
        subprocess.Popen(["file-roller", "--extract-here" if aus else "--add", *uris], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @pyqtSlot(str)
    def alsHintergrund(self, uri):
        e = einstellungen.Einstellungen()
        e["eigenesBild"] = lokal(uri)
        skins.merkort(e["anpassungen"], e["skin"], "hintergrund")["hintergrund"] = "bleibt"
        e.speichern()
        from .__main__ import rufe
        rufe("NeuLesen")
        self.meldung.emit("Das ist jetzt dein Hintergrundbild.", False)

    @pyqtSlot(str, result=str)
    def pfadVon(self, uri):
        return lokal(uri) or uri

    @pyqtSlot(str, result=str)
    def dateiname(self, uri):
        return Gio.File.new_for_uri(uri).get_basename() or ""

    @pyqtSlot(str, result=int)
    def stammlaenge(self, name):
        """So viele Zeichen sind beim Umbenennen vorgewählt; die Endung bleibt stehen."""
        return len(dateiarbeit.teile(name)[0].encode("utf-16-le")) // 2

    # ---- Zwischenablage und Ziehen
    def mime(self, uris, schneiden=False):
        m = QMimeData()
        m.setUrls([QUrl(u) for u in uris])
        m.setText("\n".join(lokal(u) or u for u in uris))
        m.setData("x-special/gnome-copied-files", (("cut" if schneiden else "copy") + "\n" + "\n".join(uris)).encode())
        m.setData("application/x-kde-cutselection", b"1" if schneiden else b"0")
        return m

    @pyqtSlot("QVariantList", bool)
    def kopiere(self, uris, schneiden):
        if uris:
            self.ablage.setMimeData(self.mime(uris, schneiden))
            self.ausgeschnitten = set(uris) if schneiden else set()
            self._male_alle()

    @pyqtSlot(str)
    def kopiereText(self, text):
        self.ablage.setText(text)
        self.meldung.emit("Pfad kopiert.", False)

    def _male_alle(self):
        for b in self.blicke:
            b.liste_.male()
        self.ablageGeaendert.emit()

    def in_ablage(self):
        m = self.ablage.mimeData()
        if m is None:
            return [], False
        roh = bytes(m.data("x-special/gnome-copied-files")).decode("utf-8", "replace").strip("\0\n").split("\n")
        if roh[0] in ("cut", "copy"):
            return [u.strip() for u in roh[1:] if u.strip()], roh[0] == "cut"
        return [bytes(u.toEncoded()).decode() for u in m.urls() if u.scheme() in ("file", "smb", "sftp", "ftp", "dav", "davs", "mtp", "trash")], bytes(m.data("application/x-kde-cutselection")) == b"1"

    def ablage_neu(self):
        uris, schneiden = self.in_ablage()
        neu = set(uris) if schneiden else set()
        if neu != self.ausgeschnitten:
            self.ausgeschnitten = neu
            for b in self.blicke:
                b.liste_.male()
        self.ablageGeaendert.emit()

    einfuegbar = pyqtProperty(bool, lambda s: bool(s.in_ablage()[0]) or bool(s.ablage.mimeData() and s.ablage.mimeData().hasImage()), notify=ablageGeaendert)

    @pyqtSlot(QObject)
    def fuegeEin(self, blick):
        uris, schneiden = self.in_ablage()
        if uris:
            self.uebertrage("verschieben" if schneiden else "kopieren", uris, blick.uri_)
            if schneiden:
                self.ablage.clear()
        elif self.ablage.mimeData() and self.ablage.mimeData().hasImage() and lokal(blick.uri_):
            # Ein kopiertes Bild ohne Datei, etwa ein Bildschirmfoto
            ordner = Gio.File.new_for_uri(blick.uri_)
            ziel = ordner.get_child(dateiarbeit.freier_name(ordner, "Bild.png"))
            if self.ablage.image().save(ziel.get_path(), "PNG"):
                blick.merke_auswahl = [ziel.get_uri()]
                self.merke_ruecknahme("Einfügen", [("weg", ziel, None)])

    @pyqtSlot("QVariantList", str)
    def ziehe(self, uris, bild):
        """Startet das Ziehen mit der Maus, auch in andere Programme."""
        if self.zieht or not uris:
            return
        self.zieht = True

        def los():
            z = QDrag(self)
            z.setMimeData(self.mime(uris))
            b = QImage(96, 84, QImage.Format.Format_ARGB32_Premultiplied)
            b.fill(0)
            p = QPainter(b)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            kachel = QImage(QUrl(bild).toLocalFile()) if bild.startswith("file:") else self.bildquelle.requestImage(bild, b.size().scaled(72, 72, Qt.AspectRatioMode.IgnoreAspectRatio))[0]
            if not kachel.isNull():
                kachel = kachel.scaled(72, 72, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                for k in range(min(len(uris), 3) - 1, -1, -1):
                    p.setOpacity(1 - .25 * k)
                    p.drawImage(4 + 5 * k, 4 + 3 * k, kachel)
            p.setOpacity(1)
            if len(uris) > 1:
                p.setBrush(QColor(self.farben_["akzent"]))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(58, 56, 34, 24, 12, 12)
                p.setPen(QColor(self.farben_["akzenttext"]))
                p.drawText(58, 56, 34, 24, Qt.AlignmentFlag.AlignCenter, str(len(uris)))
            p.end()
            z.setPixmap(QPixmap.fromImage(b))
            z.setHotSpot(QPoint(20, 20))
            try:
                z.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction | Qt.DropAction.LinkAction, Qt.DropAction.MoveAction)
            finally:
                self.zieht = False
        QTimer.singleShot(0, los)

    @pyqtSlot("QVariantList", str, int, result=str)
    def zugart(self, urls, ziel, tasten):
        """Was beim Loslassen geschähe: kopieren, verschieben, papierkorb oder nichts. Ohne Angabe zählen die gedrückten Tasten."""
        tasten = tasten or self.app.queryKeyboardModifiers().value
        uris = [bytes(u.toEncoded()).decode() if isinstance(u, QUrl) else str(u) for u in urls]
        if not uris or not ziel or ziel.startswith(("rastona:", "laufwerk:", "geheim:", "network:")) or ziel in uris:
            return ""
        if ziel.startswith("trash:"):
            return "" if uris[0].startswith("trash:") else "papierkorb"
        z = Gio.File.new_for_uri(ziel)
        if any(z.has_prefix(Gio.File.new_for_uri(u)) for u in uris):
            return ""
        if tasten & 0x04000000:     # Strg
            return "kopieren"
        gleicher_ort = all((e := Gio.File.new_for_uri(u).get_parent()) and e.equal(z) for u in uris)
        if gleicher_ort:
            return ""
        if tasten & 0x02000000:     # Umschalt
            return "verschieben"
        if not self.zieht and not lokal(uris[0]):
            return "kopieren"
        return "verschieben" if uris[0].startswith("trash:") or self.laufwerk_von(uris[0]) == self.laufwerk_von(ziel) else "kopieren"

    @staticmethod
    def laufwerk_von(uri):
        try:
            return Gio.File.new_for_uri(uri).query_info("id::filesystem", Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None).get_attribute_string("id::filesystem")
        except GLib.Error:
            return None

    @pyqtSlot("QVariantList", str, int)
    def abgelegt(self, urls, ziel, tasten):
        was = self.zugart(urls, ziel, tasten)
        uris = [bytes(u.toEncoded()).decode() if isinstance(u, QUrl) else str(u) for u in urls]
        if was == "papierkorb":
            self.loesche(uris, False)
        elif was:
            self.uebertrage(was, uris, ziel)

    # ---- Aufträge
    @pyqtSlot(str, "QVariantList", str)
    def uebertrage(self, was, uris, ziel):
        self.beauftrage(dateiarbeit.Auftrag(was, uris, ziel, *self._melder()))

    def _melder(self):
        return (lambda a: self.rufe(lambda: self.auftraguhr.isActive() or self.auftraguhr.start(120)),
                lambda a, f: self.rufe(lambda: self.frage_da(a, f)), lambda a: self.rufe(lambda: self.auftrag_fertig(a)))

    def beauftrage(self, a):
        self.auftraege_.append({"a": a, "frage": None, "seit": time.monotonic()})
        self.auftraguhr.start(350)
        a.start()

    def frage_da(self, a, f):
        for z in self.auftraege_:
            if z["a"] is a:
                for k in ("alt", "neu"):
                    if k in f:
                        f[k] = f"{groesse(f[k]['groesse'])}, {zeitwort(f[k]['zeit'])}"
                z["frage"] = f
        self.auftraegeGeaendert.emit()
        self.pruefe_ende()

    @pyqtSlot(int, str, bool)
    def antworte(self, nr, was, alle):
        for z in self.auftraege_:
            if z["a"].nr == nr:
                z["frage"] = None
                z["a"].antworte(was, alle)
        self.auftraegeGeaendert.emit()

    @pyqtSlot(int)
    def brichAb(self, nr):
        for z in self.auftraege_:
            if z["a"].nr == nr:
                z["a"].brich_ab()

    @pyqtProperty("QVariant", notify=auftraegeGeaendert)
    def auftraege(self):
        aus = []
        for z in self.auftraege_:
            a, dauer = z["a"], time.monotonic() - z["seit"]
            if dauer < .34 and not z["frage"]:
                continue
            anteil = a.geschafft / a.gesamt if a.gesamt else a.stueck / a.stueckgesamt if a.stueckgesamt else 0
            rest = dauer / anteil - dauer if a.gesamt and anteil > .02 and dauer > 2 else 0
            text = f"{groesse(a.geschafft)} von {groesse(a.gesamt)}" if a.gesamt else zahl(a.stueckgesamt, "Element", "Elemente")
            if rest:
                text += "  ·  noch " + (f"{round(rest)} Sekunden" if rest < 60 else zahl(round(rest / 60), "Minute", "Minuten"))
            aus.append({"nr": a.nr, "titel": UEBERTRAGEN[a.was], "name": a.name, "anteil": min(anteil, 1), "text": text, "frage": z["frage"]})
        return aus

    def auftrag_fertig(self, a):
        self.auftraege_ = [z for z in self.auftraege_ if z["a"] is not a]
        self.auftraegeGeaendert.emit()
        if a.fehler:
            self.meldung.emit(a.fehler, False)
        n = len(a.neu) or len(a.zurueck)
        if isinstance(a, dateiarbeit.Zuruecknehmen):
            if not a.fehler and not a.abgebrochen:
                self.meldung.emit(dateiarbeit.daneben(a) or "Rückgängig gemacht.", False)
        elif a.zurueck:
            self.merke_ruecknahme(UEBERTRAGEN[a.was], a.zurueck)
            if a.was == "papierkorb":
                self.meldung.emit(f"{zahl(n, 'Element liegt', 'Elemente liegen')} im Papierkorb.", True)
            elif a.was == "verschieben":
                self.meldung.emit(f"{zahl(n, 'Element', 'Elemente')} verschoben.", True)
        elif a.was == "loeschen" and not a.fehler and not a.abgebrochen:
            self.meldung.emit("Endgültig gelöscht.", False)
        elif a.was == "zurueckholen" and a.neu:
            self.meldung.emit(dateiarbeit.daneben(a) or f"{zahl(n, 'Element', 'Elemente')} zurückgeholt.", False)
        neu = [f.get_uri() for f in a.neu]
        for b in self.blicke:
            if neu and any(f.get_parent() and f.get_parent().get_uri() == b.uri_ for f in a.neu):
                b.merke_auswahl = neu
            if b.uri_ != START and (not lokal(b.uri_) or neu):
                b.uhr.start()
        self.orteGeaendert.emit()
        self.pruefe_ende()

    def merke_ruecknahme(self, name, schritte):
        self.ruecknahmen = self.ruecknahmen[-29:] + [(name, schritte)]
        self.auftraegeGeaendert.emit()

    ruecknahme = pyqtProperty(str, lambda s: s.ruecknahmen[-1][0] if s.ruecknahmen else "", notify=auftraegeGeaendert)

    @pyqtSlot()
    def nimmZurueck(self):
        if any(z["frage"] for z in self.auftraege_):
            self.meldung.emit("Beantworte zuerst die Frage unten rechts.", False)
            return
        if not self.ruecknahmen:
            self.meldung.emit("Es gibt nichts, was man rückgängig machen kann.", False)
        if self.ruecknahmen:
            _, schritte = self.ruecknahmen.pop()
            m, f, e = self._melder()
            self.beauftrage(dateiarbeit.Zuruecknehmen(schritte, melde=m, frage=f, fertig=e))

    @pyqtSlot("QVariantList", bool)
    def loesche(self, uris, endgueltig):
        """endgueltig nur nach einer Rückfrage im Fenster."""
        if uris:
            self.beauftrage(dateiarbeit.Auftrag("loeschen" if endgueltig else "papierkorb", uris, None, *self._melder()))

    @pyqtSlot("QVariantList")
    def holeZurueck(self, uris):
        self.beauftrage(dateiarbeit.Auftrag("zurueckholen", uris, None, *self._melder()))

    @pyqtSlot()
    def leerePapierkorb(self):
        """Nur nach einer Rückfrage im Fenster."""
        def arbeit():
            try:
                f = Gio.File.new_for_uri("trash:///")
                uris = [f.get_child(i.get_name()).get_uri() for i in Blick.infos(f, None)]
                self.rufe(lambda: self.loesche(uris, True))
            except GLib.Error as e:
                self.rufe(lambda e=e: self.meldung.emit(dateiarbeit.klartext(e), False))
        gib(self.leser, arbeit)

    @pyqtSlot(QObject, str, str, result=str)
    def benenne(self, blick, uri, name):
        f = Gio.File.new_for_uri(uri)
        if name == f.get_basename():
            return ""
        neu, fehler = dateiarbeit.umbenennen(uri, name)
        if fehler:
            return fehler
        for liste in (self.e["favoriten"],):
            if uri in liste:
                liste[liste.index(uri)] = neu
                self.orteGeaendert.emit()
        for buch in (self.e["farben"], self.e["etiketten"]):
            if uri in buch:
                buch[neu] = buch.pop(uri)
        self.speichern.start()
        self.merke_ruecknahme("Umbenennen", [("bewegen", Gio.File.new_for_uri(neu), f)])
        blick.merke_auswahl = [neu]
        blick.uhr.start(30)
        return ""

    @pyqtSlot(QObject, "QVariantList", str, result=str)
    def benenneViele(self, blick, uris, stamm):
        """„Urlaub“ -> Urlaub 1.jpg, Urlaub 2.jpg …; erst prüfen, dann umbenennen."""
        if grund := dateiarbeit.name_erlaubt(stamm):
            return grund
        stellen = len(str(len(uris)))
        namen = []
        for n, u in enumerate(uris, 1):
            f = Gio.File.new_for_uri(u)
            namen.append(f"{stamm} {n:0{stellen}}{dateiarbeit.teile(f.get_basename(), dateiarbeit.art(f) == Gio.FileType.DIRECTORY)[1]}")
        return self.benenneNach(blick, uris, namen)

    @pyqtSlot("QVariantList", "QVariant", result="QVariant")
    def namensplan(self, uris, o):
        """Vorschau für das Umbenennen nach Muster: [{alt, neu, fehler}] oder ein Satz, was am Muster nicht stimmt."""
        o = o.toVariant() if isinstance(o, QJSValue) else o
        eintraege, alt = [], []
        for u in uris:
            f = Gio.File.new_for_uri(u)
            try:
                i = f.query_info("standard::type,time::modified", 0, None)
            except GLib.Error:
                continue
            stamm, endung = dateiarbeit.teile(f.get_basename(), i.get_file_type() == Gio.FileType.DIRECTORY)
            eintraege.append((stamm, endung, i.get_attribute_uint64("time::modified"), f.get_parent().get_basename() or ""))
            alt.append((u, f))
        neu = dateiwerkzeuge.neue_namen(eintraege, o)
        if isinstance(neu, str):
            return neu
        ziele = [f.get_parent().get_child(n).get_uri() if n and "/" not in n else "" for (_, f), n in zip(alt, neu)]
        oft = Counter(ziele)
        quellen = {u for u, _ in alt}
        aus = []
        for (u, f), n, z in zip(alt, neu, ziele):
            fehler = dateiarbeit.name_erlaubt(n) or ("Diesen Namen gibt es zweimal." if oft[z] > 1 else "Diesen Namen gibt es schon." if z not in quellen and dateiarbeit.da(Gio.File.new_for_uri(z)) else "")
            aus.append({"uri": u, "alt": f.get_basename(), "neu": n, "fehler": fehler})
        return aus

    @pyqtSlot(QObject, "QVariantList", "QVariantList", result=str)
    def benenneNach(self, blick, uris, namen):
        """Gibt mehreren Dateien neue Namen; erst prüfen, dann umbenennen."""
        plan = [(f := Gio.File.new_for_uri(u), f.get_parent().get_child(n)) for u, n in zip(uris, namen) if n != f"{Gio.File.new_for_uri(u).get_basename()}"]
        if not plan:
            return ""
        if grund := next((g for _, n in plan if (g := dateiarbeit.name_erlaubt(n.get_basename()))), ""):
            return grund
        if len({n.get_uri() for _, n in plan}) < len(plan):
            return "Zwei Dateien bekämen denselben Namen."
        quellen = {f.get_uri() for f, _ in plan}
        if any(dateiarbeit.da(n) and n.get_uri() not in quellen for _, n in plan):
            return "Einen dieser Namen gibt es hier schon."
        schritte = []
        try:                            # über Zwischennamen, damit sich die Dateien nicht gegenseitig im Weg stehen
            zwischen = []
            for k, (f, n) in enumerate(plan):
                z = f.get_parent().get_child(f".{os.getpid()}-{k}.umbenennen")
                f.move(z, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)
                zwischen.append((z, f, n))
            for z, f, n in zwischen:
                z.move(n, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)
                schritte.append(("bewegen", n, f))
        except GLib.Error as e:
            for z, f, _n in zwischen:
                if dateiarbeit.da(z):
                    z.move(f, Gio.FileCopyFlags.NOFOLLOW_SYMLINKS, None, None, None)
            return dateiarbeit.klartext(e)
        finally:
            if schritte:
                self.merke_ruecknahme("Umbenennen", schritte)
        blick.merke_auswahl = [n.get_uri() for _, n in plan]
        blick.uhr.start(30)
        return ""

    @pyqtProperty("QVariant", constant=True)
    def vorlagen(self):
        p = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_TEMPLATES)
        if not p or Path(p) == Path.home() or not os.path.isdir(p):
            return []
        return [{"name": dateiarbeit.teile(e.name)[0], "pfad": e.path, "datei": e.name} for e in sorted(os.scandir(p), key=lambda e: ordnung(e.name)) if e.is_file() and e.name[0] != "."]

    @pyqtSlot(QObject, str, str)
    def neu(self, blick, art, vorlage):
        try:
            if art == "ordner":
                f = dateiarbeit.neuer_ordner(blick.uri_)
            else:
                f = dateiarbeit.neue_datei(blick.uri_, art, vorlage or None)
        except GLib.Error as e:
            self.meldung.emit(dateiarbeit.klartext(e), False)
            return
        self.merke_ruecknahme("Neu anlegen", [("weg", f, None)])
        blick.merke_auswahl, blick.merke_umbenennen = [f.get_uri()], True
        blick.uhr.start(30)

    # ---- Auskunft über eine Datei
    @pyqtSlot(str)
    def frageNach(self, uri):
        def arbeit():
            f = Gio.File.new_for_uri(uri)
            try:
                i = f.query_info(FELDER + ",unix::mode,owner::user,time::created", 0, None)
            except GLib.Error:
                return
            z = self.zeile(f, i)
            pfad = f.get_path() or ""
            aus = {"name": anzeigename(uri) if uri == Gio.File.new_for_path(str(Path.home())).get_uri() else z["name"], "typ": z["typ"], "zeit": z["zeit"], "umfang": z["umfang"], "gruppe": z["gruppe"], "endung": z["endung"], "ordner": z["ordner"], "farbe": z["farbe"],
                   "zeichen": z["zeichen"], "ort": anzeigename(f.get_parent().get_uri()) if f.get_parent() else "", "pfad": pfad or uri, "mime": z["mime"], "vorschau": "", "text": "", "masse": "", "inhalt": [],
                   "modus": i.get_attribute_uint32("unix::mode") & 0o7777, "etiketten": ", ".join(self.lies_etiketten(f)), "darf": pfad != "" and os.stat(pfad).st_uid == os.getuid() if pfad and os.path.exists(pfad) else False,
                   "startbar": bool(i.get_attribute_uint32("unix::mode") & 0o100), "besitzer": i.get_attribute_string("owner::user") or "", "voll": True,
                   "typname": Gio.content_type_get_description(z["mime"]) if z["mime"] else "", "alt": dateiarbeit.alter_platz(i).encode("utf-8", "surrogateescape").decode("utf-8", "replace")}
            if pfad and not z["ordner"]:
                v = dateibilder.vorschau(uri, pfad, z["sek"], z["mime"])
                aus["vorschau"] = QUrl.fromLocalFile(v).toString() + f"?{z['sek']}" if v else ""
                if z["gruppe"] == "bild":
                    g = bildkasten.masse(pfad)
                    aus["masse"] = f"{g[0]} × {g[1]} Punkte" if g else ""
                elif z["gruppe"] in ("text", "code") or z["mime"].startswith("text/"):
                    try:
                        with open(pfad, "rb") as d:
                            roh = d.read(6000)
                        aus["text"] = "" if b"\0" in roh else roh.decode("utf-8", "replace")
                    except OSError:
                        pass
            self.rufe(lambda: self.auskunftDa.emit(uri, aus))
            if pfad and z["ordner"]:
                aus = {**aus, "inhalt": [QUrl.fromLocalFile(b).toString() for b in dateibilder.ordnerinhalt(pfad)]}
                n = byte = 0
                ende = time.monotonic() + 8
                for wo, ordner, dateien in os.walk(pfad):
                    n += len(ordner) + len(dateien)
                    for d in dateien:
                        try:
                            byte += os.lstat(os.path.join(wo, d)).st_size
                        except OSError:
                            pass
                    if time.monotonic() > ende:
                        break
                mehr = "mehr als " if time.monotonic() > ende else ""
                aus.update(umfang=mehr + groesse(byte), masse=mehr + zahl(n, "Element", "Elemente") if n else "Leer")
                self.rufe(lambda: self.auskunftDa.emit(uri, aus))
        gib(self.leser, arbeit)

    @pyqtSlot(str, bool)
    def startbar(self, uri, an):
        p = lokal(uri)
        try:
            m = os.stat(p).st_mode
            os.chmod(p, m | 0o100 if an else m & ~0o111)
        except OSError as e:
            self.meldung.emit(e.strerror, False)

    # ---- Werkzeuge für Experten
    @pyqtSlot(int, int, result=str)
    def tastenname(self, taste, dazu):
        """Der Name einer gedrückten Taste, wie ihn QML für Tastenkürzel braucht: „Ctrl+Shift+D“."""
        art = Qt.KeyboardModifier(dazu) & ~Qt.KeyboardModifier.KeypadModifier
        return QKeySequence(QKeyCombination(art, Qt.Key(taste))).toString(QKeySequence.SequenceFormat.PortableText)

    @pyqtSlot(str, result=str)
    def etikettenVon(self, uri):
        return ", ".join(self.lies_etiketten(Gio.File.new_for_uri(uri)))

    pruefsummeDa = pyqtSignal(str, "QVariant")
    ausgabe = pyqtSignal(str)
    befehlGeaendert = pyqtSignal()

    @staticmethod
    def etikettfarbe(name):
        farben = list(ORDNERFARBEN.values())
        return farben[sum(name.encode()) % (len(farben) - 1)]

    def lies_etiketten(self, f):
        """Etiketten liegen wie bei Dolphin im erweiterten Attribut user.xdg.tags und bleiben so auch beim Verschieben an der Datei."""
        if not self.e["bastler"] or not f.get_path():
            return self.e["etiketten"].get(f.get_uri(), []) if self.e["bastler"] else []
        try:
            namen = [n for n in os.getxattr(f.get_path(), "user.xdg.tags").decode("utf-8", "replace").split(",") if n]
        except OSError:
            return self.e["etiketten"].get(f.get_uri(), [])
        if namen != self.e["etiketten"].get(f.get_uri()):
            self.rufe(lambda: self.merke_etiketten(f.get_uri(), namen))
        return namen

    def merke_etiketten(self, uri, namen):
        if namen:
            self.e["etiketten"][uri] = namen
        else:
            self.e["etiketten"].pop(uri, None)
        self.speichern.start()
        self.orteGeaendert.emit()

    @pyqtSlot("QVariantList", str)
    def etikettiere(self, uris, text):
        namen = list(dict.fromkeys(n for t in text.split(",") if (n := t.strip())))
        for u in uris:
            p = lokal(u)
            try:
                if p and namen:
                    os.setxattr(p, "user.xdg.tags", ",".join(namen).encode())
                elif p:
                    os.removexattr(p, "user.xdg.tags")
            except OSError:
                pass            # Das Dateisystem kennt keine Attribute; dann merkt es sich nur Rastona.
            self.merke_etiketten(u, namen)
        for b in self.blicke:
            b.neuLaden()

    @pyqtSlot(str)
    def pruefsumme(self, uri):
        def arbeit():
            try:
                erg = dateiwerkzeuge.pruefsummen(lokal(uri))
            except OSError as e:
                erg = {"fehler": e.strerror}
            self.rufe(lambda: self.pruefsummeDa.emit(uri, erg))
        gib(self.leser, arbeit)

    @pyqtSlot(str, int, bool)
    def setzeRechte(self, uri, modus, rekursiv):
        def arbeit():
            try:
                dateiwerkzeuge.setze_rechte(lokal(uri), modus, rekursiv)
            except OSError as e:
                self.rufe(lambda t=e.strerror: self.meldung.emit(t, False))
            self.rufe(lambda: [b.neuLaden() for b in self.blicke])
            self.rufe(lambda: self.frageNach(uri))
        gib(self.leser, arbeit)

    @pyqtSlot(QObject, QObject)
    def vergleiche(self, a, b):
        """Markiert in beiden Hälften, was dort neuer ist oder drüben fehlt."""
        try:
            x, y = lokal(a.uri_), lokal(b.uri_)
            hier, dort = set(dateiwerkzeuge.unterschiede(x, y)), set(dateiwerkzeuge.unterschiede(y, x))
        except OSError:
            self.meldung.emit("Vergleichen geht nur mit zwei Ordnern auf diesem Rechner.", False)
            return
        for bl, namen in ((a, hier), (b, dort)):
            bl.waehleMehrere([i for i, z in enumerate(bl.liste_.zeilen) if Gio.File.new_for_uri(z["uri"]).get_basename() in namen], False)
        self.meldung.emit("Beide Ordner sind gleich." if not hier | dort else f"Markiert: links {len(hier)}, rechts {len(dort)} neu oder neuer.", False)

    @pyqtSlot("QVariantList", str)
    def verknuepfe(self, uris, ziel):
        schritte = []
        for u in uris:
            f, z = Gio.File.new_for_uri(u), Gio.File.new_for_uri(ziel)
            n = z.get_child(dateiarbeit.freier_name(z, f.get_basename(), dateiarbeit.art(f) == Gio.FileType.DIRECTORY, "Verknüpfung"))
            try:
                n.make_symbolic_link(f.get_path() or u, None)
                schritte.append(("weg", n, None))
            except GLib.Error as e:
                self.meldung.emit(dateiarbeit.klartext(e), False)
        if schritte:
            self.merke_ruecknahme("Verknüpfen", schritte)
            for b in self.blicke:
                if b.uri_ == ziel:
                    b.merke_auswahl = [n.get_uri() for _, n, _ in schritte]
                    b.uhr.start(30)

    @pyqtSlot(QObject, bool)
    def vertraueGit(self, blick, ja):
        w = dateiwerkzeuge.git_wurzel(lokal(blick.uri_)) if lokal(blick.uri_) else ""
        if w:
            self.setze("gitvertraut", [x for x in self.e["gitvertraut"] if x != w] + ([w] if ja else []))
            for b in self.blicke:
                b.zweig_ = b.gitfremd_ = ""
                for z in b.alle:
                    z["git"] = ""
                b.liste_.male_alles()
                b.standGeaendert.emit()
                b.neuLaden()

    @pyqtSlot(result="QVariantList")
    def ausAblage(self):
        return self.in_ablage()[0]

    @pyqtSlot("QVariantList", str, str, result=str)
    def nachPfad(self, uris, text, was):
        """Kopiert oder verschiebt in einen getippten Ordner."""
        p = os.path.expanduser(text.strip())
        if not os.path.isdir(p):
            return "Diesen Ordner gibt es nicht."
        self.uebertrage(was, uris, Gio.File.new_for_path(os.path.abspath(p)).get_uri())
        return ""

    @pyqtSlot(str)
    def alsVerwalter(self, uri):
        """Öffnet den Ordner mit Verwaltungsrechten; nach dem Passwort fragt das System."""
        if "admin" not in (Gio.Vfs.get_default().get_supported_uri_schemes() or ()):
            self.meldung.emit("Dafür fehlt das Paket gvfs-backends.", False)
            return
        self.neuesFenster.emit("admin://" + GLib.uri_escape_string(lokal(uri), "/", True), [])

    @pyqtSlot("QVariant", "QVariantList", str)
    def fuehreAus(self, aktion, uris, ordner):
        """Eine eigene Aktion aus dem Rechtsklickmenü."""
        a = aktion.toVariant() if isinstance(aktion, QJSValue) else aktion
        wo = lokal(ordner) or str(Path.home())
        if dateiwerkzeuge.zweimal_gelesen(a.get("befehl", "")):
            self.meldung.emit(f"{a.get('name')}: {ZWEIMAL}", False)
            return
        text = dateiwerkzeuge.befehl(a.get("befehl", ""), [lokal(u) for u in uris if lokal(u)], wo)

        def arbeit():
            e = subprocess.run(text, cwd=wo, capture_output=True, text=True, errors="replace")
            if e.returncode:
                t = (e.stderr or e.stdout).strip().split("\n")[-1][:200] or f"Ende mit Fehler {e.returncode}"
                self.rufe(lambda: self.meldung.emit(f"{a.get('name')}: {t}", False))
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtProperty(bool, notify=befehlGeaendert)
    def befehlLaeuft(self):
        return self.lauf_befehl is not None

    @pyqtSlot(QObject, str)
    def befehl(self, blick, text):
        """Die Befehlszeile unter den Dateien. „cd“ wechselt den gezeigten Ordner."""
        if self.lauf_befehl or not text.strip():
            return
        wo = lokal(blick.uri_) or str(Path.home())
        self.ausgabe.emit(f"$ {text}\n")
        if m := re.fullmatch(r"\s*cd(?:\s+(.*?))?\s*", text):
            ziel = (m[1] or "~").strip("'\"")
            if fehler := blick.geheZuText(os.path.normpath(os.path.join(wo, os.path.expanduser(ziel)))):
                self.ausgabe.emit(fehler + "\n")
            return
        if dateiwerkzeuge.zweimal_gelesen(text, True):
            self.ausgabe.emit(ZWEIMAL + "\n")
            return
        fertig = dateiwerkzeuge.befehl(text, [lokal(u) for u in blick.uris if lokal(u)], wo, True)
        try:
            p = subprocess.Popen(fertig, cwd=wo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as e:
            self.ausgabe.emit(e.strerror + "\n")
            return
        self.lauf_befehl = p
        self.befehlGeaendert.emit()

        def ende(code):
            self.lauf_befehl = None
            self.befehlGeaendert.emit()
            if code:
                self.ausgabe.emit(f"Ende mit Fehler {code}\n")

        def lies():
            while roh := os.read(p.stdout.fileno(), 8192):
                t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", roh.decode("utf-8", "replace"))
                self.rufe(lambda t=t: self.ausgabe.emit(t))
                time.sleep(.02)         # sonst überschwemmt ein gesprächiger Befehl die Oberfläche
            code = p.wait()
            self.rufe(lambda: ende(code))
        threading.Thread(target=lies, daemon=True).start()

    @pyqtSlot()
    def stoppeBefehl(self):
        if self.lauf_befehl:
            os.killpg(self.lauf_befehl.pid, signal.SIGTERM)

    @pyqtSlot(str, result="QVariant")
    def elternspalten(self, uri):
        """Für die Spaltenansicht: die drei Ordner darüber mit ihren Unterordnern; „an“ liegt auf dem Weg hierher."""
        aus, f = [], Gio.File.new_for_uri(uri)
        if not f.get_path():
            return []
        while (e := f.get_parent()) and len(aus) < 3:
            try:
                namen = [x.name for x in os.scandir(e.get_path()) if x.is_dir() and (x.name[0] != "." or self.e["versteckte"] or x.path == f.get_path())]
            except OSError:
                break
            aus.insert(0, {"uri": e.get_uri(), "zeilen": [{"name": n, "uri": (k := e.get_child(n)).get_uri(), "an": k.equal(f), "farbe": (self.orte.get(k.get_uri()) or ("", "", ""))[2]}
                                                          for n in sorted(namen, key=ordnung)[:2000]]})
            f = e
        return aus

    @pyqtSlot("QVariantList")
    def merkeReiter(self, uris):
        self.setze("reiter", list(uris))

    # ---- Bilder für QML
    @pyqtSlot(str, result=str)
    def symbol(self, name):
        """Symbol eines Programms als Bilddatei."""
        return dateibilder.programmbild(name)

    @pyqtSlot(result=str)
    def letzterPlatz(self):
        from . import fensterplatz
        r = None if self.fenster else fensterplatz.letzter("rastona-dateien")
        n = self.app.devicePixelRatio()
        return json.dumps(r and [round(v / n) for v in r])

    @pyqtSlot(QObject)
    def verklinge(self, fenster):
        """Beim Schließen vergeht das Fenster weich. Von hier aus ohne Lücke: Rastona selbst erführe davon erst, wenn es schon weg ist."""
        self.gleiter.verklinge(int(fenster.winId()), True)

    @pyqtSlot(int)
    def fensterzahl(self, n):
        """Das Programm endet mit dem letzten Fenster, aber nie mitten in einem Vorgang."""
        self.fenster = n
        self.pruefe_ende()

    def pruefe_ende(self):
        if self.fenster or self.schluss_gesperrt:
            return
        if not self.auftraege_:
            QTimer.singleShot(gleiten.AUSKLANG, lambda: self.fenster or self.auftraege_ or self.schluss_gesperrt or self.app.quit())
        elif any(z["frage"] for z in self.auftraege_):
            self.neuesFenster.emit(START, [])

    @pyqtSlot(str)
    def fensterFuer(self, uri):
        self.neuesFenster.emit(uri, [])

    @pyqtSlot(result=str)
    def startort(self):
        o = self.e["startort"]
        return o if o == START or not lokal(o) or os.path.isdir(lokal(o)) else START

    @pyqtSlot(str)
    def merkeStand(self, text):
        self.stand_ = text

    def stand(self):
        """Welche Reiter und Felder jedes Fenster zeigt, als JSON."""
        self.stand_ = "{}"
        self.standGefragt.emit()
        return self.stand_

    def aus_setup(self, id, marke):
        """Öffnet ein Fenster so, wie ein Setup es sich gemerkt hat. Fehlt ein Ordner inzwischen, steht dort die Startseite."""
        f = setups.eintrag(id, marke)
        if not f or f["art"] != "dateien":
            return
        nr = 0

        def lauf(b):
            nonlocal nr
            if "teil" in b:
                return {**b, "a": lauf(b["a"]), "b": lauf(b["b"])}
            if b["art"] == "konsole":
                nr += 1
                return {"art": "konsole", "nr": nr - 1}
            if b["art"] == "ordner":
                weg = b["uri"].startswith("file:") and not os.path.isdir(lokal(b["uri"])) or b["uri"].startswith("admin:")
                return {"art": "ordner", "uri": START if weg else b["uri"]}
            return b
        self.fensterAusSetup.emit(json.dumps({"id": id, "marke": marke, "reiter": [lauf(b) for b in f["reiter"]], "aktuell": f["aktuell"]}))

    def oeffne_orte(self, uris, waehle=()):
        if not uris and waehle:
            uris = [Gio.File.new_for_uri(waehle[0]).get_parent().get_uri()]
        if not uris and self.e["wiederoeffnen"] and self.e["reiter"] and not self.blicke:
            uris = [u for u in self.e["reiter"] if isinstance(u, str) and (not lokal(u) or os.path.isdir(lokal(u)))]
        self.neuesFenster.emit(uris[0] if uris else self.startort(), list(uris[1:]))
        if waehle and self.blicke:
            self.blicke[-1].merke_auswahl = list(waehle)

    beschaeftigt = pyqtProperty(bool, lambda s: bool(s.auftraege_), notify=auftraegeGeaendert)


def adressen(a):
    """Befehlszeile -> Adressen; eine Datei öffnet ihren Ordner und wird dort markiert."""
    orte, waehle = [], []
    zeige = a[:1] == ["--zeige"]
    for x in a[zeige:]:
        f = Gio.File.new_for_uri(x) if re.match(r"[a-z][a-z0-9+.-]*:", x) else Gio.File.new_for_path(os.path.abspath(x))
        if zeige or f.get_path() and f.query_file_type(Gio.FileQueryInfoFlags.NONE, None) == Gio.FileType.REGULAR:
            waehle.append(f.get_uri())
        else:
            orte.append(f.get_uri() if not x.startswith("rastona:") else x)
    return orte, waehle


def main(a):
    mische = a[1:] if a[:1] == ["--mische"] else None        # Auftrag vom Terminal, siehe gaeste.py
    setup = a[1:] if a[:1] == ["--setup"] and len(a) == 3 else None
    orte, waehle = adressen(a) if mische is None and setup is None else ([], [])
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    auftrag = ("Oeffne", GLib.Variant("(asas)", (orte, waehle))) if mische is None and setup is None else ("Tue", GLib.Variant("(sas)", ("setup", setup) if setup else ("mische", mische)))
    try:
        bus.call_sync(BUSNAME, BUSPFAD, BUSNAME, *auftrag, None, Gio.DBusCallFlags.NO_AUTO_START, 5000)
        return 0            # läuft schon und macht dort ein Fenster auf
    except GLib.Error:
        pass
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_")]:
        if v != "QT_QPA_PLATFORM":
            del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-dateien"])
    bilder.ohne_grafikkarte()
    # Programme, die von hier aus starten, sollen diese Angaben nicht erben.
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE", "PYTHONPATH", "PYTHONNOUSERSITE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-dateien")
    app.setDesktopFileName("rastona-dateien")
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGTERM, lambda *_: app.exit(0))      # quit() fragte erst alle Fenster, und eines mit Gästen sagt nicht sofort ja
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    puls = QTimer(interval=1000)
    puls.timeout.connect(lambda: None)
    puls.start()
    QIcon.setThemeName(design.programmdesign(skins.fertig(next((s for s in skins.alle_skins() if s["id"] == einstellungen.Einstellungen()["skin"]), skins.alle_skins()[-1]), {}))[1])
    quelle = dateibilder.Dateibilder()
    symbol = QPixmap.fromImage(quelle.requestImage("ordner/ganz/3b7ff0", QImage(128, 128, QImage.Format.Format_ARGB32).size())[0])
    app.setWindowIcon(QIcon(symbol))
    d = Dateien(app, quelle)
    schrift = app.font()
    schrift.setFamily(d.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", quelle)
    maschine.addImageProvider("fremd", dateibilder.Fremdbilder())
    maschine.rootContext().setContextProperty("D", d)
    g = gaeste.Gaeste(app)
    maschine.rootContext().setContextProperty("G", g)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/dateien/Dateien.qml")))
    if not maschine.rootObjects():
        return 3

    def ruf(_b, _s, _o, _i, name, werte, antwort):
        if name == "Stand":
            antwort.return_value(GLib.Variant("(s)", (d.stand(),)))
            return
        antwort.return_value(None)
        w = werte.unpack()
        QTimer.singleShot(0, lambda: d.aus_setup(*w[1]) if name == "Tue" and w[0] == "setup" and len(w[1]) == 2 else (g.ruf if name == "Tue" else d.oeffne_orte)(*w))
    bus.register_object(BUSPFAD, Gio.DBusNodeInfo.new_for_xml(BUSXML).interfaces[0], ruf, None, None)
    Gio.bus_own_name_on_connection(bus, BUSNAME, Gio.BusNameOwnerFlags.NONE, None, None)
    if setup:
        d.aus_setup(*setup)
        if not d.fenster:
            d.oeffne_orte([])
    elif mische is None:
        d.oeffne_orte(orte, waehle)
    else:
        g.ruf("mische", mische)
    code = app.exec()
    if d.speichern.isActive():
        d.speichere()
    d.leser.shutdown(wait=False, cancel_futures=True)
    d.messer.shutdown(wait=False, cancel_futures=True)
    d.maler.shutdown(wait=False, cancel_futures=True)
    os._exit(code)          # laufende Hintergrundfäden halten das Ende sonst auf
