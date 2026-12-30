# Website „Rastona“

Statische Seite für die Linux-Oberfläche [Rastona](https://github.com/mcullmann/rastona), ohne Bauschritt und ohne fremde Server. GitHub Pages liefert diesen Zweig unter rastona.de aus (Datei `CNAME`).

- `index.html`: Seite; `desk.js`, `desk.css`, `desk-daten.js`: bedienbarer Nachbau des Schreibtischs. Farben, Maße und Zeichen stammen aus `rastona/daten/skins`.
- `bg/`: Hintergründe aus Rastona; `matrix.webp` und `zeichen.webp` selbst erzeugt; `qr.svg` führt auf rastona.de; `arena.svg` ist die 3D-Szene aus Rastona, verkleinert; `spiel*.webp` und die Vorschaubilder im Ordner Screenshots (`img/p-spieler.webp`) sind selbst aufgenommen in [Red Eclipse](https://www.redeclipse.net/) (© Red Eclipse Team, Karte „Cutec“ © Raiden), zugeschnitten, Lizenz [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/deed.de); `img/`: Bildschirmfotos aus einer Testumgebung mit erfundenen Konten.
- `sym/`: Programmsymbole aus [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) (GPL-3.0) und aus Rastona. Logos gehören ihren Inhabern.
- `font/`: Onest (SIL Open Font License 1.1).

Neun Profile stehen in `PROFILE` (`desk.js`) und `P`/`E` (`index.html`). Der Wechsel zwischen „Arbeit“ und „Freizeit“ bei den Bürohelden zeigt die Setups aus Fassung 0.53 (`docs/setups.md`).

Skins (24, Stand Fassung 0.66): `desk-daten.js` entsteht aus `rastona/daten/skins`, dazu je Skin `bg/ID.svg`, `img/ID.webp`, `img/gross/ID-1.webp` bis `-3.webp` und ein Eintrag in der Liste `S` (`index.html`).

`desk-optionen.js` enthält die Seiten und Namen der Einstellungen, erzeugt aus `rastona/daten/system.json` und `optionen.json`; sie wird erst beim Öffnen der Einstellungen geladen. Die Antworten des KI-Helfers in der Vorführung stehen fest, es ist kein KI-Dienst angebunden.

Testphase: Suchmaschinen sind über die Angabe `noindex` in `index.html` ausgeschlossen. Vor der offiziellen Veröffentlichung diese Zeile entfernen und die Anschrift im Impressum ergänzen.

Lizenz: GPL-3.0-or-later, soweit oben nichts anderes steht.
