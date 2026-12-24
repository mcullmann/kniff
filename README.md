# Kniff

Tastaturzentrierte Arbeitsoberfläche für KDE Plasma 6 mit der Bedienlogik von Windows 10, elf umschaltbaren Skins und dezenten Lernhinweisen.

![Alle elf Skins und der Bereich „Anpassen“](docs/bilder/alle-skins.png)

## Zielsetzung

Das Projekt untersucht und erprobt, wie sich der Umstieg von Windows 10 auf Linux ohne Einarbeitung gestalten lässt. Drei Annahmen leiten den Entwurf:

1. Vertraute Anordnung (Startknopf, Taskleiste, Infobereich) senkt die Umstiegshürde.
2. Tastenkürzel werden eher behalten, wenn sie einzeln, im passenden Moment und bis zur Bestätigung wiederholt angeboten werden.
3. Sinnvolle Vorgaben müssen ohne Einstellungen genügen; jede Vorgabe muss sich dennoch ändern lassen.

Die Annahmen 1 und 2 sind bislang nicht durch eine Nutzerstudie belegt.

## Einrichtung

Voraussetzungen: eine laufende Sitzung mit KDE Plasma 6 unter Wayland, Python ab 3.9 und Aurorae (Debian/Ubuntu: `kwin-style-aurorae`). Ubuntu 24.04 und darauf aufbauende Systeme wie Linux Mint 22 bieten nur Plasma 5.27 und genügen nicht. Fehlt etwas, nennt die Einrichtung den passenden Weg für das erkannte System und verändert nichts. Administratorrechte sind nur für fehlende Pakete nötig.

Im Terminal des Linux-Rechners, in der Plasma-Sitzung:

```sh
wget -qO- https://github.com/mcullmann/kniff/archive/refs/heads/main.tar.gz | tar xz
kniff-main/installieren
```

**Ausprobieren ohne Installation.** Ein mit Kubuntu 26.04 gestarteter USB-Stick („Kubuntu ausprobieren“) stellt Plasma 6 bereit. Dieselben beiden Befehle richten Kniff dort ein; nach dem Neustart ist der Rechner unverändert. Dieser Weg ist noch nicht erprobt.

Die Einrichtung sichert zuvor die betroffenen Plasma-Einstellungen nach `~/.local/share/kniff/sicherung`. Der ursprüngliche Zustand wird so wiederhergestellt:

```sh
kniff-main/installieren --zurueck
```

Eine weitere Einrichtung aktualisiert die Dateien; Anpassungen und die erste Sicherung bleiben erhalten.

## Bedienung

| Tasten | Wirkung |
|---|---|
| Win + Y | Skins wählen und anpassen |
| Win + ← / → | Fenster auf die linke / rechte Hälfte |
| Win + Q / W / A / S | Fenster in das Viertel oben links / oben rechts / unten links / unten rechts |
| Win + Z | zwischen zwei und vier Fenstern wechseln |
| Win + V, dann 1 … 9 | kopierten Inhalt auswählen; Strg + V fügt ihn ein |
| Win + Leertaste | Befehlsfeld: Befehle, Skins und Programme durch Eintippen ausführen |
| Win + K | Tastaturkarte mit allen belegten Tasten |
| Win + 1 … 9 | Programm an dieser Stelle der Leiste öffnen, wechseln oder verkleinern |
| Win | Startmenü mit Suche |
| Win halten | Übersicht aller Tasten; die Programme in der Leiste zeigen ihre Nummer |

Q, W, A und S liegen auf der Tastatur wie die Viertel auf dem Bildschirm. Einzelne dieser Tasten sind in Plasma anders belegt (Aktivitäten, Übersicht); die Einrichtung gibt sie frei.

![Übersicht bei gehaltener Win-Taste](docs/bilder/tastenhilfe.png)

**Lernhinweise.** Die Leiste zeigt jeweils einen Hinweis, der zur Zahl der offenen Fenster passt. „Kann ich“ blendet ihn dauerhaft aus. Die Trick-Sammlung (Rechtsklick auf die Leiste oder Klick auf die Figur Funki, voreingestellt im Skin Abenteuer) zeigt den Lernstand; ein erneuter Klick auf einen Trick holt den Hinweis zurück.

