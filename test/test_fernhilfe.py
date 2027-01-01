"""Fernhilfe: der Schalter, was er annimmt und was das Widget daraus abliest. Ohne RustDesk; damit geprüft wurde von Hand (docs/fernhilfe.md)."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import fernhilfe as f  # noqa: E402

EINRICHTEN, SCHALTER = WURZEL / "paket/fernhilfe", WURZEL / "paket/fernhilfe-schalter"


class Ablesen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.o = Path(t.name)
        for n in ("proc", "ort", "heim/.config/rustdesk"):
            (self.o / n).mkdir(parents=True)
        self.sperre("Y")

    def sperre(self, wert):
        (self.o / "heim/.config/rustdesk/RustDesk2.toml").write_text(f"serial = 0\n\n[options]\nstop-service = '{wert}'\n" if wert else "[options]\n")

    def vorgang(self, nr, *aufruf, name="rustdesk"):
        p = self.o / "proc" / str(nr)
        p.mkdir()
        (p / "comm").write_text(name + "\n")
        (p / "cmdline").write_bytes(b"".join(a.encode() + b"\0" for a in aufruf))

    def sieh(self):
        return f.sieh_nach(self.o / "proc", self.o / "ort", self.o / "frist", self.o / "heim")

    def test_aus(self):
        self.vorgang(7, "bash", name="bash")
        s = self.sieh()
        self.assertEqual((s["stand"], s["verbunden"], s["frist"], s["um"]), ("aus", False, False, ""))

    def test_an_mit_frist_und_verbindung(self):
        (self.o / "frist").write_text("99999999999\n")
        self.assertEqual(self.sieh()["stand"], "startet")
        self.vorgang(1, "/usr/bin/rustdesk", "--service")
        self.vorgang(2, "/usr/share/rustdesk/rustdesk", "--server")
        s = self.sieh()
        self.assertEqual((s["stand"], s["verbunden"], s["frist"]), ("an", False, True))
        self.assertRegex(s["um"], r"^\d\d:\d\d$")
        self.vorgang(3, "/usr/share/rustdesk/rustdesk", "--cm")
        self.assertTrue(self.sieh()["verbunden"])

    def test_abgelaufene_frist_nennt_keine_uhrzeit(self):
        (self.o / "frist").write_text("1\n")
        s = self.sieh()
        self.assertEqual((s["frist"], s["um"]), (True, ""))

    def test_laufender_dienst_zaehlt_mehr_als_die_marke(self):
        """Wer RustDesk an Rastona vorbei startet, soll hier trotzdem „an“ sehen und ausschalten können."""
        self.vorgang(2, "/usr/share/rustdesk/rustdesk", "--server")
        self.assertEqual(self.sieh()["stand"], "an")

    def test_offenes_fenster_von_rustdesk(self):
        self.vorgang(5, "rustdesk")
        self.assertEqual(self.sieh()["stand"], "aus")
        self.sperre("")
        self.assertEqual(self.sieh()["stand"], "an")

    def test_beendeter_vorgang_zaehlt_nicht(self):
        self.sperre("")
        self.vorgang(5)
        self.assertEqual(self.sieh()["stand"], "aus")

    def test_alte_fassung(self):
        for text, alt in (("1.4.8", True), (f.FASSUNG, False), ("1.10.0", False), ("", False)):
            (self.o / "ort/fassung").write_text(text)
            self.assertEqual(self.sieh()["alt"], alt, text)


class Skripte(unittest.TestCase):
    def test_gleiche_fassung_und_vollstaendige_pruefsummen(self):
        t = EINRICHTEN.read_text("utf-8")
        self.assertIn(f"\nfassung={f.FASSUNG}\n", t)
        summen = re.findall(r"summe=(\S+) ;;", t)
        self.assertEqual((len(summen), len(set(summen))), (7, 7))
        self.assertTrue(all(re.fullmatch("[0-9a-f]{64}", s) for s in summen))

    def test_beide_sind_ausfuehrbar_und_lesbar(self):
        for p in (EINRICHTEN, SCHALTER):
            self.assertTrue(os.access(p, os.X_OK), p)
            self.assertEqual(subprocess.run(["sh", "-n", p]).returncode, 0)

    def schalte(self, *a):
        """Mit „id“, das immer root meldet, in einem Ordner ohne Einrichtung."""
        with tempfile.TemporaryDirectory() as o:
            t = SCHALTER.read_text("utf-8").replace("PATH=/usr/sbin", f"PATH={o}/bin:/usr/sbin").replace("/var/lib/rastona-fernhilfe", o + "/ort").replace("/run/rastona-fernhilfe-an", o + "/frist")
            (Path(o) / "bin").mkdir()
            for n in ("id", "systemctl", "systemd-run", "pkill", "runuser", "getent", "ps"):
                (Path(o) / "bin" / n).write_text("#!/bin/sh\n" + ("echo 0\n" if n == "id" else f'echo "{n} $*" >> {o}/tat\n'))
                (Path(o) / "bin" / n).chmod(0o755)
            (Path(o) / "s").write_text(t)
            r = subprocess.run(["sh", o + "/s", *a], capture_output=True, text=True).returncode
            return r, (Path(o) / "tat").read_text() if (Path(o) / "tat").exists() else ""

    def test_schalter_nimmt_nur_feste_angaben(self):
        for a in ((), ("an",), ("an", ""), ("an", "-1"), ("an", "1;id"), ("an", "169"), ("an", "9999999999"), ("los",), ("--help",)):
            self.assertEqual(self.schalte(*a), (2, ""), a)

    def test_ohne_einrichtung_geht_nichts_an(self):
        self.assertEqual(self.schalte("an", "4"), (3, ""))

    def test_aus_geht_immer(self):
        code, tat = self.schalte("aus")
        self.assertEqual(code, 0)
        self.assertIn("pkill -KILL -x rustdesk", tat)


class Passwort(unittest.TestCase):
    def test_vorschlag(self):
        w = f.wortvorschlag()
        self.assertRegex(w, r"^([a-km-np-z2-9]{3}-){3}[a-km-np-z2-9]{3}$")
        self.assertNotEqual(w, f.wortvorschlag())

    def test_steht_nie_im_aufruf(self):
        class H(f.Fernhilfe):
            fernhilfeGeaendert = mock.Mock()
            fern = {"geht": True, "vorhanden": False}
            fern_tut = fern_fehler = ""
            k = mock.Mock()
        h = H()
        with mock.patch.object(f, "helfer", lambda n: "/x/" + n):
            f.Fernhilfe.fernhilfeEinrichten(h, "kurz")
            f.Fernhilfe.fernhilfeEinrichten(h, "")
            f.Fernhilfe.fernhilfeEinrichten(h, "zeile eins\nzeile zwei")
            h.k.befehle.los.assert_not_called()
            f.Fernhilfe.fernhilfeEinrichten(h, "lang-genug-7")
        befehl, _, eingabe = h.k.befehle.los.call_args.args
        self.assertEqual((befehl, eingabe), (["pkexec", "/x/fernhilfe", "einrichten"], "lang-genug-7\n"))


if __name__ == "__main__":
    unittest.main()
