"""Welche Taste was tut: Vorgaben, eigene Belegung und der Katalog aller Aktionen.

Gemerkt wird nur die Abweichung: {"Win+b": "start:firefox", "Win+q": ""}; leer heißt, die Vorgabe ist frei.
Hier steht nichts, was Bildschirm oder Qt braucht.
"""
import re

VORGABE = {
    "Win+Left": "links", "Win+Right": "rechts", "Win+Up": "oben", "Win+Down": "unten",
    "Win+q": "obenlinks", "Win+w": "obenrechts", "Win+a": "untenlinks", "Win+s": "untenrechts",
    "Win+z": "zwei-vier", "Win+d": "schreibtisch", "Win+v": "ablage", "Win+k": "karte", "Win+y": "skins",
    "Win+space": "befehle", "Win+n": "schnell", "Win+u": "setups", "Win+c": "zeit", "Win+f": "spielmodus", "Win+l": "sperren", "Win+e": "dateien", "Win+r": "befehle", "Win+i": "einstellungen",
    "Win+p": "bildschirme", "Win+Tab": "ueberblick", "Win+asciicircum": "schublade", "Win+Umschalt+asciicircum": "schubladenwahl",
    "Win+g": "stapeln", "Win+Umschalt+g": "entstapeln", "Win+Next": "reiter-vor", "Win+Prior": "reiter-zurueck",
    "Win+h": "diktieren", "Win+Umschalt+space": "sprachsteuerung", "Win+Umschalt+e": "ki-einfach", "Win+Umschalt+b": "ki-bild", "Win+Umschalt+r": "film", "Win+Umschalt+t": "text", "Win+Umschalt+w": "randwidgets",
    "Win+Strg+Left": "flaeche-zurueck", "Win+Strg+Right": "flaeche-vor",
    "Win+Umschalt+Left": "tausche-links", "Win+Umschalt+Right": "tausche-rechts",
    "Win+Umschalt+Up": "tausche-oben", "Win+Umschalt+Down": "tausche-unten",
    "Win+o": "ordnen", "Win+Umschalt+o": "fenster-lose",
    "Win+Alt+Left": "zu-links", "Win+Alt+Right": "zu-rechts", "Win+Alt+Up": "zu-oben", "Win+Alt+Down": "zu-unten",
    "Win+Umschalt+s": "ausschnitt", "Win+Umschalt+m": "bemalen", "Win+Umschalt+p": "schirmmalen", "Print": "foto", "Strg+Alt+Delete": "ausschalten", "Strg+Alt+t": "terminal", "Win+t": "terminal",
    "Win+j": "ki-start", "Win+Umschalt+f": "ki-frage", "Win+Umschalt+j": "ki", "Win+Escape": "ki-aus",
    "XF86AudioRaiseVolume": "lauter", "XF86AudioLowerVolume": "leiser", "XF86AudioMute": "stumm", "XF86AudioPlay": "medien-PlayPause",
    "XF86AudioNext": "medien-Next", "XF86AudioPrev": "medien-Previous", "XF86MonBrightnessUp": "heller", "XF86MonBrightnessDown": "dunkler",
    "XF86PowerOff": "netztaste",
    "Win+period": "zeichen", "Win+x": "schnellmenue", "Win+m": "schreibtisch", "Win+plus": "lupe", "Win+minus": "lupe-kleiner", "Win+Umschalt+h": "vorlesen", "Win+Strg+Return": "vorleser", "Win+Strg+o": "bildtastatur", "Win+Strg+l": "untertitel", "Win+Strg+u": "einstellungen-hilfe", "Strg+Umschalt+Escape": "aufgaben",
}
VORGABE |= {f"Win+{i}": f"programm-{i}" for i in range(1, 10)} | {f"Win+Strg+{i}": f"server-{i}" for i in range(1, 10)} | {f"Win+Alt+{i}": f"einfuegen-{i}" for i in range(1, 10)}

