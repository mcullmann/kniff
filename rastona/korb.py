"""Der Papierkorb in der Leiste: Ist etwas darin? Öffnen, leeren, Dateien hineinwerfen."""
import os
from pathlib import Path

from gi.repository import Gio, GLib
from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import dateiarbeit, messen


def besondere_ordner():
    """„Dokumente“, „Bilder“ und die anderen festen Ordner der Person."""
    arten = (getattr(GLib.UserDirectory, a) for a in dir(GLib.UserDirectory) if a.startswith("DIRECTORY_"))
    return [d for d in map(GLib.get_user_special_dir, arten) if d]


class Still:
    """Fragt niemanden: Was nicht geht, bleibt liegen und steht hinterher mit seinem Grund in „nicht“."""
    def __init__(self, *was, **mehr):
        super().__init__(*was, frage=self.beantworte, **mehr)
        self.nicht = []

    def beantworte(self, _auftrag, daten):
        grund = "Hier gibt es keinen Papierkorb. Lösche es in „Dateien“." if daten["art"] == "endgueltig" else daten.get("text", "")
        self.nicht.append(f"{daten.get('name', '')}: {grund}")
        self.antworte("weiter")


class Wurf(Still, dateiarbeit.Auftrag):
    """Wirft Dateien weg, aber nichts, was der Rechner oder die Person dringend braucht."""
    def __init__(self, adressen, **mehr):
        super().__init__("papierkorb", adressen, **mehr)

    def _papierkorb(self, q):
        pfad = q.get_path()
        grund = messen.gesperrt(pfad, besondere_ordner()) if pfad else "Das liegt nicht auf diesem Rechner."
        if grund:
            self.nicht.append(f"{q.get_basename() or q.get_uri()}: {grund}")
        else:
            super()._papierkorb(q)


class Zurueck(Still, dateiarbeit.Zuruecknehmen):
    pass


class Korb(QObject):
    geaendert = pyqtSignal()
    ergebnis = pyqtSignal(object)       # aus dem Hintergrundfaden

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.auftraege = set()
        self.ergebnis.connect(self.fertig)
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
            print("rastona: Papierkorb:", f.message)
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
            print("rastona: Papierkorb:", f.message)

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

    @pyqtSlot("QStringList")
    def wirf(self, adressen):
        self.starte(Wurf(adressen, fertig=self.ergebnis.emit))

    def starte(self, auftrag):
        self.auftraege.add(auftrag)
        auftrag.start()

    def fertig(self, a):
        """Ein Auftrag ist zu Ende; hier wieder im Faden der Oberfläche."""
        self.auftraege.discard(a)
        self.uhr.start()
        nicht = "\n".join(a.nicht[:3]) + (f"\nund {len(a.nicht) - 3} weitere" if len(a.nicht) > 3 else "")
        if isinstance(a, Zurueck):
            if nicht or a.fehler:
                self.k.selbstmeldung("Papierkorb", "Nicht alles kam zurück.\n" + (nicht or a.fehler))
            return
        if a.zurueck:
            weg = [f.get_basename() for _, f, _ in a.zurueck]
            text = f"„{weg[0]}“ liegt jetzt im Papierkorb." if len(weg) == 1 else f"{len(weg)} Dinge liegen jetzt im Papierkorb."
            self.k.selbstmeldung("Papierkorb", text + ("\nNicht weggeworfen:\n" + nicht if nicht else ""), "Zurückholen",
                                 lambda: self.starte(Zurueck(a.zurueck, fertig=self.ergebnis.emit)), ueberall=False)
        elif nicht or a.fehler:
            self.k.selbstmeldung("Papierkorb", nicht or a.fehler)
