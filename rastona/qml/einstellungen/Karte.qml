import QtQuick
import ".."

// Eine Gruppe von Zeilen mit Überschrift auf einer gemeinsamen Fläche.
Column {
    id: karte
    property string titel: ""
    property int rand: 0
    default property alias inhalt: innen.data
    spacing: 8
    Schrift { visible: karte.titel !== ""; text: karte.titel; font.weight: Font.DemiBold; leftPadding: 2 }
    Rectangle {
        width: karte.width
        height: innen.height + 2 * karte.rand
        radius: Math.max(8, Thema.ecke)
        color: Qt.alpha(Thema.text, .055)
        border.width: 1
        border.color: Qt.alpha(Thema.text, .07)
        Column { id: innen; x: karte.rand; y: karte.rand; width: parent.width - 2 * karte.rand }
    }
}
