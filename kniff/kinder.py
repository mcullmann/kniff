"""Bildschirmzeit in der Oberfläche: Anzeige für das Kind, Einstellungen für Eltern. Als „Kinder“ in QML.

Gezählt und durchgesetzt wird im Dienst (kinderzeit.py). Hier wird nur gelesen; jede Änderung geht über die Passwortfrage des Systems.
"""
import json
import os
import pwd
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from . import kinderzeit

HELFER = Path("/usr/share/kniff/kinderzeit")      # nur diesen Pfad kennt die Passwortfrage (paket/*.policy)
VORSCHLAG = {"an": False, "minuten": [60] * 5 + [120] * 2, "schlaf": [["20:00", "07:00"]] * 4 + [["21:00", "08:00"]] * 2 + [["20:00", "07:00"]]}


class Kinder(QObject):
    kontenGeaendert = pyqtSignal()
    standGeaendert = pyqtSignal()
    meldungGeaendert = pyqtSignal()

    def __init__(self, kern):
        super().__init__(kern)
        self.k = kern
        self.konten_, self.staende_, self.marke = "[]", {}, 0
        self.meldung_, self.wartet_ = "", False
        self.gewarnt = 10 ** 6
        self.uhr = QTimer(self, interval=5000)
        self.uhr.timeout.connect(self.lies_stand)

    def start(self):
        self.lies()
        self.uhr.start()

    # ---- Lesen
    @pyqtSlot()
    def lies(self):
        """Alle Personen mit ihren Regeln; geschieht beim Öffnen der Seite und nach jeder Änderung."""
        regeln, aus = kinderzeit.lies_regeln(), []
        for p in pwd.getpwall():
            if 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(("nologin", "false")):
                aus.append({"name": p.pw_name, "voll": p.pw_gecos.split(",")[0] or p.pw_name, "uid": p.pw_uid, "geht": kinderzeit.begrenzbar(p),
                            "du": p.pw_uid == os.getuid(), "regel": regeln.get(p.pw_name, VORSCHLAG)})
        neu = json.dumps(sorted(aus, key=lambda k: k["voll"].casefold()), ensure_ascii=False)
        if neu != self.konten_:
            self.konten_ = neu
            self.kontenGeaendert.emit()
        self.lies_stand()

    def lies_stand(self):
        neu = {}
        try:
            dateien = [d for d in kinderzeit.LAUF.iterdir() if d.suffix == ".json" and d.stem.isdecimal()]
        except OSError:
            dateien = []
        for d in dateien:
            s = kinderzeit.lies_json(d)
            if "rest" in s and isinstance(s.get("name"), str):
                neu[s["name"]] = {**s, "text": "" if s["rest"] is None else kinderzeit.dauer(s["rest"]), "benutzttext": kinderzeit.dauer(s["benutzt"] // 60 * 60), "uid": int(d.stem)}
        if neu != self.staende_:
            self.staende_ = neu
            self.standGeaendert.emit()
            self.warne()

    def warne(self):
        s = self.eigen
        if not s or s["rest"] is None:
            self.gewarnt = 10 ** 6
            return
        stufe = 0 if s["rest"] <= 0 else min((w for w in kinderzeit.WARNUNGEN if s["rest"] <= w * 60), default=10 ** 6)
        if stufe < self.gewarnt:
            self.k.selbstmeldung(*kinderzeit.worte(s), "15 Minuten mehr", lambda: self.mehr(s["name"], 15), ueberall=False, wichtig=stufe <= 5)
        self.gewarnt = stufe

    def nochmal(self):
        """Nach dem Entsperren steht die Warnung wieder da, mit dem Knopf für die Eltern."""
        self.gewarnt = 10 ** 6
        self.warne()

    @pyqtProperty(str, notify=kontenGeaendert)
    def konten(self):
        return self.konten_

    @pyqtProperty("QVariant", notify=standGeaendert)
    def staende(self):
        return self.staende_

    @pyqtProperty("QVariant", notify=standGeaendert)
    def eigen(self):
        """Der eigene Stand; leer, wenn für diese Person keine Grenze gilt."""
        return next((s for s in self.staende_.values() if s["uid"] == os.getuid()), {})

    @pyqtProperty(str, notify=meldungGeaendert)
    def meldung(self):
        return self.meldung_

    @pyqtProperty(bool, notify=meldungGeaendert)
    def wartet(self):
        return self.wartet_

    @pyqtSlot()
    def anlegen(self):
        """Neue Konten legt das Programm der Distribution an; dort tippt man auch das Passwort des Kindes ein."""
        a = self.k.auskunft
        werkzeug = a.werkzeug("konten")
        if werkzeug:
            a.werkzeug_oeffnen(werkzeug[0]["id"])
        else:
            self.meldung_ = "Hier fehlt ein Programm für Konten. Im Terminal geht es mit: sudo adduser NAME"
            self.meldungGeaendert.emit()

    # ---- Ändern, immer mit Passwort
    def los(self, *was):
        if self.wartet_:
            return

        def da(code, _aus, fehl):
            self.wartet_ = False
            # 126: Fenster geschlossen oder falsches Passwort, 127: niemand da, der nach dem Passwort fragen kann
            self.meldung_ = "" if code == 0 else "Ohne das Passwort eines Elternteils ändert sich nichts." if code == 126 else \
                "Die Passwortfrage ist nicht verfügbar. Im Terminal geht es mit: sudo kniff kinderzeit" if code == 127 else (fehl.strip().splitlines() or ["Das hat nicht geklappt."])[-1][:300]
            self.meldungGeaendert.emit()
            self.lies()
            if code and was[0] == "mehr":
                self.k.selbstmeldung("Keine Zeit nachgelegt", self.meldung_)
        self.wartet_, self.meldung_ = True, ""
        self.meldungGeaendert.emit()
        self.k.befehle.los(["pkexec", str(HELFER), *was], da)

    @pyqtSlot(str)
    def setze(self, regeln):
        self.los("setze", regeln)

    @pyqtSlot(str, int)
    def mehr(self, name, minuten):
        self.los("mehr", name, str(minuten))
