"""Wer von Cinnamon, Plasma oder GNOME kommt, behält seine angehefteten Programme und das Thunderbird mit seinem Postfach."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from rastona import flatpak, mitnehmen

WURZEL = Path(__file__).resolve().parent.parent
MAIL = "Categories=Network;Email;\nMimeType=x-scheme-handler/mailto;message/rfc822;\n"
PAKETE = {"brave-browser": "", "thunderbird": MAIL + "StartupWMClass=thunderbird-esr\n", "rastona-dateien": "", "rastona-terminal": "", "org.keepassxc.KeePassXC": "", "steam": "", "nemo": "", "org.gnome.Terminal": ""}
FLATPAKS = {"org.mozilla.thunderbird": MAIL + "StartupWMClass=thunderbird\n", "org.kde.kate": "", "md.obsidian.Obsidian": "", "com.brave.Browser": "StartupWMClass=brave-browser\n",
            "com.brave.Browser.flextop.brave-abc-Default": "StartupWMClass=crx_abc\n"}
CINNAMON = ["nemo.desktop", "brave-browser.desktop", "org.gnome.Terminal.desktop", "org.kde.kate.desktop:flatpak", "steam.desktop", "org.mozilla.thunderbird.desktop:flatpak", "org.keepassxc.KeePassXC.desktop",
            "com.brave.Browser.flextop.brave-abc-Default.desktop:flatpak", "md.obsidian.Obsidian.desktop:flatpak", "gibt.es.nicht.desktop"]
# Gio merkt sich beim ersten Aufruf, wo Programme liegen; deshalb läuft jede Probe in einem eigenen Vorgang.
KOPF = """import json, sys
sys.path.insert(0, sys.argv[1])
from rastona import mitnehmen, programme
from rastona.einstellungen import Einstellungen
p, e = programme.Programme(), Einstellungen()
mail = lambda: mitnehmen.standard("x-scheme-handler/mailto")
"""


class Mitnehmen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.h = Path(t.name)
        for menge, zusatz in ((PAKETE, ""), (FLATPAKS, "X-Flatpak={}\n")):
            for k, mehr in menge.items():
                app = ".".join(k.split(".")[:3])
                self.lege(f"daten/applications/{k}.desktop", f"[Desktop Entry]\nType=Application\nName={k}\nExec=true %u\n{mehr}{zusatz.format(app)}")
        self.lege("daten/applications/mimeapps.list", "[Default Applications]\nx-scheme-handler/mailto=thunderbird.desktop\n")

    def lege(self, wo, was):
        p = self.h / wo
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(was if isinstance(was, str) else json.dumps(was), "utf-8")

    def cinnamon(self, liste=CINNAMON):
        self.lege(".config/cinnamon/spices/grouped-window-list@cinnamon.org/2.json", {"pinned-apps": {"type": "generic", "default": ["firefox.desktop"], "value": liste}})

    def lauf(self, code):
        u = {"HOME": str(self.h), "PATH": os.environ["PATH"], "XDG_DATA_DIRS": str(self.h / "daten"), "XDG_CURRENT_DESKTOP": "Rastona:GTK", "GSETTINGS_BACKEND": "memory", "LANG": "C.UTF-8", "RASTONA_SPRACHE": "de"}
        r = subprocess.run([sys.executable, "-c", KOPF + code, str(WURZEL)], env=u, cwd=self.h, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.splitlines()[-1])

    def test_bestehendes_konto(self):
        """Der gemeldete Fall: Rastona hatte das leere Thunderbird angeheftet, vier Programme fehlten."""
        self.cinnamon()
        alt = ["brave-browser", "rastona-dateien", "thunderbird", "rastona-terminal", "org.keepassxc.KeePassXC"]
        self.lege(".config/rastona/einstellungen.json", {"skin": "lichtkante", "leiste": alt, "kacheln": ["thunderbird", "steam"], "dateien": True, "terminal": True})
        neu, vorher, leiste, kacheln, nochmal = self.lauf("""
