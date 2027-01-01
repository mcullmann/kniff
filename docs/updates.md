# Aktualisierung mit dem System

Verfahren, mit dem neue Fassungen von Rastona zusammen mit den Updates der Distribution eintreffen, Sicherheitsannahmen, Grenzen und Prüfstand.

> **Stand:** Die Paketquelle ist vorbereitet, aber noch nicht geöffnet. Solange dem Paket der öffentliche Schlüssel `paket/paketquelle.asc` fehlt, bieten Assistent und Einstellungen die Wahl nicht an, und neue Fassungen richtet weiterhin `installieren` ein.

## 1 Kurzfassung

Rastona trägt bei der Einrichtung eine eigene Paketquelle in die Paketverwaltung ein. Danach erscheint jede neue Fassung in der Aktualisierungsverwaltung des Systems (unter Linux Mint „Aktualisierungsverwaltung“) und wird mit allen anderen Updates eingespielt. Ein eigener Hintergrunddienst entfällt. Ob Updates von selbst oder erst nach Zustimmung kommen, bestimmt weiterhin das System.

| Distribution | Aktualisierung mit dem System |
|---|---|
| Linux Mint, Ubuntu, Debian und Verwandte | ja, `apt` |
| Fedora und Verwandte | ja, `dnf` |
| Arch und Verwandte | ja, `pacman` |
| openSUSE | vorgesehen, ungeprüft |
| Void, Alpine | nein; dort das Skript [`installieren`](einrichten.md) erneut ausführen |

Wer Rastona vor Einführung der Paketquelle eingerichtet hat, führt `installieren` einmal erneut aus oder installiert die neue `.deb`-Datei. Die frühere Auswahl der Funktionen bleibt dabei erhalten.

## 2 Bedienung

**Ein- und ausschalten.** Einstellungen (Win + I) → „Updates und Programme“ → „Rastona gleich mit aktualisieren“. Das System verlangt das Passwort. Im Assistenten der Einrichtung heißt die Wahl „Automatisch aktuell bleiben“ (Kennung `updates`). Im Terminal des Rechners:

```sh
sudo /usr/share/rastona/paketquelle aus
sudo /usr/share/rastona/paketquelle an
```

Ein ausdrückliches Ausschalten merkt sich Rastona auch für spätere Einrichtungen.

**Neue Fassung im laufenden Betrieb.** Nach dem Einspielen läuft bis zum Neustart der Oberfläche die bisherige Fassung weiter. Rastona vergleicht minütlich die installierte mit der laufenden Fassung und meldet einmal „Rastona ist neu“ mit dem Knopf „Neu starten“. Geöffnete Fenster bleiben dabei bestehen. Ab- und Anmelden hat dieselbe Wirkung.

**Übersicht der Neuerungen.** Beim ersten Start nach einer Aktualisierung zeigt eine Karte am Bildschirmrand, was seit der zuletzt angesehenen Fassung hinzugekommen ist, höchstens vier Einträge. Sie übernimmt den Tastaturfokus nicht und bleibt stehen, bis sie jemand schließt. Alle Einträge zeigt die Liste „Neu in Rastona“ (Startmenü oder `rastona tue neues`). Abschalten lässt sich die Karte unter Einstellungen → „Updates und Programme“ → „Nach einem Update zeigen, was neu ist“. Neue Konten und Fassungen ohne Eintrag lösen keine Karte aus. War zuvor eine Fassung ohne diese Funktion eingerichtet, erscheinen die vier neuesten Einträge.

Die Einträge stehen in [`rastona/daten/neues.json`](../rastona/daten/neues.json), der neueste zuerst:

| Feld | Inhalt |
|---|---|
| `fassung` | Fassung, mit der die Neuerung erscheint; nicht höher als `paket/fassung` |
| `name`, `kurz` | Bezeichnung (höchstens 40 Zeichen) und ein Satz zum Nutzen (höchstens 18 Wörter) |
| `bild` | Zeichen aus `rastona/bilder.py` |
| `lang` | ein bis drei Zeilen (je höchstens 20 Wörter), die angeben, was genau neu ist; `{t:aktion}` steht für die belegten Tasten |
| `tun` | wahlweise: Ziel des Hauptknopfs, siehe unten |
| `widgets` | wahlweise: Arten aus `widgets.json`; jede erhält eine Zeile mit „Widget zeigen“ oder „Hinzufügen“ |
| `anleitung` | wahlweise: Kennung aus `anleitungen.json` für den Knopf „Schritt für Schritt“ |
| `funktion` | wahlweise: Kennung aus `funktionen.txt`; wurde die Funktion abgewählt, entfällt der Eintrag |

„Zeig mal“ öffnet zu jedem Eintrag zunächst eine eigene Seite (`NeuesMehr.qml`), die aus `lang` hervorgeht. Ihre Knöpfe führen zu der einzelnen Stelle und heben sie hervor; ein Verweis auf eine ganze Oberfläche wie `zeit` oder `skins` genügt nicht und wird von `test/test_neues.py` abgelehnt. Zulässige Werte von `tun`:

