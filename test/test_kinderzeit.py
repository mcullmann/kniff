"""Prüft die Bildschirmzeit ohne Bildschirm und ohne Rechte: Rechnen, Warnen, Beenden und alles, was vor dem Aussperren schützt."""
import grp
import json
import os
import pwd
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import kinderzeit as z  # noqa: E402

MO = datetime(2026, 12, 28, 15, 0)      # ein Montag


def person(uid):
    return pwd.struct_passwd(("mia", "x", uid, uid, "Mia", "/home/mia", "/bin/bash"))


MIA = person(1001)


def regel(minuten=60, schlaf=None, an=True):
    return {"an": an, "minuten": [minuten] * 7, "schlaf": [schlaf] * 7}


def tag(benutzt=0, dazu=0):
    return {"benutzt": benutzt * 60.0, "dazu": dazu * 60.0, "bitten": 0}


class Rechnen(unittest.TestCase):
    def rest(self, r, heute=None, frei=None, jetzt=MO):
        l = z.lage(r, heute or tag(), frei, jetzt)
        return None if l["rest"] is None else l["rest"] / 60, l["grund"], l["bis"]

    def test_tageszeit(self):
        self.assertEqual(self.rest(regel(60), tag(20)), (40, "zeit", ""))
        self.assertEqual(self.rest(regel(60), tag(90)), (0, "zeit", ""))
        self.assertEqual(self.rest(regel(None)), (None, "", ""))
        self.assertEqual(self.rest(regel(0)), (0, "zeit", ""))

    def test_schlafenszeit(self):
        r = regel(None, ["20:00", "07:00"])
        self.assertEqual(self.rest(r), (300, "schlaf", "07:00"))
        for uhr, erwartet in (((20, 0), 0), ((23, 59), 0), ((6, 59), 0), ((7, 0), 13 * 60)):
            self.assertEqual(self.rest(r, jetzt=MO.replace(hour=uhr[0], minute=uhr[1]))[0], erwartet, uhr)

    def test_nacht_gehoert_zum_abend(self):
        r = regel(None)
        r["schlaf"][4] = ["22:00", "09:00"]         # nur Freitagabend
        fr = MO + timedelta(days=4)
        self.assertEqual(self.rest(r, jetzt=fr.replace(hour=23))[0], 0)
        self.assertEqual(self.rest(r, jetzt=(fr + timedelta(days=1)).replace(hour=8))[0], 0)
        self.assertGreater(self.rest(r, jetzt=(fr + timedelta(days=1)).replace(hour=23))[0], 0)

    def test_mittagsruhe(self):
        self.assertEqual(self.rest(regel(None, ["14:00", "16:00"])), (0, "schlaf", "16:00"))

    def test_nachlegen(self):
        for r, heute, jetzt in ((regel(60), tag(60), MO), (regel(60), tag(95), MO), (regel(60), tag(50), MO), (regel(0), tag(), MO), (regel(None, ["14:00", "16:00"]), tag(), MO),
                                (regel(60, ["15:10", "07:00"]), tag(20), MO), (regel(60, ["15:10", "07:00"]), tag(200), MO)):
            vorher = z.lage(r, heute, None, jetzt)["rest"]
            neu, frei = z.lege_nach(r, heute, None, jetzt, 30)
            self.assertAlmostEqual(z.lage(r, neu, frei, jetzt)["rest"], vorher + 1800, delta=1, msg=(r, heute, jetzt))
            wieder, frei = z.lege_nach(r, neu, frei, jetzt, 0)
            self.assertAlmostEqual(z.lage(r, wieder, frei, jetzt)["rest"], vorher, delta=1)

    def test_kurz_vor_mitternacht_zaehlt_der_naechste_tag(self):
        spaet = MO.replace(hour=23, minute=50)
        r = {**regel(None), "minuten": [None, 0, 45, None, None, None, None]}
        self.assertEqual(self.rest(r, jetzt=spaet)[:2], (10, "zeit"))                            # Montag frei, Dienstag gar nicht
        self.assertEqual(self.rest(r, jetzt=MO.replace(hour=23, minute=29))[0], None)            # vorher zählt nur heute
        self.assertEqual(self.rest(regel(60), tag(20), jetzt=spaet)[0], 70)
        self.assertEqual(self.rest(regel(60), tag(55), jetzt=spaet)[0], 5)                       # heute ist schon vorher Schluss
        self.assertEqual(self.rest({**r, "schlaf": [["23:55", "07:00"]] * 7}, jetzt=spaet), (5, "schlaf", "07:00"))
        neu, frei = z.lege_nach(regel(0), tag(), None, spaet, 30)
        self.assertEqual(self.rest(regel(0), neu, frei, spaet)[0], 30)
        neu, frei = z.lege_nach(regel(60), tag(60), None, spaet, 30)                             # reicht bis in den neuen Tag, dessen Zeit kommt dazu
        self.assertEqual(self.rest(regel(60), neu, frei, spaet)[0], 70)

    def test_nachgelegtes_gilt_ueber_mitternacht(self):
        jetzt = MO.replace(hour=23, minute=50)
        _neu, frei = z.lege_nach(regel(0), tag(), None, jetzt, 30)
        self.assertGreater(z.lage(regel(0), tag(), frei, jetzt + timedelta(minutes=20))["rest"], 500)
        self.assertEqual(z.lage(regel(0), tag(), frei, jetzt + timedelta(minutes=31))["rest"], 0)

    def test_dauer(self):
        self.assertEqual([z.dauer(s) for s in (0, 1, 60, 61, 3600, 5400)], ["0 Minuten", "1 Minute", "1 Minute", "2 Minuten", "1 Std.", "1 Std. 30 Min."])


