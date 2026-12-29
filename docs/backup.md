# Backup und Rückweg nach Updates

Rastona unterscheidet zwei Schutzziele. Das **Backup** bewahrt die persönlichen Dateien eines Kontos auf einem zweiten Datenträger. Der **Rückweg** stellt Programme und System nach einem missglückten Update wieder her. Beide sind ab Werk ausgeschaltet; nichts wird ohne Zustimmung eingerichtet oder gestartet. Dieses Dokument beschreibt Bedienung, Verfahren, Grenzen und Prüfstand.

![Übersicht, Zurückholen und Rückweg](bilder/backup.png)

## Backup

### Bedienung

| Vorhaben | Weg |
|---|---|
| Einrichten | Startmenü → „Backup“ oder Einstellungen → „Backup“; fünf Schritte: Ziel, Umfang, Passwort, Rettungszettel, Zeitpunkt |
| Sofort sichern | „Jetzt sichern“ oder `rastona backup jetzt` |
| Etwas zurückholen | „Zurückholen“: Zeitpunkt wählen, Dateien ankreuzen, Zielort bestätigen |
| Ältere Fassung einer Datei | in „Dateien“: Rechtsklick → „Weitere“ → „Frühere Fassungen …“ |
| Neuer Rechner | „Ich habe schon ein Backup“, Platte wählen, Passwort oder Rettungsschlüssel eingeben |
| Platte abziehen | vorher „Platte auswerfen“ |

Als Ziel eignen sich USB-Platten und USB-Sticks, Ordner, eingehängte Netzlaufwerke sowie, für Fortgeschrittene, sftp, REST-Server, S3, B2, Azure, Google Cloud Storage, Swift und rclone. Mehrere Ziele nebeneinander sind möglich.

### Verfahren

