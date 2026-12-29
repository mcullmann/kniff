"""Das Aussehen des Dateiverwalters Nemo: ein GTK-Design, das auf dem vorhandenen aufbaut.

Es übernimmt das gewählte Design des Systems und ergänzt nur Regeln für Fenster von Nemo.
Andere Programme sehen deshalb aus wie zuvor. Die Farben stammen aus dem Skin.
"""
import hashlib
import re
import shutil
from pathlib import Path

from .skins import abgesetzt, getoent, kontrast, misch

MENUES = "nemo-menues.css"      # liest die Erweiterung rastona_dateien.py, damit nur die Menüs von Nemo so aussehen


def farben(s):
    """Rahmen in der Flächenfarbe, Dateien auf einer Karte in der Fensterfarbe; alles bleibt lesbar."""
    f = s["farben"]
    text = f["text"]
    return {"rahmen": f["flaeche"], "karte": f["fenster"], "text": text, "neben": f["nebentext"], "linie": f["linie"],
            "feld": f["fenster"], "akzent": f["akzent"], "akzenttext": f["akzenttext"],
            "akzentwort": abgesetzt(f["akzent"], f["flaeche"], 4.5),
            "wahl": f["auswahl"] if kontrast(f["auswahl"], text) >= 4.5 else getoent(f["fenster"], f["akzent"], .3, text),
            "hauch": getoent(f["flaeche"], text, .08, text), "druck": getoent(f["flaeche"], text, .15, text),
            "kartenhauch": getoent(f["fenster"], text, .06, text)}


def ecken(s):
    """Rundung der Karte, folgt den Fensterecken; ganz eckige Skins bekommen einen Hauch."""
    return min(max(s["fenster"]["radius"], 4), 14)


