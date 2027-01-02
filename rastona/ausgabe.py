"""Findet die Ausgabe des letzten Befehls in einem Terminal.

Die Shell muss dafür nichts tun, deshalb geht es auch auf fremden Rechnern (ssh), in Python oder in einer Datenbank: Das Terminal merkt
sich bei jeder Eingabetaste die Zeile. Die Ausgabe steht dann zwischen dieser Zeile und der nächsten Eingabezeile.
Läuft in der eigenen Shell ein Programm, verrät der Vorgang, was ein Befehl war und was nur eine Antwort („j“, ein Passwort).
Auf anderen Rechnern entscheidet das Zeichen am Ende der Eingabezeile.
"""
import re
from collections import deque
from dataclasses import dataclass

ZEICHEN = "$#%>❯➜λ»"           # damit endet eine Eingabezeile
VORHER = 20                     # so viele Bildschirmzeilen darf ein umbrochener Befehl lang sein


@dataclass
class Marke:
    reihe: int              # Bildschirmzeile, in der die Eingabetaste gedrückt wurde
    stueck: str             # was dort stand; nach einer neuen Fensterbreite liegt es woanders
    zeile: str              # die ganze Zeile, auch wenn sie umbrochen ist
    shell: bool             # die eigene Shell hat zugehört, kein Programm darin


def ist_eingabe(zeile):
    return zeile.rstrip()[-1:] in tuple(ZEICHEN)


def hinter(marke, schluss):
    """Stand das Getippte hinter demselben Zeichen, mit dem auch die jetzige Eingabezeile endet?"""
    zeichen = schluss.rstrip()[-1] if ist_eingabe(schluss) else ZEICHEN
    return bool(re.search(rf"[{re.escape(zeichen)}]( |$)", marke.zeile))


def befehl_in(zeile):
    """„name@rechner:~$ ls -l“ ergibt „ls -l“."""
    m = re.match(rf".*?[{ZEICHEN}] +(.*)", zeile)
    return m[1].strip() if m else ""


def ohne_rand(zeilen):
    """Ohne leere Zeilen am Ende."""
    n = len(zeilen)
    while n and not zeilen[n - 1].strip():
        n -= 1
    return zeilen[:n]


def trenne(befehl, zeilen, wartet, frage=""):
    """(Befehlszeile, Ausgabe) aus allem, was nach der Befehlszeile kam. Die letzte Zeile ist die, in der die Schreibmarke steht.
    wartet: Sie ist eine Eingabezeile und gehört nicht dazu. frage: wie eine leere Eingabezeile aussieht, falls bekannt."""
    if not wartet or not zeilen:
        return befehl, ohne_rand(zeilen)
    *aus, schluss = zeilen
    schluss = schluss.rstrip()
    # Endet die Ausgabe ohne Zeilenwechsel (curl, printf), klebt die Eingabezeile dahinter.
    for i in range(1, len(schluss) - 1):
        if befehl.startswith(schluss[i:]):
            if not befehl.startswith(schluss):
                aus.append(schluss[:i])
                schluss = schluss[i:]
            break
    # Zweizeilige Eingabezeilen: Die obere Hälfte ist keine Ausgabe.
    zweizeilig = bool(re.match(r"\s*([└╰]|[❯λ»]( |$)|➜$)", schluss))

    def rand(z):
        z = ohne_rand(z)
        return ohne_rand(z[:-1]) if zweizeilig and z else z
    aus = rand(aus)
    frage = (frage or schluss).rstrip()
    if len(frage) > 1 and ist_eingabe(frage):       # Vorausgetipptes: Dazwischen steht noch ein Befehl, den niemand gemerkt hat.
        ende = len(aus)
        for i in range(len(aus) - 1, -1, -1):
            if aus[i].startswith(frage):
                if teil := rand(aus[i + 1:ende]) if ende < len(aus) else aus[i + 1:ende]:
                    return aus[i], teil
                ende = i
        aus = aus[:ende] if ende == len(aus) else rand(aus[:ende])
    return befehl, aus


