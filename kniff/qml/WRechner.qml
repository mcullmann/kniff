import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Mein Rechner"
    readonly property var r: Widgets.rechner
    spacing: 8
    Repeater {
        model: [{ name: "Prozessor", wert: feld.r.last, text: feld.r.last + " %" },
                { name: "Arbeitsspeicher", wert: feld.r.speicher, text: feld.r.speicher + " %" },
                { name: "Festplatte", wert: feld.r.platte, text: feld.r.frei }]
        ColumnLayout {
            required property var modelData
            spacing: 4
            RowLayout {
                Schrift { Layout.fillWidth: true; text: modelData.name; font.pixelSize: 13 }
                Schrift { text: modelData.text; font.pixelSize: 13; color: Thema.neben }
            }
            Rectangle {
                Layout.fillWidth: true
                height: 6; radius: 3
                color: Qt.alpha(Thema.text, .15)
                Rectangle { height: 6; radius: 3; width: parent.width * modelData.wert / 100; color: modelData.wert >= 90 ? "#ff6a3d" : Thema.akzent }
            }
        }
    }
}
