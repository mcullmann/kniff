"""Tasten, Fensterregeln, Automatik und Sichern, soweit es ohne Bildschirm geht."""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import design, einstellungen, regeln, schirme, skins, tasten  # noqa: E402

try:
    from rastona import fenster, regelung, sitzung, werkstatt
except ImportError:
    fenster = regelung = sitzung = werkstatt = None
SKIN = skins.fertig(skins.lade_skins()[-1], {})
KATALOG = json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8"))
OPTIONEN = {o["id"]: o for s in KATALOG for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o}


class Tasten(unittest.TestCase):
    def test_schreibweise(self):
        self.assertEqual(tasten.pruefe_kombi("Umschalt+Win+K"), "Win+Umschalt+k")
        self.assertEqual(tasten.pruefe_kombi("F8"), "F8")
        for k in ("k", "Umschalt+k", "Win", "Win+Win+k", "Alt+F4", "Alt+Tab", "", "Win+", "Win+a b", None, 3):
            with self.assertRaises(ValueError, msg=k):
                tasten.pruefe_kombi(k)

    def test_vorgabe_ist_gueltig(self):
        self.assertEqual(tasten.gueltige(tasten.VORGABE), tasten.VORGABE)

    def test_plan_und_abweichung_heben_sich_auf(self):
        eigen = {"Win+Left": "", "Win+b": "befehl:true", "Win+j": "links"}
        plan = tasten.plan(eigen)
        self.assertNotIn("Win+Left", plan)
        self.assertEqual(plan["Win+j"], "links")
        self.assertEqual(tasten.abweichung(plan), eigen)
        self.assertEqual(tasten.abweichung(tasten.plan({})), {})

    def test_kaputtes_faellt_weg(self):
        self.assertEqual(tasten.gueltige({"Win+b": "gibt-es-nicht", "x": "links", "Win+c": "befehl: ", "Win+d": "befehl:a\nb", "Win+f": 5}), {})

    def test_programmkennung_mit_und_ohne_endung(self):
        self.assertEqual(tasten.pruefe_aktion("start:firefox.desktop"), "start:firefox")

    def test_tipps_folgen_der_belegung(self):
        self.assertEqual(tasten.tipptasten(tasten.plan({"Win+Left": "", "Win+j": "links"}))["links"], ["Win", "J"])


class Regeln(unittest.TestCase):
    def test_pruefung(self):
        self.assertEqual(regeln.regel({"klasse": "x"}), regeln.VORGABE | {"klasse": "x"})
        for r in ({}, None, {"klasse": "x", "lage": "dach"}, {"klasse": "x", "deckkraft": 5}, {"klasse": "x", "rahmen": 1}, {"klasse": "x\n"}, {"klasse": "x", "flaeche": 12}):
            self.assertIsNone(regeln.regel(r), r)

    def test_platzhalter(self):
        r = regeln.regel({"klasse": "Fire*", "titel": "a?c (1)"})
        self.assertTrue(regeln.passt(r, "firefox", "ABC (1)"))
        self.assertFalse(regeln.passt(r, "firefox", "ABC 1"))

    def test_openbox_bleibt_lesbar(self):
        boese = regeln.regel({"klasse": 'a"><b>&', "titel": "<x>", "rahmen": False, "flaeche": 3, "ebene": "vorn", "lage": "voll"})
        b = ET.fromstring(regeln.openbox([boese]))
        self.assertEqual((b.get("class"), b.get("title"), b.findtext("desktop"), b.findtext("layer")), ('a"><b>&', "<x>", "3", "above"))

    def test_picom_trifft_dieselben_fenster(self):
        """Sonderzeichen im Titel dürfen eine Regel nie auf mehr Programme ausdehnen."""
        titel = 'a"b\\c (1) [x]+*'
        regel = regeln.picom([regeln.regel({"klasse": "XTerm", "titel": titel, "deckkraft": 50})])[0]
        klasse, name = re.findall(r"~\?= '([^']*)'", regel)
        self.assertRegex('a"b\\c (1) [x]+ und mehr', name)
        self.assertNotRegex("a.b.c 1", name)
        self.assertTrue(regel.startswith("50:class_g"))

    def test_automatik(self):
        self.assertEqual(regeln.automatik({"wann": "uhrzeit", "um": "23:59", "was": "links", "nach": 5}), {"wann": "uhrzeit", "um": "23:59", "was": "links", "nach": 5, "an": True})
        for a in ({}, {"wann": "nie"}, {"wann": "uhrzeit", "um": "24:00"}, {"wann": "sperren", "was": "quatsch"}):
            self.assertIsNone(regeln.automatik(a), a)

    def test_jedes_ereignis_wird_ausgeloest(self):
        code = "".join((WURZEL / f"rastona/{d}.py").read_text("utf-8") for d in ("shell", "regelung", "werkstatt", "spielmodus"))
        for e in regeln.EREIGNISSE:
            self.assertRegex(code, rf'"{e}"', e)


