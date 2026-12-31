"""Das Widget „Passwörter“: Lesen der Datenbank, Einmalcodes und was nie nach außen darf."""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import kdbx  # noqa: E402

NR = [base64.b64encode(bytes([i + 1] * 16)).decode() for i in range(8)]


def feld(k, v):
    v = v.replace("&", "&amp;").replace("<", "&lt;")
    return f"<String><Key>{k}</Key><Value>{v}</Value></String>"


def eintrag(nr, titel, nutzer="", passwort="", mehr=""):
    return f"<Entry><UUID>{nr}</UUID>{feld('Title', titel)}{feld('UserName', nutzer)}{feld('Password', passwort)}{mehr}</Entry>"


def hexnr(nr):
    return base64.b64decode(nr).hex()


OTP = feld("otp", "otpauth://totp/x:y?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&period=30&digits=8")
XML = f"""<?xml version="1.0" encoding="UTF-8"?><KeePassFile><Meta><RecycleBinEnabled>True</RecycleBinEnabled><RecycleBinUUID>{NR[7]}</RecycleBinUUID></Meta><Root><Group><UUID>{NR[0]}</UUID><Name>Root</Name>
{eintrag(NR[1], "Bank", "mia", 'a ä<"', feld("URL", "bank.example/login") + OTP + feld("Notes", "streng vertraulich") + "<History>" + eintrag(NR[1], "Uralt", "", "vorher") + "</History>")}
{eintrag(NR[2], "Bank", "tom", " mit leer ")}
{eintrag(NR[3], "Verweis", "{REF:U@I:" + hexnr(NR[2]).upper() + "}", "{REF:P@I:" + hexnr(NR[2]).upper() + "}")}
<Group><UUID>{NR[4]}</UUID><Name>Büro</Name>{eintrag(NR[5], "Mail", "b@x.example", "pw", feld("URL", "javascript:alert(1)"))}</Group>
<Group><UUID>{NR[7]}</UUID><Name>Papierkorb</Name>{eintrag(NR[6], "Bank weg", "", "alt")}</Group>
</Group></Root></KeePassFile>""".encode()


class Lesen(unittest.TestCase):
    def brett(self):
        with tempfile.NamedTemporaryFile() as d, mock.patch.object(kdbx, "hole_xml", return_value=XML):
            b = kdbx.Brett({"datei": d.name})
        b.nachsehen = lambda: None
        return b

    def test_suche(self):
        b = self.brett()
        self.assertEqual([e["titel"] for e in b.suche("", 9)["liste"]], ["Bank", "Bank", "Mail", "Verweis"])
        self.assertEqual([e["nutzer"] for e in b.suche("bank TOM", 9)["liste"]], ["tom"])
        self.assertEqual([e["titel"] for e in b.suche("büro", 9)["liste"]], ["Mail"])
        self.assertEqual(b.suche("bank", 1)["zahl"], 2)
        for wort in ("uralt", "weg", "vertraulich", "leer"):       # frühere Fassungen, Papierkorb, Notizen, Passwörter
            self.assertEqual(b.suche(wort, 9)["zahl"], 0, wort)

    def test_treffer_nennen_nie_ein_passwort(self):
        text = json.dumps(self.brett().suche("", 99), ensure_ascii=False)
        for geheim in ('a ä', "mit leer", "otpauth", "GEZD", "vertraulich", "vorher"):
            self.assertNotIn(geheim, text)

    def test_geben(self):
        b = self.brett()
        gib = lambda i, was: b.gib(hexnr(NR[i]), was)["text"]       # noqa: E731
        self.assertEqual((gib(1, "passwort"), gib(2, "passwort"), gib(3, "passwort"), gib(3, "nutzer")), ('a ä<"', " mit leer ", " mit leer ", "tom"))
        self.assertEqual(gib(1, "seite"), "https://bank.example/login")
        for i, was in ((5, "seite"), (6, "passwort"), (2, "code"), (2, "seite")):       # kein Webziel, Papierkorb, nicht eingetragen
            with self.assertRaises(kdbx.Fehler):
                gib(i, was)
        self.assertEqual(b.suche("", 9)["liste"][0]["nr"], hexnr(NR[1]))        # zuletzt Benutztes steht vorn

    def test_neues_passwort_schliesst_ab(self):
        with tempfile.TemporaryDirectory() as o:
            d = Path(o) / "a.kdbx"
            d.write_text("1")
            with mock.patch.object(kdbx, "hole_xml", return_value=XML):
                b = kdbx.Brett({"datei": str(d)})
            d.write_text("22")
            with mock.patch.object(kdbx, "hole_xml", side_effect=kdbx.Fehler("halb")) as lauf:
                self.assertEqual([b.suche("bank", 9)["zahl"] for _ in range(3)], [2, 2, 2])
                self.assertEqual(lauf.call_count, 1, "nicht bei jedem Buchstaben neu")
            d.write_text("333")
            with mock.patch.object(kdbx, "hole_xml", side_effect=kdbx.Falsch("x")), self.assertRaises(kdbx.Zu):
                b.suche("bank", 9)

    def test_verweis_im_kreis(self):
        alle = {hexnr(NR[1]): {"Password": "{REF:P@I:" + hexnr(NR[1]) + "}"}}
        self.assertIn("{REF:", kdbx.wert(alle, hexnr(NR[1]), "Password"))

    def test_einmalcodes(self):
        """Prüfwerte aus RFC 6238, Anhang B."""
        adresse = "otpauth://totp/x?secret={}&digits=8&algorithm={}"
        for art, geheim, soll in (("SHA1", "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", "94287082"), ("SHA256", "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQGEZA", "46119246")):
            self.assertEqual(kdbx.einmalcode({"otp": adresse.format(geheim, art)}, 59), (soll, 1))
        self.assertEqual(kdbx.einmalcode({"otp": "", "TOTP Seed": "gezd gnbv gy3t qojq gezd gnbv gy3t qojq", "TOTP Settings": "30;6"}, 59)[0], "287082")
        with self.assertRaises(kdbx.Fehler):
            kdbx.einmalcode({"otp": "otpauth://totp/x?secret=!!"}, 59)

    def test_unlesbares(self):
        with self.assertRaises(kdbx.Fehler):
            kdbx.eintraege(b"<kaputt")


