"""Alle Bilder der Oberfläche: Programmsymbole, Zeichen, Hintergrund, Schatten und die Fläche der Leiste."""
import colorsys
import glob
import os
from pathlib import Path

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QImage, QImageReader, QLinearGradient, QOpenGLContext, QPainter, QPainterPath, QPen
from PyQt6.QtQuick import QQuickImageProvider, QQuickWindow, QSGRendererInterface

from . import bewegung
from .skins import DATEN

# Eigene Strichzeichen, 24 x 24, damit die Leiste auf jedem System gleich aussieht.
ZEICHEN = {
    "lupe": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21"/>',
    "monitor": '<rect x="2.500" y="4" width="19" height="12.500" rx="1.500"/><path d="M12 16.500V20M8 20.500h8"/>',
    "bluetooth": '<path d="M7 7.500l10 9L12 21V3l5 4.500-10 9"/>',
    "zeiger": '<path d="M6 3.500v14l3.800-3.300 2.400 5.600 2.600-1.100-2.400-5.500h5.100z"/>',
    "maus": '<rect x="6.500" y="3" width="11" height="18" rx="5.500"/><path d="M12 6.500v3.500"/>',
    "kopfhoerer": '<path d="M4 14.500V12a8 8 0 0116 0v2.500"/><rect x="3" y="13.500" width="4" height="7" rx="1.500"/><rect x="17" y="13.500" width="4" height="7" rx="1.500"/>',
    "liedzurueck": '<path d="M19 5.500v13L9.500 12zM5.500 5.500v13"/>', "liedvor": '<path d="M5 5.500v13L14.500 12zM18.500 5.500v13"/>',
    "spielpause": '<path d="M4 5.500v13L12.500 12zM16 6v12M20 6v12"/>',
    "smiley": '<circle cx="12" cy="12" r="8.500"/><path d="M8.500 14a4 4 0 007 0M9 9.500h.01M15 9.500h.01"/>',
    "lautsprecher": '<rect x="6" y="3" width="12" height="18" rx="2"/><circle cx="12" cy="14.500" r="3.200"/><circle cx="12" cy="7" r="1.200"/>',
    "handy": '<rect x="7" y="2.500" width="10" height="19" rx="2"/><path d="M11 18.500h2"/>',
    "laptop": '<rect x="4.500" y="5" width="15" height="10.500" rx="1.500"/><path d="M2 19h20"/>',
    "spielgeraet": '<path d="M7 8h10a4.500 4.500 0 014.500 4.500c0 2.500-.5 5-2.500 5-1.800 0-2.200-2.500-4-2.500H9c-1.800 0-2.200 2.500-4 2.500-2 0-2.500-2.500-2.500-5A4.500 4.500 0 017 8zM7.500 10.300v3M6 11.800h3M16.500 11.800h.01"/>',
    "drucker": '<path d="M7 9V3.500h10V9M7 17H4.500a1.500 1.500 0 01-1.500-1.500v-5A1.500 1.500 0 014.500 9h15a1.500 1.500 0 011.500 1.500v5a1.500 1.500 0 01-1.500 1.500H17"/><rect x="7" y="14" width="10" height="6.500"/>',
    "kamera": '<path d="M3 8h4l1.500-2.500h7L17 8h4v11.500H3z"/><circle cx="12" cy="13.300" r="3.500"/>',
    "platte": '<rect x="3" y="13" width="18" height="6.500" rx="1.500"/><path d="M4 13l2.500-8h11L20 13M17 16.300h.01"/>',
    "paket": '<path d="M4 7.500l8-4 8 4v9l-8 4-8-4zM4 7.500l8 4 8-4M12 11.500v9"/>',
    "runterladen": '<path d="M12 3.500v11.500M7 10.500l5 5 5-5M4.500 20h15"/>',
    "schild": '<path d="M12 3l7.500 2.500v6c0 4.500-3 7.700-7.500 9.500-4.500-1.800-7.500-5-7.500-9.500v-6z"/>',
    "auge": '<path d="M2.500 12c2.500-4 5.700-6 9.500-6s7 2 9.500 6c-2.500 4-5.700 6-9.500 6s-7-2-9.500-6z"/><circle cx="12" cy="12" r="2.800"/>',
    "info": '<circle cx="12" cy="12" r="8.500"/><path d="M12 11v5.500M12 7.700h.01"/>',
    "welt": '<circle cx="12" cy="12" r="8.500"/><path d="M3.500 12h17M12 3.500c5 5 5 12 0 17-5-5-5-12 0-17z"/>',
    "brief": '<rect x="3" y="5.500" width="18" height="13" rx="1.500"/><path d="M3.500 7l8.500 6.500L20.500 7"/>',
    "blatt": '<path d="M6 3.500h8l4 4v13H6zM14 3.500v4h4M9 12h6M9 15.500h6"/>',
    "note": '<path d="M9 17.500V5.500l10-2v12"/><circle cx="6.500" cy="17.500" r="2.500"/><circle cx="16.500" cy="15.500" r="2.500"/>',
    "aufnahme": '<circle cx="12" cy="12" r="8.500"/><circle cx="12" cy="12" r="3.500" fill="FARBE"/>',
    "film": '<rect x="3" y="5" width="18" height="14" rx="1.500"/><path d="M10 9l5 3-5 3z"/>',
    "muell": '<path d="M4.500 7h15M9.500 7V4h5v3M6.500 7l1 13h9l1-13M10 10.500v6M14 10.500v6"/>',
    "flugzeug": '<path d="M10.500 3.500a1.500 1.500 0 013 0V9l7.500 4.500v2l-7.500-2V18l2.500 1.700V21L12 20l-4 1v-1.300L10.500 18v-4.500l-7.500 2v-2L10.500 9z"/>',
    "ton": '<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500zM15.500 9a4 4 0 010 6M18 6.500a8 8 0 010 11"/>',
    "leise": '<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500zM15.500 9a4 4 0 010 6"/>',
    "stumm": '<path d="M4 9.500v5h3.500L12 19V5L7.500 9.500zM16 9.500l5 5M21 9.500l-5 5"/>',
    "wlan": '<path d="M2.500 9.500a14 14 0 0119 0M5.500 13a9.500 9.500 0 0113 0M8.700 16.300a5 5 0 016.600 0"/><circle cx="12" cy="19.200" r=".8"/>',
    "kabel": '<rect x="3" y="4" width="18" height="12" rx="1.500"/><path d="M12 16v4M8 20h8"/>',
    "keinnetz": '<circle cx="12" cy="12" r="8.500"/><path d="M6 6l12 12"/>',
    "akku": '<rect x="2" y="7.500" width="17" height="9" rx="2"/><path d="M22 10.500v3"/>',
    "blitz": '<path d="M13 3L6 13.500h5L10 21l8-11h-5.500z"/>',
    "sonne": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600l1.400 1.400M17 17l1.400 1.400M5.600 18.400L7 17M17 7l1.400-1.400"/>',
    "glocke": '<path d="M6 16.500V11a6 6 0 0112 0v5.500l1.500 1.500h-15zM10 20.500h4"/>',
    "aus": '<path d="M12 3v9M7 6.500a7.500 7.500 0 1010 0"/>',
    "neustart": '<path d="M19 12a7 7 0 11-2.300-5.200M17.500 3v4.200h-4.200"/>',
    "schlaf": '<path d="M19.500 14.500A8 8 0 119.500 4.500a6.500 6.500 0 0010 10z"/>',
    "schloss": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
    "abmelden": '<path d="M14 4H5.500v16H14M10 12h10.500M17 8.500l3.500 3.500-3.500 3.500"/>',
    "person": '<circle cx="12" cy="8.500" r="4"/><path d="M4.500 20a7.500 7.500 0 0115 0"/>',
    "zu": '<path d="M6 6l12 12M18 6L6 18"/>',
    "hoch": '<path d="M5.500 15l6.500-6.500 6.500 6.500"/>', "runter": '<path d="M5.500 9l6.500 6.500L18.500 9"/>',
    "zurueck": '<path d="M15 5.500L8.500 12l6.500 6.500"/>', "vor": '<path d="M9 5.500l6.500 6.500L9 18.500"/>',
    "widerruf": '<path d="M8.500 5L4.500 9l4 4M4.500 9H14a5 5 0 010 10H8"/>',
    "regler": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    "haken": '<path d="M5 12.500l4.500 4.500L19 7.500"/>',
    "ki": '<path d="M10.500 4l1.700 4.800 4.800 1.700-4.800 1.700-1.700 4.800-1.700-4.800L4 10.500l4.800-1.700zM17.500 14.500l.9 2.100 2.100.9-2.100.9-.9 2.100-.9-2.100-2.100-.9 2.100-.9z"/>',
    "stern": '<path d="M12 3.500l2.600 5.500 6 .8-4.400 4.200 1.100 6L12 17.100 6.700 20l1.100-6L3.400 9.800l6-.8z"/>',
    "sternvoll": '<path fill="FARBE" d="M12 3.500l2.600 5.500 6 .8-4.400 4.200 1.100 6L12 17.100 6.700 20l1.100-6L3.400 9.800l6-.8z"/>',
    "tipp": '<path d="M9 17.500h6M10 20.500h4M8.500 14.500a6 6 0 117 0V15h-7z"/>',
    "tastatur": '<rect x="2.500" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M9.500 10h.01M13 10h.01M17 10h.01M8 14.500h8"/>',
    "pinsel": '<path d="M20 4L11 13M8.500 13.500c2 0 3 1.300 3 3 0 2.500-2.500 3.500-7.500 3.500 1.500-1.500 1-6.500 4.500-6.500z"/>',
    "fenster": '<rect x="3.500" y="5" width="17" height="14" rx="1.500"/><path d="M3.500 9h17"/>',
    "terminal": '<rect x="3" y="4.500" width="18" height="15" rx="2"/><path d="M7 9.500l3 2.700-3 2.700M12.500 15.500h4.500"/>',
    "mehr": '<path d="M6 5l6 7-6 7M13 5l6 7-6 7"/>',
    "gitter": '<rect x="4" y="4" width="6.500" height="6.500" rx="1"/><rect x="13.500" y="4" width="6.500" height="6.500" rx="1"/><rect x="4" y="13.500" width="6.500" height="6.500" rx="1"/><rect x="13.500" y="13.500" width="6.500" height="6.500" rx="1"/>',
    "schere": '<circle cx="6.500" cy="6.500" r="2.700"/><circle cx="6.500" cy="17.500" r="2.700"/><path d="M8.800 8L20 17.500M8.800 16L20 6.500"/>',
    "randleiste": '<rect x="3.500" y="4.500" width="17" height="15" rx="2"/><path d="M14.500 4.500v15M17 8.500h1M17 12h1M17 15.500h1"/>',
    "ablage": '<rect x="8" y="8" width="12" height="12.500" rx="1.500"/><path d="M16 8V5a1.500 1.500 0 0 0-1.500-1.500H5.500A1.500 1.500 0 0 0 4 5v9.500A1.500 1.500 0 0 0 5.500 16H8"/>',
    "einfuegen": '<path d="M9 5H6.500a1.500 1.500 0 00-1.500 1.500v13A1.500 1.500 0 006.500 21h11a1.500 1.500 0 001.500-1.500v-13A1.500 1.500 0 0017.500 5H15"/><rect x="9" y="3" width="6" height="4" rx="1.200"/><path d="M9 12h6M9 15.500h4"/>',
    "doppelt": '<rect x="2.500" y="3.500" width="12.500" height="9" rx="1.500"/><path d="M18.500 8.500h1.500a1.500 1.500 0 011.500 1.500v7a1.500 1.500 0 01-1.500 1.500H10.500A1.500 1.500 0 019 17v-1M12.500 21.500h5.500"/>',
    "minus": '<path d="M5 12h14"/>', "plus": '<path d="M12 5v14M5 12h14"/>',
    "nadel": '<path d="M9 3.500h6M10 3.500v6L7 13h10l-3-3.500v-6M12 13v7.500"/>',
    "vor": '<path d="M9.500 5l7 7-7 7"/>', "lampe": '<path d="M9 17.500c0-2.300-3-3.600-3-7.500a6 6 0 0112 0c0 3.900-3 5.200-3 7.500zM9.500 20.500h5"/>',
    "vollbild": '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
    "auflegen": '<path d="M3.500 14.500c0-6 17-6 17 0v2l-4.500-1v-2.800c-2.500-.9-5.500-.9-8 0v2.800l-4.500 1z"/>',
    "mikrofon": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0013 0M12 18v3"/>',
    "ordner": '<path d="M3 18.500v-13h6l2 2.500h10v10.500z"/>',
    "bild": '<rect x="3" y="4.500" width="18" height="15" rx="2"/><path d="M3 16l5-5 4 4 3-3 6 5.500"/><circle cx="15.500" cy="9" r="1.500"/>',
    "stapel": '<rect x="3.500" y="9" width="13" height="11" rx="1.500"/><path d="M7 5.500h12a1.500 1.500 0 011.500 1.500v9"/>',
    "schublade": '<rect x="3.500" y="4" width="17" height="9.500" rx="1.500"/><path d="M12 17v4M9 18.800l3 3 3-3"/>',
    "uhr": '<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5l3.500 2"/>',
    "wolke": '<path d="M7 18.500a4 4 0 01-.500-8 5.500 5.500 0 0110.700-1.200A4.600 4.600 0 0117 18.500z"/>',
    "tropfen": '<path d="M8 15.500l-1.500 4M12.500 15.500l-1.500 4M17 15.500l-1.500 4"/>',
    "flocken": '<path d="M7.500 16.500h.01M12 16.500h.01M16.500 16.500h.01M9.700 20h.01M14.300 20h.01"/>',
    "laub": '<path d="M5 19c-1.500-8 4-14.500 14.500-14.500C19.500 15 13 20.500 5 19zM3.500 20.500l10-10"/>',
    "flocke": '<path d="M12 3v18M4.200 7.500l15.600 9M19.800 7.500l-15.600 9M9.500 4.500L12 7l2.500-2.500M9.500 19.500L12 17l2.500 2.500"/>',
    "blase": '<circle cx="12" cy="12" r="8.500"/><path d="M7.500 11.500a4.500 4.500 0 013.500-4"/>',
    "nebel": '<path d="M4 9h13M7 13h13M4 17h12"/>',
    "kalender": '<rect x="3.500" y="5" width="17" height="15" rx="2"/><path d="M3.500 10h17M8 3v4M16 3v4"/>',
    "liste": '<path d="M9 6.500h11M9 12h11M9 17.500h11M4.500 6.500h.01M4.500 12h.01M4.500 17.500h.01"/>',
    "wecker": '<circle cx="12" cy="13" r="7"/><path d="M12 9v4l2.500 1.500M4 6l3-2.500M20 6l-3-2.500"/>',
    "fahne": '<path d="M6 21V4M6 4.500c4-2 7 2 12 0v9c-5 2-8-2-12 0"/>',
    "stift": '<path d="M4.500 19.500l1-4L16 5l3 3L8.500 18.500zM14 7l3 3"/>',
    "musik": '<path d="M9 17.500V5.500l10-2v12"/><circle cx="6.500" cy="17.500" r="2.500"/><circle cx="16.500" cy="15.500" r="2.500"/>',
    "zeitung": '<path d="M4 5h13v13.500a1.500 1.500 0 003 0V9h-3M4 5v13.500A1.500 1.500 0 005.500 20h13M7.500 9h6M7.500 12.500h6M7.500 16h4"/>',
    "chip": '<rect x="6.500" y="6.500" width="11" height="11" rx="1.500"/><path d="M10 3.500v3M14 3.500v3M10 17.500v3M14 17.500v3M3.500 10h3M3.500 14h3M17.500 10h3M17.500 14h3"/>',
    "zahnrad": '<circle cx="12" cy="12" r="3"/><path d="M12 3.500v3M12 17.500v3M3.500 12h3M17.500 12h3M6 6l2.100 2.100M15.900 15.900L18 18M6 18l2.100-2.100M15.900 8.100L18 6"/><circle cx="12" cy="12" r="6"/>',
    "spiel": '<path d="M8 5l11 7-11 7z"/>', "pause": '<path d="M8.500 5.500v13M15.500 5.500v13"/>',
    "weiter": '<path d="M6 6l8 6-8 6zM17.500 6v12"/>', "davor": '<path d="M18 6l-8 6 8 6zM6.500 6v12"/>',
    "text": '<path d="M5 6.500V5h14v1.500M12 5v14M9.500 19h5"/>',
    "haus": '<path d="M3.500 11.500L12 4l8.500 7.500M6 9.500V20h12V9.500M10 20v-5.500h4V20"/>',
    "stopp": '<rect x="6.500" y="6.500" width="11" height="11" rx="1.500"/>',
    "schlossauf": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7.500a4 4 0 017.700-1.500"/>',
    "tuer": '<path d="M6 20.500V4h12v16.500M3.500 20.500h17M14.500 12.500h.01"/>',
    "mond": '<path d="M19.500 14.500A8 8 0 119.500 4.500a6.500 6.500 0 0010 10z"/>',
    "ziel": '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2.500"/><path d="M12 2.500v3M12 18.500v3M2.500 12h3M18.500 12h3"/>',
}


