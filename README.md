# Rastona

Tastaturzentrierte, eigenständige Arbeitsumgebung für Linux mit der Bedienlogik von Windows 10, fünfundzwanzig umschaltbaren Skins und dezenten Lernhinweisen.

![Alle fünfundzwanzig Skins](docs/bilder/alle-skins.png)

## Zielsetzung

Das Projekt untersucht und erprobt, wie sich der Umstieg von Windows 10 auf Linux ohne Einarbeitung gestalten lässt. Drei Annahmen leiten den Entwurf:

1. Vertraute Anordnung (Startknopf, Taskleiste, Infobereich) senkt die Umstiegshürde.
2. Tastenkürzel werden eher behalten, wenn sie einzeln, im passenden Moment und bis zur Bestätigung wiederholt angeboten werden.
3. Sinnvolle Vorgaben müssen ohne Einstellungen genügen; jede Vorgabe muss sich dennoch ändern lassen.

Die Annahmen 1 und 2 sind bislang nicht durch eine Nutzerstudie belegt.

## Einrichtung

Rastona wird neben der vorhandenen Oberfläche installiert und im Anmeldebild als Sitzung „Rastona“ ausgewählt. Die bisherige Oberfläche (etwa Cinnamon) bleibt unverändert und weiterhin wählbar. Ein eigenes Einstellungsprofil trennt Schriftbild und Farbschema von Rastona von denen der bisherigen Oberfläche.

