# Widgets als eigenes Paket

Die Widgets von Rastona stehen als eigenständiges Programm „Rastona-Widgets“ auch für andere Oberflächen bereit. Dieses Dokument beschreibt, was Rastona mit jenem Repository teilt und wie Änderungen zwischen beiden gelangen.

## 1 Schnitt

Geteilt werden der Zustand und die Darstellung aller Widgets, die dafür nötigen Bausteine der Oberfläche, die Farben der Skins ohne Hintergrundbilder sowie die zugehörigen Tests. `paket/widgets.json` führt jede dieser Dateien mit ihrer SHA-256-Prüfsumme auf. Nicht geteilt wird, was die Widgets in die jeweilige Oberfläche einordnet: in Rastona `shell.py`, dort die Klasse `Wirt`.

Damit die Widgets nicht die gesamte Oberfläche voraussetzen, liegen einige Hilfsfunktionen in zwei kleinen Dateien:

| Datei | Inhalt |
|---|---|
| `rastona/grundlage.py` | Ablageorte, sicheres Schreiben, Textprüfung, Suchpfad, Ränder für Fenster |
| `rastona/vorgaenge.py` | Hilfsprogramme und D-Bus-Aufrufe ohne Wartezeit |

Die bisherigen Module reichen diese Namen weiter; bestehende Aufrufe bleiben gültig. `rastona/kinderzeit.py` ist ausgenommen, da der Dienst als einzelne Datei mit Verwalterrechten läuft.

Rastona bringt die Dateien weiterhin selbst mit und setzt das andere Paket nicht voraus.

## 2 Abgleich

Eine Arbeitskopie von `rastona-widgets` liegt neben der von Rastona. Dann gilt:

```sh
paket/widgets pruefen                     # weicht hier etwas vom übernommenen Stand ab?
paket/widgets bringen ../rastona-widgets  # hier Geändertes dort eintragen
paket/widgets holen ../rastona-widgets    # dort Geändertes übernehmen
```

Eine Datei, die nur auf der Zielseite neuer ist, bleibt unberührt und wird genannt. Bei Änderungen auf beiden Seiten bricht das Werkzeug ab, ohne etwas zu schreiben. `test/test_widgetpaket.py` schlägt fehl, solange eine hier geänderte Datei nicht abgeglichen ist.

## 3 Regeln

1. Eine geteilte Datei setzt nur andere geteilte Dateien voraus.
2. Was ein Widget zusätzlich von der Oberfläche benötigt, ist in beiden Programmen zu ergänzen.
3. Abweichende Beschriftungen unterscheiden sich über `K.allein`; in Rastona ist der Wert nicht gesetzt.
4. Neue geteilte Dateien werden in `gemeinsam.txt` des anderen Repositorys eingetragen und danach geholt.
