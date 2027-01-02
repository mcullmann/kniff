import QtQuick
import ".."

// Nur zeigen, noch nicht klicken: Jede Blase platzt, sobald der Pfeil sie berührt.
Uebung {
    id: feld
    property int weg: 0
    fertig: weg === 5
    hinweis: fertig ? "Bring den Pfeil jetzt auf „Weiter“ und drück einmal kurz die linke Maustaste." : "Stößt die Maus an den Rand vom Tisch? Heb sie hoch und setz sie weiter weg wieder auf."
    Flaeche { anchors.fill: parent }
    Repeater {
        model: [[.12, .55], [.30, .12], [.50, .62], [.70, .15], [.88, .5]]
        Rectangle {
            id: blase
            required property var modelData
            property bool da: true
            width: 92; height: 92; radius: 46
            x: (feld.width - width) * modelData[0]
            y: (feld.height - height) * modelData[1]
            color: Qt.alpha(Thema.akzent, .28)
            border.width: 2
            border.color: Thema.akzent
            opacity: da ? 1 : 0
            scale: da ? 1 : 1.6
            Behavior on opacity { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Behavior on scale { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Rectangle { x: 22; y: 18; width: 20; height: 14; radius: 7; rotation: -35; color: Qt.rgba(1, 1, 1, .7) }
            HoverHandler { enabled: blase.da; onHoveredChanged: if (hovered && blase.da) { blase.da = false; feld.weg++; } }
        }
    }
}
