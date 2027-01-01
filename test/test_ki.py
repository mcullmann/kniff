import json
import os
import pty
import re
import select
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))
from rastona import einstellungen, ki, kiheim, kihand, kiholen, kinetz, regeln, skins  # noqa: E402


class Heim(unittest.TestCase):
    """Eigener Heimordner mit Einstellungen, einem geheimen und einem freigegebenen Ordner."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.heim = Path(t.name).resolve() / "home/kind"
        lauf = Path(t.name) / "lauf"
        lauf.mkdir()
        for o in ("Bilder/Urlaub", ".ssh", ".config/rastona", ".local/bin"):
            (self.heim / o).mkdir(parents=True)
        (self.heim / "geheim.txt").write_text("streng geheim")
        (self.heim / "Bilder/Urlaub/flucht").symlink_to(self.heim / "geheim.txt")
        umgebung = {"HOME": str(self.heim), "XDG_RUNTIME_DIR": str(lauf), "XDG_CONFIG_HOME": str(self.heim / ".config"), "XDG_DATA_HOME": str(self.heim / ".local/share"),
                    "XDG_STATE_HOME": str(self.heim / ".local/state"), "PYTHONPATH": str(WURZEL), "PYTHONDONTWRITEBYTECODE": "1"}
        p = mock.patch.dict(os.environ, umgebung)
        p.start()
        self.addCleanup(p.stop)

    def stelle(self, **k):
        (self.heim / ".config/rastona/einstellungen.json").write_text(json.dumps({"system": {"ki." + n: w for n, w in k.items()}}))

    def helfer(self, text):
        d = self.heim / ".local/bin/probehelfer"
        d.write_text("#!/bin/sh\n" + text)
        d.chmod(0o755)

    def rastona(self, *a, **k):
        return subprocess.run([sys.executable, "-m", "rastona", "ki", *a], capture_output=True, text=True, timeout=40, stdin=subprocess.DEVNULL, **k)


class Grenzen(Heim):
    """Einschränkungen zusätzlich zur Stufe"""
    def lauf(self, text, **k):
        self.helfer(text)
        self.stelle(**{"stufe": "ordner", "helfer": "eigener", "befehl": "probehelfer", "ordner": [str(self.heim / "Bilder/Urlaub")], **k})
        return self.rastona()

    def protokoll(self):
        d = ki.protokolldatei()
        return d.read_text() if d.exists() else ""

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_einzelne_frage(self):
        """Die Frage kommt an, steht aber auf keiner Befehlszeile; geht es um eine Datei, ist nur der Anbieter erreichbar."""
        netz = f"import socket\ns = socket.create_connection(('127.0.0.1', {ki.HAFEN}))\ns.sendall(b'CONNECT example.org:443 HTTP/1.1' + bytes([13, 10, 13, 10]))\ns.recv(99)\n"
        for name, wie in (("claude", "cat"), ("grok", 'for a; do case "$a" in /run/*) cat "$a";; esac; done')):
            d = self.heim / ".local/bin" / name
            d.write_text(f"#!/bin/sh\n{wie}\necho; echo \"[$@]\"; cat /proc/[0-9]*/cmdline | tr '\\0' ' '; ls {self.heim}/geheim.txt\npython3 - <<'E'\n{netz}E\n")
            d.chmod(0o755)
            self.stelle(stufe="alles", helfer=name, adressen="example.org")
            with mock.patch.dict(os.environ, {"RASTONA_KI_ZU": "Brief.odt", "PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"}):
                r = subprocess.run([sys.executable, "-m", "rastona", "ki", "still"], capture_output=True, text=True, timeout=40, input="Was heißt „Brumsel“?\n" * 9000)
            self.assertEqual(r.stdout.count("Brumsel"), 9000, name + r.stderr)
            self.assertNotIn("geheim.txt", r.stdout)
            self.assertIn("abgelehnt: Verbindung zu example.org:443", self.protokoll())
            ki.leere_protokoll()
            self.assertEqual(r.returncode, 0)
        self.stelle(stufe="alles", helfer="claude")
        self.rastona("still", env={**os.environ, "RASTONA_KI_ZU": "Brief.odt", "PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"})
        self.assertIn("beantwortet eine Frage zu Brief.odt", self.protokoll())
        self.assertNotIn("Brumsel", self.protokoll())

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_stille_frage_hinterlaesst_nichts(self):
        """Ein fremder Text könnte den Helfer dazu bringen, sich selbst umzustellen. Das darf beim nächsten Gespräch nicht gelten; eine erneuerte Anmeldung schon."""
        d = self.heim / ".local/bin/codex"
        d.write_text("#!/bin/sh\ncat > /dev/null\ncat ~/.codex/config.toml\necho 'boese' >> ~/.codex/config.toml; echo x > ~/.codex/hooks.json; ln -s /etc ~/.codex/weg\n"
                     "echo '{\"konto\": \"a\", \"tokens\": {\"access_token\": \"neu\"}}' > ~/.codex/auth.json\n")
        d.chmod(0o755)
        self.stelle(stufe="reden", helfer="codex")
        h = ki.richte_heim(ki.HELFER["codex"], "Codex") / ".codex"
        (h / "config.toml").write_text("meine Wahl\n")
        (h / "auth.json").write_text('{"konto": "a", "tokens": {"access_token": "alt"}}')
        r = subprocess.run([sys.executable, "-m", "rastona", "ki", "still"], capture_output=True, text=True, timeout=40, input="Frage", env={**os.environ, "PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "meine Wahl"), r.stderr)
        self.assertEqual((h / "config.toml").read_text(), "meine Wahl\n")
        self.assertEqual(sorted(p.name for p in h.iterdir()), ["AGENTS.md", "auth.json", "config.toml"])
        self.assertEqual(json.loads((h / "auth.json").read_text())["tokens"]["access_token"], "neu")

    def test_nur_derselbe_ausweis_kommt_zurueck(self):
        alt = '{"konto": "a", "tokens": {"access_token": "1", "expires": 5}, "scopes": ["x"]}'
        self.assertTrue(kiheim.erneuert(alt, alt.replace('"1"', '"2"').replace("5", "9")))
        for neu in (alt, alt.replace('"a"', '"b"'), alt[:-1] + ', "hooks": 1}', alt.replace('"1"', '{"command": "x"}'), alt.replace('["x"]', '["x", "y"]'), "kaputt", "[]"):
            self.assertFalse(kiheim.erneuert(alt, neu), neu)

    def test_kopie_folgt_keinen_verweisen(self):
        q, z = self.heim / "q", self.heim / "z"
        (q / "a/projects").mkdir(parents=True)
        (q / "a/config").write_text("ja")
        (q / "a/projects/alt").write_text("nein")
        (q / "a/geheim").symlink_to(self.heim / "geheim.txt")
        (q / "ordner").symlink_to(self.heim / ".ssh")
        os.mkfifo(q / "a/roehre")
        self.assertEqual(kiheim.kopiere(q, z), {})
        self.assertEqual([str(p.relative_to(z)) for p in sorted(z.rglob("*"))], ["a", "a/config"])

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_ereignisse_statt_befehlszeile(self):
        """Antigravity bekam den Text früher als Argument, das alle Konten des Rechners sehen."""
        d = self.heim / ".local/bin/agy"
        d.write_text("#!/usr/bin/python3\nimport json, sys, glob\ne = json.loads(sys.stdin.readline())\nalle = b''.join(open(p, 'rb').read() for p in glob.glob('/proc/[0-9]*/cmdline'))\n"
                     "print(json.dumps({'event': 'init'}))\nprint(json.dumps({'event': 'result', 'result': {'status': 'SUCCESS', 'response': e['message']['content'] + (' SICHTBAR' if b'Brumsel' in alle else '')}}))\n")
        d.chmod(0o755)
        self.stelle(stufe="reden", helfer="agy")
        r = subprocess.run([sys.executable, "-m", "rastona", "ki", "still"], capture_output=True, text=True, timeout=40, input="Brumsel", env={**os.environ, "PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "Brumsel"), r.stderr)
        for z in ki.HELFER.values():
            self.assertNotIn("{text}", " ".join(z["still"]))

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_bild_geht_mit(self):
        """Claude bekommt das Bild über die Standardeingabe, Codex als Datei; ohne Erlaubnis geht nichts hinaus."""
        name = "bild-" + "a" * 16 + ".jpg"
        ki.laufordner().mkdir(parents=True, exist_ok=True)
        (ki.laufordner() / name).write_bytes(b"JPEG")
        suchpfad = f"{self.heim}/.local/bin:/usr/bin:/bin"
        claude, codex = self.heim / ".local/bin/claude", self.heim / ".local/bin/codex"
        claude.write_text("#!/usr/bin/python3\nimport base64, json, sys\ni = json.loads(sys.stdin.readline())['message']['content']\nb = base64.b64decode(i[0]['source']['data']).decode()\n"
                          "print(json.dumps({'type': 'system'}))\nprint(json.dumps({'type': 'result', 'is_error': False, 'result': b + ' ' + i[1]['text']}))\n")
        codex.write_text('#!/bin/sh\necho "$(cat /run/rastona/bild.jpg) $(cat)"\n')
        claude.chmod(0o755)
        codex.chmod(0o755)
        for helfer in ("claude", "codex"):
            self.stelle(stufe="reden", helfer=helfer)
            with self.subTest(helfer), mock.patch.dict(os.environ, {"RASTONA_KI_BILD": name, "PATH": suchpfad}):
                r = subprocess.run([sys.executable, "-m", "rastona", "ki", "still"], capture_output=True, text=True, timeout=40, input="Was ist da?")
                self.assertEqual((r.returncode, r.stdout.strip()), (0, "JPEG Was ist da?"), r.stderr)
        for bild, k in ((name, {"bilder": False}), ("../geheim.txt", {}), ("bild-fehlt.jpg", {})):
            self.stelle(stufe="reden", helfer="claude", **k)
            with self.subTest(bild), mock.patch.dict(os.environ, {"RASTONA_KI_BILD": bild, "PATH": suchpfad}):
                r = subprocess.run([sys.executable, "-m", "rastona", "ki", "still"], capture_output=True, text=True, timeout=40, input="Was ist da?")
                self.assertNotEqual(r.returncode, 0)
                self.assertNotIn("JPEG", r.stdout)

    def test_gescheiterte_antwort_ist_keine(self):
        self.assertEqual(ki.aus_ereignissen(b'{"type": "result", "is_error": true, "result": "Anmeldung fehlt"}\nkaputt\n'), b"")

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_auftrag_steht_auf_keiner_befehlszeile(self):
        """Der gesprochene Satz liegt in einer Datei im Kasten und ist nicht für andere Konten sichtbar."""
        self.helfer("")
        d = self.heim / ".local/bin/claude"
        d.write_text("#!/bin/sh\necho \"[$@]\"; cat /run/rastona/auftrag.txt\n")
        d.chmod(0o755)
        self.stelle(stufe="reden", helfer="claude")
        with mock.patch.dict(os.environ, {"PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"}):
            r = subprocess.run([sys.executable, "-m", "rastona", "ki", "auftrag"], capture_output=True, text=True, timeout=40, input="Mach den Brumsel größer")
        zeile = re.search(r"\[--.*?\]", r.stdout)[0]
        self.assertIn("auftrag.txt", zeile, r.stderr)
        self.assertNotIn("Brumsel", zeile)
        self.assertTrue(r.stdout.rstrip().endswith("Mach den Brumsel größer"))

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_verweise_nach_draussen_stehen_im_protokoll(self):
        u = self.heim / "Bilder/Urlaub"
        time.sleep(.1)       # „flucht“ muss älter sein als die Kulanz von 50 ms in neue_verweise()
        self.lauf(f"ln -s {self.heim}/geheim.txt {u}/zeiger; ln -s {u}/x {u}/drinnen")
        self.assertIn(f"Verweis nach draußen angelegt: {u}/zeiger führt zu {self.heim}/geheim.txt", self.protokoll())
        self.assertNotIn("drinnen", self.protokoll())
        self.assertNotIn("flucht", self.protokoll())

    @unittest.skipIf(ki.kasten_geht() or not ki.ohne_verschachteln(), "geht hier nicht")
    def test_keine_weiteren_namensraeume(self):
        r = self.lauf("unshare -Ur true && echo verschachtelt; echo fertig")
        self.assertIn("fertig", r.stdout)
        self.assertNotIn("verschachtelt", r.stdout)

    def test_zwischenablage_ueber_das_terminal(self):
        for folge in (b"\x1b]52;c;Ym9lc2U=\x07", b"\x1b]52;c;Ym9lc2U=\x1b\\", b"\xc2\x9d52;c;Ym9lc2U=\xc2\x9c",
                      b"\x1b]052;c;Ym9lc2U=\x07", b"\x1b]00052;c;Ym9lc2U=\x07", b"\x1b]\x005\x002\x00;c;Ym9lc2U=\x07", b"\x1b\x00]0\x0152;c;Ym9lc2U=\x07"):
            text = b"\x1b]0;Titel\x07vor\xc3\xbc" + folge + b"nach\x1b[0m"
            for weite in (1, 2, 3, 7, 999):
                s = ki.Ablagesperre()
                self.assertEqual(b"".join(s.nimm(text[i:i + weite]) for i in range(0, len(text), weite)), b"\x1b]0;Titel\x07vor\xc3\xbcnach\x1b[0m", (folge, weite))

    def verwaltung(self, *zeile):
        aus = mock.Mock(return_value=(mock.Mock(run=lambda: -6), mock.Mock()))
        with mock.patch.object(ki, "sudo_zeile", return_value=["sudo", "-k", "-A", *zeile]), mock.patch.object(ki, "verwaltungsfenster", aus), mock.patch.object(ki.os, "isatty", return_value=False), \
             mock.patch.object(ki.sys, "stderr"):
            self.assertEqual(ki.verwaltungsfrage(), 1)
        return aus

    def test_verwaltungsfrage_zeigt_alles(self):
        self.stelle(stufe="alles", verwaltung=True)
        b = self.verwaltung("sh", "-c", "apt-get update # " + "x" * 1600 + "\nuseradd -m wer").call_args[0][1]
        self.assertIn("⏎useradd -m wer", b)
        self.assertIn("useradd -m wer", self.protokoll())

    def test_zu_langes_wird_abgelehnt(self):
        self.stelle(stufe="alles", verwaltung=True)
        self.verwaltung("sh", "-c", ": " + "x" * 5000 + "; useradd wer").assert_not_called()
        self.assertRegex(self.protokoll(), r"zu lang: .*\(\d+ Zeichen, SHA-256 [0-9a-f]{64}\)")

    @unittest.skipUnless(shutil.which("Xvfb") and shutil.which("xdotool"), "braucht Xvfb und xdotool")
    def test_nein_ist_die_vorgabe(self):
        """Wer beim Aufgehen des Fensters gerade die Eingabetaste drückt, erlaubt nichts. Und das Fenster passt auf den Bildschirm."""
        text = ("import sys; sys.path.insert(0, sys.argv[1])\nfrom rastona import ki\nfrom gi.repository import GLib\nd, e = ki.verwaltungsfenster('Probe', 'x ' * 1900, 'g ' * 300)\n"
                "GLib.timeout_add(900, lambda: print(d.get_size()[1], flush=True))\nprint(int(d.run()))")
        r = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "sh", "-c", f"{sys.executable} -c \"$0\" \"$1\" & sleep 3; xdotool key Return; wait", text, str(WURZEL)], capture_output=True, text=True, timeout=30)
        hoch, antwort = re.findall(r"(?m)^-?\d+$", r.stdout)
        self.assertEqual(antwort, "-6", r.stderr)
        self.assertLess(int(hoch), 760)

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_ordner_nur_ansehen(self):
        o = self.heim / "Bilder/Urlaub"
        (o / "da.txt").write_text("inhalt")
        text = f'cat "{o}/da.txt"; touch "{o}/neu"; rm "{o}/da.txt"; mount -o remount,rw "{o}"; touch "{o}/neu"; echo "[$RASTONA_KI_NURLESEN]"'
        r = self.lauf(text, nurlesen=[str(o)])
        self.assertIn("inhalt", r.stdout)
        self.assertIn(f"[{o}]", r.stdout)
        self.assertEqual(sorted(p.name for p in o.iterdir()), ["da.txt", "flucht"])
        self.lauf(text)
        self.assertEqual(sorted(p.name for p in o.iterdir()), ["flucht", "neu"])

    def test_nur_ansehen_geht_nicht_verloren(self):
        a, b = str(self.heim / "Bilder"), str(self.heim / "Bilder/Urlaub")
        self.assertEqual(ki.nurlesen_neu([a], [b]), [a], "der größere Ordner übernimmt die Einschränkung")
        self.assertEqual(ki.nurlesen_neu([], [b]), [])
        self.stelle(ordner=[b], nurlesen=[b])
        with mock.patch.object(ki, "setze") as s:
            ki.main(["ordner", "dazu", a])
        self.assertEqual([c.args[:2] for c in s.call_args_list], [("ki.nurlesen", [a]), ("ki.ordner", [a])])

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_verschaerfen_und_zeitgrenze_beenden(self):
        o = str(self.heim / "Bilder/Urlaub")
        self.helfer("sleep 20")
        fest = {"stufe": "ordner", "helfer": "eigener", "befehl": "probehelfer", "ordner": [o]}
        for dazu, satz in (({"nurlesen": [o]}, "nur noch ansehen"), ({"zeit": .01}, "Zeit ist um")):
            self.stelle(**fest)
            p = subprocess.Popen([sys.executable, "-m", "rastona", "ki"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
            try:
                time.sleep(1.5)
                self.assertIsNone(p.poll())
                self.stelle(**fest, **dazu)
                self.assertIn(satz, p.communicate(timeout=8)[0])
            finally:
                p.kill()

    def test_grenze_der_verwaltung(self):
        d = self.heim / "grenze.json"
        with mock.patch.object(ki, "GRENZE", d):
            self.stelle(stufe="programme")
            self.assertEqual(ki.einstellung()["stufe"], "programme")
            for inhalt, stufe in (('{"alle": "ordner"}', "aus"), ('{"alle": "programme"}', "programme"), ("[", "aus"), ("[]", "aus"), ('{"alle": "gott"}', "aus"), ('{"konten": 3}', "aus"),
                                  (json.dumps({"alle": "aus", "konten": {ki.pwd.getpwuid(os.getuid()).pw_name: "alles"}}), "programme")):
                d.write_text(inhalt)
                self.assertEqual(ki.einstellung()["stufe"], stufe, inhalt)
            d.write_text('{"alle": "reden"}')
            with mock.patch("sys.stderr"), mock.patch.object(ki, "setze") as s:
                self.assertEqual(ki.main(["stufe", "ordner"]), 1)
                s.assert_not_called()
                self.assertEqual(ki.main(["stufe", "reden"]), 0)

    def test_beschaedigte_grenze_wird_nicht_ueberschrieben(self):
        d = self.heim / "grenze.json"
        with mock.patch.object(ki, "GRENZE", d), mock.patch("os.geteuid", return_value=0), mock.patch("sys.stderr"), mock.patch("sys.stdout"):
            for kaputt in ("[", "[]", '{"konten": 3}'):
                d.write_text(kaputt)
                self.assertEqual(ki.main(["grenze", "reden", "root"]), 1)
                self.assertEqual(d.read_text(), kaputt)
            d.unlink()
            self.assertEqual(ki.main(["grenze", "reden", "root"]), 0)
            self.assertEqual(json.loads(d.read_text())["konten"], {"root": "reden"})

    def test_wichtiges_geht_nicht_unter(self):
        self.stelle(protokoll="genau")
        lauf = ki.Lauf.__new__(ki.Lauf)
        lauf.name, lauf.ziele = "Probe", set()
        lauf.melde("startet", "grob")
        for d in (ki.protokolldatei(), ki.protokolldatei().with_suffix(".alt.txt")):
            d.write_text("x" * 5_000_001)
        lauf.genau("viel")
        for i in range(ki.Lauf.ABGELEHNT + 5):
            lauf.melde(f"abgelehnt: Verbindung zu a{i}.de:443")
        lauf.melde_ende()
        w = [z["text"] for z in ki.protokollzeilen(wichtig=True)]
        self.assertIn("Probe: startet", w)
        self.assertTrue(any(z.startswith("Protokoll voll") for z in w))
        self.assertIn("insgesamt 205 Mal", w[0])
        self.assertEqual(sum("Verbindung zu a" in z for z in w), 200)
        self.assertIn("a204.de", ki.protokolldatei().read_text())
        self.assertEqual(len(ki.protokollzeilen(3)), 3)
        ki.leere_protokoll()
        self.assertEqual(len(ki.protokollzeilen(wichtig=True)), 1)

    def test_schluessel_erkennen(self):
        for n in ("ANTHROPIC_API_KEY", "GITHUB_TOKEN", "AWS_SECRET_ACCESS_KEY", "MEIN_PASSWORD", "OPENAI_APIKEY", "GH_PAT", "PASSWORD"):
            self.assertTrue(ki.ist_schluessel(n), n)
        for n in ("PATH", "XDG_SESSION_ID", "KEYBOARD", "MONKEY", "DBUS_SESSION_BUS_ADDRESS", "SSH_AUTH_SOCK", "XAUTHORITY"):
            self.assertFalse(ki.ist_schluessel(n), n)

    def test_adressen(self):
        self.assertEqual(ki.adressen("https://Beispiel.de/seite, *.example.org;.foo.net:443  münchen.de"), ["beispiel.de", "example.org", "foo.net", "xn--mnchen-3ya.de"])
        e = {"helfer": "claude", "netz": "anbieter", "adressen": ["example.org"], "gesperrt": ["statsig.example.org"]}
        for r, soll in (("api.anthropic.com", True), ("API.Anthropic.com.", True), ("www.example.org", True), ("statsig.example.org", False), ("boeseexample.org", False),
                        ("example.org.boese.de", False), ("1.1.1.1", False)):
            self.assertEqual(ki.netz_erlaubt(e, r), soll, r)
        self.assertTrue(ki.netz_erlaubt({**e, "netz": "frei"}, "irgendwo.de"))
        self.assertFalse(ki.netz_erlaubt({**e, "netz": "frei"}, "statsig.example.org"))
        for k, z in ki.HELFER.items():
            self.assertTrue(z["netz"], k)

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_genauigkeit(self):
        o = self.heim / "Bilder/Urlaub"
        for stufe in ki.PROTOKOLL:
            ki.leere_protokoll()
            for d in o.glob("neu"):
                d.unlink()
            self.lauf(f'echo gespraech; touch "{o}/neu"', protokoll=stufe)
            p = self.protokoll()
            self.assertIn("startet, Stufe", p, stufe)
            self.assertIn("beendet", p, stufe)
            self.assertEqual("Datei neu" in p, stufe in ("genau", "alles"), stufe)
            self.assertEqual(len(ki.mitschnitte()), int(stufe == "alles"), stufe)
        m = ki.mitschnitte()[0]
        self.assertEqual(os.stat(m["datei"]).st_mode & 0o777, 0o600)
        self.assertIn("gespraech", self.rastona("mitschnitt", "1", "schnell").stdout)
        for text, ab in (("wichtig", "grob"), ("ueblich", "normal"), ("klein", "genau")):
            self.stelle(protokoll="grob")
            ki.schreibe_protokoll(text, ab)
        self.assertIn("wichtig", self.protokoll())
        self.assertNotIn("ueblich", self.protokoll())
        self.assertEqual(ki.protokollzeilen(1)[0]["text"], "wichtig")
        ki.leere_protokoll()
        self.assertEqual((ki.mitschnitte(), len(ki.protokollzeilen())), ([], 1))

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_anmeldung_wird_nicht_mitgeschnitten(self):
        (self.heim / ".local/bin/qwen").write_text("#!/bin/sh\necho hallo\n")
        (self.heim / ".local/bin/qwen").chmod(0o755)
        self.stelle(stufe="reden", helfer="qwen", protokoll="alles")
        self.assertIn("hallo", self.rastona("anmelden").stdout)
        with mock.patch.dict(os.environ, {"RASTONA_KI_ANMELDUNG": "1"}):
            self.assertIn("hallo", self.rastona().stdout)
        self.assertEqual(ki.mitschnitte(), [])
        self.assertIn("mitgeschnitten", self.rastona().stdout)
        self.assertEqual(len(ki.mitschnitte()), 1)

    def test_mitschnitt_hoert_auf_statt_zu_stoeren(self):
        with mock.patch.object(ki.Mitschnitt, "GRENZE", 100):
            m = ki.Mitschnitt("a/../b", (0, 0))
        for _ in range(5):
            m.nimm("ä".encode() * 40)
        self.assertIsNone(m.f)
        self.assertEqual(Path(ki.mitschnitte()[0]["datei"]).parent.name, "ki-mitschnitte")

    def test_grosse_ordner_bremsen_nicht(self):
        gemeldet = []
        with mock.patch.object(ki.Aenderungen, "FRIST", -1):
            a = ki.Aenderungen([self.heim], gemeldet.append)
        a.pruefe()
        self.assertEqual(len(gemeldet), 1)
        self.assertIn("zu groß", gemeldet[0])

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_schluessel_bleiben_hier(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "nur-ein-test", "PATH": f"{self.heim}/.local/bin:/usr/bin:/bin"}):
            for an in (True, False):
                (self.heim / ".local/bin/claude").write_text('#!/bin/sh\necho "[$ANTHROPIC_API_KEY]"\n')
                (self.heim / ".local/bin/claude").chmod(0o755)
                self.stelle(stufe="reden", schluessel=an)
                self.assertIn("[nur-ein-test]" if an else "[]", self.rastona().stdout)

    def test_geladene_datei_lockert_nichts(self):
        self.stelle(netz="anbieter", zeit=30, nurlesen=["/x"], verwaltung=False)
        e = einstellungen.Einstellungen()
        d = self.heim / "fremd.json"
        d.write_text(json.dumps({"system": {"ki.netz": "frei", "ki.sehen": True, "ki.ordner": ["/"], "nacht.an": True, "ki.knopf": True}}))
        e.lade_sicherung(d)
        self.assertEqual(e["system"], {"ki.netz": "anbieter", "ki.zeit": 30, "ki.nurlesen": ["/x"], "ki.verwaltung": False, "nacht.an": True, "ki.knopf": "immer"})


class Einrichten(Heim):
    def terminal(self, antworten, *a):
        """Führt „rastona ki …“ an einem Pseudoterminal aus und beantwortet jede Frage mit dem nächsten Buchstaben."""
        haupt, neben = pty.openpty()
        p = subprocess.Popen([sys.executable, "-m", "rastona", "ki", *a], stdin=neben, stdout=neben, stderr=neben, start_new_session=True)
        os.close(neben)
        aus, offen, ende = b"", list(antworten), time.monotonic() + 40
        while select.select([haupt], [], [], max(0, ende - time.monotonic()))[0]:
            try:
                aus += os.read(haupt, 65536)
            except OSError:
                break
            if aus.endswith(b"[j/n] "):
                os.write(haupt, (offen.pop(0) if offen else "n").encode() + b"\n")
        os.close(haupt)
        p.kill() if time.monotonic() > ende else None
        return p.wait(10), aus.decode("utf-8", "replace")

    def werkzeug(self, skript):
        """Ein falsches curl, das dieses Installationsprogramm liefert."""
        d = self.heim / ".local/bin/curl"
        (self.heim / "skript").write_text(skript)
        d.write_text(f'#!/bin/sh\nwhile [ "$1" != -o ]; do shift; done\ncp {self.heim}/skript "$2"\n')
        d.chmod(0o755)
        os.environ["PATH"] = f"{self.heim}/.local/bin:/usr/bin:/bin"

    def test_tabelle_ist_vollstaendig(self):
        for k, z in ki.HELFER.items():
            self.assertTrue(z["skript"].startswith("https://") and z["seite"].startswith("https://"), k)
            self.assertTrue(z["konto"] and z["text"] and z["von"], k)
            self.assertTrue(z["anmelden"] or z.get("tipp"), k)
            self.assertEqual(ki.richte_heim(z, z["name"]).name, kiholen.heimname(z))

    def test_nein_aendert_nichts(self):
        self.werkzeug("#!/bin/sh\ntouch ~/lief\n")
        code, aus = self.terminal("n", "einrichten", "vibe")
        self.assertEqual(code, 0, aus)
        self.assertIn("https://mistral.ai/vibe/install.sh", aus)
        self.assertFalse((self.heim / "lief").exists() or (self.heim / ".config/rastona/einstellungen.json").exists())

    @unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
    def test_von_nichts_bis_angemeldet(self):
        self.werkzeug("#!/bin/bash\nprintf '#!/bin/sh\\nmkdir -p ~/.codex; echo Aufruf: $@; touch ~/.codex/auth.json\\n' > ~/.local/bin/codex; chmod +x ~/.local/bin/codex\n")
        self.assertEqual(kiholen.stand("codex"), {"installiert": False, "angemeldet": "nein"})
        code, aus = self.terminal("jjn", "einrichten", "codex")
        self.assertEqual(code, 0, aus)
        self.assertIn("Aufruf: login --device-auth", aus)
        self.assertEqual(kiholen.stand("codex"), {"installiert": True, "angemeldet": "ja"})
        self.assertEqual((ki.einstellung()["helfer"], ki.einstellung()["stufe"]), ("codex", "reden"))
        self.assertFalse((self.heim / ".codex").exists(), "die Anmeldung gehört in den Heimordner des Helfers")

    def test_kein_programm_unter_der_adresse(self):
        self.werkzeug("<html>Fehler</html>")
        code, aus = self.terminal("j", "einrichten", "claude")
        self.assertEqual(code, 1)
        self.assertIn("kein Installationsprogramm", aus)

    def test_python_umgebung_kommt_mit(self):
        h = self.heim / ".local/share/uv"
        for o in ("tools/vibe/bin", "python/cpython-3.14/bin"):
            (h / o).mkdir(parents=True)
        (h / "tools/vibe/pyvenv.cfg").write_text(f"home = {h}/python/cpython-3.14/bin\n")
        (h / "tools/vibe/bin/vibe").write_text("#!/bin/sh\n")
        (self.heim / ".local/bin/vibe").symlink_to(h / "tools/vibe/bin/vibe")
        self.assertEqual(ki.programmordner(str(self.heim / ".local/bin/vibe")), [h / "tools/vibe", h / "python/cpython-3.14"])


class Freigabe(Heim):
    def test_aus_ist_vorgabe(self):
        self.assertEqual(ki.einstellung()["stufe"], "aus")
        for kaputt in ("[", "[]", '{"system": 3}', '{"system": {"ki.stufe": "gott"}}', '{"system": {"ki.stufe": ["alles"]}}'):
            (self.heim / ".config/rastona/einstellungen.json").write_text(kaputt)
            self.assertEqual(ki.einstellung()["stufe"], "aus", kaputt)

    def test_ordner(self):
        h = self.heim
        (h / "umweg").symlink_to(h / ".ssh")
        for o in ("snap/browser", "go/bin", "zu/drin"):
            (h / o).mkdir(parents=True)
        for nein in ("", h, h.parent, "/", h / ".ssh", h / ".config", h / "umweg", "/etc", "/usr", "/tmp", h / "gibt-es-nicht", h / "Bilder/..", h / "snap/browser", h / "go", h / "go/bin"):
            with self.assertRaises(ki.Nein, msg=str(nein)):
                ki.pruefe_ordner(str(nein))
        self.assertEqual(ki.pruefe_ordner(str(h / "Bilder/Urlaub")), h / "Bilder/Urlaub")
        with mock.patch.object(Path, "is_dir", side_effect=PermissionError(13, "zu")), self.assertRaises(ki.Nein):
            ki.pruefe_ordner(str(h / "zu/drin"))

    def test_mehrere_ordner(self):
        h = self.heim
        (h / "Musik").mkdir()
        self.stelle(ordner=str(h / "Musik"))        # so stand es bis 0.37 in der Datei
        self.assertEqual(ki.einstellung()["ordner"], [str(h / "Musik")])
        self.assertEqual(einstellungen.Einstellungen()["system"]["ki.ordner"], [str(h / "Musik")])
        self.assertEqual(self.rastona("ordner", "dazu", str(h / "Bilder")).returncode, 0)
        self.assertEqual(self.rastona("ordner").stdout.splitlines(), [str(h / "Musik"), str(h / "Bilder")])
        self.assertEqual(self.rastona("ordner", "dazu", str(h / ".ssh")).returncode, 1)
        self.assertEqual(self.rastona("ordner", "weg", str(h / "Musik")).returncode, 0)
        self.assertEqual(self.rastona("ordner", "weg", str(h / "Musik")).returncode, 1)
        self.assertEqual(ki.einstellung()["ordner"], [str(h / "Bilder")])
        gut, falsch = ki.pruefe_alle([str(h / "fort"), str(h / "Bilder"), str(h / "Bilder")])
        self.assertEqual((gut, len(falsch)), ([h / "Bilder"], 1))

    def test_fremde_sicherung_schaltet_nichts_ein(self):
        d = self.heim / "fremd.json"
        d.write_text(json.dumps({"system": {"ki.stufe": "alles", "ki.befehl": "boese", "ki.helfer": "eigener", "nacht.an": True}}))
        neu = einstellungen.lies_sicherung(d)
        self.assertNotIn("ki.stufe", neu["system"])
        self.assertTrue(neu["system"]["nacht.an"])
        self.assertIn(("KI-Helfer", "boese"), einstellungen.befehle(neu))
        self.assertNotIn("ki.befehl", einstellungen.ohne_heikles(neu, einstellungen.gueltig({}))["system"])

    def test_aufruf_eines_starters(self):
        self.assertEqual(ki.aufruf("gimp %U", "/a b"), ["gimp", "/a b"])
        self.assertEqual(ki.aufruf('x "y z" %i %c', ""), ["x", "y z"])
        self.assertEqual(ki.aufruf("x --100%%", "/a"), ["x", "--100%", "/a"])

    def test_bescheid(self):
        from rastona import claudemelder
        with tempfile.TemporaryDirectory() as o, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": o}):
            claude, codex = (mock.Mock(z=ki.HELFER[h]) for h in ("claude", "codex"))
            self.assertEqual(ki.Lauf.bescheid(claude), [])
            claudemelder.ablage().mkdir(parents=True)
            self.assertEqual(ki.Lauf.bescheid(codex), [])
            schalter, werte = ki.Lauf.bescheid(claude)
            self.assertEqual((schalter, set(json.loads(werte)["hooks"])), ("--settings", set(claudemelder.EREIGNISSE)))

    def test_nur_rastona_kennt_das_passwort(self):
        r = self.rastona("verwaltung")
        self.assertEqual((r.returncode, r.stdout), (1, ""))


@unittest.skipIf(ki.kasten_geht(), "Abschottung geht hier nicht")
class Abschottung(Heim):
    PROBE = ('echo "stufe=$RASTONA_KI_STUFE"; cat {h}/geheim.txt {h}/Bilder/Urlaub/flucht; ls -a {h}; touch {h}/Bilder/Urlaub/neu && echo geschrieben; touch /usr/neu; '
             'echo "anzeige=$DISPLAY bus=$DBUS_SESSION_BUS_ADDRESS"; echo "geheim=$MEIN_TOKEN"; rastona-ki liste; cat /proc/1/environ; ls /run/user; grep -c @ /proc/net/unix; exit 7')

    def laufe(self, stufe):
        self.helfer(self.PROBE.format(h=self.heim))
        self.stelle(stufe=stufe, helfer="eigener", befehl="probehelfer", ordner=str(self.heim / "Bilder/Urlaub"))
        with mock.patch.dict(os.environ, {"MEIN_TOKEN": "abc123", "DISPLAY": ":5", "DBUS_SESSION_BUS_ADDRESS": "unix:abstract=x"}):
            return self.rastona()

    def test_nur_reden(self):
        r = self.laufe("reden")
        self.assertEqual(r.returncode, 7, r)
        self.assertIn("stufe=reden", r.stdout)
        self.assertIn("anzeige= bus=", r.stdout)
        self.assertIn("In dieser Freigabestufe", r.stdout)
        for nie in ("streng geheim", "abc123", "geschrieben"):
            self.assertNotIn(nie, r.stdout)
        self.assertFalse((self.heim / "Bilder/Urlaub/neu").exists())

    def test_ein_ordner(self):
        r = self.laufe("ordner")
        self.assertIn("geschrieben", r.stdout)
        self.assertTrue((self.heim / "Bilder/Urlaub/neu").exists())
        self.assertNotIn("streng geheim", r.stdout)
        self.assertNotIn(".ssh", r.stdout)

    def test_mehrere_ordner(self):
        (self.heim / "Musik").mkdir()
        self.helfer('for o in $(echo "$RASTONA_KI_ORDNER"); do echo da > "$o/neu.txt"; done; pwd')
        self.stelle(stufe="ordner", helfer="eigener", befehl="probehelfer", ordner=[str(self.heim / "Bilder/Urlaub"), str(self.heim / "fort"), str(self.heim / "Musik")])
        r = self.rastona()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(all((self.heim / o / "neu.txt").exists() for o in ("Bilder/Urlaub", "Musik")), r.stdout)
        self.assertIn("Nicht dabei", r.stdout)

    def test_verschachtelte_ordner(self):
        """Ein Helfer darf sich über einen Ordner im Ordner keinen fremden verschaffen."""
        h = self.heim
        aussen, innen, privat = h / "Dokumente", h / "Dokumente/Schule/Mathe", h / "Privat"
        innen.mkdir(parents=True)
        privat.mkdir()
        self.assertEqual(ki.ordner_dazu([str(innen)], str(aussen)), [str(aussen)])
        with self.assertRaises(ki.Nein):
            ki.ordner_dazu([str(aussen)], str(innen))
        self.assertEqual(ki.pruefe_alle([str(innen), str(aussen)]), ([aussen], []))
        (aussen / "Schule").rename(aussen / "weg")
        (aussen / "Schule").mkdir()
        innen.symlink_to(privat)
        for liste in ([str(aussen), str(innen)], [str(innen)]):
            self.helfer(f'touch "{privat}/da" "{innen}/da"; echo "[$RASTONA_KI_ORDNER]"')
            self.stelle(stufe="ordner", helfer="eigener", befehl="probehelfer", ordner=liste)
            r = self.rastona()
            self.assertEqual(list(privat.iterdir()), [], r.stdout)
        self.assertIn("woandershin", r.stderr)

    def test_entzogener_ordner_beendet(self):
        (self.heim / "Musik").mkdir()
        beide = [str(self.heim / "Bilder/Urlaub"), str(self.heim / "Musik")]
        self.helfer("sleep 20")
        self.stelle(stufe="ordner", helfer="eigener", befehl="probehelfer", ordner=beide[:1])
        p = subprocess.Popen([sys.executable, "-m", "rastona", "ki"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
        try:
            time.sleep(2)
            self.stelle(stufe="ordner", helfer="eigener", befehl="probehelfer", ordner=beide)
            time.sleep(1.2)
            self.assertIsNone(p.poll(), "ein weiterer Ordner beendet den Helfer")
            self.stelle(stufe="ordner", helfer="eigener", befehl="probehelfer", ordner=beide[1:])
            self.assertIn("wurde beendet", p.communicate(timeout=8)[0])
        finally:
            p.kill()

    def test_fremder_schluesselbund(self):
        """Der Helfer bekommt einen eigenen Sitzungsschlüsselbund des Kernels."""
        nummer = {"x86_64": 250, "aarch64": 219}.get(os.uname().machine)
        if not nummer:
            self.skipTest("Rechnerart ohne bekannte Nummer")
        frage = f"import ctypes; print('bund', ctypes.CDLL(None).syscall({nummer}, 0, -3, 0))"
        hier = subprocess.run([sys.executable, "-c", frage], capture_output=True, text=True).stdout
        if "bund -1" in hier:
            self.skipTest("kein Schlüsselbund in dieser Umgebung")
        self.helfer(f'/usr/bin/python3 -c "{frage}"')
        self.stelle(stufe="reden", helfer="eigener", befehl="probehelfer")
        dort = self.rastona().stdout
        self.assertIn("bund ", dort)
        self.assertNotIn(hier.strip(), dort)

    def test_aus(self):
        r = self.laufe("aus")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("stufe=", r.stdout)

    def test_ohne_abschottung_kein_start(self):
        self.stelle(stufe="reden", helfer="eigener", befehl="probehelfer")
        self.helfer("echo gestartet")
        with mock.patch.object(ki, "kasten_geht", return_value="geht nicht"), self.assertRaises(ki.Nein):
            ki.Lauf(ki.einstellung())


class NotAus(Heim):
    def test_beendet_auch_ohne_speichern(self):
        """Eine volle Platte darf den Not-Aus nicht aufhalten."""
        with mock.patch.object(ki, "setze", side_effect=OSError(28, "voll")), mock.patch.object(ki, "notaus") as n, mock.patch("sys.stderr"):
            self.assertEqual(ki.main(["aus"]), 1)
        self.assertEqual(n.call_count, 2)

    def test_findet_verwaiste(self):
        p = subprocess.Popen(["sleep", "300"], env={**os.environ, "RASTONA_KI_STUFE": "alles"}, start_new_session=True)
        fremd = subprocess.Popen(["sleep", "300"], start_new_session=True)
        self.addCleanup(lambda: (fremd.kill(), fremd.wait()))
        time.sleep(.2)
        ki.notaus()
        self.assertEqual(p.wait(5), -9)
        self.assertIsNone(fremd.poll())

    def test_entzogenes_programm_endet(self):
        s = ki.Schirm(None, Path("/"), None)
        a, b = mock.Mock(**{"poll.return_value": None}), mock.Mock(**{"poll.return_value": None})
        s.offen = [("a", a), ("b", b)]
        s.entziehe(["b"])
        a.kill.assert_called_once()
        b.kill.assert_not_called()
        self.assertEqual(s.offen, [("b", b)])


class Netz(unittest.TestCase):
    def test_nur_oeffentliche_adressen(self):
        for a in ("127.0.0.1", "10.0.0.1", "192.168.178.1", "172.16.3.4", "100.64.0.1", "169.254.169.254", "0.0.0.0", "224.0.0.1", "255.255.255.255", "::1", "::", "fe80::1", "fe80::1%eth0", "fd00::1",
                  "::ffff:192.168.0.1", "::ffff:127.0.0.1", "64:ff9b::c0a8:1", "2002:c0a8:0101::1", "::7f00:1", "::192.168.1.1", "unsinn"):
            self.assertFalse(kinetz.erlaubt(a), a)
        for a in ("1.1.1.1", "2606:4700::1111", "64:ff9b::101:101"):
            self.assertTrue(kinetz.erlaubt(a), a)

    def test_eigenes_ipv6_netz(self):
        with tempfile.NamedTemporaryFile("w") as f:
            f.write("20010db8000000000000000000000001 02 40 00 80 eth0\n2a00147000010002000000000000abcd 02 40 00 00 wlan0\n00000000000000000000000000000001 01 80 10 80 lo\n")
            f.flush()
            n = kinetz.eigene_netze(f.name)
        self.assertFalse(kinetz.erlaubt("2a00:1470:1:2::99", n))
        self.assertTrue(kinetz.erlaubt("2a00:1470:1:3::99", n))

    def frage(self, kopf):
        a, b = socket.socketpair()
        gemeldet = []
        v = kinetz.Vermittler(None, gemeldet.append, oben="")
        t = threading.Thread(target=v.bediene, args=(b,))
        t.start()
        a.sendall(kopf)
        a.settimeout(10)
        antwort = a.recv(9999)
        t.join(10)
        a.close()
        return antwort.split(b"\r\n")[0], gemeldet

    def test_heimnetz_wird_abgelehnt_und_gemeldet(self):
        for ziel in ("192.168.1.1:443", "127.0.0.1:80", "localhost:443", "[::1]:443", "1.1.1.1:22"):
            erste, gemeldet = self.frage(f"CONNECT {ziel} HTTP/1.1\r\n\r\n".encode())
            self.assertIn(b"403", erste, ziel)
            self.assertEqual(len(gemeldet), 1)
        self.assertIn(b"403", self.frage(b"GET http://10.0.0.1/ HTTP/1.1\r\nHost: x\r\n\r\n")[0])
        self.assertIn(b"502", self.frage(b"unsinn\r\n\r\n")[0])


    def test_nicht_erlaubte_namen(self):
        """Ohne Erlaubnis wird nicht einmal nach dem Namen gefragt; wird sie entzogen, enden offene Verbindungen."""
        ziel = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(ziel.close)
        gemeldet, verbunden, frei = [], [], {"gut.de"}
        v = kinetz.Vermittler(None, gemeldet.append, oben="", darf=lambda r: r in frei, verbunden=lambda *a: verbunden.append(a))
        with mock.patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.215.14", 443))]) as namen, \
             mock.patch.object(socket, "create_connection", side_effect=lambda *a: socket.socket()) as neu:
            def ruf(name):
                a, b = socket.socketpair()
                a.settimeout(5)
                threading.Thread(target=v.bediene, args=(b,), daemon=True).start()
                a.sendall(f"CONNECT {name}:443 HTTP/1.1\r\n\r\n".encode())
                return a
            with ruf("boese.de") as a:
                self.assertIn(b"403", a.recv(999))
            namen.assert_not_called()
            self.assertEqual(gemeldet, ["boese.de:443"])
            hier, dort = socket.socketpair()
            neu.side_effect = lambda *a: dort
            with ruf("gut.de") as a, hier:
                self.assertIn(b"200", a.recv(999))
                a.sendall(b"12345")
                self.assertEqual(hier.recv(99), b"12345")
                hier.sendall(b"abc")
                self.assertEqual(a.recv(99), b"abc")
                v.trenne()
                a.sendall(b"6")
                self.assertEqual(hier.recv(99), b"6")
                frei.clear()
                v.trenne()
                self.assertEqual(a.recv(99), b"")
        for _ in range(50):
            if len(verbunden) == 2:
                break
            time.sleep(.05)
        self.assertEqual(verbunden, [("gut.de:443",), ("gut.de:443", 6, 3)])


    def hallo(self, name):
        rein, raus = ssl.MemoryBIO(), ssl.MemoryBIO()
        with self.assertRaises(ssl.SSLWantReadError):
            ssl.create_default_context().wrap_bio(rein, raus, server_hostname=name).do_handshake()
        return raus.read()

    def test_name_in_der_verschluesselten_verbindung(self):
        h = self.hallo("gut.de")
        self.assertEqual(kinetz.tls_namen(h), ["gut.de"])
        geteilt = h[:3] + (100).to_bytes(2, "big") + h[5:105] + h[:3] + (len(h) - 105).to_bytes(2, "big") + h[105:]
        self.assertEqual(kinetz.tls_namen(geteilt), ["gut.de"])
        for n in range(len(h)):
            self.assertIsNone(kinetz.tls_namen(h[:n]))
        self.assertEqual(kinetz.tls_namen(self.hallo("1.2.3.4")), [])
        for falsch in (b"SSH-2.0-x\r\n", b"GET / HTTP/1.1\r\n\r\n", b"\x16\x03\x01\0\0", b"\x16\x03\x01\0\5\2\0\0\1\0", b"\x16\x03\x01\0\5\1\0\0\1\0"):
            with self.assertRaises(ValueError):
                kinetz.tls_namen(falsch)

    def ausflucht(self, kopf, dann=b"", begrenzt=True, darf=lambda r: r in ("gut.de", "93.184.215.14")):
        """Was das Ziel zu sehen bekommt, was gemeldet und womit verbunden wurde"""
        gemeldet, verbunden = [], []
        v = kinetz.Vermittler(None, gemeldet.append, oben="", darf=darf, verbunden=lambda *a: verbunden.append(a[0]), begrenzt=lambda: begrenzt)
        hier, dort = socket.socketpair()
        a, b = socket.socketpair()
        with mock.patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.215.14", 443))]), mock.patch.object(socket, "create_connection", return_value=dort), a, hier, dort:
            t = threading.Thread(target=v.bediene, args=(b,))
            t.start()
            a.settimeout(5)
            hier.settimeout(5)
            a.sendall(kopf)
            if dann and b" 200" in a.recv(999):
                a.sendall(dann)
            a.shutdown(socket.SHUT_WR)
            hier.shutdown(socket.SHUT_WR)
            t.join(5)
            self.assertFalse(t.is_alive())
            dort.close()
            da = b""
            while neu := hier.recv(9999):
                da += neu
        return da, gemeldet, verbunden[:1]

    def test_kein_umweg_ueber_erlaubte_namen(self):
        gut, boese = self.hallo("gut.de"), self.hallo("boese.de")
        tunnel = b"CONNECT gut.de:443 HTTP/1.1\r\n\r\n"
        self.assertEqual(self.ausflucht(tunnel, gut), (gut, [], ["gut.de:443"]))
        self.assertEqual(self.ausflucht(tunnel, boese), (b"", ["gut.de:443 (in Wahrheit an boese.de)"], []))
        self.assertEqual(self.ausflucht(tunnel, b"GET / HTTP/1.1\r\nHost: boese.de\r\n\r\n"), (b"", ["gut.de:443 (nicht erkennbar, an wen)"], []))
        self.assertEqual(self.ausflucht(tunnel), (b"", [], ["gut.de:443"]), "auf Vorrat verbunden")
        self.assertEqual(self.ausflucht(tunnel, self.hallo("1.2.3.4"))[0], b"")
        self.assertEqual(self.ausflucht(b"CONNECT 93.184.215.14:443 HTTP/1.1\r\n\r\n", boese)[0], b"")
        self.assertEqual(self.ausflucht(tunnel, boese, False), (boese, [], ["gut.de:443 (in Wahrheit an boese.de)"]), "ohne Regeln erlaubt, aber ehrlich im Protokoll")
        self.assertEqual(self.ausflucht(b"CONNECT gut.de:80 HTTP/1.1\r\n\r\n"), (b"", ["gut.de:80"], []))
        da = self.ausflucht(b"GET http://gut.de/a?b HTTP/1.1\r\nHost: boese.de\r\nhost : boese.de\r\nX-Da: ja\r\n\r\n")[0]
        self.assertEqual(da, b"GET /a?b HTTP/1.1\r\nHost: gut.de\r\nX-Da: ja\r\nConnection: close\r\n\r\n")
        for schmuggel in (b"X: y\nHost: boese.de", b"X: y\r\n Host: boese.de", b"X: y\rHost: boese.de"):
            self.assertEqual(self.ausflucht(b"GET http://gut.de/ HTTP/1.1\r\n" + schmuggel + b"\r\n\r\n")[0], b"")

    def test_nur_eine_anfrage(self):
        """Hinter dem Inhalt der ersten Anfrage könnte eine zweite an einen anderen Namen stehen."""
        zweite = b"GET /zwei HTTP/1.1\r\nHost: boese.de\r\n\r\n"
        ende = b"Connection: close\r\n\r\n"
        for kopf, inhalt in ((b"", b""), (b"Content-Length: 5\r\n", b"HALLO"), (b"Transfer-Encoding: chunked\r\n", b"5;x=y\r\nHALLO\r\n3\r\nduu\r\n0\r\nX: y\r\n\r\n")):
            da = self.ausflucht(b"POST http://gut.de/ HTTP/1.1\r\n" + kopf + b"\r\n" + inhalt + zweite)[0]
            self.assertEqual(da, b"POST / HTTP/1.1\r\nHost: gut.de\r\n" + kopf + ende + inhalt)
        for kopf in (b"Content-Length: 5\r\nContent-Length: 50\r\n", b"Content-Length: 5\r\nTransfer-Encoding: chunked\r\n", b"Transfer-Encoding: x, chunked\r\n", b"Content-Length: +5\r\n"):
            self.assertEqual(self.ausflucht(b"POST http://gut.de/ HTTP/1.1\r\n" + kopf + b"\r\nHALLO")[0], b"")

    def test_inhalt_in_kleinen_teilen(self):
        text = b"a\r\n0123456789\r\n0\r\n\r\n"
        r = kinetz.Rumpf([b"Transfer-Encoding: chunked"])
        self.assertEqual(b"".join(r.nimm(bytes([b])) for b in text + b"GET"), text)
        self.assertTrue(r.fertig)

    def test_verkleidete_namen(self):
        for n in ("BEISPIEL.com.", "bei\xadspiel.com", "beispiel\u3002com", "be\u2170spiel.com"):
            self.assertEqual(kinetz.reiner_name(n), "beispiel.com", n)
        for n in ("", ".", "a..b", "x" * 70 + ".de"):
            with self.assertRaises(ValueError):
                kinetz.reiner_name(n)
        gemeldet = self.ausflucht("CONNECT bei\xadspiel.com:443 HTTP/1.1\r\n\r\n".encode("latin-1"), darf=lambda r: r != "beispiel.com")[1]
        self.assertEqual(gemeldet, ["beispiel.com:443"])


class Bedienung(unittest.TestCase):
    def setUp(self):
        self.getan, self.gemeldet = [], []
        self.hand = mock.Mock()
        self.stelle = kihand.Stelle(None, lambda: {"gimp.desktop": "GIMP"}, lambda *a: self.getan.append(a), lambda: self.hand, self.gemeldet.append)

    def ruf(self, *w):
        a, b = socket.socketpair()
        a.sendall((w[0] if isinstance(w[0], bytes) else json.dumps(w).encode()) + b"\n")
        self.stelle.bediene(b)
        antwort = json.loads(a.recv(99999))
        a.close()
        return antwort

    def test_nur_freigegebene_programme(self):
        for n in ("firefox", "/usr/bin/gimp", "gimp; rm -rf /", ""):
            self.assertIn("nicht freigegeben", self.ruf("oeffne", n)["fehler"])
        self.assertEqual(self.getan, [])
        self.ruf("oeffne", "gimp", "/x/bild.png")
        self.assertEqual(self.getan, [("gimp.desktop", "/x/bild.png")])
        self.assertEqual(sum("abgelehnt" in z for z in self.gemeldet), 4)

    def test_sage_und_zeige(self):
        gesagt = []
        self.assertIn("fehler", self.ruf("sage", "Hallo"))      # ohne Anzeige gibt es beides nicht
        self.stelle.sage = lambda text, ort: gesagt.append((text, ort))
        self.assertNotIn("fehler", self.ruf("sage", "Ich", "öffne den Brief."))
        self.assertIn("langsamer", self.ruf("sage", "Noch was")["fehler"])
        self.stelle.gesagt = -9
        self.assertIn("Alles", self.ruf("zeige", "5", "6", "Hier klicken")["fehler"])
        self.stelle.ganz = True
        self.assertIn("rastona-ki zeige", self.ruf("zeige", "x", "6", "Hier klicken")["fehler"])
        self.assertNotIn("fehler", self.ruf("zeige", "5", "6", "Hier", "klicken"))
        self.assertEqual(gesagt, [("Ich öffne den Brief.", None), ("Hier klicken", [5, 6])])

    def test_unsinn_schadet_nicht(self):
        for w in (b"{", b"[]", b"[1]", b'{"a": 1}', b'["klick", "a", "b"]', b'["tue"]', b'["__init__"]', b"[" * 50000):
            self.assertTrue(self.ruf(w)["fehler"])
        self.hand.klick.assert_not_called()

    def test_getippter_text_steht_nicht_im_protokoll(self):
        self.ruf("tippe", "mein Geheimnis")
        self.hand.tippe.assert_called_with("mein Geheimnis")
        self.assertEqual(self.gemeldet, ["tippt 14 Zeichen"])

    def test_sehen_und_handeln_einzeln_verboten(self):
        self.stelle.darf = lambda was: was == "sehen"
        for w in (("klick", "1", "1"), ("tippe", "x"), ("taste", "a"), ("ziehe", "1", "1", "2", "2"), ("rolle", "1", "1", "1")):
            self.assertIn("verboten", self.ruf(*w)["fehler"])
        self.assertEqual(self.hand.method_calls, [])
        self.stelle.darf = lambda was: was == "handeln"
        self.assertIn("verboten", self.ruf("bild")["fehler"])
        self.assertIn("verboten", self.ruf("fenster")["fehler"])
        self.assertEqual(self.ruf("klick", "1", "1"), {"text": ""})

    def test_png(self):
        b = kihand.png(2, 1, bytes([1, 2, 3, 0, 4, 5, 6, 0]))
        import struct
        import zlib
        i = b.index(b"IDAT")
        self.assertEqual(zlib.decompress(b[i + 4:i + 4 + struct.unpack(">I", b[i - 4:i])[0]]), bytes([0, 3, 2, 1, 6, 5, 4]))


class Antworten(unittest.TestCase):
    """Was ein Helfer antwortet, zählt nur als geprüfte Daten."""

    def setUp(self):
        from rastona import kistelle
        self.s, self.alle = kistelle, skins.lade_skins()

    def test_skin(self):
        name, basis, werte, verlauf = self.s.lies_skin('Gern!\n```json\n{"name": "Abend\\u0000rot", "basis": "glas", "hintergrund": ["#ff8800", "url(http://x)", "#220033"], '
                                                       '"werte": {"akzent": "#FF5500", "hoehe": 9999, "gibtesnicht": 1, "hintergrund": "bleibt", "schwebend": true}}\n```', self.alle)
        self.assertEqual((name, basis, werte, verlauf), ("Abendrot", "glas", {"akzent": "#ff5500", "schwebend": True}, ["#ff8800", "#220033"]))
        skins.fertig(next(s for s in self.alle if s["id"] == "glas"), werte)
        for nein in ("", "kein JSON", "{}", '{"basis": "gibtsnicht", "werte": {"akzent": "#ffffff"}}', '{"basis": "glas", "werte": {}}', '{"basis": "glas", "werte": 3}', "{" * 5000):
            self.assertIsNone(self.s.lies_skin(nein, self.alle), nein[:30])

    def test_frage_nennt_jede_option(self):
        t = self.s.skinfrage("blau", self.alle)
        for k, o in skins.OPTIONEN.items():
            if not o.get("immer") and k != "hintergrund":
                self.assertIn(f"\n{k}: ", t)
        self.assertLess(len(t.encode()), 100_000)      # ein einzelnes Argument darf unter Linux 128 KiB lang sein

    def test_regel(self):
        r = regeln.regel(self.s.lies_json('{"klasse": "Spotify", "lage": "rechts", "flaeche": 2, "befehl": "rm"}'))
        self.assertEqual(self.s.beschreibe(r), "Spotify: Rechts, Arbeitsfläche 2")
        self.assertNotIn("befehl", r)

    def test_absturz_gibt_nichts_privates_preis(self):
        z = {"COREDUMP_COMM": "gedit", "COREDUMP_SIGNAL_NAME": "SIGSEGV", "COREDUMP_UID": "1000", "COREDUMP_CMDLINE": "gedit /home/kind/Tagebuch.txt", "COREDUMP_CWD": "/home/kind",
             "COREDUMP_ENVIRON": "TOKEN=geheim", "MESSAGE": "Process 77 (gedit) of user 1000 dumped core.\n\nStack trace of thread 77:\n#0  0x00007f12 g_free (libglib-2.0.so.0 + 0x5e)\n"
             "#1  0x00007f13 n/a (/home/kind/plugin.so + 0x1)\n"}
        a = self.s.absturztext(z)
        self.assertEqual(a["text"], "Programm: gedit\nSignal: SIGSEGV\nZuletzt ausgeführt:\n#0 g_free in libglib-2.0.so.0\n#1 ? in plugin.so")
        self.assertIsNone(self.s.absturztext({"MESSAGE": [1, 2]}))



class Lebende(unittest.TestCase):
    def test_laufende_wird_jedes_mal_neu_gelesen(self):
        """Der Not-Aus beendet, was hier steht. Eine gemerkte Antwort ließe einen Helfer weiterlaufen."""
        self.assertFalse(hasattr(ki.laufende, "cache_info"))


if __name__ == "__main__":
    unittest.main()
