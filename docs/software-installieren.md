# Software installieren unter Rastona

Verfahren der Softwareinstallation in Abhängigkeit von der zugrunde liegenden Linux-Distribution. Stand: 26. Dezember 2026.

## Kurzfassung

Rastona ist eine Arbeitsumgebung, keine Distribution. Welche Programme verfügbar sind und wie sie eingerichtet werden, bestimmt das darunterliegende System. Für den Alltag genügt eine feste Reihenfolge:

1. **Programmladen** des Systems öffnen, Namen suchen, installieren.
2. Fehlt das Programm dort oder ist es zu alt: **[Flathub](https://flathub.org/de)**, möglichst mit Prüfzeichen am Herstellernamen.
3. Erst danach: **Paketdatei** (`.deb`, `.rpm`) oder **AppImage** von der Seite des Herstellers.

In Rastona steht derselbe Einstieg unter Einstellungen (Win + I) → „Updates und Programme“ → „So kommst du an neue Programme“. Dort erscheinen nur die Wege, die zum erkannten System passen. Welches System das ist, zeigt `rastona pruefen` in der ersten Zeile.

## 1 Begriffe und Bewertungsmaßstab

*Paket* bezeichnet ein Archiv aus Programmdateien und Metadaten. *Paketverwaltung* bezeichnet das Programm, das Pakete samt Abhängigkeiten einrichtet, aktualisiert und entfernt. *Paketquelle* bezeichnet einen Server, dessen Pakete anhand kryptografischer Signaturen geprüft werden.

Die Verfahren werden nach vier Kriterien verglichen: Prüfung der Herkunft, Umfang der gewährten Rechte, Versorgung mit Aktualisierungen und rückstandsfreie Entfernbarkeit.

| Verfahren | Herkunft geprüft durch | Rechte bei der Installation | Aktualisierung | Entfernen |
|---|---|---|---|---|
| Paketquelle der Distribution | Distribution | Verwaltungsrechte | mit dem System | vollständig |
| Flatpak von Flathub | Flathub; Prüfzeichen bestätigt den Hersteller | Verwaltungsrechte oder nur das eigene Konto | `flatpak update` oder Programmladen | vollständig, Programmdaten auf Wunsch |
| Snap | Snap Store | Verwaltungsrechte | selbsttätig | vollständig |
| Fremde Paketquelle (PPA, COPR, OBS, Hersteller) | Betreiber der Quelle | Verwaltungsrechte | mit dem System | vollständig, Quelle gesondert austragen |
| AUR (nur Arch) | niemand; Bauplan selbst lesen | Verwaltungsrechte beim Einrichten | von Hand oder mit Hilfsprogramm | vollständig |
| Einzelne Paketdatei | niemand; Vertrauen in die Internetseite | Verwaltungsrechte | nur, wenn das Paket eine Quelle einträgt | vollständig |
| AppImage | niemand; Vertrauen in die Internetseite | keine | meist von Hand | Datei löschen |
| Sprachwerkzeuge (`pipx`, `npm`, `cargo`) | jeweiliges Verzeichnis, geringe Prüfung | keine | von Hand | vollständig über das Werkzeug |

Pakete dürfen bei der Einrichtung Skripte mit Verwaltungsrechten ausführen. Wer eine fremde Quelle einträgt, vertraut ihrem Betreiber daher den gesamten Rechner an, nicht nur ein einzelnes Programm.

## 2 Bestimmung des Systems

Im Terminal des Rechners:

```sh
rastona pruefen
```

Ohne Rastona liefert `cat /etc/os-release` dieselbe Angabe; maßgeblich sind `ID` und `ID_LIKE`.

| Familie | Beispiele | Paketverwaltung | Paketformat |
|---|---|---|---|
| Debian | Linux Mint, Ubuntu, Debian, Zorin OS, Pop!_OS | `apt` | `.deb` |
| Fedora | Fedora, Nobara | `dnf` | `.rpm` |
| Arch | Arch Linux, Manjaro, EndeavourOS, CachyOS | `pacman` | `.pkg.tar.zst` |
| openSUSE | Tumbleweed, Leap | `zypper` | `.rpm` |
| Void | Void Linux | `xbps` | `.xbps` |
| Alpine | Alpine Linux, postmarketOS | `apk` | `.apk` |
| schreibgeschützte Systeme | Fedora Silverblue, Kinoite, Bazzite, SteamOS | vorrangig Flatpak | |

Paketformate sind nicht zwischen Familien austauschbar. Auch `.rpm`-Dateien für Fedora und openSUSE unterscheiden sich in den Namen der Abhängigkeiten.

## 3 Paketverwaltung der Distribution

Alle Befehle laufen im Terminal des Rechners (Strg + Alt + T). `NAME` steht für den Paketnamen.

| Vorgang | Debian-Familie | Fedora | Arch | openSUSE | Void | Alpine |
|---|---|---|---|---|---|---|
| Suchen | `apt search NAME` | `dnf search NAME` | `pacman -Ss NAME` | `zypper search NAME` | `xbps-query -Rs NAME` | `apk search NAME` |
| Einrichten | `sudo apt install NAME` | `sudo dnf install NAME` | `sudo pacman -S NAME` | `sudo zypper install NAME` | `sudo xbps-install -S NAME` | `doas apk add NAME` |
| Entfernen | `sudo apt remove NAME` | `sudo dnf remove NAME` | `sudo pacman -Rs NAME` | `sudo zypper remove NAME` | `sudo xbps-remove -R NAME` | `doas apk del NAME` |
| Alles aktualisieren | `sudo apt update && sudo apt full-upgrade` | `sudo dnf upgrade` | `sudo pacman -Syu` | Leap: `sudo zypper update`; Tumbleweed: `sudo zypper dup` | `sudo xbps-install -Su` | `doas apk upgrade --update-cache` |

Hinweise zu einzelnen Systemen:

- **Arch.** Teilaktualisierungen werden nicht unterstützt. `pacman -Sy NAME` ohne gleichzeitige Gesamtaktualisierung kann Programme unbrauchbar machen; stattdessen `sudo pacman -Syu NAME`.
- **Tumbleweed.** Die fortlaufende Ausgabe wird mit `zypper dup` aktualisiert, nicht mit `zypper update`.
- **Debian.** Die stabile Ausgabe enthält absichtlich ältere Programmfassungen mit Sicherheitskorrekturen. Für neuere Fassungen eignet sich Flatpak besser als das Mischen von Debian-Ausgaben.

## 4 Flatpak

Flatpak-Programme bringen ihre Laufzeitumgebung mit und laufen in einer Sandbox mit einzeln vergebenen Rechten. Das Verfahren ist auf allen genannten Distributionen gleich.

Einmalig einrichten (auf Linux Mint bereits vorhanden):

| System | Befehl im Terminal |
|---|---|
| Debian, Ubuntu | `sudo apt install flatpak` |
| Fedora | meist vorhanden, sonst `sudo dnf install flatpak` |
| Arch | `sudo pacman -S flatpak` |
| openSUSE | `sudo zypper install flatpak` |
| Void | `sudo xbps-install -S flatpak` |
| Alpine | `doas apk add flatpak` |

Danach überall derselbe Befehl, anschließend einmal ab- und wieder anmelden:

```sh
sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
```

Verwendung am Beispiel des Mediaspielers VLC:

```sh
flatpak install flathub org.videolan.VLC
flatpak update
flatpak uninstall org.videolan.VLC
```

Die Programmverwaltung von Linux Mint blendet seit Fassung 22 Flatpaks ohne bestätigten Hersteller standardmäßig aus [1]. Fehlt dort ein Programm, das auf Flathub sichtbar ist, liegt meist diese Voreinstellung vor.

Grenzen: höherer Speicherbedarf durch mitgelieferte Laufzeitumgebungen; Programme sehen unter Umständen nicht alle Ordner. Freigaben lassen sich mit dem Programm „Flatseal“ einsehen und ändern.

## 5 Snap

Snap ist auf Ubuntu vorinstalliert. Linux Mint sperrt die Einrichtung durch die Datei `/etc/apt/preferences.d/nosnap.pref`; das Aufheben der Sperre ist im Handbuch von Snap beschrieben [2]. Auf anderen Systemen ist Snap nachrüstbar, wegen der Abhängigkeit von `systemd` jedoch nicht auf Void und Alpine. Wo ein Programm auch auf Flathub vorliegt, besteht unter Rastona kein Grund für einen zweiten Weg dieser Art.

## 6 Fremde Paketquellen

| System | Quelle | Zweck | Beispiel |
|---|---|---|---|
| Ubuntu, Mint | PPA | neuere Fassungen einzelner Programme | `sudo add-apt-repository ppa:NAME/PPA` |
| Fedora | RPM Fusion | Medienformate, Grafiktreiber | siehe [Anleitung](https://rpmfusion.org/Configuration) |
| Fedora | COPR | Pakete einzelner Personen | `sudo dnf copr enable NAME/PROJEKT` |
| Arch | AUR | Baupläne einzelner Personen | siehe unten |
| openSUSE | Packman, Open Build Service | Medienformate, Pakete einzelner Personen | siehe [software.opensuse.org](https://software.opensuse.org) |

PPAs sind für bestimmte Ubuntu-Ausgaben gebaut und gehören nicht auf Debian; das Debian-Projekt rät von fremden Quellen allgemein ab [3].

Das AUR enthält keine fertigen Pakete, sondern von Nutzerinnen und Nutzern eingestellte Baupläne [4]. Vor dem Bauen ist die Datei `PKGBUILD` zu lesen, da sie beliebige Befehle ausführen kann:

```sh
sudo pacman -S --needed base-devel git
git clone https://aur.archlinux.org/NAME.git
less NAME/PKGBUILD
cd NAME && makepkg -si
```

## 7 Einzelne Paketdateien

Paketdateien werden nur von der Internetseite des Herstellers bezogen und über die Paketverwaltung eingerichtet, damit Abhängigkeiten aufgelöst werden. Das `./` ist nötig, sonst sucht die Paketverwaltung in ihren Quellen.

| System | Befehl im Terminal, im Ordner der Datei |
|---|---|
| Debian-Familie | `sudo apt install ./datei.deb` |
| Fedora | `sudo dnf install ./datei.rpm` |
| openSUSE | `sudo zypper install ./datei.rpm` |
| Arch | `sudo pacman -U ./datei.pkg.tar.zst` |

## 8 AppImage

Ein AppImage ist eine einzelne ausführbare Datei:

```sh
chmod +x Programm.AppImage
./Programm.AppImage
```

Ältere AppImages benötigen die Bibliothek FUSE 2 [5]. Erscheint die Meldung „AppImages require FUSE to run“, hilft auf Ubuntu 24.04 und Linux Mint 22 das Paket `libfuse2t64`, auf Arch `fuse2`, auf Fedora `fuse-libs`; ersatzweise lässt sich das Programm mit `./Programm.AppImage --appimage-extract-and-run` starten.

## 9 Werkzeuge für Entwicklung und Bastelei

- **Python.** `pip install` ohne virtuelle Umgebung wird von aktuellen Distributionen abgelehnt, weil es Dateien der Paketverwaltung überschreiben kann (PEP 668 [6]). Für Programme eignet sich `pipx install NAME`, für Bibliotheken `python3 -m venv`. Die Option `--break-system-packages` ist zu vermeiden: Rastona selbst verwendet das Python des Systems.
- **Node, Rust, Go.** Einrichtung in das eigene Benutzerverzeichnis, ohne `sudo`.
- **Distrobox, Toolbx.** Stellen eine andere Distribution als Container im eigenen Konto bereit. Damit lassen sich etwa AUR-Pakete auf Linux Mint verwenden, ohne das Grundsystem zu verändern.
- **Homebrew, Nix.** Eigenständige Paketverwaltungen neben der des Systems; geeignet für Kommandozeilenprogramme in aktueller Fassung.
- **Aus dem Quelltext.** `sudo make install` umgeht die Paketverwaltung und hinterlässt Dateien, die niemand mehr aktualisiert. Vorzuziehen ist ein Zielordner im eigenen Konto (`--prefix="$HOME/.local"`).

## 10 Schreibgeschützte Systeme

Bei Fedora Silverblue, Kinoite, Bazzite und SteamOS wird das Grundsystem als Ganzes ersetzt. Vorgesehen sind Flatpak für Programme mit Oberfläche und Toolbx oder Distrobox für die Kommandozeile [7]. Auf Fedora-Systemen ergänzt `rpm-ostree install NAME` das Grundsystem; die Änderung gilt nach einem Neustart. Auf SteamOS überstehen Änderungen am Grundsystem eine Systemaktualisierung nicht.

## 11 Windows-Programme

### 11.1 Grundlage und Reihenfolge

Dateien mit der Endung `.exe` oder `.msi` sind für Windows übersetzt und unter Linux nicht unmittelbar ausführbar. Die Kompatibilitätsschicht *Wine* bildet die Schnittstellen von Windows nach und führt solche Programme ohne virtuelle Maschine aus. Auch Distributionen mit „eingebauter“ Unterstützung wie Zorin OS beruhen darauf [8]. Die Verträglichkeit ist je Programm verschieden und vorab nicht zugesichert; Erfahrungsberichte sammelt die [Datenbank von Wine](https://appdb.winehq.org).

Zuerst ist daher zu prüfen, ob eine Linux-Fassung oder ein gleichwertiges Programm vorliegt. Für Spiele eignet sich vorrangig Steam mit Proton.

### 11.2 Der Assistent in Rastona

1. Datei von der Seite des Herstellers herunterladen. Liegt sie im Ordner „Downloads“, bietet eine Meldung die Schaltfläche „Öffnen“ an; ein Doppelklick auf die Datei bewirkt dasselbe.
2. Der Assistent zeigt Name und Hersteller laut Datei. Für rund 200 verbreitete Programme nennt er eine Linux-Fassung, ein gleichwertiges Programm, den Weg über den Browser oder den Grund, weshalb die Windows-Fassung hier nicht arbeitet (etwa Treiber).
3. Beim ersten Mal richtet er Wine aus den Quellen der Distribution ein. Dies erfordert das Passwort des Rechners und eine Übertragung von etwa 0,7 bis 1 GB.
4. Das Programm startet. Bei einer Installation begleitet eine Anleitung die Schritte; danach steht das Programm im Startmenü.

Programme ohne Installation starten beim nächsten Doppelklick sofort, sofern der Schalter „Beim nächsten Doppelklick sofort starten“ eingeschaltet war. Rastona erkennt sie an der SHA-256-Prüfsumme; eine veränderte Datei fragt erneut.

| Vorgang | Weg |
|---|---|
| Anleitung und Dateiauswahl | Startmenü → „Windows-Programme“ |
| Programm entfernen | dort „Programme entfernen“ |
| Einstellungen von Wine | dort „Wine einstellen“ (mit „Für Experten“) |
| Meldung nach dem Herunterladen abschalten | Einstellungen → „Updates und Programme“ → „Hilfe nach dem Herunterladen“ |
| Protokoll | `~/.cache/rastona/windows.log` |

### 11.3 Technische Angaben

- **Ablage.** Alle Programme liegen in `~/.local/share/rastona/windows`. Ein vorhandenes `~/.wine` bleibt unberührt. Dateizuordnungen von Wine sind abgeschaltet, damit Textdateien nicht im Notepad von Wine aufgehen.
- **Einrichtung von Hand.** Im Terminal des Rechners: `sudo /usr/share/rastona/windows-holen` (Alpine: `doas`).
- **32 Bit.** Viele Installationsprogramme sind für 32 Bit gebaut. Unter Debian, Ubuntu und Mint aktiviert das Skript deshalb die Architektur `i386` und richtet `wine64` und `wine32` gemeinsam ein. Neuere Fassungen von Wine (Fedora, Arch, Alpine, Void) führen 32-Bit-Programme ohne diesen Zusatz aus.
- **Liste der Programme.** Die Zuordnung steht in `rastona/daten/windows.json` und ist für dieses Projekt zusammengestellt. Die Kennungen auf Flathub wurden am 26. Dezember 2026 mit den Quellablagen unter github.com/flathub abgeglichen; für Firefox und Thunderbird, die dort keine Ablage haben, über eine Websuche.
- **.NET.** Programme für .NET benötigen „Mono“. Fehlt es in der Distribution, lädt Rastona die zu Wine passende Fassung von dl.winehq.org, ersatzweise von GitHub; Wine prüft deren Prüfsumme vor der Einrichtung.
- **Schreibgeschützte Systeme.** Der Assistent verweist auf [Bottles](https://flathub.org/de/apps/com.usebottles.bottles) (Flatpak).

### 11.4 Grenzen und Sicherheit

Nicht ausführbar sind Treiber, Programme für ARM-Prozessoren, Programme für DOS und Windows 3.x sowie Spiele, deren Schutzprogramm Linux ausschließt. Rechner ohne Intel- oder AMD-Prozessor werden nicht unterstützt.

Wine ist keine Schutzhülle: Ein Windows-Programm hat Zugriff auf alle Dateien des angemeldeten Kontos, Schadprogramme eingeschlossen. Name und Hersteller, die der Assistent anzeigt, stammen aus der Datei selbst und sind nicht beglaubigt.

### 11.5 Schriften für Dokumente aus Word

Fehlt eine Schrift, die ein Dokument verlangt, setzt das Programm eine andere mit abweichenden Breiten ein; Zeilen- und Seitenumbrüche verschieben sich. Die Schriften von Microsoft dürfen nicht mitgeliefert werden. Rastona verwendet deshalb *maßgleiche* freie Schriften: Ihre Buchstaben sind anders gezeichnet, aber gleich breit.

| Umfang | Schriften | Herkunft |
|---|---|---|
| Aus der Distribution | Calibri, Cambria, Arial, Times New Roman, Courier New | Carlito, Caladea, Liberation; mit Rastona eingerichtet (Alpine: ohne Caladea) |
| Im Paket enthalten | Aptos, Aptos Display (Standard in Word seit 2023) | Morrow Sans aus [Open Metric Fonts](https://github.com/open-metric-fonts/open-metric-fonts), SIL Open Font License 1.1 |
| Auf Wunsch, 40 MB | rund 40 weitere, etwa Verdana, Tahoma, Garamond, Century Gothic, Consolas | dieselbe Sammlung und Lizenz |

![Schriften für Word-Dokumente in den Einstellungen](bilder/schriften.png)

Die weiteren Schriften holt und entfernt „Einstellungen → Schrift und Programme → Schriften für Word-Dokumente“ oder im Terminal des Rechners `rastona schriften holen` und `rastona schriften entfernen`. Sie liegen in `~/.local/share/fonts/rastona-office`; Fassung und SHA-256-Prüfsummen sind in `rastona/daten/schriften.json` festgelegt. Unter „Erweitert“ steht, welche Schrift welche vertritt.

Die Zuordnung in `/etc/fonts/conf.d/30-rastona-schriften.conf` gilt wie bei Schriftpaketen der Distribution für das ganze System, wirkt aber nur, wenn die verlangte Schrift fehlt. Sind weitere Schriften geholt, verwenden auch Webseiten sie, die etwa Verdana verlangen. In Windows-Programmen unter Wine gilt dieselbe Zuordnung. Nicht abgedeckt sind unter anderem Georgia, Segoe UI und Comic Sans MS. Programme aus Flatpak lesen die Zuordnung möglicherweise nicht.

### 11.6 Prüfstand

Geprüft am 26. Dezember 2026 auf virtuellem Bildschirm: vollständiger Ablauf vom Öffnen der Datei über die Einrichtung von Wine 9.0 bis zum laufenden Programm im Abbild `linuxmintd/mint22.3-amd64` (7-Zip 24.09), wobei die Passwortabfrage durch einen Ersatz überbrückt war; unter Ubuntu 24.04 zusätzlich Notepad++ 8.6.9, das `.msi` von 7-Zip und ein .NET-Programm. Das Einrichtungsskript wurde ferner in Debian 13 (Wine 10.0), Fedora 43 (Wine 11.0), Arch Linux (Wine 11.23) und Alpine Linux 3.23 (Wine 10.19) ausgeführt. In Debian schloss es mit einem Fehlercode, weil sich dort das Paket `ca-certificates` in der Testumgebung nicht einrichten ließ; Wine selbst war eingerichtet. Schriften: In LibreOffice 24.2 übernahmen Morrow Sans, Carlito, Caladea, Liberation und fünf der weiteren Schriften in zwölf Probedokumenten die verlangten Schriften; Einrichtung und Entfernung liefen in Debian 13, Fedora 43, Arch Linux und Alpine Linux 3.23. Die Ziffernbreiten von vier Ersatzschriften (Verdana, Tahoma, Consolas, Century Gothic) wurden mit bekannten Werten verglichen; die Abweichung betrug höchstens 0,1 %. Ein Vergleich mit Dokumenten aus Word selbst steht aus, ebenso für Aptos; dort gilt die Angabe des Schriftprojekts. Nicht geprüft sind Void Linux, openSUSE, die echte Passwortabfrage, Spiele und Grafikbeschleunigung.

## 12 Sicherheitsregeln

1. Reihenfolge der Kurzfassung einhalten; der Programmladen ist auch der sicherste Weg.
2. Befehle aus dem Internet erst lesen, dann ausführen. Dies gilt auch für `curl … | sh`.
3. Dasselbe Programm nicht auf zwei Wegen einrichten; sonst laufen zwei Fassungen mit getrennten Einstellungen.
4. Vor größeren Eingriffen einen Sicherungspunkt anlegen, etwa mit Timeshift.

## Quellen und Prüfstand

1. OMG! Ubuntu: [Linux Mint will hide unverified Flatpaks](https://www.omgubuntu.co.uk/2024/06/linux-mint-will-hide-unverified-flatpaks), 2024.
2. Snap-Dokumentation: [Install snap on Linux Mint](https://snapcraft.io/docs/tutorials/install-the-daemon/linux-mint/index.html).
3. Debian Wiki: [DontBreakDebian](https://wiki.debian.org/DontBreakDebian/).
4. ArchWiki: [Arch User Repository](https://wiki.archlinux.org/title/Arch_User_Repository).
5. AppImage-Dokumentation: [FUSE](https://docs.appimage.org/user-guide/troubleshooting/fuse.html).
6. Python: [PEP 668](https://peps.python.org/pep-0668/).
7. Fedora-Dokumentation: [Silverblue, Getting Started](https://docs.fedoraproject.org/en-US/fedora-silverblue/getting-started/).
8. Zorin OS: [Windows App Support](https://help.zorin.com/docs/apps-games/windows-app-support).

Die Quellen 1, 2, 5 und 8 wurden für diese Fassung gelesen; die übrigen sind als weiterführende Belege angegeben. Die Befehle entsprechen der üblichen Verwendung der Werkzeuge und wurden nicht einzeln auf jeder Distribution ausgeführt.
