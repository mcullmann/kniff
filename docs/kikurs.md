# Kurs „KI und Betrug“ (KI-Führerschein)

Der Kurs „KI und Betrug“ in „Erste Schritte“ behandelt Täuschungen, die auch aufmerksame Personen nicht ohne Weiteres erkennen, sowie den sicheren Umgang mit KI-Helfern. Er schließt mit dem KI-Führerschein ab. Dieses Dokument beschreibt Zielgruppe, Aufbau, didaktische Grundsätze, technische Umsetzung, Quellen und Prüfstand.

![Lernkarte des Kurses und drei Übungen](bilder/kikurs.png)

## 1 Zielgruppe und Voraussetzungen

- Jugendliche und Erwachsene, die das Internet täglich nutzen und sich für erfahren halten. Die Kachel auf der Startseite heißt „KI-Führerschein“ und fragt „Dich legt keiner rein?“. Unter demselben Namen findet ihn die Suche im Startmenü (`rastona tue kurs-ki`).
- Der Kurs „Internet“ vermittelt die Grundlagen. Er wird empfohlen, aber nicht vorausgesetzt.
- Eine Internetverbindung, ein Konto oder ein KI-Dienst sind nicht erforderlich. Sämtliche Inhalte liegen im Programm.
- Alle Übungen sind mit der Maus oder allein mit der Tastatur zu bedienen.

## 2 Aufbau

Der Kurs umfasst 12 Kapitel mit zusammen 51 Seiten. Jedes Kapitel endet mit einem Quiz aus drei oder vier Fragen, das letzte mit einer Prüfung aus zehn Fragen.

| Nr. | Kapitel | Gegenstand | Übungen |
|---|---|---|---|
| 1 | Mich legt keiner rein | Veraltete Erkennungsregeln, Leitsatz „Wechsle den Weg“ | Quiz |
| 2 | Die Stimme am Telefon | Nachgemachte Stimmen, gefälschte Rufnummern, Codewort der Familie | Zwei Gesprächsmitschriften, Quiz |
| 3 | Perfekte Post | Fehlerfreie E-Mails aus übernommenen Postfächern, geänderte Kontonummern, Aufträge der angeblichen Leitung | E-Mail und Chat, Quiz |
| 4 | Gesichter, die es nicht gibt | Erzeugte Videos, Videoanrufe, Erpressung mit erzeugten Bildern | Videobeitrag, Einordnen, Quiz |
| 5 | Wenn die KI irrt | Erfundene Auskünfte und Quellen, falsche Hilfsnummern | KI-Gespräch, Einordnen, Quiz |
| 6 | Was du der KI verrätst | Personenbezogene Angaben, nachgemachte KI-Programme, Erweiterungen des Browsers | Einordnen, Quiz |
| 7 | KI, die selbst klickt | Untergeschobene Befehle, Freigaben, Trennung von Konten | Seite mit verborgenem Text, Einordnen, Quiz |
| 8 | Codes, QR und Kopieren | Gekoppelte Geräte, überklebte QR-Codes, eingefügte Befehle, Flut von Freigaben | Einladung und Seite, Quiz |
| 9 | Geld, Liebe, Schnäppchen | Langfristig angelegter Betrug, Scheinläden, zweiter Betrug nach dem ersten | Verkaufsgespräch, Einordnen, Quiz |
| 10 | Echt oder Falle? | Echte Nachrichten, Unklares und Fallen | Einordnen in drei Kästen, Quiz |
| 11 | Wenn es passiert ist | Reihenfolge der Sofortmaßnahmen | Reihenfolge herstellen, Quiz |
| 12 | Der KI-Führerschein | Fünf Gewohnheiten, Wiederholung | Prüfung |

Der Sperr-Notruf 116 116 in Kapitel 11 gilt für Deutschland und steht nur in der deutschen Fassung. Die sechs Übersetzungen empfehlen stattdessen, die Notfallnummer der eigenen Bank vorab zu notieren.

## 3 Didaktische Grundsätze