# Alles, was sich auf Tasten, Ecken, Mausknöpfe und Ereignisse legen lässt.
AKTIONEN = [
    ("Fenster ordnen", [
        ("links", "Fenster nach links"), ("rechts", "Fenster nach rechts"), ("oben", "Fenster größer"), ("unten", "Fenster kleiner"),
        ("obenlinks", "Fenster nach oben links"), ("obenrechts", "Fenster nach oben rechts"),
        ("untenlinks", "Fenster nach unten links"), ("untenrechts", "Fenster nach unten rechts"),
        ("drittel-links", "Linkes Drittel"), ("drittel-mitte", "Mittleres Drittel"), ("drittel-rechts", "Rechtes Drittel"),
        ("zweidrittel-links", "Zwei Drittel links"), ("zweidrittel-rechts", "Zwei Drittel rechts"), ("fenster-mitte", "Fenster in die Mitte"),
        ("zwei-vier", "1, 2 oder 4 Fenster zeigen"), ("tausche-links", "Mit linkem Fenster tauschen"), ("tausche-rechts", "Mit rechtem Fenster tauschen"),
        ("tausche-oben", "Mit oberem Fenster tauschen"), ("tausche-unten", "Mit unterem Fenster tauschen"),
        ("ordnen", "Fenster ordnen sich selbst: an und aus"), ("fenster-lose", "Fenster vom Ordnen ausnehmen"),
        ("platz-mehr", "Beim Ordnen: mehr Platz für das Fenster"), ("platz-weniger", "Beim Ordnen: weniger Platz für das Fenster"),
        ("stapeln", "Fenster stapeln"), ("entstapeln", "Fenster vom Stapel nehmen"), ("reiter-vor", "Im Stapel weiterblättern"), ("reiter-zurueck", "Im Stapel zurückblättern")]),
    ("Fenster", [
        ("fenster-zu", "Fenster schließen"), ("fenster-klein", "Fenster in die Leiste legen"), ("fenster-vollbild", "Vollbild an und aus"),
        ("fenster-vorn", "Fenster immer vorn halten"), ("fenster-ueberall", "Fenster auf allen Arbeitsflächen zeigen"),
        ("fenster-rollen", "Fenster einrollen"), ("fenster-rahmen", "Fensterrahmen aus und an"), ("fenster-schirm", "Fenster auf den nächsten Bildschirm"),
        ("fenster-abschiessen", "Hängendes Programm beenden"),
        ("naechstes", "Zum vorigen Fenster"), ("zu-links", "Zum linken Fenster"), ("zu-rechts", "Zum rechten Fenster"),
        ("zu-oben", "Zum oberen Fenster"), ("zu-unten", "Zum unteren Fenster"), ("ueberblick", "Alle Fenster sehen"), ("schreibtisch", "Schreibtisch zeigen"),
        ("schublade", "Schublade auf und zu"), ("schubladenwahl", "Schublade neu füllen")]),
    ("Arbeitsflächen", [("flaeche-vor", "Nächste Arbeitsfläche"), ("flaeche-zurueck", "Vorige Arbeitsfläche")]
        + [(f"flaeche-{i}", f"Zur Arbeitsfläche {i}") for i in range(1, 10)] + [(f"bringe-{i}", f"Fenster auf Arbeitsfläche {i} legen") for i in range(1, 10)]),
    ("Öffnen", [
        ("start", "Startmenü"), ("befehle", "Befehlsfeld"), ("ablage", "Zwischenablage"), ("schnell", "Schnell einstellen"), ("zeit", "Kalender und Widgets"), ("randwidgets", "Widgets am Rand verstecken und zeigen"),
        ("dateien", "Dateien"), ("terminal", "Terminal"), ("skins", "Skins"), ("setups", "Setups: alles auf einmal öffnen"), ("setup-zurueck", "Setup: zurück zum Stand davor"), ("karte", "Tastaturkarte"), ("tricks", "Trick-Sammlung"), ("neues", "Neu in Rastona"), ("rundgang", "Rundgang"), ("erste-schritte", "Erste Schritte am Computer"), ("zeichen", "Smileys und Zeichen"),
        ("schnellmenue", "Schnellmenü neben dem Startknopf"), ("fresser", "Fresser: Was füllt den Rechner?"), ("verschluesseln", "Verschlüsseln und Geheimfächer"), ("handy", "Handy verbinden"), ("fehlersuche", "Fehlersuche: Was klappt nicht?"), ("backup", "Backup: sichern und zurückholen"), ("qr", "Kopiertes als QR-Code zeigen"), ("hintergrundbild", "Hintergrundbild wählen"),
        ("einstellungen", "Einstellungen"), ("einstellungen-bildschirm", "Einstellungen: Bildschirme"), ("einstellungen-bluetooth", "Einstellungen: Bluetooth"),
        ("einstellungen-ton", "Einstellungen: Ton"), ("bildschirme", "Bildschirme umschalten"), ("ki-start", "KI-Helfer starten"), ("ki-frage", "KI zu markiertem Text fragen"), ("ki-einfach", "KI: Text in leichter Sprache"), ("ki-bild", "KI: Was ist auf dem Bild?"), ("ki", "Was darf die KI?")]
        + [(f"programm-{i}", f"Programm {i} der Leiste") for i in range(1, 10)] + [(f"server-{i}", f"Server {i}") for i in range(1, 10)] + [(f"einfuegen-{i}", f"Platz {i} der Zwischenablage einfügen") for i in range(1, 10)]),
    ("Leichter bedienen", [
        ("sprachsteuerung", "Mit dem Rechner sprechen"), ("zuhoeren", "Immer zuhören an und aus"),
        ("lupe", "Lupe: an und größer"), ("lupe-kleiner", "Lupe: kleiner und aus"), ("vorlesen", "Markierten Text vorlesen, noch einmal: aufhören"), ("vorleser", "Bildschirm vorlesen an und aus"),
        ("bildtastatur", "Tastatur auf dem Bildschirm"), ("lineal", "Leselineal"), ("verweilen", "Klicken durch Stillhalten"), ("untertitel", "Live-Untertitel an und aus"), ("ruhigehand", "Ruhige Hand an und aus"), ("eintaste", "Eine Taste genügt: an und aus"), ("einstellungen-hilfe", "Einstellungen: Leichter bedienen")]),
    ("Aufnehmen", [
        ("foto", "Bildschirmfoto"), ("ausschnitt", "Bildschirmfoto von einem Bereich"), ("bemalen", "Bildschirmfoto machen und bemalen"), ("schirmmalen", "Auf dem Bildschirm malen"), ("fensterfoto", "Bildschirmfoto vom Fenster"),
        ("text", "Text aus einem Bild kopieren"), ("film", "Bildschirm aufnehmen, noch einmal: beenden"),
        ("film-schirm", "Ganzen Bildschirm sofort aufnehmen"), ("film-fenster", "Fenster sofort aufnehmen"), ("film-bereich", "Bereich aufnehmen"),
        ("farbe", "Farbe vom Bildschirm kopieren"), ("diktieren", "Diktieren")]),
    ("Ton und Licht", [
        ("lauter", "Lauter"), ("leiser", "Leiser"), ("stumm", "Ton aus und an"), ("mikrofon", "Mikrofon aus und an"),
        ("medien-PlayPause", "Musik anhalten und weiter"), ("medien-Next", "Nächstes Lied"), ("medien-Previous", "Voriges Lied"),
        ("heller", "Bildschirm heller"), ("dunkler", "Bildschirm dunkler"), ("nachtlicht", "Nachtlicht aus und an")]),
    ("Rechner", [
        ("sperren", "Sperren"), ("ausschalten", "Ausschalten, Abmelden …"), ("schlafen", "Schlafen"), ("faecher-zu", "Alle Geheimfächer schließen"), ("nicht-stoeren", "Nicht stören aus und an"),
        ("wach", "Wach bleiben aus und an"), ("spielmodus", "Spielmodus an und aus"), ("spiel-an", "Spielmodus einschalten"), ("spiel-aus", "Spielmodus ausschalten"), ("netztaste", "Einschaltknopf"), ("aufgaben", "Laufende Programme beenden"), ("neustart", "Rastona neu laden"), ("ki-aus", "KI sofort ausschalten")]),
]
NAMEN = {k: n for _, l in AKTIONEN for k, n in l}
EIGENE = ("befehl:", "start:")      # Befehl für die Shell, Kennung eines Programms

