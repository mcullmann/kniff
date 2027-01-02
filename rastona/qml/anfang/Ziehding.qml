import QtQuick
import ".."

// Etwas, das man mit gedrückter Taste trägt. Liegt es beim Loslassen in keinem Ziel, gleitet es an seinen Platz zurück.
Item {
    id: ding
    property string bild: "blatt"
    property string name: ""
    property color farbe: Thema.text
    property point zuhause: Qt.point(0, 0)
    readonly property alias getragen: griff.drag.active
    signal losgelassen(real mx, real my)     // Mitte, gemessen im Elternteil
    signal angeklickt()
    width: Anfang.gross ? 146 : 116; height: 96
    x: zuhause.x; y: zuhause.y
    z: getragen ? 5 : 1
    scale: getragen ? 1.08 : 1
    function heim() { x = Qt.binding(() => zuhause.x); y = Qt.binding(() => zuhause.y); }
    Behavior on x { enabled: !griff.pressed; NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
    Behavior on y { enabled: !griff.pressed; NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
    Rectangle { anchors.fill: parent; radius: 8; color: Qt.alpha(Thema.akzent, ding.getragen ? .35 : griff.containsMouse ? .2 : 0) }
    Bild { anchors.horizontalCenter: parent.horizontalCenter; y: 8; width: 50; height: 50; zeichen: ding.bild; farbe: ding.farbe }
    Satz { y: 64; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: ding.name; px: 15; wrapMode: Text.NoWrap; elide: Text.ElideRight }
    MouseArea {
        id: griff
        anchors.fill: parent
        hoverEnabled: true
        drag.target: ding
        drag.threshold: 4
        Accessible.role: Accessible.Button
        Accessible.name: ding.name
        property bool zog: false
        onPressed: zog = false
        onPositionChanged: if (drag.active) zog = true
        onReleased: if (zog) ding.losgelassen(ding.x + ding.width / 2, ding.y + ding.height / 2); else ding.angeklickt()
        onCanceled: ding.heim()
    }
}
