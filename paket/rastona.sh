#!/bin/sh
# Startet Rastona oder einen seiner Befehle.
# Fester Pfad: Die Bausteine gehören zum Python der Paketverwaltung, nicht zu pyenv, conda oder /usr/local.
python=/usr/bin/python3
[ -x "$python" ] || python=python3
unset PYTHONHOME PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
# Nie „-m rastona“: Das lädt fremden Code aus dem aktuellen Ordner. Siehe start.py
exec "$python" -I -B /usr/share/rastona/rastona/start.py rastona "$@"
