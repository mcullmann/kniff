# Handbuch zur Installation

Umfang, Zweck und Abwahl aller Bestandteile, die Rastona einrichtet. Stand: Fassung 0.65.0, 29. Dezember 2026. Installationswege, Prüfstand und Fehlersuche behandelt [Rastona einrichten](einrichten.md).

## Kurzfassung

Rastona ist eine Oberfläche mit eigenen Programmen. Viele Aufgaben übernehmen freie Werkzeuge aus den Paketquellen der Distribution, die Rastona mit einrichtet. Dazu gehört eine Grundausstattung; zehn weitere Funktionen lassen sich abwählen. Ihre Pakete werden dann nicht installiert. Bereits vorhandene Pakete werden nicht erneut geladen und nie gelöscht.

Im Terminal des Rechners:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh
```

## 1 Assistent

Das Skript lädt Rastona, ermittelt Arbeitsspeicher und freien Platz und leitet daraus eine Empfehlung ab. Jede Wahl ist mit Zweck, Zielgruppe, Platzbedarf und Rat erläutert. Mit Bildschirm und `zenity` (unter Linux Mint vorhanden) erscheint ein Fenster, sonst eine Abfrage im Terminal.

| Wahl | Wirkung |
|---|---|
| Express | was für diesen Rechner empfohlen ist, in der Regel Grundausstattung und alle Funktionen |
| Selbst auswählen | Liste mit Häkchen; ohne Häkchen kommt die Funktion samt Paketen nicht mit. Bleibt „Diktieren“ angekreuzt, folgt die Wahl der Spracherkennung. „Gar keine Spracherkennung“ hat dort dieselbe Wirkung wie das Abwählen |
| Genau ansehen | nennt jedes Paket mit Zweck, bevor etwas geschieht |
| Abbrechen | beendet ohne Änderung |

![Assistent: Empfehlung, Auswahl der Funktionen und Wahl der Spracherkennung](bilder/installation.png)

**Grundlage der Empfehlung.**

| Merkmal | Folge |
|---|---|
| weniger als 5 GB frei | „Bildschirm aufnehmen“ ist nicht empfohlen |
| weniger als 4 GB frei | auch „Diktieren“ ist nicht empfohlen, weil das Sprachmodell hinzukommt |
| Arbeitsspeicher | bestimmt die empfohlene Spracherkennung: Parakeet ab 5500 MB (`MemTotal`, also ab nominell 6 GB), sonst Whisper; Herleitung in [Diktieren](diktieren.md), Grenzen und Werte stehen in [`rastona/daten/diktatmodelle.txt`](../rastona/daten/diktatmodelle.txt) |
| Python-Fassung, C-Bibliothek | angeboten wird nur eine Spracherkennung, die auf dem Rechner läuft. Mit Python 3.10 oder älter bleibt Whisper; auf Alpine Linux läuft keine, „Diktieren“ ist dort nicht empfohlen |

Die Platzgrenzen sind gesetzte Reserven und nicht aus Messungen abgeleitet. Ist Rastona bereits eingerichtet, ändert die Empfehlung nichts von selbst. Die Spracherkennung wird erst beim ersten Diktieren und nach Zustimmung geladen; die Wahl im Assistenten gilt als Vorschlag für alle Konten des Rechners.

Danach zeigt die Paketverwaltung ihre eigene Liste und fragt nach dem Einverständnis. Bis dahin wird am System nichts verändert.

Rastona merkt sich die Auswahl in `/etc/rastona`. Bei der nächsten Fassung schlägt der Assistent „Wie beim letzten Mal“ vor. Abgewählte Programme mit eigenem Eintrag (Terminal, Backup, Verschlüsseln) fehlen im Startmenü.

**Aktuell bleiben.** Die Wahl „Automatisch aktuell bleiben“ trägt eine Paketquelle ein, über die neue Fassungen mit den Updates des Systems eintreffen. Verfahren und Sicherheit: [Aktualisierung mit dem System](updates.md).

**Nachträglich ändern.** Im Terminal des Rechners:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh -s -- --auswahl
```

Neu Gewähltes wird nachgeholt. Neu Abgewähltes verschwindet aus dem Startmenü, seine Pakete bleiben installiert; unter Linux Mint, Ubuntu und Debian schlägt `sudo apt autoremove` sie danach zum Entfernen vor, soweit kein anderes Programm sie braucht. Den Stand zeigen `rastona funktionen` und die Einstellungen (Win + I) → „Updates und Programme“ → „Das hat Rastona mitgebracht“.

**Ohne Assistent.** Im Ordner des heruntergeladenen Rastona oder hinter `sh -s --`:

