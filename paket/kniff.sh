#!/bin/sh
# Startet Kniff oder einen seiner Befehle.
export PYTHONPATH=/usr/share/kniff PYTHONDONTWRITEBYTECODE=1
exec python3 -m kniff "$@"