@unittest.skipUnless(shutil.which("keepassxc-cli"), "KeePassXC fehlt")
class Echt(unittest.TestCase):
    """Mit dem echten Programm und einer Datenbank, die nur für den Test entsteht."""
    WORT = "nur für den Test ä"

    def setUp(self):
        self.o = tempfile.TemporaryDirectory()
        self.addCleanup(self.o.cleanup)
        self.datei = os.path.join(self.o.name, "a b.kdbx")
        xml = os.path.join(self.o.name, "x.xml")
        Path(xml).write_bytes(XML)
        subprocess.run(["keepassxc-cli", "import", "-p", xml, self.datei], input=(self.WORT + "\n") * 2, text=True, encoding="utf-8", capture_output=True, check=True, env={**os.environ, "LC_ALL": "C.UTF-8"})

    def rede(self, *auftraege):
        ein = "".join(json.dumps(a) + "\n" for a in auftraege)
        p = subprocess.run([sys.executable, "-I", kdbx.__file__], input=ein, capture_output=True, text=True, timeout=60, check=False)
        return [json.loads(z) for z in p.stdout.splitlines()], p.stderr

    def auf(self, wort=WORT, **mehr):
        return {"was": "auf", "datei": self.datei, "passwort": wort, **mehr}

    def test_ganzer_weg(self):
        vorher = Path(self.datei).read_bytes()
        (auf, treffer, wort), fehler = self.rede(self.auf(), {"was": "suche", "text": "mia", "zahl": 5}, {"was": "gib", "nr": hexnr(NR[1]), "feld": "passwort"})
        self.assertEqual((auf["offen"], [e["titel"] for e in treffer["liste"]], wort["text"], fehler), (True, ["Bank"], 'a ä<"', ""))
        self.assertEqual(Path(self.datei).read_bytes(), vorher)     # nur gelesen

    def test_falsches_passwort(self):
        antworten, fehler = self.rede(self.auf("falsch geraten"), {"was": "suche", "text": "", "zahl": 5})
        self.assertEqual(len(antworten), 1)         # der Vorgang endet
        self.assertIn("passt nicht", antworten[0]["fehler"])
        self.assertNotIn("falsch geraten", json.dumps(antworten) + fehler)

    def test_schluesseldatei(self):
        """KeePassXC setzt eine gemerkte Schlüsseldatei von selbst ein; ohne sie sähe das richtige Passwort falsch aus."""
        schluessel = os.path.join(self.o.name, "s.key")
        Path(schluessel).write_bytes(b"x" * 32)
        neu = os.path.join(self.o.name, "k.kdbx")
        p = subprocess.run(["keepassxc-cli", "db-create", "-p", "-k", schluessel, neu], input=(self.WORT + "\n") * 2, text=True, encoding="utf-8", capture_output=True, check=False, env={**os.environ, "LC_ALL": "C.UTF-8"})
        self.assertEqual(p.returncode, 0, p.stderr)
        mit, ohne = {"schluessel": schluessel, "stick": ""}, {"schluessel": "", "stick": ""}
        self.assertTrue(self.rede({**self.auf(), "datei": neu, "versuche": [ohne]})[0][0]["falsch"])
        for datei, versuche in ((neu, [mit]), (neu, [ohne, mit]), (self.datei, [mit, ohne])):
            self.assertTrue(self.rede({**self.auf(), "datei": datei, "versuche": versuche})[0][0].get("offen"), versuche)

    def test_keine_datenbank(self):
        Path(self.datei).write_text("kein Tresor")
        self.assertIn("keine Datei von KeePassXC", self.rede(self.auf())[0][0]["fehler"])
        self.datei += "x"
        self.assertIn("nicht mehr da", self.rede(self.auf())[0][0]["fehler"])

    def test_passwort_nie_in_der_befehlszeile(self):
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(returncode=0, stdout=XML)) as lauf:
            kdbx.hole_xml(self.auf())
        self.assertNotIn(self.WORT, " ".join(lauf.call_args[0][0]))


