"""Was Rastona von selbst erledigt (hausmeister.py), dazu die Auskünfte und Farbfilter für Experten."""
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import design, einstellungen, schirme  # noqa: E402

try:
    from rastona import auskunft, hausmeister
except ImportError:
    auskunft = hausmeister = None
KATALOG = json.loads((WURZEL / "rastona/daten/system.json").read_text("utf-8"))


@unittest.skipUnless(hausmeister, "PyQt6 oder python-xlib fehlt")
class Hausmeister(unittest.TestCase):
    def test_papierkorb_loescht_nur_altes(self):
        jetzt = datetime.datetime(2026, 12, 26, 12)
        with tempfile.TemporaryDirectory() as t:
            korb, fremd = Path(t) / "Trash", Path(t) / "fremd"
            for o in (korb / "files", korb / "info", fremd):
                o.mkdir(parents=True)
            (fremd / "bleibt.txt").write_text("x")

            def wirf(name, wann, ordner=False):
                (korb / "info" / f"{name}.trashinfo").write_text(f"[Trash Info]\nPath=/x/{name}\n" + (f"DeletionDate={wann}\n" if wann else ""))
                p = korb / "files" / name
                if ordner:
                    (p / "innen").mkdir(parents=True)
                    (p / "innen/a").write_text("x")
                    (p / "verweis").symlink_to(fremd)
                    (p / "innen").chmod(0o500)
                else:
                    p.write_text("x")
            wirf("alt", "2026-11-01T10:00:00")
            wirf("altordner", "2026-11-01T10:00:00", True)
            wirf("neu", "2026-12-20T10:00:00")
            wirf("ohne", "")
            wirf("unsinn", "gestern")
            wirf("zukunft", "2036-01-01T00:00:00")
            (korb / "files/verweis").symlink_to(fremd)
            (korb / "info/verweis.trashinfo").write_text("[Trash Info]\nPath=/x/v\nDeletionDate=2020-01-01T00:00:00\n")
            self.assertEqual(hausmeister.raeume_korb(korb, 0, jetzt), 0)
            self.assertEqual(hausmeister.raeume_korb(korb, 30, jetzt), 3)
            self.assertEqual(sorted(p.name for p in (korb / "files").iterdir()), ["neu", "ohne", "unsinn", "zukunft"])
            self.assertEqual(sorted(p.stem for p in (korb / "info").iterdir()), ["neu", "ohne", "unsinn", "zukunft"])
            self.assertTrue((fremd / "bleibt.txt").exists())
            self.assertEqual(hausmeister.raeume_korb(Path(t) / "fehlt", 30, jetzt), 0)

    def test_papierkorb_loescht_nie_sich_selbst(self):
        """Befund des Prüfmeisters: Ein Zettel namens „...trashinfo“ zeigt auf den Papierkorb selbst."""
        with tempfile.TemporaryDirectory() as t:
            korb = Path(t) / "Trash"
            for o in ("files", "info"):
                (korb / o).mkdir(parents=True)
            (korb / "files/frisch").write_text("x")
            for n in (".trashinfo", "..trashinfo", "...trashinfo"):
                (korb / "info" / n).write_text("[Trash Info]\nPath=/x\nDeletionDate=2020-01-01T00:00:00\n")
            self.assertEqual(hausmeister.raeume_korb(korb, 7), 0)
            self.assertTrue((korb / "files/frisch").exists())
            self.assertEqual(len(list((korb / "info").iterdir())), 3)

    def test_geraete(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            self.assertEqual(hausmeister.geraete(w), {"akku": False, "deckel": False, "touchpad": False, "lichttastatur": False})
            for n, art, wo in (("AC", "Mains", ""), ("maus", "Battery", "Device")):
                (w / "sys/class/power_supply" / n).mkdir(parents=True)
                (w / "sys/class/power_supply" / n / "type").write_text(art + "\n")
                (w / "sys/class/power_supply" / n / "scope").write_text(wo + "\n")
            self.assertFalse(hausmeister.geraete(w)["akku"])        # der Akku einer Funkmaus zählt nicht
            (w / "sys/class/power_supply/BAT0").mkdir()
            (w / "sys/class/power_supply/BAT0/type").write_text("Battery\n")
            (w / "proc/bus/input").mkdir(parents=True)
            (w / "proc/bus/input/devices").write_text('N: Name="Lid Switch"\n\nN: Name="ELAN0501:00 04F3:3060 Touchpad"\n')
            self.assertEqual(hausmeister.geraete(w), {"akku": True, "deckel": True, "touchpad": True, "lichttastatur": False})

    def test_tonmodule(self):
        text = "1\tmodule-null-sink\tsink_name=laut\n25\tmodule-combine-sink\tsink_name=rastona_alle sink_properties=x\n26\tmodule-combine-sink\tsink_name=eigene\n"
        self.assertEqual(hausmeister.module(text), {"ton.alle": ["25"], "ton.ruhig": [], "hilfe.mono": []})

    def test_druckvorgaben(self):
        z = auskunft.druckvorgaben("PageSize/Media Size: Letter *A4 Custom.WIDTHxHEIGHT\nDuplex/2-Sided Printing: *None DuplexNoTumble DuplexTumble\nOption1/X: *a b\nMediaType/T: *Plain\n")
        self.assertEqual([(a["id"], a["wert"], len(a["werte"])) for a in z], [("PageSize", "A4", 2), ("Duplex", "None", 3)])

    def test_xfassung(self):
        self.assertEqual(auskunft.xfassung(12101011), "21.1.11")
        self.assertEqual(auskunft.xfassung(12013000), "1.20.13")

    def test_farbfilter(self):
        self.assertEqual(design.farbfilter(""), "")
        self.assertEqual(design.farbfilter("umkehren"), "")         # das macht die Farbtabelle, auch ohne Grafikkarte
        for a in ("grau", "rot", "gruen", "blau"):
            self.assertIn("window_shader", design.farbfilter(a))
            for z in range(3):      # Grau bleibt Grau
                if a != "grau":
                    self.assertAlmostEqual(sum(design.FARBSCHWAECHE[a][0][3 * z:3 * z + 3]), 1, places=2)

    def test_umkehren_und_uebergang(self):
        r = schirme.rampe(256, umkehren=True)[0]
        self.assertEqual((r[0], r[255]), (65535, 0))
        self.assertEqual(schirme.nachtanteil(1200, 1200, 420, 0), 1)
        self.assertLess(schirme.nachtanteil(1230, 1200, 420, 120), .3)

    def test_anordnungen_ueberstehen_das_laden(self):
        lage = [{"name": "HDMI-1", "an": True, "haupt": True, "x": 0, "y": 0, "modus": "1920x1080", "rate": 60.0, "drehung": "normal", "spiegel": "normal", "groesse": 100, "gleich": False}]
        gut = {"fuer": "HDMI-1:abc", "lage": lage}
        aus = einstellungen.gueltig({"bildschirme": {"namen": {"Büro": gut, "kaputt": {"fuer": 3, "lage": lage}, "leer": {"fuer": "x", "lage": []}, "liste": []}}, "system": {"formate": "de_DE.UTF-8"}})
        self.assertEqual(aus["bildschirme"], {"namen": {"Büro": gut}})
        self.assertEqual(aus["system"]["formate"], "de_DE.UTF-8")

    def test_nur_nennt_bekannte_geraete(self):
        for s in KATALOG:
            for t in s["teile"]:
                for o in t.get("optionen", []):
                    self.assertIn(o.get("nur", "akku"), hausmeister.geraete(), o["id"])


if __name__ == "__main__":
    unittest.main()
