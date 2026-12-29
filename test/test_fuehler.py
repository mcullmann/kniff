"""Prüft an nachgebauten Verzeichnissen, was fuehler.py aus /sys und /proc liest."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import fuehler  # noqa: E402


class Fuehler(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.w = Path(t.name)

    def lege(self, ordner, **werte):
        for k, v in werte.items():
            p = self.w / ordner / k
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"{v}\n")

    def fuehler(self, nr, name, **werte):
        self.lege(f"class/hwmon/hwmon{nr}", name=name, **werte)

    def test_nichts_da(self):
        for f in (fuehler.grad_prozessor, fuehler.luefter, fuehler.grafik_amd, fuehler.akku):
            self.assertIsNone(f(self.w), f.__name__)
        self.assertIsNone(fuehler.grad_von(fuehler.GRAFIK, self.w))
        self.assertIsNone(fuehler.takt(self.w, self.w))
        self.assertIsNone(fuehler.datentraeger(self.w, self.w))

    def test_prozessor(self):
        self.lege("class/thermal/thermal_zone0", type="x86_pkg_temp", temp=52000)
        self.assertEqual(fuehler.grad_prozessor(self.w), 52)
        self.fuehler(0, "acpitz", temp1_input=27800, temp2_input=99000)
        self.assertEqual(fuehler.grad_prozessor(self.w), 28)
        self.fuehler(1, "coretemp", temp1_input=61000, temp1_label="Package id 0", temp2_input=64000, temp2_label="Core 0")
        self.assertEqual(fuehler.grad_prozessor(self.w), 61, "Der Wert für den ganzen Prozessor zählt, nicht ein Kern oder das Gehäuse")

    def test_amd_ohne_aufschlag(self):
        self.fuehler(0, "k10temp", temp1_input=80000, temp1_label="Tctl", temp2_input=60000, temp2_label="Tdie")
        self.assertEqual(fuehler.grad_prozessor(self.w), 60)

    def test_unsinn_zaehlt_nicht(self):
        self.fuehler(0, "coretemp", temp1_input=0, temp2_input=-128000, temp3_input="kaputt")
        self.fuehler(1, "thinkpad", fan1_input=65535)
        self.assertIsNone(fuehler.grad_prozessor(self.w))
        self.assertIsNone(fuehler.luefter(self.w))

    def test_luefter(self):
        self.fuehler(0, "thinkpad", fan1_input=0)
        self.assertEqual(fuehler.luefter(self.w), [0])
        self.fuehler(1, "nct6775", fan1_input=900, fan2_input=0, fan3_input=1200)
        self.assertEqual(fuehler.luefter(self.w), [900, 1200])

    def test_schlafende_karte_wird_nicht_geweckt(self):
        self.lege("class/drm/card0/device", gpu_busy_percent=7, mem_info_vram_used=1 << 30, mem_info_vram_total=4 << 30)
        self.assertEqual(fuehler.grafik_amd(self.w), (7, 1 << 30, 4 << 30))
        self.lege("class/drm/card0/device/power", runtime_status="suspended")
        self.assertIsNone(fuehler.grafik_amd(self.w))
        self.fuehler(0, "amdgpu", temp1_input=50000)
        self.lege("class/hwmon/hwmon0/device/power", runtime_status="suspended")
        self.assertIsNone(fuehler.grad_von(fuehler.GRAFIK, self.w))

    def test_nvidia(self):
        self.assertEqual(fuehler.grafik_nvidia("12, 1024, 8192, 47\n"), (12, 1 << 30, 8 << 30, 47))
        self.assertIsNone(fuehler.grafik_nvidia("[N/A], [N/A], [N/A], 47\n"))
        self.assertIsNone(fuehler.grafik_nvidia("NVIDIA-SMI has failed\n"))

    def test_akku(self):
        self.lege("class/power_supply/maus", type="Battery", scope="Device", capacity=10)
        self.assertIsNone(fuehler.akku(self.w))
        self.lege("class/power_supply/BAT0", type="Battery", status="Discharging", energy_now=30_000_000, energy_full=60_000_000, power_now=10_000_000, capacity=50)
        self.assertEqual(fuehler.akku(self.w), {"voll": 50, "laedt": False, "netz": False, "watt": 10.0, "minuten": 180})
        self.lege("class/power_supply/BAT0", status="Charging")
        self.assertEqual(fuehler.akku(self.w)["laedt"], True)

    def test_akku_mit_ladung_statt_energie(self):
        self.lege("class/power_supply/BAT1", type="Battery", status="Discharging", charge_now=2_000_000, charge_full=4_000_000, current_now=-1_000_000, voltage_now=12_000_000)
        self.assertEqual(fuehler.akku(self.w), {"voll": 50, "laedt": False, "netz": False, "watt": 12.0, "minuten": 120})

    def test_datentraeger_zaehlt_teile_nicht_doppelt(self):
        self.lege("block/sda/device", x=1)
        (self.w / "diskstats").write_text("8 0 sda 1 0 100 0 1 0 50 0\n8 1 sda1 1 0 100 0 1 0 50 0\n7 0 loop0 1 0 9 0 1 0 9 0\n")
        self.assertEqual(fuehler.datentraeger(self.w, self.w), (51200, 25600))

    def test_laufwerke(self):
        (self.w / "self").mkdir()
        (self.w / "self/mounts").write_text("/dev/sda2 / ext4 rw 0 0\n/dev/sda1 /boot/efi vfat rw 0 0\nproc /proc proc rw 0 0\n/dev/sdb1 /media/ich/Mein\\040Stick exfat rw 0 0\n/dev/sdb1 /mnt/doppelt exfat rw 0 0\nnas:/x /mnt/nas nfs4 rw 0 0\n")
        with mock.patch.object(fuehler, "eigenes", return_value="/dev/sda2"):
            self.assertEqual(fuehler.laufwerke(self.w), [("/media/ich/Mein Stick", "Mein Stick")])

    def test_nur_gewuenschtes(self):
        with mock.patch.object(fuehler, "grafik_amd", side_effect=AssertionError), mock.patch.object(fuehler, "akku", side_effect=AssertionError):
            aus = fuehler.miss({"grad"}, ["/gibt/es/nicht"])
        self.assertEqual(set(aus), {"zeit", "grad", "orte"})
        self.assertEqual(aus["orte"]["/gibt/es/nicht"]["frei"], "nicht da")


if __name__ == "__main__":
    unittest.main()
