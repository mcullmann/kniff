import unittest

from rastona.fensterplatz import einpassen, gehoert_dazu, pruefe


class Fensterplatz(unittest.TestCase):
    def test_nur_eigene_fenster(self):
        self.assertTrue(all(map(gehoert_dazu, ("rastona-terminal", "rastona-dateien", "rastona-server-musik"))))
        self.assertFalse(any(map(gehoert_dazu, ("rastona", "firefox", "rastona-hilfe", ""))))

    def test_kaputte_datei_schadet_nicht(self):
        gut = {"r": [1, 2, 900, 500], "platz": "links"}
        self.assertEqual(pruefe({"rastona-terminal": gut}), {"rastona-terminal": gut})
        for v in (None, [], {"r": [1, 2, 3]}, {"r": [1, 2, 0, 0], "platz": ""}, {"r": [1, 2, "a", 500], "platz": ""}, {"r": [1, 2, True, 500], "platz": ""},
                  {"r": [1, 2, 900, 500], "platz": "mond"}, {"r": [1, 2, 900, 500], "platz": []}, {"r": [1, 2, 900, 500]}):
            self.assertEqual(pruefe({"rastona-terminal": v}), {}, v)
        for d in (None, [], 3, {"firefox": gut}):
            self.assertEqual(pruefe(d), {})

    def test_immer_in_der_freien_flaeche(self):
        frei = (100, 0, 1500, 1000)
        self.assertEqual(einpassen((200, 50, 900, 500), frei), (200, 50, 900, 500))
        self.assertEqual(einpassen((1000, 700, 900, 500), frei), (700, 500, 900, 500))      # rechts liegt jetzt ein Widget
        self.assertEqual(einpassen((-300, -20, 900, 500), frei), (100, 0, 900, 500))
        self.assertEqual(einpassen((0, 0, 4000, 3000), frei), frei)


if __name__ == "__main__":
    unittest.main()
