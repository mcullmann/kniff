# Kniff

Tastaturzentrierte, eigenständige Arbeitsumgebung für Linux mit der Bedienlogik von Windows 10, elf umschaltbaren Skins und dezenten Lernhinweisen.

![Alle elf Skins](docs/bilder/alle-skins.png)

## Zielsetzung

Das Projekt untersucht und erprobt, wie sich der Umstieg von Windows 10 auf Linux ohne Einarbeitung gestalten lässt. Drei Annahmen leiten den Entwurf:

1. Vertraute Anordnung (Startknopf, Taskleiste, Infobereich) senkt die Umstiegshürde.
2. Tastenkürzel werden eher behalten, wenn sie einzeln, im passenden Moment und bis zur Bestätigung wiederholt angeboten werden.
3. Sinnvolle Vorgaben müssen ohne Einstellungen genügen; jede Vorgabe muss sich dennoch ändern lassen.

Die Annahmen 1 und 2 sind bislang nicht durch eine Nutzerstudie belegt.

## Einrichtung

Kniff wird neben der vorhandenen Oberfläche installiert und im Anmeldebild als Sitzung „Kniff“ ausgewählt. Die bisherige Oberfläche (etwa Cinnamon) bleibt unverändert und weiterhin wählbar. Ein eigenes Einstellungsprofil trennt Schriftbild und Farbschema von Kniff von denen der bisherigen Oberfläche.

**Linux Mint, Ubuntu, Debian.** Im Terminal des Rechners; das Skript baut ein Paket und übergibt es `apt`:

```sh
wget -qO- https://github.com/mcullmann/kniff/archive/refs/heads/main.tar.gz | tar xz
kniff-main/installieren
```

Danach abmelden, im Anmeldebild die Sitzung „Kniff“ wählen und anmelden.

**Fedora, Arch, openSUSE.** Dieselben Befehle verwenden dort `dnf`, `pacman` oder `zypper`. Diese Wege sind noch nicht erprobt.

**Entfernen.** Im Terminal des Rechners, vorzugsweise aus der anderen Oberfläche heraus:

```sh
kniff-main/installieren --zurueck
```

| System | Stand der Prüfung |
|---|---|
| Ubuntu 24.04 (Basis von Linux Mint 22) | Paket eingerichtet, Sitzung in virtuellem Bildschirm bedient, Paket entfernt |
| Linux Mint 22 mit Anmeldebild, echte Hardware | noch nicht geprüft |
| Fedora, Arch, openSUSE | noch nicht geprüft |

## Bedienung

| Tasten | Wirkung |
|---|---|
| Win | Startmenü mit Suche |
| Win halten | Übersicht der Tasten; die Programme in der Leiste zeigen ihre Nummer |
| Win + ← / → | Fenster auf die linke / rechte Hälfte |
| Win + ↑ / ↓ | Fenster vergrößern / verkleinern |
| Win + Q / W / A / S | Fenster in das Viertel oben links / oben rechts / unten links / unten rechts |
| Win + Z | zwischen zwei und vier Fenstern wechseln |
| Win + Umschalt + Pfeil | Fenster mit dem Nachbarn tauschen oder auf den nächsten Bildschirm legen |
| Win + Strg + ← / → | vorige / nächste Arbeitsfläche |
| Win + Tab, dann 1 … 9 | Überblick über alle Fenster; die Ziffer springt hin |
| Win + ^ | Schublade: ein Fenster von oben herein- und wieder wegschieben |
| Win + Umschalt + ^ | Inhalt der Schublade auswählen |
| Win + G | Fensterstapel: weitere Fenster als Reiter an denselben Platz legen |
| Win + Bild ab / auf, Win + Umschalt + G | im Stapel blättern, Fenster vom Stapel nehmen |
| Win + Umschalt + T | Text aus einem Bildschirmbereich kopieren |
| Win + H halten | diktieren |
| Win + D | Schreibtisch zeigen |
| Win + V, dann 1 … 9 | kopierten Inhalt auswählen und einfügen |
| Win + Leertaste | Befehlsfeld: Befehle, Skins und Programme durch Eintippen ausführen |
| Win + K | Tastaturkarte mit allen belegten Tasten |
| Win + Y | Skins wählen und anpassen |
| Win + N | WLAN, Ton und Helligkeit |
| Win + C | Kalender, Wetter und Widgets (auch: Klick auf die Uhr) |
| Win + E, Win + L, Win + P | Dateien, Sperren, Bildschirme |
| Win + Umschalt + S, Druck | Bildschirmfoto eines Bereichs / des ganzen Bildschirms |
| Win + 1 … 9 | Programm an dieser Stelle der Leiste öffnen, wechseln oder verkleinern |

Q, W, A und S liegen auf der Tastatur wie die Viertel auf dem Bildschirm.

![Skins, Überblick, Fensterstapel und Tastenhilfe](docs/bilder/bereiche.png)

