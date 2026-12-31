# Leuchttasten

Dieses Dokument beschreibt, wie Rastona die Beleuchtung einer Keychron Q6, Q6 HE oder Q6 Max nutzt, welche Firmware dafür nötig ist und was geprüft wurde.

![Beleuchtung beim Halten von Win, mit Umschalt, mit Strg und bei der Lautstärke](bilder/leuchttasten.png)

*Darstellung aus den Farbwerten, die der Quelltext der Firmware während einer Testsitzung berechnet hat. Kein Foto.*

## 1 Umfang

| Anlass | Anzeige |
|---|---|
| Win wird gehalten | Nur belegte Tasten leuchten. Die Farbe bezeichnet die Gruppe der Aktion, Weiß die Zusatztasten, mit denen weitere Aktionen erreichbar sind. |
| zusätzlich Umschalt, Strg oder Alt | Die Auswahl wechselt sofort. |
| Win + V | Die Ziffern belegter Plätze der Zwischenablage leuchten. |
| Lautstärke oder Helligkeit ändert sich | F1 bis F12 bilden einen Balken; eine einzelne rote Taste bedeutet stumm. |
| Skin wechselt | Die neue Farbe läuft von links nach rechts über die Tastatur. |
| sonst | Farbe des Skins oder wahlweise das an der Tastatur eingestellte Licht |

Angezeigt wird nur, was eine Wirkung hat: Win + 7 bleibt dunkel, solange die Leiste kein siebtes Programm enthält, ebenso Strg-Ziffern ohne Server und Plätze ohne Inhalt. Eigene Tastenbelegungen gelten auch hier. Die Zuordnung von Tasten zu Lämpchen wird aus der Tastatur gelesen und berücksichtigt den Schalter „Mac/Win“ sowie umgelegte Tasten.

| Farbe | Gruppe |
|---|---|
| Blau | Fenster ordnen |
| Türkis | Fenster |
| Lila | Arbeitsflächen |
| Grün | Öffnen |
| Rosa | Leichter bedienen |
| Orange | Aufnehmen |
| Gelb | Ton und Licht |
| Rot | Rechner |

## 2 Bedienung

Einstellungen (Win + I), „Tastatur“, „Leuchttasten“. Der Abschnitt erscheint nur, wenn eine passende Tastatur am Kabel angeschlossen ist. Ab Werk ist die Funktion aus; beim ersten Erkennen weist eine Meldung einmalig darauf hin.

```sh
rastona einstellen licht.an=an          # im Terminal auf dem Rechner mit der Tastatur
rastona einstellen licht.grund=eigen    # außerhalb der Anzeigen das eigene Licht behalten
rastona einstellen licht.an=aus
```

## 3 Voraussetzungen

Unter dem Namen Q6 führt Keychron mehrere technisch verschiedene Tastaturen. Zuerst ist das Modell zu bestimmen (Aufdruck auf der Unterseite oder Kennung am Kabel):

```sh
# im Terminal auf dem Rechner, an dem die Tastatur mit dem Kabel steckt
lsusb -d 3434:
```

| Kennung | Modell | Einzelne Tasten |
|---|---|---|
| `3434:0b60` bis `0b62` | Q6 HE (ANSI, ISO, JIS) | offizielle Firmware ab 1.2.0 |
| `3434:0860`, `0861` | Q6 Max (ANSI, ISO) | offizielle Firmware mit „Per Key RGB“ |
| `3434:0160` bis `0163` | einfache Q6 ohne Funk | nur selbst übersetzte Firmware, Abschnitt 5 |
| `3434:d030` | Funkempfänger „Keychron Link“, keine Tastatur | siehe Abschnitt 3.1 |

Mit älterer Firmware nimmt die Tastatur ab VIA-Protokoll 11 die Farbe des Skins als Ganzes an; darunter weist Rastona auf die fehlende Unterstützung hin.

### 3.1 Kabel erforderlich

