import QtQuick
import QtQuick.Controls.Basic

// Kleiner runder Knopf für Räume. Mit Zahl steht davor, als wievielter er drankommt.
Button {
    id: m
    property bool gewaehlt: false
    property string zahl: ""
    property string bild: ""
    padding: 6
    leftPadding: zahl !== "" ? 6 : 11
    rightPadding: 11
    Accessible.name: zahl !== "" ? zahl + ": " + text : text
    Accessible.checkable: true
    Accessible.checked: gewaehlt
    contentItem: Row {
        spacing: 6
        Rectangle { visible: m.zahl !== ""; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; radius: 9; color: Thema.akzenttext; Schrift { anchors.centerIn: parent; text: m.zahl; font.pixelSize: 11; font.weight: Font.Bold; color: Thema.akzent } }
        Bild { visible: m.bild !== ""; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; zeichen: m.bild; farbe: m.gewaehlt ? Thema.akzenttext : Thema.text }
        Schrift { visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; text: m.text; font.pixelSize: 13; color: m.gewaehlt ? Thema.akzenttext : Thema.text }
    }
    background: Rectangle {
        radius: height / 2
        color: m.gewaehlt ? Thema.akzent : Qt.alpha(Thema.text, m.down ? .24 : m.hovered ? .16 : .09)
        border.width: m.activeFocus ? 2 : 0
        border.color: m.gewaehlt ? Thema.text : Thema.akzent
    }
    Keys.onReturnPressed: clicked()
}
