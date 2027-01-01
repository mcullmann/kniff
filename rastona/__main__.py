"""rastona – Befehle für die Oberfläche Rastona.

  rastona liste                      alle Skins
  rastona setze NAME|NUMMER          Skin einschalten
  rastona anpassen                   alle Optionen des eingeschalteten Skins mit ihren Werten
  rastona anpassen OPTION=WERT ...   Optionen ändern, zum Beispiel: rastona anpassen leuchten=60 akzent=#ff8800
  rastona zuruecksetzen [OPTION ...] Werte des Skins wiederherstellen (ohne Angabe: alle)
  rastona einstellen                 alle Systemeinstellungen mit ihren Werten
  rastona einstellen NAME            zeigt einen Wert
  rastona einstellen NAME=WERT ...   Systemeinstellungen ändern, zum Beispiel: rastona einstellen nacht.an=an
  rastona einstellen NAME=           Vorgabe wiederherstellen
  rastona tue AKTION                 wie ein Tastendruck, zum Beispiel: start, links, ablage, sperren
  rastona setup NAME                 stellt ein Setup her: alle seine Programme, jedes an seinem Platz
  rastona setup                      zeigt alle Setups; --merke NAME speichert den jetzigen Stand, --zurueck nimmt den Wechsel zurück
  rastona neustart                   lädt die Oberfläche neu, offene Programme bleiben offen
  rastona sichern DATEI              alle Einstellungen in eine Datei schreiben
  rastona laden DATEI                gesicherte Einstellungen übernehmen; bei Befehlen und geändertem Schutz fragt Rastona vorher
  rastona laden DATEI --mit-befehlen dasselbe ohne Rückfrage, für eigene Skripte
  rastona dateien [ORDNER ...]       öffnet den Dateimanager
  rastona terminal [ORDNER]          öffnet ein Terminal
  rastona terminal --arbeitsplatz NAME  öffnet eine gespeicherte Aufteilung
  rastona terminal --server NAME     öffnet einen Server, auch mit seiner Nummer 1 bis 9
  rastona terminal -- BEFEHL ...     führt einen Befehl in einem eigenen Fenster aus
  rastona windows [DATEI]            öffnet ein Windows-Programm (.exe, .msi) mit Anleitung
  rastona umzug [ORDNER]             holt Dateien und Lesezeichen von einer Windows-Platte
  rastona webseite [ADRESSE]         macht aus einer Webseite ein eigenes Programm
  rastona handy [DATEI ...]          verbindet Handy und Rechner; mit Dateien: legt sie fürs Handy bereit
  rastona handy --code               zeigt den kopierten Text als QR-Code (mit „-“ dahinter: den Text aus der Eingabe)
  rastona fehlersuche [THEMA]        findet heraus, warum etwas nicht klappt; alle Themen zeigt: rastona fehlersuche hilfe
  rastona fehlersuche ports          welche Anschlüsse im Netz Rastona braucht
  rastona ki                         startet den KI-Helfer mit der gewählten Freigabestufe
  rastona ki stufe [NAME]            zeigt oder ändert sie: aus, reden, ordner, programme, alles
  rastona ki helfer                  zeigt alle KI-Helfer und welche schon installiert sind
  rastona ki einrichten NAME         installiert einen KI-Helfer und meldet ihn an, Schritt für Schritt
  rastona ki ordner [dazu|weg PFAD]  zeigt oder ändert die Ordner, die der KI-Helfer benutzen darf
  rastona ki aus                     beendet alle KI-Helfer und schaltet die KI ab
  rastona fresser [platte|ram|cpu] [ORDNER]
                                   zeigt, was Speicherplatz, Arbeitsspeicher und Prozessor füllt
  rastona verschluesseln [DATEI ...] Geheimfächer, Laufwerke und Dateien verschlüsseln; mit --oeffne FACH oder --schliesse [FACH]
  rastona bemalen [BILD]             malt Pfeile, Text und Textmarker auf ein Bild, schneidet es zu
  rastona schirmmalen                malt direkt auf den Bildschirm; noch einmal gerufen: beenden
  rastona schriften [holen|entfernen]
                                   Ersatz für die Schriften von Word
  rastona backup                     öffnet „Backup“; alles für das Terminal zeigt: rastona backup hilfe
  rastona backup jetzt               sichert sofort und prüft das Ergebnis
  rastona kinderzeit                 zeigt die Bildschirmzeit der Kinder
  sudo rastona kinderzeit mehr NAME MINUTEN
                                   legt Zeit nach; 0 nimmt für heute alles Nachgelegte zurück
  sudo rastona kinderzeit aus [NAME] schaltet die Grenze aus
  rastona pruefen                    zeigt, welche Bausteine fehlen und welcher Befehl sie holt
  rastona funktionen                 zeigt, was beim Einrichten dazukam, was abgewählt ist und welche Pakete dazugehören
  rastona --version                  Fassung
  rastona sitzung                    startet die Oberfläche (macht das Anmeldebild)
"""
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import skins, system, vonkniff  # noqa: E402
from rastona.einstellungen import Einstellungen, heikles, lies_sicherung, ohne_heikles, sichere  # noqa: E402


