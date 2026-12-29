# Diktieren: Spracherkennungen, Auswahl und Messwerte

Win + H halten, sprechen, loslassen: Der erkannte Text erscheint an der Schreibmarke und liegt in der Zwischenablage. Aufnahme und Erkennung laufen vollständig auf dem eigenen Rechner. Eine Verbindung ins Internet besteht nur beim einmaligen Laden der Spracherkennung. Stand: 29. Dezember 2026.

## 1 Zwei Spracherkennungen

| | Parakeet | Whisper |
|---|---|---|
| Modell | parakeet-tdt-0.6b-v3 von NVIDIA, 8-Bit-Fassung im Format ONNX von istupakov | Whisper „small“ von OpenAI, Fassung q5_1 für whisper.cpp |
| Ausführung | onnxruntime 1.28.0 | pywhispercpp 1.5.1 |
| Lizenz des Modells | CC-BY-4.0 (Namensnennung) | MIT |
| Download | etwa 680 MB | etwa 195 MB |
| Arbeitsspeicher beim Diktieren | bis etwa 1,4 GB | etwa 0,4 GB |
| Sprachen | 25 europäische, selbst erkannt, nicht vorgebbar | 99, vorgegeben durch die Sprache des Kontos |
| Voraussetzungen | Python 3.11 bis 3.14, glibc ab 2.28, x86_64 oder aarch64 | Python 3.9 bis 3.15, glibc ab 2.28, x86_64 oder aarch64 |

**Keine Nutzungsmeldungen.** Neuere Fassungen von onnxruntime (nachgewiesen in 1.30.0 bis 1.32.0) enthalten einen Teil, der Nutzungsdaten an Microsoft sendet; mit 1.32.0 wurde ein solcher Verbindungsversuch beobachtet. Rastona verwendet deshalb 1.28.0, deren Programmdatei diesen Teil nicht enthält. Ein Diktat mit Parakeet öffnete in der Aufzeichnung der Systemaufrufe keine Netzverbindung, eines mit Whisper ebenso wenig. Vor jedem Wechsel der Fassung ist das erneut zu prüfen.

Beide brauchen `numpy`. Alle Dateien haben eine im Quelltext hinterlegte SHA-256-Prüfsumme; eine abweichende Datei wird verworfen. Ablageort ist `~/.local/share/rastona/diktat`. Auf Systemen mit musl (Alpine) steht keine der beiden zur Verfügung, da die fertigen Pakete glibc voraussetzen.

## 2 Welche Spracherkennung gilt

Beschreibungen, Umfang und Grenzwerte stehen in `rastona/daten/diktatmodelle.txt`. Rastona entscheidet in dieser Reihenfolge:

1. Einstellung des Kontos: Win + I, „Diktieren“, oder `rastona einstellen diktat.modell=whisper`
2. Wahl beim Einrichten des Rechners (`/etc/rastona/diktatmodell`), gültig für alle Konten
3. eine bereits geladene Spracherkennung
4. Empfehlung nach dem Arbeitsspeicher: Parakeet ab 5500 MB (`MemTotal`), sonst Whisper

Der Grenzwert ist eine Abschätzung aus dem gemessenen Bedarf von 1,4 GB und angenommenen 3 bis 4 GB für Oberfläche und Browser. Rechner mit nominell 6 GB und mehr liegen darüber, solche mit 4 GB darunter. Eine Messung auf Rechnern mit 4, 6 oder 8 GB liegt nicht vor.

Der Prozessor geht nicht in die Empfehlung ein, weil Parakeet in allen untersuchten Fällen die kürzere Wartezeit hatte (Abschnitt 4).

### 2.1 Verzicht auf das Diktieren

Das Diktieren lässt sich an zwei Stellen ausschließen.

