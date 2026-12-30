"""Das Fenster „Backup“: einrichten, sichern, zurückholen und der Rückweg vor Updates.

Gesichert und zurückgeholt wird in einem eigenen Vorgang (rastona backup …). Er läuft weiter, wenn das Fenster zugeht; hier wird nur zugesehen.
In QML heißt dieses Objekt „D“, weil es sich die Bausteine mit „Dateien“ teilt.
"""
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import gi
from PyQt6.QtCore import QObject, QRect, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtQml import QJSValue, QQmlApplicationEngine

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

import rastona  # noqa: E402
from . import backup, bilder, dateibilder, dateiverwalter, design, einstellungen, programme, rettung, skins, system, zuruf  # noqa: E402

BUSNAME, BUSPFAD = "io.github.mcullmann.Rastona.Backup", "/io/github/mcullmann/Rastona/Backup"
BUSXML = f"""<node><interface name="{BUSNAME}"><method name="Oeffne"><arg type="as" direction="in"/></method></interface></node>"""
HOLEN, RUECKWEG = Path("/usr/share/rastona/backup-holen"), Path("/usr/share/rastona/rueckweg")
PUNKTSTAND, PUNKTORT = Path("/var/lib/rastona-rueckweg/stand.json"), Path("/timeshift/snapshots")
TAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
SCHRITTE = {"start": "Es geht gleich los …", "sichern": "Deine Dateien werden gesichert …", "proben": "Probe: Rastona holt ein paar Dateien zurück und vergleicht …", "pruefen": "Rastona prüft das Backup …",
            "aufraeumen": "Alte Stände werden entfernt …", "nachsehen": "Rastona sucht die Dateien heraus …", "holen": "Deine Dateien kommen zurück …", "einsortieren": "Fast fertig …"}


def wann(t, jetzt=None):
    """„heute um 14:03“"""
    if not t:
        return "noch nie"
    z, j = time.localtime(t), time.localtime(jetzt or time.time())
    tage = (time.mktime((j.tm_year, j.tm_mon, j.tm_mday, 12, 0, 0, 0, 0, -1)) - time.mktime((z.tm_year, z.tm_mon, z.tm_mday, 12, 0, 0, 0, 0, -1))) / 86400
    tag = "heute" if round(tage) == 0 else "gestern" if round(tage) == 1 else f"am {TAGE[z.tm_wday]}" if 1 < tage < 6.5 else time.strftime("am %d.%m.%Y", z)
    return f"{tag} um {time.strftime('%H:%M', z)}"


def dauer(s):
    return "gleich fertig" if s < 50 else f"noch etwa {round(s / 60)} Minuten" if s < 5400 else f"noch etwa {round(s / 3600)} Stunden"


def zahl(n, eins, viele):
    return f"1 {eins}" if n == 1 else f"{n:,} {viele}".replace(",", ".")


def lies_punkte():
    """Die Sicherungspunkte des Systems, soweit sie ohne Passwort zu lesen sind."""
    s = backup.lies_json(PUNKTSTAND)
    punkte = {p["name"]: p for p in s.get("punkte", []) if isinstance(p, dict) and isinstance(p.get("name"), str)}
    with contextlib.suppress(OSError):
        da = {}
        for o in PUNKTORT.iterdir():
            i = backup.lies_json(o / "info.json")
            if i:
                da[o.name] = {"name": o.name, "zeit": int(i.get("created") or 0), "text": str(i.get("comments") or "")}
        if da or not punkte:
            punkte = da
    return s, sorted(punkte.values(), key=lambda p: p["name"], reverse=True)


def verlusttext(v):
    """Was beim Rückweg verloren ginge, in ganzen Sätzen"""
    saetze = [f"Das Konto „{k}“ gibt es danach nicht mehr. Sein Ordner bleibt. Lege es danach mit demselben Namen neu an." for k in v.get("konten", [])]
    saetze += [f"Für „{k}“ gilt danach wieder das frühere Passwort." for k in v.get("passwoerter", [])]
    orte = v.get("orte", [])
    if orte:
        saetze.append("Hier liegen Dateien, die seitdem neu oder geändert sind. Sie gehen mit zurück oder verschwinden:\n" + "\n".join(f"•  {o} ({'mindestens ' if n >= 5000 else ''}{zahl(n, 'Datei', 'Dateien')})" for o, n in orte[:8]) + (f"\n•  und {len(orte) - 8} weitere Orte" if len(orte) > 8 else ""))
    if v.get("unklar"):
        saetze.append("Rastona konnte nicht überall nachsehen. Vielleicht betrifft es noch mehr.")
    return "\n\n".join(saetze) + "\n\nKopiere vorher, was du behalten willst, in deinen eigenen Ordner. Rastona hebt den jetzigen Zustand auch im Punkt „vor dem Zurückgehen“ auf."


