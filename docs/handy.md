# Handy und Rechner verbinden

Kniff verbindet Android-Handys und iPhones mit dem Rechner. Dieses Dokument beschreibt Bedienung, technische Umsetzung, Sicherheit, Grenzen und Prüfstand.

![Startseite, QR-Code und Meldungen vom iPhone](bilder/handy.png)

## 1 Umfang

| | iPhone | Android |
|---|---|---|
| Fotos, Videos, Dateien, Text in beide Richtungen | ohne App, per QR-Code | ohne App, per QR-Code |
| Meldungen am Rechner lesen | ohne App, über Bluetooth | mit der App „KDE Connect“, über das WLAN |
| Auf Nachrichten antworten | nein | sofern die App auf dem Handy es anbietet |
| Zwischenablage teilen | nur bei geöffneter App „KDE Connect“ | mit „KDE Connect“; neuere Android-Fassungen verlangen dafür einen Tipp auf dem Handy |
| Dateien des Handys durchsuchen | mit Kabel (Fotos) | mit „KDE Connect“ oder Kabel |
| Kopiertes als QR-Code | ja | ja |
| Musik des Handys vom Rechner aus steuern | ohne App, über Bluetooth | mit „KDE Connect“ |
| Akkustand am Rechner | ja, mit Hinweis ab 15 % | ja |
| Einmalcodes mit einem Klick kopieren | ja | nein |
| SMS am Rechner lesen und schreiben | nein | mit „KDE Connect“ |
| Foto mit dem Handy aufnehmen und am Rechner öffnen | nein | mit „KDE Connect“ |

