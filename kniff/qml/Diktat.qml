import QtQuick
import QtQuick.Layouts

// Erklärt das Diktieren und lädt beim ersten Mal die Spracherkennung.
FocusScope {
    id: feld
    readonly property int breite: 500
    readonly property int hoehe: spalte.implicitHeight + 36
    readonly property var d: Ideen.diktat
    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
        spacing: 12
        Ueberschrift { text: feld.d.lage === "bereit" ? "Diktieren ist bereit" : "Diktieren: sprechen statt tippen" }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: feld.d.lage === "bereit" ? "Klick in ein Textfeld, halte Win und H gedrückt und sprich. Lässt du los, steht der Text da."
                : "Dafür lädt Kniff einmal eine Spracherkennung aus dem Internet (195 MB). Danach geht alles auf diesem Rechner; deine Stimme bleibt hier."
        }
        Fortschritt { visible: feld.d.lage === "laedt"; Layout.fillWidth: true; to: 100; value: feld.d.prozent }
        Schrift { visible: feld.d.fehler !== ""; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: feld.d.fehler }
        RowLayout {
            spacing: 8
            Knopf {
                focus: true
                visible: feld.d.lage === "fehlt"
                betont: true
                text: feld.d.fehler ? "Noch einmal versuchen" : "Jetzt laden"
                onClicked: Ideen.diktatLaden()
            }
            Schrift { visible: feld.d.lage === "laedt"; text: feld.d.prozent + " % geladen. Du kannst weiterarbeiten." }
            Knopf { visible: feld.d.lage !== "laedt"; text: feld.d.lage === "bereit" ? "Gut" : "Später"; onClicked: K.klappe_zu() }
        }
    }
}
