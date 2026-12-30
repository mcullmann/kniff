"""Woher ein Fenster kommt: aus einem Flatpak oder vom Rechner selbst.

Dasselbe Programm kann zweimal da sein, einmal als Paket der Distribution und einmal als Flatpak. Beide haben eigene Daten und
oft gleichlautende Fensterklassen. Nur der Vorgang hinter dem Fenster verrät, welches von beiden offen ist.
"""
import re
from pathlib import Path


def kennt_vorgang(d):
    """Weiß der Bildschirm selbst, welcher Vorgang ein Fenster geöffnet hat?"""
    v = d.has_extension("X-Resource") and d.res_query_version(1, 2)
    return bool(v) and (v.server_major, v.server_minor) >= (1, 2)


def vorgang(d, nr):
    """Abgeschottete Programme (Flatpak) nennen in _NET_WM_PID eine Nummer, die nur bei ihnen gilt. Der Bildschirm kennt die richtige."""
    from Xlib import error
    from Xlib.ext import res
    try:
        for i in d.res_query_client_ids([{"client": nr, "mask": res.LocalClientPIDMask}]).ids:
            if i.spec.mask & res.LocalClientPIDMask and len(i.value):
                return int(i.value[0])
    except error.XError:
        pass
    return 0


def kennung(pid, proc="/proc"):
    """Kennung des Flatpaks, zu dem ein Vorgang gehört. Leer: keins. None: nicht zu erfahren."""
    try:
        gruppe = (Path(proc) / str(pid) / "cgroup").read_text("utf-8", "replace") if pid else None
    except OSError:
        gruppe = None
    if gruppe is None:
        return None
    if m := re.search(r"/app-flatpak-(.+)-\d+\.scope", gruppe):
        return re.sub(r"\\x([0-9a-f]{2})", lambda z: chr(int(z[1], 16)), m[1])
    try:        # ohne systemd
        info = (Path(proc) / str(pid) / "root/.flatpak-info").read_text("utf-8", "replace")
    except OSError:
        return ""
    m = re.search(r"^name=(\S+)$", info, re.M)
    return m[1] if m else ""