MODS = ("Win", "Strg", "Alt", "Umschalt")
SCHRIFT = {"Win": "Win", "Strg": "Strg", "Alt": "Alt", "Umschalt": "Umschalt", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓", "space": "Leertaste", "asciicircum": "^", "Next": "Bild ab", "Prior": "Bild auf",
           "Return": "Eingabe", "Escape": "Esc", "BackSpace": "Rücktaste", "Delete": "Entf", "Insert": "Einfg", "Home": "Pos1", "End": "Ende", "Print": "Druck",
           "udiaeresis": "Ü", "odiaeresis": "Ö", "adiaeresis": "Ä", "ssharp": "ß", "plus": "+", "minus": "-", "comma": ",", "period": ".", "numbersign": "#",
           "less": "<", "acute": "´", "dead_acute": "´", "Menu": "Menü", "Pause": "Pause",
           "XF86AudioRaiseVolume": "Lauter", "XF86AudioLowerVolume": "Leiser", "XF86AudioMute": "Stumm", "XF86AudioMicMute": "Mikrofon aus", "XF86AudioPlay": "Wiedergabe",
           "XF86AudioNext": "Nächstes Lied", "XF86AudioPrev": "Voriges Lied", "XF86MonBrightnessUp": "Heller", "XF86MonBrightnessDown": "Dunkler", "XF86PowerOff": "Einschaltknopf"}
