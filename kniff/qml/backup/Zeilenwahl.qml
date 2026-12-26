import QtQuick
import QtQuick.Layouts
import "../dateien"

// Name und Erklärung links, rechts ein Bedienteil
RowLayout {
    id: z
    property string name: ""
    property string hilfe: ""
    Layout.fillWidth: true
    spacing: 14
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 1
        T { Layout.fillWidth: true; text: z.name; font.pixelSize: 14 }
        Absatz { visible: z.hilfe; text: z.hilfe; color: F.neben; font.pixelSize: 12 }
    }
}
