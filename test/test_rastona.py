"""Prüft alles, was ohne Bildschirm geht: python3 -m unittest discover test"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import dateibilder, dateiverwalter, design, einstellungen, skins, start, suchen, tasten  # noqa: E402

try:
    from rastona import fenster
except ImportError:
    fenster = None
SKINS = skins.lade_skins()
FARBEN = ("#ffffff", "#000000", "#ff0000", "#ffff00", "#0a64c2", "#808080")
QML = WURZEL / "rastona/qml"


def randwerte(o):
    return {"regler": [o.get("von"), o.get("bis")], "farbe": FARBEN, "schalter": [True, False], "wahl": list(o.get("werte", {})), "reihe": ["uhr,start", ""]}[o["art"]]


class Skins(unittest.TestCase):
    def lesbar(self, s, wo):
        k, t, w, l = s["klappe"], s["tipp"], s["fenster"], s["leiste"]
        grund = skins.misch(l["fuellung"][-1], l["fuellung"][0], .3)
        for name, a, b, m in (("Klappe", k["grund"], k["text"], 4.5), ("Nebentext", k["grund"], k["neben"], 3), ("Leiste", grund, l["text"], 4.5),
                              ("Knopf", k["akzent"], k["akzenttext"], 4.5), ("Tippknopf", t["knopf"], t["knopftext"], 4.5),
                              ("Titel", w["titelAktiv"], w["titelTextAktiv"], 4.5), ("Titel hinten", w["titel"], w["titelText"], 3)):
            self.assertGreaterEqual(round(skins.kontrast(a, b), 2), m, f"{wo}: {name}")
        for c in s["startfeld"]["fuellung"]:
            self.assertGreaterEqual(round(skins.kontrast(c, s["startknopf"][0]), 2), 2.4, f"{wo}: Startknopf")
        # Milchglas: Selbst reines Weiß oder Schwarz dahinter lässt die Schrift der Klappen lesbar.
        if l.get("unschaerfe"):
            for hinten in ("#ffffff", "#000000"):
                self.assertGreaterEqual(round(skins.kontrast(skins.misch(k["grund"], hinten, .14), k["text"]), 2), 3, f"{wo}: Klappe auf Milchglas")

    def test_fuenfundzwanzig_skins(self):
        self.assertEqual([s["nummer"] for s in SKINS], list(range(1, 26)))
        for s in SKINS:
            self.assertTrue((skins.DATEN / f"skins/hintergrund/{s['id']}.svg").is_file())

    def test_fensterbild_liegt_im_regler(self):
        """Wie stark das Bild durch „Dateien“ schimmert, darf ein Skin vorschlagen, aber nur im Bereich des Reglers (0 bis 60 %)."""
        werte = {s["id"]: s["fensterbild"] for s in SKINS if "fensterbild" in s}
        self.assertEqual(set(werte), {"zeichenregen", "arena", "klarsicht"})
        self.assertTrue(all(0 <= w <= 60 for w in werte.values()))

    def test_lichtblau_ist_lichtkante_in_anderen_farben(self):
        """Wer an Lichtkante baut, baut an beiden: Alles außer den Farben stimmt überein."""
        def ohne_farben(v):
            return {k: ohne_farben(w) for k, w in v.items()} if isinstance(v, dict) else [ohne_farben(w) for w in v] if isinstance(v, list) else "Farbe" if str(v).startswith("#") else v
        a, b = ({k: ohne_farben(v) for k, v in s.items() if k not in ("id", "name", "nummer", "beschreibung")} for s in SKINS if s["id"] in ("lichtkante", "lichtblau"))
        self.assertEqual(a, b)

    def test_effekte_sind_verschieden_gewichtet(self):
        """Die Skins 14 bis 18 stehen neben Lichtkante, weil jeder andere Effekte betont."""
        w = {s["id"]: skins.standard(s) for s in SKINS}
        self.assertGreater(w["nordlicht"]["leuchten"], w["lichtkante"]["leuchten"])
        self.assertGreater(w["klavierlack"]["spiegelung"], w["lichtkante"]["spiegelung"])
        self.assertTrue(w["milchglas"]["unschaerfe"] and w["milchglas"]["schwebend"])
        for k in ("lichtkante", "leuchten", "mausglanz", "spiegelung", "leistenschatten", "unschaerfe"):
            self.assertFalse(w["samt"][k], k)
        for s in SKINS[13:]:
            self.assertFalse(w[s["id"]]["lichtkante"] and w[s["id"]]["leuchten"], s["id"])
            self.assertLessEqual(set(s["vorgaben"]), set(skins.OPTIONEN), s["id"])
            for k, v in s["vorgaben"].items():
                self.assertEqual(w[s["id"]][k], v, (s["id"], k))

    def test_skin_bringt_bedienung_mit(self):
        """Der Skin schlägt vor, die eigene Wahl gilt, und wer nur das Aussehen will, schaltet den Rest ab."""
        for s in SKINS:
            self.assertEqual(bool(s.get("system")), bool(s.get("bringt")), s["id"])
        e = {"skin": "ampel", "system": {}}
        self.assertEqual((skins.bedienung(e, SKINS)["fenster.knoepfe"], skins.bedienung(e, SKINS)["maus.natuerlich"]), ("links", True))
        e["system"] = {"fenster.knoepfe": "rechts"}
        self.assertEqual((skins.bedienung(e, SKINS)["fenster.knoepfe"], skins.bedienung(e, SKINS)["maus.natuerlich"]), ("rechts", True))
        e["system"] = {"skin.bedienung": False}
        self.assertEqual(skins.bedienung(e, SKINS), e["system"])
        self.assertEqual(skins.bedienung({"skin": "vertraut", "system": {}}, SKINS), {})

    def test_klarsicht_ist_gross_und_kontrastreich(self):
        """Der Skin für alle, denen kleine Schrift Mühe macht: 7:1 nach WCAG 2.2 (AAA), 4,5:1 für Nebentext, Namen neben jedem Symbol."""
        s = skins.fertig(next(s for s in SKINS if s["id"] == "klarsicht"), {})
        f, k, l, w = s["farben"], s["klappe"], s["leiste"], s["fenster"]
        for a, b, m in ((f["fenster"], f["text"], 7), (f["auswahl"], f["text"], 7), (f["akzent"], f["akzenttext"], 7), (k["grund"], k["text"], 7), (l["fuellung"][-1], l["text"], 7),
                        (s["symbole"]["feld"], l["text"], 7), (w["titelAktiv"], w["titelTextAktiv"], 7), (w["titel"], w["titelText"], 4.5), (f["flaeche"], f["nebentext"], 4.5), (k["grund"], k["neben"], 4.5)):
            self.assertGreaterEqual(skins.kontrast(a, b), m, (a, b))
        self.assertGreaterEqual(s["werte"]["textgroesse"], 125)
        self.assertEqual((s["werte"]["titel"], s["werte"]["titelwas"], s["werte"]["titelwann"], s["werte"]["starttext"]), (True, "programm", "alle", True))
        self.assertTrue(all(z["werte"].get("textgroesse", 100) == 100 for z in map(lambda s: skins.fertig(s, {}), SKINS) if z["id"] != "klarsicht"), "Alle anderen bleiben, wie sie waren")

    def test_bunte_fensterknoepfe(self):
        bilder = design.ampelbilder(2)
        self.assertEqual({(len(b), len(z)) for b in bilder.values() for z in b}, {(28, 28)})
        self.assertNotEqual(bilder["close"], bilder["close_hover"])
        bunt = design.openbox_design(skins.fertig(SKINS[0], {"knopfstil": "ampel"}))
        self.assertIn(f"window.active.button.close.unpressed.image.color: {design.AMPEL['close']}", bunt)
        self.assertNotIn(design.AMPEL["close"], design.openbox_design(skins.fertig(SKINS[0], {})))
        self.assertIn("button.titlebutton.minimize", dateiverwalter.kopf_css(skins.fertig(SKINS[0], {"knopfstil": "ampel"})))

    def test_schrift_ist_lesbar(self):
        """Mindestens 4,5:1 nach WCAG 2.2 (AA) für normalen Text, 3:1 für Nebentext."""
        for s in SKINS:
            self.lesbar(skins.fertig(s, {}), s["id"])

    def test_standard_ist_vollstaendig_und_erlaubt(self):
        for s in SKINS:
            werte = skins.standard(s)
            self.assertEqual(set(werte), set(skins.OPTIONEN))
            for k, v in werte.items():
                self.assertEqual(skins.pruefe(k, v, SKINS), v, (s["id"], k))
            ohne = {k: v for k, v in skins.fertig(s, {}).items() if k in s and k != "leiste"}
            self.assertEqual(ohne, {k: s[k] for k in ohne}, "Ein Skin ohne Anpassung bleibt, wie er entworfen ist")

    def test_jede_option_wirkt_und_bleibt_lesbar(self):
        for s in SKINS:
            # Ohne Licht hat auch die Farbe des Lichts nichts zu färben.
            dazu = {"lichtkante": 50}
            for k, o in skins.OPTIONEN.items():
                unveraendert = skins.anwenden(s, {**dazu, k: skins.standard(s)[k]})
                wirkt = False
                for v in randwerte(o):
                    neu = skins.fertig(s, {k: v})
                    wirkt |= skins.anwenden(s, {**dazu, k: v}) != unveraendert
                    self.lesbar(neu, f"{s['id']} {k}={v}")
                    design.openbox_design(neu)
                    design.picom(neu)
                self.assertTrue(wirkt, (s["id"], k))

    def test_eigene_skins(self):
        """Gute Dateien werden zu Skins, kaputte übergangen; nichts davon hält den Start auf."""
        with tempfile.TemporaryDirectory() as t:
            for name, text in (("mein-pink", '{"name": "Mein Pink", "basis": "lichtkante", "werte": {"akzent": "#c0358f", "gibtsnicht": 1}}'), ("kaputt", "{"),
                               ("liste", "[1]"), ("fremd", '{"name": "x", "basis": "quatsch", "werte": {}}'), ("falsch", '{"name": "x", "basis": "glas", "werte": {"akzent": "rot"}}')):
                Path(t, name + ".json").write_text(text)
            neu = skins.eigene_skins(SKINS, t)
        self.assertEqual([(s["id"], s["basis"], s["nummer"], s["vorgabe"]) for s in neu], [("eigen-mein-pink", "lichtkante", 26, {"akzent": "#c0358f"})])
        self.assertEqual(skins.standard(neu[0])["akzent"], "#c0358f")
        self.lesbar(skins.fertig(neu[0], {}), "eigener Skin")
        self.assertEqual(skins.kennung("Übergroß & schön!"), "uebergross-schoen")

    def test_eigene_regeln(self):
        """Beispiele sind gültig und wirken nicht; ein Tippfehler kostet nur die eigene Datei."""
        with tempfile.TemporaryDirectory() as t:
            o = Path(t, "rastona/eigenes")
            o.mkdir(parents=True)
            alt = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = t
            try:
                for p in (skins.DATEN / "eigenes").glob("*.xml"):
                    (o / p.name).write_text(p.read_text("utf-8"))
                    self.assertNotEqual(design.eigenes(p.name), "")
                (o / "tasten.xml").write_text('<keybind key="C-A-r">')
                self.assertEqual(design.eigenes("tasten.xml"), "")
                self.assertEqual(design.eigenes("gtk.css"), "")
            finally:
                os.environ.pop("XDG_CONFIG_HOME") if alt is None else os.environ.update(XDG_CONFIG_HOME=alt)

    def test_bausteine_der_leiste(self):
        """Doppeltes entfällt, Lücken und Striche dürfen sich wiederholen, Unbekanntes fällt auf."""
        self.assertEqual(skins.pruefe("inhalt", " uhr, luft,start,,luft,uhr", SKINS), "uhr,luft,start,luft")
        self.assertEqual(skins.pruefe("inhalt", "", SKINS), "")
        with self.assertRaises(ValueError):
            skins.pruefe("inhalt", "start,quatsch", SKINS)
        ab_werk = skins.OPTIONEN["inhalt"]["vor"]
        self.assertEqual(skins.pruefe("inhalt", ab_werk, SKINS), ab_werk)
        # Jeder Baustein kommt in der Leiste wirklich vor.
        text = (QML / "Leiste.qml").read_text("utf-8")
        for k in skins.OPTIONEN["inhalt"]["werte"]:
            self.assertTrue(re.search(rf'"{k}"|\b{k}: \{{', text), k)

    def test_abgeschaltetes_kommt_mit_seinem_baustein_zurueck(self):
        jetzt = {**skins.standard(SKINS[10]), "inhalt": "start,programme,uhr", "ablagezahl": 0}      # Lichtkante bringt die Suche nicht mit
        self.assertEqual(skins.gekoppelt("inhalt", "start,suche,programme,ablage,uhr", jetzt), {"suche": "symbol", "ablagezahl": 4})
        self.assertEqual(skins.gekoppelt("inhalt", "start,uhr", jetzt), {})
        self.assertEqual(skins.gekoppelt("suche", "feld", jetzt), {"inhalt": "start,suche,programme,uhr"})
        self.assertEqual(skins.gekoppelt("ablagezahl", 3, jetzt), {"inhalt": "start,programme,ablage,uhr"})
        zweit = jetzt | {"zweitleiste": "oben", "zweitinhalt": "luft,uhr"}
        self.assertEqual(skins.gekoppelt("zweitinhalt", "suche,luft,uhr", zweit), {"suche": "symbol"})
        self.assertEqual(skins.gekoppelt("suche", "feld", zweit | {"zweitinhalt": "suche,uhr"}), {})
        self.assertEqual(skins.gekoppelt("suche", "keine", jetzt), {})

    def test_bedingungen_der_optionen(self):
        """„wenn“ nennt eine Option, die es gibt, und Werte, die sie annehmen kann."""
        for k, o in skins.OPTIONEN.items():
            if "wenn" in o:
                wer, werte = o["wenn"].split("=")
                moeglich = {"schalter": ["true", "false"]}.get(skins.OPTIONEN[wer]["art"]) or list(skins.OPTIONEN[wer]["werte"])
                self.assertLessEqual(set(werte.split("|")), set(moeglich), k)

    def test_einfache_ansicht_bleibt_kurz(self):
        o = json.loads((skins.DATEN / "optionen.json").read_text("utf-8"))
        self.assertLessEqual(sum(bool(x.get("einfach")) for g in o for x in g["optionen"]), 7)

    def test_suche_verzeiht_tippfehler(self):
        schatz = suchen.wortschatz("Drucker", "Hintergrundbild", "Bluetooth")
        for falsch, richtig in (("drukcer", "drucker"), ("hintergund", "hintergrun"), ("blutooth", "bluetooth")):
            self.assertTrue(suchen.berichtigt(falsch, schatz).startswith(richtig[:8]), (falsch, suchen.berichtigt(falsch, schatz)))
        self.assertEqual(suchen.berichtigt("xqzwv", schatz), "")
        self.assertEqual(suchen.aktionen("ausschalten")[0]["id"], "tue:ausschalten")
        self.assertEqual(suchen.aktionen("neu starten")[0]["id"], "tue:ausschalten")

    def test_falsche_werte_werden_abgelehnt(self):
        for k, v in (("akzent", "rot"), ("akzent", '#ffffff"/><x>'), ("hoehe", 5), ("hoehe", "viel"), ("tastenhilfe", "ja"), ("seite", "mitte"), ("x", 1)):
            with self.assertRaises(ValueError):
                skins.pruefe(k, v, SKINS)

    def test_hintergruende_kennt_auch_altes_qt(self):
        """Qt 6.4 (Mint 22) malt radiale Verläufe nur mit Mittelpunkt und Radius."""
        for b in (skins.DATEN / "skins/hintergrund").glob("*.svg"):
            for e in ET.parse(b).getroot().iter():
                self.assertNotIn(e.tag.split("}")[-1], ("filter", "mask", "pattern"), b.name)
                if e.tag.endswith("radialGradient"):
                    self.assertLessEqual({"cx", "cy", "r"}, set(e.attrib), b.name)


class Dateien(unittest.TestCase):
    def test_openbox_einrichtung_ist_gueltiges_xml(self):
        ET.fromstring(design.openbox_regeln("Noto Sans & Co", 2).encode())

    def test_dateiverwalter_bleibt_lesbar(self):
        for s in SKINS:
            for werte in ({}, *({"akzent": c} for c in FARBEN)):
                c = dateiverwalter.farben(skins.fertig(s, werte))
                for a, b, m in (("rahmen", "text", 4.5), ("karte", "text", 4.5), ("wahl", "text", 4.5), ("hauch", "text", 4.5), ("druck", "text", 4.5),
                                ("kartenhauch", "text", 4.5), ("akzent", "akzenttext", 4.5), ("rahmen", "neben", 4.5), ("karte", "neben", 4.5)):
                    self.assertGreaterEqual(round(skins.kontrast(c[a], c[b]), 2), m, (s["id"], werte, a, b))

    def test_dateiverwalter_design_baut_auf_dem_vorhandenen_auf(self):
        with tempfile.TemporaryDirectory() as t:
            themen, system = Path(t) / "eigen", Path(t) / "system themen"
            (system / "Mint/gtk-3.0").mkdir(parents=True)
            (system / "Mint/gtk-3.0/gtk.css").write_text("window { color: red; }")
            namen = [dateiverwalter.schreibe_design(themen, skins.fertig(s, {}), "Mint", [system]) for s in SKINS]
            self.assertEqual(len(set(namen)), len(SKINS), "Jeder Skin braucht einen eigenen Namen, sonst malen offene Fenster nicht neu")
            self.assertEqual([p.name for p in themen.iterdir()], [namen[-1]], "Alte Designs werden aufgeräumt")
            css = (themen / namen[-1] / "gtk-3.0/gtk.css").read_text("utf-8")
            self.assertIn((system / "Mint/gtk-3.0/gtk.css").resolve().as_uri(), css)
            self.assertEqual(css.count("{"), css.count("}"))
            ohne = dateiverwalter.schreibe_design(themen, skins.fertig(SKINS[0], {}), "Adwaita", [system])
            self.assertIn("resource:///org/gtk/libgtk/theme/Adwaita", (themen / ohne / "gtk-3.0/gtk.css").read_text("utf-8"))

    def test_ordnerfarbe(self):
        alle = {s["id"]: dateiverwalter.ordnerfarbe(s["farben"]["akzent"], lambda n: True) for s in SKINS}
        self.assertEqual((alle["vertraut"], alle["lichtkante"], alle["papier"]), ("Mint-Y-Blue", "Mint-Y-Teal", "Mint-Y-Red"))
        self.assertEqual(dateiverwalter.ordnerfarbe("#0a64c2", lambda n: False), "Mint-Y")

    def test_knopfbilder_wachsen_mit_der_titelschrift(self):
        for f in (1, 2):
            self.assertEqual(design.knopfbilder(f), design.knopfbilder(f, 8), "Kleiner als ab Werk werden sie nie")
            for punkt in range(11, 21):
                for n, m in design.knopfbilder(f, punkt).items():
                    self.assertEqual({len(z) for z in m}, {len(m)}, (n, punkt))
                    self.assertLessEqual(len(m), 1.34 * punkt * f, "breiter als der Knopf")
                kreuz = design.knopfbilder(f, punkt)["close"]
                self.assertEqual(kreuz, kreuz[::-1])

    def test_knopfbilder(self):
        for f in (1, 2):
            for n, m in design.knopfbilder(f).items():
                self.assertEqual({len(z) for z in m}, {10 * f}, n)
                self.assertIn(f"#define {n}_width {10 * f}", design.xbm(n, m))
        kreuz = design.knopfbilder(1)["close"]
        self.assertEqual(kreuz, kreuz[::-1], "Das Kreuz ist oben und unten gleich")
        self.assertEqual(kreuz, [z[::-1] for z in kreuz])

    def test_fensterknoepfe_sind_gross_und_liegen_nicht_in_der_rundung(self):
        """Openbox misst den Knopf an der Schrift samt Schatten. Die Höhe der Titelleiste bleibt dabei, wie sie eingestellt ist."""
        for s in SKINS:
            for hoehe in (2, 8, 20):
                neu = skins.fertig(s, {"titelhoehe": hoehe, "knopfstil": "zeichen"})
                w = dict(z.split(": ", 1) for z in design.openbox_design(neu).splitlines())
                schatten = int(w["window.active.label.text.font"].split("shadowoffset=")[1])
                self.assertIn("shadowtint=0:", w["window.active.label.text.font"])
                self.assertEqual(int(w["padding.height"]) * 2 + schatten, 2 * hoehe)
                if hoehe == 8:
                    knopf, seite, oben = 18 - 2 + schatten, int(w["padding.width"]) + 1, int(w["padding.height"]) + 1
                    self.assertGreaterEqual(knopf, 24)
                    r = s["fenster"]["radius"]
                    self.assertLessEqual(max(r - seite, 0) ** 2 + max(r - oben, 0) ** 2, r * r, s["id"])

    def test_einstellungen_ueberstehen_unsinn(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "e.json"
            d.write_text("{kaputt")
            e = einstellungen.Einstellungen(d)
            self.assertEqual(e["skin"], "lichtkante")
            self.assertTrue(d.with_suffix(".defekt").exists())
            d.write_text(json.dumps({"skin": 5, "gelernt": ["links"], "fremd": 1}))
            e = einstellungen.Einstellungen(d)
            self.assertEqual((e["skin"], e["gelernt"], "fremd" in e), ("lichtkante", ["links"], False))
            e["skin"] = "glas"
            e.speichern()
            self.assertEqual(einstellungen.Einstellungen(d)["skin"], "glas")

    def test_kein_fremder_code_aus_dem_ordner(self):
        """Im aktuellen Ordner, etwa den Downloads, liegt ein falsches gi.py, json.py oder ein Ordner rastona. Nichts davon darf laufen."""
        with tempfile.TemporaryDirectory() as t:
            falle = f"open({t + '/gelaufen'!r}, 'a').write(__file__ + '\\n')\n"
            ordner = Path(t) / "Downloads"
            (ordner / "rastona").mkdir(parents=True)
            for n in ("gi.py", "json.py", "PyQt6.py", "sitecustomize.py", "rastona/__init__.py", "rastona/__main__.py", "rastona/shell.py", "rastona/start.py"):
                (ordner / n).write_text(falle)
            u = {**os.environ, "XDG_CONFIG_HOME": t, "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nirgendwo"}
            kopie = Path(t) / "rastona.sh"          # wie eingerichtet, nur mit dem Programm aus diesem Ordner
            kopie.write_text((WURZEL / "paket/rastona.sh").read_text("utf-8").replace("/usr/share/rastona/", f"{WURZEL}/").replace("/usr/bin/python3", sys.executable), "utf-8")
            for befehl in (start("rastona"), ["sh", str(kopie)]):
                for pfad in (None, "", ".", f":{WURZEL}"):          # ein leerer Eintrag heißt ebenfalls „aktueller Ordner“
                    env = {k: v for k, v in u.items() if k != "PYTHONPATH"} | ({} if pfad is None else {"PYTHONPATH": pfad})
                    for angabe in (["--version"], ["setze", "4"]):   # das zweite lädt auch gi
                        with self.subTest(befehl=befehl[0], pfad=pfad, angabe=angabe):
                            r = subprocess.run([*befehl, *angabe], cwd=ordner, env=env, capture_output=True, text=True)
                            self.assertEqual((r.returncode, (Path(t) / "gelaufen").exists()), (0, False), r.stderr)

    def test_nie_mit_m_gestartet(self):
        """„-m“ sucht zuerst im aktuellen Ordner (siehe rastona/start.py), eigene Python-Programme brauchen deshalb „-I“."""
        for d in [*(WURZEL / "rastona").rglob("*.py"), *(p for p in (WURZEL / "paket").iterdir() if p.is_file() and p.suffix not in (".png", ".gz")), WURZEL / "installieren"]:
            for nr, z in enumerate(d.read_text("utf-8", "replace").splitlines(), 1):
                self.assertNotRegex(z, r"""["']-m["'], *["']rastona|exec.*-m rastona|/python3 -m""", f"{d.name}:{nr}")

    def test_ordner_eines_neuen_kontos(self):
        """Fehlen sie beim Start der Dienste, geht in der ersten Sitzung nichts aus dem Papierkorb zurück."""
        from rastona import sitzung
        with tempfile.TemporaryDirectory() as t:
            ohne = {k: v for k, v in os.environ.items() if k not in ("XDG_DATA_HOME", "XDG_CONFIG_HOME")}
            for u, soll in (({}, (".local/share", ".config/rastona")), ({"XDG_DATA_HOME": t + "/d", "XDG_CONFIG_HOME": t + "/c"}, ("d", "c/rastona"))):
                with mock.patch.dict(os.environ, {**ohne, "HOME": t, **u}, clear=True):
                    sitzung.lege_ordner_an()
                    sitzung.lege_ordner_an()        # ein zweites Mal schadet nicht
                self.assertTrue(all((Path(t) / o).is_dir() for o in soll))

    def test_befehl(self):
        with tempfile.TemporaryDirectory() as t:
            u = {**os.environ, "XDG_CONFIG_HOME": t, "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nirgendwo"}

            def rastona(*a):
                return subprocess.run(start("rastona", *a), env=u, capture_output=True, text=True)
            self.assertEqual(rastona("setze", "4").returncode, 0)
            self.assertIn("* ", next(z for z in rastona("liste").stdout.splitlines() if " glas " in z))
            self.assertEqual(rastona("anpassen", "leuchten=60", "figur=an").returncode, 0)
            self.assertRegex(rastona("anpassen").stdout, r"\* leuchten +60")
            self.assertEqual(rastona("anpassen", "leuchten=9999").returncode, 1)
            self.assertEqual(rastona("anpassen", "band=3").returncode, 0)
            self.assertEqual(rastona("setze", "1").returncode, 0)
            self.assertRegex(rastona("anpassen").stdout, r"\* band +3", "Diese Option gilt für alle Skins")
            self.assertNotRegex(rastona("anpassen").stdout, r"\* leuchten")
            self.assertEqual(rastona("setze", "4").returncode, 0)
            self.assertEqual(rastona("zuruecksetzen").returncode, 0)
            self.assertNotIn("* ", rastona("anpassen").stdout)


class Tasten(unittest.TestCase):
    shell = (WURZEL / "rastona/shell.py").read_text("utf-8")
    tipps = (QML / "Tipps.js").read_text("utf-8")

    def test_tipps_nennen_nur_belegte_tasten(self):
        belegt = set(tasten.VORGABE)
        namen = {"←": "Left", "→": "Right", "↑": "Up", "↓": "Down", "Leertaste": "space", "^": "asciicircum", "Bild ab": "Next", ".": "period", "Esc": "Escape", "+": "plus"}
        for t in re.findall(r"tasten: (\[[^\]]+\])", self.tipps):
            t = json.loads(t)
            if "Finger" in t[0]:        # Gesten auf dem Touchpad
                r = {"←": "links", "→": "rechts", "↑": "hoch", "↓": "runter"}[t[1]]
                self.assertIn(f'"pad.wisch{t[0][0]}{r}"', (WURZEL / "rastona/daten/system.json").read_text("utf-8"))
            elif len(t) > 1:
                letzte = namen.get(t[-1], t[-1].lower() if len(t[-1]) == 1 else t[-1])
                self.assertIn("+".join(t[:-1] + [letzte]), belegt)

    def test_jede_aktion_der_tipps_gibt_es(self):
        tue = self.shell[self.shell.index("    def tue("):self.shell.index("    def busruf(")]
        klappen = re.search(r"KLAPPEN = \(([^)]*)\)", self.shell)[1]
        tue += (WURZEL / "rastona/ideen.py").read_text("utf-8") + (WURZEL / "rastona/setupwerk.py").read_text("utf-8") + (WURZEL / "rastona/werkstatt.py").read_text("utf-8") + (WURZEL / "rastona/kistelle.py").read_text("utf-8") + (WURZEL / "rastona/spielmodus.py").read_text("utf-8")
        plaetze = (WURZEL / "rastona/fenster.py").read_text("utf-8")
        # auch die Klassenaktionen „fenster-…“ sind einzeln ausgeschrieben
        for a in {*re.findall(r'aktion: "([a-z-]+)"', self.tipps), *tasten.VORGABE.values(), *tasten.NAMEN}:
            art, _, rest = a.partition("-")
            if art == "fenster":
                self.assertIn(f'was == "{rest}"', tue, a)
                continue
            self.assertTrue(art != "medien" or rest in ("PlayPause", "Next", "Previous"), a)
            self.assertTrue(f'"{a}"' in tue or f'"{art}"' in tue or f'"{a}"' in klappen or f'"{a}": (' in plaetze, a)

    def test_keine_eigenschaft_verweist_auf_sich_selbst(self):
        """'lage: lage' meint in QML die eigene, noch leere Eigenschaft; Klicks bleiben dann ohne Wirkung."""
        for datei in QML.rglob("*.qml"):
            self.assertEqual(re.findall(r"^\s+(\w+): \1$", datei.read_text("utf-8"), re.M), [], datei.name)

    def test_zeichen_gibt_es(self):
        zeichen = set(re.findall(r'^    "(\w+)": \'|, "(\w+)": \'', (WURZEL / "rastona/bilder.py").read_text("utf-8"), re.M))
        zeichen = {a or b for a, b in zeichen}
        for datei in QML.rglob("*.qml"):
            alle = set(dateibilder.ZEICHEN) | {"white"} if datei.parent.name in ("dateien", "fresser", "bemalen", "umzug", "verschluesseln", "backup", "handy", "fehlersuche") else zeichen
            for n in re.findall(r'(?:zeichen|bild): (?:[^;,{}\n]*\? )?"(\w+)"', datei.read_text("utf-8")):
                self.assertIn(n, alle, datei.name)


@unittest.skipIf(fenster is None, "PyQt6 oder python-xlib fehlt")
class Plaetze(unittest.TestCase):
    frei = (0, 0, 1367, 701)

    def test_viertel_fuellen_den_schirm_ohne_luecke(self):
        r = {n: fenster.platz_in(n, self.frei) for n in fenster.VIERTEL}
        self.assertEqual(r["obenlinks"][2] + r["obenrechts"][2], 1367)
        self.assertEqual(r["obenrechts"][0], r["obenlinks"][2])
        self.assertEqual(r["obenlinks"][3] + r["untenlinks"][3], 701)

    def test_luecke(self):
        """Der Abstand ist am Rand und zwischen zwei Fenstern gleich groß, auch bei ungerader Zahl."""
        try:
            for g in (7, 16):
                fenster.luecke[0] = g
                a, b = (fenster.platz_in(n, self.frei) for n in ("links", "rechts"))
                self.assertEqual((a[0], b[0] - a[0] - a[2], 1367 - b[0] - b[2]), (g, g, g))
                for n in fenster.PLAETZE:
                    self.assertEqual(fenster.welcher_platz(fenster.platz_in(n, self.frei), self.frei), n)
        finally:
            fenster.luecke[0] = 0

    def test_platz_wird_erkannt(self):
        for n in fenster.PLAETZE:
            self.assertEqual(fenster.welcher_platz(fenster.platz_in(n, self.frei), self.frei), n)
        self.assertIsNone(fenster.welcher_platz((200, 100, 600, 400), self.frei))

    def test_nachbar(self):
        a = {1: (800, 0, 800, 450), 2: (0, 450, 800, 450), 3: (800, 450, 800, 450)}
        von = (0, 0, 800, 450)
        self.assertEqual(fenster.nachbar(von, a, "rechts"), 1)
        self.assertEqual(fenster.nachbar(von, a, "unten"), 2)
        self.assertIsNone(fenster.nachbar(von, a, "links"))


if __name__ == "__main__":
    unittest.main()
