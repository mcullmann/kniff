"""Schreibt die Dateien, mit denen Openbox, picom und die Programme zum Skin passen.

Alles landet in ~/.cache/rastona und gilt nur in der Rastona-Sitzung.
"""
import functools
import os
import re
import shutil
import subprocess
from xml.etree import ElementTree
from pathlib import Path
from xml.sax.saxutils import escape

from . import dateiverwalter, gleiten, regeln
from .grundlage import lager as ordner
from .skins import farbe, misch


SPERRE = "class_g = 'i3lock'"      # der Sperrbildschirm darf nie durchscheinen
AMPEL = {"close": "#f0594f", "iconify": "#f3b02f", "max": "#3dbb58"}      # die bunten Fensterknöpfe
REGELN = []     # geprüfte Fensterregeln
WAHL = {}       # was unter „Einstellungen“ zu Schrift, Programmen, Fenstern und Mauszeiger gewählt ist


def waehle(system, fensterregeln=None):
    """Übernimmt die gemerkten Systemeinstellungen, soweit sie das Aussehen betreffen."""
    if fensterregeln is not None:
        REGELN[:] = regeln.gueltige(fensterregeln, regeln.regel)
    from .regelung import gueltige
    WAHL.clear()
    WAHL.update(gueltige(system))


def eigenes(name):
    """Eigene Zeilen aus ~/.config/rastona/eigenes, die Rastona an seine Einrichtung anhängt."""
    p = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rastona/eigenes" / name
    try:
        text = p.read_text("utf-8")
        if name.endswith(".xml"):
            ElementTree.fromstring(f"<x>{text}</x>")      # ein Tippfehler darf nicht alle Tasten kosten
        return text
    except FileNotFoundError:
        return ""
    except (OSError, ValueError, ElementTree.ParseError) as f:
        print(f"rastona: {p} wird übergangen: {f}")
        return ""


