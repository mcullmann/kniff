import QtQuick
import QtQuick.Controls.Basic
import ".."

// Großer Knopf mit großer Schrift: leicht zu treffen, auch wenn die Hand noch unsicher ist.
Button {
    id: knopf
    property string bild: ""
    property bool betont: false
    property int px: 18
    readonly property color schrift: betont ? Thema.akzenttext : Thema.text
    Accessible.name: text
    padding: 12
    leftPadding: 20
    rightPadding: 20
    contentItem: Item {
        implicitWidth: reihe.implicitWidth
        implicitHeight: reihe.implicitHeight
        Row {
            id: reihe
            anchors.centerIn: parent
            spacing: 10
            Bild { visible: knopf.bild !== ""; anchors.verticalCenter: parent.verticalCenter; width: 22; height: 22; zeichen: knopf.bild; farbe: knopf.schrift }
            Satz { visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; text: knopf.text; px: knopf.px; color: knopf.schrift; wrapMode: Text.NoWrap; font.weight: knopf.betont ? Font.DemiBold : Font.Normal }
        }
    }
    background: Rectangle {
        radius: Math.max(8, Thema.ecke)
        color: knopf.betont ? Qt.lighter(Thema.akzent, knopf.hovered ? 1.12 : 1) : Qt.alpha(Thema.text, knopf.down ? .24 : knopf.hovered ? .16 : .09)
        border.width: knopf.activeFocus ? 3 : 0
        border.color: knopf.betont ? Thema.text : Thema.akzent
    }
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
}
