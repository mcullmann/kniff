"""Teilt eine Fläche lückenlos unter Fenstern auf: ein Baum, dessen Blätter Fensternummern sind. Ohne Qt und Bildschirm.

Drei Arten: "teilen" halbiert den Platz des Fensters, bei dem das neue aufgeht; "haupt" gibt dem ersten Fenster den großen Teil
und reiht die übrigen daneben auf; "spalten" stellt alle gleich breit nebeneinander.
"""
import copy

KLEINSTES = (300, 180)      # schmaler oder flacher wird ein neuer Platz nicht
GRENZE = (150, 90)          # darunter schrumpft kein Fenster, auch wenn es selbst keine kleinste Größe nennt


class Teil:
    """Zwei Hälften: nebeneinander (quer) oder übereinander. anteil gehört der ersten."""

    def __init__(self, quer, anteil, a, b):
        self.quer, self.anteil, self.a, self.b = quer, anteil, a, b


def blaetter(k):
    return [] if k is None else blaetter(k.a) + blaetter(k.b) if isinstance(k, Teil) else [k]


def ohne(k, n):
    """Der Baum ohne ein Fenster; dessen Nachbar bekommt den Platz."""
    if not isinstance(k, Teil):
        return None if k == n else k
    k.a, k.b = ohne(k.a, n), ohne(k.b, n)
    return k.b if k.a is None else k.a if k.b is None else k


def nur(k, sichtbar):
    """Derselbe Baum, soweit er zu sehen ist. Die Teile bleiben dieselben, damit sich ihr Anteil ändern lässt."""
    if not isinstance(k, Teil):
        return k if k in sichtbar else None
    a, b = nur(k.a, sichtbar), nur(k.b, sichtbar)
    return b if a is None else a if b is None else (k, a, b)


def gereiht(liste, quer):
    if len(liste) == 1:
        return liste[0]
    return Teil(quer, 1 / len(liste), liste[0], gereiht(liste[1:], quer))