**Bildschirmecke.** Der Startknopf reicht bis in die äußerste Ecke unten links, auch bei schwebender Leiste; Programme und Uhr reichen ebenso bis zum Bildschirmrand. Liegt die Leiste an einer anderen Seite, erscheint der Startknopf in dieser Ecke, sobald die Maus sie erreicht. Bei Vollbildprogrammen bleibt die Ecke frei.

**Lernhinweise.** Die Leiste zeigt jeweils einen Hinweis, der zur Zahl der offenen Fenster passt. „Kann ich“ blendet ihn dauerhaft aus. Die Trick-Sammlung (Rechtsklick auf die Leiste) zeigt den Lernstand; ein erneuter Klick auf einen Trick holt den Hinweis zurück.

**Zwischenablage.** Nummerierte Felder in der Leiste zeigen die letzten kopierten Inhalte. Inhalte, die ein Passwortverwalter als geheim kennzeichnet, werden nicht aufgenommen. Der Verlauf liegt nur im Arbeitsspeicher.

**Fensterpaare.** Nach dem Andocken an die linke oder rechte Hälfte schlägt Kniff ein zweites Fenster für die andere Hälfte vor. Beide bilden ein Paar: Wird eines nach vorn geholt, folgt das andere. Der Vorschlag lässt sich unter „Fenster ordnen“ abschalten.

**Text aus Bild.** Die Erkennung übernimmt Tesseract auf dem Rechner selbst. Das Paket `tesseract-ocr` wird als Empfehlung mitinstalliert.

**Diktieren.** Beim ersten Aufruf lädt Kniff nach Rückfrage whisper.cpp und das Modell „small“ (zusammen etwa 195 MB, Prüfsummen sind hinterlegt) nach `~/.local/share/kniff/diktat`. Aufnahme und Erkennung laufen danach ausschließlich lokal. Mit einer synthetischen Stimme (7 s Sprache, vier virtuelle Prozessorkerne) dauerte die Erkennung etwa 4 s; die Erkennungsgüte mit echten Stimmen ist nicht untersucht.