# Zeichen für den Startknopf in zwei Farben
STARTZEICHEN = {
    "kniff": '<rect x="2" y="2" width="9" height="20" rx="2" fill="AAA"/><rect x="13" y="2" width="9" height="7" rx="2" fill="BBB"/><rect x="13" y="11" width="9" height="11" rx="2" fill="AAA"/>',
    "punkte": "".join(f'<circle cx="{x}" cy="{y}" r="2.600" fill="{"BBB" if x == y == 12 else "AAA"}"/>' for x in (4.5, 12, 19.5) for y in (4.5, 12, 19.5)),
    "kreis": '<circle cx="12" cy="12" r="8" fill="none" stroke="AAA" stroke-width="4"/><circle cx="12" cy="12" r="2.800" fill="BBB"/>',
    "stern": '<path fill="AAA" d="M12 1.500l3.200 6.700 7.300 1-5.300 5.100 1.300 7.300L12 18.100l-6.500 3.500 1.300-7.300L1.500 9.200l7.300-1z"/><circle cx="12" cy="12.300" r="2.500" fill="BBB"/>',
    "rakete": '<path fill="AAA" d="M12 1.500c4 3 5.500 7 5 12l-2 3.500H9L7 13.500c-.500-5 1-9 5-12z"/><path fill="AAA" d="M6.500 12L3 16v4.500l4.500-3zM17.500 12l3.500 4v4.500l-4.500-3z"/><circle cx="12" cy="9" r="2.200" fill="BBB"/><path fill="BBB" d="M10 18.500h4l-2 4.500z"/>',
    "haus": '<path fill="AAA" d="M12 2L1.500 11.500H5V22h14V11.500h3.500z"/><rect x="9.500" y="13.500" width="5" height="8.500" fill="BBB"/>',
    "blatt": '<path fill="AAA" d="M21 3C9 2.500 3 8 3.500 18l-1.500 3 2 1 2-3.500C16 19 21.500 13 21 3z"/><path fill="none" stroke="BBB" stroke-width="1.800" d="M6 17.500C9 12.500 12 9.500 16.500 7"/>',
}


