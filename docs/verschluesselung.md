# Verschlüsselung

Dieses Dokument beschreibt das Verschlüsselungskonzept von Rastona: Bedienung, Verfahren, Verhalten bei vergessenem Passwort, Bedrohungsmodell, Grenzen und Prüfstand.

![Überblick, Rettungszettel, Geheimfach in „Dateien“](bilder/verschluesselung.png)

## 1 Was sich nachträglich verschlüsseln lässt

| Gegenstand | Nachträglich möglich | Folge für vorhandene Daten |
|---|---|---|
| Dateien und Ordner | ja, als Geheimfach | werden kopiert und Byte für Byte verglichen; das Original bleibt liegen, bis es ausdrücklich in den Papierkorb gelegt wird |
| einzelne Datei zum Verschicken | ja, als 7z oder ZIP | Original unverändert |
| USB-Stick, Speicherkarte, externe Platte | ja | **das Laufwerk wird geleert**; Inhalt vorher sichern |
| Systemplatte, auf der Linux läuft | nein, nur bei der Neuinstallation | die Platte wird dabei geleert; Backup erforderlich |

Technisch existiert für die Systemplatte ein Weg ohne Neuinstallation (`cryptsetup reencrypt --encrypt --reduce-device-size 32M`, auszuführen von einem Livesystem, mit anschließender Anpassung von `/etc/crypttab`, Initramfs und Bootlader). Die Handbuchseite von cryptsetup verlangt dafür ausdrücklich eine verlässliche Sicherung. Rastona bietet diesen Weg nicht an, weil ein Fehler zum Verlust sämtlicher Daten führen kann.

## 2 Bedienung

Startmenü → „Verschlüsseln“, Einstellungen → „Sicherheit und Privates“ oder in „Dateien“ Rechtsklick → „Weitere“ → „Verschlüsseln …“.

| Aufgabe | Weg |
|---|---|
| Geheimfach anlegen | „Neues Fach“, Name und Passwort, Rettungszettel, eine Gruppe des Zettels zur Probe abtippen |
| öffnen und schließen | „Dateien“, Seitenleiste „Geheimfächer“; das Schloss schließt |
| Laufwerk verschlüsseln | „Verschlüsseln …“ neben dem Laufwerk, Inhalt prüfen, Passwort, Rettungszettel, „Leeren und verschlüsseln“ |
| Datei verschicken | Rechtsklick auf die Datei, „Für andere: zum Verschicken“ |

Ein geöffnetes Fach schließt sich nach einer Stunde ohne Zugriff (einstellbar), auf Wunsch beim Sperren des Bildschirms und stets beim Abmelden.

Terminal:

```sh
rastona verschluesseln                      # Fenster
rastona verschluesseln DATEI …              # Dateien verschlüsseln
rastona verschluesseln --oeffne FACH
rastona verschluesseln --schliesse [FACH]   # ohne Namen: alle
rastona verschluesseln --rechner            # Zustand der Systemplatte: ja, teils, nein, unklar
```

## 3 Vergessenes Passwort

Zu jedem Fach und Laufwerk entsteht ein **Rettungsschlüssel** aus acht Gruppen zu vier Zeichen. Er ist ein vollwertiger zweiter Schlüssel: „Passwort vergessen?“ nimmt ihn entgegen und setzt ein neues Passwort. Der Zettel bleibt danach gültig. Ein neu ausgestellter Zettel macht den vorherigen von Rastona ungültig.

Sind Passwort **und** Zettel verloren, sind die Daten unwiederbringlich verloren. Es existiert keine Hintertür.

Der Schlüssel ist zufällig (etwa 118 Bit). Das vierte Zeichen jeder Gruppe ist ein Prüfzeichen; Tippfehler werden der betroffenen Gruppe zugeordnet. Die Zeichen 0, 1, I, O, Y und Z kommen nicht vor. Rastona speichert den Schlüssel nicht. Beim Drucken liegt das Dokument nur im Arbeitsspeicher; das Drucksystem und manche Drucker können jedoch eine Kopie des Auftrags aufbewahren. Abschreiben vermeidet dies.

### 3.1 Öffnen ohne Rastona