| Wert | Wirkung |
|---|---|
| `einstellungen:SEITE:OPTION` | öffnet die Seite, rollt zur Option und rahmt sie etwa acht Sekunden ein; eine leere Option öffnet nur die Seite |
| `kurs:neu`, `kurs:netz`, `kurs:ki`, `kurs:erfolge`, `kurs:anleitungen` | öffnet „Erste Schritte“ an dieser Stelle |
| `skin:KENNUNG` | öffnet die Auswahl der Skins und rahmt diesen ein |
| `widgets:verwalten` | öffnet die Verwaltung der Widgets |
| Aktion wie `sprache` | führt sie aus |
| Liste | Argumente des Befehls `rastona` |

Ein Widget wird dort gezeigt, wo es liegt (hinter der Uhr, auf dem Schreibtisch oder am Rand), und bis zu zwölf Sekunden eingerahmt. Wer von der Karte aus nur einen Eintrag ansieht, findet die übrigen danach weiterhin auf der Karte; erst die vollständige Liste oder „Alles klar“ gilt als angesehen.

**Abgewählte Funktionen.** Die Pakete der Quelle enthalten stets den vollen Umfang. Die Auswahl der Einrichtung liegt deshalb außerhalb des Pakets in `/etc/rastona/abgewaehlt` und `/etc/rastona/diktatmodell` und übersteht jede Aktualisierung. Einträge abgewählter Programme verdeckt ein gleichnamiger Eintrag in `/usr/local/share/applications`. Pakete abgewählter Funktionen sind nur Empfehlungen und werden bei einer Aktualisierung nicht nachgeholt.

## 3 Änderungen am System

| System | Eintrag | Schlüssel |
|---|---|---|
| Debian-Familie | `/etc/apt/sources.list.d/rastona.list` | `/etc/apt/keyrings/rastona.asc`, gilt nur für diese Quelle (`signed-by`). `/etc/apt/preferences.d/rastona` lässt aus ihr nur das Paket `rastona` zu |
| Fedora | `/etc/yum.repos.d/rastona.repo` | `/etc/pki/rpm-gpg/RPM-GPG-KEY-rastona` und Schlüsselbund von `rpm` |
| openSUSE | `/etc/zypp/repos.d/rastona.repo` | wie Fedora |
| Arch | `/etc/pacman.d/rastona.conf`, dazu eine Zeile `Include` in `/etc/pacman.conf` | Schlüsselbund von `pacman`, örtlich bestätigt |

Beim Entfernen von Rastona verschwinden diese Einträge. Wird auf Fedora oder openSUSE ohne `installieren --zurueck` entfernt, verbleibt der öffentliche Schlüssel im Schlüsselbund von `rpm`.

## 4 Veröffentlichung

Jede Änderung von `paket/fassung` auf dem Zweig `main` startet den Ablauf [`.github/workflows/paketquelle.yml`](../.github/workflows/paketquelle.yml):

1. Das Paket wird auf Ubuntu 24.04 gebaut und eingerichtet, danach laufen `rastona pruefen` und die Tests. Schlägt etwas fehl, wird nichts veröffentlicht.
2. [`paket/paketquelle-bauen`](../paket/paketquelle-bauen) erzeugt die Pakete und Verzeichnisse für alle Paketverwaltungen und unterschreibt sie.
3. Frühere Fassungen aus dem Zweig `pakete` werden nur übernommen, wenn sie im Verzeichnis `bestand.asc` stehen. Dieses muss mit demselben geheimen Schlüssel unterschrieben sein, die Prüfsumme muss stimmen, und keine Fassung darf höher sein als `paket/fassung`. Alles Übrige entfällt mit einer Warnung im Protokoll. Verweise (Symlinks) werden nie übernommen.
4. Das Ergebnis ersetzt den Zweig `pakete`. Er enthält die letzten drei Fassungen und keine Vorgeschichte, damit das Repository nicht mit jeder Fassung wächst. Ausgeliefert wird er über `raw.githubusercontent.com`.

## 5 Sicherheit

**Unterschrift.** Die Paketverwaltung nimmt ein Paket nur an, wenn es (Fedora, openSUSE, Arch) oder das Verzeichnis mit seiner Prüfsumme (Debian-Familie) mit dem Schlüssel „Rastona Paketquelle“ unterschrieben ist (RSA, 4096 Bit). Der öffentliche Teil liegt dem Paket bei. Veränderungen auf dem Transportweg oder auf dem ausliefernden Server fallen dadurch auf.

**Geheimer Schlüssel.** Er entsteht mit [`paket/schluessel-anlegen`](../paket/schluessel-anlegen) auf dem Rechner des Eigentümers und liegt als `RASTONA_SCHLUESSEL` in der GitHub-Umgebung `paketquelle`. Diese Umgebung ist auf den Zweig `main` zu beschränken (Settings → Environments → `paketquelle` → Deployment branches and tags). Ein gewöhnliches Geheimnis des Repositorys genügt nicht, da es jeder Arbeitsablauf aus jedem Zweig lesen kann. Eine Freigabe je Fassung ist nicht vorgesehen. Der Schlüssel steht weder im Repository noch in Protokollen und wird nur dem Schritt übergeben, der unterschreibt. Fremde Bausteine des Arbeitsablaufs sind auf einen festen Commit festgelegt.

