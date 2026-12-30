"""Startet ein Modul von Rastona:  python3 -I -B …/rastona/start.py MODUL ANGABEN …

„python3 -m rastona“ sucht zuerst im aktuellen Ordner, noch vor PYTHONPATH. Liegt dort eine Datei gi.py oder ein Ordner rastona,
etwa in den Downloads, liefe deren Inhalt mit den Rechten des Aufrufenden, bei sudo also als root. „-P“ und PYTHONSAFEPATH
verhindern das erst ab Python 3.11. „-I“ mit fester Datei gibt es überall: Der aktuelle Ordner und PYTHON…-Variablen zählen dann nicht.
"""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)
