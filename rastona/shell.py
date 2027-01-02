"""Die Oberfläche: Leiste, Startmenü, Hintergrund und alles, was die Win-Taste auslöst."""
import faulthandler
import json
import os
import pwd
import shutil
import signal
import subprocess
import sys
import threading
import tempfile
import time
import traceback
from pathlib import Path

import gi
from PyQt6.QtCore import QFileSystemWatcher, QMimeData, QObject, QPoint, QRect, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QClipboard, QColor, QCursor, QGuiApplication, QIcon, QImage, QPainter
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickWindow

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import ablage, bildfarben, bildtext, dateibilder, design, dienste, einstellungen, fremdstarter, geheim, hilfen, leisten, mitnehmen, programme, server, setups, setupwerk, skins, sperre, suchen, system, tasten, vonkniff, webseiten  # noqa: E402
from .altsymbole import Altsymbole  # noqa: E402
from .bilder import Bilder, fotoordner, ohne_grafikkarte  # noqa: E402
from .anzeige import Anzeige  # noqa: E402
from .aufnehmen import Aufnehmer  # noqa: E402
from .auskunft import Auskunft  # noqa: E402
from .einstellungen import Einstellungen  # noqa: E402
from .fenster import PLAETZE, Fenster  # noqa: E402
from .fensterplatz import Fensterplatz, letzter  # noqa: E402
from .funk import Bluetooth  # noqa: E402
from .gesten import Gesten  # noqa: E402
from .grund import Grund, ist_bewegt  # noqa: E402
from .haus import Haus  # noqa: E402
from .hilfen import Hilfen  # noqa: E402
from .ideen import Ideen  # noqa: E402
from .iphone import IPhone  # noqa: E402
from .verbindung import Halter  # noqa: E402
from .korb import Korb  # noqa: E402
from .kinder import Kinder  # noqa: E402
from .kistelle import KI  # noqa: E402
from .sprachdienst import Sprachdienst  # noqa: E402
from .leuchttasten import Leuchttasten  # noqa: E402
from .modell import Zeilen  # noqa: E402
from .regelung import Regelung  # noqa: E402
from .anfang import Anfang  # noqa: E402
from .neues import Neues  # noqa: E402
from .rundgang import OFFEN, Rundgang, erster_start  # noqa: E402
from .schreibtisch import Schreibtisch  # noqa: E402
from .schuetteln import Schuetteln  # noqa: E402
from .spielmodus import Spielmodus  # noqa: E402
from .schirmwechsel import Schirmwechsel  # noqa: E402
from .backupwache import Backupwache  # noqa: E402
from .downloads import Downloads  # noqa: E402
from .werkstatt import Werkstatt  # noqa: E402
from .zubehoer import Zubehoer  # noqa: E402
from .widgets import Widgets  # noqa: E402

BUSNAME, BUSPFAD = "io.github.mcullmann.Rastona", "/io/github/mcullmann/Rastona"
BUSXML = """<node><interface name="io.github.mcullmann.Rastona">
<method name="Tue"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="NeuLesen"/>
<method name="Frage"><arg type="s" direction="in"/></method>
<method name="Sage"><arg type="s" direction="in"/></method>
</interface></node>"""

KLAPPEN = ("skins", "ablage", "karte", "befehle", "tricks", "schnell", "zeit", "bildschirme", "ausschalten", "schublade", "diktat", "zeichen", "ki", "setups", "neues", "sprache")
# Was „rastona tue“ außer Tasten und Klappen noch annimmt
WEITERE = {"iphone-koppeln", "start", "neustart", "hintergrundbild", "naechstes", "netztaste", "einstellungen", "rundgang-zu", "sperren-selbst"}
AUFGABEN = ("org.gnome.SystemMonitor", "gnome-system-monitor", "gnome-system-monitor-kde", "mate-system-monitor", "xfce4-taskmanager", "org.kde.plasma-systemmonitor",
            "org.kde.ksysguard", "net.nokyan.Resources", "io.missioncenter.MissionCenter", "lxtask", "btop", "htop")


def eigenschaft(typ, name, melder):
    """Lesbarer Wert für QML, der unter self._w liegt."""
    return pyqtProperty(typ, fget=lambda self: self._w[name], notify=melder)


