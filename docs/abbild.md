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
- **Installation.** Ablauf und Programm sind unverändert; die sechs Bilder, die währenddessen erscheinen, stellen Rastona statt Linux Mint vor, in denselben sieben Sprachen (`abbild/diaschau`).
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
- **Freie Lizenzen** (GPL): Wer das Image weitergibt, muss den Quelltext zugänglich machen. Die Pakete stammen unverändert aus den Quellen von Ubuntu und Linux Mint; der Quelltext von Rastona und dieses Bauverfahren liegen im Repository.
