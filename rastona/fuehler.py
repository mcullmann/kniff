"""Was Fühler und Kernel über den Rechner verraten: Wärme, Lüfter, Grafik, Takt, Akku, Laufwerke. Für das Widget „Mein Rechner“.

Alles wird nur gelesen, das meiste aus /sys und /proc. Manche Fühler antworten langsam und nvidia-smi ist ein eigenes Programm:
Darum läuft miss() in einem Hintergrundfaden und liest nur, was jemand sehen will. Was es hier nicht gibt, ist None.
"""
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

CPU = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "soc_thermal", "cpu", "thinkpad", "dell_smm", "acpitz")        # der beste Fühler zuerst
KERN = re.compile(r"package id|tdie|cpu", re.I)                         # Beschriftung des Fühlers, der den ganzen Prozessor meint
ZONEN = ("x86_pkg_temp", "cpu-thermal", "cpu_thermal", "soc-thermal", "cpu0-thermal")
GRAFIK, LAGER = ("amdgpu", "nouveau", "radeon", "xe", "i915"), ("nvme", "drivetemp")
ECHT = re.compile(r"(ext[234]|xfs|btrfs|f2fs|vfat|exfat|ntfs3?|fuseblk|zfs|jfs|reiserfs|bcachefs)$")
ARTEN = ("grad", "grafik", "grafikspeicher", "gradgrafik", "gradssd", "luefter", "takt", "akku", "datentraeger", "adresse", "vorgaenge", "laufwerke")


def lies(pfad):
    try:
        return Path(pfad).read_text("utf-8", "replace").strip()
    except OSError:
        return ""


def zahl(pfad):
    t = lies(pfad)
    return int(t) if re.fullmatch(r"-?\d+", t) else None


def schlaeft(geraet):
    """Eine Grafikkarte im Tiefschlaf: Schon das Ablesen würde sie wecken und Strom kosten."""
    return lies(Path(geraet) / "power/runtime_status") in ("suspended", "suspending")


def waerme(ordner):
    """[(Beschriftung, Grad)] eines Bausteins. Fühler ohne Anschluss melden 0 oder unsinnige Werte."""
    aus = []
    for p in sorted(ordner.glob("temp*_input")):
        w = zahl(p)
        if w is not None and 1000 <= w <= 150_000:
            aus.append((lies(str(p).replace("_input", "_label")), w / 1000))
    return aus


def bausteine(wurzel):
    return [(lies(o / "name"), o) for o in sorted(Path(wurzel, "class/hwmon").glob("hwmon*"))]


def grad_prozessor(wurzel="/sys"):
    funde = {}
    for name, o in bausteine(wurzel):
        if name in CPU:
            funde.setdefault(name, []).extend(waerme(o))
    for name in CPU:
        werte = funde.get(name)
        if werte:
            return round(max([g for t, g in werte if KERN.search(t)] or ([werte[0][1]] if name in ("acpitz", "thinkpad", "dell_smm") else [g for _, g in werte])))
    zonen = {lies(z / "type"): zahl(z / "temp") for z in Path(wurzel, "class/thermal").glob("thermal_zone*")}
    return next((round(zonen[n] / 1000) for n in ZONEN if zonen.get(n) and 1000 <= zonen[n] <= 150_000), None)


def grad_von(namen, wurzel="/sys"):
    werte = [g for name, o in bausteine(wurzel) if name in namen and not schlaeft(o / "device") for _, g in waerme(o)]
    return round(max(werte)) if werte else None


def luefter(wurzel="/sys"):
    """Umdrehungen je Minute. Steht ein Lüfter, zählt er trotzdem; ohne Fühler None."""
    werte = [w for _, o in bausteine(wurzel) if not schlaeft(o / "device") for p in sorted(o.glob("fan*_input")) if (w := zahl(p)) is not None and 0 <= w < 30_000]
    laufend = [w for w in werte if w]
    return (laufend or [0]) if werte else None