1. **Verfahren statt Merkmal.** Rechtschreibfehler, Rufnummer, Stimme und Bild sind keine verlässlichen Kennzeichen mehr. Der Kurs lehrt daher ein Vorgehen, das nicht vom Erkennen der Fälschung abhängt: unterbrechen, den Weg wechseln, an einer bekannten Stelle nachfragen.
2. **Plausible falsche Antworten.** Falsche Antworten beschreiben Verhalten, das vernünftig klingt. Der Test verlangt zudem, dass die richtige Antwort in weniger als 60 % der Fragen die längste ist, damit ihre Länge sie nicht verrät.
3. **Auch Echtes kommt vor.** Kapitel 10 und Fragen in der Prüfung enthalten zutreffende Nachrichten. Ein Kurs, in dem jede Nachricht eine Falle ist, würde berechtigte Warnungen entwerten.
4. **Keine Anleitung zur Tat.** Der Kurs zeigt die Wirkung beim Opfer. Werkzeuge, Bezugsquellen und Herstellung von Fälschungen nennt er nicht.
5. **Entlastung von Schuld.** Betroffene tragen keine Schuld; frühes Mitteilen gilt als richtiges Verhalten.

Satzlängen, Begründungen und Schutzvorkehrungen entsprechen dem [Kurs „Internet“](internetkurs.md) (Abschnitte 3 und 5).

## 4 Technische Umsetzung

| Bestandteil | Ort |
|---|---|
| Texte, Reihenfolge, Aufgaben | `rastona/daten/kikurs.json` |
| Zusammenführen der Kurse, Sterne, Stufen | `rastona/lernstand.py` |
| Übungen | `UWahl.qml`, `UFundstellen.qml`, `UEinordnen.qml`, `UAblauf.qml` in `rastona/qml/anfang/` |
| Prüfungen | `test/test_kikurs.py`, Probe `kikurs` in `test/in_sitzung.py` |

Die Form der Datei entspricht `internetkurs.json`; Kennungen von Kapiteln beginnen mit `ki-`. Der Kopf enthält zusätzlich `"zugabe": true`. Ein so gekennzeichneter Kurs zählt nicht für die Stufen, damit sein Hinzukommen niemandem eine bereits erreichte Stufe entzieht. Er wird zudem auf der Lernkarte nicht als nächster Kurs vorgeschlagen, da er sich nicht an Anfänger richtet. Sterne, Abzeichen und Urkunde gelten unverändert.

`UFundstellen.qml` wertet bei jeder Art von Nachricht das Feld `post.kopf` aus, etwa „Mitschrift eines Anrufs“.

## 5 Quellen und Grenzen der Aussagen

Die dargestellten Maschen beruhen auf öffentlich zugänglichen Beschreibungen, abgerufen am 1. Januar 2027: Verbraucherzentrale Brandenburg zu Schockanrufen mit nachgemachten Stimmen, Guardio („Scamlexity“) zu KI-Browsern, die in Scheinläden einkaufen und verborgenen Anweisungen folgen, sowie Malwarebytes zum Missbrauch von Gerätecodes bei der Anmeldung. Die übrigen Maschen wurden nur anhand von Suchergebnissen abgeglichen. Betrugsformen ändern sich; eine Durchsicht der Inhalte ist daher regelmäßig erforderlich.

Der Kurs ersetzt keine Rechts- oder Schadensberatung.

## 6 Prüfstand

Geprüft in einer Testsitzung auf virtuellem Bildschirm:

- Alle 51 Seiten in deutscher Fassung bei 1366 × 768 Bildpunkten betrachtet, bei Fragen jeweils die erste Frage; Start, Lernkarte, Einordnen, Prüfung und sechs weitere Seiten zusätzlich bei 1024 × 768 mit großer Schrift.
- Alle 29 Übungen gelöst, davon 28 mit der Tastatur und das Herstellen der Reihenfolge mit der Maus.
- Jede der sechs Übersetzungen gestartet und an drei Seiten betrachtet.
- Form, Satzlängen, Schutzvorkehrungen und Verteilung der Antwortlängen: `test/test_kikurs.py`.

Ungeprüft: fachliche Durchsicht durch Verbraucherschutz, Polizei oder Banken, Erprobung mit der Zielgruppe, Durchsicht der Übersetzungen durch Muttersprachler, Bildschirmleser, echte Hardware.
