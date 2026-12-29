# Bildschirmzeit für Kinder

Rastona begrenzt auf Wunsch die tägliche Nutzungsdauer einzelner Konten und sperrt sie während einer Schlafenszeit. Dieses Dokument beschreibt Bedienung, technische Umsetzung, Umgehungsmöglichkeiten und Prüfstand.

![Ansicht für Eltern und Ansicht für das Kind](bilder/kinderzeit.png)

## 1 Voraussetzungen

- Jedes Kind besitzt ein eigenes Konto der Art „Standard“, also ohne Verwaltungsrechte.
- Das Passwort eines Verwalterkontos ist dem Kind nicht bekannt.
- Neben den begrenzten Konten besteht mindestens ein weiteres Konto, mit dem eine Anmeldung per Passwort möglich ist, sowie ein Zugang zur Verwaltung: ein solches Konto mit Verwaltungsrechten oder ein eigenes root-Passwort. Andernfalls lehnt Rastona die Grenze ab.
- Das System verwendet systemd. Void Linux und Alpine Linux werden daher nicht unterstützt.

## 2 Bedienung

| Vorgang | Weg |
|---|---|
| Einrichten | Einstellungen (Win + I) → „Kinder“ → „Bildschirmzeit begrenzen“, Zeiten wählen, „Übernehmen“ |
| Je Wochentag verschieden | dort „Jeden Tag einzeln“ |
| Zeit nachlegen im eigenen Konto | dort „15 Minuten“, „30 Minuten“ oder „1 Stunde“ |
| Zeit nachlegen im Konto des Kindes | Knopf „15 Minuten mehr“ in der Meldung oder Klick auf die Restzeit in der Leiste |
| Nachgelegtes zurücknehmen | Einstellungen → „Kinder“ → „Nachgelegtes zurücknehmen“ |

Jede Änderung verlangt das Passwort eines Verwalterkontos. Die Erlaubnis gilt nur für diese eine Änderung. Es gibt zwei verschiedene Passwortfragen: Die eine erlaubt ausschließlich, höchstens eine Stunde nachzulegen; die andere warnt davor, dass Regeln dauerhaft geändert oder ausgeschaltet werden. Erscheint nach dem Knopf „15 Minuten mehr“ die zweite, sollte die Eingabe abgebrochen werden.

Im Terminal eines Verwalterkontos, unabhängig von der verwendeten Oberfläche:

```sh
rastona kinderzeit                      # Stand aller Kinder
sudo rastona kinderzeit mehr mia 30     # 30 Minuten nachlegen; 0 nimmt Nachgelegtes zurück
sudo rastona kinderzeit aus mia         # Grenze ausschalten, ohne Namen für alle
```

**Ablauf für das Kind.** Die Leiste zeigt die letzte halbe Stunde als Restzeit. Zehn, fünf und eine Minute vor dem Ende erscheint eine Meldung. Nach dem Ende verbleiben 30 Sekunden zum Speichern; danach erscheint das Anmeldebild. Die Programme des Kindes bleiben geöffnet, andere Personen können sich anmelden. Meldet sich das Kind trotz abgelaufener Zeit erneut an, bleibt es dreimal täglich für 60 Sekunden angemeldet, damit ein Elternteil Zeit nachlegen kann. Jede weitere Anmeldung endet nach wenigen Sekunden.

**Was zählt.** Gezählt wird, solange das Konto im Vordergrund angemeldet ist. Abmelden, Benutzerwechsel und Bereitschaft halten die Zählung an, die Bildschirmsperre nicht: Ob eine Sitzung gesperrt ist, meldet sie selbst, und diese Angabe wäre fälschbar. Eine Schlafenszeit gehört zu dem Tag, an dem sie beginnt. Um Mitternacht beginnt ein neues Guthaben; in der letzten halben Stunde davor berücksichtigt die Restzeit bereits den Folgetag, sodass die Warnungen auch dann rechtzeitig erscheinen, wenn dieser keine Zeit vorsieht.

## 3 Umsetzung

Die Durchsetzung übernimmt der Systemdienst `rastona-kinderzeit.service` (`rastona/kinderzeit.py`). Er läuft mit root-Rechten, ausschließlich wenn mindestens eine Grenze eingeschaltet ist, und fragt alle fünf Sekunden `systemd-logind` nach aktiven Sitzungen. Dadurch gilt die Grenze in jeder Oberfläche, auf Textkonsolen und bei SSH-Verbindungen.

Angaben, die ein Konto über seine eigene Sitzung machen kann, werden nicht zum Aussortieren verwendet. Einige Anmeldeprogramme, darunter GDM und LightDM unter Ubuntu, lesen `~/.pam_environment`, bevor die Sitzung bei `systemd-logind` angemeldet wird; Sitzungsklasse und Konsolennummer sind dadurch fälschbar. Gezählt wird daher jede aktive Sitzung unabhängig von ihrer Klasse, ausgenommen Zeitaufträge (`cron`, `at`) und die Benutzerverwaltung von systemd, die am nicht fälschbaren Namen des PAM-Dienstes erkannt werden. Gehört der Bildschirm drei Abfragen lang keiner Sitzung und zeigt er keine leere Textkonsole, zählen auch Sitzungen, die sich als im Hintergrund befindlich ausgeben.

| Fall | Maßnahme |
|---|---|
| grafische Sitzung, Anmeldeprogramm mit Benutzerwechsel (LightDM, SDDM) | Wechsel zum Anmeldebild (`SwitchToGreeter`) |
| Benutzerwechsel nicht möglich (etwa GDM) oder 20 Sekunden lang wirkungslos | Abmelden; ungespeicherte Arbeit geht verloren |
| Textkonsole, SSH | Abmelden |

