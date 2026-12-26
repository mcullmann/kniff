"""Führt einen Befehl aus, der mit seinem Auftraggeber endet:  python3 mitgehen.py BEFEHL …

Stürzt die Oberfläche ab, soll keine Aufnahme unbemerkt weiterlaufen. Der Kern meldet das Ende des Auftraggebers einmal je Faden,
ffmpeg bricht aber nach dem vierten Signal hart ab. Deshalb steht dieses Programm dazwischen und gibt genau eines weiter.
"""
import ctypes
import itertools
import signal
import subprocess
import sys

kern = ctypes.CDLL(None)
lauf, ende = None, False
zaehler = itertools.count()


def gehe_mit():
    kern.prctl(1, signal.SIGTERM, 0, 0, 0)      # PR_SET_PDEATHSIG


def gib_weiter():
    """Das nächste Signal kann schon eintreffen, während dieses hier noch bearbeitet wird. next() ist unteilbar, eine Abfrage mit Merker nicht."""
    if lauf and next(zaehler) == 0:
        lauf.terminate()


def schluss(*_):
    global ende
    ende = True
    gib_weiter()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, schluss)
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)       # liest niemand mehr mit, soll die Datei trotzdem fertig werden
    gehe_mit()
    try:
        lauf = subprocess.Popen(sys.argv[1:], preexec_fn=gehe_mit, restore_signals=False)
    except OSError as f:
        sys.exit(str(f))
    if ende:        # das Signal kam, bevor es etwas zu beenden gab
        gib_weiter()
    sys.exit(lauf.wait() & 255)
