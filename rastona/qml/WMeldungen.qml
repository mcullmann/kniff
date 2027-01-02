import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    property int mehr: 0
    readonly property int anzahl: (karte.viel ? 40 : karte.o.anzahl) + mehr
    spacing: 10
    RowLayout {
        Schrift { Layout.fillWidth: true; text: feld.karte.o.name ? "" : "Meldungen"; font.weight: Font.DemiBold }
        Knopf { visible: K.meldungen.length > 0; Layout.rightMargin: feld.karte.o.name ? 0 : feld.karte.knopfplatz; text: "Alle löschen"; padding: 6; onClicked: K.meldungenLeeren() }
    }
    Schrift { visible: K.meldungen.length === 0; text: "Nichts Neues."; color: Thema.neben }
    Repeater {
        model: K.meldungen.slice(0, feld.anzahl)
        Item {
            required property var modelData
            Layout.fillWidth: true
            implicitHeight: innen.implicitHeight
            Meldung { id: innen; width: parent.width; m: parent.modelData }
        }
    }
    Knopf { visible: K.meldungen.length > feld.anzahl; text: (K.meldungen.length - feld.anzahl) + " weitere zeigen"; padding: 6; onClicked: feld.mehr = 50 }
}
