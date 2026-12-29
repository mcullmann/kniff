"""Prüft die Ersatzschriften für Word-Dokumente: Listen, Laden mit Prüfsumme, Entfernen. Ohne Internet."""
import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import schriften, windows  # noqa: E402


class Schriften(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        self.quelle = self.o / "quelle"
        eintraege = []
        for name in ("a/A.ttf", "a/OFL.txt", "b/B.ttf"):
            (self.quelle / name).parent.mkdir(parents=True, exist_ok=True)
            (self.quelle / name).write_bytes(name.encode())
            eintraege.append([name, len(name), hashlib.sha256(name.encode()).hexdigest()])
        for m in (mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.o / "d")}), mock.patch.object(schriften, "merke_neu"),
                  mock.patch.dict(schriften.DATEN, {"quelle": self.quelle.as_uri() + "/", "dateien": eintraege})):
            m.start()
            self.addCleanup(m.stop)

    def test_holen_und_entfernen(self):
        self.assertFalse(schriften.geholt())
        schriften.hole()
        self.assertTrue(schriften.geholt())
        self.assertFalse(schriften.halb().exists())
        eigene = schriften.ordner() / "a/Eigene.ttf"
        eigene.write_text("x")
        schriften.hole()        # noch einmal, neben einer eigenen Datei
        self.assertTrue(schriften.geholt())
        schriften.entferne()
        self.assertEqual([p.name for p in schriften.ordner().rglob("*") if p.is_file()], ["Eigene.ttf"])
        eigene.unlink()
        schriften.entferne()
        self.assertFalse((schriften.ordner() / "b").exists())

    def test_beschaedigt(self):
        (self.quelle / "b/B.ttf").write_bytes(b"falsch!")
        with self.assertRaises(OSError):
            schriften.hole()
        self.assertFalse(schriften.ordner().exists(), "halbe Ladung darf nicht sichtbar werden")
        self.assertTrue(0 < schriften.fortschritt() < 100)
        (self.quelle / "b/B.ttf").write_bytes(b"b/B.ttf")
        schriften.hole()
        self.assertTrue(schriften.geholt())

    def test_stand(self):
        s = {a: wie for a, _, wie in schriften.stand({"calibri", "morrow sans"})}
        self.assertEqual((s["Calibri"], s["Aptos"], s["Cambria"]), ("echt", "ersatz", "fehlt"))


class Listen(unittest.TestCase):
    def test_zuordnung(self):
        """Jede Vertretung, die Rastona nennt, steht auch in der Datei für fontconfig; Carlito und Co. kennt fontconfig selbst."""
        conf = (WURZEL / "paket/30-rastona-schriften.conf").read_text("utf-8")
        paare = re.findall(r"<family>([^<]+)</family><accept><family>([^<]+)</family>", conf)
        d = schriften.DATEN
        self.assertEqual([list(p) for p in paare], [p for p in d["gleich"] if p[0].startswith("Aptos")] + d["mehr"])

    def test_dateien(self):
        d = schriften.DATEN
        self.assertRegex(d["quelle"], r"^https://raw\.githubusercontent\.com/open-metric-fonts/open-metric-fonts/[0-9a-f]{40}/fonts/$")
        ordner = {n.split("/")[0] for n, _, _ in d["dateien"]}
        for o in ordner:        # Die Lizenz verlangt, dass ihr Text dabei bleibt.
            self.assertIn(f"{o}/OFL.txt", [n for n, _, _ in d["dateien"]])
        for n, gross, summe in d["dateien"]:
            self.assertRegex(n, r"^[a-z0-9-]+/[\w-]+\.(ttf|txt)$")
            self.assertRegex(summe, r"^[0-9a-f]{64}$")
            self.assertGreater(gross, 0)
        self.assertTrue((WURZEL / "paket/schriften/OFL.txt").is_file())

    def test_pakete(self):
        """Die Datei für fontconfig liegt unter /etc; jede Paketart muss sie mitnehmen und wieder entfernen."""
        self.assertRegex((WURZEL / "paket/pacman-bauen").read_text("utf-8"), r"\.INSTALL usr etc\n")
        self.assertIn("%dir /usr/share/fonts/rastona\n", (WURZEL / "paket/rpm-bauen").read_text("utf-8"))
        self.assertIn("/etc/fonts/*$n*|", (WURZEL / "installieren").read_text("utf-8"))

    def test_wine(self):
        self.assertIn('[HKEY_CURRENT_USER\\Software\\Wine\\Fonts\\Replacements]\r\n"Calibri"="Carlito"\r\n', windows.schriftwerte())


if __name__ == "__main__":
    unittest.main()
