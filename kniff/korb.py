"""Der Papierkorb in der Leiste: Ist etwas darin? Öffnen, leeren, Dateien hineinwerfen."""
import os
from pathlib import Path

from gi.repository import Gio, GLib
from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot


class Korb(QObject):
    geaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.ordner = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Trash/files"
        self.voll_ = False
        self.uhr = QTimer(self, singleShot=True, interval=300)
        self.uhr.timeout.connect(self.sieh_nach)
        # trash:/// umfasst auch Papierkörbe auf anderen Laufwerken, braucht aber gvfs. Sonst zählt der eigene Ordner.
        self.alle = "trash" in (Gio.Vfs.get_default().get_supported_uri_schemes() or ())
        ort = Gio.File.new_for_uri("trash:///") if self.alle else Gio.File.new_for_path(str(self.ordner))
        try:
            self.wache = ort.monitor_directory(Gio.FileMonitorFlags.NONE, None)
            self.wache.connect("changed", lambda *_: self.uhr.start())
        except GLib.Error as f:
            print("kniff: Papierkorb:", f.message)
        self.uhr.start()

    def sieh_nach(self):
        if self.alle:
            Gio.File.new_for_uri("trash:///").query_info_async("trash::item-count", Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_LOW, None, self.gezaehlt)
        else:
            self.setze(self.ordner.is_dir() and any(self.ordner.iterdir()))

    def gezaehlt(self, ort, antwort):
        try:
            self.setze(ort.query_info_finish(antwort).get_attribute_uint32("trash::item-count") > 0)
        except GLib.Error as f:
            print("kniff: Papierkorb:", f.message)

    def setze(self, voll):
        if voll != self.voll_:
            self.voll_ = voll
            self.geaendert.emit()

    voll = pyqtProperty(bool, lambda s: s.voll_, notify=geaendert)

    @pyqtSlot()
    def oeffne(self):
        self.k.klappe_zu()
        try:
            Gio.AppInfo.launch_default_for_uri("trash:///" if self.alle else GLib.filename_to_uri(str(self.ordner)), None)
        except GLib.Error as f:
            self.k.selbstmeldung("Papierkorb", f"Er lässt sich nicht öffnen: {f.message}")

    @pyqtSlot()
    def leere(self):
        if not self.alle:       # Ohne gvfs meldet gio Erfolg und tut nichts.
            self.k.selbstmeldung("Papierkorb", "Zum Leeren fehlt das Paket „gvfs“. Du kannst den Papierkorb öffnen und die Dateien dort löschen.")
            return
        def da(code, _aus, fehler):
            if code:
                self.k.selbstmeldung("Papierkorb", "Das Leeren hat nicht geklappt. " + fehler.strip()[:200])
            self.uhr.start()
        self.k.befehle.los(["gio", "trash", "--empty"], da)

    @pyqtSlot("QStringList", result=bool)
    def wirf(self, adressen):
        fehler = []
        for a in adressen:
            f = Gio.File.new_for_uri(a)
            try:
                f.trash(None)
            except GLib.Error as e:
                fehler.append(f"{f.get_basename()}: {e.message}")
        if fehler:
            self.k.selbstmeldung("Papierkorb", "Nicht alles ließ sich wegwerfen.\n" + "\n".join(fehler[:3]))
        self.uhr.start()
        return len(fehler) < len(adressen)