| Schalter | Wirkung |
|---|---|
| `--express` | was für diesen Rechner empfohlen ist |
| `--diktat whisper` | Spracherkennung vorgeben; Kennungen in `rastona/daten/diktatmodelle.txt`. `keins` lässt das Diktieren weg |
| `--ohne ki,backup` | diese Funktionen weglassen; Kennungen siehe Abschnitt 3 |
| `--auswahl` | gleich zur Liste mit Häkchen |
| `--text` | Abfrage im Terminal statt im Fenster |
| `--ja` | keine Rückfragen; es gilt die letzte Auswahl, beim ersten Mal die Empfehlung |
| `--zurueck` | Rastona entfernen |

Wer die fertige `.deb`-Datei unmittelbar installiert, erhält alles Empfohlene; eine frühere Abwahl gilt dann nicht mehr. Das Diktieren lässt sich unabhängig davon je Konto ausschalten ([Diktieren](diktieren.md), Abschnitt 2.1). `sudo apt install --no-install-recommends ./rastona_….deb` beschränkt sich auf das Nötige.

## 2 Grundausstattung

Diese Pakete sind immer dabei. Die Namen gelten für Linux Mint, Ubuntu und Debian; Abschnitt 6 nennt die übrigen.

### 2.1 Oberfläche

| Paket | Was es ist | Wofür Rastona es braucht | Ohne das Paket |
|---|---|---|---|
| `python3-pyqt6`, `python3-pyqt6.qtquick` | Bindung der Programmiersprache Python an Qt 6 | Grundlage aller Fenster und der Leiste | Rastona startet nicht |
| `qml6-module-qtquick`, `qml6-module-qtquick-shapes` und fünf weitere `qml6-module-…` | Bausteine von Qt Quick | zeichnen Flächen, Knöpfe, Menüs, runde Formen | Rastona startet nicht |
| `qt6-svg-plugins` (Ubuntu 24.04 und Mint 22: `libqt6svg6`) | Leser für Vektorgrafik | Symbole | Symbole fehlen |
| `python3-xlib` | Zugriff auf den X-Server | Fenster anordnen, Win-Tasten | Rastona startet nicht |
| `python3-gi`, `gir1.2-glib-2.0` | Zugriff auf Systembibliotheken von GNOME | Programme finden, Dateien verwalten, Systemdienste ansprechen | Rastona startet nicht |
| `openbox` | Fensterverwalter | Rahmen, Verschieben und Größe der Fenster | Rastona startet nicht |
| `picom` | Compositor | Schatten, Durchsichtigkeit, weiche Übergänge | Fenster ohne Schatten und Übergänge |
| `xserver-xorg` | Grafikserver X.Org | zeigt die Sitzung an | keine Anmeldung in Rastona möglich |
| `libgl1-mesa-dri` | Grafiktreiber Mesa | Zeichnen über die Grafikkarte | der Prozessor zeichnet, langsamer |
| `mesa-utils` | enthält `glxinfo` | erkennt, ob die Grafikkarte nutzbar ist | Rastona nimmt das einfache Verfahren |
| `fontconfig`, `fonts-dejavu-core` | Schriftverwaltung und Grundschrift | Text | ohne jede Schrift bleibt Text unsichtbar |

### 2.2 Tasten, Geräte, Sitzung

| Paket | Was es ist | Wofür Rastona es braucht | Ohne das Paket |
|---|---|---|---|
| `x11-xserver-utils` | enthält `xrandr`, `xset`, `xsetroot` | Bildschirme anordnen, Bildschirm ausschalten, Mauszeiger | Bildschirme nicht einstellbar |
| `x11-xkb-utils` | enthält `setxkbmap` und `xkbcomp` | Tastaturbelegung; Lösen eines fremden Griffs vor dem Sperren | Belegung nicht einstellbar; belegt ein Programm die Tastatur dauerhaft, meldet Rastona „Noch nicht gesperrt“ |
| `xinput` | Einstellung von Eingabegeräten | Maus, Touchpad, Gesten | Maus und Touchpad nicht einstellbar |
| `i3lock` | Sperrbildschirm | Win + L; ein Wächter startet das Sperrbild neu, wenn es abstürzt oder Tastatur und Maus verliert, und löst vor einem neuen Versuch mit `setxkbmap` und `xkbcomp` den Griff eines Programms, das beides belegt | Sperren geht nicht; Rastona weist darauf hin |
| `xss-lock` | verbindet Sperre und Bereitschaft | sperrt vor dem Zuklappen und Schlafen; der Rechner wartet damit höchstens so lange, wie `systemd-logind` zulässt (Vorgabe 5 s) | der Rechner wacht ungesperrt auf |
| `pulseaudio-utils` | enthält `pactl` und `parec`, auch für PipeWire | Lautstärke, Tonausgang, Mikrofon | kein Tonregler |
| `network-manager` | Netzverwaltung | WLAN wählen, Netzstand zeigen | WLAN nur außerhalb von Rastona einstellbar |
| `upower` | Auskunft über Akkus | Ladestand, Warnung bei leerem Akku | keine Akkuanzeige |
| `udisks2` | Verwaltung von Datenträgern | USB-Sticks und Platten öffnen und auswerfen | Datenträger nur von Hand einzubinden |
| `lxpolkit` | Passwortfenster für Verwaltungsrechte | Updates und Systemeinstellungen; entfällt, wenn ein gleichwertiges Programm da ist | Änderungen am System scheitern |

