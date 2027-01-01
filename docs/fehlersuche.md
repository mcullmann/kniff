# Fehlersuche

Die Fehlersuche ermittelt für dreizehn Funktionen, aus welchem Grund sie nicht arbeiten, und nennt die nächsten Schritte in Alltagssprache. Wer die Technik kennt, erhält stattdessen die zugehörigen Angaben, etwa die nötigen Netzwerkanschlüsse. Dieses Dokument beschreibt Bedienung, Verfahren, Grenzen und Prüfstand.

![Übersicht, Test mit dem Handy und Ergebnis](bilder/fehlersuche.png)

## 1 Bedienung

| Vorgang | Weg |
|---|---|
| Fenster öffnen | Startmenü → „Fehlersuche“, Einstellungen → „Über diesen Rechner“, im Fenster „Handy“ über „Fehler suchen“ oder `rastona fehlersuche` |
| Im Terminal prüfen | `rastona fehlersuche THEMA --text`, zum Beispiel `rastona fehlersuche ton mikrofon --text` |
| Bestimmten Rechner prüfen | `rastona fehlersuche server --adresse name@rechner`, `rastona fehlersuche laufwerk --adresse nas.local` |
| Netzwerkanschlüsse anzeigen | `rastona fehlersuche ports` |
| Alle Themen | `rastona fehlersuche hilfe` |

Oben steht der wahrscheinlichste Grund, darunter folgen Hinweise auf Umstände, die nur ein Mensch beurteilen kann, und die Punkte, die in Ordnung sind. „Angaben für Experten“ enthält Adressen, Anschlüsse und Voraussetzungen zum Kopieren. Der Aufruf im Terminal endet mit dem Rückgabewert 1, sofern ein Fehler gefunden wurde.

## 2 Geprüfte Umstände

| Thema | Umstände |
|---|---|
| Handy, QR-Code | kein Netz, keine Adresse vom Router, Gäste-WLAN, VPN, Kabel und WLAN zugleich, Firewall des Rechners, belegte Anschlüsse, Schreibrecht, freier Platz; dazu der Test mit dem Handy (Abschnitt 3) |
| Handy, iPhone | Bluetooth fehlt, gesperrt, aus oder zu alt; Dienst; Rastona nicht aktiv; Funktion aus; nicht gekoppelt, nicht verbunden, keine Erlaubnis für Mitteilungen; „Nicht stören“; stumme Apps |
| Handy, Android | KDE Connect fehlt oder antwortet nicht, Anschluss von anderem Programm belegt, kein Handy in Sicht, nicht gekoppelt, nicht erreichbar, Meldungen abgeschaltet |
| Anderer Rechner | wie Android; zusätzlich: Gegenstelle meldet sich, nimmt aber keine Verbindung an (Firewall, meist Windows), Zwischenablage abgeschaltet |
| Handy, Kabel | kein Gerät am USB, Handy lädt nur, fehlendes Vertrauen, fehlende Bausteine, gesperrtes Handy |
| Internet | Funk aus, keine Verbindung, keine Adresse, kein Router, Router ohne Internet, Namensauflösung, Anmeldeseite des WLANs, Proxy (antwortet nicht, verlangt eine Anmeldung, sperrt, ohne Internet), VPN, falsche Uhrzeit |
| Ton und Mikrofon | Dienst, kein Gerät, stumm, zu leise, Ausgabe über den Bildschirm |
| Bluetooth | wie iPhone; dazu je Gerät Verbindung, Sperre und Akkustand |
| Drucker | Drucksystem, keine Drucker, angehalten, wartende Aufträge, kein Standard, Suche im Netz |
| Netzlaufwerke | Name unbekannt, keine Antwort, angebotene Verfahren (SMB, SFTP, NFS, WebDAV, FTP) |
| Diktieren | abgewählt oder ausgeschaltet, Mikrofon, Spracherkennung nicht geladen, Arbeitsspeicher, Platz |
| Bildschirm aufnehmen | Bausteine, Platz, Mitschnitt des Tons, Kamera |
| Windows-Programme | Prozessor, Wine, 32-Bit-Teil, Platz |
| Server | Name unbekannt, abgelehnt, keine Antwort; Adresse und Anschluss löst `ssh -G` auf |
| Backup | nicht eingerichtet, Ziel nicht angeschlossen, letzter Fehler, Alter der Sicherung |
| KI-Helfer | Stufe, Helfer, Abschottung, freigegebene Ordner, Internet |
| Rastona selbst | fehlende Bausteine, falsches Python, freier Platz |

## 3 Test mit dem Handy

Rastona zeigt einen QR-Code wie im Fenster „Handy“ und stellt fest, wie weit das Handy gelangt. Jede Stufe hat eine eigene Ursache:

| Beobachtung am Rechner | Bedeutung |
|---|---|
| Seite mit gültigem Schlüssel abgerufen | Netz in Ordnung |
| Verbindung beginnt mit einem TLS-Gruß (0x16 0x03) | Browser verlangt `https` |
| Abruf mit unbekanntem Schlüssel | alte Seite oder alter Code |
| TCP-Verbindung ohne Abruf | VPN, Filter oder Privat-Relay am Handy |
| nur ein neuer Eintrag in der Nachbartabelle (ARP) | Handy im selben Netz, Verbindung wird unterwegs gefiltert |
| nichts | anderes Netz, mobile Daten oder Geräteisolation |

