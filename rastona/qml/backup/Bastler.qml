import QtQuick
import QtQuick.Layouts
import "../dateien"

// Alles, was Laien nicht brauchen. Erscheint mit dem Schalter „Für Experten“ in den Einstellungen.
Karte {
    id: b
    readonly property var e: D.w.e
    abstand: 14
    component Zahl: RowLayout {
        id: zr
        property int wert: 0
        property int von: 0
        property int bis: 999
        property int sprung: 1
        property string einheit: ""
        signal neu(int w)
        spacing: 2
        Taster { hoehe: 28; zeichen: "minus"; enabled: zr.wert > zr.von; onClicked: zr.neu(Math.max(zr.von, zr.wert - zr.sprung)) }
        T { Layout.preferredWidth: 66; horizontalAlignment: Text.AlignHCenter; text: zr.wert + zr.einheit }
        Taster { hoehe: 28; zeichen: "plus"; enabled: zr.wert < zr.bis; onClicked: zr.neu(Math.min(zr.bis, zr.wert + zr.sprung)) }
    }
    component Text1: Feld { property string schluessel; Layout.fillWidth: true; font.family: "monospace"; text: b.e[schluessel]; onEditingFinished: if (text !== b.e[schluessel]) D.stelle(schluessel, text) }
    T { text: "Für Experten"; font.pixelSize: 16; font.weight: Font.DemiBold }
    Zeilenwahl { name: "Alte Stände von selbst entfernen"; hilfe: "Aus heißt: Jeder Stand bleibt. An gelten die Zahlen darunter. Ist ein Backup plötzlich viel kleiner, entfernt Rastona nichts."; Schalter { an: b.e.ausduennen; onGeklickt: D.stelle("ausduennen", !an) } }
    GridLayout {
        columns: 2; columnSpacing: 26; rowSpacing: 4
        Layout.leftMargin: 14
        Repeater {
            model: [["letzte", "Die letzten"], ["tage", "Je Tag einer, für Tage"], ["wochen", "Je Woche einer, für Wochen"], ["monate", "Je Monat einer, für Monate"], ["jahre", "Je Jahr einer, für Jahre"]]
            RowLayout {
                required property var modelData
                T { Layout.preferredWidth: 180; text: modelData[1]; color: F.neben }
                Zahl { wert: b.e.behalten[modelData[0]]; onNeu: w => D.stelle("behalten", Object.assign({}, b.e.behalten, { [modelData[0]]: w })) }
            }
        }
    }
    Zeilenwahl { name: "Dateien je Probe"; hilfe: "So viele zufällige Dateien holt Rastona nach jedem Backup zurück."; Zahl { wert: b.e.probe; von: 1; bis: 500; sprung: wert >= 50 ? 50 : 5; onNeu: w => D.stelle("probe", w) } }
    Zeilenwahl { name: "Gründlich prüfen alle"; hilfe: "Prüft den Aufbau und liest eine Stichprobe von 2 GB. 0 heißt nie. Nicht bei Speicher im Netz."; Zahl { wert: b.e.pruefen; einheit: " Tage"; sprung: 10; onNeu: w => D.stelle("pruefen", w) } }
    Zeilenwahl { name: "Erinnern nach"; hilfe: "0 heißt nie."; Zahl { wert: b.e.erinnern; einheit: " Tagen"; sprung: 7; onNeu: w => D.stelle("erinnern", w) } }
    Zeilenwahl { name: "Auch im Akkubetrieb"; Schalter { an: b.e.akku; onGeklickt: D.stelle("akku", !an) } }
    Zeilenwahl { name: "Zwischenspeicher, Papierkorb und Spiele auslassen"; Schalter { an: b.e.muell; onGeklickt: D.stelle("muell", !an) } }
    Zeilenwahl { name: "Verdichten"; Taster { klappt: true; wort: ({ auto: "Normal", off: "Aus", max: "Stark" })[b.e.dichte]; onClicked: D.stelle("dichte", ({ auto: "max", max: "off", off: "auto" })[b.e.dichte]) } }
    Zeilenwahl { name: "Tempo beim Hochladen höchstens"; hilfe: "Gilt auch für Platten. 0 heißt unbegrenzt."; Zahl { wert: b.e.hoch; bis: 1000000; sprung: 500; einheit: " kB/s"; onNeu: w => D.stelle("hoch", w) } }
    Zeilenwahl { name: "Tempo beim Herunterladen höchstens"; Zahl { wert: b.e.runter; bis: 1000000; sprung: 500; einheit: " kB/s"; onNeu: w => D.stelle("runter", w) } }
    ColumnLayout {
        spacing: 5
        T { text: "Eigener Befehl vorher"; font.pixelSize: 14 }
        Absatz { color: F.neben; font.pixelSize: 12; text: "Zum Beispiel eine Datenbank ausgeben. Schlägt er fehl, sichert Rastona nichts." }
        Text1 { schluessel: "vorher" }
        T { text: "Eigener Befehl danach"; font.pixelSize: 14 }
        Text1 { schluessel: "nachher" }
    }
    Absatz { color: F.neben; font.pixelSize: 12; text: "Im Terminal: „rastona backup hilfe“. Mit „rastona backup restic -- BEFEHL“ erreichst du alles, was restic kann, etwa mount, diff oder copy. Adresse und Passwort setzt Rastona ein." }
}
