import QtQuick
import QtQuick.Window

// Live-Untertitel: heller Text auf dunklem Grund wie im Fernsehen, höchstens drei Zeilen. Klicks gehen hindurch.
Window {
    id: w
    title: "Rastona-Untertitel"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    height: Math.ceil(mass.height * 3) + 24
    visible: D.text !== ""
    readonly property int groesse: D.groesse
    FontMetrics { id: mass; font: schrift.font }
    Rectangle {
        id: kasten
        anchors { horizontalCenter: parent.horizontalCenter; bottom: D.werte.untertitelort === "oben" ? undefined : parent.bottom; top: D.werte.untertitelort === "oben" ? parent.top : undefined }
        width: Math.min(parent.width, schrift.implicitWidth + 40)
        height: Math.min(3, Math.max(1, schrift.lineCount)) * (schrift.contentHeight / Math.max(1, schrift.lineCount)) + 20
        radius: 10
        color: Qt.rgba(0, 0, 0, .86)
        Item {          // schneidet ganze Zeilen ab, nicht halbe
            anchors { fill: parent; leftMargin: 20; rightMargin: 20; topMargin: 10; bottomMargin: 10 }
            clip: true
            Text {
                id: schrift
                width: w.width - 40
                anchors.bottom: parent.bottom
                textFormat: Text.StyledText
                wrapMode: Text.Wrap
                text: D.text
                color: "white"
                font { family: D.farben.schrift; pixelSize: w.groesse }
                Accessible.role: Accessible.StaticText
                Accessible.name: text
            }
        }
    }
}