**Widgets.** Hinter der Uhr liegt eine Fläche mit bis zu drei Spalten, deren Inhalt sich über den Stift frei zusammenstellen lässt. Zur Wahl stehen Uhr mit Weltzeit, Wetter, Kalender, nächste Termine, letzte Änderungen, Meldungen, Timer, Countdown, Aufgaben, Notiz, Musik, Foto, Schlagzeilen (RSS) und Auslastung des Rechners; jede Art ist mehrfach möglich. Abschnitt [Widgets und ihre Datenquellen](#widgets-und-ihre-datenquellen) beschreibt Herkunft und Schutz der Daten.

![Widgets hinter der Uhr und die Auswahl neuer Widgets](docs/bilder/widgets.png)

**Endlosband.** Für erfahrene Personen steht unter „Fenster ordnen“ eine fortlaufende Fensterreihe zur Wahl, von der zwei oder drei Fenster zugleich sichtbar sind. Win + ← / → blättert, mit Umschalt rückt das Fenster weiter. Die Vorgabe ist „Aus“.

**Dateiverwalter.** Win + E öffnet den Dateiverwalter des Systems. Ist dies Nemo (Vorgabe in Linux Mint), übernimmt er Farben und Rundungen des Skins; die Aufteilung des Fensters bleibt unverändert, andere Programme behalten ihr Aussehen. Der Schalter „Ordner | Pfad“ in der Kopfzeile legt dauerhaft fest, ob der Ort als anklickbare Ordnerfolge oder als bearbeitbarer Text erscheint. Die Wahl gilt für alle Fenster und bleibt nach dem Abmelden erhalten. Der Schalter setzt das Paket `nemo-python` voraus, das `installieren` bei vorhandenem Nemo mit einrichtet; ohne das Paket ist dieselbe Wahl in Nemo unter Ansicht → Werkzeugleiste möglich.

![Dateiverwalter in vier Skins](docs/bilder/dateiverwalter.png)

## Anpassen

Der Bereich „Anpassen …“ im Skin-Fenster (Win + Y) ist zunächst geschlossen. Er umfasst Farben, Größe und Platz der Leiste sowie die Stärke von Lichtkante, Leuchten, Lichtschein, Glanz und Schatten. Jede Option lässt sich einzeln zurücksetzen; Anpassungen gelten je Skin und bleiben beim Wechsel erhalten.

Schriftfarben werden bei geänderten Grundfarben so gewählt, dass der Kontrast mindestens 4,5 : 1 beträgt (WCAG 2.2, Stufe AA). Die Akzentfarbe wird bei Bedarf aufgehellt oder abgedunkelt.

Dieselben Optionen stehen im Terminal bereit:

```sh
kniff liste                            # alle Skins
kniff setze 11                         # Skin einschalten (Nummer oder Name)
kniff anpassen                         # alle Optionen mit ihren Werten
kniff anpassen leuchten=60 akzent=#ff8800
kniff zuruecksetzen leuchten           # eine Option; ohne Angabe alle
```

## Widgets und ihre Datenquellen

Alle Quellen werden ausschließlich gelesen. Ein Abruf erfolgt nur beim Öffnen der Fläche und nur, wenn der letzte Stand veraltet ist (Dateien 3, Kalender 15, Wetter und Schlagzeilen 30 Minuten).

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

**Zugangsdaten.** Passwörter, Tokens und geheime Adressen werden nur im Schlüsselbund des Systems abgelegt (Secret Service, etwa `gnome-keyring`), erst nach erfolgreicher Prüfung und nie in Dateien von Kniff. Passwörter werden nur verschlüsselt übertragen (ausgenommen Adressen im eigenen Heimnetz) und bei Weiterleitungen nicht an fremde Server weitergegeben.

**Ablage.** Aufbau, Notizen, Aufgaben und selbst eingetragene Termine stehen in `~/.config/kniff/widgets.json`, zuletzt abgerufene Daten in `~/.cache/kniff`. Beide Orte sind nur für die angemeldete Person lesbar.

**Freiwillige Bausteine.** `rclone` (Dropbox) und `gnome-online-accounts-gtk` (Google Drive, OneDrive) werden genutzt, wenn sie vorhanden sind, und sind keine Voraussetzung.

## Aufbau

Kniff ist eine X11-Sitzung. Fensterrahmen und Fensterverwaltung übernimmt Openbox, Schatten und Durchsichtigkeit picom; Leiste, Startmenü, Benachrichtigungen, Infobereich, Fensteranordnung und Tastenkürzel stammen aus diesem Projekt (Python, Qt 6, QML). Die Verständigung mit Fenstern und Programmen folgt den freedesktop-Standards (EWMH, StatusNotifierItem, Desktop Notifications), sodass keine Teile von GNOME, KDE oder Cinnamon erforderlich sind.

| Pfad | Aufgabe |
|---|---|
| `kniff/sitzung.py` | startet und überwacht die Bestandteile der Sitzung |
| `kniff/shell.py`, `kniff/qml/` | Leiste, Startmenü und alle weiteren Flächen |
| `kniff/fenster.py` | Fensteranordnung und Tastenkürzel |
| `kniff/ideen.py`, `kniff/diktat.py` | Überblick, Schublade, Paare, Stapel, Text aus Bild, Diktieren |
| `kniff/dienste.py` | Benachrichtigungen, Infobereich, Ton, Netz, Akku, Energie |
| `kniff/widgets.py`, `kniff/holen.py` | Widgets hinter der Uhr; Datenabruf in einem eigenen Vorgang |
| `kniff/kalender.py`, `kniff/tresor.py` | iCalendar und Wiederholungen; Zugangsdaten im Schlüsselbund |
| `kniff/programme.py` | installierte Programme, Suche, Autostart |
| `kniff/skins.py`, `kniff/daten/` | Skins, Optionen und ihre Prüfung |
| `kniff/design.py` | überträgt den Skin auf Fensterrahmen und Programme |
| `kniff/dateiverwalter.py`, `nemo/` | Aussehen von Nemo; Erweiterung mit dem Schalter „Ordner \| Pfad“ |
| `paket/` | Paketbau für Debian-Systeme und Dateiliste für andere |

## Prüfung

Ohne laufende Oberfläche:

```sh
python3 -m unittest discover test
```

Die Tests bilden jeden Skin mit den Randwerten jeder Option und prüfen Wirkung und Lesbarkeit, ferner die Tastenbelegung, die Fensterplätze und das gleichzeitige Laden von Bildern. In einer laufenden Testsitzung führt `python3 test/in_sitzung.py` die Bedienung mit echten Tastendrücken aus und misst die Lage der Fenster.

## Grenzen

- Das Aussehen des Dateiverwalters ist mit Nemo 6.0 (Ubuntu 24.04) und den Designs Mint-Y geprüft, nicht mit der Nemo-Fassung von Linux Mint 22.3. Andere Dateiverwalter (Nautilus, Dolphin, Thunar) bleiben unverändert.
- Nicht geprüft: echte Hardware, Anmeldebild, WLAN-Anmeldung, Akku- und Helligkeitsanzeige, Bereitschaft, mehrere Bildschirme, hochauflösende Bildschirme und Touchbedienung.
- Kalender, kDrive und Nextcloud sind gegen nachgebaute Server geprüft, der Schlüsselbund gegen `gnome-keyring`. Ungeprüft sind die Verbindungen mit echten Konten sowie Google Drive, OneDrive und Dropbox.
- Externe Termine werden für zwei Monate zurück und dreizehn Monate voraus geladen; Kalender werden nicht verändert.
- Vorschaubilder verkleinerter Fenster fehlen im Überblick; dort steht das Programmsymbol.
- Das Endlosband ordnet nur den ersten Bildschirm.
- Kniff setzt X11 voraus. Eine Wayland-Sitzung ist nicht vorhanden.
- Der Milchglas-Effekt der Leiste zeigt das Hintergrundbild, nicht die Fenster dahinter.
- Größere Systemeinstellungen (Drucker, Benutzerkonten) werden mit den vorhandenen Programmen des Systems vorgenommen.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE).
