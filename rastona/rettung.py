"""Rettungsschlüssel: der zweite Weg hinein, wenn das Passwort vergessen ist. Dazu der Zettel zum Aufheben und Vorschläge für Passwörter.

Benutzt vom Geheimfach, von verschlüsselten Laufwerken und vom Backup, damit alle denselben Zettel haben.
Ein Schlüssel hat 32 Zeichen in 8 Gruppen; das vierte Zeichen jeder Gruppe prüft die drei davor. Es bleiben 24 zufällige Zeichen
aus 30, also rund 118 Bit. Gezeigt wird er mit Strichen, als Passwort gilt er ohne: Am Startbildschirm liegt der Strich auf manchen
Tastaturen woanders. Aus demselben Grund fehlen Y und Z, und weil sie sich ähnlich sehen, I, O, 0 und 1.
"""
import html
import re
import secrets
from datetime import date
from pathlib import Path

ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWX23456789"
GRUPPEN, GEWICHTE = 8, (7, 11, 13)      # teilerfremd zu 30, damit jeder einzelne Tippfehler auffällt
WORTE = 5


def pruefzeichen(nr, drei):
    return ZEICHEN[(nr * 17 + sum(g * ZEICHEN.index(c) for g, c in zip(GEWICHTE, drei))) % len(ZEICHEN)]


def neuer_schluessel():
    """Ein zufälliger Schlüssel ohne Striche, so wie er als Passwort gilt."""
    aus = ""
    for n in range(GRUPPEN):
        drei = "".join(secrets.choice(ZEICHEN) for _ in range(3))
        aus += drei + pruefzeichen(n, drei)
    return aus


def gruppen(schluessel):
    return [schluessel[i:i + 4] for i in range(0, len(schluessel), 4)]


def schoen(schluessel):
    return "-".join(gruppen(schluessel))


def rein(text):
    return re.sub(r"[\s\-–—_.]", "", text).upper()


def pruefe(text):
    """(Schlüssel, "") oder ("", was nicht stimmt) für einen abgetippten Schlüssel."""
    t = rein(text)
    if not t:
        return "", "Tippe den Schlüssel von deinem Zettel ab."
    for n, g in enumerate(gruppen(t)[:GRUPPEN]):
        if fremd := next((c for c in g if c not in ZEICHEN), ""):
            return "", f"In Gruppe {n + 1} steht „{fremd}“. Dieses Zeichen kommt nie vor. Sieh noch einmal genau hin."
        if len(g) == 4 and pruefzeichen(n, g[:3]) != g[3]:
            return "", f"In Gruppe {n + 1} stimmt etwas nicht. Vergleiche sie noch einmal mit dem Zettel."
    if len(t) != 4 * GRUPPEN:
        return "", f"Der Schlüssel hat {4 * GRUPPEN} Zeichen, das hier sind {len(t)}."
    return t, ""


def lies(text):
    """Der Schlüssel aus einer Eingabe mit oder ohne Striche, groß oder klein; None bei einem Tippfehler."""
    return pruefe(text)[0] or None


def woerter():
    return (Path(__file__).parent / "daten/woerter.txt").read_text("utf-8").split()


def passwortvorschlag(anzahl=WORTE):
    """Zufällige Wörter, die auf jeder Tastatur gleich liegen: klein, ohne Umlaute, ohne Y und Z. Fünf ergeben rund 48 Bit."""
    alle, aus = woerter(), []
    while len(aus) < anzahl:
        w = secrets.choice(alle)
        if w not in aus:
            aus.append(w)
    return " ".join(aus)


def guete(passwort):
    """(0 bis 3, Text): eine grobe Einschätzung. 0 reicht nicht."""
    p = passwort.strip()
    klein = p.lower()
    if len(p) < 8:
        return 0, "Zu kurz. Nimm mindestens 8 Zeichen." if p else ""
    if len(set(klein)) < 5 or any(klein.startswith(w) and len(p) < len(w) + 5 for w in ("passwor", "password", "12345", "qwert", "geheim", "hallo", "schatz", "abc123")) \
            or klein in "abcdefghijklmnopqrstuvwxyz" or klein in "01234567890123456789":
        return 0, "Das errät jeder schnell. Nimm etwas anderes."
    if len(p) >= 20 or len({w for w in klein.split() if len(w) > 2}) >= 4:
        return 3, "Sehr gut."
    arten = sum(bool(re.search(m, p)) for m in (r"[a-zß-öø-ÿ]", r"[A-ZÀ-ÖØ-Þ]", r"\d", r"[^\w\s]"))
    if len(p) >= 14 or len(p) >= 11 and arten >= 3:
        return 2, "Gut."
    return 1, "Geht. Länger ist besser: Mehrere Wörter hintereinander merkst du dir leicht."


