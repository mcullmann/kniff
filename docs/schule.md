# Rastona in der Schule

Dieses Dokument beschreibt den Lernweg für Personen ohne Computererfahrung, die Belohnungen, das Klassenzimmer für Lehrkräfte sowie dessen Datenhaltung, Schutzwirkung und Prüfstand. Der Kurs „Internet“ ist gesondert dokumentiert: [Kurs „Internet“](internetkurs.md).

![Lernkarte, zwei Übungen, Übersicht der Klasse](bilder/schule.png)

## 1 Zielgruppe und Voraussetzungen

- Lernende, die noch nie an einem Computer gearbeitet haben. Vorausgesetzt wird allein das Lesen.
- Lehrkräfte ohne besondere Computerkenntnisse. Sämtliche Einstellungen sind über die Oberfläche erreichbar.
- Eine Internetverbindung ist nicht erforderlich. Alle Inhalte liegen im Programm.

## 2 Lernweg

Zwei Kurse mit je 13 Kapiteln und ein weiterführender Kurs mit 12 Kapiteln stehen zur Wahl. Die Übersicht stellt sie als nummerierten Weg dar; die Reihenfolge ist empfohlen, jedoch nicht erzwungen.

| Kurs | Kapitel |
|---|---|
| Computer | Maus, Tastatur, Bildschirm, Fenster, Gut arbeiten, Programme, Dateien und Ordner, Schöne Texte, Internet, Sicher bleiben, Aufhören und Hilfe finden, Mit zehn Fingern, So denkt ein Computer |
| Internet | siehe [Kurs „Internet“](internetkurs.md) |
| KI und Betrug | siehe [Kurs „KI und Betrug“](kikurs.md) |

Jedes Kapitel verbindet Erklärungen, Übungen und ein abschließendes Quiz mit drei Fragen. Zu jeder Antwort nennt das Quiz eine Begründung; eine falsche Antwort sperrt nur sich selbst. Der Kurs „Computer“ enthält neben den Übungen an der wirklichen Leiste und an einem wirklichen Fenster folgende Aufgabenformen:

| Aufgabe | Lernziel |
|---|---|
| Reihenfolge herstellen | Ablauf einer Arbeitsstunde vom Anmelden bis zum Abmelden |
| Bild und Wort zuordnen | Bezeichnungen der Geräte |
| Text gestalten | Markieren vor Verändern |
| Kopieren und einfügen | Strg + C und Strg + V |
| Tippen mit zehn Fingern | Zuordnung von Finger und Taste, dargestellt durch Farben |
| Labyrinth | Folge von Befehlen, Fehlersuche, Wiederholung als Vorstufe des Programmierens |

Jede Übung lässt sich auslassen und später nachholen.

## 3 Belohnungen

| Element | Bedingung |
|---|---|
| Erster Stern eines Kapitels | Kapitel bis zum Ende gelesen |
| Zweiter Stern | alle Übungen einschließlich des Quiz gelöst |
| Dritter Stern | Quiz in einem Durchgang ohne Fehler |
| Fünf Stufen | Anteil der erreichten an allen Sternen der Kurse „Computer“ und „Internet“ (0, 15, 40, 70, 100 %) |
| Abzeichen | festgelegte Leistungen, etwa alle Sterne eines Kapitels |
| Urkunde | in jedem Kapitel eines Kurses mindestens zwei Sterne |

Drei Grundsätze liegen der Gestaltung zugrunde. Erstens bestimmt keine Zeitmessung das Ergebnis, da Zeitdruck Anfänger benachteiligt. Zweitens geht Erreichtes nicht verloren; es gibt weder Punktabzug noch Serien, die durch Fehltage abreißen. Drittens findet kein Vergleich unter den Lernenden statt: Eine Rangliste fehlt, und den Stand der anderen sieht nur die Lehrkraft. Sterne und Abzeichen lassen sich abschalten; der Lernstand bleibt davon unberührt.

Stufen und Abzeichen stehen in `rastona/daten/abzeichen.json`. Ihre Berechnung (`rastona/lernstand.py`) leitet sie stets aus den gelösten Übungen ab, sodass kein gesonderter Punktestand abweichen kann.

## 4 Klassenzimmer

Das Klassenzimmer dient dem Fall, dass mehrere Lernende denselben Rechner oder dasselbe Konto benutzen. Eingeschaltet wird es unter „Erste Schritte“ → „Für die Schule“. Danach fragt „Erste Schritte“ bei jedem Öffnen, wer lernt; die Auswahl erfolgt über ein Tier und den Vornamen. Mit „Ich höre auf“ oder dem Schließen des Fensters endet die Zuordnung.

