"""Prüft Webseiten als Programme ohne Bildschirm, ohne Netz und ohne Browser."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import holen, webseiten as web  # noqa: E402
from rastona.programme import Programme, starter  # noqa: E402

FUCHS = {"id": "firefox", "name": "Firefox", "art": "fuchs", "befehl": ["firefox"]}
CHROM = {"id": "chromium", "name": "Chromium", "art": "chrom", "befehl": ["/usr/bin/chromium"]}


class Heim(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        p = mock.patch.dict(os.environ, {"HOME": o.name, "XDG_CONFIG_HOME": f"{o.name}/c", "XDG_CACHE_HOME": f"{o.name}/k", "XDG_DATA_HOME": f"{o.name}/d"})
        p.start()
        self.addCleanup(p.stop)


class Adressen(unittest.TestCase):
    def test_ergaenzt(self):
        for ein, aus in (("wikipedia.org", "https://wikipedia.org/"), (" HTTP://Nas.local:8080/a%20b?x=ä ", "http://nas.local:8080/a%20b?x=%C3%A4"), ("a.de/x#y", "https://a.de/x#y")):
            self.assertEqual(web.pruefe(ein), aus)

    def test_weist_ab(self):
        for a in ("", "file:///etc/passwd", "javascript:alert(1)", "https://ich:geheim@a.de/", "zwei worte", "https://", "a.de\nExec=x"):
            with self.assertRaises(ValueError, msg=a):
                web.pruefe(a)

    def test_erkennt_adressen_in_der_suche(self):
        for a in ("youtube.com", "https://a.de/x", "192.168.1.5:8123", "localhost:80/x", "müller.de"):
            self.assertTrue(web.ist_adresse(a), a)
        for a in ("firefox", "3.5", "12.5+3", "guten tag.", "file:///x", "", "z. B."):
            self.assertFalse(web.ist_adresse(a), a)

    def test_vorschlaege(self):
        for v in json.loads((web.DATEN / "webseiten.json").read_text("utf-8")):
            self.assertEqual(web.pruefe(v["adresse"]), v["adresse"])

    def test_fensterinstanz(self):
        for a, i in (("https://web.whatsapp.com/", "web.whatsapp.com"), ("http://localhost:8099/unter/?a=1", "localhost__unter"), ("https://www.deepl.com/translator", "www.deepl.com__translator")):
            self.assertEqual(web.fensterinstanz(a), i)


class Liste(Heim):
    def test_anlegen_aendern_entfernen(self):
        a = web.merke("Mein Wiki", "wiki.de")
        b = web.merke("Mein Wiki", "wiki.de/zwei", getrennt=True)
        self.assertEqual((a, b), ("mein-wiki", "mein-wiki-2"))
        web.merke("Wiki", "wiki.de", id=a)
        self.assertEqual([s["name"] for s in web.liste()], ["Wiki", "Mein Wiki"])
        o = self.o / "k/rastona/daten/applications"
        self.assertEqual(len(list(o.glob("*.desktop"))), 2)
        self.assertTrue(web.entferne(b))
        self.assertEqual([p.name for p in o.glob("*.desktop")], ["rastona-web-mein-wiki.desktop"])

    def test_liegengebliebenes_profil_gehoert_keiner_neuen_seite(self):
        (web.ablage() / "wiki").mkdir(parents=True)
        self.assertEqual(web.merke("Wiki", "wiki.de"), "wiki-2")

    def test_beschaedigte_datei(self):
        web.datei().parent.mkdir(parents=True)
        for text in ("{", "[]", '{"seiten": 3}', '{"seiten": [1, {"id": "../x", "adresse": "a.de"}, {"id": "a", "adresse": "file:///x"}, {"id": "b", "adresse": "b.de", "bild": "../../x.png", "name": 3}]}'):
            web.datei().write_text(text)
            self.assertEqual(web.liste(), [], text)

    def test_starter_nimmt_nichts_fremdes_auf(self):
        id = web.merke("Böse\nExec=xterm \\n", "a.de")
        p = self.o / f"k/rastona/daten/applications/rastona-web-{id}.desktop"
        self.assertEqual(sum(z.startswith("Exec=") for z in p.read_text("utf-8").splitlines()), 1)

    def test_fenster_finden_ihr_programm(self):
        eins, zwei = web.merke("Post", "post.de/a"), web.merke("Post zwei", "post.de/a", getrennt=True)
        with mock.patch("rastona.programme.Gio.AppInfo.get_all", return_value=[]):
            p = Programme()
        o = self.o / "k/rastona/daten/applications"
        alle = [mock.Mock(wraps=starter(f)) for f in sorted(o.glob("*.desktop"))]
        for i, f in zip(alle, sorted(o.glob("*.desktop"))):
            i.get_id.return_value = f.name
        with mock.patch("rastona.programme.Gio.AppInfo.get_all", return_value=alle), mock.patch("rastona.programme.Gio.DesktopAppInfo", mock.Mock):
            p.lies()
        for klasse, instanz, wer in (("Chromium", "post.de__a", eins), ("rastona-web-" + zwei, "post.de__a", zwei), ("rastona-web-" + eins, "Navigator", eins)):
            self.assertEqual(p.zu_fenster({"gtk": "", "klasse": klasse, "instanz": instanz, "nr": 1}), "rastona-web-" + wer)
        self.assertEqual(p.zu_fenster({"gtk": "", "klasse": "Chromium", "instanz": "chromium", "nr": 1}), "klasse:Chromium")


class Browser(Heim):
    def test_befehl_ohne_platzhalter(self):
        self.assertEqual(web.befehl("env A=1 /usr/bin/firefox %u"), ["env", "A=1", "/usr/bin/firefox"])
        self.assertEqual(web.befehl("/usr/bin/flatpak run --command=firefox --file-forwarding org.mozilla.firefox @@u %u @@"),
                         ["/usr/bin/flatpak", "run", "--command=firefox", "org.mozilla.firefox"])

    def test_art(self):
        for k, a in (("firefox-esr", "fuchs"), ("io.gitlab.librewolf-community", "fuchs"), ("brave-browser", "chrom"), ("com.google.Chrome", "chrom"), ("org.gnome.Epiphany", "")):
            self.assertEqual(web.art(k, []), a, k)

    def test_heimat(self):
        h = Path.home()
        self.assertEqual(web.heimat("x", ["/usr/bin/flatpak", "run", "--branch=stable", "org.mozilla.firefox"]), h / ".var/app/org.mozilla.firefox/rastona-webseiten")
        self.assertEqual(web.heimat("firefox_firefox", ["env", "B=/var/lib/snapd/desktop/applications/firefox_firefox.desktop", "/snap/bin/firefox"]), h / "snap/firefox/common/rastona-webseiten")
        self.assertEqual(web.heimat("x", ["/gibt/es/nicht"]), web.ablage())
        skript = self.o / "chromium"
        skript.write_text("#!/bin/sh\nexec /snap/bin/chromium \"$@\"\n")
        self.assertEqual(web.heimat("x", [str(skript)]), h / "snap/chromium/common/rastona-webseiten")

    def test_startbefehl(self):
        s = {"id": "wiki", "adresse": "https://wiki.de/", "browser": "", "getrennt": False}
        c, o = web.startbefehl(s, CHROM)
        self.assertEqual((c, o), (["/usr/bin/chromium", "--app=https://wiki.de/"], None))
        c, o = web.startbefehl({**s, "getrennt": True}, CHROM)
        self.assertIn(f"--user-data-dir={o}", c)
        self.assertIn("--class=rastona-web-wiki", c)
        c, o = web.startbefehl(s, FUCHS)
        self.assertEqual(c[:3], ["firefox", "--profile", str(o)])
        web.richte_fuchs_ein(o)
        self.assertIn('stylesheets", true)', (o / "user.js").read_text())
        self.assertEqual(o.stat().st_mode & 0o777, 0o700)

    def test_wahl(self):
        self.assertEqual(web.waehle({"browser": "chromium"}, [FUCHS, CHROM]), CHROM)
        self.assertEqual(web.waehle({"browser": "weg"}, [FUCHS, CHROM]), FUCHS)
        self.assertIsNone(web.waehle({"browser": ""}, []))


class Erkunden(unittest.TestCase):
    def setUp(self):
        orte = {"router.fremd.example": "192.168.1.1"}

        def finde(name, *_a, **_b):         # ohne echtes Netz
            if name in orte:
                return [(2, 1, 6, "", (orte[name], 443))]
            raise OSError
        p = mock.patch.object(holen.socket, "getaddrinfo", finde)
        p.start()
        self.addCleanup(p.stop)

    def test_fremde_seite_spricht_das_heimnetz_nicht_an(self):
        bilder = "".join(f'<link rel="icon" href="{a}/x.png">' for a in ("http://192.168.1.1", "http://localhost:631", "https://nas", "https://[::1]", "https://router.fremd.example", "https://bilder.example"))
        e = web.erkunde("beispiel.de", self.netz({"https://beispiel.de/": bilder}))
        self.assertEqual(sorted(e["bilder"]), ["https://beispiel.de/favicon.ico", "https://bilder.example/x.png"])
        e = web.erkunde("192.168.1.5", self.netz({"https://192.168.1.5/": bilder}))
        self.assertIn("http://192.168.1.1/x.png", e["bilder"], "zuhause bleibt alles, wie es war")
        with mock.patch.object(holen.urllib.request.OpenerDirector, "open", side_effect=AssertionError("nicht abrufen")):
            for a in ("https://192.168.1.1/a.png", "https://router.fremd.example/a.png"):
                with self.assertRaises(holen.Fehler):
                    holen.abruf(a, nur_draussen=True)

    def netz(self, seiten):
        self.gefragt = []

        def abruf(a, *_, **__):
            self.gefragt.append(a)
            if a not in seiten:
                raise holen.Fehler("nichts da")
            wert = seiten[a]
            return (wert[0].encode(), wert[1]) if isinstance(wert, tuple) else (wert.encode(), a)
        return abruf

    def test_name_und_bild(self):
        e = web.erkunde("beispiel.de", self.netz({"https://beispiel.de/": ("""<title>Startseite – Beispiel</title><link rel="icon" href="k.ico" sizes="16x16">
            <link rel="apple-touch-icon" href="/g.png"><link rel="mask-icon" href="/m.svg"><link rel=icon href="file:///etc/passwd" sizes="192x192">""", "https://www.beispiel.de/")}))
        self.assertEqual((e["adresse"], e["name"], e["da"]), ("https://www.beispiel.de/", "Beispiel", True))
        self.assertEqual(e["bilder"], ["https://www.beispiel.de/g.png", "https://www.beispiel.de/k.ico", "https://www.beispiel.de/favicon.ico"])

    def test_manifest(self):
        e = web.erkunde("a.de/x", self.netz({"https://a.de/x": '<link rel="manifest" href="m.json"><meta property="og:site_name" content="Laden">',
                                             "https://a.de/m.json": '{"icons": [{"src": "b.png", "sizes": "192x192"}, {"src": "c.png", "sizes": "512x512", "purpose": "monochrome"}, 3]}'}))
        self.assertEqual((e["name"], e["bilder"][0]), ("Laden", "https://a.de/b.png"))
        self.assertNotIn("https://a.de/c.png", e["bilder"])

    def test_umleitung_zur_anmeldung_bleibt_aussen_vor(self):
        e = web.erkunde("post.de", self.netz({"https://post.de/": ("<title>Anmelden</title>", "https://konto.post.de/login?token=1")}))
        self.assertEqual((e["adresse"], e["name"]), ("https://post.de/", "Post"))

    def test_heimnetz_ohne_https(self):
        e = web.erkunde("192.168.1.5:8123", self.netz({"http://192.168.1.5:8123/": "<title>Haus</title>"}))
        self.assertEqual((e["adresse"], e["name"], e["da"]), ("http://192.168.1.5:8123/", "Haus", True))
        web.erkunde("fremd.de", self.netz({}))
        self.assertEqual(self.gefragt, ["https://fremd.de/"])

    def test_antwortet_nicht(self):
        e = web.erkunde("weg.co.uk", self.netz({}))
        self.assertEqual((e["name"], e["da"], e["bilder"]), ("Weg", False, []))


class Bild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtGui import QGuiApplication
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def test_malen(self):
        from PyQt6.QtCore import QBuffer, QIODevice
        from PyQt6.QtGui import QColor, QImage

        def png(g, farbe):
            b, p = QImage(g, g, QImage.Format.Format_ARGB32), QBuffer()
            b.fill(QColor(farbe))
            p.open(QIODevice.OpenModeFlag.WriteOnly)
            b.save(p, "PNG")
            return bytes(p.data())
        gross = web.male(png(180, "#ff0000"))
        self.assertEqual((gross.width(), gross.pixelColor(96, 96).name(), gross.pixelColor(9, 9).alpha()), (192, "#ff0000", 0))
        klein = web.male(png(16, "#ff0000"))
        self.assertEqual((klein.pixelColor(96, 96).name(), klein.pixelColor(96, 20).name()), ("#ff0000", "#ffffff"))
        svg = web.male(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="5" fill="#00ff00"/></svg>')
        self.assertEqual(svg.pixelColor(96, 96).name(), "#00ff00")
        for kaputt in (b"", b"<html>404</html>", b"\x89PNG\r\n\x1a\nkaputt"):
            self.assertIsNone(web.male(kaputt))


if __name__ == "__main__":
    unittest.main()
