"""Achtet auf den Ordner Downloads: Kommt dort ein Windows-Programm an, bietet Rastona seine Hilfe an."""
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer
from gi.repository import Gio, GLib

from . import windows


class Downloads(QObject):
    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.wartet, self.gemeldet = {}, {}     # Pfad -> Größe beim letzten Blick; Pfad -> Stand, zu dem es schon eine Meldung gab
        self.uhr = QTimer(self, interval=700)
        self.uhr.timeout.connect(self.sieh_nach)
        o = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        self.wache = None
        if o and Path(o).is_dir() and Path(o) != Path.home():
            try:
                self.wache = Gio.File.new_for_path(o).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                self.wache.connect("changed", self.neu)
            except GLib.Error as f:
                print("rastona: Downloads:", f.message)

    def neu(self, _wache, datei, ziel, was):
        if was == Gio.FileMonitorEvent.DELETED:
            return
        for f in (datei, ziel):
            p = f.get_path() if f else None
            if p and p.lower().endswith(windows.ENDUNGEN) and self.k.regelung("windows.hinweis"):
                self.wartet[p] = -1
                self.uhr.start()

    @staticmethod
    def stand(p):
        try:
            s = Path(p).stat()
            return s.st_size, s.st_mtime_ns
        except OSError:
            return None

    def sieh_nach(self):
        """Erst melden, wenn die Datei zweimal gleich groß war; vorher lädt der Browser noch."""
        for p, vorher in list(self.wartet.items()):
            jetzt = self.stand(p)
            if jetzt is not None and jetzt != vorher:
                self.wartet[p] = jetzt
                continue
            del self.wartet[p]
            if jetzt is None or self.gemeldet.get(p) == jetzt or not windows.ist_fertig_geladen(p):
                continue
            self.gemeldet[p] = jetzt
            self.k.selbstmeldung("Windows-Programm geladen", f"„{Path(p).name}“ ist für Windows gemacht. Rastona zeigt dir Schritt für Schritt, wie du es hier öffnest.",
                                 "Öffnen", lambda p=p: self.k.starte_rastona("windows", p), "rastona-windows")
        if not self.wartet:
            self.uhr.stop()
