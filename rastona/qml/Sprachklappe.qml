import QtQuick
import QtQuick.Layouts

// Erklärt die Sprachsteuerung, schaltet sie ein und lädt beim ersten Mal die Spracherkennung.
FocusScope {
    id: feld
    readonly property int breite: 560
    readonly property int hoehe: spalte.implicitHeight + 36
    readonly property var s: JSON.parse(Sprache.stand)
    readonly property var d: Ideen.diktat
    readonly property var modell: JSON.parse(Ideen.diktatModelle).find(m => m.id === d.modell) || null
    readonly property bool bereit: s.an && d.lage !== "fehlt" && d.lage !== "laedt"
    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
        spacing: 12
        Ueberschrift { text: feld.bereit ? "Dein Rechner hört auf dich" : "Mit dem Rechner sprechen" }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: !feld.modell ? "Für diesen Rechner gibt es noch keine Spracherkennung."
                : feld.bereit ? R.werte["sprache.immer"] ? "Sag „" + feld.s.wort + "“ und dann, was du willst." : (Werk.tasten.sprachsteuerung || ["die Taste"]).join(" + ") + (R.werte["diktat.taste"] === "tippen" ? " drücken, sprechen, noch einmal drücken." : " halten, sprechen, loslassen.")
                : "Du sagst, was passieren soll, und Rastona tut es. Einfache Befehle versteht dein Rechner selbst. Deine Stimme bleibt hier."
        }
        Sprachbeispiele { Layout.fillWidth: true }
        Schrift {
            visible: feld.s.an && feld.d.lage === "fehlt" && feld.modell !== null
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: "Dafür lädt Rastona einmal eine Spracherkennung aus dem Internet."
        }
        Fortschritt { visible: feld.d.lage === "laedt"; Layout.fillWidth: true; to: 100; value: feld.d.prozent }
        Schrift { visible: feld.d.fehler !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: feld.d.fehler }
        RowLayout {
            spacing: 8
            Knopf { focus: true; visible: !feld.s.an && feld.modell !== null; betont: true; text: "Einschalten"; bild: "mikrofon"; onClicked: Sprache.schalte(true) }
            Knopf {
                visible: feld.s.an && feld.d.lage === "fehlt" && feld.modell !== null
                betont: true
                text: feld.d.fehler ? "Noch einmal versuchen" : feld.modell ? feld.modell.name + " laden (" + feld.modell.mb + " MB)" : ""
                onClicked: Ideen.diktatLaden()
            }
            Schrift { visible: feld.d.lage === "laedt"; text: feld.d.prozent + " % geladen. Du kannst weiterarbeiten." }
            Knopf { text: feld.bereit ? "Gut" : "Später"; onClicked: K.klappe_zu() }
            Item { Layout.fillWidth: true }
            Knopf { visible: feld.s.an; text: "Mehr einstellen"; onClicked: K.tue("einstellungen-sprache") }
        }
    }
}
