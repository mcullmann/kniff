"""Die Paketquelle unterschreibt nur, was sie selbst gebaut hat, und der Schlüssel dafür ist an main gebunden."""
import importlib.machinery
import importlib.util
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
lader = importlib.machinery.SourceFileLoader("paketquelle_bauen", str(WURZEL / "paket/paketquelle-bauen"))
bauen = importlib.util.module_from_spec(importlib.util.spec_from_loader("paketquelle_bauen", lader))
with mock.patch("sys.dont_write_bytecode", True):
    lader.exec_module(bauen)


def arch_paket(ort, fassung, text):
    ort.mkdir(parents=True, exist_ok=True)
    p = ort / f"rastona-{fassung}-1-any.pkg.tar.gz"
    info = "".join(f"{k} = {w}\n" for k, w in (("pkgname", "rastona"), ("pkgbase", "rastona"), ("pkgver", f"{fassung}-1"), ("pkgdesc", text), ("size", "1"), ("url", "x"), ("license", "x"),
                                                 ("arch", "any"), ("builddate", "1"), ("packager", "x"), ("depend", "x"))).encode()
    with tarfile.open(p, "w:gz") as t:
        z = tarfile.TarInfo(".PKGINFO")
        z.size = len(info)
        t.addfile(z, io.BytesIO(info))
    return p


