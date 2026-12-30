import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import claudemelder as c  # noqa: E402


class Fall(unittest.TestCase):
    def setUp(self):
        o = tempfile.TemporaryDirectory()
        self.addCleanup(o.cleanup)
        self.o = Path(o.name)
        self.umgebung = {**{k: w for k, w in os.environ.items() if not k.startswith(("CLAUDE", "XDG_CACHE"))}, "HOME": o.name}
        p = mock.patch.dict(os.environ, self.umgebung, clear=True)
        p.start()
        self.addCleanup(p.stop)
        self.datei = c.einstellungsdatei()

    def haken(self, daten, *mehr, **umgebung):
        """Genau so, wie Claude Code den Hook startet."""
        a = subprocess.run(["/bin/sh", "-c", c.befehl(*mehr)], input=daten if isinstance(daten, str) else json.dumps(daten), text=True, capture_output=True, env={**self.umgebung, **umgebung}, timeout=20)
        self.assertEqual((a.returncode, a.stdout, a.stderr), (0, "", ""))
        return c.lies(self.o)


class Einstellungen(Fall):
    def test_an_und_aus(self):
        self.assertFalse(c.an())
        c.schalte(True)
        self.assertTrue(c.an())
        self.assertEqual(self.datei.stat().st_mode & 0o777, 0o600)
        c.schalte(True)
        self.assertEqual(self.datei.read_text().count(c.KENNUNG), 2 * len(c.EREIGNISSE))      # nicht doppelt
        c.schalte(False)
        self.assertEqual(json.loads(self.datei.read_text()), {})

    def test_fremdes_bleibt(self):
        self.datei.parent.mkdir()
        alt = {"model": "opus", "hooks": {"Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "ton"}]}], "Unbekannt": []}, "z": "ä"}
        text = json.dumps(alt)
        self.datei.write_text(text)
        self.datei.chmod(0o640)
        c.schalte(True)
        neu = json.loads(self.datei.read_text("utf-8"))
        self.assertEqual((neu["model"], neu["hooks"]["Stop"][0], len(neu["hooks"]["Stop"])), ("opus", alt["hooks"]["Stop"][0], 2))
        self.assertEqual(self.datei.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.datei.with_name("settings.vor-rastona.json").read_text(), text)
        c.schalte(False)
        self.assertEqual(json.loads(self.datei.read_text("utf-8")), alt)

    def test_eigener_neben_fremdem_in_einer_gruppe(self):
        fremd = {"type": "command", "command": "ton"}
        d = {"hooks": {"Stop": [{"hooks": [fremd, {"type": "command", "command": c.befehl()}]}]}}
        self.assertEqual(c.ohne_eigene(d), {"hooks": {"Stop": [{"hooks": [fremd]}]}})

    def test_unlesbares_bleibt_unberuehrt(self):
        self.datei.parent.mkdir()
        for text in ("{ // Bemerkung", "[]", '{"hooks": []}', '{"hooks": {"Stop": {}}}'):
            self.datei.write_text(text)
            self.assertFalse(c.an())
            for ein in (True, False):
                with self.assertRaises(c.Nein):
                    c.schalte(ein)
            self.assertEqual(self.datei.read_text(), text)
        self.datei.write_text('{"disableAllHooks": true}')
        with self.assertRaises(c.Nein):
            c.schalte(True)

    def test_verweis_bleibt(self):
        self.datei.parent.mkdir()
        echt = self.o / "punktdateien.json"
        echt.write_text("{}")
        self.datei.symlink_to(echt)
        c.schalte(True)
        self.assertTrue(self.datei.is_symlink() and c.KENNUNG in echt.read_text())


class Haken(Fall):
    def test_ohne_widget_nichts(self):
        self.assertEqual(self.haken({"hook_event_name": "Stop", "session_id": "a"}), [])
        self.assertFalse(c.ablage().exists())
        self.assertEqual(len(self.haken({"hook_event_name": "Stop", "session_id": "a"}, True)), 1)

    def test_ereignisse(self):
        c.ablage().mkdir(parents=True)
        (self.o / "garten/.git").mkdir(parents=True)
        (self.o / "garten/beet").mkdir()
        d = {"session_id": "a", "cwd": str(self.o / "garten/beet"), "transcript_path": "/v"}
        z = self.haken({**d, "hook_event_name": "Stop", "last_assistant_message": "**Fertig:** Alles `gut`.\n\nMehr dazu."})[0]
        self.assertEqual((z["was"], z["text"], z["projekt"], z["verlauf"]), ("fertig", "Fertig: Alles gut.", "garten", "/v"))
        self.assertIn(os.getpid(), z["kette"])
        z = self.haken({**d, "hook_event_name": "PermissionRequest", "tool_name": "AskUserQuestion", "tool_input": {"questions": [{"question": "Rot?"}]}})[0]
        self.assertEqual((z["was"], z["text"], z["werkzeug"]), ("erlaubnis", "Rot?", ""))
        z = self.haken({**d, "hook_event_name": "PermissionRequest", "tool_name": "Bash", "tool_input": {"command": "ls"}})[0]
        self.assertEqual((z["text"], z["werkzeug"]), ("ls", "Bash"))
        self.assertEqual(self.haken({**d, "hook_event_name": "Notification", "notification_type": "permission_prompt"})[0]["was"], "wartet")
        self.assertEqual(self.haken({**d, "hook_event_name": "Notification", "notification_type": "auth_success"}), [])
        self.assertEqual(self.haken({**d, "hook_event_name": "Stop"}, CLAUDE_CODE_ENTRYPOINT="sdk-cli"), [])
        for unsinn in ("", "{", "[]", '{"hook_event_name": 1}'):
            self.assertEqual(self.haken(unsinn), [])

    def test_kern(self):
        self.assertEqual(c.kern("Erledigt.\n\n- Soll ich [das](x) auch *noch* tun?"), ("frage", "Erledigt. Soll ich das auch *noch* tun?"))
        self.assertEqual(c.kern("a" * 200 + "\n\nWeiter?"), ("frage", "Weiter?"))
        self.assertEqual(c.kern("```\ncode\n```\n# Fertig\n\nrest"), ("fertig", "Fertig"))
        self.assertEqual(c.kern(""), ("fertig", ""))

    def test_projekt(self):
        self.assertEqual(c.projekt(str(self.o)), "")
        self.assertEqual(c.projekt(str(self.o / "a/b")), "b")
        self.assertEqual(c.projekt(None), "")

    def test_rastona_entfernt(self):
        with mock.patch.object(c, "__file__", "/gibt es/nicht's/rastona/claudemelder.py"):
            self.assertEqual(self.haken({}), [])

    def test_hoechstens(self):
        c.ablage().mkdir(parents=True)
        for i in range(60):
            (c.ablage() / f"{i + 1}-1.json").write_text("{}")
        self.haken_ohne_lesen()
        self.assertEqual(len(list(c.ablage().iterdir())), c.VIELE)

    def haken_ohne_lesen(self):
        c.melde(json.dumps({"hook_event_name": "Stop", "session_id": "a"}))


class Lesen(Fall):
    """Im Heimordner des KI-Helfers kann alles Mögliche liegen."""
    def test_fremde_dateien(self):
        o = self.o.joinpath(*c.UNTER)
        o.mkdir(parents=True)
        gut = {"was": "fertig", "ns": 5, "sitzung": "a", "text": "x" * 9999, "kette": ["1", 2, True], "projekt": 3}
        (o / "5-1.json").write_text(json.dumps(gut))
        (self.o / "geheim").write_text(json.dumps(gut))
        (o / "6-1.json").symlink_to(self.o / "geheim")
        os.mkfifo(o / "7-1.json")
        (o / "8-1.json").mkdir()
        (o / "9-1.json").write_text("[" * 60000)
        (o / "10-1.json").write_text(json.dumps({**gut, "ns": 2 ** 70}))
        (o / "bleibt.txt").write_text("")
        z = c.lies(self.o)
        self.assertEqual([(len(m["text"]), m["kette"], m["projekt"]) for m in z], [(c.LANG * 2, [2], "")])
        self.assertTrue((self.o / "geheim").exists() and (o / "bleibt.txt").exists())
        self.assertEqual(c.lies(self.o), [])

    def test_ordner_als_verweis(self):
        echt = self.o / "echt/rastona/claude"
        echt.mkdir(parents=True)
        (echt / "5-1.json").write_text("{}")
        (self.o / ".cache").symlink_to(self.o / "echt")
        self.assertEqual(c.lies(self.o), [])
        self.assertTrue((echt / "5-1.json").exists())


if __name__ == "__main__":
    unittest.main()