class Merker:
    """Merkt sich die Befehle eines Terminals. text(von, bis) liefert dessen Bildschirmzeilen, umbrochene wieder in einem Stück."""

    def __init__(self, text, stand):
        self.text, self.stand = text, stand         # stand(): (erste Zeile, Zeile der Schreibmarke)
        self.marken = deque(maxlen=60)

    def zeilen(self, von, bis):
        t = self.text(max(von, self.stand()[0]), bis)
        return (t[:-1] if t.endswith("\n") else t).split("\n")

    def eingabe(self, shell):
        r = self.stand()[1]
        m = Marke(r, self.zeilen(r, r)[0].rstrip(), self.zeilen(r - VORHER, r)[-1].rstrip(), shell)
        self.marken.append(m)
        return m

    def nachtrag(self, m):
        """Ein ferner Rechner zeigt das Getippte erst etwas später."""
        jetzt = self.zeilen(m.reihe, m.reihe)[0].rstrip()
        if jetzt.startswith(m.stueck):
            m.stueck, m.zeile = jetzt, self.zeilen(m.reihe - VORHER, m.reihe)[-1].rstrip()

    def nach(self, m, bis):
        """(Befehlszeile, alles danach, vollständig?)"""
        if m.reihe <= bis and self.stand()[0] <= m.reihe and self.zeilen(m.reihe, m.reihe)[0].startswith(m.stueck):
            vor = len(self.zeilen(m.reihe - VORHER, m.reihe)) - 1
            alle = self.zeilen(m.reihe - VORHER, bis)
            return alle[vor].rstrip(), alle[vor + 1:], True
        alle = self.zeilen(self.stand()[0], self.stand()[1])        # Das Fenster wurde breiter oder schmaler: nach dem Wortlaut suchen
        for i in range(len(alle) - 2, -1, -1):
            if m.zeile and alle[i].startswith(m.zeile):
                return alle[i].rstrip(), alle[i + 1:], True
        return m.zeile, alle, False

    def letzte(self, server, arbeitet):
        """(Befehlszeile, Ausgabe als Zeilen, vollständig?, läuft noch?)"""
        befehl, aus, ganz, laeuft = self.suche(server, arbeitet)
        while aus and not aus[0].strip():       # nach „clear“ beginnt der Bildschirm mit lauter leeren Zeilen
            aus = aus[1:]
        return befehl, aus, ganz, laeuft

    def suche(self, server, arbeitet):
        hier = self.stand()[1]
        schluss = self.zeilen(hier - VORHER, hier)[-1]
        alle = list(self.marken)[::-1]
        if not server and not arbeitet:
            wartet, innen = True, [m for m in alle if m.shell]
            # „read“ gehört zur Shell selbst, die Antwort darauf sieht für uns aus wie ein Befehl. „> “ setzt einen Befehl fort.
            wahl = [m for m in innen if m.zeile.startswith("> ") or hinter(m, schluss)] or innen
        else:
            wartet = ist_eingabe(schluss)
            innen = alle[:next((i for i, m in enumerate(alle) if m.shell), len(alle))]
            # Antworten auf Fragen und Passwörter stehen nicht hinter dem Zeichen einer Eingabezeile.
            wahl = [m for m in innen if hinter(m, schluss)]
            if not wahl:
                wartet = wartet and server
                wahl = [m for m in alle if m.shell][:1] or innen[:1]
        frage = schluss if wartet and ist_eingabe(schluss) else ""
        bis, notfalls = hier, None
        for m in wahl:
            befehl, rest, ganz = self.nach(m, bis)
            befehl, aus = trenne(befehl, rest, wartet or bis != hier, frage)
            if not ganz:        # gelöscht, zu weit weg oder aus einem Programm mit eigenem Bildschirm (tmux, less): Ein früherer Befehl kann noch dastehen.
                notfalls = notfalls or bis == hier and ("", aus, False, not wartet)
                continue
            if aus:
                return befehl, aus, True, not wartet
            bis = m.reihe
        if notfalls:
            return notfalls
        if not wahl:        # Noch nichts eingegeben, aber vielleicht begrüßt der Server oder ein Arbeitsplatz hat etwas gestartet.
            _, aus = trenne("", self.zeilen(self.stand()[0], hier), wartet, frage)
            return "", aus, True, not wartet
        return "", [], True, False
