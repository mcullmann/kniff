# Handy und Rechner verbinden

Rastona verbindet Android-Handys, iPhones und weitere Rechner (Linux, Windows) mit dem eigenen. Dieses Dokument beschreibt Bedienung, technische Umsetzung, Sicherheit, Grenzen und Prüfstand.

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
| Bildschirm des Handys am Rechner zeigen | über das WLAN, nur ansehen | mit Kabel, auch bedienen |
| Handy als Webcam und Mikrofon | nein | mit Kabel; Kamera ab Android 12, Mikrofon ab Android 11 |

Die Unterschiede beruhen auf Vorgaben von Apple: iOS erlaubt Apps weder das Lesen fremder Mitteilungen noch einen dauerhaften Betrieb im Hintergrund. Auch [KDE Connect für iOS](https://github.com/KDE/kdeconnect-ios) nennt beide Einschränkungen. AirDrop ist nicht offengelegt und wird nicht unterstützt.

## 2 Bedienung

| Vorgang | Weg |
|---|---|
| Fenster öffnen | Startmenü → „Handy“, Einstellungen → „Handy“ oder `rastona handy` |
| Fotos und Dateien schicken | „Code zeigen“, Code mit der Kamera des Handys lesen, Link antippen |
| Dateien für das Handy bereitlegen | in „Dateien“: Rechtsklick → „Weitere“ → „Ans Handy schicken“; oder in das Fenster ziehen |
| Kopiertes als QR-Code | Win + V, dann Q; im Terminal `rastona handy --code`. Unter „Tasten“ lässt sich eine eigene Taste belegen |
| Meldungen vom iPhone | „Ich habe ein iPhone“ → „iPhone koppeln“; am iPhone in den Bluetooth-Einstellungen den Rechner antippen und die Mitteilungen erlauben |
| Meldungen von Android | „Ich habe Android“; das Fenster führt durch Einrichten, App und Koppeln |
| Einzelne Apps vom iPhone stumm schalten | „Ich habe ein iPhone“ → „Welche Apps dürfen sich hier melden?“; die Liste enthält jede App, die sich bereits gemeldet hat |
| Mehrere Dateien auf das Handy laden | auf der Seite im Handy „Alles auf einmal laden“ (ZIP-Datei) |
| Link vom Handy am Rechner öffnen | auf der Seite im Handy als Text schicken, am Rechner „Link öffnen“ |
| Kopiertes, SMS, Foto (Android) | „Mehr“ neben dem verbundenen Handy |
| Bildschirm zeigen | „Bildschirm zeigen“ → „Android“ oder „iPhone“, den Schritten folgen; auch `rastona handy --schirm` |
| Webcam und Mikrofon | „Als Webcam und Mikrofon nutzen“ → „Webcam starten“; im Programm für den Videoanruf „Handy-Kamera“ und „Handy-Mikrofon“ wählen; auch `rastona handy --webcam` |
| Etwas klappt nicht | „Fehler suchen“ im Fenster, siehe [Fehlersuche](fehlersuche.md) |
| Zwischenablage mit einem anderen Rechner teilen | „Rechner verbinden“ auf beiden Geräten; unter Windows das Programm „KDE Connect“ |
| Kabel | Handy anstecken, entsperren, „Vertrauen“ (iPhone) oder „Dateien übertragen“ (Android) wählen |

Empfangenes liegt im Ordner „Vom Handy“ unter „Downloads“. Mit „Für Experten“ erscheinen zusätzlich die Wahl von Ordner und Netzwerkschnittstelle, die Adresse im Klartext sowie weitere Rechte des verbundenen Handys.

## 3 Umsetzung

**Übertragung ohne App.** Rastona stellt eine Seite im Heimnetz bereit, solange das Fenster den Code zeigt. Der Dienst ist an genau eine private IPv4-Adresse gebunden und nutzt einen Anschluss zwischen 1717 und 1738. Dateien werden zunächst unter einem vorläufigen Namen geschrieben und erst nach vollständigem Empfang umbenannt; vorhandene Dateien werden nicht überschrieben. Beim Schließen der Seite enden auch bereits bestehende Verbindungen; eine laufende Übertragung wird verworfen. Höchstens 32 Verbindungen sind gleichzeitig möglich, solche ohne Schlüssel enden nach 10 Sekunden ohne Daten und weichen bei Bedarf neuen. Die Aufnahmezeit bleibt erhalten, sofern das Handy sie mitteilt.

**KDE Connect.** Die Verbindung hält der Dienst `kdeconnectd`. Rastona richtet ihn auf Knopfdruck aus den Quellen der Distribution ein und bedient ihn über D-Bus. Der Dienst startet danach in jeder Oberfläche beim Anmelden, auch neben Rastona; abschalten lässt er sich unter „Autostart“.

**Verbindung halten.** `kdeconnectd` macht sich beim Start und bei erkannten Netzwechseln durch einen Rundruf bemerkbar (UDP 1716 an 255.255.255.255). Wer ihn empfängt, baut die TCP-Verbindung auf. Geht der Rundruf verloren, bleibt die Verbindung aus. Rastona (`verbindung.py`) ergänzt das um vier Maßnahmen, solange mindestens ein Gerät gekoppelt ist:

1. *Erneuter Ruf* nach dem Aufwachen und nach einem Adresswechsel (2, 10 und 30 Sekunden danach), bei fehlenden Geräten in wachsenden Abständen (30 Sekunden bis 15 Minuten; alle 30 Sekunden, solange die letzte Kopie keine zwei Minuten alt ist) sowie bei Stillstand. Als Stillstand gilt eine Verbindung, auf der das System mindestens fünfmal vergeblich wiederholt gesendet hat (`/proc/net/tcp`). Text, der in den zwei Minuten davor kopiert wurde, wird danach erneut gesendet, sofern das selbsttätige Teilen für dieses Gerät nicht abgeschaltet und der Text nicht aus der Liste gelöscht wurde.
2. *Gezielter Ruf* an die zuletzt bekannte Adresse jedes gekoppelten Geräts, da manche WLANs Rundrufe verwerfen. Die Adressen stehen in `~/.cache/rastona/geraete.json`; in die Geräteliste von KDE Connect (`customDevices`) trägt Rastona sie nur für die Dauer des Rufs ein. Adressen aus Rundrufen gelten nur, wenn sie zu einem direkt angeschlossenen Netz gehören, da sich der Absender fälschen lässt.
3. *Antwort auf Rundrufe* gekoppelter Geräte, zu denen keine Verbindung besteht. Die Windows-Firewall lässt nach einem eigenen Rundruf [für drei Sekunden gezielte Antworten](https://learn.microsoft.com/en-us/windows/win32/api/netfw/nf-netfw-inetfwpolicy2-get_unicastresponsestomulticastbroadcastdisabled) zu, sofern das nicht abgeschaltet ist. Windows baut die Verbindung daraufhin selbst auf; eingehende Verbindungen müssen dafür nicht erlaubt sein.
4. *Neustart des Dienstes*, wenn er abgestürzt ist (höchstens dreimal je Stunde) oder auf drei Anfragen nicht antwortet. Unterbleibt, wenn KDE Connect unter „Autostart“ abgeschaltet ist.

Mit „Für Experten“ lässt sich das unter „Handy“ abschalten. Die dritte Maßnahme setzt voraus, dass Windows nach dem Start von Rastona ruft. Zuverlässig ist daher nur eine Freigabe in der Windows-Firewall (Abschnitt 4).

**Zwischenablage.** Zwischen zwei Rechnern läuft der Abgleich von Text in beide Richtungen selbsttätig; Bilder werden nicht übertragen. Als geheim gekennzeichnete Inhalte sendet der eigene Rechner nicht; ob die Gegenstelle ebenso verfährt, hängt von deren Einstellung ab. Einem gekoppelten Rechner entzieht Rastona beim ersten Verbinden das Recht, Maus und Tastatur zu steuern; unter „Mehr“ lässt es sich erteilen.

Android erlaubt das Lesen der Zwischenablage seit Fassung 10 [nur der sichtbaren App und der Tastatur](https://developer.android.com/about/versions/10/privacy/changes). Vom Handy zum Rechner ist deshalb ein Tipp auf „Zwischenablage senden“ nötig. Das KDE-Projekt beschreibt eine [Umgehung über das Systemprotokoll](https://userbase.kde.org/KDEConnect). Sie erlaubt der App, das Protokoll **aller** Apps zu lesen, und verlangt eingeschaltetes USB-Debugging. Am Rechner, mit angeschlossenem Handy:

```sh
adb -d shell pm grant org.kde.kdeconnect_tp android.permission.READ_LOGS
adb -d shell appops set org.kde.kdeconnect_tp SYSTEM_ALERT_WINDOW allow
adb -d shell am force-stop org.kde.kdeconnect_tp
```

Rastona führt diese Befehle nicht selbst aus; sie sind nicht erprobt.

**Bildschirm und Kamera von Android.** Grundlage ist [scrcpy](https://github.com/Genymobile/scrcpy), das über die Android-Schnittstelle `adb` Bild, Ton und Eingaben überträgt. Ubuntu 24.04 und Linux Mint 22 liefern Fassung 1.25; Ton gibt es erst ab 2.0, die Kamera erst ab 2.2. Rastona verwendet deshalb die Fassung der Distribution nur ab 2.2 und lädt sonst auf Knopfdruck die offizielle Fassung 5.2 (18 MB, nur x86_64) nach `~/.local/share/rastona/scrcpy`. Die SHA-256-Prüfsumme steht im Programm. Ein vorhandenes `adb` hat Vorrang vor dem mitgelieferten.

Ein Begleitprozess (`handybild.py`) überwacht die Übertragung, übersetzt Fehlermeldungen und räumt am Ende auf. Bild und Webcam bleiben bestehen, wenn das Fenster „Handy“ geschlossen wird; sie enden mit dem Fenster von scrcpy. Den Dienst von `adb` beendet Rastona nur, wenn es ihn selbst gestartet hat.

**Webcam.** scrcpy schreibt das Kamerabild in eine virtuelle Kamera des Kernelmoduls `v4l2loopback`. Die Kernel 6.8, 6.14 und 6.17 von Ubuntu 24.04, die auch Linux Mint 22 verwendet, enthalten das Modul bereits, mit der Signatur des Kernels; Secure Boot steht dort nicht entgegen. Andere Distributionen erhalten es als Paket. Rastona legt beim Vorbereiten `/etc/modprobe.d/rastona-handykamera.conf` und `/etc/modules-load.d/rastona-handykamera.conf` an, damit die Kamera nach jedem Start vorhanden ist. Bestehende Angaben zu `v4l2loopback`, etwa von OBS, bleiben unverändert. Programme zeigen die „Handy-Kamera“ erst, wenn die Webcam läuft (`exclusive_caps=1`). Zurücknehmen:

```sh
sudo /usr/share/rastona/handybild-holen weg
```

**Mikrofon.** Rastona legt für die Dauer der Übertragung einen stummen Ausgang und eine daraus gespeiste Aufnahmequelle „Handy-Mikrofon“ an (PipeWire oder PulseAudio, `pactl`) und leitet den Ton von scrcpy dorthin um.

**Secure Boot bei selbst gebautem Modul.** Meldet „Vorbereiten“, dass der Rechner die Kamera nicht zulässt, wurde das Modul auf dem Rechner gebaut und trägt einen Schlüssel, den die Firmware nicht kennt. Der folgende Befehl meldet ihn an. Er fragt nach einem Passwort, das nur für den nächsten Start gilt; Ziffern sind zu empfehlen, da dort die amerikanische Tastaturbelegung wirkt. Im Terminal am Rechner:

```sh
sudo mokutil --import "$(ls /var/lib/shim-signed/mok/MOK.der /var/lib/dkms/mok.pub 2>/dev/null | head -n 1)"
```

Nach dem Neustart erscheint eine blaue Seite: „Enroll MOK“, „Continue“, „Yes“, Passwort eingeben, „Reboot“. Dieser Weg ist nicht erprobt.

**Bildschirm vom iPhone.** iOS überträgt den Bildschirm über AirPlay („Bildschirmsynchronisierung“). Als Gegenstelle dient [UxPlay](https://github.com/FDH2/UxPlay) aus den Quellen der Distribution. Arch bietet es dort nicht an, openSUSE wurde nicht nachgesehen. Rastona verlangt einen vierstelligen Code, der bei jedem Start neu entsteht und im Fenster steht. Eine Bedienung vom Rechner aus sieht AirPlay nicht vor. Die Kamera des iPhones ist auf diesem Weg nicht nutzbar.

**Meldungen vom iPhone.** Rastona nutzt den [Apple Notification Center Service](https://developer.apple.com/library/archive/documentation/CoreBluetooth/Reference/AppleNotificationCenterServiceSpecification/Appendix/Appendix.html) (ANCS), über den auch Uhren anderer Hersteller Mitteilungen erhalten. Der Rechner macht sich über Bluetooth Low Energy bemerkbar, das iPhone stellt die Verbindung her. Entfernt man eine Mitteilung am iPhone, verschwindet sie auch am Rechner. Bricht die Verbindung ab, bleiben Nachrichten ohne Knöpfe lesbar; ein Anruf wird entfernt, weil sein Zustand dann unbekannt ist. Mitteilungen, die beim Verbinden bereits vorlagen, und lautlose erscheinen nur in der Liste, nicht als Einblendung. Die Funktion ist ab Werk ausgeschaltet.

**Einmalcodes.** Enthält eine Mitteilung ein Schlüsselwort wie „Code“, „TAN“ oder „PIN“ und eine Zahl aus vier bis acht Ziffern, erhält sie einen Knopf zum Kopieren. Geldbeträge, Uhrzeiten, Daten und Telefonnummern scheiden aus. Der Code wird wie ein Passwort gekennzeichnet und erscheint deshalb nicht im Verlauf der Zwischenablage.

**Musik auf dem iPhone.** Grundlage ist der [Apple Media Service](https://developer.apple.com/library/archive/documentation/CoreBluetooth/Reference/AppleMediaService_Reference/Specification/Specification.html) (AMS), der wie ANCS über die bestehende Bluetooth-Verbindung läuft. Rastona meldet den laufenden Titel als Spieler nach der Schnittstelle MPRIS an. Medientasten, Musik-Widget und andere Programme steuern ihn dadurch ohne weitere Anpassung. Der Ton verbleibt am iPhone. Spielt gleichzeitig ein Programm am Rechner, wirken die Medientasten auf den laufenden Spieler, bei Gleichstand auf den des Rechners. Die Funktion lässt sich einzeln abschalten.

**Alles auf einmal laden.** Die ZIP-Datei entsteht während des Sendens und belegt am Rechner keinen Platz. Ihre Größe ist vorher nicht bekannt, das Handy zeigt daher keinen Fortschritt in Prozent.

**QR-Codes.** Rastona erzeugt sie selbst (ISO/IEC 18004, Fehlerkorrektur M, bis 666 Bytes). Längere Texte lassen sich über die Seite im Heimnetz übergeben.

## 4 Sicherheit

- Die Übertragung per QR-Code ist **unverschlüsselt** (HTTP). Ein Zertifikat, dem Handys ohne Warnung vertrauen, ist für einen Rechner im Heimnetz nicht erhältlich. Schutz bietet ein zufälliger Schlüssel von 128 Bit in der Adresse, der bei jedem Öffnen wechselt. In einem fremden oder offenen WLAN können Dritte mitlesen; dort ist das Kabel oder KDE Connect vorzuziehen.
- KDE Connect verschlüsselt mit TLS. Beim Koppeln zeigen beide Geräte denselben Code.
- Rastona stellt vor dem Koppeln ein, dass KDE Connect Inhalte, die ein Passwortverwalter als geheim kennzeichnet, nicht an das Handy sendet. Eine selbst getroffene Wahl bleibt bestehen.
- Ein gemerkter Rundruf enthält nur Name, Art und Kennung des Geräts. Er ist nicht fälschungssicher und löst daher höchstens alle zehn Sekunden einen erneuten Ruf aus; über das Vertrauen entscheidet allein die Kopplung mit Zertifikat.
- Ein gekoppeltes Handy darf ab Werk Maus und Tastatur des Rechners steuern. Das lässt sich unter „Mehr“ abschalten.
- Einen vom Handy geschickten Link öffnet der Rechner nur auf Knopfdruck und nur, wenn er mit `http` oder `https` beginnt.
- Mitteilungen vom iPhone können Einmalcodes enthalten. Bei gesperrtem Bildschirm blendet Rastona sie nicht ein.

- USB-Debugging erlaubt einem Rechner am Kabel, das Handy zu bedienen, Apps einzurichten und Daten zu lesen. Das Handy fragt bei jedem neuen Rechner nach. Die Erlaubnis sollte nur dem eigenen Rechner gelten; nicht mehr benötigt, lässt sich USB-Debugging abschalten.
- Solange die Webcam läuft, zeigt ein Fenster das übertragene Bild. Es gibt keine Kameraübertragung ohne sichtbares Fenster.
- Die Regel `70-rastona-handy.rules` erlaubt der angemeldeten Person den Zugriff auf Geräte mit eingeschaltetem USB-Debugging (Schnittstelle ff/42/01).
- Der Empfang vom iPhone läuft nur, solange das Fenster „Handy“ offen ist, und nur mit Code. Den Code liest UxPlay aus einer Datei, auf die nur das eigene Konto Zugriff hat; in der Befehlszeile, die andere Konten lesen können, steht er nicht.
- Wird der Begleitprozess gewaltsam beendet, endet auch scrcpy und damit die Kamera.

**Firewall.** Rastona ändert sie nur auf ausdrücklichen Knopfdruck und nach Eingabe des Passworts. Geöffnet werden die Anschlüsse 1714 bis 1764 (TCP und UDP) ausschließlich für die privaten IPv4-Netze, mit denen der Rechner in diesem Augenblick über WLAN oder Kabel verbunden ist, etwa 192.168.178.0/24. In einem weiteren Netz ist die Freigabe erneut zu erteilen. Netze werden nur an ihrem Adressbereich unterschieden: Verwendet ein fremdes Netz denselben Bereich wie das eigene, gilt die Freigabe auch dort. Die Seite hinter dem QR-Code ist nur bei geöffnetem Fenster und nur mit Schlüssel erreichbar; KDE Connect bleibt dagegen dauerhaft sichtbar, verlangt aber eine Kopplung. Bis Fassung 0.81.0 galt die Freigabe in jedem privaten Netz. Eine solche Freigabe bleibt nach der Aktualisierung bestehen, bis sie im Fenster über „Nur für dieses Netz“ eingegrenzt oder über „Firewall wieder schließen“ zurückgenommen wird. Unterstützt werden ufw und firewalld. Scheitert eine Regel, nimmt das Skript die in diesem Lauf gesetzten zurück; Regeln, die vorher bestanden, bleiben erhalten. Zurücknehmen, vor dem Entfernen von Rastona empfohlen:

```sh
sudo /usr/share/rastona/handy-firewall zu
```

**Windows-Firewall.** Meldet sich ein Gerät, nimmt aber keine Verbindung an, nennt das Fenster es beim Namen. Unter Windows genügt in der Regel das Netzwerkprofil „Privat“ und die Freigabe von „KDE Connect“ für private Netze. Gleichwertig in der PowerShell als Administrator:

```powershell
New-NetFirewallRule -DisplayName 'KDE Connect TCP' -Direction Inbound -Protocol TCP -LocalPort 1714-1764 -Profile Private -RemoteAddress LocalSubnet -Action Allow
New-NetFirewallRule -DisplayName 'KDE Connect UDP' -Direction Inbound -Protocol UDP -LocalPort 1714-1764 -Profile Private -RemoteAddress LocalSubnet -Action Allow
```

## 5 Freigaben im Netz

Eine Portfreigabe aus dem Internet (Portweiterleitung am Router) ist **in keinem Fall** erforderlich und sollte nicht eingerichtet werden. Befinden sich Handy und Rechner im selben Netz und reicht der Router Verbindungen zwischen den Geräten durch, ist am Router nichts einzustellen; maßgeblich ist dann allein die Firewall des Rechners (Abschnitt 4).

Eine Ausnahme im Router oder in der Netz-Firewall ist nur nötig, wenn beide Geräte in getrennten Netzen (VLANs) liegen:

| Funktion | Richtung | Protokoll und Zielanschluss |
|---|---|---|
| Seite hinter dem QR-Code | Handy → Rechner | TCP 1717–1738 |
| KDE Connect: Ankündigung | beide Richtungen | UDP 1716 |
| KDE Connect: Verbindung und Dateien | beide Richtungen | TCP 1716–1764 |
| Bildschirm vom iPhone (AirPlay) | iPhone → Rechner | TCP und UDP 1740–1742, dazu mDNS (UDP 5353); über Netzgrenzen hinweg nicht vorgesehen |
| Bildschirm und Webcam von Android | – | keine, USB-Kabel |
| Meldungen vom iPhone | – | keine, Bluetooth |
| Kopiertes als QR-Code, Kabel | – | keine |

- **Seite hinter dem QR-Code.** Alle Verbindungen gehen vom Handy aus; Antworten lässt eine zustandsbehaftete Firewall ohne eigene Regel durch. Rastona verwendet den ersten freien Anschluss, in der Regel 1717. Besitzt der Rechner mehrere Adressen, muss der Code die vom Handy erreichbare enthalten („Für Experten“ bietet die Auswahl).
- **KDE Connect.** Wer eine Ankündigung über UDP empfängt, baut die TCP-Verbindung zum Absender auf; bei Dateien stellt der Sender einen Anschluss ab 1739 bereit. Deshalb sind beide Richtungen nötig. Der Rundruf zum Auffinden verlässt das eigene Netz nicht: Zwischen getrennten Netzen ist die Adresse des Rechners in der App von Hand einzutragen. Das Projekt selbst nennt pauschal [1714–1764 für TCP und UDP](https://userbase.kde.org/KDEConnect); diesen Bereich verwendet auch die Freigabe von Rastona.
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
| Zwei Rechner, Verbindung halten | geprüft mit zwei Instanzen von `kdeconnectd` 23.08.5 in getrennten Netzwerk-Namensräumen, ohne NetworkManager. Ohne Rastona kam nach neuer Adresse (60 s), nach 200 s Schlaf (90 s) und bei gesperrter Firewall der Gegenstelle nichts an. Mit Rastona auf nur einer der beiden Seiten kam Kopiertes nach neuer Adresse in 10 s an, nach Schlaf der Gegenstelle spätestens 32 s nach dem Aufwachen und bei gesperrter Firewall der Gegenstelle nach deren Start; ein abgestürzter Dienst wurde ersetzt. Der Schlaf wurde durch Anhalten des Dienstes und Trennen der Leitung nachgestellt |
| Echtes Windows, neuere Fassungen von KDE Connect | **nicht geprüft**; die Firewall von Windows wurde mit Linux-Regeln nachgestellt |
| Meldungen vom iPhone | geprüft gegen ein nachgebautes BlueZ mit nachgebautem iPhone; am 27.12.2026 zusätzlich aus der Praxis über echtes Bluetooth als funktionierend gemeldet, Gerät und iOS-Fassung sind nicht festgehalten |
| Akkustand, Einmalcodes, stumme Apps, Musik vom iPhone | geprüft gegen das nachgebaute iPhone einschließlich abgeschnittener Titel und Abbruch der Verbindung; mit echtem iPhone **nicht geprüft** |
| ZIP-Datei | mit Python und `unzip` geöffnet; auf einem Handy **nicht geprüft** |
| Kopiertes, SMS und Foto über KDE Connect | Aufrufe am Dienst 23.08.5 abgelesen, Foto gegen einen nachgebauten Dienst geprüft; mit echtem Android-Handy **nicht geprüft** |
| Paketnamen | Alpine, Arch, Fedora, Void und Debian/Ubuntu nachgesehen; openSUSE nicht geprüft |
| Firewall-Regeln | ufw nimmt sie an, zeigt sie und nimmt sie zurück; firewalld nimmt sie an; Rücknahme bei Fehlern mit nachgebautem firewalld geprüft; Wirkung auf den Netzverkehr nicht geprüft |
| Verbindung zwischen getrennten Netzen (VLANs) | Anschlüsse und Richtungen am Quelltext von Rastona und KDE Connect abgelesen; nicht in einem solchen Netz geprüft |
| Bildschirm und Webcam von Android | geprüft mit scrcpy 5.2 gegen ein nachgebautes Handy (`adb` und Gegenstelle nachgestellt): Bild, Ton im „Handy-Mikrofon“ (PipeWire 1.0.5), Beenden, Aufräumen, Fehlermeldungen |
| Virtuelle Kamera | Modul in den Kernelpaketen 6.8.0-107, 6.14.0-37 und 6.17.0-42 nachgesehen, Signatur an 6.17.0-42 abgelesen; Start mit Secure Boot und das Bild in einem Programm für Videoanrufe sind **nicht geprüft** |
| Bildschirm vom iPhone | UxPlay 1.68 startet, meldet sich im Netz und verlangt einen Code; mit echtem iPhone **nicht geprüft** |
| Echtes Android-Handy, Kabel | **nicht geprüft** |

Beim iPhone ist offen, ob jedes Modell den Rechner zuverlässig in seiner Bluetooth-Liste zeigt und ob es ihn zusätzlich als Tonausgabe anbietet.
