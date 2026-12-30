# Mehrsprachigkeit

Dieses Dokument beschreibt, wie Rastona in andere Sprachen übertragen wird, wie die Sprache zur Laufzeit bestimmt wird und welche Grenzen das Verfahren hat.

## 1 Ansatz

Der Quelltext bleibt deutsch. Übersetzungen liegen in Katalogen (`sprachen/<kürzel>.po`, Format gettext PO). Beim Packen erzeugt `paket/sprachen` für jede Sprache eine vollständige, übersetzte Kopie des Ordners `rastona/`; die Hintergrundbilder der Skins sind darin Verweise auf das Original, weil sie keinen Text enthalten. Zur Laufzeit wählt `rastona/__init__.py` eine dieser Kopien aus, bevor weitere Teile geladen werden.

Gegenüber einem Aufruf der Art `_("Text")` an jeder Stelle hat das Verfahren zwei Vorteile: Der Quelltext bleibt frei von Übersetzungsaufrufen, und neue Texte sind ohne Zutun der Entwickelnden erfasst. Nachteilig ist der zusätzliche Speicherbedarf je Sprache sowie die Notwendigkeit, Texte von Kennungen zu unterscheiden (Abschnitt 3).

## 2 Wahl der Sprache

Die erste zutreffende Angabe gilt:

1. Umgebungsvariable `RASTONA_SPRACHE` (für Prüfungen);
2. „Sprache von Rastona“ unter Einstellungen, Zeit und Sprache; die Oberfläche lädt danach neu, Programme bleiben offen;
3. Sprache der Anmeldung (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`).

Fehlt eine Angabe oder lautet sie `C`, erscheint Rastona auf Deutsch. Ist eine Sprache gewünscht, zu der es keine Übersetzung gibt, erscheint Rastona auf Englisch. Der Dienst der Bildschirmzeit läuft außerhalb einer Anmeldung und richtet sich nach der Spracheinstellung des Systems.

Texte ohne Übersetzung erscheinen auf Deutsch. Eine unvollständige Übersetzung beeinträchtigt die Funktion daher nicht.

## 3 Erkennung der Texte

`paket/sprachen` zerlegt Python, QML, JavaScript, JSON und die Listen in `rastona/daten` und entscheidet für jede Zeichenkette, ob sie angezeigt wird. Maßgeblich sind Umlaute, mehrere Wörter oder ein großgeschriebenes Einzelwort; Feldnamen, Kennungen, Verweise auf Auswahllisten (`"werte": "schriften"`) und die Namen, unter denen Python der Oberfläche Objekte übergibt, sind ausgenommen. Zusammengesetzte Texte werden zu einem Eintrag mit den Lücken `{0}`, `{1}` …, damit die Übersetzung die Wortstellung ändern kann.

Was die Regeln falsch einordnen, steht in zwei Listen:

| Datei | Inhalt |
|---|---|
| `sprachen/kein-text.jsonl` | Kennungen, die wie Text aussehen: `"Wort"` oder `["Datei", "Wort"]` |
| `sprachen/doch-text.jsonl` | Texte, die wie Kennungen aussehen: `["Datei", "Wort"]`, wahlweise mit dem Quelltext unmittelbar davor |

## 4 Arbeitsablauf

Alle Befehle laufen im Hauptordner des Repositorys.

```sh
python3 paket/sprachen stand               # Umfang je Sprache
python3 paket/sprachen fehlend en          # fehlende Texte als JSONL: ["deutsch", ""]
python3 paket/sprachen einsetzen en DATEI  # ausgefüllte Liste übernehmen
python3 paket/sprachen abgleichen          # Kataloge an den Quelltext anpassen
python3 paket/sprachen bauen ZIEL en       # übersetzten Ordner erzeugen
```

Ein Eintrag mit `msgctxt` gilt nur für die genannte Datei und dient mehrdeutigen Wörtern („Pause“ als Taste und als Erholung). Der Wert `∅` bezeichnet einen absichtlich leeren Text. Eine neue Sprache entsteht durch `einsetzen` mit neuem Kürzel; im Kopf des Katalogs sind anzugeben:

| Feld | Bedeutung | Beispiel |
|---|---|---|
| `X-Gebiet` | Gebietsschema für Datum und Zahlen | `fr_FR` |
| `X-Komma` | Dezimaltrennzeichen | `,` |
| `X-Texterkennung` | Paketendungen von Tesseract (Debian, openSUSE) | `fra french` |

Gehört das Land der Anmeldung zur gewählten Sprache (etwa `en_GB`), gelten dessen Formen für Datum und Zahlen; `X-Gebiet` ist nur die Vorgabe. Ausgenommen ist die Reihenfolge von Tag, Monat und Jahr dort, wo Rastona ein festes Muster verwendet: Sie gehört zum Katalog und folgt in der englischen Fassung stets der amerikanischen Schreibweise mit ausgeschriebenem Monat („Dec 30, 2026“), die auch bei britischer Anmeldung eindeutig ist.

Außer Sätzen enthalten die Kataloge einige sprachabhängige Festlegungen: die Tastenreihen der Tastaturbilder, Datumsformen, Suchwörter des Startmenüs, Rechenwörter und Übungswörter der „Ersten Schritte“. Übungswörter müssen sich auf der üblichen Tastatur der Sprache ohne Sondertasten schreiben lassen.

## 5 Prüfung

`test/test_sprachen.py` erzeugt alle Übersetzungen und prüft: jede Datei ist vorhanden und syntaktisch gültig; Kennungen, Felder der Listen und Namen zwischen Python und Oberfläche stimmen mit dem Original überein; Lücken und Platzhalter sind gültig; das Zerlegen ohne Übersetzung verändert die Bedeutung nicht; die Sprache wird nach Abschnitt 2 gewählt. Fehlende Übersetzungen gelten nicht als Fehler.

Die englische Fassung wurde darüber hinaus in einer Testsitzung auf virtuellem Bildschirm betrachtet (Rundgang, Startmenü, Einstellungen, Uhr, Zwischenablage, Tastaturkarte, Dateien, Terminal, Backup, Handy, Fehlersuche, Verschlüsseln, Fresser, Umzug, Windows-Programme, Webseiten, Bemalen, Erste Schritte), ebenso der Wechsel der Sprache im Betrieb.

Bei Spanisch, Italienisch, Polnisch und Türkisch umfasste die Betrachtung Startmenü und Einstellungen; bei Polnisch und Türkisch zusätzlich Tastaturkarte, Dateien, Uhr, Erste Schritte, Fresser, Handy und Fehlersuche, bei Spanisch Dateien, Uhr und Erste Schritte. Die übrigen Fenster dieser Sprachen wurden nur maschinell geprüft.

## 6 Grenzen

- Die Übersetzungen stammen von einer KI und wurden nicht von Menschen mit der jeweiligen Muttersprache geprüft.
- Befehle und Unterbefehle (`rastona dateien`, `rastona ki aus`) sowie die Namen der Skins bleiben deutsch.
- Installationsassistent, Paketbeschreibung und einzelne Hilfsskripte (`handy-holen`, `handybild-holen`, `windows-holen`, `handy-firewall`) sprechen Deutsch.
- Die Wörter der Rettungsschlüssel stammen aus einer deutschen Liste, damit sie sprachunabhängig gültig bleiben.
- Tastaturbilder folgen der Sprache der Oberfläche, nicht der eingestellten Tastaturbelegung. Bei französischer Belegung (AZERTY) liegen die Tasten Q, W, A und S nicht als Viereck beieinander.
- Die Dokumentation in `docs/` liegt nur auf Deutsch vor.
