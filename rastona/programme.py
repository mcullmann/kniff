"""Installierte Programme: finden, starten und offenen Fenstern zuordnen."""
import os
import re
import stat
import threading
import time
import unicodedata
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

# Was zuerst an der Leiste hängt: je Zeile das erste, das es gibt.
WUNSCH = (("text/html", "x-scheme-handler/https"), ("inode/directory",), ("x-scheme-handler/mailto",))
WUNSCH_NAMEN = (("rastona-terminal", "org.gnome.Terminal", "mint-terminal", "xfce4-terminal", "org.kde.konsole", "kitty", "xterm", "debian-xterm"),
                ("org.x.editor", "xed", "org.gnome.TextEditor", "org.gnome.gedit", "org.kde.kate", "org.xfce.mousepad"),
                ("mintinstall", "org.gnome.Software", "org.kde.discover"), ("libreoffice-writer",), ("org.gnome.Calculator",))
# Einstellungen von Cinnamon laufen nur dort; Werkzeuge mit diesem Vermerk zeigt Rastona trotzdem.
UMGEBUNGEN = {"X-Cinnamon", "GNOME", "XFCE", "MATE"}


def einfach(text):
    """Kleinschreibung ohne Akzente, damit „Über“ auch bei „uber“ gefunden wird."""
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def kurzname(k):
    return k.split(".")[-1].casefold()


def zwillinge(a, b):
    """Dasselbe Programm in zwei Paketen, etwa „thunderbird“ und „org.mozilla.thunderbird“. Jedes hat seine eigenen Daten."""
    return a != b and kurzname(a) == kurzname(b)


def brauchbar(liste):
    """Ohne Einträge, die sich nicht lesen lassen, etwa mit einem Dateinamen in alter Zeichenkodierung. Ein einziger davon verhinderte sonst den Start."""
    aus = []
    for i in liste or ():
        try:
            if i is None or not i.get_id():
                continue
            i.get_display_name(), i.get_description(), i.get_commandline(), i.get_executable()
            if i.get_icon():
                i.get_icon().to_string()
            if hasattr(i, "get_string"):
                i.get_generic_name(), i.get_keywords(), i.get_categories(), i.get_startup_wm_class(), i.get_string("OnlyShowIn"), i.get_string("NotShowIn")
            aus.append(i)
        except UnicodeError:
            print("rastona: Ein Eintrag im Startmenü ist nicht lesbar und bleibt draußen.")
    return aus


def _rohre(ort, tiefe=8):
    try:
        with os.scandir(ort) as o:
            for e in o:
                try:
                    if e.is_dir():
                        if tiefe:
                            yield from _rohre(e.path, tiefe - 1)
                    elif e.name.endswith(".desktop") and not e.is_file(follow_symlinks=False) and stat.S_ISFIFO(os.stat(e.path).st_mode):
                        yield e.path
                except OSError:
                    pass
    except OSError:
        pass


