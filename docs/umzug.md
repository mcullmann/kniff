# Umzug von Windows

Der Umzugshelfer kopiert persönliche Dateien und Lesezeichen von einer Windows-Platte. Dieses Dokument beschreibt Bedienung, Verfahren, Grenzen und Prüfstand.

![Platte wählen, Auswahl, Ergebnis](bilder/umzug.png)

## 1 Bedienung

1. Die Windows-Platte anschließen. Liegt Windows auf demselben Rechner, entfällt dieser Schritt.
2. Startmenü → „Umzug von Windows“. Gefundene Platten erscheinen von selbst.
3. Platte und gegebenenfalls Konto wählen, Auswahl prüfen, „Umziehen“.

| Weiterer Weg | Aufruf |
|---|---|
| Aus dem Dateimanager | „Dateien“ → Rechtsklick auf das geöffnete Laufwerk → „Von Windows umziehen“ |
| Kopie eines Kontos oder des Ordners `Users`, etwa auf einem Stick | „Ordner aussuchen“ |
| Terminal | `rastona umzug [ORDNER]` |

### 1.1 Mit BitLocker verschlüsselte Platten

Erforderlich ist der Wiederherstellungsschlüssel aus 48 Ziffern. Er ist in der Regel im Microsoft-Konto hinterlegt (<https://aka.ms/myrecoverykey>). Windows-Passwort und PIN genügen nicht, da sie den Schlüssel nur im Sicherheitschip des ursprünglichen Rechners freigeben. Ein für das Laufwerk vergebenes BitLocker-Passwort wird ebenfalls angenommen.

Jeder der acht Blöcke des Schlüssels ist durch 11 teilbar. Der Helfer prüft dies vor dem Öffnen und benennt den fehlerhaften Block. Der Schlüssel wird ausschließlich an den Systemdienst UDisks übergeben und weder gespeichert noch protokolliert.

## 2 Umfang

| Inhalt | Ziel |
|---|---|
| Schreibtisch, Dokumente, Bilder, Musik, Videos, Downloads, auch nach OneDrive oder innerhalb der Platte verschoben | gleichnamiger Ordner unter Linux |
| übriger Inhalt von OneDrive, weitere Ordner des Kontos, Spielstände, öffentliche Ordner | `~/Von Windows` |
| eigene Ordner einer Platte ohne Windows, etwa `D:` | `~/Von Windows/NAME` |
| Lesezeichen aus Firefox, Chrome, Edge, Brave, Vivaldi, Opera, Chromium; Favoriten des Internet Explorers | Ordner „Von Windows“ in der Lesezeichenleiste des gewählten Browsers |

Mit dem Schalter „Für Experten“ stehen zusätzlich zur Wahl: Ordner mit führendem Punkt, die Profile von Thunderbird und Firefox als Kopie, eigene Ordner unmittelbar auf `C:`, das Ablegen aller Dateien in `~/Von Windows` sowie Verknüpfungen und Hilfsdateien (`*.lnk`, `desktop.ini`, `Thumbs.db`).

Nicht übernommen werden Programme, Einstellungen und in Chrome oder Edge gespeicherte Passwörter; Letztere sind an das Windows-Konto gebunden verschlüsselt.

## 3 Verfahren

**Nur lesender Zugriff.** Der Helfer bindet Laufwerke über UDisks mit der Option `ro` ein und öffnet BitLocker mit `read-only`. Ein bereits eingebundenes Laufwerk wird unverändert mitbenutzt und ebenfalls nur gelesen. Beim Schließen des Fensters wird abgemeldet, was der Helfer selbst geöffnet hat.

**Kein Ersetzen.** Ob eine Datei bereits vorhanden ist, entscheidet bei gleichem Namen und gleicher Länge allein der Vergleich des Inhalts. Die Änderungszeit genügt nicht: Tresore, etwa von VeraCrypt, behalten beim Ändern Länge und Zeit. Bei gleichem Namen und anderem Inhalt entsteht „Name (2)“. Jede Datei wird zunächst unter einem vorläufigen Namen geschrieben, auf vollständige Länge geprüft und danach ohne Überschreiben benannt. Es läuft stets nur ein Umzug; ein zweites Fenster wird abgewiesen. Vor der Abschlussmeldung werden alle Schreibpuffer geleert (`sync`).

**Verweise.** Symbolische Verweise und Verzweigungspunkte (junctions) werden nicht verfolgt, da sie aus der Platte hinausführen könnten. Selbst angelegte Verweise führt der Bericht mit ihrem Ziel als fehlend auf; von Windows angelegte, etwa „Eigene Bilder“ in „Dokumente“, bleiben unerwähnt, da ihr Ziel ohnehin zur Auswahl gehört.

**OneDrive.** Dateien, deren Inhalt nur im Internet liegt, erscheinen auf der Platte mit voller Länge, enthalten jedoch keine Daten. Der Helfer erkennt sie an den Dateiattributen `OFFLINE` und `RECALL_ON_DATA_ACCESS` oder an ihrem Reparse-Punkt, lässt sie aus und führt sie im Bericht auf.

**Verschobene Ordner.** Die tatsächliche Lage der Ordner steht in der Registrierung des Kontos (`NTUSER.DAT`, Schlüssel `User Shell Folders`) und wird dort gelesen. Zeigt ein Eintrag auf ein anderes Laufwerk, einen Server oder eine nicht auffindbare Stelle, erscheint ein Hinweis, und der Ordner gilt im Ergebnis als fehlend.

**Lesezeichen.** Der Zielbrowser muss geschlossen sein. Bei Firefox trägt der Helfer die Lesezeichen in einer einzigen Transaktion in `places.sqlite` ein und hält währenddessen die Profilsperre von Firefox; bei Browsern auf Grundlage von Chromium ergänzt er die Datei `Bookmarks`. Zuvor entsteht jeweils eine Kopie mit der Endung `.vor-umzug`. Bereits vorhandene Adressen werden nicht erneut eingetragen. Ist der Aufbau unbekannt oder wurde der Browser noch nie gestartet, entsteht stattdessen „Lesezeichen von Windows.html“ mit einer Anleitung zum Importieren.

**Bericht.** Fehlende und umbenannte Dateien stehen in `~/.local/share/rastona/umzug`.

## 4 Grenzen

- Der Treiber `ntfs-3g` kann von OneDrive verwaltete Ordner und Dateien auch dann als unlesbar darstellen, wenn ihr Inhalt auf der Platte liegt. Sie erscheinen im Bericht als fehlend. UDisks bevorzugt in der Vorgabe den Kerneltreiber `ntfs3`, sofern vorhanden.
- War Windows im Ruhezustand oder mit „Schnellstart“ heruntergefahren, können zuletzt geänderte Dateien fehlen. Abhilfe: Windows einmal über „Neu starten“ beenden.
- Mit dem verschlüsselnden Dateisystem (EFS) geschützte Einzeldateien sind nicht lesbar.
- BitLocker-Laufwerke mit ausgesetztem Schutz („Clear Key“) kann `cryptsetup` erst ab Fassung 2.8.2 ohne Schlüssel öffnen; der Helfer verlangt stets einen Schlüssel.
- Zusatzströme (alternate data streams) und Zugriffsrechte von Windows werden nicht übernommen.
- Die Windows-Platte sollte erst gelöscht werden, wenn die kopierten Dateien stichprobenartig geöffnet wurden.

## 5 Prüfstand

Geprüft am 26. Dezember 2026 unter Ubuntu 24.04 auf virtuellem Bildschirm:

- Ein nachgebildetes NTFS-Laufwerk mit mehreren Konten, über UDisks 2.10 und `ntfs-3g` eingebunden: gesamter Ablauf mit Maus und Tastatur, zweiter Durchlauf ohne Doppelungen, Namenskonflikte, überlange Namen, OneDrive-Platzhalter, Abmelden. Die Prüfsumme des Laufwerksabbilds blieb nach dem ersten Umzug unverändert.
- 10 000 Dateien zu je 20 KB in 3,2 Sekunden, Wiederholung mit Vergleich des Inhalts in 3,0 Sekunden.
- Lesezeichen mit Firefox 162 (Paket von Linux Mint) und Chrome for Testing 159; beide zeigen den Ordner nach dem Start an, ein laufender Browser wird erkannt.
- Schreibweise des Wiederherstellungsschlüssels gegen `cryptsetup` 2.7 mit einem nachgebildeten BitLocker-Kopf.

Nicht geprüft sind echte Windows-Platten, das vollständige Öffnen eines BitLocker-Laufwerks (die Testumgebung enthält kein `dm-crypt`), der Treiber `ntfs3`, die Passwortabfrage des Systems, die übrigen genannten Browser, Flatpak- und Snap-Fassungen, andere Distributionen sowie echte Hardware.

## Quellen

1. The Linux Kernel Archives: [cryptsetup 2.3.0 Release Notes](https://cdn.kernel.org/pub/linux/utils/cryptsetup/v2.3/v2.3.0-ReleaseNotes), Unterstützung von BitLocker.
2. Phoronix: [Cryptsetup 2.8.2 Released With BitLocker Clear Key Support](https://phoronix.com/news/cryptsetup-2.8.2).
3. storaged.org: [UDisks, Configurable mount options](https://storaged.org/udisks/docs/mount_options.html).
4. Launchpad: [ntfs-3g, unsupported reparse point](https://bugs.launchpad.net/ubuntu/+source/ntfs-3g/+bug/1728354).