| Datei | Inhalt | Schreibrecht |
|---|---|---|
| `/etc/rastona/kinderzeit.json` | Regeln | root |
| `/var/lib/rastona-kinderzeit/stand.json` | verbrauchte und nachgelegte Zeit der letzten 14 Tage | root |
| `/run/rastona-kinderzeit/` | aktueller Stand für die Anzeige | root |

Rastona selbst zeigt nur an. Änderungen laufen über `pkexec` und zwei polkit-Aktionen (`auth_admin`, ohne Merken) mit je eigenem Programm und eigener Meldung:

| Aktion | Programm | Umfang |
|---|---|---|
| `io.github.mcullmann.rastona.kinderzeit-mehr` | `/usr/share/rastona/kinderzeit-mehr` | 1 bis 60 Minuten nachlegen |
| `io.github.mcullmann.rastona.kinderzeit` | `/usr/share/rastona/kinderzeit` | Regeln ändern, ausschalten, Nachgelegtes zurücknehmen |

## 4 Schutz vor dem Aussperren

- Konten mit Verwaltungsrechten (Gruppen `sudo`, `wheel`, `admin`, `root`) erhalten nie eine Grenze, auch nicht durch Bearbeiten der Datei von Hand.
- Diese Regel genügt nicht auf Systemen, deren Verwaltung über ein root-Passwort statt über eine Gruppe erfolgt (Debian mit root-Passwort, openSUSE); dort kann auch das einzige persönliche Konto ohne Verwaltungsrechte sein. Eine Grenze gilt deshalb nur, solange ein persönliches Konto ohne Grenze per Passwort nutzbar ist und entweder eines dieser Konten Verwaltungsrechte oder root ein Passwort besitzt. Geprüft wird beim Einschalten und danach im laufenden Dienst mindestens minütlich; entfällt die Voraussetzung, ruhen alle Grenzen.
- Das eigene Konto wird in der Oberfläche nicht zur Begrenzung angeboten, wenn kein Konto mit Verwaltungsrechten besteht.
- Fehlt die Regeldatei oder ist sie beschädigt, gilt keine Grenze.
- Läuft der Dienst nicht, gilt keine Grenze.
- Eine verstellte Uhr verbraucht kein Guthaben anderer Tage.
- Beim Entfernen des Pakets endet der Dienst.

Notausgang, falls Rastona nicht startet (Terminal, Verwalterkonto): `sudo systemctl disable --now rastona-kinderzeit`.

## 5 Umgehungsmöglichkeiten

Die Funktion ist eine Vereinbarung mit technischer Unterstützung und kein Schutz gegen entschlossene Angriffe. Wer den Rechner in Händen hält, kann sie umgehen:

| Weg | Wirkt? | Gegenmittel |
|---|---|---|
| andere Oberfläche im Anmeldebild (etwa Cinnamon) | nein | – |
| Textkonsole, SSH | nein | – |
| gefälschte Sitzungsklasse oder Konsolennummer über `~/.pam_environment` | nein (bis Fassung 0.35.0: ja) | – |
| Sitzungsklasse `none` über `~/.pam_environment` bei neuerem systemd: keine Sitzung bei logind | nicht untersucht | `user_readenv=1` in `/etc/pam.d` entfernen |
| Dienst beenden, Dateien ändern | nein, erfordert Verwaltungsrechte | – |
| Uhrzeit im System ändern | nein, erfordert Verwaltungsrechte | – |
| erneute Anmeldung nach Ablauf | höchstens dreimal 60 Sekunden täglich | – |
| anderes Konto mit bekanntem Passwort, Gastkonto | ja | Passwörter geheim halten, Gastkonto ausschalten |
| Start von USB-Stick | ja | BIOS-Passwort, Start von USB abschalten |
| Rettungsmodus im Startmenü (GRUB) | ja, auf Mint und Ubuntu meist ohne Passwort | GRUB-Passwort |
| Uhr im BIOS verstellen | ja | BIOS-Passwort |
| Mitlesen des Elternpassworts durch ein Programm in der Sitzung des Kindes (unter X11 möglich) | ja | Zeit im eigenen Konto nachlegen |
| Handy, Tablet, Fernseher | nicht erfasst | – |

## 6 Prüfstand

Geprüft in einem Container mit Ubuntu 24.04, systemd, logind und LightDM (GTK-Anmeldebild) auf einem virtuellen Bildschirm: Ablauf in Rastona und in einer Openbox-Sitzung, Rückkehr mit einmaliger Passworteingabe, Nachlegen mit Passwortfrage, Textkonsole, Ablehnung von Verwalterkonten, fehlgeschlagene Eingriffe aus dem Konto des Kindes, Entfernen des Pakets. Für Fassung 0.35.1 zusätzlich: gefälschte Sitzungsklasse und Konsolennummer unter LightDM mit `user_readenv=1`, Ablehnung ohne verbleibendes Eltern- oder Verwalterkonto, Ruhen der Grenzen nach dem Sperren des einzigen Elternkontos, Nachlegen über Knopf und Passwortfrage (die Meldung der zweiten Frage nur über `pkaction`), Kind im Hintergrund bei angemeldetem Elternteil und bei leerer Textkonsole. Rechenregeln, Mitternacht, verstellte Uhr und beschädigte Dateien prüft `test/test_kinderzeit.py`.

Nicht geprüft: Linux Mint mit Cinnamon und Slick-Greeter, SDDM, GDM, Wayland-Sitzungen, SSH, echte Hardware, Bereitschaft, andere Distributionen. Die Angaben zu Rettungsmodus und BIOS beruhen auf der üblichen Funktionsweise und wurden nicht nachgestellt.
