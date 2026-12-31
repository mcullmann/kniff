"""Lernen in der Schule: Wer lernt gerade, was darf die Klasse sehen, und was sieht die Lehrkraft. Der Stand selbst steckt in lernstand.py.

Der Klassenordner kann auf einem Netzlaufwerk liegen, das hängt. Alles, was ihn anfasst, läuft daher in einem eigenen Faden, der Reihe nach.
"""
import base64
import copy
import json
import queue
import threading
from pathlib import Path

from gi.repository import GLib
from PyQt6.QtCore import QBuffer, QIODevice, QObject, pyqtProperty, pyqtSignal, pyqtSlot

from . import lernstand, programme, urkunde

STUMM = {"id": "", "name": "", "tier": "", "zuletzt": ""}


class Schule(QObject):
    geaendert = pyqtSignal()        # Regeln, Liste, wer lernt
    gewaehlt = pyqtSignal()         # Jemand hat sich angemeldet, es kann losgehen.
    fertigGeworden = pyqtSignal(object, object, object)

    def __init__(self, kern, anfang):
        super().__init__(anfang)
        self.k, self.anfang = kern, anfang
        self.von_oben = lernstand.vorgabe()     # legt die Verwaltung fest, dann lässt es sich hier nicht ändern
        self.wer_, self.regeln_, self.liste_, self.fehler_, self.frei_, self.arbeitet = None, {"offen": None, "spiel": True, "pin": "", "name": ""}, [], "", False, 0
        self.bild_ = ""
        self.auftraege = queue.SimpleQueue()
        self.fertigGeworden.connect(self.erledigt)
        threading.Thread(target=self.schaffe, daemon=True).start()

    # ------------------------------------------------------------ Der eigene Faden
    def schaffe(self):
        while True:
            tun, danach = self.auftraege.get()
            try:
                aus, f = tun(), ""
            except ValueError as e:
                aus, f = None, str(e) if type(e) is ValueError else "Eine Datei im Klassenordner ist beschädigt."
            except OSError as e:
                aus, f = None, f"Der Klassenordner lässt sich nicht benutzen: {e.strerror or e}"
            except RecursionError:
                aus, f = None, "Eine Datei im Klassenordner ist beschädigt."
            self.fertigGeworden.emit(danach, aus, f)

    def gib(self, tun, danach=None):
        self.arbeitet += 1
        self.auftraege.put((tun, danach))

    def erledigt(self, danach, aus, f):
        self.arbeitet -= 1
        self.fehler_ = f
        if danach and not f:
            danach(aus)
        self.geaendert.emit()

    # ------------------------------------------------------------ Zustand
    @property
    def ordner(self):
        return self.von_oben or self.k.e["anfang"]["klasse"]

    @property
    def klasse(self):
        return lernstand.Klasse(self.ordner)

    @pyqtProperty(bool, notify=geaendert)
    def an(self):
        return bool(self.ordner)

    @pyqtProperty(str, notify=geaendert)
    def ort(self):
        return self.ordner

    @pyqtProperty(bool, constant=True)
    def fest(self):
        return bool(self.von_oben)

    @pyqtProperty(bool, notify=geaendert)
    def frei(self):
        """Darf hier gerade die Lehrkraft arbeiten?"""
        return self.frei_

    @pyqtProperty(bool, notify=geaendert)
    def gesichert(self):
        return bool(self.regeln_["pin"])

    @pyqtProperty(bool, notify=geaendert)
    def beschaeftigt(self):
        return self.arbeitet > 0

    @pyqtProperty(str, notify=geaendert)
    def fehler(self):
        return self.fehler_

    @pyqtProperty(str, notify=geaendert)
    def wer(self):
        return json.dumps({k: (self.wer_ or STUMM)[k] for k in STUMM})

    @pyqtProperty(str, notify=geaendert)
    def liste(self):
        """Alle Schüler. Wie weit die anderen sind, geht nur die Lehrkraft etwas an."""
        return json.dumps(self.liste_ if self.frei_ else [{k: s[k] for k in ("id", "name", "tier")} for s in self.liste_])

    @pyqtProperty(str, notify=geaendert)
    def offen(self):
        """Freigegebene Kapitel als JSON, null: alle"""
        return json.dumps(self.regeln_["offen"] if self.an else None)

    @pyqtProperty(bool, notify=geaendert)
    def spiel(self):
        return self.regeln_["spiel"]

    @pyqtProperty("QStringList", constant=True)
    def tiere(self):
        return list(lernstand.TIERE)

    # ------------------------------------------------------------ Schüler
    @pyqtSlot()
    def lade(self):
        if not self.an:
            return
        def da(aus):
            self.regeln_, self.liste_ = aus
            self.anfang.geaendert.emit()
        k = self.klasse
        self.gib(lambda: (k.regeln(), k.liste(self.anfang.alles, self.anfang.lohn)), da)

    @pyqtSlot(str)
    def waehle(self, kennung):
        k = self.klasse
        self.gib(lambda: next((s for s in k.schueler() if s["id"] == kennung), None), self.beginne)

    @pyqtSlot(str, str)
    def neu(self, name, tier):
        k = self.klasse
        self.gib(lambda: k.neu(name, tier), self.beginne)
        self.lade()

    def beginne(self, s):
        self.wer_ = s
        self.anfang.geaendert.emit()
        self.geaendert.emit()
        if s:
            self.gewaehlt.emit()

    @pyqtSlot()
    def abmelden(self):
        self.frei_ = False
        self.beginne(None)
        self.lade()     # Der Nächste soll sein Bild finden, auch wenn es eben erst dazugekommen ist.

    def merke(self, neu):
        self.wer_["stand"] = {**self.wer_["stand"], **neu}
        k, s = self.klasse, copy.deepcopy(self.wer_)
        self.gib(lambda: k.merke(s))

    # ------------------------------------------------------------ Lehrkraft
    @pyqtSlot(str)
    def oeffne(self, zahl):
        """Ohne Geheimzahl steht der Bereich jedem offen. Sie hält Neugierige ab, mehr nicht: Die Dateien gehören demselben Konto."""
        if not self.an:
            self.frei_ = True
            self.geaendert.emit()
            return
        k, self.frei_ = self.klasse, False

        def da(stimmt):
            self.frei_ = stimmt
            if stimmt:
                self.lade()
            elif zahl:
                self.fehler_ = "Diese Geheimzahl stimmt nicht."
        self.gib(lambda: k.stimmt(zahl), da)

    @pyqtSlot()
    def zu(self):
        self.frei_ = False
        self.geaendert.emit()

    @pyqtSlot()
    def einschalten(self):
        """Mit einem Ordner im eigenen Konto. Einen anderen wählt, wer mehrere Rechner verbinden will."""
        self.nimm(str(Path(GLib.get_user_data_dir()) / "rastona/klasse"))

    @pyqtSlot()
    def waehleOrdner(self):
        def da(code, aus, _f):
            if code == 0 and aus.strip().startswith("/"):
                self.nimm(aus.rstrip("\n"))
            elif code == 127:
                self.fehler_ = "Dafür fehlt das Programm „zenity“."
                self.geaendert.emit()
        if self.frei_ and not self.fest:
            self.k.befehle.los(["zenity", "--file-selection", "--directory", "--title=Klassenordner wählen"], da)

    def nimm(self, ordner):
        if not self.frei_ or self.fest:
            return
        k = lernstand.Klasse(ordner)

        def da(r):
            if r["pin"]:       # ein Ordner, den schon eine andere Lehrkraft eingerichtet hat
                self.frei_ = False
            self.wer_ = None
            self.k.e["anfang"] = {**self.k.e["anfang"], "klasse": ordner}
            self.k.speichern.start()
            self.lade()
        self.gib(k.setze, da)

    @pyqtSlot()
    def ausschalten(self):
        """Der Ordner bleibt liegen, wie er ist."""
        if self.frei_ and not self.fest:
            self.k.e["anfang"] = {**self.k.e["anfang"], "klasse": ""}
            self.k.speichern.start()
            self.wer_, self.liste_ = None, []
            self.anfang.geaendert.emit()
            self.geaendert.emit()

    def setze(self, **neu):
        if self.frei_ and self.an:
            k = self.klasse

            def da(r):
                self.regeln_ = r
                self.anfang.geaendert.emit()
            self.gib(lambda: k.setze(**neu), da)

    @pyqtSlot(str)
    def setzeZahl(self, zahl):
        self.setze(pin=lernstand.geheimzahl(zahl) if zahl else "")

    @pyqtSlot(bool)
    def setzeSpiel(self, an):
        self.setze(spiel=an)

    @pyqtSlot(str, bool)
    def gibFrei(self, kapitel, an):
        alle = [k["id"] for k in self.anfang.alles["kapitel"]]
        offen = alle if self.regeln_["offen"] is None else self.regeln_["offen"]
        neu = [k for k in alle if (an if k == kapitel else k in offen)]
        self.regeln_["offen"] = None if neu == alle else neu        # sofort, damit zwei schnelle Klicks sich nicht aufheben
        self.setze(offen=self.regeln_["offen"])

    @pyqtSlot(bool)
    def gibAlleFrei(self, an):
        self.regeln_["offen"] = None if an else []
        self.setze(offen=self.regeln_["offen"])

    @pyqtSlot(str)
    def loesche(self, kennung):
        if self.frei_ and self.an:
            k = self.klasse
            self.gib(lambda: k.loesche(kennung), lambda _: self.lade())

    def ablage(self, name):
        """Ein freier Name im Ordner „Dokumente“"""
        o = Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or Path.home())
        o.mkdir(parents=True, exist_ok=True)
        stamm, punkt, endung = name.replace("/", "-").lstrip(".").rpartition(".")
        return next(p for p in (o / f"{stamm}{f' {i}' if i > 1 else ''}{punkt}{endung}" for i in range(1, 10000)) if not p.exists())

    @pyqtSlot()
    def alsTabelle(self):
        if not self.frei_ or not self.an:
            return
        k = self.klasse

        def schreibe():
            datei = self.ablage("Lernstand der Klasse.csv")
            with open(datei, "x", encoding="utf-8", newline="") as d:
                d.write(lernstand.tabelle(k.liste(self.anfang.alles, self.anfang.lohn), self.anfang.alles))
            return datei
        self.gib(schreibe, programme.oeffne)

    # ------------------------------------------------------------ Urkunde
    def angaben(self, kurs, kennung=""):
        """Für den Lernenden selbst oder, mit Kennung, für einen Schüler aus der Liste. Nur, wer es geschafft hat."""
        if kennung and self.frei_:
            s = next((s for s in self.liste_ if s["id"] == kennung), None)
            name, b = (s["name"], s["bilanz"]) if s else ("", None)
        else:
            name, b = self.wer_["name"] if self.wer_ else self.k.nutzer, self.anfang.rechne()
        k = next((k for k in self.anfang.alles["kurse"] if k["id"] == kurs), None)
        if not b or not k or kurs not in b["urkunden"]:
            return None
        return {"name": name, "titel": k["urkunde"], "kapitel": [x["name"] for x in self.anfang.alles["kapitel"] if x["kurs"] == kurs],
                "sterne": b["kurse"][kurs]["sterne"], "moeglich": b["kurse"][kurs]["moeglich"], "spiel": self.anfang.spiel}

    @pyqtProperty(str, notify=geaendert)
    def urkundenbild(self):
        return self.bild_

    @pyqtSlot(str, str)
    def zeigeUrkunde(self, kurs, kennung):
        a, self.bild_ = self.angaben(kurs, kennung), ""
        if a:
            puffer = QBuffer()
            puffer.open(QIODevice.OpenModeFlag.WriteOnly)
            urkunde.als_bild(a, 1400).save(puffer, "PNG")
            self.bild_ = "data:image/png;base64," + base64.b64encode(bytes(puffer.data())).decode()
        self.geaendert.emit()

    @pyqtSlot(str, str)
    def druckeUrkunde(self, kurs, kennung):
        """Als PDF in „Dokumente“ und gleich geöffnet. Gedruckt wird aus dem Programm für PDF-Dateien."""
        if a := self.angaben(kurs, kennung):
            try:
                datei = self.ablage(f"{a['titel']} {a['name']}.pdf")
                urkunde.als_pdf(a, datei)
            except OSError as f:
                self.fehler_ = f"Die Urkunde ließ sich nicht speichern: {f.strerror or f}"
                self.geaendert.emit()
                return
            if not programme.oeffne(datei):
                self.k.selbstmeldung("Urkunde gespeichert", f"Sie liegt in „Dokumente“ und heißt {datei.name}.")
