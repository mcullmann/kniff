import QtQuick
import QtQuick.Layouts
import QtQuick.Window

// Zeigt alle Win-Tasten, solange Win gehalten wird.
Window {
    id: hilfe
    required property var lage
    readonly property color schrift: Thema.text
    readonly property color akzent: Thema.akzent
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    visible: K.winGehalten
    width: inhalt.implicitWidth + 80
    height: inhalt.implicitHeight + 80
    x: lage.frei.x + (lage.frei.width - width) / 2
    y: lage.frei.y + (lage.frei.height - height) / 2

    Kasten {
        anchors.fill: parent
        anchors.margins: 24
        RowLayout {
            id: inhalt
            anchors.centerIn: parent
            spacing: 34
            Accessible.role: Accessible.Pane
            Accessible.name: "Tasten mit Win"

            // Ein kleiner Bildschirm: Q W A S liegen darauf wie auf der Tastatur.
            ColumnLayout {
                Layout.margins: 14
                spacing: 8
                Text {
                    text: "Fenster in die Ecke"
                    color: hilfe.schrift
                    font.family: Thema.schriftart
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    implicitWidth: 260
                    implicitHeight: 164
                    radius: 8
                    color: Qt.alpha(hilfe.schrift, .08)
                    border.color: Qt.alpha(hilfe.schrift, .4)
                    Grid {
                        anchors.fill: parent
                        anchors.margins: 6
                        columns: 2
                        spacing: 6
                        Repeater {
                            model: ["Q", "W", "A", "S"]
                            Rectangle {
                                required property string modelData
                                width: 121; height: 73
                                radius: 5
                                color: Qt.alpha(hilfe.akzent, .22)
                                border.color: Qt.alpha(hilfe.akzent, .8)
                                Taste {
                                    anchors.centerIn: parent
                                    text: parent.modelData
                                    schrift: hilfe.schrift
                                    groesse: 20
                                }
                            }
                        }
                    }
                }
            }

            GridLayout {
                Layout.margins: 14
                columns: 2
                columnSpacing: 14
                rowSpacing: 7
                Repeater {
                    // Immer abwechselnd Taste und Wirkung.
                    model: ["← →", "Fenster auf die halbe Seite", "Z", "2 oder 4 Fenster nebeneinander", "1 – 9", "Programm in der Leiste öffnen",
                            "V", "Alles, was du kopiert hast", "Tab", "Alle Fenster auf einmal", "^", "Schublade von oben", "G", "Fenster stapeln", "H", "Halten und diktieren", "D", "Schreibtisch zeigen", "Leer", "Befehl eintippen", "K", "Alle Tasten auf einer Karte", "Y", "Skin wechseln"]
                    Loader {
                        required property string modelData
                        required property int index
                        Layout.alignment: index % 2 ? Qt.AlignLeft : Qt.AlignRight
                        sourceComponent: index % 2 ? wirkung : taste
                        Component {
                            id: taste
                            Taste { text: modelData; schrift: hilfe.schrift; groesse: 15 }
                        }
                        Component {
                            id: wirkung
                            Text {
                                text: modelData
                                color: hilfe.schrift
                                font.family: Thema.schriftart
                                font.pixelSize: 15
                            }
                        }
                    }
                }
            }
        }
    }
}
