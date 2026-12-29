import QtQuick
import QtQuick.Controls.Basic

// Die Ordner auf dem Weg hierher nebeneinander, wie im Finder
Rectangle {
    id: e
    property var blick
    property var stand: []
    function lies() { stand = visible && blick ? D.elternspalten(blick.uri) : []; }
    readonly property int breite: 156
    readonly property var gezeigt: stand.slice(-Math.max(1, Math.floor(platz / breite)))
    property int platz: 320
    radius: F.ecke; color: Qt.alpha(F.karte, .78); border.color: Qt.alpha(F.linie, .9); clip: true
    onVisibleChanged: lies()
    onBlickChanged: lies()
    Connections { target: e.blick; function onOrtGeaendert() { e.lies(); } }
    Row {
        Repeater {
            model: e.gezeigt
            Item {
                id: sp
                required property var modelData
                required property int index
                width: e.breite; height: e.height
                ListView {
                    anchors { fill: parent; margins: 5; topMargin: 8 }
                    model: sp.modelData.zeilen; clip: true; boundsBehavior: Flickable.StopAtBounds
                    currentIndex: sp.modelData.zeilen.findIndex(x => x.an)
                    highlightMoveDuration: 0
                    onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
                    ScrollBar.vertical: Rollbalken {}
                    delegate: Rectangle {
                        id: ze
                        required property var modelData
                        width: ListView.view.width - 4; height: 30; radius: F.klein
                        color: modelData.an ? F.wahl : zm.containsMouse || zd.containsDrag ? F.kartenhauch : "transparent"
                        Symbol { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; ordner: true; farbe: ze.modelData.farbe }
                        T { x: 32; width: parent.width - 38; anchors.verticalCenter: parent.verticalCenter; text: ze.modelData.name; font.pixelSize: 12; font.weight: ze.modelData.an ? Font.DemiBold : Font.Normal }
                        MouseArea { id: zm; anchors.fill: parent; hoverEnabled: true; onClicked: e.blick.gehe(ze.modelData.uri) }
                        DropArea { id: zd; anchors.fill: parent; onDropped: d => { D.abgelegt(d.urls, ze.modelData.uri, 0); d.accept(Qt.CopyAction); } }
                    }
                }
                Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: F.linie }
            }
        }
    }
}
