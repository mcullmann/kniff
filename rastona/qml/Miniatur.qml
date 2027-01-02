import QtQuick

// Ein Bildschirm im Kleinen: Hintergrund, die Leiste und, falls vorhanden, die zweite Leiste, jeweils am richtigen Platz.
Item {
    id: bild
    required property var werte         // alle Optionen des Skins mit ihrem Wert
    required property var skin          // für Farben und Hintergrund
    property real dick: 14              // Dicke der Leiste im Bild
    property bool still: false          // nur Umrisse, ohne Hintergrundbild
    readonly property var l: skin.leiste
    readonly property bool hoch: werte.seite === "links" || werte.seite === "rechts"
    readonly property bool zwei: werte.zweitleiste !== "aus"
    readonly property bool zweihoch: werte.zweitleiste === "links" || werte.zweitleiste === "rechts"
    readonly property real duenn: Math.max(4, Math.round(dick * .5))
    readonly property real m: werte.schwebend ? Math.max(2, Math.round(dick / 4)) : 0
    // So viel nimmt die zweite Leiste der ersten an deren Anfang und Ende weg.
    readonly property real vorn: zwei && werte.zweitleiste === (hoch ? "oben" : "links") ? duenn : 0
    readonly property real hinten: zwei && werte.zweitleiste === (hoch ? "unten" : "rechts") ? duenn : 0
    clip: true

    Rectangle { visible: bild.still; anchors.fill: parent; radius: 4; color: Qt.alpha(Thema.text, .10) }
    Image {
        visible: !bild.still
        anchors.fill: parent
        source: visible ? "image://rastona/vorschau/" + (bild.skin.basis || bild.skin.id) : ""
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        id: leiste
        readonly property real ganz: (bild.hoch ? bild.height : bild.width) - 2 * bild.m - bild.vorn - bild.hinten
        readonly property real lang: Math.min(ganz, bild.werte.leistenlaenge === "voll" ? ganz : bild.werte.leistenlaenge === "anteil" ? Math.max(bild.dick * 3, ganz * bild.werte.leistenanteil / 100) : bild.dick * 5.4)
        readonly property real ab: bild.m + bild.vorn + Math.max(0, Math.min(ganz - lang, ({ anfang: 0, mitte: (ganz - lang) / 2, ende: ganz - lang })[bild.werte.leistenort] + bild.werte.leistenversatz / 1920 * bild.width))
        width: bild.hoch ? bild.dick : lang
        height: bild.hoch ? lang : bild.dick
        x: !bild.hoch ? ab : bild.werte.seite === "links" ? bild.m : bild.width - width - bild.m
        y: bild.hoch ? ab : bild.werte.seite === "oben" ? bild.m : bild.height - height - bild.m
        Behavior on x { NumberAnimation { duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
        Behavior on y { NumberAnimation { duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
        radius: bild.werte.schwebend ? Math.min(bild.dick / 3, bild.werte.leistenecken / 2) : 0
        color: Qt.alpha(bild.l.fuellung[bild.l.fuellung.length - 1], 1)
        border.width: bild.l.lichtkante || bild.l.rand ? 1 : 0
        border.color: bild.l.lichtkante || bild.l.rand || "transparent"
        // Neben senkrechter Leiste sitzt der Startknopf unten.
        Rectangle {
            id: start
            readonly property real luft: bild.werte.schwebend ? 2 : 0
            width: bild.dick - 2 * luft
            height: width
            x: luft
            y: bild.hoch ? parent.height - height - luft : luft
            radius: Math.min(leiste.radius, 3)
            color: bild.skin.startfeld.fuellung[0]
        }
        Grid {
            readonly property real k: Math.round(bild.dick * .42)
            // Die Kästchen fragen nur hier nach: Beim Schließen lebt ein Kästchen kurz länger als „bild“.
            readonly property color betont: bild.l.akzent
            readonly property color sonst: bild.l.text
            x: bild.hoch ? (bild.dick - k) / 2 : bild.dick + k * .8
            y: bild.hoch ? k * .8 : (bild.dick - k) / 2
            spacing: k * .6
            rows: bild.hoch ? -1 : 1
            columns: bild.hoch ? 1 : -1
            Repeater {
                model: 4
                Rectangle { required property int index; width: parent.k; height: parent.k; radius: 1; color: index < 1 ? parent.betont : parent.sonst }
            }
        }
    }
    Rectangle {
        visible: bild.zwei
        readonly property real davor: bild.werte.zweitleiste === bild.werte.seite ? bild.dick + 2 * bild.m : 0
        width: bild.zweihoch ? bild.duenn : bild.width
        height: bild.zweihoch ? bild.height : bild.duenn
        x: bild.werte.zweitleiste === "rechts" ? bild.width - width - davor : bild.zweihoch ? davor : 0
        y: bild.werte.zweitleiste === "unten" ? bild.height - height - davor : bild.zweihoch ? 0 : davor
        color: leiste.color
        border.width: leiste.border.width
        border.color: leiste.border.color
    }
}
