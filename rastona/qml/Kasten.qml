import QtQuick

// Grundfläche aller Klappen: Farbe oder Milchglas, Rand, Lichtkante und Schatten.
Item {
    id: kasten
    property int ecke: Thema.radius
    property string fest: ""        // Seiten, die am Bildschirmrand oder an der Leiste anliegen: l, r, o, u
    property point ort: Qt.point(-1, -1)    // Lage auf dem Bildschirm; dann scheint das Hintergrundbild weich durch
    property size mass: Qt.size(width, height)     // Größe des Milchglases; wächst die Fläche gerade, wird es solange nur gestreckt
    default property alias inhalt: innen.data
    function mehr(seite) { return fest.includes(seite) ? ecke + 2 : 0; }
    BorderImage {
        visible: K.skin.klappe.schatten > 0
        anchors.fill: parent
        anchors { leftMargin: -24 - kasten.mehr("l"); rightMargin: -24 - kasten.mehr("r"); topMargin: -24 - kasten.mehr("o"); bottomMargin: -24 - kasten.mehr("u") }
        source: "image://rastona/schatten/" + kasten.ecke + "/" + Math.round(K.skin.klappe.schatten * 100)
        border { left: 26 + kasten.ecke; right: 26 + kasten.ecke; top: 26 + kasten.ecke; bottom: 26 + kasten.ecke }
    }
    Image {
        visible: kasten.ort.x >= 0
        anchors.fill: parent
        cache: false
        source: visible && width > 0 && height > 0 ? "image://rastona/klappe/" + [kasten.ort.x, kasten.ort.y, Math.round(kasten.mass.width), Math.round(kasten.mass.height), kasten.ecke, kasten.fest || "-", K.lage.stand].join("/") : ""
    }
    Rectangle {
        visible: kasten.ort.x < 0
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
    property bool beschnitten: false        // nur der Inhalt, nicht der Schatten
    Item { id: innen; anchors.fill: parent; clip: kasten.beschnitten }
}
