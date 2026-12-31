import QtQuick
import ".."

// Drei Sterne eines Kapitels.
Row {
    id: reihe
    property int zahl: 0
    property int px: 18
    property bool huepfen: false        // einer nach dem anderen, zur Feier
    spacing: Math.round(px * .12)
    Accessible.role: Accessible.StaticText
    Accessible.name: zahl + " von 3 Sternen"
    Repeater {
        model: 3
        Bild {
            id: stern
            required property int index
            readonly property bool da: index < reihe.zahl
            width: reihe.px; height: reihe.px
            zeichen: da ? "sternvoll" : "stern"
            farbe: da ? "#f2b134" : Thema.neben
            opacity: da ? 1 : .6
            SequentialAnimation {
                running: reihe.huepfen && stern.da && Thema.dauer > 0 && reihe.visible
                PropertyAction { target: stern; property: "scale"; value: 0 }
                PauseAnimation { duration: 250 + stern.index * 320 }
                NumberAnimation { target: stern; property: "scale"; from: 0; to: 1; duration: 480; easing.type: Easing.OutBack; easing.overshoot: 3 }
            }
        }
    }
}