Der Bereich für Lehrkräfte umfasst:

1. **Schüler.** Fortschritt je Kurs, Sterne je Kapitel, Tag der letzten Übung, Urkunde, Entfernen eines Eintrags nach Rückfrage sowie Ausgabe der Übersicht als CSV-Tabelle im Ordner „Dokumente“.
2. **Kapitel freigeben.** Gesperrte Kapitel erscheinen mit einem Schloss und dem Hinweis, dass die Lehrkraft sie später freigibt. Bereits Gelerntes bleibt gespeichert.
3. **Einrichten.** Geheimzahl, Klassenordner, Anzeige der Belohnungen, Ausschalten.

### 4.1 Mehrere Rechner

Wird auf allen Rechnern derselbe Ordner eines Netzlaufwerks gewählt, steht der Lernstand an jedem Platz zur Verfügung. Neue Dateien übernehmen die Gruppen- und Fremdrechte des Ordners; arbeiten Lernende mit eigenen Konten, muss der Ordner für alle beteiligten Konten beschreibbar sein. Arbeitet eine Person an zwei Rechnern zugleich, werden die gelösten Übungen beim Speichern vereinigt.

Verwaltungen legen den Ordner für alle Konten eines Rechners in der Datei `/etc/rastona/schule.json` fest. Die Auswahl in der Oberfläche entfällt dann:

```json
{"ordner": "/srv/klasse-5b"}
```

### 4.2 Gespeicherte Daten

| Datei im Klassenordner | Inhalt |
|---|---|
| `klasse.json` | freigegebene Kapitel, Anzeige der Belohnungen, Prüfwert der Geheimzahl (scrypt mit Zufallswert) |
| `schueler-<Kennung>.json` | Vorname, Tier, gelesene Kapitel, gelöste Übungen, letzter Ort, Tag der letzten Übung |

Der Vorname steht nicht im Dateinamen. Rastona überträgt diese Daten nicht; sie verlassen den Rechner nur über ein selbst gewähltes Netzlaufwerk oder eine selbst erstellte Tabelle. Falsche Antworten werden nicht aufgezeichnet. Da Vornamen in Verbindung mit einer Klasse personenbezogen sind, obliegt die datenschutzrechtliche Einordnung der Schule; ein Spitzname genügt für den Betrieb.

Ausschalten lässt den Ordner unverändert. Ein endgültiges Entfernen erfolgt je Eintrag in der Übersicht oder durch Löschen des Ordners.

### 4.3 Schutzwirkung und Grenzen

- Die Geheimzahl verhindert, dass Lernende den Bereich für Lehrkräfte beiläufig öffnen. Sie ist **kein Zugriffsschutz**: Wer Dateien des Klassenordners lesen und schreiben darf, kann sie außerhalb von „Erste Schritte“ einsehen und ändern.
- Eine vergessene Geheimzahl lässt sich nicht anzeigen. Wer Zugriff auf den Ordner hat, entfernt in `klasse.json` den Eintrag `pin`.
- Die Auswahl des Schülers ist nicht durch ein Passwort gesichert. Der Lernstand eignet sich daher nicht als Leistungsnachweis.
- Je Ordner sind höchstens 400 Lernende vorgesehen.
- Ist das Netzlaufwerk nicht erreichbar, bleibt die Oberfläche bedienbar und meldet den Fehler; Fortschritte dieser Zeit werden nicht gespeichert.

## 5 Prüfstand

- `test/test_lernstand.py`: Lösbarkeit der Labyrinthe, Sterne, Stufen, Abzeichen, Vereinigung zweier Stände, beschädigte und fremde Dateien, Dateirechte, Geheimzahl, Tabelle.
- `test/test_anfang.py`: Form und Satzlänge aller Texte, Anleitungen, Speichern.
- `test/in_sitzung.py`, Proben `erste_schritte`, `klassenzimmer`, `internetkurs` und `kikurs`: Ablauf in einer Testsitzung allein mit der Tastatur.
- Betrachtet wurden die Ansichten auf virtuellen Bildschirmen mit 1024 × 768 und 1366 × 768 Bildpunkten, hellem und dunklem Skin sowie großer Schrift.

Nicht geprüft sind der Einsatz mit wirklichen Schülerinnen und Schülern, ein tatsächliches Netzlaufwerk mit mehreren Rechnern, der Ausdruck der Urkunde auf einem Drucker sowie die Bedienung mit einem Vorleseprogramm.
