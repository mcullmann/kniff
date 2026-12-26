"""Alles, was sich Kniff merkt: eine JSON-Datei unter ~/.config/kniff."""
import json
import os
import sys
import tempfile
from pathlib import Path

VORGABEN = {
    "skin": "lichtkante",
    "anpassungen": {},      # Skin -> {Option: Wert}
    "eigenesBild": "",      # Hintergrundbild, wenn "Mein eigenes Bild behalten" gewählt ist
    "erweitert": False,     # nur noch für alte Dateien; heute system["kniff.erweitert"]
    "tippsAn": True,
    "gelernt": [],
    "leiste": None,         # angeheftete Programme (Kennungen der .desktop-Dateien); None: noch nie festgelegt
    "kacheln": None,
    "schublade": "",        # Programm, das Win+^ öffnet
    "willkommen": False,
    "dateien": False,       # „Dateien“ ist einmal als Programm für Ordner eingetragen worden
    "tasten": {},           # eigene Belegung, soweit sie von tasten.VORGABE abweicht
    "regeln": [],           # Fensterregeln (regeln.py)
    "automatik": [],        # Wenn etwas passiert, tut Kniff etwas (regeln.py)
    "system": {},           # Systemeinstellungen, soweit sie von der Vorgabe abweichen (daten/system.json)
    "bildschirme": {},      # lagen: Anordnung je Zusammenstellung, dazu farben, werte, eigene
}


def ordner():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kniff"


def sichere(datei, daten):
    """Schreibt erst daneben und tauscht dann aus, damit nie eine halbe Datei liegen bleibt. Nur der Mensch selbst darf sie lesen."""
    datei.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=datei.parent, delete=False) as t:
        json.dump(daten, t, ensure_ascii=False, indent=1)
    os.replace(t.name, datei)


class Einstellungen(dict):
    def __init__(self, datei=None):
        super().__init__(json.loads(json.dumps(VORGABEN)))
        self.datei = Path(datei) if datei else ordner() / "einstellungen.json"
        try:
            gelesen = json.loads(self.datei.read_text("utf-8"))
            # Falsche Typen (von Hand verändert) dürfen den Start nicht verhindern.
            for k, v in gelesen.items():
                if k in VORGABEN and (VORGABEN[k] is None or isinstance(v, type(VORGABEN[k]))):
                    self[k] = v
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            print(f"kniff: {self.datei} ist nicht lesbar, es gelten die Vorgaben: {e}", file=sys.stderr)
            try:
                self.datei.replace(self.datei.with_suffix(".defekt"))
            except OSError:
                pass

    def speichern(self):
        sichere(self.datei, self)

    def lade_sicherung(self, datei):
        """Übernimmt alles aus einer gesicherten Datei. Der bisherige Stand liegt danach daneben."""
        gelesen = json.loads(Path(datei).read_text("utf-8"))
        if not isinstance(gelesen, dict) or not set(gelesen) & {"skin", "system", "anpassungen"}:
            raise ValueError("In dieser Datei stehen keine Einstellungen von Kniff.")
        sichere(self.datei.with_name("einstellungen.vorher.json"), self)
        neu = json.loads(json.dumps(VORGABEN))
        neu |= {k: v for k, v in gelesen.items() if k in VORGABEN and (VORGABEN[k] is None or isinstance(v, type(VORGABEN[k])))}
        self.clear()
        self.update(neu)
        self.speichern()