```sh
# Geheimfach mit Passwort bzw. mit Rettungsschlüssel (große Buchstaben, ohne Striche)
mkdir -p ~/offen
gocryptfs ~/Geheimfächer/NAME.geheim/daten ~/offen
gocryptfs -config ~/Geheimfächer/NAME.geheim/rettung.conf ~/Geheimfächer/NAME.geheim/daten ~/offen
fusermount3 -u ~/offen

# Laufwerk; auch der Rettungsschlüssel wird angenommen
sudo cryptsetup open /dev/sdX1 offen && sudo mount /dev/mapper/offen /mnt
```

## 4 Verfahren

| | Geheimfach | Laufwerk | Datei zum Verschicken |
|---|---|---|---|
| Format | gocryptfs | GPT mit LUKS2 | 7z oder ZIP |
| Inhalt | AES-256-GCM | AES-XTS, 512-Bit-Schlüssel | AES-256 |
| Namen | verschlüsselt | verschlüsselt | 7z: verschlüsselt, ZIP: lesbar |
| Passwortableitung | scrypt, N = 2¹⁶ | Argon2id, 512 MB | durch das Format vorgegeben, schwächer |
| Zweiter Schlüssel | `rettung.conf` | zweiter Schlüsselplatz | keiner |
| Verwaltungsrechte | nein | ja, über polkit | nein |

Passwörter und Schlüssel werden den Werkzeugen über die Standardeingabe oder anonyme Dateideskriptoren übergeben und erscheinen nicht in der Prozessliste.

Schreibende Zugriffe auf Laufwerke führt allein der Helfer `laufwerk-schloss` aus. Er vergleicht unmittelbar vor dem Löschen Größe, Seriennummer, die vom Kern vergebene laufende Nummer des Mediums (`diskseq`, ab Linux 5.15) sowie Kennungen von Partitionen und Dateisystemen mit dem Stand der Auswahl. Ein zwischenzeitlich gewechselter Datenträger wird dadurch auch ohne eigene Seriennummer erkannt, etwa im Kartenleser. Der Helfer verweigert Laufwerke, die eingehängte Systemteile, Auslagerungsspeicher oder Teile eines Verbunds (LVM, RAID, ZFS) enthalten.

### 4.1 Optionen für Experten

Mit dem Schalter „Für Experten“ in den Einstellungen erscheinen:

- **Geheimfach:** Speicherort (auch in einem Cloud-Ordner), XChaCha20-Poly1305 oder AES-SIV-512, scrypt-Aufwand bis 2²⁰, lesbare Dateinamen, nur lesend öffnen, Passwort im Schlüsselbund, Verzicht auf den Rettungszettel
- **Laufwerk:** ext4, Btrfs, XFS, exFAT; AES-128, Adiantum, Serpent, Twofish; LUKS1; Argon2id mit 128 MB bis 2 GB; Sektorgröße; vorheriges Überschreiben; interne Laufwerke
- **Schlüssel eines Laufwerks:** Schlüsselplätze ansehen, hinzufügen, entfernen; Kopf (Header) sichern
- **Verschicken:** 7z oder ZIP

LUKS1 speichert nicht, welcher Schlüsselplatz zu welchem Zweck gehört. Für dieses Format bietet Rastona deshalb keinen Rettungszettel an; als Ersatz dient ein weiterer Schlüssel. Fassungen vor 0.35.2 stellten auch für LUKS1 Zettel aus: Ein dort ersetzter Zettel kann weiterhin gültig sein. Überzählige Schlüsselplätze lassen sich unter „Schlüssel ansehen“ entfernen.

Nicht über die Oberfläche, aber mit den erzeugten Laufwerken vereinbar:

```sh
sudo systemd-cryptenroll --fido2-device=auto /dev/sdX1       # Sicherheitsschlüssel
sudo systemd-cryptenroll --tpm2-device=auto /dev/nvme0n1p3   # Sicherheitschip, nur Systemplatte
sudo cryptsetup luksHeaderRestore /dev/sdX1 --header-backup-file luks-kopf.img   # ersetzt alle Schlüsselplätze
```

Eine Kopfsicherung behält die Passwörter, die zum Zeitpunkt der Sicherung galten. Wer sie besitzt und ein altes Passwort kennt, öffnet das Laufwerk auch nach einer Änderung.

## 5 Bedrohungsmodell

**Geschützt** ist der ruhende Datenbestand: gestohlener oder verlorener Datenträger, ausgebaute Festplatte, Zugriff eines Cloud-Anbieters auf ein geschlossenes Fach.

**Nicht geschützt** sind:

