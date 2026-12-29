# Setups: Programme, Fenster und Einstellungen gemeinsam wiederherstellen

Ein Setup ist ein benannter Zustand des Schreibtischs. Es umfasst die geöffneten Programme, deren Inhalt, soweit er sich ermitteln lässt, sowie Lage, Größe und Arbeitsfläche jedes Fensters. Auf Wunsch gehören Einstellungen wie Skin, Leiste oder Lautstärke dazu.

## 1 Bedienung

| Ziel | Weg |
|---|---|
| Stand merken | Win + U, Namen eingeben oder einen Vorschlag anklicken |
| Setup öffnen | Win + U und Ziffer oder Klick auf die Karte; ferner Startmenü, Suche, Leiste, eigene Taste, Automatik |
| Wechsel rückgängig machen | „Zurück“ in der Meldung oder in der Übersicht |
| Stand ersetzen | Stift auf der Karte, „Stand von jetzt übernehmen“; der vorige Stand bleibt einmal aufgehoben |
| Inhalt bearbeiten | Einstellungen, „Setups“ |
| Terminal | `rastona setup NAME`, `rastona setup --merke NAME`, `rastona setup --zurueck`, `rastona setup --liste` |

Beim Merken lässt sich die Auswahl auf die aktuelle Arbeitsfläche beschränken. Ein solches Setup lässt die übrigen Arbeitsflächen unberührt und eignet sich als Profil einer einzelnen Arbeitsfläche; in der Expertenansicht kann es auf der jeweils aktuellen Arbeitsfläche geöffnet werden. Fenster, die in der Leiste liegen, werden nur auf ausdrückliche Wahl aufgenommen.

## 2 Verfahren

**Aufnahme.** Die Oberfläche bestimmt für jedes Programmfenster Arbeitsfläche, Bildschirm, Lage und Zustand. Die Lage wird als benannter Platz (etwa „links“) oder als Anteil der freien Fläche abgelegt und bleibt daher bei abweichender Auflösung verwendbar. Der Inhalt wird je nach Programm auf unterschiedlichem Weg ermittelt:

| Programm | Gemerkter Inhalt | Quelle |
|---|---|---|
| „Terminal“ | Reiter, Aufteilung, Ordner, Server; laufendes `ssh` oder `mosh` ohne angehängten Befehl, Anzeigen wie `htop` | Auskunft des Programms über D-Bus |
| „Dateien“ | Reiter, Aufteilung, Ordner, eingebettete Terminals und Browser | Auskunft des Programms über D-Bus |
| Firefox, Chromium und verwandte Browser | Adressen aller Reiter des Fensters | Sitzungsdatei des Browsers, Zuordnung über den Fenstertitel |
| Remmina, virt-manager, VirtualBox, FreeRDP, VNC-Betrachter | Verbindung oder virtuelle Maschine | Aufruf des Programms, bei Remmina das Verbindungsprofil |
| übrige Programme | geöffnetes Dokument | Aufruf und Liste „zuletzt benutzt“, sofern der Fenstertitel den Dateinamen nennt |

**Herstellung.** Bereits geöffnete Fenster werden zuerst anhand einer Marke, danach anhand ihres Inhalts erkannt und nur verschoben. Fehlende Programme startet Rastona neu und ordnet deren Fenster bis zu 40 Sekunden lang zu. Nicht zugehörige Fenster legt Rastona in die Leiste; Stehenlassen und, in der Expertenansicht, Schließen sind wählbar. Beim Schließen brechen in diesen Fenstern laufende Befehle ohne Rückfrage ab, sofern das Programm nicht selbst nachfragt; „Zurück“ öffnet geschlossene Fenster nicht wieder. Fensterstapel, Paare und die Aufteilung selbstordnender Fenster werden ebenfalls wiederhergestellt. Fehlt ein Bildschirm, erscheinen dessen Fenster auf dem ersten.

**Weitere Bereiche.** Je Setup lassen sich aufnehmen: Skin, Hintergrundbild, Programme in Leiste und Startmenü, „Nicht stören“, Lautstärke und das Ausschalten der KI, in der Expertenansicht zusätzlich Tonausgabe, Nachtlicht, Anordnung der Bildschirme, Namen der Arbeitsflächen, selbstordnende Fenster und Spielmodus. Einem Setup kann ein WLAN zugeordnet werden; bei Verbindung mit diesem Netz bietet eine Meldung das Setup an, ohne es selbsttätig zu öffnen.

