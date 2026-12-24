# Hinweise für die Mitarbeit

- Dokumentation auf Deutsch, sachlich formuliert. Texte in der Oberfläche so, dass ein zehnjähriges Kind sie versteht.
- Nur Python-Standardbibliothek und das, was Plasma mitbringt. Neue Abhängigkeiten vorher absprechen.
- Vorgaben müssen ohne Einstellungen genügen. Neue Optionen gehören in `optionen.json`, nicht als Sonderfall in die QML-Dateien, und erscheinen nur unter „Anpassen“.
- Ein Lernhinweis nennt nur Tasten, die wirklich belegt sind (`test/test_skins.py` prüft das).
- Plasma liest gleichnamige Stile nicht neu ein. Angepasste Teile heißen deshalb nach ihrem Inhalt (`kniff-eigen-…`).
- Vor jeder Änderung an Benutzereinstellungen sichern; `./installieren --zurueck` muss den alten Zustand herstellen.
- Vor dem Abschluss: `python3 -m unittest discover test`, danach in einer Plasma-Sitzung ansehen. Ungeprüftes als ungeprüft benennen.
- Keine Passwörter, Tokens oder Anmelde-Links in Dateien.
