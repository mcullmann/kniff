# Leichter bedienen: Hilfen für Sehen, Hören, Klicken, Tippen und Lesen

Rastona enthält Bedienungshilfen für Menschen mit eingeschränktem Seh-, Hör- oder Bewegungsvermögen sowie mit Leseschwierigkeiten. Alle Hilfen sind ab Werk ausgeschaltet und wirken nur im eigenen Konto und nur in der Rastona-Sitzung.

## 1 Bedienung

Die Einstellungsseite „Leichter bedienen“ (Win + Strg + U, ferner Suche im Startmenü, Startseite von „Erste Schritte“ und Beginn des Rundgangs) beginnt mit der Frage „Was fällt dir schwer?“. Sechs Karten schalten jeweils alle passenden Hilfen gemeinsam ein. Ein zweiter Klick stellt die Vorgaben wieder her; Werte, die eine andere eingeschaltete Karte benötigt oder die von Hand verändert wurden, bleiben bestehen. Darunter lässt sich jede Hilfe einzeln einstellen. Seltener benötigte Einstellungen stehen unter „Erweitert“.

![Einstellungsseite „Leichter bedienen“](bilder/leichter-bedienen.png)

| Karte | Eingeschaltete Hilfen |
|---|---|
| Ich sehe schlecht | Lupe, Schrift in Programmen auf 150 %, großer Mauszeiger, starker Kontrast |
| Ich sehe nichts | Vorlesen des Bildschirms, keine Bewegungen |
| Ich höre schlecht | Aufleuchten statt Ton, Zusammenlegen beider Tonkanäle, längere Anzeige von Meldungen |
| Klicken fällt mir schwer | Klicken durch Stillhalten, Bildschirmtastatur |
| Meine Hände zittern | Übergehen doppelter Anschläge, Einrasten der Zusatztasten, kein Schüttelzeiger |
| Lesen strengt mich an | Leselineal, Schrift in Programmen auf 120 %, keine Bewegungen |

| Tasten | Wirkung |
|---|---|
| Win + +, Win + - | Lupe einschalten und stärker vergrößern, schwächer vergrößern und ausschalten |
| Win + Umschalt + H | markierten Text vorlesen, erneut: abbrechen |
| Win + Strg + Eingabe | Vorlesen des Bildschirms ein- und ausschalten |
| Win + Strg + O | Bildschirmtastatur ein- und ausschalten |
| Win + Strg + U | Einstellungsseite öffnen |

Leselineal und Klicken durch Stillhalten lassen sich unter „Tasten und Tipps“ ebenfalls mit Tasten belegen.

## 2 Verfahren

**Lupe.** Der Ausschnitt um den Mauszeiger wird etwa dreißigmal je Sekunde vom Grafikserver gelesen und 1,5- bis 8-fach vergrößert. In der Form „Streifen“ belegt die Lupe den oberen Rand des Bildschirms, den maximierte und angeordnete Fenster freilassen; in der Form „kleines Fenster“ steht sie neben dem Mauszeiger. In beiden Fällen liegt sie außerhalb des Ausschnitts und bildet sich daher nicht selbst ab. Beim Schreiben folgt sie der Schreibmarke, sofern das Programm deren Lage über die Schnittstelle AT-SPI mitteilt.

**Starker Kontrast.** Schrift, Flächen und Akzentfarbe jedes Skins werden durch Schwarz, Weiß und eine kräftige Farbe ersetzt; Lichtwirkungen entfallen. Das Verhältnis der Leuchtdichten beträgt in Menüs mindestens 7 : 1 und entspricht damit der Stufe AAA des Erfolgskriteriums 1.4.6 der WCAG 2.2; ein Test prüft dies für jeden Skin. Programme auf Grundlage von GTK erhalten das Design „HighContrast“ beziehungsweise „HighContrastInverse“.

**Vorlesen des Bildschirms.** Den Bildschirm liest der verbreitete Bildschirmleser Orca vor. Er wird erst auf Wunsch aus den Paketquellen geholt. Rastona meldet sich und seine Programme bei der Schnittstelle AT-SPI an, wofür die Oberfläche beim ersten Einschalten einmal neu startet; geöffnete Fenster bleiben erhalten. Vorgänge, die ein Bildschirmleser nicht bemerkt, sagt Rastona selbst an: eingehende Meldungen, den gewählten Treffer in Startmenü und Befehlsfeld, das gewählte Fenster der Übersicht, den Eintrag der Zwischenablage sowie den gewählten Eintrag in „Dateien“.

**Vorlesen von markiertem Text.** Den Text spricht `espeak-ng` auf dem eigenen Rechner. Er wird dem Programm über die Standardeingabe übergeben und erscheint daher nicht in der Prozessliste, die andere Konten einsehen können. Es werden höchstens 20 000 Zeichen gelesen.

**Aufleuchten statt Ton.** Bei Meldungen und beim Warnton des Grafikservers leuchtet der Rand des Bildschirms knapp eine Sekunde lang auf. Der Übergang ist weich, und zwischen zwei Beginnen liegt mindestens eine Sekunde. Der Wert unterschreitet die Grenze von drei Blitzen je Sekunde, die das Erfolgskriterium 2.3.1 der WCAG 2.2 zum Schutz vor Anfällen setzt.

**Beide Ohren hören alles.** Ein Modul des Tondienstes legt den linken und den rechten Kanal zusammen. Es bezieht sich auf das Ausgabegerät, das beim Einschalten eingestellt war.