### 2.3 Zusammenspiel mit Programmen

| Paket | Was es ist | Wofür Rastona es braucht | Ohne das Paket |
|---|---|---|---|
| `xsettingsd` | überträgt Aussehen an GTK-Programme | Schrift, Farben, Symbole passend zum Skin | Programme sehen anders aus als der Skin |
| `gnome-themes-extra` | dunkles Aussehen für ältere GTK-Programme | dunkle Skins | ältere Programme bleiben hell |
| `libglib2.0-bin` | enthält `gsettings` | Hell und Dunkel in neueren Programmen | sie folgen dem Skin nicht |
| `xdg-desktop-portal-gtk` | Vermittler für abgeschottete Programme | Dateiauswahl und Hell/Dunkel in Flatpak-Programmen | Flatpak-Programme öffnen womöglich keine Dateien |
| `xdg-utils` | enthält `xdg-open` | Dateien und Links mit dem richtigen Programm öffnen | Links öffnen sich nicht überall |
| `xdg-user-dirs` | legt persönliche Ordner an | „Dokumente“, „Bilder“ und weitere in der eigenen Sprache | die Ordner fehlen in neuen Konten |
| `zenity` | einfache Dialogfenster | Dateiauswahl, Rückfragen, Assistent | einzelne Rückfragen erscheinen nicht |
| `procps` | enthält `pgrep` | erkennt laufende Programme | doppelt gestartete Teile |
| `bubblewrap` | Abschottung ohne Verwaltungsrechte | fremde Bilder und PDF-Dateien ohne Netzzugang lesen, KI-Helfer eingrenzen, Git-Anzeige | KI-Helfer starten nicht; Bilder werden mit Landlock und seccomp des Kernels abgeschottet gelesen, fehlen auch diese, entfallen Vorschaubilder und Textsuche; Vorschauen für PDF und Videos entfallen; die Git-Anzeige läuft ohne diesen Schutz |

## 3 Abwählbare Funktionen

Die Größe bezeichnet den zusätzlichen Platz auf der Platte gegenüber der Grundausstattung, gemessen am 26. Dezember 2026 mit `apt` auf einem leeren Ubuntu 24.04. Auf einem eingerichteten Desktop ist vieles vorhanden und der Zuwachs kleiner.

| Funktion | Kennung | Pakete | Zweck der Pakete | Platz | Ohne die Funktion |
|---|---|---|---|---|---|
| Automatisch aktuell bleiben | `updates` | keine; ein Eintrag in der Paketverwaltung, siehe [Aktualisierung](updates.md) | neue Fassungen von Rastona kommen mit den Updates des Systems | – | Rastona bleibt auf seinem Stand, bis `installieren` erneut läuft. Auf Void und Alpine nicht verfügbar |
| Terminal | `terminal` | `gir1.2-vte-2.91`, `openssh-client` | Anzeige des Terminals; Verbindung zu Servern | 6 MB | Rastona öffnet das vorhandene Terminal; die Server-Kurzwahl entfällt. Backups über sftp brauchen `openssh-client` ebenfalls |
| Backup | `backup` | `restic` | verschlüsselte Sicherung mit Prüfung, siehe [Backup](backup.md) | 38 MB | „Backup“ sichert nichts; das Programm lässt sich später auf Knopfdruck nachholen |
| Verschlüsseln | `schloss` | `gocryptfs`, `fuse3`, `cryptsetup-bin`, `dmsetup`, `fdisk`, `7zip` | Geheimfächer (die ersten beiden), Laufwerke mit LUKS (die nächsten drei), Dateien zum Verschicken (`7zip`), siehe [Verschlüsseln](verschluesselung.md) | 16 MB | Geheimfächer lassen sich weder anlegen noch öffnen |
| Bildschirm aufnehmen | `aufnahme` | `ffmpeg` | Aufzeichnung von Bild, Ton und Kamera | 216 MB | Bildschirmfotos gehen, Videos nicht |
| Text in Bildern | `texte` | `tesseract-ocr`, `tesseract-ocr-deu`, `poppler-utils` | Texterkennung mit deutschem Wortschatz; Text aus PDF-Dateien | 29 MB | Win + Umschalt + T und die Suche in Bildern entfallen |
| Diktieren | `diktat` | `python3-numpy` | Rechenbibliothek für die Spracherkennung; das Sprachmodell folgt erst auf Wunsch | 35 MB | Win + H und die Seite „Diktieren“ in den Einstellungen entfallen |
| Netzlaufwerke und Handy | `netz` | `gvfs`, `gvfs-backends` | Zugriff auf Windows-Freigaben, sftp, WebDAV und Handys am Kabel; Papierkorb über alle Laufwerke; Öffnen mit Verwaltungsrechten | 51 MB | „Dateien“ zeigt nur örtliche Datenträger |
| Schriften für Word-Dateien | `office` | `fonts-crosextra-carlito`, `fonts-crosextra-caladea`, `fonts-liberation` | maßgleicher Ersatz für Calibri, Cambria, Arial, Times New Roman und Courier New | 8 MB | Zeilen und Seiten aus Word brechen anders um |
| Bunte Smileys | `smileys` | `fonts-noto-color-emoji` | farbige Zeichen | 11 MB | leere Kästchen oder einfarbige Zeichen |
| Eigener Bildschirm für die KI | `ki` | `xserver-xephyr` | zweiter Bildschirm in einem Fenster, in dem ein KI-Helfer Programme bedient | 2 MB | KI-Helfer bedienen keine Programme; Reden und Ordnerzugriff bleiben |

