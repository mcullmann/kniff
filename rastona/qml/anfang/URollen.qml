import QtQuick
import ".."

Uebung {
    id: feld
    hinweis: fertig ? "" : "Am Laptop ohne Maus: Leg zwei Finger auf das Touchpad und schieb sie nach oben. Den Strich am rechten Rand kannst du auch mit der Maus ziehen."
    Flaeche { anchors.fill: parent }
    Mausbild { x: 34; anchors.verticalCenter: parent.verticalCenter; teil: "rad" }
    Rollfeld {
        id: seite
        x: 180; y: 14
        width: parent.width - x - 18
        height: parent.height - 28
        readonly property real unten: contentItem.contentHeight - height
        Column {
            width: seite.width - 20
            spacing: 12
            Repeater {
                model: ["Hier oben fängt die Seite an.", "Sie ist länger als dieses Feld.", "Dreh weiter am Rad.", "Gleich hast du es.", "Nur noch ein kleines Stück."]
                Flaeche { required property string modelData; width: parent.width; height: 120; Satz { anchors.centerIn: parent; text: modelData; px: 20 } }
            }
            Flaeche {
                width: parent.width; height: 150
                Row {
                    anchors.centerIn: parent
                    spacing: 16
                    Bild { width: 64; height: 64; zeichen: "sternvoll"; farbe: "#f2b134" }
                    Satz { anchors.verticalCenter: parent.verticalCenter; text: "Der Schatz! Du bist ganz unten."; px: 21; font.weight: Font.Bold }
                }
            }
        }
        Connections { target: seite.contentItem; function onContentYChanged() { if (seite.unten > 50 && seite.contentItem.contentY > seite.unten - 40) feld.fertig = true; } }
    }
}
