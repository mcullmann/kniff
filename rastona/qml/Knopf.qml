import QtQuick
import QtQuick.Controls.Basic

Button {
    id: knopf
    property string bild: ""
    property bool betont: false
    property bool mittig: false        // Inhalt in die Mitte, wenn der Knopf breiter ist als er
    property color schrift: !enabled ? Thema.neben : betont ? Thema.akzenttext : Thema.text
    Accessible.name: text
    padding: 8
    leftPadding: 12
    rightPadding: 12
    contentItem: Item {
        implicitWidth: reihe.implicitWidth
        implicitHeight: reihe.implicitHeight
        Row {
            id: reihe
            x: knopf.mittig ? Math.max(0, (parent.width - width) / 2) : 0
            anchors.verticalCenter: parent.verticalCenter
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
    }
    background: Rectangle {
        radius: Thema.ecke
        color: !knopf.enabled ? Qt.alpha(Thema.text, .05) : knopf.betont ? Qt.lighter(Thema.akzent, knopf.hovered ? 1.12 : 1) : Qt.alpha(Thema.text, knopf.down ? .24 : knopf.hovered ? .16 : .09)
        Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
        border.width: knopf.activeFocus ? 2 : 0
        border.color: Thema.akzent
    }
    Keys.onReturnPressed: clicked()
}