class Gemerkt(unittest.TestCase):
    def test_was_keepassxc_dazu_nimmt(self):
        """Der Wortlaut stammt aus einer echten keepassxc.ini von KeePassXC 2.7.6."""
        from rastona import passwort
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": o, "XDG_CONFIG_HOME": o + "/leer", "HOME": o}):
            from PyQt6.QtCore import QSettings
            datei, schluessel, ini = o + "/k.kdbx", o + "/k.keyx", o + "/keepassxc/keepassxc.ini"
            for d in (datei, schluessel):
                Path(d).touch()
            s = QSettings(ini, QSettings.Format.IniFormat)
            s.setValue("LastActiveDatabase", datei)
            s.setValue("LastKeyFiles", {datei: schluessel, o + "/andere.kdbx": "/nix"})
            s.setValue("LastChallengeResponse", {datei: "1234567:2"})
            s.sync()
            self.assertEqual(passwort.zuletzt_benutzt(), [datei])
            self.assertEqual(passwort.gemerktes(datei), (schluessel, "2:1234567"))
            self.assertEqual(passwort.gemerktes(o + "/andere.kdbx"), ("", ""), "die Schlüsseldatei gibt es nicht mehr")
            Path(ini).write_text("[General]\nLastKeyFiles=@Variant(\\0\\0\\0\\x1c\\0\\0\\0\\x1\\0\\0\\0\\x4\\0/\\0x\\0\\0\\0\\n\\0\\0\\0\\x4\\0/\\0y)\n")
            echt = os.path.isfile           # Path.is_file() fragt ab Python 3.14 ebenfalls hier
            with mock.patch("os.path.isfile", side_effect=lambda d: d == "/y" or echt(d)):
                self.assertEqual(passwort.gemerktes("/x"), ("/y", ""))