KORBPAPIER = ('<path d="M17 17l4-9 9 3 2 7z" fill="#ffffff"/><path d="M29 18l3-11 12 2 1 9z" fill="#dfe8f0"/><path d="M24 17l7-6 6 7z" fill="#f4d774"/>')
KORB = ('<defs><linearGradient id="k" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#aebfcb"/><stop offset=".45" stop-color="#eef4f8"/>'
        '<stop offset="1" stop-color="#93a6b4"/></linearGradient></defs><ellipse cx="32" cy="17" rx="19" ry="5" fill="#5f7280"/>PAPIER'
        '<path d="M13 17c0 3 8 5.500 19 5.500S51 20 51 17l-4 38c-.500 3-7 5-15 5s-14.500-2-15-5z" fill="url(#k)"/>'
        '<path d="M22 27l2 28M32 28v29M42 27l-2 28" stroke="#6d8190" stroke-width="2.500" stroke-linecap="round" fill="none"/>'
        '<path d="M13 17c0-3 8-5 19-5s19 2 19 5" stroke="#dbe6ee" stroke-width="2" fill="none"/><path d="M13 17c0 3 8 5.500 19 5.500S51 20 51 17" stroke="#ffffff" stroke-width="2" fill="none"/>')


def eigenes_symbol(name):
    """Größtes Symbol dieses Namens im eigenen Konto. Qt übersieht den Ordner, wenn er beim Anmelden noch fehlte; Wine legt ihn oft erst später an."""
    o = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "icons/hicolor"
    if "/" in name:
        return ""
    funde = [(int(z), p) for p in o.glob("*x*/apps/" + glob.escape(name) + ".png") if (z := p.parent.parent.name.split("x")[0]).isdigit()]
    return str(max(funde)[1]) if funde else ""


