#!/usr/bin/env python3
"""Erzeugt aus den Skin-Beschreibungen (skins/*.json) alle Dateien, die Plasma braucht.

Aufruf: bauen.py ZIELORDNER      (üblich: ~/.local/share)
Braucht nur Python ab 3.9, keine weiteren Pakete.
"""
import json
import re
import shutil
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent
PFLICHT = {"nummer", "id", "name", "beschreibung", "dunkel", "farben", "leiste",
           "symbole", "ablage", "tipp", "fenster", "startknopf"}


def lade_skins(ordner=WURZEL / "skins"):
    skins = [json.loads(p.read_text("utf-8")) for p in sorted(ordner.glob("*.json"))]
    for s in skins:
        fehlt = PFLICHT - s.keys()
        if fehlt:
            raise ValueError(f"Skin {s.get('id', '?')}: es fehlt {', '.join(sorted(fehlt))}")
        if not re.fullmatch(r"[a-z0-9-]+", s["id"]):
            raise ValueError(f"Ungültige Skin-Kennung: {s['id']}")
    return skins


def farbe(wert):
    """'#rrggbb' oder '#aarrggbb' (wie in Qt) -> (rgb, deckkraft)"""
    if not re.fullmatch(r"#([0-9a-fA-F]{2})?[0-9a-fA-F]{6}", wert):
        raise ValueError(f"Keine Farbe: {wert}")
    if len(wert) == 9:
        return "#" + wert[3:], int(wert[1:3], 16) / 255
    return wert, 1.0


def rgb(wert):
    h = farbe(wert)[0]
    return ",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))


def helligkeit(wert):
    """Relative Leuchtdichte nach WCAG 2.2, 0 (schwarz) bis 1 (weiß)."""
    h = farbe(wert)[0]
    k = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in k)
    return .2126 * r + .7152 * g + .0722 * b


def hell(wert):
    return helligkeit(wert) > .18  # ab hier ist dunkle Schrift besser lesbar als weiße


def misch(a, b, t):
    a, b = farbe(a)[0], farbe(b)[0]
    return "#" + "".join(f"{round(int(a[i:i+2], 16) * (1 - t) + int(b[i:i+2], 16) * t):02x}" for i in (1, 3, 5))


def fuell(wert):
    c, o = farbe(wert)
    return f'fill="{c}" fill-opacity="{o:.3f}"'


# ---------------------------------------------------------------- Rahmen
def verlauf(kennung, stufen, y0, y1):
    n = max(len(stufen) - 1, 1)
    st = "".join('<stop offset="{:.3f}" stop-color="{}" stop-opacity="{:.3f}"/>'.format(i / n, *farbe(c))
                 for i, c in enumerate(stufen if len(stufen) > 1 else stufen * 2))
    return (f'<linearGradient id="{kennung}" gradientUnits="userSpaceOnUse" x1="0" y1="{y0}" x2="0" y2="{y1}">'
            f'{st}</linearGradient>')


def schattenstufen(deck, ab=0.0):
    werte = [(0, 1), (.25, .55), (.5, .25), (.75, .08), (1, 0)]
    return "".join(f'<stop offset="{ab + (1 - ab) * p:.3f}" stop-color="#000" stop-opacity="{deck * o * .55:.3f}"/>'
                   for p, o in werte)