class Regeln(unittest.TestCase):
    def test_falsches(self):
        for k in (None, {}, {"an": 1}, {**regel(), "minuten": [60]}, {**regel(), "minuten": [True] * 7}, regel(1440), regel(-1), regel("60"), regel(60, ["25:00", "07:00"]), regel(60, ["20:00"]), regel(60, ["20:00", "20:00"])):
            with self.assertRaises(ValueError, msg=k):
                z.pruefe_konto(k)

    def test_beschaedigte_datei_heisst_keine_grenze(self):
        with tempfile.TemporaryDirectory() as o:
            d = Path(o) / "r.json"
            for text in ("", "{", "[]", '{"konten": 3}', '{"konten": {"mia": 5}}'):
                d.write_text(text)
                with mock.patch("sys.stderr"):
                    self.assertEqual(z.lies_regeln(d), {})

    def test_verwalter_nie(self):
        def gruppen(namen):
            nr = {900 + i: n for i, n in enumerate(namen)}
            return mock.patch.multiple(os, getgrouplist=lambda *_: list(nr)), mock.patch.object(grp, "getgrgid", lambda g: grp.struct_group((nr[g], "x", g, [])))
        for namen, geht in ((["mia"], True), (["mia", "audio"], True), (["mia", "sudo"], False), (["wheel"], False), (["admin"], False)):
            a, b = gruppen(namen)
            with a, b:
                self.assertEqual(z.begrenzbar(MIA), geht, namen)
                self.assertFalse(z.begrenzbar(person(0)))
                self.assertFalse(z.begrenzbar(person(999)))


