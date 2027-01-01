# Sprachsteuerung, leichte Sprache und Bildbeschreibung

Dieses Dokument beschreibt Bedienung, Verfahren, Datenschutz und Grenzen von drei Funktionen, die Lesen, Klicken und Tippen ersetzen können. Alle drei sind ab Werk ausgeschaltet beziehungsweise an die ausgeschaltete KI gebunden. Stand: 1. Januar 2027, Fassung 0.88.0.

## 1 Sprachsteuerung

### 1.1 Bedienung

Win + Umschalt + Leertaste halten, sprechen, loslassen. Ob die Taste gehalten oder angetippt wird, richtet sich nach der Einstellung des Diktierens. Mit „Immer zuhören“ entfällt die Taste; ein Befehl beginnt dann mit dem Aufrufwort „Computer“ oder einem eigenen Wort ab fünf Buchstaben.

| Zweck | Beispiele |
|---|---|
| Öffnen | „Öffne Firefox“, „Öffne den Ordner Briefe“ |
| Anklicken | „Klick auf Speichern“, „Doppelklick auf Urlaub“, „Rechtsklick auf …“ |
| Anklicken nach Nummer | „Zeig Nummern“, danach „Drei“ |
| Schreiben, Tasten | „Schreibe Hallo Oma“, „Drück Strg S“, „Kopieren“ |
| Blättern | „Runter“, „Hoch“ |
| Fenster, Ton, Rechner | „Fenster nach links“, „Lauter“, „Sperren“ sowie jede Aktion der Tastenbelegung unter ihrem Namen |
| Suchen, Hilfe | „Suche nach Rechnung“, „Was kann ich sagen?“ |
| KI | „Was steht hier?“, „Was ist auf dem Bild?“ |

Passen mehrere Ziele, erscheinen sie nummeriert. Bei dauerndem Zuhören zeigt ein Zeichen am Bildschirmrand, dass das Mikrofon geöffnet ist; ein Klick darauf oder „Hör nicht mehr zu“ beendet es.

### 1.2 Verfahren

1. **Aufnahme.** `parec` liefert 16 kHz, mono. Beim Zuhören trennt ein Pegelvergleich mit mitlaufendem Grundrauschen Sätze ab; 0,7 Sekunden Stille beenden einen Satz, 12 Sekunden sind die Obergrenze.
2. **Erkennung.** Es dient die für das [Diktieren](diktieren.md) geladene Spracherkennung (Parakeet oder Whisper).
3. **Auswertung.** `rastona/sprachbefehle.py` vergleicht den Satz mit `rastona/daten/sprachbefehle.json` (Deutsch, Englisch, Französisch, Spanisch, Italienisch, Polnisch, Türkisch). Es gilt die Sprache der Oberfläche. Einzelne kurze Wörter gibt Parakeet mitunter englisch wieder („Yeah“ statt „Ja“); diese Fälle werden zugeordnet.
4. **Klickziele.** Programme nennen ihre Bedienelemente über AT-SPI (`rastona/knoepfe.py`). Ergänzend liest `tesseract` die Schrift im Fenster.
5. **Ausführung.** Maus und Tastatur bedient die Erweiterung XTEST.

Mit der Stimme nicht ausführbar sind das Erhöhen der Freigabestufe der KI, das erzwungene Beenden von Programmen, der Neustart der Oberfläche und der Einschaltknopf. Ein Lautsprecher in Hörweite könnte solche Befehle sonst auslösen.

### 1.3 Übergabe an einen KI-Helfer

Versteht Rastona einen Satz nicht, fragt es, ob der KI-Helfer übernehmen soll. Ohne Zustimmung verlässt kein Satz den Rechner.

| Freigabestufe | Verhalten |
|---|---|
| Aus | keine Übergabe |
| Nur reden | Antwort als Text am unteren Bildschirmrand, auf Wunsch vorgelesen |
| Bestimmte Ordner, Bestimmte Programme, Alles | der Helfer startet im Terminal mit dem Satz als Auftrag; es gelten alle Grenzen der Stufe, das Protokoll und der Not-Aus (Win + Esc) |

Der Auftrag steht in einer nur für das eigene Konto lesbaren Datei. Die Befehlszeile, die andere Konten des Rechners einsehen können, enthält nur einen festen Satz. In den Stufen „Bestimmte Programme“ und „Alles“ kann der Helfer mit `rastona-ki sage` Sätze einblenden, in der Stufe „Alles“ mit `rastona-ki zeige` zusätzlich eine Stelle umrahmen.

### 1.4 Verhältnis zu OpenAI Skydive

