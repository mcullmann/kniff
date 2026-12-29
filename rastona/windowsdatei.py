"""Liest aus einer .exe oder .msi, was für ein Programm darin steckt. Führt nichts davon aus.

Braucht nur die Standardbibliothek. Die Dateien kommen aus dem Internet: Jede Längenangabe darin kann falsch sein.
"""
import itertools
import re
import struct
from pathlib import Path

GROSS = 8 << 20             # mehr als das liest Rastona insgesamt nicht aus einer Datei
ZUGRIFFE = 8000             # und so oft höchstens: Tabellen können vielfach aufeinander zeigen
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
PROZESSOR = {0x14C: 32, 0x8664: 64, 0xAA64: "arm", 0x1C4: "arm"}
EINRICHTER = re.compile(rb"Nullsoft\.NSIS|JR\.Inno\.Setup|InstallShield|WixBurn|\.wixburn", re.I)
EINRICHTWORT = re.compile(r"set-?up|install|update", re.I)


class Quelle:
    """Zugriff auf die Datei über Adressen, wie sie in ihr stehen."""
    def __init__(self, datei):
        self.d = datei
        self.d.seek(0, 2)
        self.laenge = self.d.tell()
        self.zugriffe, self.rest = ZUGRIFFE, GROSS

    def lies(self, wo, n):
        if wo < 0 or n < 0 or wo + n > self.laenge:
            raise ValueError("Angabe zeigt aus der Datei hinaus")
        self.zugriffe -= 1
        self.rest -= n
        if self.zugriffe < 0 or self.rest < 0:
            raise ValueError("Datei ist zu verschachtelt")
        self.d.seek(wo)
        return self.d.read(n)

    def zahlen(self, muster, wo):
        return struct.unpack(muster, self.lies(wo, struct.calcsize(muster)))


def verzeichnis(q, anfang, wo, hoechstens=512):
    """Einträge einer Ressourcentabelle: [(Kennung, zeigt auf Tabelle?, Stelle)]"""
    namen, nummern = q.zahlen("<12x2H", anfang + wo)
    roh = q.lies(anfang + wo + 16, 8 * min(namen + nummern, hoechstens))
    return [(kennung, bool(ziel >> 31), ziel & 0x7FFFFFFF) for kennung, ziel in struct.iter_unpack("<2I", roh)]


def ressourcen(q, anfang, versatz, art):
    """{Kennung: (Stelle in der Datei, Länge)} einer Art, je Kennung die erste Sprache."""
    aus = {}
    for a, tief, wo in verzeichnis(q, anfang, 0):
        if a != art or not tief:
            continue
        for kennung, tief2, wo2 in verzeichnis(q, anfang, wo):
            blaetter = verzeichnis(q, anfang, wo2, 1) if tief2 else []
            if blaetter and not blaetter[0][1]:
                adresse, laenge = q.zahlen("<2I", anfang + blaetter[0][2])
                aus[kennung] = (adresse - versatz + anfang, laenge)
    return aus


def angaben(roh):
    """Name, Hersteller und Beschreibung aus dem Versionsblock."""
    aus = {}
    for feld, schluessel in (("produkt", "ProductName"), ("text", "FileDescription"), ("hersteller", "CompanyName"), ("fassung", "ProductVersion")):
        w = schluessel.encode("utf-16-le") + b"\0\0"
        i = roh.find(w)
        if i < 6:
            continue
        laenge = struct.unpack_from("<H", roh, i - 4)[0]
        ab = i + len(w)
        ab += -ab % 4
        wert = roh[ab:ab + 2 * laenge].decode("utf-16-le", "replace").split("\0")[0]
        wert = " ".join("".join(c if c.isprintable() else " " for c in wert).split())
        if wert:
            aus[feld] = wert[:80]
    return aus


