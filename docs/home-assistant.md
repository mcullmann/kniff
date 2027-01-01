# Home Assistant: Widget „Mein Zuhause“

Dieses Dokument beschreibt Umfang, Verbindung, Schutzmaßnahmen und Prüfstand des Widgets „Mein Zuhause“ (ab Fassung 0.81.0). Es bedient Geräte über eine vorhandene Installation von [Home Assistant](https://www.home-assistant.io/) und kann den eigenen Rechner dort auf Wunsch als Gerät anmelden. Eine Erweiterung, ein Add-on oder ein Cloud-Dienst wird nicht benötigt.

![„Mein Zuhause“ mit Beispieldaten: Favoriten, Saugroboter mit Karte, Heizung, Lampe](bilder/zuhause.png)

## 1. Einrichtung

1. Widget „Mein Zuhause“ hinzufügen (Klick auf die Uhr, Stift, „Widget hinzufügen“).
2. „Verbinden“ wählen. Gesucht wird über mDNS (`_home-assistant._tcp`, sofern `avahi-browse` vorhanden ist) sowie unter den üblichen Namen; andernfalls wird die Adresse eingetragen.
3. Auf der Anmeldeseite von Home Assistant im Browser anmelden. Das Widget setzt danach selbsttätig fort.

In der Expertenansicht lässt sich stattdessen ein langlebiges Zugriffstoken eintragen.

## 2. Bedienung

| Handlung | Wirkung |
|---|---|
| Klick auf eine Kachel | schaltet um, startet oder hält an; Geräte ohne eindeutige Hauptfunktion öffnen ihre Regler |
| waagerechtes Ziehen auf einer Kachel | stellt Helligkeit, Öffnung, Stärke oder Lautstärke ein (abschaltbar) |
| Pfeil, Rechtsklick oder langes Drücken | zeigt alle Regler, den Verlauf der letzten 24 Stunden und zugehörige Geräte |
| „Als eigenes Widget“ | legt für das Gerät ein eigenes Widget an |

Schlösser, Alarmanlagen sowie Garagentore, Türen und Tore werden nicht durch einen einfachen Klick auf die Kachel bedient, sondern nur über ihre Regler.

**Kameras.** Sind Kameras vorhanden, führt die Auswahl der Räume zusätzlich den Eintrag „Kameras“. Er zeigt alle Kameras großflächig untereinander oder nebeneinander. Das Schild „Live“ erscheint nur, solange tatsächlich bewegte Bilder eintreffen. Die Option „Kameras mit bewegtem Bild“ schaltet auf Standbilder um und verringert so die Datenmenge.

Ein Klick auf das Bild in der Einzelansicht oder auf das Zeichen in der Bildecke zeigt die Kamera auf dem ganzen Bildschirm. Dort wechseln die Pfeiltasten zur vorigen und nächsten Kamera; Esc oder ein Doppelklick beendet die Ansicht.

Zwei weitere Knöpfe erscheinen nur, wenn die jeweilige Kamera die Funktion anbietet:

| Knopf | Voraussetzung |
|---|---|
| Licht | Am selben Gerät ist eine Lampe angelegt (Entität `light`, ersatzweise ein Schalter für Flut- oder Weißlicht). Statusleuchten und Infrarotlicht zählen nicht dazu |
| Sprechen | Home Assistant ab Fassung 2026.11 meldet für die Kamera `two_way_audio`. Dafür ist dort unter Einstellungen → System → Labs die Funktion „Two-way audio“ einzuschalten. Die Dokumentation zu dieser Fassung nennt Reolink (nur mit dem Protokoll RTSP) und Matter; im Quelltext meldet auch Ring die Funktion |

**Sprechen.** Ein Klick öffnet das Mikrofon, der nächste schließt es wieder und lässt den Ton der Kamera hören. Wird der Knopf gedrückt gehalten, endet das Sprechen mit dem Loslassen. Während des Sprechens ist die Wiedergabe stumm, damit keine Rückkopplung entsteht. Das Mikrofon ist ausschließlich während des Sprechens geöffnet und schließt spätestens nach drei Minuten. Das Gespräch endet durch „Auflegen“, sobald die Kamera nicht mehr angezeigt wird, sowie beim Sperren des Bildschirms in Rastona. Fehlen die nötigen Pakete, bietet das Widget deren Einrichtung an ([Installation](installation.md), Abschnitt 4).

Ohne eigene Auswahl schlägt das Widget je Geräteklasse die wichtigsten Geräte vor und bevorzugt solche, die einem Raum zugeordnet sind. Räume, Namen, Symbole und Übersetzungen der Zustände stammen aus Home Assistant.

| Bereich | Regler |
|---|---|
| Licht | Helligkeit, Farbtemperatur, Farbkreis, Effekte |
| Saugroboter | Start, Pause, Halt, Rückkehr zur Station, Ortung, Fleckreinigung, Saugkraft, Reinigung ausgewählter Räume, Karte, Akku, Fehlermeldung sowie weitere Entitäten desselben Geräts (etwa Wassermenge, Wischmodus, Wartung) |
| Heizung, Klimagerät, Warmwasser, Luftbefeuchter | Sollwert am Drehring oder Bereich, Betriebsart, Voreinstellung, Gebläse |
| Rollläden, Tore, Ventile | auf, zu, Halt, Öffnung, Neigung |
| Medien | Wiedergabe, Titel, Fortschritt, Lautstärke, Quelle, Klang |
| Weitere | Kamera (Livebild, ersatzweise Standbild), Schloss, Alarmanlage, Ventilator, Mähroboter, Szene, Skript, Schalter, Zahl, Auswahl, Text, Timer, Sirene, Wetter, Personen, Messwerte |

**Räume saugen.** Verwendet wird die Aktion `vacuum.clean_area`. Sie setzt eine Integration voraus, die sie unterstützt, und die einmalige Zuordnung der Kartenbereiche zu Räumen in Home Assistant. Fehlt die Zuordnung, weist das Widget darauf hin und öffnet die zuständige Seite. **Karte.** Angezeigt wird eine Bild- oder Kamera-Entität am selben Gerät; stellt die Integration keine bereit, entfällt die Karte. Sie lässt sich in Schritten von 90° drehen.

## 3. Daten des Rechners für Automationen

Die Funktion ist ab Werk ausgeschaltet. „Daten an Home Assistant geben“ in den Einstellungen des Widgets meldet den Rechner über die Integration [Mobile App](https://developers.home-assistant.io/docs/api/native-app-integration/) an. Jeder Fühler ist einzeln abschaltbar.

| Fühler | ab Werk | Bemerkung |
|---|---|---|
| Rechner an | ja | wird beim Beenden der Sitzung und beim Einschlafen auf „aus“ gesetzt |
| Wird gerade benutzt | ja | „aus“ nach fünf Minuten ohne Eingabe |
| Bildschirm gesperrt | ja | |
| Akku, Akku lädt | ja | nur Rechner mit Akku |
| Kamera benutzt, Mikrofon benutzt | ja | nur ob, nicht wodurch |
| Musik oder Film spielt | ja | ohne Titel |
| Spielmodus, Anzahl der Bildschirme | ja | |
| Prozessor, Temperatur, Arbeitsspeicher, Festplatte, letzter Start | nein | Expertenansicht |
| Name des WLAN, Programm im Vordergrund | nein | Expertenansicht; personenbezogen |

Diese Angaben werden an die eingerichtete Installation von Home Assistant übertragen und dort nach deren Regeln gespeichert. Wer dort Zugriff hat, kann sie einsehen.

„Nachrichten von Home Assistant zeigen“ stellt den Rechner als Ziel `notify.mobile_app_…` bereit. Unterstützt werden Titel, Text, Kennung (`tag`), bis zu vier Knöpfe und Verweise mit `http(s)`. Ein Knopf löst in Home Assistant das Ereignis `mobile_app_notification_action` aus. Befehle für Handys (`command_…`) werden nie ausgeführt.

Beispiel einer Automation, die das Licht bei Wiedergabe dimmt (die Kennungen sind anzupassen):

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.laptop_musik_oder_film_spielt
    to: "on"
actions:
  - action: light.turn_on
    target: {entity_id: light.stehlampe}
    data: {brightness_pct: 20}
```

## 4. Verbindung und Schutz

| Maßnahme | Ausführung |
|---|---|
| Anmeldung | OAuth 2 im Browser mit PKCE; das Passwort erhält ausschließlich Home Assistant |
| Ablage des Zugangs | nur im Schlüsselbund des Systems (Secret Service), nie in Dateien oder Ausgaben |
| Unverschlüsselte Verbindung (`http`) | nur zu privaten Adressen und nur in Netzen, in denen sie eingerichtet oder ausdrücklich bestätigt wurde; erkannt wird ein Netz am Fingerabdruck der Hardware-Adresse des Routers, geprüft bei jeder Verbindung |
| Unterwegs | Verwendung der in Home Assistant eingetragenen externen Adresse, sofern sie mit `https` beginnt; Zertifikate werden geprüft |
| Weiterleitungen | werden nicht verfolgt |
| Umfang der Aktionen | nur Bereiche mit eigenen Reglern; Neustart, Shell-Befehle und Verwaltung sind ausgeschlossen |
| Trennen | widerruft den Zugang in Home Assistant und löscht ihn im Schlüsselbund; ein selbst erzeugtes Token ist in Home Assistant zu löschen |

Die Erkennung des Netzes schützt vor versehentlichem Verbinden in fremden Netzen, nicht vor einem Angreifer im eigenen Netz, der die Hardware-Adresse des Routers fälscht. Dagegen hilft nur `https`.

Das Zugriffsrecht entspricht dem des angemeldeten Kontos. Für gemeinsam genutzte Rechner empfiehlt sich ein eigenes Konto ohne Verwaltungsrechte.

## 5. Aufbau

| Datei | Aufgabe |
|---|---|
| `rastona/hausnetz.py` | Adressen, HTTP, WebSocket, Erkennung des Netzes, Suche |
| `rastona/hausdinge.py` | Übersetzung der Zustände in Kacheln und Regler |
| `rastona/hausdienst.py` | eigener Vorgang: Verbindung, Anmeldung, Bilder, Symbole, Meldung des Rechners |
| `rastona/hausrede.py` | eigener Vorgang während eines Gesprächs: Mikrofon, Wiedergabe, WebRTC über GStreamer |
| `rastona/haus.py` | Anbindung an die Oberfläche, Messung am Rechner |
| `rastona/daten/hausfuehler.json` | Fühler des Rechners |
| `rastona/qml/WHaus.qml`, `Haus*.qml` | Darstellung |

Zustände treffen über `subscribe_entities` ohne regelmäßiges Abfragen ein. Kamerabilder werden nur bei sichtbarem Widget geholt. Das Livebild stammt aus der Schnittstelle `camera_proxy_stream` (Folge einzelner JPEG-Bilder) und läuft für höchstens vier Kameras zugleich; die Bilder liegen im Arbeitsspeicher unter `$XDG_RUNTIME_DIR` und werden beim Ende gelöscht. Kann eine Kamera es nicht liefern, bleibt es beim Standbild: alle 4 Sekunden in der Einzelansicht, sonst alle 30 Sekunden. Nach einem Abbruch wird die Verbindung nach 2 bis 60 Sekunden erneut aufgebaut.

Ein Gespräch wird über die WebSocket-Befehle `camera/webrtc/…` vermittelt. Der Ton läuft danach verschlüsselt (DTLS-SRTP) unmittelbar zwischen dem Rechner und der Kamera oder dem Vermittler go2rtc, den Home Assistant mitbringt. Zur Ermittlung der eigenen Adresse wird der STUN-Server angefragt, den Home Assistant vorgibt (ab Werk `stun.home-assistant.io`). Angeboten werden Opus, G.711 µ-law und A-law; die Gegenseite wählt aus.

## 6. Grenzen und Prüfstand

- Liefert eine Kamera ihren Ton in einem anderen Format, als sie ihn annimmt, kann die Wiedergabe beim Sprechen entfallen.
- Gleichzeitiges Sprechen und Hören ist nicht vorgesehen.
- Das Livebild überträgt weder Ton noch hohe Bildraten; bei Kameras ohne eigenen Bilderstrom erzeugt Home Assistant etwa zwei Bilder je Sekunde.
- Beim Einschlafen des Rechners wird „aus“ gemeldet; ob die Nachricht noch rechtzeitig ankommt, ist nicht gewährleistet. Nach einem Absturz oder Netzausfall bleibt „Rechner an“ in Home Assistant auf dem letzten Stand. Automationen sollten den Zustand daher durch eine Zeitbedingung absichern.
- Mit einer zusätzlichen Anmeldeschicht vor Home Assistant (etwa einem vorgeschalteten Anmeldedienst) ist keine Verbindung möglich.

Geprüft (31.12.2026): Home Assistant 2026.12.4 mit der Integration „Demo“ und einem nachgebildeten Saugroboter unter Ubuntu 24.04, einschließlich Anmeldung im Browser, Ausfall und Wiederkehr der Installation, Raumreinigung, Meldung des Rechners und Nachrichten; automatische Tests gegen einen Nachbau (`test/test_haus.py`). Livebild geprüft am 1.1.2027 mit den Kameras der Integration „Demo“ derselben Fassung. Vollbild, Licht und Sprechen geprüft am 1.1.2027 mit derselben Fassung, go2rtc 1.11.0 und einer nachgebildeten RTSP-Kamera mit Rückkanal: Testtöne kamen in beiden Richtungen an, mit GStreamer 1.24 (Ubuntu 24.04) und, ohne Home Assistant, 1.28 (Arch Linux). Die Einrichtung der Pakete über das Widget wurde nicht ausgeführt; die Paketnamen für Fedora und openSUSE sind nicht geprüft. Nicht geprüft: echte Kameras, Saugroboter und andere Geräte im Betrieb, ältere Fassungen von Home Assistant, Zugriff über eine externe Adresse, Rechner mit Akku.