class Fenster(QObject):
    skinGeaendert = pyqtSignal()
    geaendert = pyqtSignal()
    listeGeaendert = pyqtSignal()
    meldung = pyqtSignal(str, bool)
    nachVorn = pyqtSignal()
    seite = pyqtSignal(str)
    geholt = pyqtSignal("QVariant")
    _ruf = pyqtSignal(object)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._ruf.connect(lambda f: f(), Qt.ConnectionType.QueuedConnection)
        self.schrift = design.schriftart()
        self.bastler = False
        self.w_ = {"beschaeftigt": "", "fehler": "", "art": "", "laufwerke": [], "gefunden": [], "schaetzung": "", "zeile": "", "bereit": backup.vorhanden()}
        self.geheim = {}            # Passwörter, die der Schlüsselbund nicht kennt; nur solange das Fenster offen ist
        self.rettung = ""
        self.blick_ = {"ziel": "", "staende": [], "stand": "", "pfad": "", "dateien": [], "laedt": False, "suche": "", "datei": ""}
        self.nummer = 0             # jede neue Frage an restic macht ältere Antworten ungültig
        self.vorgang, self.geholtes = None, None
        self.lief = None
        self.zettelordner = None
        self.lies_skin()
        ordner = einstellungen.ordner()
        ordner.mkdir(parents=True, exist_ok=True)
        self.skinuhr = QTimer(self, singleShot=True, interval=250)
        self.skinuhr.timeout.connect(self.lies_skin)
        self.wache = Gio.File.new_for_path(str(ordner)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.wache.connect("changed", lambda *_: self.skinuhr.start())
        self.takt = QTimer(self, interval=700)
        self.takt.timeout.connect(self.sieh_nach)
        self.takt.start()

    def rufe(self, f):
        self._ruf.emit(f)

    def setze(self, **werte):
        self.w_ = {**self.w_, **werte}
        self.geaendert.emit()

    def lies_skin(self):
        e = einstellungen.Einstellungen()
        alle = skins.alle_skins()
        grund = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
        try:
            s = skins.fertig(grund, skins.eigene(e["anpassungen"], grund["id"]), skins.stark(e))
        except (ValueError, TypeError, KeyError):
            s = skins.fertig(grund, {}, skins.stark(e))
        f = dateiverwalter.farben(s)
        self.farben_ = {**f, "dunkel": s["dunkel"], "ecke": dateiverwalter.ecken(s), "schatten": .5 if s["dunkel"] else .16, "tempo": s["werte"]["tempo"], "schrift": self.schrift, "ordner": f["akzent"]}
        self.bastler = e["system"].get("rastona.erweitert") is True
        self.skinGeaendert.emit()
        self.geaendert.emit()

    farben = pyqtProperty("QVariant", lambda s: s.farben_, notify=skinGeaendert)
    ordnerfarben = pyqtProperty("QVariant", lambda s: {}, constant=True)
    frei = pyqtProperty(QRect, lambda s: QGuiApplication.primaryScreen().availableGeometry(), constant=True)

    def arbeite(self, was, f, fertig=None):
        """Führt f im Hintergrund aus; Fehler landen als Satz im Fenster."""
        if self.w_["beschaeftigt"]:
            return False
        self.setze(beschaeftigt=was, fehler="", art="")

        def ende(aus, fehler, art):
            self.setze(beschaeftigt="", fehler=fehler, art=art)
            if not fehler and fertig:
                fertig(aus)

        def arbeit():
            try:
                aus = f()
                self.rufe(lambda: ende(aus, "", ""))
            except backup.Fehler as e:
                self.rufe(lambda t=str(e), a=e.art: ende(None, t, a))
            except Exception as e:      # noqa: BLE001  Sonst bliebe das Fenster für immer „beschäftigt“.
                print("rastona: Backup:", repr(e), file=sys.stderr)
                self.rufe(lambda: ende(None, "Das ging leider schief. Versuche es noch einmal.", ""))
        threading.Thread(target=arbeit, daemon=True).start()
        return True

    @pyqtSlot()
    def vergissFehler(self):
        self.setze(fehler="", art="")

    # ------------------------------------------------------------ Stand für die Oberfläche
    @pyqtProperty("QVariant", notify=geaendert)
    def w(self):
        e, st = backup.lies(), backup.stand()
        ziele = [self.zielstand(z, st.get(z["id"], {}), e) for z in e["ziele"]]
        return {**self.w_, "bastler": self.bastler, "ziele": ziele, "lauf": self.laufstand(), "wann": e["wann"], "wanntext": backup.WANNTEXT[e["wann"]], "was": e["was"], "e": e,
                "ohne": e["ohne"], "muell": [[n, ", ".join(m)] for n, m in backup.MUELL], "fest": system.unveraenderlich(), "heim": str(Path.home())}

    def zielstand(self, z, s, e):
        jetzt, probe = time.time(), s.get("probe") or {}
        alt = jetzt - s.get("zeit", 0) > max(2 * backup.WANN[e["wann"]], e["erinnern"] * 86400)
        lage = "fehler" if s.get("ergebnis") == "fehler" or s.get("schaden") else "leer" if not s.get("zeit") else "teil" if s.get("ergebnis") == "teil" else "alt" if alt else "gut"
        hinweise = []
        if s.get("schaden"):
            hinweise.append(f"Die Prüfung {wann(s['schaden'])} hat beschädigte Teile gefunden. Verlass dich nicht auf dieses Backup und lege bald ein neues auf einer anderen Platte an.")
        if s.get("ergebnis") == "fehler":
            hinweise.append(s.get("text") or "Das letzte Backup hat nicht geklappt.")
        if s.get("ergebnis") == "abgebrochen":
            hinweise.append(s["text"])
        if n := s.get("unlesbarzahl"):
            hinweise.append(f"{zahl(n, 'Datei ließ', 'Dateien ließen')} sich nicht lesen und {'fehlt' if n == 1 else 'fehlen'} im Backup.")
        for f in s.get("fehlen") or []:
            hinweise.append(f"Dieser Ordner war nicht da: {f}")
        if g := s.get("geschrumpft"):
            hinweise.append(f"Im letzten Backup sind viel weniger Dateien als davor ({g[1]} statt {g[0]}). Hast du viel gelöscht? Wenn nicht, hole sie aus einem früheren Stand zurück. Bis du „Das ist Absicht“ drückst, entfernt Rastona keine alten Stände.")
        if v := [o for o, g in s.get("ausgelassen") or [] if g == "verweis"]:
            hinweise.append(f"Hinter {'dieser Verknüpfung' if len(v) == 1 else 'diesen Verknüpfungen'} liegen Dateien, die nicht im Backup sind: {', '.join(v[:3])}{f' und {len(v) - 3} weitere' if len(v) > 3 else ''}. Sollen sie mit, wähle unter „Was gesichert wird“ bestimmte Ordner und nimm den echten Ordner dazu.")
        if z["mitzettel"]:
            hinweise.append("Du hast dieses Backup mit dem Rettungszettel geöffnet. Gib ihm im Menü rechts unter „Passwort ändern“ ein neues Passwort.")
        if lage == "alt":
            hinweise.append("Das ist schon länger her. Zeit für ein neues Backup.")
        if (f := s.get("frei")) and f[0] < f[1] * .08:
            hinweise.append(f"Auf der Backup-Platte sind nur noch {backup.groesse(f[0])} frei.")
        ohne = [{"geheim": f"{o}: Das ist ein offenes Geheimfach. Gesichert wird sein verschlüsselter Ordner.", "netz": f"{o}: Das liegt im Netz und nicht auf deinem Rechner.", "ziel": f"{o}: Dort liegt das Backup selbst.",
                 "verweis": f"{o}: Das ist nur eine Verknüpfung. Die Dateien dahinter fehlen.", "fremd": f"{o}: Das ist eine Verknüpfung zu einem Ordner, der nicht dir gehört."}.get(g, o) for o, g in s.get("ausgelassen") or []]
        return {"id": z["id"], "name": z["name"], "art": z["art"], "offen": z["offen"], "rettung": bool(z.get("rettung")), "mitzettel": z["mitzettel"], "geschrumpft": bool(s.get("geschrumpft")), "schaden": bool(s.get("schaden")), "pfad": z.get("pfad", ""), "lage": lage, "zuletzt": wann(s.get("zeit")), "nie": not s.get("zeit"),
                "dateien": zahl(s.get("dateien", 0), "Datei", "Dateien") + ", " + backup.groesse(s.get("groesse", 0)) if s.get("zeit") else "", "neu": backup.groesse(s.get("neu", 0)),
                "probe": "" if not probe else f"Probe bestanden: {zahl(probe['zahl'], 'Datei', 'Dateien')} zurückgeholt und geprüft" if probe.get("zahl") and not probe.get("falsch") else "Probe nicht bestanden" if probe.get("falsch") else "",
                "hinweise": hinweise, "unlesbar": s.get("unlesbar") or [], "ohne": ohne, "pruefung": wann(s.get("pruefung")) if s.get("pruefung") else "", "voll": wann(s["vollpruefung"]) if s.get("vollpruefung") else ""}

    def laufstand(self):
        l = self.lief
        if not l:
            return None
        teile = []
        if l.get("schritt") == "sichern" and l.get("allebytes"):
            teile.append(f"{backup.groesse(l.get('bytes', 0))} von {backup.groesse(l['allebytes'])}")
            if l.get("rest"):
                teile.append(dauer(l["rest"]))
        return {"was": l.get("was"), "ziel": l.get("ziel"), "text": SCHRITTE.get(l.get("schritt"), ""), "anteil": l.get("anteil", -1), "mehr": ", ".join(teile)}

    def sieh_nach(self):
        l = backup.lauf()
        if l != self.lief:
            self.lief = l
            self.geaendert.emit()
        if self.vorgang and self.vorgang.poll() is not None:
            p, self.vorgang = self.vorgang, None
            self.lief = None
            self.geaendert.emit()
            self.fertig(p)

    # ------------------------------------------------------------ Einrichten
    @pyqtSlot()
    def holeBaustein(self):
        self.verwalte("holen", [str(HOLEN)], lambda code, letzte: self.setze(bereit=backup.vorhanden(), fehler="" if backup.vorhanden() else "Der Baustein „restic“ ließ sich nicht holen. Hast du Internet?" if code != 126 else "Ohne Passwort kann Rastona den Baustein nicht einrichten."))

    def verwalte(self, was, befehl, fertig):
        """Ruft ein Hilfsprogramm mit Verwaltungsrechten; das Passwortfenster bringt das System mit."""
        if self.w_["beschaeftigt"]:
            return
        if not shutil.which("pkexec") or not os.path.exists(befehl[0]):
            self.setze(fehler=f"Das geht hier nur im Terminal: sudo {' '.join(befehl)}")
            return
        self.setze(beschaeftigt=was, fehler="", zeile="")

        def arbeit():
            letzte, code = "", 127
            try:
                p = subprocess.Popen(["pkexec", *befehl], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
                for z in p.stdout:
                    if z.strip():
                        letzte = z.strip()
                        if not letzte.startswith("{"):
                            self.rufe(lambda t=letzte[:160]: self.setze(zeile=rastona.meldung(t)))
                code = p.wait()
            except OSError as f:
                letzte = str(f)

            def ende():
                self.setze(beschaeftigt="", zeile="")
                fertig(code, letzte)
            self.rufe(ende)
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtSlot()
    def sucheLaufwerke(self):
        def arbeit():
            aus = [{**l, "text": (f"{backup.groesse(l['frei'])} von {backup.groesse(l['gross'])} frei" if l["frei"] is not None else backup.groesse(l["gross"])) + (", nur lesbar" if l["nurlesen"] else "")} for l in backup.laufwerke() if not l["eigene"]]
            self.rufe(lambda: aus != self.w_["laufwerke"] and self.setze(laufwerke=aus))
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtSlot(str)
    def schaetze(self, was):
        """Wie viel ist zu sichern? Grob, mit du."""
        e = {**backup.lies(), "was": json.loads(was)}
        self.setze(schaetzung="")

        def arbeit():
            heim = str(Path.home())
            ohne = [f"--exclude={heim}/{m}" for _, l in backup.MUELL for m in l]
            r = subprocess.run(["du", "-scxB1", *ohne, "--", *(q := backup.quellen(e)), *backup.verweise(q)[0].values()], capture_output=True, text=True, errors="replace", env={**os.environ, "LC_ALL": "C"})
            m = re.search(r"^(\d+)\ttotal$", r.stdout, re.M)
            if m:
                self.rufe(lambda: self.setze(schaetzung=backup.groesse(int(m[1]))))
        threading.Thread(target=arbeit, daemon=True).start()

    @pyqtProperty("QVariant", constant=True)
    def ordner(self):
        """Die üblichen eigenen Ordner zum Ankreuzen"""
        aus = []
        for a in ("DOCUMENTS", "PICTURES", "MUSIC", "VIDEOS", "DESKTOP", "DOWNLOAD"):
            p = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + a))
            if p and os.path.isdir(p) and p != str(Path.home()) and p not in [o["pfad"] for o in aus]:
                aus.append({"pfad": p, "name": os.path.basename(p)})
        return aus

    @pyqtSlot(str, str)
    def frageOrdner(self, wofuer, titel):
        """Auswahlfenster; die Antwort kommt als gewaehlt(wofuer, Pfad)."""
        def arbeit():
            try:
                r = subprocess.run(["zenity", "--file-selection", "--directory", f"--title={titel}", f"--filename={Path.home()}/"], capture_output=True, text=True)
            except OSError:
                self.rufe(lambda: self.meldung.emit("Dafür fehlt noch das Paket „zenity“.", False))
                return
            if r.returncode == 0 and r.stdout.strip():
                self.rufe(lambda: self.gewaehlt.emit(wofuer, r.stdout.rstrip("\n")))
        threading.Thread(target=arbeit, daemon=True).start()
    gewaehlt = pyqtSignal(str, str)

    @pyqtSlot(str, result=bool)
    def gleichePlatte(self, pfad):
        return backup.gleiche_platte(pfad)

    @pyqtSlot(result=str)
    def passwortvorschlag(self):
        return rettung.passwortvorschlag()

    @pyqtSlot(str, result="QVariant")
    def guete(self, p):
        return list(rettung.guete(p))

    @pyqtSlot(result="QVariant")
    def neuerZettel(self):
        """Ein frischer Rettungsschlüssel. Er steht nur im Arbeitsspeicher, bis der Mensch ihn hat."""
        self.rettung = rettung.neuer_schluessel()
        return rettung.gruppen(self.rettung)

    @pyqtSlot(int, str, result=bool)
    def gruppeStimmt(self, nr, text):
        return rettung.rein(text) == rettung.gruppen(self.rettung)[nr]

    @pyqtSlot(str)
    def druckeZettel(self, name):
        """Öffnet den Zettel zum Drucken. Die Datei liegt im Arbeitsspeicher und verschwindet mit dem Fenster."""
        if not self.rettung:
            return
        if not self.zettelordner:
            oben = os.environ.get("XDG_RUNTIME_DIR")
            self.zettelordner = tempfile.mkdtemp(prefix="rastona-zettel-", dir=oben if oben and os.path.isdir(oben) else None)
        ziel = Path(self.zettelordner) / "Rettungszettel.pdf"
        try:
            rettung.als_pdf(rettung.zettel(name, self.rettung, "backup", hilfe='Mit dem freien Programm restic (restic.net): restic -r "ORDNER RASTONA-BACKUP AUF DER PLATTE" restore latest --target "ZIELORDNER". Als Passwort den Schlüssel ohne Striche eintippen.'), ziel)
        except OSError:
            self.meldung.emit("Der Zettel ließ sich nicht erstellen. Bitte schreibe den Schlüssel ab.", False)
            return
        if not programme.oeffne(ziel):
            self.meldung.emit("Kein Programm für PDF gefunden. Bitte schreibe den Schlüssel ab.", False)

    @staticmethod
    def zielangabe(d):
        """Aus der Wahl im Fenster: (Ziel, Geheimes)"""
        if d["art"] == "laufwerk":
            return {"art": "laufwerk", "uuid": d["uuid"], "ordner": d.get("ordner", ""), "name": d["name"], "offen": bool(d.get("offen"))}, {}
        if d["art"] == "ordner":
            return {"art": "ordner", "pfad": d["pfad"], "name": d.get("name") or os.path.basename(d["pfad"]) or d["pfad"], "offen": bool(d.get("offen"))}, {}
        umgebung = {}
        for z in d.get("umgebung", "").splitlines():
            k, gleich, v = z.strip().partition("=")
            if not gleich and not k:
                continue
            if not gleich or not re.fullmatch(r"[A-Z][A-Z0-9_]*", k) or k.startswith(("RESTIC_", "LD_")) or k == "PATH":
                raise backup.Fehler(f"Diese Zeile versteht Rastona nicht: {k[:40]}")
            umgebung[k] = v
        ort = d["ort"].strip()
        if not re.match(r"(sftp|rest|s3|b2|azure|gs|swift|rclone):.", ort):
            raise backup.Fehler("Die Adresse muss mit sftp:, rest:, s3:, b2:, azure:, gs:, swift: oder rclone: beginnen.")
        return {"art": "fern", "name": d.get("name") or re.split(r"[:/@]", re.sub(r"^\w+:(\w+://)?([^@/]*@)?", "", ort))[0] or "Netz", "offen": False}, {"ort": ort, "umgebung": umgebung}

    @pyqtSlot(str, str, str)
    def richteEin(self, ziel, passwort, plan):
        """ziel und plan als JSON. Danach startet das erste Backup."""
        def f():
            z, geheim = self.zielangabe(json.loads(ziel))
            plan_ = json.loads(plan)
            fertig = backup.richte_ein(z, passwort, "" if z["offen"] else self.rettung, geheim, backup.lies())
            if plan_:
                backup.aendere(lambda e: e.update({k: plan_[k] for k in ("was", "wann") if k in plan_}))
            return fertig

        def ende(z):
            self.rettung = ""
            self.seite.emit("uebersicht")
            self.sichere(z["id"])
        self.arbeite("einrichten", f, ende)

    @pyqtSlot(str)
    def sucheBackups(self, ziel):
        """Liegt auf dem gewählten Laufwerk oder in dem Ordner schon ein Backup?"""
        d = json.loads(ziel)

        def f():
            wurzel = backup.haenge_ein(d["uuid"]) if d["art"] == "laufwerk" else d["pfad"]
            if not wurzel:
                raise backup.Fehler("Die Platte ist nicht mehr da. Stecke sie bitte wieder an.", "weg")
            aus = [{**d, "ordner": os.path.relpath(p, wurzel), "pfad": p, "titel": os.path.basename(p)} for p in backup.suche_backup(wurzel)]
            if not aus:
                raise backup.Fehler("Hier liegt kein Backup, das Rastona kennt.", "leer")
            return aus
        self.arbeite("suchen", f, lambda aus: self.setze(gefunden=aus))

    @pyqtSlot()
    def vergissGefundene(self):
        self.setze(gefunden=[], fehler="", art="")

    @staticmethod
    def eingabe(passwort):
        """Ein Rettungsschlüssel darf mit Strichen und klein getippt sein."""
        return rettung.lies(passwort) or passwort

    @pyqtSlot(str, str)
    def verbinde(self, ziel, passwort):
        def f():
            z, geheim = self.zielangabe(json.loads(ziel))
            return backup.verbinde(z, self.eingabe(passwort), geheim, backup.lies(), bool(rettung.lies(passwort)))

        def ende(z):
            self.setze(gefunden=[])
            self.seite.emit("uebersicht")
            self.meldung.emit("Dein Backup ist verbunden. Unter „Zurückholen“ findest du deine Dateien.", False)
        self.arbeite("verbinden", f, ende)

    @pyqtSlot(str, str)
    def oeffneMit(self, kennung, passwort):
        """Der Schlüsselbund kennt das Passwort nicht; der Mensch tippt es ein."""
        def f():
            z = backup.ziel(kennung)
            geheim = {"passwort": self.eingabe(passwort)}
            if z["art"] == "fern":
                geheim = {**backup.geheimnis(z, True), **geheim}
            r = backup.oeffne(z, geheim, backup.lies())
            r.pruefe_passwort()
            backup.aendere_ziel(kennung, mitzettel=bool(rettung.lies(passwort)) or backup.mit_zettel(z, r))
            try:
                backup.merke_geheimnis(z, geheim)
            except backup.Fehler:
                return geheim
            return None

        def ende(geheim):
            if geheim:
                self.geheim[kennung] = geheim
                self.meldung.emit("Es gibt keinen Schlüsselbund. Rastona vergisst das Passwort, wenn dieses Fenster zugeht.", False)
            if self.blick_["ziel"] == kennung:
                self.blicke(kennung)
            self.passwortDa.emit(kennung)
        self.arbeite("oeffnen", f, ende)
    passwortDa = pyqtSignal(str)

    # ------------------------------------------------------------ Ändern
    @pyqtSlot(str, "QVariant")
    def stelle(self, k, v):
        v = v.toVariant() if isinstance(v, QJSValue) else v
        if k in backup.VORGABEN and k != "ziele":
            v = int(v) if isinstance(backup.VORGABEN[k], int) and not isinstance(backup.VORGABEN[k], bool) else {n: int(x) for n, x in v.items()} if k == "behalten" else v
            backup.aendere(lambda e: e.update({k: v}))
            self.geaendert.emit()

    @pyqtSlot(str)
    def vergiss(self, kennung):
        self.geheim.pop(kennung, None)
        self.arbeite("vergessen", lambda: backup.vergiss(kennung), lambda _: self.meldung.emit("Rastona benutzt dieses Backup nicht mehr. Die Dateien darin liegen weiter auf der Platte.", False))

    @pyqtSlot(str, str)
    def aenderePasswort(self, kennung, neu):
        self.arbeite("passwort", lambda: backup.aendere_passwort(backup.ziel(kennung), neu, backup.lies()), lambda noch: (self.geheim.pop(kennung, None), self.seite.emit("uebersicht"),
                     self.meldung.emit("Das neue Passwort gilt ab jetzt." + (" Ein früheres Passwort öffnet das Backup weiterhin." if noch else ""), False)))

    @pyqtSlot(str)
    def schrumpfenGewollt(self, kennung):
        backup.schrumpfen_gewollt(kennung)
        self.geaendert.emit()

    @pyqtSlot(str)
    def erneuereZettel(self, kennung):
        def ende(alter_weg):
            self.rettung = ""
            self.seite.emit("uebersicht")
            self.meldung.emit("Der neue Zettel gilt. " + ("Den alten kannst du zerreißen." if alter_weg else "Vielleicht gilt auch ein älterer noch. Bewahre ihn weiter sicher auf."), False)
        self.arbeite("zettel", lambda: backup.neue_rettung(backup.ziel(kennung), self.rettung, backup.lies()), ende)

    @pyqtSlot(str)
    def zeigeAusduennen(self, kennung):
        def f():
            z = backup.ziel(kennung)
            d = backup.duenne_aus(backup.oeffne(z, self.geheim.get(kennung), backup.lies(), fragen=True), backup.lies(), True)
            return {"ziel": kennung, "weg": [wann(t) for t in sorted(d["weg"])], "bleibt": len(d["bleibt"])}
        self.arbeite("ausduennen", f, lambda d: self.duennung.emit(d))
    duennung = pyqtSignal("QVariant")

    @pyqtSlot(str)
    def duenneAus(self, kennung):
        def f():
            z = backup.ziel(kennung)
            with backup.Lauf("aufraeumen", z) as l:
                l.zeige(schritt="aufraeumen")
                r = backup.oeffne(z, self.geheim.get(kennung), backup.lies())
                aus = len(backup.duenne_aus(r, backup.lies())["weg"])
                backup.merke_stand(kennung, frei=backup.freier_platz(r.ort))
                return aus
        self.arbeite("ausduennen", f, lambda n: self.meldung.emit(f"{zahl(n, 'alter Stand', 'alte Stände')} entfernt.", False))

    # ------------------------------------------------------------ Sichern und Zurückholen
    def starte(self, kennung, *a):
        """Startet den eigenen Vorgang. Ein Passwort, das nur das Fenster kennt, geht durch ein Rohr."""
        if self.vorgang or backup.lauf():
            self.meldung.emit("Es läuft schon ein Backup.", False)
            return
        geheim = self.geheim.get(kennung)
        umgebung = {**os.environ, "PYTHONUNBUFFERED": "1"}
        self.fehltext = backup.ablage()
        self.vorgang = subprocess.Popen([*zuruf.rastona(), "backup", *a, *(["--geheim"] if geheim else [])], cwd=Path.home(), env=umgebung, stdin=subprocess.PIPE if geheim else subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.fehltext, start_new_session=True)
        self.vorgang.kennung, self.vorgang.seit = kennung, time.time()
        if geheim:
            self.vorgang.stdin.write((json.dumps(geheim) + "\n").encode())
            self.vorgang.stdin.close()
        self.lief = {"was": a[0], "ziel": kennung, "schritt": "start", "anteil": -1}
        self.geaendert.emit()

    @pyqtSlot(str)
    def sichere(self, kennung):
        self.starte(kennung, "jetzt", kennung, "--still")

    @pyqtSlot(str)
    def wirfAus(self, kennung):
        def f():
            if fehler := backup.wirf_aus(backup.ziel(kennung)):
                raise backup.Fehler(fehler)
        self.arbeite("auswerfen", f, lambda _: self.meldung.emit("Du kannst die Platte jetzt abziehen.", False))

    @pyqtSlot(str)
    def pruefeAlles(self, kennung):
        self.starte(kennung, "pruefen", kennung, "--still")

    @pyqtSlot()
    def halteAn(self):
        backup.halte_an()

    @pyqtSlot(str, str, str)
    def hole(self, pfade, wohin, bei):
        """wohin leer = an den alten Platz"""
        b = self.blick_
        extra = ["--nach", wohin] if wohin else ["--alter-platz", *(["--" + bei] if bei in ("fehlende", "ersetzen") else [])]
        self.starte(b["ziel"], "holen", b["stand"], *json.loads(pfade), "--ziel", b["ziel"], *extra)

    def fertig(self, p):
        """Ein selbst gestarteter Vorgang ist zu Ende."""
        code, was, kennung = p.returncode, p.args[p.args.index("backup") + 1], p.kennung
        with self.fehltext:
            text = backup.letzte_zeile(self.fehltext)
        if code == 130:
            self.meldung.emit("Angehalten.", False)
        elif was == "holen":
            d = backup.lies_json(backup.zwischenordner() / "backup-geholt.json")
            if d.get("zeit", 0) >= p.seit - 1 and d.get("fehler"):
                self.setze(fehler=d["fehler"], art=d.get("art", ""))
            elif d.get("zeit", 0) >= p.seit - 1:
                self.geholt.emit(d)
            elif code in (0, 3):
                self.meldung.emit("Deine Dateien sind zurück.", False)
            elif text:
                self.setze(fehler=text)
            else:
                self.setze(fehler="Das Zurückholen ist abgebrochen. An deinen Dateien wurde nichts überschrieben.")
        elif was == "pruefen":
            self.meldung.emit("Das ganze Backup ist in Ordnung.", False) if code == 0 else self.setze(fehler=text or "Die Prüfung wurde unterbrochen.")
        elif code == 0:
            self.meldung.emit("Fertig. Deine Dateien sind gesichert.", False)
        elif code != 3:
            s = backup.nach_lauf(kennung, code, text, p.seit)
            if s["art"] in ("passwort", "schluesselbund"):
                self.passwortNoetig.emit(kennung)
            elif s != backup.stand().get(kennung):          # der Lauf konnte sein Scheitern nicht aufschreiben
                self.setze(fehler=s["text"], art=s["art"])
        self.geaendert.emit()
    passwortNoetig = pyqtSignal(str)

    @pyqtSlot(str)
    def zeigeInDateien(self, pfad):
        subprocess.Popen([*zuruf.rastona(), "dateien", pfad], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    # ------------------------------------------------------------ Im Backup blättern
    blick = pyqtProperty("QVariant", lambda s: {k: v for k, v in s.blick_.items() if k != "dateien"}, notify=listeGeaendert)
    dateien = pyqtProperty(str, lambda s: json.dumps(s.blick_["dateien"], ensure_ascii=False), notify=listeGeaendert)

    def frage(self, f, da, **vorab):
        self.nummer += 1
        nr = self.nummer
        self.blick_ = {**self.blick_, **vorab, "laedt": True}
        self.listeGeaendert.emit()

        def fertig(aus, fehler="", art=""):
            if nr != self.nummer:
                return
            self.blick_ = {**self.blick_, **(da(aus) if not fehler else {}), "laedt": False}
            if fehler:
                if art in ("passwort", "schluesselbund"):
                    self.passwortNoetig.emit(self.blick_["ziel"])
                else:
                    self.setze(fehler=fehler, art=art)
            self.listeGeaendert.emit()

        def arbeit():
            try:
                z = backup.ziel(self.blick_["ziel"])
                aus = f(backup.oeffne(z, self.geheim.get(z["id"]), backup.lies(), fragen=True))
                self.rufe(lambda: fertig(aus))
            except backup.Fehler as e:
                self.rufe(lambda t=str(e), a=e.art: fertig(None, t, a))
            except Exception as e:      # noqa: BLE001
                print("rastona: Backup lesen:", repr(e), file=sys.stderr)
                self.rufe(lambda: fertig(None, "Das Backup ließ sich nicht lesen."))
        threading.Thread(target=arbeit, daemon=True).start()

    @staticmethod
    def zeile(d):
        return {"name": os.path.basename(d["pfad"]) or "/", "pfad": d["pfad"], "ordner": d["ordner"], "groesse": "" if d["ordner"] else backup.groesse(d["groesse"]), "geaendert": time.strftime("%d.%m.%Y %H:%M", time.localtime(d["geaendert"])) if d["geaendert"] else "",
                "stand": d.get("stand", ""), "vom": wann(d["zeit"]) if d.get("zeit") else ""}

    @pyqtSlot(str)
    def blicke(self, kennung):
        """Öffnet ein Backup zum Stöbern: der neueste Stand, der eigene Ordner."""
        self.blick_ = {"ziel": kennung, "staende": [], "stand": "", "pfad": "", "dateien": [], "laedt": True, "suche": "", "datei": ""}

        def da(staende):
            if not staende:
                return {"staende": []}
            QTimer.singleShot(0, lambda: self.zeigeStand(staende[0]["id"], ""))
            mehrere = len({(s["rechner"], s["wer"]) for s in staende}) > 1
            return {"staende": [{"id": s["id"], "wann": wann(s["zeit"]), "wer": f"{s['wer']} auf {s['rechner']}" if mehrere else "", "heim": s["heim"], "pfade": s["pfade"]} for s in staende]}
        self.frage(lambda r: r.staende(), da)

    @pyqtSlot(str, str)
    def zeigeStand(self, stand, pfad):
        s = next((s for s in self.blick_["staende"] if s["id"] == stand), None)
        if not s:
            return
        # Beim Wechsel des Stands im selben Ordner bleiben; sonst mit dem beginnen, was gesichert wurde.
        pfad = pfad or self.blick_["pfad"] or (s["pfade"][0] if len(s["pfade"]) == 1 else s["heim"] if s["heim"] and any(p.startswith(s["heim"]) for p in s["pfade"]) else "/")

        def f(r):
            aus = []
            for d in r.inhalt(stand, *([pfad] if pfad != "/" else [])):
                if (os.path.dirname(d["path"]) or "/") == pfad.rstrip("/") or pfad == "/" and d["path"].count("/") == 1:
                    aus.append({"pfad": d["path"], "ordner": d["type"] == "dir", "groesse": d.get("size", 0), "geaendert": backup.zeit_aus(d["mtime"])})
            if pfad == s["heim"]:       # Ordner von woanders, die mitgesichert wurden, statt der Verknüpfung zeigen, die zu ihnen führt
                fremd = {p: os.path.basename(p) for p in s["pfade"] if not backup.in_einem(p, [pfad]) and p != "/"}
                aus = [a for a in aus if a["ordner"] or a["groesse"] or os.path.basename(a["pfad"]) not in fremd.values()]
                aus += [{"pfad": p, "ordner": True, "groesse": 0, "geaendert": 0} for p in fremd]
            return sorted(aus, key=lambda d: (os.path.basename(d["pfad"]).startswith("."), not d["ordner"], programme.einfach(os.path.basename(d["pfad"]))))
        self.frage(f, lambda l: {"dateien": [self.zeile(d) for d in l]}, stand=stand, pfad=pfad, suche="", datei="")

    @pyqtSlot(str)
    def suche(self, wort):
        if not wort.strip():
            self.zeigeStand(self.blick_["stand"], self.blick_["pfad"])
            return
        self.frage(lambda r: backup.finde(r, wort.strip())[:500], lambda l: {"dateien": [self.zeile(d) for d in l]}, suche=wort.strip())

    @pyqtSlot(str)
    def nimmStand(self, stand):
        """Bei Suchtreffern und Fassungen gehört jede Zeile zu einem eigenen Stand."""
        self.blick_ = {**self.blick_, "stand": stand}

    def zeige_fassungen(self, pfad):
        """„Frühere Fassungen“ aus dem Rechtsklick in „Dateien“"""
        e = backup.lies()
        if not e["ziele"]:
            self.seite.emit("uebersicht")
            self.meldung.emit("Frühere Fassungen gibt es erst, wenn ein Backup eingerichtet ist.", False)
            return
        z = next((z for z in e["ziele"] if backup.erreichbar(z)), e["ziele"][0])
        self.blick_ = {"ziel": z["id"], "staende": [], "stand": "", "pfad": "", "dateien": [], "laedt": True, "suche": "", "datei": pfad}
        self.seite.emit("holen")
        self.frage(lambda r: backup.fassungen(r, pfad), lambda l: {"dateien": [self.zeile(d) for d in l]})

    # ------------------------------------------------------------ Rückweg vor Updates
    @pyqtProperty("QVariant", notify=geaendert)
    def rueckweg(self):
        s, punkte = lies_punkte()
        letzter = s.get("letzter") if isinstance(s.get("letzter"), dict) else {}
        snapper = os.path.exists("/etc/snapper/configs/root")
        return {"da": bool(shutil.which("timeshift")), "an": s.get("an") is True, "behalten": s.get("behalten", 3), "pause": s.get("pause", 6), "snapper": snapper,
                "fehler": letzter.get("text", "") if letzter.get("gut") is False else "", "selbst": system.familie() in ("debian", "arch", "fedora"), "fest": system.unveraenderlich(),
                "punkte": [{"name": p["name"], "wann": wann(p.get("zeit")), "text": str(p.get("text") or "").removeprefix("Rastona: ").removeprefix("Kniff: ") or "Mit Timeshift angelegt"} for p in punkte]}

    @pyqtSlot(str, str)
    def rueck(self, was, wert, *mehr):
        a = [was, *([wert] if wert else []), *mehr]

        def fertig(code, letzte):
            self.geaendert.emit()
            if code == 5:
                try:
                    v = json.loads(letzte)
                except ValueError:
                    v = {"unklar": True}
                self.verlust.emit(wert, verlusttext(v))
            elif code == 4:
                subprocess.Popen(["timeshift-launcher"], stdin=subprocess.DEVNULL, start_new_session=True)
                self.setze(fehler=f"Bei deinem Rechner macht das „Timeshift“ selbst. Wähle dort den Punkt {wert.replace('_', ' ')} und klicke auf „Wiederherstellen“.")
            elif code == 126:
                self.meldung.emit("Ohne Passwort geht das nicht.", False)
            elif code:
                self.setze(fehler=rastona.meldung(letzte.removeprefix("Rastona: ")) or "Das hat nicht geklappt.")
            elif was in ("einrichten", "punkt"):
                self.meldung.emit("Der Sicherungspunkt ist fertig.", False)
        self.verwalte("rueckweg", [str(RUECKWEG), *a], fertig)
    verlust = pyqtSignal(str, str)

    @pyqtSlot(str)
    def trotzdemZurueck(self, name):
        self.rueck("zurueck", name, "--trotzdem")

    # ------------------------------------------------------------ Start
    def oeffne(self, a):
        if a[:1] == ["fassungen"] and len(a) > 1:
            self.zeige_fassungen(a[1])
        elif a[:1] == ["rueckweg"]:
            self.seite.emit("rueckweg")
        self.nachVorn.emit()

    def raeume_auf(self):
        if self.zettelordner:
            shutil.rmtree(self.zettelordner, ignore_errors=True)


def main(a):
    if a[:1] == ["fassungen"]:
        if len(a) != 2:
            print("Aufruf: rastona backup fassungen DATEI", file=sys.stderr)
            return 1
        a = ["fassungen", os.path.abspath(a[1])]
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    try:
        bus.call_sync(BUSNAME, BUSPFAD, BUSNAME, "Oeffne", GLib.Variant("(as)", (a,)), None, Gio.DBusCallFlags.NO_AUTO_START, 5000)
        return 0            # läuft schon und kommt nach vorn
    except GLib.Error:
        pass
    from .shell import fehler
    sys.excepthook = fehler
    for v in [v for v in os.environ if v.startswith("QT_") and v != "QT_QPA_PLATFORM"]:
        del os.environ[v]
    os.environ.update(design.qt_masse())
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication([sys.argv[0], "-name", "rastona-backup"])
    bilder.ohne_grafikkarte()
    for v in ("QT_SCALE_FACTOR", "QT_FONT_DPI", "QT_QUICK_CONTROLS_STYLE", "PYTHONPATH", "PYTHONNOUSERSITE"):
        os.environ.pop(v, None)
    app.setApplicationName("rastona-backup")
    app.setDesktopFileName("rastona-backup")
    symbol = next((p for p in (Path("/usr/share/icons/hicolor/scalable/apps/rastona-backup.svg"), Path(__file__).parent.parent / "paket/rastona-backup.svg") if p.exists()), "")
    app.setWindowIcon(QIcon(str(symbol)))
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: app.quit())
    d = Fenster(app)
    schrift = app.font()
    schrift.setFamily(d.schrift)
    app.setFont(schrift)
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("datei", dateibilder.Dateibilder())
    maschine.rootContext().setContextProperty("D", d)
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/backup/Backup.qml")))
    if not maschine.rootObjects():
        return 3

    def ruf(_b, _s, _o, _i, _name, werte, antwort):
        antwort.return_value(None)
        QTimer.singleShot(0, lambda: d.oeffne(werte.unpack()[0]))
    bus.register_object(BUSPFAD, Gio.DBusNodeInfo.new_for_xml(BUSXML).interfaces[0], ruf, None, None)
    Gio.bus_own_name_on_connection(bus, BUSNAME, Gio.BusNameOwnerFlags.NONE, None, None)
    d.oeffne(a)
    code = app.exec()
    d.raeume_auf()
    sys.stdout.flush()
    os._exit(code)          # laufende Hintergrundfäden halten das Ende sonst auf
