import QtQuick

// Widgets, die unter „Für Experten“ dauerhaft auf den Schreibtisch gelegt wurden, von rechts oben an.
Item {
    id: feld
    readonly property int breite: Widgets.allgemein.breite
    readonly property bool leer: karten.count === 0
    visible: !leer
    Zeitlauf { id: lauf }
    Flow {
        anchors.fill: parent
        flow: Flow.TopToBottom
        layoutDirection: Qt.RightToLeft
        spacing: Widgets.allgemein.abstand
        Repeater {
            id: karten
            model: Widgets.aufSchreibtisch
            WidgetKarte { id: karte; width: feld.breite; zeit: lauf; spalte: 0; schreibtisch: true }
        }
    }
}
