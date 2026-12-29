#!/bin/sh
# Startet Rastona oder einen seiner Befehle.
# Fester Pfad: Die Bausteine gehören zum Python der Paketverwaltung, nicht zu pyenv, conda oder /usr/local.
python=/usr/bin/python3
[ -x "$python" ] || python=python3
unset PYTHONHOME
export PYTHONPATH=/usr/share/rastona PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
exec "$python" -m rastona "$@"