| | Abwahl beim Einrichten | Schalter im Konto |
|---|---|---|
| Ort | Assistent, Häkchen „Diktieren“ oder „Gar keine Spracherkennung“, oder `installieren --diktat keins` | Win + I, „Diktieren“, oder „Brauche ich nicht“ bei der ersten Nachfrage |
| Geltung | alle Konten des Rechners | nur das eigene Konto |
| Paket `python3-numpy` | wird nicht installiert | bleibt |
| Seite „Diktieren“ in den Einstellungen | entfällt; „Das hat Rastona mitgebracht“ nennt den Stand | enthält nur noch den Schalter |
| Rückkehr | `installieren --auswahl` | Schalter wieder einschalten |

In beiden Fällen ist die Tastenkombination frei und kann neu vergeben werden. Das Diktieren fehlt in der Tastaturkarte, in der Tastenhilfe, in den Lernhinweisen, im Befehlsfeld und in den Auswahllisten für Tasten, Ecken und Mausknöpfe. Laufende Aufnahmen und Erkennungen werden beendet, ein laufender Download wird abgebrochen und sein unvollständiger Rest entfernt. Die Fehlersuche nennt in beiden Fällen den Grund und den Rückweg. Eine eigene Tastenbelegung für das Diktieren bleibt gespeichert und gilt nach dem Wiedereinschalten erneut.

Bereits geladene Spracherkennungen löscht Rastona nicht von selbst. Solange eine vorhanden ist, bleibt sie auf der Seite „Diktieren“ mit einer Schaltfläche zum Löschen aufgeführt, auch nach einer Abwahl beim Einrichten.

## 3 Ablauf

Beim Drücken der Tasten startet ein eigener Vorgang, der das Modell bereits während des Sprechens lädt. Parakeet bleibt nach dem Diktat zwei Minuten im Arbeitsspeicher (einstellbar von 0 bis 60 Minuten unter „Für Experten“), Whisper wird sofort beendet: Es lädt in etwa 0,2 s, sodass ein Verbleib keinen messbaren Gewinn bringt.

Aufnahmen über 30 s teilt Rastona für Parakeet an der leisesten Stelle zwischen der 20. und der 30. Sekunde. Ungeteilt stieg der Speicherbedarf bei 120 s auf 2,1 GB und die Rechenzeit auf 10 s, geteilt blieb es bei 1,4 GB und 4 bis 5 s. Die Wortfehlerrate zusammengesetzter Aufnahmen von 71 bis 164 s entsprach mit 4,6 % jener der einzelnen Sätze.

### 3.1 Halten oder Antippen

Die Einstellung „Win und H“ (Win + I, „Diktieren“) legt fest, wie Anfang und Ende der Aufnahme bestimmt werden.

| | Halten (Vorgabe) | Antippen |
|---|---|---|
| Beginn | Drücken | erstes Drücken |
| Ende | Loslassen | zweites Drücken |
| längste Aufnahme | 2 Minuten | 10 Minuten |

Beim Antippen nennt die Anzeige während der Aufnahme die Tasten zum Beenden. Nach Ablauf der längsten Aufnahme endet sie von selbst, und das bis dahin Gesprochene wird geschrieben. Der Text erscheint in dem Fenster, das nach der Erkennung den Tastaturfokus hat. Wiederholungen einer gehaltenen Taste gelten als ein einziger Druck. Beides richtet sich nach der tatsächlichen Belegung, nicht nur nach Win + H. Auslöser ohne Loslassen, etwa eine Bildschirmecke, ein Mausknopf oder `rastona tue diktieren`, beginnen und beenden die Aufnahme in beiden Einstellungen durch zweimaliges Auslösen.

## 4 Messwerte

**Umgebung.** Virtuelle Maschine mit vier Kernen (Intel Xeon, 2,1 GHz) und 16 GB Arbeitsspeicher. Um einfachere Prozessoren nachzubilden, wurden Befehlssatzerweiterungen vor den Programmen verborgen; Takt und Speicheranbindung blieben unverändert. Die Zeiten sind Mediane aus drei Läufen und gelten nicht für andere Rechner.

