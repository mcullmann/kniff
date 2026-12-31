# Kurs „Internet“

Der Kurs „Internet“ in „Erste Schritte“ vermittelt Kindern ohne Vorkenntnisse den sicheren Umgang mit Suchmaschinen, Nachrichten, Konten und Mitmenschen im Internet. Dieses Dokument beschreibt Zielgruppe, Aufbau, didaktische Grundsätze, technische Umsetzung, Schutzvorkehrungen der Übungen und Prüfstand.

![Lernkarte des Kurses und drei Übungen](bilder/internetkurs.png)

## 1 Zielgruppe und Voraussetzungen

- Schülerinnen und Schüler ab etwa acht Jahren, die lesen können. Der Kurs „Computer“ (Maus, Tastatur, Fenster) sollte vorausgehen, ist aber nicht erzwungen.
- Der Kurs benötigt keine Internetverbindung und kein Konto bei einem Dienst. Sämtliche Inhalte liegen im Programm.
- Zu bedienen sind alle Übungen mit der Maus oder allein mit der Tastatur (Tab, Pfeiltasten, Eingabe- oder Leertaste; bei Fragen zusätzlich die Tasten A, B und C).

## 2 Aufbau

Der Kurs umfasst 13 Kapitel mit zusammen 54 Seiten. Jedes Kapitel endet mit einem Quiz aus drei oder vier Fragen, das letzte mit einer Prüfung aus zehn Fragen.

| Nr. | Kapitel | Gegenstand | Übungen |
|---|---|---|---|
| 1 | Das Internet verstehen | Urheber von Inhalten, Dauerhaftigkeit, Grundregeln | Quiz |
| 2 | Suchen und finden | Suchbegriffe, Treffer, bezahlte Anzeigen | Werbung in einer Trefferliste finden, Quiz |
| 3 | Stimmt das? | Falschmeldungen, veränderte und erzeugte Bilder, Kettenbriefe | Quiz mit vier Meldungen |
| 4 | Adressen lesen | Aufbau einer Adresse, Bedeutung des Schlosses, Tippfehler-Adressen | Quiz mit Adressen |
| 5 | Starke Passwörter | Länge, Einmaligkeit, Geheimhaltung, Abmelden | Passwort aus Bausteinen, Einordnen, Quiz |
| 6 | Betrug erkennen | Zeitdruck, Geschenke, Abfrage von Daten, Auffälligkeiten | Warnzeichen in E-Mail und Kurznachricht, Quiz |
| 7 | Was verrate ich? | Personenbezogene Angaben, Fotos, Standort, Cookies | Einordnen in öffentlich und privat, Quiz |
| 8 | Fremde im Chat | Unbekannte Gesprächspartner, Anbahnungsversuche | Quiz als Chatverlauf |
| 9 | Fair bleiben | Umgangston, Ausgrenzung, Verhalten als Betroffene und als Zuschauer | Quiz als Klassenchat |
| 10 | Laden, kaufen, Klickfallen | Herunterladen, aufspringende Fenster, Käufe in Spielen, Abonnements | Nachgebaute Seite mit Werbeknöpfen, Quiz |
| 11 | Gut für dich | Endlose Angebote, Pausen, Vergleich mit anderen | Quiz |
| 12 | Hilfe holen | Vorgehen nach einem Vorfall, Ansprechstellen | Quiz |
| 13 | Die große Prüfung | Sieben Merkregeln, Wiederholung aller Kapitel | Prüfung |

Die Hilfsnummer in Kapitel 12 (116 111, Kinder- und Jugendtelefon der „Nummer gegen Kummer“) gilt für Deutschland und steht deshalb nur in der deutschen Fassung. Die sechs Übersetzungen nennen keine Nummer, sondern verweisen auf das kostenlose Kindertelefon des jeweiligen Landes, nach dem in der Schule zu fragen ist.

## 3 Didaktische Grundsätze

