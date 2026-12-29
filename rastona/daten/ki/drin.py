"""Läuft in der Abschottung vor dem KI-Helfer: leitet 127.0.0.1 an den Vermittler von Rastona weiter und startet dann den Befehl.

Aufruf: python3 -I drin.py HAFEN BEFEHL …
"""
import os
import select
import signal
import socket
import sys
import threading


def leite(a):
    b = socket.socket(socket.AF_UNIX)
    try:
        b.connect("/run/rastona/netz")
        offen = {a: b, b: a}
        while offen:
            for s in select.select(list(offen), [], [])[0]:
                da = s.recv(65536)
                if da:
                    offen[s].sendall(da)
                else:
                    offen.pop(s).shutdown(socket.SHUT_WR)
    except OSError:
        pass
    finally:
        a.close()
        b.close()


horcher = socket.create_server(("127.0.0.1", int(sys.argv[1])), backlog=64)
if os.fork() == 0:
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    os.setpgid(0, 0)
    null = os.open(os.devnull, os.O_RDWR)
    for i in range(3):
        os.dup2(null, i)
    while True:
        threading.Thread(target=leite, args=(horcher.accept()[0],), daemon=True).start()
horcher.close()
try:
    os.execvp(sys.argv[2], sys.argv[2:])
except OSError as f:
    sys.exit(f"{sys.argv[2]}: {f.strerror}")
