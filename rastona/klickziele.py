#!/usr/bin/python3
"""Was sich in einem Fenster anklicken lässt, für die Sprachsteuerung: „Klick auf Speichern“. Läuft als eigener Vorgang, ohne Qt.

Zuerst nennen die Programme ihre Knöpfe selbst (knoepfe.py, AT-SPI). Viele tun das nicht; deshalb liest Rastona zusätzlich die Schrift
im Bild des Fensters. Beides geschieht auf diesem Rechner, das Bild liegt nur im Arbeitsspeicher.

  rastona klickziele fenster X Y BREITE HOEHE   [{"name", "rolle", "x", "y", "b", "h"}] als JSON, in Bildpunkten des Bildschirms
  rastona klickziele ort NAME                   eigene Ordner und Dateien mit diesem Namen: [{"id", "name"}] als JSON
"""
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import kihand, sprachbefehle

FRIST = 12
HOECHSTENS = 400


def aus_schrift(hand, x, y, b, h):
    """Die Wörter im Bild und die Zeilenteile, zu denen sie gehören."""
    from .bildtext import LESESPRACHEN
    programm = shutil.which("tesseract") or shutil.which("tesseract-ocr")
    if not programm or b < 20 or h < 20:
        return []
    umgebung = {**os.environ, "OMP_THREAD_LIMIT": "2"}
    da = subprocess.run([programm, "--list-langs"], capture_output=True, text=True, timeout=FRIST, env=umgebung)
    sprachen = [s for s in LESESPRACHEN.split() if s in (da.stdout + da.stderr).split()]
    faktor, bild = 2 if b * h < 2_500_000 else 1, hand.ausschnitt(x, y, b, h)
    if faktor == 2:
        bild = doppelt(b, h, bild)
    aus = subprocess.run([programm, "-", "-", "--psm", "11", *(["-l", "+".join(sprachen)] if sprachen else []), "tsv"], input=kihand.png(b * faktor, h * faktor, bild),
                         capture_output=True, timeout=FRIST, env=umgebung).stdout.decode("utf-8", "replace")
    zeilen = {}
    for z in csv.DictReader(io.StringIO(aus), delimiter="\t", quoting=csv.QUOTE_NONE):
        try:
            if float(z["conf"]) < 35 or not any(c.isalnum() for c in z["text"]):
                continue
            k = z["block_num"], z["par_num"], z["line_num"]
            zeilen.setdefault(k, []).append((z["text"].strip("|[]{}<>"), *(int(z[n]) // faktor for n in ("left", "top", "width", "height"))))
        except (KeyError, ValueError, TypeError):
            continue
    ziele = []
    for w in zeilen.values():
        gruppe = []
        for t in [*w, None]:        # eine große Lücke trennt zwei Knöpfe in derselben Zeile
            if gruppe and (t is None or t[1] - gruppe[-1][1] - gruppe[-1][3] > 1.1 * max(t[4], gruppe[-1][4])):
                ziele.append(zusammen(gruppe, x, y))
                if len(gruppe) > 1:
                    ziele += [zusammen([g], x, y, "wort") for g in gruppe]
                gruppe = []
            if t:
                gruppe.append(t)
    return ziele


def zusammen(teile, x, y, rolle="schrift"):
    l, o = min(t[1] for t in teile), min(t[2] for t in teile)
    return {"name": " ".join(t[0] for t in teile), "rolle": rolle, "x": x + l, "y": y + o, "b": max(t[1] + t[3] for t in teile) - l, "h": max(t[2] + t[4] for t in teile) - o}


def doppelt(b, h, daten):
    """Jeder Bildpunkt viermal: Kleine Schrift liest Tesseract so viel besser."""
    aus = bytearray()
    for i in range(h):
        z = daten[i * b * 4:(i + 1) * b * 4]
        breit = bytearray(len(z) * 2)
        for k in range(4):
            breit[k::8] = breit[k + 4::8] = z[k::4]
        aus += breit + breit
    return bytes(aus)


def ziele(hand, x, y, b, h):
    """Knöpfe zuerst. Schrift zählt nur, wo kein Knopf liegt."""
    gross_b, gross_h = hand.groesse()
    r, u = min(x + b, gross_b), min(y + h, gross_h)
    x, y = max(x, 0), max(y, 0)
    b, h = r - x, u - y
    try:
        from . import knoepfe
        da = [z for z in knoepfe.liste() if z.get("name") and x <= z["x"] + z["b"] / 2 <= x + b and y <= z["y"] + z["h"] / 2 <= y + h]
    except Exception as f:      # fremde Programme antworten hier mit allem Möglichen
        print("rastona: Knöpfe:", type(f).__name__, f, file=sys.stderr)
        da = []
    try:
        schrift = aus_schrift(hand, x, y, b, h)
    except (OSError, subprocess.SubprocessError) as f:
        print("rastona: Schrift im Fenster:", f, file=sys.stderr)
        schrift = []

    def in_knopf(z):
        mx, my = z["x"] + z["b"] / 2, z["y"] + z["h"] / 2
        return any(k["x"] <= mx <= k["x"] + k["b"] and k["y"] <= my <= k["y"] + k["h"] and k["b"] * k["h"] < 120_000 for k in da)
    return (da + [z for z in schrift if not in_knopf(z)])[:HOECHSTENS]


def orte(was, frist=3, mehr=12):
    """Ordner und Dateien der Person, deren Name passt. Verstecktes und fremde Platten bleiben außen vor."""
    from gi.repository import GLib
    wurzeln = [GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + n)) for n in ("DESKTOP", "DOCUMENTS", "DOWNLOAD", "PICTURES", "MUSIC", "VIDEOS")]
    daheim = str(Path.home())
    offen, aus, ende = [(daheim, 0)], [], time.monotonic() + frist
    offen += [(o, 1) for o in dict.fromkeys(wurzeln) if o and o != daheim and os.path.isdir(o)]
    gesehen = set()
    while offen and time.monotonic() < ende:
        ordner, tief = offen.pop(0)     # Naheliegendes zuerst
        if ordner in gesehen:
            continue
        gesehen.add(ordner)
        try:
            eintraege = list(os.scandir(ordner))
        except OSError:
            continue
        for e in eintraege:
            if e.name.startswith("."):
                continue
            try:
                ist_ordner = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            g = sprachbefehle.guete(was, e.name if ist_ordner else os.path.splitext(e.name)[0])
            if g:
                aus.append((-g, tief, len(aus), {"id": "datei:" + e.path, "name": e.name}))
            if ist_ordner and 0 < tief < 6:
                offen.append((e.path, tief + 1))
    aus.sort(key=lambda z: z[:3])
    return [z[3] for z in aus if z[0] == aus[0][0]][:mehr]


def main(a):
    if len(a) == 2 and a[0] == "ort":
        aus = orte(a[1])
    elif len(a) == 5 and a[0] == "fenster":
        aus = ziele(kihand.Hand(os.environ.get("DISPLAY")), *map(int, a[1:]))
    else:
        return 1
    print(json.dumps(aus, ensure_ascii=False))
    return 0
