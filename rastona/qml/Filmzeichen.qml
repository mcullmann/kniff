import QtQuick
import QtQuick.Window

// Zählt vor einer Aufnahme herunter, mitten in dem, was gleich aufgenommen wird.
Window {
    required property var lage
    readonly property var ort: Film.stand.ort || lage.schirm
    title: "Rastona-Countdown"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    width: 188; height: 188
    x: ort.x + (ort.width - width) / 2
    y: ort.y + (ort.height - height) / 2
    visible: Film.stand.lage === "zaehlt" && Film.stand.zahl > 0
    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        Schrift { anchors.centerIn: parent; anchors.verticalCenterOffset: -10; text: Film.stand.zahl; font.pixelSize: 72; font.weight: Font.DemiBold }
        Schrift { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 12 } text: "Gleich geht es los"; font.pixelSize: 12; color: Thema.neben }
    }
}