class Kern(QObject):
    skinGeaendert = pyqtSignal()
    skinsGeaendert = pyqtSignal()
    tippsGeaendert = pyqtSignal()
    kachelnGeaendert = pyqtSignal()
    bildstandGeaendert = pyqtSignal()
    fensterGeaendert = pyqtSignal()
    systemGeaendert = pyqtSignal()
    meldungenGeaendert = pyqtSignal()
    lageGeaendert = pyqtSignal()
    winGeaendert = pyqtSignal()
    offenGeaendert = pyqtSignal()
    schreibtischGeaendert = pyqtSignal()
    programmeGeaendert = pyqtSignal()
    neueMeldung = pyqtSignal("QVariant")
    meldungWeg = pyqtSignal(int)
    einblendung = pyqtSignal(str, int, str)
    menueGezeigt = pyqtSignal("QVariant", int, int)
    kanteGezeigt = pyqtSignal("QVariant")
    platzwahlGezeigt = pyqtSignal(str)          # als JSON; leer: weg damit
    platzGetroffen = pyqtSignal(int, int)
    netzAntwort = pyqtSignal(str, str)
    aufnahme = pyqtSignal(str)
    ablageGeaendert = pyqtSignal()
    ablageWeiter = pyqtSignal()         # Win gehalten, noch einmal V: einen Eintrag weiter
    ablageNimm = pyqtSignal()           # Win losgelassen: den gewählten einfügen
    bedecktGeaendert = pyqtSignal()

    def __init__(self, app, bilder):
        super().__init__()
        self.app, self.bilder = app, bilder
        self.e = Einstellungen()
        self.skins = skins.alle_skins()
        design.waehle(skins.bedienung(self.e, self.skins), self.e["regeln"])
        self.optionen_ = json.loads((skins.DATEN / "optionen.json").read_text("utf-8"))
        self.schrift = design.schriftart()
        self.faktor = max(1, round(app.primaryScreen().devicePixelRatio()))
        self._w = {"bedeckt": [], "modus": "", "win": False, "bildstand": 0, "schreibtisch": []}
        self.fensterobjekte = {}
        self.leistenfenster, self.leisten_zu, self.leistenlaengen = {}, set(), {}     # je Nummer der Leiste
        self.nachruecken = QTimer(self, singleShot=True, interval=200)
        self.nachruecken.timeout.connect(self.ruecke_nach)
        self.zugeklappt = {}
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.befehle = dienste.Befehle(self)
        self.serverwache = QFileSystemWatcher([str(o) for o in (einstellungen.ordner(), server.ssh_ordner()) if o.is_dir()], self)
        self.lies_server()
        self.lies_webseiten()
        self.webwunsch = {}             # Webseiten, die in die Leiste sollen, sobald ihr Eintrag gelesen ist
        self.programme = programme.Programme()
        self.x = Fenster(eltern=self)
        self.x.gleiter.dauer = self.gleitdauer
        self.startet = {}               # Programm -> (Fenster beim Start, Zeitpunkt); bis ein neues Fenster kommt, hüpft sein Symbol
        self.leiste_eng = False         # passen einzelne Fenster gerade nicht in die Leiste?
        self.leiste_ = Zeilen(["id", "prog", "name", "titel", "bild", "offen", "aktiv", "fenster", "titelliste", "fest", "ruft", "startet", "neben"], self)
        self.ablage_ = Zeilen(["id", "text", "bild", "name", "fest", "platz"], self)
        self.verlauf, self.fest, self.zuletzt = [], ablage.lies(), None       # zuletzt: was Rastona gerade zum Einfügen bereithält
        self.win_unten = self.ablage_gehalten = self.ablage_blaettert = False
        self.ablageort_ = None
        self.ordne_ablage()
        self.info_ = Zeilen(["id", "bild", "name", "text", "ruft"], self)
        self.meldungen_ = dienste.Benachrichtigungen(self.bus, bilder, self)
        self.infobereich = dienste.Infobereich(self.bus, bilder, self, self.altsymbole())
        self.system_ = dienste.System(self.befehle, self)
        self.skin_ = None
        self.speichern = QTimer(self, singleShot=True, interval=400)
        self.speichern.timeout.connect(lambda: self.e.speichern())
        self.auftragen = QTimer(self, singleShot=True, interval=350)
        self.auftragen.timeout.connect(self.trage_auf)
        self.eigenwache = QFileSystemWatcher(self)
        self.eigenwache.directoryChanged.connect(self.eigenes_neu)
        self.eigenwache.fileChanged.connect(self.eigenes_neu)
        self.achte_auf_eigenes()
        self.serveruhr = QTimer(self, singleShot=True, interval=300)
        self.serveruhr.timeout.connect(self.lies_server)
        self.serverwache.directoryChanged.connect(lambda *_: self.serveruhr.start())
        self.neue_lage = QTimer(self, singleShot=True, interval=500)
        self.neue_lage.timeout.connect(self.richte_ein)
        if self.e["erweitert"]:      # bis 0.8 hatte „Anpassen“ einen eigenen Schalter
            self.e["erweitert"] = False
            self.e["system"]["rastona.erweitert"] = True
        self.regelung = Regelung(self)
        self.regelung.werteGeaendert.connect(self.tippsGeaendert)
        self.anzeige = Anzeige(self, self.regelung)
        self.schirmwechsel = Schirmwechsel(self, self.regelung)
        self.funk = Bluetooth(self.system_.dbus, self.befehle, self)
        self.funk.gefragt.connect(lambda: self.oeffne_einstellungen("bluetooth"))
        self.spiel = Spielmodus(self)
        self.auskunft = Auskunft(self)
        self.film = Aufnehmer(self)
        self.gesten = Gesten(self)
        self.zappel = Schuetteln(self)
        self.werk = Werkstatt(self)
        self.fensterplatz = Fensterplatz(self)
        self.hilfen = Hilfen(self)
        self.gesten.geaendert.connect(self.werk.tastenGeaendert)
        if programme.uebernimm_dateien(self.e, self.programme.alle) | programme.uebernimm_terminal(self.e, self.programme.alle):
            self.speichern.start()
        if erster_start(self.e, bool(os.environ.get("RASTONA_NOTSTART"))):
            self.e["rundgang"] = OFFEN
            self.e["anfang"] = {**self.e["anfang"], "start": True}
            self.e["neues"] = system.fassung()       # Wer neu anfängt, für den ist alles neu.
            self.speichern.start()
        self.mitgebracht = mitnehmen.uebernimm(self.e, self.programme)
        if self.mitgebracht[1]:
            self.speichern.start()
        if self.e["leiste"] is None:
            self.e["leiste"] = self.programme.vorschlag()[:4]
        if self.e["kacheln"] is None:
            self.e["kacheln"] = self.programme.vorschlag()
        self.bildquelle, self.bildinhalt, self.bildtoene_, self.spielfarben = None, ([], []), [], {}
        self.grund = Grund(self)
        self.grund.vor_dem_start()
        self.rechne_skin()
        self.ideen = Ideen(self)
        self.ideen.diktatGeaendert.connect(lambda: self.auskunft.auffrischen("diktat"))
        self.ideen.diktatGeaendert.connect(lambda: self.hilfen.diktat_da())
        self.tisch = Schreibtisch(self)
        self.x.geaendert.connect(self.lies_fenster)
        self.weiche = QTimer(self, singleShot=True, interval=120)
        self.weiche.timeout.connect(self.sieh_nach_fenstern)
        for s in (self.x.geaendert, self.x.bewegt, self.lageGeaendert):
            s.connect(lambda: self.weiche.isActive() or self.weiche.start())
        self.x.taste.connect(self.tue)
        self.x.wache.connect(self.wache)
        self.x.kante.connect(self.zeige_kante)
        self.x.platzwahl.connect(self.zeige_platzwahl)
        self.x.platzfeld.connect(self.platzGetroffen)
        self.infobereich.geaendert.connect(self.lies_info)
        self.infobereich.menue.connect(lambda m: self.menueGezeigt.emit(m, *self.menueort))
        self.system_.geaendert.connect(self.systemGeaendert)
        self.system_.anzeige.connect(lambda was, p: self.einblendung.emit(was, p, ""))
        self.system_.hinweis.connect(lambda t: self.selbstmeldung("Akku fast leer", t))
        self.meldungen_.neu.connect(self.neue_meldung)
        self.meldungen_.weg.connect(self.meldungWeg)
        self.eigene_knoepfe = {}        # Meldung -> was ihr Knopf tut
        self.meldungen_.weg.connect(lambda n: self.eigene_knoepfe.pop(n, None))
        self.meldungen_.geaendert.connect(self.meldungenGeaendert)
        self.menueort = (0, 0)
        self.zwischenablage = app.clipboard()
        self.zu_teilen = 0, ""
        self.zwischenablage.dataChanged.connect(self.kopiert)
        self.ablagenummer, self.eigene_ablage = 0, False
        self.programmwache = Gio.AppInfoMonitor.get()
        self.programmwache.connect("changed", lambda *_: self.programmuhr.start())
        self.programmuhr = QTimer(self, singleShot=True, interval=800)
        self.programmuhr.timeout.connect(self.lies_programme)
        info = Gio.DBusNodeInfo.new_for_xml(BUSXML).interfaces[0]
        self.bus.register_object(BUSPFAD, info, self.busruf, None, None)
        # Kommt mit den Linux-Updates eine neue Fassung, läuft bis zum Neustart noch die alte.
        self.fassung = self.fassung_eben = system.fassung()
        self.fassungsuhr = QTimer(self, interval=60_000)
        self.fassungsuhr.timeout.connect(self.pruefe_fassung)
        self.fassungsuhr.start()
        self.winuhr = QTimer(self, singleShot=True)
        self.winuhr.timeout.connect(lambda: self.setze_win(True))
        app.primaryScreen().geometryChanged.connect(lambda *_: self.neue_lage.start())
        app.screenAdded.connect(lambda *_: self.neue_lage.start())
        app.screenRemoved.connect(lambda *_: self.neue_lage.start())
        app.primaryScreenChanged.connect(lambda *_: self.neue_lage.start())
        self.lies_schreibtisch()
        self.geheimuhr = QTimer(self, singleShot=True)
        self.geheimuhr.timeout.connect(self.raeume_geheimes)
        self.widgets = Widgets(self)
        self.haus = Haus(self)
        self.zubehoer = Zubehoer(self)
        self.zubehoer.geaendert.connect(lambda: self.auskunft.auffrischen("strom.akku"))
        self.downloads = Downloads(self)
        self.backupwache = Backupwache(self)
        self.korb = Korb(self)
        self.ki = KI(self)
        self.sprache = Sprachdienst(self)
        self.ki.geaendert.connect(self.widgets.passwoerter_.ki_geaendert)
        self.bildtext = bildtext.Wache(self)
        self.iphone = IPhone(self, self.system_.dbus)
        self.verbindung = Halter(lambda: self.regelung("handy.halten") is not False, lambda: "org.kde.kdeconnect.daemon.desktop" not in self.regelung.gemerkt.get("autostart.aus", []), self.frisch_kopiert)
        self.verbindung.start()
        self.rundgang = Rundgang(self)
        self.anfang = Anfang(self)
        self.neues = Neues(self)
        self.kinder = Kinder(self)
        self.setups = setupwerk.Setups(self)
        self.leuchttasten = Leuchttasten(self)

    def sehprobe(self):
        """Manche Grafiktreiber zeigen mit picom über OpenGL nur schwarze Fenster. Dann übernimmt das einfache Verfahren."""
        if os.environ.get("RASTONA_PICOM") != "glx" or self.bilder.hintergrund is None or not self.x.hat_schatten():
            return
        s = self.app.primaryScreen()
        ist = s.grabWindow(0).toImage()
        soll = self.bilder.hintergrund.scaled(ist.size())
        punkte = [(ist.width() * i // 12, ist.height() * j // 12) for i in range(1, 12) for j in range(1, 10)]
        hell = [(x, y) for x, y in punkte if soll.pixelColor(x, y).lightness() > 20]
        if hell and all(ist.pixelColor(x, y).lightness() < 4 for x, y in hell):
            print("rastona: OpenGL zeigt hier nichts an, picom wechselt auf xrender")
            os.environ["RASTONA_PICOM"] = "xrender"
            self.trage_auf()
            self.befehle.los(["pkill", "-U", str(os.getuid()), "-x", "picom"])     # die Sitzung startet es neu

    # ------------------------------------------------------------ Skin
    def skin_mit(self, kennung):
        return next((s for s in self.skins if s["id"] == kennung), self.skins[-1])

    def gezeigter(self):
        """Der Skin, der gerade zu sehen ist: der gewählte oder der, den der Spielmodus darüberlegt."""
        return next((s for s in self.skins if s["id"] == self.spiel.ueberzogen), None) or self.skin_mit(self.e["skin"])

    def anpassungen(self):
        """Die Farben aus dem Hintergrundbild gehören zum gezeigten Skin; die des Spielmodus stehen in keiner Datei."""
        return {**self.e["anpassungen"], "bild": self.spielfarben} if self.spiel.ueberzogen else self.e["anpassungen"]

    def rechne_skin(self):
        self.e["skin"] = self.skin_mit(self.e["skin"])["id"]
        grund = self.gezeigter()
        self.faerbe(grund)
        gueltig = {}
        for k, v in skins.eigene(self.anpassungen(), grund["id"]).items():
            try:
                gueltig[k] = skins.pruefe(k, v, self.skins)
            except ValueError as f:
                print("rastona:", f)
        self.skin_ = skins.fertig(grund, gueltig, skins.stark(self.e))
        self.lage_ = self.leisten_ = None
        self.bilder.skin = self.skin_

    def hintergrundpfad(self, grund):
        """Die Datei des Hintergrundbilds, das mit diesem Skin zu sehen ist."""
        if self.regelung("grund.lage") == "farbe":
            pfad = design.ordner() / f"farbe-{self.regelung('grund.farbe')[1:]}.svg"
            design.schreibe(pfad, f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="9"><rect width="16" height="9" fill="{self.regelung("grund.farbe")}"/></svg>')
            return pfad
        wahl = {**skins.standard(grund), **skins.eigene(self.e["anpassungen"], grund["id"])}["hintergrund"]
        if wahl == "bleibt" and self.e["eigenesBild"] and os.path.isfile(self.e["eigenesBild"]):
            return self.e["eigenesBild"]
        return skins.DATEN / f"skins/hintergrund/{wahl if wahl != 'bleibt' else grund.get('basis', grund['id'])}.svg"

    def faerbe(self, grund):
        """Holt die Farben aus dem Hintergrundbild, wenn das gewünscht ist. Das eigene Bild des Skins passt schon. Antwortet, ob sich etwas geändert hat."""
        wie, neu = self.regelung("grund.farben"), {}
        self.bildtoene_ = []
        if wie != "aus":
            pfad = self.hintergrundpfad(grund)
            try:
                stand = (str(pfad), os.stat(pfad).st_mtime_ns)
            except OSError:
                stand = (str(pfad), 0)
            if self.bildquelle != stand:
                self.bildquelle, self.bildinhalt = stand, bildfarben.lies(pfad)
            if Path(pfad) != skins.DATEN / f"skins/hintergrund/{grund.get('basis', grund['id'])}.svg":
                self.bildtoene_ = self.bildinhalt[0]
                eigene = skins.aussehen({**self.e["anpassungen"], "bild": {}}, grund["id"])
                neu = bildfarben.werte(grund, eigene, self.bildinhalt, wie, self.regelung("grund.farbkraft"), self.regelung("grund.farbwahl"))
        if neu == self.anpassungen().get("bild", {}):
            return False
        if self.spiel.ueberzogen:
            self.spielfarben = neu
            return True
        self.e["anpassungen"].pop("bild", None)
        if neu:
            self.e["anpassungen"]["bild"] = neu
        return True

    @pyqtProperty("QVariantList", notify=skinGeaendert)
    def bildtoene(self):
        """Die Farben, die Rastona im Hintergrundbild gefunden hat; leer auch dann, wenn der Skin sein eigenes Bild zeigt."""
        return self.bildtoene_

    def lade_hintergrund(self):
        pfad = self.hintergrundpfad(self.gezeigter())
        g = self.app.primaryScreen().size()
        self.bilder.setze_hintergrund(pfad, g.width() * self.faktor, g.height() * self.faktor)

    def gleitdauer(self):
        """Wie lange ein Fenster zu seinem neuen Platz unterwegs ist, in Millisekunden."""
        return 0 if self.regelung("hilfe.ruhe") or self.spiel.gilt("effekte") else round(2.6 * self.skin_["werte"]["tempo"])

    def zeige_skin(self, merken=True):
        alt = self.skin_ and self.skin_["id"]
        self.spiel.skin_gewechselt()
        self.rechne_skin()
        anders = alt and alt != self.skin_["id"]
        if anders:          # Das bisherige Bild bleibt stehen, bis der neue Skin ganz da ist, und vergeht dann weich.
            self.ueberbruecke_schatten()
        self.grund.skin_gezeigt()
        self.regelung.skin_gewechselt()
        self.ideen.werte_geaendert()
        self.lade_hintergrund()
        self.richte_ein()
        self.lies_fenster()
        self.auftragen.start(0 if anders else 350)
        if merken:
            self.speichern.start()

    def trage_auf(self):
        """Gibt den Skin an Fensterrahmen, Schatten und Programme weiter."""
        glx = os.environ.get("RASTONA_PICOM", "glx") == "glx"
        neu = design.anwenden(self.skin_, self.faktor, self.schrift, glx, self.ueberbruecke_schatten, *self.spiel.zeichnung)
        if "openbox" in neu:
            self.befehle.los(["openbox", "--reconfigure"])
        if "xsettingsd" in neu:
            self.befehle.los(["pkill", "-HUP", "-U", str(os.getuid()), "-x", "xsettingsd"])
        for b in design.gsettings(self.skin_, self.schrift):
            self.befehle.los(b)
        thema = design.programmdesign(self.skin_)[1]
        if QIcon.themeName() != thema:
            QIcon.setThemeName(thema)
            self.bilder.toene.clear()
            self.neuer_bildstand()

    def ueberbruecke_schatten(self):
        """picom setzt für einen Moment aus, wenn es seine Einrichtung neu liest. So lange steht ein Standbild davor.

        Neu lesen will es von selbst, sobald sich die Datei ändert. Ein Signal dazu (SIGUSR1) beendet es, wenn es gerade dabei ist."""
        if self.x.hat_schatten() and not self.gesperrt:
            self.x.vorhang_zu(design.picom_fassung() >= 12)
            self.vorhangzeit = (time.monotonic(), 0)
            QTimer.singleShot(40, self.pruefe_vorhang)

    def pruefe_vorhang(self):
        """Weg damit, sobald picom eine Weile ohne Unterbrechung da ist, spätestens nach zwei Sekunden."""
        jetzt, (anfang, da) = time.monotonic(), self.vorhangzeit
        da = (da or jetzt) if self.x.hat_schatten() else 0
        self.vorhangzeit = (anfang, da)
        if self.gesperrt or jetzt - anfang > 2 or da and jetzt - da > .4:
            self.x.vorhang_auf()
        else:
            QTimer.singleShot(15, self.pruefe_vorhang)

    def altsymbole(self):
        try:
            return Altsymbole(32 * self.faktor, self)
        except Exception:       # ohne diese Symbole ist alles Übrige trotzdem brauchbar
            traceback.print_exc()
            return None

    def neuer_bildstand(self):
        self._w["bildstand"] += 1
        self.bildstandGeaendert.emit()

    @pyqtProperty("QVariant", notify=skinGeaendert)
    def skin(self):
        return self.skin_

    @pyqtProperty(bool, notify=tippsGeaendert)
    def erweitert(self):
        """Derselbe Schalter wie „Für Experten“ in den Einstellungen."""
        return self.regelung("rastona.erweitert")

    @erweitert.setter
    def erweitert(self, an):
        self.regelung.setze("rastona.erweitert", an)

    # ---- Eigene Skins
    def skins_neu(self, kennung=None):
        self.skins = skins.alle_skins()
        if kennung:
            self.e["skin"] = kennung
        self.skinsGeaendert.emit()
        self.zeige_skin()

    @pyqtSlot(str, result=bool)
    def skinMerken(self, name):
        """Das jetzige Aussehen als eigener Skin. Ein Name, den es schon gibt, bekommt eine Zahl."""
        grund = self.gezeigter()
        werte = {**grund.get("vorgabe", {}), **skins.aussehen(self.anpassungen(), grund["id"])}
        kurz, i = skins.kennung(name), 2
        while (skins.ordner() / f"{kurz}.json").exists():
            kurz, i = f"{skins.kennung(name)}-{i}", i + 1
        try:
            einstellungen.sichere(skins.ordner() / f"{kurz}.json", {"name": name, "basis": grund.get("basis", grund["id"]), "werte": werte})
        except OSError as f:
            self.selbstmeldung("Eigener Skin", f"Das hat nicht geklappt: {f.strerror}")
            return False
        self.skins_neu("eigen-" + kurz)
        return True

    @pyqtSlot(str)
    def skinWeg(self, kennung):
        """Legt die Datei eines eigenen Skins in den Papierkorb."""
        s = next((s for s in self.skins if s["id"] == kennung and s.get("datei")), None)
        if s:
            try:
                Gio.File.new_for_path(s["datei"]).trash(None)
            except GLib.Error as f:
                self.selbstmeldung("Eigener Skin", f"Das hat nicht geklappt: {f.message}")
                return
            self.skins_neu(s["basis"] if self.e["skin"] == kennung else None)

    @pyqtSlot()
    def skinHolen(self):
        def da(code, aus, _f):
            if code == 0 and aus.strip():
                self.skin_aus_datei(Path(aus.strip()))
        self.klappe_zu()
        neueste = max(Path(self.dokumente()).glob("rastona-skin-*.json"), key=lambda p: p.stat().st_mtime, default=f"{self.dokumente()}/")
        self.befehle.los(["zenity", "--file-selection", "--title=Skin aus einer Datei holen", f"--filename={neueste}", "--file-filter=Rastona-Skins | *.json"], da)

    def skin_aus_datei(self, pfad):
        with tempfile.TemporaryDirectory() as t:
            try:
                (Path(t) / "neu.json").write_bytes(pfad.read_bytes()[:200_000])
            except OSError:
                pass
            neu = skins.eigene_skins(skins.lade_skins(), t)
        if not neu:
            self.selbstmeldung("Eigener Skin", "Diese Datei enthält keinen Skin, den Rastona versteht.")
            return
        kurz, i = skins.kennung(neu[0]["name"]), 2
        while (skins.ordner() / f"{kurz}.json").exists():
            kurz, i = f"{skins.kennung(neu[0]['name'])}-{i}", i + 1
        # Zwei Skins mit gleichem Namen könnte niemand auseinanderhalten.
        da = {s["name"] for s in self.skins}
        name = next(n for n in (neu[0]["name"] + z for z in ["", *(f" {i}" for i in range(2, 10000))]) if n not in da)
        einstellungen.sichere(skins.ordner() / f"{kurz}.json", {"name": name, "basis": neu[0]["basis"], "werte": neu[0]["vorgabe"]})
        self.skins_neu("eigen-" + kurz)

    @pyqtSlot()
    def skinGeben(self):
        """Fragt nur nach dem Ordner; den Namen bildet der Skin, und eine vorhandene Datei bleibt immer stehen."""
        def da(code, aus, _f):
            if code == 0 and os.path.isdir(aus.strip()):
                self.selbstmeldung("Skin weitergeben", self.lege_skin_ab(Path(aus.strip())))
        self.klappe_zu()
        self.befehle.los(["zenity", "--file-selection", "--directory", "--title=Wohin mit dem Skin?", f"--filename={self.dokumente()}/"], da)

    @staticmethod
    def dokumente():
        return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or str(Path.home())

    def lege_skin_ab(self, ordner):
        grund = self.gezeigter()
        name = skins.kennung(grund["name"])
        ziel = next(z for z in (ordner / f"rastona-skin-{name}{n}.json" for n in ["", *(f"-{i}" for i in range(2, 10000))]) if not z.exists())
        try:
            einstellungen.sichere(ziel, {"name": grund["name"], "basis": grund.get("basis", grund["id"]),
                                         "werte": {**grund.get("vorgabe", {}), **skins.aussehen(self.anpassungen(), grund["id"])}})
        except OSError as f:
            return f"Das hat nicht geklappt: {f.strerror}"
        return f"Gespeichert: {ziel}"

    # ---- Eigene Regeln
    @pyqtSlot()
    def eigenerOrdner(self):
        o = einstellungen.ordner() / "eigenes"
        o.mkdir(parents=True, exist_ok=True)
        for p in (skins.DATEN / "eigenes").iterdir():
            if not (o / p.name).exists():
                (o / p.name).write_bytes(p.read_bytes())
        self.achte_auf_eigenes()
        self.klappe_zu()
        Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(str(o)), None)

    def achte_auf_eigenes(self):
        """Eine gespeicherte Datei im Ordner für eigene Regeln gilt sofort."""
        o = einstellungen.ordner() / "eigenes"
        if o.is_dir():
            self.eigenwache.addPaths([str(p) for p in (o, *o.iterdir()) if str(p) not in self.eigenwache.files() + self.eigenwache.directories()])

    def lies_server(self):
        """Jeder Server steht als Programm bereit. Ändert sich etwas, meldet das die Programmwache."""
        try:
            server.schreibe_starter()
        except OSError as f:
            print("rastona: Server:", f)
        setupwerk.schreibe_starter()
        o = server.ordner()
        soll = {str(p) for p in (einstellungen.ordner(), server.ssh_ordner(), o and (o if o.is_dir() else o.parent)) if p and p.is_dir()}      # der Ordner darüber: falls dieser erst entsteht
        ist = set(self.serverwache.directories())
        if ist - soll:
            self.serverwache.removePaths(list(ist - soll))
        if soll - ist:
            self.serverwache.addPaths(list(soll - ist))

    def lies_webseiten(self):
        try:
            webseiten.schreibe_starter()
        except OSError as f:
            print("rastona: Webseiten:", f)

    def hefte_webseite(self, id, an):
        """Der Assistent für Webseiten läuft als eigener Vorgang; Leiste und Kacheln ändert nur die Oberfläche."""
        k = webseiten.VORNE + id
        if an:
            self.webwunsch[k] = time.monotonic()
            self.programmuhr.start()
            return
        self.webwunsch.pop(k, None)
        for wo in ("leiste", "kacheln"):
            self._hefte(wo, k, False)
        self.lies_fenster()
        self.kachelnGeaendert.emit()

    @pyqtSlot(str)
    def aendereWebseite(self, k):
        self.klappe_zu()
        self.starte_rastona("webseite", "--aendern", k.removeprefix(webseiten.VORNE))

    def eigenes_neu(self, *_):
        self.achte_auf_eigenes()
        self.auftragen.start()

    @pyqtProperty("QVariant", notify=skinsGeaendert)
    def alleSkins(self):
        return [{**s, "standard": skins.standard(s)} for s in self.skins]

    @pyqtProperty(str, constant=True)
    def optionen(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.optionen_)

    @pyqtProperty(str, constant=True)
    def schriftart(self):
        return self.schrift

    @pyqtSlot(str)
    def skinSetzen(self, kennung):
        if any(s["id"] == kennung for s in self.skins):
            self.e["skin"] = kennung
            self.spiel.skin_von_hand()
            self.zeige_skin()

    @pyqtSlot(str, "QVariant")
    def anpassen(self, option, wert):
        self.anpassenAlle({option: wert})

    @pyqtSlot("QVariantMap")
    def anpassenAlle(self, werte):
        """Mehrere Optionen auf einmal, damit die Oberfläche nur einmal neu zeichnet."""
        grund = self.gezeigter()
        vorgabe = skins.standard(grund)
        self.ab_jetzt_selbst(werte)
        for option, wert in werte.items():
            try:
                wert = skins.pruefe(option, wert, self.skins)
            except ValueError as f:
                print("rastona:", f)
                continue
            jetzt = {**vorgabe, **skins.eigene(self.anpassungen(), grund["id"])}
            for o, w in {option: wert, **skins.gekoppelt(option, wert, jetzt)}.items():
                eigen = skins.merkort(self.e["anpassungen"], grund["id"], o)
                if vorgabe.get(o) == w:
                    eigen.pop(o, None)
                else:
                    eigen[o] = w
        self.zeige_skin()

    def ab_jetzt_selbst(self, optionen):
        if skins.selbst_gewaehlt(self.e, optionen, {self.spiel.ueberzogen: self.spielfarben} if self.spiel.ueberzogen else None):
            self.regelung.uebernimm()

    @pyqtSlot(str)
    def zuruecksetzen(self, option):
        self.ab_jetzt_selbst([option] if option else list(skins.OPTIONEN))
        for o in [option] if option else list(skins.OPTIONEN):
            skins.merkort(self.e["anpassungen"], self.gezeigter()["id"], o).pop(o, None)
        self.zeige_skin()

    @pyqtSlot()
    def waehleBild(self):
        """Eigenes Hintergrundbild über den Dateidialog des Systems."""
        def da(code, aus, _f):
            pfad = aus.strip()
            if code == 0 and pfad:
                if QImage(pfad).isNull():
                    self.selbstmeldung("Hintergrundbild", "Diese Datei ist kein Bild, das Rastona anzeigen kann.")
                    return
                self.e["eigenesBild"] = pfad
                self.anpassen("hintergrund", "bleibt")
                if ist_bewegt(pfad):        # Wer ein GIF nimmt, will es auch laufen sehen.
                    self.regelung.setze("grund.bewegt", "bild")
        self.befehle.los(["zenity", "--file-selection", "--title=Hintergrundbild wählen",
                          "--file-filter=Bilder | *.png *.jpg *.jpeg *.webp *.svg *.bmp *.gif"], da)

    # ------------------------------------------------------------ Lerntipps
    def _tipps(self, name, wert):
        self.e[name] = wert
        self.speichern.start()
        self.tippsGeaendert.emit()

    @pyqtProperty(bool, notify=tippsGeaendert)
    def tippsAn(self):
        return self.e["tippsAn"]

    @tippsAn.setter
    def tippsAn(self, an):
        self._tipps("tippsAn", an)

    @pyqtProperty("QStringList", notify=tippsGeaendert)
    def gelernt(self):
        return self.e["gelernt"]

    @gelernt.setter
    def gelernt(self, liste):
        self._tipps("gelernt", list(liste))

    # ------------------------------------------------------------ Bilder für QML
    @pyqtProperty(int, notify=bildstandGeaendert)
    def bildstand(self):
        return self._w["bildstand"]

    @pyqtSlot(str, result=str)
    def bild(self, name):
        return f"image://rastona/symbol/{self.bilder.nummer(name or 'application-x-executable')}/{self._w['bildstand']}" if name else ""

    @pyqtSlot(str, result=str)
    def ganz(self, name):
        return f"image://rastona/ganz/{self.bilder.nummer(name)}/{self.bilder.stand}" if name else ""

    @pyqtSlot(str, result=QColor)
    def ton(self, name):
        h, s, v = self.bilder.ton(name)
        return QColor.fromHsvF(h, s, v)

    # ------------------------------------------------------------ Lage von Leiste und freier Fläche
    def rechteck(self, r):
        f = self.faktor
        return {"x": r[0] // f, "y": r[1] // f, "width": r[2] // f, "height": r[3] // f}

    def leistenluft(self):
        """So viele Bildpunkte ragt das Fenster einer Leiste zum Schreibtisch hin über sie hinaus."""
        if not self.durchsichtig:
            return 0
        leiste, w = self.skin_["leiste"], self.skin_["werte"]
        bild = self.skin_["symbole"]["groesse"] + (10 if self.skin_["symbole"]["form"] == "kachel" else 0)
        # Bilder, die unter der Maus wachsen oder hüpfen, ragen über die Leiste hinaus. Sie sitzen in ihrer Mitte.
        hoch = bild * (w["lupenstaerke"] / 100 - 1) if w["mauseffekt"] in ("lupe", "wachsen") else 0
        hoch += leiste["hoehe"] * (.34 if w["starthuepfen"] or w["ruf"] == "huepfen" else .2 if w["mauseffekt"] == "huepfen" else 0)
        return max(leisten.SCHATTEN if leiste["schatten"] > 0 else 0, round(hoch - (leiste["hoehe"] - bild) / 2))

    def plane_leisten(self):
        """Rechnet Platz und Größe aller Leisten neu aus. Gemerkt, weil QML sehr oft danach fragt."""
        haupt = self.app.primaryScreen()
        n = haupt.devicePixelRatio()
        # Qt gibt die Ecke eines Bildschirms in echten, seine Größe in vergrößerten Punkten an.
        orte = [s.geometry() for s in self.app.screens()]
        nr = self.app.screens().index(haupt)
        links, oben = min(o.x() for o in orte), min(o.y() for o in orte)
        plan, frei = leisten.plane([{"x": o.x(), "y": o.y(), "width": o.width(), "height": o.height()} for o in orte], nr,
                                   self.skin_["leiste"], self.skin_["werte"], self.leistenlaengen, self.leistenluft())
        namen = [s.name() for s in self.app.screens()]
        tisch = [{"name": name, "x": (o.x() - links) / n, "y": (o.y() - oben) / n, "width": o.width(), "height": o.height(), "echtx": o.x(), "echty": o.y(), "frei": f}
                 for o, f, name in zip(orte, frei, namen)]
        vorn = tisch[nr]
        dazu = {"tisch": tisch, "tischx": vorn["x"] + frei[nr]["x"] - orte[nr].x(), "tischy": vorn["y"] + frei[nr]["y"] - orte[nr].y(),
                "stand": self.bilder.stand, "bild": self.leistenstand}
        self.leisten_ = [{**l, **dazu} for l in plan]
        # Was keine eigene Leiste hat (Schreibtisch, Einblendungen), richtet sich nach dem Hauptbildschirm.
        self.lage_ = next((l for l in self.leisten_ if l["schirmnr"] == nr), {**self.leisten_[0], "schirm": vorn | {"x": orte[nr].x(), "y": orte[nr].y()}, "frei": frei[nr]})

    @pyqtProperty("QVariant", notify=lageGeaendert)
    def lage(self):
        """Die Leiste des Hauptbildschirms: sein Rechteck, das Fenster der Leiste und ihr sichtbarer Kasten darin. „tisch“: alle Bildschirme, gemessen im Fenster des Schreibtischs."""
        if self.lage_ is None:
            self.plane_leisten()
        return self.lage_

    @pyqtProperty("QVariant", notify=lageGeaendert)
    def leisten(self):
        """Alle Leisten in derselben Form wie „lage“. „teil“ ist haupt oder zweit."""
        if self.leisten_ is None:
            self.plane_leisten()
        return self.leisten_

    @pyqtProperty(int, notify=lageGeaendert)
    def leistenzahl(self):
        return len(self.leisten)

    @pyqtSlot(int, int, result="QVariant")
    def leisteBei(self, x, y):
        """Die Leiste, zu der ein Punkt auf dem Bildschirm gehört."""
        for l in self.leisten:
            f, k = l["fenster"], l["klick"]
            if f["x"] + k["x"] <= x < f["x"] + k["x"] + k["width"] and f["y"] + k["y"] <= y < f["y"] + k["y"] + k["height"]:
                return l
        return self.lage

    def richte_ein(self):
        """Setzt die Maße der Leisten und meldet dem Fensterverwalter, wie viel Platz sie brauchen."""
        if self.faerbe(self.gezeigter()):      # neues Bild, neue Farben
            self.rechne_skin()
            self.auftragen.start()
            if not self.spiel.ueberzogen:
                self.speichern.start()
        self.durchsichtig = self.x.hat_schatten()
        self.lade_hintergrund()
        self.bilder.stand += 1
        self.richte_leisten()
        if self.infobereich.alt:
            self.infobereich.alt.faerbe(QColor(self.skin_["leiste"]["text"]).name())
        self.skinGeaendert.emit()
        grund = self.fensterobjekte.get("grund")
        if grund:
            grund.setGeometry(self.app.primaryScreen().virtualGeometry())
            QTimer.singleShot(150, lambda: self.x.ueber_alles(int(grund.winId())))      # erst nach Qt, damit es dabei bleibt

    def richte_leisten(self):
        self.leistenstand += 1
        self.plane_leisten()
        self.bilder.leisten_masse = {l["nr"]: {"breite": l["fenster"]["width"], "hoehe": l["fenster"]["height"], "kasten": tuple(l["kasten"].values()),
                                               "ort": (l["fenster"]["x"] - l["schirm"]["x"], l["fenster"]["y"] - l["schirm"]["y"]),
                                               "schirm": (l["schirm"]["width"], l["schirm"]["height"]), "durchsichtig": self.durchsichtig,
                                               "form": {k: l[k] for k in ("seite", "schwebend", "teilweise")} | {"liegt": l["rand"]}} for l in self.leisten_}
        # Hat eine Leiste jetzt eine andere Größe oder Seite, rücken alle angeordneten Fenster gemeinsam nach.
        neu = self.bereit and self.raender != self.rechne_raender()
        angelegt = self.x.angelegte() if neu else []
        lose = self.x.lose(angelegt) if neu else []
        for nr, fenster in self.leistenfenster.items():
            if nr >= len(self.leisten_):        # Qt schließt das Fenster erst später; sein Rand darf nicht so lange weiter gelten
                self.x.ohne_rand(int(fenster.winId()))
        self.lageGeaendert.emit()       # danach kennt QML die neuen Leisten und hat überzählige geschlossen
        self.stelle_leiste()
        self.x.ordne_neu(angelegt)
        self.x.hole_hervor(lose)

    def rechne_raender(self):
        """Je Leiste, wie viel Rand Fenster frei lassen."""
        w = self.skin_["werte"]
        ohne = lambda l: w["fensterplatz"] != "platz" or w["verstecken"] and l["teil"] == "haupt"
        return {l["nr"]: [0] * 12 if ohne(l) else leisten.strut(l, self.faktor, self.x.flaechenmass()) for l in self.leisten}

    def stelle_leiste(self):
        """Platz, freigehaltener Rand und Klickfläche jeder Leiste."""
        n, w = self.faktor, self.skin_["werte"]
        raender = self.raender = self.rechne_raender()
        schirme = [{"x": s["echtx"], "y": s["echty"], "width": s["width"], "height": s["height"]} for s in self.lage["tisch"]]
        innen = {l["nr"]: leisten.ragt_hinein(raender[l["nr"]], n, l["schirm"], schirme) for l in self.leisten}
        self.x.innenraender = any(innen.values())
        self.x.leisten.clear()
        for l in self.leisten:
            leiste = self.leistenfenster.get(l["nr"])
            if not leiste:
                continue
            f, k = l["fenster"], l["klick"]
            leiste.setGeometry(QRect(f["x"], f["y"], f["width"], f["height"]))
            e = [k["x"], k["y"], k["width"], k["height"]]
            if l["nr"] in self.leisten_zu:      # versteckt: nur die äußersten Bildpunkte wecken sie
                e = {"unten": [k["x"], f["height"] - 2, k["width"], 2], "oben": [k["x"], 0, k["width"], 2],
                     "links": [0, k["y"], 2, k["height"]], "rechts": [f["width"] - 2, k["y"], 2, k["height"]]}[l["seite"]]
            self.x.als_leiste(int(leiste.winId()), raender[l["nr"]], innen[l["nr"]], [v * n for v in e], w["fensterplatz"] == "darunter")
        self.stelle_widgets()
        self.nachruecken.start()

    def stelle_widgets(self):
        """Der Rand, den Fenster für angedockte Widgets frei lassen. Angeordnete Fenster rücken nach wie bei einer Leiste."""
        if not self.widgets:
            return
        schirme = [{"x": s["echtx"], "y": s["echty"], "width": s["width"], "height": s["height"]} for s in self.lage["tisch"]]
        raender = {}
        for f in self.widgets.fenster.values():
            nr = int(f["fenster"].winId())
            rand = leisten.strut(f, self.faktor, self.x.flaechenmass()) if f["seite"] else [0] * 12
            raender[nr] = rand, bool(f["seite"]) and leisten.ragt_hinein(rand, self.faktor, f["schirm"], schirme)
        neu = {n: r for n, (r, _) in raender.items() if any(r)} != self.widgetraender
        angelegt = self.x.angelegte() if neu and self.bereit else []
        lose = self.x.lose(angelegt) if neu and self.bereit else []
        for nr, (rand, innen) in raender.items():
            self.x.als_widget(nr, rand, innen)
        self.x.leisten -= set(self.widgetraender) - set(raender)
        self.widgetraender = {n: r for n, (r, _) in raender.items() if any(r)}
        self.x.innenraender = self.x.innenraender or any(i for _, i in raender.values())
        if neu:
            self.x.ordne_neu(angelegt)
            self.x.hole_hervor(lose)

    widgets = None
    widgetraender = {}      # Fenster eines angedockten Widgets -> sein Rand

    def ruecke_nach(self):
        """Openbox schiebt eine Leiste, die zugleich Ort und Größe wechselt, unter den Rand der anderen. Ein Verschieben allein lässt es zu."""
        for l in self.leisten:
            leiste = self.leistenfenster.get(l["nr"])
            if leiste and (leiste.x(), leiste.y()) != (l["fenster"]["x"], l["fenster"]["y"]):
                leiste.setPosition(l["fenster"]["x"], l["fenster"]["y"])

    @pyqtSlot(int, QObject)
    def leisteDa(self, nr, fenster):
        """QML hat das Fenster einer Leiste angelegt."""
        self.leistenfenster[nr] = fenster
        if self.bereit:
            self.stelle_leiste()
            fenster.show()

    @pyqtSlot(int)
    def leisteWeg(self, nr):
        self.leistenfenster.pop(nr, None)
        self.leisten_zu.discard(nr)
        self.leistenlaengen.pop(nr, None)

    @pyqtSlot(int, int)
    def leisteLang(self, nr, laenge):
        """So lang wäre die Leiste gern, damit alles darin Platz hat."""
        if self.leistenlaengen.get(nr) != laenge:
            self.leistenlaengen[nr] = laenge
            if self.skin_["werte"]["leistenlaenge"] == "inhalt" and self.bereit:
                self.richte_leisten()

    @pyqtSlot(int, bool)
    def leisteZu(self, nr, zu):
        (self.leisten_zu.add if zu else self.leisten_zu.discard)(nr)
        self.stelle_leiste()

    @pyqtSlot(int, int, int, bool)
    def leisteZiehen(self, nr, x, y, fertig):
        """Zeigt beim Ziehen, an welche Kante die Leiste käme, und stellt sie beim Loslassen dorthin."""
        l = next((l for l in self.leisten if l["nr"] == nr), self.lage)
        s, d, w = l["schirm"], self.skin_["leiste"]["hoehe"], self.skin_["werte"]
        zweit = l["teil"] == "zweit"
        seite, ort = leisten.ablegen(s, x, y)
        if fertig:
            self.kanteGezeigt.emit(None)
            self.anpassenAlle({"zweitleiste": seite} if zweit else {"seite": seite} | ({"leistenort": ort, "leistenversatz": 0} if w["leistenlaenge"] != "voll" else {}))
            return
        d = w["zweithoehe"] if zweit else d
        self.kanteGezeigt.emit({"x": s["x"] + (s["width"] - d if seite == "rechts" else 0), "y": s["y"] + (s["height"] - d if seite == "unten" else 0),
                                "width": d if seite in leisten.STEHT else s["width"], "height": s["height"] if seite in leisten.STEHT else d})

    @pyqtSlot("QVariant")
    def zeigeKante(self, r):
        """Ein Rahmen über allem, der zeigt, wohin etwas käme; null nimmt ihn weg."""
        self.kanteGezeigt.emit(r)

    @pyqtSlot()
    def zeigeKeineKante(self):
        self.kanteGezeigt.emit(None)

    lage_ = leisten_ = None
    raender = None      # je Leiste, was Fenster zuletzt frei lassen sollten
    leistenstand = 0
    bereit = False      # erst wenn der Schreibtisch steht, zeigen sich die Leisten
    durchsichtig = False
    gesperrt = False
    sperruhr = None

    # ------------------------------------------------------------ Leiste: angeheftete und offene Programme
    @pyqtProperty(QObject, constant=True)
    def leiste(self):
        return self.leiste_

    @pyqtProperty(str, notify=fensterGeaendert)
    def vorn(self):
        """Name des Programms, das gerade vorn ist."""
        return next((z["name"] for z in map(self.leiste_.get, range(self.leiste_.rowCount())) if z["aktiv"]), "Schreibtisch")

    def lies_fenster(self):
        if self.x.aktiv == self.geblaettert[0]:
            self.geblaettert = (0, 0.)
        w = self.skin_["werte"]
        offen = {}
        for f in self.x.programme():
            if w["alleflaechen"] or self.x.hier(f):
                offen.setdefault(self.programme.zu_fenster(f), []).append(f)
        einzeln = w["gruppieren"] == "nie" or w["gruppieren"] == "voll" and not self.leiste_eng
        for k, (zahl, wann) in list(self.startet.items()):
            if len(offen.get(k, [])) > zahl or time.monotonic() - wann > 9.5:
                del self.startet[k]
        zeilen, angeheftet, getrennt = [], False, False
        for k in list(dict.fromkeys(self.e["leiste"] + list(offen))):
            fs = offen.get(k, [])
            fest = k in self.e["leiste"]
            if not fs and not w["angeheftet"] and k not in self.startet:
                continue
            if k in self.programme.alle:
                z = self.programme.zeile(k)
            elif fs:
                f = fs[0]
                name = f"fenster-{f['nr']}-{f['bildstand']}"
                if name not in self.bilder.eigene:
                    b = self.x.symbolbild(f["nr"])
                    if b:
                        self.bilder.merke_argb(name, *b)
                z = {"id": k, "name": f["klasse"] or f["titel"], "bild": "eigen:" + name if name in self.bilder.eigene else (f["klasse"] or "?")}
            else:
                continue
            # „neben“: das erste Programm, das nur offen und nicht angeheftet ist
            neben = angeheftet and not fest and not getrennt
            angeheftet, getrennt = angeheftet or fest, getrennt or neben
            for i, teil in enumerate([[f] for f in fs] if einzeln and len(fs) > 1 else [fs]):
                aktiv = next((f for f in teil if f["nr"] == self.x.aktiv), None)
                zeilen.append({"id": f"{k}|{teil[0]['nr']}" if i else k, "prog": k, "name": z["name"], "bild": z["bild"], "offen": bool(teil), "aktiv": aktiv is not None,
                               "titel": (aktiv or teil[0])["titel"] if teil else "", "fenster": [f["nr"] for f in teil],
                               "titelliste": [f["titel"] for f in teil], "fest": fest, "ruft": any(f["ruft"] for f in teil),
                               "startet": i == 0 and k in self.startet, "neben": neben and i == 0})
        self.leiste_.setze(zeilen)
        self.fensterGeaendert.emit()

    # ---- Leiste weicht Fenstern aus
    def verdeckt(self, r):
        """Liegt ein Fenster auf diesem Rechteck (echte Bildpunkte)? Je nach Option zählen nur ganz große Fenster."""
        nur_grosse = self.skin_["werte"]["versteckwann"] == "gross"
        x, y, b, h = r
        for n in self.x.sichtbare(alle=True):
            f = self.x.liste[n]
            fx, fy, fb, fh = self.x.eigener_rahmen(n)
            if (not nur_grosse or f["gross"] or f["voll"]) and fx < x + b and fx + fb > x and fy < y + h and fy + fh > y:
                return True
        return False

    def sieh_nach_fenstern(self):
        w = self.skin_["werte"]
        neu = []
        if w["verstecken"] and w["versteckwann"] != "immer":
            n = self.faktor
            for l in self.leisten:      # Die Ecke des Bildschirms steht schon in echten Bildpunkten da.
                s, f, k = l["schirm"], l["fenster"], l["kasten"]
                if l["teil"] == "haupt" and self.verdeckt((s["x"] + (f["x"] - s["x"] + k["x"]) * n, s["y"] + (f["y"] - s["y"] + k["y"]) * n, k["width"] * n, k["height"] * n)):
                    neu.append(l["nr"])
        if neu != self._w["bedeckt"]:
            self._w["bedeckt"] = neu
            self.bedecktGeaendert.emit()

    bedeckteLeisten = eigenschaft("QVariant", "bedeckt", bedecktGeaendert)

    @pyqtSlot(bool)
    def leisteEng(self, eng):
        """Die Leiste meldet, ob ein Knopf je Fenster noch hineinpasst."""
        if eng != self.leiste_eng:
            self.leiste_eng = eng
            QTimer.singleShot(0, self.lies_fenster)

    @pyqtProperty(int, notify=fensterGeaendert)
    def flaeche(self):
        return self.x.flaeche

    @pyqtProperty(int, notify=fensterGeaendert)
    def fensterzahl(self):
        return sum(1 for f in self.x.programme() if self.x.hier(f))

    @pyqtSlot(int, result=str)
    def leistenname(self, i):
        """Was Win+Ziffer öffnet, für die Tastaturkarte."""
        z = self.leiste_.get(i)
        return z["name"] if z else ""

    @pyqtSlot(int)
    def druecke(self, i):
        """Klick auf ein Programm der Leiste oder Win+Ziffer."""
        z = self.leiste_.get(i)
        if not z:
            return
        self.klappe_zu()
        fs, w = z["fenster"], self.skin_["werte"]
        if not fs:
            self.starte(z["prog"])
        elif len(fs) == 1:
            if not z["aktiv"]:
                self.x.aktiviere(fs[0])
            elif w["klickaktiv"] != "nichts":
                self.x.minimiere(fs[0])
        elif w["klickmehrere"] == "alle" and not z["aktiv"]:
            for n in self.nach_gebrauch(fs)[::-1]:      # das zuletzt benutzte kommt zum Schluss und liegt damit vorn
                self.x.aktiviere(n)
        else:       # mehrere Fenster: das zuletzt benutzte, danach der Reihe nach
            self.x.aktiviere(fs[(fs.index(self.x.aktiv) + 1) % len(fs)] if z["aktiv"] else self.nach_gebrauch(fs)[0])

    def nach_gebrauch(self, fs):
        return sorted(fs, key=lambda n: self.x.liste.get(n, {}).get("zuletzt", 0), reverse=True)

    @pyqtSlot(int, int)
    def radProgramm(self, i, um):
        """Mausrad auf einem Programm der Leiste: um ist negativ, wenn das Rad nach vorn geht."""
        z = self.leiste_.get(i)
        if not z or not z["fenster"]:
            return
        fs = z["fenster"]
        if self.skin_["werte"]["radprogramm"] == "klein":
            if um > 0:
                for n in fs:
                    self.x.minimiere(n)
            else:
                self.x.aktiviere(self.nach_gebrauch(fs)[0])
        else:
            self.blaettere(fs, um)

    geblaettert = (0, 0.)       # Fenster, zu dem das Mausrad zuletzt gewechselt hat, und wann

    def blaettere(self, fs, um):
        """Wechselt um so viele Fenster weiter, wie das Rad Rasten gedreht wurde.

        Der Fensterverwalter meldet den Wechsel erst etwas später. Bis dahin zählt die nächste Raste vom gewünschten
        Fenster aus weiter; vom gemeldeten aus träfe sie dasselbe noch einmal.
        """
        ziel, wann = self.geblaettert
        von = ziel if ziel in fs and time.monotonic() - wann < 2 else self.x.aktiv
        ziel = fs[(fs.index(von) + um) % len(fs)] if von in fs else self.nach_gebrauch(fs)[0]
        self.geblaettert = (ziel, time.monotonic())
        self.x.aktiviere(ziel)

    @pyqtSlot("QVariantList")
    def fensterKlein(self, nummern):
        for n in nummern:
            self.x.minimiere(int(n))

    @pyqtSlot(str, int)
    def rad(self, was, um):
        """Mausrad auf der Leiste. um: Rasten, positiv heißt nach hinten gedreht."""
        if was == "ton":
            self.system_.ton_um(-4 * um)
        elif was == "hell":
            self.system_.hell_um(-5 * um)
        elif was == "flaeche":
            self.tue("flaeche-vor" if um > 0 else "flaeche-zurueck")
        elif was == "fenster":
            alle = [n for z in self.leiste_.zeilen for n in z["fenster"]]
            if alle:
                self.blaettere(alle, um)

    @pyqtSlot(int)
    def geheFlaeche(self, i):
        self.x.gehe(i)

    @pyqtProperty(int, notify=fensterGeaendert)
    def flaechenzahl(self):
        return self.x.flaechen

    @pyqtProperty(str, notify=fensterGeaendert)
    def vorntitel(self):
        """Titel des Fensters, in dem man gerade arbeitet; leer, wenn keins vorn ist."""
        f = self.x.liste.get(self.x.aktiv)
        if f and f["klasse"] == "rastona" and self._w["modus"]:       # Startmenü und Klappen zählen nicht
            return self.vorn_
        self.vorn_ = f["titel"] if f and self.x.normal(f) and not f["minimiert"] else ""
        return self.vorn_

    vorn_ = ""

    @pyqtSlot(str)
    def starte(self, k):
        self.klappe_zu()
        if k.startswith("einstellung:"):
            self.oeffne_einstellungen(*k.split(":", 2)[1:])
            return
        if k.startswith("tue:"):        # aus der Suche; nie ein Befehl, denn „k“ kann auch aus einer Datei stammen
            if k[4:] in tasten.NAMEN or k.startswith(("tue:fresser-", "tue:kurs-")) and self.kennt(k[4:]):
                self.tue(k[4:])
            return
        if k.startswith(setups.VORNE):
            self.setups.stelleHer(k)
            return
        if k.startswith("webseite:"):
            self.starte_rastona("webseite", k[9:])
            return
        if k.startswith("datei:"):
            if not programme.oeffne(k[6:]):
                self.selbstmeldung("Das lässt sich nicht öffnen", os.path.basename(k[6:]))
            return
        self.startet[k] = (sum(self.programme.zu_fenster(f) == k for f in self.x.programme()), time.monotonic())
        self.lies_fenster()
        QTimer.singleShot(10_000, self.lies_fenster)      # Manche Programme öffnen nie ein Fenster.
        if not self.programme.starte(k):
            self.startet.pop(k, None)
            self.lies_fenster()
            self.selbstmeldung("Programm startet nicht", k)

    @pyqtSlot(int)
    def fensterVor(self, nr):
        self.x.aktiviere(nr)

    @pyqtSlot("QVariantList")
    def fensterZu(self, nummern):
        for n in nummern:
            self.x.schliesse(int(n))

    @pyqtSlot(str, bool)
    def hefteAn(self, k, an):
        self._hefte("leiste", k, an)
        self.lies_fenster()

    def melde_mitgebrachtes(self):
        neu, vorher = self.mitgebracht

        def zurueck():
            mitnehmen.zurueck(self.e, vorher)
            self.speichern.start()
            self.lies_fenster()
            self.kachelnGeaendert.emit()
        namen = [self.programme.zeile(k)["name"] for k in neu if k in self.programme.alle]
        if namen:
            self.selbstmeldung("Programme angeheftet", "Neu in der Leiste, wie du es gewohnt bist: " + ", ".join(namen), "Rückgängig", zurueck, ueberall=False)

    @pyqtSlot(str, bool)
    def kachel(self, k, an):
        self._hefte("kacheln", k, an)
        self.kachelnGeaendert.emit()

    @pyqtSlot(str, int)
    def verschiebe(self, k, um):
        """Rückt ein angeheftetes Programm in der Leiste weiter; so ändert sich auch seine Win-Ziffer."""
        l = self.e["leiste"]
        if k in l:
            i = l.index(k)
            j = max(0, min(len(l) - 1, i + um))
            l.insert(j, l.pop(i))
            self.speichern.start()
            self.lies_fenster()

    @pyqtSlot(str, int)
    def setzeAn(self, k, platz):
        """Mit der Maus gezogen. Rückt ein nur geöffnetes Programm zwischen die angehefteten, bleibt es dort."""
        l, dort = self.e["leiste"], self.leiste_.get(platz)
        if not dort or dort["prog"] == k or dort["prog"] not in l or k not in self.programme.alle and k not in l:
            return
        ziel = l.index(dort["prog"])
        neu = [x for x in l if x != k]
        neu.insert(ziel, k)
        if neu != l:
            self.e["leiste"] = neu
            self.speichern.start()
            self.lies_fenster()

    def _hefte(self, wo, k, an):
        if an and k not in self.e[wo] and k in self.programme.alle:
            self.e[wo].append(k)
        elif not an and k in self.e[wo]:
            self.e[wo].remove(k)
        self.speichern.start()

    # ------------------------------------------------------------ Programme und Suche
    def lies_programme(self):
        self.programme.lies()
        self.auskunft.auffrischen("spiel.")
        for k in list(self.webwunsch):
            if k in self.programme.alle:
                self._hefte("leiste", k, True)
                del self.webwunsch[k]
            elif time.monotonic() - self.webwunsch[k] > 10:
                del self.webwunsch[k]
        if self.webwunsch:
            self.programmuhr.start()
        self.lies_fenster()
        self.programmeGeaendert.emit()
        self.kachelnGeaendert.emit()

    @pyqtProperty("QVariant", notify=programmeGeaendert)
    def alleProgramme(self):
        return self.programme.liste()

    @pyqtProperty("QVariant", notify=kachelnGeaendert)
    def kacheln(self):
        return [self.programme.zeile(k) for k in self.e["kacheln"] if k in self.programme.alle]

    @pyqtSlot(str, result=bool)
    def istKachel(self, k):
        return k in self.e["kacheln"]

    @pyqtSlot(str, result=bool)
    def istFest(self, k):
        return k in self.e["leiste"]

    @pyqtSlot(str, result="QVariant")
    def suche(self, text):
        return self.finde(text) + self.finde_bilder(text)

    @staticmethod
    def finde_bilder(text):
        """Fotos, Bildschirmfotos und Scans, auf denen die Wörter stehen; die neuesten fünf."""
        if len(text.strip()) < 3:
            return []
        return [{"id": "datei:" + p, "name": os.path.basename(p), "text": "„" + fund + "“", "bild": "x-office-document" if p.lower().endswith(".pdf") else "image-x-generic"}
                for p, fund in bildtext.finde(text.split(), grenze=5)]

    @pyqtSlot(str)
    def zeigeImOrdner(self, k):
        """Zu einem Fund der Suche („datei:…“) den Ordner öffnen, in dem er liegt."""
        self.klappe_zu()
        self.starte_rastona("dateien", "--zeige", k.removeprefix("datei:"))

    def finde(self, text, nachsicht=True):
        """Aktionen, Programme und Einstellungen. Findet sich nichts, gilt das ähnlichste bekannte Wort."""
        wege = [{"id": f"einstellung:{t['seite']}:{t['option']}", "name": t["name"], "text": "Einstellungen, " + t["text"] if t["option"] else "Einstellungen", "bild": "rastona-einstellungen"}
                for t in self.regelung.suche(text)[:6]]
        gefunden = suchen.beste(text, suchen.aktionen(text) + self.programme.suche(text, self.e["leiste"])[:30] + wege)
        if webseiten.ist_adresse(text):
            gefunden = gefunden + [{"id": "webseite:" + text.strip(), "name": "Als eigenes Programm anlegen", "text": "Webseite " + text.strip(), "bild": "rastona-webseiten"}]
        if gefunden or not nachsicht or len(text) > 60:
            return gefunden
        if self.schatz is None:
            self.schatz = suchen.wortschatz(*(z["name"] for z in self.programme.liste()), *self.regelung.worte())
        neu = suchen.berichtigt(text, self.schatz)
        return self.finde(neu, False) if neu else []

    schatz = None

    @pyqtProperty(str, constant=True)
    def nutzer(self):
        p = pwd.getpwuid(os.getuid())
        name = p.pw_gecos.split(",")[0].strip() or p.pw_name
        return name[:1].upper() + name[1:]      # Anmeldenamen sind kleingeschrieben; „Dateien“ grüßt ebenso groß

    @pyqtProperty(str, constant=True)
    def nutzerbild(self):
        for p in (Path.home() / ".face", Path(f"/var/lib/AccountsService/icons/{pwd.getpwuid(os.getuid()).pw_name}")):
            if p.is_file() and os.access(p, os.R_OK):
                return str(p)
        return ""

    # ------------------------------------------------------------ Schreibtisch
    def lies_schreibtisch(self):
        ordner = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
        self.schreibtischordner = ordner
        self.schreibtischuhr = QTimer(self, singleShot=True, interval=300)
        self.schreibtischuhr.timeout.connect(self.lies_dateien)
        if not ordner or not os.path.isdir(ordner) or Path(ordner) == Path.home():
            return
        # Hat die Person einen Starter erlaubt, bekommt er seinen Namen und sein Bild.
        try:
            self.schreibtischwache = Gio.File.new_for_path(ordner).monitor_directory(Gio.FileMonitorFlags.NONE, None)
            self.schreibtischwache.connect("changed", lambda *_: self.schreibtischuhr.start())
            einstellungen.ordner().mkdir(parents=True, exist_ok=True)
            self.starterwache = Gio.File.new_for_path(str(einstellungen.ordner())).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            self.starterwache.connect("changed", lambda _m, f, g, *_: any(x and x.get_basename() == "starter.json" for x in (f, g)) and self.schreibtischuhr.start())
        except (GLib.Error, OSError) as f:      # dann steht dort eben nur der Stand von jetzt
            print("rastona: Schreibtisch:", f, file=sys.stderr)
        self.lies_dateien()

    def lies_dateien(self):
        """Was auf dem Schreibtisch liegt, kann beliebig kaputt sein. Eine Datei darf nie die anderen oder den Start der Oberfläche mitnehmen."""
        aus, namen = [], []
        try:
            namen = os.listdir(self.schreibtischordner)
        except OSError as f:
            print("rastona: Schreibtisch:", f, file=sys.stderr)
        for n in sorted(namen, key=lambda n: (not os.path.isdir(os.path.join(self.schreibtischordner, n)), n.casefold())):
            if n.startswith(".") or n.endswith("~"):
                continue
            pfad = os.path.join(self.schreibtischordner, n)
            name, bild = n, "text-x-generic"
            try:
                if n.endswith(".desktop"):
                    name, bild = fremdstarter.ansicht(pfad)
                else:
                    b = Gio.File.new_for_path(pfad).query_info("standard::icon", 0, None).get_icon()
                    bild = b.to_string() if b else bild
            except Exception as f:      # noqa: BLE001
                if not isinstance(f, GLib.Error):
                    print("rastona: Schreibtisch:", ascii(n), repr(f), file=sys.stderr)
            aus.append({"pfad": pfad, "name": name, "bild": bild})
        self._w["schreibtisch"] = aus
        self.schreibtischGeaendert.emit()

    schreibtisch = eigenschaft("QVariant", "schreibtisch", schreibtischGeaendert)

    @pyqtProperty(bool, notify=lageGeaendert)
    def hellerGrund(self):
        """Ist es links oben hell? Dann brauchen die Dateinamen auf dem Schreibtisch dunkle Schrift."""
        b = self.bilder.hintergrund
        if b is None:
            return False
        c = b.copy(0, 0, max(b.width() // 8, 1), max(b.height() // 2, 1)).scaled(1, 1, transformMode=Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0)
        return .299 * c.red() + .587 * c.green() + .114 * c.blue() > 150

    @pyqtSlot(str)
    def oeffneDatei(self, pfad):
        if pfad.endswith(".desktop"):
            # Wie im Dateiverwalter: Fremde Starter laufen erst, wenn sie als ausführbar markiert sind und die Person zugestimmt hat.
            try:
                if fremdstarter.oeffne(pfad):
                    return
            except GLib.Error as f:
                self.selbstmeldung("Programm startet nicht", f.message)
                return
            self.selbstmeldung("Starter gesperrt", "Bitte im Dateiverwalter mit der rechten Maustaste erlauben, dass diese Datei startet.")
            return
        programme.oeffne(pfad)

    # ------------------------------------------------------------ Klappen und Tasten
    modus = eigenschaft(str, "modus", offenGeaendert)
    winGehalten = eigenschaft(bool, "win", winGeaendert)

    def setze_win(self, an):
        if an != self._w["win"]:
            self._w["win"] = an
            self.winGeaendert.emit()

    def wache(self, was):
        if was == "immer:ki-aus":
            QTimer.singleShot(150, lambda t=time.monotonic(): self.ki.mitgehoert(t))
        elif was == "immer:spielmodus":
            self.spiel.taste(True)
        elif was == "win-unten":
            self.win_unten = True
            if not self.spiel.gilt("wintaste") and self.skin_["werte"]["tastenhilfe"]:
                self.winuhr.start(self.skin_["werte"]["hilfeverzug"])
        elif was in ("win-allein", "win-oben", "win-mit"):
            lange = self._w["win"]
            self.win_unten = was == "win-mit"
            self.ablage_gehalten = self.ablage_gehalten and self.win_unten
            if self.ablage_blaettert and not self.win_unten:
                self.ablage_blaettert = False
                if self._w["modus"] == "ablage":
                    self.ablageNimm.emit()
            self.winuhr.stop()
            self.setze_win(False)
            if was == "win-allein" and not lange and not self.spiel.gilt("wintaste"):   # nach dem Nachschlagen soll nicht noch das Startmenü aufgehen
                self.tue("start")

    @pyqtSlot(str)
    def zeige(self, modus):
        """Öffnet eine Klappe oder schließt sie, wenn sie schon offen ist."""
        if self._w["modus"] == modus or time.monotonic() - self.zugeklappt.get(modus, -9) < .25:
            self.klappe_zu()
            return
        self.ablage_blaettert = False
        self.ablage_gehalten = modus == "ablage" and self.win_unten       # seit dem Öffnen nicht losgelassen: Dann blättert V
        self.ablageort_ = self.finde_ablageort() if modus == "ablage" else None
        if not self._w["modus"]:
            self.schreibort = self.x.schreibziel()
        self._w["modus"] = modus
        self.offenGeaendert.emit()
        w = self.fensterobjekte.get("start" if modus == "start" else "klappe")
        if w:
            QTimer.singleShot(0, lambda: self.hole_vor(w))

    schreibort = 0          # worin man schrieb, bevor die Klappe aufging

    @pyqtSlot(str)
    def zeigeAnpassen(self, gruppe):
        """Öffnet „Anpassen“ gleich bei einer Gruppe von Optionen."""
        self.ziel = gruppe
        self.zeige("skins")

    @pyqtSlot(result=str)
    def nimmZiel(self):
        ziel, self.ziel = self.ziel, ""
        return ziel

    ziel = ""

    def hole_vor(self, w):
        if w.isVisible():
            w.raise_()
            self.x.aktiviere(int(w.winId()))

    @pyqtSlot(str)
    def holeVor(self, name):
        QTimer.singleShot(0, lambda: self.hole_vor(self.fensterobjekte[name]))

    @pyqtSlot()
    def klappe_zu(self):
        if self._w["modus"]:
            self.zugeklappt = {self._w["modus"]: time.monotonic()}
            self._w["modus"] = ""
            self.offenGeaendert.emit()

    @pyqtSlot(str)
    def tue(self, aktion):
        self.setze_win(False)
        if aktion == "stumm-still":     # vom Schieberegler aus: Klappe offen lassen
            self.system_.stumm(False)
            return
        if aktion in self.werk.fehlt:
            return True
        if aktion.partition("-")[0] == "film":
            self.ideen.wahl_zu()
            self.film.tue(aktion)
            return True
        if aktion in KLAPPEN and aktion != "schublade" or aktion == "start":
            self.ideen.wahl_zu()
            if aktion == "schnell":
                self.system_.lies_hell()
            if aktion == "ablage" and self._w["modus"] == "ablage" and self.ablage_gehalten and self.regelung("ablage.wechsel") == "blaettern":
                self.ablage_blaettert = True
                self.ablageWeiter.emit()
                return
            self.zeige(aktion)
            return
        if aktion == "ueberblick":
            self.klappe_zu()
            self.ideen.ueberblick()
            return True
        self.ideen.wahl_zu()
        if aktion.startswith("anordnung:"):
            self.anzeige.nimmAnordnung(aktion.partition(":")[2])
            return True
        if aktion.startswith("einstellungen"):
            self.oeffne_einstellungen(aktion.partition("-")[2])
            return True
        if aktion == "erste-schritte":
            self.klappe_zu()
            self.anfang.oeffne()
            return True
        if aktion.startswith("kurs-"):
            self.klappe_zu()
            self.anfang.fuehre(aktion[5:])
            return True
        if aktion.partition("-")[0] == "rundgang":
            self.klappe_zu()
            if aktion == "rundgang-zu":     # beides für immer, etwa vor Proben
                self.rundgang.zu()
                self.anfang.zu()
                self.neues.gesehen()
            else:
                self.rundgang.zeige()
            return True
        if aktion == "randwidgets":
            if not self.widgets.randUm():
                self.einblendung.emit("randleiste", -1, "Am Rand liegt noch kein Widget")
            return True
        if aktion == "netztaste":
            self.regelung.knopf()
            return True
        if aktion == "schubladenwahl":
            self.zeige("schublade")
            return True
        self.klappe_zu()
        if self.setups.tue(aktion) or self.spiel.tue(aktion) or self.ki.tue(aktion) or self.ideen.tue(aktion) or self.werk.tue(aktion):
            return True
        art, _, rest = aktion.partition("-")
        if aktion in ("links", "rechts", "oben", "unten"):
            self.x.pfeil(aktion)
        elif aktion in PLAETZE:
            n = self.x.ziel()
            if n:
                self.x.lege(n, aktion)
        elif aktion == "hintergrundbild":
            self.waehleBild()
        elif aktion == "zwei-vier":
            self.x.zwei_vier()
        elif art == "tausche":
            self.x.tausche(rest)
        elif art == "zu":
            self.x.zum_nachbarn(rest)
        elif aktion == "schreibtisch":
            self.x.schreibtisch()
        elif aktion == "naechstes":
            fs = [n for n in self.x.sichtbare() if n != self.x.aktiv]
            if fs:
                self.x.aktiviere(min(fs, key=lambda n: self.x.liste[n].get("zuletzt", 0)))
        elif art == "programm":
            self.druecke(int(rest) - 1)
        elif art == "flaeche":
            neu = self.x.flaeche + (1 if rest == "vor" else -1)
            if self.regelung("flaeche.rund") or 0 <= neu < self.x.flaechen:
                self.x.gehe(neu % self.x.flaechen)
                self.zeige_flaeche(neu % self.x.flaechen)
        elif aktion == "sperren":
            self.hilfen.sperre_gleich()
        elif aktion == "sperren-selbst":        # von xss-lock: Zeit abgelaufen oder der Rechner schläft ein
            self.sperre_selbst()
        elif aktion == "dateien":
            programme.oeffne(Path.home())
        elif aktion == "schnellmenue":
            self.schnellmenue()
        elif aktion == "neustart":
            self.e.speichern()
            self.app.exit(9)        # alles außer 0 heißt für die Sitzung: noch einmal starten
        elif aktion == "aufgaben":
            if any(k in self.programme.alle for k in AUFGABEN):
                self.starte_eines(AUFGABEN, "", "")
            else:
                self.starte_rastona("fresser", "cpu")
        elif art == "fresser":
            self.starte_rastona("fresser", *([rest] if rest in ("platte", "ram", "cpu") else []))
        elif aktion == "verschluesseln":
            self.starte_rastona("verschluesseln")
        elif aktion == "faecher-zu":
            self.starte_rastona("verschluesseln", "--schliesse")
        elif aktion in ("lupe", "lupe-kleiner", "vorlesen", "vorleser", "bildtastatur", "lineal", "verweilen", "untertitel", "ruhigehand", "eintaste"):
            self.hilfen.tue(aktion)
        elif aktion == "terminal":
            t = self.terminal()
            if t:
                self.starte(t)
        elif art in ("weban", "webab"):
            self.hefte_webseite(rest, art == "weban")
        elif art == "backup":
            self.starte_rastona("backup", *([rest] if rest == "rueckweg" else []))
        elif aktion == "handy":
            self.starte_rastona("handy")
        elif aktion == "fehlersuche":
            self.starte_rastona("fehlersuche")
        elif aktion == "qr":
            self.zeige_code(self.zuletzt)
        elif art == "einfuegen":
            if not self.fuegeEin(next((z["id"] for z in self.ablagezeilen if z["platz"] == int(rest)), "")):
                self.einblendung.emit("ablage", -1, f"Platz {rest} ist noch leer")
        elif aktion == "iphone-koppeln":
            self.iphone.kopple()
        elif art == "server":
            self.oeffne_server(int(rest) - 1)
        elif aktion in ("foto", "ausschnitt"):
            self.fotografiere("foto" if aktion == "ausschnitt" else "")
        elif aktion == "schirmmalen":
            self.starte_rastona("schirmmalen")
        elif aktion == "bemalen":
            self.fotografiere("malen")
        elif aktion in ("lauter", "leiser"):
            self.system_.ton_um(self.regelung("ton.schritt") * (1 if aktion == "lauter" else -1))
        elif aktion == "stumm":
            self.system_.stumm()
        elif aktion in ("heller", "dunkler"):
            self.system_.hell_um(10 if aktion == "heller" else -10)
        elif art == "medien":
            self.system_.medien(rest)
        else:
            return False
        return True

    def oeffne_server(self, i):
        """Win+Strg+Ziffer: holt das Fenster dieses Servers nach vorn; liegt es schon vorn oder fehlt es, geht ein neues auf."""
        alle = server.liste()
        if i >= len(alle):
            self.starte_rastona("terminal", "--neuer-server")
            return
        klasse = server.VORNE + alle[i]["id"]
        offen = [f["nr"] for f in self.x.programme() if f["klasse"] == klasse]
        if offen and self.x.aktiv not in offen:
            self.x.aktiviere(max(offen, key=lambda n: self.x.liste[n].get("zuletzt", 0)))
        else:
            self.starte_rastona("terminal", "--server", alle[i]["id"])

    @staticmethod
    def starte_rastona(*a):
        subprocess.Popen([shutil.which("rastona") or "/usr/bin/rastona", *a], cwd=Path.home(), stdin=subprocess.DEVNULL, start_new_session=True)

    def starte_eines(self, kennungen, titel, sonst):
        k = next((k for k in kennungen if k in self.programme.alle), None)
        if k:
            self.starte(k)
        else:
            self.selbstmeldung(titel, sonst)

    def schnellmenue(self):
        """Wie Win+X in Windows: die wichtigsten Wege, gleich neben dem Startknopf."""
        zeilen = [("Alle Einstellungen", "zahnrad", "einstellungen"), ("Bildschirme", "monitor", "einstellungen-bildschirm"),
                  ("WLAN, Ton und Helligkeit", "regler", "schnell"), None,
                  ("Was füllt den Rechner?", "gitter", "fresser"), ("Laufende Programme beenden", "zu", "aufgaben"), ("Terminal", "terminal", "terminal"), ("Meine Dateien", "ordner", "dateien"), None,
                  ("Bildschirm sperren", "schloss", "sperren"), ("Ausschalten …", "aus", "ausschalten")]
        self.menueGezeigt.emit({"zeilen": [{"name": z[0], "bild": z[1], "tun": z[2]} if z else {"trenner": True} for z in zeilen], "bei": "start"}, 0, 0)

    @pyqtProperty(str, constant=True)
    def zeichen(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return (skins.DATEN / "zeichen.json").read_text("utf-8")

    @pyqtSlot(str)
    def schreibe(self, text):
        """Fügt ein Zeichen dort ein, wo man gerade schreibt. Danach liegt wieder das zuletzt Kopierte bereit."""
        ort = self.schreibort if self._w["modus"] else 0
        self.klappe_zu()
        vorher = self.zuletzt
        self.lege_ab({"bild": "", "text": text})
        QTimer.singleShot(180, lambda: self.druecke_einfuegen(ort))
        if vorher:
            QTimer.singleShot(1200, lambda: self.zwischenablage.ownsClipboard() and self.zwischenablage.text() == text and self.lege_ab(vorher))

    @staticmethod
    def kennt(aktion):
        art, _, rest = aktion.partition("-")
        return aktion in tasten.NAMEN or aktion in KLAPPEN or aktion in WEITERE or art == "einstellungen" and rest != "" or art == "kurs" and rest in ("neu", "netz", "ki", "erfolge", "anleitungen") or aktion.startswith("anordnung:") and len(aktion) > 10 or art in ("weban", "webab") and bool(webseiten.KENNUNG.fullmatch(rest)) or art == "fresser" and rest in ("platte", "ram", "cpu") or setupwerk.Setups.kennt(aktion)

    def terminals(self):
        """Alle Terminals; Bekanntes steht vorn."""
        vorn = [n for g in programme.WUNSCH_NAMEN[:1] for n in g if n in self.programme.alle]
        return vorn + sorted(k for k, i in self.programme.alle.items() if k not in vorn and "TerminalEmulator" in (i.get_categories() or "").split(";"))

    def terminal(self):
        t = self.regelung.gemerkt.get("terminal")
        return t if t in self.programme.alle else next(iter(self.terminals()), "")

    def zeige_flaeche(self, i):
        namen = [n.strip() for n in self.regelung("flaeche.namen").split(",")]
        self.einblendung.emit("flaeche", -1, namen[i] if i < len(namen) and namen[i] else f"Fläche {i + 1} von {self.x.flaechen}")

    @pyqtSlot(str)
    @pyqtSlot(str, str)
    def oeffne_einstellungen(self, seite="", option=""):
        """Das Einstellungsfenster verhält sich wie ein Programm: mit Rahmen, in der Leiste, mit Alt+Tab erreichbar."""
        self.klappe_zu()
        w = self.fensterobjekte["einstellungen"]
        if not w.isVisible():
            self.stelle_auf(w, "rastona-einstellungen", "rastona-einstellungen", 1080, 740)
        self.regelung.gehezu.emit(seite, option)
        QTimer.singleShot(60, lambda: self.x.aktiviere(int(w.winId())))

    rahmenrand = {}     # Klasse eines eigenen Fensters -> Breite seines Rahmens links, rechts, oben, unten

    def stelle_auf(self, w, klasse, bild, breite, hoehe):
        """Zeigt ein eigenes Fenster mit Rahmen in der Mitte des Hauptbildschirms, höchstens so groß, wie dort Platz ist."""
        self.x.nenne(int(w.winId()), klasse)
        w.setIcon(QIcon.fromTheme(bild))
        f = self.lage["frei"]
        titel = 38      # so hoch ist die Titelleiste etwa; Qt meint mit der Lage nur den Inhalt darunter
        b, h = min(breite, f["width"] - 40), min(hoehe, f["height"] - titel - 24)
        w.setGeometry(QRect(f["x"] + (f["width"] - b) // 2, f["y"] + (f["height"] - h + titel) // 2, b, h))
        if (r := letzter(klasse)) and self.x.schirm_von(r) == self.x.schirm_von((f["x"], f["y"], f["width"], f["height"])):
            li, re, o, u = self.rahmenrand.get(klasse, (1, 1, 36, 1))
            n = self.faktor
            w.setGeometry(QRect(round((r[0] + li) / n), round((r[1] + o) / n), round((r[2] - li - re) / n), round((r[3] - o - u) / n)))
        QTimer.singleShot(700, lambda: self.rahmenrand.update({klasse: v}) if w.isVisible() and any(v := self.x.rand(int(w.winId()))) else None)
        w.show()

    def busruf(self, _b, _w, _p, _s, was, werte, antwort):
        if was == "Tue":
            a = werte.unpack()[0]
            if self.kennt(a):
                QTimer.singleShot(0, lambda: self.tue(a))
            antwort.return_value(GLib.Variant("(b)", (self.kennt(a),)))
        elif was == "Frage":
            a = werte.unpack()[0]
            QTimer.singleShot(0, lambda: self.ki.frage_von_aussen(a))
            antwort.return_value(None)
        elif was == "Sage":
            a = werte.unpack()[0]
            QTimer.singleShot(0, lambda: self.sprache.von_helfer(a))
            antwort.return_value(None)
        else:
            QTimer.singleShot(0, self.neu_lesen)
            antwort.return_value(None)

    def neu_lesen(self):
        if self.speichern.isActive():       # eben erst hier geändert und noch nicht geschrieben
            self.speichern.stop()
            self.e.speichern()
        self.e = Einstellungen()
        for k in ("leiste", "kacheln"):
            self.e[k] = self.e[k] if self.e[k] is not None else self.programme.vorschlag()
        self.regelung.neu_lesen()
        self.ki.geaendert.emit()
        self.anfang.geaendert.emit()
        self.neues.geaendert.emit()
        design.waehle(skins.bedienung(self.e, self.skins), self.e["regeln"])
        self.werk.neu_lesen()
        self.zeige_skin()
        self.tippsGeaendert.emit()
        self.lies_fenster()

    # ------------------------------------------------------------ Zwischenablage
    @pyqtProperty(QObject, constant=True)
    def ablage(self):
        return self.ablage_

    def ordne_ablage(self):
        self.ablagezeilen = ablage.anordnen(self.fest, self.verlauf)
        self.ablage_.setze([ablage.kurz(z) for z in self.ablagezeilen])
        self.ablageGeaendert.emit()

    def ablagezeile(self, k):
        return next((z for z in self.ablagezeilen if z["id"] == k), None)

    @pyqtSlot(str, result=str)
    def sucheAblage(self, wort):
        """Die Zeilen der Zwischenablage als JSON; gesucht wird im ganzen Text, geliefert nur sein Anfang."""
        return json.dumps([ablage.kurz(z) for z in ablage.finde(self.ablagezeilen, wort)])

    @pyqtProperty(str, notify=ablageGeaendert)
    def festtexte(self):
        """Als JSON; warum, steht bei Regelung.seiten."""
        return json.dumps(self.fest)

    def finde_ablageort(self):
        """Wohin die Liste gehört, wenn sie nicht an der Leiste aufgehen soll: Punkt und freier Teil des Bildschirms."""
        wo = self.regelung("ablage.ort")
        if wo == "leiste":
            return None
        n = self.x.ziel()
        if wo == "maus" or not n:
            p = QCursor.pos()
            nr = self.x.schirm_von((p.x() * self.faktor, p.y() * self.faktor, 1, 1))
        else:
            nr = self.x.schirm_von(self.x.rahmen(n))
        frei = self.rechteck(self.x.frei(nr))
        x, y = (p.x(), p.y()) if wo == "maus" else (None, None)
        return {"frei": frei, "maus": wo == "maus", "x": x or 0, "y": y or 0}

    @pyqtSlot(result=QPoint)
    def mausort(self):
        """Wo die Maus wirklich steht. Aus Sicht eines Fensters, das gerade erst aufgeht, scheint sie sich zu bewegen."""
        return QCursor.pos()

    @pyqtProperty("QVariant", notify=offenGeaendert)
    def ablageort(self):
        return self.ablageort_

    def speichere_fest(self, fest):
        """Schreibt zuerst; gelingt das nicht, bleibt alles beim Alten."""
        try:
            ablage.schreibe(fest)
        except OSError as f:
            self.selbstmeldung("Zwischenablage", f"Das ließ sich nicht speichern: {f.strerror or f}")
            return False
        self.fest = fest
        self.ordne_ablage()
        return True

    @pyqtSlot(str)
    def hefteAblage(self, k):
        """Aus Kopiertem wird ein fester Text auf demselben Platz und umgekehrt."""
        z = self.ablagezeile(k)
        if not z or z["bild"]:
            return
        if z["fest"]:
            self.ablagenummer += 1
            alt = self.verlauf
            self.verlauf = [{"id": str(self.ablagenummer), "text": z["text"], "bild": "", "name": z["name"]}] + alt
            if not self.speichere_fest([e for e in self.fest if e["platz"] != z["platz"]]):
                self.verlauf = alt
                self.ordne_ablage()
            return
        frei = ablage.freie(self.fest)
        platz = z["platz"] or (frei[-1] if frei else 0)
        neu = ablage.eintrag({"platz": platz, "name": z["name"], "text": z["text"]})
        if not neu:
            self.selbstmeldung("Zwischenablage", "Alle neun Plätze sind schon fest belegt." if not frei else "Dieser Text ist zu lang, um ihn festzuhalten.")
            return
        alt = self.verlauf
        self.verlauf = [a for a in alt if a["id"] != k]
        if not self.speichere_fest(ablage.gueltige([*self.fest, neu])):
            self.verlauf = alt
            self.ordne_ablage()

    @pyqtSlot(int, int, str, str, result=str)
    def setzeFest(self, vorher, platz, name, text):
        """Legt einen festen Text an oder ändert ihn. vorher: sein bisheriger Platz, 0 für einen neuen. Gibt zurück, was nicht stimmt."""
        neu = ablage.eintrag({"platz": platz, "name": name, "text": text})
        if not neu:
            return "Bitte zuerst einen Text eintragen." if not text.strip() else "Dieser Text ist zu lang."
        rest = [e for e in self.fest if e["platz"] != vorher]
        if any(e["platz"] == platz for e in rest):
            return f"Auf Platz {platz} liegt schon ein anderer Text."
        return "" if self.speichere_fest(ablage.gueltige([*rest, neu])) else "Das ließ sich nicht speichern."

    @pyqtSlot(int)
    def loescheFest(self, platz):
        self.speichere_fest([e for e in self.fest if e["platz"] != platz])

    @pyqtSlot(str)
    def vergissAblage(self, k):
        """Nimmt einen einzelnen kopierten Inhalt aus der Liste. Festes bleibt."""
        self.zu_teilen = 0, ""          # Gelöschtes soll auch nicht nachträglich auf ein anderes Gerät
        for z in self.verlauf:
            if z["id"] == k:
                self.bilder.eigene.pop(z["bild"].removeprefix("eigen:"), None)
        self.verlauf = [z for z in self.verlauf if z["id"] != k]
        if self.zuletzt and self.zuletzt["id"] == k:
            self.zuletzt = None
        self.ordne_ablage()

    def frisch_kopiert(self):
        """Text der letzten zwei Minuten, der beim Stillstand einer Verbindung verloren gegangen sein kann. Passwörter und Ausgenommenes nie. Läuft auch aus anderen Fäden."""
        wann, text = self.zu_teilen
        return text if time.monotonic() - wann < 120 else ""

    def kopiert(self):
        self.zu_teilen = 0, ""
        if self.eigene_ablage:
            self.eigene_ablage = False
            return
        if not self.regelung("ablage.merken"):
            self.zuletzt = None
            return
        m = self.zwischenablage.mimeData()
        if m is None or not m.formats():
            # Das Programm, aus dem kopiert wurde, ist weg: Rastona hält den Inhalt fest.
            if self.zuletzt and self.zwischenablage.ownsClipboard() is False:
                self.lege_ab(self.zuletzt)
            return
        if m.hasFormat("x-kde-passwordManagerHint"):    # Passwörter gehören nicht in den Verlauf
            return
        ohne = {n.strip().casefold() for n in self.regelung("ablage.ohne").split(",") if n.strip()}
        if ohne and self.x.liste.get(self.x.aktiv, {}).get("klasse", "").casefold() in ohne:
            return
        self.ablagenummer += 1
        k = str(self.ablagenummer)
        if m.hasText() and m.text().strip():
            text = m.text()
            if len(text) > 2_000_000:
                return
            self.zu_teilen = time.monotonic(), text
            fest = next((z for z in self.ablagezeilen if z["fest"] and z["text"] == text), None)
            if fest:        # liegt schon auf seinem Platz
                self.zuletzt = fest
                return
            alt = next((z for z in self.verlauf if z["text"] == text), None)
            z = alt or {"id": k, "text": text, "bild": ""}
        elif m.hasImage():
            bild = self.zwischenablage.image()
            if bild.isNull():
                return
            z = {"id": k, "text": "", "bild": self.bilder.merke("ablage-" + k, bild)}
        else:
            return
        self.zuletzt = z
        self.nach_oben(z)

    @pyqtSlot(str)
    def zeigeCode(self, k):
        self.zeige_code(self.ablagezeile(k))

    def zeige_code(self, z):
        """Kopierter Text als QR-Code, damit ihn das Handy lesen kann."""
        self.klappe_zu()
        if not z or not z["text"]:
            self.selbstmeldung("QR-Code", "Kopiere zuerst einen Text oder Link, zum Beispiel mit Strg+C.")
            return
        p = subprocess.Popen([shutil.which("rastona") or "/usr/bin/rastona", "handy", "--code", "-"], cwd=Path.home(), stdin=subprocess.PIPE, start_new_session=True)
        # In einem eigenen Faden: Ein langer Text wartet sonst, bis das Fenster ihn liest.
        threading.Thread(target=lambda: p.communicate(z["text"][:100_000].encode("utf-8", "replace")), daemon=True).start()

    def nach_oben(self, z):
        zeilen = [z] + [a for a in self.verlauf if a["id"] != z["id"]]
        zahl = self.regelung("ablage.zahl")
        for a in zeilen[zahl:]:
            self.bilder.eigene.pop(a["bild"].removeprefix("eigen:"), None)
        self.verlauf = zeilen[:zahl]
        self.ordne_ablage()

    def lege_ab(self, z):
        self.eigene_ablage = True
        m = QMimeData()
        if z["bild"]:
            m.setImageData(self.bilder.eigene[z["bild"].removeprefix("eigen:")])
        else:
            m.setText(z["text"])
        self.zwischenablage.setMimeData(m, QClipboard.Mode.Clipboard)

    @pyqtSlot(str, result=bool)
    def fuegeEin(self, k):
        """Legt einen früheren oder festen Inhalt in die Ablage und fügt ihn gleich dort ein, wo man gerade schreibt."""
        z = self.ablagezeile(k)
        if not z:
            return False
        ort = self.schreibort if self._w["modus"] else 0
        self.klappe_zu()
        self.lege_ab(z)
        self.zuletzt = z
        if not z["fest"] and self.regelung("ablage.reihenfolge") == "vorn":
            self.nach_oben(z)
        if self.regelung("ablage.einfuegen"):
            self.fuege_bald_ein(ort)
        else:
            self.einblendung.emit("ablage", -1, "Einfügen mit Strg + V")
        return True

    def fuege_bald_ein(self, ort=0):
        """Drückt Einfügen, sobald das Fenster darunter wieder an der Reihe ist, statt eine feste Zeit zu warten."""
        ende = time.monotonic() + .18

        def sieh_nach():
            self.x.lies()
            jetzt = self.x.schreibziel()
            if jetzt and jetzt == (ort or jetzt) or time.monotonic() > ende:
                self.druecke_einfuegen(ort)
            else:
                QTimer.singleShot(15, sieh_nach)
        QTimer.singleShot(15, sieh_nach)

    def druecke_einfuegen(self, ort=0):
        """ort: Fenster, in dem man vor dem Öffnen der Klappe schrieb; 0 steht für das, was jetzt vorn ist."""
        if ort and ort not in self.x.liste:     # Guake klappt auf Wunsch weg, sobald etwas anderes vorn ist
            self.einblendung.emit("ablage", -1, "Bereit zum Einfügen")        # nicht ins falsche Fenster tippen
            return
        n = ort or self.x.schreibziel() or self.x.ziel()
        f = self.x.liste.get(n)
        if not f:
            self.einblendung.emit("ablage", -1, "Bereit zum Einfügen")
            return
        if self.x.aktiv != n:
            self.x.aktiviere(n)
        tasten = ("Control_L", "Shift_L", "v") if f["klasse"].startswith(server.VORNE) else ablage.einfuegetasten(f["klasse"])
        if tasten == ablage.AUSWAHLTASTEN and self.zwischenablage.text():       # diese Terminals fügen nur die „Auswahl“ ein
            self.zwischenablage.setText(self.zwischenablage.text(), QClipboard.Mode.Selection)
        QTimer.singleShot(60, lambda: self.x.tippe(*tasten))

    @pyqtSlot()
    def leereAblage(self):
        """Vergisst alles Kopierte. Feste Texte bleiben."""
        self.zu_teilen = 0, ""
        for z in self.verlauf:
            self.bilder.eigene.pop(z["bild"].removeprefix("eigen:"), None)
        self.verlauf, self.zuletzt = [], None
        self.ordne_ablage()

    # ------------------------------------------------------------ Infobereich, Meldungen, System
    @pyqtProperty(QObject, constant=True)
    def info(self):
        return self.info_

    def lies_info(self):
        self.info_.setze(self.infobereich.zeilen())
        if any(z["bild"].startswith("eigen:") for z in self.info_.zeilen):
            self.neuer_bildstand()

    @pyqtSlot(str, int, int, int)
    def infoKlick(self, k, taste, x, y):
        self.menueort = (x, y)
        self.infobereich.klick(k, taste, x * self.faktor, y * self.faktor)

    @pyqtSlot(str, str, int)
    def infoMenue(self, k, pfad, nr):
        self.infobereich.menue_klick(k, pfad, nr)

    @pyqtProperty("QVariant", notify=meldungenGeaendert)
    def meldungen(self):
        return self.meldungen_.liste

    def neue_meldung(self, m):
        if m["fluechtig"]:
            self.meldungen_.liste = [x for x in self.meldungen_.liste if x["id"] != m["id"]]
        if not self.gesperrt and self.regelung.darf_stoeren(m):       # über dem Sperrbild soll niemand mitlesen
            self.neueMeldung.emit(m)
            self.hilfen.blitze()
            self.hilfen.sage(f"{m['titel']}. {m['text']}")
            if self.regelung("meldung.ton"):
                self.befehle.los(["paplay", "/usr/share/sounds/freedesktop/stereo/message.oga"])

    def pruefe_fassung(self):
        """Meldet eine neue Fassung einmal, und erst wenn sie zweimal hintereinander da ist: Dann ist die Paketverwaltung damit fertig."""
        neu, vorher = system.fassung(), self.fassung_eben
        self.fassung_eben = neu
        if neu == vorher and neu not in (self.fassung, "unbekannt"):
            self.fassung = neu
            self.selbstmeldung("Rastona ist neu", f"Fassung {neu} ist da. Rastona startet dafür kurz neu, deine Fenster bleiben offen. Du kannst das auch später tun: Ab- und Anmelden genügt.",
                               "Neu starten", lambda: self.tue("neustart"), ueberall=False, wichtig=True)

    def selbstmeldung(self, titel, text, knopf="", tun=None, bild="", ueberall=True, kurz=False, wichtig=False):
        """Meldung von Rastona selbst. Mit Knopf bleibt sie eine Minute stehen, außer sie soll kurz sein. ueberall: Auch ein Klick neben den Knopf löst ihn aus."""
        self.meldungen_.nummer += 1
        m = {"id": self.meldungen_.nummer, "programm": "Rastona", "bild": bild, "titel": titel, "text": text, "tun": [{"id": k, "name": knopf} for k in (("default", "knopf") if ueberall else ("knopf",))] if knopf else [],
             "zeit": time.strftime("%H:%M"), "wichtig": wichtig, "fluechtig": False, "bleibt": bool(knopf) and not kurz}
        if knopf:
            self.eigene_knoepfe[m["id"]] = tun
        self.meldungen_.liste.insert(0, m)
        self.meldungen_.neu.emit(m)
        self.meldungen_.geaendert.emit()
        return m["id"]

    def handymeldung(self, alt, programm, titel, text, knoepfe, still, wichtig, bild="rastona-handy"):
        """Meldung von einem anderen Gerät, etwa vom iPhone. alt: Nummer der Meldung, die sie ersetzt. knoepfe: [(Wort, Funktion)]. Gibt ihre Nummer zurück."""
        b = self.meldungen_
        if alt is None:
            b.nummer += 1
            alt = b.nummer
        m = {"id": alt, "programm": programm, "bild": bild, "titel": titel, "text": text, "tun": [{"id": f"handy-{i}", "name": k} for i, (k, _) in enumerate(knoepfe)],
             "zeit": time.strftime("%H:%M"), "wichtig": wichtig, "fluechtig": False}
        self.eigene_knoepfe.pop(alt, None)
        if knoepfe:
            self.eigene_knoepfe[alt] = {f"handy-{i}": f for i, (_, f) in enumerate(knoepfe)}
        b.liste = [m] + [x for x in b.liste if x["id"] != alt][:49]
        if not still:
            b.neu.emit(m)
        b.geaendert.emit()
        return alt

    def kopiere_geheim(self, text, sekunden=0):
        """Für Passwörter und Einmalcodes: lässt sich einfügen, bleibt aber aus dem Verlauf der Zwischenablage. sekunden: danach ist es wieder weg."""
        self.geheimuhr.stop()
        d = QMimeData()
        d.setText(text)
        d.setData("x-kde-passwordManagerHint", b"secret")
        QGuiApplication.clipboard().setMimeData(d)
        if sekunden:
            self.geheimuhr.start(sekunden * 1000)

    def raeume_geheimes(self):
        """Nimmt nur weg, was Rastona selbst als geheim hineingelegt hat; inzwischen anderes Kopiertes bleibt."""
        z = self.zwischenablage
        if self.geheimuhr.isActive():
            self.geheimuhr.stop()
        if z.ownsClipboard() and z.mimeData().hasFormat("x-kde-passwordManagerHint"):
            z.clear()

    def meldung_ohne_knoepfe(self, n):
        if self.eigene_knoepfe.pop(n, None) is not None:
            self.meldungen_.liste = [{**m, "tun": []} if m["id"] == n else m for m in self.meldungen_.liste]
            self.meldungen_.geaendert.emit()

    @pyqtSlot(int)
    def meldungSchliessen(self, n):
        self.meldungen_.schliesse(n)

    @pyqtSlot()
    def meldungenLeeren(self):
        for m in list(self.meldungen_.liste):
            self.meldungen_.schliesse(m["id"])

    @pyqtSlot(int, str)
    def meldungTun(self, n, was):
        if n in self.eigene_knoepfe:
            tun = self.eigene_knoepfe.pop(n)
            self.meldungen_.schliesse(n)
            if isinstance(tun, dict):
                tun = tun.get(was, lambda: None)
            tun()
            return
        self.meldungen_.tue(n, was)

    @pyqtProperty("QVariant", notify=systemGeaendert)
    def system(self):
        return self.system_.werte

    @pyqtSlot(int)
    def setzeTon(self, p):
        self.system_.ton(p)

    @pyqtSlot(int)
    def setzeHell(self, p):
        self.system_.hell(p)

    @pyqtSlot(bool)
    def setzeWlan(self, an):
        self.system_.wlan(an)

    @pyqtSlot()
    def sucheNetze(self):
        self.system_.lies_netze(True)

    @pyqtSlot(str, str)
    def verbinde(self, name, passwort):
        self.system_.verbinde(name, passwort, lambda antwort: self.netzAntwort.emit(name, antwort))

    @pyqtSlot(str)
    def programmAufrufen(self, befehl):
        self.klappe_zu()
        self.befehle.los(befehl.split(" "))

    @pyqtSlot(str)
    def strom(self, was):
        self.klappe_zu()
        if was in ("abmelden", "neustart", "aus"):
            self.setups.vor_dem_ende()
        if was == "abmelden":
            self.e.speichern()
            self.app.exit(0)
        elif was == "sperren":
            self.hilfen.sperre_gleich()
        else:
            if was == "schlaf":
                self.sperre_selbst()
            QTimer.singleShot(700 if was == "schlaf" else 0, lambda: self.system_.strom(was))

    def achte_auf_entsperren(self):
        """Wer nach einem Wechsel zum Anmeldebild dort sein Passwort eingetippt hat, soll es am Sperrbild nicht noch einmal eintippen."""
        def bus_da(_q, erg):
            try:
                self.loginbus = Gio.bus_get_finish(erg)
            except GLib.Error:
                return
            dienste.rufe(self.loginbus, "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "GetSession",
                         GLib.Variant("(s)", (os.environ.get("XDG_SESSION_ID", ""),)), horche)

        def horche(v):
            if v:
                self.loginbus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Session", "Unlock", v[0], None, Gio.DBusSignalFlags.NONE, lambda *_: self.schliesse_auf())
        Gio.bus_get(Gio.BusType.SYSTEM, None, bus_da)

    def schliesse_auf(self):
        sperre.oeffne()

    def sperre_selbst(self):
        if not self.hilfen.ohne_sperre():
            self.sperre()

    def sperre(self):
        """Sperrbild: der weichgezeichnete Hintergrund mit einem Satz, was zu tun ist."""
        if self.gesperrt or self.sperruhr or sperre.startmedium():
            return
        flaechen = [QRect(*s) for s in self.x.schirme()]        # echte Bildpunkte; Qt rechnet bei 125 % und mehr in größeren
        alles = QRect(0, 0, 1, 1)
        for f in flaechen:
            alles = alles.united(f)
        n = self.app.primaryScreen().devicePixelRatio()
        bild = QImage(alles.size(), QImage.Format.Format_RGB32)
        bild.fill(QColor("#101418"))
        p = QPainter(bild)
        eigener = self.regelung("sperre.text").strip()
        for ziel in flaechen:
            if self.regelung("sperre.farbe"):
                p.fillRect(ziel, QColor("#101418"))
            else:
                p.drawImage(ziel, self.bilder.unscharf)
                p.fillRect(ziel, QColor(0, 0, 0, 110))
            f = p.font()
            f.setFamily(self.schrift)
            f.setPixelSize(round(24 * n))
            p.setFont(f)
            p.setPen(QColor("white"))
            p.drawText(ziel.adjusted(0, ziel.height() * 2 // 3, 0, 0), Qt.AlignmentFlag.AlignHCenter,
                       f"{self.nutzer}\nPasswort eintippen und Eingabe drücken" + (f"\n\n{eigener}" if eigener else ""))
        p.end()
        datei = design.ordner() / "sperrbild.png"
        bild.save(str(datei))
        self.gesperrt = True
        self.sprache.zu()
        self.sprache.stelle()
        self.hilfen.sperrbild(True)
        self.spiel.wende_an()
        self.grund.sieh_nach()
        if self.regelung("ablage.sperre"):
            self.leereAblage()
            self.zwischenablage.clear()
        self.widgets.passwoerter_.sperre_alle()
        self.haus.schluss()
        self.raeume_geheimes()
        self.werk.geschieht("sperren")
        if any(f["beim_sperren"] and f["offen"] for f in geheim.liste()):
            self.starte_rastona("verschluesseln", "--sperren")
        sperre.starte(datei)
        self.beobachte_sperre()

    def entsperrt(self, gelungen=True):
        self.gesperrt = False
        self.sprache.stelle()
        self.hilfen.sperrbild(False)
        self.spiel.wende_an()       # der Bildschirm bleibt nur ungesperrt an
        self.grund.sieh_nach()
        if gelungen:
            self.werk.geschieht("entsperren")
            self.kinder.nochmal()

    def finde_sperrbild(self):
        """Beim Start: Der Wächter des Sperrbilds ist ein eigenes Programm und läuft noch, wenn die Oberfläche dahinter abgestürzt ist."""
        if sperre.lage() in ("steht", "versucht", "offen"):
            self.gesperrt = True
            self.beobachte_sperre()

    def beobachte_sperre(self):
        """Sieht nach, wie es um das Sperrbild steht (sperre.py), bis der Bildschirm wieder offen ist."""
        uhr = self.sperruhr = QTimer(self, interval=300)
        stand = {"seit": time.monotonic(), "gemeldet": False}

        def ende(gelungen):
            uhr.stop()
            uhr.deleteLater()
            self.sperruhr = None
            self.entsperrt(gelungen)

        def sieh():
            lage = sperre.lage()
            if lage == "auf":
                ende(True)
            elif lage == "fehlt":
                ende(False)
                self.selbstmeldung("Sperren klappt nicht", "Dafür fehlt das Programm i3lock. Bitte installiere das Paket i3lock.", wichtig=True)
            elif lage in ("", "weg") and time.monotonic() - stand["seit"] > 5:     # Der Wächter ist ohne Passwort verschwunden
                stand["seit"] = time.monotonic()
                sperre.starte(design.ordner() / "sperrbild.png")
            elif lage == "offen" and not stand["gemeldet"]:
                stand["gemeldet"], self.gesperrt = True, False      # sonst bliebe auch diese Meldung verborgen
                self.selbstmeldung("Noch nicht gesperrt", "Ein Programm hält Tastatur oder Maus fest. Schließ es bitte. Rastona versucht weiter zu sperren.", wichtig=True)
            if lage == "steht":
                self.gesperrt, stand["gemeldet"], stand["seit"] = True, False, time.monotonic()
        uhr.timeout.connect(sieh)
        uhr.start()

    # ------------------------------------------------------------ Bildschirme (Win+P)
    @pyqtSlot(str)
    def bildschirme(self, art):
        self.klappe_zu()
        if not self.anzeige.schnell(art):
            self.selbstmeldung("Bildschirme", "Es ist nur ein Bildschirm angeschlossen.")

    @pyqtProperty(str, notify=skinGeaendert)
    def eigenesBild(self):
        """Adresse des eigenen Hintergrundbilds, wenn es gerade gewählt ist."""
        return bytes(QUrl.fromLocalFile(self.e["eigenesBild"]).toEncoded()).decode() if self.skin_["werte"]["hintergrund"] == "bleibt" and os.path.isfile(self.e["eigenesBild"]) else ""

    # ------------------------------------------------------------ Bildschirmfoto
    def fotografiere(self, zweck):
        """zweck: "foto", "malen", "text" oder "film" für einen Bereich, den man noch markiert, "farbe" für einen Punkt; leer für den ganzen Bildschirm."""
        warten = self.regelung("foto.warten") if zweck in ("", "foto", "malen") else 0
        if warten:
            QTimer.singleShot(warten * 1000, lambda: self.knipse(zweck))
        else:
            self.knipse(zweck)

    def knipse(self, zweck):
        if self.x.gleiter.laeuft():     # sonst wäre die Klappe, die eben zuging, halb mit auf dem Bild
            QTimer.singleShot(30, lambda: self.knipse(zweck))
            return
        self.foto = self.app.primaryScreen().grabWindow(0).toImage()
        if zweck:
            self.bilder.eigene["foto"] = self.foto
            self.bilder.stand += 1
            self.aufnahme.emit(zweck)
        else:
            self.speichere_foto(self.foto)

    @pyqtSlot(str, int, int, int, int)
    def ausschnittFertig(self, zweck, x, y, b, h):
        f = self.foto.width() / self.app.primaryScreen().size().width()
        if zweck == "farbe":
            c = self.foto.pixelColor(min(self.foto.width() - 1, round(x * f)), min(self.foto.height() - 1, round(y * f)))
            self.zwischenablage.setText(c.name())
            self.selbstmeldung(f"Farbe {c.name()}", f"Kopiert. Rot {c.red()}, Grün {c.green()}, Blau {c.blue()}")
        elif zweck == "film":
            if b > 4 and h > 4:
                o = self.app.primaryScreen().geometry()     # die Ecke steht schon in echten Bildpunkten da
                self.film.beginne((o.x() + round(x * f), o.y() + round(y * f), round(b * f), round(h * f)))
        elif b > 4 and h > 4:
            bild = self.foto.copy(round(x * f), round(y * f), round(b * f), round(h * f))
            if zweck == "text":
                self.ideen.lies_text(bild)
            else:
                self.speichere_foto(bild, zweck == "malen")

    def speichere_foto(self, bild, malen=False):
        r = self.regelung
        ort = fotoordner(r("foto.ordner"))
        name = time.strftime(r("foto.name")).replace("/", "-").strip(" .") or time.strftime("Foto %Y-%m-%d %H-%M-%S")
        datei = ort / f"{name}.{r('foto.art')}"
        i = 2
        while datei.exists():       # mehrere in einer Sekunde oder ein Name ohne Uhrzeit
            datei, i = ort / f"{name} {i}.{r('foto.art')}", i + 1
        try:
            ort.mkdir(parents=True, exist_ok=True)
            gut = bild.save(str(datei), quality=-1 if r("foto.art") == "png" else r("foto.guete"))
        except OSError:
            gut = False
        if r("foto.kopieren"):
            self.zwischenablage.setImage(bild)
        if not gut:
            self.selbstmeldung("Bildschirmfoto", f"In {ort} lässt sich nichts speichern." + (" Kopiert ist es." if r("foto.kopieren") else ""))
            return
        if malen or r("foto.bemalen"):
            self.starte_rastona("bemalen", str(datei))
            return
        self.selbstmeldung("Bildschirmfoto", f"Gespeichert unter {ort.name}" + (" und kopiert. Einfügen mit Strg+V." if r("foto.kopieren") else "."), "Bemalen", lambda: self.starte_rastona("bemalen", str(datei)), kurz=True)
        if r("foto.oeffnen"):
            programme.oeffne(datei)

    def zeige_kante(self, r):
        self.kanteGezeigt.emit(self.rechteck(r) if r else None)

    def zeige_platzwahl(self, w):
        if not w:
            self.platzwahlGezeigt.emit("")
            return
        x, y = w["lage"][:2]
        self.platzwahlGezeigt.emit(json.dumps({"lage": self.rechteck(w["lage"]), "karten": [
            [self.rechteck((fx - x, fy - y, b, h)) for _, (fx, fy, b, h) in felder] for _, felder in w["karten"]]}))


def fehler(art, wert, spur):
    """Ein Fehler in einer Funktion darf nicht die ganze Oberfläche beenden (das täte PyQt sonst)."""
    traceback.print_exception(art, wert, spur)


def main():
    sys.excepthook = fehler
    faulthandler.enable()     # schreibt bei einem Absturz die Spur ins Protokoll der Sitzung
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    QQuickWindow.setDefaultAlphaBuffer(True)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    hilfen.vor_dem_start(Einstellungen()["system"])
    app = QGuiApplication([sys.argv[0], "-name", "rastona"])
    ohne_grafikkarte()
    # Ab hier gilt die Umgebung für Programme, die Rastona startet: ohne die eigenen Angaben, mit denen der Sitzung.
    for v in [v for v in os.environ if v.startswith("QT_") or v in ("PYTHONPATH", "PYTHONNOUSERSITE")]:
        del os.environ[v]
    for v in [v for v in os.environ if v.startswith("RASTONA_QT_")]:
        os.environ[v.removeprefix("RASTONA_")] = os.environ.pop(v)
    app.setApplicationName("rastona")
    app.setQuitOnLastWindowClosed(False)
    signal.signal(signal.SIGTERM, lambda *_: app.exit(0))
    puls = QTimer(interval=1000)     # damit Python Signale auch bearbeitet, wenn sonst nichts geschieht
    puls.timeout.connect(lambda: None)
    puls.start()
    bilder = Bilder()
    k = Kern(app, bilder)
    schrift = app.font()
    schrift.setFamily(k.schrift)
    app.setFont(schrift)
    k.trage_auf()
    k.lade_hintergrund()
    maschine = QQmlApplicationEngine()
    maschine.addImageProvider("rastona", bilder)
    maschine.addImageProvider("fremd", dateibilder.Fremdbilder(netz=True))
    maschine.rootContext().setContextProperty("K", k)
    maschine.rootContext().setContextProperty("Ideen", k.ideen)
    maschine.rootContext().setContextProperty("Widgets", k.widgets)
    maschine.rootContext().setContextProperty("Tisch", k.tisch)
    for name, teil in (("R", k.regelung), ("Schirme", k.anzeige), ("Funk", k.funk), ("Auskunft", k.auskunft), ("Werk", k.werk), ("Film", k.film), ("Ki", k.ki), ("Sprache", k.sprache), ("Spiel", k.spiel),
                       ("Korb", k.korb), ("Zappel", k.zappel), ("Gang", k.rundgang), ("Anfang", k.anfang), ("Neues", k.neues), ("Schule", k.anfang.schule), ("Grund", k.grund), ("Kinder", k.kinder), ("Setups", k.setups), ("Hilfen", k.hilfen), ("Zubehoer", k.zubehoer), ("Haus", k.haus)):
        maschine.rootContext().setContextProperty(name, teil)
    k.durchsichtig = k.x.hat_schatten()
    maschine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml/Rastona.qml")))
    if not maschine.rootObjects():
        return 3
    wurzel = maschine.rootObjects()[0]
    for w in wurzel.findChildren(QQuickWindow):
        k.fensterobjekte[w.objectName()] = w
    grund = k.fensterobjekte["grund"]
    k.x.als_schreibtisch(int(grund.winId()))
    k.richte_ein()
    grund.show()
    k.bereit = True
    k.richte_leisten()
    for leiste in list(k.leistenfenster.values()):
        leiste.show()
    for n in ("hilfe", "einblendung", "kante", "filmzeichen", "filmrahmen", "zeiger", "blitz", "sprachnummern"):
        k.x.durchlaessig(int(k.fensterobjekte[n].winId()))
    k.lies_fenster()
    # Der Compositor meldet sich manchmal erst nach der Leiste.
    for ms in (700, 2500, 6000):
        QTimer.singleShot(ms, lambda: k.durchsichtig != k.x.hat_schatten() and k.richte_ein())
    QTimer.singleShot(3000, k.sehprobe)
    k.finde_sperrbild()     # vor allem, was sich danach richtet
    k.werk.start()
    k.grund.start()
    k.x.starte_wache()
    k.regelung.start()
    k.zappel.richte_ein()
    k.hilfen.start()
    k.leuchttasten.start()
    k.ki.start()
    k.sprache.start()
    if not k.anfang.starte("RASTONA_AUTOSTART" in os.environ):
        k.rundgang.start()
    k.neues.start()
    k.kinder.start()
    k.achte_auf_entsperren()
    # Erst jetzt gilt die Oberfläche als bereit; die Sitzung startet danach die Programme aus dem Autostart.
    Gio.bus_own_name_on_connection(k.bus, BUSNAME, Gio.BusNameOwnerFlags.NONE, None, None)
    if programme.oeffnet_ordner() == "rastona-dateien.desktop":
        dienste.zeige_im_ordner(k.bus)
    notstart = os.environ.pop("RASTONA_NOTSTART", "")
    if notstart:
        QTimer.singleShot(1000, lambda: k.selbstmeldung("Start mit Vorgaben", f"Mit deinen {'Widgets' if notstart.startswith('widgets') else 'Einstellungen'} ließ sich Rastona nicht starten. Sie liegen jetzt in {notstart} im Ordner ~/.config/rastona."))
    if umzug := vonkniff.frisch(gesagt=True):
        text = ("Nur der Name ist neu. Deine Einstellungen, Skins und Tasten sind alle noch da." if umzug == "neu" else
                "Rastona hat hier schon eigene Einstellungen und benutzt sie weiter. Deine alten von Kniff sind auch noch da. Zurückholen: Öffne mit Win+I die Einstellungen, schalte „Für Experten“ ein und wähle „Sichern und übertragen“. Lade dort „einstellungen.json“ aus dem Ordner ~/.config/kniff.")
        QTimer.singleShot(4000, lambda: k.selbstmeldung("Kniff heißt jetzt Rastona", text, ueberall=False, wichtig=True))
    QTimer.singleShot(4500, k.melde_mitgebrachtes)
    if os.environ.pop("RASTONA_AUTOSTART", ""):
        QTimer.singleShot(2500, lambda: k.werk.geschieht("anmelden"))
        QTimer.singleShot(1500, lambda: programme.autostart([*k.regelung.gemerkt.get("autostart.aus", []), *fremdstarter.RUHT], k.auskunft.start_dazu, k.gesten.da))
        QTimer.singleShot(2800, k.setups.angemeldet)
    else:
        k.setups.angefangen = True      # nur neu geladen: Die Fenster sind alle noch da
    code = app.exec()
    k.film.schluss()
    k.hilfen.schluss()
    k.leuchttasten.trenne()
    del maschine        # vor allem anderen, sonst sucht die Oberfläche beim Aufräumen nach Werten, die schon weg sind
    return code


if __name__ == "__main__":
    sys.exit(main())
