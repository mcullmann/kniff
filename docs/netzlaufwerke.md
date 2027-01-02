# Netzlaufwerke in „Dateien“

Ordner auf anderen Rechnern (NAS, Windows-Freigaben, Server) lassen sich in der Seitenleiste von „Dateien“ als Links vorhalten. Die Links bleiben sichtbar, wenn keine Verbindung besteht. Gespeichert wird ausschließlich die Adresse.

![Seitenleiste mit zwei Netzlaufwerken, eines verbunden](bilder/netzlaufwerke.png)

## 1 Bedienung

| Ziel | Weg |
|---|---|
| Link anlegen | Menü ⋯ oder Rechtsklick auf „Netzwerk“ → „Netzlaufwerk hinzufügen …“; zulässig sind `nas/Bilder`, `\\nas\Bilder` und vollständige Adressen wie `smb://nas/Bilder` oder `sftp://konto@server/ordner` |
| geöffneten Ordner merken | Stern am rechten Ende der Pfadzeile, auch für lokale Ordner |
| verbinden | Link anklicken, Name und Passwort eingeben |
| trennen | Auswurfzeichen neben dem Link |
| umbenennen, entfernen | Rechtsklick auf den Link; der Ordner auf dem anderen Rechner bleibt unverändert |

Ein farbiges Zeichen steht für eine bestehende Verbindung, ein graues für eine getrennte.

## 2 Zugangsdaten

Das Passwort wird nach der Anmeldung nicht aufbewahrt. Mit „Passwort bis zum Abmelden merken“ legt gvfs es für die Dauer der Sitzung im Schlüsselbund ab; „Dateien“ merkt sich, ob der Haken zuletzt gesetzt war. Vor dem Speichern eines Links entfernt `merkadresse()` ein in der Adresse enthaltenes Passwort, bei SMB zusätzlich den Kontonamen.

Eine hergestellte Verbindung besteht bis zum Trennen oder Abmelden fort. In dieser Zeit öffnet jedes Programm derselben Sitzung die Freigabe ohne erneute Anmeldung. Passwörter, die ein anderer Dateimanager dauerhaft im Schlüsselbund gespeichert hat, verwendet gvfs weiterhin ohne Rückfrage.

## 3 Gescheiterte Verbindungen

Die Meldungen von gvfs („Das Argument ist ungültig“) benennen die Ursache nicht. „Dateien“ prüft deshalb nach einem Fehlschlag selbst, ob der Name bekannt ist und der Anschluss antwortet (`dateiarbeit.erreicht`, 3 Sekunden), und unterscheidet: Name unbekannt, keine Antwort, Freigabeliste nicht verfügbar, Freigabe nicht vorhanden, Anmeldung abgelehnt. Fehlt die Liste oder die Freigabe, lässt sich der Name des Ordners unmittelbar eingeben.

Bis Fassung 0.94.0 scheiterte jede Anmeldung mit Passwort: Gio beantwortet die Anfrage `ask-password` selbst mit „nicht behandelt“, sofern die Verarbeitung des Signals nicht angehalten wird. `test/test_netzlaufwerk.py` sichert die Korrektur ab.

## 4 Prüfstand

Geprüft am 2. Januar 2027 unter Ubuntu 24.04 (gvfs 1.54.4) auf virtuellem Bildschirm gegen Samba 4.19.5 mit `server min protocol = SMB3`, `smb encrypt = required` und `restrict anonymous = 2`: Freigabeliste, Anmeldung, falsches Passwort, Abbruch, unbekannter Rechner, unbekannte Freigabe, Anlegen eines Ordners, Merken, Trennen, erneutes Verbinden.

Ungeprüft sind SFTP, FTP, WebDAV und NFS, verschlüsselte USB-Laufwerke (dieselbe Anmeldung), Freigaben eines Windows-Rechners und Linux Mint.
