"""Das Fenster der Fehlersuche. Was geprüft wird, steht in fehlersuche.py und handyhilfe.py."""
import json
import os
import shutil
import subprocess
import threading
import time

from . import eigenfenster, fehlersuche, handy, handyhilfe, handyweb, netzlage

GEDULD = 45     # Sekunden, bis die Seite von selbst sagt, was sie bemerkt hat


def helfer_klasse():
    from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSlot
    from PyQt6.QtGui import QGuiApplication

    class Helfer(eigenfenster.grundklasse()):
        def __init__(self, thema="", variante=""):
            super().__init__()
            self.runde, self.kasten, self.bemerkt, self.vorher, self.seit = 0, None, set(), {}, 0
            self.werte_ = {"thema": "", "name": "", "frage": "", "variante": "", "varianten": [], "feld": "", "eingabe": "", "laeuft": False, "urteil": "", "ergebnisse": [], "selbst": [], "angaben": [],
                           "zeile": "", "code": "", "adresse": "", "test": {}, "handy": {}, "fertig": False}
            self.uhr = QTimer(self, interval=1000)
            self.uhr.timeout.connect(self.sieh_nach)
            if thema:
                self.waehle(thema, variante)

        themen = pyqtProperty(str, lambda s: json.dumps([{"id": t[0], "name": t[1], "frage": t[2], "zeichen": t[3]} for t in fehlersuche.THEMEN]), constant=True)
        ports = pyqtProperty(str, lambda s: json.dumps(fehlersuche.liste_anschluesse()), constant=True)

        @pyqtSlot(str, str)
        def waehle(self, thema, variante=""):
            """Ein Thema öffnen; leer: zurück zur Übersicht."""
            self.halte()
            t = fehlersuche.thema(thema)
            self.runde += 1
            leer = {"eingabe": "", "ergebnisse": [], "urteil": "", "laeuft": False, "handy": {}, "zeile": "", "angaben": []}
            if not t:
                self.setze(**leer, thema="", name="", frage="", variante="", varianten=[], feld="", selbst=[])
                return
            self.setze(**leer, thema=thema, name=t[1], frage=t[2], variante=variante or (t[4][0][0] if t[4] else ""), varianten=[{"id": k, "name": n} for k, n in t[4]], feld=t[5], selbst=list(t[7]))
            self.pruefe()

        @pyqtSlot()
        def pruefe(self):
            w = self.werte_
            if not w["thema"]:
                return
            self.runde += 1
            runde, a = self.runde, (w["thema"], w["variante"], w["eingabe"])

            def arbeit():
                try:
                    return fehlersuche.pruefe(*a), fehlersuche.angaben(*a)
                except Exception as f:      # Gerade die Fehlersuche soll nicht wortlos stehen bleiben.
                    return [handyhilfe.p(handyhilfe.ACHTUNG, "Rastona konnte hier nicht alles nachsehen", f"{type(f).__name__}: {f}")], []

            def da(e):
                if runde == self.runde:
                    self.setze(laeuft=False, ergebnisse=e[0], urteil=fehlersuche.urteil(e[0]), angaben=[{"name": n, "wert": v} for n, v in e[1]])
            self.setze(laeuft=True, zeile="")
            self.hinten(arbeit, da)

        @pyqtSlot(str)
        def frage(self, eingabe):
            self.setze(eingabe=eingabe.strip()[:300])
            self.pruefe()

        @pyqtSlot(int)
        def hilf(self, i):
            """Der Knopf an einem Ergebnis"""
            t = self.werte_["ergebnisse"][i]["tun"] if 0 <= i < len(self.werte_["ergebnisse"]) else None
            if not t:
                return
            was = t["was"]
            if was[0] == "fehlersuche":
                self.waehle(was[1], "")
            elif was[0] in ("tue", "neustart"):
                def arbeit():
                    try:
                        return subprocess.run([shutil.which("rastona") or "/usr/bin/rastona", *was], stdin=subprocess.DEVNULL, capture_output=True, timeout=15).returncode
                    except (OSError, subprocess.SubprocessError):
                        return 1

                def da(code):
                    if code:
                        self.setze(zeile="Das geht nur, wenn du mit „Rastona“ angemeldet bist.")
                    elif was == ["tue", "stumm"]:
                        QTimer.singleShot(400, self.pruefe)
                self.hinten(arbeit, da)
            else:
                eigenfenster.starte(*was)

        @pyqtSlot(str)
        def kopiere(self, text):
            QGuiApplication.clipboard().setText(text)

        @pyqtSlot()
        def kopiereAngaben(self):
            self.kopiere(fehlersuche.als_text([(a["name"], a["wert"]) for a in self.werte_["angaben"]]))

        @pyqtSlot()
        def kopierePorts(self):
            self.kopiere("\n".join(f"{z['name']}, {z['richtung']}: {z['was']} ({z['text']})" for z in fehlersuche.liste_anschluesse()))

        # ---- Test mit dem Handy
        def halte(self):
            self.uhr.stop()
            if self.kasten:
                k, self.kasten = self.kasten, None
                k.melde = k.klopft = lambda *_: None
                threading.Thread(target=k.halte, daemon=True).start()
            self.setze(code="", adresse="", test={}, fertig=False)

        @pyqtSlot()
        def halteTest(self):
            self.halte()

        @pyqtSlot()
        def teste(self):
            """Zeigt eine Seite wie „Handy“ und merkt sich, wie weit das Handy kommt."""
            self.halte()
            ip = next((a for _, a in handyweb.adressen()), "")
            if not ip:
                self.pruefe()
                return
            k = handyweb.Briefkasten(handy.zielordner(), os.uname().nodename, self.farben_["akzent"], self.farben_["akzenttext"],
                                     lambda was, _w: self.rufe(lambda: self.kasten is k and self.merke(was)), lambda was: self.rufe(lambda: self.kasten is k and self.merke(was)))
            try:
                k.starte(ip)
            except OSError:
                self.pruefe()
                return
            self.kasten, self.bemerkt, self.vorher, self.seit = k, set(), netzlage.nachbarn(), time.monotonic()
            self.setze(code=handy.bilddaten(k.adresse), adresse=k.adresse)
            self.uhr.start()

        def merke(self, was):
            self.bemerkt.add(was)
            if was in ("da", "tls", "falsch"):
                self.werte()

        def sieh_nach(self):
            if time.monotonic() - self.seit > GEDULD and not self.werte_["test"]:
                self.werte()

        @pyqtSlot()
        def werte(self):
            """Was hat der Rechner bis jetzt vom Handy bemerkt?"""
            _, router = netzlage.standardweg()
            neue = [ip for ip, mac in netzlage.nachbarn().items() if mac and not self.vorher.get(ip) and ip != router]
            self.setze(test=handyhilfe.diagnose(self.bemerkt, neue), fertig="da" in self.bemerkt)

        @pyqtSlot(str)
        def sucheHandy(self, ip):
            self.setze(handy={"stand": handyhilfe.INFO, "name": "Rastona sieht nach …", "text": "", "schritte": [], "tun": None, "befehl": ""})

            def arbeit():
                s = netzlage.suche(ip)
                return s, handyhilfe.wo_ist(s, handy.firewall()), fehlersuche.angaben("handy", "teilen", s["ip"] if s["art"] in ("innen", "getrennt") else "")
            self.hinten(arbeit, lambda e: self.setze(handy=e[1], angaben=[{"name": n, "wert": v} for n, v in e[2]] + ([{"name": "MAC des Handys", "wert": e[0]["mac"]}] if e[0]["mac"] else [])))

        def ende(self):
            if self.kasten:
                self.kasten.halte()

    return Helfer