def nemo_css(s):
    c, r = farben(s), ecken(s)
    k = max(r - 4, 3)       # Knöpfe und Zeilen etwas weniger rund als die Karte
    return f'''
.nemo-window {{ background-color: {c["rahmen"]}; background-image: none; color: {c["text"]}; }}
.nemo-window menubar {{ background: none; border: none; box-shadow: none; padding: 3px 6px 0 6px; color: {c["neben"]}; }}
.nemo-window menubar > menuitem {{ padding: 5px 10px; border: none; border-radius: {k}px; box-shadow: none; color: {c["neben"]}; }}
.nemo-window menubar > menuitem:hover {{ background: {c["hauch"]}; color: {c["text"]}; }}

/* Kopfzeile */
.nemo-window toolbar.primary-toolbar {{ background: none; border: none; box-shadow: none; padding: 6px 10px 8px 10px; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar button {{
    min-width: 34px; min-height: 34px; padding: 0; border: none; border-radius: {k}px;
    background: none; box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar button:hover {{ background: {c["hauch"]}; }}
.nemo-window toolbar.primary-toolbar button:active {{ background: {c["druck"]}; }}
.nemo-window toolbar.primary-toolbar button:checked {{ background: {c["wahl"]}; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar button:disabled {{ background: none; color: alpha({c["neben"]}, .45); }}

/* Ordner zum Anklicken und Pfad zum Tippen teilen sich dasselbe Feld */
.nemo-window toolbar.primary-toolbar stack {{
    background: {c["feld"]}; border: 1px solid {c["linie"]}; border-radius: {r}px; }}
.nemo-window toolbar.primary-toolbar .linked.path-bar:not(.vertical) > button {{
    background: none; border: none; box-shadow: none; min-width: 0; min-height: 28px; margin: 2px 1px; padding: 0 10px; border-radius: {k}px; color: {c["neben"]}; font-weight: normal; }}
.nemo-window toolbar.primary-toolbar .linked.path-bar:not(.vertical) > button.slider-button {{ min-width: 20px; padding: 0 3px; }}
.nemo-window toolbar.primary-toolbar .linked.path-bar:not(.vertical) > button:hover {{ background: {c["kartenhauch"]}; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar .linked.path-bar:not(.vertical) > button:checked {{ background: {c["wahl"]}; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar .linked.path-bar:not(.vertical) > button:checked label {{ color: {c["text"]}; font-weight: bold; }}
.nemo-window toolbar.primary-toolbar stack entry {{
    min-height: 30px; padding: 0 12px; border: 1px solid transparent; border-radius: {max(r - 1, 3)}px;
    background: none; box-shadow: none; color: {c["text"]}; caret-color: {c["akzentwort"]}; }}
.nemo-window toolbar.primary-toolbar stack entry:focus {{ border-color: {c["akzent"]}; box-shadow: inset 0 0 0 1px {c["akzent"]}; }}
.nemo-window toolbar.primary-toolbar stack entry selection {{ background: {c["akzent"]}; color: {c["akzenttext"]}; }}
.nemo-window toolbar.primary-toolbar stack entry:not(:focus) selection {{ background: none; color: {c["text"]}; }}

/* Der Schalter „Ordner | Pfad“ */
.nemo-window toolbar.primary-toolbar .rastona-weg {{ background: {c["druck"]}; border-radius: {r}px; padding: 3px; margin-right: 6px; }}
.nemo-window toolbar.primary-toolbar .rastona-weg button {{
    min-height: 28px; min-width: 0; padding: 0 11px; border-radius: {k}px; color: {c["text"]}; }}
.nemo-window toolbar.primary-toolbar .rastona-weg button:checked {{
    background: {c["akzent"]}; color: {c["akzenttext"]}; box-shadow: 0 1px 3px alpha(black, .25); }}
.nemo-window toolbar.primary-toolbar .rastona-weg button:checked label {{ color: {c["akzenttext"]}; font-weight: bold; }}

/* Seitenleiste */
.nemo-window .sidebar, .nemo-window .sidebar .view, .nemo-window .nemo-places-sidebar, .nemo-window .sidebar scrolledwindow,
.nemo-window .sidebar viewport {{ background-color: {c["rahmen"]}; color: {c["text"]}; border: none; box-shadow: none; }}
.nemo-window .sidebar {{ padding: 0 6px; }}
.nemo-window .places-treeview {{
    -GtkTreeView-vertical-separator: 12;
    -NemoPlacesTreeView-disk-full-bg-color: {c["druck"]}; -NemoPlacesTreeView-disk-full-fg-color: {c["akzent"]};
    -NemoPlacesTreeView-disk-full-bar-width: 3px; -NemoPlacesTreeView-disk-full-bar-radius: 1px;
    -NemoPlacesTreeView-disk-full-bottom-padding: 0px; -NemoPlacesTreeView-disk-full-max-length: 90px; }}
.nemo-window .sidebar .view.cell, .nemo-window .sidebar .view.cell:backdrop {{ border-radius: 0; border: none; }}
.nemo-window .sidebar .view.cell:hover {{ background-color: {c["hauch"]}; color: {c["text"]}; }}
.nemo-window .sidebar .view.cell:selected, .nemo-window .sidebar .view.cell:selected:focus {{
    background-color: {c["wahl"]}; background-image: none; color: {c["text"]}; }}
.nemo-window .sidebar .view.expander {{ color: {c["neben"]}; }}

/* Die Dateien liegen auf einer Karte */
.nemo-window grid > paned > separator, .nemo-window paned > separator {{
    background-color: {c["rahmen"]}; background-image: none; border: none; box-shadow: none; min-width: 6px; min-height: 6px; }}
.nemo-window notebook {{ background: none; border: none; box-shadow: none; }}
.nemo-window .nemo-window-pane notebook > stack {{ background: {c["karte"]}; border: 1px solid {c["linie"]}; border-radius: {r}px; box-shadow: none; }}
.nemo-window .nemo-window-pane {{ padding: 0 10px 0 0; }}
.nemo-window .nemo-window-pane scrolledwindow {{ background: none; border: none; box-shadow: none; }}
.nemo-window .nemo-window-pane .view {{ background-color: {c["karte"]}; color: {c["text"]}; border-radius: {max(r - 1, 3)}px; }}
.nemo-window .nemo-window-pane .view:selected, .nemo-window .nemo-window-pane .view:selected:focus,
.nemo-window .nemo-window-pane .view:selected:backdrop {{ background-color: {c["wahl"]}; background-image: none; color: {c["text"]}; }}
.nemo-window .nemo-window-pane .nemo-canvas-item {{ border-radius: {k}px; }}
.nemo-window .nemo-window-pane .rubberband {{ background: alpha({c["akzent"]}, .18); border: 1px solid {c["akzent"]}; border-radius: 3px; }}
.nemo-window .nemo-window-pane treeview.view {{ -GtkTreeView-vertical-separator: 8; }}
.nemo-window .nemo-window-pane treeview.view.cell {{ border-radius: 0; border: none; }}
.nemo-window .nemo-window-pane treeview.view.cell:hover {{ background-color: {c["kartenhauch"]}; }}
.nemo-window .nemo-window-pane treeview.view.cell:selected {{ background-color: {c["wahl"]}; }}
.nemo-window .nemo-window-pane treeview.view header button {{
    background: {c["karte"]}; border: none; border-bottom: 1px solid {c["linie"]}; border-radius: 0; box-shadow: none;
    padding: 7px 10px; color: {c["neben"]}; font-weight: normal; text-shadow: none; }}
.nemo-window .nemo-window-pane treeview.view header button:hover {{ background: {c["kartenhauch"]}; color: {c["text"]}; }}
.nemo-window .nemo-window-pane widget.entry {{
    background-color: {c["feld"]}; color: {c["text"]}; caret-color: {c["text"]}; border: 1px solid {c["akzent"]}; border-radius: {k}px; box-shadow: none; }}
.nemo-window .nemo-window-pane widget.entry:selected {{ background-color: {c["akzent"]}; color: {c["akzenttext"]}; }}
.nemo-window .nemo-inactive-pane .view:not(:selected) {{ background-color: {c["rahmen"]}; }}

/* Hinweise über den Dateien, etwa im Papierkorb */
.nemo-window .nemo-window-pane infobar, .nemo-window .nemo-window-pane infobar > revealer > box {{
    background: {c["wahl"]}; border: none; border-radius: {r}px; box-shadow: none; color: {c["text"]}; }}
.nemo-window .nemo-window-pane infobar {{ margin: 6px; }}
.nemo-window .nemo-window-pane infobar label {{ color: {c["text"]}; }}
.nemo-window .nemo-window-pane infobar button {{
    background: {c["karte"]}; border: 1px solid {c["linie"]}; border-radius: {k}px; box-shadow: none; text-shadow: none; color: {c["text"]}; }}
.nemo-window .nemo-window-pane infobar button:hover {{ background: {c["kartenhauch"]}; }}

/* Reiter */
.nemo-window notebook > header {{ background: none; border: none; box-shadow: none; padding: 0 0 6px 0; }}
.nemo-window notebook > header > tabs > tab {{
    background: none; border: none; box-shadow: none; outline: none; border-radius: {k}px; margin: 0 2px; padding: 5px 12px; color: {c["neben"]}; }}
.nemo-window notebook > header > tabs > tab:hover {{ background: {c["hauch"]}; }}
.nemo-window notebook > header > tabs > tab:checked {{ background: {c["wahl"]}; color: {c["text"]}; }}
.nemo-window notebook > header > tabs > tab:checked label {{ color: {c["text"]}; }}

/* Laufleisten und Fußzeile */
.nemo-window scrollbar, .nemo-window scrollbar trough {{ background: none; border: none; box-shadow: none; }}
.nemo-window scrollbar slider {{ background: alpha({c["text"]}, .28); border-radius: 8px; border: 3px solid transparent; min-width: 6px; min-height: 6px; }}
.nemo-window scrollbar slider:hover {{ background: alpha({c["text"]}, .5); background-clip: padding-box; }}
.nemo-window statusbar, .nemo-window .nemo-statusbar, .nemo-window box > .toolbar {{ background: none; border: none; box-shadow: none; color: {c["neben"]}; }}
.nemo-window .toolbar:not(.primary-toolbar) button {{
    background: none; border: none; box-shadow: none; border-radius: {k}px; color: {c["neben"]}; min-width: 28px; min-height: 26px; }}
.nemo-window .toolbar:not(.primary-toolbar) button:hover {{ background: {c["hauch"]}; }}
.nemo-window .toolbar:not(.primary-toolbar) button:checked {{ background: {c["wahl"]}; color: {c["text"]}; }}
.nemo-window scale trough {{ background: {c["druck"]}; border: none; min-height: 4px; border-radius: 2px; }}
.nemo-window scale highlight {{ background: {c["akzent"]}; border: none; border-radius: 2px; }}
.nemo-window scale slider {{ background: {c["akzent"]}; border: 3px solid {c["karte"]}; border-radius: 50%; box-shadow: 0 1px 3px alpha(black, .35); }}
'''


