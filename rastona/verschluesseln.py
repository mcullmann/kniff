"""„Verschlüsseln“: ein Fenster für Geheimfächer, verschlüsselte Laufwerke, Dateien zum Verschicken und die Frage, ob der Rechner geschützt ist.

  rastona verschluesseln                      Überblick
  rastona verschluesseln DATEI …              diese Dateien verschlüsseln
  rastona verschluesseln --oeffne FACH        nach dem Passwort fragen und das Fach in „Dateien“ zeigen
  rastona verschluesseln --schliesse [FACH]   ein Fach oder alle schließen, ohne Fenster
  rastona verschluesseln --rechner            sagt, ob die Festplatte verschlüsselt ist: ja, teils, nein oder unklar
  rastona verschluesseln --sperren            alle schließen, die beim Sperren zugehen sollen, ohne Fenster

Passwörter und Rettungsschlüssel stehen nur im Arbeitsspeicher dieses Vorgangs und gehen über Pipes weiter.
In QML heißt das Objekt „D“, weil es sich die Bausteine mit „Dateien“ teilt.
"""
import base64
import errno
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import geheim, laufwerke, rettung, zuruf

FEHLER = (geheim.Fehler, laufwerke.Fehler)
WERKZEUGE = {"bef:gocryptfs": "fach", "bef:cryptsetup": "laufwerk", "bef:udisksctl": "laufwerk", "bef:7z/7zz/7za": "senden"}


def groesse(n):
    from .auskunft import groesse as g
    return g(n)


# ---------------------------------------------------------------- Dateien zum Verschicken (7z oder ZIP, AES-256)
def packer():
    return next((p for p in map(shutil.which, ("7z", "7zz", "7za")) if p), "")


def ruf7z(a, passwort, wo=None):
    if "\n" in passwort or "\r" in passwort:
        raise geheim.Fehler("Ein Passwort darf keinen Zeilenumbruch enthalten.")
    if not packer():
        raise geheim.Fehler("Dafür fehlt der Baustein „7zip“.")
    # Ohne Terminal liest 7z das Passwort von der Eingabe; beim Packen fragt es zur Sicherheit zweimal.
    r = subprocess.run([packer(), *a], input=f"{passwort}\n{passwort}\n".encode(), capture_output=True, env={**os.environ, "LC_ALL": "C.UTF-8"}, cwd=wo)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def freier_name(ordner, stamm, endung):
    n, p = 2, Path(ordner) / (stamm + endung)
    while os.path.lexists(p):
        p, n = Path(ordner) / f"{stamm} ({n}){endung}", n + 1
    return p


def schlicht(name):
    """Name ohne alles, was 7z beim Speichern oder Anzeigen umschreiben könnte."""
    return re.sub(r"[^\w .*?()&$+,;=@~#%-]", "_", os.fsencode(name).decode("utf-8", "replace"))


def inhalt(archiv, passwort):
    """Was in einem Archiv zuoberst liegt. -spd: Zeichen wie * und ? sind Teil des Namens und keine Platzhalter."""
    code, text = ruf7z(["l", "-slt", "-ba", "-spd", "-bd", "--", str(archiv)], passwort)
    if code:
        raise geheim.Fehler("Die Prüfung der verschlüsselten Datei ist gescheitert. Es wurde nichts angelegt.")
    return {schlicht(z.split("/")[0]) for z in re.findall(r"^Path = (.*)$", text, re.M)}


def verpacke(pfade, passwort, art="7z"):
    """Packt Dateien verschlüsselt neben die erste und prüft das Ergebnis. Gibt den Pfad zurück."""
    pfade = [Path(os.path.abspath(p)) for p in pfade]
    if weg := next((p for p in pfade if not p.exists()), None):
        raise geheim.Fehler(f"„{weg.name}“ gibt es nicht mehr.")
    if art == "zip" and not passwort.isascii():      # das Format sagt nicht, wie Umlaute gemeint sind; 7-Zip lehnt sie ab
        raise geheim.Fehler("Bei ZIP darf das Passwort kein ä, ö, ü oder ß haben. Nimm ein anderes oder das Format 7z.")
    ordner = pfade[0].parent
    if not os.access(ordner, os.W_OK):
        raise geheim.Fehler("In diesem Ordner darfst du nichts ablegen. Kopiere die Dateien zuerst woandershin.")
    ziel = freier_name(ordner, pfade[0].name if pfade[0].is_dir() else pfade[0].stem, "." + art)
    with tempfile.TemporaryDirectory(prefix=".rastona-", dir=ordner) as t:
        neu = Path(t) / ziel.name
        code, text = ruf7z(["a", "-t" + art, *(["-mhe=on"] if art == "7z" else ["-mem=AES256"]), "-spd", "-p", "-bd", "--", str(neu), *map(str, pfade)], passwort)
        if code or not neu.is_file():
            raise geheim.Fehler("Das Verschlüsseln hat nicht geklappt." + (" Der Platz reicht nicht." if "space" in text else " Lässt sich jede Datei lesen?"))
        if ruf7z(["t", "-bd", "--", str(neu)], passwort)[0] or not ruf7z(["t", "-bd", "--", str(neu)], passwort + "x")[0]:
            raise geheim.Fehler("Die Prüfung der verschlüsselten Datei ist gescheitert. Es wurde nichts angelegt.")
        if (drin := inhalt(neu, passwort)) != {schlicht(p.name) for p in pfade}:
            print("rastona: im Archiv steht", sorted(drin), file=sys.stderr)
            raise geheim.Fehler("In der verschlüsselten Datei lag nicht genau das, was du ausgewählt hast. Es wurde nichts angelegt.")
        os.chmod(neu, 0o600)
        ziel = freier_name(ordner, ziel.name.removesuffix("." + art), "." + art)
        os.rename(neu, ziel)
    return str(ziel)


