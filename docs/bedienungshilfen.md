# Leichter bedienen: Hilfen für Sehen, Hören, Klicken, Tippen und Lesen

Rastona enthält Bedienungshilfen für Menschen mit eingeschränktem Seh-, Hör- oder Bewegungsvermögen sowie mit Leseschwierigkeiten. Alle Hilfen sind ab Werk ausgeschaltet und wirken nur im eigenen Konto und nur in der Rastona-Sitzung.

## 1 Bedienung

Die Einstellungsseite „Leichter bedienen“ (Win + Strg + U, ferner Suche im Startmenü, Startseite von „Erste Schritte“ und Beginn des Rundgangs) beginnt mit der Frage „Was fällt dir schwer?“. Sieben Karten schalten jeweils alle passenden Hilfen gemeinsam ein. Ein zweiter Klick stellt die Vorgaben wieder her; Werte, die eine andere eingeschaltete Karte benötigt oder die von Hand verändert wurden, bleiben bestehen. Darunter lässt sich jede Hilfe einzeln einstellen. Seltener benötigte Einstellungen stehen unter „Erweitert“.

![Einstellungsseite „Leichter bedienen“](bilder/leichter-bedienen.png)

| Karte | Eingeschaltete Hilfen |
|---|---|
| Ich sehe schlecht | Lupe, Schrift in Programmen auf 150 %, Schrift und Knöpfe der Oberfläche auf mindestens 125 %, großer Mauszeiger, starker Kontrast |
| Ich sehe nichts | Vorlesen des Bildschirms, keine Bewegungen |
| Ich höre schlecht | Aufleuchten statt Ton, Zusammenlegen beider Tonkanäle, längere Anzeige von Meldungen |
| Klicken fällt mir schwer | Klicken durch Stillhalten, Bildschirmtastatur |
| Meine Hände zittern | Ruhige Hand, Übergehen doppelter Anschläge, Einrasten der Zusatztasten, kein Schüttelzeiger |
| Ich kann mich kaum bewegen | Eine Taste genügt |
| Lesen strengt mich an | Leselineal, Schrift in Programmen auf 120 %, Schrift und Knöpfe der Oberfläche auf mindestens 110 %, keine Bewegungen |

| Tasten | Wirkung |
|---|---|
| Win + +, Win + - | Lupe einschalten und stärker vergrößern, schwächer vergrößern und ausschalten |
| Win + Umschalt + H | markierten Text vorlesen, erneut: abbrechen |
| Win + Strg + Eingabe | Vorlesen des Bildschirms ein- und ausschalten |
| Win + Strg + O | Bildschirmtastatur ein- und ausschalten |
| Win + Strg + L | Live-Untertitel ein- und ausschalten |
| Win + Strg + U | Einstellungsseite öffnen |

Leselineal, Klicken durch Stillhalten, Ruhige Hand und Eine Taste genügt lassen sich unter „Tasten und Tipps“ ebenfalls mit Tasten belegen.

## 2 Verfahren

**Lupe.** Der Ausschnitt um den Mauszeiger wird etwa dreißigmal je Sekunde vom Grafikserver gelesen und 1,5- bis 8-fach vergrößert. In der Form „Streifen“ belegt die Lupe den oberen Rand des Bildschirms, den maximierte und angeordnete Fenster freilassen; in der Form „kleines Fenster“ steht sie neben dem Mauszeiger. In beiden Fällen liegt sie außerhalb des Ausschnitts und bildet sich daher nicht selbst ab. Beim Schreiben folgt sie der Schreibmarke, sofern das Programm deren Lage über die Schnittstelle AT-SPI mitteilt.

**Starker Kontrast.** Schrift, Flächen und Akzentfarbe jedes Skins werden durch Schwarz, Weiß und eine kräftige Farbe ersetzt; Lichtwirkungen entfallen. Das Verhältnis der Leuchtdichten beträgt in Menüs mindestens 7 : 1 und entspricht damit der Stufe AAA des Erfolgskriteriums 1.4.6 der WCAG 2.2; ein Test prüft dies für jeden Skin. Programme auf Grundlage von GTK erhalten das Design „HighContrast“ beziehungsweise „HighContrastInverse“.

**Vorlesen des Bildschirms.** Den Bildschirm liest der verbreitete Bildschirmleser Orca vor. Er wird erst auf Wunsch aus den Paketquellen geholt. Rastona meldet sich und seine Programme bei der Schnittstelle AT-SPI an, wofür die Oberfläche beim ersten Einschalten einmal neu startet; geöffnete Fenster bleiben erhalten. Vorgänge, die ein Bildschirmleser nicht bemerkt, sagt Rastona selbst an: eingehende Meldungen, den gewählten Treffer in Startmenü und Befehlsfeld, das gewählte Fenster der Übersicht, den Eintrag der Zwischenablage sowie den gewählten Eintrag in „Dateien“.