class Rahmen:
    """Neunteiliger Rahmen für Plasma (FrameSvg) und Fensterrahmen (Aurorae).

    s = Breite des Schattens, r = Eckenradius, k = Kantenlänge der oberen Eckstücke,
    getrennt = Schatten als eigene Elemente (Plasma) oder eingebacken (Aurorae).
    """

    M = 32

    def __init__(self, praefix, stufen, r=0, rand=None, licht=None, schatten=0.0, s=0,
                 oben=None, unten_rund=True, getrennt=True, versatz=0, nur_oben=None):
        self.p, self.s, self.getrennt = praefix, s, getrennt
        self.r, self.rand, self.licht, self.schatten = r, rand, licht, schatten
        self.e = max(r, 4)
        self.o = max(oben or 0, self.e)
        self.unten_rund, self.dx = unten_rund, versatz
        self.stufen, self.inhalt = stufen, nur_oben

    def _teil(self, name, inhalt, praefix=None):
        return f'<g id="{self.p if praefix is None else praefix}{name}">{inhalt}</g>'

    def svg(self):
        s, e, o, M, r = self.s, self.e, self.o, self.M, self.r
        x = [self.dx + v for v in (0, s, s + e, s + e + M, s + 2 * e + M, 2 * s + 2 * e + M)]
        y = [0, s, s + o, s + o + M, s + o + M + e, 2 * s + o + M + e]
        g = f"{self.p}f"
        defs = [verlauf(g, self.stufen, y[1], y[4])]
        f = f'fill="url(#{g})"'
        teile = {}

        def rect(x0, y0, x1, y1, art=f):
            return f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" {art}/>'

        def ecke(links, ob):
            rund = r if (ob or self.unten_rund) else 0
            xa, xi = (x[1], x[2]) if links else (x[4], x[3])
            ya, yi = (y[1], y[2]) if ob else (y[4], y[3])
            vx, vy = (1 if links else -1), (1 if ob else -1)
            sw = 1 if links == ob else 0
            form = f'M{xi} {yi}H{xa}V{ya + vy * rund}'
            form += f'A{rund} {rund} 0 0 {sw} {xa + vx * rund} {ya}' if rund else ""
            form += f'H{xi}z'
            t = f'<path d="{form}" {f}/>'
            linie = self.licht if (ob and self.licht) else self.rand
            if linie:
                # Als Fläche statt als Strich, sonst wächst das Element über seine Kante hinaus.
                q = max(rund - 1, 0)
                d = f'M{xa} {yi}V{ya + vy * rund}'
                d += f'A{rund} {rund} 0 0 {sw} {xa + vx * rund} {ya}' if rund else ""
                d += f'H{xi}V{ya + vy}H{xa + vx * (1 + q)}'
                d += f'A{q} {q} 0 0 {1 - sw} {xa + vx} {ya + vy * (1 + q)}' if q else ""
                d += f'V{yi}z'
                t += f'<path d="{d}" {fuell(linie)}/>'
            return t

        teile["center"] = rect(x[2], y[2], x[3], y[3])
        teile["top"] = rect(x[2], y[1], x[3], y[2])
        teile["bottom"] = rect(x[2], y[3], x[3], y[4])
        teile["left"] = rect(x[1], y[2], x[2], y[3])
        teile["right"] = rect(x[3], y[2], x[4], y[3])
        oben = self.licht or self.rand
        if oben:
            teile["top"] += rect(x[2], y[1], x[3], y[1] + 1, fuell(oben))
        if self.rand:
            teile["bottom"] += rect(x[2], y[4] - 1, x[3], y[4], fuell(self.rand))
            teile["left"] += rect(x[1], y[2], x[1] + 1, y[3], fuell(self.rand))
            teile["right"] += rect(x[4] - 1, y[2], x[4], y[3], fuell(self.rand))
        teile["topleft"], teile["topright"] = ecke(True, True), ecke(False, True)
        teile["bottomleft"], teile["bottomright"] = ecke(True, False), ecke(False, False)

        sch = {}
        if s:
            deck = self.schatten
            ab = e / (s + e)
            for n, (x1, y1, x2, y2) in dict(top=(0, y[1], 0, y[0]), bottom=(0, y[4], 0, y[5]),
                                            left=(x[1], 0, x[0], 0), right=(x[4], 0, x[5], 0)).items():
                defs.append(f'<linearGradient id="{g}{n}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" '
                            f'x2="{x2}" y2="{y2}">{schattenstufen(deck)}</linearGradient>')
            for n, cx, cy in (("topleft", x[2], y[1] + e), ("topright", x[3], y[1] + e),
                              ("bottomleft", x[2], y[3]), ("bottomright", x[3], y[3])):
                defs.append(f'<radialGradient id="{g}{n}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" '
                            f'r="{s + e}">{schattenstufen(deck, ab)}</radialGradient>')

            def u(n):
                return f'fill="url(#{g}{n})"'
            sch = {
                "top": rect(x[2], y[0], x[3], y[1], u("top")),
                "bottom": rect(x[2], y[4], x[3], y[5], u("bottom")),
                "left": rect(x[0], y[2], x[1], y[3], u("left")),
                "right": rect(x[4], y[2], x[5], y[3], u("right")),
                "topleft": rect(x[0], y[0], x[2], y[1] + e, u("topleft")),
                "topright": rect(x[3], y[0], x[5], y[1] + e, u("topright")),
                "bottomleft": rect(x[0], y[3], x[2], y[5], u("bottomleft")),
                "bottomright": rect(x[3], y[3], x[5], y[5], u("bottomright")),
            }
            if o > e:
                sch["topleft"] += rect(x[0], y[1] + e, x[1], y[2], u("left"))
                sch["topright"] += rect(x[4], y[1] + e, x[5], y[2], u("right"))
        aus = []
        for n, t in teile.items():
            if s and not self.getrennt:
                t = sch.get(n, "") + t
            aus.append(self._teil(n, t))
        if s and self.getrennt:
            for n, t in sch.items():
                aus.append(self._teil("shadow-" + n, t))
            for n in ("top", "bottom", "left", "right"):
                q = (0, 0, M, s) if n in ("top", "bottom") else (0, 0, s, M)
                aus.append(self._teil(f"shadow-hint-{n}-margin", rect(*q, 'fill="#808" fill-opacity="0"')))
        self.breite, self.hoehe = x[5] + 8, y[5]
        return f'<defs>{"".join(defs)}</defs>' + "".join(aus)