Ein Befehl genügt auf allen unterstützten Distributionen. Im Terminal des Rechners:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh
```

Ein Assistent bietet „Express“ mit der empfohlenen Auswahl oder das Abwählen einzelner Funktionen an, deren Pakete dann nicht mitkommen. Das [Handbuch zur Installation](docs/installation.md) nennt jedes Paket mit Zweck und Folgen des Weglassens.

Das Skript erkennt die Distribution, baut ein passendes Paket und übergibt es der Paketverwaltung, die vor der Einrichtung nachfragt. Danach abmelden, im Anmeldebild die Sitzung „Rastona“ wählen und anmelden. `rastona pruefen` nennt fehlende Bausteine und den Befehl, der sie nachholt.

| System | Stand der Prüfung |
|---|---|
| Ubuntu 24.04 (Grundsystem von Linux Mint 22), Debian 13, Fedora 45, Arch Linux, Void Linux, Alpine Linux 3.25 | in Containern eingerichtet, auf virtuellem Bildschirm mit 32 Bedienproben geprüft, rückstandsfrei entfernt |
| openSUSE | vorbereitet, Paketnamen nicht geprüft |
| Anmeldebild, echte Hardware, Grafikbeschleunigung | noch nicht geprüft |

Rastona erscheint in der Sprache der Anmeldung, bisher auf Deutsch, Englisch, Französisch, Spanisch, Italienisch, Polnisch und Türkisch, und lässt sich in den Einstellungen umstellen: [Mehrsprachigkeit](docs/sprachen.md).

Neue Fassungen sollen künftig zusammen mit den Updates von Linux eintreffen; Verfahren und Stand: [Aktualisierung mit dem System](docs/updates.md).

Bis Fassung 0.62 hieß Rastona „Kniff“. Derselbe Befehl stellt um; Einstellungen bleiben erhalten: [Umbenennung von Kniff in Rastona](docs/von-kniff.md).

Für Rechner ohne Linux lässt sich ein Startmedium bauen, das Linux Mint und Rastona in einem Schritt installiert: [Startmedium](docs/abbild.md).

Einzelheiten, andere Wege, Entfernen und Fehlersuche: [Rastona einrichten](docs/einrichten.md). Wie sich weitere Programme je nach Distribution installieren lassen, beschreibt [Software installieren unter Linux](docs/software-installieren.md).

## Bedienung

| Tasten | Wirkung |
|---|---|
| Win | Startmenü mit Suche |
| Win halten | Übersicht der Tasten; die Programme in der Leiste zeigen ihre Nummer |
| Win + ← / → | Fenster auf die linke / rechte Hälfte |
| Win + ↑ / ↓ | Fenster vergrößern / verkleinern |
| Win + Q / W / A / S | Fenster in das Viertel oben links / oben rechts / unten links / unten rechts |
| Win + Z | der Reihe nach vier Fenster, zwei Fenster und nur das vordere zeigen |
| Win + Umschalt + Pfeil | Fenster mit dem Nachbarn tauschen oder auf den nächsten Bildschirm legen |
| Win + Alt + Pfeil | zum Fenster in dieser Richtung wechseln |
| Win + O, Win + Umschalt + O | Fenster ordnen sich selbst: an und aus; das vordere Fenster davon ausnehmen |
| Win + Strg + ← / → | vorige / nächste Arbeitsfläche |
| Win + Tab, dann 1 … 9 | Überblick über alle Fenster; die Ziffer springt hin |
| Win + ^ | Schublade: ein Fenster von oben herein- und wieder wegschieben |
| Win + Umschalt + ^ | Inhalt der Schublade auswählen |
| Win + G | Fensterstapel: weitere Fenster als Reiter an denselben Platz legen |
| Win + Bild ab / auf, Win + Umschalt + G | im Stapel blättern, Fenster vom Stapel nehmen |
| Win + Umschalt + T | Text aus einem Bildschirmbereich kopieren |
| Win + Umschalt + W | Widgets am Bildschirmrand verstecken und wieder zeigen |
| Win + H halten | diktieren (wahlweise: einmal drücken beginnt, noch einmal beendet) |
| Win + D, Win + M | Schreibtisch zeigen |
| Win + V, dann 1 … 9 | kopierten Inhalt oder festen Text auswählen und einfügen |
| Win halten, V mehrmals | durch die Zwischenablage blättern; Loslassen von Win fügt ein |
| Win + Alt + 1 … 9 | diesen Platz der Zwischenablage ohne Liste einfügen |
| Win + V, dann F | den markierten Text dauerhaft auf seiner Ziffer festhalten oder wieder lösen |
| Win + V, dann Q | kopierten Text oder Link als QR-Code für das Handy zeigen |
| Win + Leertaste | Befehlsfeld: Befehle, Skins und Programme durch Eintippen ausführen |
| Win + K | Tastaturkarte mit allen belegten Tasten |
| Win + Y | Skins wählen und anpassen |
| Win + N | WLAN, Ton und Helligkeit |
| Win + I | alle Einstellungen |
| Win + C | Kalender, Wetter und Widgets (auch: Klick auf die Uhr) |
| Win + . | Smileys und Sonderzeichen suchen und einsetzen |
| Win + X | Schnellmenü am Startknopf |
| Win + +, Win + - | Lupe: an und größer, kleiner und aus |
| Win + Umschalt + H | markierten Text vorlesen |
| Win + Strg + U | „Leichter bedienen“: Hilfen für Sehen, Hören, Klicken, Tippen und Lesen |
| Win + Strg + Eingabe, Win + Strg + O | Bildschirm vorlesen, Tastatur auf dem Bildschirm |
| Strg + Umschalt + Esc | laufende Programme beenden (Systemüberwachung des Rechners; fehlt sie, „Fresser“) |
| Win + T, Strg + Alt + T | Terminal |
| Win + Strg + 1 … 9 | Server mit dieser Nummer öffnen oder nach vorn holen |
| Win + F | Spielmodus an und aus |
| Win + J, Win + Umschalt + J | KI-Helfer starten, Freigabe der KI wählen (ab Werk aus) |
| Win + Umschalt + F | die KI zu markiertem Text fragen (nur bei eingeschalteter KI) |
| Win + Umschalt + E, Win + Umschalt + B | Text in leichter Sprache, Bild oder Fenster beschreiben lassen (nur bei eingeschalteter KI) |
| Win + Umschalt + Leertaste | mit dem Rechner sprechen: „Öffne Firefox“, „Klick auf Speichern“ |
| Win + Esc | Not-Aus: alle KI-Helfer beenden und die KI abschalten |
| Win + E, Win + L, Win + P | Dateien, Sperren, Bildschirme |
| Win + Umschalt + S, Druck | Bildschirmfoto eines Bereichs / des ganzen Bildschirms |
| Win + Umschalt + M | Bereich fotografieren und sofort bemalen |
| Win + Umschalt + P | direkt auf den Bildschirm malen; dieselbe Tastenkombination beendet es |
| Win + Umschalt + R | Bildschirm aufnehmen; dieselbe Tastenkombination beendet die Aufnahme |
| Win + 1 … 9 | Programm an dieser Stelle der Leiste öffnen, wechseln oder verkleinern |

Q, W, A und S liegen auf der Tastatur wie die Viertel auf dem Bildschirm.

**Gesten auf dem Touchpad.** Drei Finger betreffen die Arbeitsfläche, vier Finger das aktive Fenster:

| Wischen | Drei Finger | Vier Finger |
|---|---|---|
| nach links | nächste Arbeitsfläche | Fenster auf die linke Hälfte |
| nach rechts | vorige Arbeitsfläche | Fenster auf die rechte Hälfte |
| nach oben | alle Fenster zeigen; holt nach „Schreibtisch zeigen“ die Fenster zurück | Fenster vergrößern |
| nach unten | Schreibtisch zeigen; schließt den offenen Überblick | Fenster verkleinern |

Eine Geste wirkt, sobald der Weg ausreicht, und genau einmal; ein kurzer Schwung genügt ebenfalls. Unter „Maus und Touchpad“ lassen sich die Gesten abschalten, unter „Erweitert“ der nötige Weg wählen und jede der acht Richtungen mit einer beliebigen Aktion belegen. Zwei Finger (Rollen, Zoomen) bleiben den Programmen vorbehalten. Die Erkennung übernimmt der Grafikserver (XInput 2.4). Rastona liest daher keine Eingabegeräte aus; weder die Gruppe `input`, die das Mitlesen sämtlicher Tastatureingaben erlauben würde, noch ein Hintergrunddienst mit Verwaltungsrechten ist erforderlich. Voraussetzung sind X.Org ab 21.1 und dessen Treiber `libinput` ab 1.2, beides in Linux Mint 22 enthalten. Programme aus dem Autostart, die dieselben Gesten deuten (Touchégg), startet Rastona nicht, solange die eigenen Gesten aktiv sind.

![Skins, Überblick, Fensterstapel und Tastenhilfe](docs/bilder/bereiche.png)

**Leiste.** Die Leiste folgt einer durchgehenden Formregel: Was am Bildschirmrand oder an der Leiste anliegt, ist auf allen Seiten gerade; abgerundet ist nur, was frei steht. Die Felder der Programme füllen die volle Höhe der Leiste bis zum letzten Bildpunkt, sodass die Maus am Rand anschlagen darf (Fittssches Gesetz). Der Startknopf füllt in jedem Skin die Ecke unten links, bei Leisten oben oder rechts die nächstgelegene Ecke; ein Rechtsklick darauf öffnet das Schnellmenü (Win + X). Die Markierung des aktiven Programms gleitet beim Wechsel zum nächsten Feld. Verweilt die Maus auf einem offenen Programm, erscheinen verkleinerte Abbilder seiner Fenster; ein Klick holt das Fenster nach vorn, das Kreuz schließt es. Programme lassen sich mit gedrückter Maustaste umsortieren. Reicht der Platz nicht, sammelt der Knopf „Mehr“ die übrigen Programme; Startknopf, Infobereich und Uhr bleiben stets erreichbar.

**Platz und Form der Leiste.** In jedem Skin ist festzulegen, wo und in welcher Gestalt die Leiste erscheint; die Angaben gelten je Skin. „Anpassen“ zeigt dazu einen verkleinerten Bildschirm: Ein Klick auf eine Kante setzt die Leiste dorthin, fünf Schaltflächen darunter wählen eine fertige Form (ganze Kante, schwebend, Lasche, Dock, zwei Leisten). Unter „Erweitert“ stehen die einzelnen Größen bereit:

| Merkmal | Möglichkeiten |
|---|---|
| Kante und Stelle | unten, oben, links, rechts; Anfang, Mitte oder Ende, zusätzlich Verschiebung in Bildpunkten |
| Länge | ganze Kante, nach Inhalt oder 20 bis 100 % der Kante |
| Größe | 28 bis 140 Bildpunkte |
| Abstand | anliegend oder frei stehend mit wählbarem Abstand und Eckradius |
| Fenster | machen Platz, liegen unter der Leiste oder dürfen sie verdecken |
| Bildschirme | nur der erste, alle oder nur die übrigen |
| Zweite Leiste | schmale Leiste an einer beliebigen Kante mit aktivem Programm, Uhr und Infobereich |
| Maus | wahlweise Verschieben der Leiste an eine andere Kante mit gedrückter Maustaste |

Liegt eine Leiste an der Grenze zwischen zwei Bildschirmen, hält Rastona den Platz selbst frei, weil die übliche Platzangabe (EWMH `_NET_WM_STRUT_PARTIAL`) nur Außenkanten der Gesamtfläche beschreibt.

![Leiste als Dock, an der rechten Kante, mit zweiter Leiste und Auswahl in „Anpassen“](docs/bilder/leistenplatz.png)

**Windows-Programme.** Ein Doppelklick auf eine `.exe` oder `.msi` öffnet einen Assistenten. Er weist auf vorhandene Linux-Fassungen hin, richtet beim ersten Mal die Kompatibilitätsschicht Wine ein und startet anschließend das Programm. Erscheint eine solche Datei im Ordner „Downloads“, bietet eine Meldung den Assistenten von selbst an. Umfang, Grenzen und Sicherheitshinweise: [Windows-Programme](docs/software-installieren.md#11-windows-programme).

**Word-Dokumente.** Freie Schriften mit denselben Maßen vertreten Calibri, Aptos, Arial, Times New Roman und andere, damit Zeilen und Seiten nicht verrutschen. Rund 40 weitere lädt Rastona auf Wunsch: [Schriften](docs/software-installieren.md#115-schriften-für-dokumente-aus-word).

![Assistent für Windows-Programme](docs/bilder/windows.png)

**Umzug von Windows.** „Umzug von Windows“ im Startmenü kopiert Dateien und Lesezeichen von einer Windows-Platte in die entsprechenden Ordner und den Browser. Die Platte wird nur lesend eingebunden, auch bei Verschlüsselung mit BitLocker (Wiederherstellungsschlüssel erforderlich). Vorhandene Dateien werden nicht ersetzt, ein abgebrochener Umzug lässt sich ohne Doppelungen fortsetzen. Verfahren, Grenzen und Prüfstand: [Umzug von Windows](docs/umzug.md).

![Umzugshelfer: Platte wählen, Auswahl, Ergebnis](docs/bilder/umzug.png)

**Verschlüsseln.** „Verschlüsseln“ im Startmenü legt Geheimfächer an (Ordner mit Passwort), verschlüsselt USB-Sticks und externe Platten und packt Dateien verschlüsselt zum Verschicken. Zu jedem Fach und Laufwerk gehört ein Rettungszettel, mit dem sich ein vergessenes Passwort ersetzen lässt. Ordner lassen sich jederzeit nachträglich verschlüsseln, Laufwerke werden dabei geleert, die Systemplatte nur bei einer Neuinstallation. Verfahren, Bedrohungsmodell, Grenzen und Prüfstand: [Verschlüsselung](docs/verschluesselung.md).

![Verschlüsseln: Überblick, Rettungszettel, Geheimfach in „Dateien“](docs/bilder/verschluesselung.png)

**Leichter bedienen.** Win + Strg + U öffnet Hilfen für Menschen, denen Sehen, Hören, Klicken, Tippen oder Lesen schwerfällt. Die Seite fragt „Was fällt dir schwer?“ und schaltet mit einem Klick alles Passende ein: Lupe, starker Kontrast in Oberfläche und Programmen, Vorlesen des Bildschirms mit Orca oder nur von markiertem Text, Bildschirmtastatur, Klicken durch Stillhalten, Leselineal, Aufleuchten statt Ton und Ton für beide Ohren. Verfahren, Grenzen und Prüfstand: [Leichter bedienen](docs/bedienungshilfen.md).

**Setups.** Win + U merkt sich unter einem Namen, welche Programme geöffnet sind, was sie zeigen und wo ihre Fenster liegen, auch über mehrere Arbeitsflächen hinweg. Ein Klick stellt alles wieder her: Offene Fenster rücken an ihren Platz, fehlende Programme starten, übrige Fenster wandern in die Leiste, und „Zurück“ macht den Wechsel rückgängig. Skin, Hintergrundbild, Leiste, Lautstärke und weitere Einstellungen können je Setup dazugehören. Auf Wunsch setzt Rastona nach dem Anmelden die letzte Sitzung fort. Verfahren, Datenschutz, Grenzen und Prüfstand: [Setups](docs/setups.md).

![Setups: Übersicht mit zwei Karten und Einstellungen](docs/bilder/setups.png)

**Webseiten als Programme.** „Webseite als Programm“ im Startmenü gibt einer Webseite ein eigenes Fenster ohne Adresszeile, ihr Symbol und einen Platz in der Leiste. Dargestellt wird sie vom vorhandenen Browser (Firefox, Chromium und Verwandte). Verfahren, Grenzen und Prüfstand: [Webseiten als eigene Programme](docs/webseiten.md).

**Handy.** Das Fenster „Handy“ überträgt Fotos, Dateien und Texte zwischen Rechner und iPhone oder Android ohne App: Das Handy liest einen QR-Code und öffnet damit eine Seite im Heimnetz. Meldungen vom iPhone erscheinen über Bluetooth, Meldungen von Android über die freie App KDE Connect. Am iPhone laufende Musik lässt sich vom Rechner aus steuern, Einmalcodes aus Nachrichten sind mit einem Klick kopiert. Der Bildschirm des Handys erscheint auf Wunsch am Rechner; ein Android-Handy dient auch als Webcam und Mikrofon (mit echtem Gerät noch nicht erprobt). Verfahren, Sicherheit, Grenzen und Prüfstand (mit echtem Gerät sind bisher Übertragung und Meldungen des iPhones erprobt): [Handy und Rechner verbinden](docs/handy.md).

**Leuchttasten.** Eine Keychron Q6, Q6 HE oder Q6 Max am Kabel zeigt mit ihrer Beleuchtung, was gerade möglich ist: Wird Win gehalten, leuchten nur die Tasten, die etwas bewirken, nach Gruppen gefärbt; Umschalt, Strg und Alt wechseln die Auswahl. Sonst leuchtet sie in der Farbe des Skins, und beim Drehen am Knopf füllt die Lautstärke die Reihe F1 bis F12. Die Funktion ist ab Werk aus und verändert nur den Arbeitsspeicher der Tastatur. Einzelne Tasten setzen eine Firmware mit „Per Key RGB“ voraus (Q6 HE: offiziell ab 1.2.0); mit einem echten Gerät ist die Funktion noch nicht erprobt. Verfahren, Firmware und Grenzen: [Leuchttasten](docs/leuchttasten.md).

![Leuchttasten: Beleuchtung beim Halten von Win, mit Umschalt, mit Strg und bei der Lautstärke](docs/bilder/leuchttasten.png)

**Fehlersuche.** Arbeitet eine Funktion nicht, ermittelt „Fehlersuche“ die Ursache und nennt die nächsten Schritte. Abgedeckt sind Handy, Internet, Ton, Bluetooth, Drucker, Netzlaufwerke, Diktieren, Aufnahme, Windows-Programme, Server, Backup, KI-Helfer und Rastona selbst; für das Handy gibt es einen Test, der erkennt, wie weit es im Netz gelangt. Für Fachleute führt sie sämtliche Netzwerkanschlüsse auf (`rastona fehlersuche ports`). Verfahren und Grenzen: [Fehlersuche](docs/fehlersuche.md).

![Fehlersuche: Übersicht, Test mit dem Handy, Ergebnis](docs/bilder/fehlersuche.png)

**Schreibtisch und Suche.** Dateien auf dem Schreibtisch lassen sich über den Rechtsklick öffnen, ausschneiden, kopieren, umbenennen und in den Papierkorb legen; auf der freien Fläche stehen „Neuer Ordner“ und „Einfügen“ bereit. Die Suche des Startmenüs findet neben Programmen und Einstellungen auch Aktionen wie „Ausschalten“. Bleibt sie ohne Treffer, wird mit dem ähnlichsten bekannten Wort erneut gesucht, sodass einfache Tippfehler folgenlos bleiben.

**Erste Schritte.** Auf einem neuen Konto öffnet sich nach jeder Anmeldung eine Startseite mit sieben Wegen: Lehrgang für Personen ohne Computererfahrung, Anleitungen für Personen, die Computer, aber nicht Rastona kennen, Kurs „Internet“, Kurs „KI und Betrug“, Einrichtung (Rundgang), Wörterbuch und Klassenzimmer für Schulen. Der Schalter „Dieses Fenster nach dem Anmelden zeigen“ beendet das selbsttätige Öffnen; unter Einstellungen → Tasten und Tipps lässt es sich jederzeit wieder einschalten. Bestehende Konten bleiben unverändert.

**Anleitungen.** 77 kurze Anleitungen in zehn Gruppen beschreiben die besonderen Funktionen in höchstens vier Schritten, nennen die tatsächlich belegten Tasten und öffnen die Funktion auf Wunsch unmittelbar. Eine Suche erschließt sie nach Stichwörtern, gelesene Anleitungen sind gekennzeichnet. Anleitungen zu Funktionen, die bei der Installation abgewählt wurden oder deren Bauteil fehlt (Touchpad), entfallen. Die Texte stehen in `rastona/daten/anleitungen.json`.

![Anleitungen: Startseite, Übersicht in zwei Skins, eine Anleitung](docs/bilder/anleitungen.png)

**Lehrgang.** Er richtet sich an Personen, die noch nie an einem Computer gearbeitet haben; vorausgesetzt wird allein das Lesen. 13 Kapitel behandeln Maus, Tastatur, Bildschirm, Fenster, Arbeitshaltung, Programme, Dateien, Textgestaltung, Internet, Sicherheit, Ausschalten und Hilfe, das Schreiben mit zehn Fingern sowie erste Schritte des Programmierens. Zu jedem Gegenstand nennt der Lehrgang, was er ist, wie er heißt und wozu er dient. Geübt wird an der wirklichen Leiste und an einem wirklichen Fenster, deren Zustand die Übung auswertet; ein leuchtender Rahmen zeigt auf den besprochenen Teil der Leiste. Dateien, Papierkorb und Browser sind nachgebildet, sodass eigene Daten unberührt bleiben und keine Verbindung ins Internet entsteht. Jedes Kapitel schließt mit einem Quiz. Jede Übung lässt sich auslassen, der Stand bleibt über das Schließen hinaus erhalten. „Wie heißt das?“ erschließt alle 83 Begriffe über eine Suche, die auch verbreitete Zweitnamen wie „Desktop“ oder „Explorer“ kennt. Aufruf: Startmenü („Erste Schritte“), Einstellungen → Tasten und Tipps oder `rastona tue erste-schritte`. Die Texte stehen in `rastona/daten/anfang.json`. Eine Erprobung mit Personen ohne Computererfahrung steht aus.

![Erste Schritte: Übungsfenster, Rechtsklick, Schreiben, Suchen im Internet](docs/bilder/erste-schritte.png)

**Kurs „Internet“.** 13 Kapitel vermitteln, wie sich Suchtreffer, Anzeigen, Falschmeldungen, Betrugsversuche und unbekannte Gesprächspartner erkennen lassen, wie ein starkes Passwort entsteht und wo es Hilfe gibt. Geübt wird an nachgebauten Nachrichten und Seiten ohne Verbindung ins Internet. Aufbau und Grundsätze: [Kurs „Internet“](docs/internetkurs.md).

**KI-Führerschein.** Der Kurs „KI und Betrug“ richtet sich an Jugendliche und Erwachsene mit Erfahrung im Internet. 12 Kapitel behandeln nachgemachte Stimmen und Gesichter, fehlerfreie Betrugspost, erfundene Auskünfte von KI-Helfern, untergeschobene Befehle, Anmeldecodes und langfristig angelegten Betrug. Gelehrt wird ein Vorgehen, das nicht vom Erkennen der Fälschung abhängt. Aufbau, Quellen und Grenzen: [Kurs „KI und Betrug“](docs/kikurs.md).

![Lernkarte des KI-Führerscheins und drei Übungen](docs/bilder/kikurs.png)

**Belohnungen und Klassenzimmer.** Je Kapitel sind drei Sterne erreichbar, daraus ergeben sich Stufen, Abzeichen und je Kurs eine Urkunde als PDF. Zeitmessung, Punktabzug und Ranglisten gibt es nicht; die Anzeige ist abschaltbar. Für Schulen führt das Klassenzimmer je Schüler einen eigenen Lernstand, der auf einem Netzlaufwerk liegen kann. Lehrkräfte geben Kapitel frei, sehen den Fortschritt der Klasse und speichern ihn als Tabelle. Datenhaltung und Grenzen: [Rastona in der Schule](docs/schule.md).

![Lernkarte, zwei Übungen, Übersicht der Klasse](docs/bilder/schule.png)

**Rundgang.** „Computer einrichten“ auf der Startseite öffnet ein Fenster mit höchstens fünf Seiten: Auswahl des Skins mit sofortiger Wirkung, Verbindung mit einem WLAN (nur ohne bestehende Verbindung), Übung der ersten Tastenkombinationen, Schutz der eigenen Dateien und zwei Schalter für Lernhinweise und erweiterte Einstellungen. Geübt wird am Fenster des Rundgangs selbst, das den Tasten folgt; ein Stern bestätigt jeden Schritt. Keine Seite verlangt eine Eingabe, „Überspringen“ beendet den Rundgang dauerhaft; danach erscheint wieder die Startseite. Wer Rastona bereits vor dieser Fassung genutzt hat, wird nicht unterbrochen. Erneut aufrufen lässt er sich über das Startmenü („Rundgang“), Einstellungen → Tasten und Tipps oder `rastona tue rundgang`. Die Seite zum Schutz der Dateien erscheint, sobald ein Teil von Rastona dafür eine Karte in `rastona/daten/rundgang.json` hinterlegt.

![Rundgang: Skin wählen, WLAN, Tasten üben](docs/bilder/rundgang.png)

**Lernhinweise.** Die Leiste zeigt jeweils einen Hinweis, der zur Zahl der offenen Fenster passt. „Kann ich“ blendet ihn dauerhaft aus. Die Trick-Sammlung (Rechtsklick auf die Leiste) zeigt den Lernstand; ein erneuter Klick auf einen Trick holt den Hinweis zurück.

**Zwischenablage.** Nummerierte Felder in der Leiste und die Liste unter Win + V zeigen die letzten kopierten Inhalte. Inhalte, die ein Passwortverwalter als geheim kennzeichnet, werden nicht aufgenommen. Der Verlauf liegt nur im Arbeitsspeicher.

- **Feste Texte.** Bis zu neun Texte lassen sich dauerhaft auf eine Ziffer legen, wahlweise mit Namen; Kopiertes belegt der Reihe nach die übrigen Ziffern. Angelegt werden sie mit der Taste F in der Liste oder unter Einstellungen → Zwischenablage. Sie stehen unverschlüsselt in `~/.config/rastona/ablage.json`, lesbar nur für die eigene Person, und eignen sich deshalb nicht für Passwörter. Bilder lassen sich nicht festhalten.
- **Auswahl.** Neben Ziffern, Pfeiltasten und Maus steht das Blättern bei gehaltener Win-Taste zur Verfügung. Die Suche (Tabulatortaste) berücksichtigt den vollständigen Text und erreicht auch Einträge jenseits der neunten Ziffer. Entf entfernt einen einzelnen kopierten Eintrag.
- **Anzeige.** Zur Wahl stehen eine Liste mit Vorschau, große Zeilen und Kacheln, jeweils an der Leiste, neben der Maus oder in der Bildschirmmitte. In der erweiterten Ansicht lässt sich festlegen, ob ein eingefügter Eintrag nach vorn rückt oder seine Ziffer behält und ob sofort eingefügt oder nur bereitgelegt wird.

![Liste der Zwischenablage mit festen Texten und Vorschau](docs/bilder/zwischenablage.png)

**Fensterpaare.** Nach dem Andocken an die linke oder rechte Hälfte schlägt Rastona ein zweites Fenster für die andere Hälfte vor. Beide bilden ein Paar: Wird eines nach vorn geholt, folgt das andere. Der Vorschlag lässt sich unter „Fenster ordnen“ abschalten.

**Text aus Bild.** Die Erkennung übernimmt Tesseract auf dem Rechner selbst. Das Paket `tesseract-ocr` wird als Empfehlung mitinstalliert.

**Text in Bildern finden.** Die Suche im Startmenü und in „Dateien“ berücksichtigt auch Wörter auf Fotos, Bildschirmfotos und gescannten PDF-Dateien. Ein Treffer erscheint mit der gefundenen Textstelle. Grundlage ist ein Verzeichnis der erkannten Texte, das vollständig auf dem Rechner entsteht:

- **Umfang.** Gelesen werden die Ordner „Bilder“, „Dokumente“, „Downloads“ und „Schreibtisch“, wahlweise der gesamte persönliche Ordner. Versteckte Ordner, symbolische Verweise und andere Dateisysteme sind ausgenommen, damit auch eingehängte verschlüsselte Ordner. PDF-Dateien mit Textebene werden über diese erschlossen, Scans seitenweise erkannt (höchstens zehn Seiten). Dafür sind `pdftotext` und `pdftoppm` (Paket `poppler-utils`) erforderlich; fehlen sie, bleiben PDF-Dateien unberücksichtigt.
- **Energiebedarf.** Das Einlesen geschieht mit der Prozessklasse `SCHED_IDLE`, einfädig und mit Pausen in Länge der Rechenzeit. Im Akkubetrieb und im Spielmodus ruht es. Unveränderte Dateien werden nicht erneut gelesen, verschobene anhand von Größe und Änderungszeit wiedererkannt.
- **Speicherbedarf.** Gespeichert werden je Datei höchstens 20 000 Zeichen, komprimiert, sowie die Menge der verschiedenen Wörter. Bilder ohne Schrift belegen nur ihren Eintrag. Unsicher erkannte Zeichenfolgen werden verworfen.
- **Schutz.** Das Verzeichnis (`~/.cache/rastona/bildtext`) ist nur für die eigene Person lesbar. Der lesende Vorgang läuft mit `bubblewrap` ohne Netzzugang und mit Schreibrecht ausschließlich für dieses Verzeichnis; ist `bubblewrap` nicht nutzbar, beschränken ihn Landlock und seccomp des Kernels. Steht keines der Verfahren zur Verfügung, werden Bilder nicht durchsucht. Das Ausschalten unter „Text in Bildern finden“ in den Einstellungen löscht es.

Die Erkennung verwendet das deutsche Modell von Tesseract, ersatzweise das englische. Nicht zuverlässig erkannt werden Handschrift, verzierte Schriften, stark gedrehte Bilder und einzelne Wörter auf Schildern.

![Suche im Startmenü mit Treffern auf gescannten Dokumenten](docs/bilder/bildtext.png)

**Bemalen.** Nach jedem Bildschirmfoto bietet die Meldung „Bemalen“ an; Win + Umschalt + M führt ohne Umweg dorthin. Weitere Zugänge sind das Startmenü, das Kontextmenü eines Bildes in „Dateien“ und der Befehl `rastona bemalen BILD`. Das Fenster bietet acht Werkzeuge: Auswählen, Pfeil, Text, Textmarker, Stift, Rahmen, Verdecken und Zuschneiden. Gemaltes bleibt bis zum Schließen veränderbar; bis zu 200 Schritte lassen sich zurücknehmen. Gespeichert wird neben dem Original als „… bemalt“, das Original bleibt unverändert.

![„Bemalen“ mit Pfeil, Text, Textmarker, Rahmen und verdeckter Stelle](docs/bilder/bemalen.png)

„Verdecken“ füllt die Stelle mit Kästchen, deren Farben ausschließlich aus der unmittelbaren Umgebung und einer Zufallsfolge stammen. Im Unterschied zu einer echten Verpixelung geht der verdeckte Inhalt nicht in das Ergebnis ein und lässt sich daraus nicht zurückrechnen; ein Test vergleicht dazu zwei Fotos mit verschiedenem Inhalt. Das unveränderte Original enthält die verdeckten Angaben weiterhin.

Der Schalter „Für Experten“ ergänzt Linie, Kreis und fortlaufende Nummern, eine eigene Farbe, Dicke und Deckkraft, Pfeile mit zwei Spitzen, Text im Kasten, gefüllte Formen, einen anderen Zielordner sowie „Original ersetzen“; dabei gelangt das Original in den Papierkorb. „Gleich bemalen“ in den Einstellungen zum Bildschirmfoto öffnet jedes neue Foto unmittelbar.

**Auf dem Bildschirm malen.** Win + Umschalt + P legt eine durchsichtige Fläche über den Bildschirm, auf dem sich der Mauszeiger befindet; die Programme darunter laufen weiter. Zur Wahl stehen Stift, Textmarker, Pfeil, Rahmen und Text, für Experten zusätzlich Linie, Kreis und Nummern. „Bedienen“ (B) lässt Mausklicks und Tasten zu den Programmen hindurch, während das Gemalte stehen bleibt; ein Werkzeug oder die Tastenkombination führt zum Malen zurück. Eine weiße und eine dunkle Tafel verdecken den Bildschirm auf Wunsch, „Foto“ speichert ihn samt dem Gemalten im Ordner der Bildschirmfotos. Entf wischt alles weg, Esc beendet. Die Option „Gemaltes verschwindet von selbst“ entfernt jede Form nach drei bis fünfzehn Sekunden. Ohne Compositor ist keine Durchsicht möglich; dann wird auf ein Standbild gemalt.

![Auf dem Bildschirm gemalte Hinweise über laufenden Programmen](docs/bilder/schirmmalen.png)

**Mauszeiger wiederfinden.** Wird die Maus schnell hin und her bewegt, erscheint der Zeiger für etwa eine halbe Sekunde stark vergrößert. Maßgeblich ist das Verhältnis des zurückgelegten Weges zur Ausdehnung der Bewegung innerhalb von 0,7 Sekunden. Bei gedrückter Maustaste, im Vollbild, im Spielmodus und ohne Compositor unterbleibt die Vergrößerung. Sie ist unter „Maus und Touchpad“ abschaltbar; Größe und Empfindlichkeit sind für Experten einstellbar.

**Bildschirmaufnahme.** Win + Umschalt + R öffnet die Auswahl: ganzer Bildschirm, ein Fenster oder ein mit der Maus markierter Bereich, wahlweise mit dem Ton des Rechners, dem Mikrofon und einem Kamerabild. Nach drei Sekunden Vorlauf beginnt die Aufnahme; die Leiste zeigt währenddessen die verstrichene Zeit in Rot, ein Klick darauf beendet sie. Das Kamerabild liegt als verschiebbares Fenster auf dem Bildschirm und wird dadurch mit aufgezeichnet. Meldungen anderer Programme werden solange zurückgehalten, die automatische Sperre ruht. Ein aufgenommenes Fenster sollte an seinem Platz bleiben, da die Aufzeichnung den Bildschirmausschnitt und nicht das Fenster verfolgt.

Die Verarbeitung übernimmt `ffmpeg` ausschließlich lokal. Es entsteht eine MP4-Datei (H.264, AAC) im Ordner „Bildschirmaufnahmen“; stellt das System keinen nutzbaren H.264-Kodierer bereit, eine WebM-Datei (VP8, Opus). Während der Aufnahme wird fortlaufend eine MKV-Datei geschrieben. Bricht `ffmpeg` ab, gehen daher nur die letzten Sekunden verloren; stürzt die Oberfläche ab, schließt `ffmpeg` die MKV-Datei ordnungsgemäß. Ordner, Bildrate, Güte sowie Form, Größe und Quelle des Kamerabilds stehen unter „Bildschirmaufnahme“ in den Einstellungen für Experten. Geprüft ist die Funktion auf einem virtuellen Bildschirm mit virtueller Tonausgabe und einer Videodatei anstelle einer Kamera; echte Kameras und Mikrofone sind nicht geprüft.

**Spielmodus.** Win + F, der Knopf unter „Schnell einstellen“ (Win + N) oder `rastona tue spielmodus` schaltet ihn ein und aus; solange er an ist, zeigt die Leiste einen Spielcontroller, dessen Anklicken ihn beendet. Die Taste wirkt auch, wenn ein Spiel die Tastatur für sich beansprucht. Der Spielmodus

- fordert über `power-profiles-daemon` (oder einen Dienst mit derselben Schnittstelle, etwa `tuned-ppd`) die Leistungsstufe „performance“ an,
- schaltet Schatten, runde Ecken, Milchglas und Überblendungen in picom sowie die Bewegungen der Leiste ab und umgeht den Compositor bei Fenstern im Vollbild,
- hält Meldungen zurück, die nicht als wichtig gekennzeichnet sind; sie sammeln sich hinter der Uhr,
- unterbindet Bildschirmabschaltung, Ruhezustand nach Zeit und automatische Sperre. Nach einer Sperre von Hand gelten die üblichen Fristen.

![Spielmodus in den Einstellungen und als Zeichen in der Leiste](docs/bilder/spielmodus.png)

Jeder Punkt ist einzeln abschaltbar. Der Spielmodus überlagert die Einstellungen nur und speichert keine Änderung. Die Leistungsstufe ist geliehen: Endet die Verbindung, etwa durch einen Absturz der Oberfläche, nimmt der Dienst sie selbst zurück. Eine währenddessen von Hand gewählte Stufe hat Vorrang. Fehlt ein solcher Dienst oder kennt der Rechner keine Stufe „performance“, wirken die übrigen Punkte unverändert.

**Mitstartende Programme.** Beim Einschalten von Hand startet Rastona die unter „Startet mit“ gewählten Programme, sofern noch kein Fenster von ihnen offen ist. Als Vorschläge erscheinen Steam, Heroic, Lutris und Discord, unter „Erweitert“ elf weitere. Ist ein vorgeschlagenes Programm installiert, genügt „Hinzufügen“; andernfalls führt „Holen …“ auf seine Seite bei Flathub. Schaltet sich der Spielmodus selbst ein, startet nichts mit, damit sich kein Fenster vor das Spiel schiebt.

![Mitstartende Programme, Vorschläge und Skin im Spielmodus](docs/bilder/spielmodus-programme.png)

**Skin im Spielmodus.** Für die Dauer des Spielmodus lässt sich ein eigener Skin festlegen. Er liegt nur über dem gewählten; dieser bleibt gespeichert und kehrt danach zurück. Fensterknöpfe, Rollrichtung und andere Bedienung richten sich weiterhin nach dem gewählten Skin, ebenso die Farben in bereits geöffneten Fenstern eigenständiger Programme wie „Dateien“ und „Terminal“. Wählt jemand währenddessen selbst einen Skin, gilt diese Wahl. Anpassungen betreffen den gezeigten Skin.

**Weitere Optionen.** Auf Wunsch erinnert eine Meldung in festen Abständen an eine Pause. Unter „Erweitert“ lassen sich im Spielmodus das Nachtlicht, die Mausbeschleunigung und das Touchpad abschalten, mitgestartete Programme am Ende schließen, weitere Programme als Spiel benennen und die Wartezeit nach dem Spielende festlegen. Maus und Touchpad stellt Rastona nach einem Absturz beim nächsten Start der Oberfläche zurück.

Auf Wunsch schaltet er sich selbst ein, sobald ein Spiel den ganzen Bildschirm füllt, und nach dessen Ende wieder aus, ab Werk nach drei Sekunden. Als Spiel gelten Fenster von Steam-Spielen, Gamescope und Windows-Programmen sowie Programme der Kategorie „Game“. Für Startoptionen und Skripte gibt es `rastona tue spiel-an` und `rastona tue spiel-aus`, für eigene Befehle die Ereignisse „Spielmodus geht an“ und „Spielmodus geht aus“ in der Automatik.

Geprüft ist die Funktion auf einem virtuellen Bildschirm mit `power-profiles-daemon` 0.21 und dessen Prüftreiber. Nicht untersucht sind der Gewinn an Bildrate, echte Spiele und echte Hardware.

**Diktieren.** Win + H halten und sprechen. Zur Wahl stehen zwei Spracherkennungen: Parakeet (etwa 680 MB) erkannte Deutsch in der Messung genauer und schneller, Whisper (etwa 195 MB) kommt mit weniger Arbeitsspeicher aus und beherrscht mehr Sprachen. Rastona empfiehlt eine davon nach dem Arbeitsspeicher des Rechners und lädt sie erst nach Zustimmung, mit hinterlegten Prüfsummen, nach `~/.local/share/rastona/diktat`. Aufnahme und Erkennung laufen danach ausschließlich lokal. Wer nicht diktiert, wählt es beim Einrichten ab oder schaltet es in den Einstellungen aus; Taste und Nachfrage entfallen dann. Auswahlregeln, Messwerte und Grenzen: [Diktieren](docs/diktieren.md).

![Auswahl der Spracherkennung mit Empfehlung](docs/bilder/diktieren.png)

**Sprachsteuerung.** Win + Umschalt + Leertaste halten und sagen, was geschehen soll: Programme, Ordner und Dateien öffnen, Knöpfe anklicken, Text eingeben, Fenster ordnen. Erkennung und Auswertung erfolgen lokal. Auf Wunsch hört Rastona dauernd auf ein Aufrufwort. Was die festen Befehle nicht abdecken, geht nach Rückfrage an den gewählten KI-Helfer in dessen Freigabestufe oder an die ChatGPT-App. Ab Werk ist die Funktion ausgeschaltet. Befehle, Verfahren, Datenschutz und Grenzen: [Sprachsteuerung](docs/sprachsteuerung.md).

![Nummern an allem, was sich anklicken lässt](docs/bilder/sprachsteuerung.png)

**Widgets.** Hinter der Uhr liegt eine Fläche mit mehreren Spalten, deren Inhalt sich über den Stift durch Ziehen zusammenstellen lässt. Ein Rechtsklick auf ein Widget öffnet dort dasselbe Menü wie auf dem Schreibtisch und am Bildschirmrand. Zur Wahl stehen Uhr mit Weltzeit, Wetter, Kalender mit Feiertagen, nächste Termine, letzte Änderungen, Meldungen, Timer, Countdown, Aufgaben, Notiz, Musik, Foto, Schlagzeilen (RSS), Auslastung des Rechners, Fresser, Taschenrechner und Zwischenablage sowie die weiteren Arten der folgenden Tabelle; jede Art ist mehrfach möglich. Die Auswahl lässt sich nach Zuhause, Schule, Arbeit, Spielen und Technik eingrenzen und durchsuchen; die Suche berücksichtigt auch verwandte Begriffe, etwa „Geld“ für die Haushaltskasse. Dabei ist wählbar, ob das neue Widget hinter der Uhr, auf dem Schreibtisch oder am Rand erscheint. „Letzte Änderungen“ zeigt auf Wunsch zwei Speicher nebeneinander, in der Mitte getrennt, jeweils mit eigener Liste und eigener Fehlermeldung. Selbst eingetragene Termine können sich wöchentlich, monatlich oder jährlich wiederholen. Abschnitt [Widgets und ihre Datenquellen](#widgets-und-ihre-datenquellen) beschreibt Herkunft und Schutz der Daten.

![Widgets hinter der Uhr; „Letzte Änderungen“ mit zwei Speichern](docs/bilder/widgets.png)

| Widget | Funktion |
|---|---|
| Zwischenablage | zuletzt Kopiertes und feste Texte; ein Klick fügt in das zuletzt benutzte Fenster ein |
| Passwörter | Suche in der Datenbank von [KeePassXC](https://keepassxc.org/), Kopieren von Nutzername, Passwort und Einmalcode, Öffnen der zugehörigen Seite |
| Schnellstart | Programme, Webseiten, Ordner und Dateien als Schaltflächen |
| Einkaufszettel | Eingabe mehrerer Dinge mit Komma, Sortierung nach Regalen, Vorschläge aus früheren Einkäufen, Übergabe an das Handy als QR-Code |
| Essensplan | Gerichte je Tag, Vorschläge aus bereits eingetragenen |
| Müllabfuhr | nächste Leerung je Tonne, Meldung am Vorabend, Hinweis bei Feiertagen in derselben Woche |
| Geburtstage | nächste Geburtstage mit Alter, Meldung am Tag und auf Wunsch vorher |
| Gewohnheiten | tägliches Abhaken mit Zahl der Tage in Folge |
| Stundenplan | laufende und folgende Stunde; nach Schulschluss der nächste Schultag |
| Karteikarten | Lernkartei nach Leitner mit einstellbaren Abständen, Übernahme kopierter Listen |
| Lernzeit | Wechsel aus Arbeits- und Pausenabschnitten |
| Stempeluhr | Arbeitszeit je Tag und Woche, auf Wunsch je Aufgabe und mit Sollzeit, Ausgabe als CSV-Datei |
| Haushaltskasse | Budget je Monat mit frei wählbarem Monatsbeginn, feste Ausgaben, Töpfe mit eigener Grenze, verbleibender Betrag je Tag, Ausgabe als CSV-Datei |
| Wer ist dran? | wiederkehrende Aufgaben im Haushalt mit Wechsel der zuständigen Person und Erinnerung |
| Hausaufgaben | Fach, Aufgabe und Abgabetag, Kennzeichnung von Tests, Erinnerung am Vortag |
| Mein Tag | Tagesablauf mit Uhrzeiten zum Abhaken, pünktliche Meldung, auf Wunsch Wiederholung und Wochenübersicht |
| Schalter | häufige Einstellungen wie „Nicht stören“, Nachtlicht und Bildschirmfoto als Schaltflächen |
| Alles in Ordnung? | Backup, freier Speicherplatz, Aktualisierungen und Akku in einer Ampel, mit Schaltfläche zur Abhilfe |
| Ordner im Blick | neueste, größte oder alphabetisch erste Einträge eines Ordners, auf Dateiarten begrenzbar |
| Stoppuhr | Zeitmessung mit Runden; läuft auch bei geschlossener Fläche weiter |
| Spielstand | Punkte und gewonnene Runden mehrerer Personen, auf Wunsch mit Zielpunktzahl |
| Dienste | Zustand ausgewählter Dienste von systemd sowie aller ausgefallenen; Neustart über die Rechteabfrage des Systems |
| Fernhilfe | erlaubt oder beendet mit einem Klick, dass eine vertraute Person über RustDesk auf diesem Rechner hilft; endet auf Wunsch von selbst ([Einzelheiten](docs/fernhilfe.md)) |
| Umrechnen | Länge, Gewicht, Küchenmaße, Temperatur, Tempo, Fläche, Zeit, Datenmengen, Druck und Währungen |
| Würfel und Zufall | Würfel, Münze, Ziehen von Namen mit oder ohne Zurücklegen |
| Akkus | Ladestand von Maus, Tastatur, Kopfhörern, Spielgeräten und des Rechners, Fastleeres zuerst |
| Internet | Antwortzeit und Verlauf; bei einer Störung die Angabe, ob Rechner, Router oder Anbieter die Ursache ist |
| Läuft alles? | Erreichbarkeit von Webseiten, Servern und Geräten, Meldung bei Ausfall und Rückkehr |
| Neues von Claude | offene Fragen und Fertiges von Claude Code auf diesem Rechner sowie Benachrichtigungen von claude.ai, je mit dem Namen des Projekts; dazu die Nutzung des Claude-Abos |
| Mein Zuhause | Licht, Heizung, Rollläden, Medien, Kameras mit Livebild, Vollbild, Licht und Sprechfunktion und Saugroboter (Räume, Karte, Saugkraft) aus Home Assistant; auf Wunsch Daten dieses Rechners für Automationen ([Einzelheiten](docs/home-assistant.md)) |

![Die neuen Widgets in der Fläche hinter der Uhr](docs/bilder/widgets-neu.png)

![Zehn weitere Widgets mit Beispieldaten](docs/bilder/widgets-zehn.png)

**Widgets verwalten.** Die Schaltfläche „Verwalten“ hinter dem Stift führt alle Widgets mit ihrem Platz auf; Platz, Einstellungen, Verdoppeln und Löschen sind dort ohne Ziehen erreichbar. Mehrere Zusammenstellungen, etwa für Schule und Zuhause, legen fest, welche Widgets an welcher Stelle erscheinen. Gewechselt wird über Reiter oberhalb der Widgets oder über das Kontextmenü. Inhalte wie Notizen und Listen bestehen nur einmal und gelten in allen Zusammenstellungen; Erinnerungen derzeit nicht gezeigter Widgets bleiben wirksam. Gelöschte Widgets verbleiben samt Inhalt 30 Tage im Papierkorb, höchstens jedoch die 20 zuletzt gelöschten.

![Widgets verwalten: Zusammenstellungen, Platz jedes Widgets und Papierkorb](docs/bilder/widgets-verwalten.png)

**Widgets auf dem Schreibtisch.** Jedes Widget lässt sich über die Nadel, durch Ziehen aus der Fläche oder über „Widget hinzufügen“ im Menü des Schreibtischs dauerhaft ablegen. Dort wird es an jeder freien Stelle angefasst und verschoben, an Kanten und Ecken in der Größe verändert; Kanten rasten am Bildschirmrand und aneinander ein, mit gedrückter Alt-Taste nicht. Je nach Inhalt vergrößert sich die Darstellung oder die Zahl der Einträge. Ein Rechtsklick bietet fünf Lagen an: hinter den Fenstern, immer im Vordergrund sowie angedockt am linken, rechten oder oberen Rand. Angedockte Widgets belegen einen Streifen, den große und angeordnete Fenster frei lassen; dieselbe Wirkung hat das Ziehen, bis das Widget den Rand berührt. Vom Rand gelöst, bleibt es im Vordergrund. Am oberen Rand liegen mehrere Widgets nebeneinander zwischen den seitlich angedockten; ihre Höhe ist dort ohne eigene Vorgabe auf 40 % der freien Fläche begrenzt, darüber hinaus wird gerollt. Sind mehrere Bildschirme angeschlossen, gilt das Andocken für jeden einzeln, auch an der Grenze zwischen zweien: Dort dockt ein Widget an, wenn seine Kante beim Loslassen auf der Grenze liegt. Kontextmenü und Einstellungen des Widgets bieten zusätzlich die Wahl des Bildschirms. Die Nadel neben dem Zahnrad wechselt zwischen Vordergrund und Hintergrund. Gelöscht wird ein Widget an jedem Ort über das x in seiner Ecke, das Kontextmenü oder seine Einstellungen; anschließend lässt es sich samt Inhalt über eine Meldung, in der Fläche hinter der Uhr über eine Schaltfläche, zurückholen. „Alle Widgets festhalten“ sperrt Lage und Größe und blendet das x aus. Gespeichert werden Bildschirm, nächstgelegene Ecke und Abstand, sodass ein Widget nach einem Wechsel der Auflösung erreichbar bleibt.

**Widgets am Rand verstecken.** Sobald ein Widget am Bildschirmrand angedockt ist, erscheint neben der Uhr ein Knopf. Ein Klick darauf blendet alle angedockten Widgets aus und gibt den Platz an die Fenster zurück, ein weiterer stellt sie mit unveränderter Lage, Größe und Füllung wieder her. Dasselbe bewirken `Win + Umschalt + W`, das Menü des Schreibtischs und `rastona tue randwidgets`. Der Zustand bleibt über die Abmeldung hinaus erhalten; wird ein weiteres Widget angedockt, erscheinen alle wieder. Der Knopf lässt sich unter „Anpassen“ abschalten.

![Widgets auf dem Schreibtisch, rechts angedockt](docs/bilder/widgets-schreibtisch.png)

**Hinweise in Widgets.** Fehlt eine Einrichtung, etwa ein verbundener Kalender, nennt das Widget den nächsten Schritt mit einer Schaltfläche dorthin. Das Kreuz blendet den Hinweis dauerhaft aus. Die Hinweise zählen zu den Lerntipps: Sie entfallen, wenn diese abgeschaltet sind, und kehren mit „Alle Lerntipps noch einmal“ zurück.

**Aufteilung mit der Maus.** Wird ein Fenster an den oberen Bildschirmrand gezogen, erscheinen dort bis zu sechs verkleinerte Aufteilungen (Hälften, Drittel, zwei Drittel, Viertel und Mischformen; auf hochkant stehenden Bildschirmen drei). Wird das Fenster auf einem Feld losgelassen, nimmt es diesen Platz ein; eine Vorschau zeigt ihn vorher in voller Größe. Am äußersten Rand losgelassen, wird es wie bisher ganz groß. Der Schalter dafür steht unter Einstellungen → Fenster → Andocken. Solange sich Fenster selbst ordnen, entfällt die Auswahl für sie.

**Reiter aus dem Browser.** Ein aus dem Browser herausgezogener Reiter wird noch während des Ziehens zu einem eigenen Fenster. Rastona behandelt es sofort wie jedes andere: In derselben Bewegung lässt es sich auf einen anderen Bildschirm führen und dort am Rand oder auf einem Feld der Auswahl ablegen. Zeigt die Maus auf die Reiter eines anderen Fensters desselben Browsers, hat das Einfügen Vorrang vor der Auswahl.

![Auswahl der Aufteilungen beim Ziehen eines Fensters](docs/bilder/platzwahl.png)

**Selbstordnende Fenster.** Win + O oder der Schalter „Neue Fenster bekommen einen Platz“ (Einstellungen → Fenster) teilt den Bildschirm lückenlos unter allen Fenstern auf; ab Werk ist die Funktion ausgeschaltet. Ein neues Fenster übernimmt die Hälfte des zuletzt aktiven, nach dem Schließen fällt der Platz an den Nachbarn zurück. Beim Ausschalten kehren die Fenster an ihre vorherige Lage zurück.

![Vier Fenster, die sich selbst geordnet haben](docs/bilder/ordnen.png)

| Eingabe | Wirkung bei eingeschaltetem Ordnen |
|---|---|
| Win + Pfeil, Win + Umschalt + Pfeil | mit dem Nachbarn tauschen; ohne Nachbarn an die linke oder rechte Kante oder auf den nächsten Bildschirm |
| Win + Q / W / A / S | mit dem Fenster in dieser Ecke tauschen |
| Win + Z | zwischen nebeneinander und übereinander wechseln |
| Titelleiste ziehen | mit dem Fenster unter der Maus tauschen, auch auf einem anderen Bildschirm |
| Fensterrand ziehen | Platz verteilen; die Nachbarn geben nach |

Jede Arbeitsfläche und jeder Bildschirm hat eine eigene Aufteilung. Verkleinerte Fenster behalten ihre Stelle, ganz große verlassen sie nur vorübergehend. Rückfragen, Fenster mit fester Größe, Fenster mit einer Platzregel und solche, die „immer vorn“ bleiben, schweben frei. Kleinste Fenstergrößen werden beachtet; unterschritte ein weiterer Platz 300 × 180 Bildpunkte, bleibt das neue Fenster ungeordnet. Fenster ohne eigene Angabe behalten mindestens 150 × 90 Bildpunkte; eine Drehung oder Verschiebung, für die der Platz nicht reicht, unterbleibt mit einem Hinweis. Unter „Erweitert“ stehen drei Aufteilungen (halbieren, ein großes mit Reihe daneben, gleich breite Spalten), die Beschränkung auf bestimmte Arbeitsflächen und eine Ausnahmeliste für Programme bereit. „Beim Ordnen: mehr Platz“ und „weniger Platz“ lassen sich eigenen Tasten zuweisen. Endlosband und selbstordnende Fenster schließen einander aus. Vorbild ist die automatische Anordnung von Pop!_OS; Programmtext wurde nicht übernommen.

**Endlosband.** Für erfahrene Personen steht unter „Fenster ordnen“ eine fortlaufende Fensterreihe zur Wahl, von der zwei oder drei Fenster zugleich sichtbar sind. Win + ← / → blättert, mit Umschalt rückt das Fenster weiter. Die Vorgabe ist „Aus“.

**Dateien.** Win + E öffnet den eigenen Dateimanager „Dateien“, der Farben und Rundungen des Skins auch bei geöffnetem Fenster sofort übernimmt. Er umfasst Reiter, eine Seitenleiste mit Laufwerken und deren Füllstand, eine Startseite, drei Ansichten (Kacheln, Liste, große Bilder), eine Vorschau an der Seite sowie eine Schnellansicht mit der Leertaste. Ordner lassen sich einfärben und als Lieblingsordner in die Seitenleiste aufnehmen. Der Schalter „Ordner | Pfad“ legt dauerhaft fest, ob der Ort als anklickbare Ordnerfolge oder als bearbeitbarer Text mit Vorschlägen erscheint; Strg + L öffnet das Textfeld einmalig. F1 zeigt alle Tasten.

**Netzlaufwerke.** Ordner auf anderen Rechnern stehen in der Seitenleiste als Links bereit, auch ohne bestehende Verbindung. Gespeichert wird nur die Adresse; Name und Passwort fragt „Dateien“ beim Verbinden ab ([Einzelheiten](docs/netzlaufwerke.md)).

Kopieren, Verschieben und Löschen laufen im Hintergrund mit Fortschrittsanzeige. Bei gleichen Namen fragt das Programm nach, statt zu überschreiben. Verschieben, Umbenennen, Kopieren und Löschen in den Papierkorb lassen sich mit Strg + Z zurücknehmen; ersetzte und endgültig gelöschte Dateien nicht.

![Der Dateimanager in drei Skins: Startseite, große Bilder, Kacheln und Liste](docs/bilder/dateien.png)

In der Grundeinstellung zeigt die Werkzeugleiste ausschließlich Schaltflächen, die sich auf die aktuelle Auswahl anwenden lassen, und das Kontextmenü beschränkt sich auf die gebräuchlichen Befehle; alles Übrige liegt unter „Weitere“.

**Erweitert.** Der Eintrag „Erweitert …“ im Menü „⋯“ (Strg + Komma) enthält Einstellungen zu Anzeige und Bedienung: Spalten, Zeilenabstand, Dateiendungen, Öffnen mit einem Klick, Ansicht je Ordner, Wiederherstellen der Reiter und weitere. Der Schalter „Werkzeuge für Experten“ ist ab Werk ausgeschaltet, entspricht dem Schalter „Für Experten“ der Einstellungen und ergänzt:

| Funktion | Aufruf |
|---|---|
| Denselben Ordner daneben öffnen; Kopieren und Verschieben in die andere Hälfte; Vergleich beider Ordner | F3; Umschalt + F5, Umschalt + F6; Menü „⋯“ |
| Befehlspalette mit allen Befehlen und Schaltern | Strg + Umschalt + P |
| Filter für den gezeigten Ordner, Auswahl nach Muster | Strg + Umschalt + F, Strg + S |
| Umbenennen nach Muster mit Vorschau: Platzhalter, Suchen und Ersetzen, reguläre Ausdrücke | Umschalt + F2 |
| Befehlszeile im gezeigten Ordner, Terminal | Strg + Punkt, Umschalt + F4 |
| Übergeordnete Ordner als Spalten | Strg + 4 |
| Etiketten im erweiterten Attribut `user.xdg.tags` | Strg + E |
| Rechte (auch oktal und rekursiv) und Prüfsummen (MD5, SHA-1, SHA-256, SHA-512) | Eigenschaften |
| Doppelte Dateien suchen; vorgewählt sind alle Exemplare außer dem ältesten | Menü „⋯“ → Werkzeuge |
| Verknüpfungen, Verbindung zu Servern, Öffnen mit Verwaltungsrechten, Stand von Git | Menüs, Befehlspalette |
| Eigene Aktionen im Kontextmenü, frei belegbare Tasten | „Erweitert …“ |

![„Erweitert“: geteiltes Fenster, Umbenennen nach Muster, Einstellungen und Befehlspalette](docs/bilder/dateien-erweitert.png)

Eigene Aktionen und die Befehlszeile ersetzen `%f` (erste gewählte Datei), `%F` (alle), `%n` (Name) und `%d` (Ordner). Dateinamen werden der Shell als Argumente übergeben und nicht in den Befehlstext eingesetzt; ein Name mit Sonderzeichen kann daher keinen Befehl auslösen. Dieser Schutz endet, wo ein Befehl seinen Text ein zweites Mal auswerten lässt, etwa mit `eval`, `sh -c` oder `ssh`. Steht ein Platzhalter erkennbar in einem solchen Text, wird der Befehl nicht ausgeführt; dazu zählt auch `echo %f | sh`. Umwege über eigene Skripte oder Variablen erkennt die Prüfung nicht. Sicher ist die Übergabe als Argument: `sh -c 'cat "$1"' _ %f` statt `sh -c 'cat %f'`. Die Anzeige von Git setzt je Ablage eine einmalige Zustimmung voraus, weil `git status` in der Ablage hinterlegte Filter ausführt.

**Fremde Dateien.** Vorschaubilder und den Schnellblick auf Bilder erzeugt ein eigener Vorgang ohne Netz und ohne Zugriff auf andere Dateien (`rastona/bildkasten.py`); jedes Bild wird in einem eigenen Unterprozess gelesen. Vorschauprogramme des Systems, etwa für PDF und Videos, laufen in derselben Abschottung und setzen `bubblewrap` voraus. Ist keine Abschottung möglich, zeigt „Dateien“ das Symbol des Dateityps. Eine Starterdatei (`.desktop`) außerhalb der Ordner für installierte Programme wird erst nach Zustimmung ausgeführt; das Fenster nennt Datei, angegebenen Namen und Befehl. Die Zustimmung gilt für genau diesen Inhalt. Starter, die mit einem installierten Programm übereinstimmen oder denselben Befehl enthalten (dann startet der Eintrag des Startmenüs, mit dessen Namen und Symbol), und Verknüpfungen zu bereits eingetragenen Servern sind ausgenommen.

Das Suchfeld versteht Platzhalter und Angaben wie `*.jpg`, `typ:bild`, `endung:pdf`, `größe:>10mb`, `seit:7t`, `vor:2025`, `inhalt:Wort` und `re:Ausdruck`; mehrere Angaben gelten gemeinsam.

„Dateien“ ist nur innerhalb von Rastona das Programm für Ordner (`rastona-mimeapps.list`); andere Oberflächen behalten ihre Vorgabe. Unter Einstellungen → Standardprogramme lässt sich stattdessen ein anderer Dateimanager wählen. Nemo erhält in Rastona weiterhin die Farben des Skins und, sofern `nemo-python` vorhanden ist, denselben Schalter „Ordner | Pfad“.

**Backup.** Das Programm „Backup“ sichert die persönlichen Dateien verschlüsselt auf eine USB-Platte, in einen Ordner oder in einen Speicher im Netz. Nach jedem Lauf holt es zufällig gewählte Dateien zur Probe zurück und vergleicht sie; erst dann gilt die Sicherung. Beim Zurückholen wird nichts ohne ausdrückliche Wahl überschrieben. Ein Rettungszettel öffnet das Backup, falls das Passwort vergessen ist. Der „Rückweg nach Updates“ legt auf Wunsch vor jedem Update einen Sicherungspunkt des Systems an, zu dem sich zurückkehren lässt. Beides ist ab Werk ausgeschaltet. Die Arbeit leisten die freien Programme restic und Timeshift. Verfahren, Grenzen und Prüfstand: [Backup und Rückweg](docs/backup.md).

![„Backup“: Übersicht, Zurückholen und Rückweg nach Updates](docs/bilder/backup.png)

**Fresser.** Das Programm „Fresser“ stellt dar, was Speicherplatz, Arbeitsspeicher und Prozessor belegt. Jede Kachel steht für einen Ordner, eine Datei oder ein Programm; ihre Fläche entspricht dem Anteil am Gesamtwert (verschachtelte Flächenkarte nach dem Verfahren „squarified treemap“). Vorbild der Ansicht für den Speicherplatz ist [Disktree](https://github.com/tobi/disktree) von Tobias Lütke, enthalten in Omarchy 4.5; Programmtext wurde nicht übernommen. Die Ansichten für Arbeitsspeicher und Prozessor übertragen das Prinzip auf laufende Programme.

![„Fresser“: Speicherplatz, Arbeitsspeicher, Prozessor und Widget](docs/bilder/fresser.png)

| Ansicht | Messgröße | Handlung |
|---|---|---|
| Speicherplatz | belegte Blöcke je Datei wie bei `du -x`; feste Verknüpfungen zählen einmal, andere Laufwerke nicht | Vormerken mit der Leertaste, Entf wirft in den Papierkorb, Strg + Z holt zurück |
| Arbeitsspeicher | anteilig aufgeteilter Speicher (PSS) aller Vorgänge eines Programms; bei fremden Vorgängen näherungsweise ohne gemeinsam genutzten Speicher | Programm beenden |
| Prozessor | Rechenzeit im Verhältnis zur Leistung aller Kerne, geglättet | Programm beenden |

Schraffierte Kacheln kennzeichnen Zwischenspeicher, Papierkorb und Programmbausteine wie `node_modules`, die sich in der Regel ohne Verlust entfernen lassen. Die Fläche „Frei“ ist im Arbeitsspeicher zugunsten der Lesbarkeit auf etwa ein Drittel der Breite begrenzt; das unverzerrte Verhältnis zeigt der Balken darüber.

Nicht löschbar sind Systemdateien, eingebundene Laufwerke, der persönliche Ordner, seine Standardordner und die Ablagen der Programmeinstellungen; ihr Inhalt lässt sich einzeln vormerken. Vollständig gesperrt sind Schlüssel und Schlüsselbünde (`~/.ssh`, `~/.gnupg`, `~/.password-store`, `keyrings`) sowie Papierkörbe. Die Regeln gelten für den aufgelösten Pfad und lassen sich daher nicht über symbolische Verweise umgehen. Vor Profilen von Browsern und anderen Programmdaten steht ein Hinweis. Unmittelbar vor dem Wegwerfen werden Gerät und Inode mit der Messung verglichen; wurde das Objekt inzwischen ausgetauscht, unterbleibt der Vorgang. Endgültig löscht „Fresser“ nichts. Platz wird deshalb erst frei, wenn der Papierkorb geleert ist. Beim Beenden werden Programme mit Fenster zum Schließen aufgefordert und können nach ungesicherten Dateien fragen (die Zuordnung liefert die X-Resource-Erweiterung, auch für abgeschottete Programme mit eigenem Nummernraum); Programme ohne Fenster erhalten SIGTERM. Reagiert ein Programm nicht, erscheint „Sofort beenden“ (SIGKILL). Bestandteile des Systems und von Rastona sind davon ausgenommen.

Aufzurufen ist „Fresser“ über das Startmenü, Win + X, das Kontextmenü eines Ordners oder Laufwerks in „Dateien“, Einstellungen → Speicherplatz und das gleichnamige Widget. Mit dem Schalter „Für Experten“ kommen Kachelgröße nach Dateilänge oder Anzahl, Farbe nach Alter, bis zu vier Ebenen und die Liste einzelner Vorgänge hinzu. Eine eigene Taste lässt sich unter Einstellungen → Tasten und Tipps vergeben.

```sh
rastona fresser                          # zuletzt gezeigte Ansicht
rastona fresser platte ~/Bilder          # Speicherplatz in diesem Ordner
rastona fresser ram                      # Arbeitsspeicher; ebenso: cpu
```

**Letzter Platz.** Jedes Programm öffnet sich dort, wo sein Fenster zuletzt geschlossen wurde, mit derselben Größe und auf demselben Bildschirm. Das gilt für alle Programme ohne Ausnahmeliste; unterschiedliche Fensterarten eines Programms (etwa Postfach und neue Nachricht in Thunderbird) und jeder Server im Terminal haben eigene Plätze. Hälften, Viertel und ganz große Fenster richten sich nach der jeweils freien Fläche, Leisten und angedockte Widgets bleiben also unverdeckt. Liegt an der Stelle bereits ein Fenster des Programms, erhält das neue einen anderen Platz. Wurde ein Fenster nie bewegt, merkt sich Rastona nur den Ort und überlässt die Größe dem Programm. Nicht betroffen sind Dialoge, herausgezogene Reiter, Fenster, die immer vorn liegen, sowie Vollbild; Fensterregeln, Setups und selbstordnende Fenster haben Vorrang. In der Expertenansicht lässt sich unter Einstellungen, „Fenster“, „Neue Fenster erscheinen“ ein anderes Verhalten wählen. Die Plätze stehen in `~/.cache/rastona/fensterplaetze.json`.

**Terminal.** Win + T öffnet das eigene Programm „Terminal“. Seine Reiter verhalten sich wie in einem Browser: Sie lassen sich umsortieren, mit der Maus zu einem eigenen Fenster herausziehen und in die Reiterreihe eines anderen Fensters zurücklegen. Wird ein Reiter über der Fläche eines Terminals losgelassen, teilt er sie; eine Markierung zeigt vorher die Seite an. Die Knöpfe neben den Reitern halbieren oder vierteln das Fenster. Beim Zurückschalten wird jedes überzählige Terminal zu einem Reiter und kehrt beim nächsten Teilen an seinen Platz zurück. Sind darüber hinaus weitere Terminals offen, fragt das Fenster beim Halbieren und Vierteln, womit die neuen Plätze gefüllt werden: mit den offenen Reitern, mit einzeln angehakten Terminals (auch aus anderen Fenstern; der Rest beginnt neu) oder ausschließlich mit neuen. Unter Einstellungen, „Terminal“, „Beim Halbieren und Vierteln“ lässt sich die Antwort in der Expertenansicht fest vorgeben. Laufende Programme bleiben bei allen Umzügen erhalten, weil sämtliche Fenster zu einem Vorgang gehören.

| Tasten im Terminal | Wirkung |
|---|---|
| Strg + Umschalt + 2 / 4 / 1 | halbieren / vierteln / nur eins, die übrigen werden zu Reitern |
| Strg + Umschalt + Pfeil | nur das aktive Feld in diese Richtung teilen |
| Alt + Pfeil | zum benachbarten Feld wechseln |
| Strg + Umschalt + T, Strg + Tab, Alt + 1 … 9 | neuer Reiter, nächster Reiter, bestimmter Reiter |
| Strg + Umschalt + O | als eigenes Fenster herausnehmen; im Einzelfenster: zurück als Reiter |
| Strg + Umschalt + S | Liste der Server, Auswahl mit der Ziffer |
| Strg + Umschalt + C / V / F / W | kopieren / einfügen / suchen / schließen |
| Strg + Umschalt + A | vollständige Ausgabe des letzten Befehls kopieren |

![Terminal: geteiltes Fenster mit Serverleiste; ein Reiter wird zum Teilen abgelegt](docs/bilder/terminal.png)

**Letzte Ausgabe.** Strg + Umschalt + A legt die vollständige Ausgabe des zuletzt ausgeführten Befehls in die Zwischenablage, einschließlich des nach oben gerollten Teils; eine Markierung ist nicht erforderlich. Befehle ohne Ausgabe werden übersprungen, bei einem laufenden Befehl wird der bisherige Teil kopiert. Eine Einbindung in die Shell entfällt: Das Terminal merkt sich die Zeile jeder Eingabetaste und erkennt die folgende Eingabezeile, daher gilt die Taste auch für SSH-Verbindungen und Programme wie Python. Grenzen: Auf entfernten Rechnern muss die Eingabezeile mit einem üblichen Zeichen enden (`$`, `#`, `%`, `>`, `❯`, `➜`, `λ`, `»`). In Sitzungen von `tmux` („Läuft weiter“) ist nur der sichtbare Teil erreichbar; fehlt der Anfang, weist das Terminal darauf hin.

