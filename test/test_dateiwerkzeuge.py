"""Prüft Suchausdrücke, Umbenennen nach Muster, Doppelte, Vergleich und Rechte."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock as mock
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import dateiwerkzeuge as w  # noqa: E402

try:
    from rastona import dateien
except ImportError:     # ohne PyQt6
    dateien = None


def z(name, byte=1000, sek=None, gruppe="text", ordner=False):
    return {"name": name, "byte": byte, "sek": time.time() if sek is None else sek, "gruppe": gruppe, "ordner": ordner}


class Suche(unittest.TestCase):
    def test_woerter_und_muster(self):
        self.assertTrue(w.Suche("brief opa").zeile(z("Brief an Opa.odt")))
        self.assertFalse(w.Suche("brief oma").zeile(z("Brief an Opa.odt")))
        self.assertTrue(w.Suche("*.JPG").zeile(z("Meer.jpg")))
        self.assertFalse(w.Suche("*.jpg").zeile(z("Meer.jpg.txt")))
        self.assertTrue(w.Suche(r"re:^bild\s\d+").zeile(z("Bild 12.png")))
        self.assertTrue(w.Suche("re:[").fehler)
        self.assertFalse(w.Suche("re:[").zeile(z("[")))
        self.assertTrue(w.Suche("  ").leer)

    def test_groesse_art_und_zeit(self):
        self.assertTrue(w.Suche("größe:>1,5mb").zeile(z("a", 1_600_000)))
        self.assertFalse(w.Suche("größe:>1.5mb").zeile(z("a", 1_400_000)))
        self.assertTrue(w.Suche("größe:<1kb").zeile(z("a", 10)))
        self.assertTrue(w.Suche("typ:foto").zeile(z("a", gruppe="bild")))
        self.assertTrue(w.Suche("endung:pdf,odt").zeile(z("x.ODT")))
        self.assertTrue(w.Suche("seit:7t").zeile(z("a")))
        self.assertFalse(w.Suche("seit:7t").zeile(z("a", sek=time.time() - 8 * 86400)))
        self.assertTrue(w.Suche("vor:2025").zeile(z("a", sek=datetime(2024, 12, 31).timestamp())))
        # Unfertig Getipptes darf nie abbrechen.
        for text in ("größe:", "größe:>", "größe:1,,2", "seit:", "seit:99999999999j", "typ:", 'inhalt:"', "re:", ":", "*", '"'):
            w.Suche(text).zeile(z("a"))

    def test_inhalt(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.txt"
            p.write_text("Der Vulkan ÄTNA")
            self.assertTrue(w.Suche('inhalt:"vulkan ätna"').text(p))
            self.assertFalse(w.Suche("inhalt:meer").text(p))
            p.write_bytes(b"vulkan\0")
            self.assertFalse(w.Suche("inhalt:vulkan").text(p))


class Umbenennen(unittest.TestCase):
    e = [("IMG_1", ".JPG", datetime(2025, 8, 1, 9, 30).timestamp(), "Urlaub"), ("IMG_2", ".JPG", datetime(2025, 8, 2).timestamp(), "Urlaub")]

    def test_muster(self):
        self.assertEqual(w.neue_namen(self.e, {"form": "{ordner} {nr}", "stellen": 3, "endungklein": True}), ["Urlaub 001.jpg", "Urlaub 002.jpg"])
        self.assertEqual(w.neue_namen(self.e, {"form": "{datum}_{name}"})[0], "2025-08-01_IMG_1.JPG")
        self.assertEqual(w.neue_namen(self.e, {"suchen": r"IMG_(\d)", "ersetzen": r"Foto \1", "regex": True}), ["Foto 1.JPG", "Foto 2.JPG"])
        self.assertEqual(w.neue_namen(self.e, {"suchen": "img_", "ersetzen": r"\1"})[0], r"\11.JPG")
        for o in ({"suchen": "(", "regex": True}, {"suchen": "I", "ersetzen": r"\3", "regex": True}):
            self.assertIsInstance(w.neue_namen(self.e, o), str)


class Ordner(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)

    def test_doppelte(self):
        (self.o / "u").mkdir()
        for n, text, alter in (("eins", "gleich", 5), ("u/zwei", "gleich", 50), ("drei", "anders", 0), ("leer1", "", 0), ("leer2", "", 0)):
            (self.o / n).write_text(text)
            os.utime(self.o / n, (0, time.time() - alter))
        os.link(self.o / "drei", self.o / "drei-fest")
        self.assertEqual(w.doppelte(str(self.o)), [[str(self.o / "u/zwei"), str(self.o / "eins")]])

    def test_vergleich(self):
        a, b = self.o / "a", self.o / "b"
        a.mkdir(), b.mkdir()
        for o, n, text, t in ((a, "nur", "", 100), (a, "neuer", "1", 200), (b, "neuer", "1", 100), (a, "gleich", "1", 100), (b, "gleich", "1", 100), (a, "alt", "1", 100), (b, "alt", "1", 200)):
            (o / n).write_text(text)
            os.utime(o / n, (t, t))
        self.assertEqual(sorted(w.unterschiede(a, b)), ["neuer", "nur"])
        self.assertEqual(w.unterschiede(b, a), ["alt"])

    def test_rechte_machen_dateien_nicht_startbar(self):
        (self.o / "x/y").mkdir(parents=True)
        (self.o / "x/y/d").write_text("")
        os.chmod(self.o / "x/y/d", 0o600)
        w.setze_rechte(str(self.o / "x"), 0o755, True)
        self.assertEqual([oct((self.o / p).stat().st_mode & 0o777) for p in ("x/y", "x/y/d")], ["0o755", "0o644"])

    def test_rechte_sperren_niemanden_aus(self):
        (self.o / "x/y").mkdir(parents=True)
        (self.o / "x/y/d").write_text("")
        w.setze_rechte(str(self.o / "x"), 0o600, True)
        self.assertEqual([oct((self.o / p).stat().st_mode & 0o777) for p in ("x", "x/y", "x/y/d")], ["0o700", "0o700", "0o600"])

    def rufe(self, vorlage, pfade, **mehr):
        return subprocess.run(w.befehl(vorlage, pfade, str(self.o), **mehr), capture_output=True, text=True, cwd=self.o).stdout

    def test_dateiname_wird_nie_zum_befehl(self):
        for name in ("$(touch gehackt).txt", "`touch gehackt`", ";touch gehackt;", "a' ; touch gehackt; '", 'a"; touch gehackt; "', "a b  *", "$1 \\", "zeile\nzwei"):
            pfad = str(self.o / name.replace("/", "_"))
            for vorlage, soll in (("printf '%%s' %f", pfad), ('printf "%%s" "%f"', pfad), ("printf '%%s' '%f'", pfad), ('printf %%s "vor %f nach"', f"vor {pfad} nach"),
                                  ("printf %%s 'vor %f nach'", f"vor {pfad} nach"), ("printf %%s klein-%n", "klein-" + name), ("printf '%%s|' %F", f"{pfad}|b|"),
                                  ('printf "%%s|" "%F"', f"{pfad}|b|"), ("printf '%%s|' '%F'", f"{pfad}|b|"), ('printf %%s "$(printf %%s "%f")"', pfad),
                                  ('x="$(printf %%s "$(printf %%s %f)")"; printf %%s "$x"', pfad), ("printf %%s it\\'s%n", "it's" + name)):
                with self.subTest(name=name, vorlage=vorlage):
                    self.assertEqual(self.rufe(vorlage, [pfad, "b"]), soll)
                    self.assertFalse((self.o / "gehackt").exists())

    def test_name_im_zweiten_befehl(self):
        """Ein weiteres Programm läse den Namen als Befehlstext. Solche Vorlagen laufen nicht; die sichere Form mit Argument schon."""
        for boese in ("sh -c 'cat %f'", 'bash -c "cat %f"', "eval cat %f", "sudo sh -ec 'cat %f'", "/bin/bash -lc \"ls '%f'\"", 'su -c "cat %f"', "su mimi --command='cat %f'", "ssh nas 'ls %n'", "ssh nas ls %n",
                      "echo %f | xargs -I{} sh -c 'cat {}'", "find %d -exec sh -c 'cat {}' ';'", "printf '%%s' %F | xargs -I X bash -c 'cat X'", 'x=$(sh -c "cat %f"); echo $x', 'echo "$(eval ls %f)"',
                      "true && python3 -c 'print(\"%n\")'", "xterm -e 'less %f'", "watch ls %d", "perl -ne 'print \"%n\"' x",
                      "echo cat %f | sh", "printf 'ls %n' | sudo bash -s", "ls %d | tee liste | sh", "sh <<< 'cat %n'", "bash <<<%n", "awk 'BEGIN { system(\"cat %f\") }'", "awk -F: -v a=1 '/%n/' x", "tmux new 'less %f'",
                      "echo %f |& sh", "(echo %f) | sh", "{ echo %f; } | sh", "echo %f | (sh)", "bash <(echo cat %f)", 'sh<<<"cat %f"'):
            self.assertTrue(w.zweimal_gelesen(boese), boese)
        for gut in ("ls %f", "convert %f -resize 50%% klein-%n", "sh -c 'cat \"$1\"' _ %f", "find %d -exec sh -c 'cat \"$1\"' _ {} ';'", "sh %f", "bash skript.sh '%f'", "xterm -e less %f", "ssh -i %f nas",
                    "echo 'sh -c' %f", "tar -c -f x.tar %F", "python3 -m http.server -d %d", "grep -c '%n' liste",
                    "cat %f | sh", "echo %f | tee liste", "echo %f | sh skript.sh", "echo %f || sh", "echo %f; cat x | sh", "awk '{ print $1 }' %f", "awk -v n=%n '{ print n }' %f", "cat <<< %n", "(cat %f) | sh", "bash <(cat %f)", "diff <(ls %f) x", "sh -c 'date +%%F' _ %f", ""):
            self.assertFalse(w.zweimal_gelesen(gut), gut)
        self.assertFalse(w.zweimal_gelesen("sh -c 'date +%F'", True))
        self.assertTrue(w.zweimal_gelesen("sh -c 'ls %f'", True))
        if dateien:         # die eigene Aktion startet dann gar nicht erst
            gesagt = []
            kern = mock.Mock(meldung=mock.Mock(emit=lambda *a: gesagt.append(a)))
            with mock.patch.object(dateien.subprocess, "run") as lauf:
                dateien.Dateien.fuehreAus(kern, {"name": "Zeigen", "befehl": "sh -c 'cat %f'"}, ["file:///x"], "file:///")
            self.assertEqual((lauf.called, len(gesagt)), (False, 1))

    def test_befehl_kleinigkeiten(self):
        self.assertEqual(self.rufe("printf %%s %n", ["/x/-rf"]), "./-rf")
        self.assertEqual(self.rufe("echo a %f %F b", []), "a b\n")
        self.assertEqual(self.rufe("printf '%s %d.' x 5; printf %s %f", ["/x"], nur_allein=True), "x 5./x")
        self.assertEqual(w.befehl("date +%F", ["/x"], "/", True)[2], "date +%F")

    def test_git_laeuft_nur_mit_zustimmung(self):
        if not shutil.which("git") or dateien is None:
            self.skipTest("git oder PyQt6 fehlt")
        o = self.o / "ablage"
        (o / "tief").mkdir(parents=True)

        def git(*a):
            subprocess.run(["git", "-C", str(o), "-c", "user.name=x", "-c", "user.email=x@example.org", *a], check=True, capture_output=True)
        git("init", "-b", "main")
        (o / "tief/a.txt").write_text("eins")
        (o / ".gitattributes").write_text("* filter=f")
        git("add", "."), git("commit", "-m", "x")
        git("config", "filter.f.clean", f"touch {self.o}/gestartet; cat")
        (o / "tief/a.txt").write_text("zwei")
        (o / "tief/neu.txt").write_text("")
        zeilen = [{"uri": (o / "tief" / n).as_uri(), "git": ""} for n in ("a.txt", "neu.txt")]
        blick = mock.Mock(lauf=1, alle=zeilen, d=mock.Mock(e={"gitvertraut": []}, rufe=lambda f: f()))
        dateien.Blick.lies_git(blick, 1, str(o / "tief"))
        self.assertEqual(blick.gitfremd_, str(o.resolve()))
        self.assertFalse((self.o / "gestartet").exists())
        blick.d.e["gitvertraut"].append(str(o.resolve()))
        dateien.Blick.lies_git(blick, 1, str(o / "tief"))
        self.assertEqual(([z["git"] for z in zeilen], blick.zweig_), (["geändert", "neu"], "main"))
        if w.git_kasten(str(o))[0]:     # abgeschottet richtet auch eine nachträglich geänderte Einstellung nichts an
            self.assertFalse((self.o / "gestartet").exists())

    def test_pruefsummen(self):
        (self.o / "p").write_text("abc")
        self.assertEqual(w.pruefsummen(str(self.o / "p"))["md5"], "900150983cd24fb0d6963f7d28e17f72")


if __name__ == "__main__":
    unittest.main()
