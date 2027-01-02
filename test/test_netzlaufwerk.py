"""Prüft Adressen und Meldungen zu Netzlaufwerken und dass „Dateien“ die Anmeldung selbst beantwortet. Braucht weder Bildschirm noch Netz."""
import errno
import os
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gi.repository import Gio, GLib  # noqa: E402

from rastona import dateien as d  # noqa: E402


class Netzlaufwerk(unittest.TestCase):
    def test_gespeichert_wird_nie_ein_passwort(self):
        for uri in ("smb://ich:geheim@nas/Bilder", "smb://WG;ich:geheim@nas/Bilder", "sftp://ich:geheim@nas/home", "davs://ich:geheim@nas/a"):
            self.assertNotIn("geheim", d.merkadresse(uri))
        self.assertNotIn("ich", d.merkadresse("smb://ich@nas/Bilder"))
        self.assertEqual(d.merkadresse("sftp://ich@nas/home"), "sftp://ich@nas/home")
        self.assertEqual(d.merkadresse("file:///home/a@b:c"), "file:///home/a@b:c")

    def test_eingabe(self):
        for text in ("nas/Bilder", r"\\nas\Bilder", "//nas/Bilder", "smb://nas/Bilder", " nas/Bilder "):
            self.assertEqual(d.netzadresse(text), "smb://nas/Bilder", text)
        self.assertEqual(d.netzadresse("nas/Meine Bilder"), "smb://nas/Meine%20Bilder")
        for text in ("", "/", "file:///etc", "https://nas/a"):
            self.assertEqual(d.netzadresse(text), "", text)

    def test_name(self):
        self.assertEqual(d.anzeigename("smb://nas/bilder/").casefold(), "bilder")

    def test_grund(self):
        def fehler(n):
            return types.SimpleNamespace(message="Einhängen gescheitert: " + os.strerror(n), matches=lambda *_: False)
        self.assertIn("findet dein Rechner nicht", d.netzgrund("smb://nas/a", "name", fehler(errno.EINVAL))[0])
        self.assertIn("antwortet nicht", d.netzgrund("smb://nas/a", "still", fehler(errno.EINVAL))[0])
        self.assertEqual(d.netzgrund("smb://nas/", "", fehler(errno.EINVAL))[1], "ordner")
        self.assertEqual(d.netzgrund("smb://nas/a", "", fehler(errno.ENOENT))[1], "ordner")
        self.assertEqual(d.netzgrund("smb://nas/a", "", fehler(errno.EINVAL))[1], "nochmal")

    def test_anmeldung_wartet_auf_die_antwort(self):
        """Ohne stop_emission beantwortet Gio die Frage sofort selbst mit „nicht behandelt“; bis 0.94.0 scheiterte daran jede Anmeldung."""
        fragen, antworten = [], []
        ich = types.SimpleNamespace(nachspiel=None, anmeldung=types.SimpleNamespace(emit=fragen.append), setze=lambda *_: None)
        o = d.Dateien.anmelder(ich)
        o.connect("reply", lambda o, r: antworten.append(r))
        arten = Gio.AskPasswordFlags.NEED_PASSWORD | Gio.AskPasswordFlags.NEED_USERNAME | Gio.AskPasswordFlags.SAVING_SUPPORTED

        def frage(art, *a):
            o.emit(art, *a)
            while GLib.MainContext.default().iteration(False):
                pass
        frage("ask-password", "Wer da?", "ich", "", arten)
        frage("ask-question", "Vertrauen?", ["Ja", "Nein"])
        self.assertEqual((len(fragen), antworten), (2, []))
        d.Dateien.anmeldungFertig(ich, {"name": "ich", "wort": "x", "merken": False})
        self.assertEqual((antworten, o.get_password_save()), ([Gio.MountOperationResult.HANDLED], Gio.PasswordSave.NEVER))
        frage("ask-password", "Wer da?", "ich", "", arten)
        self.assertTrue(fragen[-1]["nochmal"])


if __name__ == "__main__":
    unittest.main()