def packe_aus(pfad, passwort):
    pfad = Path(os.path.abspath(pfad))
    ziel = freier_name(pfad.parent, pfad.stem, "")
    with tempfile.TemporaryDirectory(prefix=".rastona-", dir=pfad.parent) as t:
        o = Path(t) / "x"
        code, text = ruf7z(["x", "-bd", "-y", "-o" + str(o), "--", str(pfad)], passwort)
        if code:
            raise geheim.Falsch("Das passt nicht. Achte auf große und kleine Buchstaben.") if "assword" in text else geheim.Fehler("Diese Datei lässt sich nicht auspacken.")
        os.rename(o, ziel)
    return str(ziel)


# ---------------------------------------------------------------- Ohne Fenster
def merker():
    from .tresor import Tresor
    return Tresor(True)


def zeige_ordner(pfad, markiert=False):
    subprocess.Popen([*zuruf.rastona(), "dateien", *(["--zeige"] if markiert else []), pfad], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)


def melde(text):
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", ("Rastona", 0, "rastona-verschluesseln", "Verschlüsseln", text, [], {}, -1)), None, Gio.DBusCallFlags.NONE, 3000)
    except GLib.Error:
        pass


def ohne_fenster(a):
    geheim.raeume_alle()
    if len(a) == 2:
        f = geheim.finde(a[1])
        if not f:
            print("Dieses Geheimfach gibt es nicht.", file=sys.stderr)
            return 1
        try:
            f["offen"] and geheim.schliesse(f["offen"])
        except geheim.Fehler as e:
            print(e, file=sys.stderr)
            return 1
        return 0
    rest = geheim.schliesse_alle(nur_sperren=a[0] == "--sperren")
    if rest:
        text = f"Noch offen, weil ein Programm es benutzt: {', '.join(rest)}"
        print(text, file=sys.stderr)
        melde(text)
    return 1 if rest else 0