@unittest.skipUnless(shutil.which("gpg"), "braucht gpg")
class Bestand(unittest.TestCase):
    """Im Zweig „pakete“ könnte auch jemand anderes etwas abgelegt haben."""

    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.ordner.cleanup)
        cls.bund = {}
        for name in ("echt", "fremd"):
            o = Path(cls.ordner.name) / name
            o.mkdir(mode=0o700)
            with mock.patch.dict(os.environ, {"GNUPGHOME": str(o)}):
                subprocess.run(["gpg", "--batch", "--quiet", "--passphrase", "", "--quick-generate-key", "Probe", "ed25519", "sign", "never"], check=True, capture_output=True)
                cls.addClassCleanup(subprocess.run, ["gpgconf", "--homedir", str(o), "--kill", "all"], check=False)
                cls.bund[name] = (str(o), bauen.schluessel())

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.alt, self.neu = Path(t.name) / "alt", Path(t.name) / "neu"
        self.alt.mkdir()
        self.neu.mkdir()
        self.mit("echt")

    def mit(self, name):
        u = mock.patch.dict(os.environ, {"GNUPGHOME": self.bund[name][0]})
        u.start()
        self.addCleanup(u.stop)
        self.fpr = self.bund[name][1]

    def lege(self, name, inhalt=b"x"):
        (self.alt / name).parent.mkdir(parents=True, exist_ok=True)
        (self.alt / name).write_bytes(inhalt)

    def uebernommen(self, grenze="1.0"):
        fremd = bauen.uebernimm(self.alt, self.neu, self.fpr, grenze)
        return sorted(p.relative_to(self.neu).as_posix() for p in self.neu.rglob("*") if p.is_file()), fremd

    def test_nur_unterschriebenes(self):
        self.lege("apt/pool/rastona_0.9_all.deb")
        self.lege("rpm/fedora/rastona-0.9-1.noarch.rpm")
        bauen.schreibe_bestand(self.alt, self.fpr)
        self.lege("apt/pool/rastona_0.99_all.deb", b"untergeschoben")
        self.lege("rpm/fedora/rastona-0.9-1.noarch.rpm", b"veraendert")
        da, fremd = self.uebernommen()
        self.assertEqual(da, ["apt/pool/rastona_0.9_all.deb"])
        self.assertEqual(fremd, ["apt/pool/rastona_0.99_all.deb", "rpm/fedora/rastona-0.9-1.noarch.rpm"])

    def test_nichts_ueber_der_laufenden_fassung(self):
        for f in ("0.9", "1.0", "1.0.1", "999.0"):
            self.lege(f"apt/pool/rastona_{f}_all.deb")
        bauen.schreibe_bestand(self.alt, self.fpr)
        self.assertEqual(self.uebernommen()[0], ["apt/pool/rastona_0.9_all.deb", "apt/pool/rastona_1.0_all.deb"])

    def test_fremder_schluessel_und_fehlendes_verzeichnis(self):
        self.lege("apt/pool/rastona_0.9_all.deb")
        self.assertEqual(self.uebernommen()[0], [])
        self.mit("fremd")
        bauen.schreibe_bestand(self.alt, self.fpr)
        self.mit("echt")
        self.assertEqual(self.uebernommen()[0], [])

    def test_text_neben_der_unterschrift_zaehlt_nicht(self):
        self.lege("a")
        bauen.schreibe_bestand(self.alt, self.fpr)
        self.lege("b")
        d = self.alt / "bestand.asc"
        d.write_text(f"{bauen.summe(b'x')}  b\n" + d.read_text() + f"{bauen.summe(b'x')}  b\n")
        self.assertNotIn("b", self.uebernommen()[0])

    def test_keine_verweise(self):
        """Durch einen Verweis hindurch schriebe das Skript an eine fremde Stelle."""
        draussen = self.neu.parent / "draussen"
        draussen.mkdir()
        (draussen / "Packages").write_bytes(b"x")
        self.lege("ordner/Packages")
        self.lege("datei")
        bauen.schreibe_bestand(self.alt, self.fpr)
        shutil.rmtree(self.alt / "ordner")
        (self.alt / "ordner").symlink_to(draussen)
        (self.alt / "datei").unlink()
        (self.alt / "datei").symlink_to(draussen / "Packages")
        self.assertEqual(self.uebernommen()[0], [])

    def test_verworfenes_wird_neu_gebaut(self):
        self.lege(f"apt/pool/rastona_{(WURZEL / 'paket/fassung').read_text().strip()}_all.deb")
        self.lege("rpm/fedora/rastona.rpm")
        bauen.schreibe_bestand(self.alt, self.fpr)
        with mock.patch.object(bauen, "lauf", side_effect=RuntimeError) as lauf, mock.patch.object(bauen, "schluessel", return_value=self.fpr), mock.patch.object(bauen, "lies_bestand", return_value={"apt/pool/" + p.name: bauen.summe(b"x") for p in (self.alt / "apt/pool").iterdir()}):
            with self.assertRaises(RuntimeError):
                bauen.main(self.neu, self.alt)
            self.assertIn("deb-bauen", str(lauf.call_args))

    def test_ziel_muss_leer_sein(self):
        (self.neu / "x").write_text("")
        with self.assertRaises(SystemExit):
            bauen.main(self.neu, self.alt)

    @unittest.skipUnless(shutil.which("bsdtar"), "braucht bsdtar")
    def test_arch_unterschreibt_nur_das_eigene(self):
        gebaut = arch_paket(self.neu.parent / "bau", "1.0", "echt")
        arch_paket(self.neu, "999.0", "untergeschoben")
        bauen.arch(self.neu, gebaut, self.fpr)
        self.assertEqual([p.name for p in self.neu.glob("*pkg*.sig")], ["rastona-1.0-1-any.pkg.tar.gz.sig"])
        with tarfile.open(self.neu / "rastona.db") as t:
            self.assertEqual([n for n in t.getnames() if n.endswith("desc")], ["rastona-1.0-1/desc"])


class Ablauf(unittest.TestCase):
    """Der Arbeitsablauf auf GitHub gibt den Schlüssel nur main."""

    def test_schluessel_haengt_an_main(self):
        text = (WURZEL / ".github/workflows/paketquelle.yml").read_text("utf-8")
        auftrag = text.split("  veroeffentlichen:")[1]
        self.assertRegex(auftrag, r"(?m)^    if: github\.ref == 'refs/heads/main'$")
        self.assertRegex(auftrag, r"(?m)^    environment: paketquelle$")
        self.assertNotIn("secrets.", text.split("  veroeffentlichen:")[0])

    def test_fremde_bausteine_mit_festem_stand(self):
        for d in (WURZEL / ".github/workflows").glob("*.yml"):
            text = d.read_text("utf-8")
            for was in re.findall(r"uses: (\S+)", text):
                self.assertRegex(was, r"@[0-9a-f]{40}$")
            self.assertEqual(text.count("uses: actions/checkout@"), text.count("persist-credentials: false"))


if __name__ == "__main__":
    unittest.main()