![Startmenü, Tastaturkarte, Befehlsfeld und Trick-Sammlung](docs/bilder/bereiche.png)

**Startmenü.** Links stehen alle Programme von A bis Z, rechts Kacheln. Ein Rechtsklick heftet Programme an oder entfernt sie. Tippen startet die Suche.

**Zwischenablage.** Nummerierte Felder in der Leiste zeigen die letzten kopierten Inhalte. Ein Klick legt den Inhalt zum Einfügen bereit.

## Anpassen

Der Bereich „Anpassen …“ im Skin-Fenster (Win + Y) ist zunächst geschlossen. Er umfasst Farben, Größe und Platz der Leiste sowie die Stärke von Lichtkante, Leuchten, Lichtschein, Glanz und Schatten. Jede Option lässt sich einzeln zurücksetzen; Anpassungen gelten je Skin und bleiben beim Wechsel erhalten.

![Bereich „Anpassen“](docs/bilder/anpassen.png)

Schriftfarben werden bei geänderten Grundfarben so gewählt, dass der Kontrast mindestens 4,5 : 1 beträgt (WCAG 2.2, Stufe AA). Die Akzentfarbe wird bei Bedarf aufgehellt oder abgedunkelt.

Dieselben Optionen stehen im Terminal bereit:

```sh
kniff liste                            # alle Skins
kniff setze 11                         # Skin einschalten (Nummer oder Name)
kniff anpassen                         # alle Optionen mit ihren Werten
kniff anpassen leuchten=60 akzent=#ff8800
kniff zuruecksetzen leuchten           # eine Option; ohne Angabe alle
```

## Aufbau

| Pfad | Aufgabe |
|---|---|
| `skins/` | Beschreibung jedes Skins (JSON) und sein Hintergrundbild |
| `optionen.json` | alle Anpassungsoptionen; erzeugt die Regler und prüft Eingaben |
| `anpassen.py` | leitet aus Skin und Anpassungen einen eigenen Skin ab |
| `bauen.py` | erzeugt Farbschema, Plasma-Stil und Fensterrahmen |
| `leiste/` | Taskleiste, Skin-Fenster und Lernhinweise (QML) |
| `start/` | Startmenü mit Programmliste und Kacheln (QML) |
| `kwin/` | Fensteranordnung und eigene Tastenkürzel (KWin-Skript) |
| `bin/kniff` | Befehlszeile zum Umschalten und Anpassen |

Ein neuer Skin besteht aus einer weiteren Datei in `skins/` mit gleichnamigem Hintergrund; der Test auf die Zahl der Skins ist dabei anzupassen.

## Prüfung

Ohne laufenden Desktop:

```sh
python3 -m unittest discover test
```

Die Tests bauen jeden Skin mit den Randwerten jeder Option sowie mit 40 zufälligen Kombinationen und prüfen die Gültigkeit der Bilder und die Lesbarkeit. Zusätzlich wurde die Oberfläche in einer virtuellen Sitzung mit Plasma 6.6.4 (Ubuntu) bedient: Einrichtung, erneute Einrichtung, Neuanmeldung, Wiederherstellung, alle Skins, Tastenkürzel und Anpassungen.

## Grenzen

- Nicht geprüft: echte Hardware, mehrere Bildschirme, Touchbedienung, andere Plasma-Versionen als 6.6.4 und der Neustart der Leiste über systemd.
- Die Milchglas-Unschärfe konnte in der virtuellen Sitzung nicht dargestellt und daher nicht beurteilt werden.
- Wird Win nach der Übersicht ohne weitere Taste losgelassen, öffnet sich wie in Windows 10 das Startmenü.
- Bei angedockten Fenstern legt Plasma eine schwebende Leiste an den Rand an.
- Das Einfügen nach Win + V erfordert Strg + V, da Wayland Programmen das Auslösen fremder Tastendrücke verwehrt.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE).
