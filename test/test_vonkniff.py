"""Der Umzug von „Kniff“ zu „Rastona“: Nichts Gespeichertes darf verloren gehen."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rastona import einstellungen, server, vonkniff

WURZEL = Path(__file__).resolve().parent.parent


class Umzug(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.h = Path(t.name)
        u = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        p = mock.patch.dict(os.environ, {**u, "HOME": t.name}, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def lege(self, wo, was):
        p = self.h / wo
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(was if isinstance(was, str) else json.dumps(was), "utf-8")
        return p

    def test_alles_zieht_um(self):
        alt = {"skin": "ampel", "leiste": ["kniff-dateien", "firefox", "kniff-web-mein-wiki", "org.kniff-dateien.x"], "anpassungen": {"ampel": {"startzeichen": "kniff"}},
               "tasten": {"super+b": "befehl:kniff tue links"}, "system": {"kniff.erweitert": True, "autostart.aus": ["kniff-handy.desktop"]}}
        self.lege(".config/kniff/einstellungen.json", alt)
        self.lege(".config/kniff/arbeitsplaetze.json", [{"id": "platz--web", "sitzung": "kniff-web-a1b2c3", "uri": "kniff:start"}])
        self.lege(".config/kniff/eigenes/fenster.xml", '<application class="kniff-dateien"/><application class="kniff"/><!-- kniff-Regel -->')
        self.lege(".config/kniff/skins/eigen.json", {"id": "eigen", "startzeichen": "kniff"})
        self.lege(".config/kniff-mimeapps.list", "[Default Applications]\ninode/directory=kniff-dateien.desktop;nemo.desktop\n")
        self.lege(".config/dconf/kniff", "db")
        self.lege(".config/user-dirs.dirs", 'XDG_DESKTOP_DIR="$HOME/Schreibtisch"\n')
        web = self.lege("Schreibtisch/web.desktop", "[Desktop Entry]\nExec=/usr/bin/kniff terminal --server %k\nIcon=kniff-terminal\nX-Kniff-Adresse=ich@web\n")
        fremd = self.lege("Schreibtisch/fremd.desktop", "[Desktop Entry]\nExec=/opt/kniffel/start\nName=Kniffel\n")
        web.chmod(0o700)
        self.lege(".local/share/kniff/windows/kniff-fertig", "ja")
        self.lege(".var/app/org.mozilla.firefox/kniff-webseiten/a/user.js", "x")
        self.lege(".cache/kniff/daten/applications/kniff-web-mein-wiki.desktop", "x")
        self.assertTrue(vonkniff.noetig())
        self.assertTrue(vonkniff.zieh_um())
        self.assertFalse(vonkniff.noetig())
        self.assertFalse(vonkniff.zieh_um())
        c = self.h / ".config"
        for o in (".config", ".local/share", ".cache"):
            self.assertEqual(os.readlink(self.h / o / "kniff"), "rastona")
        e = einstellungen.Einstellungen()
        self.assertEqual((e["skin"], e["leiste"]), ("ampel", ["rastona-dateien", "firefox", "rastona-web-mein-wiki", "org.kniff-dateien.x"]))
        self.assertEqual(e["system"], {"rastona.erweitert": True, "autostart.aus": ["rastona-handy.desktop"]})
        self.assertEqual(e["anpassungen"], {"ampel": {"startzeichen": "kniff"}})
        self.assertEqual(e["tasten"], alt["tasten"])        # Eigene Befehle bleiben; „kniff“ gibt es als Befehl weiter.
        self.assertEqual(json.loads((c / "rastona/arbeitsplaetze.json").read_text()), [{"id": "platz--web", "sitzung": "kniff-web-a1b2c3", "uri": "rastona:start"}])
        self.assertEqual((c / "rastona/eigenes/fenster.xml").read_text(), '<application class="rastona-dateien"/><application class="rastona"/><!-- kniff-Regel -->')
        self.assertIn("=rastona-dateien.desktop;nemo", (c / "rastona-mimeapps.list").read_text())
        self.assertEqual((c / "dconf/rastona").read_text(), "db")
        self.assertEqual(web.read_text(), "[Desktop Entry]\nExec=/usr/bin/rastona terminal --server %k\nIcon=rastona-terminal\nX-Rastona-Adresse=ich@web\n")
        self.assertEqual(web.stat().st_mode & 0o777, 0o700)
        self.assertIn("/opt/kniffel/start", fremd.read_text())
        self.assertTrue((self.h / ".local/share/rastona/windows/rastona-fertig").exists())
        self.assertTrue((self.h / ".var/app/org.mozilla.firefox/rastona-webseiten/a/user.js").exists())
        self.assertEqual(json.loads((self.h / ".local/share/rastona/stand-von-kniff/einstellungen/einstellungen.json").read_text()), alt)
        self.assertTrue(vonkniff.frisch())
        self.assertTrue(vonkniff.frisch(gesagt=True))
        self.assertFalse(vonkniff.frisch())

    def test_ohne_kniff_geschieht_nichts(self):
        self.lege(".config/rastona/einstellungen.json", {})
        self.assertFalse(vonkniff.zieh_um())
        self.assertEqual([p.name for p in (self.h / ".config").iterdir()], ["rastona"])

    def test_unterbrochen(self):
        """Nach dem Umbenennen abgeschossen: Der nächste Aufruf macht weiter."""
        self.lege(".config/kniff/einstellungen.json", {"leiste": ["kniff-dateien"]})
        with mock.patch.object(vonkniff, "ersetze_text", side_effect=OSError("weg")):
            self.assertFalse(vonkniff.zieh_um())
        self.assertTrue(vonkniff.noetig())
        self.assertTrue(vonkniff.zieh_um())
        self.assertIn("rastona-dateien", (self.h / ".config/rastona/einstellungen.json").read_text())

    def test_nichts_ueberschreiben(self):
        self.lege(".config/kniff/einstellungen.json", {"skin": "glas"})
        self.lege(".config/rastona/einstellungen.json", {"skin": "ampel"})
        vonkniff.zieh_um()
        self.assertEqual(json.loads((self.h / ".config/rastona/einstellungen.json").read_text()), {"skin": "ampel"})
        self.assertEqual(json.loads((self.h / ".config/kniff/einstellungen.json").read_text()), {"skin": "glas"})

        self.assertEqual(vonkniff.frisch(), "daneben")      # nie „alle noch da“ behaupten
        self.assertFalse((self.h / ".config/kniff" / vonkniff.MARKE).exists())
        self.assertFalse(vonkniff.noetig())

    def test_unkopierbares_haelt_nicht_auf(self):
        self.lege(".config/kniff/einstellungen.json", {"skin": "ampel"})
        os.mkfifo(self.h / ".config/kniff/rohr")
        self.lege(".config/kniff/geheim", "x").chmod(0)
        self.lege(".config/kniff/zu/x", "x").parent.chmod(0)
        self.addCleanup((self.h / ".config/rastona/zu").chmod, 0o700)
        self.assertTrue(vonkniff.zieh_um())
        self.assertEqual(einstellungen.Einstellungen()["skin"], "ampel")
        self.assertTrue((self.h / ".config/rastona/geheim").exists())
        self.assertTrue((self.h / ".local/share/rastona/stand-von-kniff/einstellungen/einstellungen.json").exists())
        self.assertEqual(vonkniff.frisch(), "neu")

    def test_abbruch_vor_dem_verweis(self):
        self.lege(".config/kniff/einstellungen.json", {"leiste": ["kniff-dateien"]})
        self.lege(".config/dconf/kniff", "db")
        self.lege(".local/share/kniff/x", "x")
        for nr in range(1, 3):
            with self.subTest(nr=nr), mock.patch.object(Path, "symlink_to", side_effect=OSError("weg")):
                self.assertFalse(vonkniff.zieh_um())
                self.assertTrue(vonkniff.noetig())
        self.assertTrue(vonkniff.zieh_um())
        self.assertEqual((self.h / ".config/dconf/rastona").read_text(), "db")
        for o in (".config", ".local/share"):
            self.assertEqual(os.readlink(self.h / o / "kniff"), "rastona")

    def test_kaputte_datei_bleibt(self):
        self.lege(".config/kniff/einstellungen.json", "{kaputt")
        self.assertTrue(vonkniff.zieh_um())
        self.assertEqual((self.h / ".config/rastona/einstellungen.json").read_text(), "{kaputt")

    def test_alte_dateien_laden(self):
        """Gesicherte Einstellungen, Skins und Serverdateien von früher gelten weiter."""
        d = self.lege("alt.json", {"skin": "ampel", "leiste": ["kniff-terminal"], "system": {"kniff.erweitert": True}})
        neu = einstellungen.lies_sicherung(d)
        self.assertEqual((neu["leiste"], neu["system"]), (["rastona-terminal"], {"rastona.erweitert": True}))
        s = server.lies_datei(self.lege("web.desktop", "[Desktop Entry]\nExec=/usr/bin/kniff terminal --server %k\nX-Kniff-Adresse=ich@web\nX-Kniff-Farbe=\nX-Kniff-Kennung=web\n"))
        self.assertEqual((s["id"], s["nutzer"] if "nutzer" in s else "ich"), ("web", "ich"))


class Paket(unittest.TestCase):
    def test_alter_name_nur_wo_noetig(self):
        """Der alte Name darf nur stehen, wo ihn der Übergang braucht."""
        darf = {"rastona/vonkniff.py", "rastona/__init__.py", "paket/von-kniff", "paket/kniff.desktop"}
        for p in [*(WURZEL / "rastona/qml").rglob("*.qml"), *(WURZEL / "rastona/daten").rglob("*.json")]:
            t = p.read_text("utf-8").replace("kniff-passwort", "").replace("kniff-rettung", "").replace("mcullmann/kniff", "").replace('"kniff": "Rastona"', "").replace('"vor": "kniff"', "").replace('"startzeichen": "kniff"', "")
            if str(p.relative_to(WURZEL)) not in darf:
                self.assertNotIn("kniff", t.lower(), p)


if __name__ == "__main__":
    unittest.main()