Die Unterschiede beruhen auf Vorgaben von Apple: iOS erlaubt Apps weder das Lesen fremder Mitteilungen noch einen dauerhaften Betrieb im Hintergrund. Auch [KDE Connect für iOS](https://github.com/KDE/kdeconnect-ios) nennt beide Einschränkungen. AirDrop ist nicht offengelegt und wird nicht unterstützt.

## 2 Bedienung

| Vorgang | Weg |
|---|---|
| Fenster öffnen | Startmenü → „Handy“, Einstellungen → „Handy“ oder `kniff handy` |
| Fotos und Dateien schicken | „Code zeigen“, Code mit der Kamera des Handys lesen, Link antippen |
| Dateien für das Handy bereitlegen | in „Dateien“: Rechtsklick → „Weitere“ → „Ans Handy schicken“; oder in das Fenster ziehen |
| Kopiertes als QR-Code | Win + V, dann Q; im Terminal `kniff handy --code`. Unter „Tasten“ lässt sich eine eigene Taste belegen |
| Meldungen vom iPhone | „Ich habe ein iPhone“ → „iPhone koppeln“; am iPhone in den Bluetooth-Einstellungen den Rechner antippen und die Mitteilungen erlauben |
| Meldungen von Android | „Ich habe Android“; das Fenster führt durch Einrichten, App und Koppeln |
| Einzelne Apps vom iPhone stumm schalten | „Ich habe ein iPhone“ → „Welche Apps dürfen sich hier melden?“; die Liste enthält jede App, die sich bereits gemeldet hat |
| Mehrere Dateien auf das Handy laden | auf der Seite im Handy „Alles auf einmal laden“ (ZIP-Datei) |
| Link vom Handy am Rechner öffnen | auf der Seite im Handy als Text schicken, am Rechner „Link öffnen“ |
| Kopiertes, SMS, Foto (Android) | „Mehr“ neben dem verbundenen Handy |
| Etwas klappt nicht | „Fehler suchen“ im Fenster, siehe [Fehlersuche](fehlersuche.md) |
| Kabel | Handy anstecken, entsperren, „Vertrauen“ (iPhone) oder „Dateien übertragen“ (Android) wählen |

Empfangenes liegt im Ordner „Vom Handy“ unter „Downloads“. Mit „Für Experten“ erscheinen zusätzlich die Wahl von Ordner und Netzwerkschnittstelle, die Adresse im Klartext sowie weitere Rechte des verbundenen Handys.

## 3 Umsetzung

**Übertragung ohne App.** Kniff stellt eine Seite im Heimnetz bereit, solange das Fenster den Code zeigt. Der Dienst ist an genau eine private IPv4-Adresse gebunden und nutzt einen Anschluss zwischen 1717 und 1738. Dateien werden zunächst unter einem vorläufigen Namen geschrieben und erst nach vollständigem Empfang umbenannt; vorhandene Dateien werden nicht überschrieben. Beim Schließen der Seite enden auch bereits bestehende Verbindungen; eine laufende Übertragung wird verworfen. Höchstens 32 Verbindungen sind gleichzeitig möglich, solche ohne Schlüssel enden nach 10 Sekunden ohne Daten und weichen bei Bedarf neuen. Die Aufnahmezeit bleibt erhalten, sofern das Handy sie mitteilt.

**KDE Connect.** Die Verbindung hält der Dienst `kdeconnectd`. Kniff richtet ihn auf Knopfdruck aus den Quellen der Distribution ein und bedient ihn über D-Bus. Der Dienst startet danach in jeder Oberfläche beim Anmelden, auch neben Kniff; abschalten lässt er sich unter „Autostart“.

**Meldungen vom iPhone.** Kniff nutzt den [Apple Notification Center Service](https://developer.apple.com/library/archive/documentation/CoreBluetooth/Reference/AppleNotificationCenterServiceSpecification/Appendix/Appendix.html) (ANCS), über den auch Uhren anderer Hersteller Mitteilungen erhalten. Der Rechner macht sich über Bluetooth Low Energy bemerkbar, das iPhone stellt die Verbindung her. Entfernt man eine Mitteilung am iPhone, verschwindet sie auch am Rechner. Bricht die Verbindung ab, bleiben Nachrichten ohne Knöpfe lesbar; ein Anruf wird entfernt, weil sein Zustand dann unbekannt ist. Mitteilungen, die beim Verbinden bereits vorlagen, und lautlose erscheinen nur in der Liste, nicht als Einblendung. Die Funktion ist ab Werk ausgeschaltet.

**Einmalcodes.** Enthält eine Mitteilung ein Schlüsselwort wie „Code“, „TAN“ oder „PIN“ und eine Zahl aus vier bis acht Ziffern, erhält sie einen Knopf zum Kopieren. Geldbeträge, Uhrzeiten, Daten und Telefonnummern scheiden aus. Der Code wird wie ein Passwort gekennzeichnet und erscheint deshalb nicht im Verlauf der Zwischenablage.

**Musik auf dem iPhone.** Grundlage ist der [Apple Media Service](https://developer.apple.com/library/archive/documentation/CoreBluetooth/Reference/AppleMediaService_Reference/Specification/Specification.html) (AMS), der wie ANCS über die bestehende Bluetooth-Verbindung läuft. Kniff meldet den laufenden Titel als Spieler nach der Schnittstelle MPRIS an. Medientasten, Musik-Widget und andere Programme steuern ihn dadurch ohne weitere Anpassung. Der Ton verbleibt am iPhone. Spielt gleichzeitig ein Programm am Rechner, wirken die Medientasten auf den laufenden Spieler, bei Gleichstand auf den des Rechners. Die Funktion lässt sich einzeln abschalten.

**Alles auf einmal laden.** Die ZIP-Datei entsteht während des Sendens und belegt am Rechner keinen Platz. Ihre Größe ist vorher nicht bekannt, das Handy zeigt daher keinen Fortschritt in Prozent.

**QR-Codes.** Kniff erzeugt sie selbst (ISO/IEC 18004, Fehlerkorrektur M, bis 666 Bytes). Längere Texte lassen sich über die Seite im Heimnetz übergeben.

## 4 Sicherheit

- Die Übertragung per QR-Code ist **unverschlüsselt** (HTTP). Ein Zertifikat, dem Handys ohne Warnung vertrauen, ist für einen Rechner im Heimnetz nicht erhältlich. Schutz bietet ein zufälliger Schlüssel von 128 Bit in der Adresse, der bei jedem Öffnen wechselt. In einem fremden oder offenen WLAN können Dritte mitlesen; dort ist das Kabel oder KDE Connect vorzuziehen.
- KDE Connect verschlüsselt mit TLS. Beim Koppeln zeigen beide Geräte denselben Code.
- Kniff stellt vor dem Koppeln ein, dass KDE Connect Inhalte, die ein Passwortverwalter als geheim kennzeichnet, nicht an das Handy sendet. Eine selbst getroffene Wahl bleibt bestehen.
- Ein gekoppeltes Handy darf ab Werk Maus und Tastatur des Rechners steuern. Das lässt sich unter „Mehr“ abschalten.
- Einen vom Handy geschickten Link öffnet der Rechner nur auf Knopfdruck und nur, wenn er mit `http` oder `https` beginnt.
- Mitteilungen vom iPhone können Einmalcodes enthalten. Bei gesperrtem Bildschirm blendet Kniff sie nicht ein.

**Firewall.** Kniff ändert sie nur auf ausdrücklichen Knopfdruck und nach Eingabe des Passworts. Geöffnet werden die Anschlüsse 1714 bis 1764 (TCP und UDP) für die privaten Adressbereiche 192.168.0.0/16, 10.0.0.0/8 und 172.16.0.0/12. Diese Bereiche verwenden auch fremde Netze, etwa in Cafés und Hotels: Die Freigabe gilt daher **in jedem privaten Netz**, nicht nur im eigenen. Die Seite hinter dem QR-Code ist auch dort nur bei geöffnetem Fenster und nur mit Schlüssel erreichbar; KDE Connect bleibt dagegen dauerhaft sichtbar, verlangt aber eine Kopplung. In fremden Netzen empfiehlt es sich, die Freigabe über „Firewall wieder schließen“ zurückzunehmen. Unterstützt werden ufw und firewalld. Scheitert eine Regel, nimmt das Skript die in diesem Lauf gesetzten zurück; Regeln, die vorher bestanden, bleiben erhalten. Zurücknehmen, vor dem Entfernen von Kniff empfohlen:

```sh
sudo /usr/share/kniff/handy-firewall zu
```

## 5 Freigaben im Netz

Eine Portfreigabe aus dem Internet (Portweiterleitung am Router) ist **in keinem Fall** erforderlich und sollte nicht eingerichtet werden. Befinden sich Handy und Rechner im selben Netz und reicht der Router Verbindungen zwischen den Geräten durch, ist am Router nichts einzustellen; maßgeblich ist dann allein die Firewall des Rechners (Abschnitt 4).

Eine Ausnahme im Router oder in der Netz-Firewall ist nur nötig, wenn beide Geräte in getrennten Netzen (VLANs) liegen:

| Funktion | Richtung | Protokoll und Zielanschluss |
|---|---|---|
| Seite hinter dem QR-Code | Handy → Rechner | TCP 1717–1738 |
| KDE Connect: Ankündigung | beide Richtungen | UDP 1716 |
| KDE Connect: Verbindung und Dateien | beide Richtungen | TCP 1716–1764 |
| Meldungen vom iPhone | – | keine, Bluetooth |
| Kopiertes als QR-Code, Kabel | – | keine |

- **Seite hinter dem QR-Code.** Alle Verbindungen gehen vom Handy aus; Antworten lässt eine zustandsbehaftete Firewall ohne eigene Regel durch. Kniff verwendet den ersten freien Anschluss, in der Regel 1717. Besitzt der Rechner mehrere Adressen, muss der Code die vom Handy erreichbare enthalten („Für Experten“ bietet die Auswahl).
- **KDE Connect.** Wer eine Ankündigung über UDP empfängt, baut die TCP-Verbindung zum Absender auf; bei Dateien stellt der Sender einen Anschluss ab 1739 bereit. Deshalb sind beide Richtungen nötig. Der Rundruf zum Auffinden verlässt das eigene Netz nicht: Zwischen getrennten Netzen ist die Adresse des Rechners in der App von Hand einzutragen. Das Projekt selbst nennt pauschal [1714–1764 für TCP und UDP](https://userbase.kde.org/KDEConnect); diesen Bereich verwendet auch die Freigabe von Kniff.
- **Eng fassen.** Die Regel sollte nur die Adressen des Handys und des Rechners betreffen. Dafür benötigen beide feste Adressen (DHCP-Reservierung); am Handy ist für dieses WLAN eine gleichbleibende, nicht wechselnde MAC-Adresse einzustellen.
- **Gäste-WLAN und Geräteisolation.** Gäste-WLANs und die Einstellung „Client-Isolation“ (auch „AP-Isolation“) unterbinden Verbindungen zwischen Geräten bereits im Zugangspunkt oder Switch, auch innerhalb eines Netzes. Am einfachsten ist es, beide Geräte in ein WLAN ohne Isolation zu nehmen.

**Ausnahme bei bestehender Isolation.** In einem Netz mit Geräteisolation wurde am 27.12.2026 beobachtet, dass Regeln allein für TCP 1717–1738 (IPv4) **nicht genügten**. Erfolgreich war die Übertragung mit zwei Regeln auf Ebene der MAC-Adressen (Handy → Rechner und Rechner → Handy, alle Anschlüsse). Die Ursache ist nicht belegt. In Betracht kommen zwei Eigenschaften solcher Filter:

1. Ohne freigegebenes ARP (EtherType 0x0806) kann keines der Geräte die Hardware-Adresse des anderen ermitteln; eine TCP-Verbindung kommt dann nicht zustande, auch wenn ihre Anschlüsse erlaubt sind.
2. Filter in Switches und Zugangspunkten arbeiten häufig zustandslos. Die Antworten des Rechners (Quellanschluss 1717–1738) benötigen dann eine eigene Regel.

Eine enge Freigabe müsste demnach ARP in beide Richtungen, TCP mit Zielanschluss 1717–1738 zum Rechner und TCP mit Quellanschluss 1717–1738 zum Handy umfassen. Diese Kombination ist nicht erprobt. Regeln nach MAC-Adresse gelten für sämtliche Anschlüsse und sind entsprechend weiter gefasst. Ist der Rechner gleichzeitig über Kabel und WLAN im selben Netz, besitzt er zwei MAC-Adressen; die Regel muss die tatsächlich verwendete nennen. Die Fehlersuche (Abschnitt „Handy“) unterscheidet die Fälle anhand der Nachbartabelle.

Im Fenster steht die Kurzfassung unter „Muss ich am Router etwas freigeben?“, mit „Für Experten“ samt Adresse und Anschlüssen zum Kopieren.

## 6 Prüfstand

| Gegenstand | Stand |
|---|---|
| Übertragung per QR-Code, echtes iPhone | am 27.12.2026 aus der Praxis als erfolgreich gemeldet (Rechner am Kabel, Anschluss 1717, Netz mit Geräteisolation und Ausnahme nach MAC-Adresse); iOS-Fassung nicht festgehalten |
| Übertragung per QR-Code | geprüft mit Chromium in der Größe eines Handys: mehrere Dateien, Text, Herunterladen; dazu Abbruch, volle Platte, unzulässige Namen und Zugriffe ohne Schlüssel |
| QR-Codes | mit zbar in allen Größen gelesen, auch vom Bildschirmfoto |
| KDE Connect | geprüft gegen den echten Dienst 23.08.5 (Ubuntu 24.04) mit einer zweiten Instanz als Gegenstelle: Finden, Koppeln, gleicher Code, Dateien in beide Richtungen, Rechte |
| Meldungen vom iPhone | geprüft gegen ein nachgebautes BlueZ mit nachgebautem iPhone; am 27.12.2026 zusätzlich aus der Praxis über echtes Bluetooth als funktionierend gemeldet, Gerät und iOS-Fassung sind nicht festgehalten |
| Akkustand, Einmalcodes, stumme Apps, Musik vom iPhone | geprüft gegen das nachgebaute iPhone einschließlich abgeschnittener Titel und Abbruch der Verbindung; mit echtem iPhone **nicht geprüft** |
| ZIP-Datei | mit Python und `unzip` geöffnet; auf einem Handy **nicht geprüft** |
| Kopiertes, SMS und Foto über KDE Connect | Aufrufe am Dienst 23.08.5 abgelesen, Foto gegen einen nachgebauten Dienst geprüft; mit echtem Android-Handy **nicht geprüft** |
| Paketnamen | Alpine, Arch, Fedora, Void und Debian/Ubuntu nachgesehen; openSUSE nicht geprüft |
| Firewall-Regeln | ufw nimmt sie an, zeigt sie und nimmt sie zurück; firewalld nimmt sie an; Rücknahme bei Fehlern mit nachgebautem firewalld geprüft; Wirkung auf den Netzverkehr nicht geprüft |
| Verbindung zwischen getrennten Netzen (VLANs) | Anschlüsse und Richtungen am Quelltext von Kniff und KDE Connect abgelesen; nicht in einem solchen Netz geprüft |
| Echtes Android-Handy, Kabel | **nicht geprüft** |

Beim iPhone ist offen, ob jedes Modell den Rechner zuverlässig in seiner Bluetooth-Liste zeigt und ob es ihn zusätzlich als Tonausgabe anbietet.