class Rahmen(unittest.TestCase):
    """Wann von allein abgeschlossen wird und wohin ein Passwort gehen darf."""

    def setUp(self):
        from PyQt6.QtCore import QObject, pyqtSignal

        from rastona import passwort

        class Widgets(QObject):
            aufbauGeaendert = pyqtSignal()
            offen = True

        class Kern(QObject):
            pass
        self.w, self.k = Widgets(), Kern()
        self.w.k, self.k.kopiere_geheim = self.k, mock.Mock()
        self.k.ki = mock.Mock(laeuft=[])
        self.k.ki.stufe.return_value = "alles"
        vorgabe = next(a for a in json.loads((Path(passwort.__file__).parent / "daten/widgets.json").read_text("utf-8")) if a["art"] == "passwort")["vorgabe"]
        self.eines = {"id": "a", "art": "passwort", "o": {**vorgabe, "datei": "/x.kdbx"}}
        self.k.raeume_geheimes = mock.Mock()
        self.w.alle = lambda: [self.eines]
        self.w.finde = lambda k: (0, 0, self.eines if k == "a" else None)
        self.p = passwort.Passwoerter(self.w)
        self.lauf = mock.Mock()
        self.p.offene["a"] = self.z = {"p": self.lauf, "datei": "/x.kdbx", "stand": "offen", "liste": [], "zahl": 0, "alle": 0, "text": "", "rest": b"", "bis": 0}
        self.p.beruehre("a", self.z)

    def zu(self):
        return self.lauf.kill.called and not self.p.offene

    def test_frist(self):
        self.p.sieh_nach()
        self.assertFalse(self.zu())
        with mock.patch("time.time", return_value=self.z["bis"] + 1):
            self.p.sieh_nach()
        self.assertTrue(self.zu())

    def test_ki_am_steuer(self):
        self.k.ki.laeuft = [{"pid": 1}]
        self.eines["o"]["trotzki"] = True
        self.p.ki_geaendert()
        self.assertFalse(self.zu() or self.k.raeume_geheimes.called)
        self.eines["o"]["trotzki"] = False
        self.p.ki_geaendert()
        self.assertTrue(self.zu() and self.k.raeume_geheimes.called)
        self.p.schliesse_auf("a", "egal")
        self.assertFalse(self.p.offene)

    def test_widget_weg(self):
        self.eines = None
        self.w.aufbauGeaendert.emit()
        self.assertTrue(self.zu())

    def test_andere_datei(self):
        self.eines["o"]["datei"] = "/y.kdbx"
        self.w.aufbauGeaendert.emit()
        self.assertTrue(self.zu())

    def test_kopieren(self):
        self.p.antwort("a", self.z, {"was": "gib", "nr": "01", "feld": "passwort", "text": "GANZ-GEHEIM", "rest": 0})
        self.k.kopiere_geheim.assert_called_once_with("GANZ-GEHEIM", 20)
        with mock.patch("rastona.kdbx.werkzeug", return_value=["x"]):
            self.assertNotIn("GANZ-GEHEIM", self.p.stand("a"))      # nach QML geht nur, dass kopiert wurde
        self.assertNotIn("GANZ-GEHEIM", repr((self.p.offene, self.p.kopiert, self.p.fehler)))

    def test_doch_kein_stick(self):
        """Wer versehentlich „Ich habe einen Stick“ gewählt hat, kommt mit dem richtigen Passwort trotzdem hinein."""
        from rastona import passwort
        self.p.sperre("a")
        self.eines["o"].update(stick="2", schluessel="")
        self.k.ki.laeuft = []
        self.w.setze = lambda k, was, wert: self.eines["o"].update({was: wert})
        with mock.patch.object(passwort, "QProcess") as prozess, mock.patch.object(passwort, "gemerktes", return_value=("/s", "")):
            self.p.schliesse_auf("a", "wort")
            auftrag = json.loads(prozess.return_value.write.call_args_list[0][0][0])
        self.assertEqual([(v["schluessel"], v["stick"]) for v in auftrag["versuche"]], [("/s", "2"), ("/s", ""), ("", "")])
        z = self.p.offene["a"]
        self.p.antwort("a", z, {"was": "auf", "fehler": "Der Sicherheitsstick antwortet nicht."})
        with mock.patch("rastona.kdbx.werkzeug", return_value=["x"]):
            self.assertTrue(json.loads(self.p.stand("a"))["falsch"], "die Hilfeknöpfe bleiben")
        self.p.antwort("a", z, {"was": "auf", "offen": True, "stick": ""})
        self.assertEqual(self.eines["o"]["stick"], "")

    def test_antwort_nach_dem_sperren(self):
        self.lauf.readAllStandardOutput.return_value = b'{"was": "gib", "text": "GEHEIM", "rest": 0}\n'
        self.p.sperre("a")
        self.p.lies("a", self.z)
        self.k.kopiere_geheim.assert_not_called()


if __name__ == "__main__":
    unittest.main()