Gesamtumfang derselben Messung: Grundausstattung 248 MB Download und 1004 MB auf der Platte, mit allen Funktionen 400 MB und 1405 MB. Darin sind Grafikserver, Treiber und Qt enthalten, die ein eingerichteter Desktop zum größten Teil mitbringt. Auf einem vollständigen Linux Mint 22.3 (Cinnamon) kamen mit allen Funktionen 81 Pakete hinzu: 61 MB Download einschließlich Rastona und 256 MB auf der Platte (Fassung 0.86.1).

## 4 Teile, die erst auf Wunsch nachkommen

Nichts davon gehört zu Express. Rastona fragt vorher und verlangt, wo Verwaltungsrechte nötig sind, das Passwort.

| Funktion | Was geladen wird | Umfang | Auslöser |
|---|---|---|---|
| Windows-Programme | Wine; auf der Debian-Familie auch die 32-Bit-Fassung, falls verfügbar | etwa 0,7 GB auf der Platte, mit 32 Bit etwa 1,9 GB | erstes Öffnen einer `.exe` oder `.msi` |
| Rückweg nach Updates | Timeshift; auf Fedora dazu `libdnf5-plugin-actions` | etwa 28 MB, dazu die Sicherungspunkte | „Backup“ → Rückweg einrichten |
| Bildschirm oder Webcam vom Android-Handy | scrcpy, geladen in den eigenen Ordner; für die Webcam das Kernelmodul `v4l2loopback`, sofern es fehlt | 18 MB Download, 46 MB auf der Platte | „Bildschirm zeigen“ und „Als Webcam und Mikrofon nutzen“ |
| Bildschirm vom iPhone | UxPlay, Avahi, Bausteine von GStreamer | je nach Vorhandenem | „Bildschirm zeigen“ mit iPhone |
| Handy verbinden | KDE Connect und `sshfs` | etwa 200 MB | „Handy verbinden“; Austausch per QR-Code geht ohne |
| Sprechen durch eine Kamera | GStreamer mit WebRTC aus der Distribution (Debian-Familie: `gir1.2-gst-plugins-bad-1.0`, `gstreamer1.0-plugins-base`, `-good`, `-bad`, `gstreamer1.0-nice`), siehe [Home Assistant](home-assistant.md) | je nach Vorhandenem | „Einrichten“ nach „Sprechen“ im Widget „Mein Zuhause“; der Knopf erscheint nur bei Kameras, die es können |
| Fernhilfe | RustDesk 1.5.0 von GitHub, mit Prüfsumme, siehe [Fernhilfe](fernhilfe.md) | etwa 25 MB Download | „Einrichten“ im Widget „Fernhilfe“ |
| Spracherkennung für das Diktieren | nach Wahl Parakeet mit onnxruntime oder Whisper „small“ mit whisper.cpp, von PyPI und Hugging Face, mit Prüfsummen, siehe [Diktieren](diktieren.md) | etwa 680 MB (Parakeet) oder 195 MB (Whisper) im eigenen Konto | erstes Diktat |
| Weitere Schriften für Word-Dateien | freie Schriften gleicher Maße, von GitHub, mit Prüfsummen | etwa 40 MB im eigenen Konto | `rastona schriften holen` oder Einstellungen |
| Vorlesen (Orca, eSpeak NG) und Schrift OpenDyslexic | Pakete der Distribution, siehe [Leichter bedienen](bedienungshilfen.md) | je nach Vorhandenem | „Einrichten“ unter Einstellungen, „Leichter bedienen“ |
| KI-Helfer | nichts bei der Einrichtung von Rastona; später auf Wunsch das Installationsprogramm des Herstellers (Einstellungen, „KI-Helfer“) | – | ausdrückliche Zustimmung im Terminal; setzt `curl` voraus |
| Ordner in Cloud-Speichern | nichts; Rastona nutzt vorhandenes `rclone` | – | eigene Installation |

