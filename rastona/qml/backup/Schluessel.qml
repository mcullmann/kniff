import QtQuick
import QtQuick.Layouts
import "../dateien"

// Der Rettungsschlüssel zum Abschreiben oder Drucken. Weiter geht es erst, wenn eine Gruppe vom Zettel abgetippt ist.
ColumnLayout {
    id: s
    property string name: ""
    property var gruppen: []
    property int frage: 0
    readonly property bool fertig: gruppen.length > 0 && D.gruppeStimmt(frage, probe.text)
    function neu() { gruppen = D.neuerZettel(); frage = Math.floor(Math.random() * 8); probe.text = ""; }
    spacing: 12
    Absatz { text: "Vergisst du dein Passwort, öffnet dieser Schlüssel das Backup. Drucke den Zettel oder schreibe ihn ab. Lege ihn zu wichtigen Papieren, nicht neben den Rechner." }
    GridLayout {
        columns: 4; columnSpacing: 8; rowSpacing: 8
        Repeater {
            model: s.gruppen
            Rectangle {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                implicitHeight: 50; radius: F.klein; color: Qt.alpha(F.akzent, .12); border.color: F.linie
                T { x: 7; y: 4; text: index + 1; font.pixelSize: 10; color: F.neben }
                Text { textFormat: Text.PlainText; anchors.centerIn: parent; text: modelData; color: F.text; font.family: "monospace"; font.pixelSize: 19; font.weight: Font.Bold }
            }
        }
    }
    Knopf { text: "Zettel drucken"; onClicked: D.druckeZettel(s.name) }
    RowLayout {
        spacing: 10
        T { text: "Tippe zur Probe Gruppe " + (s.frage + 1) + " von deinem Zettel ab:"; font.pixelSize: 14 }
        Feld { id: probe; Layout.preferredWidth: 100; font.family: "monospace"; font.capitalization: Font.AllUppercase; maximumLength: 6; Accessible.name: "Gruppe vom Zettel" }
        Z { visible: s.fertig; zeichen: "haken"; farbe: "#2f9e62"; strich: 2.6 }
    }
}
