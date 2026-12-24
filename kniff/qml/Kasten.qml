import QtQuick

// Grundfläche aller Klappen: Farbe, Rand, Lichtkante und Schatten.
Item {
    id: kasten
    property int ecke: Thema.radius
    default property alias inhalt: innen.data
    BorderImage {
        visible: K.skin.klappe.schatten > 0
        anchors.fill: parent
        anchors.margins: -24
        source: "image://kniff/schatten/" + kasten.ecke + "/" + Math.round(K.skin.klappe.schatten * 100)
        border { left: 26 + kasten.ecke; right: 26 + kasten.ecke; top: 26 + kasten.ecke; bottom: 26 + kasten.ecke }
    }
    Rectangle {
        anchors.fill: parent
        radius: kasten.ecke
        color: Thema.grund
        border.width: 1
        border.color: Qt.tint(Thema.grund, Thema.rand)
        Rectangle {
            visible: K.skin.klappe.licht !== null
            x: Math.max(kasten.ecke, 1)
            width: parent.width - 2 * x
            height: 1
            color: K.skin.klappe.licht || "transparent"
        }
    }
    Item { id: innen; anchors.fill: parent }
}
