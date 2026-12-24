import QtQuick
import QtQuick.Layouts

// Kalender und alle Benachrichtigungen
FocusScope {
    id: feld
    readonly property int breite: 380
    readonly property int hoehe: 620
    property date monat: new Date()
    readonly property date heute: new Date()
    readonly property var ort: Qt.locale("de_DE")
    // Montag vor (oder am) Monatsersten
    readonly property date anfang: {
        const e = new Date(monat.getFullYear(), monat.getMonth(), 1);
        return new Date(e.getFullYear(), e.getMonth(), 1 - (e.getDay() + 6) % 7);
    }
    function blaettere(um) { monat = new Date(monat.getFullYear(), monat.getMonth() + um, 1); }
    Keys.onLeftPressed: blaettere(-1)
    Keys.onRightPressed: blaettere(1)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 8
        Ueberschrift { text: feld.heute.toLocaleDateString(feld.ort, "dddd, d. MMMM") }
        RowLayout {
            Schrift { Layout.fillWidth: true; text: feld.monat.toLocaleDateString(feld.ort, "MMMM yyyy"); font.weight: Font.DemiBold }
            Bildknopf { bild: "zurueck"; groesse: 16; text: "Voriger Monat"; onClicked: feld.blaettere(-1) }
            Bildknopf { bild: "vor"; groesse: 16; text: "Nächster Monat"; onClicked: feld.blaettere(1) }
        }
        GridLayout {
            columns: 7
            rowSpacing: 2
            columnSpacing: 2
            Repeater {
                model: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
                Schrift { required property string modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; text: modelData; color: Thema.neben; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter }
            }
            Repeater {
                model: 42
                Rectangle {
                    required property int index
                    readonly property date tag: new Date(feld.anfang.getFullYear(), feld.anfang.getMonth(), feld.anfang.getDate() + index)
                    readonly property bool ist: tag.toDateString() === feld.heute.toDateString()
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: 32
                    radius: Thema.ecke
                    color: ist ? Thema.akzent : "transparent"
                    Schrift {
                        anchors.centerIn: parent
                        text: parent.tag.getDate()
                        color: parent.ist ? Thema.akzenttext : Thema.text
                        opacity: parent.tag.getMonth() === feld.monat.getMonth() ? 1 : .4
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Qt.alpha(Thema.text, .18) }
        RowLayout {
            Schrift { Layout.fillWidth: true; text: "Meldungen"; font.weight: Font.DemiBold }
            Knopf { visible: K.meldungen.length > 0; text: "Alle löschen"; onClicked: K.meldungenLeeren() }
        }
        Schrift { visible: K.meldungen.length === 0; text: "Nichts Neues."; color: Thema.neben }
        Rollfeld {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            Column {
                width: parent.width
                spacing: 8
                Repeater {
                    model: K.meldungen
                    Rectangle {
                        required property var modelData
                        width: parent.width - 10
                        height: innen.implicitHeight + 18
                        radius: Thema.ecke
                        color: Qt.alpha(Thema.text, .06)
                        Meldung { id: innen; x: 10; y: 9; width: parent.width - 20; m: parent.modelData }
                    }
                }
            }
        }
    }
}
