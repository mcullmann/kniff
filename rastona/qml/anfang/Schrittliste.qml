import QtQuick
import ".."

// Schritte einer Übung: Der nächste ist hervorgehoben, Erledigtes trägt einen Stern.
Column {
    id: liste
    property var schritte: []
    property int stand: 0
    spacing: 8
    Repeater {
        model: liste.schritte
        Rectangle {
            id: zeile
            required property string modelData
            required property int index
            readonly property bool fertig: index < liste.stand
            readonly property bool jetzt: index === liste.stand
            width: liste.width
            height: worte.implicitHeight + 24
            radius: Math.max(8, Thema.ecke)
            color: fertig ? Qt.alpha(Thema.akzent, .2) : Qt.alpha(Thema.text, jetzt ? .09 : .04)
            border.width: jetzt ? 2 : 0
            border.color: Thema.akzent
            Bild { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; opacity: zeile.fertig ? 1 : .35; zeichen: zeile.fertig ? "sternvoll" : "stern"; farbe: zeile.fertig ? Thema.akzent : Thema.text }
            Satz { id: worte; x: 52; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 14; text: zeile.modelData; px: 18; opacity: zeile.fertig || zeile.jetzt ? 1 : .6 }
        }
    }
}
