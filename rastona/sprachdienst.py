"""Sprachsteuerung: „Öffne Firefox“, „Klick auf Speichern“. In QML „Sprache“.

Hören, Verstehen und Ausführen geschieht auf diesem Rechner (diktat.py, sprachbefehle.py). Nur was Rastona selbst nicht versteht, kann an den
gewählten KI-Helfer gehen: nie ohne Rückfrage, in seiner Freigabestufe und mit allen Grenzen aus ki.py. Die Freigabe selbst lässt sich nicht
mit der Stimme ändern, nur ausschalten; sonst könnte ein Video aus dem Lautsprecher sie öffnen.
"""
import json
import math
import os
import shutil
import time
from array import array

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QRegion

from . import diktat, hilfen, sprachbefehle, tasten, zuruf

TAKT = 1600             # Bytes: 50 ms Ton
LEISE = 220             # darunter ist es nie Sprache
PAUSE = 14              # so viele Takte Stille beenden einen Satz
LAENGSTER = 240         # Takte
ANSPRACHE = 8           # Sekunden, in denen nach „Computer“ der Befehl folgen darf
JA_FRIST = 30
ROLLEN = {"rolle-ab": 6, "rolle-auf": -6}


def lautstaerke(stueck):
    a = array("h", stueck[:len(stueck) // 2 * 2])[::4]
    return math.sqrt(sum(v * v for v in a) / len(a)) if a else 0


class Ohr:
    """Schneidet aus einem Tonstrom Sätze heraus: laut genug über dem Grundrauschen, beendet durch eine Pause. Ohne Qt."""

    def __init__(self):
        self.grund, self.vorlauf, self.satz, self.still, self.laut, self.rest = 80.0, [], [], 0, 0, b""

    @property
    def spricht(self):
        return bool(self.satz)

    def nimm(self, daten):
        """Die Sätze, die mit diesem Ton zu Ende gegangen sind"""
        da, aus = self.rest + daten, []
        while len(da) >= TAKT:
            stueck, da = da[:TAKT], da[TAKT:]
            l = lautstaerke(stueck)
            spricht = l > max(LEISE, self.grund * 2.8)
            if not self.satz:
                self.grund += (min(l, 2000) - self.grund) * (.02 if spricht else .1)
                self.vorlauf = [*self.vorlauf[-7:], stueck]
                self.laut = self.laut + 1 if spricht else 0
                if self.laut >= 3:
                    self.satz, self.vorlauf, self.still = self.vorlauf, [], 0
                continue
            self.satz.append(stueck)
            self.still = 0 if spricht else self.still + 1
            if self.still >= PAUSE or len(self.satz) >= LAENGSTER:
                if len(self.satz) - self.still >= 6:
                    aus.append(b"".join(self.satz))
                self.satz, self.laut = [], 0
        self.rest = da
        return aus


def geeignet(name):
    """Ein Aufrufwort aus Buchstaben, lang genug, um nicht ständig zufällig zu fallen"""
    return len(sprachbefehle.flach(name).replace(" ", "")) >= 5


class Sprachdienst(QObject):
    geaendert = pyqtSignal()
    ortGezeigt = pyqtSignal("QVariant", str)

    def __init__(self, kern):
        super().__init__(kern)
        self.k, self.r = kern, kern.regelung
        self.strom, self.ohr = None, None
        self.angesprochen, self.stuerze = 0.0, []
        self.hand_, self.beschrieben = None, False
        self.feld = {}              # was die Anzeige gerade sagt
        self.verdeckt = False       # für eine Aufnahme vom Bildschirm kurz verschwunden
        self.wartet = None          # ("frage", Text) oder ("wahl", [Ziele])
        self.klickart = "klick"
        self.nummer = 0             # zählt Befehle: Eine späte Antwort zu einem alten wird verworfen
        self.ausblenden = QTimer(self, singleShot=True)
        self.ausblenden.timeout.connect(self.zu)
        self.r.werteGeaendert.connect(self.stelle)
        self.geaendert.connect(self.zeige_schilder)

    def start(self):
        self.k.ideen.diktatGeaendert.connect(self.stelle)       # Erst nach und nach steht fest, ob die Spracherkennung da ist.
        self.stelle()

    # ------------------------------------------------------------ Stand
    @property
    def an(self):
        return bool(self.r("sprache.an")) and not self.r.ohne_diktat

    @property
    def lauscht(self):
        return self.strom is not None

    @property
    def kennung(self):
        return hilfen.sprache()

    @pyqtProperty(str, notify=geaendert)
    def stand(self):
        return json.dumps({"an": self.an, "lauscht": self.lauscht, "wort": self.aufwort(), "offen": bool(self.feld), "verdeckt": self.verdeckt, **{"gehoert": "", "wer": "", "art": "", "text": "", "wahl": [], **self.feld}, "marken": self.marken()})

    def marken(self):
        """Wo die Schilder mit den Nummern stehen: links oben an jedem Ziel, in Einheiten von Qt"""
        w = self.wartet
        if not w or w[0] != "wahl" or not w[1] or "x" not in w[1][0]:
            return []
        f, h = self.k.faktor, round(20 * max(1, self.r("schrift.groesse") / 100))
        aus = []
        for i, z in enumerate(w[1], 1):
            b = h + 2 if i < 10 else round(h * 1.5)
            weg = b + 2 if z.get("rolle") in ("schrift", "wort") else 8     # Schrift bleibt lesbar, ein Knopf bekommt es auf die Ecke
            aus.append({"x": max(0, round(z["x"] / f) - weg), "y": max(0, round(z["y"] / f) - (2 if weg > 8 else 6)), "b": b, "h": h})
        return aus

    def zeige_schilder(self):
        """Das Fenster mit den Nummern hat nur dort eine Fläche, wo ein Schild steht."""
        w, marken = self.k.fensterobjekte.get("sprachnummern"), self.marken()
        if not w:
            return
        if marken:
            flaeche = QRegion()
            for m in marken:
                flaeche = flaeche.united(QRegion(m["x"], m["y"], m["b"], m["h"]))
            g = self.k.app.primaryScreen().virtualGeometry()
            w.setGeometry(0, 0, g.right() + 1, g.bottom() + 1)
            w.setMask(flaeche)
        w.setVisible(bool(marken))

    def verdecke(self, ja):
        """Die eigene Anzeige darf nicht mit auf ein Bild vom Bildschirm."""
        if self.verdeckt != ja:
            self.verdeckt = ja
            self.geaendert.emit()

    def aufwort(self):
        w = self.r("sprache.wort").strip()
        return w if geeignet(w) else sprachbefehle.sprache(self.kennung)["wort"]

    def zeige(self, art, text, sekunden=5, sprechen=True, gesagt="", **mehr):
        """art: ok, fehler, frage, wahl, arbeitet, antwort, hilfe, bereit. gesagt: kürzere Fassung zum Vorlesen"""
        self.feld = {**{k: self.feld[k] for k in ("gehoert",) if k in self.feld}, "art": art, "text": text, **mehr}
        self.geaendert.emit()
        self.ausblenden.stop()
        if sekunden:
            self.ausblenden.start(sekunden * 1000)
        if sprechen and self.r("sprache.antwortet") and text and not self.k.gesperrt:
            self.k.hilfen.ansager.sage(gesagt or text, sofort=True)

    @pyqtSlot()
    def zu(self):
        self.ausblenden.stop()
        self.feld, self.wartet = {}, None
        self.geaendert.emit()

    # ------------------------------------------------------------ Ein, aus, zuhören
    def tue(self, aktion):
        if not self.an or self.k.ideen.d["lage"] in ("fehlt", "laedt"):
            self.k.zeige("sprache")
        elif aktion == "zuhoeren":
            self.r.setze("sprache.immer", not self.r("sprache.immer"))
        else:
            self.k.hilfen.ansager.still()       # sonst hört er sich selbst
            self.k.ideen.diktiere(befehl=True)

    @pyqtSlot(bool)
    def schalte(self, an):
        self.r.setze("sprache.an", an)

    def stelle(self):
        """Dauerndes Zuhören an- oder abstellen; gesperrt hört niemand zu."""
        if self.an and not self.beschrieben:       # Dann nennen Programme ihre Knöpfe; was erst danach startet, auf jeden Fall.
            self.beschrieben = True
            hilfen.melde_bereitschaft(True, self.r("hilfe.vorleser"))
        soll = self.an and self.r("sprache.immer") and self.k.ideen.d["lage"] not in ("fehlt", "laedt") and not self.k.gesperrt
        if soll and not self.strom:
            self.ohr = Ohr()
            p = self.strom = QProcess(self)
            p.setStandardErrorFile(os.devnull)
            p.readyReadStandardOutput.connect(lambda: self.hoere(p))
            p.finished.connect(lambda *_: self.verstummt(p))
            p.errorOccurred.connect(lambda f: f == QProcess.ProcessError.FailedToStart and self.verstummt(p))
            p.start(diktat.AUFNAHME[0], diktat.AUFNAHME[1:])
            self.k.ideen.helfer_her()
            self.geaendert.emit()
        elif not soll and self.strom:
            p, self.strom = self.strom, None
            p.kill()
            self.k.ideen.helfer_ruht()
            self.geaendert.emit()
        elif self.feld and not self.an:
            self.zu()

    def verstummt(self, p):
        p.deleteLater()
        if p is not self.strom:
            return
        self.strom, jetzt = None, time.monotonic()
        self.stuerze = [t for t in self.stuerze if jetzt - t < 60] + [jetzt]
        self.k.ideen.helfer_ruht()
        self.geaendert.emit()
        if len(self.stuerze) > 3:
            self.r.setze("sprache.immer", False)
            self.k.selbstmeldung("Sprachsteuerung", "Ich höre nichts mehr. Ist ein Mikrofon angeschlossen? Das Zuhören ist jetzt aus.")
        else:
            QTimer.singleShot(2000, self.stelle)

    def spricht_selbst(self):
        return self.k.hilfen.ansager.vorgang is not None or self.k.hilfen.sprecher is not None

    def hoere(self, p):
        daten = bytes(p.readAllStandardOutput())
        if p is not self.strom:
            return
        if self.k.ideen.aufnahme or self.spricht_selbst():      # beim Diktieren und während der eigenen Stimme zählt nichts
            self.ohr = Ohr()
            return
        for satz in self.ohr.nimm(daten):
            if len(self.k.ideen.fragen) < 3:        # redet jemand ohne Pause, kommt der Rechner nicht nach
                self.k.ideen.erkenne(satz, lambda a, p=p: p is self.strom and self.satz_da(a.get("text", "")))

    def satz_da(self, text):
        """Ein Satz aus dem dauernden Zuhören. Ohne Aufrufwort zählt er nur als Antwort auf eine Frage oder gleich nach „Computer“."""
        if not text.strip():
            return
        befehl = sprachbefehle.angesprochen(text, self.r("sprache.wort") if geeignet(self.r("sprache.wort")) else "", self.kennung)
        if befehl == "":
            self.angesprochen = time.monotonic()
            self.feld = {}
            self.zeige("bereit", "Ja? Ich höre.", ANSPRACHE, sprechen=False)
        elif befehl:
            self.nimm(befehl)
        elif time.monotonic() - self.angesprochen < ANSPRACHE:
            self.nimm(text)
        elif self.wartet and self.antwort(sprachbefehle.verstehe(text, self.kennung)):
            pass
        # Alles andere ist nicht für den Rechner gedacht und wird sofort vergessen.

    # ------------------------------------------------------------ Verstehen und ausführen
    @pyqtSlot(str)
    def nimm(self, text):
        """Ein gesprochener Befehl. Solange die Tasten noch unten sind, mischten sie sich ein."""
        if self.k.gesperrt or not self.an:
            return
        self.angesprochen = 0.0
        if self.k.x.ist_unten(self.k.ideen.diktiertasten()):
            QTimer.singleShot(60, lambda: self.nimm(text))
            return
        text = text.strip()
        self.nummer += 1
        plan = {k: n for k, n in tasten.NAMEN.items() if k not in self.k.werk.fehlt and not (k.startswith("ki") and self.k.ki.weg())}
        was = sprachbefehle.verstehe(text, self.kennung, plan, [i.get_display_name() for i in self.k.programme.alle.values()])
        if self.wartet and self.antwort(was):
            return
        self.wartet, self.feld = None, {"gehoert": text[:300]}
        if was is None:
            self.unbekannt(text)
        else:
            self.fuehre_aus(*was)

    def antwort(self, was):
        """Passt das Gehörte zu dem, was gerade gefragt ist?"""
        art, offen = self.wartet
        if was == ("eigenes", "nein"):
            self.zu()
            return True
        if art == "frage" and was == ("eigenes", "ja"):
            self.ja()
            return True
        if art == "wahl" and was and was[0] in ("nummer", *sprachbefehle.ZIELE) and isinstance(was[1], int):
            if was[0] != "nummer":
                self.klickart = was[0]
            self.waehle(was[1])
            return True
        return False

    def fuehre_aus(self, art, wert):
        if art == "aktion":
            if wert in ("ki-einfach", "ki-bild"):       # die Anzeige stünde sonst mit auf dem Bild
                self.zu()
            else:
                self.zeige("ok", tasten.NAMEN.get(wert, wert), 3, sprechen=False)
            self.k.tue(wert)
        elif art == "kombi":
            self.druecke(wert)
        elif art == "taste":
            self.druecke(wert)
        elif art == "schreibe":
            if not self.k.modus and not self.fenster():
                self.zeige("fehler", "Dafür muss erst ein Fenster offen sein.")
                return
            self.zeige("ok", "Geschrieben", 2, sprechen=False)
            self.k.schreibe(wert)
        elif art == "oeffne":
            self.oeffne(wert)
        elif art == "suche":
            self.suche(wert)
        elif art in sprachbefehle.ZIELE:
            self.klickart = art
            self.ziele(None if isinstance(wert, int) else wert, wert if isinstance(wert, int) else 0)
        elif art == "nummer":
            self.zeige("fehler", "Gerade steht keine Nummer zur Wahl. Sag „Zeig Nummern“.", 5)
        elif wert == "nummern":
            self.klickart = "klick"
            self.ziele(None)
        elif wert in ROLLEN:
            self.rolle(ROLLEN[wert])
        elif wert == "hilfe":
            self.hilfe()
        elif wert == "ruhe":
            if self.lauscht:
                self.r.setze("sprache.immer", False)
            self.zeige("ok", "Ich höre nicht mehr zu.", 4)
        else:
            self.zu()

    def hilfe(self):
        self.zeige("hilfe", "Das kannst du sagen", 25, sprechen=False)

    def hand(self):
        from .kihand import Hand
        if self.hand_ is None:
            self.hand_ = Hand(os.environ.get("DISPLAY"))
        return self.hand_

    def mit_hand(self, tu):
        """Maus oder Tastatur benutzen; die Verbindung zum Bildschirm kann dabei abreißen."""
        try:
            tu(self.hand())
            return True
        except Exception as f:      # python-xlib hat viele Fehlerarten
            print("rastona: Sprachsteuerung:", type(f).__name__, f)
            self.hand_ = None
            self.zeige("fehler", "Das hat nicht geklappt.")
            return False

    def druecke(self, kombi):
        if not self.fenster():
            self.zeige("fehler", "Dafür muss erst ein Fenster offen sein.")
        elif self.mit_hand(lambda h: h.taste(kombi)):
            self.zeige("ok", "Gedrückt: " + " + ".join(tasten.zeige(ausgeschrieben(kombi))), 2, sprechen=False)

    def fenster(self):
        """Das Fenster, um das es geht, nach vorn geholt"""
        n = self.k.x.ziel()
        if n and self.k.x.aktiv != n:
            self.k.x.aktiviere(n)
        return n

    def rolle(self, zeilen):
        n = self.fenster()
        if not n:
            self.zeige("fehler", "Dafür muss erst ein Fenster offen sein.")
            return
        x, y, b, h = self.k.x.rahmen(n)
        if self.mit_hand(lambda hand: hand.rolle(x + b // 2, y + h // 2, zeilen)):
            self.zeige("ok", "Runter" if zeilen > 0 else "Hoch", 1, sprechen=False)

    # ---- Öffnen
    def oeffne(self, was):
        gefunden = [z for z in self.k.finde(was) if not z["id"].startswith("webseite:")]
        gut = sprachbefehle.treffer(was, gefunden)
        if gut and sprachbefehle.guete(was, gut[0]["name"]) >= .9:
            self.oeffne_eines(gut[:6])
            return
        nr = self.nummer

        def da(code, aus, _f):
            if nr != self.nummer:
                return
            try:
                dateien = json.loads(aus) if code == 0 else []
            except ValueError:
                dateien = []
            if dateien or gefunden:
                self.oeffne_eines((dateien or gefunden)[:6])
            else:
                self.zeige("fehler", f"Ich finde nichts mit dem Namen „{was}“.")
        self.k.befehle.los([*zuruf.rastona(), "klickziele", "ort", was], da)

    def oeffne_eines(self, liste):
        if len(liste) == 1:
            self.zeige("ok", f"Öffne {liste[0]['name']}", 3)
            self.k.starte(liste[0]["id"])
        else:
            self.biete_an("Was davon meinst du? Sag die Nummer.", liste)

    def suche(self, was):
        liste = self.k.suche(was)[:6]
        if liste:
            self.biete_an("Das habe ich gefunden. Sag die Nummer.", liste)
        else:
            self.zeige("fehler", f"Ich finde nichts zu „{was}“.")

    def biete_an(self, text, liste):
        self.wartet = ("wahl", [{"id": z["id"], "name": z["name"]} for z in liste])
        self.zeige("wahl", text, JA_FRIST, wahl=[z["name"] for z in liste])

    # ---- Klicken
    def bereich(self):
        """(Kennung, x, y, Breite, Höhe) dessen, worin geklickt wird: eine offene Klappe von Rastona, sonst das vordere Fenster"""
        if self.k.modus:
            g, f = self.k.fensterobjekte["start" if self.k.modus == "start" else "klappe"].geometry(), self.k.faktor
            return (self.k.modus, g.x() * f, g.y() * f, g.width() * f, g.height() * f)
        n = self.k.x.ziel()
        return (n, *self.k.x.rahmen(n)) if n else None

    def ziele(self, name, nummer=0):
        if not self.k.modus:
            self.fenster()
        n = self.bereich()
        if not n:
            self.zeige("fehler", "Dafür muss erst ein Fenster offen sein.")
            return
        gehoert, nr = self.feld.get("gehoert", ""), self.nummer
        self.feld = {}
        self.verdecke(True)

        def da(code, aus, fehl):
            self.verdecke(False)
            if nr != self.nummer:
                return
            self.feld = {"gehoert": gehoert}
            try:
                alle = json.loads(aus) if code == 0 else []
            except ValueError:
                alle = []
            if code:
                print("rastona: Klickziele:", fehl[-300:])
            if self.bereich() != n:
                self.zeige("fehler", "Das Fenster hat gewechselt. Sag es bitte noch einmal.")
                return
            if name is None:
                echte = [z for z in alle if z.get("rolle") not in ("schrift", "wort")]
                alle = (echte if len(echte) > 4 else [z for z in alle if z.get("rolle") != "wort"])[:99]
            gut = alle if name is None else sprachbefehle.treffer(name, alle)
            gut = zusammengelegt(gut)
            if not gut:
                self.zeige("fehler", f"Ich sehe hier kein „{name}“. Sag „Zeig Nummern“." if name else "Hier finde ich nichts zum Anklicken.")
            elif nummer:
                self.wartet = ("wahl", gut)
                self.waehle(nummer)
            elif len(gut) == 1 and name:
                self.klicke(gut[0])
            else:
                self.wartet = ("wahl", gut)
                self.zeige("wahl", "Welche Nummer?", JA_FRIST)
        x, y, b, h = (round(v) for v in n[1:])
        QTimer.singleShot(150, lambda: self.k.befehle.los([*zuruf.rastona(), "klickziele", "fenster", str(x), str(y), str(b), str(h)], da))

    def klicke(self, z):
        wie = {"doppelklick": "doppelt", "rechtsklick": "rechts"}.get(self.klickart, "links")
        if self.mit_hand(lambda h: h.klick(round(z["x"] + z["b"] / 2), round(z["y"] + z["h"] / 2), wie)):
            self.zeige("ok", z["name"], 3, sprechen=False)

    @pyqtSlot(int)
    def waehle(self, nummer):
        if not self.wartet or self.wartet[0] != "wahl":
            return
        liste = self.wartet[1]
        if not 1 <= nummer <= len(liste):
            self.zeige("wahl", f"Es gibt die Nummern 1 bis {len(liste)}.", JA_FRIST, wahl=[z["name"] for z in liste] if "id" in liste[0] else [])
            return
        z, self.wartet = liste[nummer - 1], None
        if "id" in z:
            self.zeige("ok", f"Öffne {z['name']}", 3, sprechen=False)
            self.k.starte(z["id"])
        else:
            self.feld = {}
            self.geaendert.emit()       # Die Nummern liegen über dem Ziel.
            QTimer.singleShot(80, lambda: self.klicke(z))

    # ------------------------------------------------------------ Was Rastona nicht selbst kann
    def unbekannt(self, text):
        partner, s = self.r("sprache.partner"), self.k.ki.stand
        if partner == "chatgpt" and shutil.which("chatgpt"):
            self.frage(text, "Das kann ich nicht allein. Soll ich die ChatGPT-App öffnen? Dein Satz liegt dann zum Einfügen bereit.", "Soll ich die ChatGPT-App öffnen?")
        elif partner == "ki" and s["an"] and not s["fehlt"] and s["kann_fragen"]:
            self.frage(text, f"Das kann ich nicht allein. Soll {s['helfer']} helfen? Dein Satz geht dann an den Anbieter.", f"Soll {s['helfer']} helfen?")
        else:
            self.zeige("fehler", "Das habe ich nicht verstanden. Sag „Hilfe“, dann zeige ich dir, was geht.", 7)

    def frage(self, text, satz, gesagt):
        self.wartet = ("frage", text)
        self.zeige("frage", satz, JA_FRIST, gesagt=gesagt)

    @pyqtSlot()
    def ja(self):
        if not self.wartet or self.wartet[0] != "frage":
            return
        text, self.wartet = self.wartet[1], None
        self.nummer += 1
        if self.r("sprache.partner") == "chatgpt":
            self.k.zwischenablage.setText(text)
            self.k.starte_eines(("chatgpt", "com.openai.chatgpt", "ChatGPT"), "ChatGPT", "Die ChatGPT-App ist nicht eingerichtet.")
            self.zeige("ok", "Füg deinen Satz dort mit Strg + V ein.", 6)
            return
        if self.k.ki.stand["stufe"] != "reden":
            self.zeige("ok", "Der KI-Helfer fängt an. Not-Aus: Win + Esc.", 5)
            self.k.ki.auftrag(text)
            return
        nr = self.nummer

        def fertig(aus, gut):
            if nr == self.nummer:
                self.zeige("antwort" if gut else "fehler", aus[:3000], 0 if gut else 10, **({"wer": self.k.ki.stand["helfer"]} if gut else {}))
        if self.k.ki.gesprochen(text, fertig):
            self.zeige("arbeitet", self.k.ki.stand["helfer"] + " denkt nach …", 0, sprechen=False)
        else:
            self.zeige("fehler", "Der KI-Helfer ist gerade beschäftigt.")

    # ------------------------------------------------------------ Der KI-Helfer meldet sich
    def von_helfer(self, text):
        """„rastona-ki sage“ und „rastona-ki zeige“: nur Text und ein Ort, nie ein Befehl."""
        try:
            d = json.loads(text)
            satz = "".join(z for z in str(d["text"])[:600] if z.isprintable() or z == "\n").strip()
            name = "".join(z for z in str(d.get("name", ""))[:40] if z.isprintable())
            ort = d.get("ort")
            ort = {"x": float(ort[0]) / self.k.faktor, "y": float(ort[1]) / self.k.faktor} if ort else None
        except (ValueError, KeyError, TypeError, IndexError, RecursionError) as f:
            print("rastona: Nachricht des KI-Helfers:", f)
            return
        if self.k.ki.stufe() == "aus" or self.k.gesperrt or self.wartet:
            return
        self.feld = {}
        self.zeige("antwort", satz, 20, sprechen=self.an, wer=name or "Der KI-Helfer")
        if ort:
            self.ortGezeigt.emit(ort, satz)


def ausgeschrieben(kombi):
    """„ctrl+s“ so, wie tasten.zeige() es kennt"""
    return "+".join({"ctrl": "Strg", "alt": "Alt", "shift": "Umschalt"}.get(t, t) for t in kombi.split("+"))


def zusammengelegt(ziele):
    """Ohne Ziele, die fast aufeinanderliegen: Knopf und Beschriftung meinen dasselbe."""
    aus = []
    for z in ziele:
        mx, my = z["x"] + z["b"] / 2, z["y"] + z["h"] / 2
        if not any(abs(mx - a["x"] - a["b"] / 2) < 14 and abs(my - a["y"] - a["h"] / 2) < 10 for a in aus):
            aus.append(z)
    return aus