def symbol(q, anfang, versatz):
    """Das größte Bild des Programms als .ico-Datei oder b""."""
    gruppen, bilder = ressourcen(q, anfang, versatz, 14), ressourcen(q, anfang, versatz, 3)
    if not gruppen:
        return b""
    wo, laenge = next(iter(gruppen.values()))
    roh = q.lies(wo, min(laenge, 4096))
    beste = None
    for i in range(min(struct.unpack_from("<H", roh, 4)[0], (len(roh) - 6) // 14)):
        b, h, _farben, _null, _ebenen, tiefe, _groesse, nr = struct.unpack_from("<4B2HIH", roh, 6 + 14 * i)
        if nr in bilder and bilder[nr][1] < 4 << 20 and (beste is None or ((b or 256), tiefe) > beste[0]):
            beste = ((b or 256), tiefe), b, h, nr
    if beste is None:
        return b""
    (_, tiefe), b, h, nr = beste
    bild = q.lies(*bilder[nr])
    return struct.pack("<3H4B2H2I", 0, 1, 1, b, h, 0, 0, 1, tiefe, len(bild), 22) + bild


def ist_windowsdatei(pfad):
    """Nur ein Blick auf den Dateianfang, schnell genug für den Hauptfaden der Oberfläche."""
    with open(pfad, "rb") as d:
        kopf = d.read(8)
    return kopf[:2] == b"MZ" or kopf == OLE and Path(pfad).suffix.lower() == ".msi"


def lies(pfad):
    """Art: exe, msi, dos (für uralte Systeme), kein (keine Windows-Datei). „bits“ ist 32, 64 oder "arm"."""
    p = Path(pfad)
    aus = {"art": "kein", "bits": 0, "einrichter": False, "netz": False, "treiber": False, "produkt": "", "text": "", "hersteller": "", "fassung": "", "bild": b"", "stamm": p.stem}
    with open(p, "rb") as d:
        q = Quelle(d)
        kopf = d.seek(0) or d.read(8)
        if kopf == OLE:
            if p.suffix.lower() == ".msi":
                aus.update(art="msi", einrichter=True)
            return aus
        if kopf[:2] != b"MZ":
            return aus
        aus["art"] = "dos"
        try:
            pe = q.zahlen("<I", 0x3C)[0]
            if q.lies(pe, 4) != b"PE\0\0":
                return aus
            maschine, abschnitte, optional = q.zahlen("<2H12xH", pe + 4)
            magie = q.zahlen("<H", pe + 24)[0]
            untersystem = q.zahlen("<H", pe + 24 + 68)[0]
        except (ValueError, struct.error):
            return aus
        aus.update(art="exe", bits=PROZESSOR.get(maschine, 0), treiber=untersystem == 1)
        try:
            tabellen = pe + 24 + (112 if magie == 0x20B else 96)
            res_adresse, _ = q.zahlen("<2I", tabellen + 2 * 8)
            aus["netz"] = q.zahlen("<2I", tabellen + 14 * 8)[1] > 0
            for i in range(min(abschnitte, 96)):
                name, gross, adresse, roh, wo = q.zahlen("<8s4I", pe + 24 + optional + 40 * i)
                if name.startswith(b".wixburn"):
                    aus["einrichter"] = True
                if res_adresse and adresse <= res_adresse < adresse + max(gross, roh):
                    anfang = wo + res_adresse - adresse
                    for ort, laenge in itertools.islice(ressourcen(q, anfang, res_adresse, 16).values(), 8):
                        aus.update(angaben(q.lies(ort, min(laenge, 65536))))
                    for ort, laenge in itertools.islice(ressourcen(q, anfang, res_adresse, 24).values(), 8):
                        aus["einrichter"] |= bool(EINRICHTER.search(q.lies(ort, min(laenge, 65536))))
                    aus["bild"] = symbol(q, anfang, res_adresse)
                    res_adresse = 0     # nur der erste passende Abschnitt zählt
        except (ValueError, struct.error):
            pass
        aus["einrichter"] |= bool(EINRICHTWORT.search(f"{p.stem} {aus['text']}"))
    return aus


def name(info):
    """Wie das Programm heißt, ohne Zusätze wie „Setup“."""
    n = info["produkt"] or info["text"] or re.sub(r"[-_ .]*(x64|x86|win(dows)?\d*|amd64|\d+bit)\b", "", info["stamm"], flags=re.I)
    kurz = re.sub(r"[\s._-]*\b(set-?up|installer|installation|install|bootstrapper)\b", "", n, flags=re.I).strip(" -_.")
    return kurz or n or info["stamm"]
