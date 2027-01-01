"""Was im vorderen Fenster anklickbar ist: Name, Art und Rechteck. Gelesen über AT-SPI, die Schnittstelle der Vorleseprogramme.

  python3 -I …/rastona/knoepfe.py        gibt die Liste als JSON aus

liste() fragt andere Programme und wartet höchstens GRENZE Sekunden auf sie. Sie gehört deshalb in einen eigenen Vorgang oder Faden, nicht in
die Oberfläche. Programme, die sich nicht beschreiben (etwa viele Spiele), liefern eine leere Liste. Alle Maße sind echte Bildpunkte.
"""
import json
import sys
import time

GRENZE = 1.5            # Sekunden für alles zusammen
HOECHSTENS = 300        # so viele Knöpfe; mehr wählt niemand aus
GESCHWISTER = 250       # so viele Kinder eines Elements; lange Tabellen hielten sonst alles auf
# Rolle bei AT-SPI -> Art
ROLLEN = {"PUSH_BUTTON": "knopf", "TOGGLE_BUTTON": "knopf", "CHECK_BOX": "haken", "RADIO_BUTTON": "haken", "MENU": "menue", "MENU_ITEM": "menue", "CHECK_MENU_ITEM": "menue",
          "RADIO_MENU_ITEM": "menue", "PAGE_TAB": "reiter", "LINK": "link", "ENTRY": "feld", "PASSWORD_TEXT": "feld", "COMBO_BOX": "auswahl", "SPIN_BUTTON": "feld", "SLIDER": "regler",
          "LIST_ITEM": "eintrag", "TREE_ITEM": "eintrag", "ICON": "eintrag", "PUSH_BUTTON_MENU": "knopf", "SWITCH": "haken", "TABLE_CELL": "eintrag"}


def sichte(roh, fenster):
    """Nimmt nur, was im Fenster liegt und groß genug ist, ohne doppelte Flächen, in Leserichtung. roh: [(Name, Art, x, y, b, h)]"""
    fx, fy, fb, fh = fenster
    aus = {}
    for name, art, x, y, b, h in roh:
        l, o, r, u = max(x, fx), max(y, fy), min(x + b, fx + fb), min(y + h, fy + fh)
        if r - l < 6 or u - o < 6 or (r - l) * (u - o) > .6 * fb * fh:      # außerhalb, ein Strich oder fast das ganze Fenster
            continue
        alt = aus.get((l, o, r, u))
        if alt is None or not alt["name"] and name:
            aus[l, o, r, u] = {"name": name, "rolle": art, "x": l, "y": o, "b": r - l, "h": u - o}
    zeilen, liste = [], sorted(aus.values(), key=lambda k: k["y"] + k["h"] / 2)
    for k in liste:         # was ungefähr auf einer Höhe liegt, gehört in eine Zeile
        mitte = k["y"] + k["h"] / 2
        if zeilen and abs(mitte - zeilen[-1][0]) <= 10:
            zeilen[-1][1].append(k)
        else:
            zeilen.append((mitte, [k]))
    return [k for _, z in zeilen for k in sorted(z, key=lambda k: k["x"])][:HOECHSTENS]


def vorn(d, nummer=None):
    """(Nummer, Vorgang, (x, y, Breite, Höhe)) des vorderen Fensters oder None"""
    from Xlib import X, error
    wurzel = d.screen().root
    try:
        if nummer is None:
            p = wurzel.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
            nummer = p.value[0] if p and len(p.value) else 0
        if not nummer:
            return None
        w = d.create_resource_object("window", nummer)
        g, o = w.get_geometry(), wurzel.translate_coords(w, 0, 0)
        p = w.get_full_property(d.intern_atom("_NET_WM_PID"), X.AnyPropertyType)
        return nummer, p.value[0] if p and len(p.value) else 0, (o.x, o.y, g.width, g.height)
    except error.XError:
        return None


def programme(Atspi):
    tisch = Atspi.get_desktop(0)
    for i in range(tisch.get_child_count()):
        try:
            p = tisch.get_child_at_index(i)
            if p:
                yield p
        except Exception:       # noqa: BLE001  das Programm endet gerade
            continue