def kopf_css(s):
    """Die Kopfzeile aller GTK-Programme trägt dieselben Farben wie die Fensterrahmen des Skins."""
    w, f, r = s["fenster"], s["farben"], min(max(s["symbole"]["radius"] - 2, 0), 10)
    an, text, aus, textaus = w["titelAktiv"], w["titelTextAktiv"], w["titel"], w["titelText"]
    ecke = s["fenster"]["radius"]
    return f'''
window.background > headerbar, window.background > .titlebar, window.background headerbar {{
    background: {an}; background-image: none; color: {text}; border-color: {getoent(an, text, .14, text)}; box-shadow: none; text-shadow: none; }}
window.background:backdrop > headerbar, window.background:backdrop > .titlebar, window.background headerbar:backdrop {{ background: {aus}; background-image: none; color: {textaus}; }}
window.background.csd:not(.maximized):not(.tiled):not(.fullscreen):not(.solid-csd) > headerbar.titlebar {{ border-radius: {ecke}px {ecke}px 0 0; }}
window.background headerbar .title, window.background headerbar label {{ color: inherit; text-shadow: none; }}
window.background headerbar .subtitle {{ color: {textaus}; }}
window.background headerbar button:not(.suggested-action):not(.destructive-action) {{
    background: {getoent(an, text, .08, text)}; background-image: none; border: 1px solid transparent; border-radius: {r}px; box-shadow: none; text-shadow: none;
    -gtk-icon-shadow: none; color: {text}; }}
window.background headerbar button:not(.suggested-action):not(.destructive-action):hover {{ background: {getoent(an, text, .16, text)}; }}
window.background headerbar button:not(.suggested-action):not(.destructive-action):active,
window.background headerbar button:not(.suggested-action):not(.destructive-action):checked {{ background: {getoent(an, text, .24, text)}; }}
window.background headerbar:backdrop button:not(.suggested-action):not(.destructive-action) {{ background: transparent; color: {textaus}; }}
window.background headerbar button:not(.suggested-action):not(.destructive-action):disabled {{ background: transparent; color: alpha({text}, .45); }}
window.background headerbar button.suggested-action {{ background: {f["akzent"]}; background-image: none; border-color: transparent; color: {f["akzenttext"]}; box-shadow: none; text-shadow: none; }}
window.background headerbar button.suggested-action label {{ color: {f["akzenttext"]}; }}
window.background headerbar button.titlebutton:not(.suggested-action):not(.destructive-action) {{ background: transparent; min-width: 30px; min-height: 28px; padding: 0 4px; margin: 0; }}
window.background headerbar button.titlebutton:not(.suggested-action):not(.destructive-action):hover {{ background: {getoent(an, text, .16, text)}; }}
window.background headerbar button.titlebutton.close:not(.suggested-action):not(.destructive-action):hover {{ background: #c42b1c; color: #ffffff; }}
''' + (ampel_css(s) if s["werte"]["knopfstil"] == "ampel" else "")


