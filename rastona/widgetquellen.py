"""Was „Alles in Ordnung?“, „Ordner im Blick“, „Dienste“ und „Schalter“ auf diesem Rechner nachsehen und tun. Teil von Widgets (widgets.py).

Nachgesehen wird in einem Hintergrundfaden, nie öfter als eingestellt und nur, solange jemand das Widget sieht oder gewarnt werden möchte.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path

from PyQt6.QtCore import QTimer, pyqtProperty, pyqtSignal, pyqtSlot

NACHSEHEN = {"ordnung": 600, "ordner": 15, "dienste": 30}       # Sekunden; „takt“ geht vor
UPDATETAKT = 6 * 3600
VIELE = 3000
HELFER = {"updates": ("mintupdate", "update-manager", "gnome-software", "plasma-discover", "pamac-manager")}
DIENST = re.compile(r"[A-Za-z0-9@_.:\\-]{1,200}")


def lauf(*befehl, frist=60):
    """(Code, Ausgabe) eines Programms, das nur liest; Code 127: gibt es nicht oder dauerte zu lange."""
    try:
        p = subprocess.run(befehl, capture_output=True, text=True, errors="replace", timeout=frist, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"})
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 127, ""


# ---------------------------------------------------------------- Alles in Ordnung?
def offene_updates():
    """Anzahl der Aktualisierungen laut der örtlichen Paketliste; None, wenn sie sich nicht feststellen lässt. Lädt nichts aus dem Internet."""
    if shutil.which("apt-get"):
        code, aus = lauf("apt-get", "-s", "-o", "Debug::NoLocking=1", "dist-upgrade")
        return len(re.findall(r"^Inst ", aus, re.M)) if code == 0 else None
    if shutil.which("dnf"):
        code, aus = lauf("dnf", "-q", "check-update", "--cacheonly")
        return len(re.findall(r"^\S+\.\S+\s+\S+\s+\S+\s*$", aus, re.M)) if code in (0, 100) else None
    if shutil.which("pacman"):
        code, aus = lauf("pacman", "-Qu")
        return len(aus.splitlines()) if code in (0, 1) else None
    return None


def ordnung_backup(tage, jetzt):
    try:
        from . import backup
    except ImportError:         # das Widget läuft ohne den Rest von Rastona
        return None
    e, stand = backup.lies(), backup.stand()
    if not e["ziele"]:
        return {"id": "backup", "gut": 1, "text": "Noch kein Backup eingerichtet", "tun": "backup", "knopf": "Einrichten"}
    letztes = max((stand.get(z["id"], {}).get("zeit", 0) for z in e["ziele"]), default=0)
    alt = int((jetzt - letztes) // 86400)
    if not letztes:
        return {"id": "backup", "gut": 2, "text": "Das Backup ist noch nie gelungen", "tun": "backup", "knopf": "Ansehen"}
    if alt >= tage:
        return {"id": "backup", "gut": 2, "text": f"Letztes Backup vor {alt} Tagen", "tun": "backup", "knopf": "Jetzt sichern"}
    return {"id": "backup", "gut": 0, "text": "Backup von heute" if alt < 1 else "Backup von gestern" if alt < 2 else f"Backup vor {alt} Tagen", "tun": "", "knopf": ""}


def ordnung_platz(ab, orte):
    """Die vollste Platte entscheidet."""
    gesehen, voll = set(), (0, 0)
    for o in orte:
        try:
            g, d = shutil.disk_usage(o), os.stat(o).st_dev
        except OSError:
            continue
        if d not in gesehen and g.total:
            gesehen.add(d)
            voll = max(voll, (round(100 * g.used / g.total), g.free))
    if not gesehen:
        return None
    frei = f"{voll[1] / 1e9:.0f}"
    if voll[0] >= ab:
        return {"id": "platz", "gut": 2, "text": f"Nur noch {frei} GB frei", "tun": "fresser-platte", "knopf": "Aufräumen"}
    return {"id": "platz", "gut": 0, "text": f"{frei} GB frei", "tun": "", "knopf": ""}


def ordnung_updates(zahl):
    if os.path.exists("/run/reboot-required"):
        return {"id": "updates", "gut": 1, "text": "Nach einem Update bitte neu starten", "tun": "ausschalten", "knopf": "Neu starten …"}
    if zahl is None:
        return None
    knopf = next((h for h in HELFER["updates"] if shutil.which(h)), "")
    return {"id": "updates", "gut": 1, "text": "1 Aktualisierung wartet" if zahl == 1 else f"{zahl} Aktualisierungen warten", "tun": "updates" if knopf else "", "knopf": "Ansehen" if knopf else ""} if zahl else \
        {"id": "updates", "gut": 0, "text": "Alles ist aktuell", "tun": "", "knopf": ""}


def ordnung_strom(werte):
    akku = werte.get("akku", -1)
    if type(akku) is not int or akku < 0:
        return None
    if akku <= 20 and not werte.get("laedt"):
        return {"id": "akku", "gut": 2 if akku <= 10 else 1, "text": f"Akku nur noch {akku} %, bitte laden", "tun": "", "knopf": ""}
    return {"id": "akku", "gut": 0, "text": f"Akku {akku} %", "tun": "", "knopf": ""}


# ---------------------------------------------------------------- Ordner im Blick
def sieh_in_ordner(ordner, folge, nur, hoechstens, dateibild):
    """Die ersten Einträge eines Ordners ohne Verstecktes. folge: neu, name oder groesse; nur: Endungen mit Leerzeichen oder Komma."""
    endungen = tuple("." + e.strip(".* ").lower() for e in re.split(r"[\s,;]+", nur) if e.strip(".* "))
    da = []
    with os.scandir(ordner) as liste:
        for n, e in enumerate(liste):
            if n >= VIELE:
                break
            if e.name.startswith(".") or e.name.endswith((".part", ".crdownload", "~")):
                continue
            try:
                s = e.stat()
            except OSError:
                continue
            ist = stat.S_ISDIR(s.st_mode)
            if endungen and (ist or not e.name.lower().endswith(endungen)):
                continue
            da.append({"name": e.name, "pfad": e.path, "ordner": ist, "zeit": int(s.st_mtime), "groesse": 0 if ist else s.st_size})
    da.sort(key=(lambda d: (not d["ordner"], d["name"].casefold())) if folge == "name" else lambda d: -d["groesse"] if folge == "groesse" else -d["zeit"])
    return {"liste": [{**d, "bild": "folder" if d["ordner"] else dateibild(d["name"])} for d in da[:hoechstens]], "zahl": len(da)}


# ---------------------------------------------------------------- Dienste
def sieh_dienste(liste):
    """Gemerkte Dienste und alle, die ausgefallen sind, des Rechners wie des eigenen Kontos."""
    aus, kaputt, da = {}, [], False
    for bereich, extra in (("system", []), ("user", ["--user"])):
        namen = [z["ziel"] for z in liste if z["bereich"] == bereich and DIENST.fullmatch(z["ziel"]) and not z["ziel"].startswith("-")]
        if namen:
            _, text = lauf("systemctl", *extra, "show", "--property=Id,ActiveState,SubState,LoadState", "--", *namen, frist=10)
            for name, block in zip(namen, text.strip().split("\n\n")):
                f = dict(z.split("=", 1) for z in block.splitlines() if "=" in z)
                aus[f"{bereich}:{name}"] = "fehlt" if f.get("LoadState") == "not-found" else f.get("ActiveState", "")
        code, text = lauf("systemctl", *extra, "list-units", "--failed", "--no-legend", "--plain", "--full", frist=10)
        da = da or code == 0
        kaputt += [{"ziel": z.split()[0], "bereich": bereich} for z in text.splitlines() if z.split() and DIENST.fullmatch(z.split()[0])]
    if not da:
        raise OSError("Auf diesem Rechner gibt es kein systemd.")
    return {"lage": aus, "kaputt": kaputt[:20]}


class Quellen:
    """Teil von Widgets."""
    _nachgesehen = pyqtSignal(object)
    schalterGeaendert = pyqtSignal()

    def richte_quellen_ein(self):
        self.sieht_nach, self.updates_ = set(), (0, None)
        self._nachgesehen.connect(self.nachgesehen)
        k = self.k
        for quelle, signal in ((getattr(k, "regelung", None), "werteGeaendert"), (getattr(k, "spiel", None), "geaendert"), (getattr(k, "funk", None), "geaendert"), (getattr(k, "schaltwerk", None), "geaendert"), (k, "systemGeaendert")):
            s = getattr(quelle, signal, None)
            if s is not None:
                s.connect(self.schalterGeaendert)

    def sieh_nach(self, w, erzwinge=False):
        """Ein Blick auf diesen Rechner, im Hintergrund."""
        i, o, jetzt = w["id"], dict(w["o"]), time.time()
        if i in self.sieht_nach or not erzwinge and jetzt - self.versucht.get(i, 0) < (o.get("takt") or NACHSEHEN[w["art"]]):
            return
        self.versucht[i] = jetzt
        self.sieht_nach.add(i)
        werte = dict(getattr(getattr(self.k, "system_", None), "werte", None) or {})
        marke = self.marke(w)

        def arbeit():
            try:
                aus = {"fehler": "", **self.blick(w["art"], o, werte, erzwinge)}
            except OSError as f:
                aus = {"fehler": ("Den Ordner gibt es nicht mehr." if w["art"] == "ordner" else str(f)) if not f.errno or isinstance(f, FileNotFoundError) else f.strerror or "Das hat nicht geklappt."}
            except Exception as f:      # noqa: BLE001  Ohne Antwort sähe das Widget nie wieder nach.
                print("rastona: Nachsehen misslang:", repr(f), file=sys.stderr)
                aus = {"fehler": "Das hat nicht geklappt."}
            self._nachgesehen.emit((i, marke, aus))
        threading.Thread(target=arbeit, daemon=True).start()

    @staticmethod
    def marke(w):
        """Wovon die Antwort abhängt; ändert es sich inzwischen, ist sie überholt."""
        o = w["o"]
        return json.dumps([o.get(k) for k in ("ordner", "folge", "nur", "anzahl", "platz_ab", "backup_tage", "liste")] if w["art"] != "schalter" else [])

    def blick(self, art, o, werte, erzwinge):
        if art == "ordner":
            return sieh_in_ordner(o["ordner"], o["folge"], o["nur"], 60, self.dateibild) if o["ordner"] else {}
        if art == "dienste":
            return sieh_dienste(o["liste"])
        aus = []
        if o["backup"]:
            aus.append(ordnung_backup(o["backup_tage"], time.time()))
        if o["platz"]:
            aus.append(ordnung_platz(o["platz_ab"], ("/", str(Path.home()))))
        if o["updates"]:
            wann, zahl = self.updates_
            if erzwinge or time.time() - wann > UPDATETAKT:
                zahl = offene_updates()
                self.updates_ = time.time(), zahl
            aus.append(ordnung_updates(zahl))
        if o["akku"]:
            aus.append(ordnung_strom(werte))
        kann = getattr(self.k, "kann", lambda _was: True)       # Was sich hier nicht öffnen lässt, bekommt keinen Knopf.
        return {"pruefungen": [a if not a["tun"] or a["tun"] == "updates" or kann(a["tun"]) else {**a, "tun": "", "knopf": ""} for a in aus if a]}

    def nachgesehen(self, was):
        i, marke, aus = was
        self.sieht_nach.discard(i)
        w = self.finde(i)[2]
        if not w:
            return
        if self.marke(w) != marke:
            self.sieh_nach(w, True)
            return
        alt = self.daten_.get(i, {})
        if w["art"] == "dienste" and w["o"]["melden"] and "kaputt" in alt and "kaputt" in aus:
            vorher = {(k["ziel"], k["bereich"]) for k in alt["kaputt"]}
            if neu := [k["ziel"] for k in aus["kaputt"] if (k["ziel"], k["bereich"]) not in vorher]:
                self.k.selbstmeldung("Ein Dienst ist ausgefallen", ", ".join(neu[:5]))
        neu = {**(alt if aus["fehler"] else {}), **aus, "laedt": False}
        if {k: v for k, v in alt.items() if k != "stand"} != neu:
            self.daten_[i] = {**neu, "stand": int(time.time())}
            self.datenGeaendert.emit()

    @pyqtSlot(str, str)
    def dienstNeu(self, ziel, bereich):
        """Startet einen Dienst neu. Für Dienste des Rechners fragt das System nach dem Passwort."""
        if not DIENST.fullmatch(ziel) or ziel.startswith("-"):
            return

        def da(code, _aus, fehler):
            if code:
                self.k.selbstmeldung("Dienste", f"{ziel} ließ sich nicht neu starten. {fehler.strip().splitlines()[-1][:200] if fehler.strip() else ''}")
            for w in self.sichtbare():
                if w["art"] == "dienste":
                    self.sieh_nach(w, True)
        self.k.befehle.los(["systemctl", *(["--user"] if bereich == "user" else []), "restart", "--", ziel], da)

    @pyqtSlot(str)
    def ordnungTun(self, was):
        """Öffnet, womit sich etwas in Ordnung bringen lässt."""
        self.k.klappe_zu()
        if was == "updates":
            if h := next((h for h in HELFER["updates"] if shutil.which(h)), ""):
                subprocess.Popen([shutil.which(h)], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif was in ("backup", "fresser-platte", "ausschalten"):
            # Eine eben geschlossene Klappe lässt sich erst nach einem Augenblick wieder öffnen.
            QTimer.singleShot(300, lambda: self.k.tue(was))

    # ------------------------------------------------------------ Schalter
    def schalterwerte(self):
        """Nur, was es auf diesem Rechner gibt: Kennung -> an, aus oder None für Knöpfe ohne Zustand"""
        if eigene := getattr(self.k, "schaltwerk", None):       # außerhalb von Rastona schaltet jede Oberfläche anders
            return eigene.werte()
        k, aus = self.k, {}
        r, funk, spiel, s = (getattr(k, n, None) for n in ("regelung", "funk", "spiel", "system_"))
        werte = getattr(s, "werte", None) or {}
        if werte.get("ton", -1) >= 0:
            aus["ton"] = not werte.get("stumm")
        if werte.get("wlan"):
            aus["wlan"] = bool(werte.get("wlanan"))
        if funk and funk.stand["da"]:
            aus["bluetooth"] = funk.stand["an"]
        if r:
            aus |= {"still": r("meldung.still"), "nacht": r("nacht.an"), "ruhe": r("hilfe.ruhe")}
        if spiel:
            aus["spiel"] = spiel.an
        if r:
            aus |= dict.fromkeys(("foto", "schreibtisch", "sperren", "ausschalten"))
        return aus

    @pyqtProperty(str, notify=schalterGeaendert)
    def schalter(self):
        return json.dumps(self.schalterwerte())

    @pyqtSlot(str)
    def schalte(self, was):
        da = self.schalterwerte()
        if was not in da:
            return
        k, an = self.k, da[was]
        if eigene := getattr(k, "schaltwerk", None):
            eigene.schalte(was, an)
            return
        if was in ("foto", "schreibtisch", "sperren", "ausschalten"):
            k.klappe_zu()
            QTimer.singleShot(300, lambda: k.tue("ausschnitt" if was == "foto" else was))
        elif was == "ton":
            k.tue("stumm-still")
        elif was == "wlan":
            k.setzeWlan(not an)
        elif was == "bluetooth":
            k.funk.schalte(not an)
        elif was == "spiel":
            k.spiel.setze(not an)
        else:
            k.regelung.setze({"still": "meldung.still", "nacht": "nacht.an", "ruhe": "hilfe.ruhe"}[was], not an)

    # ------------------------------------------------------------ Haushaltskasse
    def lege_tabelle(self, name, text, titel):
        """Legt eine Tabelle in den Ordner Dokumente. Eine vorhandene Datei bleibt stehen."""
        from . import holen
        ordner, name = Path(holen.ordner_namens("DOCUMENTS") or Path.home()), f"{name} {date.today()}"
        for n in ["", *(f" ({i})" for i in range(2, 1000))]:
            try:
                with open(ordner / f"{name}{n}.csv", "x", encoding="utf-8", newline="") as f:
                    f.write("\ufeff" + text)        # daran erkennt Excel die Umlaute
                self.k.selbstmeldung(titel, f"Gespeichert: {f.name}")
                return
            except FileExistsError:
                continue
            except OSError as e:
                self.k.selbstmeldung(titel, f"Das Speichern hat nicht geklappt: {e.strerror}")
                return
