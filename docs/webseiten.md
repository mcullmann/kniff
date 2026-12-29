# Webseiten als eigene Programme

Eine Webseite lässt sich in Rastona wie ein Programm verwenden: mit eigenem Fenster ohne Adresszeile, eigenem Symbol sowie einem Platz in Leiste und Startmenü. Dieses Dokument beschreibt Bedienung, technische Umsetzung, Grenzen und Prüfstand.

![Anlegen und fertiges Fenster mit Platz in der Leiste](bilder/webseiten.png)

## 1 Bedienung

| Vorgang | Weg |
|---|---|
| Anlegen | Startmenü → „Webseite als Programm“, Adresse eintragen, „Weiter“, „Anlegen“ |
| Anlegen aus der Suche | im Startmenü eine Adresse eintippen, etwa `wikipedia.org` → „Als eigenes Programm anlegen“ |
| Anlegen im Terminal | `rastona webseite wikipedia.org` |
| Ändern, entfernen | Rechtsklick auf das Symbol → „Webseite ändern oder entfernen“ |
| Zweites Konto auf derselben Seite | die Seite noch einmal anlegen |
| Browser je Seite wählen, eigene Anmeldung | im selben Fenster, mit „Für Experten“ |

Rastona ermittelt Namen und Symbol aus der Seite; beides lässt sich ändern. Antwortet die Seite nicht, entsteht ein Symbol mit dem Anfangsbuchstaben. Liegt beim Öffnen des Assistenten eine Adresse in der Zwischenablage, ist sie bereits eingetragen.

Beim Entfernen verschwindet der Eintrag aus Leiste, Kacheln und Startmenü. Ein eigenes Browserprofil der Seite samt Anmeldung wird in den Papierkorb gelegt.

## 2 Umsetzung

Die Darstellung übernimmt der eingestellte Standardbrowser; kann er keine eigenen Fenster für Seiten öffnen, der erste geeignete.

| | Chromium, Chrome, Brave, Vivaldi, Edge | Firefox, LibreWolf, Waterfox, Floorp |
|---|---|---|
| Verfahren | Aufruf mit `--app=ADRESSE` | eigenes Profil; `userChrome.css` blendet Adresszeile und Reiterreihe aus |
| Anmeldung | gemeinsam mit dem Browser, auf Wunsch getrennt | je Seite getrennt; einmalige Anmeldung nötig |
| Links in neue Reiter | öffnen sich im gewöhnlichen Browserfenster | öffnen sich im selben Fenster; die Reiterreihe erscheint, solange mehrere Reiter offen sind |
| Zuordnung zum Symbol | Fensterinstanz (`WM_CLASS`) aus Rechnername und Pfad | Fensterklasse `rastona-web-KENNUNG` |

Firefox enthält eigene Webprogramme („Taskbar Tabs“), in Fassung 162 sind sie unter Linux jedoch ab Werk abgeschaltet (`browser.taskbarTabs.enabled`). Rastona verändert das gewohnte Profil nicht und nutzt sie deshalb nicht.

| Ablage | Inhalt |
|---|---|
| `~/.config/rastona/webseiten.json` | Liste der Seiten; keine Zugangsdaten |
| `~/.local/share/rastona/webseiten` | Symbole und eigene Profile |
| `~/.var/app/APP/rastona-webseiten`, `~/snap/NAME/common/rastona-webseiten` | eigene Profile für Browser aus Flatpak und Snap |

Eigene Profile sind nur für das angemeldete Konto lesbar. Adressen, die Namen und Passwort enthalten, weist der Assistent ab.

## 3 Grenzen

- Ohne Adresszeile ist die Herkunft einer Seite nicht sichtbar. Passwörter sollten nur auf Seiten eingegeben werden, die selbst angelegt wurden.
- Erweiterungen und gespeicherte Passwörter des gewohnten Firefox stehen in den eigenen Profilen nicht zur Verfügung. Jede geöffnete Seite belegt dort zudem den Arbeitsspeicher einer eigenen Firefox-Instanz.
- Der Fenstertitel endet unter Firefox auf „Mozilla Firefox“, und der Fensterrahmen zeigt dessen Symbol; Leiste und Startmenü zeigen das Symbol der Seite.
- Benachrichtigungen einer Seite erscheinen nur, solange ihr Fenster oder der Browser läuft.
- `userChrome.css` ist keine zugesicherte Schnittstelle von Firefox; künftige Fassungen können Anpassungen erfordern. Erforderlich ist Firefox 121 oder neuer.

## 4 Prüfstand

Geprüft am 26. Dezember 2026 unter Ubuntu 24.04 auf virtuellem Bildschirm mit einer lokalen Testseite, Firefox 162 (Paket von Linux Mint) und Chrome for Testing 159: Anlegen, Anheften, Öffnen, Zuordnung zum Symbol, Ändern und Entfernen; mit Firefox zusätzlich die Rückfrage für Benachrichtigungen und ein zweiter Aufruf bei laufendem Fenster.

Nicht geprüft sind echte Webseiten (WhatsApp, YouTube und andere), Anmeldungen, geschützte Videos, die übrigen genannten Browser, Flatpak- und Snap-Fassungen sowie echte Hardware.
