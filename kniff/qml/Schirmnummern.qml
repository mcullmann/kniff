import QtQuick
import QtQuick.Window

// Zeigt auf jedem Bildschirm kurz seine Nummer, damit man weiß, welcher welcher ist.
Window {
    id: fenster
    required property var modelData
    visible: false
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    x: modelData.x + 40
    y: modelData.y + 40
    width: 230
    height: 210
    Rectangle {
        anchors.fill: parent
        radius: 18
        color: Thema.akzent
        Column {
            anchors.centerIn: parent
            Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: fenster.modelData.nr; color: Thema.akzenttext; font.pixelSize: 110; font.weight: Font.Bold }
            Schrift { anchors.horizontalCenter: parent.horizontalCenter; width: 210; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: fenster.modelData.titel; color: Thema.akzenttext }
        }
    }
    Timer { id: weg; interval: 3000; onTriggered: fenster.visible = false }
    Connections { target: Schirme; function onNummern() { fenster.visible = true; weg.restart(); } }
}