**Server.** Unter den Reitern stehen die eigenen Server als Knöpfe; ein Klick öffnet die SSH-Verbindung in einem neuen Reiter, ein mittlerer Klick neben dem aktiven Terminal. Namen aus `~/.ssh/config` (einschließlich `Include`) erscheinen ohne weiteres Zutun, Git-Dienste wie GitHub ausgenommen; die Datei selbst wird nicht verändert. Weitere Server lassen sich über „+“ eintragen, auch durch Einfügen eines vollständigen Aufrufs wie `ssh -p 2222 name@rechner`. In Rastona-Sitzungen ist jeder Server zugleich ein Programm: Er erscheint in Startmenü, Suche und Befehlsfeld, lässt sich an die Leiste heften und mit Win + Strg + Ziffer öffnen.

Wird neben einem Server geteilt, erscheint im neuen Feld zunächst eine Auswahl: „Dieser Rechner“ (Eingabe) oder einer der Server (Ziffer oder Klick). Ein Klick in der Serverleiste füllt ebenfalls das erste freie Feld. Neben einem gewöhnlichen Terminal entsteht weiterhin sofort ein zweites im selben Ordner.

Über Rechtsklick auf einen Server, „Eigener Ordner für die Server …“, lassen sich alle Server als Dateien in einem frei wählbaren Ordner führen (Vorschlag: `~/Server`). Ab dann gilt ausschließlich dessen Inhalt: Der Dateiname ist der Name des Knopfes, Umbenennen und Löschen wirken sofort, ein Doppelklick verbindet. Vorhandene Verknüpfungen (`.desktop`) werden erkannt, sofern sie `ssh` mit höchstens Benutzername und Anschluss aufrufen oder auf `ssh://` verweisen; ausgewertet wird nur die Adresse, der Aufruf in der Datei wird nicht ausgeführt. Enthält eine nicht von Rastona geschriebene oder nachträglich geänderte Datei einen Befehl für den Server (`X-Rastona-Befehl`), zeigt das Terminal ihn vor dem Verbinden im Wortlaut an und führt ihn nur nach Zustimmung aus. Platz und Ziffer eines Servers gelten nur zusammen mit seiner Adresse: Wer die Adresse in der Datei von Hand ändert, erhält einen neuen Eintrag am Ende der Reihe. `~/.ssh/config` bleibt unverändert, dort neu hinzugekommene Server lassen sich über dasselbe Menü nachholen.