def ohne_grafikkarte():
    """Fehlt ein brauchbarer Grafiktreiber, bräche Qt beim ersten Fenster ab. Dann zeichnet der Prozessor (ohne weiche Schatten)."""
    if not QOpenGLContext().create():
        print("rastona: kein Grafiktreiber, es zeichnet der Prozessor", flush=True)
        QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Software)


def fotoordner(wert=""):
    """Wohin Bildschirmfotos kommen; wert: die Einstellung foto.ordner"""
    from gi.repository import GLib
    ort = Path(wert.strip()).expanduser() if wert.strip() else Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or Path.home()) / "Bildschirmfotos"
    return Path.home() / ort


def lies_bild(pfad, breite=0, hoehe=0):
    """Lädt ein Bild so, dass es die gewünschte Fläche ganz füllt."""
    l = QImageReader(str(pfad))
    l.setAutoTransform(True)
    g = l.size()
    if breite and g.isValid():
        l.setScaledSize(g.scaled(QSize(breite, hoehe), Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    bild = l.read()
    if breite and not bild.isNull():
        bild = bild.copy((bild.width() - breite) // 2, (bild.height() - hoehe) // 2, breite, hoehe)
    return bild


def aus_svg(inhalt, breite, hoehe, kasten="0 0 24 24"):
    """Zeichnet SVG-Text. Kein QBuffer aus Python: Zwei Bilder zur gleichen Zeit warten sonst ewig aufeinander."""
    return QImage.fromData(f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite}" height="{hoehe}" viewBox="{kasten}">{inhalt}</svg>'.encode(), "SVG")


def entfaerbt(bild, farbe=""):
    """Das Symbol in Grau oder, mit Farbe, in Abstufungen dieser einen Farbe. Die Form bleibt, wie sie ist."""
    grau = bild.convertToFormat(QImage.Format.Format_Grayscale8).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(grau)
    if farbe:       # Dunkles wird durchsichtiger statt schwarz, sonst verschwände es auf einer dunklen Leiste
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        p.fillRect(grau.rect(), QColor(110, 110, 110))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        p.fillRect(grau.rect(), QColor(farbe))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p.drawImage(0, 0, bild)
    p.end()
    return grau


def weich(bild, stufe=28):
    """Weichzeichnen durch starkes Verkleinern und Vergrößern."""
    glatt = Qt.TransformationMode.SmoothTransformation
    ignor = Qt.AspectRatioMode.IgnoreAspectRatio
    b, h = max(bild.width() // stufe, 2), max(bild.height() // stufe, 2)
    neu = bild.scaled(b, h, ignor, glatt)
    while b * 2 < bild.width():     # in kleinen Schritten vergrößern, sonst entsteht ein Gitter
        b, h = b * 2, h * 2
        neu = neu.scaled(b, h, ignor, glatt).scaled(b * 3 // 4, h * 3 // 4, ignor, glatt).scaled(b, h, ignor, glatt)
    return neu.scaled(bild.size(), ignor, glatt)


def male_schatten(p, r, ecke, deck, weite, tief):
    """Weicher Schatten um ein Rechteck, aus vielen fast durchsichtigen Lagen."""
    p.setPen(Qt.PenStyle.NoPen)
    n = weite // 2
    for i in range(n):
        d = weite * (1 - i / n)
        p.setBrush(QColor(0, 0, 0, max(1, round(255 * deck * .09 * (i + 1) / n * 14 / n * 1.6))))
        p.drawRoundedRect(r.adjusted(-d, -d + tief, d, d + tief), ecke + d, ecke + d)


def verlauf(farben, y0, y1):
    g = QLinearGradient(0, y0, 0, y1)
    n = max(len(farben) - 1, 1)
    for i, c in enumerate(farben if len(farben) > 1 else farben * 2):
        g.setColorAt(i / n, QColor(c))
    return g


def male_leiste(breite, hoehe, kasten, leiste, hinten=None):
    """Die Leiste als fertiges Bild: Schatten, Milchglas, Farbe, Lichtkante."""
    bild = QImage(breite, hoehe, QImage.Format.Format_ARGB32_Premultiplied)
    bild.fill(0)
    p = QPainter(bild)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(*kasten)
    # Rund ist nur, was frei steht: Wo die Leiste anliegt, reicht ihre Form über den Rand hinaus, sodass dort keine Ecke zu sehen ist.
    frei, liegt = leiste["schwebend"], leiste.get("liegt", "lru")
    ecke = min(leiste["radius"], r.height() / 2, r.width() / 2) if frei or leiste.get("teilweise") else 0
    umriss = r if frei else r.adjusted(*(v * (ecke + 30) if s in liegt else 0 for s, v in (("l", -1), ("o", -1), ("r", 1), ("u", 1))))
    form, rund = QPainterPath(), QPainterPath()
    form.addRect(r)
    rund.addRoundedRect(umriss, ecke, ecke)
    form = form.intersected(rund)
    if leiste["schatten"] > 0:
        aussen = QPainterPath()
        aussen.addRect(QRectF(0, 0, breite, hoehe))
        p.save()
        p.setClipPath(aussen.subtracted(form))
        male_schatten(p, umriss, ecke, leiste["schatten"], 22, 3)
        p.restore()
    if hinten is not None:
        p.save()
        p.setClipPath(form)
        p.drawImage(0, 0, hinten)
        p.restore()
    p.fillPath(form, QBrush(verlauf(leiste["fuellung"], r.top(), r.bottom())))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if leiste["rand"]:
        p.setPen(QPen(QColor(leiste["rand"]), 1))
        if frei or leiste.get("teilweise"):
            p.setClipPath(form)
            p.drawRoundedRect(umriss.adjusted(.5, .5, -.5, -.5), ecke, ecke)
            p.setClipping(False)
        else:       # nur die Kante zum Schreibtisch hin
            a, b = {"unten": (r.topLeft(), r.topRight()), "oben": (r.bottomLeft(), r.bottomRight()),
                    "links": (r.topRight(), r.bottomRight()), "rechts": (r.topLeft(), r.bottomLeft())}[leiste["seite"]]
            p.drawLine(a, b)
    if leiste["lichtkante"]:
        # Das Licht kommt von oben und läuft an den Rundungen aus.
        c = QColor(leiste["lichtkante"])
        aus = QColor(c)
        aus.setAlpha(0)
        if not frei and leiste.get("teilweise"):
            # Der Umriss leuchtet an der Kante zum Schreibtisch und wird zum Bildschirmrand hin dunkel.
            g = {"unten": QLinearGradient(0, r.top(), 0, r.bottom()), "oben": QLinearGradient(0, r.bottom(), 0, r.top()),
                 "links": QLinearGradient(r.right(), 0, r.left(), 0), "rechts": QLinearGradient(r.left(), 0, r.right(), 0)}[leiste["seite"]]
            g.setColorAt(0, c)
            g.setColorAt(1, aus)
            p.setClipPath(form)
            p.setPen(QPen(QBrush(g), 1.4))
            p.drawRoundedRect(umriss.adjusted(.7, .7, -.7, -.7), ecke, ecke)
        elif frei:
            g = QLinearGradient(0, r.top(), 0, r.top() + max(ecke, 3))
            g.setColorAt(0, c)
            g.setColorAt(1, aus)
            p.setPen(QPen(QBrush(g), 1.4))
            p.drawRoundedRect(r.adjusted(.7, .7, -.7, -.7), ecke, ecke)
        else:
            lichtkante(p, r, leiste["seite"], c)
    p.end()
    return bild


def ausschnitt(bild, m):
    """Der Teil des Hintergrundbilds, vor dem eine Leiste steht. Auf einem Bildschirm mit anderem Maß füllt das Bild diesen wie der Schreibtisch."""
    b, h = m["schirm"]
    if (bild.width(), bild.height()) != (b, h):
        bild = bild.scaled(b, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        bild = bild.copy((bild.width() - b) // 2, (bild.height() - h) // 2, b, h)
    return bild.copy(*m["ort"], m["breite"], m["hoehe"])


def lichtkante(p, r, seite, c):
    """Eine helle Kante zum Schreibtisch hin, darunter ein weicher Schein wie an dickem Glas."""
    a, b, i = {"unten": (r.topLeft(), r.topRight(), (0, 1)), "oben": (r.bottomLeft(), r.bottomRight(), (0, -1)),
               "links": (r.topRight(), r.bottomRight(), (-1, 0)), "rechts": (r.topLeft(), r.bottomLeft(), (1, 0))}[seite]
    schein = QLinearGradient(a.x(), a.y(), a.x() + 12 * i[0], a.y() + 12 * i[1])
    for stelle, anteil in ((0, .3), (.35, .1), (1, 0)):
        f = QColor(c)
        f.setAlphaF(c.alphaF() * anteil)
        schein.setColorAt(stelle, f)
    p.fillRect(r, QBrush(schein))
    linie = QLinearGradient(a, b)
    for stelle, anteil in ((0, .9), (.3, 1), (.65, .45), (1, .75)):
        f = QColor(c)
        f.setAlphaF(c.alphaF() * anteil)
        linie.setColorAt(stelle, f)
    p.setPen(QPen(QBrush(linie), 1.5))
    p.translate(.7 * i[0], .7 * i[1])
    p.drawLine(a, b)
    p.translate(-.7 * i[0], -.7 * i[1])


def male_klappe(breite, hoehe, ecke, fest, klappe, hinten=None):
    """Der Grund von Startmenü und Klappen. fest nennt die Seiten, die am Rand oder an der Leiste anliegen (l, r, o, u)."""
    bild = QImage(breite, hoehe, QImage.Format.Format_ARGB32_Premultiplied)
    bild.fill(0)
    p = QPainter(bild)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(0, 0, breite, hoehe)
    aussen = r.adjusted(*(v * (ecke + 2) if s in fest else 0 for s, v in (("l", -1), ("o", -1), ("r", 1), ("u", 1))))
    form = QPainterPath()
    form.addRoundedRect(aussen, ecke, ecke)
    p.setClipPath(form)
    grund = QColor(klappe["grund"])
    if hinten is not None:
        p.drawImage(0, 0, hinten)
        grund.setAlphaF(klappe["deckung"] / 100)
    p.fillRect(r, grund)
    glanz = QLinearGradient(0, 0, 0, min(hoehe, 260))
    glanz.setColorAt(0, QColor(255, 255, 255, 16 if klappe["licht"] else 9))
    glanz.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(r, QBrush(glanz))
    p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(klappe["rand"]), 1))
    p.drawRoundedRect(aussen.adjusted(.5, .5, -.5, -.5), ecke, ecke)
    if klappe["licht"]:
        c = QColor(klappe["licht"])
        aus = QColor(c)
        aus.setAlpha(0)
        g = QLinearGradient(0, 0, 0, max(ecke, 3))
        g.setColorAt(0, c)
        g.setColorAt(1, aus)
        p.setPen(QPen(QBrush(g), 1.4))
        p.drawRoundedRect(aussen.adjusted(.7, .7, -.7, -.7), ecke, ecke)
    p.end()
    return bild


def hauptton(bild):
    """Die kräftigste häufige Farbe eines Symbols als (Farbton, Sättigung, Helligkeit)."""
    b = bild.scaled(24, 24).convertToFormat(QImage.Format.Format_ARGB32)
    faecher = {}
    for y in range(b.height()):
        for x in range(b.width()):
            c = b.pixel(x, y)
            if c >> 24 < 128:
                continue
            h, s, v = colorsys.rgb_to_hsv((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
            f = faecher.setdefault(int(h * 18) if s > .2 and v > .15 else -1, [0, 0, 0, 0])
            w = .15 if s <= .2 or v <= .15 else s * v
            f[0] += w
            f[1] += h * w
            f[2] += s * w
            f[3] += v * w
    if not faecher:
        return 0, 0, .5
    n, h, s, v = max(faecher.values(), key=lambda f: f[0])
    return (h / n, s / n, v / n) if n else (0, 0, .5)


class Bilder(QQuickImageProvider):
    """image://rastona/ART/... Die Namen vergibt immer nur K.bild() und seinesgleichen."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.namen, self.nummern, self.eigene, self.toene = [], {}, {}, {}
        self.stand, self.vorschau = 0, {}
        self.mdi = {}                   # Zeichen von Home Assistant: Name -> Pfad (haus.py)
        self.skin, self.leisten_masse = None, {}
        self.hintergrund, self.unscharf, self.hgmass = None, None, None

    # ---- Verwaltung
    def nummer(self, name):
        if name not in self.nummern:
            self.nummern[name] = len(self.namen)
            self.namen.append(name)
        return self.nummern[name]

    def merke(self, name, bild):
        self.eigene[name] = bild
        self.toene.pop(name, None)
        self.stand += 1
        return "eigen:" + name

    def merke_argb(self, name, b, h, daten):
        return self.merke(name, QImage(daten, b, h, b * 4, QImage.Format.Format_ARGB32).copy())

    def merke_roh(self, name, b, h, zeile, alpha, daten):
        if len(daten) < zeile * (h - 1) + b * (4 if alpha else 3):
            return ""
        art = QImage.Format.Format_RGBA8888 if alpha else QImage.Format.Format_RGB888
        return self.merke(name, QImage(daten, b, h, zeile, art).copy())

    def symbol(self, name, groesse):
        bild = QImage()
        if name.startswith("eigen:"):
            bild = self.eigene.get(name[6:], bild)
        elif name.startswith("/") or name.startswith("file://"):
            bild = lies_bild(name.removeprefix("file://"))
        elif name.startswith("blatt:"):         # dieselben Blätter wie in „Dateien“
            from . import dateibilder
            bild = aus_svg(dateibilder.blatt_svg(*name[6:].split("/")), groesse, groesse, "0 0 96 96")
        else:
            for n in name.split(" ") if name.startswith(". ") else [name]:
                if n in (".", "GThemedIcon"):
                    continue
                i = QIcon.fromTheme(n)
                if i.isNull():
                    for endung in ("svg", "png", "xpm"):
                        p = f"/usr/share/pixmaps/{n.removesuffix('.png')}.{endung}"
                        if os.path.exists(p):
                            i = QIcon(p)
                            break
                    else:
                        i = QIcon(eigenes_symbol(n))
                if not i.isNull():
                    bild = i.pixmap(QSize(groesse, groesse), 1.0).toImage()
                    if not bild.isNull():
                        break
        if bild.isNull():
            return self.buchstabe(name, groesse)
        if max(bild.width(), bild.height()) != groesse:
            bild = bild.scaled(groesse, groesse, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return bild

    def buchstabe(self, name, groesse):
        """Kein Symbol gefunden: farbige Kachel mit Anfangsbuchstabe."""
        kurz = name.split("/")[-1].split(".")[-1].removeprefix("eigen:").removeprefix("klasse:") or "?"
        bild = QImage(groesse, groesse, QImage.Format.Format_ARGB32_Premultiplied)
        bild.fill(0)
        p = QPainter(bild)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor.fromHsv(sum(map(ord, kurz)) * 47 % 360, 140, 150))
        p.drawRoundedRect(QRectF(1, 1, groesse - 2, groesse - 2), groesse * .22, groesse * .22)
        s = p.font()
        s.setPixelSize(max(round(groesse * .58), 6))
        s.setBold(True)
        p.setFont(s)
        p.setPen(QColor("white"))
        p.drawText(bild.rect(), Qt.AlignmentFlag.AlignCenter, kurz[0].upper())
        p.end()
        return bild

    def ton(self, name):
        if name not in self.toene:
            self.toene[name] = hauptton(self.symbol(name, 48))
        return self.toene[name]

    # ---- Hintergrund
    def setze_hintergrund(self, pfad, breite, hoehe):
        if self.hgmass == (str(pfad), breite, hoehe):
            return
        bild = lies_bild(pfad, breite, hoehe)
        if bild.isNull():
            bild = QImage(breite, hoehe, QImage.Format.Format_RGB32)
            bild.fill(QColor("#1a232b"))
        self.hintergrund, self.unscharf, self.hgmass = bild, weich(bild), (str(pfad), breite, hoehe)
        self.stand += 1

    # ---- Abfrage aus QML
    def requestImage(self, kennung, groesse):
        teile = kennung.split("/")
        art = teile[0]
        g = max(groesse.width(), groesse.height(), 0) or 48
        if art == "symbol":
            bild = self.symbol(self.namen[int(teile[1])], g)
            if len(teile) > 3:
                bild = entfaerbt(bild, "" if teile[3] == "grau" else "#" + teile[3])
        elif art == "ganz":     # Bild in eigener Größe, etwa aus der Zwischenablage
            bild = self.eigene.get(self.namen[int(teile[1])].removeprefix("eigen:"), QImage())
            if groesse.width() > 0 and groesse.height() > 0 and not bild.isNull():
                bild = bild.scaled(groesse, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif art == "zeichen":
            farbe = "#" + teile[2]
            strich = teile[3] if len(teile) > 3 else "1.700"
            bild = aus_svg(f'<g fill="none" stroke="{farbe}" stroke-width="{strich}" '
                           f'stroke-linecap="round" stroke-linejoin="round">{ZEICHEN.get(teile[1], "").replace("FARBE", farbe)}</g>', g, g)
        elif art == "mdi":
            bild = aus_svg(f'<path fill="#{teile[2]}" d="{self.mdi.get(teile[1], "")}"/>', g, g)
        elif art == "mauszeiger":   # die Spitze liegt genau in der Ecke
            bild = aus_svg(f'<path d="M.6 .6V18.400l4.300-3.900 3 6.900 3.200-1.400-3-6.700h6.200z" fill="#ffffff" stroke="#{teile[1]}" '
                           'stroke-width="1.200" stroke-linejoin="round"/>', g, g)
        elif art == "start":
            a, b = teile[1], teile[2]
            form = STARTZEICHEN.get(teile[3] if len(teile) > 3 else "", STARTZEICHEN["kniff"])
            bild = aus_svg(form.replace("AAA", "#" + a).replace("BBB", "#" + b), g, g)
        elif art == "korb":     # eigenes Bild: Die Symbole mancher Themen malt Qt mit schwarzem Kasten
            bild = aus_svg(KORB.replace("PAPIER", KORBPAPIER if teile[1] == "voll" else ""), g, g, "0 0 64 64")
        elif art == "spiegel":
            # Das Symbol kopfüber, nach unten auslaufend, wie auf einer Glasplatte
            bild = self.symbol(self.namen[int(teile[1])], g).mirrored(False, True).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            p = QPainter(bild)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.fillRect(bild.rect(), QBrush(verlauf(["#8c000000", "#00000000", "#00000000"], 0, bild.height())))
            p.end()
        elif art == "grund":
            bild = self.hintergrund or QImage()
        elif art == "bewegt":
            bild = bewegung.bild(teile[1:])
        elif art == "vorschau":
            name = Path(teile[1]).name
            if name not in self.vorschau:
                self.vorschau[name] = lies_bild(DATEN / "skins/hintergrund" / f"{name}.svg", 360, 216)
            bild = self.vorschau[name]
        elif art == "schatten":
            ecke, deck = int(teile[1]), int(teile[2]) / 100
            k = 2 * (24 + ecke) + 8
            bild = QImage(k, k, QImage.Format.Format_ARGB32_Premultiplied)
            bild.fill(0)
            p = QPainter(bild)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            male_schatten(p, QRectF(24, 24, k - 48, k - 48), ecke, deck, 20, 4)
            p.end()
        elif art == "klappe" and self.skin:
            x, y, b, h, ecke = (int(t) for t in teile[1:6])
            hinten = self.unscharf.copy(x, y, b, h) if self.skin["leiste"].get("unschaerfe") and self.unscharf is not None else None
            bild = male_klappe(max(b, 1), max(h, 1), ecke, teile[6], self.skin["klappe"], hinten)
        elif art == "leiste" and int(teile[1]) not in self.leisten_masse:       # Diese Leiste fällt gerade weg.
            bild = QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)
            bild.fill(0)
        elif art == "leiste":
            m = self.leisten_masse[int(teile[1])]
            hinten = None
            if self.skin["leiste"].get("unschaerfe") and self.unscharf is not None:
                hinten = ausschnitt(self.unscharf, m)
            leiste = {**self.skin["leiste"], **m["form"]}
            if not m["durchsichtig"]:      # ohne Compositor bleibt nichts durchsichtig
                hinten = ausschnitt(self.unscharf if leiste.get("unschaerfe") else self.hintergrund, m)
            bild = male_leiste(m["breite"], m["hoehe"], m["kasten"], leiste, hinten)
        else:
            bild = QImage()
        return bild, bild.size()