def svgdatei(inhalt, b, h):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{b}" height="{h}" viewBox="0 0 {b} {h}">{inhalt}</svg>\n'


def plasma_rahmen(stufen, r, rand, licht, schatten, innen):
    ra = Rahmen("", stufen, r, rand, licht, schatten, 24 if schatten else 0)
    t = ra.svg()
    for n in ("top", "bottom", "left", "right"):
        q = f'width="8" height="{innen}"' if n in ("top", "bottom") else f'width="{innen}" height="8"'
        t += f'<rect id="hint-{n}-margin" x="0" y="0" {q} fill="#808" fill-opacity="0"/>'
    return svgdatei(t, ra.breite, ra.hoehe)


# ---------------------------------------------------------------- Farbschema
def farbschema(s, leiste=False):
    f, w, l = s["farben"], s["fenster"], s["leiste"]

    def satz(name, bg, alt, text, neben, akz):
        return (f"[Colors:{name}]\nBackgroundNormal={rgb(bg)}\nBackgroundAlternate={rgb(alt)}\n"
                f"DecorationFocus={rgb(akz)}\nDecorationHover={rgb(akz)}\nForegroundNormal={rgb(text)}\n"
                f"ForegroundInactive={rgb(neben)}\nForegroundActive={rgb(akz)}\nForegroundLink={rgb(akz)}\n"
                f"ForegroundVisited={rgb(misch(akz, text, .35))}\nForegroundNegative={rgb('#b3261e' if hell(bg) else '#ff7a7a')}\n"
                f"ForegroundNeutral={rgb('#8a5200' if hell(bg) else '#ffc166')}\n"
                f"ForegroundPositive={rgb('#1b6e3a' if hell(bg) else '#7ddc9a')}\n\n")
    if leiste:
        # Startmenü, Suche und Hinweise liegen auf der Leistenfläche: Alles darin richtet sich nach ihr.
        grund, lt = misch(l["fuellung"][-1], l["fuellung"][0], .3), l["text"]
        neben = misch(lt, grund, .3)
        f = {**f, "flaeche": grund, "fenster": misch(grund, lt, .05), "text": lt, "nebentext": neben,
             "akzent": l["akzent"], "auswahl": misch(grund, l["akzent"], .3),
             "akzenttext": "#101418" if hell(l["akzent"]) else "#ffffff"}
        w = {**w, "titelAktiv": grund, "titel": grund, "titelTextAktiv": lt, "titelText": neben}
    fenster = satz("Window", f["flaeche"], misch(f["flaeche"], f["text"], .05), f["text"], f["nebentext"], f["akzent"])
    knopf = misch(f["fenster"], f["text"], .06 if s["dunkel"] else .02)
    return (
        "[ColorEffects:Disabled]\nColor=56,56,56\nColorAmount=0\nColorEffect=0\nContrastAmount=0.65\nContrastEffect=1\n"
        "IntensityAmount=0.1\nIntensityEffect=0\n\n[ColorEffects:Inactive]\nEnable=false\n\n"
        + fenster
        + satz("View", f["fenster"], misch(f["fenster"], f["text"], .03), f["text"], f["nebentext"], f["akzent"])
        + satz("Button", knopf, f["auswahl"], f["text"], f["nebentext"], f["akzent"])
        + satz("Selection", f["akzent"], f["akzent"], f["akzenttext"], f["akzenttext"], f["akzenttext"])
        + satz("Tooltip", f["fenster"], f["flaeche"], f["text"], f["nebentext"], f["akzent"])
        + satz("Complementary", f["flaeche"], f["fenster"], f["text"], f["nebentext"], f["akzent"])
        + satz("Header", w["titelAktiv"], w["titel"], w["titelTextAktiv"], misch(w["titelTextAktiv"], w["titelAktiv"], .3), f["akzent"])
        + satz("Header][Inactive", w["titel"], w["titelAktiv"], w["titelText"], w["titelText"], f["akzent"])
        + f"[General]\nColorScheme=kniff-{s['id']}\nName=Skin {s['nummer']} {s['name']}\n\n[KDE]\ncontrast=4\n\n"
        + f"[WM]\nactiveBackground={rgb(w['titelAktiv'])}\nactiveForeground={rgb(w['titelTextAktiv'])}\n"
        + f"inactiveBackground={rgb(w['titel'])}\ninactiveForeground={rgb(w['titelText'])}\n"
    )