**Beginn und Arbeitsplätze.** Unter Einstellungen, „Terminal“, „Beginnt mit“ ist wählbar, ob ein neues Fenster ungeteilt, halbiert oder geviertelt erscheint oder mit einem Arbeitsplatz beginnt. Ein Arbeitsplatz ist eine benannte Aufteilung: „⋯“, „Arbeitsplatz speichern …“ übernimmt Reiter, Aufteilung und Größenverhältnisse des Fensters und erlaubt je Feld die Wahl von Ziel (dieser Rechner oder ein Server), Startbefehl und Weiterlaufen. Danach steht er als Knopf in der Serverleiste sowie als Programm in Startmenü, Suche und Leiste.

Beim Öffnen werden Verbindungen und Shells neu aufgebaut, lokale Felder im gemerkten Ordner. Laufende Programme und die Ausgabe bleiben nur in Feldern erhalten, für die „Läuft weiter“ gewählt ist: Sie arbeiten in einer Sitzung von `tmux`, das auf dem jeweiligen Rechner vorhanden sein muss, und überstehen keinen Neustart dieses Rechners. Fehlt `tmux`, erscheint ein Hinweis und das Feld beginnt neu. Ordner und Browser aus gemischten Fenstern werden noch nicht gespeichert.

Ein zweites Terminal zum selben Server nutzt die bestehende Verbindung mit (OpenSSH `ControlMaster`, fünf Sekunden Nachlauf) und fragt nicht erneut nach dem Passwort. „Ohne Passwort anmelden …“ im Kontextmenü eines Servers erzeugt bei Bedarf einen Schlüssel (Ed25519) und überträgt ihn mit `ssh-copy-id`. Rastona speichert keine Passwörter; `~/.config/rastona/server.json` enthält Name, Adresse, Farbe und den wahlweisen Befehl nach der Anmeldung und ist nur für die angemeldete Person lesbar. Adressen werden geprüft und ohne Zwischenschritt über eine Shell an `ssh` übergeben.

**Guake.** Das ausklappbare Terminal Guake lässt sich in Rastona wie gewohnt mit F12 benutzen. Aus Startmenü und Suche klappt es sofort auf; sein eigener Starteintrag wartet dagegen unsichtbar auf F12. Einträge der Zwischenablage (Win + V) gelangen in das geöffnete Guake und nicht in das Fenster dahinter. Verschwindet ein ausklappbares Terminal beim Verlassen von selbst (in Guake einstellbar, bei `xfce4-terminal --drop-down` und `qterminal -d` üblich), liegt der Text stattdessen zum Einfügen bereit; Win + Alt + Ziffer fügt ohne Liste direkt ein. Soll Guake mit der Anmeldung starten, gehört es unter Einstellungen, „Autostart“ in die Liste: Seinen Eintrag in `~/.config/autostart` löscht Guake beim Start selbst, solange „Start Guake at login“ in seinen Einstellungen ausgeschaltet ist.

**Symbole neben der Uhr.** Angezeigt werden Symbole nach dem heutigen Verfahren (StatusNotifierItem), die von Linux Mint (XApp) und die älterer Programme (System Tray mit XEmbed), etwa von Guake oder Java-Programmen. Ältere Programme liefern dafür ein eigenes kleines Fenster; Rastona hält es unsichtbar, zeichnet seinen Inhalt in die Leiste und gibt Klicks weiter. Läuft bereits ein anderes Programm, das solche Symbole sammelt, überlässt Rastona sie ihm.

**Gemischte Reiter und geteilte Fenster.** Ordner, Terminals und Browser lassen sich in einem Fenster nebeneinander als Reiter führen. Der Pfeil neben „+“ bietet in „Dateien“ und im Terminal alle drei an und nennt in „Dateien“ zusätzlich offene Terminal- und Browserfenster, die sich hereinholen lassen. Nimmt ein Terminalfenster einen Ordner oder den Browser auf, tritt an seine Stelle ein Fenster von „Dateien“, das alle Reiter übernimmt. Durch Herausziehen wird ein Reiter zu einem eigenen Fenster, ebenso lässt er sich in die Reiterreihe eines anderen Fensters legen. Laufende Befehle und geöffnete Seiten bleiben dabei erhalten. Dateien, die auf einen Terminalreiter gezogen werden, fügt das Terminal als Pfad ein.

| Tasten | Wirkung |
|---|---|
| Alt + T, Alt + B (vor einem Ordner) | Terminal in diesem Ordner, Browser als Reiter |
| Strg + Umschalt + E, Strg + Umschalt + B (im Terminal) | Ordner, Browser als Reiter |
| Alt + 1 … 9, Alt + Bild auf / ab | zu einem bestimmten Reiter, zum vorigen oder nächsten |
| Strg + Umschalt + 2 / 4 / 1 | halbieren / vierteln / nur eins, die übrigen Felder werden zu Reitern |
| F6 | zum nächsten Feld wechseln |
| Strg + W (vor einem Ordner) | das aktive Feld schließen, bei ungeteiltem Fenster den Reiter |

![Ein Fenster mit Ordner, Terminal und Browser als Reitern](docs/bilder/gemischte-reiter.png)

„Dateien“ lässt sich wie das Terminal innerhalb eines Fensters halbieren und vierteln, über zwei Knöpfe oben rechts oder dieselben Tasten. Jedes Feld nimmt einen Ordner, ein Terminal oder den Browser auf. Neben einem Ordner fragt ein neues Feld „Was soll hier hin?“, neben einem Terminal entsteht ein weiteres. Wird die Teilung aufgehoben, bleiben die übrigen Felder als Reiter erhalten und kehren beim erneuten Teilen an ihren Platz zurück. Der Pfeil in der Namenszeile eines Feldes tauscht den Inhalt aus, teilt das Feld weiter oder macht es zu einem eigenen Reiter. Ein Reiter, der auf die Fläche gezogen wird, legt sich an die nächstgelegene Kante des Feldes unter dem Mauszeiger; in der Feldmitte losgelassen, wird er zu einem eigenen Fenster. Die Fugen zwischen den Feldern sind verschiebbar. Im Terminal bietet das Kontextmenü an, einen Ordner oder den Browser daneben zu öffnen.

![Ein geviertelter Reiter mit zwei Ordnern, Terminal und Browser](docs/bilder/dateien-geteilt.png)

Als Browser dient der im System eingestellte (Einstellungen → Standardprogramme) mit seinen Lesezeichen, Erweiterungen und Anmeldungen. Rastona bettet sein Fenster ein und bringt keinen eigenen Browser mit; die Reiter des Browsers selbst erscheinen deshalb als zweite Reihe darunter. Endet „Dateien“ unerwartet, kehren Terminals und Browser als eigene Fenster auf den Bildschirm zurück.

```sh
rastona terminal ~/Bilder                # Terminal in diesem Ordner
rastona terminal --arbeitsplatz NAME     # gespeicherte Aufteilung öffnen
rastona terminal --server NAME           # Server öffnen, auch mit seiner Nummer
rastona terminal -- htop                 # Befehl in einem eigenen Fenster
```

## KI-Helfer

Rastona enthält keine eigene KI, sondern startet einen Helfer im Terminal: Claude Code, Codex, GitHub Copilot, Antigravity, Mistral Vibe, OpenCode, in der Expertenansicht auch Grok Build, Qwen Code oder einen selbst eingetragenen Befehl. Die Funktion ist ab Werk ausgeschaltet. Die meisten Helfer setzen ein eigenes Konto voraus und können Kosten verursachen.

![Freigabestufen der KI](docs/bilder/ki.png)

**Einrichtung.** Die Einstellungsseite „KI-Helfer“ zeigt je Helfer, ob er installiert und, soweit erkennbar, angemeldet ist und welches Konto er voraussetzt. „Einrichten“ öffnet ein Terminal mit zwei Schritten: Nach Anzeige der Herkunft und ausdrücklicher Zustimmung lädt Rastona das Installationsprogramm des Herstellers vollständig herunter und führt es ohne Verwaltungsrechte aus; anschließend beginnt die Anmeldung beim Anbieter. Der Inhalt des Installationsprogramms wird von Rastona nicht geprüft. Die Anmeldung ist auch dann einmal erforderlich, wenn der Helfer außerhalb von Rastona bereits benutzt wird, weil er in der Abschottung einen eigenen persönlichen Ordner besitzt. In der Stufe „Alles“ gilt dagegen die vorhandene Anmeldung. Weitere Schritte oder ein Neustart sind nicht notwendig. Zugangsdaten verarbeitet allein der Helfer.

![Auswahl der KI-Helfer](docs/bilder/ki-helfer.png)

**Freigabestufen.** Die Stufe wird in der Klappe „KI-Helfer“ (Win + Umschalt + J) oder in den Einstellungen gewählt. Ordner und Programme werden dort mit „Hinzufügen“ ergänzt. Ein Wechsel der Stufe oder der Entzug eines Ordners beendet laufende Helfer; ein ergänzter Ordner gilt ab dem nächsten Start. Der Schalter „darf ändern“ beschränkt einen Ordner auf lesenden Zugriff; der Schreibschutz wird durch die Einbindung im Namensraum durchgesetzt. Unterordner eines freigegebenen Ordners werden nicht gesondert geführt; führt ein gespeicherter Pfad inzwischen an einen anderen Ort, etwa durch einen symbolischen Verweis, wird er nicht freigegeben.

| Stufe | Umfang | Durchsetzung |
|---|---|---|
| Aus | kein Start; laufende Helfer werden beendet | Rastona |
| Nur reden | Antworten; kein Zugriff auf persönliche Dateien und laufende Programme | Abschottung durch Rastona |
| Bestimmte Ordner | zusätzlich Lesen und, sofern je Ordner erlaubt, Schreiben in den gewählten Ordnern | Abschottung durch Rastona |
| Bestimmte Programme | zusätzlich Bedienung der freigegebenen Programme auf einem eigenen Bildschirm; freigegebene Ordner gelten auch hier | Abschottung durch Rastona |
| Alles | sämtliche Rechte der angemeldeten Person | keine; es gelten nur die Rückfragen des Helfers selbst |

