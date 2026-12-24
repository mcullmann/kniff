import QtQuick
import org.kde.kirigami as Kirigami

Rectangle {
    property alias text: wort.text
    property color schrift: "black"
    property int groesse: 13
    implicitWidth: Math.max(wort.implicitWidth + 14, groesse + 12)
    implicitHeight: groesse + 12
    radius: 5
    color: Qt.alpha(schrift, .10)
    border.color: Qt.alpha(schrift, .55)
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 3; rightMargin: 3; bottomMargin: 1 }
        height: 2
        color: Qt.alpha(parent.schrift, .45)
    }
    Text {
        id: wort
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -1
        color: parent.schrift
        font.family: Kirigami.Theme.defaultFont.family
        font.pixelSize: parent.groesse
        font.weight: Font.DemiBold
    }
}