class Einrichtung(unittest.TestCase):
    """Jede Wahl unter „Fenster“ muss gültige Dateien für Openbox und picom ergeben."""
    def tearDown(self):
        design.waehle({}, [])

    def test_alle_werte(self):
        s = SKIN
        schalter = [(k, w) for k, o in OPTIONEN.items() if k.startswith(("fenster.", "schrift.", "flaeche.", "bild."))
                    for w in ([True, False] if o["art"] == "schalter" else [o["von"], o["bis"]] if o["art"] == "regler" else [w[0] for w in o["werte"]] if isinstance(o.get("werte"), list) else ['<&"\'>'])]
        self.assertGreater(len(schalter), 60)
        for k, w in schalter:
            design.waehle({k: w}, [])
            ET.fromstring(design.openbox_regeln("Ubuntu"))
            for glx in (True, False):
                self.pruefe_picom(design.picom(s, 1, glx), (k, w))

    def pruefe_picom(self, text, was):
        self.assertEqual(text.count("["), text.count("]"), was)
        for z in filter(None, text.splitlines()):
            self.assertTrue(re.match(r"[\w-]+ = .*;$|\w+:$|\w+ = $|[{}\s]", z), (was, z))

    def test_sperrbildschirm_scheint_nie_durch(self):
        """Weder „Deckkraft dahinter“ noch eine Fensterregel noch das Einblenden darf Fenster hinter der Sperre zeigen."""
        s = skins.fertig(skins.lade_skins()[-1], {"ruhedeckkraft": 50, "ruhedunkel": 30, "blende": 300})
        design.waehle({}, [regeln.regel({"klasse": "*", "deckkraft": 40})])
        text = design.picom(s)
        self.assertIn("i3lock", re.search("focus-exclude = (.*);", text)[1])
        self.assertIn("i3lock", re.search("fade-exclude = (.*);", text)[1])
        self.assertTrue(re.search(r'opacity-rule = \[ "(.*?)"', text)[1].startswith("100:class_g = 'i3lock'"))