**Abschottung.** Der Helfer läuft mit [bubblewrap](https://github.com/containers/bubblewrap) in eigenen Namensräumen mit eigenem persönlichen Ordner (`~/.local/share/rastona/ki`). Weitere Namensräume kann er darin nicht anlegen (bubblewrap ab 0.8); freigegebene Programme dürfen es, da Browser ihre eigene Abschottung darauf aufbauen. Verbindungen führen ausschließlich über einen Vermittler von Rastona, der öffentliche Adressen an den Ports 80 und 443 zulässt und das Heimnetz sperrt. Verweigert das System die Abschottung, startet der Helfer nicht; `rastona ki pruefen` nennt den Grund. Freigegebene Programme starten ohne die Anmeldungen, Lesezeichen und Dateien der angemeldeten Person. Umgebungsvariablen und Kernel-Schlüsselbund der Sitzung bleiben dem Helfer verborgen, ausgenommen die Zugangsschlüssel, die er selbst benötigt (etwa `ANTHROPIC_API_KEY`).

**Kontrolle.** Der Not-Aus (Win + Esc) hält alle über Rastona gestarteten Helfer einschließlich ihrer Hintergrundprozesse an und schaltet die KI ab. Er wirkt auch, wenn ein geöffnetes Menü die Tastatur beansprucht oder die Einstellung nicht gespeichert werden kann. Verlangt ein Helfer in der Stufe „Alles“ über Rastona Verwaltungsrechte, nennt die Passwortfrage seinen Namen und den vollständigen Befehl; Zeilenumbrüche und unsichtbare Zeichen werden darin sichtbar. Vorgewählt ist „Nein“. Befehle mit mehr als 4000 Zeichen lehnt Rastona ab.

**Zusätzliche Grenzen.** Folgende Einschränkungen lassen sich unabhängig von der Stufe wählen; Verschärfungen wirken auch auf laufende Helfer:

| Grenze | Wirkung |
|---|---|
| Internet | gesamtes öffentliches Internet oder ausschließlich der Anbieter des Helfers; Experten ergänzen erlaubte und stets gesperrte Adressen |
| Dauer | beendet einen Helfer nach einer Minute bis zwei Stunden |
| Nach dem Anmelden aus | jede Sitzung beginnt mit ausgeschalteter KI |
| Sehen, Bedienen (Experten) | untersagt in der Stufe „Bestimmte Programme“ Bildschirmfotos oder Maus und Tastatur |
| Verwaltungsrechte (Experten) | lehnt entsprechende Bitten in der Stufe „Alles“ ohne Rückfrage ab |
| Zugangsschlüssel (Experten) | gibt keine Umgebungsvariablen weiter, die einem der Helfer als Schlüssel dienen oder deren Name auf Zugangsdaten hinweist (etwa `…_TOKEN`, `…_KEY`); in der Stufe „Alles“ bleiben Schlüssel in Dateien dennoch lesbar |
| Höchste Stufe | von der Verwaltung des Rechners für alle oder einzelne Konten festgelegt (`sudo rastona ki grenze`, `/etc/rastona/ki.json`); darüber bleibt die KI aus. Eine beschädigte Datei schaltet die KI für alle aus und wird nicht überschrieben |

Die Beschränkung des Internets beruht auf dem Rechnernamen, den der Helfer beim Verbindungsaufbau nennt, und wird vor der Namensauflösung in vereinheitlichter Schreibweise geprüft. Bestehen Regeln für Adressen, muss eine verschlüsselte Verbindung zusätzlich in ihrer Eröffnungsnachricht (TLS, Server Name Indication) denselben Namen nennen; bei unverschlüsselten Anfragen setzt Rastona die Zielangabe (`Host`) selbst und leitet je Verbindung genau eine Anfrage weiter. Der verschlüsselte Inhalt bleibt Rastona verborgen. Ein Umweg innerhalb der Verschlüsselung über Server, die mehrere Webseiten gemeinsam ausliefern, ist deshalb nicht vollständig auszuschließen; verschlüsselte Namensangaben (ECH) erkennt Rastona nicht. Beim Anbieter selbst kann ein Helfer Daten ablegen, auch in einem fremden Konto. Dienste, die der Anbieter selbst im Auftrag des Helfers abruft, etwa eine Websuche, erfasst sie nicht. Eine allein durch Namen gesperrte Adresse bleibt bei freigegebenem Internet über ihre IP-Adresse erreichbar. In der Stufe „Alles“ sind Grenzen für Ordner, Internet, Sehen und Bedienen nicht durchsetzbar. Die Höchststufe betrifft ausschließlich über Rastona gestartete Helfer, nicht anderweitig installierte Programme. Geladene Sicherungen und Profile ändern keine dieser Grenzen; Ordner- und Programmfreigaben sind daher auf einem neuen Rechner erneut zu wählen.

**Protokoll.** Rastona führt ein Protokoll auf dem eigenen Rechner (`~/.local/state/rastona/ki-protokoll.txt`), dessen Genauigkeit einstellbar ist. Jede Stufe schließt die vorhergehende ein:

| Genauigkeit | Inhalt |
|---|---|
| Nur das Wichtigste | Beginn und Ende, Not-Aus, geänderte Freigaben, alles Abgelehnte, Verwaltungsrechte samt Befehl, in freigegebenen Ordnern angelegte Verweise nach draußen |
| Normal (Vorgabe) | geöffnete Programme, Bildschirmfotos, kontaktierte Internetadressen |
| Genau | jeder Klick und jede Taste, jede Verbindung mit Datenmenge, neue, geänderte und gelöschte Dateien in freigegebenen Ordnern |
| Alles | Mitschnitt des Gesprächs im Terminal (Format asciicast 2, `rastona ki mitschnitt`), nicht jedoch der Anmeldung über „Einrichten“ und des ersten Starts unmittelbar danach |

Von Text, den der Helfer in Programme tippt, wird nur die Länge vermerkt. Ein Mitschnitt enthält dagegen alles, was im Terminal erscheint, gegebenenfalls auch Zugangsdaten. Aufbewahrt werden höchstens 20 Mitschnitte zu je etwa 20 MB sowie zwei Protokolldateien zu je etwa 5 MB. Das Wichtigste steht zusätzlich in einer eigenen Datei (`ki-wichtig.txt`, Schalter „Nur das Wichtigste“), sodass zahlreiche Einzelheiten es nicht verdrängen; je Sitzung werden dort höchstens 200 Ablehnungen einzeln und danach nur ihre Gesamtzahl vermerkt. Dateiänderungen ermittelt Rastona durch Vergleich in Abständen von mindestens zehn Sekunden; eigene Änderungen im selben Zeitraum sind davon nicht unterscheidbar, und bei sehr großen Ordnern entfällt der Vergleich mit einem entsprechenden Vermerk. In der Stufe „Alles“ kann ein Helfer das Protokoll verändern, da er dieselben Rechte wie die angemeldete Person besitzt; Internetverbindungen und Dateiänderungen werden dort nicht erfasst.

![Zusätzliche Grenzen und Protokoll](docs/bilder/ki-protokoll.png)

**Ausblenden.** Der Knopf in der Leiste erscheint wahlweise immer, nur bei eingeschalteter KI (Vorgabe) oder nie. Ist er auf „Nie“ gestellt und die KI ausgeschaltet, entfallen auch ihre Tastenkombinationen, Lernhinweise und Einträge im Befehlsfeld; erreichbar bleibt allein die Einstellungsseite.

**KI dazu fragen.** Bei eingeschalteter KI enthält das Rechtsklickmenü von Dateien in „Dateien“ und von markiertem Text in „Terminal“ den Eintrag „KI dazu fragen …“. In allen anderen Programmen leistet Win + Umschalt + F (oder ein Rechtsklick auf den KI-Knopf der Leiste) dasselbe für den zuletzt markierten Text, da Menüs fremder Programme nicht erweiterbar sind. Eine Klappe zeigt den ermittelten Text; übermittelt wird er erst mit einer Frage. Der Helfer beantwortet sie stets in der Abschottung „Nur reden“ und mit einer Kopie seines persönlichen Ordners, die danach entfällt: Anweisungen, die in einem fremden Text versteckt sind, können seine Einrichtung nicht dauerhaft verändern. Zurückübernommen wird nur eine vom Anbieter erneuerte Anmeldung, sofern Aufbau und Konto der Ausweisdatei unverändert sind.

| Aspekt | Verhalten |
|---|---|
| Unterstützte Dateien | Textdateien, PDF, Word, Excel, PowerPoint, OpenDocument, EPUB; bei Bildern und Scans der per Texterkennung (`tesseract`) gelesene Text; ein einzelnes Bild zusätzlich als Bild, sofern der Helfer das unterstützt und die Einstellung „Darf Bilder ansehen, die ich ihr zeige“ es zulässt |
| Umfang | höchstens zehn Dateien und zusammen 60 kB Text; Kürzungen werden angezeigt |
| Ausgeschlossen | versteckte Dateien und Ordner (auch auf Wechseldatenträgern), Dateien von Passwortverwaltungen, Tabellen mit einer Passwortspalte; Dateien und markierter Text mit erkennbaren privaten Schlüsseln (PEM, PuTTY, WireGuard, age, einige Zugriffstoken). Andere Geheimnisse erkennt Rastona nicht; maßgeblich ist die Vorschau |
| Abschottung | wie „Nur reden“, unabhängig von der gewählten Stufe; der Helfer erhält den Text, keinen Zugriff auf die Datei, und erreicht ausschließlich seinen Anbieter; zusätzlich erlaubte Adressen gelten hier nicht |
| Protokoll | Dateinamen, nicht jedoch Text, Frage oder Antwort; bei Dateien aus einem Geheimfach auch der Name nicht |

![KI zu einer Datei fragen](docs/bilder/ki-frage.png)

Der Eintrag lässt sich in den Einstellungen abschalten. Die Frage wird dem Helfer über die Standardeingabe oder eine Datei übergeben und ist damit für andere Konten des Rechners nicht sichtbar; allein Antigravity nimmt sie nur auf der Befehlszeile entgegen, wo andere Konten sie während der Bearbeitung lesen können. Ein eigener Befehl als Helfer beantwortet keine einzelnen Fragen.

**Aussehen und Regeln in Worten.** Aus einer Beschreibung wie „Sonnenuntergang am Meer“ entsteht ein Skin oder eine Fensterregel. Rastona übernimmt nur geprüfte Werte, zeigt das Ergebnis sofort und nimmt es auf Wunsch zurück.

**Absturzhilfe.** Stürzt ein Programm ab, bietet Rastona eine Erklärung an. Übermittelt werden nach Bestätigung ausschließlich Programmname, Signal und Funktionsnamen, nie das Speicherabbild. Vorausgesetzt wird `systemd-coredump`.

```sh
rastona ki stufe reden                   # aus, reden, ordner, programme, alles
rastona ki                               # Helfer starten
rastona ki helfer                        # Helfer und ihr Stand
rastona ki einrichten vibe               # installieren und anmelden
rastona ki ordner dazu ~/Bilder/Urlaub   # freigeben; weg PFAD nimmt es zurück
rastona ki ordner nurlesen ~/Dokumente   # nur ansehen; schreiben PFAD hebt es auf
rastona ki frage Brief.odt               # Text zeigen und die KI dazu fragen; - liest von der Eingabe
rastona ki protokoll                     # was die KI getan hat; mit „wichtig“ nur das Wichtigste
rastona ki mitschnitt 1                  # letztes aufgenommenes Gespräch abspielen
sudo rastona ki grenze reden kind        # höchste Stufe für ein Konto; ohne Konto für alle
rastona ki aus                           # Not-Aus
rastona ki pruefen                       # prüft, ob die Abschottung möglich ist
```

## Anpassen

Der Bereich „Anpassen …“ im Skin-Fenster (Win + Y) zeigt zunächst nur sechs Einstellungen, die fast alle betreffen: Akzentfarbe, Größe und Platz der Leiste, Hintergrundbild, Größe des Startmenüs und Datum. Der Schalter „Erweitert“ (derselbe wie „Für Experten“ in den Einstellungen) öffnet sämtliche Optionen in Gruppen, darunter Form, Ausrichtung und Abstand der Knöpfe, Fenstertitel in der Leiste, automatisches Verstecken, Mausrad und Mittelklick, Spiegelung, Größe und Aufbau des Startmenüs, Startzeichen, Sekunden und Akkustand, Abstand zwischen Fenstern sowie Deckkraft und Unschärfe. Jede Option lässt sich einzeln zurücksetzen; Anpassungen gelten je Skin und bleiben beim Wechsel erhalten.

**Skin nach Tageszeit.** Unter „Skins“ in den Einstellungen wechselt Rastona auf Wunsch zwischen einem hellen Skin am Tag und einem dunklen am Abend. Maßgeblich ist der Sonnenstand, den Rastona aus der Zeitzone berechnet, oder ein fester Zeitraum. Ein von Hand gewählter Skin gilt fortan für die jeweilige Tageszeit. Während eines Vollbildprogramms, einer Bildschirmaufnahme oder des Spielmodus unterbleibt der Wechsel und wird anschließend nachgeholt.

**Bewegte Hintergründe.** Unter „Hintergrundbild“ lässt sich das Bild in Bewegung setzen; ab Werk ist dies ausgeschaltet. „Das Bild selbst“ zerlegt die mitgelieferten Zeichnungen in Ebenen, die gegeneinander schwingen. Eigene Fotos erhalten eine langsame Kamerafahrt, GIF- und WebP-Dateien mit mehreren Einzelbildern werden abgespielt. Sieben Motive (Lichtwellen, Polarlicht, Sterne, Glühwürmchen, Seifenblasen, Schnee, Blätter) laufen über jedem Bild. Alle Zeichnungen sind eigene und stehen unter der Lizenz von Rastona. Die Bewegung hält an, sobald Fenster den Schreibtisch eines Bildschirms vollständig verdecken, ferner im Akkubetrieb (abschaltbar), bei gesperrtem oder abgeschaltetem Bildschirm, im Spielmodus und wenn Bewegungen unter „Leichter bedienen“ ausgeschaltet sind. Tempo, Menge, Stärke und Bildrate sind unter „Für Experten“ einstellbar. Fehlt eine Grafikkarte, begrenzt Rastona die Bildrate auf fünf Bilder je Sekunde. Videodateien werden nicht unterstützt.

**Farben aus dem Hintergrundbild.** Unter „Hintergrundbild“ übernimmt der Skin auf Wunsch die Farben eines Fotos, entweder nur für Knöpfe und Hervorhebungen oder zusätzlich für Leiste, Menüs, Fenstertitel und Lichtkanten. Rastona ordnet die Bildpunkte im Farbraum OKLCH nach Farbwinkel und gewichtet sie mit Fläche und Buntheit; bis zu fünf gefundene Farben stehen zur Wahl. Leiste und Fenstertitel behalten annähernd die Helligkeit des Skins und übernehmen nur den Farbton. Die Schrift erreicht dabei einen Kontrast von mindestens 4,5 : 1 (Nebentext 3 : 1) nach WCAG 2.2; eine durchscheinende Leiste wird so weit gedeckt, dass dies auch über der hellsten und der dunkelsten Stelle des Bildes gilt. Bilder ohne nennenswerte Farbe lassen den Skin unverändert. Wer eine der Farben selbst ändert, beendet die Übernahme; die übrigen Farben bleiben stehen.

```sh
rastona einstellen skin.tageszeit=an           # tagsüber hell, abends dunkel
rastona einstellen skin.nacht=graphit          # welcher Skin abends gilt
rastona einstellen grund.farben=alles          # aus, akzent, alles
rastona einstellen grund.bewegt=schnee         # aus, bild, wellen, polarlicht, sterne, funken, blasen, schnee, blaetter
```

**Skin in den Farben von Windows.** Der Skin 13, „Lichtblau“, übernimmt Aufbau, Maße und Lichteffekte des Skins 11, „Lichtkante“, und ersetzt dessen Türkis durch das Blau, Schwarz und Grau von Windows 10. Das Hintergrundbild ist eine eigene Zeichnung.

**Skins mit anders gewichteten Lichteffekten.** Die Skins 14 bis 18 sind Alternativen zu „Lichtkante“. Jeder betont einen Effekt und verzichtet auf andere; keiner verbindet eine Lichtkante mit leuchtenden Programmen:

| Skin | Betont | Fehlt |
|---|---|---|
| 14 „Nordlicht“ | farbiges Leuchten unter offenen Programmen (150 %), breiter Lichtschein unter der Maus | Lichtkante, Spiegelung, Schatten der Leiste |
| 15 „Milchglas“ | helles Milchglas, schwebende Leiste, weicher Schatten, Abstand zwischen Fenstern | Leuchten, Lichtkante, Spiegelung |
| 16 „Samt“ | matte Flächen in warmen Tönen; geschlossene Programme erscheinen grau | alle Licht- und Glaseffekte |
| 17 „Klavierlack“ | Spiegelung (100 %), 3D-Glanz der Symbole und des Hintergrunds | Leuchten, Lichtschein unter der Maus |
| 18 „Weitblick“ | schmale, runde Leiste am linken Rand, Farbflächen, große Abstände, Titel in der Mitte | Leuchten, Lichtkante, Spiegelung |

„Weitblick“ ist als heutige, helle Oberfläche ohne gestalterischen Bezug zu Windows entworfen. Sämtliche Werte lassen sich je Skin unter „Anpassen“ verändern.

**Skins mit eigenem Thema.** Die Skins 19 bis 24 richten Farben, Leiste und Bewegung an je einem Motiv aus:

| Skin | Motiv | Besonderheit |
|---|---|---|
| 19 „Nachtfahrt“ | Neonstadt im Stil der 1980er Jahre | pinke Randlinie, türkises Leuchten, Knöpfe als Laschen |
| 20 „Pixelwelt“ | Landschaft aus Klötzchen | Leiste als Erdschicht mit Gras, eckige Kacheln, hüpfende Symbole |
| 21 „Kirschblüte“ | Berg und Kirschzweig im Frühling | schmale Leiste oben, Programme genau in der Mitte, Abstand zwischen Fenstern |
| 22 „Bauplan“ | technische Zeichnung | einfarbige Symbole, weiße Umrisse, keine Schatten |
| 23 „Zeichenregen“ | herabfallende Zeichen in Grün auf Schwarz | scharfe Kanten, grüne Linien; das Bild fällt als „bewegter Hintergrund“ endlos |
| 24 „Arena“ | Kämpfer und Drache vor einem Energieportal; eigene, mit Blender berechnete Szene in 3840 × 2400 Bildpunkten (`docs/arena-szene.py`) | Farben und Leiste von „Kommando“, violettes Bild; als „bewegter Hintergrund“ schwebt der Drache |

„Zeichenregen“ und „Arena“ entsprechen den Beispielen „Nerds“ und „Spieler“ der Website. Beide legen mit `fensterbild` fest, wie stark das Hintergrundbild durch die Fenster von „Dateien“ schimmert (50 % und 45 % statt 18 %); ein dort selbst gewählter Wert hat Vorrang.

**Skin mit großer Schrift.** Der Skin 25, „Klarsicht“, richtet sich an Menschen, denen kleine Schrift und kleine Flächen Mühe machen, insbesondere an Ältere. Er ist vollwertig und lässt keine Funktion entfallen.

| Merkmal | Ausführung |
|---|---|
| Leiste | 78 Bildpunkte hoch; neben jedem Symbol steht der Name des Programms, auf dem Startknopf das Wort „Start“; Zwischenablage und Lerntipps entfallen dort, selten benötigte Symbole sind eingeklappt |
| Größen | Startmenü, Einstellungen, Menüs und Meldungen auf 130 %, Schrift in Programmen auf 125 %, Titelleisten und Mauszeiger vergrößert |
| Farben | Schrift auf allen Flächen mit einem Kontrast von mindestens 7 : 1, Nebentext mindestens 4,5 : 1; das vordere Fenster trägt eine blaue Titelleiste, alle übrigen eine graue |
| Bedienung | längere Zeit für den Doppelklick und bis zur Tastenwiederholung, Meldungen 15 Sekunden sichtbar; ein Klick auf das vordere Programm verkleinert dessen Fenster nicht, Mausrad und Mittelklick auf der Leiste bleiben ohne Wirkung |

![Der Skin „Klarsicht“ mit geöffnetem Startmenü](docs/bilder/klarsicht.png)

Die Vorgaben zur Bedienung gelten wie bei „Ampel“ nur, solange der Skin eingeschaltet ist; eine eigene Wahl hat Vorrang. Zwei seiner Optionen stehen jedem Skin offen:

```sh
rastona anpassen textgroesse=130     # Startmenü, Einstellungen, Menüs, Meldungen und Schrift der Leiste, 100 bis 160 %
rastona anpassen starttext=an        # das Wort „Start“ auf dem Startknopf
```

Auf kleinen Bildschirmen wächst das Startmenü nur so weit, wie es vollständig Platz findet. „Dateien“, „Terminal“ und weitere eigenständige Programme von Rastona folgen `textgroesse` nicht; für sie eignen sich „Alles doppelt so groß“ und die Lupe (`docs/bedienungshilfen.md`). Ungeprüft sind die Nutzung durch ältere Menschen und der Betrieb auf echter Hardware.

**Skin im Stil von macOS.** Der Skin 12, „Ampel“, bildet Anordnung und Bedienung von macOS mit eigenen Zeichnungen nach. Neben dem Aussehen bringt er Vorgaben für die Bedienung mit: Fensterknöpfe links in der Reihenfolge Schließen, Verkleinern, Vergrößern; umgekehrte Rollrichtung für Maus und Touchpad; Rechtsklick mit zwei Fingern; Meldungen oben rechts; Alt + Tab mit Symbolen. Diese Vorgaben gelten nur, solange der Skin eingeschaltet ist, und werden beim Wechsel zurückgenommen. Eine selbst gewählte Einstellung hat stets Vorrang. Der Schalter in der Skin-Auswahl (`rastona einstellen skin.bedienung=aus`) beschränkt den Skin auf das Aussehen. Jede Einstellung ist auch einzeln mit jedem anderen Skin verwendbar:

```sh
rastona einstellen fenster.knoepfe=links       # Fensterknöpfe links
rastona einstellen maus.natuerlich=an          # Rollrichtung der Maus umkehren
rastona einstellen pad.natuerlich=an           # Rollrichtung des Touchpads umkehren
rastona anpassen knopfstil=ampel               # Fensterknöpfe als bunte Punkte
```

![Der Skin „Ampel“ mit Dock und schmaler Leiste oben](docs/bilder/ampel.png)

Fensterrahmen zeichnet Openbox ohne Kantenglättung; die Punkte wirken dort bei einfacher Auflösung etwas kantiger als in „Dateien“, „Terminal“ und GTK-Programmen. Programme mit vollständig eigenem Fensterrahmen (etwa einige Browser und Electron-Programme) bestimmen Form und Lage ihrer Knöpfe selbst. Eine gemeinsame Menüzeile aller Programme am oberen Bildschirmrand ist nicht enthalten.

**Inhalt und Verhalten der Leiste.** Ein Rechtsklick auf die freie Leiste und „Leiste einrichten …“ öffnet die zugehörigen Gruppen. Alle Angaben gelten je Skin.

| Gruppe | Umfang |
|---|---|
| Inhalt | 26 Bausteine in freier Reihenfolge, durch Ziehen oder Pfeile geordnet: Startknopf, Suche, Programme, Lerntipps, freier Platz, Trennstrich, Zwischenablage, Infobereich, Netz/Ton/Akku, Uhr, Arbeitsflächen, Name oder Titel des vorderen Fensters, Musiksteuerung, Papierkorb sowie einzelne Knöpfe, etwa für Bildschirmfoto oder Ausschalten |
| Programme | Fenster zusammengefasst, einzeln oder einzeln bis zum Platzmangel; Text neben dem Symbol; Trennstrich vor nur geöffneten Programmen; Fenster aller Arbeitsflächen; Zahl der Fenster; Symbole bunt, grau oder einfarbig; Verhalten bei Aufmerksamkeit und beim Start |
| Maus | Wirkung unter der Maus (Heben, Lupe mit mitwachsenden Nachbarn, Wachsen, Hüpfen, Wackeln, keine); Klick auf das vordere Programm und bei mehreren Fenstern; Mausrad auf Programmen, freier Leiste und Netz/Ton/Akku; Doppel- und Mittelklick auf die freie Leiste; Verzögerung und Größe der Fensterbilder |
| Verstecken | immer, nur wenn ein Fenster den Platz beansprucht, oder nur bei maximierten Fenstern; Wartezeiten für Aus- und Einblenden |

```sh
rastona anpassen inhalt=start,programme,luft,papierkorb,uhr     # Bausteine und Reihenfolge
rastona anpassen zweitleiste=oben zweitinhalt=flaechen,luft,uhr  # Zweite Leiste mit eigenem Inhalt
rastona anpassen mauseffekt=lupe lupenstaerke=180               # Lupe wie in einem Dock
rastona anpassen verstecken=an versteckwann=beruehrt            # Leiste weicht Fenstern aus
```

Die zweite, schmale Leiste führt eine eigene Reihenfolge (`zweitinhalt`). Ein dort eingetragener Baustein entfällt in der ersten Leiste; nur freier Platz und Trennstriche dürfen in beiden stehen. Eine laufende Bildschirmaufnahme und eine eingeschaltete KI zeigen sich unabhängig von der gewählten Reihenfolge.

Umschalt + Klick auf ein Programm öffnet stets ein neues Fenster. Der Papierkorb nimmt Dateien durch Ablegen an; das Leeren verlangt eine Bestätigung. Eine Meldung bietet nach dem Ablegen an, die Dateien zurückzuholen. Persönliche Hauptordner, Schlüssel, Laufwerke und Systemdateien nimmt der Papierkorb der Leiste nicht an. Ist „Weniger Bewegung“ eingeschaltet, entfallen Lupe, Hüpfen und Wackeln.

**Eigene Skins.** Das jetzige Aussehen lässt sich unter einem Namen speichern, als Datei weitergeben und aus einer Datei übernehmen. Eine Skin-Datei (`~/.config/rastona/skins/*.json`) nennt einen mitgelieferten Skin als Basis und die abweichenden Werte. Sie enthält keinen ausführbaren Inhalt; unbekannte Optionen werden übergangen, Dateien mit unzulässigen Werten abgelehnt.

**Eigene Regeln.** Der Ordner `~/.config/rastona/eigenes` nimmt Ergänzungen auf, die Rastona an seine Einrichtung anhängt: `tasten.xml` und `fenster.xml` (Openbox), `picom.conf` und `gtk.css`. Gespeicherte Änderungen gelten ohne Neuanmeldung. Fehlerhaftes XML wird übergangen, die übrige Einrichtung bleibt wirksam; `picom.conf` und `gtk.css` werden nicht geprüft.

Schriftfarben werden bei geänderten Grundfarben so gewählt, dass der Kontrast mindestens 4,5 : 1 beträgt (WCAG 2.2, Stufe AA). Die Akzentfarbe wird bei Bedarf aufgehellt oder abgedunkelt.

Dieselben Optionen stehen im Terminal bereit:

```sh
rastona liste                            # alle Skins
rastona setze 11                         # Skin einschalten (Nummer oder Name)
rastona anpassen                         # alle Optionen mit ihren Werten
rastona anpassen leuchten=60 akzent=#ff8800
rastona zuruecksetzen leuchten           # eine Option; ohne Angabe alle
rastona neustart                         # Oberfläche neu laden, Programme bleiben offen
```

## Einstellungen

Das Einstellungsfenster (Win + I, Zahnrad im Startmenü oder Rechtsklick auf den Schreibtisch) umfasst 31 Bereiche für alle und 7 weitere für Experten mit zusammen 229 dauerhaften Optionen; hinzu kommen Listen und Schalter, deren Inhalt vom Gerät abhängt. Es öffnet mit einem Überblick aus neun großen Karten. Als Grundlage dienten die Einstellungen von Windows sowie von Cinnamon, GNOME und KDE Plasma. Die Suche findet Optionen auch über Fachbegriffe und englische Bezeichnungen; dieselben Treffer erscheinen in der Suche des Startmenüs.

**Zwei Ansichten.** Ab Werk sind nur die gebräuchlichen Optionen zu sehen; 164 der 250 Optionen bleiben ausgeblendet. Auf der Seite „Bildschirme“ beschränkt sich die einfache Ansicht auf Anordnung, Verwendung, Größe der Anzeige, Helligkeit und Nachtlicht; Auflösung, Drehung und Farbkorrektur erscheinen dort nur, wenn sie von der Vorgabe abweichen. Optionen für Akku, Deckel und Touchpad entfallen in der einfachen Ansicht auf Rechnern ohne diese Bauteile. „Erweitert“ zeigt sie für den geöffneten Bereich, der Schalter „Für Experten: alles zeigen“ dauerhaft für alle Bereiche und zugleich für „Anpassen“ (`rastona einstellen rastona.erweitert=an`). Die Suche berücksichtigt stets den gesamten Umfang und gleicht Tippfehler aus. Der Überblick führt für Experten sämtliche geänderten Optionen auf und stellt sie einzeln zurück.

| Gruppe | Bereiche |
|---|---|
| Rechner | Bildschirme (Anordnung, Auflösung, Größe, Nachtlicht); Ton (Lautsprecher, Mikrofon, Lautstärke je Programm); Meldungen (Nicht stören, Dauer, Platz); Akku und Energie (Sparen, Bildschirm aus, Schlafen, Deckel); Spielmodus (Leistung, Effekte, Meldungen, eigener Skin, mitstartende Programme, Pausen, von selbst einschalten); Speicherplatz (Was belegt den Platz? Papierkorb leeren); Backup (Stand der Sicherungen, Rückweg nach Updates) |
| Geräte | Bluetooth (Kopfhörer, Maus, Handy verbinden); Maus und Touchpad (Tempo, Rollen, Tippen, Gesten, Mauszeiger, Vergrößerung beim Schütteln); Tastatur (Sprache der Tasten, Wiederholung, Feststelltaste, Leuchttasten); Drucker (Hinzufügen, Standard, Aufträge) |
| Netz | WLAN und Internet (Verbinden, VPN, Flugmodus, Hotspot) |
| Aussehen | Skins (Alle Skins, Farben, Leiste, Licht und Schatten); Hintergrundbild (Eigenes Bild, Farben aus dem Bild, Bewegung, Diashow, einfarbig); Schrift und Programme (Schriftart, Textgröße, Symbole); Fenster (Knöpfe, Klicks, Arbeitsflächen) |
| Programme | Standardprogramme (Womit öffnet sich was?); Terminal (Schrift, Farben, Serverleiste); KI-Helfer (Freigabe, Wahl des Helfers, Grenzen, Protokoll, Absturzhilfe); Zwischenablage (Feste Texte, Kopiertes, Anzeige); Autostart (Was beim Anmelden von selbst startet); Updates und Programme (Aktualisieren, installieren, entfernen) |
| Person und Zeit | Zeit und Sprache (Zeitzone, Uhr stellen, Sprache); Konto (Name, Bild, Passwort, andere Personen); Kinder (Bildschirmzeit, Schlafenszeit); Sicherheit und Privates (Sperren, Firewall); Leichter bedienen (Größer, ruhiger, mit weniger Tasten) |
| Rastona | Tasten und Tipps (Alle Tastenkürzel, Lerntipps); Über diesen Rechner (Gerät, System, Version) |
| Für Experten | Bildschirmfoto (Ordner, Name, Format, Wartezeit, gleich bemalen); Bildschirmaufnahme (Ton, Kamerabild, Güte, Ordner); Fensterregeln; Bildschirmecken; Automatik; Sichern und übertragen; Unter der Haube (Grafik, Neustart einzelner Teile, Protokoll, Umgebungsvariablen) |

![Einstellungen: Bildschirme, Bluetooth, Ton und Suche](docs/bilder/einstellungen.png)

![Bildschirme: Platz, Höhenunterschied und Eigenschaften](docs/bilder/bildschirme.png)

![Überblick, eigene Tasten, Fensterregeln und Automatik](docs/bilder/einstellungen-bastler.png)

**Tasten, Mausknöpfe und Bildschirmecken.** Unter „Tasten und Tipps“ lassen sich 157 Aktionen, installierte Programme und Shell-Befehle auf beliebige Tastenkombinationen legen; Vorgaben sind änderbar und abschaltbar. Ist eine Kombination bereits vergeben, nennt Rastona ihre bisherige Wirkung und fragt nach. Alt + F4, Alt + Tab und Alt + Leertaste bleiben fest. Lerntipps, Tastenhilfe und Tastaturkarte folgen der eigenen Belegung. Dieselben Aktionen stehen für die beiden Daumentasten der Maus und für die vier Bildschirmecken zur Wahl.

**Fensterregeln.** Eine Regel erkennt Fenster am Programm und wahlweise am Titel (Platzhalter `*` und `?`) und bestimmt Platz, Bildschirm, Arbeitsfläche, Ebene, Rahmen, Eintrag in der Leiste und Deckkraft. Sie gilt für Fenster, die danach geöffnet werden. Neben Hälften und Vierteln gibt es Drittel und Zweidrittel; das Teilungsverhältnis der Hälften ist einstellbar.

**Automatik.** Aktionen oder Befehle lassen sich an Ereignisse binden: Anmelden, Sperren, Entsperren, An- und Abstecken von Ladekabel oder Bildschirm, Beginn und Ende des Spielmodus, eine Uhrzeit sowie Sonnenauf- und -untergang, jeweils mit einer Wartezeit bis zehn Minuten. Ein Befehl erhält das Ereignis in `RASTONA_EREIGNIS`. Während des Ruhezustands versäumte Uhrzeiten werden nicht nachgeholt.

**Sichern.** Skins, Tasten, Regeln, Bildschirme und Einstellungen lassen sich in eine Datei schreiben, auf einem anderen Rechner laden und unter Namen als Profile ablegen. Vor jedem Laden wird der bisherige Stand als `einstellungen.vorher.json` aufbewahrt. Widgets, der Dateimanager, die Serverliste des Terminals, eigene Skin-Dateien und Zugangsdaten sind nicht enthalten. Enthält eine geladene Datei Befehle für Tasten, Ecken oder Automatik, die auf dem Rechner noch nicht eingerichtet sind, oder ändert sie Werte, die den Schutz des Rechners betreffen (Proxy, Sperre, Autostart, KI-Helfer, Kameraquelle), listet Rastona dies auf und übernimmt es nur nach ausdrücklicher Zustimmung. Unbrauchbare Werte werden beim Laden und beim Anmelden verworfen. Beendet sich die Oberfläche beim Start dennoch mehrmals, legt die Sitzung die Einstellungen als `einstellungen.defekt` beiseite, startet mit den Vorgaben und meldet dies. Hilft das nicht, kehren die Einstellungen an ihren Platz zurück, und derselbe Versuch folgt mit den Widgets (`widgets.defekt`).

**Bildschirme.** Die Bildschirme lassen sich mit der Maus, den Pfeiltasten oder über Zahlenfelder anordnen: Seite des Nachbarn und Höhenunterschied (bei Anordnung übereinander der seitliche Versatz) sind auf den Bildpunkt genau einstellbar; „Oben gleich“, „Mitte auf Mitte“ und „Unten gleich“ setzen häufige Fälle. Umschalt mit Pfeiltaste verschiebt um zehn Punkte. Je Bildschirm stehen Verwendung (eigenes Bild, gleiches Bild, aus), Hauptbildschirm, Auflösung, Bildfrequenz, Größe der Anzeige (50 bis 500 %, mit Empfehlung nach Bildpunktdichte), Drehung, Spiegelung, Helligkeit, Kontrast, Gamma und Farbprofil (ICC) zur Wahl, unter „Für Experten“ zudem die Eigenschaften des Grafiktreibers (etwa Farbbereich und Farbtiefe), eigene Auflösungen und technische Angaben. Eine neue Anordnung gilt zunächst für 15 Sekunden und wird ohne Bestätigung zurückgenommen. Bestätigte Anordnungen werden je Zusammenstellung angeschlossener Bildschirme gespeichert und beim Anstecken sowie beim Anmelden wiederhergestellt. Anordnungen lassen sich zudem unter einem Namen speichern und mit einem Klick oder mit `rastona tue "anordnung:Büro"`, etwa als Befehl auf einer Taste, wieder aufrufen; auch dabei gilt die Frist von 15 Sekunden. Die Dauer des Übergangs beim Nachtlicht ist zwischen 0 und 120 Minuten einstellbar. Das Nachtlicht berechnet Sonnenauf- und -untergang aus der Zeitzone, ohne Netzabruf.

**Fenster und Maus bei mehreren Bildschirmen.** Fenster eines abgesteckten Bildschirms werden verkleinert und kehren beim Wiederanstecken an ihren Platz zurück. An Kanten, die durch einen Höhenunterschied entstehen, gleitet die Maus auf den Nachbarn, statt hängen zu bleiben. Alle drei Verhaltensweisen sind abschaltbar.

**Akkus von Zubehör.** Meldet ein kabelloses Gerät seinen Ladestand, erscheint in der Leiste links neben Netz und Ton das Zeichen des Geräts mit dem niedrigsten Stand und einem Balken. Ab 20 % kommt der Prozentwert hinzu, ab 5 % wird das Feld orange hinterlegt; an beiden Grenzen erfolgt je Entladung eine Meldung. Der Hinweis unter der Maus und das Menü nach einem Klick nennen alle Geräte. Unter „Anpassen“, „Leiste: Inhalt“, lässt sich die Anzeige auf fast leere Geräte beschränken oder abschalten; die Meldung und in der Expertenansicht die Grenze stehen unter „Akku und Energie“. Geräte, die nur grobe Stufen übermitteln, werden mit Worten statt Prozentwerten angezeigt. Voraussetzung ist, dass Linux-Kern oder Bluetooth-Dienst den Ladestand kennen: Bluetooth-Kopfhörer benötigen auf älteren Systemen (etwa BlueZ 5.64 in Ubuntu 22.04) den Eintrag `Experimental = true` in `/etc/bluetooth/main.conf`.

Nicht jedes Gerät gibt seinen Ladestand an Linux weiter. Die folgende Übersicht nennt die Wege und ihre Grenzen:

| Gerät | Quelle | Bemerkung |
|---|---|---|
| Bluetooth-Geräte mit Akkudienst | BlueZ | ohne Zusatz |
| Funkgeräte von Logitech, Zeichenstifte, verbreitete Spielgeräte | Linux-Kern über UPower | Manche Mäuse von Logitech übermitteln während des Ladens keinen Stand; UPower setzt dann 50 % ein. Rastona zeigt stattdessen „wird geladen“ |
| Kopfhörer mit eigenem USB-Empfänger | [HeadsetControl](https://github.com/Sapd/HeadsetControl), sofern installiert | Abfrage alle drei Minuten; unterstützte Modelle nennt das Projekt. Es fehlt in den Paketquellen von Ubuntu und Linux Mint und wird von Rastona nicht mitinstalliert |
| Mäuse und Tastaturen von Razer | [OpenRazer](https://openrazer.github.io), sofern sein Dienst läuft | Abfrage alle drei Minuten |
| Tastaturen von Keychron am USB-Empfänger „Keychron Link“ | keine | Die Firmware des Herstellers (Quelltext, Zweige `2025q3` und `hall_effect_playground`) sieht keine Abfrage vor. Über Bluetooth übermittelt die Tastatur den Stand; Widget und Einstellungen weisen darauf hin |
| Übrige Geräte mit eigenem Funkprotokoll | keine | erscheinen nicht |

![Zeichen in der Leiste mit Menü, Widget „Akkus“ und Meldung](docs/bilder/akkus.png)

**Ton, Energie und Ordnung für Experten.** Der Ton kann auf allen Ausgabegeräten zugleich erklingen (`module-combine-sink`), und das Mikrofonsignal lässt sich von Rauschen und Echo befreien (`module-echo-cancel` mit WebRTC). Beim Wechsel zwischen Ladekabel und Akku stellt Rastona auf Wunsch die Leistungsstufe und eine Obergrenze der Helligkeit ein; bei fast leerem Akku schläft der Rechner nach einer Ankündigung von 30 Sekunden oder schaltet sich aus. Der Papierkorb des Kontos kann Dateien nach 7 bis 90 Tagen endgültig löschen; Einträge ohne lesbares Löschdatum und Papierkörbe auf Wechseldatenträgern bleiben unberührt. Alle diese Funktionen sind ab Werk ausgeschaltet.

**Farbfilter.** Unter „Leichter bedienen“ stehen eine Umkehrung der Farben, eine Graustufendarstellung und drei Filter für Rot-, Grün- und Blauschwäche zur Wahl (Modell der Farbschwäche nach Machado u. a. 2009). Die Umkehrung nutzt die Farbtabelle der Grafikkarte; die übrigen Filter benötigen picom ab Fassung 10 mit OpenGL.

**Bluetooth.** Suchen, Koppeln (Zahlenvergleich, Code und PIN), Verbinden, Umbenennen und Entfernen erfolgen unmittelbar über BlueZ. Gesucht wird nur, solange der Bereich geöffnet ist.

**Wirkungsbereich.** Gespeichert werden nur Abweichungen von der Vorgabe (`~/.config/rastona/einstellungen.json`); sie gelten allein in Rastona-Sitzungen. Davon ausgenommen sind Funktionen, die naturgemäß den ganzen Rechner betreffen, etwa Zeitzone, Drucker, gekoppelte Geräte und Netzverbindungen. Benutzerkonten, Treiber und Paketquellen werden über die vorhandenen Programme des Systems geöffnet.

```sh
rastona einstellen                       # alle Optionen mit ihren Werten
rastona einstellen nacht.an=an nacht.staerke=60
rastona einstellen nacht.staerke         # einen Wert zeigen
rastona einstellen nacht.staerke=        # Vorgabe wiederherstellen
rastona tue "anordnung:Büro"             # gespeicherte Anordnung der Bildschirme
rastona tue drittel-links                # jede Aktion, die sich auf eine Taste legen lässt
rastona sichern ~/rastona.json             # alle Einstellungen sichern
rastona laden ~/rastona.json               # und wieder übernehmen
```

**Bildschirmzeit für Kinder.** Unter Einstellungen → „Kinder“ lassen sich je Konto eine tägliche Nutzungsdauer und eine Schlafenszeit festlegen; Eltern legen mit ihrem Passwort Zeit nach. Ein Systemdienst setzt die Grenze in jeder Oberfläche durch, auch in Cinnamon und auf Textkonsolen. Er ist ab Werk ausgeschaltet. Verwalterkonten erhalten nie eine Grenze, und ohne verbleibendes freies Konto und Zugang zur Verwaltung lehnt Rastona jede Grenze ab, sodass sich niemand dauerhaft aussperrt. Gegen den Start von einem USB-Stick oder den Rettungsmodus schützt die Funktion nicht. Verfahren, Umgehungsmöglichkeiten und Prüfstand: [Bildschirmzeit für Kinder](docs/kinderzeit.md).

![Bildschirmzeit: Ansicht für Eltern und für das Kind](docs/bilder/kinderzeit.png)

## Widgets und ihre Datenquellen

Alle Quellen werden ausschließlich gelesen. Ein Abruf erfolgt nur, solange Widgets sichtbar sind oder an fremde Termine erinnert werden soll, und nur, wenn der letzte Stand veraltet ist (Dateien 3, Kalender 15, Wetter und Schlagzeilen 30 Minuten).

| Quelle | Zugang | Verfahren |
|---|---|---|
| Kalender mit iCal-Adresse (Google, Outlook, Vereine) | geheime oder öffentliche Adresse | iCalendar (RFC 5545) einschließlich Wiederholungen und Ausnahmen |
| Kalenderserver (Infomaniak, iCloud, Nextcloud) | Name und Anwendungspasswort | CalDAV (RFC 4791) |
| Kalender eines Online-Kontos des Systems | Anmeldung in den Online-Konten | CalDAV über GNOME Online Accounts |
| Abgeglichene Ordner (kDrive, Dropbox, Nextcloud, OneDrive, MEGA und weitere) | keiner | Änderungszeit der Dateien auf dem Rechner |
| kDrive ohne Abgleichprogramm | Token mit dem Bereich „drive“ | Schnittstelle von Infomaniak |
| Nextcloud ohne Abgleichprogramm | Name und App-Passwort | WebDAV SEARCH (RFC 5323) |
| Google Drive, OneDrive | Anmeldung in den Online-Konten | Schnittstellen von Google und Microsoft |
| Dropbox und weitere Speicher | Anmeldung im Browser über `rclone` | `rclone lsjson` |
| Wetter | keiner | [Open-Meteo](https://open-meteo.com/) (Daten unter CC BY 4.0, nichtkommerzielle Nutzung); übertragen wird der auf zwei Nachkommastellen gerundete Ort |
| Währungen (Umrechnen) | keiner | Referenzkurse der [Europäischen Zentralbank](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), Abruf nur bei der Wahl „Geld“ |
| Internet | keiner | Dauer eines Verbindungsaufbaus (TCP), ab Werk alle 10 Sekunden zu `1.1.1.1` (Cloudflare), solange das Widget sichtbar ist; Gegenstelle und Abstand sind einstellbar |
| Alles in Ordnung? | keiner | Stand des Backups, Belegung der Laufwerke, Zahl der wartenden Aktualisierungen laut den bereits geladenen Listen der Paketverwaltung; kein Netzabruf |
| Dienste | keiner | `systemctl show` und `list-units`; Neustart nur auf Knopfdruck mit `systemctl restart` |
| Fernhilfe | Passwort für den Helfer, nur in RustDesk abgelegt | [RustDesk](https://rustdesk.com/) (AGPL-3.0), geladen von GitHub mit fester Prüfsumme; Verbindung zu dessen Vermittlung nur, solange der Zugriff erlaubt ist; siehe [docs/fernhilfe.md](docs/fernhilfe.md) |
| Läuft alles? | keiner | Verbindungsaufbau (TCP) oder HTTP-Anfrage `HEAD` zu den selbst eingetragenen Zielen, ab Werk jede Minute; bei eingeschalteten Meldungen auch, wenn das Widget nicht zu sehen ist |
| Neues von Claude | keiner; nur für die wahlfreie Quelle Vikunja ein Token mit dem einzigen Recht `projects:read_all` | Hooks von [Claude Code](https://code.claude.com/docs/en/hooks) und Benachrichtigungen am Sitzungsbus, beides ohne Netzabruf; Nutzung des Abos: Befehl `claude -p /usage`, den Claude Code mit seiner eigenen Anmeldung beantwortet; Vikunja: Schnittstelle von [Vikunja](https://vikunja.io/), Abruf der Projektliste ab Werk alle 2 Minuten; bei eingeschalteten Meldungen auch, wenn das Widget nicht zu sehen ist |
| Mein Zuhause | Anmeldung im Browser bei der eigenen Installation von Home Assistant, wahlweise ein langlebiges Zugriffstoken | [WebSocket- und REST-Schnittstelle](https://developers.home-assistant.io/docs/api/websocket) von Home Assistant; Daten des Rechners nur nach Einschalten; siehe [docs/home-assistant.md](docs/home-assistant.md) |

**Zugangsdaten.** Passwörter, Tokens und geheime Adressen werden nur im Schlüsselbund des Systems abgelegt (Secret Service, etwa `gnome-keyring`), erst nach erfolgreicher Prüfung und nie in Dateien von Rastona. Passwörter werden nur verschlüsselt übertragen (ausgenommen Adressen im eigenen Heimnetz) und bei Weiterleitungen nicht an fremde Server weitergegeben.

**Mein Rechner.** Das Widget besteht aus frei wählbaren Zeilen, deren Reihenfolge sich mit der Maus oder über Pfeile ändern lässt; ab Werk zeigt es Prozessor, Temperatur des Prozessors, Arbeitsspeicher und Festplatte. Sämtliche Werte werden nur gelesen (`rastona/fuehler.py`), und zwar nur, solange eine entsprechende Zeile sichtbar ist. Größen, für die der Rechner keinen Fühler meldet, werden beim Einstellen als nicht messbar genannt und in der Anzeige ausgelassen.

![„Mein Rechner“ mit Beispielwerten, rechts beim Auswählen und Ordnen](docs/bilder/mein-rechner.png)

| Größe | Quelle |
|---|---|
| Temperatur des Prozessors | `/sys/class/hwmon` (`coretemp`, `k10temp`, `zenpower` und weitere; bevorzugt der Fühler für den gesamten Prozessor), ersatzweise `/sys/class/thermal` |
| Temperatur der Festplatte, Lüfter | `/sys/class/hwmon` (`nvme`, `drivetemp`; `fan*_input`) |
| Grafikkarte: Auslastung, Speicher, Temperatur | AMD: `/sys/class/drm` und `hwmon`; NVIDIA: `nvidia-smi`, sofern vorhanden, höchstens alle 5 Sekunden; Intel: allenfalls die Temperatur. Eine Karte im Ruhezustand wird nicht geweckt |
| Akkus von Zubehör | UPower (`org.freedesktop.UPower`) und BlueZ (`org.bluez.Battery1`) am Systembus, dazu HeadsetControl (`headsetcontrol -b -o json`) und OpenRazer (`org.razer` am Sitzungsbus), falls vorhanden; Geräte in beiden Quellen werden anhand der Bluetooth-Adresse zusammengeführt |
| Akku, Stromverbrauch | `/sys/class/power_supply`; der Verbrauch entspricht der Entladeleistung des Akkus und ist im Netzbetrieb daher nicht bestimmbar |
| Prozessor, Kerne, Tempo, Speicher, Last, Netz, Laufwerke, Programme | `/proc` und `/sys/devices/system/cpu` |
| Adresse im Heimnetz | Wahl des Netzwegs durch den Kernel; es wird nichts übertragen |

**Neues von Claude.** Eine öffentliche Schnittstelle, über die sich der Stand der Projekte auf claude.ai abfragen ließe, wurde nicht gefunden. Das Widget wertet deshalb aus, was Claude von sich aus meldet:

| Quelle | Voraussetzung | Umfang |
|---|---|---|
| Claude Code auf diesem Rechner (Terminal, Editor, Desktop-Programm) | Knopf „Einschalten“ | jede Rückfrage, jede Bitte um Erlaubnis, jede fertige Antwort; Name des Projekts ist der des Git-Verzeichnisses, sonst des Arbeitsordners |
| Claude Code als KI-Helfer von Rastona | ebenso | ebenso; ein Sprung zum Fenster ist aus der Abschottung heraus nicht möglich |
| claude.ai im Browser, Claude-App, Handy | dort erlaubte Benachrichtigungen | was der Dienst selbst meldet; ob es eine Frage ist, wird am Wortlaut geschätzt |
| Vikunja (nur unter „Für Experten“) | Token; Claude trägt den Stand dort ein | siehe unten |

Sitzungen von Claude Code in der Cloud lesen die Einstellungen dieses Rechners nicht. Sie erscheinen nur, soweit claude.ai dafür eine Benachrichtigung sendet.

„Einschalten“ trägt je einen Hook für die Ereignisse `Stop`, `PermissionRequest`, `Notification`, `UserPromptSubmit` und `SessionEnd` in `~/.claude/settings.json` ein (bei gesetztem `CLAUDE_CONFIG_DIR` dort). Vorhandene Einträge bleiben erhalten, der vorherige Stand liegt einmalig als `settings.vor-rastona.json` daneben, und „Ausschalten“ entfernt nur die eigenen Einträge. Eine nicht lesbare Datei wird nicht verändert. Der Hook (`rastona/claudemelder.py`) läuft neben Claude her, gibt nichts aus und beeinflusst keine Entscheidung. Er schreibt Projekt, Art und einen kurzen Textauszug nach `~/.cache/rastona/claude`, höchstens 50 Dateien, die das Widget nach dem Lesen löscht. Ohne das Widget oder ohne Rastona schreibt er nichts. Aufrufe mit `claude -p` werden übergangen. Es wird nichts übertragen.

Eine Frage verschwindet, sobald sie beantwortet ist. Zeigt das aktive Fenster die betreffende Sitzung, entfällt die Sprechblase. Erkannt wird das am Vorgang und am Titel des Fensters; ein Terminal, das den Titel nicht anzeigt, meldet daher auch dann.

*Nutzung des Abos.* Solange das Widget sichtbar ist, ruft es alle zehn Minuten sowie nach einer Meldung von Claude (frühestens nach zwei Minuten) `claude -p /usage` auf. Claude Code beantwortet diesen Befehl ohne Modellaufruf; er zählt daher nicht auf das Kontingent. Angezeigt werden die Anteile der laufenden Sitzung, der Woche und gegebenenfalls einzelner Modelle mit dem Zeitpunkt des Zurücksetzens. Die Grenzen gelten für das gesamte Abo, also auch für claude.ai und das Telefon. Rastona liest die Anmeldedaten nicht. Hooks, MCP-Server und Werkzeuge sind bei dem Aufruf abgeschaltet, und es entsteht kein Eintrag im Gesprächsverlauf.

Voraussetzung ist, dass Claude Code auf diesem Rechner mit einem Abo angemeldet ist; mit einem API-Schlüssel gibt es keine solchen Grenzen. Die getrennte Anmeldung des KI-Helfers in der Abschottung wird nicht verwendet. Antwortet der Dienst nicht, bleibt der letzte Stand mit Zeitangabe stehen. Ausgewertet wird der englische Text der Ausgabe (geprüft mit Claude Code 2.1.358); ändert Anthropic ihn, entfällt die Anzeige bis zu einer Anpassung. Abschalten lässt sie sich in den Einstellungen des Widgets.

![Nutzung des Abos im Widget „Neues von Claude“ mit Beispieldaten](docs/bilder/claude-nutzung.png)

Für Vikunja werden in der Beschreibung des Projekts drei Abschnitte ausgewertet, deren Überschrift fett gesetzt ist und einen Absatz beginnt:

| Überschrift | Bedeutung im Widget |
|---|---|
| „Von … als Nächstes:“ | Frage |
| „Offene Entscheidungen:“ oder „Offene Fragen:“ | Frage, sofern die vorige fehlt; sonst Zusatz in der aufgeklappten Meldung |
| „Zuletzt erledigt:“ (Liste, Neuestes zuerst) | Fertiges |

Eine solche Frage bleibt stehen, bis Claude sie ändert oder entfernt oder sie ausgeblendet wird. Als fertig gemeldet wird nur, was über dem ersten bereits bekannten Punkt der Liste steht; umformulierte ältere Punkte lösen keine Meldung aus. Beim ersten Abruf erscheint der gegenwärtige Stand ohne Meldung. Die Zeitangabe ist der Zeitpunkt der letzten Änderung des Vikunja-Projekts. Wie aktuell diese Quelle ist, hängt somit davon ab, wie zeitnah Claude den Stand nachträgt.

![Widget „Neues von Claude“ mit Beispieldaten und zwei Meldungen](docs/bilder/neues-von-claude.png)

**Mein Zuhause.** Das Widget bedient die Geräte einer vorhandenen Installation von Home Assistant ohne Erweiterung oder Cloud-Dienst. Räume, Namen und Symbole übernimmt es von dort. Saugroboter lassen sich mit Karte, Saugkraft und Auswahl einzelner Räume steuern, soweit ihre Integration dies unterstützt. Umgekehrt kann der Rechner melden, ob er benutzt wird, ob Kamera oder Mikrofon laufen oder ein Film spielt; diese Funktion ist ab Werk aus. Bedienung, Schutzmaßnahmen, Grenzen und Prüfstand beschreibt [docs/home-assistant.md](docs/home-assistant.md).

![Widget „Mein Zuhause“ mit Beispieldaten](docs/bilder/zuhause.png)

**Passwörter aus KeePassXC.** Das Widget setzt ein eingerichtetes KeePassXC voraus und schlägt die dort zuletzt geöffnete Datenbank (`.kdbx`) vor. Zum Entschlüsseln dient ausschließlich dessen Kommandozeilenprogramm `keepassxc-cli`; die Datenbank wird nur gelesen. Angelegt und geändert werden Einträge in KeePassXC selbst; Änderungen an der Datei übernimmt das Widget bei der nächsten Suche.

![Widget „Passwörter“ mit Beispieldaten](docs/bilder/passwoerter.png)

| Gegenstand | Verhalten |
|---|---|
| Masterpasswort | wird bei jedem Aufschließen eingegeben, weder gespeichert noch protokolliert und nie als Teil einer Befehlszeile übergeben; bis zum Abschließen verbleibt es im Arbeitsspeicher eines eigenen Vorgangs (`rastona/kdbx.py`), damit geänderte Dateien neu gelesen werden können. Eingabefeld und Zwischenablage gehören zur Oberfläche; Reste der Eingabe und kopierter Werte können deshalb bis zu deren Ende in ihrem Arbeitsspeicher verbleiben |
| Schlüsseldatei und Sicherheitsstick | werden aus den Einstellungen von KeePassXC (`LastKeyFiles`, `LastChallengeResponse`) übernommen, sofern im Widget nichts anderes gewählt ist |
| Schutz des eigenen Vorgangs | andere Programme desselben Kontos dürfen seinen Speicher nicht lesen, ein Speicherabzug nach Abstürzen unterbleibt (`PR_SET_DUMPABLE`); er endet mit der Oberfläche |
| Anzeige | Titel, Nutzername und auf Wunsch die Gruppe; Passwörter werden nie angezeigt. Notizen, frühere Fassungen und der Papierkorb bleiben außen vor |
| Zwischenablage | kopierte Werte tragen die Kennzeichnung `x-kde-passwordManagerHint`, erscheinen nicht unter Win + V und werden nach 20 Sekunden entfernt, sofern nichts anderes kopiert wurde. KDE Connect überträgt sie nicht, solange die von Rastona gesetzte Vorgabe `sendPassword=false` gilt |
| Abschließen | auf Knopfdruck, 5 Minuten nach der letzten Benutzung, beim Sperren des Bildschirms und beim Entfernen des Widgets |
| KI-Helfer | arbeitet ein Helfer mit der Freigabe „alles“, schließt das Widget ab, entfernt einen kopierten Wert sofort und lässt sich bis zum Ende des Helfers nicht öffnen |

Für Experten einstellbar sind Schlüsseldatei, Sicherheitsstick (YubiKey), beide Fristen, die angezeigten Felder und das gleichzeitige Sperren von KeePassXC. Grenzen: Unter X11 kann jedes Programm desselben Kontos Tastatureingaben und Zwischenablage mitlesen; dies gilt für KeePassXC in gleicher Weise. Der Arbeitsspeicher kann ohne verschlüsselte Auslagerungsdatei auf die Festplatte gelangen, bei eingerichtetem `systemd-coredump` auch durch einen Absturz der Oberfläche.

**Ablage.** Aufbau, Notizen, Aufgaben und selbst eingetragene Termine stehen in `~/.config/rastona/widgets.json`, zuletzt abgerufene Daten in `~/.cache/rastona`. Beide Orte sind nur für die angemeldete Person lesbar.

**Feiertage.** Gesetzliche Feiertage der deutschen Länder und Österreichs sowie die landesweiten Feiertage von Frankreich, Spanien, Italien, Polen, der Türkei, England und Wales und den USA werden berechnet und nicht abgerufen. Die Vorgabe folgt dem Land der Anmeldung. Ramadanfest und Opferfest sind nur für die Jahre 2026 und 2027 hinterlegt, da spätere Termine nicht übereinstimmend belegt sind. Regelungen einzelner Gemeinden bleiben unberücksichtigt.

**Für Experten.** Weitergehende Optionen sind ab Werk eingeklappt und stehen hinter dem Zahnrad des jeweiligen Widgets. Die Felder sind in `rastona/daten/widgets.json` beschrieben.

| Gegenstand | Optionen |
|---|---|
| Jedes Widget | eigener Name, Farbe, Lage auf dem Schreibtisch, Vergrößerung, Deckkraft, Verdoppeln, Zurücksetzen |
| Fläche (Stift, dann Zahnrad) | Zahl (1 bis 5), Breite und Abstand der Spalten, Vorlauf der Erinnerungen, Erinnerung an fremde Termine, Aufbau speichern und laden |
| Letzte Änderungen | Hälften untereinander, Zahl der Einträge, Endungen, Ausschlussmuster, ganzer Pfad, Abrufabstand |
| Wetter | Einheiten, Zahl der Tage, Schrittweite, Messwerte, Wettermodell, Abrufabstand |
| Uhr | Sekunden, 12-Stunden-Zählung, freies Format, beliebige Zeitzonen |
| Schlagzeilen | mehrere Adressen, Wortfilter, Zahl der Einträge, Abrufabstand |
| Mein Rechner | Zahl der gezeigten Programme, Schwelle für die rote Anzeige der Temperatur, Celsius oder Fahrenheit, Balken, Messabstand |
| Einkaufszettel, Lernzeit, Karteikarten, Stempeluhr | Sortierung und Vorschläge; Dauer der Abschnitte; Abstände der Wiederholung und Abfragerichtung; Sollzeit und Aufgaben |
| Internet, Läuft alles? | Reihenfolge der Ziele (mit der Maus oder Pfeilen), Gegenstelle, Messabstand, Datenverkehr, Meldungen |
| Passwörter | Fristen für Abschließen und Zwischenablage, Schlüsseldatei, Sicherheitsstick, Zahl und Felder der Treffer |
| Eigener Befehl | beliebiger Shell-Befehl, Abstand, Zeilenzahl |

![Widgets mit Optionen für Experten](docs/bilder/widgets-bastler.png)

Ein eigener Befehl läuft mit den Rechten der angemeldeten Person, nur solange das Widget sichtbar ist und höchstens 20 Sekunden. Seine Ausgabe wird nicht gespeichert. Befehle aus einem geladenen Aufbau werden angezeigt und erst nach ausdrücklicher Erlaubnis ausgeführt. Gespeicherte Aufbauten enthalten Notizen, Aufgaben und eigene Termine, jedoch keine Zugangsdaten.

**Freiwillige Bausteine.** `rclone` (Dropbox) und `gnome-online-accounts-gtk` (Google Drive, OneDrive) sowie `keepassxc` (Passwörter) werden genutzt, wenn sie vorhanden sind, und sind keine Voraussetzung. Fehlt eines davon, bietet das Widget die Einrichtung über die Paketverwaltung an.

## Aufbau

Rastona ist eine X11-Sitzung. Fensterrahmen und Fensterverwaltung übernimmt Openbox, Schatten und Durchsichtigkeit picom; Leiste, Startmenü, Benachrichtigungen, Infobereich, Fensteranordnung und Tastenkürzel stammen aus diesem Projekt (Python, Qt 6, QML). Die Verständigung mit Fenstern und Programmen folgt den freedesktop-Standards (EWMH, StatusNotifierItem, Desktop Notifications), sodass keine Teile von GNOME, KDE oder Cinnamon erforderlich sind.

| Pfad | Aufgabe |
|---|---|
| `rastona/sitzung.py` | startet und überwacht die Bestandteile der Sitzung |
| `rastona/system.py`, `rastona/daten/bausteine.txt` | Distribution, Paketnamen je System, `rastona pruefen` |
| `installieren`, `paket/assistent`, `rastona/daten/funktionen.txt` | Einrichtung, Auswahl der Funktionen, `rastona funktionen` |
| `rastona/shell.py`, `rastona/qml/` | Leiste, Startmenü und alle weiteren Flächen |
| `rastona/fenster.py` | Fensteranordnung und Tastenkürzel |
| `rastona/platzwahl.py` | Aufteilungen zur Wahl beim Ziehen nach oben |
| `rastona/fensterplatz.py` | Merkt sich, wo die Fenster der Programme zuletzt zugingen |
| `rastona/selbstordnen.py`, `rastona/anordnung.py` | selbstordnende Fenster; Rechenteil ohne Bildschirm |
| `rastona/aufnehmen.py`, `rastona/mitgehen.py` | Bildschirmaufnahme; bindet `ffmpeg` an die Oberfläche |
| `rastona/bemalen.py`, `rastona/malen.py`, `rastona/qml/bemalen/` | „Bemalen“ (eigener Vorgang); Formen, Umrisse und Zeichnung ohne Fenster |
| `rastona/schirmmalen.py` | Malen direkt auf dem Bildschirm (eigener Vorgang), nutzt die Werkzeuge von „Bemalen“ |
| `rastona/schuetteln.py`, `rastona/qml/Zeiger.qml` | großer Mauszeiger beim Schütteln |
| `rastona/sprachdienst.py`, `rastona/sprachbefehle.py`, `rastona/klickziele.py` | Sprachsteuerung: Ablauf, Auswertung der Sätze, anklickbare Stellen eines Fensters |
| `rastona/ideen.py`, `rastona/diktat.py` | Überblick, Schublade, Paare, Stapel, Text aus Bild, Diktieren |
| `rastona/spielmodus.py`, `rastona/daten/spiele.json` | Spielmodus: überlagert Einstellungen auf Zeit, startet Programme mit; vorgeschlagene Programme |
| `rastona/altsymbole.py` | Symbole älterer Programme neben der Uhr (XEmbed) |
| `rastona/zubehoer.py` | Akkus von Maus, Tastatur, Kopfhörern und anderem Zubehör, Warnung bei niedrigem Stand |
| `rastona/dienste.py` | Benachrichtigungen, Infobereich, Ton, Netz, Akku, Energie |
| `rastona/bildfarben.py` | Prägende Farben eines Bildes, Übertragung auf den Skin, Lesbarkeit über dem Bild |
| `rastona/grund.py`, `rastona/bewegung.py`, `rastona/daten/bewegung.json` | Skin nach Tageszeit, Anhalten der Bewegung; Ebenen und Motive der bewegten Hintergründe |
| `rastona/regelung.py`, `rastona/daten/system.json` | Katalog der Einstellungen, Prüfung, Suche und Anwendung |
| `rastona/tasten.py`, `rastona/regeln.py` | Vorgaben und Prüfung der Tasten, Katalog der Aktionen; Fensterregeln und Automatik |
| `rastona/werkstatt.py` | eigene Tasten, Regeln, Ecken, Automatik, Profile und Sicherung in der laufenden Sitzung |
| `rastona/setups.py`, `rastona/setupwerk.py`, `rastona/qml/Setupwahl.qml` | Setups: Speicherformat und Lesen der Inhalte ohne Bildschirm; Aufnehmen und Herstellen in der laufenden Oberfläche; Übersicht |
| `rastona/schirme.py`, `rastona/anzeige.py` | Anordnung der Bildschirme (Berechnung; Anwendung und Rücknahme), Nachtlicht |
| `rastona/gesten.py` | Wischen mit drei und vier Fingern auf dem Touchpad |
| `rastona/schirmwechsel.py` | Fenster und Maus beim An- und Abstecken sowie beim Umordnen |
| `rastona/funk.py`, `rastona/auskunft.py` | Bluetooth; gerätabhängige Listen der Einstellungen (Ton, Energie, Drucker, Netz) |
| `rastona/widgets.py`, `rastona/widgetlager.py`, `rastona/widgetquellen.py`, `rastona/widgetwerk.py`, `rastona/fuehler.py`, `rastona/holen.py`, `rastona/erreichbar.py`, `rastona/rechnen.py` | Widgets hinter der Uhr und auf dem Schreibtisch; Zusammenstellungen und Papierkorb; Angaben des eigenen Rechners für Widgets; Erinnerungen, Lernzeit und Stempeluhr; Datenabruf in einem eigenen Vorgang; Erreichbarkeit; Taschenrechner |
| `rastona/kalender.py`, `rastona/tresor.py` | iCalendar und Wiederholungen; Zugangsdaten im Schlüsselbund |
| `rastona/passwort.py`, `rastona/kdbx.py` | Widget „Passwörter“; Lesen der Datenbank von KeePassXC in einem eigenen Vorgang |
| `rastona/fernhilfe.py`, `paket/fernhilfe`, `paket/fernhilfe-schalter` | Widget „Fernhilfe“: Zustand und Anzeige; Einrichtung von RustDesk; Ein- und Ausschalten mit Verwaltungsrechten |
| `rastona/kinderzeit.py`, `rastona/kinder.py` | Bildschirmzeit: Systemdienst (läuft als root, ohne den Rest von Rastona); Anzeige und Aufträge |
| `rastona/programme.py` | installierte Programme, Suche, Autostart |
| `rastona/skins.py`, `rastona/daten/` | Skins, Optionen und ihre Prüfung |
| `rastona/design.py` | überträgt den Skin auf Fensterrahmen und Programme |
| `rastona/dateien.py`, `rastona/dateiwerkzeuge.py`, `rastona/qml/dateien/` | Dateimanager „Dateien“ (eigener Vorgang) |
| `rastona/dateiarbeit.py`, `rastona/dateibilder.py` | Kopieren, Verschieben, Löschen, Zurücknehmen; Symbole und Vorschaubilder |
| `rastona/bildkasten.py` | Lesen fremder Bilder und Aufruf der Vorschauprogramme in einem abgeschotteten Vorgang |
| `rastona/fremdstarter.py`, `rastona/sichtbar.py`, `rastona/qml/starter/` | Rückfrage vor dem ersten Start fremder `.desktop`-Dateien; Darstellung unsichtbarer Zeichen in Befehlen |
| `rastona/sperre.py` | Bildschirmsperre: hält das Sperrbild, wiederholt gescheiterte Versuche, meldet den Stand |
| `rastona/leisten.py` | Platz und Maße aller Leisten auf allen Bildschirmen, reine Berechnung |
| `rastona/rundgang.py`, `rastona/qml/Rundgang.qml`, `rastona/qml/rundgang/` | Rundgang („Computer einrichten“) |
| `rastona/anfang.py`, `rastona/qml/ErsteSchritte.qml`, `rastona/qml/anfang/`, `rastona/daten/anfang.json`, `rastona/daten/internetkurs.json`, `rastona/daten/kikurs.json`, `rastona/daten/anleitungen.json` | „Erste Schritte“: Startseite, Anleitungen, Kurse, Übungen (`U….qml`), Wörterbuch |
| `rastona/lernstand.py`, `rastona/schule.py`, `rastona/urkunde.py`, `rastona/daten/abzeichen.json` | Sterne, Stufen, Abzeichen, Klassenzimmer und Urkunde |
| `rastona/backup.py`, `rastona/backupfenster.py`, `rastona/backupwache.py`, `rastona/qml/backup/` | „Backup“: Kern ohne Oberfläche und Terminalbefehle, Fenster (eigener Vorgang), selbsttätiges Sichern und Erinnern in der Sitzung |
| `paket/rueckweg`, `paket/backup-holen` | Hilfsprogramme mit Verwaltungsrechten: Sicherungspunkte mit Timeshift, Einrichten von restic |
| `rastona/fresser.py`, `rastona/messen.py`, `rastona/qml/fresser/` | „Fresser“ (eigener Vorgang); Messung von Ordnern und Vorgängen, Anordnung der Kacheln, Schutzregeln |
| `rastona/gleiten.py`, `rastona/vorholen.py` | gleitende und ausblendende Fenster; geöffnete Dateien nach vorn holen ([Gestaltungssprache und Bewegung](docs/gestaltung.md)) |
| `rastona/gaeste.py`, `rastona/zuruf.py` | gemischte Reiter: Terminal- und Browserfenster in „Dateien“ einbetten; Verständigung beider Vorgänge über D-Bus |
| `rastona/terminal.py`, `rastona/server.py` | Terminal (eigener Vorgang, GTK 3 und VTE); Serverliste, Aufruf von `ssh`, Einträge im Startmenü |
| `rastona/ki.py`, `rastona/kinetz.py`, `rastona/kihand.py`, `rastona/kiholen.py`, `rastona/kistelle.py`, `rastona/daten/ki/` | KI-Helfer: Abschottung und Not-Aus; Vermittler für das Internet; Bedienung auf dem eigenen Bildschirm; Anbindung an die Oberfläche; Hilfen und Anleitung innerhalb der Abschottung |
| `rastona/schriften.py`, `rastona/daten/schriften.json`, `paket/schriften/` | Ersatzschriften für Word-Dokumente |
| `rastona/windows.py`, `rastona/windowsdatei.py`, `rastona/downloads.py`, `paket/windows-holen` | Assistent für Windows-Programme (eigener Vorgang); Lesen der Dateiangaben; Meldung nach dem Herunterladen; Einrichtung von Wine |
| `rastona/handy.py`, `rastona/handyweb.py`, `rastona/qr.py`, `rastona/qml/handy/` | Fenster „Handy“ (eigener Vorgang): KDE Connect, Seite für das Handy, QR-Codes |
| `rastona/handybild.py`, `paket/handybild-holen` | Bildschirm, Webcam und Mikrofon des Handys: scrcpy, UxPlay, virtuelle Kamera |
| `rastona/iphone.py`, `rastona/iphonemusik.py` | Meldungen (ANCS) und Musik (AMS) vom iPhone über Bluetooth, läuft in der Oberfläche |
| `rastona/fehlersuche.py`, `rastona/handyhilfe.py`, `rastona/netzlage.py`, `rastona/fehlerfenster.py`, `rastona/qml/fehlersuche/` | Fehlersuche (eigener Vorgang): Regeln je Funktion, Handy, Lage im Netz, Fenster |
| `rastona/leuchttasten.py`, `paket/70-rastona-tastatur.rules` | Licht der Keychron Q6: Protokoll, Bilder je Zusatztaste, Wiederherstellung; Zugriffsrecht auf die Schnittstelle |
| `rastona/eigenfenster.py` | gemeinsamer Unterbau für Fenster in eigenen Vorgängen (Handy, Fehlersuche) |
| `rastona/umzug.py`, `rastona/umzugsgut.py`, `rastona/lesezeichen.py`, `rastona/platten.py`, `rastona/qml/umzug/` | Umzugshelfer (eigener Vorgang); Konten, Auswahl und Kopieren; Lesezeichen lesen und eintragen; Laufwerke und BitLocker über UDisks |
| `rastona/verschluesseln.py`, `rastona/geheim.py`, `rastona/laufwerke.py`, `rastona/rettung.py`, `rastona/qml/verschluesseln/`, `paket/laufwerk-schloss` | „Verschlüsseln“ (eigener Vorgang); Geheimfächer mit gocryptfs; Laufwerke lesen und öffnen; Rettungsschlüssel und Zettel; Helfer mit Verwaltungsrechten für LUKS |
| `rastona/webseiten.py`, `qml/webseiten/` | Webseiten als Programme (eigener Vorgang): Liste, Name und Symbol, Aufruf des Browsers, Starter |
| `rastona/dateiverwalter.py`, `nemo/` | Aussehen von Nemo; Erweiterung mit dem Schalter „Ordner \| Pfad“ |
| `paket/` | Paketbau für Debian-Systeme und Dateiliste für andere |

## Prüfung

Ohne laufende Oberfläche:

```sh
python3 -m unittest discover test
```

Die Tests bilden jeden Skin mit den Randwerten jeder Option und prüfen Wirkung und Lesbarkeit, ferner die Anordnung der Bildschirme, den Katalog der Einstellungen, die Tastenbelegung, die Fensterplätze, Adressen und Liste der Server und das gleichzeitige Laden von Bildern. `test/auf_distribution` prüft Einrichtung, Bedienung und Entfernen in einem frischen Container der jeweiligen Distribution. In einer laufenden Testsitzung führt `python3 test/in_sitzung.py` die Bedienung mit echten Tastendrücken aus und misst die Lage der Fenster. Die Probe `gesten` benötigt statt Xvfb einen Xorg-Server mit `test/touchpad.conf`.

## Grenzen

- „Dateien“ ist auf einem virtuellen Bildschirm mit lokalen Ordnern bis 5000 Einträgen geprüft. Windows-Freigaben sind gegen Samba geprüft ([Einzelheiten](docs/netzlaufwerke.md)). Ungeprüft sind USB-Datenträger, Mobiltelefone und verschlüsselte Laufwerke. Ungeprüft sind außerdem das Öffnen mit Verwaltungsrechten und die Verbindung zu Servern. Die Suche vergleicht Dateinamen, Inhalte nur mit `inhalt:`, und endet nach 500 Treffern oder 25 Sekunden.
- „Verschlüsseln“ ist unter Ubuntu 24.04 auf virtuellem Bildschirm geprüft, Laufwerke mit nachgebildeten USB-Sticks in einer virtuellen Maschine. Ungeprüft sind echte Datenträger, BitLocker, eine verschlüsselte Systemplatte und der Ausdruck des Rettungszettels.
- „Backup“ ist unter Ubuntu 24.04 mit restic 0.16.4 auf virtuellem Bildschirm und mit einem nachgebildeten USB-Stick in einer virtuellen Maschine geprüft, der Rückweg mit Timeshift 24.01 dort einschließlich Zurücksetzen und Neustart. Ungeprüft sind echte USB-Platten, Speicher im Netz und der Rückweg auf Fedora und Arch. Einzelheiten: [Backup und Rückweg](docs/backup.md#prüfstand)
- „Fresser“ ist unter Ubuntu 24.04 auf virtuellem Bildschirm geprüft; die Summe für 191 526 Dateien stimmte mit `du` überein (3,7 Sekunden). Ungeprüft sind Festplatten mit mehreren Millionen Dateien, Btrfs mit Unterlaufwerken und Abbildern, komprimierende Dateisysteme sowie Programme aus Flatpak und Snap. Ordner ohne Leserecht sind nicht enthalten. Der Grafikspeicher wird nicht gemessen. Strg + Z holt auch ohne den Dienst `gvfs` aus dem Papierkorb zurück; die Anzeige des Papierkorbs in „Dateien“ setzt ihn voraus.
- Das Malen auf dem Bildschirm und der große Mauszeiger sind unter Ubuntu 24.04 auf einem virtuellen Bildschirm mit simulierter Maus geprüft. Ungeprüft sind mehrere Bildschirme, vergrößerte Anzeigen, Touchpad, Stift und echte Mäuse. Über einem Programm, das die Tastatur für sich beansprucht, erreichen Tasten die Malfläche nicht; die Werkzeugleiste bleibt bedienbar.
- „Bemalen“ ist unter Ubuntu 24.04 (Qt 6.4) auf virtuellem Bildschirm geprüft. Ungeprüft sind vergrößerte Anzeigen, Stift und Touchbildschirm, sehr große Fotos sowie das Zeichnen über die Grafikkarte. Drehen und das spätere Weiterbearbeiten bereits gespeicherter Formen sind nicht vorgesehen.
- Gemischte Reiter sind mit Firefox ESR 140 und Chromium 159 auf virtuellem Bildschirm (Ubuntu 24.04) geprüft. Ungeprüft sind Firefox aus den Quellen von Mint, Browser aus Flatpak und Snap, vergrößerte Anzeigen, das Zeichnen über die Grafikkarte sowie Eingabemethoden und Vorleseprogramme in eingebetteten Fenstern. Eine Vollbildanzeige des Browsers (F11, Videos) füllt den Reiter, nicht den Bildschirm. Alt + 1 … 9 wechselt die Reiter von Rastona und erreicht den Browser dort nicht. Beim Öffnen ist das Browserfenster kurz an seinem eigenen Platz zu sehen. Die Aufteilung eines Fensters von „Dateien“ wird nach dem Schließen nicht wiederhergestellt.
- „Terminal“ ist mit Ubuntu 24.04 (VTE 0.76) auf virtuellem Bildschirm und gegen einen SSH-Server auf demselben Rechner geprüft. Ungeprüft sind entfernte Server und die übrigen Distributionen sowie das Einrichten der Anmeldung ohne Passwort. Während des Ziehens blendet GTK den Titel des darunterliegenden Reiters aus.
- Die Freigabestufen gelten nur für Helfer, die über Rastona gestartet werden. Was ein Helfer lesen darf, erreicht den Anbieter seines Modells. Dateien, die er im freigegebenen Ordner anlegt oder ändert, können später außerhalb der Abschottung wirken, etwa Skripte oder die Einstellungen und Hooks einer Git-Ablage (`.git`), sobald Git dort im Terminal oder in einer Entwicklungsumgebung ausgeführt wird. „Dateien“ fragt Git deshalb selbst nur abgeschottet ab. In der Stufe „Alles“ kann ein Helfer auch den Not-Aus umgehen, indem er seine Kennzeichnung entfernt.
- Der Vermittler sperrt private Adressen, nicht jedoch die öffentliche Adresse des eigenen Anschlusses. Hinter einem vorgeschalteten Proxy lassen sich Namen, die nur dieser auflöst, nicht prüfen.
- KI-Helfer sind in einer Umgebung mit Ubuntu 24.04 auf virtuellem Bildschirm geprüft, Skins, Regeln und Absturzhilfe mit einem nachgebildeten Helfer und nachgebildeten Absturzmeldungen. Claude Code, Codex, GitHub Copilot, Mistral Vibe, OpenCode, Grok Build und Qwen Code starten in der Abschottung bis zur Anmeldung. Ungeprüft sind Anmeldungen und Antworten mit echten Konten, die Installationsprogramme der Hersteller, Antigravity, echte Einträge von `systemd-coredump` sowie Linux Mint, wo das System die Abschottung untersagen kann.
- Das Aussehen von Nemo ist mit Nemo 6.0 (Ubuntu 24.04) und den Designs Mint-Y geprüft, nicht mit der Nemo-Fassung von Linux Mint 22.3. Andere Dateiverwalter (Nautilus, Dolphin, Thunar) bleiben unverändert.
- Nicht geprüft: echte Hardware, Anmeldebild, WLAN-Anmeldung, Akku- und Helligkeitsanzeige, Bereitschaft, hochauflösende Bildschirme und Touchbedienung.
- Bewegte Hintergründe sind nur mit Zeichnung durch den Prozessor geprüft. Stromverbrauch und Bildrate mit Grafikkarte sowie mehrere Bildschirme sind ungeprüft.
- Mehrere Bildschirme sind an einem virtuellen X-Server mit bis zu drei Ausgängen und angepasstem Treiber geprüft (Anordnen mit Höhenunterschied, Skalieren, Drehen, Spiegeln, Duplizieren ungleicher Auflösungen, An- und Abstecken, Farbprofil). An echter Hardware ist dies ungeprüft.
- HDR, kabellose Bildschirme (Miracast), veränderliche Bildfrequenz und die Helligkeitsregelung externer Bildschirme über deren eigene Elektronik fehlen; HDR ist unter X11 nicht möglich.
- Gesten sind an einem Xorg-Server 21.1 mit nachgebautem Touchpad geprüft (`test/touchpad.conf`), nicht an einem echten Gerät; der nötige Weg ist deshalb ein Richtwert. Den Bewegungen der Finger folgt die Arbeitsfläche nicht stufenlos. Solange ein Menü offen oder der Bildschirm gesperrt ist, wirken Gesten nicht.
- Bluetooth, Akku, Akkus von Zubehör (`test/akkus_nachgebaut.py`) und Zuklappen sind gegen nachgebaute Systemdienste geprüft, HeadsetControl und OpenRazer gegen nachgebaute Antworten nach deren Quelltext. Ungeprüft sind Drucker, Flugmodus und Änderungen, die ein Verwaltungspasswort verlangen.
- Kalender, kDrive und Nextcloud sind gegen nachgebaute Server geprüft, der Schlüsselbund gegen `gnome-keyring`. Ungeprüft sind die Verbindungen mit echten Konten sowie Google Drive, OneDrive und Dropbox. Wetter und Ortssuche sind gegen den echten Dienst geprüft; ungeprüft ist die Einrichtung fehlender Programme über die Paketverwaltung.
- Externe Termine werden für zwei Monate zurück und dreizehn Monate voraus geladen; Kalender werden nicht verändert.
- Vorschaubilder verkleinerter Fenster fehlen im Überblick; dort steht das Programmsymbol.
- Das Endlosband ordnet nur den ersten Bildschirm.
- Das Ziehen von Reitern ist mit Chromium 159 und simulierter Maus auf zwei nachgebildeten Bildschirmen (Xorg mit Dummy-Treiber) geprüft. Ungeprüft sind Brave, Firefox und echte Bildschirme. Bekannte Grenze: Ändert ein Browserfenster kurz nach dem Ziehen eines Reiters seine Größe, etwa durch Maximieren, nehmen andere Fenster von Chromium einige Sekunden lang keinen Reiter an. Das geschieht auch unter Openbox ohne Rastona.
- Selbstordnende Fenster sind auf virtuellem Bildschirm mit Terminals und GTK-Fenstern geprüft, zwei Bildschirme als geteilte virtuelle Fläche. Ungeprüft sind echte Bildschirme sowie Programme, die ihre Lage selbst bestimmen. Programme mit gerundeten Größen, etwa Terminals, füllen ihren Platz nicht ganz.
- Rastona setzt X11 voraus. Eine Wayland-Sitzung ist nicht vorhanden.
- Der Milchglas-Effekt der Leiste zeigt das Hintergrundbild, nicht die Fenster dahinter.
- Für Benutzerkonten, Treiber und neue Drucker öffnet Rastona die vorhandenen Programme des Systems.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE). Die Schriften in `paket/schriften/` stehen unter der SIL Open Font License 1.1, siehe [OFL.txt](paket/schriften/OFL.txt).
