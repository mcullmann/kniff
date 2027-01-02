import QtQuick

// Eine Fläche, die aus dem Bildschirmrand oder einer Kante herauswächst: rund nur dort, wo sie frei steht.
// fest nennt die Seiten, die anliegen: l, r, o, u.
Item {
    id: lasche
    property string fest: "u"
    property real ecke: 0
    property color farbe: "transparent"
    property var verlauf: null          // Gradient statt einer einzelnen Farbe
    property color rand: "transparent"
    property real randbreite: 0
    clip: ecke > 0 || randbreite > 0
    readonly property real mehr: ecke + randbreite
    Rectangle {
        x: lasche.fest.includes("l") ? -lasche.mehr : 0
        y: lasche.fest.includes("o") ? -lasche.mehr : 0
        width: lasche.width - x + (lasche.fest.includes("r") ? lasche.mehr : 0)
        height: lasche.height - y + (lasche.fest.includes("u") ? lasche.mehr : 0)
        radius: lasche.ecke
        color: lasche.verlauf ? "white" : lasche.farbe     // Qt übergeht den Verlauf, wenn die Farbe durchsichtig ist
        gradient: lasche.verlauf
        border.width: lasche.randbreite
        border.color: lasche.rand
        Behavior on color { ColorAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
    }
}