def takt(wurzel="/sys", proc="/proc"):
    """Mittlere Geschwindigkeit der Kerne in MHz."""
    werte = [w / 1000 for p in Path(wurzel, "devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq") if (w := zahl(p))]
    werte = werte or [float(x) for x in re.findall(r"^cpu MHz\s*:\s*([\d.]+)", lies(Path(proc, "cpuinfo")), re.M)]
    return round(sum(werte) / len(werte)) if werte else None


def grafik_amd(wurzel="/sys"):
    """(Last in %, belegter und ganzer Speicher in Bytes); None, wenn es keine solche Karte gibt."""
    funde = []
    for p in sorted(Path(wurzel, "class/drm").glob("card*/device/gpu_busy_percent")):
        g = p.parent
        last = None if schlaeft(g) else zahl(p)
        if last is not None:
            funde.append((last, zahl(g / "mem_info_vram_used") or 0, zahl(g / "mem_info_vram_total") or 0))
    return max(funde, key=lambda f: f[2]) if funde else None        # die mit dem größten Speicher ist die eigentliche


def nvidia_wach(wurzel="/sys", proc="/proc"):
    karten = list(Path(proc, "driver/nvidia/gpus").glob("*"))
    return any(not schlaeft(Path(wurzel, "bus/pci/devices", k.name)) for k in karten)


def grafik_nvidia(text=None):
    """(Last, belegter, ganzer Speicher, Grad) aus nvidia-smi."""
    if text is None:
        try:
            text = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True, timeout=5, check=True).stdout
        except (OSError, subprocess.SubprocessError, ValueError):
            return None
    for z in text.splitlines():
        w = [int(t) if t.strip().isdecimal() else None for t in z.split(",")]
        if len(w) == 4 and w[0] is not None:
            return w[0], (w[1] or 0) << 20, (w[2] or 0) << 20, w[3]
    return None


def akku(wurzel="/sys"):
    """Ladestand, ob er lädt, Leistung in Watt und Minuten bis leer oder voll. Akkus von Maus und Tastatur zählen nicht."""
    da = voll = jetzt = watt = 0
    laedt = haengt = False
    prozente = []
    for o in sorted(Path(wurzel, "class/power_supply").glob("*")):
        if lies(o / "type") != "Battery" or lies(o / "scope") == "Device" or lies(o / "present") == "0":
            continue
        volt = (zahl(o / "voltage_now") or 0) / 1e6
        e, g = zahl(o / "energy_now"), zahl(o / "energy_full")
        if e is None:       # manche Akkus zählen Ladung statt Energie
            e, g = ((x or 0) * volt for x in (zahl(o / "charge_now"), zahl(o / "charge_full")))
        p = zahl(o / "power_now")
        watt += abs(p) / 1e6 if p is not None else abs(zahl(o / "current_now") or 0) / 1e6 * volt
        da, voll, jetzt = da + 1, voll + (g or 0), jetzt + (e or 0)
        if (k := zahl(o / "capacity")) is not None:
            prozente.append(k)
        laedt, haengt = laedt or lies(o / "status") == "Charging", haengt or lies(o / "status") != "Discharging"
    if not da or not (voll or prozente):
        return None
    weg = (voll - jetzt if laedt else jetzt) / 1e6
    return {"voll": min(100, round(100 * jetzt / voll) if voll else round(sum(prozente) / len(prozente))), "laedt": laedt, "netz": haengt, "watt": round(watt, 1),
            "minuten": round(60 * weg / watt) if watt > .5 and voll and (laedt or not haengt) else 0}


def datentraeger(proc="/proc", wurzel="/sys"):
    """Bytes, die von echten Laufwerken gelesen und darauf geschrieben wurden; Teile eines Laufwerks zählten sonst doppelt."""
    rein = raus = 0
    da = False
    for z in lies(Path(proc, "diskstats")).splitlines():
        t = z.split()
        if len(t) > 9 and Path(wurzel, "block", t[2], "device").exists():
            rein, raus, da = rein + int(t[5]) * 512, raus + int(t[9]) * 512, True
    return (rein, raus) if da else None


