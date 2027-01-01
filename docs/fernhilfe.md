# Fernhilfe

Das Widget „Fernhilfe“ ermöglicht es einer vertrauten Person, den Bildschirm eines Rechners aus der Ferne zu sehen und zu bedienen. Die Einrichtung erfolgt einmalig, in der Regel durch den Helfer. Danach entscheidet die Person am Rechner mit einem Klick, ob der Zugriff möglich ist. „Aus“ bedeutet, dass das Fernwartungsprogramm nicht läuft, und trennt auch eine bestehende Verbindung.

![Widget „Fernhilfe“: Zugriff aus, erlaubt, jemand verbunden](bilder/fernhilfe.png)

## 1 Grundlage

Die Übertragung übernimmt [RustDesk](https://rustdesk.com/) (AGPL-3.0), ein quelloffenes Gegenstück zu TeamViewer. Es ist für Linux, Windows, macOS, Android und iOS verfügbar und kommt ohne Freigabe am Router aus. Rastona verwendet die Pakete des Herstellers unverändert und steuert deren systemd-Dienst.

| Bestandteil | Aufgabe | Rechte |
|---|---|---|
| `rastona/fernhilfe.py`, `rastona/qml/WFernhilfe.qml` | Anzeige, Einrichtungsformular, Meldung | angemeldetes Konto |
| `paket/fernhilfe` | lädt RustDesk, setzt das Passwort, nimmt alles zurück | Verwaltungsrechte, mit Passwortabfrage |
| `paket/fernhilfe-schalter` | schaltet ein und aus | Verwaltungsrechte, ohne Passwortabfrage für die am Rechner angemeldete Person |

## 2 Bedienung

1. Am Rechner, dem geholfen werden soll: Widget „Fernhilfe“ hinzufügen, Namen des Helfers und ein Passwort eintragen, „Einrichten“ wählen. Das System fragt einmal nach dem Passwort des Rechners.
2. Der Helfer notiert die angezeigte Nummer und das Passwort und richtet auf dem eigenen Gerät RustDesk ein.
3. Im Bedarfsfall wählt die Person „Zugriff erlauben“. Der Helfer verbindet sich mit Nummer und Passwort.
4. „Zugriff beenden“ trennt die Verbindung und schaltet RustDesk aus.

| Option | Vorgabe | Wirkung |
|---|---|---|
| Wer hilft? | leer | Name in den Texten des Widgets; keine Prüfung der Identität |
| Zugriff endet von selbst | nach 4 Stunden | 1, 4 oder 12 Stunden oder nie. Mit Frist ist der Zugriff nach einem Neustart aus, ohne Frist bleibt er erhalten. Eine laufende Verbindung wird bei Fristende nicht unterbrochen; ausgeschaltet wird nach ihrem Ende |
| Bescheid sagen, wenn sich jemand verbindet | an | Meldung mit der Schaltfläche „Zugriff beenden“ |

## 3 Verfahren

**Einschalten.** Der Schalter legt eine Marke an (`/run/rastona-fernhilfe-an` mit Frist, `/var/lib/rastona-fernhilfe/an` ohne), startet den Dienst `rustdesk` und stellt für die Frist einen Zeitgeber von systemd.

**Ausschalten.** Der Schalter entfernt die Marken, beendet alle Vorgänge von RustDesk mit `SIGKILL`, hält den Dienst an und trägt in den RustDesk-Einstellungen vorhandener Konten `stop-service = 'Y'` ein. Der letzte Schritt ist erforderlich, weil ein geöffnetes RustDesk-Fenster sonst auch ohne Dienst Verbindungen annimmt.

**Sperre gegen unbeabsichtigten Start.** Eine Ergänzung des Dienstes (`/etc/systemd/system/rustdesk.service.d/rastona.conf`) bindet den Start an das Vorhandensein einer Marke. Weder ein Neustart noch eine Aktualisierung von RustDesk öffnet den Zugriff.

**Anzeige.** Der Zustand wird alle drei Sekunden an den laufenden Vorgängen abgelesen und nicht aus einer gespeicherten Einstellung übernommen. Ein auf anderem Weg gestartetes RustDesk erscheint daher ebenfalls als erlaubter Zugriff. Abgefragt wird nur, solange das Widget vorhanden ist.

## 4 Sicherheitsabwägungen

| Gegenstand | Entscheidung und Folge |
|---|---|
| Ein- und Ausschalten ohne Passwort | Die Person soll mit einem Klick entscheiden können. Die Berechtigung gilt nur für die aktive Sitzung am Rechner und nur nach einer Einrichtung mit Passwort. Programme, die im selben Konto laufen, können den Schalter ebenfalls aufrufen; ohne das Passwort des Helfers entsteht daraus kein Zugriff |
| Anmeldung allein mit festem Passwort | Einmalpasswörter und die Rückfrage „Annehmen?“ sind abgeschaltet, weil Anrufer bei Betrugsversuchen zu beidem drängen könnten. Das Widget rät zudem, bei Anrufen Fremder aufzulegen |
| Passwort | mindestens acht Zeichen; der Vorschlag umfasst rund 59 Bit. Rastona speichert es nicht. RustDesk nimmt es nur als Aufrufargument entgegen; während der Einrichtung ist es deshalb kurzzeitig in der Prozessliste des Rechners sichtbar |
| Sichtbarkeit einer Verbindung | RustDesk zeigte im Versuch nach einer Anmeldung mit Passwort kein Fenster. Widget und Meldung weisen deshalb selbst darauf hin |
| Umfang des Zugriffs | Der Helfer sieht und bedient alles, was die angemeldete Person sieht und bedient; RustDesk überträgt auch Dateien und die Zwischenablage |
| Vermittlung | Den Verbindungsaufbau vermittelt der Server von RustDesk. Er erfährt Nummer und IP-Adresse. Nach Angabe des Herstellers ist die Übertragung Ende-zu-Ende verschlüsselt; dies wurde hier nicht geprüft. Ein eigener Server lässt sich in RustDesk eintragen |
| Herkunft des Programms | Rastona lädt eine festgelegte Fassung und vergleicht sie mit einer hinterlegten SHA-256-Prüfsumme. Neue Fassungen gelangen mit einem Update von Rastona auf den Rechner; das Widget bietet dann „RustDesk aktualisieren“ an |

Die verwendete Fassung 1.5.0 enthält die Korrektur zu CVE-2026-57850 (betroffen sind Fassungen vor 1.4.9). Firewall und Router werden nicht verändert. Die Anschlüsse nennt [Fehlersuche](fehlersuche.md), Abschnitt 4.

## 5 Grenzen

- Ein Versuch mit falschem Passwort wird abgewiesen, erscheint aber bis zum Abbruch ebenfalls als „Jemand ist verbunden“.
- Erforderlich sind systemd, Polkit und ein x86-64- oder ARM64-Rechner mit apt, dnf, zypper oder pacman (Arch nur x86-64).
- RustDesk unterstützt Wayland nur eingeschränkt; Rastona verwendet X11.
- Ist der Rechner ausgeschaltet oder im Ruhezustand, ist keine Hilfe möglich.

## 6 Entfernen

Mit Rastona wird auch die Fernhilfe zurückgenommen: Zugriff aus, Ergänzung des Dienstes und Ablage entfernt. RustDesk selbst wird beim vollständigen Zurücksetzen (`--zurueck`) entfernt, sofern es durch Rastona hinzukam. War es vorher vorhanden, bleibt es ausgeschaltet stehen und lässt sich in RustDesk wieder einschalten. Ist zusätzlich das Paket Rastona-Widgets eingerichtet, bleibt die Fernhilfe bestehen, bis auch dieses entfernt ist. Von Hand (Terminal des betroffenen Rechners):

```
sudo /usr/share/rastona/fernhilfe weg
```

## 7 Prüfstand

Geprüft am 1. Januar 2027 mit RustDesk 1.5.0 unter Ubuntu 24.04 in Containern mit systemd, LightDM und virtuellem Bildschirm:

| Prüfung | Ergebnis |
|---|---|
| Einrichten | etwa 20 Sekunden, danach ausgeschaltet |
| Verbindung eines zweiten Rechners mit Passwort | Bild der Sitzung sichtbar |
| Ausschalten während der Verbindung | nach 0,12 Sekunden getrennt; kein Vorgang und kein offener Anschluss verblieben |
| Falsches Passwort | abgewiesen |
| Dienststart von Hand, erneute Paketeinrichtung und offenes RustDesk-Fenster im Zustand „aus“ | kein Zugriff |
| Neustart | mit Frist aus, ohne Frist weiterhin erlaubt |
| Fristende während einer Verbindung | Ausschalten erst nach deren Ende |
| Schalteraufruf von außerhalb der angemeldeten Sitzung, ohne Passwort | abgewiesen |
| Entfernen von Rastona | Zugriff aus, keine Reste der Fernhilfe |
| Rastona und Rastona-Widgets nacheinander entfernt | Fernhilfe bleibt bis zum zweiten Paket bestehen, danach keine Reste |

Nicht geprüft sind Linux Mint selbst, Fedora, Arch und openSUSE, ARM64, Wayland, echte Hardware, die Verbindung über den Vermittlungsserver von RustDesk (im Versuch direkt über die IP-Adresse) sowie das Zurücknehmen bei zuvor vorhandenem RustDesk.
