import QtQuick
import ".."

Uebung {
    id: feld
    property int einzeln: 0
    hinweis: fertig ? "" : einzeln > 2 ? "Noch schneller, und halte die Maus dabei ganz still. Klappt es heute nicht, geh einfach weiter." : einzeln > 0 ? "Das war ein einzelner Klick. Klick zweimal, wie beim Anklopfen: tock-tock." : ""
    Flaeche { anchors.fill: parent }
    Mausbild { x: 34; anchors.verticalCenter: parent.verticalCenter; teil: "links" }
    Satz { x: 34; width: 104; anchors { bottom: parent.bottom; bottomMargin: 6 } horizontalAlignment: Text.AlignHCenter; text: "2 ×"; px: 20; font.weight: Font.Bold; visible: parent.height > 230 }
    Item {
        id: geschenk
        x: 160 + (parent.width - 160 - width) / 2
        anchors.verticalCenter: parent.verticalCenter
        width: 170; height: 170
        Bild { visible: feld.fertig; anchors.centerIn: parent; anchors.verticalCenterOffset: -34; width: 96; height: 96; zeichen: "sternvoll"; farbe: "#f2b134" }
        Rectangle { y: 66; x: 12; width: 146; height: 100; radius: 8; color: "#c8375d" }
        Rectangle { y: 66; x: 74; width: 22; height: 100; color: "#f6d265" }
        Item {      // Deckel
            y: feld.fertig ? -6 : 36
            width: 170; height: 36
            rotation: feld.fertig ? -24 : 0
            x: feld.fertig ? -50 : 0
            Behavior on y { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Behavior on x { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Behavior on rotation { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Rectangle { anchors.fill: parent; radius: 8; color: "#e04a72" }
            Rectangle { x: 74; width: 22; height: 36; color: "#f6d265" }
            Rectangle { x: 48; y: -24; width: 34; height: 26; radius: 13; color: "transparent"; border.width: 7; border.color: "#f6d265" }
            Rectangle { x: 88; y: -24; width: 34; height: 26; radius: 13; color: "transparent"; border.width: 7; border.color: "#f6d265" }
        }
        MouseArea {
            anchors.fill: parent
            enabled: !feld.fertig
            Accessible.role: Accessible.Button
            Accessible.name: "Geschenk"
            Timer { id: allein; interval: 700; onTriggered: feld.einzeln++ }
            onClicked: allein.restart()
            onDoubleClicked: { allein.stop(); feld.fertig = true; }
        }
    }
}