# ---------------------------------------------------------------- Fensterrahmen
TITEL, KNOPF_B, SCHATTEN = 34, 42, 30
ZEICHEN = {
    "close": "M-4.500 -4.500L4.500 4.500M4.500 -4.500L-4.500 4.500",
    "minimize": "M-5 .5H5",
    "maximize": "M-4.500 -4.500H4.500V4.500H-4.500z",
    "restore": "M-4.500 -2.500H2.500V4.500H-4.500zM-2.500 -2.500V-4.500H4.500V2.500H2.500",
}


def knopf_svg(art, w):
    x, t = 0, ""
    for zustand, hg, vg in (("active", None, w["titelTextAktiv"]), ("inactive", None, w["titelText"]),
                            ("hover", "w", None), ("hover-inactive", "w", None),
                            ("pressed", "s", None), ("pressed-inactive", "s", None)):
        flaeche = 'fill="#000" fill-opacity="0"'
        grund = w["titel"] if "inactive" in zustand else w["titelAktiv"]
        vg = vg or (w["titelText"] if "inactive" in zustand else w["titelTextAktiv"])
        if hg:
            if art == "close":
                flaeche, vg = fuell("#c42b1c" if hg == "w" else "#9c2015"), "#ffffff"
            else:
                flaeche = fuell(misch(grund, vg, .14 if hg == "w" else .24))
        t += (f'<g id="{zustand}-center"><rect x="{x}" y="0" width="{KNOPF_B}" height="{TITEL}" {flaeche}/>'
              f'<path transform="translate({x + KNOPF_B / 2} {TITEL / 2})" d="{ZEICHEN[art]}" fill="none" '
              f'stroke="{farbe(vg)[0]}" stroke-width="1.200"/></g>')
        x += KNOPF_B + 4
    return svgdatei(t, x, TITEL)


def fensterrahmen(ordner, s):
    w = s["fenster"]
    ordner.mkdir(parents=True)
    dicke = 1
    p = SCHATTEN if w["schatten"] else 0
    t, x, h = "", 0, 0
    for praefix, titel in (("decoration-", w["titelAktiv"]), ("decoration-inactive-", w["titel"])):
        r = Rahmen(praefix, [titel], w["radius"], w["rand"], w.get("lichtkante"),
                   w["schatten"] * (1 if "in" not in praefix[11:] else .6), p,
                   oben=TITEL, unten_rund=False, getrennt=False, versatz=x)
        t += r.svg()
        x, h = r.breite + 8, r.hoehe
    for praefix, titel in (("decoration-maximized-", w["titelAktiv"]), ("decoration-maximized-inactive-", w["titel"])):
        t += f'<rect id="{praefix}center" x="{x}" y="0" width="32" height="32" {fuell(titel)}/>'
        x += 40
    (ordner / "decoration.svg").write_text(svgdatei(t, x, h), "utf-8")
    for art in ZEICHEN:
        (ordner / f"{art}.svg").write_text(knopf_svg(art, w), "utf-8")
    name = f"kniff-{s['id']}"
    (ordner / f"{name}rc").write_text(
        f"[General]\nActiveTextColor={rgb(w['titelTextAktiv'])},255\nInactiveTextColor={rgb(w['titelText'])},255\n"
        "TitleAlignment=Left\nTitleVerticalAlignment=Center\nAnimation=120\nUseTextShadow=false\nShadow=true\n\n"
        f"[Layout]\nBorderLeft={dicke}\nBorderRight={dicke}\nBorderBottom={dicke}\nTitleEdgeTop=0\nTitleEdgeBottom=0\n"
        "TitleEdgeLeft=10\nTitleEdgeRight=0\nTitleEdgeTopMaximized=0\nTitleEdgeBottomMaximized=0\n"
        "TitleEdgeLeftMaximized=10\nTitleEdgeRightMaximized=0\nTitleBorderLeft=8\nTitleBorderRight=8\n"
        f"TitleHeight={TITEL}\nButtonWidth={KNOPF_B}\nButtonWidthMenu=20\nButtonHeight={TITEL}\nButtonSpacing=0\nButtonMarginTop=0\n"
        f"ExplicitButtonSpacer=8\nPaddingTop={p}\nPaddingBottom={p}\nPaddingLeft={p}\nPaddingRight={p}\n", "utf-8")
    (ordner / "metadata.desktop").write_text(
        f"[Desktop Entry]\nName=Skin {s['nummer']} {s['name']}\nX-KDE-PluginInfo-Name={name}\n"
        "X-KDE-PluginInfo-License=GPL-3.0-or-later\n", "utf-8")


