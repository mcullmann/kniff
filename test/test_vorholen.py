import unittest

from rastona.vorholen import traegt


class Titel(unittest.TestCase):
    def test_datei_im_titel(self):
        self.assertTrue(traegt("Brief an Oma.odt - LibreOffice Writer", "Brief an Oma.odt"))
        self.assertTrue(traegt("Brief an Oma — Schreibprogramm", "Brief an Oma.odt"))
        self.assertFalse(traegt("Ohne Titel 1 - LibreOffice Writer", "Brief an Oma.odt"))
        self.assertFalse(traegt("Kalender", "a.txt"), "kurze Namen stecken in jedem Titel")


if __name__ == "__main__":
    unittest.main()
