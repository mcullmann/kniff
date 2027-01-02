"""Letzte Ausgabe im Terminal: an einem nachgebauten Bildschirm, ohne Fenster."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import ausgabe  # noqa: E402

P = "ich@rechner:~$ "


class Schirm:
    """Bildschirmzeilen mit Umbruch wie in VTE: Umbrochene Zeilen kommen ohne Zeilenwechsel zurück."""

    def __init__(self, breite=40):
        self.breite, self.inhalt = breite, [""]
        self.merker = ausgabe.Merker(self.text, lambda: (0, len(self.reihen()) - 1))

    def reihen(self):
        aus = []
        for z in self.inhalt:
            stuecke = [z[i:i + self.breite] for i in range(0, len(z), self.breite)] or [""]
            aus += [(s, False) for s in stuecke[:-1]] + [(stuecke[-1], True)]
        return aus

    def text(self, von, bis):
        return "".join(t + ("\n" if ende else "") for t, ende in self.reihen()[von:bis + 1])

    def zeige(self, t):
        erste, *rest = t.split("\n")
        self.inhalt[-1] += erste
        self.inhalt += rest

    def tippe(self, t, shell=True):
        self.zeige(t)
        self.merker.eingabe(shell)
        self.zeige("\n")

    def letzte(self, server=False, arbeitet=False):
        befehl, aus, ganz, laeuft = self.merker.letzte(server, arbeitet)
        return ausgabe.befehl_in(befehl), "\n".join(aus), ganz, laeuft


class Letzte(unittest.TestCase):
    def setUp(self):
        self.s = Schirm()

    def lauf(self, *paare, prompt=P, shell=True):
        for befehl, aus in paare:
            self.s.zeige(prompt)
            self.s.tippe(befehl, shell)
            self.s.zeige(aus)
        self.s.zeige(prompt)

    def test_nur_der_letzte_befehl(self):
        self.lauf(("ls", "a\nb\n"), ("seq 3", "1\n\n3\n"))
        self.assertEqual(self.s.letzte(), ("seq 3", "1\n\n3", True, False))

    def test_zweimal_dasselbe(self):
        self.lauf(("echo hi", "hi\n"), ("echo hi", "hi\n"))
        self.assertEqual(self.s.letzte()[:2], ("echo hi", "hi"))

    def test_befehl_ohne_ausgabe_zaehlt_nicht(self):
        self.lauf(("ls", "a\nb\n"), ("cd x", ""), ("", ""))
        self.assertEqual(self.s.letzte()[:2], ("ls", "a\nb"))

    def test_ohne_zeilenwechsel_am_ende(self):
        self.lauf(("curl x", '{"a": 1}'))
        self.assertEqual(self.s.letzte()[:2], ("curl x", '{"a": 1}'))

    def test_angefangene_eingabe_stoert_nicht(self):
        self.lauf(("ls", "a\nb\n"))
        self.s.zeige("rm -r")
        self.assertEqual(self.s.letzte()[:2], ("ls", "a\nb"))

    def test_umbrochen(self):
        lang = "echo " + "x" * 90
        self.lauf((lang, "y" * 100 + "\nz\n"))
        self.assertEqual(self.s.letzte()[:2], (lang, "y" * 100 + "\nz"))

    def test_andere_fensterbreite(self):
        self.lauf(("echo " + "v" * 90, "v" * 90 + "\n"), ("ls", "y" * 100 + "\nz\n"))
        for breite in (17, 90):
            self.s.breite = breite
            self.assertEqual(self.s.letzte()[:2], ("ls", "y" * 100 + "\nz"))

    def test_antwort_gehoert_zum_befehl(self):
        self.s.zeige(P)
        self.s.tippe("sudo x")
        self.s.zeige("Passwort: ")
        self.s.tippe("", False)
        self.s.zeige("Weiter? [J/n] ")
        self.s.tippe("j", False)
        self.s.zeige("fertig\n" + P)
        self.assertEqual(self.s.letzte()[:2], ("sudo x", "Passwort: \nWeiter? [J/n] j\nfertig"))

    def test_antwort_an_die_shell_selbst(self):
        self.s.zeige(P)
        self.s.tippe("read a; echo zwei")
        self.s.tippe("ja")
        self.s.zeige("zwei\n" + P)
        self.assertEqual(self.s.letzte()[:2], ("read a; echo zwei", "ja\nzwei"))

    def test_mehrzeiliger_befehl(self):
        self.s.zeige(P)
        for z in ("for i in 1 2; do", "echo $i", "done"):
            self.s.tippe(z)
            self.s.zeige("> " if z != "done" else "1\n2\n" + P)
        self.assertEqual(self.s.letzte()[1], "1\n2")

    def test_eingabezeile_ohne_zeichen(self):
        self.lauf(("ls", "a\n"), ("cd x", ""), prompt="ich: ")
        self.assertEqual(self.s.letzte()[1], "a")

    def test_laeuft_noch(self):
        self.s.zeige(P)
        self.s.tippe("bauen")
        self.s.zeige("eins\nzwei")
        self.assertEqual(self.s.letzte(arbeitet=True), ("bauen", "eins\nzwei", True, True))

    def test_server(self):
        self.s.zeige("Willkommen\n")
        self.lauf(("df", "voll\n"), ("sudo x", "Passwort: "), prompt="root@werkstatt:/# ", shell=False)
        self.s.inhalt[-1] = "Passwort: "
        self.s.tippe("", False)
        self.s.zeige("gut\nroot@werkstatt:/# ")
        self.assertEqual(self.s.letzte(server=True), ("sudo x", "Passwort: \ngut", True, False))

    def test_server_ohne_eingabe(self):
        self.s.zeige("Willkommen\nich@foto:~$ ")
        self.assertEqual(self.s.letzte(server=True)[1], "Willkommen")

    def test_ssh_von_hand(self):
        self.s.zeige(P)
        self.s.tippe("ssh foto")
        self.s.zeige("Willkommen\n")
        self.lauf(("ls", "bild\n"), prompt="ich@foto:~$ ", shell=False)
        self.assertEqual(self.s.letzte(arbeitet=True)[:2], ("ls", "bild"))

    def test_python(self):
        self.s.zeige(P)
        self.s.tippe("python3")
        self.s.zeige("Python 3\n")
        self.lauf(("1+1", "2\n"), ("2+2", "4\n"), prompt=">>> ", shell=False)
        self.assertEqual(self.s.letzte(arbeitet=True)[:2], ("2+2", "4"))

    def test_vorausgetippt(self):
        self.s.zeige(P)
        self.s.tippe("sleep 1; echo a")
        self.s.zeige(f"ls\na\n{P}ls\nb\n{P}")        # „ls“ wurde getippt, während der erste Befehl noch lief
        self.assertEqual(self.s.letzte()[:2], ("ls", "b"))

    def test_kurze_eingabezeile(self):
        self.lauf(("echo $ x", "$ x\n"), prompt="$ ")
        self.assertEqual(self.s.letzte()[1], "$ x")

    def test_zweizeilige_eingabezeile(self):
        self.lauf(("ls", "a\nb\n"), ("cd x", ""), prompt="\n~/bilder main\n❯ ")
        self.assertEqual(self.s.letzte()[:2], ("ls", "a\nb"))
        self.s = Schirm()
        self.lauf(("ls", "a\n"), prompt="┌──(ich)-[~]\n└─$ ")
        self.assertEqual(self.s.letzte()[:2], ("ls", "a"))

    def test_anderer_ordner(self):
        self.s.zeige(P)
        self.s.tippe("cd x; ls")
        self.s.zeige("a\nich@rechner:~/x$ ")
        self.assertEqual(self.s.letzte()[:2], ("cd x; ls", "a"))

    def test_befehlszeile_ist_weg(self):
        self.s.zeige(P)
        self.s.tippe("clear; ls")
        self.s.inhalt = ["a", "b", P]
        self.assertEqual(self.s.letzte()[1:3], ("a\nb", False))

    def test_nach_einem_programm_mit_eigenem_bildschirm(self):
        """Was in tmux getippt wurde, ist danach vom Bildschirm verschwunden."""
        self.lauf(("ls", "a\n"), prompt="ich@foto:~$ ", shell=False)
        self.s.tippe("tmux", False)
        vorher, self.s.inhalt = self.s.inhalt, ["ich@foto:/tmp$ "]
        self.s.tippe("exit", False)
        self.s.inhalt = vorher[:-1] + ["[exited]", "ich@foto:~$ "]
        self.assertEqual(self.s.letzte(server=True)[:3], ("tmux", "[exited]", True))
        self.s.tippe("sleep 5", False)
        self.assertEqual(self.s.letzte(server=True)[1:3], ("[exited]", True))

    def test_nichts_da(self):
        self.assertEqual(self.s.letzte()[1], "")
        self.s.zeige(P)
        self.assertEqual(self.s.letzte()[1], "")


if __name__ == "__main__":
    unittest.main()
