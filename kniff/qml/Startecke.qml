import QtQuick
import QtQuick.Window

// Liegt die Leiste nicht unten, führt die Ecke unten links trotzdem zum Startmenü: Zu sehen ist nichts,
// bis die Maus in der Ecke ankommt. Dann leuchtet dort der Startknopf auf.
Window {
    id: ecke
    required property var lage
    readonly property bool wach: maus.containsMouse
    readonly property int seite: wach ? 56 : 4
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
    title: "Kniff-Startecke"
    color: "transparent"
    visible: lage.seite !== "unten" && !K.vollbild
    width: seite
    height: seite
    x: lage.schirm.x
    y: lage.schirm.y + lage.schirm.height - seite
    Lichtecke {
        visible: ecke.wach
        y: ecke.height
        weite: 56
        farbe: K.skin.startknopf[1]
    }
    Rectangle {
        visible: ecke.wach
        x: 6; y: ecke.height - height - 6
        width: 42; height: 42
        radius: Thema.ecke
        color: Thema.grund
        border.color: Thema.akzent
        Bild {
            anchors.centerIn: parent
            width: 24; height: 24
            source: "image://kniff/start/" + hex(K.skin.startknopf[0]) + "/" + hex(K.skin.startknopf[1])
        }
    }
    MouseArea {
        id: maus
        anchors.fill: parent
        hoverEnabled: true
        onClicked: K.zeige("start")
        Accessible.role: Accessible.Button
        Accessible.name: "Start"
    }
}