**Anmeldung.** Unter „Nach dem Anmelden beginnt Rastona“ stehen ein leerer Schreibtisch (Vorgabe), die zuletzt offene Sitzung und jedes Setup zur Wahl. Die zuletzt offene Sitzung wird nur bei entsprechender Wahl aufgezeichnet, und zwar wenige Sekunden nach jeder Änderung sowie beim Abmelden, Neustarten und Ausschalten über Rastona. Ein leerer Schreibtisch überschreibt sie nur beim regulären Abmelden.

## 3 Datenschutz und Sicherheit

- Setups liegen in `~/.config/rastona/setups.json`, die zuletzt offene Sitzung in `~/.config/rastona/sitzung.json`. „Sichern und übertragen“ erfasst beide nicht, da sie Ordner- und Webadressen enthalten.
- Passwörter werden nicht gespeichert. Aufrufe, die nach Zugangsdaten aussehen, werden vollständig verworfen; aus Webadressen entfernt Rastona Anmeldenamen sowie Abfrageteile mit Schlüsseln oder Sitzungskennungen. Die Erkennung beruht auf Mustern und kann ungewöhnlich benannte Angaben übersehen.
- Dateien, Ordner und Terminals in geöffneten Geheimfächern werden ohne Pfad und Titel aufgenommen; „Dateien“ beginnt an dieser Stelle mit der Startseite, das Terminal im persönlichen Ordner. Solange ein Fach offen ist, entfallen auch die Titel anderer Programme, sofern sie kein Dokument außerhalb des Fachs zeigen.
- Private Browserfenster stehen in keiner Sitzungsdatei und bleiben ohne Adressen und Titel. Titel anderer Programmfenster werden zum Wiedererkennen gespeichert.
- Befehle in einem Terminal werden nicht wiederholt. Ausgenommen sind Anmeldungen auf anderen Rechnern, reine Anzeigen ohne ihre Zusatzangaben, die Rückkehr in eine Sitzung von `tmux` und der Startbefehl, der in einem Arbeitsplatz selbst hinterlegt wurde.
- Programme ohne Eintrag im Startmenü startet Rastona nur, wenn sie ohne Zusatzangaben aufgerufen wurden. Andere, etwa eigene Skripte, nennt die Meldung nach dem Öffnen als fehlend.
- Ein Setup kann die KI ausschalten, ihr jedoch keine Rechte erteilen; auch „Zurück“ schaltet sie nicht wieder ein.

## 4 Grenzen

- Nicht gespeicherte Eingaben, Rollpositionen und laufende Prozesse werden nicht erfasst. Setups ersetzen weder das Speichern noch ein Backup.
- Den Inhalt von Programmen, die ihn weder im Aufruf noch im Fenstertitel nennen, kann Rastona nicht ermitteln; das Programm öffnet sich dann mit seinem gewohnten Anfang.
- Chromium und Firefox schreiben ihre Sitzungsdateien verzögert. Seiten, die erst wenige Sekunden offen sind, können fehlen und lassen sich in den Einstellungen ergänzen.
- Ein Setup mit einem Fenster von VirtualBox kann beim Öffnen die zugehörige virtuelle Maschine starten.
- Server verlangen gegebenenfalls erneut ein Passwort.

## 5 Prüfstand

Geprüft am 27. Dezember 2026 unter Ubuntu 24.04 auf virtuellem Bildschirm mit einem Monitor: Merken, Umräumen, Schließen und Wiederherstellen von „Terminal“ (geteilt), „Dateien“, xterm und Chrome for Testing 159 mit mehreren Reitern und Fenstern, Verteilung auf Arbeitsflächen, Wechsel zwischen zwei Setups mit eigenem Skin, „Zurück“, ein geteiltes Terminal mit einem Server (ohne erreichbare Gegenstelle) und Fortsetzen der letzten Sitzung nach einem Neustart der Sitzung.

Das Lesen der Sitzung von Firefox ist nur mit nachgebildeten Dateien geprüft. Ungeprüft sind mehrere Bildschirme, Remmina, virt-manager, VirtualBox und weitere Fernzugriffe, Browser aus Flatpak und Snap, LibreOffice, das Angebot im WLAN, die Umschaltung der Tonausgabe, der Weg über Abmelden und Anmeldebild sowie echte Hardware.
