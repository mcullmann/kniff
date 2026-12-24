import QtQuick
import QtQuick.Controls.Basic

Button {
    id: knopf
    property string bild: ""
    property bool betont: false
    readonly property color schrift: betont ? Thema.akzenttext : Thema.text
    Accessible.name: text
    padding: 8
    leftPadding: 13
    rightPadding: 13
    opacity: enabled ? 1 : .45
    contentItem: Row {
        spacing: 8
        Bild {
            visible: knopf.bild !== ""
            anchors.verticalCenter: parent.verticalCenter
            width: 18; height: 18
            zeichen: knopf.bild
            farbe: knopf.schrift
        }
        Schrift {
            visible: text !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: knopf.text
            color: knopf.schrift
        }
    }
    background: Rectangle {
        radius: Thema.ecke
        color: knopf.betont ? Qt.lighter(Thema.akzent, knopf.hovered ? 1.12 : 1) : Qt.alpha(Thema.text, knopf.down ? .24 : knopf.hovered ? .16 : .09)
        border.width: knopf.activeFocus ? 2 : 0
        border.color: Thema.akzent
    }
    Keys.onReturnPressed: clicked()
}
