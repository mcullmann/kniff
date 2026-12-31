import QtQuick
import ".."

// Ein Schüler zum Anklicken: Tier und Name.
Rectangle {
    id: feld
    property string tier: ""
    property string name: ""
    property bool betont: false
    signal nimm()
    height: 142
    radius: Math.max(12, Thema.ecke)
    color: Qt.alpha(betont ? Thema.akzent : Thema.text, maus.containsMouse ? .2 : betont ? .12 : .055)
    border.width: activeFocus ? 3 : 1
    border.color: activeFocus || betont ? Thema.akzent : Qt.alpha(Thema.text, .1)
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: name
    Accessible.onPressAction: nimm()
    Keys.onReturnPressed: nimm()
    Keys.onEnterPressed: nimm()
    Keys.onSpacePressed: nimm()
    Tierbild { visible: feld.tier !== ""; anchors.horizontalCenter: parent.horizontalCenter; y: 14; width: 80; tier: feld.tier }
    Bild { visible: feld.tier === ""; anchors.horizontalCenter: parent.horizontalCenter; y: 24; width: 60; height: 60; zeichen: "plus"; farbe: Thema.akzent }
    Satz { y: 102; x: 6; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; px: 18; font.weight: Font.Bold; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: feld.name }
    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: feld.nimm() }
}
