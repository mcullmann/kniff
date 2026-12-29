"""Prüft die Aufteilung der Fläche ohne Bildschirm."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona.anordnung import Anordnung  # noqa: E402

FLAECHE = (10, 20, 1601, 901)


def flaeche(r):
    return r[2] * r[3]


class Aufteilung(unittest.TestCase):
    def fuelle(self, n, art="teilen", **mehr):
        a = Anordnung(art, 60)
        for i in range(1, n + 1):
            self.assertTrue(a.dazu(i, i - 1, FLAECHE, **mehr))
        return a

    def pruefe_dicht(self, lagen):
        """Keine Lücke, keine Überdeckung."""
        self.assertEqual(sum(map(flaeche, lagen.values())), flaeche(FLAECHE))
        alle = list(lagen.values())
        for i, a in enumerate(alle):
            for b in alle[:i]:
                self.assertFalse(min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) and min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]))

    def test_arten(self):
        self.assertEqual(self.fuelle(1).lagen(FLAECHE), {1: FLAECHE})
        l = self.fuelle(3).lagen(FLAECHE)
        self.assertEqual((l[1][3], l[2][0], l[3][0]), (901, l[3][0], l[2][0]))      # links eins, rechts zwei übereinander
        l = self.fuelle(3, "haupt").lagen(FLAECHE)
        self.assertEqual((l[1][2], l[1][3], l[2][0]), (round(1601 * .6), 901, l[3][0]))
        l = self.fuelle(3, "spalten").lagen(FLAECHE)
        self.assertTrue(all(r[3] == 901 and abs(r[2] - 1601 / 3) < 2 for r in l.values()))

    def test_zufall(self):
        """Nach beliebigen Eingriffen bleibt die Fläche lückenlos gefüllt."""
        z = random.Random(5)
        for art in ("teilen", "haupt", "spalten"):
            a, naechstes = Anordnung(art), 1
            for _ in range(600):
                da = a.fenster()
                was = z.choice(("dazu", "dazu", "weg", "tausche", "drehe", "kante", "ziehe"))
                if was == "dazu":
                    self.assertEqual(a.dazu(naechstes, z.choice(da or [0]), FLAECHE), naechstes in a)
                    naechstes += 1
                elif was == "weg" and da:
                    a.weg(z.choice(da))
                elif len(da) > 1:
                    n, m = z.sample(da, 2)
                    if was == "tausche":
                        vorher = a.lagen(FLAECHE)
                        a.tausche(n, m)
                        self.assertEqual((a.lagen(FLAECHE)[n], a.lagen(FLAECHE)[m]), (vorher[m], vorher[n]))
                    elif was == "drehe":
                        a.drehe(n)
                    elif was == "kante" and art == "teilen":
                        a.an_kante(n, z.random() < .5)
                    elif was == "ziehe":
                        a.ziehe_kante(n, z.choice(("links", "rechts", "oben", "unten")), z.randint(-300, 300), FLAECHE)
                self.assertEqual(len(a.fenster()), len(set(a.fenster())))
                if a.fenster():
                    self.pruefe_dicht(a.lagen(FLAECHE))
                    self.pruefe_dicht(a.lagen(FLAECHE, sichtbar=set(z.sample(a.fenster(), z.randint(1, len(a.fenster()))))))

    def test_verkleinertes_kommt_an_seinen_platz_zurueck(self):
        a = self.fuelle(4)
        vorher = a.lagen(FLAECHE)
        self.assertNotIn(2, a.lagen(FLAECHE, sichtbar={1, 3, 4}))
        self.assertEqual(a.lagen(FLAECHE), vorher)

    def test_kante_folgt_der_maus(self):
        a = self.fuelle(3)
        l = a.lagen(FLAECHE)
        self.assertTrue(a.ziehe_kante(2, "links", -100, FLAECHE))
        n = a.lagen(FLAECHE)
        self.assertAlmostEqual(n[2][0], l[2][0] - 100, delta=1)
        self.assertEqual(n[3][0], n[2][0])
        self.assertFalse(a.ziehe_kante(1, "links", 50, FLAECHE))       # am Bildschirmrand gibt es keinen Nachbarn

    def test_mindestgroesse_und_voll(self):
        a = self.fuelle(2, mindest={2: (1000, 100)})
        self.assertEqual(a.lagen(FLAECHE, mindest={2: (1000, 100)})[2][2], 1000)
        self.assertFalse(a.dazu(3, 1, (0, 0, 800, 200)), "zu klein zum Teilen")
        self.assertNotIn(3, a)

    def test_kein_fenster_schrumpft_auf_nichts(self):
        """Neben Fenstern mit großer Mindestgröße bleibt auch von denen etwas zu sehen, die keine nennen."""
        flaeche, mass = (0, 0, 1366, 696), {1: (660, 400), 3: (660, 400)}
        a = Anordnung()
        for n in (1, 2, 3):
            a.dazu(n, n - 1, flaeche, mindest=mass)
        vorher = a.lagen(flaeche, mindest=mass)
        z = random.Random(3)
        for n in a.fenster():
            if not a.wenn_es_passt(lambda n=n: a.drehe(n), flaeche, 0, None, mass):
                self.assertEqual(a.lagen(flaeche, mindest=mass), vorher)
            vorher = a.lagen(flaeche, mindest=mass)
        for _ in range(1500):
            a, mass, luecke = Anordnung(z.choice(("teilen", "haupt", "spalten"))), {}, z.choice((0, 12))
            for n in range(1, z.randint(3, 8)):
                mass[n] = z.choice(((0, 0), (500, 300), (360, 190), (660, 400)))
                a.dazu(n, z.choice(a.fenster() or [0]), flaeche, None, mass, luecke)
                for f, r in a.lagen(flaeche, luecke, None, mass).items():      # beim Öffnen behält jedes seine kleinste Größe
                    self.assertGreaterEqual(r[2] + 1, max(mass[f][0], 150))
                    self.assertGreaterEqual(r[3] + 1, max(mass[f][1], 90))
            for n in a.fenster():
                a.drehe(n)      # auch ohne Rücksicht auf den Platz verschwindet keines
                self.assertTrue(all(r[2] >= 25 and r[3] >= 25 for r in a.lagen(flaeche, luecke, None, mass).values()))

    def test_luecke(self):
        l = self.fuelle(2).lagen(FLAECHE, 10)
        self.assertEqual((l[1][0], l[2][0] - l[1][0] - l[1][2], 1611 - l[2][0] - l[2][2]), (20, 10, 10))


if __name__ == "__main__":
    unittest.main()