**Vorlesen von markiertem Text.** Den Text spricht `espeak-ng` auf dem eigenen Rechner. Er wird dem Programm über die Standardeingabe übergeben und erscheint daher nicht in der Prozessliste, die andere Konten einsehen können. Es werden höchstens 20 000 Zeichen gelesen.

**Aufleuchten statt Ton.** Bei Meldungen und beim Warnton des Grafikservers leuchtet der Rand des Bildschirms knapp eine Sekunde lang auf. Der Übergang ist weich, und zwischen zwei Beginnen liegt mindestens eine Sekunde. Der Wert unterschreitet die Grenze von drei Blitzen je Sekunde, die das Erfolgskriterium 2.3.1 der WCAG 2.2 zum Schutz vor Anfällen setzt.

**Beide Ohren hören alles.** Ein Modul des Tondienstes legt den linken und den rechten Kanal zusammen. Es bezieht sich auf das Ausgabegerät, das beim Einschalten eingestellt war.

**Klicken durch Stillhalten.** Bleibt die Maus nach einer Bewegung für eine einstellbare Dauer (0,7 bis 3 Sekunden) nahezu ruhig, löst Rastona einen Klick aus. Ein Ring um den Mauszeiger zeigt die verbleibende Zeit. Eine Leiste am rechten Rand wählt für den nächsten Klick Doppelklick, Rechtsklick oder Ziehen; „Pause“ setzt das Verfahren aus. Zittern innerhalb eines einstellbaren Umkreises gilt als Stillhalten.

**Bildschirmtastatur.** Sie zeigt die eingestellte Tastaturbelegung einschließlich der Ebene für AltGr und löst echte Tastenanschläge aus. Umschalt, Strg, Alt, AltGr und Win gelten nach einmaligem Antippen für die nächste Taste, nach zweimaligem bis auf Weiteres; Win zweimal öffnet das Startmenü. Startmenü, Klappen und Meldungen weichen der Tastatur und der angedockten Lupe aus, sodass die Suche im Startmenü mit ihr bedienbar ist; Kontextmenüs können sie verdecken.

**Ruhige Hand.** Rastona übernimmt die Ereignisse der Maus vor allen Programmen und gibt nur die geglättete Bewegung weiter. Die Glättung besteht aus zwei hintereinander geschalteten Tiefpässen, deren Grenzfrequenz mit dem gerichteten Tempo der Bewegung steigt: Das Hin und Her des Zitterns hebt sich in diesem Tempo auf und wird stark gedämpft, eine zielgerichtete Bewegung dagegen kaum verzögert. Beim Klicken steht der Zeiger still, bis die Bewegung eine Schwelle überschreitet, ab der sie als Ziehen gilt. Ein zweiter Klick derselben Taste innerhalb einer einstellbaren Zeit (Vorgabe 150 ms nach dem Loslassen) wird übergangen; ein beabsichtigter Doppelklick bleibt möglich.

| Stufe | Verbleibendes Zittern in der Simulation (12 Bildpunkte bei 6 Hz / 25 bei 5 Hz / 40 bei 4 Hz) | Nachlauf bei kurzen Wegen |
|---|---|---|
| Ein wenig | 10 % / 19 % / 35 % | gering |
| Mittel | 4 % / 8 % / 18 % | etwa 0,35 s |
| Stark | 1 % / 3 % / 8 % | etwa 0,8 s |

**Eine Taste genügt.** Das Verfahren heißt in der Fachliteratur „Scanning“. Ein Rahmen wandert in einstellbarem Tempo (0,7 bis 3,5 Sekunden je Schritt) über die Möglichkeiten; ein Druck auf die gewählte Taste wählt die umrahmte aus. Als Taste dienen Leertaste, Eingabetaste, linke Maustaste oder jede Taste außer Esc, damit auch die Taster, die sich am Rechner als Maus oder Tastatur melden. Ein Streifen am unteren Rand bietet an: Knöpfe im Fenster, Klicken an beliebiger Stelle, Schreiben, Blättern, Programm öffnen, Fenster wechseln, Weiteres und Pause.

- *Knöpfe im Fenster.* Die Bedienelemente des vorderen Fensters werden über die Schnittstelle AT-SPI gelesen. Mehr als sechs fasst der Rahmen zu Gruppen zusammen, sodass auch in umfangreichen Fenstern wenige Drücke genügen. Ein Fenster, das der Streifen verdeckt, rückt zuvor darüber.
- *Irgendwo klicken.* Der Bildschirm wird abwechselnd in drei waagrechte und drei senkrechte Streifen geteilt. Das Verfahren kommt ohne Mitwirkung des Programms aus.
- *Schreiben.* Der Rahmen wählt erst die Zeile, dann das Zeichen. Häufige Buchstaben des Deutschen stehen vorn.

