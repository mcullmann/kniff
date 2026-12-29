"""Platz und Form der Leisten: rechnet aus Bildschirmen und Skin aus, wo welche Leiste steht.

Hier wird nur gerechnet; Fenster stellt shell.py, das Bild malt bilder.py. Alle Maße sind Bildpunkte der
Oberfläche. Nur strut() rechnet in echte Bildpunkte um, weil der Fensterverwalter sie so verlangt.
"""
KANTE = {"unten": "u", "oben": "o", "links": "l", "rechts": "r"}
STEHT = ("links", "rechts")
SCHATTEN = 24       # Platz für den Schatten zum Schreibtisch hin
MINDESTENS = 120    # kürzer wird keine Leiste


def auf_schirmen(wahl, anzahl, haupt):
    """Nummern der Bildschirme, die eine Leiste bekommen; der Hauptbildschirm zuerst."""
    andere = [i for i in range(anzahl) if i != haupt]
    if wahl == "neben" and andere:
        return andere
    return [haupt] + (andere if wahl == "alle" else [])


def spanne(w, ganz, inhalt):
    """Anfang und Länge einer Leiste auf ihrer Kante. ganz ist die Länge, die dort frei ist."""
    art = w["leistenlaenge"]
    lang = ganz
    if art == "anteil":
        lang = round(ganz * w["leistenanteil"] / 100)
    elif art == "inhalt":
        lang = inhalt or ganz // 2
    lang = min(ganz, max(lang, MINDESTENS))
    rest = ganz - lang
    a = {"anfang": 0, "mitte": rest // 2, "ende": rest}[w["leistenort"]] + (w["leistenversatz"] if rest else 0)
    return min(max(a, 0), rest), lang


def _leiste(schirm, seite, dick, m, davor, a, lang, tief):
    """Fenster und Kasten einer Leiste. davor: was zwischen ihr und dem Bildschirmrand schon belegt ist."""
    steht = seite in STEHT
    quer, laengs = (schirm["width"], schirm["height"]) if steht else (schirm["height"], schirm["width"])
    stark = m + dick + max(tief, m)         # Dicke des Fensters
    hinten = seite in ("unten", "rechts")
    von = quer - davor - stark if hinten else davor
    k = stark - m - dick if hinten else m
    if steht:
        fenster = (schirm["x"] + von, schirm["y"], stark, laengs)
        kasten = (k, a, dick, lang)
    else:
        fenster = (schirm["x"], schirm["y"] + von, laengs, stark)
        kasten = (a, k, lang, dick)
    # Anfang und Ende gelten als anliegend, wenn dort höchstens der Spalt der schwebenden Leiste bleibt.
    vorn, ende = a <= m, a + lang >= laengs - m
    rand = KANTE[seite] + (("o" if steht else "l") if vorn else "") + (("u" if steht else "r") if ende else "")
    # Der Spalt zwischen Leiste und Bildschirmrand gehört zur Leiste, auch in der Ecke; alles andere den Fenstern dahinter.
    v, b = (0 if vorn else a), (laengs if ende else a + lang)
    if hinten:
        q0, q1 = k, stark
    else:
        q0, q1 = 0, k + dick
    klick = (q0, v, q1 - q0, b - v) if steht else (v, q0, b - v, q1 - q0)
    return {"fenster": rechteck(fenster), "kasten": rechteck(kasten), "klick": rechteck(klick), "seite": seite, "rand": rand,
            "spalt": {"links": kasten[0] if "l" in rand else 0, "rechts": fenster[2] - kasten[0] - kasten[2] if "r" in rand else 0,
                      "oben": kasten[1] if "o" in rand else 0, "unten": fenster[3] - kasten[1] - kasten[3] if "u" in rand else 0}}


def rechteck(r):
    return dict(zip(("x", "y", "width", "height"), r))


def plane(schirme, haupt, leiste, w, laengen=None, tief=0):
    """Alle Leisten und je Bildschirm die Fläche, die sie frei lassen.

    schirme: Rechtecke der Bildschirme; leiste, w: Teile des angepassten Skins; laengen: Leistennummer -> Länge ihres Inhalts;
    tief: Bildpunkte, die das Fenster der Leiste über sie hinausragt (Schatten).
    """
    laengen = laengen or {}
    leisten, frei = [], [dict(s) for s in schirme]
    m = w["leistenabstand"] if leiste["schwebend"] else 0
    dick, seite, zweit = leiste["hoehe"], leiste["seite"], w["zweitleiste"]
    for i in auf_schirmen(w["leistenschirme"], len(schirme), haupt):
        s = schirme[i]
        belegt = dict.fromkeys("lrou", 0)
        zdick = w["zweithoehe"] if zweit != "aus" else 0
        # Die zweite Leiste geht immer über die ganze Kante; eine Leiste quer dazu fängt erst neben ihr an.
        steht = seite in STEHT
        neben = zdick and (zweit in STEHT) != steht
        ganz = (s["height"] if steht else s["width"]) - 2 * m - (zdick if neben else 0)
        nr = len(leisten)
        a, lang = spanne(w, ganz, laengen.get(nr))
        vor = m + (zdick if neben and zweit in ("oben", "links") else 0)
        l = _leiste(s, seite, dick, m, 0, a + vor, lang, tief)
        if neben and KANTE[zweit] not in l["rand"] and (a == 0 if zweit in ("oben", "links") else a + lang == ganz):
            l["rand"] += KANTE[zweit]       # sie stößt an die zweite Leiste statt an den Bildschirmrand
        belegt[KANTE[seite]] = dick + 2 * m
        leisten.append({**l, "teil": "haupt", "nr": nr, "schirm": s, "schirmnr": i, "dicke": dick + 2 * m, "schwebend": leiste["schwebend"],
                        "teilweise": len(l["rand"]) < 3})
        if zdick:
            davor = belegt[KANTE[zweit]]
            z = _leiste(s, zweit, zdick, 0, davor, 0, s["height"] if zweit in STEHT else s["width"], tief)
            belegt[KANTE[zweit]] += zdick
            leisten.append({**z, "teil": "zweit", "nr": nr + 1, "schirm": s, "schirmnr": i, "dicke": belegt[KANTE[zweit]], "schwebend": False,
                            "teilweise": False})
        frei[i] = {"x": s["x"] + belegt["l"], "y": s["y"] + belegt["o"], "width": s["width"] - belegt["l"] - belegt["r"],
                   "height": s["height"] - belegt["o"] - belegt["u"]}
    for l in leisten:
        l["frei"] = frei[l["schirmnr"]]
    return leisten, frei


def strut(l, faktor, wurzel):
    """Der Rand, den Fenster frei lassen sollen, nach _NET_WM_STRUT_PARTIAL: gemessen vom Rand aller Bildschirme zusammen.

    wurzel: Breite und Höhe der ganzen Fläche in echten Bildpunkten. Die Ecke eines Bildschirms steht schon in echten da.
    """
    s, aus = l["schirm"], [0] * 12
    x, y, b, h = s["x"], s["y"], s["width"] * faktor, s["height"] * faktor
    i = ("links", "rechts", "oben", "unten").index(l["seite"])
    aus[i] = l["dicke"] * faktor + (x, wurzel[0] - x - b, y, wurzel[1] - y - h)[i]
    anfang, laenge = (y, h) if i < 2 else (x, b)
    aus[4 + 2 * i], aus[5 + 2 * i] = anfang, anfang + laenge - 1
    return aus


def ragt_hinein(rand, faktor, schirm, schirme):
    """Schneidet der Rand einer Leiste in einen anderen Bildschirm?

    Er zählt vom Rand der ganzen Fläche. Liegt dort noch ein Bildschirm, hielte Openbox dessen ganze Fläche für belegt.
    """
    x, y, b, h = schirm["x"], schirm["y"], schirm["width"] * faktor, schirm["height"] * faktor
    i = next((i for i in range(4) if rand[i]), None)
    for s in schirme:
        sx, sy, sb, sh = s["x"], s["y"], s["width"] * faktor, s["height"] * faktor
        davor = (sx + sb <= x, sx >= x + b, sy + sh <= y, sy >= y + h)
        neben = sy < y + h and sy + sh > y if i in (0, 1) else sx < x + b and sx + sb > x
        if i is not None and davor[i] and neben:
            return True
    return False


def hinein(fenster, alt, neu):
    """Wohin ein frei liegendes Fenster rückt, wenn eine Leiste ihm Platz nimmt: (x, y, Breite, Höhe).

    alt und neu sind die freie Fläche vorher und nachher. Verschoben wird nur, was die Leiste neu verdeckt, und nur so weit wie nötig.
    Was schon vorher über den Rand ragte, bleibt dort. Ist das Fenster größer als die Fläche, hat die Titelleiste Vorrang.
    """
    def eine(ort, lang, a, a_ende, n, n_ende):
        mindestens = n if ort >= a else ort
        if n_ende < ort + lang <= a_ende:
            ort = n_ende - lang
        elif n_ende < a_ende and ort < a_ende:      # ragt schon hinaus: Ein Stück zum Anfassen bleibt sichtbar
            ort = min(ort, n_ende - 40)
        return max(ort, mindestens)
    x, y, b, h = fenster
    (ax, ay, ab, ah), (nx, ny, nb, nh) = alt, neu
    return eine(x, b, ax, ax + ab, nx, nx + nb), eine(y, h, ay, ay + ah, ny, ny + nh), b, h


def ablegen(schirm, x, y):
    """Wohin eine Leiste gehört, die jemand mit der Maus nach (x, y) zieht: (seite, ort)."""
    u, v = (x - schirm["x"]) / schirm["width"], (y - schirm["y"]) / schirm["height"]
    seite = min((("links", u), ("rechts", 1 - u), ("oben", v), ("unten", 1 - v)), key=lambda p: p[1])[0]
    t = v if seite in STEHT else u
    return seite, "anfang" if t < 1 / 3 else "ende" if t > 2 / 3 else "mitte"
