"""QR-Codes nach ISO/IEC 18004: Byte-Modus, Fehlerkorrektur M, Fassungen 1 bis 20 (bis 666 Bytes). Größere liest eine Handykamera nur noch schlecht."""

# je Fassung: Prüfzeichen je Block, Zahl der Blöcke (Stufe M)
PRUEF = (10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26)
BLOECKE = (1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16)
MASKEN = (lambda x, y: (x + y) % 2, lambda x, y: y % 2, lambda x, y: x % 3, lambda x, y: (x + y) % 3, lambda x, y: (x // 3 + y // 2) % 2,
          lambda x, y: x * y % 2 + x * y % 3, lambda x, y: (x * y % 2 + x * y % 3) % 2, lambda x, y: ((x + y) % 2 + x * y % 3) % 2)


def mal(a, b):
    """Multiplikation im Körper GF(2^8) mit dem Polynom 0x11D"""
    z = 0
    for i in range(7, -1, -1):
        z = z << 1 ^ (z >> 7) * 0x11D
        z ^= (b >> i & 1) * a
    return z


def pruefzeichen(daten, n):
    teiler, w = [0] * (n - 1) + [1], 1
    for _ in range(n):
        for j in range(n):
            teiler[j] = mal(teiler[j], w) ^ (teiler[j + 1] if j + 1 < n else 0)
        w = mal(w, 2)
    rest = [0] * n
    for b in daten:
        f = b ^ rest.pop(0)
        rest.append(0)
        rest = [r ^ mal(t, f) for r, t in zip(rest, teiler)]
    return rest


def zeichenzahl(f):
    """Wie viele Bytes (Daten und Prüfzeichen) passen in Fassung f?"""
    punkte = (16 * f + 128) * f + 64
    if f >= 2:
        n = f // 7 + 2
        punkte -= (25 * n - 10) * n - 55
        if f >= 7:
            punkte -= 36
    return punkte // 8


def ausrichtung(f):
    """Mitten der kleinen Quadrate, an denen sich die Kamera ausrichtet"""
    if f == 1:
        return []
    n = f // 7 + 2
    schritt = (f * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    return [6] + [f * 4 + 10 - i * schritt for i in range(n - 1)][::-1]


def code(text):
    """Text -> Liste von Zeilen mit True für dunkle Felder, ohne den hellen Rand"""
    roh = text.encode()
    vorn = "" if text.isascii() else "0111" + f"{26:08b}"       # sagt der Kamera, dass Umlaute in UTF-8 folgen
    for f in range(1, len(PRUEF) + 1):
        platz = zeichenzahl(f) - PRUEF[f - 1] * BLOECKE[f - 1]
        laenge = 8 if f < 10 else 16
        if len(vorn) + 4 + laenge + 8 * len(roh) <= platz * 8:
            break
    else:
        raise ValueError("Text zu lang für diesen QR-Code")
    bits = vorn + "0100" + f"{len(roh):0{laenge}b}" + "".join(f"{b:08b}" for b in roh)
    bits += "0" * min(4, platz * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    daten = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    daten += [(0xEC, 0x11)[i % 2] for i in range(platz - len(daten))]

    n, kurz = BLOECKE[f - 1], platz // BLOECKE[f - 1]
    bloecke, ab = [], 0
    for i in range(n):
        ende = ab + kurz + (i >= n - platz % n)
        bloecke.append(daten[ab:ende])
        ab = ende
    pruef = [pruefzeichen(b, PRUEF[f - 1]) for b in bloecke]
    folge = [b[i] for i in range(kurz + 1) for b in bloecke if i < len(b)] + [p[i] for i in range(PRUEF[f - 1]) for p in pruef]

    g = 17 + 4 * f
    feld, fest = [[False] * g for _ in range(g)], [[False] * g for _ in range(g)]

    def setze(x, y, an):
        feld[y][x], fest[y][x] = bool(an), True

    for i in range(g):
        setze(6, i, i % 2 == 0)
        setze(i, 6, i % 2 == 0)
    for mx, my in ((3, 3), (g - 4, 3), (3, g - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= mx + dx < g and 0 <= my + dy < g:
                    setze(mx + dx, my + dy, max(abs(dx), abs(dy)) not in (2, 4))
    a = ausrichtung(f)
    for i, mx in enumerate(a):
        for j, my in enumerate(a):
            if (i, j) not in ((0, 0), (0, len(a) - 1), (len(a) - 1, 0)):
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setze(mx + dx, my + dy, max(abs(dx), abs(dy)) != 1)
    if f >= 7:
        rest = f
        for _ in range(12):
            rest = rest << 1 ^ (rest >> 11) * 0x1F25
        for i in range(18):
            an = (f << 12 | rest) >> i & 1
            setze(g - 11 + i % 3, i // 3, an)
            setze(i // 3, g - 11 + i % 3, an)

    def art(maske):
        """Angaben zu Fehlerkorrektur und Maske, zweimal neben den Ecken"""
        rest = maske        # Stufe M hat die Kennung 0
        for _ in range(10):
            rest = rest << 1 ^ (rest >> 9) * 0x537
        b = (maske << 10 | rest) ^ 0x5412
        for i in range(15):
            an = b >> i & 1
            setze(8, i if i < 6 else i + 1 if i < 8 else g - 15 + i, an)
            setze(g - 1 - i if i < 8 else 15 - i if i < 9 else 14 - i, 8, an)
        setze(8, g - 8, True)

    art(0)
    i, rechts = 0, g - 1
    while rechts >= 1:
        if rechts == 6:
            rechts = 5
        for v in range(g):
            for x in (rechts, rechts - 1):
                y = g - 1 - v if (rechts + 1) & 2 == 0 else v
                if not fest[y][x] and i < len(folge) * 8:
                    feld[y][x] = bool(folge[i >> 3] >> (7 - (i & 7)) & 1)
                    i += 1
        rechts -= 2

    bestes = None
    for m, maske in enumerate(MASKEN):
        art(m)
        neu = [[feld[y][x] ^ (not fest[y][x] and maske(x, y) == 0) for x in range(g)] for y in range(g)]
        s = strafe(neu)
        if bestes is None or s < bestes[0]:
            bestes = (s, neu)
    return bestes[1]


def strafe(feld):
    """Je kleiner, desto leichter liest die Kamera das Muster."""
    g, s = len(feld), 0
    for reihen in (feld, list(zip(*feld))):
        for r in reihen:
            z = "".join("1" if p else "0" for p in r)
            lauf = 1
            for i in range(1, g + 1):
                if i < g and z[i] == z[i - 1]:
                    lauf += 1
                else:
                    s += lauf - 2 if lauf >= 5 else 0
                    lauf = 1
            s += 40 * sum(z.startswith(m, i) for i in range(g - 10) for m in ("10111010000", "00001011101"))
    s += 3 * sum(feld[y][x] == feld[y][x + 1] == feld[y + 1][x] == feld[y + 1][x + 1] for y in range(g - 1) for x in range(g - 1))
    dunkel = sum(map(sum, feld))
    return s + 10 * (abs(dunkel * 20 - g * g * 10) // (g * g))