def rufe(was, *werte):
    """Sagt der laufenden Oberfläche Bescheid. Läuft keine, gilt die Änderung ab der nächsten Anmeldung."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    for name in ("Rastona", "Kniff"):       # Kniff: eine Sitzung von vor dem Update, die bis zum Abmelden weiterläuft und sich auch sperren lassen muss
        try:
            antwort = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
                f"io.github.mcullmann.{name}", f"/io/github/mcullmann/{name}", f"io.github.mcullmann.{name}", was,
                GLib.Variant("(s)", werte) if werte else None, None, Gio.DBusCallFlags.NO_AUTO_START, 10000)
            return antwort.unpack()[0] if antwort.n_children() else True
        except GLib.Error:
            continue
    return None


def main(a):
    if vonkniff.noetig():
        vonkniff.zieh_um()
    if not a or a[0] in ("-h", "--help", "hilfe"):
        print(__doc__)
        return 0
    if a[0] in ("-V", "--version", "fassung"):
        print("Rastona", system.fassung())
        return 0
    if a[0] in ("pruefen", "prüfen"):
        return system.pruefen()
    if a[0] == "funktionen":
        return system.zeige_funktionen()
    if a[0] == "sitzung":
        try:
            import PyQt6.sip  # noqa: F401
            from rastona import modell, sitzung  # noqa: F401
        except ImportError as f:
            return system.melde_fehlende(f"{type(f).__name__}: {f}")
        if not system.vorhanden("bef:openbox"):
            return system.melde_fehlende()
        vonkniff.anmeldung() if vonkniff.frisch() else None
        sitzung.main()
        return 0
    if a[0] == "dateien":
        from rastona import dateien
        return dateien.main(a[1:]) or 0
    if a[0] == "terminal":
        if not system.vorhanden("gir:Vte-2.91"):
            return system.melde_ersatz("gir:Vte-2.91")
        from rastona import terminal
        return terminal.main(a[1:])
    if a[0] == "setup":
        from rastona import setups
        return setups.main(a[1:])
    if a[0] == "schriften":
        from rastona import schriften
        return schriften.main(a[1:])
    if a[0] == "windows":
        from rastona import windows
        return windows.main(a[1:]) or 0
    if a[0] == "starter":          # Frage vor einem fremden Starter; ruft nur Rastona selbst auf
        from rastona import fremdstarter
        return fremdstarter.main(a[1:]) or 0
    if a[0] == "umzug":
        from rastona import umzug
        return umzug.main(a[1:]) or 0
    if a[0] == "webseite":
        from rastona import webseiten
        return webseiten.main(a[1:]) or 0
    if a[0] == "handy":
        from rastona import handy
        return handy.main(a[1:]) or 0
    if a[0] == "fehlersuche":
        from rastona import fehlersuche
        return fehlersuche.main(a[1:]) or 0
    if a[0] == "ki":
        from rastona import ki
        return ki.main(a[1:]) or 0
    if a[0] == "backup":
        from rastona import backup
        code = backup.main(a[1:])
        if code is None:
            from rastona import backupfenster
            code = backupfenster.main([x for x in a[1:] if x != "--fenster"])
        return code or 0
    if a[0] == "fresser":
        from rastona import fresser
        return fresser.main(a[1:]) or 0
    if a[0] == "verschluesseln" or a[0] == "verschlüsseln":
        from rastona import verschluesseln
        return verschluesseln.main(a[1:]) or 0
    if a[0] == "bemalen":
        from rastona import bemalen
        return bemalen.main(a[1:]) or 0
    if a[0] == "schirmmalen":
        from rastona import schirmmalen
        return schirmmalen.main(a[1:]) or 0
    if a[0] == "hilfsfenster":          # Lupe und Co.; ruft nur die Oberfläche auf
        from rastona import hilfsfenster
        return hilfsfenster.main(a[1:]) or 0
    if a[0] == "klickziele":            # Sprachsteuerung; ruft nur die Oberfläche auf
        from rastona import klickziele
        return klickziele.main(a[1:])
    if a[0] == "kinderzeit":
        from rastona import kinderzeit
        return kinderzeit.main(a[1:])
    if a == ["tue"]:        # ohne Aktion: alle Aktionen mit ihrem Namen, gruppiert wie unter „Tasten und Tipps“
        from rastona import tasten
        for gruppe, liste in tasten.AKTIONEN:
            print(gruppe)
            for aktion, name in liste:
                print(f"  {aktion:<26} {name}")
        return 0
    if a[0] == "tue" and len(a) == 2:
        ja = rufe("Tue", a[1])
        if not ja:
            print("Rastona läuft gerade nicht." if ja is None else f"Diese Aktion gibt es nicht: {a[1]}", file=sys.stderr)
        return 0 if ja else 1
    if a[0] == "neustart":
        return main(["tue", "neustart"])
    alle, e = skins.alle_skins(), Einstellungen()
    mit_befehlen = a[0] == "laden" and a[2:] == ["--mit-befehlen"]
    if a[0] in ("sichern", "laden") and (len(a) == 2 or mit_befehlen):
        try:
            if a[0] == "sichern":
                sichere(Path(a[1]).absolute(), e)
            else:
                neu = lies_sicherung(a[1])
                fremde = heikles(neu, e)
                if fremde and not mit_befehlen:
                    print("Diese Datei bringt Befehle mit oder ändert etwas, das du dir vorher ansehen solltest:")
                    for wo, b in fremde:
                        print(f"  {wo}: {b}")
                    if not sys.stdin.isatty() or input("Alles davon übernehmen? [j/N] ").strip().lower() not in system.JA:
                        neu = ohne_heikles(neu, e)
                        print("Geladen wird ohne diese Punkte.")
                e.uebernimm(neu)
                rufe("NeuLesen")
        except OSError as f:
            print(f"Diese Datei kann Rastona nicht {'schreiben' if a[0] == 'sichern' else 'lesen'}: {f.filename}", file=sys.stderr)
            return 1
        except ValueError as f:
            print("In dieser Datei stehen keine Einstellungen von Rastona." if type(f) is not ValueError else f, file=sys.stderr)
            return 1
        return 0
    if a[0] == "einstellen":
        from rastona import regelung
        eigene = regelung.gueltige(e["system"])
        vor = regelung.vorgaben(next((s for s in alle if s["id"] == e["skin"]), alle[-1]), e["system"])
        if len(a) == 1:
            for k, o in regelung.OPTIONEN.items():
                print(f"{'*' if k in eigene else ' '} {k:22} {skins.zeige(eigene.get(k, vor[k])):26} {o['name']}")
            return 0
        for teil in a[1:]:
            k, gleich, v = teil.partition("=")
            if not gleich and k in regelung.OPTIONEN:       # nur nachsehen
                print(skins.zeige(eigene.get(k, vor[k])))
                continue
            try:
                wert = regelung.aus_text(k, v) if v or k not in regelung.OPTIONEN else vor[k]
            except ValueError as f:
                print(f, file=sys.stderr)
                return 1
            e["system"].pop(k, None)
            if wert != vor[k]:
                e["system"][k] = wert
        if any("=" in t for t in a[1:]):
            e.speichern()
            rufe("NeuLesen")
        return 0
    if a[0] == "liste":
        for s in alle:
            print(f"{'*' if s['id'] == e['skin'] else ' '} {s['nummer']:2}  {s['id']:13} {s['beschreibung']}")
        return 0
    skin = next((s for s in alle if s["id"] == e["skin"]), alle[-1])
    eigen = skins.eigene(e["anpassungen"], skin["id"])
    if a[0] == "setze" and len(a) == 2:
        neu = next((s for s in alle if a[1].lower() in (s["id"], str(s["nummer"]), s["name"].lower())), None)
        if not neu:
            print(f"Diesen Skin gibt es nicht: {a[1]}", file=sys.stderr)
            return 1
        e["skin"] = neu["id"]
    elif a[0] == "anpassen" and len(a) == 1:
        for k, v in {**skins.standard(skin), **eigen}.items():
            print(f"{'*' if k in eigen else ' '} {k:16} {skins.zeige(v):12} {skins.OPTIONEN[k]['name']}")
        return 0
    elif a[0] == "anpassen":
        skins.selbst_gewaehlt(e, [t.partition("=")[0] for t in a[1:]])
        for teil in a[1:]:
            k, gleich, v = teil.partition("=")
            if not gleich:
                print(f"Bitte OPTION=WERT schreiben, nicht {teil}", file=sys.stderr)
                return 1
            try:
                wert = skins.pruefe(k, v, alle)
                skins.merkort(e["anpassungen"], skin["id"], k)[k] = wert
            except ValueError as f:
                print(f, file=sys.stderr)
                return 1
    elif a[0] == "zuruecksetzen":
        for k in a[1:]:
            if k not in skins.OPTIONEN:
                print(f"Diese Option gibt es nicht: {k}", file=sys.stderr)
                return 1
        skins.selbst_gewaehlt(e, a[1:] or eigen)
        for k in a[1:] or list(eigen):
            skins.merkort(e["anpassungen"], skin["id"], k).pop(k, None)
    else:
        print(__doc__)
        return 1
    e.speichern()
    rufe("NeuLesen")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
