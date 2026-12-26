# Kniff einrichten

Einrichtung von Kniff nach Distribution, Prüfstand und Fehlersuche.

## 1 Einheitlicher Weg

Im Terminal des Rechners, je nachdem, ob `wget` oder `curl` vorhanden ist:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/kniff/main/installieren | sh
```

```sh
curl -fsSL https://raw.githubusercontent.com/mcullmann/kniff/main/installieren | sh
```

Das Skript erkennt die Distribution, baut ein passendes Paket und übergibt es der Paketverwaltung. Diese zeigt die Bausteine an und fragt vor der Einrichtung nach. Danach abmelden und im Anmeldebild die Sitzung „Kniff“ wählen. Die bisherige Oberfläche bleibt unverändert.

Wer das Skript vorher lesen möchte, was grundsätzlich zu empfehlen ist:

```sh
wget -qO- https://github.com/mcullmann/kniff/archive/refs/heads/main.tar.gz | tar xz
less kniff-main/installieren
kniff-main/installieren
```

Entfernen: `kniff-main/installieren --zurueck` oder über die Paketverwaltung, etwa `sudo apt remove kniff`.

| System | Verfahren des Skripts |
|---|---|
| Linux Mint, Ubuntu, Debian ab 13 und Abkömmlinge | baut ein `.deb`, Einrichtung mit `apt` |
| Fedora und Abkömmlinge | richtet bei Bedarf `rpm-build` ein, baut ein `.rpm`, Einrichtung mit `dnf` |
| openSUSE | wie Fedora, Einrichtung mit `zypper` |
| Arch Linux und Abkömmlinge | baut ein Paket für `pacman` |
| Void Linux, Alpine Linux | richtet die Bausteine ein und legt die Dateien nach einer Liste ab, über die sie sich wieder entfernen lassen |

Die Paketnamen je System stehen an einer Stelle: [`kniff/daten/bausteine.txt`](../kniff/daten/bausteine.txt).

## 2 Prüfstand

Die Prüfung erfolgte am 26. Dezember 2026 in Containern mit virtuellem Bildschirm (1280 × 1024 Bildpunkte, Zeichnen ohne Grafikkarte). Das Skript [`test/auf_distribution`](../test/auf_distribution) richtet Kniff ein, prüft die Bausteine, führt die Tests ohne Bildschirm und anschließend 32 Bedienproben in einer laufenden Sitzung aus, richtet erneut ein, entfernt Kniff und sucht nach Rückständen.

| System | Python | Qt | Bedienproben | Entfernen ohne Rückstand |
|---|---|---|---|---|
@@TABELLE@@

Einschränkungen der Prüfung:

- Das Abbild von Linux Mint wurde ohne die Mint-eigene Paketquelle geprüft, da diese in der Prüfumgebung nicht erreichbar war. Alle Bausteine stammten aus den Quellen von Ubuntu 24.04.
- openSUSE ließ sich nicht prüfen; die Paketnamen in der Bausteinliste sind dort unbestätigt.
- Nicht geprüft sind Anmeldebild, echte Bildschirme, Zeichnen über die Grafikkarte, WLAN, Ton, Akku und Bereitschaft.

Zwei Befunde der Prüfung betreffen neuere Systeme allgemein. picom ab Fassung 12 lässt mit dem Verfahren `xrender` Flächen schwarz, sofern nur geänderte Stellen neu gezeichnet werden; Kniff schaltet diese Einsparung dort ab. Fehlt ein Grafiktreiber, zeichnet Kniff mit dem Prozessor, statt die Sitzung abzubrechen.

## 3 Fehlersuche

```sh
kniff pruefen
```

Der Befehl nennt Distribution, Fassung und Python, führt jeden Baustein auf und gibt den Befehl aus, der Fehlendes nachholt. Er antwortet auch dann, wenn Kniff selbst nicht startet. Fehlt beim Anmelden etwas Nötiges, erscheint derselbe Hinweis in einem Fenster. Das Protokoll der letzten Sitzung liegt in `~/.cache/kniff/sitzung.log`.

| Erscheinung | Ursache und Abhilfe |
|---|---|
| Kniff fehlt im Anmeldebild | Das Anmeldeprogramm zeigt keine X11-Sitzungen. GDM ab Fassung 50 startet X11-Sitzungen anderer Oberflächen weiterhin [1]; Voraussetzung ist ein eingerichteter X-Server. |
| Anmeldung springt zurück ins Anmeldebild | `sitzung.log` lesen und `kniff pruefen` in der anderen Oberfläche ausführen. |
| Schwarze Fenster | Grafikbeschleunigung unvollständig; `KNIFF_PICOM=xrender` in `~/.xsessionrc` (Debian-Familie) oder `~/.xprofile` setzen. |
| Keine Abfrage des Verwaltungspassworts | Auf Systemen ohne `systemd` wird `elogind` benötigt. |

## 4 Nicht unterstützte Systeme

- **Schreibgeschützte Systeme** (Fedora Silverblue, Kinoite, Bazzite, SteamOS, openSUSE Aeon). Das Skript bricht ohne Änderung ab. Auf Fedora-Systemen ist der Weg über ein geschichtetes Paket denkbar: in einer Toolbx `paket/rpm-bauen fedora` ausführen und das Ergebnis außerhalb mit `rpm-ostree install ./kniff-*.rpm` einrichten. Dieser Weg ist ungeprüft.
- **NixOS, Gentoo, Solus und weitere.** Benötigt werden Python ab 3.9 mit PyQt6, python-xlib und PyGObject, ferner die unter „bef:“ aufgeführten Programme der Bausteinliste. Danach legt `sudo sh paket/dateien.sh . /` die Dateien ab. NixOS lässt dies nicht zu.
- **Reine Wayland-Systeme ohne X-Server.** Kniff setzt X11 voraus.

## Quelle

1. GNOME: [Neuerungen in GDM 50.alpha](https://download.gnome.org/sources/gdm/50/gdm-50.alpha.news).