class Sichern(unittest.TestCase):
    def test_hin_und_zurueck(self):
        with tempfile.TemporaryDirectory() as o:
            e = einstellungen.Einstellungen(f"{o}/einstellungen.json")
            e["tasten"] = {"Win+b": "links"}
            einstellungen.sichere(Path(o) / "kopie.json", e)
            e["tasten"], e["skin"] = {}, "papier"
            e.lade_sicherung(f"{o}/kopie.json")
            self.assertEqual((e["tasten"], e["skin"]), ({"Win+b": "links"}, "lichtkante"))
            self.assertEqual(json.loads(Path(o, "einstellungen.vorher.json").read_text())["skin"], "papier")

    def test_fremde_dateien_aendern_nichts(self):
        with tempfile.TemporaryDirectory() as o:
            e = einstellungen.Einstellungen(f"{o}/einstellungen.json")
            e["skin"] = "papier"
            for inhalt in ("{}", "[]", "3", "kaputt", '{"name": 1}'):
                Path(o, "x.json").write_text(inhalt)
                with self.assertRaises(ValueError, msg=inhalt):
                    e.lade_sicherung(f"{o}/x.json")
            self.assertEqual(e["skin"], "papier")
            self.assertFalse(Path(o, "einstellungen.vorher.json").exists())


    def test_falsche_innere_typen(self):
        """Jeder Wert einer gültigen Datei, ersetzt durch Unsinn: Heraus kommt immer etwas, mit dem die Oberfläche starten kann."""
        lage = {"name": "eDP-1", "an": True, "haupt": True, "x": 0, "y": 0, "modus": "1920x1080", "rate": 60.0, "drehung": "normal", "spiegel": "normal", "groesse": 100, "gleich": False}
        self.assertEqual(set(lage), set(schirme.FELDER))
        gut = {"skin": "papier", "anpassungen": {"lichtkante": {"leuchten": 40, "akzent": "#ff8800"}, "alle": {"tippminuten": 5}}, "leiste": ["firefox"], "kacheln": ["xterm"],
               "tasten": {"Win+b": "links"}, "regeln": [{"klasse": "xterm", "deckkraft": 80}], "automatik": [{"wann": "anmelden", "was": "links"}], "gelernt": ["start"],
               "system": {"nacht.an": True, "autostart.aus": ["a.desktop"], "terminal": "xterm", "sprache": "de_DE.UTF-8", "ecke.obenlinks": "start"},
               "bildschirme": {"lagen": {"a": [lage]}, "farben": {"eDP-1": {"gamma": 90}}, "werte": {"eDP-1": {"x": "y"}}, "profile": {"eDP-1": "/a.icc"}, "eigene": [["eDP-1", 1600, 900, 60]]}}
        fertig = einstellungen.gueltig(gut)
        self.assertEqual(einstellungen.gueltig(json.loads(json.dumps(fertig))), fertig)
        for k in ("anpassungen", "leiste", "kacheln", "tasten", "gelernt", "system", "bildschirme"):
            self.assertEqual(fertig[k], gut[k], k)

        def stellen(d, weg=()):
            for k in d if isinstance(d, dict) else range(len(d)) if isinstance(d, list) else ():
                yield (*weg, k)
                yield from stellen(d[k], (*weg, k))
        for weg in list(stellen(gut)):
            for unsinn in (5, -1e300, float("inf"), None, True, "x\0", "\ud800", [], [1, {"a": 2}], {}, {"a": 5}, {"a": [{}]}):
                neu = json.loads(json.dumps(gut))
                d = neu
                for k in weg[:-1]:
                    d = d[k]
                d[weg[-1]] = unsinn
                with contextlib.redirect_stderr(io.StringIO()), self.subTest(weg=weg, unsinn=unsinn):
                    e = einstellungen.gueltig(neu)
                    json.dumps(e, ensure_ascii=False).encode()
                    self.assertEqual({k: type(v) for k, v in e.items()} | {"leiste": 0, "kacheln": 0}, {k: type(v) for k, v in fertig.items()} | {"leiste": 0, "kacheln": 0})
                    for s in skins.lade_skins():
                        skins.fertig(s, skins.eigene(e["anpassungen"], s["id"]))
                    self.assertTrue(all(isinstance(t, str) for t in (e["leiste"] or []) + (e["kacheln"] or [])))
                    tasten.plan(e["tasten"])
                    einstellungen.befehle(e)
                    b = e["bildschirme"]
                    self.assertTrue(all(isinstance(b.get(t, {}), dict) for t in ("lagen", "farben", "werte", "profile")))
                    if regelung:
                        with contextlib.redirect_stdout(io.StringIO()):
                            regelung.gueltige(e["system"])

    def test_gleichzeitig_geaendert(self):
        """Oberfläche und Terminal ändern abwechselnd; keiner überschreibt mit seinem alten Stand die Änderung des anderen."""
        with tempfile.TemporaryDirectory() as o:
            neu = lambda: einstellungen.Einstellungen(f"{o}/einstellungen.json")     # noqa: E731
            hier = neu()
            hier["anpassungen"] = {"alle": {"band": "2"}, "papier": {"leuchten": 5}}
            hier["leiste"] = ["a"]
            hier.speichern()
            hier["system"]["nacht.an"] = True       # hier geändert, noch nicht geschrieben
            system = hier["system"]
            dort = neu()
            del dort["anpassungen"]["alle"]["band"]
            dort["system"]["ecke.obenlinks"] = "start"
            dort["leiste"] = ["a", "b"]
            dort.speichern()
            hier.speichern()
            for e in (hier, neu()):
                self.assertEqual(e["anpassungen"], {"alle": {}, "papier": {"leuchten": 5}})
                self.assertEqual(e["system"], {"nacht.an": True, "ecke.obenlinks": "start"})
                self.assertEqual(e["leiste"], ["a", "b"])
            self.assertIs(hier["system"], system)       # regelung.py hält dieses Verzeichnis fest
            del hier["system"]["ecke.obenlinks"]        # Gelöschtes bleibt gelöscht, bei Streit gilt der Letzte
            hier["skin"] = "papier"
            dort["skin"] = "glas"
            hier.speichern()
            dort.speichern()
            self.assertEqual((neu()["system"], neu()["skin"]), ({"nacht.an": True}, "glas"))
            Path(o, "einstellungen.json").unlink()
            dort.speichern()
            self.assertEqual(neu()["skin"], "glas")

    def test_beiseite_ueberschreibt_nichts(self):
        with tempfile.TemporaryDirectory() as o:
            for _ in range(2):
                Path(o, "einstellungen.json").write_text("kaputt")
                with contextlib.redirect_stderr(io.StringIO()):
                    einstellungen.Einstellungen(f"{o}/einstellungen.json")
            self.assertEqual(len(list(Path(o).iterdir())), 2)

    def test_befehle_erkennen_und_weglassen(self):
        e = einstellungen.gueltig({"tasten": {"Win+b": "befehl:rm x", "Win+Umschalt+b": "links"}, "automatik": [{"wann": "sperren", "was": "befehl:a"}, {"wann": "sperren", "was": "farbe"}],
                                   "system": {"ecke.obenlinks": "befehl:b", "maus.taste8": "befehl:c", "nacht.an": True}})
        leer = einstellungen.gueltig({})
        self.assertEqual({b for _, b in einstellungen.befehle(e)}, {"rm x", "a", "b", "c"})
        ohne = einstellungen.ohne_heikles(e, leer)
        self.assertEqual(einstellungen.befehle(ohne), [])
        self.assertEqual((ohne["tasten"], len(ohne["automatik"]), ohne["system"]), ({"Win+Umschalt+b": "links"}, 1, {"nacht.an": True}))
        self.assertEqual(einstellungen.heikles(e, e), [], "Die eigene Sicherung fragt nicht")
        self.assertEqual(einstellungen.ohne_heikles(e, e), e)
        anders = einstellungen.gueltig({"system": {"ecke.obenrechts": "befehl:b"}})
        self.assertEqual(len(einstellungen.heikles(anders, e)), 1, "Ein bekannter Befehl an neuer Stelle ist neu")

    def test_jede_einstellung_mit_befehlen_fragt(self):
        """Alles, was Befehle annimmt, muss vor dem Laden erscheinen, auch künftige Einstellungen."""
        leer = einstellungen.gueltig({})
        aktionen = [o for s in KATALOG for t in s["teile"] for o in t.get("optionen", []) if o.get("art") == "aktion"]
        self.assertGreater(len(aktionen), 13)
        for o in aktionen:
            for a in ("befehl:x", "start:datei:/tmp/x", "start:webseite:x.test", "start:tue:befehl:x", "start:tue:start:tue:befehl:x", "start:tue:start:datei:/x", "start:x:y", "start:/tmp/x", "neueart:x"):
                neu = einstellungen.gueltig({"system": {o["id"]: a}})
                (wo, was), = einstellungen.heikles(neu, leer)
                self.assertIn(o["name"], wo)
                self.assertIn("x", was)
                self.assertEqual(einstellungen.ohne_heikles(neu, leer)["system"], {})

    def test_schutz_aendert_sich_nicht_still(self):
        werte = {"strom.deckel": "nichts", "ablage.sperre": True, "film.mikrofon": True, "film.kamera": True, "proxy.art": "auto", "proxy.url": "http://x.test/p", "proxy.rechner": "x.test:1", "proxy.ohne": "", "sperre.nach": 0, "hilfe.ohnesperre": True, "autostart.dazu": ["x"],
                 "autostart.aus": ["y.desktop"], "ki.helfer": "codex", "sprache.an": True, "sprache.immer": True, "sprache.partner": "chatgpt", "film.geraet": "http://x.test"}
        self.assertLessEqual(set(einstellungen.SCHUTZ), set(werte))
        hier = einstellungen.gueltig({"system": {"sperre.nach": 5, "nacht.an": True}})
        for k, v in werte.items():
            neu = einstellungen.gueltig({"system": {k: v, "nacht.staerke": 40}})
            self.assertIn(("system", k), [z[0] for z in einstellungen.schutzwerte(neu, hier)])
            self.assertEqual(einstellungen.ohne_heikles(neu, hier)["system"], {"sperre.nach": 5, "nacht.staerke": 40})
        self.assertIn("Nie", einstellungen.heikles(einstellungen.gueltig({"system": {"sperre.nach": 0}}), hier)[0][1])


    def test_verpackte_befehle(self):
        """Ein Befehl in „start:tue:“ lief ohne Rückfrage, auch beim Anmelden."""
        leer = einstellungen.gueltig({})
        for a in ("start:tue:befehl:x", "start:tue:start:tue:befehl:x", "start:tue:start:datei:/x"):
            with contextlib.redirect_stdout(io.StringIO()):
                neu = einstellungen.gueltig({"tasten": {"Win+b": a}, "automatik": [{"wann": "anmelden", "was": a}]})
                offen = [b for b in (tasten.plan(neu["tasten"]).get("Win+b"), *(z["was"] for z in neu["automatik"])) if b and not einstellungen.unbedenklich(b)]
                self.assertEqual(len(einstellungen.heikles(neu, leer)), len(offen), a)
                ohne = einstellungen.ohne_heikles(neu, leer)
            self.assertEqual((ohne["tasten"], ohne["automatik"]), ({}, []))
        with self.assertRaises(ValueError):
            tasten.pruefe_aktion("start:tue:befehl:x")
        self.assertEqual(tasten.pruefe_aktion("start:tue:links"), "links")

    def test_nur_bekanntes_bleibt_still(self):
        """Jede Einstellung ist entweder als unbedenklich bekannt oder wird gezeigt. Auch solche, die es noch gar nicht gibt."""
        leer = einstellungen.gueltig({})
        frei = {o["id"] for s in KATALOG for t in s["teile"] for o in t.get("optionen", []) if "wie" not in o and o["art"] == "text"}
        self.assertEqual({k for k in frei if einstellungen.zu_zeigen(k)}, {"proxy.url", "proxy.rechner", "proxy.ohne", "film.geraet", "film.ordner", "foto.ordner", "ablage.ohne", "bildtext.ohne"})
        for system in ({"kommt.noch": "https://x.test"}, {"spiel.programme": ["x"]}, {"foto.ordner": "/tmp"}, {"tastatur.mehr": ["grab:break_actions"]}):
            neu = einstellungen.gueltig({"system": system})
            self.assertEqual(len(einstellungen.heikles(neu, leer)), 1, system)
            self.assertEqual(einstellungen.ohne_heikles(neu, leer)["system"], {})
        still = einstellungen.gueltig({"tasten": {"Win+b": "start:firefox"}, "automatik": [{"wann": "akku", "was": "nachtlicht"}],
                                       "system": {"nacht.an": True, "terminal": "xterm", "sprache": "de_DE.UTF-8", "ecke.obenlinks": "start:org.gnome.Calculator", "sperre.text": "Mimi"}})
        self.assertEqual(einstellungen.heikles(still, leer), [], "Gewöhnliches lädt ohne Frage")

    def test_was_von_selbst_startet(self):
        leer = einstellungen.gueltig({})
        neu = einstellungen.gueltig({"automatik": [{"wann": "anmelden", "was": "start:firefox"}]})
        self.assertEqual(einstellungen.heikles(neu, leer), [("Beim Anmelden", "firefox")])
        aus = einstellungen.gueltig({"automatik": [{"wann": "anmelden", "was": "befehl:x", "an": False}]})
        an = einstellungen.gueltig({"automatik": [{"wann": "anmelden", "was": "befehl:x"}]})
        self.assertEqual((len(einstellungen.heikles(an, aus)), einstellungen.heikles(aus, an)), (1, []), "Wieder einschalten fragt, ausschalten nicht")

    def test_sperrtaste_aendert_sich_nicht_still(self):
        leer = einstellungen.gueltig({})
        for a in ("", "links", "start:firefox", "befehl:x"):
            neu = einstellungen.gueltig({"tasten": {"Win+l": a}})
            self.assertEqual(len(einstellungen.heikles(neu, leer)), 1, a)
            self.assertEqual(einstellungen.ohne_heikles(neu, leer)["tasten"], {})


