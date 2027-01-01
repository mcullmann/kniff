# Startmedium: Rastona auf Basis von Linux Mint

Aufbau, Bauverfahren, rechtlicher Rahmen und Prüfstand des Images, mit dem sich Linux samt Rastona in einem Schritt installieren lässt.

## 1 Kurzfassung

Das Image entspricht dem unveränderten Linux Mint 22.3 (Cinnamon, 64 Bit), ergänzt um Rastona und zwei kleine Zusatzpakete. Es startet vom USB-Stick, zeigt Rastona zum Ausprobieren und installiert beides auf Wunsch auf den Rechner. Rastona ist dabei die voreingestellte Oberfläche; Cinnamon bleibt im Anmeldebild wählbar.

| Eigenschaft | Festlegung |
|---|---|
| Grundlage | Linux Mint 22.3 „Zena“, Cinnamon, auf Ubuntu 24.04; Unterstützung durch Linux Mint bis April 2029 |
| Rechner | PC mit 64-Bit-Prozessor von Intel oder AMD; Start über UEFI oder BIOS |
| Installationsprogramm | das von Linux Mint 22.3 (Ubiquity), einschließlich „neben Windows installieren“ |
| Funktionsumfang von Rastona | vollständig; Sprachmodelle zum Diktieren lädt Rastona erst auf Wunsch |
| Updates | wie bei Linux Mint; für Rastona siehe [updates.md](updates.md) |

Linux Mint 27 dient bewusst nicht als Grundlage: Dessen Installationsprogramm bietet nur „Festplatte löschen“ oder die Aufteilung von Hand. Für den Umstieg von Windows ist die geführte Installation neben dem vorhandenen System wichtiger als der neuere Unterbau.

## 2 Unterschiede zum Original

- **Startmenü.** Auswahl der Sprache (Deutsch zuerst, dazu Englisch, Spanisch, Französisch, Italienisch, Polnisch, Türkisch); Sprache und Tastatur gelten für das laufende System. Nach 15 Sekunden startet der erste Eintrag. Unter „Startet nicht?“ stehen der Start mit einfacher Grafik, die Vorinstallation für Händler (OEM), die Einstellungen des UEFI und der Speichertest.
- **Laufendes System.** Ein Fenster bietet „Erst ausprobieren“ und „Installieren“ an. Auf dem Schreibtisch liegt „Rastona installieren“.
- **Installation.** Der Ablauf ist unverändert; die sechs Bilder, die währenddessen erscheinen, stellen Rastona statt Linux Mint vor, in denselben sieben Sprachen (`abbild/diaschau`).
- **Korrektur am Installationsprogramm.** Auf der Seite „neben Windows installieren“ schreibt Ubiquity beim Zeichnen des Schiebers jedes Mal dessen Beschriftung neu und löst damit das nächste Zeichnen aus. Auf langsamen Rechnern endet diese Schleife nicht, und das Programm reagiert nicht mehr. `abbild/bauen` ändert dafür eine Stelle in `gtkwidgets.py`: Die Beschriftung wird nur geschrieben, wenn sie sich ändert.
- **Paket `rastona-vorgabe`** (bleibt auf dem Rechner): `/etc/lightdm/lightdm.conf.d/95-rastona.conf` mit `user-session=rastona`, Hintergrund des Anmeldebilds, Startbild. Es hängt von `rastona` ab und verschwindet mit ihm; danach gilt wieder die Vorgabe von Linux Mint.
- **Paket `rastona-live`** (nur auf dem Medium): die Begrüßung. Es steht in `casper/filesystem.manifest-remove` und wird bei der Installation entfernt.

Kern, Startlader und deren Signaturen stammen unverändert von Linux Mint, damit Secure Boot weiter möglich ist. Das eigene Startbild ist dem Startabbild (`initrd.lz`) als weiteres Archiv angehängt. Aktualisierungen von Linux Mint sind nicht eingearbeitet; sie kommen nach der Installation über die Aktualisierungsverwaltung.

## 3 Bauen

Auf einem Rechner mit Ubuntu 24.04 oder Linux Mint 22, als root, mit 25 GB freiem Platz:

```sh
sudo apt install xorriso squashfs-tools librsvg2-bin imagemagick fonts-ubuntu cpio curl
sudo abbild/bauen ~/rastona-image
```

Das Skript lädt das Original, vergleicht dessen SHA-256 mit dem Wert in [`abbild/grundlage`](../abbild/grundlage), richtet Rastona aus dem vorliegenden Stand des Repositorys ein und schreibt `rastona-FASSUNG-mint22.3-amd64.iso` nebst Prüfsumme. Für Versuche packt `SCHNELL=1` schwächer und erheblich schneller. Für eine neue Ausgabe von Linux Mint genügt es nicht, `abbild/grundlage` zu ändern: Installationsprogramm, Startmenü und Anmeldung sind erneut zu prüfen.