**Genauigkeit auf Deutsch.** Wortfehlerrate nach Angleichung von Großschreibung, Satzzeichen und Zahlen; Zufallsstichprobe.

| Aufnahmen | Parakeet | Whisper |
|---|---|---|
| 120 vorgelesene Sätze (FLEURS, 28 min) | 4,5 % | 9,4 % |
| 80 frei gesprochene Telefonanfragen (MInDS-14, 16 min) | 13,2 % | 16,2 % |

Der Abstand liegt bei 3,5 bis 6,4 und 1,4 bis 4,6 Prozentpunkten (95-%-Bereich, Bootstrap). Die Abschriften von MInDS-14 enthalten selbst Fehler, die absoluten Werte sind dort überhöht.

**Wartezeit in Sekunden nach dem Ende der Aufnahme**, ohne den Vorsprung durch das Laden während des Sprechens:

| Prozessor nachgebildet | Tonlänge | Parakeet, neu geladen | Parakeet, bereit | Whisper, neu geladen |
|---|---|---|---|---|
| mit AVX2, ohne AVX-512 | 4 s | 2,0 | 0,3 | 4,8 |
| | 10 s | 2,2 | 0,7 | 5,1 |
| | 20 s | 2,9 | 1,2 | 5,5 |
| ohne AVX (nur für Parakeet wirksam) | 4 s | 1,8 | 0,7 | – |
| | 10 s | 2,6 | 1,5 | – |
| | 20 s | 4,0 | 3,0 | – |

Whisper ist fest für AVX2 übersetzt; auf Prozessoren ohne AVX2 ist mit einem Abbruch zu rechnen. Geprüft ist das nicht. Liegt Parakeet nicht im Zwischenspeicher der Festplatte, dauert das Laden länger; einmalig wurden 11 s gemessen.

**Rauschen ohne Sprache** (drei Proben) ergab bei Parakeet keinen Text, bei Whisper Geräuschangaben in Klammern, die Rastona verwirft.

## 5 Prüfstand

Geprüft: Laden, Auswahl, Wechsel, Löschen und Diktieren mit beiden Spracherkennungen in einer Sitzung unter Ubuntu 24.04 (Python 3.12) mit Computerstimme und virtuellem Mikrofon; Erkennung echter Stimmen über Dateien.

Verzicht auf das Diktieren (Abschnitt 2.1), in derselben Umgebung: Ausschalten und Wiedereinschalten, freie Tastenkombination, Abbruch eines Downloads samt Entfernen des Rests, Löschen im ausgeschalteten Zustand sowie Abwahl mit `installieren --ohne diktat`. Der Assistent im Fenster wurde dafür nicht erneut durchlaufen.

Antippen (Abschnitt 3.1), in derselben Umgebung mit Whisper: Beginn und Ende per Tastendruck, Wiederholungen einer gehaltenen Taste, Auslösen ohne Taste sowie Halten mit selbst belegter Tastenkombination. Nicht geprüft ist das selbsttätige Ende nach 10 Minuten.

Nicht geprüft: echte Mikrofone, einzelne Wörter und sehr kurze Diktate, aarch64, Rechner mit wenig Arbeitsspeicher, andere Sprachen als Deutsch.

## 6 Befehle

Ort: Terminal in der Rastona-Sitzung.

```
rastona einstellen diktat.modell=parakeet     # oder whisper; leer bedeutet: automatisch
rastona einstellen diktat.an=aus               # Diktieren ganz ausschalten; „an“ schaltet es wieder ein
rastona einstellen diktat.taste=tippen          # einmal drücken beginnt, noch einmal beendet; „halten“ ist die Vorgabe
rastona einstellen diktat.behalten=10         # Minuten, die Parakeet bereitliegt
python3 -I /usr/share/rastona/rastona/diktat.py modelle     # was es gibt, was geladen ist, was empfohlen wird
```