**Klicken durch Stillhalten.** Bleibt die Maus nach einer Bewegung für eine einstellbare Dauer (0,7 bis 3 Sekunden) nahezu ruhig, löst Rastona einen Klick aus. Ein Ring um den Mauszeiger zeigt die verbleibende Zeit. Eine Leiste am rechten Rand wählt für den nächsten Klick Doppelklick, Rechtsklick oder Ziehen; „Pause“ setzt das Verfahren aus. Zittern innerhalb eines einstellbaren Umkreises gilt als Stillhalten.

**Bildschirmtastatur.** Sie zeigt die eingestellte Tastaturbelegung einschließlich der Ebene für AltGr und löst echte Tastenanschläge aus. Umschalt, Strg, Alt, AltGr und Win gelten nach einmaligem Antippen für die nächste Taste, nach zweimaligem bis auf Weiteres; Win zweimal öffnet das Startmenü. Startmenü, Klappen und Meldungen weichen der Tastatur und der angedockten Lupe aus, sodass die Suche im Startmenü mit ihr bedienbar ist; Kontextmenüs können sie verdecken.

**Aufbau.** Lupe, Leselineal, Klicken durch Stillhalten und Bildschirmtastatur laufen als getrennte Vorgänge. Der Ausfall einer Hilfe beeinträchtigt die Oberfläche nicht; sie wird bis zu dreimal je Minute neu gestartet und danach mit einer Meldung ausgeschaltet.

## 3 Datenschutz

Keine der Hilfen überträgt Daten. Die Lupe hält jeweils nur das aktuelle Bild im Arbeitsspeicher. Vorgelesenes wird nicht gespeichert. Einträge der Zwischenablage und Meldungen werden bei eingeschaltetem Vorlesen laut ausgesprochen; auf dem Sperrbild schweigt Rastona.

## 4 Freiwillige Programme

| Programm | Pakete (Debian-Familie) | Wozu |
|---|---|---|
| Orca, eSpeak NG | `orca`, `speech-dispatcher-espeak-ng`, `espeak-ng` | Vorlesen |
| OpenDyslexic | `fonts-opendyslexic` | Schrift mit betonten Unterlängen, die manche Menschen mit Leseschwäche bevorzugen |

Rastona holt sie auf Knopfdruck auf der Einstellungsseite; das System fragt zuvor nach dem Passwort. Die übrigen Hilfen benötigen nichts Zusätzliches.

## 5 Grenzen

- Auf dem Sperrbild und im Anmeldebild stehen die Hilfen nicht zur Verfügung. Leselineal, Lupe und Klicken durch Stillhalten werden beim Sperren beendet und danach wieder gestartet.
- Wer keine andere Tastatur bedienen kann, kommt am Sperrbild nicht weiter. Beim Einschalten der Bildschirmtastatur fragt Rastona daher, ob die selbsttätige Sperre entfallen soll („Nicht von selbst sperren“). Die Wahl gilt für Zeitablauf, Zuklappen und Schlafen, jedoch nur, solange die Bildschirmtastatur eingeschaltet ist; ohne Zustimmung bleibt die Sperre bestehen. Wer selbst sperrt, erhält zuvor 15 Sekunden lang einen Hinweis mit der Möglichkeit abzubrechen; ein zweiter Aufruf sperrt sofort. Ein Sperrbefehl des Anmeldedienstes (`loginctl lock-session`) gilt als selbsttätig. Für den Start des Rechners kommt die Anmeldung ohne Passwort in Betracht. Beides hebt den Schutz vor fremdem Zugriff auf.
- Programme auf Grundlage von GTK 4 teilen die Lage der Schreibmarke nicht mit; die Lupe folgt dort nur der Maus. Ihre Darstellung bei starkem Kontrast bestimmen sie selbst.
- Die Lupe vergrößert den fertigen Bildinhalt; Schrift erscheint bei starker Vergrößerung daher weich. Schärfer sind „Alles doppelt so groß“ und die Größe der Anzeige.
- Die Stimme von eSpeak NG ist verständlich, klingt jedoch künstlich.
- Nach dem Wechsel des Kopfhörers ist „Beide Ohren hören alles“ einmal aus- und wieder einzuschalten.
- Untertitel für gesprochene Sprache sind nicht enthalten.

## 6 Prüfstand

In einer Testumgebung (Ubuntu 24.04, virtueller Bildschirm mit 1600 × 900 Bildpunkten, Orca 46.1) wurden geprüft: beide Formen der Lupe einschließlich des Folgens der Schreibmarke im „Terminal“, Leselineal, Klick, Rechtsklick und Ziehen durch Stillhalten, Bildschirmtastatur mit deutscher und englischer Belegung, AltGr, toten Tasten und Umschalt, Aufleuchten bei Meldung und Warnton, Zusammenlegen der Kanäle mit PulseAudio, starker Kontrast sowie die Ausgabe von Orca in Startmenü, Einstellungen, „Terminal“ und bei Fensterwechseln. Die Proben `lupe_an_und_aus`, `tastatur_auf_dem_bildschirm`, `klicken_durch_stillhalten` und `warnton_leuchtet_auf` in `test/in_sitzung.py` wiederholen die wesentlichen Abläufe.

Ungeprüft sind: Nutzung durch Menschen mit entsprechenden Einschränkungen, echte Lautsprecher und Kopfhörer, berührungsempfindliche Bildschirme, mehrere Bildschirme, vergrößerte Anzeige (200 %), Linux Mint und weitere Distributionen, Braillezeilen sowie die Einrichtung der freiwilligen Programme über die Rechteabfrage.