# Art -> (Überschrift, was der Schlüssel öffnet, wie es geht)
ARTEN = {
    "fach": ("Geheimfach", "das Geheimfach", ["Rastona öffnen und „Verschlüsseln“ starten.", "Beim Geheimfach auf „Öffnen“ klicken, dann auf „Passwort vergessen?“.", "Diesen Schlüssel eintippen und ein neues Passwort wählen."]),
    "laufwerk": ("Laufwerk", "das Laufwerk", ["Laufwerk anstecken.", "Wo der Rechner nach dem Passwort fragt, diesen Schlüssel eintippen: große Buchstaben, ohne Striche.", "Neues Passwort: In Rastona „Verschlüsseln“ starten und beim Laufwerk „Passwort ändern“ wählen."]),
    "rechner": ("Dieser Rechner", "die Festplatte des Rechners", ["Rechner einschalten.", "Wo er nach dem Passwort für die Festplatte fragt, diesen Schlüssel eintippen: große Buchstaben, ohne Striche."]),
    "backup": ("Backup", "das Backup", ["Rastona öffnen und „Backup“ starten.", "Wo nach dem Passwort gefragt wird, diesen Schlüssel eintippen."]),
}


def zettel(name, schluessel, art="fach", ort="", hilfe=""):
    """Der Zettel als HTML, für Druck und PDF. hilfe: Befehl für den Fall, dass es Rastona nicht mehr gibt."""
    kopf, was, schritte = ARTEN[art]
    g, e = gruppen(schluessel), html.escape
    zellen = "".join("<tr>" + "".join(f'<td align="center" style="padding:7px 13px"><font size="1" color="#777777">{i + 1}</font><br>'
                                      f'<span style="font-family:DejaVu Sans Mono,monospace;font-size:21pt;font-weight:bold">{g[i]}</span></td>' for i in r) + "</tr>" for r in (range(4), range(4, 8)))
    return (f'<html><body style="font-family:DejaVu Sans,sans-serif;font-size:11pt;color:#111111"><h1>Rettungszettel</h1>'
            f'<p style="font-size:14pt"><b>{kopf}: {e(name)}</b><br><font size="2" color="#555555">{date.today():%d.%m.%Y}{" · " + e(ort) if ort else ""}</font></p>'
            f'<p>Mit diesem Schlüssel lässt sich {was} öffnen, wenn das Passwort vergessen ist.</p>'
            f'<table border="1" cellspacing="0" style="border-collapse:collapse;border-color:#999999">{zellen}</table>'
            f'<h3>So geht es</h3><ol>{"".join(f"<li>{e(s)}</li>" for s in schritte)}</ol>'
            '<h3>Gut aufheben</h3><ul><li>Lege den Zettel zu wichtigen Papieren wie dem Ausweis, nicht neben den Rechner.</li>'
            '<li>Wer den Zettel hat, kommt an die Daten. Zeige ihn niemandem, dem du nicht vertraust.</li>'
            '<li>Sind Passwort und Zettel beide weg, sind die Daten für immer weg. Auch Rastona kann dann nicht helfen.</li></ul>'
            + (f'<h3>Falls es Rastona nicht mehr gibt</h3><p><font size="2">{e(hilfe)}</font></p>' if hilfe else "") + "</body></html>")


def als_pdf(text, datei):
    """Schreibt den Zettel als PDF; nur für das eigene Konto lesbar. Braucht eine laufende QGuiApplication."""
    import os

    from PyQt6.QtCore import QMarginsF
    from PyQt6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
    nr = os.open(datei, os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        try:
            os.fchmod(nr, 0o600)        # Eine ältere Datei gleichen Namens behielte sonst ihre Rechte.
        except OSError:
            pass                        # USB-Sticks kennen keine Rechte.
        os.ftruncate(nr, 0)
    finally:
        os.close(nr)
    s = QPdfWriter(str(datei))
    s.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(20, 18, 20, 18), QPageLayout.Unit.Millimeter))
    s.setTitle("Rettungszettel")
    d = QTextDocument()
    d.setHtml(text)
    d.print(s)
    del s       # schließt die Datei
    if not Path(datei).stat().st_size:
        raise OSError(0, "Der Zettel ließ sich nicht schreiben")
