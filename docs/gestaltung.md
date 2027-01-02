# Gestaltungssprache und Bewegung

Dieses Dokument beschreibt die Maße und Bewegungsregeln, auf denen alle Skins aufbauen, das Verfahren für gleitende Fenster und den Prüfstand. Skins bestimmen Farbe, Form und Charakter; Abstände, Schriftgrade und Zeitverhalten sind gemeinsam.

## 1. Gemeinsame Maße

| Größe | Zulässige Werte | Fundstelle |
|---|---|---|
| Schriftgrade (Bildpunkte) | 12, 13, 14, 16, 20, 24, 30 | `Schrift.qml`, `Ueberschrift.qml`, `dateien/T.qml` |
| Eckradien | 4, 8, 12, 16; Karten über `Thema.karte`, Kacheln über `Thema.kaertchen` | `Thema.qml`, `dateien/F.qml` |
| Abstände | geradzahlig, überwiegend Vielfache von 4 | je Datei |
| Bewegungskurve | `Thema.kurve` bzw. `F.kurve` (Bézier .35, 0, .15, 1): sanftes Anfahren, langes Ausklingen, kein Überschwingen | `Thema.qml`, `dateien/F.qml` |
| Dauer | Vielfache von `Thema.dauer`, abgeleitet aus dem Tempo des Skins | `skins.tempo` |

Skins ohne Rundungen (`Thema.eckig`, in „Dateien“ `F.flach`) erhalten durchgehend eckige Karten ohne Verläufe und weiche Schatten. Der Skin „Lichtkante“ behält seine Merkmale unverändert.

## 2. Regeln für Bewegung

1. Jede Eingabe wirkt sofort; eine Bewegung zeigt nur den Übergang und hält nie auf.
2. Bewegungen fahren sanft an und klingen aus. Nachfedern und Endlosschleifen entfallen.
3. Jede Bewegung lässt sich unterbrechen und läuft von der erreichten Stelle aus weiter.
4. Nichts verschiebt sich ohne Anlass: Fenster öffnen am zuletzt benutzten Ort, Inhalte brechen während einer Größenänderung nicht um, und eine ruhende Maus löst weder Hervorhebung noch Hinweis aus.
5. „Weniger Bewegung“ (Einstellungen → „Leichter bedienen“) und der Spielmodus setzen alle Dauern auf null.

## 3. Gleitende Fenster

Der Compositor picom kann in Version 10 Fenster ein- und ausblenden, aber nicht bewegen. `rastona/gleiten.py` ergänzt dies:

- **Umlegen.** Das Fenster erhält Lage und Größe unmittelbar. Sichtbar bleibt zunächst ein Standbild, ein Fenster ohne Eingabe, dessen Hintergrund die vorhandene Kopie des Compositors ist (Composite, `NameWindowPixmap`). Es gleitet zum Ziel und vergeht, während das Fenster erscheint. Bilddaten werden nicht zwischen Programm und X-Server übertragen.
- **Öffnen.** Neue Fenster gleiten nicht, sondern erscheinen am Ziel.
- **Schließen.** Openbox legt ein schließendes Fenster unter den Schreibtisch, wo ein Ausblenden unsichtbar bliebe. Das Standbild des vorderen Fensters wird deshalb vorgehalten und gezeigt, sobald dessen Inhalt verschwindet. Die Oberfläche und „Dateien“ zeigen es vor dem Schließen selbst, ohne Lücke.
- **Nebenläufigkeit.** Die Berechnung läuft in einem eigenen Faden mit eigener Verbindung zum X-Server und ruht ohne Bewegung vollständig.

**Lage und Schwerkraft.** Programme mit Qt und LibreOffice beziehen ihre Lage auf den Inhalt (Static Gravity), andere auf den Rahmen. Openbox 3.6.1 übernimmt Koordinaten aus `_NET_MOVERESIZE_WINDOW` ohne Umrechnung, wenn die Nachricht eine andere Schwerkraft nennt als das Fenster; die nächste Lageänderung versetzt es dann um Titelleiste und Rand. `Fenster.setze_eines` nennt deshalb stets die Schwerkraft des Fensters.

**Geöffnete Dateien.** Öffnet ein bereits laufendes Programm eine Datei, ohne sein Fenster zu heben, holt `rastona/vorholen.py` es nach vorn. Maßgeblich ist der Dateiname im Fenstertitel; die Suche endet nach neun Sekunden oder sobald ein anderes Fenster vorn liegt.

## 4. Grenzen

- Vergrößern und Zurücksetzen über die Titelleiste führt Openbox selbst aus; diese Änderung erfolgt bei fremden Programmen ohne Übergang.
- Fremde Programme benachrichtigen Rastona nicht vor dem Schließen. In 2 von 20 Versuchen mit Alt+F4 fehlte das Fenster etwa 30 ms, bevor das Ausblenden begann.
- `textgroesse` vergrößert Oberfläche und Leiste, nicht aber „Dateien“, „Terminal“ und Titelleisten.

## 5. Prüfstand

Geprüft wurde auf virtuellen Bildschirmen (Xvfb, 1366 × 768 und 1600 × 900 Bildpunkte, picom ohne Grafikkarte) unter Ubuntu 24.04.

| Messgröße | 0.96.0 | 0.97.0 |
|---|---|---|
| Startmenü: Tastendruck bis erste sichtbare Änderung (Median, n = 6, zwei Durchgänge) | 53 und 52 ms | 61 und 61 ms |
| Widgets hinter der Uhr | 289 und 250 ms | 293 und 303 ms |
| Zwischenablage | 86 und 81 ms | 93 ms (ein Durchgang) |
| Skinwahl | 101 und 91 ms | 113 ms (ein Durchgang) |
| Rechenzeit in 20 s Ruhe | unter 1 s | unter 1 s |
| Speicherbedarf aller Vorgänge | 606 MB | 623 MB |

Die neue Fassung zeigt die erste Änderung im Mittel rund 10 ms später, also um weniger als die Dauer eines Bildes (16,7 ms). Als Ursache wird das sanfte Anfahren vermutet: Das erste Bild ist noch nahezu durchsichtig. Bei den Widgets schwanken die Werte beider Fassungen zwischen den Durchgängen um bis zu 40 ms; eine Verzögerung ist dort weder belegt noch ausgeschlossen. Menüs verschwinden nicht mehr schlagartig, sondern blenden in etwa 130 ms aus; die Eingabe ist dabei bereits frei.

Zwei unabhängige Prüfungen (Gestaltung; Nutzung ohne Vorkenntnisse), beide durch ein Sprachmodell, fanden nach fünf Durchgängen keine wesentlichen Mängel mehr. Sie ersetzen keine Erprobung mit Menschen.

**Ungeprüft:** Betrieb mit Grafikkarte einschließlich der angestrebten 60 Bilder je Sekunde, ältere Laptops, Linux Mint mit Qt 6.4, mehrere echte Bildschirme sowie „Terminal“, dessen Bausteine in der Testumgebung fehlen.