class Anordnung:
    def __init__(self, art="teilen", haupt=60):
        self.art, self.haupt = art, haupt / 100
        self.quer = True
        self.wurzel = None
        self.grenze = GRENZE

    def __contains__(self, n):
        return n in blaetter(self.wurzel)

    def fenster(self):
        return blaetter(self.wurzel)

    # ------------------------------------------------------------ Ändern
    def baue(self, reihe):
        """Bei "haupt" und "spalten" ergibt sich der Baum ganz aus der Reihenfolge."""
        if len(reihe) < 2:
            self.wurzel = reihe[0] if reihe else None
        elif self.art == "haupt":
            self.wurzel = Teil(self.quer, self.haupt, reihe[0], gereiht(reihe[1:], not self.quer))
        else:
            self.wurzel = gereiht(reihe, self.quer)

    def stelle_um(self, art, haupt):
        if (art, haupt / 100) != (self.art, self.haupt):
            reihe = self.fenster()
            self.art, self.haupt = art, haupt / 100
            if art == "teilen":
                return      # was da ist, bleibt; erst neue Fenster teilen anders
            self.baue(reihe)

    def dazu(self, n, bei, flaeche, sichtbar=None, mindest=None, luecke=0, kleinstes=KLEINSTES):
        """Nimmt ein Fenster auf, am liebsten beim Fenster "bei". Gibt False zurück, wenn kein Platz mehr groß genug ist."""
        mindest = mindest or {}
        lagen = self.lagen(flaeche, 0, sichtbar, mindest)
        if not lagen:
            self.wurzel = n if self.wurzel is None else Teil(True, .5, self.wurzel, n)
            if self.art != "teilen":
                self.baue(self.fenster())
            return True
        wahl = sorted(lagen, key=lambda f: (f != bei, -lagen[f][2] * lagen[f][3]))
        vorher = self.wurzel
        for f in wahl if self.art == "teilen" else wahl[:1]:
            self.wurzel = copy.deepcopy(vorher)
            if self.art == "teilen":
                self.wurzel = ersetzt(self.wurzel, f, Teil(lagen[f][2] >= lagen[f][3], .5, f, n))
            else:
                reihe = self.fenster()
                reihe.insert(reihe.index(f) + 1, n)
                self.baue(reihe)
            sicht = {*lagen, n}
            neu = self.lagen(flaeche, luecke, sicht, mindest)
            if self.passt(flaeche, luecke, sicht, mindest) and all(neu[i][2] >= kleinstes[0] and neu[i][3] >= kleinstes[1] for i in (f, n)):
                return True
        self.wurzel = vorher
        return False

    def weg(self, n):
        self.wurzel = ohne(self.wurzel, n)
        if self.art != "teilen":
            self.baue(self.fenster())

    def ersetze(self, n, neu):
        self.wurzel = ersetzt(self.wurzel, n, neu)

    def tausche(self, a, b):
        self.wurzel = ersetzt(ersetzt(ersetzt(self.wurzel, a, None), b, a), None, b)

    def an_kante(self, n, links):
        """Stellt ein Fenster über die ganze Höhe an die linke oder rechte Kante."""
        self.wurzel = ohne(self.wurzel, n)
        self.wurzel = Teil(True, .5, n, self.wurzel) if links else Teil(True, .5, self.wurzel, n)

    def drehe(self, n):
        """Aus nebeneinander wird übereinander und umgekehrt."""
        if self.art != "teilen":
            self.quer = not self.quer
            self.baue(self.fenster())
            return
        t = next((t for t, _ in reversed(self.weg_zu(n))), None)
        if t:
            t.quer = not t.quer

    def weg_zu(self, n, k=None):
        """Alle Teile von der Wurzel bis zum Fenster: [(Teil, liegt in der ersten Hälfte)]"""
        k = self.wurzel if k is None else k
        if not isinstance(k, Teil):
            return []
        erste = n in blaetter(k.a)
        return [(k, erste)] + self.weg_zu(n, k.a if erste else k.b)

    def ziehe_kante(self, n, kante, um, flaeche, sichtbar=None, mindest=None):
        """Verschiebt eine Kante eines Fensters um so viele Bildpunkte; der Nachbar gibt nach."""
        quer, hinten = kante in ("links", "rechts"), kante in ("rechts", "unten")
        sicht = set(self.fenster()) if sichtbar is None else sichtbar
        lagen = self.lagen(flaeche, 0, sicht, mindest)
        for t, erste in reversed(self.weg_zu(n)):
            a, b = [f for f in blaetter(t.a) if f in lagen], [f for f in blaetter(t.b) if f in lagen]
            if t.quer == quer and erste == hinten and a and b:
                i = 0 if quer else 1
                von = min(lagen[f][i] for f in a)
                ganz = max(lagen[f][i] + lagen[f][i + 2] for f in b) - von
                mitte = min(lagen[f][i] for f in b) - von
                if ganz < 1:
                    return False
                t.anteil = min(max((mitte + um) / ganz, .08), .92)
                if self.art == "haupt" and t is self.wurzel:
                    self.haupt = t.anteil
                return True
        return False

    # ------------------------------------------------------------ Rechnen
    def passt(self, flaeche, luecke=0, sichtbar=None, mindest=None):
        """Bekommt jedes Fenster wenigstens seine kleinste Größe?"""
        b, h = self.bedarf(nur(self.wurzel, set(self.fenster()) if sichtbar is None else sichtbar), mindest or {}, luecke)
        return b <= flaeche[2] - luecke and h <= flaeche[3] - luecke

    def wenn_es_passt(self, aendere, *platz):
        """Führt eine Änderung aus und nimmt sie zurück, wenn es dadurch zu eng wird. platz: wie bei passt()."""
        vorher, quer, ging = copy.deepcopy(self.wurzel), self.quer, self.passt(*platz)
        aendere()
        if ging and not self.passt(*platz):
            self.wurzel, self.quer = vorher, quer
            return False
        return True

    def bedarf(self, k, mindest, luecke):
        """So groß muss ein Teil des Baums mindestens sein."""
        if k is None:
            return 0, 0
        if not isinstance(k, tuple):
            b, h = mindest.get(k, (0, 0))
            return max(b, self.grenze[0]) + luecke, max(h, self.grenze[1]) + luecke
        t, a, b = k
        (ab, ah), (bb, bh) = self.bedarf(a, mindest, luecke), self.bedarf(b, mindest, luecke)
        return (ab + bb, max(ah, bh)) if t.quer else (max(ab, bb), ah + bh)

    def lagen(self, flaeche, luecke=0, sichtbar=None, mindest=None):
        """{Fenster: (x, y, Breite, Höhe)}; was nicht sichtbar ist, behält seine Stelle im Baum, bekommt aber keinen Platz."""
        aus, mindest = {}, mindest or {}
        x, y, b, h = flaeche
        vorn, hinten = luecke // 2, luecke - luecke // 2        # jedes Fenster hält ringsum die halbe Lücke frei, die Fläche außen die andere

        def teile(k, x0, y0, x1, y1):
            if k is None:
                return
            if not isinstance(k, tuple):
                aus[k] = x0 + vorn, y0 + vorn, x1 - x0 - luecke, y1 - y0 - luecke
                return
            t, a, c = k
            i = 0 if t.quer else 1
            ganz = x1 - x0 if t.quer else y1 - y0
            na, nc = self.bedarf(a, mindest, luecke)[i], self.bedarf(c, mindest, luecke)[i]
            s = round(ganz * t.anteil)
            s = min(max(s, na), ganz - nc) if na + nc <= ganz else round(ganz * na / (na + nc))
            if t.quer:
                teile(a, x0, y0, x0 + s, y1)
                teile(c, x0 + s, y0, x1, y1)
            else:
                teile(a, x0, y0, x1, y0 + s)
                teile(c, x0, y0 + s, x1, y1)
        teile(nur(self.wurzel, set(self.fenster()) if sichtbar is None else sichtbar), x + hinten, y + hinten, x + b - vorn, y + h - vorn)
        return aus


def ersetzt(k, n, neu):
    if isinstance(k, Teil):
        k.a, k.b = ersetzt(k.a, n, neu), ersetzt(k.b, n, neu)
        return k
    return neu if k == n else k