Q6 HE und Q6 Max müssen für die Leuchttasten mit dem Kabel verbunden sein, der Schalter an der Tastatur auf „Cable“. Der Empfänger bietet zwar eine Schnittstelle für dieselben Befehle an, im [Quelltext der Firmware](https://github.com/Keychron/qmk_firmware/blob/2025q3/keyboards/keychron/common/wireless/wireless.c) (Commit 57e682c) ist deren Bearbeitung jedoch hinter einem Schalter verborgen, den kein Modell setzt. Eine Korrektur ist [vorgeschlagen](https://github.com/Keychron/qmk_firmware/pull/549), nach letztem bekannten Stand vom Dezember 2026 aber nicht übernommen. Über Bluetooth besteht die Schnittstelle nicht. Tippen über Funk ist davon unberührt; die Tastatur zeigt dann ihr eigenes Licht.

## 4 Firmware der Q6 HE und der Q6 Max

Eine selbst übersetzte Firmware ist hier weder nötig noch vorgesehen. Laut [Downloadseite von Keychron](https://www.keychron.com/pages/firmware-and-json-files-of-the-keychron-qmk-q-he-and-q-he-8k-series-keyboards) enthält die Firmware der Q6 HE seit 1.2.0 (28.05.2025) „Per-key RGB/Mixed RGB lighting effects mode“; für ANSI und ISO ist 1.2.1 (Juni 2025) verzeichnet, für JIS nur 1.1.0. Fassung und Aktualisierung zeigt der [Keychron Launcher](https://launcher.keychron.com/) in Chrome oder Edge bei angestecktem Kabel.

Eine Aktualisierung ist nur erforderlich, wenn Rastona meldet, dass alle Tasten gleich leuchten.

## 5 Firmware der einfachen Q6

> **Nur für die Kennungen `3434:0160` bis `3434:0163`.** Q6 HE und Q6 Max enthalten einen anderen Prozessor (STM32F401 statt STM32L432) und bei der HE eine andere Tastentechnik. Die hier erzeugten Dateien dürfen dort nicht eingespielt werden. Im Startlader melden sich alle diese Modelle gleich (`0483:df11`); das Übertragungsprogramm bemerkt eine Verwechslung daher nicht. Die Kennung ist vor Schritt 5.4 im normalen Betrieb zu prüfen.

Keychron führte auf der [Downloadseite](https://www.keychron.com/pages/firmware-and-json-files-of-the-keychron-qmk-keyboards) (gespeicherter Stand vom 29.12.2026) für die einfache Q6 nur die Firmware 1.5 mit der Datumsangabe „02/09/2023“. Eine Steuerung einzelner Tasten ist dort nicht genannt. Der [öffentliche Quelltext](https://github.com/Keychron/qmk_firmware/tree/2025q3/keyboards/keychron/q6) enthält sie. Ob die Firmware 1.5 das VIA-Protokoll ab Fassung 11 spricht, ließ sich ohne Gerät nicht klären.

Der Vorgang ist freiwillig und wurde an keinem echten Gerät erprobt. Der Weg zurück besteht, weil der Startlader der Tastatur (STM32 DFU) in einem festen Speicher liegt, den eine Firmware nicht überschreibt.

**5.1 Vorbereitung.** Eigene Tastenbelegungen im Keychron Launcher sichern; sie können beim Wechsel verloren gehen. Dort zuerst nachsehen, ob Keychron selbst eine neuere Firmware anbietet; diese ist vorzuziehen. Zusätzlich die offizielle Fassung 1.5 für den Rückweg speichern.

**5.2 Bauart bestimmen** (`lsusb -d 3434:`).

| Kennung | Bauart | Ziel im Quelltext |
|---|---|---|
| `3434:0160` | ANSI | `keychron/q6/ansi` |
| `3434:0161` | ANSI mit Drehknopf | `keychron/q6/ansi_encoder` |
| `3434:0162` | ISO (deutsche Tastatur) | `keychron/q6/iso` |
| `3434:0163` | ISO mit Drehknopf | `keychron/q6/iso_encoder` |

**5.3 Übersetzen.**

```sh
# im Terminal, mit eingerichteter Umgebung von QMK (https://docs.qmk.fm)
git clone --branch 2025q3 --recurse-submodules https://github.com/Keychron/qmk_firmware
cd qmk_firmware
make keychron/q6/iso_encoder:keychron
```

**5.4 Übertragen.** Kabel abziehen, Esc gedrückt halten, Kabel anstecken. Die Tastatur leuchtet dann nicht und meldet sich als `0483:df11`. Gelingt das nicht, liegt ein Taster für denselben Zweck auf der Platine links neben dem Schalter der Leertaste, erreichbar nach Abziehen der Tastenkappe. Zum Tippen ist währenddessen eine zweite Tastatur nötig.

```sh
# im Terminal auf dem Rechner, an dem die Tastatur steckt
sudo apt install dfu-util
lsusb -d 0483:df11
sudo dfu-util -a 0 -d 0483:DF11 -s 0x08000000:leave -D keychron_q6_iso_encoder_keychron.bin
```

**5.5 Rückweg.** Derselbe Ablauf mit der offiziellen Datei.

## 6 Umsetzung

`rastona/leuchttasten.py` spricht die Schnittstelle an, die auch VIA und der Keychron Launcher verwenden (Raw HID, Usage Page FF60, Meldungen zu 32 Byte). Ein eigener Faden führt den Austausch, damit die Oberfläche nie auf die Tastatur wartet; er führt stets nur den letzten Wunsch aus.

Die Lichtart „Per Key RGB“ kennt keine dunklen Tasten, weil sie die Helligkeit je Taste nicht auswertet. Rastona nutzt deshalb „Mix RGB“: Bereich 0 erhält eine Lichtart, die nur bei Tastendruck aufleuchtet, Bereich 1 die Farbe je Taste. Dunkle Tasten liegen in Bereich 0.

Die Anzeige beginnt 140 ms nach dem Drücken von Win. Geläufige Tastenkürzel lösen dadurch kein Aufblitzen aus.

## 7 Sicherheit

- **Freigabe der Schnittstelle 01.** Die Regel `70-rastona-tastatur.rules` gibt der angemeldeten Person die Schnittstelle 01 der genannten Modelle frei; die Schnittstelle 00, über die die Tastatureingaben laufen, bleibt verschlossen. Die Freigabe gilt für jedes Programm dieser Person, nicht nur für Rastona, und entspricht dem Zugriff, den VIA und der Launcher benötigen. Sie umfasst mehr als das Licht: Nach dem Quelltext der Firmware (Commit 57e682c) lassen sich über diese Schnittstelle auch der Zustand der Tasten abfragen sowie Belegung und Makros dauerhaft ändern. Ob die ausgelieferte Firmware dem entspricht, wurde nicht an einem Gerät geprüft. Rastona verwendet diese Befehle nicht.
- **Verzicht auf die Freigabe.** Wer die Leuchttasten nicht nutzt oder den Rechner mit Personen teilt, vor denen Eingaben zu schützen sind, kann die Regel stilllegen. Eine gleichnamige leere Datei unter `/etc` hat Vorrang vor der mitgelieferten und übersteht Aktualisierungen; das Licht lässt sich danach nicht mehr steuern:

  ```sh
  # im Terminal auf dem Rechner mit der Tastatur; danach die Tastatur ab- und wieder anstecken
  sudo touch /etc/udev/rules.d/70-rastona-tastatur.rules
  sudo udevadm control --reload
  ```
- **Kein Schreiben in den festen Speicher durch Rastona.** Alle Änderungen, die Rastona vornimmt, gelten bis zum Abstecken. Der Befehl zum dauerhaften Speichern ist nicht enthalten.
- **Wiederherstellung.** Das zuvor eingestellte Licht wird gelesen, in `~/.cache/rastona/tastaturlicht.json` festgehalten und beim Ausschalten oder Abmelden zurückgeschrieben, nach einem Absturz beim nächsten Start. Wird die Lichtart an der Tastatur geändert, gilt diese Wahl als neuer Stand.
- **Geprüfte Nummern.** Die Firmware prüft Nummern von Lämpchen nur teilweise. Rastona sendet ausschließlich Nummern innerhalb der gemeldeten Anzahl und bricht bei unplausiblen Angaben ab.

## 8 Prüfstand

Stand 30.12.2026, Fassung 0.77.1.

| Gegenstand | Verfahren | Ergebnis |
|---|---|---|
| Protokoll, Farben, Wiederherstellung | Lichtteil und Protokoll aus dem Quelltext von Keychron (Commit 57e682c), für den Rechner übersetzt, Speicherzugriffe überwacht | bestanden; kein Schreibzugriff auf den festen Speicher |
| Dauer | ebenda, 1 ms je Meldung und Richtung angenommen | erstes Bild 25 ms, Welle etwa 0,4 s |
| Zuordnung der Tasten bei der Q6 HE | derselbe Weg mit Belegung und Lämpchen der Q6 HE (ISO) | bestanden; bis 0.77.0 waren die Tasten verschoben, weil die HE 21 statt 20 Spalten hat |
| Bedienung | Testsitzung mit echten Tastendrücken auf virtuellem Bildschirm, daran die Nachbildung statt der Tastatur | bestanden, einschließlich Ab- und Anstecken |
| Firmware der einfachen Q6 | alle vier Bauarten übersetzt | fehlerfrei übersetzt, nicht eingespielt |
| Rechenwege, Schutz, Regel | `test/test_leuchttasten.py` | bestanden |

Nicht geprüft: jede echte Tastatur, die Zugriffsregel an einem echten USB-Gerät, jedes Einspielen von Firmware sowie die Q6 Max mit ihrer eigenen Belegung. Der Lichtteil wurde ohne die Analogtechnik und den Funkteil der Q6 HE übersetzt.

## 9 Grenzen

- Andere Modelle von Keychron sind nicht freigegeben, weil ihre Lichtarten abweichende Nummern tragen können.
- Ist gleichzeitig der Keychron Launcher oder VIA geöffnet, können sich beide Programme gegenseitig überschreiben.
- Die vier Zusatztasten über dem Ziffernblock bleiben dunkel, sofern sie keine von Rastona belegte Taste senden.