class Ausweg(unittest.TestCase):
    """Niemand darf sich aussperren, auch nicht dort, wo das einzige Konto keine Verwaltungsrechte hat."""
    @staticmethod
    def konten(*namen):
        return [pwd.struct_passwd((n, "x", 0 if n == "root" else 1000 + i, 1000, n, "/", "/bin/bash")) for i, n in enumerate(namen)]

    def grund(self, begrenzt, namen, zu=(), eltern=()):
        return z.ohne_ausweg(set(begrenzt), self.konten(*namen), set(zu), lambda p: p.pw_name in eltern)

    def test_faelle(self):
        self.assertIn("kein Konto ohne Grenze", self.grund(["papa"], ["root", "papa"]))                      # Debian mit root-Passwort, ein Konto
        self.assertIn("kein Konto ohne Grenze", self.grund(["papa", "mia"], ["root", "papa", "mia"]))
        self.assertEqual(self.grund(["mia"], ["root", "papa", "mia"]), "")                                   # root hat ein Passwort
        self.assertIn("wieder ausschalten", self.grund(["mia"], ["root", "papa", "mia"], zu=["root"]))       # niemand verwaltet
        self.assertEqual(self.grund(["mia"], ["root", "papa", "mia"], zu=["root"], eltern=["papa"]), "")     # Mint, Ubuntu
        self.assertIn("kein Konto ohne Grenze", self.grund(["mia"], ["root", "papa", "mia"], zu=["papa"], eltern=["papa"]))
        self.assertIn("wieder ausschalten", self.grund(["mia"], ["root", "papa", "oma", "mia"], zu=["root", "papa"], eltern=["papa"]))

    def test_gesperrte_konten(self):
        with tempfile.TemporaryDirectory() as o:
            d = Path(o) / "shadow"
            d.write_text("root:!:1::::::\npapa:$y$abc:1:0:99999:7:::\nleer::1::::::\ndienst:*:1::::::\nalt:$y$abc:1::::100:20000:\nneu:$y$abc:1:::::20002:\n", "utf-8")
            self.assertEqual(z.gesperrte(d, 20001), {"root", "dienst", "alt"})
            self.assertEqual(z.gesperrte(d, 20002), {"root", "dienst", "alt", "neu"})
            self.assertEqual(z.gesperrte(Path(o) / "fehlt"), set())

    def test_setze_lehnt_ab(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.object(z, "REGELN", Path(o) / "r.json"), mock.patch.object(z, "konto", lambda _n: MIA), \
                mock.patch.object(z, "begrenzbar", lambda _p: True), mock.patch.object(z, "ohne_ausweg", lambda _n: "geht nicht"), mock.patch.object(z, "systemctl") as s:
            with self.assertRaisesRegex(ValueError, "geht nicht"):
                z.setze({"mia": regel()})
            self.assertFalse((Path(o) / "r.json").exists())
            s.return_value.returncode = 0
            z.setze({"mia": regel(an=False)})       # ausschalten geht immer


class Logind(unittest.TestCase):
    """Was ein Konto über seine Sitzung behauptet, darf es nicht unsichtbar machen."""
    def alle(self, *sitzungen, warten=False, mal=1):
        a = z.Anmeldungen.__new__(z.Anmeldungen)
        a.herrenlos, a.GLib = 0, mock.Mock(Error=OSError)
        grund = {"State": "active", "Class": "user", "Type": "x11", "Service": "gdm-password", "Seat": ("seat0", "/"), "Remote": False, "Desktop": ""}
        werte = {f"/{i}": {**grund, "Active": s.get("State", "active") == "active", **s} for i, s in enumerate(sitzungen)}
        a.ruf = lambda _n, pfad, _s, was, *_w: ([(p[1:], 1001, "mia", "", p) for p in werte],) if was == "ListSessions" else (werte[pfad],)
        with mock.patch.object(z, "wartet_auf_anmeldung", lambda: warten):
            for _ in range(mal):
                aus = a.alle()
        return [s["id"] for s in aus]

    def test_gefaelschte_klasse(self):
        for klasse in ("user", "user-early", "background", "greeter", "lock-screen", "manager", ""):
            self.assertEqual(self.alle({"Class": klasse}), ["0"], klasse)

    def test_ohne_mensch(self):
        for dienst in ("cron", "crond", "atd", "systemd-user"):
            self.assertEqual(self.alle({"Class": "background", "Service": dienst, "Seat": ("", "/")}), [], dienst)
        self.assertEqual(self.alle({"Service": "sshd", "Class": "background", "Seat": ("", "/")}), ["0"])

    def test_gefaelschte_konsole(self):
        """Mit falscher Nummer der Konsole gilt eine Sitzung als „im Hintergrund“, obwohl sie zu sehen ist."""
        self.assertEqual(self.alle({"State": "online"}), [])                                # der Wechsel dauert einen Augenblick
        self.assertEqual(self.alle({"State": "online"}, mal=3), ["0"])
        self.assertEqual(self.alle({"State": "online"}, {"Service": "lightdm-greeter", "Class": "greeter"}, mal=5), ["1"])     # davor steht das Anmeldebild
        self.assertEqual(self.alle({"State": "online"}, mal=5, warten=True), [])            # davor steht eine leere Textkonsole


class Falsch:
    """Statt logind und Anmeldebild."""
    def __init__(self):
        self.sitzungen, self.getan, self.kann = [], [], True

    def alle(self):
        return list(self.sitzungen)

    def anmeldebild(self):
        self.getan.append("bild")
        return self.kann

    def abmelden(self, nr):
        self.getan.append("ab " + nr)

    def melde(self, p, titel, _text, _wichtig):
        self.getan.append(titel)


class Dienst(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        (self.o / "auftrag").mkdir()
        self.a, self.zeit, self.t, self.darf, self.gefahr = Falsch(), MO, 1000.0, True, ""
        self.neu()
        self.regeln(regel(60))

    def neu(self):
        self.w = z.Waechter(self.a, self.o / "regeln.json", self.o / "stand", self.o, lambda: self.zeit, lambda: self.t, lambda n: MIA if n == "mia" else None, lambda _p: self.darf,
                             lambda _namen: self.gefahr)

    def regeln(self, r):
        z.schreibe(self.o / "regeln.json", {"konten": {"mia": r}})

    def laufe(self, sekunden, schritt=5):
        for _ in range(int(sekunden // schritt)):
            self.zeit += timedelta(seconds=schritt)
            self.t += schritt
            self.w.schritt()

    def da(self, bild=True, desktop="cinnamon"):
        self.a.sitzungen = [{"id": "c1", "uid": 1001, "bild": bild, "desktop": desktop}]

    def stand(self):
        return z.lies_json(self.o / "1001.json")

    def test_zaehlt_nur_angemeldet(self):
        self.laufe(600)
        self.assertEqual(self.stand()["benutzt"], 0)
        self.da()
        self.laufe(600)
        self.assertEqual(self.stand()["benutzt"], 600)
        self.a.sitzungen = []
        self.laufe(600)
        self.assertEqual(self.stand()["benutzt"], 600)

    def test_ablauf(self):
        self.da()
        self.laufe(3605)
        self.assertEqual(self.a.getan, ["Noch 10 Minuten", "Noch 5 Minuten", "Noch 1 Minute", "Deine Zeit für heute ist um"])
        self.a.getan.clear()
        self.laufe(25)
        self.assertEqual(self.a.getan, [])
        self.laufe(5)
        self.assertEqual(self.a.getan, ["bild"])

    def test_meldung_erst_wenn_die_oberflaeche_steht(self):
        self.regeln(regel(0))
        self.da()
        self.laufe(10)
        self.assertEqual(self.a.getan, [])
        self.laufe(30)
        self.assertEqual(self.a.getan, ["Deine Zeit für heute ist um"])

    def test_rastona_meldet_selbst(self):
        self.da(desktop="rastona")
        self.laufe(3635)
        self.assertEqual(self.a.getan, ["bild"])

    def test_wiederkommen(self):
        """Dreimal am Tag bleibt eine Minute zum Bitten, danach geht es sofort zurück."""
        self.regeln(regel(0))
        for n in range(5):
            self.a.sitzungen = []
            self.laufe(10)
            self.a.getan.clear()
            self.da()
            self.laufe(5)
            self.assertEqual("bild" in self.a.getan, n >= 3, n)
            self.laufe(60)
            self.assertIn("bild", self.a.getan)

    def test_ohne_anmeldebild_wird_abgemeldet(self):
        self.a.kann = False
        self.regeln(regel(0))
        self.da()
        self.laufe(65)
        self.assertEqual(self.a.getan[-2:], ["bild", "ab c1"])

    def test_wechsel_klappt_nicht(self):
        self.regeln(regel(0))
        self.da()
        self.laufe(120)
        self.assertIn("ab c1", self.a.getan)

    def test_textkonsole_und_ferne(self):
        self.regeln(regel(0))
        self.da(bild=False)
        self.laufe(65)
        self.assertEqual(self.a.getan, ["ab c1"])

    def test_nachlegen(self):
        self.regeln(regel(0, ["14:00", "07:00"]))
        self.da()
        self.laufe(30)
        z.schreibe(self.o / "auftrag/1.json", {"name": "mia", "minuten": 15})
        self.a.getan.clear()
        self.laufe(5)
        self.assertAlmostEqual(self.stand()["rest"], 900, delta=6)
        self.assertEqual(list((self.o / "auftrag").iterdir()), [])
        self.laufe(870)
        self.assertNotIn("bild", self.a.getan)
        self.laufe(60)
        self.assertIn("bild", self.a.getan)

    def test_neustart_vergisst_nichts(self):
        self.da()
        self.laufe(1800)
        self.w.sichere()
        self.neu()
        self.laufe(10)
        self.assertAlmostEqual(self.stand()["benutzt"], 1805, delta=6)

    def test_beschaedigter_stand(self):
        for text in ("{", '{"mia": 3}', '{"mia": {"tage": {"x": 1}}}'):
            (self.o / "stand").write_text(text)
            with mock.patch("sys.stderr"):
                self.neu()
            self.laufe(5)
            self.assertEqual(self.stand()["benutzt"], 0)

    def test_uhr_verstellt(self):
        """Vor- und Zurückstellen bringt keine neue Zeit für heute, sperrt aber auch niemanden dauerhaft aus."""
        self.da()
        self.laufe(1800)
        self.zeit += timedelta(days=2000)
        self.laufe(10)
        self.assertGreater(self.stand()["rest"], 3500)
        self.zeit -= timedelta(days=2000)
        self.laufe(10)
        self.assertLess(self.stand()["rest"], 1800)
        self.zeit += timedelta(days=1)
        self.laufe(10)
        self.assertGreater(self.stand()["rest"], 3500)

    def test_verwalter_wird_nie_begrenzt(self):
        self.regeln(regel(0))
        self.da()
        self.darf = False
        self.laufe(300)
        self.assertEqual((self.a.getan, self.stand()), ([], {}))

    def test_ohne_ausweg_gilt_keine_grenze(self):
        """Verliert das letzte Elternkonto später Passwort oder Rechte, endet jede Grenze; kommt es zurück, gilt sie wieder."""
        self.regeln(regel(0))
        self.da()
        self.gefahr = "niemand übrig"
        self.laufe(300)
        self.assertEqual((self.a.getan, self.stand()), ([], {}))
        self.gefahr = ""
        self.laufe(200)
        self.assertIn("bild", self.a.getan)

    def test_warnt_vor_mitternacht(self):
        self.regeln({**regel(None), "minuten": [None, 0, None, None, None, None, None]})     # Montag frei, Dienstag gar nicht
        self.zeit = MO.replace(hour=23, minute=0)
        self.da()
        self.laufe(49 * 60)
        self.assertEqual(self.a.getan, [])
        self.laufe(10 * 60 + 30)
        self.assertEqual(self.a.getan, ["Noch 10 Minuten", "Noch 5 Minuten", "Noch 1 Minute"])
        self.laufe(120)
        self.assertEqual(self.a.getan[3:5], ["Deine Zeit für heute ist um", "bild"])

    def test_abschalten_wirkt_sofort(self):
        self.regeln(regel(0))
        self.da()
        self.laufe(10)
        self.regeln(regel(0, an=False))
        self.a.getan.clear()
        self.laufe(300)
        self.assertEqual((self.a.getan, self.stand()), ([], {}))
        self.regeln(regel(0))
        self.laufe(5)
        (self.o / "regeln.json").unlink()
        self.a.getan.clear()
        self.laufe(300)
        self.assertEqual((self.a.getan, self.stand()), ([], {}))

    def test_schlaf_des_rechners(self):
        self.da()
        self.laufe(600)
        self.zeit += timedelta(hours=3)     # takt steht dabei still
        self.laufe(5)
        self.assertLess(self.stand()["benutzt"], 620)


class Paket(unittest.TestCase):
    def test_passwort_gilt_nur_einmal(self):
        """Mit „keep“ könnte das Kind nach der Eingabe eines Elternteils minutenlang selbst nachlegen."""
        t = (WURZEL / "paket/io.github.mcullmann.rastona.policy").read_text("utf-8")
        teil = t[t.index("rastona.kinderzeit"):]
        self.assertNotIn("_keep</", teil)
        self.assertEqual(teil.count(">auth_admin<"), 6)
        self.assertNotIn(">yes<", teil)

    def test_jede_passwortfrage_sagt_was_geschieht(self):
        t = (WURZEL / "paket/io.github.mcullmann.rastona.policy").read_text("utf-8")
        fragen = {w[0]: re.search("<message>([^<]*)<", a)[1] for a in t.split("<action ") if (w := re.findall("/usr/share/rastona/(kinderzeit[^<]*)<", a))}
        self.assertEqual(set(fragen), {"kinderzeit", "kinderzeit-mehr"})
        self.assertIn("höchstens eine Stunde", fragen["kinderzeit-mehr"])
        self.assertIn("ausgeschaltet", fragen["kinderzeit"])
        with mock.patch.object(os, "geteuid", lambda: 0), mock.patch.object(z, "mehr") as mehr, mock.patch("sys.stderr"):
            self.assertEqual(z.main(["nachlegen", "mia", "15"]), 0)
            mehr.assert_called_once_with("mia", 15, 60)
            self.assertEqual(z.main(["nachlegen", "mia", "0"]), 2)      # Zurücknehmen gehört zur anderen Frage
        with mock.patch.object(z, "lies_regeln", lambda: {"mia": regel()}), self.assertRaisesRegex(ValueError, "höchstens 60"):
            z.mehr("mia", 61, z.KURZ)

    def test_ohne_rastona_lauffaehig(self):
        """Der Dienst läuft als root mit „python3 -I“ und findet den Rest von Rastona nicht."""
        with tempfile.TemporaryDirectory() as o:
            r = subprocess.run([sys.executable, "-I", "-B", str(WURZEL / "rastona/kinderzeit.py"), "falsch"], capture_output=True, text=True, cwd=o)
        self.assertEqual((r.returncode, r.stderr), (1, ""))
        self.assertIn("nachlegen", r.stdout)

    def test_vorschlag_gilt(self):
        t = (WURZEL / "rastona/kinder.py").read_text("utf-8")
        zeile = next(l for l in t.splitlines() if l.startswith("VORSCHLAG"))
        orte = {}
        exec(zeile, orte)
        self.assertEqual(z.pruefe_konto(orte["VORSCHLAG"]), orte["VORSCHLAG"])
        self.assertEqual(json.loads(json.dumps(orte["VORSCHLAG"])), orte["VORSCHLAG"])


if __name__ == "__main__":
    unittest.main()
