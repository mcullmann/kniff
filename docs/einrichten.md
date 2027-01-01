# Rastona einrichten

Einrichtung von Rastona nach Distribution, Prüfstand und Fehlersuche.

## 1 Einheitlicher Weg

Im Terminal des Rechners, je nachdem, ob `wget` oder `curl` vorhanden ist:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh
```

```sh
curl -fsSL https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh
```

Ein Assistent bietet zuerst „Express“ mit der empfohlenen Auswahl oder das Abwählen einzelner Funktionen an; deren Pakete kommen dann nicht mit. Was jedes Paket leistet und was ohne es fehlt, beschreibt das [Handbuch zur Installation](installation.md).

Das Skript erkennt die Distribution, baut ein passendes Paket und übergibt es der Paketverwaltung. Diese zeigt die Bausteine an und fragt vor der Einrichtung nach. Danach abmelden und im Anmeldebild die Sitzung „Rastona“ wählen. Die bisherige Oberfläche bleibt unverändert.

Wer das Skript vorher lesen möchte, was grundsätzlich zu empfehlen ist:

```sh
wget -qO- https://github.com/mcullmann/rastona/archive/refs/heads/main.tar.gz | tar xz
less *-main/installieren
*-main/installieren
```

Auf Linux Mint, Ubuntu, Debian, Fedora und Arch sollen spätere Fassungen von Rastona mit den Updates des Systems eintreffen; Stand: [Aktualisierung mit dem System](updates.md).

Ohne Rückfragen: `--ja`. Ohne einzelne Funktionen: `--ohne ki,backup`. Auswahl später ändern: `--auswahl`. Weitere Schalter nennt das [Handbuch](installation.md#1-assistent).

Entfernen: `*-main/installieren --zurueck`. Das stellt auch den Paketbestand von vorher wieder her; Einzelheiten und Grenzen nennt das [Handbuch](installation.md#5-weitere-änderungen-am-system). Über die Paketverwaltung, etwa `sudo apt remove rastona`, geht nur Rastona selbst.

| System | Verfahren des Skripts |
|---|---|
| Linux Mint, Ubuntu, Debian ab 13 und Abkömmlinge | baut ein `.deb`, Einrichtung mit `apt` |
| Fedora und Abkömmlinge | richtet bei Bedarf `rpm-build` ein, baut ein `.rpm`, Einrichtung mit `dnf` |
| openSUSE | wie Fedora, Einrichtung mit `zypper` |
| Arch Linux und Abkömmlinge | baut ein Paket für `pacman` |
| Void Linux, Alpine Linux | richtet die Bausteine ein und legt die Dateien nach einer Liste ab, über die sie sich wieder entfernen lassen |

Die Paketnamen je System stehen an einer Stelle: [`rastona/daten/bausteine.txt`](../rastona/daten/bausteine.txt).

## 2 Übernahme aus der bisherigen Oberfläche

Bei der ersten Anmeldung nach der Einrichtung ergänzt Rastona seine Leiste einmal je Konto um die Programme, die in der bisherigen Oberfläche angeheftet sind (`rastona/mitnehmen.py`). Gelesen werden Cinnamon (Fensterliste und Programmstarter), KDE Plasma und GNOME; deren Einstellungen bleiben unverändert. Bei bestehenden Konten nennt eine Meldung die ergänzten Programme und bietet „Rückgängig“ an.

Ein Programm kann doppelt vorhanden sein, etwa Thunderbird als Paket der Distribution und als Flatpak. Beide führen getrennte Profile (`~/.thunderbird` und `~/.var/app/org.mozilla.thunderbird`). Maßgeblich ist, welches davon bisher angeheftet war: Es ersetzt den Vorschlag von Rastona in Leiste und Startmenü und öffnet, sofern es ein Mailprogramm ist, auch Mailadressen. Die Zuordnung der Mailadressen steht in `~/.config/rastona-mimeapps.list` und gilt nur in Rastona. Profile werden weder kopiert noch verändert. Im Startmenü trägt die Flatpak-Fassung eines doppelt vorhandenen Programms den Zusatz „(Flatpak)“. Welcher Fassung ein offenes Fenster gehört, bestimmt Rastona anhand des Vorgangs, da beide dieselbe Fensterklasse tragen können (`rastona/flatpak.py`).

Geprüft unter Ubuntu 24.04 auf virtuellem Bildschirm mit Thunderbird 153 aus der Paketquelle von Linux Mint und einer nachgestellten zweiten Fassung in eigener Umgebung (bubblewrap mit `.flatpak-info`). Nicht geprüft: echtes Flatpak, Linux Mint mit Cinnamon, KDE Plasma und GNOME auf echter Hardware.

## 3 Prüfstand

Die Prüfung erfolgte am 26. Dezember 2026 in Containern mit virtuellem Bildschirm (1280 × 1024 Bildpunkte, Zeichnen ohne Grafikkarte). Das Skript [`test/auf_distribution`](../test/auf_distribution) richtet Rastona ein, prüft die Bausteine, führt die Tests ohne Bildschirm und anschließend 32 Bedienproben in einer laufenden Sitzung aus, richtet erneut ein, entfernt Rastona und sucht nach Rückständen.

| System | Python | Qt | picom | Bedienproben | Entfernen ohne Rückstand |
|---|---|---|---|---|---|
| Ubuntu 24.04 | 3.12 | 6.4 | 10 | 32 von 32 | ja |
| Linux Mint 22.3 (nur Grundsystem) | 3.12 | 6.4 | 10 | 32 von 32 | ja |
| Debian 13 | 3.13 | 6.8 | 12.5 | 32 von 32 | ja |
| Void Linux | 3.14 | 6.11 | 13 | 32 von 32 | ja |
| Fedora 45 | 3.15 | 6.12 | 13 | 32 von 32 | ja |
| Arch Linux | 3.14 | 6.12 | 13 | 32 von 32 | ja |
| Alpine Linux 3.25 | 3.14 | 6.12 | 13 | 32 von 32 | ja |

Einschränkungen der Prüfung:

- Fassung 0.36.0 mit Assistent und abwählbaren Funktionen: in Containern von Ubuntu 24.04, Debian 13, Fedora 45, Arch Linux, Alpine Linux und Void Linux geprüft. Einrichten mit Abwahl, Beibehalten der Auswahl, Nachholen und Entfernen gelingen auf allen sechs. Von den Bedienproben ließen sich „geheimfach“ (kein FUSE im Container) und, unter Ubuntu und Arch, einzelne Proben gemischter Reiter (kein Browser im Container) dort nicht prüfen. Unter Fedora schloss das Einstellungsfenster in einem Lauf nicht, während mehrere Prüfungen gleichzeitig liefen, und sechs Folgeproben scheiterten; einzeln wiederholt, bestanden alle sieben. Die Fenster des Assistenten sind unter Ubuntu 24.04 geprüft, auf echtem Linux Mint nicht.
- Die Tabelle gilt für Fassung 0.10. Fassung 0.11 mit dem Terminal (Bausteine VTE und OpenSSH) wurde unter Ubuntu 24.04, Fedora 45, Arch Linux und Alpine Linux 3.25 mit 37 Bedienproben geprüft. Einrichtung, Terminal und Serverzugriff arbeiten auf allen vier Systemen. Debian 13 und Void Linux sind mit 0.11 nicht erneut geprüft. Fehlt VTE, bleibt Rastona ohne dieses Programm voll nutzbar.
- Die Probe `skinwechsel_ohne_schwarz` besteht seit 0.13.1 unter Ubuntu 24.04 (picom 10), Alpine (picom 12.5 im geprüften Abbild 3.23), Arch und Fedora (picom 13). Zuvor wurde der gesamte Bildschirm ab picom 12 bei jedem Skinwechsel für etwa 50 ms schwarz, weil picom nach dem Neuladen ein erstes Bild ohne Fenster zeichnet. Unter Alpine, Arch und Fedora bestand der Stand vor der Zusammenführung mit 0.12 und 0.13 alle 37 Bedienproben. Unter Ubuntu verteilt sich der Nachweis auf zwei Testsysteme, da jedem einzelne Voraussetzungen fehlen.
- Das verwendete Abbild `linuxmintd/mint22.3-amd64` enthält nur das Grundsystem von Ubuntu 24.04 und meldet sich auch so; die Mint-eigene Paketquelle war in der Prüfumgebung nicht erreichbar. Cinnamon und die Programme von Mint waren damit nicht Teil der Prüfung.
- openSUSE ließ sich nicht prüfen; die Paketnamen in der Bausteinliste sind dort unbestätigt.
- Nicht geprüft sind Anmeldebild, echte Bildschirme, Zeichnen über die Grafikkarte, WLAN, Ton, Akku und Bereitschaft.

Zwei Befunde der Prüfung betreffen neuere Systeme allgemein. picom ab Fassung 12 lässt mit dem Verfahren `xrender` Flächen schwarz, sofern nur geänderte Stellen neu gezeichnet werden; Rastona schaltet diese Einsparung dort ab. Fehlt ein Grafiktreiber, zeichnet Rastona mit dem Prozessor, statt die Sitzung abzubrechen.

## 4 Fehlersuche

```sh
rastona pruefen
```

Der Befehl nennt Distribution, Fassung und Python, führt jeden Baustein auf und gibt den Befehl aus, der Fehlendes nachholt. Er antwortet auch dann, wenn Rastona selbst nicht startet. Fehlt beim Anmelden etwas Nötiges, erscheint derselbe Hinweis in einem Fenster. Das Protokoll der letzten Sitzung liegt in `~/.cache/rastona/sitzung.log`.

| Erscheinung | Ursache und Abhilfe |
|---|---|
| Rastona fehlt im Anmeldebild | Das Anmeldeprogramm zeigt keine X11-Sitzungen. GDM ab Fassung 50 startet X11-Sitzungen anderer Oberflächen weiterhin [1]; Voraussetzung ist ein eingerichteter X-Server. |
| Anmeldung springt zurück ins Anmeldebild | `sitzung.log` lesen und `rastona pruefen` in der anderen Oberfläche ausführen. |
| Schwarze Fenster | Grafikbeschleunigung unvollständig; `RASTONA_PICOM=xrender` in `~/.xsessionrc` (Debian-Familie) oder `~/.xprofile` setzen. |
| Keine Abfrage des Verwaltungspassworts | Auf Systemen ohne `systemd` wird `elogind` benötigt. |

## 5 Nicht unterstützte Systeme

- **Schreibgeschützte Systeme** (Fedora Silverblue, Kinoite, Bazzite, SteamOS, openSUSE Aeon). Das Skript bricht ohne Änderung ab. Auf Fedora-Systemen ist der Weg über ein geschichtetes Paket denkbar: in einer Toolbx `paket/rpm-bauen fedora` ausführen und das Ergebnis außerhalb mit `rpm-ostree install ./rastona-*.rpm` einrichten. Dieser Weg ist ungeprüft.
- **NixOS, Gentoo, Solus und weitere.** Benötigt werden Python ab 3.9 mit PyQt6, python-xlib und PyGObject, ferner die unter „bef:“ aufgeführten Programme der Bausteinliste. Danach legt `sudo sh paket/dateien.sh . /` die Dateien ab. NixOS lässt dies nicht zu.
- **Reine Wayland-Systeme ohne X-Server.** Rastona setzt X11 voraus.

## Quelle

1. GNOME: [Neuerungen in GDM 50.alpha](https://download.gnome.org/sources/gdm/50/gdm-50.alpha.news).