Die Sicherung übernimmt das freie Programm [restic](https://restic.net). Es verschlüsselt grundsätzlich, zerlegt Dateien in Abschnitte und speichert gleiche Abschnitte nur einmal. Jeder Lauf ergibt einen vollständigen Stand, obwohl nur Änderungen Platz belegen. Fehlt restic, holt Rastona es nach Rückfrage aus den Paketquellen der Distribution.

Ein Lauf besteht aus drei Teilen:

1. **Sichern.** Erfasst wird der persönliche Ordner oder eine Auswahl daraus. Zwischenspeicher, Papierkorb und heruntergeladene Spiele bleiben außen vor. Geöffnete Geheimfächer (gocryptfs) werden ausgelassen, damit ihr Inhalt nicht außerhalb des Fachs landet; ihr verschlüsselter Ordner wird gesichert. Verknüpfungen, die direkt in einem gesicherten Ordner liegen und zu einem eigenen Ordner außerhalb führen (etwa `~/Bilder` auf einer zweiten Platte), verfolgt Rastona und sichert den echten Ordner mit. Verknüpfungen in tieferen Ebenen, zu Netzlaufwerken und zu fremden Ordnern verfolgt es nicht, nennt sie aber unter „Was fehlt im Backup?“.
2. **Probe.** Zufällig gewählte Dateien (Vorgabe: 20) werden aus dem Backup zurückgeholt und mit den Originalen verglichen. Inzwischen geänderte Dateien zählen nicht. Erst danach gilt der Lauf als gelungen.
3. **Prüfung.** Alle 30 Tage prüft Rastona den Aufbau des Backups und liest eine Stichprobe von 2 GB. „Jedes Teil prüfen“ liest das ganze Backup.

Die Arbeit erledigt ein eigener Vorgang; das Fenster darf dabei geschlossen werden. Je Konto läuft höchstens eine Sicherung.

### Schutz vor Datenverlust

- Beim Zurückholen überschreibt Rastona nichts ohne ausdrückliche Wahl. Vorgabe ist ein neuer Ordner „Zurückgeholt …“. Am alten Platz bleiben bei Abweichungen beide Fassungen erhalten; auf Wunsch wird nur Fehlendes ergänzt, oder die jetzige Fassung wandert in den Papierkorb.
- Alte Stände bleiben unbegrenzt erhalten, bis das Entfernen eingeschaltet oder einzeln bestätigt wird. Enthält ein Stand weniger als die Hälfte der Dateien des letzten vollen Stands, entfernt Rastona keine alten Stände mehr, bis der Bestand wieder wächst oder „Das ist Absicht“ gewählt wird.
- „Nicht mehr benutzen“ löscht nur die Einrichtung; das Backup bleibt auf dem Datenträger.
- Nicht lesbare Dateien, fehlende Ordner und eine misslungene Probe erscheinen in der Übersicht, ebenso Schäden, die „Jedes Teil prüfen“ gefunden hat.
- Scheitert eine selbsttätige Sicherung, obwohl der Datenträger angeschlossen ist, meldet Rastona das höchstens einmal täglich. Ist der eigene Rechner so voll, dass sich das Ergebnis nicht speichern lässt, zählt der Rückgabewert des Vorgangs. Hinkt eines von mehreren Backups um das Doppelte der Erinnerungsfrist hinterher, folgt ein eigener Hinweis.
- Wird das Zurückholen gewaltsam beendet, erhält der Zwischenordner beim nächsten Zurückholen den Namen „Zurückgeholt (unvollständig)“.

### Passwort und Rettungszettel

Das Passwort liegt im Schlüsselbund des Kontos. Ein zweiter, unabhängiger Schlüssel steht auf dem Rettungszettel; Rastona speichert ihn nicht. Eine Sicherung ohne Passwort ist möglich, wird aber mit einem Warnhinweis versehen. Sind Passwort und Zettel verloren und der Schlüsselbund nicht mehr vorhanden, ist das Backup **nicht** zu öffnen.

Der Schlüssel des Zettels ist im Backup als solcher gekennzeichnet; jeder Rechner erkennt ihn. Wurde ein Backup mit dem Zettel geöffnet, bleibt dieser beim Ändern des Passworts gültig, und ein neuer Zettel ist erst danach möglich. Ein vergessenes früheres Passwort bleibt in diesem Fall ebenfalls gültig, weil Rastona nicht unterscheiden kann, ob ein anderer Rechner es noch benutzt; Rastona weist darauf hin.

### Ohne Rastona zurückholen

Auf dem Datenträger liegt im Ordner „Rastona-Backup“ die Datei „LIES MICH.txt“ mit einer Anleitung. Jeder Rechner mit restic genügt, auch unter Windows und macOS:

```sh
restic -r "PFAD/Rastona-Backup" snapshots
restic -r "PFAD/Rastona-Backup" restore latest --target "ZIELORDNER"
```

### Für Fortgeschrittene

Der Schalter „Für Experten“ in den Einstellungen blendet ein: eigene Ausschlussmuster, Regeln zum Entfernen alter Stände, Umfang der Probe, Abstand der Prüfungen und Erinnerungen, Verdichtung, Tempogrenzen, Akkubetrieb sowie eigene Befehle vor und nach der Sicherung. Schlägt der vorherige Befehl fehl, unterbleibt die Sicherung.

```sh
rastona backup hilfe                     # alle Befehle
rastona backup liste                     # vorhandene Stände
rastona backup holen latest ~/Bilder --nach ~/Zurück
rastona backup restic -- diff STAND1 STAND2     # beliebiger restic-Befehl, Adresse und Passwort setzt Rastona ein
```

Einstellungen stehen in `~/.config/rastona/backup.json`, Ergebnisse in `~/.config/rastona/backup-stand.json`. Beide enthalten keine Passwörter.

## Rückweg nach Updates

### Bedienung

Unter „Backup“ → „Rückweg nach Updates“ lässt sich einschalten, dass vor jedem Update ein Sicherungspunkt entsteht. „Hierher zurück“ setzt Programme und System auf diesen Punkt und startet den Rechner neu. Dateien in den persönlichen Ordnern unter `/home` bleiben unverändert. Startet der Rechner nicht mehr, gelingt der Rückweg von einem Linux-Mint-Stick aus mit dem dort enthaltenen Timeshift.

### Verfahren

Sicherungspunkte legt [Timeshift](https://github.com/linuxmint/timeshift) an; Rastona richtet es erst nach Zustimmung ein. Der erste Punkt ist eine Kopie des Systems, spätere teilen sich unveränderte Dateien. Das Hilfsprogramm `/usr/share/rastona/rueckweg` meldet sich bei der Paketverwaltung an, sodass der Punkt auch bei Updates außerhalb von Rastona entsteht:

| Paketverwaltung | Eintrag |
|---|---|
| apt | `/etc/apt/apt.conf.d/05rastona-rueckweg` (`DPkg::Pre-Invoke`) |
| pacman | `/etc/pacman.d/hooks/05-rastona-rueckweg.hook` |
| dnf5 | `/etc/dnf/libdnf5-plugins/actions.d/rastona-rueckweg.actions` |
| zypper, xbps, apk | kein Eintrag; Punkte lassen sich von Hand anlegen, sofern Timeshift verfügbar ist |

Mehrere Updates innerhalb von sechs Stunden teilen sich einen Punkt. Die letzten drei Punkte „vor Updates“ bleiben; andere entfernt Rastona nie selbst. Ein misslungener Punkt hält das Update nicht auf, führt aber zu einer Meldung. Vor dem Zurückgehen entsteht ein weiterer Punkt.

Zurückgesetzt wird alles außerhalb der persönlichen Ordner, also auch Konten, Anmeldepasswörter und eigene Daten an anderen Orten. Rastona vergleicht deshalb vorher den Punkt mit dem jetzigen System und hält an, wenn etwas verloren ginge. Genannt werden seitdem angelegte Konten, geänderte Anmeldepasswörter sowie neue oder geänderte Dateien in eigenen Ordnern der obersten Ebene, lose in `/home`, in `/srv`, `/opt`, `/usr/local`, `/var/www`, `/var/mail`, `/var/spool/cron` und in den üblichen Ordnern von virtuellen Maschinen, Containern und Datenbanken. Dateien aus Programmpaketen zählen nicht. Geänderte Systemeinstellungen in `/etc` (etwa neue WLAN-Zugänge) nennt Rastona nicht einzeln; sie gehen immer mit zurück. Der Zustand vor dem Zurückgehen liegt danach im Ordner `timeshift/snapshots/ZEITPUNKT/localhost` der Platte, auf der die Punkte liegen (Vorgabe: Systemplatte).

```sh
sudo /usr/share/rastona/rueckweg aus            # Eintrag entfernen, Punkte bleiben
sudo /usr/share/rastona/rueckweg behalten 5
sudo /usr/share/rastona/rueckweg pause 24
sudo /usr/share/rastona/rueckweg zurueck NAME --trotzdem     # ohne die Nachfrage zu möglichen Verlusten
```

### Grenzen

- Bei verschlüsselter Systemplatte, LVM, RAID, Btrfs oder einer Angabe mit `LABEL=` in `/etc/fstab` startet Rastona das Zurückgehen nicht selbst, sondern öffnet Timeshift.
- Punkte liegen in der Regel auf der Systemplatte und schützen nicht vor deren Ausfall.
- Schreibgeschützte Systeme (Fedora Silverblue und verwandte) bewahren den vorigen Stand selbst auf; Rastona verweist darauf. Auf Systemen mit Snapper gilt dasselbe.

## Prüfstand

| Gegenstand | Stand |
|---|---|
| Sichern, Probe, Zurückholen in allen Varianten, Passwort und Rettungsschlüssel, beschädigtes Backup, geschrumpfter Bestand, Dateinamen ohne UTF-8 | 36 selbsttätige Prüfungen mit restic 0.16.4 und 0.18.1 (`RASTONA_GANZ=1 python3 -m unittest discover -s test -p test_backup.py`) |
| Fenster: Einrichten, Zurückholen, Verbinden mit dem Rettungsschlüssel, fehlendes Passwort, selbsttätiger Lauf | von Hand unter Ubuntu 24.04 auf virtuellem Bildschirm |
| USB-Stick (FAT32): anstecken, sichern, auswerfen, von selbst einhängen, volle Platte, Abziehen während der Sicherung | in einer virtuellen Maschine mit nachgebildetem USB-Stick |
| Rückweg: Punkt vor einem echten `apt install`, beschädigtes System zurückgesetzt, Neustart, persönliche Dateien unverändert | Ubuntu 24.04, Timeshift 24.01.1, ext4, in derselben virtuellen Maschine |
| Hinweis auf Verluste beim Zurückgehen: neues Konto, geändertes Passwort, Dateien an fünf Orten außerhalb der persönlichen Ordner | in derselben virtuellen Maschine; ebenso mit Punkten auf einer zweiten Platte und mit eingehängten Datenplatten; Paketdateien auf Fedora und Arch **nicht geprüft** |
| Einträge für pacman und dnf5, Btrfs, Einrichtung von restic und Timeshift außerhalb der Debian-Familie | **nicht geprüft** |
| Speicher im Netz (sftp, S3 und weitere) | **nicht geprüft** |
| Voller eigener Rechner, nur lesbares oder gelöschtes Backup, voller Zielordner beim Zurückholen, Abschuss beim Sichern und Einsortieren | nachgestellt mit restic 0.16.4 |
| Echte USB-Platten, große Datenmengen, Akkubetrieb | **nicht geprüft** |