Skydive ist die Sprachbedienung der ChatGPT-App. Nach den Angaben von OpenAI ([Hilfe](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows), [Dokumentation](https://learn.chatgpt.com/docs/features/skydive), abgerufen am 1. Januar 2027) steht sie unter macOS und Windows zur Verfügung, nicht unter Linux; eine Schnittstelle für andere Programme ist nicht dokumentiert. Die [ChatGPT-App für Linux](https://learn.chatgpt.com/docs/linux/linux-app.md) liegt als Vorschau ohne Bedienung des Rechners vor.

Rastona bildet die Arbeitsweise deshalb mit eigenen Mitteln nach: sprechen, Bildschirm zeigen, bedienen lassen. Von OpenAI eignet sich dafür gegenwärtig der KI-Helfer „Codex“. Mit der Einstellung „Dann hilft: Die ChatGPT-App“ kopiert Rastona den Satz und öffnet die App; einfügen muss ihn die Person selbst. Erscheint Skydive für Linux, lässt es sich über eine eigene Taste (Einstellungen, „Tasten“) aufrufen.

## 2 Text in leichter Sprache

Win + Umschalt + E zeigt den markierten Text. Ist nichts markiert, liest `tesseract` das vordere Fenster. Nach einem Klick auf „In leichter Sprache“ erhält der KI-Helfer den Text mit der Anweisung, kurze Sätze mit je einem Gedanken zu bilden, schwere Wörter zu erklären, Zahlen und Fristen unverändert zu lassen und nichts zu ergänzen. Die Anweisung orientiert sich an den Regeln für Leichte Sprache, ersetzt aber nicht die dort vorgesehene Prüfung durch Menschen mit Lernschwierigkeiten.

## 3 Bildbeschreibung

Win + Umschalt + B nimmt das vordere Fenster auf; zur Wahl stehen ferner der ganze Bildschirm und ein kopiertes Bild. Für einzelne Bilddateien enthält „KI dazu fragen“ im Dateimanager dieselbe Möglichkeit. Das Bild wird auf höchstens 1568 Bildpunkte verkleinert und neu gezeichnet, wodurch Angaben wie der Aufnahmeort entfallen. Es erscheint vor dem Versand in der Klappe und wird mit deren Schließen gelöscht.

| Helfer | Bilder |
|---|---|
| Claude Code, Codex, GitHub Copilot, OpenCode | ja |
| Antigravity, Mistral Vibe, Grok Build, Qwen Code, eigener Befehl | nein; Rastona weist darauf hin |

Der Helfer läuft dabei in der Abschottung „Nur reden“ und erreicht ausschließlich seinen Anbieter. Die Einstellung „Darf Bilder ansehen, die ich ihr zeige“ schaltet die Funktion ab.

## 4 Datenschutz

Ton und erkannte Sätze bleiben im Arbeitsspeicher des eigenen Rechners. Sätze ohne Aufrufwort werden unmittelbar verworfen. Bei gesperrtem Bildschirm ist das Mikrofon geschlossen. Beim Laden fremder Einstellungsdateien werden Änderungen an „Sprachsteuerung“, „Immer zuhören“ und dem Helfer vorab angezeigt.

## 5 Grenzen

- Eine Erkennung der sprechenden Person findet nicht statt. Jede Stimme im Raum kann Befehle geben.
- Erkannte Schrift ist nicht immer anklickbar; Symbole ohne Beschriftung erscheinen nur, wenn das Programm sie über AT-SPI nennt.
- Programme, die vor dem Einschalten liefen, nennen ihre Bedienelemente teils erst nach einem Neustart.
- Antworten und Beschreibungen einer KI können falsch sein.

## 6 Prüfstand

Geprüft in einer Sitzung unter Ubuntu 24.04 auf einem virtuellen Bildschirm, mit Parakeet und künstlich erzeugten Stimmen (Piper, eSpeak NG) über ein virtuelles Mikrofon: Aufrufwort, Öffnen, Anklicken nach Name und Nummer, Rückfrage, Antwort, Auftrag in den Stufen „Bestimmte Programme“ und „Alles“, Zeigen auf eine Stelle des Bildschirms, Schweigen bei gesperrtem Bildschirm, Vorschau und Antwort zu Text und Bild. Öffnen und Nummern wurden zusätzlich mit dem gebauten Paket auf Englisch geprüft. Den KI-Helfer vertrat ein nachgestelltes Programm; die Argumente von Claude Code 2.1.358 wurden mit dem echten Programm gegen einen nachgestellten Server geprüft. Die Argumente von Codex, GitHub Copilot und OpenCode sind nur mit deren Hilfetexten abgeglichen.

Nicht geprüft: die übrigen fünf Sprachen in einer Sitzung (ihre Befehle prüft `test/test_sprachsteuerung.py` nur als Text), echte Mikrofone und Stimmen, Umgebungsgeräusche, Dialekte, echte KI-Konten, die Güte der Ausgaben in leichter Sprache, die ChatGPT-App für Linux sowie die Nutzung durch Menschen mit Einschränkungen.