class Einfach(unittest.TestCase):
    def test_grundansicht_bleibt_klein(self):
        """Was dazukommt, gehört in der Regel unter „Erweitert“ (Merkmal „fein“)."""
        for s in KATALOG:
            if not s.get("fein"):
                sichtbar = [o for t in s["teile"] if not t.get("fein") for o in t.get("optionen", []) if not o.get("fein") and "wenn" not in o]
                self.assertLessEqual(len(sichtbar), 11, s["id"])

    def test_experten_statt_bastler(self):
        """Wunsch von Michael (26.12.2026): Die erweiterte Ansicht heißt überall „Für Experten“."""
        for p in (*(WURZEL / "rastona").rglob("*.qml"), *(WURZEL / "rastona/daten").rglob("*.json"), *(WURZEL / "rastona").glob("*.py"), *(WURZEL / "docs").glob("*.md"), WURZEL / "README.md"):
            self.assertNotRegex(p.read_text("utf-8"), r"[Ff]ür Bastler", p.name)

    def test_bastlerseiten_stehen_hinten(self):
        fein = [bool(s.get("fein")) for s in KATALOG]
        self.assertEqual(fein, sorted(fein))


@unittest.skipUnless(werkstatt, "PyQt6 oder python-xlib fehlt")
class Werkstatt(unittest.TestCase):
    @staticmethod
    def halbe(eigene, aus):
        """Eine Werkstatt nur mit dem, was die Tasten brauchen."""
        w = unittest.mock.Mock(k=unittest.mock.Mock(e={"tasten": eigene, "regeln": [], "automatik": []}), r=unittest.mock.Mock(ohne_diktat=aus))
        w.lies = lambda: werkstatt.Werkstatt.lies(w)
        w.setze_plan = lambda neu: werkstatt.Werkstatt.setze_plan(w, neu)
        w.lies()
        return w

    def test_ohne_diktieren_sind_die_tasten_frei_und_bleiben_gemerkt(self):
        w = self.halbe({"Win+b": "diktieren"}, True)
        self.assertNotIn("diktieren", w.plan.values())
        werkstatt.Werkstatt.loese(w, "Win+k")
        self.assertEqual(w.k.e["tasten"], {"Win+b": "diktieren", "Win+k": ""})
        werkstatt.Werkstatt.tastenZurueck(w, "karte")
        self.assertEqual(w.k.e["tasten"], {"Win+b": "diktieren"})
        werkstatt.Werkstatt.tastenZurueck(w, "")
        self.assertEqual(w.k.e["tasten"], {})
        w.fang_ = {"kombi": "Win+h", "alt": "", "aktion": "karte"}     # die freie Taste lässt sich neu vergeben
        werkstatt.Werkstatt.belege(w)
        self.assertEqual((w.plan["Win+h"], w.k.e["tasten"]), ("karte", {"Win+h": "karte"}))
        self.assertEqual(self.halbe({}, False).plan["Win+h"], "diktieren")

    def test_abgewaehltes_diktieren_fehlt_in_den_einstellungen(self):
        def seite(abgewaehlt, geladen):
            r = unittest.mock.Mock(abgewaehlt=abgewaehlt)
            with unittest.mock.patch.object(regelung.diktat, "bereit", return_value=geladen):
                return next((s for s in regelung.Regelung.katalog(r) if s["id"] == "diktat"), None)
        self.assertIsNone(seite({"diktat"}, False))
        self.assertEqual([t["liste"] for t in seite({"diktat"}, True)["teile"]], ["diktat"])       # nur noch löschen
        self.assertEqual(len(seite({"ki"}, False)["teile"]), 2)

    def test_uhrzeit_auch_ueber_mitternacht(self):
        self.assertTrue(werkstatt.dazwischen(1439, 1, 0))
        self.assertTrue(werkstatt.dazwischen(479, 480, 480))
        self.assertFalse(werkstatt.dazwischen(480, 481, 480))
        self.assertFalse(werkstatt.dazwischen(480, 480, 480))

    def test_umgebung(self):
        self.assertEqual(werkstatt.lies_umgebung('A=1\nexport B="x y"\n# C=1\nDISPLAY=:9\nLD_PRELOAD=x\nD=a=b\nkaputt'), {"A": "1", "B": "x y", "D": "a=b"})

    def test_umgebung_loest_namen_auf(self):
        da = {"HOME": "/home/a", "PATH": "/usr/bin:/bin"}
        lies = lambda t: werkstatt.lies_umgebung(t, da)     # noqa: E731
        self.assertEqual(lies("PATH=$HOME/bin:$PATH")["PATH"], "/home/a/bin:/usr/bin:/bin")
        self.assertEqual(lies("PATH=~/bin")["PATH"], "/home/a/bin:/usr/bin:/bin")
        self.assertEqual(lies("A=x\nB=\"${A}y$A\"\nC='$A'\nD=$FEHLT/z"), {"A": "x", "B": "xyx", "C": "$A", "D": "/z"})

    def test_notstart_stufen(self):
        with tempfile.TemporaryDirectory() as o, unittest.mock.patch.dict(os.environ, XDG_CONFIG_HOME=f"{o}/c", XDG_CACHE_HOME=f"{o}/k"), contextlib.redirect_stdout(io.StringIO()):
            c = Path(o, "c/rastona")
            c.mkdir(parents=True)
            for n in ("einstellungen", "widgets"):
                (c / f"{n}.json").write_text(n)
            s = sitzung.Sitzung()
            da = lambda: sorted(p.name for p in c.iterdir())     # noqa: E731
            self.assertTrue(s.notstart())
            self.assertEqual(da(), ["einstellungen.defekt", "widgets.json"])
            (c / "einstellungen.json").write_text("vorgabe")
            self.assertTrue(s.notstart())
            self.assertEqual(da(), ["einstellungen.json", "widgets.defekt"])
            self.assertFalse(s.notstart())
            self.assertEqual([(c / f"{n}.json").read_text() for n in ("einstellungen", "widgets")], ["einstellungen", "widgets"])
            # Half der Notstart und stürzt erst viel später wieder etwas ab, bleibt das Neue erhalten.
            s = sitzung.Sitzung()
            s.notstart()
            (c / "einstellungen.json").write_text("neu")
            s.notzeit -= 500
            s.notstart()
            self.assertEqual(sorted(p.read_text() for p in c.glob("einstellungen*")), ["einstellungen", "neu"])

    def test_luecke_und_teilung(self):
        alt = fenster.luecke[0], fenster.MASSE["teilung"]
        try:
            fenster.luecke[0], fenster.MASSE["teilung"] = 20, 60
            l, r = fenster.platz_in("links", (0, 0, 1000, 800)), fenster.platz_in("rechts", (0, 0, 1000, 800))
            self.assertEqual(r[0] - l[0] - l[2], 20)
            self.assertGreater(l[2], r[2])
            self.assertEqual(l[0], 1000 - r[0] - r[2])
        finally:
            fenster.luecke[0], fenster.MASSE["teilung"] = alt


if __name__ == "__main__":
    unittest.main()
