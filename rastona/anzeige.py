"""Bildschirme einstellen: Anordnung, Auflösung, Farben, Nachtlicht. Als „Schirme“ in QML."""
import datetime
import math
import os
import re
import struct
from pathlib import Path

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtProperty, pyqtSignal, pyqtSlot
from Xlib import X, Xatom, display as xdisplay
from Xlib.ext import randr

from . import schirme

FRIST = 15      # Sekunden, bis eine neue Einstellung ohne Bestätigung zurückgenommen wird
FARBEN = {"hell": 100, "kontrast": 100, "gamma": 100}


class Anzeige(QObject):
    geaendert = pyqtSignal()
    fristGeaendert = pyqtSignal()
    nummern = pyqtSignal()

    def __init__(self, kern, werte):
        super().__init__(kern)
        self.kern, self.werte = kern, werte
        self.schirme_, self.entwurf_ = [], []
        self.vorher = None
        self.rest, self.meldung_ = 0, ""
        self.beschaeftigt = False
        self.beruehrt = False       # der Entwurf enthält Änderungen, die noch nicht angewendet sind
        self.bekannt = None         # zuletzt gesehene Zusammenstellung
        self.gesetzt = None
        self.profil_gesetzt = False
        self.profilnamen = {}
        self.d = xdisplay.Display()
        self.d.set_error_handler(lambda *a: None)
        self.kann_randr = self.d.has_extension("RANDR")
        self.uhr = QTimer(self, interval=1000)
        self.uhr.timeout.connect(self.zaehle)
        self.leser = QTimer(self, singleShot=True, interval=400)
        self.leser.timeout.connect(self.lies)
        self.nachtuhr = QTimer(self, interval=30000)
        self.nachtuhr.timeout.connect(self.farben)
        self.nachtuhr.start()
        if self.kann_randr:
            self.d.screen().root.xrandr_select_input(randr.RRScreenChangeNotifyMask | randr.RROutputChangeNotifyMask)
            self.d.flush()
            self.horcher = QSocketNotifier(self.d.fileno(), QSocketNotifier.Type.Read, self)
            self.horcher.activated.connect(self.ereignis)
            QTimer.singleShot(0, self.anfang)

    @property
    def merk(self):
        return self.kern.e["bildschirme"]

    def ereignis(self):
        neu = False
        while self.d.pending_events():
            neu |= self.d.next_event().type != X.MappingNotify       # kommt bei jeder Änderung der Tastatur
        if neu:
            self.leser.start()

    # ------------------------------------------------------------ Lesen
    def anfang(self):
        for name, werte in self.merk.get("werte", {}).items():
            for k, v in werte.items():
                self.kern.befehle.los(["xrandr", "--output", name, "--set", k, v], lambda *_: None)
        self.lies()

    def lies(self, suchen=False):
        def da(code, aus, _f):
            if code:
                return
            self.schirme_ = schirme.lies(aus)
            self.farben(True)
            da_ = [s for s in self.schirme_ if s["da"]]
            k = schirme.zusammenstellung(self.schirme_)
            if self.rest == 0 and not self.beschaeftigt:
                if k != self.bekannt:
                    self.beruehrt = False
                if not self.beruehrt:       # sonst ginge beim Nachlesen verloren, was gerade verschoben wurde
                    self.entwurf_ = [dict(s) for s in da_]
                if self.bekannt is not None and k != self.bekannt:
                    self.angeschlossen()
                else:
                    self.merke_erweitert(k, da_)
                self.bekannt = k
            self.geaendert.emit()
        self.kern.befehle.los(["xrandr", "--verbose"] + ([] if suchen else ["--current"]), da)

    def angeschlossen(self):
        """Ein Bildschirm kam dazu oder ist weg."""
        da = [dict(s) for s in self.schirme_ if s["da"]]
        if not da:
            return
        liste = schirme.gemerkt(self.schirme_, self.merk.get("lagen", {}))
        if not liste:
            neue = [s for s in da if not s["an"]]
            art = self.werte("schirm.neu")
            if neue and len(da) > 1 and art in ("weiter", "gleich"):
                liste = self.geordnet(da, art)
            elif neue and len(da) > 1 and art == "fragen":
                self.kern.zeige("bildschirme")
                return
            else:
                liste = schirme.fuege(da)
        self.schicke(liste)

    def schicke(self, liste, fertig=None):
        self.beschaeftigt = True
        self.beruehrt = False

        def da(code, _a, fehl):
            self.beschaeftigt = False
            if fertig:
                fertig(code == 0, fehl)
            self.leser.start()
            self.kern.neue_lage.start()
        erst, *danach = schirme.befehle(liste, self.schirme_)
        self.kern.befehle.los(erst, (lambda *_: self.kern.befehle.los(danach[0], da)) if danach else da)

    @pyqtProperty("QVariant", notify=geaendert)
    def liste(self):
        """Der Entwurf, wie ihn die Einstellungen zeigen; wirksam wird er erst mit anwenden()."""
        aus = []
        for s in self.entwurf_:
            b, h = schirme.flaeche(s)
            aufl = list(dict.fromkeys(m for m, _ in s["modi"]))
            aus.append({**{k: v for k, v in s.items() if k != "modi"}, "breite": b, "hoehe": h,
                        "aufloesungen": [{"kennung": m, "text": m.split("_")[0].replace("x", " × ") + ("  (empfohlen)" if m == s["wunschmodus"] else "")} for m in aufl],
                        "raten": [{"kennung": r, "text": f"{r:g} Hz".replace(".", ",")} for m, r in s["modi"] if m == s["modus"]],
                        "platz": self.platz(s), "empfohlen": schirme.empfohlene_groesse(s) if self.kern.faktor == 1 else 100,
                        "zeigt": "aus" if not s["an"] else "gleich" if s["gleich"] else "eigen", "angaben": self.angaben(s),
                        "profil": self.merk.get("profile", {}).get(s["name"], ""),
                        "farben": {**FARBEN, **self.merk.get("farben", {}).get(s["name"], {})}})
        return aus

    @staticmethod
    def angaben(s):
        """Was gerade wirklich läuft, zum Nachsehen."""
        if not s["an"]:
            return []
        (b, h), (sb, sh) = schirme.flaeche(s), schirme.mass(s["modus"])
        aus = [["Bildsignal", f"{sb} × {sh} bei {s['rate']:g} Hz".replace(".", ",")], ["Fläche für Fenster", f"{b} × {h} Punkte"],
               ["Ecke oben links", f"{s['x']} / {s['y']}"]]
        if s.get("zoll"):
            punkte = f"{math.hypot(sb, sh) / s['zoll']:.0f} Bildpunkte je Zoll"
            aus.append(["Maße", f"{s['zoll']:g} Zoll, {s['breite_mm'] / 10:.0f} × {s['hoehe_mm'] / 10:.0f} cm, {punkte}".replace(".", ",")])
        return aus + [["Anschluss", s["name"]]]

    @pyqtProperty(bool, notify=geaendert)
    def anders(self):
        ist = {s["name"]: s for s in self.schirme_}

        def bild(s):
            return [s["an"]] + ([s[k] for k in ("haupt", "gleich", "x", "y", "modus", "rate", "drehung", "spiegel", "groesse")] if s["an"] else [])
        return any(bild(s) != bild(ist[s["name"]]) for s in self.entwurf_ if s["name"] in ist)

    @pyqtProperty(int, notify=fristGeaendert)
    def frist(self):
        return self.rest

    @pyqtProperty(str, notify=fristGeaendert)
    def meldung(self):
        return self.meldung_

    # ------------------------------------------------------------ Entwurf ändern
    def schirm(self, name):
        return next((s for s in self.entwurf_ if s["name"] == name), None)

    @pyqtSlot(str, str, "QVariant")
    def aendere(self, name, feld, wert):
        s = self.schirm(name)
        if s is None or self.rest:
            return
        vorher = schirme.beziehungen(self.entwurf_)
        if feld == "zeigt" and wert == "gleich":
            if not s["haupt"]:
                s["an"] = s["gleich"] = True
        elif feld in ("an", "zeigt"):
            wert = wert in (True, "eigen")
            if not wert and sum(a["an"] for a in self.entwurf_) < 2:
                return
            neu = wert and (not s["an"] or s["gleich"])
            s["an"], s["gleich"] = wert, False
            if neu:
                s["x"], s["y"] = max((a["x"] + schirme.flaeche(a)[0] for a in schirme.sichtbare(self.entwurf_) if a is not s), default=0), 0
        elif feld == "haupt":
            for a in self.entwurf_:
                a["haupt"] = a is s
        elif feld == "modus" and wert in {m for m, _ in s["modi"]}:
            raten = [r for m, r in s["modi"] if m == wert]
            s["modus"] = wert
            s["rate"] = s["wunschrate"] if wert == s["wunschmodus"] else min(raten, key=lambda r: (abs(r - s["rate"]) > 1, abs(r - 60)))
        elif feld == "rate":
            s["rate"] = float(wert)
        elif feld == "drehung" and wert in schirme.DREHUNGEN:
            s["drehung"] = wert
        elif feld == "spiegel" and wert in schirme.SPIEGEL:
            s["spiegel"] = wert
        elif feld == "groesse":
            s["groesse"] = max(50, min(500, int(wert)))
        schirme.nach_aenderung(self.entwurf_, vorher)
        self.beruehrt = True
        self.geaendert.emit()

    @pyqtSlot(str, int, int, int)
    def lege(self, name, x, y, spiel):
        if self.schirm(name) and not self.rest:
            schirme.lege(self.entwurf_, name, x, y, spiel)
            self.beruehrt = True
            self.geaendert.emit()

    @pyqtSlot(str, int, int, int, result="QVariant")
    def vorschau(self, name, x, y, spiel):
        """Wo der Schirm beim Loslassen landet, damit man es beim Ziehen schon sieht."""
        s = self.schirm(name)
        fest = [a for a in schirme.sichtbare(self.entwurf_) if a is not s]
        if not s or not fest:
            return {}
        s = {**s, "haupt": False}
        s["x"], s["y"] = schirme.naechster_platz(s, fest, x, y, spiel)
        b, h = schirme.flaeche(s)
        return {"x": s["x"], "y": s["y"], "breite": b, "hoehe": h, "text": self.lagetext(schirme.nachbar([s] + fest, name))}

    @staticmethod
    def lagetext(n):
        if not n:
            return ""
        a, seite, versatz = n
        wie = ("tiefer", "höher") if seite in ("links", "rechts") else ("weiter rechts", "weiter links")
        return f"{schirme.SEITEN[seite]} {a['nr']}, " + (f"{abs(versatz)} Punkte {wie[versatz < 0]}" if versatz else "gleiche Kante")

    @pyqtSlot(str, str, str, int)
    def stelle(self, name, bezug, seite, versatz):
        """Links, rechts, über oder unter einen anderen, um so viele Punkte versetzt."""
        if self.schirm(name) and not self.rest:
            schirme.stelle(self.entwurf_, name, bezug, seite, versatz)
            self.beruehrt = True
            self.geaendert.emit()

    def platz(self, s):
        """Angaben für die Karte „Platz“."""
        n = schirme.nachbar(self.entwurf_, s["name"])
        if not n:
            return None
        a, seite, versatz = n
        i = seite in ("links", "rechts")
        frei = schirme.flaeche(a)[i] - schirme.flaeche(s)[i]
        mm = a["breite_mm"] if a["drehung"] in ("left", "right") else a["hoehe_mm"]
        dichte = schirme.flaeche(a)[1] / mm if mm else 0      # Punkte je Millimeter
        return {"bezug": a["name"], "nr": a["nr"], "seite": seite, "versatz": versatz, "hoch": i, "frei": frei,
                "cm": round(abs(versatz) / dichte / 10, 1) if dichte else 0}

    def geordnet(self, liste, art):
        """Erweitern stellt die letzte erweiterte Anordnung wieder her, auch nach „Nur 1“ oder „Alle zeigen dasselbe“."""
        frueher = schirme.gemerkt(self.schirme_, self.merk.get("erweitert", {})) if art == "weiter" else None
        return frueher or schirme.ordne(liste, art)

    def merke_lage(self, liste):
        k = schirme.zusammenstellung(self.schirme_)
        self.merk.setdefault("lagen", {})[k] = schirme.kern(liste)
        self.kern.speichern.start()

    def merke_erweitert(self, k, liste):
        """Jede erweiterte Anordnung, auch eine nie bestätigte, damit „Erweitern“ und das Wiederanstecken sie zurückbringen."""
        if len(schirme.sichtbare(liste)) == len(liste) > 1 and self.merk.get("erweitert", {}).get(k) != schirme.kern(liste):
            self.merk.setdefault("erweitert", {})[k] = schirme.kern(liste)
            self.kern.speichern.start()

    @pyqtSlot(str)
    def ordne(self, art):
        if self.entwurf_ and not self.rest:
            weg = len(schirme.sichtbare(self.entwurf_)) < len(self.entwurf_)
            self.entwurf_ = self.geordnet(self.entwurf_, art) if weg else schirme.ordne(self.entwurf_, art)
            self.beruehrt = True
            self.geaendert.emit()

    @pyqtSlot()
    def verwerfen(self):
        self.beruehrt = False
        self.entwurf_ = [dict(s) for s in self.schirme_ if s["da"]]
        self.meldung_ = ""
        self.geaendert.emit()
        self.fristGeaendert.emit()

    @pyqtSlot()
    def suche(self):
        self.lies(True)

    # ------------------------------------------------------------ Anwenden, bestätigen, zurücknehmen
    @pyqtSlot()
    def anwenden(self):
        if self.rest or self.beschaeftigt:
            return
        self.vorher = [dict(s) for s in self.schirme_ if s["da"]]

        def da(ok, _fehler):
            if ok:
                self.meldung_ = ""
                self.rest = FRIST
                self.uhr.start()
            else:
                self.meldung_ = "Das kann der Bildschirm oder die Grafikkarte nicht. Es bleibt, wie es war."
                self.schicke(self.vorher)
            self.fristGeaendert.emit()
        self.schicke(self.entwurf_, da)

    def zaehle(self):
        self.rest -= 1
        if self.rest <= 0:
            self.zurueck()
        else:
            self.fristGeaendert.emit()

    @pyqtSlot()
    def behalten(self):
        if not self.rest:
            return
        self.uhr.stop()
        self.rest = 0
        self.merke_lage(self.entwurf_)
        self.fristGeaendert.emit()
        self.leser.start()

    @pyqtSlot()
    def zurueck(self):
        self.uhr.stop()
        self.rest = 0
        self.fristGeaendert.emit()
        if self.vorher:
            self.schicke(self.vorher)

    def schnell(self, art):
        """Win+P: sofort umschalten und merken."""
        if len(self.entwurf_) < 2:
            return False
        liste = self.geordnet([dict(s) for s in self.schirme_ if s["da"]], art)

        def da(ok, _f):
            if ok:
                self.merke_lage(liste)
            else:
                self.kern.selbstmeldung("Bildschirme", "Das hat nicht geklappt. Mehr Auswahl gibt es in den Einstellungen.")
        self.schicke(liste, da)
        return True

    # ------------------------------------------------------------ Anordnungen mit Namen
    @pyqtProperty("QVariantList", notify=geaendert)
    def anordnungen(self):
        aus = []
        for name, a in self.merk.get("namen", {}).items():
            liste = self.benannte(name)
            an = [s for s in liste or [] if s["an"]]
            aus.append({"name": name, "passt": liste is not None, "text": ", ".join(f"{s['titel']} {s['modus'].replace('x', ' × ')}" for s in an)})
        return aus

    def benannte(self, name):
        a = self.merk.get("namen", {}).get(name)
        return schirme.gemerkt(self.schirme_, {a["fuer"]: a["lage"]}) if a else None

    @pyqtSlot(str)
    def merkeAnordnung(self, name):
        name = name.strip()[:40]
        da = [s for s in self.schirme_ if s["da"]]
        if name and name.isprintable() and da and not self.anders:
            self.merk.setdefault("namen", {})[name] = {"fuer": schirme.zusammenstellung(self.schirme_), "lage": schirme.kern(da)}
            self.kern.speichern.start()
            self.geaendert.emit()

    @pyqtSlot(str)
    def vergissAnordnung(self, name):
        if self.merk.get("namen", {}).pop(name, None):
            self.kern.speichern.start()
            self.geaendert.emit()

    @pyqtSlot(str)
    def nimmAnordnung(self, name):
        """Stellt eine gemerkte Anordnung her; auch hier kommt nach der Frist ohne Bestätigung das alte Bild zurück."""
        if self.rest or self.beschaeftigt:
            return
        liste = self.benannte(name)
        if not liste:
            self.kern.selbstmeldung("Bildschirme", f"„{name}“ passt nicht zu den Bildschirmen, die gerade angesteckt sind." if name in self.merk.get("namen", {}) else f"Eine Anordnung „{name}“ gibt es nicht.")
            return
        self.entwurf_ = liste
        self.beruehrt = True
        self.geaendert.emit()
        if self.anders:
            self.kern.oeffne_einstellungen("bildschirm")     # dort steht die Frage, ob alles gut zu sehen ist
            self.anwenden()

    # ------------------------------------------------------------ Besonderes je Treiber, eigene Auflösung
    @pyqtSlot(str, str, str)
    def setzeEigen(self, name, was, wert):
        s = self.schirm(name)
        e = next((e for e in s["eigen"] if e["name"] == was), None) if s else None
        if not e or wert not in e["werte"]:
            return

        def da(code, _a, _f):
            if code == 0:
                self.merk.setdefault("werte", {}).setdefault(name, {})[was] = wert
                self.kern.speichern.start()
            self.lies()
        self.kern.befehle.los(["xrandr", "--output", name, "--set", was, wert], da)

    @pyqtSlot(str, int, int, int)
    def eigeneAufloesung(self, name, b, h, r):
        if not (self.schirm(name) and 320 <= b <= 7680 and 200 <= h <= 4320 and 24 <= r <= 240):
            self.meldung_ = "Diese Zahlen passen nicht. Beispiel: 1600 × 900 bei 60 Hz."
            self.fristGeaendert.emit()
            return

        def da(ok):
            self.meldung_ = "" if ok else "Diese Auflösung nimmt der Bildschirm nicht an."
            if ok:
                eigene = self.merk.setdefault("eigene", [])
                if [name, b, h, r] not in eigene:
                    eigene.append([name, b, h, r])
                self.kern.speichern.start()
            self.fristGeaendert.emit()
            self.lies()
        self.neuer_modus(name, b, h, r, da)

    def neuer_modus(self, name, b, h, r, fertig):
        def gerechnet(code, aus, _f):
            m = schirme.modeline(aus) if code == 0 else None
            if not m:
                fertig(False)
                return
            self.kern.befehle.los(["xrandr", "--newmode", m[0], *m[1]],      # gibt es ihn schon, scheitert das ohne Folgen
                                  lambda *_: self.kern.befehle.los(["xrandr", "--addmode", name, m[0]], lambda c, _a, _e: fertig(c == 0)))
        self.kern.befehle.los(["cvt", str(b), str(h), str(r)], gerechnet)

    @pyqtSlot()
    def zeigeNummern(self):
        self.nummern.emit()

    # ------------------------------------------------------------ Farben und Nachtlicht
    @pyqtSlot(str, str, int)
    def setzeFarbe(self, name, was, wert):
        if was in FARBEN:
            f = self.merk.setdefault("farben", {}).setdefault(name, {})
            f[was] = wert
            if wert == FARBEN[was]:
                del f[was]
            self.kern.speichern.start()
            self.farben()
            self.geaendert.emit()

    @pyqtSlot(str)
    def farbenZurueck(self, name):
        self.merk.setdefault("farben", {}).pop(name, None)
        self.kern.speichern.start()
        self.farben()
        self.geaendert.emit()

    # ------------------------------------------------------------ Farbprofile
    @pyqtProperty("QVariantList", notify=geaendert)
    def profile(self):
        """[[Datei, Name]]: gefundene ICC-Profile und die schon gewählten."""
        dateien = [p for o in (Path.home() / ".local/share/icc", Path("/var/lib/colord/icc"), Path("/usr/share/color/icc/colord"), Path("/usr/share/color/icc"))
                   if o.is_dir() for p in sorted(o.glob("*.ic[cm]"))]
        dateien += [Path(p) for p in self.merk.get("profile", {}).values() if os.path.isfile(p)]
        aus = []
        for p in dict.fromkeys(dateien):
            if p not in self.profilnamen:
                try:
                    self.profilnamen[p] = schirme.profil(p.read_bytes())[0] or p.stem
                except (OSError, ValueError, struct.error, IndexError):
                    self.profilnamen[p] = ""
            if self.profilnamen[p]:
                aus.append([str(p), self.profilnamen[p]])
        return aus

    @pyqtSlot(str, str)
    def setzeProfil(self, name, datei):
        if datei == "?":
            self.kern.befehle.los(["zenity", "--file-selection", "--title=Farbprofil wählen", "--file-filter=Farbprofile | *.icc *.icm *.ICC *.ICM"],
                                  lambda code, aus, _f: code == 0 and aus.strip() and self.setzeProfil(name, aus.strip()))
            return
        if datei:
            try:
                schirme.profil(Path(datei).read_bytes())
            except (OSError, ValueError, struct.error, IndexError):
                self.meldung_ = "Diese Datei ist kein Farbprofil, das Rastona lesen kann."
                self.fristGeaendert.emit()
                return
        profile = self.merk.setdefault("profile", {})
        profile.pop(name, None)
        if datei:
            profile[name] = datei
        self.meldung_ = ""
        self.fristGeaendert.emit()
        self.kern.speichern.start()
        self.farben(True)
        self.geaendert.emit()

    def kurven(self, name):
        """Farbkurven und Inhalt des gewählten Profils."""
        datei = self.merk.get("profile", {}).get(name)
        if not datei:
            return None, b""
        try:
            if not os.path.isfile(datei):       # der Pfad kann aus einer geladenen Datei stammen, eine Pipe hielte alles an
                return None, b""
            daten = Path(datei).read_bytes()
            return schirme.profil(daten)[1], daten
        except (OSError, ValueError, struct.error, IndexError) as e:
            print("rastona: Farbprofil:", e)
            return None, b""

    def nacht(self):
        """Wie stark das Nachtlicht gerade ist, 0 bis 1."""
        if not self.werte("nacht.an") or self.kern.spiel.gilt("nacht"):
            return 0.0
        art = self.werte("nacht.zeit")
        if art == "immer":
            return 1.0
        if art == "sonne":
            auf, unter = self.sonnenzeiten()
        else:
            unter, auf = schirme.minuten(self.werte("nacht.von")), schirme.minuten(self.werte("nacht.bis"))
        return schirme.nachtanteil(schirme.jetzt_in_minuten(), unter, auf, self.werte("nacht.weich"))

    def sonnenzeiten(self):
        j = datetime.datetime.now().astimezone()
        return schirme.sonne(*schirme.ort_der_zeitzone(zeitzone()), j.date(), j.utcoffset().total_seconds() / 60)

    @pyqtProperty(str, notify=geaendert)
    def sonnentext(self):
        auf, unter = self.sonnenzeiten()
        return f"Heute von {unter // 60}:{unter % 60:02} bis {auf // 60}:{auf % 60:02} Uhr"

    def farben(self, immer=False):
        """Schreibt die Farbtabellen, aber nur, wenn sich etwas geändert hat oder ein Bildschirm neu ist."""
        if not self.kann_randr:
            return
        # 0 % Stärke: 6500 K (neutral), 100 %: 2000 K
        kelvin = 6500 - 45 * self.werte("nacht.staerke") * self.nacht()
        eigene = self.merk.get("farben", {})
        profile = self.merk.get("profile", {})
        umkehren = self.werte("hilfe.farben") == "umkehren"
        soll = (round(kelvin), repr(eigene), repr(profile), umkehren)
        if soll == self.gesetzt and not immer or self.gesetzt is None and soll == (6500, "{}", "{}", False):
            return
        self.gesetzt = soll
        try:
            w = self.d.screen().root
            r = w.xrandr_get_screen_resources_current()
            nr = 0
            for a in r.outputs:
                i = self.d.xrandr_get_output_info(a, r.config_timestamp)
                if not i.crtc:
                    continue
                n = self.d.xrandr_get_crtc_gamma_size(i.crtc).size
                if n > 1:
                    f = {**FARBEN, **eigene.get(i.name, {})}
                    tabelle = schirme.rampe(n, schirme.lichtfarbe(kelvin), umkehren=umkehren, **f)
                    kurven, daten = self.kurven(i.name)
                    self.d.xrandr_set_crtc_gamma(i.crtc, n, *(schirme.durch_kurve(tabelle, kurven) if kurven else tabelle))
                    # Hier suchen Bildbearbeitungen das Profil (ICC Profiles in X).
                    a = self.d.intern_atom("_ICC_PROFILE" + (f"_{nr}" if nr else ""))
                    if daten:
                        w.change_property(a, Xatom.CARDINAL, 8, daten)
                    elif self.profil_gesetzt:
                        w.delete_property(a)
                nr += 1
            self.profil_gesetzt = bool(profile)
            self.d.flush()
        except Exception as e:      # ein Bildschirm kann mitten darin verschwinden
            print("rastona: Farben:", e)


def zeitzone():
    try:
        return re.sub(r".*zoneinfo/(posix/)?", "", os.path.realpath("/etc/localtime"))
    except OSError:
        return ""


def beim_anmelden(e, still):
    """Stellt vor dem Start der Oberfläche die gemerkte Anordnung her. True, wenn es eine gab."""
    merk = e["bildschirme"]
    for name, b, h, r in [x for x in merk.get("eigene", []) if isinstance(x, list) and len(x) == 4]:
        m = schirme.modeline(still("cvt", str(b), str(h), str(r)))
        if m:
            still("xrandr", "--newmode", m[0], *m[1])
            still("xrandr", "--addmode", str(name), m[0])
    if not merk.get("lagen"):
        return False
    jetzt = schirme.lies(still("xrandr", "--verbose"))
    liste = schirme.gemerkt(jetzt, merk["lagen"])
    if liste:
        for b in schirme.befehle(liste, jetzt):
            still(*b)
    return bool(liste)
