"""kniff-ki – damit bedient ein KI-Helfer Programme, soweit Kniff es ihm erlaubt.

  kniff-ki liste                    erlaubte Programme
  kniff-ki oeffne PROGRAMM [DATEI]  startet eines davon
  kniff-ki fenster                  offene Fenster mit Lage und Größe
  kniff-ki bild DATEI.png           Bildschirmfoto in diese Datei
  kniff-ki klick X Y [rechts|mitte|doppelt]
  kniff-ki ziehe X1 Y1 X2 Y2        mit gedrückter linker Taste
  kniff-ki rolle X Y ZEILEN         positiv heißt nach unten
  kniff-ki tippe TEXT
  kniff-ki taste KOMBINATION        zum Beispiel: Return, ctrl+s, alt+F4
"""
import base64
import json
import os
import socket
import sys

a = sys.argv[1:]
if not a or a[0] in ("-h", "--help", "hilfe"):
    print(__doc__)
    sys.exit(0)
s = socket.socket(socket.AF_UNIX)
try:
    s.connect(os.environ.get("KNIFF_KI_HAND", "/run/kniff/hand"))
except OSError:
    sys.exit("In dieser Freigabestufe darf der KI-Helfer keine Programme bedienen. Das ändert nur der Mensch in Kniff.")
werte = [os.path.abspath(a[2])] if a[0] == "oeffne" and len(a) > 2 else []
s.sendall(json.dumps([a[0], *(a[1:2] + werte if a[0] == "oeffne" else a[1:])]).encode() + b"\n")
s.shutdown(socket.SHUT_WR)
da = b""
while neu := s.recv(1 << 16):
    da += neu
antwort = json.loads(da or b'{"fehler": "Kniff antwortet nicht."}')
if antwort.get("fehler"):
    sys.exit(antwort["fehler"])
if "png" in antwort:
    ziel = a[1] if len(a) > 1 else "bild.png"
    with open(ziel, "wb") as f:
        f.write(base64.b64decode(antwort["png"]))
    print(ziel)
elif antwort.get("text"):
    print(antwort["text"])