Nach drei vergeblichen Runden ruht der Rahmen, bis die Taste erneut gedrückt wird. Ein zweiter Druck innerhalb von 0,25 Sekunden gilt als Zittern. Dreimaliges schnelles Drücken von Esc beendet das Verfahren jederzeit.

**Live-Untertitel.** Der Ton, den der Rechner abspielt, oder wahlweise der des Mikrofons wird an Sprechpausen in Abschnitte geteilt und von der Spracherkennung des Diktierens ([diktieren.md](diktieren.md)) auf dem eigenen Rechner in Text umgesetzt. Bis ein Satz abgeschlossen ist, erscheint ein vorläufiger Text in Grau, der sich noch ändern kann. Ist die Spracherkennung noch nicht geladen, fragt Rastona danach.

| Gemessen in der Testumgebung (4 Kerne, Computerstimme) | Parakeet | Whisper |
|---|---|---|
| Erster Text nach Beginn des Sprechens | unter 3 s | 3 bis 6 s |
| Rechenzeit während des Sprechens | etwa 1,5 bis 2 Kerne | etwa 3 Kerne |
| Arbeitsspeicher | 1,1 GB | 0,4 GB |

Whisper rechnet hierfür mit verkürztem Zeitfenster und daher etwas ungenauer als beim Diktieren; ohne diese Verkürzung betrug der Verzug in derselben Umgebung mehr als zehn Sekunden. Für Untertitel ist Parakeet vorzuziehen.

**Zugriff auf Maus und Tastatur.** Ruhige Hand und Eine Taste genügt lösen die betreffenden Geräte über die Erweiterung XInput 2 vom gemeinsamen Zeiger. Endet der jeweilige Vorgang, auch durch einen Absturz, gibt der Grafikserver die Geräte von selbst zurück. Reagiert der Vorgang vier Sekunden lang nicht, beendet ihn ein eigener Überwachungsfaden.

**Aufbau.** Lupe, Leselineal, Klicken durch Stillhalten, Bildschirmtastatur, Ruhige Hand, Eine Taste genügt und Live-Untertitel laufen als getrennte Vorgänge. Der Ausfall einer Hilfe beeinträchtigt die Oberfläche nicht; sie wird bis zu dreimal je Minute neu gestartet und danach mit einer Meldung ausgeschaltet.

## 3 Datenschutz

Keine der Hilfen überträgt Daten. Die Lupe hält jeweils nur das aktuelle Bild im Arbeitsspeicher. Vorgelesenes wird nicht gespeichert. Ton und Text der Live-Untertitel stehen nur im Arbeitsspeicher und verfallen wenige Sekunden nach der Anzeige; der laufende Mitschnitt endet mit dem Ausschalten und beim Sperren. Einträge der Zwischenablage und Meldungen werden bei eingeschaltetem Vorlesen laut ausgesprochen; auf dem Sperrbild schweigt Rastona.

## 4 Freiwillige Programme

| Programm | Pakete (Debian-Familie) | Wozu |
|---|---|---|
| Orca, eSpeak NG | `orca`, `speech-dispatcher-espeak-ng`, `espeak-ng` | Vorlesen |
| OpenDyslexic | `fonts-opendyslexic` | Schrift mit betonten Unterlängen, die manche Menschen mit Leseschwäche bevorzugen |

Rastona holt sie auf Knopfdruck auf der Einstellungsseite; das System fragt zuvor nach dem Passwort. Live-Untertitel verwenden die Spracherkennung des Diktierens (195 oder 680 MB, einmaliges Laden). Die übrigen Hilfen benötigen nichts Zusätzliches.

## 5 Grenzen