- geöffnete Fächer und Laufwerke gegenüber Programmen desselben Benutzerkontos, Schadsoftware eingeschlossen;
- Größe, Anzahl und Änderungszeit der Dateien eines Geheimfachs;
- der Name eines Fachs oder Laufwerks;
- Inhalte gegenüber einem Angreifer, der den verschlüsselten Ordner gezielt verändert **und** das geöffnete Fach lesen kann. Die unabhängige Untersuchung von gocryptfs 1.2 (Taylor Hornby, 2017, <https://defuse.ca/audits/gocryptfs.htm>) bewertet die Vertraulichkeit gegenüber lesenden Angreifern positiv, den Schutz gegenüber aktiv verändernden nicht. Neuere Fassungen wurden nach hiesigem Kenntnisstand nicht erneut unabhängig untersucht.

### 5.1 Spuren außerhalb des Fachs

- Vorschaubilder aus offenen Fächern legt „Dateien“ nur im Arbeitsspeicher ab und entfernt sie beim Schließen. Andere Programme verfahren nicht zwingend so.
- Gelöschtes verbleibt im Papierkorb innerhalb des Fachs.
- Die Textsuche in Bildern lässt offene Fächer aus.
- Listen wie „Zuletzt benutzt“ sowie temporäre Dateien von Programmen können Namen oder Inhalte preisgeben.
- Unverschlüsselter Auslagerungsspeicher kann Teile des Arbeitsspeichers enthalten. „Dieser Rechner“ weist darauf hin.
- Nach dem Verschieben ins Fach können Reste des Originals auf dem Datenträger verbleiben, bei SSD und Flash-Speicher auch nach dem Überschreiben.

Vollständig vermeidet diese Spuren nur die Verschlüsselung der gesamten Systemplatte.

## 6 Systemplatte bei der Neuinstallation

1. Sicherung auf ein anderes Laufwerk anlegen und durch Zurücklesen prüfen.
2. Linux Mint oder Ubuntu vom USB-Stick starten. Unter „Installationsart“ → „Erweiterte Funktionen“ LVM mit Verschlüsselung wählen. Der Wortlaut variiert zwischen den Fassungen und wurde hier nicht nachgeprüft. Der Vorgang löscht die gesamte Platte einschließlich eines vorhandenen Windows.
3. Nach der Einrichtung von Rastona unter „Dieser Rechner“ einen Rettungszettel anlegen. Er belegt einen weiteren Schlüsselplatz; die Daten bleiben unverändert.

## 7 Verhältnis zum Backup

Verschlüsselung schützt vor Einsicht, nicht vor Verlust. Ein Geheimfach wird gesichert, indem der Ordner `NAME.geheim` vollständig kopiert wird, vorzugsweise bei geschlossenem Fach. Die Sicherung bleibt verschlüsselt und benötigt dasselbe Passwort. Fehlt `daten/gocryptfs.conf`, genügt der Rettungsschlüssel mit `rettung.conf`; fehlen beide Dateien, ist der Inhalt verloren. Das Programm „Backup“ verfährt so von selbst: Es sichert den verschlüsselten Ordner und lässt geöffnete Fächer aus ([Backup und Rückweg](backup.md)).

## 8 Prüfstand

| Geprüft | Umgebung |
|---|---|
| Geheimfach: anlegen, öffnen, falsches Passwort, Rettungsschlüssel, neues Passwort, neuer Zettel, hineinlegen mit Vergleich, Schließen beim Sperren und Abmelden | Ubuntu 24.04, gocryptfs 2.4, virtueller Bildschirm |
| Laufwerk: verschlüsseln, öffnen, Schlüssel verwalten, Abbruch beim Überschreiben, Abmelden vor dem Abziehen, Verweigerung der Systemplatte | virtuelle Maschine mit nachgebildeten USB-Sticks (`test/laufwerke_in_maschine`) |
| Verschicken: 7z und ZIP hin und zurück, falsches Passwort | automatischer Test |

Ungeprüft sind echte USB-Sticks und Festplatten, BitLocker-Laufwerke, Systeme mit verschlüsselter Systemplatte, Ablage im Schlüsselbund, Ausdruck auf einem realen Drucker, das Öffnen der 7z- und ZIP-Dateien unter Windows und macOS sowie andere Distributionen als Ubuntu 24.04. Die Befehle für FIDO2, TPM und das Zurückspielen des Kopfes wurden nicht ausgeführt.