# ---------------------------------------------------------------- Plasma-Stil
def plasmastil(ordner, s):
    l, f, w = s["leiste"], s["farben"], s["fenster"]
    ordner.mkdir(parents=True)
    (ordner / "metadata.json").write_text(json.dumps({
        "KPlugin": {"Id": f"kniff-{s['id']}", "Name": f"Skin {s['nummer']} {s['name']}",
                    "Description": s["beschreibung"], "License": "GPL-3.0-or-later", "Version": "0.1"},
        "X-Plasma-API": "5.0"}, ensure_ascii=False, indent=2), "utf-8")
    (ordner / "colors").write_text(farbschema(s, leiste=True), "utf-8")
    durch = l.get("unschaerfe", any(farbe(c)[1] < 1 for c in l["fuellung"]))
    (ordner / "plasmarc").write_text(
        f"[ContrastEffect]\nenabled=false\n\n[BlurBehindEffect]\nenabled={'true' if durch else 'false'}\n\n"
        f"[AdaptiveTransparency]\nenabled=false\n", "utf-8")
    leiste = plasma_rahmen(l["fuellung"], l["radius"], l["rand"], l["lichtkante"], l["schatten"], 2)
    # Aufklappfenster tragen die Farbe der Leiste, damit ihre Schrift lesbar bleibt.
    grund = misch(l["fuellung"][-1], l["fuellung"][0], .3)
    dialog = plasma_rahmen([grund], min(w["radius"], 14), l["rand"] or w["rand"], l["lichtkante"],
                           l["schatten"], 8)
    for unter in ("", "solid/", "opaque/", "translucent/"):
        for name, inhalt in (("widgets/panel-background", leiste), ("dialogs/background", dialog),
                             ("widgets/tooltip", dialog)):
            ziel = ordner / f"{unter}{name}.svg"
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text(inhalt, "utf-8")


def startzeichen(s):
    a, b = (farbe(c)[0] for c in s["startknopf"])
    # Der Rand ringsum hält das Zeichen in hohen Leisten auf Symbolgröße.
    return svgdatei(f'<g transform="translate(8 8)"><rect x="2" y="2" width="9" height="20" rx="2" fill="{a}"/>'
                    f'<rect x="13" y="2" width="9" height="7" rx="2" fill="{b}"/>'
                    f'<rect x="13" y="11" width="9" height="11" rx="2" fill="{a}"/></g>', 40, 40)


# Jeder Teil hängt nur von diesen Angaben ab; anpassen erkennt daran, was neu gebaut werden muss.
TEILE = {
    "farben": (("dunkel", "farben", "fenster", "leiste"), "color-schemes/{}.colors"),
    "stil": (("dunkel", "farben", "fenster", "leiste"), "plasma/desktoptheme/{}"),
    "rahmen": (("fenster",), "aurorae/themes/{}"),
    "start": (("startknopf",), "kniff/start/{}.svg"),
}


def baue_teil(ziel, teil, s, kennung):
    """Baut einen Teil eines Skins unter dem Namen kniff-KENNUNG (Startzeichen: KENNUNG)."""
    n = kennung if teil == "start" else f"kniff-{kennung}"
    pfad = Path(ziel) / TEILE[teil][1].format(n)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if pfad.is_dir():
        shutil.rmtree(pfad)
    s = {**s, "id": kennung}
    if teil == "farben":
        pfad.write_text(farbschema(s), "utf-8")
    elif teil == "stil":
        plasmastil(pfad, s)
    elif teil == "rahmen":
        fensterrahmen(pfad, s)
    else:
        pfad.write_text(startzeichen(s), "utf-8")
    return n


def bauen(ziel):
    from anpassen import standard
    ziel = Path(ziel)
    eigen = ziel / "kniff"
    skins = lade_skins()
    for s in skins:
        for teil in TEILE:
            baue_teil(ziel, teil, s, s["id"])
        s["standard"] = standard(s)
    (eigen / "hintergrund").mkdir(parents=True, exist_ok=True)
    for s in skins:
        shutil.copyfile(WURZEL / f"skins/hintergrund/{s['id']}.svg", eigen / f"hintergrund/{s['id']}.svg")
    (eigen / "skins.json").write_text(json.dumps(skins, ensure_ascii=False), "utf-8")
    return skins


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"{len(bauen(sys.argv[1]))} Skins gebaut.")
