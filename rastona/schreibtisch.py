"""Was man mit den Dateien auf dem Schreibtisch tun kann: umbenennen, kopieren, einfügen, wegwerfen."""
from pathlib import Path

from PyQt6.QtCore import QMimeData, QObject, QTimer, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QClipboard, QGuiApplication

from gi.repository import Gio, GLib

from . import dateiarbeit

ART = "x-special/gnome-copied-files"


class Schreibtisch(QObject):
    fertig = pyqtSignal(str)

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.auftraege = set()
        self.fertig.connect(self.melde)

    def melde(self, fehler):
        if fehler:
            self.k.selbstmeldung("Das hat nicht geklappt", fehler)

    @property
    def ordner(self):
        o = self.k.schreibtischordner
        return Path(o).as_uri() if o and Path(o).is_dir() else ""

    @pyqtSlot(str)
    def umbenennen(self, pfad):
        """Fragt nach dem neuen Namen. Bei einem Starter ändert sich der Dateiname, nicht der Name des Programms."""
        def da(code, aus, _f):
            name = aus.rstrip("\n")
            if code == 0 and name and name != Path(pfad).name:
                self.melde(dateiarbeit.umbenennen(Path(pfad).as_uri(), name)[1])
        self.k.befehle.los(["zenity", "--entry", "--title=Umbenennen", "--text=Neuer Name:", f"--entry-text={Path(pfad).name}"], da)

    @pyqtSlot(str)
    def wegwerfen(self, pfad):
        try:
            Gio.File.new_for_path(pfad).trash(None)
        except GLib.Error as f:
            self.melde(f.message)

    @pyqtSlot(str, bool)
    def kopiere(self, pfad, schneiden):
        uri = Path(pfad).as_uri()
        m = QMimeData()
        m.setUrls([QUrl(uri)])
        m.setText(pfad)
        m.setData(ART, f"{'cut' if schneiden else 'copy'}\n{uri}".encode())
        m.setData("application/x-kde-cutselection", b"1" if schneiden else b"0")
        QGuiApplication.clipboard().setMimeData(m, QClipboard.Mode.Clipboard)

    def in_ablage(self):
        m = QGuiApplication.clipboard().mimeData()
        if m is None:
            return [], False
        zeilen = bytes(m.data(ART)).decode("utf-8", "replace").strip("\0\n").split("\n")
        if zeilen[0] in ("cut", "copy"):
            return [z.strip() for z in zeilen[1:] if z.strip()], zeilen[0] == "cut"
        return [bytes(u.toEncoded()).decode() for u in m.urls() if u.isLocalFile()], bytes(m.data("application/x-kde-cutselection")) == b"1"

    @pyqtSlot(result=bool)
    def kannEinfuegen(self):
        return bool(self.ordner and self.in_ablage()[0])

    @pyqtSlot(result=bool)
    def gibtEs(self):
        return bool(self.ordner)

    @pyqtSlot()
    def einfuegen(self):
        uris, schneiden = self.in_ablage()
        if not uris or not self.ordner:
            return

        def ende(a):
            self.auftraege.discard(a)
            self.fertig.emit(a.fehler)
        # Gibt es den Namen schon, bleiben beide Dateien. Bei jedem anderen Hindernis hört der Vorgang auf und meldet es.
        def frage(a, daten):
            if daten["art"] in ("doppelt", "ordner", "verschieden"):
                a.antworte("beide")
            else:
                a.fehler = str(daten.get("text") or daten.get("fehler") or "Eine Datei ließ sich nicht übertragen.")
                a.brich_ab()
        a = dateiarbeit.Auftrag("verschieben" if schneiden else "kopieren", uris, self.ordner, frage=frage, fertig=ende)
        self.auftraege.add(a)
        a.start()
        if schneiden:
            QTimer.singleShot(0, QGuiApplication.clipboard().clear)

    @pyqtSlot()
    def neuerOrdner(self):
        try:
            n = dateiarbeit.neuer_ordner(self.ordner)
        except GLib.Error as f:
            self.melde(f.message)
            return
        self.umbenennen(n.get_path())
