"""Auswahl der Aufteilungen, die beim Ziehen eines Fensters nach oben erscheint: Lage der kleinen Bildschirme und Treffer. Ohne Qt und Bildschirm."""

QUER = (("links", "rechts"), ("zweidrittel-links", "drittel-rechts"), ("drittel-links", "zweidrittel-rechts"),
        ("drittel-links", "drittel-mitte", "drittel-rechts"), ("links", "obenrechts", "untenrechts"), ("obenlinks", "obenrechts", "untenlinks", "untenrechts"))
HOCHKANT = (("oben", "unten"), ("obenlinks", "obenrechts", "untenlinks", "untenrechts"), ("links", "rechts"))
BREITE, HOEHE, ABSTAND, RAND, OBEN, TEXT = 104, 64, 14, 14, 10, 26


def auswahl(frei, plaetze, mass=1):
    """{"lage": Rechteck, "karten": [(Rechteck, [(Platz, Rechteck), …]), …]} in echten Bildpunkten. Was nicht nebeneinander passt, entfällt."""
    x, y, b, h = frei
    karten = QUER if b >= h else HOCHKANT
    kb, kh, a, r = (round(v * mass) for v in (BREITE, HOEHE, ABSTAND, RAND))
    zahl = min(len(karten), max((b - 2 * r + a - round(20 * mass)) // (kb + a), 1))
    ganz = zahl * (kb + a) - a + 2 * r
    lage = x + (b - ganz) // 2, y + round(OBEN * mass), ganz, kh + 2 * r + round(TEXT * mass)
    aus = []
    for i, namen in enumerate(karten[:zahl]):
        kx, ky = lage[0] + r + i * (kb + a), lage[1] + r
        felder = []
        for n in namen:
            px, py, pb, ph = plaetze[n]
            x0, y0, x1, y1 = kx + round(kb * px), ky + round(kh * py), kx + round(kb * (px + pb)), ky + round(kh * (py + ph))
            felder.append((n, (x0, y0, x1 - x0, y1 - y0)))
        aus.append(((kx, ky, kb, kh), felder))
    return {"lage": lage, "karten": aus}


def treffer(wahl, x, y):
    """(Karte, Feld) unter der Maus oder None."""
    for i, (_, felder) in enumerate(wahl["karten"]):
        for j, (_, (fx, fy, fb, fh)) in enumerate(felder):
            if fx <= x < fx + fb and fy <= y < fy + fh:
                return i, j
    return None


def erscheint(y, start, oben, mass=1):
    """Die Maus stößt oben an oder kommt von unten in die Nähe der oberen Kante. Wer nur seitlich zieht, sieht nichts."""
    return y <= oben + 6 * mass or y < oben + 40 * mass and start - y > 30 * mass