Auf Rechnern mit dem Dateiverwalter Nemo (Linux Mint) braucht der Schalter „Ordner | Pfad“ in Nemo dessen Anbindung an Python. Linux Mint bringt sie als `python-nemo` mit; fehlt sie, richtet das Skript zusätzlich `nemo-python` ein. Auf Fedora und openSUSE kommt `rpm-build` hinzu, mit dem das Skript das Paket baut; es darf danach entfernt werden.

## 5 Weitere Änderungen am System

| Ort | Inhalt |
|---|---|
| `/usr/share/rastona`, `/usr/bin/rastona` | Programm und Befehl |
| `/usr/share/xsessions/rastona.desktop` | Eintrag im Anmeldebild |
| `/usr/share/applications`, `/usr/share/icons` | Einträge im Startmenü und Symbole, auch in anderen Oberflächen sichtbar |
| `/usr/share/fonts/rastona`, `/etc/fonts/conf.d/30-rastona-schriften.conf` | Schrift „Morrow Sans“ als Ersatz für Aptos und die Zuordnung der Ersatzschriften; gilt für alle Oberflächen |
| `/usr/share/polkit-1/actions` | Texte und Regeln der Passwortabfragen |
| `/usr/lib/systemd/system/rastona-kinderzeit.service` | Dienst für die Bildschirmzeit; ruht, bis eine Bildschirmzeit eingerichtet wird |
| `/etc/xdg/autostart` | Wurde `picom` oder `lxpolkit` neu eingerichtet, starten sie nur in Rastona, nicht in der bisherigen Oberfläche |
| `/etc/rastona` | Auswahl der Einrichtung, Regeln der Bildschirmzeit |
| `/usr/local/share/applications/rastona-….desktop` | verdeckt Einträge abgewählter Programme |
| Paketquellen des Systems | Eintrag und öffentlicher Schlüssel für Updates von Rastona; Orte je Distribution in [Aktualisierung](updates.md#3-änderungen-am-system) |
| `~/.config/rastona`, `~/.cache/rastona`, `~/.local/share/rastona` | Einstellungen, Zwischenspeicher und Daten des Kontos |

Die bisherige Oberfläche, ihre Einstellungen und das Anmeldebild bleiben sonst unverändert. Rastona überträgt keine Nutzungsdaten.

**Entfernen.** Im Terminal des Rechners:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh -s -- --zurueck
```

Das Skript nennt die Pakete, die mit Rastona kamen, und fragt einmal nach. Ohne Rückfrage, bis auf das Passwort: `--zurueck --ja`. Aus der laufenden Sitzung „Rastona“ heraus verweigert es den Dienst, sofern eine andere Oberfläche eingerichtet ist; die Abmeldung muss vorausgehen.

Ziel ist der Paketbestand vor der Einrichtung. `installieren` zeichnet dafür in `/var/lib/rastona-vorher` auf, welche Pakete vorhanden waren, welche hinzukamen und welche weichen mussten ([`paket/zustand`](../paket/zustand)). Auch später auf Knopfdruck geholte Pakete, etwa Wine, KDE Connect oder Timeshift, werden vermerkt.

| Gegenstand | Verhalten beim Entfernen |
|---|---|
| Pakete, die vorher vorhanden waren | bleiben |
| Pakete, die Rastona mitbrachte | werden samt ihren Einstellungen entfernt, sofern kein verbleibendes Paket sie benötigt. Eine bloße Empfehlung durch ein vorher vorhandenes Paket zählt nicht als Bedarf |
| Pakete, die für Rastona weichen mussten | werden zurückgeholt |
| selbst eingerichtete Programme samt Bedarf und Empfehlungen | bleiben |
| `gocryptfs`, `restic`, `wine`, `timeshift` | bleiben, wenn Geheimfächer, eingerichtete Backups, Windows-Programme oder Sicherungspunkte vorhanden sind; das Skript nennt sie |
| Einstellungen für den ganzen Rechner (Paketquelle, Bildschirmzeit, Grenzen der KI, Handy-Kamera, Freigabe in der Firewall, Sicherungspunkt vor Updates) | werden zurückgenommen |
| Eintrag in den Einstellungen von Claude Code, `~/.cache/rastona` | werden in allen Konten entfernt |
| `~/.config/rastona`, `~/.local/share/rastona`, Geheimfächer, Backups, Klassenordner, Sicherungspunkte, Kinderkonten | bleiben; das Skript nennt die ersten beiden Ordner |

Wurde Rastona mit einer Fassung bis 0.86.0 oder allein über die Paketdatei eingerichtet, fehlt die Aufzeichnung. Das Skript leitet den früheren Bestand dann aus dem Protokoll der Paketverwaltung ab (`apt`, `dnf5`, `pacman`, `zypper`). Ist auch dieses nicht mehr vorhanden, sowie auf Void und Alpine, entfernt es nur Rastona und nennt die Pakete, die danach als entbehrlich gelten.

Grenzen:

- Aktualisierte Pakete kehren nicht zur früheren Fassung zurück.
- Systemkonten und -gruppen, die Pakete anlegen (etwa `polkitd`), bleiben bestehen, wie es die Distributionen vorsehen.
- Kernbestandteile, die die Paketverwaltung schützt (etwa `systemd`), bleiben auch dann, wenn sie erst mit Rastona kamen. Auf üblichen Rechnern sind sie ohnehin vorhanden.
- Fedora, Void und Alpine halten nicht fest, wenn jemand ein Programm ausdrücklich verlangt, das mit Rastona bereits vorhanden war. Es wird dort mit entfernt.
- `sudo apt remove rastona` entfernt nur Rastona selbst. Der Befehl oben räumt auch danach noch auf.

Prüfstand (1. Januar 2027, Container; verglichen wurden Paketliste, Vermerke, Umleitungen und Dateien vor der Einrichtung und nach dem Entfernen):

| Fall | System | Ergebnis |
|---|---|---|
| mit allen Funktionen eingerichtet, entfernt | vollständiges Linux Mint 22.3 Cinnamon mit dessen Paketquelle (Dateisystem des Originals, ohne laufende Sitzung) | 81 Pakete kamen und gingen; Liste der 2005 Pakete und der von Hand gewählten wie zuvor |
| frisch eingerichtet, entfernt | Ubuntu 24.04, Grundsystem von Mint 22.3, Arch Linux, Void Linux, Alpine Linux | Paketliste wie zuvor |
| frisch eingerichtet, entfernt | Debian 13, Fedora 45 | wie zuvor bis auf geschützte Kernbestandteile (`systemd`, `e2fsprogs`, `selinux-policy`), die den Containern fehlten |
| Altbestand 0.83.0 mit KDE Connect und eigenen Programmen | Grundsystem von Mint 22.3, Fedora 45, Arch Linux | Eigenes bleibt, Übriges wie zuvor |
| Umstieg von Kniff 0.54.4 | Ubuntu 24.04 | ebenso |
| Wine samt 32-Bit-Architektur | Ubuntu 24.04 | Paketliste wie zuvor |
| verdrängte Pakete `python-nemo`, `nemo-emblems` | nachgestellt | kehren zurück |

Nicht geprüft sind openSUSE, laufende Arbeitsumgebungen und echte Rechner sowie die Rücknahme von Firewall, Handy-Kamera und Sicherungspunkten.

## 6 Paketnamen je Distribution

„Enthalten“ bedeutet, dass ein anderes Paket der Liste den Baustein mitbringt. Die Namen für openSUSE sind nicht geprüft. Die Tabelle entsteht aus [`rastona/daten/bausteine.txt`](../rastona/daten/bausteine.txt).

<!-- pakete: erzeugt mit paket/handbuchtabelle -->
| Funktion | Wozu | Debian, Ubuntu, Mint | Fedora | Arch | openSUSE | Void | Alpine |
|---|---|---|---|---|---|---|---|
| Grundausstattung | Grundlage der Oberfläche | `python3-pyqt6` | `python3-pyqt6` | `python-pyqt6` | `python3-PyQt6` | `python3-pyqt6` | `py3-qt6` |
| Grundausstattung | Grundlage der Oberfläche | enthalten | enthalten | enthalten | enthalten | `python3-pyqt6-gui` | enthalten |
| Grundausstattung | Grundlage der Oberfläche | enthalten | enthalten | enthalten | enthalten | `python3-pyqt6-network` | enthalten |
| Grundausstattung | Grundlage der Oberfläche | `python3-pyqt6.qtquick` | enthalten | enthalten | enthalten | `python3-pyqt6-declarative` | enthalten |
| Grundausstattung | Fenster anordnen, Tasten | `python3-xlib` | `python3-xlib` | `python-xlib` | `python3-python-xlib` | `python3-xlib` | `py3-xlib` |
| Grundausstattung | Programme und Dateien finden | `python3-gi` | `python3-gobject` | `python-gobject` | `python3-gobject` | `python3-gobject` | `py3-gobject3` |
| Grundausstattung | Oberfläche zeichnen | `qml6-module-qtquick` | `qt6-qtdeclarative` | `qt6-declarative` | `qt6-declarative-imports` | `qt6-declarative` | `qt6-qtdeclarative` |
| Grundausstattung | runde Formen zeichnen | `qml6-module-qtquick-shapes` | enthalten | enthalten | enthalten | enthalten | enthalten |
| Grundausstattung | Symbole anzeigen | `qt6-svg-plugins` | `qt6-qtsvg` | `qt6-svg` | `qt6-svg-imageformats` | `qt6-svg` | `qt6-qtsvg` |
| Grundausstattung | mit der Grafikkarte zeichnen | `libgl1-mesa-dri` | `mesa-dri-drivers` | `mesa` | `Mesa-dri` | `mesa-dri` | `mesa-dri-gallium` |
| Grundausstattung | Fensterrahmen | `openbox` | `openbox` | `openbox` | `openbox` | `openbox` | `openbox` |
| Grundausstattung | Grafikserver | `xserver-xorg` | `xorg-x11-server-Xorg` | `xorg-server` | `xorg-x11-server` | `xorg-minimal` | `xorg-server` |
| Grundausstattung | Bildschirme einstellen | `x11-xserver-utils` | `xrandr` | `xorg-xrandr` | `xrandr` | `xrandr` | `xrandr` |
| Grundausstattung | Bildschirm ausschalten | enthalten | `xset` | `xorg-xset` | `xset` | `xset` | `xset` |
| Grundausstattung | Mauszeiger setzen | enthalten | `xsetroot` | `xorg-xsetroot` | `xsetroot` | `xsetroot` | `xsetroot` |
| Grundausstattung | laufende Programme erkennen | `procps` | `procps-ng` | `procps-ng` | `procps` | `procps-ng` | `procps-ng` |
| Grundausstattung | Schriften finden | `fontconfig` | `fontconfig` | `fontconfig` | `fontconfig` | `fontconfig` | `fontconfig` |
| Grundausstattung | eigene Befehle ausführen | enthalten | `bash` | `bash` | `bash` | `bash` | `bash` |
| Grundausstattung | Text anzeigen | `fonts-dejavu-core` | `dejavu-sans-fonts`, `dejavu-sans-mono-fonts` | `ttf-dejavu` | `dejavu-fonts` | `dejavu-fonts-ttf` | `font-dejavu` |
| Grundausstattung | Knöpfe finden für „Eine Taste genügt“, Lupe folgt der Schrift | `gir1.2-atspi-2.0` | `at-spi2-core` | `at-spi2-core` | `typelib-1_0-Atspi-2_0` | `at-spi2-core` | `at-spi2-core` |
| Grundausstattung | fremde Dateien und KI-Helfer abschotten | `bubblewrap` | `bubblewrap` | `bubblewrap` | `bubblewrap` | `bubblewrap` | `bubblewrap` |
| Grundausstattung | Schatten und Durchsichtigkeit | `picom` | `picom` | `picom` | `picom` | `picom` | `picom` |
| Grundausstattung | Aussehen der Programme | `xsettingsd` | `xsettingsd` | `xsettingsd` | `xsettingsd` | `xsettingsd` | `xsettingsd` |
| Grundausstattung | Bildschirm sperren | `i3lock` | `i3lock` | `i3lock` | `i3lock` | `i3lock` | `i3lock` |
| Grundausstattung | Sperren beim Schlafen | `xss-lock` | `xss-lock` | `xss-lock` | `xss-lock` | `xss-lock` | gibt es dort nicht |
| Grundausstattung | Maus und Touchpad einstellen | `xinput` | `xinput` | `xorg-xinput` | `xinput` | `xinput` | `xinput` |
| Grundausstattung | Grafikkarte erkennen | `mesa-utils` | `glx-utils` | `mesa-utils` | `Mesa-demo-x` | `glxinfo` | `mesa-demos` |
| Grundausstattung | nach dem Verwaltungspasswort fragen | `lxpolkit` | `lxpolkit` | `polkit-gnome` | `polkit-gnome` | `polkit-gnome` | `polkit-gnome` |
| Grundausstattung | Ordner wie Dokumente und Bilder anlegen | `xdg-user-dirs` | `xdg-user-dirs` | `xdg-user-dirs` | `xdg-user-dirs` | `xdg-user-dirs` | `xdg-user-dirs` |
| Grundausstattung | Dateien und Links öffnen | `xdg-utils` | `xdg-utils` | `xdg-utils` | `xdg-utils` | `xdg-utils` | `xdg-utils` |
| Grundausstattung | Lautstärke | `pulseaudio-utils` | `pulseaudio-utils` | `libpulse` | `pulseaudio-utils` | `pulseaudio-utils` | `pulseaudio-utils` |
| Grundausstattung | WLAN und Netzwerk | `network-manager` | `NetworkManager` | `networkmanager` | `NetworkManager` | `NetworkManager` | `networkmanager`, `networkmanager-cli` |
| Grundausstattung | Ladestand des Akkus | `upower` | `upower` | `upower` | `upower` | `upower` | `upower` |
| Grundausstattung | Hell und Dunkel in Programmen | `libglib2.0-bin` | `glib2` | `glib2` | `glib2-tools` | `glib` | `glib` |
| Grundausstattung | dunkles Aussehen älterer Programme | `gnome-themes-extra` | gibt es dort nicht | `gnome-themes-extra` | `gnome-themes-extra` | `gnome-themes-extra` | gibt es dort nicht |
| Grundausstattung | Dateien wählen in Flatpak-Programmen | `xdg-desktop-portal-gtk` | `xdg-desktop-portal-gtk` | `xdg-desktop-portal-gtk` | `xdg-desktop-portal-gtk` | `xdg-desktop-portal-gtk` | `xdg-desktop-portal-gtk` |
| Grundausstattung | Dateien auswählen | `zenity` | `zenity` | `zenity` | `zenity` | `zenity` | `zenity` |
| Grundausstattung | Laufwerke öffnen | `udisks2` | `udisks2` | `udisks2` | `udisks2` | `udisks2` | `udisks2` |
| Terminal | Terminal | `gir1.2-vte-2.91` | `vte291` | `vte3` | `typelib-1_0-Vte-2.91` | `vte3` | `vte3` |
| Terminal | Server im Terminal | `openssh-client` | `openssh-clients` | `openssh` | `openssh-clients` | `openssh` | `openssh-client-default` |
| Backup | Backup deiner Dateien | `restic` | `restic` | `restic` | `restic` | `restic` | `restic` |
| Verschlüsseln | Geheimfächer | `gocryptfs` | `gocryptfs` | `gocryptfs` | `gocryptfs` | `gocryptfs` | `gocryptfs` |
| Verschlüsseln | Geheimfächer | `fuse3` | `fuse3` | `fuse3` | `fuse3` | `fuse3` | `fuse3` |
| Verschlüsseln | Laufwerke verschlüsseln | `cryptsetup-bin`, `dmsetup` | `cryptsetup` | `cryptsetup` | `cryptsetup` | `cryptsetup` | `cryptsetup` |
| Verschlüsseln | Laufwerke verschlüsseln | `fdisk` | `util-linux` | `util-linux` | `util-linux` | `util-linux` | `sfdisk`, `lsblk` |
| Verschlüsseln | verschlüsselte Dateien verschicken | `7zip` | `7zip` | `7zip` | `7zip` | `7zip` | `7zip` |
| Bildschirm aufnehmen | Bildschirm aufnehmen | `ffmpeg` | `/usr/bin/ffmpeg` | `ffmpeg` | `/usr/bin/ffmpeg` | `ffmpeg` | `ffmpeg` |
| Text in Bildern | Text aus Bildern lesen | `tesseract-ocr`, `tesseract-ocr-deu` | `tesseract`, `tesseract-langpack-deu` | `tesseract`, `tesseract-data-deu` | `tesseract-ocr`, `tesseract-ocr-traineddata-german` | `tesseract-ocr`, `tesseract-ocr-deu` | `tesseract-ocr`, `tesseract-ocr-data-deu` |
| Text in Bildern | Text in PDF-Dateien finden | `poppler-utils` | `poppler-utils` | `poppler` | `poppler-tools` | `poppler-utils` | `poppler-utils` |
| Diktieren | Diktieren | `python3-numpy` | `python3-numpy` | `python-numpy` | `python3-numpy` | `python3-numpy` | `py3-numpy` |
| Netzlaufwerke und Handy | Netzlaufwerke, Handy und Papierkorb | `gvfs`, `gvfs-backends` | `gvfs`, `gvfs-smb`, `gvfs-mtp` | `gvfs`, `gvfs-smb`, `gvfs-mtp` | `gvfs`, `gvfs-backends` | `gvfs`, `gvfs-smb`, `gvfs-mtp` | `gvfs`, `gvfs-smb`, `gvfs-mtp` |
| Schriften für Word-Dateien | Dokumente mit „Calibri“ anzeigen | `fonts-crosextra-carlito` | `google-carlito-fonts` | `ttf-carlito` | `google-carlito-fonts` | `font-crosextra-carlito-ttf` | `font-carlito` |
| Schriften für Word-Dateien | Dokumente mit „Cambria“ anzeigen | `fonts-crosextra-caladea` | `google-crosextra-caladea-fonts` | `ttf-caladea` | `google-caladea-fonts` | `font-crosextra-caladea-ttf` | gibt es dort nicht |
| Schriften für Word-Dateien | Dokumente mit „Arial“ und „Times New Roman“ anzeigen | `fonts-liberation` | `liberation-sans-fonts`, `liberation-serif-fonts`, `liberation-mono-fonts` | `ttf-liberation` | `liberation-fonts` | `liberation-fonts-ttf` | `font-liberation` |
| Bunte Smileys | bunte Smileys | `fonts-noto-color-emoji` | `google-noto-color-emoji-fonts` | `noto-fonts-emoji` | `google-noto-coloremoji-fonts` | `noto-fonts-emoji` | `font-noto-emoji` |
| Eigener Bildschirm für die KI | eigener Bildschirm für die KI | `xserver-xephyr` | `xorg-x11-server-Xephyr` | `xorg-server-xephyr` | `xorg-x11-server-extra` | `xorg-server-xephyr` | `xorg-server-xephyr` |
<!-- /pakete -->