## 4 Name und Weitergabe

Keine Rechtsberatung, sondern Stand der Recherche vom 1. Januar 2027.

- **Linux Mint** gestattet abgeleitete Systeme. Nach den [Hinweisen zur Marke](https://blog.linuxmint.com/?p=209) darf ein solches System Linux Mint nennen, den Namen aber nicht im eigenen Namen führen und sich nicht als „Linux Mint Edition“ bezeichnen. Das Logo darf weder im Startbild noch im Startmenü noch im voreingestellten Hintergrund erscheinen. Das Image heißt deshalb „Rastona auf Basis von Linux Mint 22.3“ und zeigt an diesen Stellen eigene Bilder.
- **Ubuntu**, auf dem Linux Mint beruht: Die [Richtlinie von Canonical](https://canonical.com/legal/intellectual-property-policy) verlangt für veränderte Fassungen von Ubuntu eine Genehmigung oder das Entfernen der Marken samt Neuübersetzung der Pakete. Rechte aus den freien Lizenzen der einzelnen Programme bleiben davon ausdrücklich unberührt. Ob und wieweit die Forderung ein Abbild von Linux Mint trifft, ist ungeklärt. Vor einer breiten Veröffentlichung ist eine Anfrage bei Canonical und beim Projekt Linux Mint zu empfehlen.
- **Freie Lizenzen** (GPL): Wer das Image weitergibt, muss den Quelltext zugänglich machen. Die Pakete stammen aus den Quellen von Ubuntu und Linux Mint; die oben genannten Änderungen am Installationsprogramm, der Quelltext von Rastona und dieses Bauverfahren liegen im Repository.

## 5 Prüfstand

Geprüft am 1. Januar 2027 in einer virtuellen Maschine (QEMU ohne Hardwarebeschleunigung) und im Dateisystem des Images.

| Prüfung | Ergebnis |
|---|---|
| Prüfsumme des Originals, zwei Spiegel verglichen | stimmt überein |
| Startmenü mit Sprachwahl über UEFI und über BIOS | erscheint |
| Start mit Secure Boot bis zum Startbild | gelingt |
| laufendes System auf Deutsch mit deutscher Tastatur, Begrüßung, Installationssymbol | wie vorgesehen |
| Sperren vom Startmedium aus | unterbleibt mit Hinweis, da kein Passwort besteht |
| eigene Bilder während der Installation, Deutsch | erscheinen |
| `installieren` und `installieren --zurueck` auf dem unveränderten Linux Mint 22.3 | Paketliste danach wie zuvor |
| vollständige Installation auf eine leere Platte (Versuchs-Image mit 0.83.0) | gelingt, `rastona-live` und das Installationsprogramm sind danach entfernt |
| Anmeldebild des installierten Systems | „Rastona (Vorgabe)“ ausgewählt, Cinnamon wählbar |
| Anmelden, Sperren mit Passwort, `rastona pruefen` im installierten System | gelingt, keine Bausteine fehlen |
| Umstieg dieses Systems auf 0.88.1 über die Pakete | gelingt, die Begrüßung von Linux Mint erscheint in Rastona nicht mehr |
| Prüfsummen aller 1278 Dateien im Image mit 0.88.1 | stimmen überein |
| Startbild des installierten Systems mit dem korrigierten Paket | zeigt Rastona |
| Image mit 0.90.0: Prüfsummen aller 1278 Dateien, Start über UEFI, Begrüßung auf Deutsch | wie vorgesehen |
| vollständige Installation mit diesem Image neben einem nachgestellten Windows (NTFS-Partition und Startpartition, kein lauffähiges Windows) | gelingt, die Aufteilung bleibt mit der Korrektur aus Abschnitt 2 bedienbar |
| Windows-Partition nach dem Verkleinern | lesbar, Prüfsumme einer Testdatei unverändert |
| Startmenü und Startbild danach | Linux Mint und „Windows Boot Manager“ wählbar, Startbild zeigt Rastona |
| Anmeldebild danach | „Rastona (Vorgabe)“ ausgewählt, Cinnamon wählbar |
| Anmelden, Sperren mit falschem und richtigem Passwort, `rastona pruefen` danach | gelingt, keine Bausteine fehlen, keine Begrüßung von Linux Mint |

Ungeprüft sind: echte Rechner, die Installation neben einem echten Windows samt dessen Start danach, das Image mit 0.90.0 über BIOS, die übrigen Sprachen während der Installation, Secure Boot im laufenden Betrieb sowie die digitale Unterschrift der Prüfsummenliste von Linux Mint. Verglichen wurde nur die Prüfsumme selbst.