neu, vorher = mitnehmen.uebernimm(e, p)
e.speichern()
print(json.dumps([neu, vorher, e["leiste"], e["kacheln"], mitnehmen.uebernimm(e, p)[0]]))""")
        m = self.lauf("print(json.dumps(mail()))")
        danach = self.lauf(f"mitnehmen.zurueck(e, {vorher!r}); print(json.dumps(e['leiste']))")
        m2 = self.lauf("print(json.dumps(mail()))")
        self.assertEqual(leiste, ["brave-browser", "rastona-dateien", "org.mozilla.thunderbird", "rastona-terminal", "org.keepassxc.KeePassXC", "org.kde.kate", "steam",
                                  "com.brave.Browser.flextop.brave-abc-Default", "md.obsidian.Obsidian"])
        self.assertEqual(neu, ["org.mozilla.thunderbird", "org.kde.kate", "steam", "com.brave.Browser.flextop.brave-abc-Default", "md.obsidian.Obsidian"])
        self.assertEqual(kacheln, ["org.mozilla.thunderbird", "steam"])
        self.assertEqual((m, nochmal), ("org.mozilla.thunderbird.desktop", []))
        self.assertEqual((danach, m2), (alt, "thunderbird.desktop"))

    def test_neues_konto(self):
        self.cinnamon()
        leiste, gemerkt = self.lauf("mitnehmen.uebernimm(e, p); e.speichern(); print(json.dumps([e['leiste'], Einstellungen()['mitgenommen']]))")
        self.assertEqual(leiste[:3], ["rastona-dateien", "brave-browser", "rastona-terminal"])
        self.assertEqual((len(leiste), gemerkt), (9, True))

    def test_ohne_andere_oberflaeche_bleibt_alles(self):
        self.assertEqual(self.lauf("print(json.dumps([mitnehmen.uebernimm(e, p)[0], e['leiste'], mail()]))"), [[], None, "thunderbird.desktop"])

    def test_kaputte_dateien(self):
        for was in ("{", "[]", '{"pinned-apps": 3}', '{"pinned-apps": {"value": [1, null, "steam.desktop"]}}'):
            self.lege(".config/cinnamon/spices/grouped-window-list@cinnamon.org/2.json", was)
            leiste = self.lauf("mitnehmen.uebernimm(e, p); print(json.dumps(e['leiste']))")
            self.assertEqual(leiste, ["steam", "rastona-dateien"] if "steam" in was else None)

    def test_plasma(self):
        self.lege(".config/plasma-org.kde.plasma.desktop-appletsrc", "[Containments][2][Applets][5][Configuration][General]\nlaunchers=applications:steam.desktop,preferred://browser,applications:org.kde.kate.desktop\n")
        self.assertEqual(self.lauf("mitnehmen.uebernimm(e, p); print(json.dumps(e['leiste']))"), ["steam", "org.kde.kate", "rastona-dateien"])

    def test_fenster_zum_richtigen_paket(self):
        def f(klasse, app):
            return {"klasse": klasse, "instanz": klasse, "gtk": "", "nr": 1, "flatpak": app}
        faelle = [("thunderbird", "org.mozilla.thunderbird", "org.mozilla.thunderbird"), ("thunderbird-esr", "", "thunderbird"), ("thunderbird", "", "thunderbird"), ("thunderbird-esr", "org.mozilla.thunderbird", "org.mozilla.thunderbird"),
                  ("brave-browser", "", "brave-browser"), ("brave-browser", "com.brave.Browser", "com.brave.Browser"), ("crx_abc", "com.brave.Browser", "com.brave.Browser.flextop.brave-abc-Default"),
                  ("seltsam", "org.kde.kate", "org.kde.kate"), ("seltsam", "", "klasse:seltsam"), ("steam", None, "steam")]
        ist = self.lauf(f"print(json.dumps([p.zu_fenster(f) for f in {[f(k, a) for k, a, _ in faelle]!r}]))")
        self.assertEqual(ist, [s for *_, s in faelle])

    def test_doppelte_erkennbar_und_angeheftete_zuerst(self):
        namen, a, b = self.lauf("""print(json.dumps([[p.zeile(k)["name"] for k in ("thunderbird", "org.mozilla.thunderbird", "org.kde.kate")],
            p.suche("mozilla", ["org.mozilla.thunderbird"])[0]["id"], [z["id"] for z in p.suche("brave", ["com.brave.Browser"])][0]]))""")
        self.assertEqual(namen, ["thunderbird", "org.mozilla.thunderbird (Flatpak)", "org.kde.kate"])
        self.assertEqual(a, "org.mozilla.thunderbird")


class Herkunft(unittest.TestCase):
    def test_kennung(self):
        with tempfile.TemporaryDirectory() as t:
            for pid, gruppe in (("1", "0::/user.slice/user@1000.service/app.slice/app-flatpak-org.mozilla.thunderbird-4711.scope\n"), ("2", "0::/user.slice/session-2.scope\n"),
                                ("3", "0::/app.slice/app-flatpak-de.x\\x2dy.Z-5.scope\n"), ("4", "0::/\n")):
                (Path(t) / pid / "root").mkdir(parents=True)
                (Path(t) / pid / "cgroup").write_text(gruppe)
            (Path(t) / "4/root/.flatpak-info").write_text("[Application]\nname=org.kde.kate\n")
            self.assertEqual([flatpak.kennung(n, t) for n in (1, 2, 3, 4, 5, 0)], ["org.mozilla.thunderbird", "", "de.x-y.Z", "org.kde.kate", None, None])

    def test_rein(self):
        self.assertEqual([mitnehmen.rein(k) for k in ("org.kde.kate.desktop:flatpak", "applications:a.desktop", "x", "/a/b.desktop")], ["org.kde.kate", "a", "x", "b"])
