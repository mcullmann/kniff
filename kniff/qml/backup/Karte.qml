import QtQuick
import QtQuick.Layouts
import "../dateien"

Rectangle {
    default property alias kinder: innen.data
    property alias abstand: innen.spacing
    Layout.fillWidth: true
    implicitHeight: innen.implicitHeight + 32
    radius: F.ecke; color: F.karte; border.color: F.linie
    ColumnLayout { id: innen; x: 18; y: 16; width: parent.width - 36; spacing: 10 }
}