def adresse():
    """Die Adresse im eigenen Netz. Das Verbinden mit UDP schickt nichts ab, es wählt nur den Weg."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


def eigenes(proc="/proc"):
    """Das Gerät, auf dem die eigenen Dateien liegen."""
    try:
        nummer = os.stat(Path.home()).st_dev
        for z in lies(Path(proc, "self/mounts")).splitlines():
            t = z.split(" ")
            if ECHT.match(t[2]) and os.path.isdir(t[1]) and os.stat(t[1]).st_dev == nummer:
                return t[0]
    except (OSError, IndexError):
        pass
    return None


def laufwerke(proc="/proc"):
    """[(Ort, Name)] eingehängter Laufwerke zum Aussuchen, ohne das mit den eigenen Dateien (steht als „Festplatte“ da) und Winziges wie /boot."""
    aus, da = [], {eigenes(proc)}
    for z in lies(Path(proc, "self/mounts")).splitlines():
        t = [re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), x) for x in z.split(" ")]
        if len(t) > 2 and t[0] not in da and ECHT.match(t[2]) and not re.match(r"/(boot|efi|snap|var/lib|etc)(/|$)", t[1]):
            da.add(t[0])
            aus.append((t[1], "System" if t[1] == "/" else os.path.basename(t[1])))
    return aus


def platz(pfad):
    try:
        p = shutil.disk_usage(pfad)
    except OSError:
        return {"voll": 0, "frei": "nicht da"}
    return {"voll": round(100 * p.used / p.total) if p.total else 0, "frei": f"{p.free / 1e9:.0f} GB frei"}


def miss(will, orte=(), vorher=None):
    """Misst die gewünschten Arten. vorher: das letzte Ergebnis; daraus wird, was je Sekunde über die Laufwerke geht."""
    vorher, aus = vorher or {}, {"zeit": time.monotonic()}
    if {"grafik", "grafikspeicher", "gradgrafik"} & set(will):
        karte = (*g, None) if (g := grafik_amd()) else None
        if shutil.which("nvidia-smi"):      # höchstens alle fünf Sekunden: Jeder Aufruf hält die Karte wach
            alt = vorher.get("nvidia")
            neu = alt if alt and aus["zeit"] - alt[0] < 5 else (aus["zeit"], grafik_nvidia() if nvidia_wach() else None)
            aus["nvidia"] = neu
            karte = neu[1] or karte
        aus["grafik"] = karte[0] if karte else None
        aus["grafikspeicher"] = {"voll": round(100 * karte[1] / karte[2]), "belegt": karte[1], "ganz": karte[2]} if karte and karte[2] else None
        aus["gradgrafik"] = karte[3] if karte and karte[3] is not None else grad_von(GRAFIK)
    einzeln = {"grad": grad_prozessor, "gradssd": lambda: grad_von(LAGER), "luefter": luefter, "takt": takt, "akku": akku, "adresse": adresse,
               "vorgaenge": lambda: sum(n.isdigit() for n in os.listdir("/proc")), "laufwerke": lambda: [{"pfad": p, "name": n} for p, n in laufwerke()]}
    aus |= {k: f() for k, f in einzeln.items() if k in will}
    if "datentraeger" in will:
        summe, alt = datentraeger(), vorher.get("summe")
        aus["summe"], dauer = summe, aus["zeit"] - vorher.get("zeit", 0)
        aus["datentraeger"] = summe and {k: max(0, round((summe[i] - alt[i]) / dauer)) if alt and dauer > 0 else 0 for i, k in enumerate(("rein", "raus"))}
    aus["orte"] = {p: platz(p) for p in orte}
    return aus
