"""Schublade, Überblick, Fensterpaare, Fensterstapel, Text aus Bild und Diktieren."""
import json
import os
import shutil
import struct
import sys
import time

from PyQt6.QtCore import QObject, QProcess, Qt, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage

from . import bildtext, design, diktat
from .fenster import REITER, platz_in
from .modell import Zeilen
from .selbstordnen import Selbstordner

VORSCHAU = 640      # so breit werden die verkleinerten Fensterbilder höchstens gerechnet


class Ideen(QObject):
    wahlGezeigt = pyqtSignal("QVariant")
    wahlWeg = pyqtSignal()
    diktatGeaendert = pyqtSignal()

    def __init__(self, k):
        super().__init__(k)
        self.k, self.x = k, k.x
        self.x.reiterhoehe = REITER * k.faktor
        self.offene_wahl = None
        self.reiter_ = Zeilen(["id", "lage", "reiter"], self)
        self.x.stapelGeaendert.connect(self.lies_reiter)
        self.x.abgelegt.connect(self.angelegt)
        self.x.geaendert.connect(self.fenster_neu)
        self.x.wache.connect(self.losgelassen)
        self.reiterfenster = {}
        self.wartet = None          # Programm, dessen Fenster in die Schublade soll: (Kennung, vorhandene Fenster, Frist)
        self.wartezeit = QTimer(self, singleShot=True, interval=4000)
        self.wartezeit.timeout.connect(self.nimm_vorhandenes)
        self.gleiter = QTimer(self, interval=15)
        self.gleiter.timeout.connect(self.gleite)
        self.weg, self.herein = [], False
        self.d = {"lage": "fehlt", "prozent": 0, "fehler": "", "modell": "", "aus": False}
        self.lader = None           # lädt gerade eine Spracherkennung herunter
        self.helfer = None          # Spracherkennung, die schon geladen ist oder gerade lädt: (Prozess, Modell, Sprache)
        self.fragen = []            # wer auf Text wartet, der Reihe nach: Der Helfer antwortet in derselben Folge
        self.befehl = False         # die laufende Aufnahme ist ein Befehl an den Rechner (sprachdienst.py), kein Diktat
        self.feierabend = QTimer(self, singleShot=True)
        self.feierabend.timeout.connect(self.helfer_weg)
        QTimer.singleShot(0, self.diktat_neu)
        self.aufnahme = None
        self.ton = b""
        self.ausklang = QTimer(self, singleShot=True, interval=90)
        self.ausklang.timeout.connect(self.taste_los)
        self.taste_unten = False    # wurde das Diktieren mit einer Taste gerufen, die noch gedrückt ist?
        self.fuegt_ein = False      # fertiger Text wartet auf das Loslassen
        self.hoechstens = QTimer(self, singleShot=True)
        self.hoechstens.timeout.connect(self.aufnahme_ende)
        self.x.ordner = Selbstordner(self.x)
        self.x.ordner.regel = k.werk.hat_platz
        self.werte_geaendert()
        k.regelung.werteGeaendert.connect(self.ordnen_geaendert)
        k.regelung.werteGeaendert.connect(self.diktat_neu)
        QTimer.singleShot(0, self.ordnen_geaendert)

    def ordnen_geaendert(self):
        r = self.k.regelung
        if r("fenster.ordnen") and self.x.band:     # beides zugleich geht nicht; das zuletzt Eingeschaltete gilt
            self.k.anpassen("band", "aus")
        self.x.ordner.stelle(r("fenster.ordnen"), r("fenster.ordnen_art"), r("fenster.ordnen_haupt"), r("fenster.ordnen_flaechen"), r("fenster.ordnen_ohne"))

    def werte_geaendert(self):
        """Der Skin oder eine Option hat sich geändert."""
        self.x.setze_luecke(self.k.skin_["werte"]["luecke"] * self.k.faktor)
        band = {"aus": 0, "2": 2, "3": 3}[self.k.skin_["werte"]["band"]]
        if band != self.x.band:
            self.x.band, self.x.bandstand = band, None
            if band and self.x.ordner.an:
                self.k.regelung.setze("fenster.ordnen", False)
            if band:
                self.x.ordne_band()

    def tue(self, aktion):
        """Führt eine Aktion aus, wenn sie zu den Ideen gehört."""
        text = self.x.ordner.tue(aktion)
        if text is not None:
            if text:
                self.k.einblendung.emit("fenster", -1, text)
        elif aktion == "ordnen":
            an = not self.x.ordner.an
            self.k.regelung.setze("fenster.ordnen", an)
            self.k.einblendung.emit("fenster", -1, "Fenster ordnen sich" if an else "Du ordnest selbst")
        elif aktion.partition("-")[0] == "platz":
            self.k.einblendung.emit("fenster", -1, "Erst Ordnen einschalten")
        elif aktion == "ueberblick":
            self.ueberblick()
        elif aktion == "schublade":
            self.schublade()
        elif aktion == "stapeln":
            self.stapeln()
        elif aktion == "entstapeln":
            self.x.nimm_heraus(self.x.ziel())
        elif aktion in ("reiter-vor", "reiter-zurueck"):
            self.x.blaettere(1 if aktion == "reiter-vor" else -1)
        elif aktion == "text":
            self.k.fotografiere("text")
        elif aktion == "diktieren":
            self.diktiere()
        elif aktion in ("sprachsteuerung", "zuhoeren"):
            self.k.sprache.tue(aktion)
        elif self.x.band and aktion in ("links", "rechts", "tausche-links", "tausche-rechts"):
            wo = self.x.band_weiter(1 if aktion.endswith("rechts") else -1, aktion.startswith("tausche"))
            if wo:
                self.k.einblendung.emit("flaeche", -1, f"Fenster {wo[0]} von {wo[1]}")
        else:
            return False
        return True

    # ------------------------------------------------------------ Fenster zur Auswahl zeigen
    def karte(self, n, art="vorschau-"):
        """Alles, was die Auswahl über ein Fenster wissen muss, mit verkleinertem Bild."""
        x, f = self.x, self.x.liste[n]
        name = f"{art}{n}"
        roh = x.bild(n) if x.hier(f) and not f["minimiert"] and self.k.durchsichtig else None
        if roh:
            b, h, daten = roh
            bild = QImage(daten, b, h, b * 4, QImage.Format.Format_RGB32).convertToFormat(QImage.Format.Format_ARGB32)     # füllt das vierte Byte
            bild = bild.scaledToWidth(min(b, VORSCHAU * self.k.faktor), Qt.TransformationMode.SmoothTransformation)
            self.k.bilder.merke(name, bild)
        kennung = self.k.programme.zu_fenster(f)
        symbol = self.k.programme.zeile(kennung)["bild"] if kennung in self.k.programme.alle else f["klasse"] or "?"
        wo = "" if x.hier(f) else f"Fläche {f['flaeche'] + 1}"
        r = x.rahmen(n)
        return {"nr": n, "titel": f["titel"], "symbol": symbol, "vorschau": "eigen:" + name if roh or art == "klein-" and name in self.k.bilder.eigene else "",
                "breite": max(r[2], 1), "hoehe": max(r[3], 1), "wo": "verkleinert" if f["minimiert"] else wo}

    @pyqtSlot("QVariant", result="QVariant")
    def vorschauen(self, fenster):
        """Die Karten für die Vorschau über der Leiste. Ein verkleinertes Fenster zeigt sein letztes Bild."""
        fenster = [int(n) for n in (fenster.toVariant() if hasattr(fenster, "toVariant") else fenster)]
        for name in [n for n in self.k.bilder.eigene if n.startswith("klein-") and int(n[6:]) not in self.x.liste]:
            del self.k.bilder.eigene[name]
        return [self.karte(n, "klein-") for n in fenster if n in self.x.liste][:8]

    def zeige_wahl(self, zweck, titel, rechteck, fenster, jetzt=0, bezug=0):
        self.offene_wahl = (zweck, bezug)
        self.wahlGezeigt.emit({"zweck": zweck, "titel": titel, "rechteck": self.k.rechteck(rechteck),
                               "fenster": [self.karte(n) for n in fenster], "jetzt": min(jetzt, max(len(fenster) - 1, 0))})
        self.k.holeVor("fensterwahl")

    @pyqtSlot()
    def wahl_zu(self):
        if self.offene_wahl:
            self.offene_wahl = None
            self.wahlWeg.emit()
            for name in [n for n in self.k.bilder.eigene if n.startswith("vorschau-")]:
                del self.k.bilder.eigene[name]

    @pyqtSlot(float)
    def gewaehlt(self, nr):
        if not self.offene_wahl:
            return
        n = int(nr)
        zweck, bezug = self.offene_wahl
        self.wahl_zu()
        if n not in self.x.liste:
            return
        if zweck == "partner":
            r = self.x.auf_platz(bezug)
            if r not in ("links", "rechts"):
                return
            if self.x.liste[n]["minimiert"]:
                self.x.aktiviere(n)
            self.x.merke(n)
            schirm = self.x.schirm_von(self.x.rahmen(bezug))
            self.x.setze(n, platz_in({"links": "rechts", "rechts": "links"}[r], self.x.frei(schirm)))
            self.x.verbinde(bezug, n)
            self.x.aktiviere(n)
        elif zweck == "stapel":
            self.x.staple(bezug, n)
        else:
            self.x.aktiviere(n)

    @pyqtSlot(float)
    def schliesse(self, nr):
        self.x.schliesse(int(nr))

    def andere(self, ohne=()):
        """Fenster dieser Fläche: die sichtbaren zuerst, dann die verkleinerten."""
        x = self.x
        s = [n for n in x.sichtbare() if n not in ohne]
        klein = [f["nr"] for f in x.programme() if x.hier(f) and f["minimiert"] and f["nr"] not in ohne and f["nr"] != x.schublade
                 and not x.gruppe(f["nr"])]
        return s + klein

    # ------------------------------------------------------------ Überblick (Win+Tab)
    def ueberblick(self):
        if self.offene_wahl and self.offene_wahl[0] == "ueberblick":
            self.wahl_zu()
            return
        self.wahl_zu()
        x = self.x
        hier = x.sichtbare(alle=True)
        rest = sorted((f["nr"] for f in x.programme() if f["nr"] not in hier), key=lambda n: (not x.hier(x.liste[n]), x.liste[n]["flaeche"]))
        alle = hier + rest
        if not alle:
            self.k.einblendung.emit("fenster", -1, "Kein Fenster offen")
            return
        jetzt = 1 if len(alle) > 1 and alle[0] == x.aktiv else 0
        self.zeige_wahl("ueberblick", "Wohin möchtest du?", x.frei(x.schirm_von(x.rahmen(alle[0]))), alle[:18], jetzt)

    # ------------------------------------------------------------ Fensterpaare
    def angelegt(self, n, platz):
        if platz not in ("links", "rechts") or self.x.band:
            return
        # Das Fenster braucht einen Moment, bis es auf seinem Platz liegt.
        QTimer.singleShot(120, lambda: self.frage_partner(n, platz))

    def frage_partner(self, n, platz):
        x = self.x
        # Wer inzwischen woanders weiterarbeitet, soll nicht unterbrochen werden.
        if n not in x.liste or x.aktiv != n or not x.auf_platz(n, platz) or self.offene_wahl:
            return
        p = x.partner_fuer(n, platz)
        if p:
            x.verbinde(n, p)
            return
        andere = self.andere((n,))[:9]
        if andere and self.k.skin_["werte"]["partner"]:
            halb = platz_in({"links": "rechts", "rechts": "links"}[platz], x.frei(x.schirm_von(x.rahmen(n))))
            self.zeige_wahl("partner", "Was soll daneben?", halb, andere, bezug=n)

    # ------------------------------------------------------------ Fensterstapel (Win+G)
    def stapeln(self):
        n = self.x.ziel()
        if not n:
            return
        g = self.x.gruppe(n)
        andere = self.andere(g["mitglieder"] if g else (n,))[:9]
        if not andere:
            self.k.einblendung.emit("fenster", -1, "Öffne ein zweites Fenster")
            return
        self.zeige_wahl("stapel", "Was soll mit auf den Stapel?", self.x.frei(self.x.schirm_von(self.x.rahmen(n))), andere, bezug=n)

    @pyqtProperty(QObject, constant=True)
    def reiter(self):
        return self.reiter_

    def lies_reiter(self):
        zeilen = []
        for g in self.x.gruppen:
            if not g["rahmen"]:
                continue
            x, y, b, _h = g["rahmen"]
            reiter = []
            for n in g["mitglieder"]:
                f = self.x.liste.get(n)
                if f:
                    k = self.k.programme.zu_fenster(f)
                    reiter.append({"nr": n, "titel": f["titel"], "vorn": n == g["vorn"],
                                   "bild": self.k.programme.zeile(k)["bild"] if k in self.k.programme.alle else f["klasse"] or "?"})
            zeilen.append({"id": g["id"], "lage": self.k.rechteck((x, y, b, self.x.reiterhoehe)), "reiter": reiter})
        self.reiter_.setze(zeilen)
        for g in self.x.gruppen:
            self.haenge_reiter(g)

    @pyqtSlot(int, QObject)
    def reiterDa(self, nummer, fenster):
        """Ein Reiterfenster ist entstanden: Erst wenn es zu seinem Fenster gehört, darf es erscheinen."""
        self.reiterfenster[nummer] = [fenster, 0]
        self.haenge_reiter(next((g for g in self.x.gruppen if g["id"] == nummer), None))
        fenster.show()

    @pyqtSlot(int)
    def reiterWeg(self, nummer):
        self.reiterfenster.pop(nummer, None)

    def haenge_reiter(self, g):
        r = self.reiterfenster.get(g["id"]) if g else None
        if r and r[1] != g["vorn"]:
            r[1] = g["vorn"]
            self.x.als_reiter(int(r[0].winId()), g["vorn"])

    @pyqtSlot(float)
    def reiterKlick(self, nr):
        self.x.aktiviere(int(nr))

    # ------------------------------------------------------------ Schublade (Win+^)
    def platz_der_schublade(self):
        x, y, b, h = self.x.frei(0)
        return x + round(b * .14), y, round(b * .72), round(h * .62)

    def schublade(self):
        x = self.x
        n = x.schublade
        if n and n in x.liste:
            # Beim schnellen Drücken hinkt die Fensterliste hinterher; "herein" weiß, was zuletzt gewollt war.
            if self.herein and x.aktiv == n and not x.liste[n]["minimiert"]:
                self.gleite_los(n, False)
            else:
                self.gleite_los(n, True)
        elif self.k.e["schublade"] in self.k.programme.alle:
            self.oeffne_in_schublade(self.k.e["schublade"])
        else:
            self.k.zeige("schublade")

    def oeffne_in_schublade(self, kennung):
        self.wartet = (kennung, {f["nr"] for f in self.x.programme()}, time.monotonic() + 20)
        self.wartezeit.start()
        self.k.starte(kennung)

    def fenster_neu(self):
        """Wartet die Schublade auf ein Programm, kommt dessen neues Fenster hinein."""
        if not self.wartet:
            return
        kennung, alt, frist = self.wartet
        if time.monotonic() > frist:
            self.wartet = None
            return
        for f in self.x.programme():
            if f["nr"] not in alt and self.k.programme.zu_fenster(f) == kennung:
                self.wartet = None
                n = f["nr"]
                QTimer.singleShot(150, lambda: self.in_schublade(n))
                return

    def nimm_vorhandenes(self):
        """Manche Programme öffnen kein zweites Fenster, sondern zeigen das offene. Dann kommt dieses in die Schublade."""
        if self.wartet:
            da = [f for f in self.x.programme() if self.k.programme.zu_fenster(f) == self.wartet[0]]
            if da:
                self.wartet = None
                self.in_schublade(max(da, key=lambda f: f.get("zuletzt", 0))["nr"])

    def in_schublade(self, n):
        x = self.x
        if n not in x.liste:
            return
        self.aus_der_schublade()
        x.nimm_heraus(n, still=True)
        x.trenne(n)
        x.merke(n)
        x.schublade = n
        x.melde(x.fenster(n), "_NET_WM_DESKTOP", [0xFFFFFFFF, 2])
        self.gleite_los(n, True)

    def aus_der_schublade(self):
        """Macht aus dem Fenster in der Schublade wieder ein gewöhnliches."""
        x, n = self.x, self.x.schublade
        x.schublade = 0
        if n in x.liste:
            x.bringe(n, x.flaeche)
            if x.liste[n]["minimiert"]:
                x.aktiviere(n)
            r = x.vorher.pop(n, None)
            if r:
                x.setze(n, r)

    @pyqtSlot(result="QVariant")
    def schubladenwahl(self):
        """Fürs Auswählen: das Fenster von eben und was gerade in der Schublade steckt."""
        n = self.x.ziel()
        s = self.x.schublade
        return {"fenster": self.x.liste[n]["titel"] if n and n != s else "", "drin": self.x.liste[s]["titel"] if s in self.x.liste else ""}

    @pyqtSlot(str)
    def schubladeFuellen(self, was):
        """was: Kennung eines Programms, "fenster" für das Fenster von eben oder "leer"."""
        n = self.x.ziel()
        self.k.klappe_zu()
        if was == "leer":
            self.aus_der_schublade()
            self.k.e["schublade"] = ""
        elif was == "fenster":
            if n:
                k = self.k.programme.zu_fenster(self.x.liste[n])
                self.k.e["schublade"] = k if k in self.k.programme.alle else ""
                self.in_schublade(n)
        else:
            self.aus_der_schublade()
            self.k.e["schublade"] = was
            self.oeffne_in_schublade(was)
        self.k.speichern.start()

    def gleite_los(self, n, herein):
        x, y, b, h = self.platz_der_schublade()
        schritte = max(1, round(8 * self.k.skin_["werte"]["tempo"] / 100))
        wege = [y - round((h - 60) * (1 - (i + 1) / schritte) ** 2) for i in range(schritte)]     # läuft weich aus
        if not herein:
            wege = wege[-2::-1]
        self.weg = [(n, (x, w, b, h)) for w in wege]
        self.herein = herein
        if herein:
            self.x.setze(n, self.weg[0][1])
            self.x.aktiviere(n)
        self.gleiter.start()

    def gleite(self):
        if self.weg:
            n, r = self.weg.pop(0)
            if n in self.x.liste:
                self.x.setze(n, r)
                self.letztes = n
            return
        self.gleiter.stop()
        if not self.herein and self.x.schublade in self.x.liste:
            self.x.minimiere(self.x.schublade)

    # ------------------------------------------------------------ Text aus Bild (Win+Umschalt+T)
    def lies_text(self, bild):
        datei = design.ordner() / "text.png"
        if bild.height() < 1400:     # kleine Schrift erkennt Tesseract vergrößert viel besser
            bild = bild.scaled(bild.size() * 2, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        bild.save(str(datei))

        def fertig(code, aus, _f):
            datei.unlink(missing_ok=True)
            text = "\n".join(z.rstrip() for z in aus.replace("\f", "").strip().splitlines())
            if code:
                self.k.selbstmeldung("Text lesen klappt nicht", "Das Programm dazu meldet einen Fehler.")
            elif not text:
                self.k.selbstmeldung("Keinen Text gefunden", "Zieh den Rahmen etwas größer um die Schrift.")
            else:
                self.k.zwischenablage.setText(text)
                kurz = " ".join(text.split())
                self.k.selbstmeldung("Text kopiert", (kurz[:117] + " …" if len(kurz) > 120 else kurz) + "\nEinfügen mit Strg+V.")

        def sprachen(code, aus, fehl):
            if code == 127:
                datei.unlink(missing_ok=True)
                self.k.selbstmeldung("Text lesen", "Dafür fehlt noch ein Baustein. „rastona pruefen“ im Terminal nennt den Befehl, der ihn holt.")
                return
            da = [s for s in bildtext.LESESPRACHEN.split() if s in (aus + fehl).split()]
            self.k.befehle.los([leser, str(datei), "-", "--psm", "6"] + (["-l", "+".join(da)] if da else []), fertig)
        leser = "tesseract" if shutil.which("tesseract") else "tesseract-ocr"      # so heißt es auf Void
        self.k.befehle.los([leser, "--list-langs"], sprachen)

    # ------------------------------------------------------------ Diktieren (Win+H halten, oder einmal für Anfang und Ende)
    @pyqtProperty("QVariant", notify=diktatGeaendert)
    def diktat(self):
        return self.d

    def merke_diktat(self, **neu):
        self.d = {**self.d, **neu}
        self.diktatGeaendert.emit()

    @pyqtProperty(str, notify=diktatGeaendert)
    def diktatModelle(self):
        """Was dieser Rechner kann, als JSON-Text; „empfohlen“ und „da“ sagen, was passt und was schon geladen ist."""
        gut = diktat.empfehlung()
        return json.dumps([{**m, "empfohlen": m["id"] == gut, "da": diktat.bereit(m["id"])} for m in diktat.modelle()])

    @pyqtProperty(int, constant=True)
    def arbeitsspeicher(self):
        return round(diktat.arbeitsspeicher() / 1000)

    def diktat_neu(self):
        """Die Wahl hat sich geändert oder es wurde etwas geladen oder gelöscht."""
        if self.k.regelung.ohne_diktat:
            self.diktat_aus()
        if self.d["lage"] in ("laedt", "hoert", "schreibt"):
            return
        m = diktat.wahl(self.k.regelung("diktat.modell"))
        neu = {"modell": m, "lage": "bereit" if diktat.bereit(m) else "fehlt", "aus": self.k.regelung.ohne_diktat}
        if self.helfer and self.helfer[1] != m:
            self.helfer_weg()
        if {**self.d, **neu} != self.d:
            self.merke_diktat(**neu, fehler="")

    def diktat_aus(self):
        """Ausgeschaltet: nichts läuft weiter und nichts fragt mehr. Geladenes bleibt liegen, bis es jemand löscht."""
        if self.k.modus == "diktat":
            self.k.klappe_zu()
        if self.lader:
            self.lader.kill()
        elif self.d["lage"] in ("hoert", "schreibt"):
            if self.aufnahme:
                self.aufnahme.kill()
            self.ton, self.aufnahme = b"", None
            self.merke_diktat(lage="bereit")
        self.helfer_weg()

    @pyqtSlot(str)
    def diktatNimm(self, modell):
        self.k.regelung.setze("diktat.modell", modell)
        self.diktat_neu()

    @pyqtSlot()
    def diktatAus(self):
        """„Brauche ich nicht“ bei der ersten Nachfrage."""
        self.k.regelung.setze("diktat.an", False)
        self.k.selbstmeldung("Diktieren ist aus", "Willst du es doch einmal, schalte es in den Einstellungen unter „Diktieren“ wieder ein.")

    def diktat_loesche(self, modell):
        if self.d["lage"] in ("laedt", "hoert", "schreibt"):
            return
        self.helfer_weg()
        diktat.loesche(modell)
        self.merke_diktat()
        self.diktat_neu()

    @property
    def antippen(self):
        """Einmal drücken fängt an, noch einmal hört auf. Sonst läuft die Aufnahme, solange die Taste unten ist."""
        return self.k.regelung("diktat.taste") == "tippen"

    def diktiertasten(self):
        return {c for (c, _), a in self.x.belegt.items() if a in ("diktieren", "sprachsteuerung")}

    def diktiere(self, befehl=False):
        self.ausklang.stop()        # gehaltene Tasten melden sich ständig neu
        noch, self.taste_unten = self.taste_unten, self.x.ist_unten(self.diktiertasten())
        if noch and self.taste_unten:
            return
        if self.aufnahme and self.d["lage"] == "hoert":     # auch beim Halten: Eine Ecke oder Maustaste lässt nie los
            self.aufnahme_ende()
            return
        if self.aufnahme or self.d["lage"] in ("schreibt", "laedt"):
            if self.d["lage"] == "laedt" and self.k.modus != "diktat":
                self.k.zeige("diktat")
            return
        if self.d["lage"] == "fehlt":
            if self.k.modus != "diktat":
                self.k.zeige("diktat")
            return
        p = QProcess(self)
        self.ton, self.befehl = b"", befehl
        p.readyReadStandardOutput.connect(lambda: self.sammle(p))
        p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and self.kein_ton())
        p.finished.connect(lambda *_: self.schreibe(p))
        self.aufnahme = p
        p.start(diktat.AUFNAHME[0], diktat.AUFNAHME[1:])
        self.hoechstens.start(600_000 if self.antippen else 120_000)
        self.merke_diktat(lage="hoert", befehl=befehl)
        self.helfer_her()           # das Laden läuft schon, während die Person spricht

    def helfer_her(self):
        self.feierabend.stop()
        sprache = next((os.environ[v][:2] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "de")
        sprache = sprache if sprache.isalpha() and sprache.islower() else "de"
        if self.helfer and self.helfer[1:] == (self.d["modell"], sprache):
            return
        self.helfer_weg()
        h = QProcess(self)
        self.helfer = (h, self.d["modell"], sprache)
        h.readyReadStandardOutput.connect(lambda: self.erkannt(h))
        h.finished.connect(lambda *_: self.helfer_aus(h))
        h.start(sys.executable, ["-I", diktat.__file__, "bleibe", sprache, self.d["modell"]])

    def helfer_weg(self):
        self.feierabend.stop()
        if self.helfer:
            h, self.helfer, self.fragen = self.helfer[0], None, []
            h.finished.connect(h.deleteLater)
            h.kill()

    def helfer_aus(self, h):
        """Der Helfer ist von selbst zu Ende gegangen, etwa weil der Arbeitsspeicher nicht reichte."""
        if not self.helfer or self.helfer[0] is not h:
            return
        self.helfer = None
        self.feierabend.stop()
        fehl = bytes(h.readAllStandardError()).decode("utf-8", "replace")
        h.deleteLater()
        print("rastona: Diktieren:", fehl[-400:])
        offen, self.fragen = self.fragen, []
        for fertig in offen:
            fertig({"fehler": fehl})

    def erkannt(self, h):
        while h.canReadLine():
            zeile = bytes(h.readLine()).decode("utf-8", "replace")
            if self.helfer and self.helfer[0] is h and self.fragen:
                h.readAllStandardError()        # whisper.cpp schreibt dort bei jedem Diktat mit
                self.fragen.pop(0)(json.loads(zeile))

    def erkenne(self, ton, fertig):
        """Macht aus Ton (s16le, 16 kHz, mono) Text; fertig bekommt {"text": …} oder {"fehler": …}."""
        self.helfer_her()           # falls er inzwischen beendet ist
        self.fragen.append(fertig)
        self.helfer[0].write(struct.pack("<I", len(ton)) + ton)

    def helfer_ruht(self):
        """Parakeet lädt lange und bleibt deshalb noch etwas im Arbeitsspeicher. Whisper ist sofort wieder da."""
        if self.fragen or self.k.sprache.lauscht:
            return
        warte = self.k.regelung("diktat.behalten") if self.d["modell"] == "parakeet" else 0
        self.feierabend.start(warte * 60_000)

    def geschrieben(self, antwort):
        if self.d["lage"] != "schreibt":        # inzwischen ausgeschaltet
            return
        self.merke_diktat(lage="bereit")
        self.helfer_ruht()
        if "fehler" in antwort:
            print("rastona: Diktieren:", antwort["fehler"][-400:])
            self.k.selbstmeldung("Diktieren klappt nicht", "Die Spracherkennung meldet einen Fehler.")
        elif not antwort["text"]:
            self.k.selbstmeldung("Diktieren", "Ich habe nichts verstanden. " + ("Drücke erst, sprich dann, und drücke noch einmal." if self.antippen else "Halte die Tasten, solange du sprichst."))
        elif self.befehl:
            self.k.sprache.nimm(antwort["text"])
        else:
            self.k.zwischenablage.setText(antwort["text"])
            if self.taste_unten and self.x.ist_unten(self.diktiertasten()):
                self.fuegt_ein = True       # erst nach dem Loslassen, sonst mischt sich die Taste ein
            else:
                self.k.druecke_einfuegen()
        self.diktat_neu()

    def kein_ton(self):
        self.aufnahme = None
        self.merke_diktat(lage="bereit")
        self.helfer_ruht()
        self.k.selbstmeldung("Diktieren", "Dafür fehlt noch das Paket pulseaudio-utils.")

    def sammle(self, p):
        self.ton += bytes(p.readAllStandardOutput())

    def losgelassen(self, was):
        if (self.taste_unten or not self.antippen) and was.startswith("los:") and int(was[4:]) in self.diktiertasten():
            self.ausklang.start()

    def taste_los(self):
        self.taste_unten = False
        if self.fuegt_ein:
            self.fuegt_ein = False
            self.k.druecke_einfuegen()
        if not self.antippen:
            self.aufnahme_ende()

    def aufnahme_ende(self):
        self.hoechstens.stop()
        if self.aufnahme and self.d["lage"] == "hoert":
            self.merke_diktat(lage="schreibt")
            self.aufnahme.terminate()

    def schreibe(self, p):
        if self.aufnahme is not p:      # inzwischen ausgeschaltet
            p.deleteLater()
            return
        self.sammle(p)
        self.aufnahme = None
        self.hoechstens.stop()
        p.deleteLater()
        if not self.ton:
            self.merke_diktat(lage="bereit")
            self.helfer_ruht()
            self.k.selbstmeldung("Diktieren", "Ich höre nichts. Ist ein Mikrofon angeschlossen?")
            return
        self.erkenne(self.ton, self.geschrieben)
        self.ton = b""

    @pyqtSlot()
    def diktatLaden(self):
        if self.d["lage"] != "fehlt":
            return
        self.lader = p = QProcess(self)
        modell = self.d["modell"]
        rest = [""]

        def lies():
            rest[0] += bytes(p.readAllStandardOutput()).decode()
            *zeilen, rest[0] = rest[0].split("\n")
            if zeilen:
                self.merke_diktat(prozent=int(zeilen[-1]))

        def fertig(code, _art=None):
            fehl = bytes(p.readAllStandardError()).decode("utf-8", "replace").strip()
            p.deleteLater()
            self.lader = None
            if self.k.regelung.ohne_diktat:
                if not diktat.bereit(modell):
                    diktat.loesche(modell)      # ein halber Download nützt niemandem
                self.merke_diktat(lage="fehlt", prozent=0)
            elif code or not diktat.bereit(modell):
                self.merke_diktat(lage="fehlt", fehler=fehl.splitlines()[-1] if fehl else "Das Laden hat nicht geklappt.")
            else:
                self.merke_diktat(lage="bereit")
            self.diktat_neu()       # inzwischen kann die andere gewählt sein
        p.readyReadStandardOutput.connect(lies)
        p.finished.connect(fertig)
        self.merke_diktat(lage="laedt", prozent=0, fehler="")
        p.start(sys.executable, ["-I", diktat.__file__, "laden", modell])