def schliesse_rohre():
    """Eine benannte Pipe im Ordner des Startmenüs hielte die Oberfläche für immer an: GLib liest jeden Eintrag und wartet dort auf jemanden, der hineinschreibt.
    Dieser Jemand ist Rastona: Wer liest, bekommt sofort eine leere Datei. Am Ordner selbst ändert sich nichts."""
    def halte_leer(p):
        while True:
            try:
                os.close(os.open(p, os.O_WRONLY))       # wartet, bis jemand liest
            except OSError:
                return
            time.sleep(.05)
    for o in dict.fromkeys([os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share"), *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]):
        for p in _rohre(os.path.join(o, "applications")) if o else ():
            print("rastona: Im Startmenü liegt eine Pipe statt einer Datei, sie bleibt draußen:", ascii(p))
            threading.Thread(target=halte_leer, args=(p,), daemon=True).start()


schliesse_rohre()       # vor der ersten Frage an GLib, in jedem Vorgang, der Programme auflistet


def standard(typ, uri=False):
    """Das Standardprogramm für diesen Typ oder None"""
    return next(iter(brauchbar([Gio.AppInfo.get_default_for_type(typ, uri)])), None)


class Programme:
    def __init__(self):
        self.alle = {}
        self.doppelt = set()    # Flatpaks, die es auch als gewöhnliches Paket gibt
        self.zuordnung = {}
        self.instanzen = {}     # Webseiten, die im gewohnten Browser laufen: Fensterinstanz -> Kennung (webseiten.py)
        self.lies()

    def lies(self):
        self.alle, self.zuordnung, self.instanzen = {}, {}, {}
        for i in brauchbar(Gio.AppInfo.get_all()):
            if not isinstance(i, Gio.DesktopAppInfo if hasattr(Gio, "DesktopAppInfo") else object) or i.get_nodisplay() or i.get_is_hidden():
                continue
            nur = {x for x in (i.get_string("OnlyShowIn") or "").split(";") if x}
            nicht = {x for x in (i.get_string("NotShowIn") or "").split(";") if x}
            if nur and not nur & (UMGEBUNGEN - {"X-Cinnamon"} | {"Rastona"}) or "Rastona" in nicht:
                continue
            if i.get_id() in ("picom.desktop", "compton.desktop"):    # Teil der Oberfläche, kein Programm zum Öffnen
                continue
            k = i.get_id()[:-8] if i.get_id().endswith(".desktop") else i.get_id()
            self.alle[k] = i
        for k in self.alle:
            for n in self.namen(k):
                self.zuordnung.setdefault(n, k)
        gewoehnlich = {kurzname(k) for k in self.alle if not self.flatpak(k)}
        self.doppelt = {k for k in self.alle if self.flatpak(k) and kurzname(k) in gewoehnlich}
        # Eindeutige Angaben schlagen erratene.
        for k, i in self.alle.items():
            if i.get_startup_wm_class():
                self.zuordnung[i.get_startup_wm_class().casefold()] = k
            if k.startswith("rastona-web-") and i.get_string("X-Rastona-Instanz"):
                self.instanzen.setdefault(i.get_string("X-Rastona-Instanz"), k)

    def namen(self, k):
        """Fensterklassen, die zu diesem Programm passen."""
        i = self.alle[k]
        return [n.casefold() for n in (i.get_startup_wm_class(), k, k.split(".")[-1], Path((i.get_executable() or "").split(" ")[0]).name)
                if n and n not in ("env", "sh", "bash", "python3", "flatpak", "snap")]

    def flatpak(self, k):
        """Kennung des Flatpaks, aus dem ein Programm stammt; leer, wenn es keins ist."""
        return self.alle[k].get_string("X-Flatpak") or ""

    def zu_fenster(self, f):
        """Kennung des Programms zu einem Fenster, sonst seine Fensterklasse."""
        k, app = self.nach_namen(f), f.get("flatpak")
        if app is None or k.startswith("rastona-"):
            return k
        if k not in self.alle:      # Die Klasse sagt nichts; welches Flatpak es ist, steht trotzdem fest.
            return app if app in self.alle else k
        if self.flatpak(k) == app:
            return k
        # Zwei Pakete, gleiche Fensterklasse: Der Vorgang entscheidet.
        klassen = {n.casefold() for n in (f["klasse"], f["instanz"]) if n}
        for n in [app] if app else [n for n in self.alle if not self.flatpak(n)]:
            if n in self.alle and (zwillinge(k, n) or klassen & set(self.namen(n))):
                return n
        return k

    def nach_namen(self, f):
        if f["instanz"] in self.instanzen and not f["klasse"].startswith("rastona-web-"):
            return self.instanzen[f["instanz"]]
        for n in (f["gtk"], f["klasse"], f["instanz"]):
            if n and n in self.alle:
                return n
            if n and n.casefold() in self.zuordnung:
                return self.zuordnung[n.casefold()]
        return "klasse:" + (f["klasse"] or f["instanz"] or str(f["nr"]))

    def zeile(self, k):
        i = self.alle[k]
        bild = i.get_icon()
        name = i.get_display_name()
        if k in DATEIMANAGER and "rastona-dateien" in self.alle and name == self.alle["rastona-dateien"].get_display_name():
            name += f" ({k.split('.')[-1].capitalize()})"       # sonst stünden zwei Einträge „Dateien“ untereinander
        if k in self.doppelt:       # wie in Linux Mint; sonst wüsste niemand, welches das eigene Postfach enthält
            name += " (Flatpak)"
        return {"id": k, "name": name, "text": i.get_description() or i.get_generic_name() or "",
                "bild": bild.to_string() if bild else "application-x-executable"}

    def liste(self):
        zeilen = [self.zeile(k) for k in self.alle]
        namen = {}
        for z in zeilen:        # zwei Einträge mit gleichem Namen sind meist dasselbe Programm in zwei Paketen
            namen.setdefault((z["name"], z["bild"]), z)
        return sorted(namen.values(), key=lambda z: einfach(z["name"]))

    # Wonach jemand sucht, der den Namen des Programms nicht kennt
    WOZU = {"WordProcessor": "schreiben brief text tippen", "TextEditor": "schreiben notiz text", "WebBrowser": "internet surfen webseite", "Email": "post nachricht schreiben",
            "Calculator": "rechnen taschenrechner", "Spreadsheet": "rechnen tabelle liste", "AudioVideo": "musik film hören ansehen", "FileManager": "ordner fotos bilder dokumente brief"}

    def suche(self, text, zuerst=()):
        """zuerst: Kennungen, die bei gleich gutem Treffer vorn stehen, etwa die angehefteten."""
        worte = einfach(text).split()
        if not worte:
            return []
        treffer = []
        for z in self.liste():
            i = self.alle[z["id"]]
            name = einfach(z["name"])
            mehr = einfach(" ".join([z["text"], i.get_generic_name() or "", " ".join(i.get_keywords() or []), z["id"], *(self.WOZU.get(a, "") for a in (i.get_categories() or "").split(";"))]))
            if not all(enthaelt(name + " " + mehr, w) for w in worte):
                continue
            rang = passt(name, worte[0]) + (name.find(worte[0]) < 0 and not re.search(r"\b" + re.escape(worte[0]), mehr))      # „schrift“ meint selten „beschriften“
            arten = (i.get_categories() or "").split(";")
            # Sonst stünde „Guake Preferences“ vor „Guake Terminal“ und bei „schreiben“ ein Programm für Programmtexte vor dem Schreibprogramm.
            nachrangig = ("Settings" in arten) + ("TextEditor" in arten) + i.get_boolean("Terminal")
            treffer.append((rang, nachrangig, z["id"] not in zuerst, name, z))
        return [z for *_, z in sorted(treffer, key=lambda t: t[:4])]

    def vorschlag(self):
        aus = []
        for arten in WUNSCH:
            for a in arten:
                i = standard(a)
                k = i.get_id()[:-8] if i and i.get_id() else None
                if k in self.alle:
                    aus.append(k)
                    break
        for namen in WUNSCH_NAMEN:
            aus += [n for n in namen if n in self.alle][:1]
        return list(dict.fromkeys(aus))

    def starte(self, k, dateien=()):
        if k not in self.alle:
            return False
        os.chdir(Path.home())
        try:
            if self.alle[k].get_commandline() == "guake":       # startet sonst unsichtbar und wartet auf F12
                Gio.AppInfo.create_from_commandline("guake --show", None, Gio.AppInfoCreateFlags.NONE).launch([], None)
                return True
            self.alle[k].launch([Gio.File.new_for_path(d) for d in dateien], None)
            return True
        except GLib.Error as e:
            print(f"rastona: {k} startet nicht: {e.message}")
            return False


def passt(name, wort):
    """Wie gut ein Name zu einem Suchwort passt: 0 beginnt damit, 1 eines seiner Wörter beginnt damit, 2 enthält es, 3 gar nicht."""
    return 0 if name.startswith(wort) else 1 if re.search(r"\b" + re.escape(wort), name) else 2 if wort in name else 3


def enthaelt(text, wort):
    """Steht das Suchwort im Text? Ein kurzes zählt nur am Wortanfang, sonst fände „oma“ alles mit „Automatik“."""
    return wort in text if len(wort) > 3 else bool(re.search(r"(?<![^\W_])" + re.escape(wort), text))


def starter(pfad):
    """Liest eine .desktop-Datei; None, wenn sie unbrauchbar ist oder ihr Programm (TryExec) fehlt."""
    if not os.path.isfile(pfad):        # Ordner, Verweis ins Leere oder eine Pipe, an der das Lesen hinge
        return None
    try:
        i = Gio.DesktopAppInfo.new_from_filename(str(pfad))
        i.get_display_name(), i.get_description(), i.get_commandline(), i.get_executable(), i.get_icon() and i.get_icon().to_string()
        return i
    except (TypeError, UnicodeError):
        return None


def oeffne(pfad):
    try:
        Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(str(pfad)).get_uri(), None)
        return True
    except GLib.Error as e:
        print(f"rastona: {pfad} lässt sich nicht öffnen: {e.message}")
        return False


def zuordnung():
    """Welches Programm was öffnet. Der Name der Datei sorgt nach dem freedesktop-Standard dafür, dass sie nur in Rastona gilt."""
    p = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona-mimeapps.list"
    k = GLib.KeyFile()
    try:
        k.load_from_file(str(p), GLib.KeyFileFlags.KEEP_COMMENTS)
    except GLib.Error:
        pass
    return p, k


def merke_standard(kennung, typen):
    p, k = zuordnung()
    for t in typen:
        k.set_string("Default Applications", t, kennung)
    p.parent.mkdir(parents=True, exist_ok=True)
    k.save_to_file(str(p))


def oeffnet_ordner():
    i = standard("inode/directory")
    return i.get_id() if i else ""


DATEIMANAGER = ("nemo", "org.gnome.Nautilus", "org.kde.dolphin", "thunar", "Thunar", "caja", "caja-browser", "pcmanfm", "pcmanfm-qt")


def uebernimm_dateien(e, alle):
    """Trägt den eigenen Dateimanager ein, einmal nach der Einrichtung. Eine spätere andere Wahl bleibt bestehen."""
    if e["dateien"] or "rastona-dateien" not in alle:
        return False
    try:
        gewaehlt = zuordnung()[1].get_string("Default Applications", "inode/directory")
    except GLib.Error:
        gewaehlt = ""
    if not gewaehlt and oeffnet_ordner() != "rastona-dateien.desktop":
        merke_standard("rastona-dateien.desktop", ["inode/directory"])
    for wo in ("leiste", "kacheln"):
        if e[wo] is not None:
            e[wo] = list(dict.fromkeys("rastona-dateien" if k in DATEIMANAGER else k for k in e[wo]))
    e["dateien"] = True
    return True


def uebernimm_terminal(e, alle):
    """Setzt das eigene Terminal einmal an die Stelle des bisherigen in Leiste und Kacheln. Wer eins ausgesucht hat, behält es."""
    if e["terminal"] or "rastona-terminal" not in alle:
        return False
    if not e["system"].get("terminal"):
        for wo in ("leiste", "kacheln"):
            if e[wo] is not None:
                e[wo] = list(dict.fromkeys("rastona-terminal" if k in WUNSCH_NAMEN[0] else k for k in e[wo]))
    e["terminal"] = True
    return True


def autostartliste():
    """Was sich beim Anmelden selbst starten soll, wie es der freedesktop-Standard beschreibt: [(Dateiname, Programm)]"""
    orte = [Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")]
    orte += [Path(p) for p in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":") if p]
    gesehen, aus = set(), []
    for o in orte:
        for p in sorted((o / "autostart").glob("*.desktop")):
            if p.name in gesehen:
                continue
            gesehen.add(p.name)
            i = starter(p)
            if i is None or i.get_is_hidden():
                continue
            nur = {x for x in (i.get_string("OnlyShowIn") or "").split(";") if x}
            nicht = {x for x in (i.get_string("NotShowIn") or "").split(";") if x}
            if nur and "Rastona" not in nur or "Rastona" in nicht or (i.get_string("X-GNOME-Autostart-enabled") or "").lower() == "false":
                continue
            if p.name in ("picom.desktop", "compton.desktop"):   # den startet die Sitzung selbst
                continue
            aus.append((p.name, i))
    return aus


def macht_gesten(i):
    """Touchégg (bei Linux Mint dabei) deutet dieselben Gesten; mit Rastona zusammen geschähe alles doppelt."""
    return Path(i.get_executable() or "").name == "touchegg"


def autostart(ohne=(), dazu=(), eigene_gesten=False):
    """Startet alles aus der Liste außer dem Abgewählten, danach die dazugenommenen Programme (Kennungen ohne .desktop)."""
    alle = [(n, i) for n, i in autostartliste() if n not in ohne and not (eigene_gesten and macht_gesten(i))]
    for k in dazu:
        try:
            alle.append((k, Gio.DesktopAppInfo.new(k + ".desktop")))
        except TypeError:       # inzwischen deinstalliert
            pass
    for name, i in alle:
        try:
            i.launch([], None)
        except GLib.Error as e:
            print(f"rastona: Autostart {name}: {e.message}")
