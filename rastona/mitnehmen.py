"""Wer von einer anderen Oberfläche kommt, findet seine angehefteten Programme in der Leiste wieder.

Gelesen werden die Leisten von Cinnamon, KDE Plasma und GNOME; geändert wird dort nichts. Das geschieht einmal je Konto.
"""
import json
import re
from pathlib import Path

from gi.repository import Gio

from . import einstellungen, programme

CINNAMON = (("panel-launchers@cinnamon.org", "launcherList"), ("grouped-window-list@cinnamon.org", "pinned-apps"))
MAIL = ("x-scheme-handler/mailto", "x-scheme-handler/mid", "message/rfc822")


def rein(k):
    """„org.kde.kate.desktop:flatpak“ (Cinnamon) und „applications:org.kde.kate.desktop“ (KDE) heißen hier „org.kde.kate“."""
    k = k.removeprefix("applications:").removesuffix(":flatpak")
    return Path(k).name.removesuffix(".desktop")


def standard(typ):
    i = Gio.AppInfo.get_default_for_type(typ, False)
    return (i.get_id() or "") if i else ""


def cinnamon(config):
    """[(Stand, Programme)]"""
    aus, stand = [], 0
    for baustein, feld in CINNAMON:
        for ort in (config / "cinnamon/spices", Path.home() / ".cinnamon/configs"):      # der zweite galt bis Cinnamon 5.4
            dateien = sorted((ort / baustein).glob("*.json"), key=lambda p: (len(p.stem), p.stem))
            for p in dateien:
                try:
                    w = json.loads(p.read_text("utf-8"))[feld]
                    aus += einstellungen.texte(w.get("value", w.get("default")))
                    stand = max(stand, p.stat().st_mtime)
                except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
                    continue
            if dateien:
                break
    return stand, aus


def plasma(config):
    aus, p = [], config / "plasma-org.kde.plasma.desktop-appletsrc"
    try:
        text, stand = p.read_text("utf-8", "replace"), p.stat().st_mtime
    except OSError:
        return 0, []
    for zeile in re.findall(r"^launchers=(.+)$", text, re.M):
        for w in zeile.split(","):
            w = {"preferred://browser": standard("x-scheme-handler/https"), "preferred://filemanager": standard("inode/directory")}.get(w, w)
            if w.endswith(".desktop"):
                aus.append(w)
    return stand, aus


def gnome():
    quelle = Gio.SettingsSchemaSource.get_default()
    if not quelle or not quelle.lookup("org.gnome.shell", True):
        return []
    return list(Gio.Settings.new("org.gnome.shell").get_strv("favorite-apps"))


def angeheftet():
    """Was in der bisherigen Oberfläche angeheftet ist, der Reihe nach. Gab es mehrere, gilt die zuletzt geänderte."""
    config = einstellungen.ordner().parent
    _, aus = max((cinnamon(config), plasma(config)), key=lambda t: (bool(t[1]), t[0]))
    return list(dict.fromkeys(k for k in map(rein, aus or gnome()) if k))


def uebersetzt(liste, e, alle):
    """Nur, was es hier gibt. Dateimanager und Terminal der alten Oberfläche weichen denen von Rastona wie in programme.uebernimm_…"""
    aus = []
    for k in liste:
        if k in programme.DATEIMANAGER and "rastona-dateien" in alle:
            k = "rastona-dateien"
        elif k in programme.WUNSCH_NAMEN[0] and "rastona-terminal" in alle and not e["system"].get("terminal"):
            k = "rastona-terminal"
        if k in alle:
            aus.append(k)
    return list(dict.fromkeys(aus))


def uebernimm(e, p):
    """Ergänzt Leiste und Kacheln einmal je Konto. Antwortet mit den neu angehefteten Kennungen und dem Stand davor für „Rückgängig“."""
    if e["mitgenommen"]:
        return [], None
    e["mitgenommen"] = True
    neu = uebersetzt(angeheftet(), e, p.alle)
    vorher = {k: e[k] and list(e[k]) for k in ("leiste", "kacheln")}
    frisch = e["leiste"] is None
    if not neu:
        return [], None

    def richtig(k):
        """Rastona hatte selbst etwas vorgeschlagen, benutzt wurde aber dasselbe Programm aus dem anderen Paket: Dort liegen die Daten."""
        return k if k in neu else next((n for n in neu if programme.zwillinge(k, n) and p.flatpak(k) != p.flatpak(n)), k)
    if frisch:
        e["leiste"] = neu + [k for k in ("rastona-dateien",) if k in p.alle and k not in neu]
    else:
        e["leiste"] = list(dict.fromkeys([richtig(k) for k in e["leiste"]] + neu))
    e["kacheln"] = list(dict.fromkeys(richtig(k) for k in (p.vorschlag() if e["kacheln"] is None else e["kacheln"])))
    # Ein Klick auf eine Mailadresse soll dasselbe Mailprogramm öffnen.
    mail = [k for k in neu if "Email" in (p.alle[k].get_categories() or "").split(";") and MAIL[0] in p.alle[k].get_supported_types()]
    vorher["mail"] = None
    if mail and (alt := standard(MAIL[0])) not in [k + ".desktop" for k in mail]:
        vorher["mail"] = alt
        programme.merke_standard(mail[0] + ".desktop", [t for t in MAIL if t in p.alle[mail[0]].get_supported_types()])
    return [] if frisch else [k for k in e["leiste"] if k not in vorher["leiste"]], vorher


def zurueck(e, vorher):
    e["leiste"], e["kacheln"] = list(vorher["leiste"]), list(vorher["kacheln"] or e["kacheln"])
    if vorher["mail"]:
        programme.merke_standard(vorher["mail"], MAIL)
