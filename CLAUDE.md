# Hinweise für die Mitarbeit

- Dokumentation auf Deutsch, sachlich formuliert. Texte in der Oberfläche so, dass ein zehnjähriges Kind sie versteht.
- Python-Standardbibliothek, PyQt6, python-xlib und PyGObject (für „Terminal“ auch GTK 3 und VTE); dazu die Programme aus `kniff/daten/bausteine.txt`. Neue Abhängigkeiten vorher absprechen und dort für jede Paketverwaltung eintragen, mit Funktion (`kern` oder eine Kennung aus `kniff/daten/funktionen.txt`). Zweck und Folgen des Weglassens gehören in `docs/installation.md`, danach `python3 paket/handbuchtabelle --einsetzen`.
- Umfangreiche feste Listen gehen als JSON-Text an QML (`pyqtProperty(str)`, `JSON.parse`): Qt 6.12 fragt sonst je gelesenem Eintrag erneut nach dem Ganzen.
- Muss mit Qt 6.4 (Linux Mint 22) laufen: keine Eckradien je Ecke, radiale SVG-Verläufe immer mit `cx`, `cy`, `r`.
- Keine Qt-Objekte aus Python mit eigenem Lesegerät (`QBuffer`) an Bildleser geben: Zwei Fäden blockieren sich sonst (`test/test_bilder.py`).
- Vorgaben müssen ohne Einstellungen genügen. Neue Optionen gehören in `kniff/daten/optionen.json` und erscheinen nur unter „Anpassen“; Systemeinstellungen (Win+I) stehen in `kniff/daten/system.json`, gespeichert wird nur die Abweichung von der Vorgabe. In der einfachen Ansicht steht nur, was Laien brauchen: `"fein": true` (Option, Teil, Zeile einer Liste) zeigt etwas nur Experten, `"nur": "akku"` (`deckel`, `touchpad`) nur Rechnern mit diesem Bauteil.
- „Backup“ überschreibt und löscht nichts ohne ausdrückliche Wahl; Änderungen daran mit `KNIFF_GANZ=1` prüfen (`docs/backup.md`).
- Ein Lernhinweis nennt nur Tasten, die wirklich belegt sind (`test/test_kniff.py` prüft das).
- Eine höhere Zahl in `paket/fassung` auf main veröffentlicht: GitHub baut, prüft und verteilt die Fassung an alle Rechner mit der Paketquelle (`docs/updates.md`). Vorher testen, Zahl nur erhöhen, nie zurücksetzen. Das Paket ist für alle gleich; was jemand abgewählt hat, steht in `/etc/kniff`.
- Kniff verändert keine Einstellungen anderer Oberflächen. Eigene Werte liegen im dconf-Profil `kniff`, in `~/.config/kniff` und `~/.cache/kniff`.
- Ein frisches Konto beginnt mit dem Rundgang; in Testsitzungen schließt ihn `kniff tue rundgang-zu` für immer (`test/in_sitzung.py` tut das selbst).
- Was die Dateien schützt, stellt sich im Rundgang mit einer Karte aus `kniff/daten/rundgang.json` vor. Form und Länge prüft `test/test_rundgang.py`.
- Vor dem Abschluss: `python3 -m unittest discover test`, danach `test/in_sitzung.py` in einer Testsitzung. Ungeprüftes als ungeprüft benennen.
- Keine Passwörter, Tokens oder Anmelde-Links in Dateien.