def sammle(Atspi, oberstes, ort, ende):
    """Alle bedienbaren Elemente unter einem Fenster. ort: wo es auf dem Bildschirm liegt"""
    S, R = Atspi.StateType, Atspi.Role
    arten = {getattr(R, n): a for n, a in ROLLEN.items() if hasattr(R, n)}
    aus, offen = [], [oberstes]
    versatz = None
    while offen and time.monotonic() < ende and len(aus) < 4 * HOECHSTENS:
        e = offen.pop()
        try:
            z = e.get_state_set()
            if e is not oberstes and not (z.contains(S.SHOWING) and z.contains(S.VISIBLE)):
                continue
            art = arten.get(e.get_role())
            if not art and z.contains(S.EDITABLE):
                art = "feld"
            if art and (z.contains(S.SENSITIVE) or z.contains(S.ENABLED)):
                r = e.get_extents(Atspi.CoordType.SCREEN)
                if versatz is None:         # GTK 4 kennt den Ort seiner Fenster nicht und zählt ab der eigenen Ecke
                    f = oberstes.get_extents(Atspi.CoordType.SCREEN)
                    versatz = ort[:2] if (f.x, f.y) == (0, 0) and max(ort[:2]) > 60 else (0, 0)
                aus.append((e.get_name() or "", art, r.x + versatz[0], r.y + versatz[1], r.width, r.height))
            for i in range(min(e.get_child_count(), GESCHWISTER)):
                k = e.get_child_at_index(i)
                if k:
                    offen.append(k)
        except Exception:       # noqa: BLE001  das Element gibt es schon nicht mehr, oder das Programm antwortet nicht
            continue
    return aus


def liste(nummer=None, grenze=GRENZE):
    """Das Anklickbare im vorderen Fenster (oder in dem mit dieser Nummer): [{"name", "rolle", "x", "y", "b", "h"}]"""
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    from Xlib import display
    ende = time.monotonic() + grenze
    d = display.Display()
    try:
        d.set_error_handler(lambda *a: None)
        f = vorn(d, nummer)
    finally:
        d.close()
    if not f:
        return []
    _, vorgang, ort = f
    Atspi.init()
    Atspi.set_timeout(250, 500)
    S = Atspi.StateType
    gleich, aktiv, menues = [], [], []
    klein = {getattr(Atspi.Role, n) for n in ("POPUP_MENU", "MENU", "WINDOW", "LIST", "COMBO_BOX") if hasattr(Atspi.Role, n)}      # ein Hauptfenster heißt FRAME oder DIALOG
    for p in programme(Atspi):
        if time.monotonic() > ende:
            break
        try:
            eigen = vorgang and p.get_process_id() == vorgang
            for i in range(min(p.get_child_count(), 40)):
                w = p.get_child_at_index(i)
                if not w:
                    continue
                if eigen and w.get_role() in klein:
                    z = w.get_state_set()
                    if z.contains(S.SHOWING) and z.contains(S.VISIBLE):
                        menues.append(w)
                elif eigen:
                    gleich.append(w)
                elif w.get_state_set().contains(S.ACTIVE):       # in Flatpak stimmt die Nummer des Vorgangs nicht
                    aktiv.append(w)
        except Exception:       # noqa: BLE001
            continue

    def abstand(w):
        try:
            r = w.get_extents(Atspi.CoordType.SCREEN)
            return abs(r.width - ort[2]) + abs(r.height - ort[3]) + (abs(r.x - ort[0]) + abs(r.y - ort[1])) * (r.x != 0 or r.y != 0)
        except Exception:       # noqa: BLE001
            return 1e9
    for w in menues:            # ein offenes Menü liegt vor dem Fenster und hält Maus und Tastatur fest
        r = w.get_extents(Atspi.CoordType.SCREEN)
        flaeche = r.x, r.y, r.width, r.height
        if min(flaeche[2:]) > 10 and (gefunden := sichte(sammle(Atspi, w, flaeche, ende), (r.x - 1, r.y - 1, r.width + 2, r.height + 2))):
            return gefunden
    wahl = sorted(gleich or aktiv, key=abstand)[:1]
    return sichte(sammle(Atspi, wahl[0], ort, ende), ort) if wahl else []


if __name__ == "__main__":
    try:
        print(json.dumps(liste(), ensure_ascii=False))
    except Exception as f:      # noqa: BLE001  ohne AT-SPI gibt es nichts zu lesen
        print(f, file=sys.stderr)
        print("[]")
