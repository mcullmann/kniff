import QtQuick
import ".."

Uebung {
    id: feld
    property int weg: 0
    fertig: weg === 4
    hinweis: daneben ? "Knapp daneben. Es zählt die Spitze vom Pfeil." : ""
    property bool daneben: false
    Flaeche {
        anchors.fill: parent
        TapHandler { onTapped: feld.daneben = !feld.fertig }
    }
    Mausbild { x: 34; anchors.verticalCenter: parent.verticalCenter; width: 104; height: 160; teil: "links" }
    Repeater {
        model: [["#e4572e", .02, .1], ["#f2b134", .34, .5], ["#4aa96c", .66, .08], ["#4a7fd6", .98, .48]]
        Item {
            id: ballon
            required property var modelData
            property bool da: true
            width: 84; height: 130
            x: 190 + (feld.width - 220 - width) * modelData[1]
            y: (feld.height - height) * modelData[2] + 4
            opacity: da ? 1 : 0
            scale: da ? 1 : 1.4
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Behavior on scale { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Rectangle { x: 41; y: 96; width: 2; height: 34; color: Qt.alpha(Thema.text, .6) }
            Rectangle {
                width: 84; height: 98; radius: 42
                color: ballon.modelData[0]
                border.width: griff.containsMouse ? 3 : 0
                border.color: "#ffffff"
                Rectangle { x: 18; y: 16; width: 16; height: 24; radius: 8; rotation: 25; color: Qt.rgba(1, 1, 1, .55) }
            }
            MouseArea {
                id: griff
                anchors.fill: parent
                hoverEnabled: true
                enabled: ballon.da
                Accessible.role: Accessible.Button
                Accessible.name: "Luftballon"
                onPressed: { ballon.da = false; feld.daneben = false; feld.weg++; }
            }
        }
    }
}