**Verbleibende Risiken.** Wer in den Zweig `main` schreiben darf, kann eine Fassung veröffentlichen, die auf allen Rechnern mit dieser Quelle mit Verwaltungsrechten eingerichtet wird. Der Schutz des GitHub-Kontos (Zwei-Faktor-Anmeldung) und des Zweigs `main` ist daher wesentlich. Wer nur andere Zweige beschreiben kann, erreicht den Schlüssel nicht, sofern die Umgebung wie beschrieben beschränkt ist. Auf Fedora, openSUSE und Arch prüft die Paketverwaltung die Unterschrift jedes Pakets, nicht die der Verzeichnisse. Unterschriften der Verzeichnisse liegen bereit (`repomd.xml.asc`, `rastona.db.sig`), werden aber nicht verlangt: Der Zwischenspeicher der Auslieferung kann Verzeichnis und Unterschrift einige Minuten lang aus verschiedenen Fassungen liefern, und `pacman` bräche dann jede Aktualisierung des Systems ab. Auf diesen Systemen gilt der Schlüssel außerdem für alle Pakete, nicht nur für Rastona. Auf allen Systemen könnte ein Angreifer mit Kontrolle über die Auslieferung Updates zurückhalten, indem er einen alten, gültig unterschriebenen Stand ausliefert; auch das Verzeichnis für `apt` trägt kein Ablaufdatum. Eine ältere Fassung wird dadurch nicht eingerichtet.

**Wechsel des Schlüssels.** Der öffentliche Schlüssel wird bei jedem Update von Rastona erneuert, sofern die Quelle eingetragen ist. Ein geplanter Wechsel verläuft in drei Schritten:

1. Neuen Schlüssel erzeugen. `paket/paketquelle.asc` enthält danach den alten und den neuen öffentlichen Schlüssel.
2. Eine Übergangsfassung veröffentlichen, die noch mit dem alten Schlüssel unterschrieben ist. Rechner, die sie einspielen, kennen beide.
3. Nach angemessener Frist `RASTONA_SCHLUESSEL` in der Umgebung `paketquelle` durch den neuen geheimen Schlüssel ersetzen. Der nächste Lauf verwirft den Bestand des alten Schlüssels, und die Quelle enthält zunächst nur die neue Fassung. Eine spätere Fassung entfernt den alten öffentlichen Schlüssel aus der Datei.

Rechner, die die Übergangsfassung ausgelassen haben, lehnen spätere Updates ab. Dort genügt es, `installieren` erneut auszuführen.

**Verlust.** Ist der geheime Schlüssel verloren, sein Eintrag bei GitHub aber noch vorhanden, ist der geplante Wechsel möglich, da GitHub weiterhin unterschreibt. Sind beide verloren, bleibt nur der zuletzt genannte Weg auf jedem Rechner.

**Diebstahl.** Der Eintrag bei GitHub ist sofort zu löschen, damit nichts mehr mit dem alten Schlüssel erscheint. Ein gestohlener Schlüssel nützt nur zusammen mit Zugriff auf die Auslieferung. Da ihm nicht mehr zu trauen ist, entfällt die Übergangsfrist: Übergangsfassung, Wechsel und Entfernen des alten Schlüssels folgen unmittelbar aufeinander, und die Nutzer sind zu benachrichtigen. Auf Fedora und openSUSE bleibt der alte Schlüssel im Schlüsselbund von `rpm`, bis ihn jemand mit `rpmkeys --delete` entfernt.

**Datenschutz.** Jede Suche nach Updates fragt bei GitHub an; dabei wird wie bei jedem Abruf die Netzadresse übertragen. Kennungen oder Nutzungsdaten sendet Rastona nicht. Ohne Paketquelle entfallen diese Anfragen.

## 6 Prüfstand

Geprüft am 27. Dezember 2026 in Containern mit Ubuntu 24.04, Debian 13, Fedora 45 und Arch, mit einer örtlichen Paketquelle und einem Wegwerfschlüssel:

- Umstieg von 0.47.3 mit abgewählten Funktionen, anschließend Aktualisierung aus der Quelle über `apt`, `dnf` und `pacman`; Abgewähltes blieb jeweils abwesend
- Ausschalten, erneutes Einrichten ohne Wiedereinschalten, Einschalten, Entfernen
- Ablehnung veränderter Pakete auf Debian 13, Fedora (Paket ohne Unterschrift) und Arch (Paket mit angepasster Prüfsumme im Verzeichnis)
- Wechsel des Schlüssels über eine Übergangsfassung mit `apt` (Ubuntu 24.04), `dnf` und `pacman`
- Meldung „Rastona ist neu“ und Neustart der Oberfläche mit offenem Fenster auf virtuellem Bildschirm

Ungeprüft sind openSUSE, die Aktualisierungsverwaltung von Linux Mint, die Passwortabfrage beim Umschalten in den Einstellungen und echte Hardware.