def schreibe(pfad, text):
    """Schreibt nur bei Änderung und meldet, ob es eine gab."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if pfad.exists() and pfad.read_text("utf-8") == text:
        return False
    pfad.write_text(text, "utf-8")
    return True


# ---------------------------------------------------------------- Fensterrahmen (Openbox)
def xbm(name, bild):
    """Macht aus Zeilen mit '#' ein XBM-Bild, wie Openbox es für seine Knöpfe braucht."""
    b, h = len(bild[0]), len(bild)
    werte = []
    for zeile in bild:
        for i in range(0, b, 8):
            werte.append(f"0x{sum(1 << j for j, z in enumerate(zeile[i:i + 8]) if z == '#'):02x}")
    return (f"#define {name}_width {b}\n#define {name}_height {h}\n"
            f"static unsigned char {name}_bits[] = {{\n{', '.join(werte)} }};\n")    # Xlib überliest Werte in derselben Zeile


def knopfbilder(faktor, punkt=11):
    """Nur das Zeichen, ohne Rand: Was breiter ist als der Knopf, rückt Openbox aus der Mitte.
    punkt: Schriftgröße der Titelleiste; der Knopf ist so hoch wie sie, deshalb darf das Zeichen mitwachsen."""
    n = round(10 * faktor * max(punkt, 11) / 11)
    strich = faktor * 2 if punkt >= 15 else faktor
    versatz = round(n / 5)
    leer = [[" "] * n for _ in range(n)]

    def neu():
        return [z[:] for z in leer]

    def kasten(m, x0, y0, x1, y1):
        for t in range(strich):
            for x in range(x0 + t, x1 - t):
                m[y0 + t][x] = m[y1 - 1 - t][x] = "#"
            for y in range(y0 + t, y1 - t):
                m[y][x0 + t] = m[y][x1 - 1 - t] = "#"
    zu, klein, gross, zurueck = neu(), neu(), neu(), neu()
    for y in range(n):
        for x in range(n):
            if min(abs(x - y), abs(x + y - n + 1)) < strich:
                zu[y][x] = "#"
    for t in range(strich):
        klein[n // 2 + t] = ["#"] * n
    kasten(gross, 0, 0, n, n)
    kasten(zurueck, versatz, 0, n, n - versatz)
    for y in range(versatz, n):
        for x in range(0, n - versatz):
            zurueck[y][x] = " "
    kasten(zurueck, 0, versatz, n - versatz, n)
    return {k: ["".join(z) for z in m]
            for k, m in {"close": zu, "iconify": klein, "max": gross, "max_toggled": zurueck}.items()}


def ampelbilder(faktor):
    """Runde Knöpfe; unter der Maus ist das Zeichen ausgespart."""
    n, r = 14 * faktor, 6.6 * faktor
    m = (n - 1) / 2
    dick = .75 * faktor

    def scheibe(frei):
        return ["".join("#" if (x - m) ** 2 + (y - m) ** 2 <= r * r and not frei((x - m) / faktor, (y - m) / faktor) else " " for x in range(n)) for y in range(n)]
    d = dick / faktor
    formen = {"close": lambda x, y: max(abs(x), abs(y)) <= 3 and abs(abs(x) - abs(y)) < 2 * d - .4,
              "iconify": lambda x, y: abs(x) <= 3.5 and abs(y) < d,
              "max": lambda x, y: abs(x) <= 3.5 and abs(y) < d or abs(y) <= 3.5 and abs(x) < d,
              "max_toggled": lambda x, y: abs(x) <= 3.5 and abs(y) < d}
    voll = scheibe(lambda x, y: False)
    aus = {}
    for k, f in formen.items():
        aus |= {k: voll, f"{k}_hover": scheibe(f), f"{k}_pressed": scheibe(f)}
    return aus


def openbox_design(s, faktor=1):
    w = s["fenster"]
    an, aus = farbe(w["titelAktiv"])[0], farbe(w["titel"])[0]
    text, textaus = farbe(w["titelTextAktiv"])[0], farbe(w["titelText"])[0]
    rand = misch(an, w["rand"], farbe(w["rand"])[1]) if w["rand"] else an
    kante = misch(an, w["lichtkante"], farbe(w["lichtkante"])[1]) if w.get("lichtkante") else rand
    k = s["klappe"]
    # Openbox macht Knöpfe nur so hoch wie die Schrift. Ein Schatten, der nicht zu sehen ist, zählt als Schrift mit: Er vergrößert sie, und die Titelleiste bleibt gleich hoch.
    luft = s["werte"]["titelhoehe"]
    mehr = 0 if s["werte"]["knopfstil"] == "ampel" else min(luft - 1, 4)
    schatten = f"shadow=y:shadowtint=0:shadowoffset={2 * mehr * faktor}" if mehr else "shadow=n"
    zeilen = {
        "window.active.label.text.font": schatten, "window.inactive.label.text.font": schatten,
        "border.width": faktor, "padding.width": 9 * faktor, "padding.height": (luft - mehr) * faktor,
        "window.client.padding.width": 0, "window.client.padding.height": 0, "window.handle.width": 0,
        "window.active.border.color": kante if w.get("lichtkante") else rand,
        "window.inactive.border.color": misch(rand, aus, .5),
        "window.active.title.separator.color": an, "window.inactive.title.separator.color": aus,
        "window.active.label.text.color": text, "window.inactive.label.text.color": textaus,
        "window.label.text.justify": "center" if s["werte"]["titelmitte"] else "left",
        "osd.border.width": faktor, "osd.border.color": misch(k["grund"], k["text"], .25),
        "osd.bg": "Flat Solid", "osd.bg.color": k["grund"], "osd.label.bg": "Parentrelative",
        "osd.label.text.color": k["text"], "osd.hilight.bg": "Flat Solid", "osd.hilight.bg.color": k["akzent"],
        "osd.unhilight.bg": "Flat Solid", "osd.unhilight.bg.color": misch(k["grund"], k["text"], .2),
        "menu.items.bg": "Flat Solid", "menu.items.bg.color": k["grund"], "menu.items.text.color": k["text"],
        "menu.items.active.bg": "Flat Solid", "menu.items.active.bg.color": misch(k["grund"], k["akzent"], .3),
        "menu.items.active.text.color": k["text"], "menu.title.bg": "Flat Solid",
        "menu.title.bg.color": k["grund"], "menu.title.text.color": k["text"], "menu.border.width": faktor,
        "menu.border.color": misch(k["grund"], k["text"], .25), "menu.items.disabled.text.color": k["neben"],
    }
    for zustand, grund, schrift in (("active", an, text), ("inactive", aus, textaus)):
        p = f"window.{zustand}."
        zeilen |= {p + "title.bg": "Flat Solid", p + "title.bg.color": grund, p + "label.bg": "Parentrelative",
                   p + "handle.bg": "Flat Solid", p + "handle.bg.color": grund,
                   p + "grip.bg": "Flat Solid", p + "grip.bg.color": grund,
                   p + "client.color": grund}
        for art, anteil in (("unpressed", 0), ("toggled.unpressed", 0), ("hover", .16), ("toggled.hover", .16),
                            ("pressed", .28), ("toggled.pressed", .28), ("disabled", 0)):
            q = f"{p}button.{art}."
            zeilen[q + "bg"] = "Flat Solid" if anteil else "Parentrelative"
            if anteil:
                zeilen[q + "bg.color"] = misch(grund, schrift, anteil)
            zeilen[q + "image.color"] = schrift if art != "disabled" else misch(schrift, grund, .6)
        if s["werte"]["knopfstil"] == "ampel":
            # Ab Openbox 3.5 hat jeder Knopf eigene Farben. Hinter dem Punkt bleibt die Titelleiste zu sehen.
            for knopf, c in AMPEL.items():
                for art in ("unpressed", "toggled.unpressed", "hover", "toggled.hover", "pressed", "toggled.pressed", "disabled"):
                    q = f"{p}button.{knopf}.{art}."
                    ton = misch(grund, schrift, .22) if art == "disabled" or zustand == "inactive" and "unpressed" in art else misch(c, "#000000", .18) if art.endswith("pressed") and "un" not in art else c
                    zeilen |= {q + "bg": "Parentrelative", q + "image.color": ton}
            continue
        for art, rot in (("hover", "#c42b1c"), ("pressed", "#9c2015")):
            q = f"{p}button.close.{art}."   # Openbox 3.5 und neuer; ältere übergehen die Zeilen
            zeilen |= {q + "bg": "Flat Solid", q + "bg.color": rot, q + "image.color": "#ffffff"}
    return "".join(f"{n}: {v}\n" for n, v in zeilen.items())


def openbox_regeln(schrift, faktor=1, ampel=False):
    """Die Einrichtung von Openbox. Die Win-Tasten verteilt die Oberfläche selbst (tasten.py)."""
    def taste(k, inhalt):
        return f'<keybind key="{k}">{inhalt}</keybind>'

    def tut(name, mehr=""):
        return f'<action name="{name}">{mehr}</action>'

    def w(k, sonst):
        return WAHL.get(k, sonst)

    def ja(b):
        return "yes" if b else "no"

    alttab = (f"<dialog>{ {'liste': 'list', 'symbole': 'icons', 'nichts': 'none'}[w('fenster.alttab', 'liste')]}</dialog>"
              f"<allDesktops>{ja(w('fenster.alttab_alle', False))}</allDesktops>")
    wechsel = alttab + "<finalactions><action name=\"Focus\"/><action name=\"Raise\"/><action name=\"Unshade\"/></finalactions>"

    def maus(wo, *teile):
        return f'<context name="{wo}">' + "".join(
            f'<mousebind button="{b}" action="{a}">{t}</mousebind>' for b, a, t in teile) + "</context>"

    vorn = tut("Focus") + tut("Raise")
    flaechen = w("fenster.flaechen", 4)
    namen = [n.strip() for n in w("flaeche.namen", "").split(",")][:flaechen]
    namen = [n or str(i + 1) for i, n in enumerate(namen + [""] * (flaechen - len(namen)))]
    leiste = {"links": "CIMNL", "rechts": "NLIMC"}[w("fenster.knoepfe", "rechts")]
    leiste = leiste.replace("MN", "M" + w("fenster.mehr", "") + "N") if w("fenster.knoepfe", "rechts") == "links" else leiste.replace("I", w("fenster.mehr", "") + "I")
    if ampel:
        leiste = leiste.replace("N", "")        # ein buntes Symbol neben den Punkten sähe aus wie ein vierter Knopf
    mitte = {"hinten": tut("Lower"), "rollen": tut("ToggleShade"), "zu": tut("Close")}.get(w("fenster.mitte", "nichts"))
    griff = w("fenster.greif", "A")
    wo = w("fenster.wo", "zuletzt")
    doppelt = {"rollen": tut("ToggleShade"), "klein": tut("Iconify"), "nichts": ""}.get(WAHL.get("fenster.doppelklick"), tut("ToggleMaximize"))
    groesser = {"Top": "top", "Bottom": "bottom", "Left": "left", "Right": "right",
                "TLCorner": "topleft", "TRCorner": "topright", "BLCorner": "bottomleft", "BRCorner": "bottomright"}
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
<resistance><strength>{w("fenster.haften", 10)}</strength><screen_edge_strength>0</screen_edge_strength></resistance>
<focus><focusNew>{ja(w("fenster.fokus_neu", True))}</focusNew><followMouse>{ja(w("fenster.maus", False))}</followMouse><focusLast>yes</focusLast><underMouse>no</underMouse>
<focusDelay>{w("fenster.verzug", 0)}</focusDelay><raiseOnFocus>{ja(w("fenster.maus", False) and w("fenster.heben", False))}</raiseOnFocus></focus>
<placement><policy>{"UnderMouse" if wo == "maus" else "Smart"}</policy><center>{ja(wo in ("zuletzt", "mitte"))}</center><monitor>Active</monitor><primaryMonitor>1</primaryMonitor></placement>
<theme><name>Rastona</name><titleLayout>{leiste}</titleLayout><keepBorder>yes</keepBorder><animateIconify>no</animateIconify>
{"".join(f'<font place="{p}"><name>{escape(schrift)}</name><size>{w("schrift.titel", 11) if "Window" in p else 10}</size><weight>{g}</weight><slant>Normal</slant></font>'
         for p, g in (("ActiveWindow", "Normal"), ("InactiveWindow", "Normal"), ("MenuHeader", "Bold"), ("MenuItem", "Normal"),
                      ("ActiveOnScreenDisplay", "Normal"), ("InactiveOnScreenDisplay", "Normal")))}
</theme>
<desktops><number>{flaechen}</number><firstdesk>1</firstdesk><names>{"".join(f"<name>{escape(n)}</name>" for n in namen)}</names>
<popupTime>0</popupTime></desktops>
<resize><drawContents>yes</drawContents><popupShow>Never</popupShow></resize>
<margins><top>0</top><bottom>0</bottom><left>0</left><right>0</right></margins>
<keyboard>
{taste("A-F4", tut("Close"))}
{taste("A-Tab", tut("NextWindow", wechsel))}
{taste("A-S-Tab", tut("PreviousWindow", wechsel))}
{taste("A-space", tut("ShowMenu", "<menu>client-menu</menu>"))}
{eigenes("tasten.xml")}
</keyboard>
<mouse><dragThreshold>{4 * faktor}</dragThreshold><doubleClickTime>{WAHL.get("maus.doppelklick", 350)}</doubleClickTime><screenEdgeWarpTime>0</screenEdgeWarpTime>
{maus("Frame", *[(f"{griff}-{t}", a, b) for t, zieh in (("Left", "Move"), ("Right", "Resize")) for a, b in (("Press", vorn), ("Drag", tut(zieh)))]) if griff else ""}
{maus("Titlebar", ("Left", "Drag", tut("Move")), ("Left", "DoubleClick", doppelt), *([("Middle", "Click", mitte)] if mitte else []),
      *([("Up", "Click", tut("Shade")), ("Down", "Click", tut("Unshade"))] if w("fenster.rad", False) else []))}
{maus("Titlebar Top Right Bottom Left TLCorner TRCorner BRCorner BLCorner", ("Left", "Press", vorn),
      ("Right", "Press", vorn + tut("ShowMenu", "<menu>client-menu</menu>")))}
{"".join(maus(k, ("Left", "Drag", tut("Resize", f"<edge>{v}</edge>"))) for k, v in groesser.items())}
{maus("Client", ("Left", "Press", vorn), ("Middle", "Press", vorn), ("Right", "Press", vorn))}
{maus("Icon", ("Left", "Press", vorn + tut("ShowMenu", "<menu>client-menu</menu>")), ("Left", "DoubleClick", tut("Close")))}
{maus("Iconify", ("Left", "Press", vorn), ("Left", "Click", tut("Iconify")))}
{maus("Maximize", ("Left", "Press", vorn), ("Left", "Click", tut("ToggleMaximize")))}
{maus("Close", ("Left", "Press", vorn), ("Left", "Click", tut("Close")))}
{maus("Shade", ("Left", "Press", vorn), ("Left", "Click", tut("ToggleShade")))}
{maus("AllDesktops", ("Left", "Press", vorn), ("Left", "Click", tut("ToggleOmnipresent")))}
</mouse>
<menu><hideDelay>200</hideDelay><submenuShowDelay>100</submenuShowDelay><applicationIcons>yes</applicationIcons></menu>
<applications>
<application class="rastona"><decor>no</decor><focus>yes</focus><skip_pager>yes</skip_pager><skip_taskbar>yes</skip_taskbar></application>
<application class="rastona-dateien"><decor>no</decor></application>
<application class="rastona-terminal" type="normal"><decor>no</decor></application>
<application class="rastona-server-*"><decor>no</decor></application>
{eigenes("fenster.xml")}
{regeln.openbox(REGELN)}
</applications>
</openbox_config>
'''


# ---------------------------------------------------------------- Schatten und runde Ecken (picom)
@functools.lru_cache(1)
def picom_fassung():
    try:
        aus = subprocess.run(["picom", "--version"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    m = re.search(r"\d+", aus)
    return int(m[0]) if m else 0


# Farbfilter für Farbschwäche: Was jemand nicht unterscheiden kann, wandert in Farben, die er sieht (Verfahren nach Fidaner,
# Farbschwäche nach Machado u. a. 2009, volle Stärke). Reihenfolge der Zahlen: Zeile für Zeile.
FARBSCHWAECHE = {
    "rot": ((.152286, 1.052583, -.204868, .114503, .786281, .099216, -.003882, -.048116, 1.051998), "vec3(0.0, 0.7 * f.r + f.g, 0.7 * f.r + f.b)"),
    "gruen": ((.367322, .860646, -.227968, .280085, .672501, .047413, -.011820, .042940, .968881), "vec3(0.0, 0.7 * f.r + f.g, 0.7 * f.r + f.b)"),
    "blau": ((1.255528, -.076749, -.178779, -.078411, .930809, .147602, .004733, .691367, .303900), "vec3(f.r + 0.7 * f.b, f.g + 0.7 * f.b, 0.0)")}


def farbfilter(art):
    """Programm für die Grafikkarte, mit dem picom jedes Fenster zeichnet; leer, wenn keines nötig ist."""
    if art == "grau":
        rechnung = "vec3 n = vec3(dot(l, vec3(0.2126, 0.7152, 0.0722)));"
    elif art in FARBSCHWAECHE:
        m, zu = FARBSCHWAECHE[art]
        zeile = [f"dot(l, vec3({m[i]:.6f}, {m[i + 1]:.6f}, {m[i + 2]:.6f}))" for i in (0, 3, 6)]
        rechnung = f"vec3 f = l - vec3({', '.join(zeile)});\n    vec3 n = l + {zu};"
    else:
        return ""
    return f'''#version 330
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);
vec4 window_shader() {{
    vec4 c = texelFetch(tex, ivec2(texcoord), 0);
    float a = max(c.a, 0.001);
    vec3 l = pow(clamp(c.rgb / a, 0.0, 1.0), vec3(2.2));
    {rechnung}
    return default_post_processing(vec4(pow(clamp(n, 0.0, 1.0), vec3(1.0 / 2.2)) * a, c.a));
}}
'''


def filterdatei():
    return ordner() / f"farbfilter-{WAHL.get('hilfe.farben')}.glsl"


def picom(s, faktor=1, glx=True, schlicht=False, sofort=False):
    """schlicht und sofort: für den Spielmodus ohne Schatten, Rundungen und Blenden; ohne auf den Bildschirm zu warten.
    glx: über die Grafikkarte. Sonst xrender, das um runde Ecken schwarze Zwickel zeichnet; dort bleiben sie eckig.
    Ab Fassung 12 lässt xrender Flächen schwarz, wenn picom nur geänderte Stellen neu malt (geprüft mit 12.5 und 13)."""
    w, v = s["fenster"], s["werte"]
    st = w["schatten"]
    if schlicht:
        w = {**w, "schatten": 0, "radius": 0}
        v = {**v, "blende": 0, "ruhedeckkraft": 100, "ruhedunkel": 0, "fensterunschaerfe": False}
        st = 0
    if WAHL.get("hilfe.ruhe"):
        v = {**v, "blende": 0}
    schritt = min(6 / max(v["blende"], 1), 1)      # 100 %: in 130 ms, lang genug für einen weichen Übergang, kurz genug, um nicht zu warten
    ohne = ['class_g = "rastona"', "window_type = 'dock'", "window_type = 'desktop'", "_GTK_FRAME_EXTENTS@:c"]
    ecken = ohne + ["window_type = 'popup_menu'", "window_type = 'dropdown_menu'", "window_type = 'tooltip'", "window_type = 'menu'",
                    "_NET_WM_STATE@[*]:a = '_NET_WM_STATE_FULLSCREEN'",
                    "_NET_WM_STATE@[*]:a = '_NET_WM_STATE_MAXIMIZED_VERT'"]

    def liste(x):
        return "[ " + ", ".join('"' + e.replace("\\", "\\\\").replace('"', '\\"') + '"' for e in x) + " ]"
    regel = regeln.picom(REGELN)
    durchsichtig = f"opacity-rule = {liste(['100:' + SPERRE] + regel)};\n" if regel else ""
    filter_ = f'window-shader-fg = "{filterdatei()}";\n' if glx and picom_fassung() >= 10 and farbfilter(WAHL.get("hilfe.farben")) else ""
    return f'''backend = "{'glx' if glx else 'xrender'}";
vsync = {"true" if WAHL.get("bild.takt", True) and not sofort else "false"};
use-damage = {"true" if glx or picom_fassung() < 12 else "false"};
detect-client-opacity = true;
detect-transient = true;
detect-rounded-corners = true;
shadow = {"true" if st > 0 else "false"};
shadow-radius = {round((14 + 16 * st) * faktor)};
shadow-opacity = {min(st * .85, 1):.2f};
shadow-offset-x = {-round((14 + 16 * st) * faktor)};
shadow-offset-y = {-round((9 + 11 * st) * faktor)};
shadow-exclude = {liste(ohne)};
corner-radius = {round(w["radius"] * faktor) if glx else 0};
rounded-corners-exclude = {liste(ecken)};
fading = {"true" if v["blende"] else "false"};
fade-in-step = {schritt:.3f};
fade-out-step = {schritt:.3f};
fade-delta = 8;
fade-exclude = {liste(["class_g = 'rastona'", f"class_g = '{gleiten.KLASSE}'", f"{gleiten.MARKE}:c = 1", SPERRE])};
unredir-if-possible = {"true" if schlicht or WAHL.get("bild.spiele") else "false"};
inactive-opacity = {v["ruhedeckkraft"] / 100:.2f};
inactive-dim = {v["ruhedunkel"] / 100:.2f};
focus-exclude = {liste(['class_g = "rastona"', "window_type = 'dock'", "window_type = 'desktop'", "window_type = 'popup_menu'", "window_type = 'dropdown_menu'", "window_type = 'tooltip'", "window_type = 'menu'", "window_type = 'notification'", SPERRE])};
{durchsichtig}{filter_}
''' + (f'''blur-method = "dual_kawase";
blur-strength = 6;
blur-background-exclude = {liste(ohne)};
''' if glx and v["fensterunschaerfe"] else "") + eigenes("picom.conf")


# ---------------------------------------------------------------- Programme (GTK, Qt)
def vorhanden(art, namen):
    orte = [Path.home() / f".{art}", Path.home() / f".local/share/{art}", Path("/usr/share") / art, Path("/usr/local/share") / art]
    for n in namen:
        for o in orte:
            if (o / n / "index.theme").exists():
                return n
    return None


def themenorte():
    return [Path.home() / ".themes", Path.home() / ".local/share/themes", Path("/usr/share/themes"), Path("/usr/local/share/themes")]


def programmdesign(s):
    """Welches vorhandene Design für Programme und Symbole am besten zum Skin passt."""
    if s["dunkel"]:
        gtk = vorhanden("themes", ["Mint-Y-Dark-Aqua", "Mint-Y-Dark", "Yaru-dark", "Arc-Dark", "Breeze-Dark"]) or "Adwaita-dark"
        bild = vorhanden("icons", ["Papirus-Dark", "Mint-Y", "Yaru", "breeze-dark", "Adwaita"]) or "hicolor"
    else:
        gtk = vorhanden("themes", ["Mint-Y-Aqua", "Mint-Y", "Yaru", "Arc", "Breeze"]) or "Adwaita"
        bild = vorhanden("icons", ["Papirus", "Mint-Y", "Yaru", "breeze", "Adwaita"]) or "hicolor"
    if bild == "Mint-Y":
        bild = dateiverwalter.ordnerfarbe(s["farben"]["akzent"], lambda n: vorhanden("icons", [n]))
    if WAHL.get("hilfe.kontrast"):
        gtk = "HighContrastInverse" if s["dunkel"] else "HighContrast"
    return WAHL.get("design.programme") or gtk, WAHL.get("design.symbole") or bild


def schriftart():
    if WAHL.get("schrift.art"):
        return WAHL["schrift.art"]
    try:
        vorhanden_ = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "Sans"
    for n in ("Ubuntu", "Noto Sans", "Cantarell", "Open Sans", "DejaVu Sans"):
        if any(n == t.strip() for z in vorhanden_.splitlines() for t in z.split(",")):
            return n
    return "Sans"


def qt_masse():
    """Vergrößerung für eigene Programme. Qt liest aus xsettings die Punktdichte, in der die Verdopplung schon steckt;
    zusammen mit QT_SCALE_FACTOR gälte sie zweimal. Deshalb steht die Punktdichte hier ohne sie."""
    faktor = os.environ.get("GDK_SCALE", "1")
    if faktor == "1":
        return {}
    from .einstellungen import Einstellungen
    return {"QT_SCALE_FACTOR": faktor, "QT_FONT_DPI": str(round(.96 * (Einstellungen()["system"].get("schrift.groesse") or 100)))}


def xsettings(s, schrift, faktor=1, gtk=None):
    grund, bild = programmdesign(s)
    gtk = gtk or grund
    dpi = round(96 * 1024 * WAHL.get("schrift.groesse", 100) / 100)
    knoepfe = "close,minimize,maximize:icon" if WAHL.get("fenster.knoepfe") == "links" else "icon:minimize,maximize,close"
    return (f'Net/ThemeName "{gtk}"\nNet/IconThemeName "{bild}"\nGtk/FontName "{schrift} 10"\n'
            f'Gtk/DecorationLayout "{knoepfe}"\nXft/Antialias 1\nXft/Hinting 1\nXft/HintStyle "{WAHL.get("schrift.kanten", "hintslight")}"\n'
            f'Xft/RGBA "{WAHL.get("schrift.reihe", "rgb") if WAHL.get("schrift.farbig", True) else "none"}"\nGdk/WindowScalingFactor {faktor}\nGdk/UnscaledDPI {dpi}\nXft/DPI {dpi * faktor}\n'
            f'Gtk/ButtonImages 0\nGtk/MenuImages 1\nNet/DoubleClickTime {WAHL.get("maus.doppelklick", 400)}\n'
            f'Gtk/CursorThemeSize {WAHL.get("maus.groesse", 24) * faktor}\n' + (f'Gtk/CursorThemeName "{WAHL["maus.bild"]}"\n' if WAHL.get("maus.bild") else ''))


def anwenden(s, faktor, schrift, glx=True, vor_picom=lambda: None, schlicht=False, sofort=False):
    """Schreibt alles und sagt laufenden Programmen Bescheid. Gibt zurück, was sich geändert hat."""
    o = ordner()
    thema = o / "daten/themes/Rastona/openbox-3"
    geaendert = set()
    knoepfe = ampelbilder(faktor) if s["werte"]["knopfstil"] == "ampel" else knopfbilder(faktor, WAHL.get("schrift.titel", 11))
    for p in thema.glob("*.xbm"):
        if p.stem not in knoepfe:
            p.unlink()
    for n, m in knoepfe.items():
        schreibe(thema / f"{n}.xbm", xbm(n, m))
    if schreibe(thema / "themerc", openbox_design(s, faktor)) | schreibe(o / "openbox.xml", openbox_regeln(schrift, faktor, s["werte"]["knopfstil"] == "ampel")):
        geaendert.add("openbox")
    if farbfilter(WAHL.get("hilfe.farben")):
        schreibe(filterdatei(), farbfilter(WAHL["hilfe.farben"]))
    ziel, text = o / "picom.conf", picom(s, faktor, glx, schlicht, sofort)
    if not ziel.exists() or ziel.read_text("utf-8") != text:
        vor_picom()         # picom bemerkt die neue Datei selbst und lädt sofort neu
        schreibe(ziel, text)
        geaendert.add("picom")
    gtk = dateiverwalter.schreibe_design(o / "daten/themes", s, programmdesign(s)[0], themenorte(), eigenes("gtk.css"))
    if WAHL.get("hilfe.kontrast") or WAHL.get("design.programme"):
        gtk = None      # ausdrücklich gewählt: dann ohne die Farben des Skins
    if schreibe(o / "xsettingsd.conf", xsettings(s, schrift, faktor, gtk)):
        geaendert.add("xsettingsd")
    return geaendert


def gsettings(s, schrift):
    """GTK 4 und Flatpak-Programme lesen Hell/Dunkel hier; in der Sitzung zeigt dconf auf eine eigene Datenbank."""
    if "rastona" not in os.environ.get("DCONF_PROFILE", "") or not shutil.which("gsettings"):
        return []
    gtk, bild = programmdesign(s)
    werte = {"color-scheme": "prefer-dark" if s["dunkel"] else "default", "gtk-theme": gtk, "icon-theme": bild, "font-name": f"{schrift} 10",
             "monospace-font-name": f"{WAHL['schrift.fest']} 10" if WAHL.get("schrift.fest") else None,
             "cursor-size": str(WAHL.get("maus.groesse", 24)), "cursor-theme": WAHL.get("maus.bild") or None, "text-scaling-factor": str(WAHL.get("schrift.groesse", 100) / 100)}
    return [["gsettings", "set", "org.gnome.desktop.interface", k, v] for k, v in werte.items() if v is not None] + schreibfarben(s["dunkel"])


def schreibfarben(dunkel):
    """Texteditoren behalten im dunklen Design ihr helles Farbschema; die Zeile, in der man schreibt, wäre dann weiß auf weiß.
    Nur wer nichts anderes gewählt hat, bekommt ein dunkles, und nur in Rastona."""
    from gi.repository import Gio
    aus = []
    for art in ("org.gnome.gedit.preferences.editor", "org.x.editor.preferences.editor"):
        schema = Gio.SettingsSchemaSource.get_default().lookup(art, True)
        if schema and schema.has_key("scheme"):
            jetzt, vorgabe = Gio.Settings.new(art).get_string("scheme"), schema.get_key("scheme").get_default_value().get_string()
            if dunkel and jetzt == vorgabe:
                aus.append(["gsettings", "set", art, "scheme", "oblivion"])
            elif not dunkel and jetzt == "oblivion":
                aus.append(["gsettings", "reset", art, "scheme"])
    return aus
