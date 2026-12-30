import unittest

from rastona.fensterplatz import HOECHSTENS, einpassen, kennung, mittig, pruefe


class Fensterplatz(unittest.TestCase):
    def test_jedes_programm_und_jede_fensterart(self):
        self.assertEqual(kennung("rastona-terminal", "rastona-terminal"), "rastona-terminal")
        self.assertEqual(kennung("kate", "kate", "MainWindow#3"), kennung("kate", "kate", "MainWindow#1"))
        self.assertEqual(kennung("Gnome-terminal", "gnome-terminal-server", "gnome-terminal-window-0a1b2c3d-0a1b-0a1b-0a1b-0123456789ab"),
                         "Gnome-terminal/gnome-terminal-server/gnome-terminal-window-")
        self.assertEqual(kennung("thunderbird", "Mail", "3pane"), "thunderbird/Mail/3pane")
        self.assertNotEqual(kennung("thunderbird", "Mail", "3pane"), kennung("thunderbird", "Msgcompose", "Msgcompose"))
        self.assertNotEqual(kennung("steam", fest=True), kennung("steam"))
        self.assertEqual(kennung("rastona-dateien", "rastona-dateien", "rastona-ohne-ort"), "rastona-dateien")

    def test_mitte_bleibt(self):
        self.assertEqual(mittig((100, 100, 400, 300), 800, 600), (-100, -50, 800, 600))
        self.assertEqual(mittig((100, 100, 400, 300), 400, 300), (100, 100, 400, 300))

    def test_kaputte_datei_schadet_nicht(self):
        gut = {"r": [1, 2, 900, 500], "platz": "links", "eigen": False}
        self.assertEqual(pruefe({"rastona-terminal": gut}), {"rastona-terminal": gut})
        for v in (None, [], {"r": [1, 2, 3]}, {"r": [1, 2, 0, 0], "platz": ""}, {"r": [1, 2, "a", 500], "platz": ""}, {"r": [1, 2, True, 500], "platz": ""},
                  {"r": [1, 2, 900, 500], "platz": "mond"}, {"r": [1, 2, 900, 500], "platz": []}, {"r": [1, 2, 900, 500]}):
            self.assertEqual(pruefe({"rastona-terminal": v}), {}, v)
        for d in (None, [], 3, {"": gut}, {"x" * 301: gut}):
            self.assertEqual(pruefe(d), {})
        self.assertEqual(len(pruefe({str(i): gut for i in range(HOECHSTENS + 50)})), HOECHSTENS)

    def test_immer_in_der_freien_flaeche(self):
        frei = (100, 0, 1500, 1000)
        self.assertEqual(einpassen((200, 50, 900, 500), frei), (200, 50, 900, 500))
        self.assertEqual(einpassen((1000, 700, 900, 500), frei), (700, 500, 900, 500))      # rechts liegt jetzt ein Widget
        self.assertEqual(einpassen((-300, -20, 900, 500), frei), (100, 0, 900, 500))
        self.assertEqual(einpassen((0, 0, 4000, 3000), frei), frei)


if __name__ == "__main__":
    unittest.main()
