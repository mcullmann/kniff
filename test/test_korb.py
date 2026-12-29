"""Der Papierkorb der Leiste: was hineindarf, und der Weg zurück."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import korb  # noqa: E402


def laufe(a):
    a.start()
    a.join(10)
    assert not a.is_alive()
    return a


class Wurf(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ort = Path(t.name)

    def test_gesperrtes_bleibt_liegen(self):
        """Der eigentliche Wurf ist ersetzt: Schlägt der Schutz fehl, geht trotzdem nichts verloren."""
        dok = self.ort / "Dokumente"
        dok.mkdir()
        (self.ort / "a.txt").write_text("a")
        with mock.patch.object(korb, "besondere_ordner", lambda: [str(dok)]), mock.patch.object(korb.messen.Path, "home", lambda: self.ort), \
                mock.patch.object(korb.dateiarbeit.Auftrag, "_papierkorb", lambda a, q: a.zurueck.append(("korb", q, 0))):
            a = laufe(korb.Wurf([p.as_uri() for p in (dok, self.ort / ".ssh", self.ort, Path("/etc"), self.ort / "a.txt")] + ["smb://rechner/x"]))
        self.assertEqual([f.get_basename() for _, f, _ in a.zurueck], ["a.txt"])
        self.assertEqual(len(a.nicht), 5, a.nicht)

    def test_ohne_papierkorb_wird_nichts_geloescht(self):
        datei = self.ort / "a.txt"
        datei.write_text("a")

        def geht_nicht(a, q):
            if a.frag("endgueltig", name=q.get_basename()) == "loeschen":
                a._loeschen(q)
        with mock.patch.object(korb.messen, "gesperrt", lambda *_: ""), mock.patch.object(korb.dateiarbeit.Auftrag, "_papierkorb", geht_nicht):
            a = laufe(korb.Wurf([datei.as_uri()]))
        self.assertTrue(datei.exists())
        self.assertIn("keinen Papierkorb", a.nicht[0])


if __name__ == "__main__":
    unittest.main()