# ---------------------------------------------------------------- Das Fenster
def helfer_klasse():
    from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

    from . import dateiverwalter, design, einstellungen, skins, system

    class Helfer(QObject):
        geaendert = pyqtSignal()
        standGeaendert = pyqtSignal()
        schluss = pyqtSignal()
        meldung = pyqtSignal(str, bool)
        nachVorn = pyqtSignal()
        _ruf = pyqtSignal(object)

        def __init__(self, dateien=(), oeffne=""):
            super().__init__()
            self._ruf.connect(lambda f: f())
            self.schrift = design.schriftart()
            self.farben_ = self.lies_skin()
            self.dateien, self.gleich_weg = [os.path.abspath(p) for p in dateien], bool(oeffne)
            self.passwort, self.schluessel, self.plan, self.lauf, self.auftrag, self.halt = "", "", {}, 0, None, False
            fehlt = {WERKZEUGE[b["probe"]] for b in system.fehlende() if b["probe"] in WERKZEUGE}
            bausteine = [b for b in system.bausteine() if WERKZEUGE.get(b["probe"]) in fehlt]
            self.w_ = {"stand": "start", "zeile": "", "faecher": [], "laufwerke": [], "rechner": {"stand": "", "teile": [], "geraet": ""}, "fach": {}, "laufwerk": {}, "zweck": "", "schluessel": [], "frage": 0,
                       "titel": "", "text": "", "anteil": -1, "ziel": "", "dateien": [os.path.basename(p) for p in self.dateien], "archiv": len(self.dateien) == 1 and self.dateien[0].lower().endswith((".7z", ".zip")),
                       "fehlt": sorted(fehlt), "holen": system.befehl_fuer([b for b in bausteine if not system.vorhanden(b["probe"])]), "schluessellager": {}, "originale": False, "backup": self.hat_backup()}
            geheim.raeume_alle()
            self.w_["faecher"] = geheim.liste()
            if oeffne:
                f = geheim.finde(oeffne)
                if not f and geheim.ist_fach(oeffne):
                    geheim.merke(os.path.abspath(oeffne))
                    self.w_["faecher"] = geheim.liste()
                    f = geheim.finde(oeffne)
                if f:
                    QTimer.singleShot(0, lambda: self.willOeffnen(f["ort"]))
                else:
                    self.w_["zeile"] = "Dieses Geheimfach gibt es nicht."
            elif self.dateien:
                self.w_["stand"] = "auspacken" if self.w_["archiv"] else "dateien"
            self.lies_neu(True)
            self.uhr = QTimer(self, interval=3000)
            self.uhr.timeout.connect(self.lies_neu)
            self.uhr.start()

        # ---- Grundlagen
        @staticmethod
        def hat_backup():
            return (Path(__file__).parent / "backup.py").exists()

        def lies_skin(self):
            e = einstellungen.Einstellungen()
            alle = skins.alle_skins()
            grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
            try:
                s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
            except (ValueError, TypeError, KeyError):
                s = skins.fertig(grund, {}, skins.stark(e))
            self.bastler_ = e["system"].get("rastona.erweitert") is True
            f = dateiverwalter.farben(s)
            return {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": skins.tempo(s, e), "schrift": self.schrift, "ordner": f["akzent"]}

        farben = pyqtProperty("QVariant", lambda s: s.farben_, constant=True)
        w = pyqtProperty("QVariant", lambda s: s.w_, notify=geaendert)
        stand = pyqtProperty(str, lambda s: s.w_["stand"], notify=standGeaendert)
        kurz = pyqtProperty(bool, lambda s: s.gleich_weg, constant=True)      # nur nach dem Passwort fragen
        bastler = pyqtProperty(bool, lambda s: s.bastler_, constant=True)

        def setze(self, **neu):
            alt = self.w_["stand"]
            self.w_ = {**self.w_, **neu}
            self.geaendert.emit()
            if self.w_["stand"] != alt:
                self.standGeaendert.emit()

        def lies_neu(self, erstes=False):
            """Liest Fächer und Laufwerke im Hintergrund neu; gemeldet wird nur, was sich geändert hat."""
            if getattr(self, "liest", False) or not erstes and self.w_["stand"] not in ("start", "fach", "laufwerk", "rechner", "waehlen", "dateien"):
                return
            self.liest = True

            def arbeit():
                neu = {}
                try:
                    neu = {"faecher": geheim.liste(), "laufwerke": self.schoene_laufwerke()}
                    if erstes:
                        neu["rechner"] = laufwerke.rechner()
                except Exception as f:      # noqa: BLE001  Der Faden darf nicht still verschwinden, sonst läse das Fenster nie wieder.
                    print("rastona:", repr(f), file=sys.stderr)

                def da():
                    self.liest = False
                    if any(self.w_[k] != v for k, v in neu.items()):
                        for k, n, id in (("fach", "faecher", "ort"), ("laufwerk", "laufwerke", "geraet")):
                            if self.w_[k] and n in neu and self.w_["stand"] in ("start", "fach", "laufwerk"):       # nicht zwischen Bestätigen und Löschen
                                neu[k] = {**self.w_[k], **next((x for x in neu[n] if x[id] == self.w_[k][id]), {})}      # „teil“ und Co. bleiben stehen
                        self.setze(**neu)
                self._ruf.emit(da)
            threading.Thread(target=arbeit, daemon=True).start()

        def schoene_laufwerke(self):
            aus = []
            for k in laufwerke.liste():
                if k["system"] or not (k["wechsel"] or self.bastler_):
                    continue
                aus.append({**k, "umfang": groesse(k["groesse"]), "inhaltstext": ", ".join(f"„{i['name']}“" for i in k["inhalt"])})
            return aus

        def tue(self, titel, arbeit, danach, text="", hier=False):
            """Führt etwas im Hintergrund aus. Scheitert es, steht der Grund dort, wo man herkam. hier: ohne die Seite zu wechseln."""
            self.lauf += 1
            nr, vorher = self.lauf, {k: self.w_[k] for k in ("stand", "titel", "text")}
            self.halt = False
            self.setze(zeile="", titel=titel, text=text, anteil=-1, laeuft=True, **({} if hier else {"stand": "arbeit"}))

            def los():
                try:
                    erg, fehler = arbeit(), ""
                except FEHLER as f:
                    erg, fehler = None, str(f)
                except geheim.Abbruch:
                    erg, fehler = None, "Abgebrochen. Es ist alles wie vorher."
                except Exception as f:      # noqa: BLE001
                    print("rastona:", repr(f), file=sys.stderr)
                    erg, fehler = None, f"Das hat nicht geklappt. ({geheim.grund(f) if isinstance(f, OSError) else type(f).__name__})"

                def da():
                    if nr != self.lauf:
                        return
                    self.auftrag = None
                    if fehler:
                        self.setze(**vorher, zeile=fehler, laeuft=False, faecher=geheim.liste())
                    else:
                        self.setze(laeuft=False)      # melden, sonst weigert sich das Fenster noch, zuzugehen
                        danach(erg)
                self._ruf.emit(da)
            threading.Thread(target=los, daemon=True).start()

        def fortschritt(self, anteil, text=None):
            self._ruf.emit(lambda: self.setze(anteil=anteil, **({"text": text} if text else {})))

        def fertig(self, titel, text="", ziel="", **mehr):
            self.vergiss_geheimes()
            self.setze(stand="fertig", titel=titel, text=text, ziel=ziel, zeile="", faecher=geheim.liste(), **mehr)

        def vergiss_geheimes(self):
            self.passwort = self.schluessel = ""
            self.plan = {}
            self.w_["schluessel"] = []

        @pyqtSlot(str)
        def gehe(self, stand):
            if self.w_.get("laeuft"):
                return
            self.vergiss_geheimes()
            self.setze(stand=stand, zeile="", originale=False, faecher=geheim.liste())
            self.lies_neu()

        @pyqtSlot()
        def halteAn(self):
            self.halt = True
            if self.auftrag:
                self.auftrag.halt()

        # ---- Passwörter
        @pyqtSlot(result=str)
        def vorschlag(self):
            return rettung.passwortvorschlag()

        @pyqtSlot(str, result="QVariantList")
        def guete(self, p):
            return list(rettung.guete(p))

        def pruefe_neues(self, p, p2):
            """Der Grund, warum dieses Passwort nicht geht, oder leer."""
            stufe, text = rettung.guete(p)
            if not p:
                return "Denk dir ein Passwort aus oder lass dir eines vorschlagen."
            if stufe == 0:
                return text
            return "" if p == p2 else "Die beiden Passwörter sind nicht gleich."

        # ---- Neues Fach, neues Laufwerk: Passwort, Zettel, anlegen
        @pyqtSlot(str)
        def neu(self, geraet):
            """Leer: ein Geheimfach. Sonst das Laufwerk, dessen Löschen gerade bestätigt wurde."""
            k = self.w_["laufwerk"] if geraet else {}       # genau das bestätigte; was inzwischen am selben Platz steckt, weist der Helfer ab
            self.setze(stand="neu", zweck="laufwerk" if geraet else "fach", laufwerk=k, wo="", zeile="")

        @pyqtSlot(str)
        def frageLaufwerk(self, geraet):
            k = next((k for k in self.w_["laufwerke"] if k["geraet"] == geraet), None)
            if k:
                self.setze(stand="loeschen", laufwerk=k, zeile="")

        @pyqtSlot(str, str, str, bool, str)
        def weiter(self, name, p, p2, mit_zettel, bastler):
            zweck, name = self.w_["zweck"], name.strip()
            b = json.loads(bastler)
            zeile = self.pruefe_neues(p, p2)
            if zweck == "fach" and not zeile:
                try:
                    geheim.freier_ort(name, b.get("wo") or None)
                except geheim.Fehler as f:
                    zeile = str(f)
            if not name:
                zeile = "Gib ihm noch einen Namen."
            if zeile:
                self.setze(zeile=zeile)
                return
            self.passwort, self.plan = p, {"name": name, "bastler": b}
            if mit_zettel:
                self.zeige_zettel()
            else:
                self.schluessel = ""
                self.fuehreAus("")

        def zeige_zettel(self):
            self.schluessel = rettung.neuer_schluessel()
            self.setze(stand="zettel", schluessel=rettung.gruppen(self.schluessel), frage=secrets.randbelow(rettung.GRUPPEN) + 1, zeile="", name=self.plan["name"])

        @pyqtSlot(str)
        def fuehreAus(self, gruppe):
            """Legt an oder tauscht den Zettel, aber erst, wenn eine zufällige Gruppe vom Zettel stimmt."""
            if self.schluessel and rettung.rein(gruppe) != rettung.gruppen(self.schluessel)[self.w_["frage"] - 1]:
                self.setze(zeile=f"Das ist nicht Gruppe {self.w_['frage']}. Sieh auf deinem Zettel nach.")
                return
            zweck, name, b, p, s = self.w_["zweck"], self.plan["name"], self.plan["bastler"], self.passwort, self.schluessel
            if zweck == "fach":
                def arbeit():
                    ort = geheim.lege_an(name, p, s, b.pop("wo", "") or None, **b)
                    f = geheim.finde(ort)
                    return geheim.oeffne(f, p)

                def da(offen):
                    if self.dateien and not self.w_["archiv"]:
                        self.vergiss_geheimes()
                        self.lege_hinein(offen)
                    else:
                        self.fertig(f"„{name}“ ist fertig und offen", "Alles, was du hineinlegst, ist verschlüsselt. Du findest es in „Dateien“ an der Seite. Dort schließt du es auch wieder.", offen)
                self.tue("Dein Geheimfach entsteht …", arbeit, da)
            elif zweck == "laufwerk":
                k = self.w_["laufwerk"]
                gross = b.get("ueberschreiben")
                self.auftrag = a = laufwerke.Auftrag("formatiere", k["geraet"], lambda z: self.fortschritt(z["anteil"], z["schritt"] + " …"), groesse=k["groesse"], seriennummer=k["seriennummer"], kennung=k["kennung"],
                                                     name=name, passwort=p, rettung=s, **b)

                def arbeit():
                    teil = a.lauf()["teil"]
                    try:
                        return laufwerke.oeffne(teil, p)
                    except laufwerke.Fehler as f:       # verschlüsselt ist es; nur das Öffnen will nicht
                        print("rastona:", f, file=sys.stderr)
                        return ""
                self.tue("Das Laufwerk wird verschlüsselt …", arbeit, lambda ort: self.fertig(
                    f"„{name}“ ist verschlüsselt", "Beim Anstecken fragt der Rechner ab jetzt nach dem Passwort." + ("" if ort else " Stecke das Laufwerk einmal ab und wieder an."), ort),
                    "Lass das Laufwerk angesteckt." + (" Das Überschreiben dauert bei großen Laufwerken mehrere Stunden." if gross else ""))
                self.auftrag = a
            elif zweck == "neuerzettel":
                f, k = self.w_["fach"], self.plan.get("teil")

                def arbeit():
                    if k:
                        laufwerke.Auftrag("zettel", k, passwort=p, neu=s).lauf()
                    else:
                        geheim.mache_rettung(f["ort"], p, s)
                self.tue("Der neue Zettel wird gültig …", arbeit, lambda _: self.fertig("Der neue Zettel gilt", "Gab es vorher einen Zettel von Rastona, öffnet er jetzt nichts mehr. Du kannst ihn zerreißen."),
                         "Das dauert bis zu einer Minute.")

        # ---- Der Zettel
        def zettel(self):
            zweck = self.w_["zweck"]
            art = self.plan.get("art") or ("laufwerk" if zweck == "laufwerk" else "fach")
            name = self.plan["name"]
            ort = str(Path(self.plan["bastler"].get("wo") or geheim.heimat()) / (name + geheim.ENDUNG)) if zweck == "fach" else self.w_["fach"].get("ort", "") if art == "fach" else ""
            hilfe = "Mit dem freien Programm gocryptfs, im verschlüsselten Ordner: gocryptfs -config rettung.conf daten ~/offen" if art == "fach" \
                else "Jedes Linux mit cryptsetup öffnet LUKS: sudo cryptsetup open /dev/… offen, dann diesen Schlüssel eintippen."
            return rettung.zettel(name, self.schluessel, art, ort.replace(str(Path.home()), "~", 1), hilfe)

        @pyqtSlot()
        def drucke(self):
            drucker = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout if shutil.which("lpstat") and shutil.which("lp") else ""
            if ":" not in drucker:
                self.meldung.emit("Es ist kein Drucker eingerichtet. Schreib den Schlüssel ab, das geht genauso gut.", False)
                return
            basis = os.environ.get("XDG_RUNTIME_DIR")
            with tempfile.TemporaryDirectory(prefix="rastona-zettel-", dir=basis if basis and os.path.isdir(basis) else None) as t:       # liegt nur im Arbeitsspeicher
                rettung.als_pdf(self.zettel(), t + "/zettel.pdf")
                gut = not subprocess.run(["lp", "-t", "Rettungszettel", t + "/zettel.pdf"], capture_output=True).returncode
            self.meldung.emit("Der Zettel kommt gleich aus dem Drucker." if gut else "Der Drucker nimmt den Zettel nicht an. Schreib den Schlüssel ab.", False)

        @pyqtSlot()
        def speichereZettel(self):
            html, name = self.zettel(), self.plan["name"]

            def arbeit():
                r = subprocess.run(["zenity", "--file-selection", "--save", "--title=Wohin mit dem Zettel? Am besten auf einen USB-Stick", f"--filename={Path.home()}/Rettungszettel {name}.pdf"], capture_output=True, text=True)
                p = r.stdout.rstrip("\n")
                if r.returncode or not p:
                    return

                def schreibe():
                    try:
                        if os.path.lexists(p):
                            raise FileExistsError(errno.EEXIST, "")
                        rettung.als_pdf(html, p)
                        self.meldung.emit("Gespeichert. Auf diesem Rechner nützt der Zettel dir nichts, wenn er kaputtgeht: Leg ihn woandershin.", False)
                    except OSError as f:
                        self.meldung.emit(f"Das ging nicht: {geheim.grund(f)}.", False)
                self._ruf.emit(schreibe)
            threading.Thread(target=arbeit, daemon=True).start()

        # ---- Öffnen und schließen
        @pyqtSlot(str)
        def willOeffnen(self, id):
            """id: Ordner eines Fachs oder Gerät eines Laufwerks"""
            f = next((f for f in self.w_["faecher"] if f["ort"] == id), None)
            if f and f["offen"]:
                zeige_ordner(f["offen"])
                self.gleich_weg and self.schluss.emit()
                return
            if f:
                self.setze(stand="oeffnen", fach=f, laufwerk={}, zeile="")
                if f["merken"]:
                    self.aus_schluesselbund(f)
                return
            k = next((k for k in self.w_["laufwerke"] if any(s["teil"] == id for s in k["schloesser"])), None)
            if k:
                s = next(s for s in k["schloesser"] if s["teil"] == id)
                if s["ort"]:
                    zeige_ordner(s["ort"])
                else:
                    self.setze(stand="oeffnen", fach={}, laufwerk={**k, "teil": id, "schlossart": s["art"], "version": s["version"], "anzeige": s["name"]}, zeile="")

        def aus_schluesselbund(self, f):
            def arbeit():
                from .tresor import Zu
                try:
                    p = merker().lies("geheim:" + f["ort"]).get("passwort", "")
                except Zu as e:
                    raise geheim.Fehler(str(e)) from None
                if not p:
                    raise geheim.Fehler("Im Schlüsselbund steht kein Passwort mehr.")
                return geheim.oeffne(f, p)
            self.tue("Öffnet …", arbeit, self.offen, hier=True)

        @pyqtSlot(str, bool)
        def oeffne(self, p, merken):
            f, k = self.w_["fach"], self.w_["laufwerk"]
            if not p:
                return
            if k:
                self.tue("Öffnet …", lambda: laufwerke.oeffne(k["teil"], p), self.offen, hier=True)
                return
            zettel = rettung.lies(p) if f["zettel"] else None

            def arbeit():
                try:
                    o = geheim.oeffne(f, p)
                except geheim.Falsch:
                    if not zettel:
                        raise
                    return geheim.oeffne(f, zettel, mit_zettel=True)      # jemand hat den Schlüssel vom Zettel gleich hier eingetippt
                if merken:
                    from .tresor import Zu
                    try:
                        merker().schreibe("geheim:" + f["ort"], f"Geheimfach {f['name']}", {"passwort": p})
                        geheim.merke(f["ort"], merken=True)
                    except Zu as e:
                        self.meldung.emit(str(e), False)
                return o
            self.tue("Öffnet …", arbeit, self.offen, hier=True)

        def offen(self, ort):
            if weg := self.w_["fach"].get("beiseite"):
                melde(f"An der Stelle des Fachs lagen Dateien, die nicht verschlüsselt sind. Sie liegen jetzt in „{Path(weg).name}“.")
            if self.dateien and self.w_["fach"] and not self.gleich_weg:
                self.lege_hinein(ort)
                return
            zeige_ordner(ort)
            if self.gleich_weg:
                self.schluss.emit()
            else:
                self.gehe("start")

        @pyqtSlot(str, bool)
        def schliesse(self, id, trotzdem):
            f = next((f for f in self.w_["faecher"] if f["ort"] == id), None)
            if f and f["offen"]:
                def arbeit():
                    try:
                        geheim.schliesse(f["offen"], trotzdem)
                        return ""
                    except geheim.Belegt as e:
                        return str(e)
                self.tue("Schließt …", arbeit, lambda e: self.setze(faecher=geheim.liste(), zeile=e, belegt=id if e else ""), hier=True)
                return
            k = next((k for k in self.w_["laufwerke"] if any(s["teil"] == id for s in k["schloesser"])), None)
            if k:
                def zu(aus):
                    self.setze(laufwerke=self.schoene_laufwerke())
                    self.meldung.emit("Abgeschlossen." + (" Du kannst das Laufwerk jetzt abziehen." if k["wechsel"] else ""), False)
                self.tue("Schließt …", lambda: laufwerke.schliesse(id, abziehen=k["wechsel"]), zu, hier=True)

        # ---- Vergessen, ändern
        @pyqtSlot(str, result=str)
        def pruefeSchluessel(self, text):
            return rettung.pruefe(text)[1]

        @pyqtSlot(str, str, str)
        def rette(self, schluessel, p, p2):
            s, grund = rettung.pruefe(schluessel)
            zeile = grund or self.pruefe_neues(p, p2)
            if zeile:
                self.setze(zeile=zeile)
                return
            f, k = self.w_["fach"], self.w_["laufwerk"]

            def arbeit():
                try:
                    if k:
                        laufwerke.Auftrag("passwort", k["teil"], passwort=s, neu=p, mit_zettel=True).lauf()
                    else:
                        geheim.aendere_passwort(f["ort"], s, p, mit_zettel=True)
                except (geheim.Falsch, laufwerke.Falsch):
                    raise geheim.Fehler("Dieser Schlüssel gehört zu etwas anderem oder ist veraltet. Steht der richtige Name auf dem Zettel?") from None
            self.tue("Das neue Passwort wird eingetragen …", arbeit, lambda _: self.fertig("Das neue Passwort gilt", "Dein Zettel bleibt gültig. Hebe ihn gut auf."), "Das dauert bis zu einer Minute.")

        @pyqtSlot(str, str, str)
        def aendere(self, alt, p, p2):
            zeile = self.pruefe_neues(p, p2)
            if zeile:
                self.setze(zeile=zeile)
                return
            f, k = self.w_["fach"], self.w_["laufwerk"]

            def arbeit():
                if k:
                    laufwerke.Auftrag("passwort", k["teil"], passwort=rettung.lies(alt) or alt, neu=p).lauf()
                    return
                geheim.aendere_passwort(f["ort"], alt, p)
                if f["merken"]:
                    geheim.merke(f["ort"], merken=False)
                    merker().vergiss("geheim:" + f["ort"])
            self.tue("Das neue Passwort wird eingetragen …", arbeit, lambda _: self.fertig("Das neue Passwort gilt", "Das alte gilt nicht mehr." if k.get("version") == "1" else "Dein Rettungszettel bleibt gültig."), "Das dauert bis zu einer Minute.")

        @pyqtSlot(str)
        def neuerZettel(self, p):
            f, k = self.w_["fach"], self.w_["laufwerk"]

            def pruefe():
                if f:
                    d = geheim.daten(f["ort"])
                    geheim.pruefe_schluessel(d, d / "gocryptfs.conf", p)

            def da(_):
                self.passwort = p
                self.plan = {"name": f["name"] if f else k.get("anzeige") or k["name"], "art": "fach" if f else k.get("zettelart", "laufwerk"), "bastler": {}, "teil": k.get("teil", "")}
                self.w_["zweck"] = "neuerzettel"
                self.zeige_zettel()
            if not p:
                self.setze(zeile="Tippe zuerst das jetzige Passwort ein.")
                return
            self.tue("Einen Moment …", pruefe, da, hier=True)

        # ---- Verwalten
        @pyqtSlot(str)
        def verwalte(self, id):
            f = next((f for f in self.w_["faecher"] if f["ort"] == id), None)
            if f:
                self.setze(stand="fach", fach=f, laufwerk={}, zeile="")
                return
            k = next((k for k in self.w_["laufwerke"] if any(s["teil"] == id for s in k["schloesser"])), None)
            if k:
                s = next(s for s in k["schloesser"] if s["teil"] == id)
                self.setze(stand="laufwerk", fach={}, laufwerk={**k, "teil": id, "schlossart": s["art"], "version": s["version"], "anzeige": s["name"]}, schluessellager={}, zeile="")

        @pyqtSlot(str)
        def rechnerZettel(self, was):
            """Rettungszettel oder neues Passwort für die Platte, auf der das System liegt."""
            r = self.w_["rechner"]
            self.setze(stand=was, fach={}, laufwerk={"teil": r["geraet"], "name": "Festplatte dieses Rechners", "zettelart": "rechner", "schlossart": "LUKS", "version": r.get("version", ""), "schloesser": [], "geraet": ""}, zeile="", schluessellager={})

        @pyqtSlot(str, "QVariant")
        def setzeFach(self, k, v):
            f = self.w_["fach"]
            if k == "zu_nach":
                v = int(v)
            geheim.merke(f["ort"], **{k: v})
            if k == "merken" and not v:
                from .tresor import Zu
                try:
                    merker().vergiss("geheim:" + f["ort"])
                except Zu as e:
                    self.meldung.emit(str(e), False)
            alle = geheim.liste()
            self.setze(faecher=alle, fach=next((x for x in alle if x["ort"] == f["ort"]), f))

        @pyqtSlot()
        def vergissFach(self):
            f = self.w_["fach"]
            if f["offen"]:
                self.setze(zeile="Schließe das Fach zuerst.")
                return
            geheim.vergiss(f["ort"])
            self.gehe("start")

        @pyqtSlot(str)
        def waehleOrdner(self, zweck):
            """zweck: vorhanden = ein Fach aufnehmen, wo = Platz für ein neues; das Ergebnis kommt in w.wo an."""
            def arbeit():
                r = subprocess.run(["zenity", "--file-selection", "--directory", "--title=" + ("Wo liegt das Geheimfach?" if zweck == "vorhanden" else "Wo soll das Geheimfach liegen?"), f"--filename={Path.home()}/"],
                                   capture_output=True, text=True)
                p = r.stdout.rstrip("\n")
                if not r.returncode and p:
                    self._ruf.emit(lambda: self.ordner_da(zweck, p))
            threading.Thread(target=arbeit, daemon=True).start()

        def ordner_da(self, zweck, p):
            if zweck == "wo":
                self.setze(wo=p)
            elif not geheim.ist_fach(p):
                self.setze(zeile="In diesem Ordner liegt kein Geheimfach. Gesucht ist ein Ordner, dessen Name auf „.geheim“ endet.")
            else:
                geheim.merke(p)
                self.setze(faecher=geheim.liste(), zeile="")

        @pyqtSlot(str)
        def zeige(self, pfad):
            zeige_ordner(pfad, os.path.isfile(pfad) or pfad.endswith(geheim.ENDUNG))

        # ---- Schlüssel eines Laufwerks (für Experten)
        def helfe(self, was, danach, **mehr):
            self.tue("Einen Moment …", lambda: laufwerke.Auftrag(was, self.w_["laufwerk"]["teil"], **mehr).lauf(), danach, hier=True)

        @pyqtSlot()
        def liesSchluessel(self):
            self.helfe("lies", lambda d: self.setze(schluessellager=d))

        @pyqtSlot(str, str, str)
        def schluesselDazu(self, alt, p, p2):
            if zeile := self.pruefe_neues(p, p2):
                self.setze(zeile=zeile)
                return
            self.helfe("schluessel", lambda d: self.setze(schluessellager=d), passwort=rettung.lies(alt) or alt, neu=p)

        @pyqtSlot(int, str)
        def schluesselWeg(self, nr, p):
            self.helfe("weg", lambda d: self.setze(schluessellager=d), slot=nr, passwort=rettung.lies(p) or p)

        @pyqtSlot()
        def sichereKopf(self):
            def da(d):
                def arbeit():
                    r = subprocess.run(["zenity", "--file-selection", "--save", "--title=Kopf sichern, am besten auf einem anderen Laufwerk", f"--filename={Path.home()}/luks-kopf.img"], capture_output=True, text=True)
                    p = r.stdout.rstrip("\n")
                    if r.returncode or not p:
                        return
                    try:
                        with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                            f.write(base64.b64decode(d["kopf"]))
                        self.meldung.emit("Gesichert. Mit dieser Datei gelten auch die heutigen Passwörter weiter, selbst wenn du sie später änderst.", False)
                    except OSError as f:
                        self.meldung.emit("Diese Datei gibt es schon." if isinstance(f, FileExistsError) else f"Das ging nicht: {geheim.grund(f)}.", False)
                threading.Thread(target=arbeit, daemon=True).start()
                self.setze()
            self.helfe("kopf", da)

        # ---- Dateien
        @pyqtSlot(str)
        def insFach(self, id):
            f = next(f for f in self.w_["faecher"] if f["ort"] == id)
            if f["offen"]:
                self.lege_hinein(f["offen"])
            else:
                self.willOeffnen(id)

        def lege_hinein(self, offen):
            name = Path(offen).name

            def da(neue):
                self.neue = neue
                eins = len(neue) == 1
                self.fertig("Es liegt jetzt verschlüsselt im Fach", f"Rastona hat {'es' if eins else 'alles'} nach „{name}“ kopiert und Byte für Byte verglichen. Das Original liegt noch unverschlüsselt an seinem alten Platz.", offen, originale=True)
            self.tue("Kommt ins Geheimfach …", lambda: geheim.lege_hinein(self.dateien, offen, self.fortschritt, lambda: self.halt), da)

        @pyqtSlot()
        def originaleWeg(self):
            """Legt die Originale in den Papierkorb. Geleert wird er nur von Hand."""
            from gi.repository import Gio, GLib

            def arbeit():
                for p, z in zip(self.dateien, self.neue):       # erst alles prüfen: Seit dem Kopieren kann jemand weitergeschrieben haben
                    if not os.path.lexists(z):
                        raise geheim.Fehler(f"„{Path(z).name}“ ist im Fach nicht zu sehen. Ist das Fach noch offen? Das Original bleibt liegen.")
                    if not os.path.lexists(p) or not geheim.gleich(p, z):
                        raise geheim.Fehler(f"„{Path(p).name}“ ist nicht mehr dasselbe wie im Fach. Sieh nach, welche Fassung du brauchst. Das Original bleibt liegen.")
                for p in self.dateien:
                    try:
                        Gio.File.new_for_path(p).trash(None)
                    except GLib.Error:
                        raise geheim.Fehler(f"„{Path(p).name}“ passt nicht in den Papierkorb. Lösche das Original in „Dateien“.") from None
            self.tue("Einen Moment …", arbeit, lambda _: self.setze(originale=False, titel="Das Original liegt im Papierkorb",
                     text="Leere den Papierkorb, sobald du im Fach nachgesehen hast. Auch danach können Fachleute auf der Festplatte noch Reste finden. Was von Anfang an im Fach liegt, hat dieses Problem nicht."), hier=True)

        @pyqtSlot(str, str, str)
        def verpacke(self, p, p2, art):
            if zeile := self.pruefe_neues(p, p2):
                self.setze(zeile=zeile)
                return
            self.tue("Wird verschlüsselt …", lambda: verpacke(self.dateien, p, "zip" if art == "zip" else "7z"), lambda z: self.fertig(
                f"„{Path(z).name}“ ist fertig", "Diese Datei kannst du verschicken. Sag das Passwort am Telefon oder persönlich, nie in derselben Nachricht.\n\nZum Öffnen braucht der andere ein Programm wie 7-Zip (Windows) oder Keka (Mac), beide kostenlos.", z))

        @pyqtSlot(str)
        def packeAus(self, p):
            self.tue("Wird ausgepackt …", lambda: packe_aus(self.dateien[0], p), lambda z: self.fertig("Ausgepackt", f"Der Inhalt liegt im Ordner „{Path(z).name}“. Dort ist er nicht mehr verschlüsselt.", z))

        @pyqtSlot(str)
        def kopiere(self, text):
            from PyQt6.QtGui import QGuiApplication
            QGuiApplication.clipboard().setText(text)
            self.meldung.emit("Kopiert.", False)

        @pyqtSlot()
        def backup(self):
            subprocess.Popen([*zuruf.rastona(), "backup"], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)
    return Helfer


def main(a):
    if a[:1] in (["--schliesse"], ["--sperren"]):
        return ohne_fenster(a)
    if a == ["--rechner"]:
        print(laufwerke.rechner()["stand"])
        return 0
    oeffne = a[1] if a[:1] == ["--oeffne"] and len(a) == 2 else ""
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtGui import QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from . import bilder, dateibilder, design
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-verschluesseln"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-verschluesseln")
    app.setDesktopFileName("rastona-verschluesseln")
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-verschluesseln.svg"), Path(__file__).parent.parent / "paket/rastona-verschluesseln.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    puls = QTimer(interval=500)         # damit Python Signale bemerkt
    puls.timeout.connect(lambda: None)
    puls.start()
    h = helfer_klasse()([] if oeffne else [p for p in a if not p.startswith("--")], oeffne)
    schrift = app.font()
    schrift.setFamily(h.schrift)
    app.setFont(schrift)
    from . import gleiten
    gleiten.klinge_aus(app)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", h)
    h.schluss.connect(app.quit)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/verschluesseln/Verschluesseln.qml")))
    if not maschine.rootObjects():
        return 3
    code = app.exec()
    del maschine        # vor dem Helfer, auf den die Oberfläche zugreift
    return code