def ampel_css(s):
    """Fensterknöpfe als bunte Punkte, für GTK-Programme mit eigener Kopfzeile. Das Zeichen erscheint unter der Maus."""
    w = s["fenster"]
    k = "window.background headerbar{} button.titlebutton{}:not(.suggested-action):not(.destructive-action)"
    # Kleiner als die Punkte sollen die Knöpfe nicht sein; der Rand rundum gehört nicht zur Farbe.
    aus = f"""{k.format("", "")} {{ min-width: 14px; min-height: 14px; padding: 0; margin: 0 4px; border: none; border-radius: 50%; color: transparent; -gtk-icon-transform: scale(.7); }}
"""
    for name, c in (("close", "#f0594f"), ("minimize", "#f3b02f"), ("maximize", "#3dbb58")):
        aus += f"""{k.format("", "." + name)} {{ background: {c}; }}
{k.format(":backdrop", "." + name)} {{ background: {misch(w["titel"], w["titelText"], .3)}; color: transparent; }}
{k.format("", "." + name)}:hover {{ background: {c}; color: #1c1c1e; }}
"""
    return aus


def menue_css(s):
    """Menüs und kurze Erklärungen zu Knöpfen."""
    c, r = farben(s), ecken(s)
    k = max(r - 4, 3)
    return f'''
menu, .menu, .context-menu {{ background-color: {c["karte"]}; background-image: none; color: {c["text"]};
    border: 1px solid {c["linie"]}; border-radius: 0; padding: 6px; }}
menu menuitem, .menu menuitem, .context-menu menuitem {{ min-height: 20px; padding: 6px 10px; border: none; border-radius: {k}px; color: {c["text"]}; }}
menu menuitem:hover, .menu menuitem:hover, .context-menu menuitem:hover {{ background: {c["wahl"]}; color: {c["text"]}; box-shadow: none; }}
menu menuitem:disabled, .menu menuitem:disabled, .context-menu menuitem:disabled {{ color: alpha({c["neben"]}, .7); }}
menu menuitem accelerator {{ color: {c["neben"]}; }}
tooltip, tooltip.background {{ background-color: {c["karte"]}; background-image: none; color: {c["text"]}; border: 1px solid {c["linie"]}; border-radius: 0; }}
tooltip * {{ background: none; color: {c["text"]}; }}
menu separator, .menu separator, .context-menu separator {{ background: {c["linie"]}; min-height: 1px; margin: 5px 8px; }}
'''