OHNE_ZUSATZ = re.compile(r"F([1-9]|1\d|2[0-4])|XF86\w+|Print|Pause|Menu|Scroll_Lock")
FEST = {"Alt+F4": "schließt immer das Fenster", "Alt+Tab": "wechselt immer das Fenster", "Alt+Umschalt+Tab": "wechselt immer das Fenster", "Alt+space": "öffnet immer das Fenstermenü"}


def pruefe_kombi(k):
    """Bringt eine Tastenkombination in die übliche Schreibweise oder meldet einen ValueError."""
    if not isinstance(k, str):
        raise ValueError("Das ist keine Tastenkombination")
    *mods, taste = k.split("+")
    if not re.fullmatch(r"\w+", taste) or taste in MODS or not set(mods) <= set(MODS) or len(set(mods)) < len(mods):
        raise ValueError(f"Diese Tasten kennt Rastona nicht: {k}")
    if len(taste) == 1:
        taste = taste.lower()
    if not set(mods) - {"Umschalt"} and not OHNE_ZUSATZ.fullmatch(taste):
        raise ValueError("Bitte zusammen mit Win, Strg oder Alt drücken. Sonst fehlt dir die Taste beim Schreiben.")
    k = "+".join([m for m in MODS if m in mods] + [taste])
    if k in FEST:
        raise ValueError(f"{' + '.join(zeige(k))} {FEST[k]}.")
    return k


def ist_programm(k):
    """Hat das die Form der Kennung eines Programms? Dann startet es höchstens, was auf dem Rechner eingerichtet ist."""
    return re.fullmatch(r"\w[\w.@+ -]*", k) is not None


def pruefe_aktion(a):
    """Bekannte Aktion, „befehl:…“, „start:…“ oder leer für „nichts“."""
    while isinstance(a, str) and a.startswith("start:tue:"):       # eine Aktion, als Programm verkleidet
        a = a[10:]
        if a.startswith("befehl:"):
            raise ValueError(f"Diese Aktion gibt es nicht: {a}")
    if isinstance(a, str) and len(a) < 1000 and a.isprintable() and (not a or a in NAMEN or a.startswith(EIGENE) and a.partition(":")[2].strip()):
        return a.removesuffix(".desktop") if a.startswith("start:") else a
    raise ValueError(f"Diese Aktion gibt es nicht: {a}")


def gueltige(eigene):
    aus = {}
    for k, a in eigene.items():
        try:
            aus[pruefe_kombi(k)] = pruefe_aktion(a)
        except ValueError as f:
            print("rastona:", f)
    return aus


def plan(eigene):
    """Die Belegung, wie sie gilt: {Kombination: Aktion}."""
    return {k: a for k, a in (VORGABE | gueltige(eigene)).items() if a}


def abweichung(neu):
    """Was von einer Belegung zu merken ist."""
    return {k: neu.get(k, "") for k in [*VORGABE, *neu] if neu.get(k, "") != VORGABE.get(k, "")}


def zeige(kombi):
    """„Win+Umschalt+Left“ -> ["Win", "Umschalt", "←"], wie es auf den Tasten steht."""
    *mods, t = kombi.split("+")
    return [SCHRIFT[m] for m in mods] + [SCHRIFT.get(t) or (t.upper() if len(t) == 1 else t.removeprefix("XF86").replace("_", " "))]


def tipptasten(belegung):
    """Für die Lerntipps: Aktion -> Tasten der ersten Kombination, die sie auslöst."""
    aus = {}
    for k, a in belegung.items():
        if a not in aus:
            aus[a] = zeige(k)
    return aus