- Auf dem Sperrbild und im Anmeldebild stehen die Hilfen nicht zur Verfügung. Leselineal, Lupe, Klicken durch Stillhalten, Eine Taste genügt und Live-Untertitel werden beim Sperren beendet und danach wieder gestartet.
- Wer keine andere Tastatur bedienen kann, kommt am Sperrbild nicht weiter. Beim Einschalten der Bildschirmtastatur oder des Eine-Taste-Verfahrens fragt Rastona daher, ob die selbsttätige Sperre entfallen soll („Nicht von selbst sperren“). Die Wahl gilt für Zeitablauf, Zuklappen und Schlafen, jedoch nur, solange eine dieser beiden Hilfen eingeschaltet ist; ohne Zustimmung bleibt die Sperre bestehen. Wer selbst sperrt, erhält zuvor 15 Sekunden lang einen Hinweis mit der Möglichkeit abzubrechen; ein zweiter Aufruf sperrt sofort. Ein Sperrbefehl des Anmeldedienstes (`loginctl lock-session`) gilt als selbsttätig. Für den Start des Rechners kommt die Anmeldung ohne Passwort in Betracht. Beides hebt den Schutz vor fremdem Zugriff auf.
- Programme auf Grundlage von GTK 4 teilen die Lage der Schreibmarke nicht mit; die Lupe folgt dort nur der Maus. Ihre Darstellung bei starkem Kontrast bestimmen sie selbst.
- Die Lupe vergrößert den fertigen Bildinhalt; Schrift erscheint bei starker Vergrößerung daher weich. Schärfer sind „Alles doppelt so groß“ und die Größe der Anzeige.
- Die Stimme von eSpeak NG ist verständlich, klingt jedoch künstlich.
- Nach dem Wechsel des Kopfhörers ist „Beide Ohren hören alles“ einmal aus- und wieder einzuschalten.
- Sprachsteuerung, leichte Sprache und Bildbeschreibung behandelt `docs/sprachsteuerung.md`.
- Ruhige Hand wirkt auf Mäuse, Trackballs und Touchpads. Touchscreens, Stifte und Mäuse virtueller Maschinen, die einen Ort statt einer Bewegung melden, bleiben unverändert. Solange die Hilfe ein Touchpad übernimmt, ruhen dessen Gesten mit mehreren Fingern.
- Spiele, die Mausbewegungen unmittelbar vom Gerät lesen, erhalten bei eingeschalteter Ruhiger Hand nur die geglättete Bewegung oder keine.
- Programme, die sich nicht über AT-SPI beschreiben, zeigen dem Eine-Taste-Verfahren keine Knöpfe; dort bleibt „Irgendwo klicken“. Was in einer Liste weggeblättert ist, kann als Knopf erscheinen, obwohl es verdeckt ist. Beim ersten Einschalten startet die Oberfläche einmal neu, geöffnete Fenster bleiben erhalten.
- Die Reihenfolge der Buchstaben richtet sich nach dem Deutschen.
- Whisper erwartet in Live-Untertiteln die Sprache der Oberfläche, Parakeet erkennt die gesprochene Sprache selbst.
- Live-Untertitel unterscheiden keine Sprechenden und benennen keine Geräusche. Musik, mehrere gleichzeitige Stimmen und Nebengeräusche verschlechtern den Text. Sie ersetzen weder Schriftdolmetschen noch redaktionelle Untertitel.

## 6 Prüfstand

In einer Testumgebung (Ubuntu 24.04, virtueller Bildschirm mit 1600 × 900 Bildpunkten, Orca 46.1) wurden geprüft: beide Formen der Lupe einschließlich des Folgens der Schreibmarke im „Terminal“, Leselineal, Klick, Rechtsklick und Ziehen durch Stillhalten, Bildschirmtastatur mit deutscher und englischer Belegung, AltGr, toten Tasten und Umschalt, Aufleuchten bei Meldung und Warnton, Zusammenlegen der Kanäle mit PulseAudio, starker Kontrast sowie die Ausgabe von Orca in Startmenü, Einstellungen, „Terminal“ und bei Fensterwechseln. Die Proben `lupe_an_und_aus`, `tastatur_auf_dem_bildschirm`, `klicken_durch_stillhalten` `warnton_leuchtet_auf`, `ruhige_hand`, `alles_mit_einer_taste` und `untertitel_zum_mitlesen` in `test/in_sitzung.py` wiederholen die wesentlichen Abläufe.

Die drei seit 0.87.0 enthaltenen Hilfen wurden mit künstlich erzeugten Ereignissen am virtuellen Gerät geprüft: Ein Zittern von 50 Bildpunkten Breite ging in der Stufe „Mittel“ auf 6 zurück; mit einer einzigen Taste wurden Programme geöffnet, Befehle geschrieben und Knöpfe in „Einstellungen“ und „Dateien“ ausgewählt. Die Untertitel wurden mit der Computerstimme von eSpeak NG geprüft.

Ungeprüft sind: echte Mäuse, Touchpads und Taster, menschliche Sprache und Musik in Live-Untertiteln, Nutzung durch Menschen mit entsprechenden Einschränkungen, echte Lautsprecher und Kopfhörer, berührungsempfindliche Bildschirme, mehrere Bildschirme, vergrößerte Anzeige (200 %), Linux Mint und weitere Distributionen, Braillezeilen sowie die Einrichtung der freiwilligen Programme über die Rechteabfrage.