1. **Handlungswissen vor Begriffswissen.** Jede Regel ist als Anweisung formuliert („Lies das Stück vor der Endung“). Fachwörter stehen im Wörterbuch und werden im Text durch deutsche Umschreibungen eingeführt.
2. **Kurze Texte.** Ein Text hat höchstens vier Sätze, ein Satz höchstens 18 Wörter. Die Einhaltung prüft `test/test_internetkurs.py`.
3. **Begründung zu jeder Antwort.** Auch eine falsche Antwort erhält eine eigene Begründung. Ein Fehlgriff sperrt nur die gewählte Antwort; die Aufgabe wird danach erneut gestellt. Es gibt keine Zeitvorgabe und keinen Punktabzug.
4. **Entlastung von Schuld.** Texte zu Vorfällen betonen durchgehend, dass das Kind keine Schuld trägt und dass frühes Erzählen das richtige Verhalten ist. Dies folgt der Empfehlung der einschlägigen Präventionsarbeit, die Hemmschwelle zur Meldung niedrig zu halten.
5. **Harmloses neben Verdächtigem.** Nachgebaute Nachrichten enthalten stets auch unauffällige Stellen. Dadurch lässt sich die Übung nicht durch Anklicken aller Stellen lösen, und übermäßiges Misstrauen wird ebenfalls korrigiert.

## 4 Technische Umsetzung

| Bestandteil | Ort |
|---|---|
| Texte, Reihenfolge, Aufgaben | `rastona/daten/internetkurs.json` |
| Zusammenführen mit dem Kurs „Computer“, Sterne, Abzeichen | `rastona/lernstand.py` |
| Übungen | `rastona/qml/anfang/UWahl.qml`, `UFundstellen.qml`, `UEinordnen.qml`, `UPasswort.qml`, `UKlickfalle.qml` |
| Hinweis auf verdeckten Inhalt | `rastona/qml/anfang/Mehrunten.qml` |
| Prüfungen | `test/test_internetkurs.py` |

Die Datei `internetkurs.json` hat die Form von `anfang.json`, ergänzt um den Kopf `kurs`. Kennungen von Kapiteln beginnen mit `netz-`. Eine Seite der Art `uebung` nennt die Übung und übergibt ihr sämtliche weiteren Felder.

| Übung | Felder | Meldet |
|---|---|---|
| `Wahl` | `faelle` [`frage`, wahlweise `lage`, `von` und `sagt`, `schrift`; `antworten` [`text`, `gut`, `weil`]], wahlweise `schild`, `schrift`, `quiz` | `fertig`, `fehler`, `aufgaben` |
| `Fundstellen` | `post`: `art` (`mail`, `chat`, `seite`), `teile` [`form`, `text` oder `titel`, `ort`, `marke`, `faul`, `weil`] | wie oben |
| `Einordnen` | `kaesten` [`id`, `name`, `bild`], `karten` [`text`, `bild`, `ziel`, `weil`] | wie oben |
| `Passwort` | `woerter`, `zahlen`, `zeichen` | wie oben |
| `Klickfalle` | keine; der Inhalt steht in der Übung | wie oben |

`UWahl.qml` mischt die Reihenfolge der Antworten bei jedem Aufruf. Ein Quiz gilt als fehlerfrei, wenn `fehler` am Ende null ist; daran hängt der dritte Stern eines Kapitels.

Neue Textfelder sind in `paket/sprachen` in der Zeile zu `internetkurs.json` einzutragen, da sie sonst nicht übersetzt werden.

## 5 Schutzvorkehrungen der Übungen

- Nachgebaute E-Mails, Kurznachrichten und Seiten sind gezeichnete Flächen innerhalb des Fensters „Erste Schritte“. Sie laden nichts, öffnen keinen Browser und enthalten keine Verweise.
- Jede Nachbildung trägt das Schild „Übung, nicht echt“; erfundene Gesprächsverläufe tragen das Schild „Erfundener Chat zum Üben“ oder „Erfundene Meldungen zum Üben“.
- Alle Adressen enden auf `.beispiel`. Diese Endung existiert im Internet nicht. Namen von Spielen, Läden, Orten und Personen sind erfunden; Namen bestehender Dienste kommen nicht vor.
- Keine Übung enthält ein Eingabefeld. Das Übungspasswort entsteht durch Anklicken vorgegebener Bausteine, sodass ein Kind sein tatsächliches Passwort nicht eingeben kann.
- Die vier Punkte prüft `test/test_internetkurs.py` in der Klasse `NurUebung` bei jedem Lauf.

## 6 Prüfstand

Geprüft in einer Sitzung auf virtuellem Bildschirm (1366 × 768 und 1024 × 768, jeweils auch mit großer Schrift): Kachel und Lernkarte, alle fünf Übungen mit der Maus, `Wahl` zusätzlich mit der Tastatur, Vergabe der Sterne über den gemeinsamen Rahmen.

Ungeprüft: Erprobung mit Kindern, Durchsicht durch Lehrkräfte oder Fachstellen der Medienpädagogik, Bildschirmleser, echte Hardware, Durchsicht der Übersetzungen durch Muttersprachler.
