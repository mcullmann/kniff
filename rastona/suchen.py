"""Hilfe für die Suche: Aktionen, die man mit Worten findet, und Nachsicht bei Tippfehlern."""
import difflib
import re

from .programme import einfach, passt

# (Aktion, Name, Bild, weitere Suchwörter)
AKTIONEN = (
    ("ausschalten", "Ausschalten, neu starten oder abmelden", "system-shutdown", "herunterfahren aus shutdown reboot neustart beenden abmelden ruhezustand energie"),
    ("sperren", "Bildschirm sperren", "system-lock-screen", "abschließen lock weggehen"),
    ("foto", "Bildschirmfoto", "applets-screenshooter", "screenshot aufnahme druck"),
    ("ausschnitt", "Bildschirmfoto von einem Bereich", "applets-screenshooter", "screenshot snipping ausschneiden"),
    ("bemalen", "Bildschirmfoto machen und bemalen", "applets-screenshooter", "screenshot malen zeichnen pfeil markieren beschriften textmarker schwärzen"),
    ("schirmmalen", "Auf dem Bildschirm malen", "applets-screenshooter", "zeichnen erklären vorführen zeigen präsentation beamer tafel whiteboard stift"),
    ("skins", "Skin wählen und anpassen", "preferences-desktop-theme", "aussehen design farbe thema theme"),
    ("bildschirme", "Zweiter Bildschirm oder Beamer", "video-display", "monitor projektor anschließen"),
    ("aufgaben", "Laufende Programme beenden", "utilities-system-monitor", "taskmanager task manager hängt prozesse systemüberwachung"),
    ("zeichen", "Smileys und Zeichen", "face-smile", "emoji emojis symbole sonderzeichen"),
    ("spielmodus", "Spielmodus an und aus", "applications-games", "spiele spielen gaming game mode zocken fps leistung schnell ruckelt"),
    ("karte", "Tastaturkarte", "input-keyboard", "tasten shortcuts tastenkürzel hilfe"),
    ("faecher-zu", "Alle Geheimfächer schließen", "system-lock-screen", "verschlüsselt abschließen"),
    ("setups", "Setups: alles auf einmal öffnen", "view-grid", "sitzung speichern wiederherstellen profil arbeitsplatz arbeitsfläche fenster merken layout"),
    ("lupe", "Lupe", "zoom-in", "vergrößern größer sehen zoom bildschirmlupe leichter bedienen"),
    ("sprachsteuerung", "Mit dem Rechner sprechen", "audio-input-microphone", "sprachsteuerung sprechen reden befehl stimme mikrofon skydive siri alexa leichter bedienen"),
    ("ki-einfach", "Text in leichter Sprache", "accessories-text-editor", "einfach erklären leichte sprache brief amt ki verstehen"),
    ("ki-bild", "Was ist auf dem Bild?", "image-x-generic", "bild beschreiben foto ansehen ki blind"),
    ("vorlesen", "Markierten Text vorlesen", "preferences-desktop-accessibility", "vorlesen sprechen stimme hören leichter bedienen"),
    ("vorleser", "Bildschirm vorlesen an und aus", "preferences-desktop-accessibility", "blind screenreader orca sprachausgabe stimme leichter bedienen"),
    ("bildtastatur", "Tastatur auf dem Bildschirm", "input-keyboard", "bildschirmtastatur tippen finger touch leichter bedienen"),
    ("lineal", "Leselineal", "accessories-text-editor", "lesen zeile streifen legasthenie leichter bedienen"),
    ("verweilen", "Klicken durch Stillhalten", "input-mouse", "verweilklick maus leichter bedienen"),
    ("einstellungen-hilfe", "Leichter bedienen: Was fällt dir schwer?", "preferences-desktop-accessibility", "bedienungshilfen barrierefrei behinderung sehen hören ich sehe höre kann schlecht nichts eingabehilfe brille"),
    ("tricks", "Trick-Sammlung", "help-contents", "tipps hilfe lernen"),
    ("kurs-ki", "KI-Führerschein", "help-contents", "kurs ki betrug führerschein lernen üben fälschung stimme enkeltrick phishing mich legt keiner rein erste schritte"),
    ("kurs-netz", "Sicher im Internet", "help-contents", "kurs internet betrug lernen üben passwort phishing internetführerschein erste schritte"),
    ("kurs-erfolge", "Meine Sterne und Abzeichen", "help-contents", "urkunde kurs lernen führerschein erste schritte"),
    ("kurs-anleitungen", "Anleitungen", "help-contents", "hilfe lernen erklärung so geht es erste schritte"),
    ("neues", "Neu in Rastona", "help-about", "neuerungen änderungen changelog update fassung version was ist neu"),
)


def aktionen(text):
    worte = einfach(text).split()
    aus = []
    for aktion, name, bild, mehr in AKTIONEN:
        n, alles = einfach(name), einfach(f"{name} {mehr}")
        if worte and all(re.search(r"\b" + re.escape(w), alles) for w in worte):
            aus.append((0 if n.startswith(worte[0]) else 1, {"id": "tue:" + aktion, "name": name, "text": "Rastona", "bild": bild}))
    return [z for _, z in sorted(aus, key=lambda t: t[0])]


def beste(text, funde):
    """Was am besten zum Namen passt, steht oben, ob Programm oder Einstellung. Bei Gleichstand bleibt die Reihenfolge."""
    worte = einfach(text).split()
    return sorted(funde, key=lambda z: rang(z, worte[0])) if worte else funde


def rang(z, wort):
    if z["id"] == "tue:sperren":        # „bild“ meint ein Bild oder den Bildschirm, nie das Sperren
        return passt("sperren", wort) or 0
    if ":" in z["id"]:
        return passt(einfach(z["name"]), wort)
    return min(passt(einfach(z["name"]), wort), 1)      # Ein Programm, das nur über seine Stichworte passt, geht Einstellungen trotzdem vor.


def wortschatz(*texte):
    return sorted({w for t in texte for w in re.findall(r"\w{4,}", einfach(t))} | {w for a in AKTIONEN for w in re.findall(r"\w{4,}", einfach(a[1] + " " + a[3]))})


def berichtigt(text, schatz):
    """Der Suchtext mit den ähnlichsten bekannten Wörtern, oder leer, wenn keines nah genug ist."""
    aus = []
    for w in einfach(text).split():
        if len(w) < 4 or any(v.startswith(w) for v in schatz):
            aus.append(w)
            continue
        bestes, wert = "", .74
        for v in schatz:
            for kandidat in {v, v[:len(w)], v[:len(w) + 1]}:
                m = difflib.SequenceMatcher(None, w, kandidat)
                if m.real_quick_ratio() > wert and m.quick_ratio() > wert and (r := m.ratio()) > wert:
                    bestes, wert = kandidat, r
        if not bestes:
            return ""
        aus.append(bestes)
    neu = " ".join(aus)
    return neu if neu != einfach(text).strip() else ""