def quelle(basis, name):
    """Woher die Regeln des vorhandenen Designs kommen: aus seinem Ordner oder aus GTK selbst."""
    for datei in (basis / name, basis / "gtk.css") if basis else ():
        # Für Designs, die in GTK eingebaut sind, liegt dort nur ein leerer Platzhalter.
        if datei.is_file() and re.search(r"[{]|@import", datei.read_text("utf-8", "replace")):
            return datei.resolve().as_uri()
    return None


def schreibe_design(themen, s, gtk, orte, eigenes=""):
    """Legt das Design an und gibt seinen Namen zurück. Der Name wechselt mit dem Inhalt, damit offene Fenster neu malen."""
    grund = next((Path(o) / gtk for o in orte if (Path(o) / gtk / "gtk-3.0/gtk.css").is_file()), None)
    basis = grund / "gtk-3.0" if grund else None
    dateien = {}
    for name, dunkel in (("gtk.css", s["dunkel"]), ("gtk-dark.css", True)):
        von = quelle(basis, name) or f"resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained{'-dark' if dunkel else ''}.css"
        dateien[name] = f'@import url("{von}");\n{kopf_css(s)}{nemo_css(s)}\n{eigenes}'
    dateien[MENUES] = menue_css(s)
    kennung = "Rastona-" + hashlib.sha256("".join(dateien.values()).encode()).hexdigest()[:10]
    ziel = themen / kennung
    if not (ziel / "index.theme").is_file():
        (ziel / "gtk-3.0").mkdir(parents=True, exist_ok=True)
        for name, text in dateien.items():
            (ziel / "gtk-3.0" / name).write_text(text, "utf-8")
        # Manche Designs liefern ihre Bilder in einer gebündelten Datei; ältere Programme lesen den Teil für GTK 2.
        for von, nach in ((basis / "gtk.gresource" if basis else None, ziel / "gtk-3.0/gtk.gresource"),
                          (grund / "gtk-2.0" if grund else None, ziel / "gtk-2.0")):
            if von and von.exists() and not nach.is_symlink():
                nach.symlink_to(von)
        (ziel / "index.theme").write_text(f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={kennung}\n", "utf-8")
    for alt in [*themen.glob("Rastona-*"), *themen.glob("Kniff-*")]:
        if alt != ziel:
            shutil.rmtree(alt, ignore_errors=True)
    return kennung


# ---------------------------------------------------------------- Ordnerfarbe
# Mint liefert seine Symbole in mehreren Farben; zum Skin passt die, die seinem Akzent am nächsten kommt.
ORDNERFARBEN = {"Mint-Y": "#35a854", "Mint-Y-Aqua": "#1f9ede", "Mint-Y-Blue": "#0c75de", "Mint-Y-Orange": "#ff7139", "Mint-Y-Pink": "#e54980",
                "Mint-Y-Purple": "#8c5dd9", "Mint-Y-Red": "#e82127", "Mint-Y-Sand": "#c5a07c", "Mint-Y-Teal": "#199ca8"}


def ordnerfarbe(akzent, gibt_es):
    import colorsys

    def ton(c):
        return colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    h, _l, s = ton(misch(akzent, akzent, 0))
    if s < .15:
        return "Mint-Y"

    def abstand(name):
        d = abs(ton(ORDNERFARBEN[name])[0] - h)
        return min(d, 1 - d) + abs(ton(ORDNERFARBEN[name])[2] - s) * .05
    return min((n for n in ORDNERFARBEN if n == "Mint-Y" or gibt_es(n)), key=abstand)