Die vorletzte Stufe beruht darauf, dass Linux jedes Gerät einträgt, das nach der Hardware-Adresse des Rechners fragt, auch wenn alle weiteren Pakete verworfen werden. Fragt im selben Zeitraum ein anderes Gerät, ist die Zuordnung falsch; das Ergebnis ist deshalb als Vermutung formuliert. War das Handy bereits eingetragen, bleibt der Eintrag unbemerkt. Genauer ist in beiden Fällen die Eingabe der Adresse des Handys: Sie wird mit den eigenen Netzen verglichen und einmal angesprochen (Ping).

## 4 Netzwerkanschlüsse aller Funktionen

„Herein“ bedeutet, dass der Rechner Verbindungen annimmt. Innerhalb von Rastona trifft das allein auf „Handy“ zu; hinzu kommt die Gerätesuche von RustDesk, solange der Zugriff über die [Fernhilfe](fernhilfe.md) erlaubt ist. Eine Freigabe aus dem Internet benötigt keine Funktion.

| Funktion | Richtung | Anschlüsse | Erläuterung |
|---|---|---|---|
| Handy | herein | TCP 1717–1738 | Handy → Rechner, nur solange der QR-Code zu sehen ist. Aus dem Internet nie nötig |
| Handy | beide Richtungen | UDP 1716, TCP 1716–1764 | KDE Connect (Android, weitere Rechner), nur im Heimnetz |
| Internet | hinaus | TCP 443, TCP 80 | Webseiten, Updates, Wetter, Kalender, Programme laden |
| Internet | hinaus | UDP und TCP 53 | Namen auflösen (DNS), meist nur bis zum Router |
| Internet | hinaus | UDP 123 | Uhr stellen (NTP) |
| Internet | hinaus | TCP 8123 | Widget „Mein Zuhause“ zu Home Assistant im Heimnetz, oder der Anschluss aus dessen Adresse |
| Server | hinaus | TCP 22 | SSH, oder der Anschluss, der beim Server eingetragen ist |
| Netzlaufwerke | hinaus | TCP 445 | Windows-Freigaben und NAS (SMB) |
| Netzlaufwerke | hinaus | TCP 22, 2049, 21, 443 | SFTP, NFS, FTP, WebDAV |
| Drucker | hinaus | TCP 631, 9100, 515 | Drucker im Netz (IPP, JetDirect, LPD), je nach Modell |
| Drucker | beide Richtungen | UDP 5353 | Drucker finden (mDNS), nur im selben Netz |
| Backup | hinaus | TCP 22 oder 443 | nur bei einem Backup auf einem Server oder im Internet; mit USB-Platte nichts |
| KI-Helfer | hinaus | TCP 443 | der gewählte KI-Dienst |
| Diktieren | hinaus | TCP 443 | nur einmal, um die Spracherkennung zu laden |
| Windows-Programme | hinaus | TCP 443, TCP 80 | nur, um Wine zu holen; einzelne Programme und Spiele brauchen eigene Anschlüsse |

## 5 Umsetzung und Datenschutz

- Jede Prüfung liest nur. Änderungen erfolgen erst durch einen Knopf; Befehle mit Verwaltungsrechten werden angezeigt und nicht ausgeführt.
- Die Prüfung des Internets ruft `http://example.org` ohne weitere Angaben auf und öffnet eine Verbindung zu 9.9.9.9 (TCP 53). `example.org` ist nach [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) für Beispiele vorbehalten. Die KI-Prüfung öffnet zusätzlich eine Verbindung zu `example.org` (TCP 443). Ist ein Proxy eingetragen (in den Einstellungen oder als `https_proxy`), laufen beide Aufrufe über ihn. Eine automatische Einrichtung (PAC) wird nur ausgewertet, wenn das System das unterstützt; SOCKS wird nicht geprüft. KI-Helfer und Programme im Terminal beachten nur `https_proxy`, nicht die Einstellungen; darauf weist die KI-Prüfung hin. Übrige Prüfungen verlassen den Rechner nur zu den Servern und Netzlaufwerken, die geprüft werden sollen.
- Regeln (`regeln_…`) sind von der Abfrage des Systems (`suche_…`) getrennt und dadurch ohne Geräte prüfbar.

## 6 Prüfstand

| Gegenstand | Stand |
|---|---|
| Regeln aller Themen | automatisch geprüft (`test/test_fehlersuche.py`) |
| Test mit dem Handy | in zwei getrennten Netzwerk-Namensräumen geprüft: freie Verbindung, `https`, gefilterte Anschlüsse, unterbrochene Verbindung |
| Fenster | auf virtuellem Bildschirm unter Ubuntu 24.04 |
| Echte Handys, Drucker, Tongeräte, Bluetooth-Geräte, Anmeldeseiten öffentlicher WLANs | **nicht geprüft** |
