# Umbenennung von Kniff in Rastona

Bis Fassung 0.62 hieß die Arbeitsumgebung „Kniff“, seit Fassung 0.63 „Rastona“. Dieses Dokument beschreibt, was beim Umstieg übernommen wird, was aus technischen Gründen den alten Namen behält und was geprüft ist.

## 1 Umstieg

Im Terminal des Rechners, auf dem Kniff eingerichtet ist:

```sh
wget -qO- https://raw.githubusercontent.com/mcullmann/rastona/main/installieren | sh
```

Danach abmelden und wieder anmelden. Das neue Paket `rastona` löst das Paket `kniff` ab. Eine laufende Sitzung von Kniff arbeitet bis zum Abmelden weiter. Wer sich zuletzt mit „Kniff“ angemeldet hat, gelangt weiterhin in dieselbe Oberfläche.

Alternativ genügt die `.deb`-Datei (`sudo apt install ./rastona_….deb`). Auf diesem Weg geht allein die Liste abgewählter Funktionen verloren, weil das alte Paket sie beim Entfernen löscht, bevor das neue sie lesen kann; deren Pakete werden dann nachgeholt.

## 2 Übernommene Daten

| Bereich | Verfahren |
|---|---|
| Einstellungen, eigene Skins, Setups, Arbeitsplätze, Server, Widgets, feste Texte | `~/.config/kniff` wird zu `~/.config/rastona`; unter dem alten Namen bleibt ein Verweis. Kopie des vorigen Standes: `~/.local/share/rastona/stand-von-kniff` |
| Windows-Programme, Webseiten-Programme, Sprachmodelle, Daten der KI-Helfer | Ordner werden umbenannt, Verweis bleibt |
| Passwörter im Schlüsselbund | werden unter dem alten Eintrag weiter gefunden und beim nächsten Speichern umgestellt |
| Grenzen der KI, Bildschirmzeit, Sicherungspunkte vor Updates, abgewählte Funktionen | Kopie von `/etc/kniff` nach `/etc/rastona` und von `/var/lib/kniff-…` nach `/var/lib/rastona-…`; Dienst und Eintrag der Paketverwaltung werden neu gesetzt |
| Starter auf dem Schreibtisch und im Autostart | Befehl und Symbol werden angepasst |

Der Umzug der Konten geschieht je Konto beim ersten Befehl oder bei der ersten Anmeldung ([`rastona/vonkniff.py`](../rastona/vonkniff.py)), der des Rechners bei der Einrichtung ([`paket/von-kniff`](../paket/von-kniff)). Bestehen bereits Einstellungen von Rastona, werden sie nicht überschrieben; die alten bleiben dann in `~/.config/kniff` liegen, worauf eine Meldung hinweist. Nicht lesbare Dateien fehlen in der Kopie, halten den Umzug aber nicht auf. Wird die Einrichtung abgebrochen und Kniff weiter benutzt, gilt beim nächsten Versuch der dann aktuelle Stand. Die alten Dateien unter `/etc/kniff` und `/var/lib/kniff-…` bleiben liegen.

## 3 Beibehaltene Bezeichnungen

- Der Befehl `kniff` führt weiterhin `rastona` aus, damit eigene Tastenbefehle und Skripte gültig bleiben. Ebenso gelten Umgebungsvariablen mit `KNIFF_` weiter.
- Vorhandene Backups tragen im Inneren die Marke `kniff`, ungeschützte zudem das Passwort `kniff`. Beides bleibt, auch für neue Backups, damit jede Fassung sie öffnen kann. Neue Ordner heißen „Rastona-Backup“.
- Mit LUKS verschlüsselte Laufwerke kennzeichnen Passwort und Rettungszettel weiterhin mit `kniff-passwort` und `kniff-rettung`.
- Das Repository heißt seit dem 29. Dezember 2026 `mcullmann/rastona`. GitHub leitet die frühere Adresse `mcullmann/kniff` weiter, solange dort kein neues Repository gleichen Namens angelegt wird.

## 4 Prüfstand

Stand 29. Dezember 2026, Fassung 0.63.0 (Umstieg erneut mit 0.63.1), ausschließlich in Containern mit virtuellem Bildschirm:

| Prüfung | Ergebnis |
|---|---|
| Einzeltests (820, davon 27 in dieser Umgebung nicht ausführbar) | bestanden |
| Bedienung einer Sitzung mit echten Tastendrücken (`test/in_sitzung.py`) | bestanden; ausgelassen: Guake, Spracherkennung |
| Umstieg von 0.62.5 mit dem `.deb` bei laufender Sitzung (Ubuntu 24.04): Skin, Leiste, Webseiten-Programm, Grenze der KI, Bildschirmzeit, Rückweg vor Updates | bestanden |
| Umstieg mit `installieren` samt Abwahl, zweitem Lauf und Entfernen (`test/umstieg_von_kniff`): Ubuntu 24.04 ab 0.54.4, Fedora und Arch Linux ab 0.62.5 | bestanden |

Nicht geprüft sind: Linux Mint selbst und reale Hardware, das Anmeldebild, der Neustart der Bildschirmzeit unter systemd, echte Schlüsselbunde, die Übernahme vorhandener LUKS-Datenträger sowie openSUSE, Void und Alpine.
