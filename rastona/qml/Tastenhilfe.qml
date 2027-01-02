import QtQuick
import QtQuick.Layouts
import QtQuick.Window

// Zeigt alle Win-Tasten, solange Win gehalten wird.
Window {
    id: hilfe
    required property var lage
    readonly property color schrift: Thema.text
    readonly property color akzent: Thema.akzent
    // Taste zu einer Aktion ohne das gehaltene Win davor
    function kurz(aktion) {
        const t = Werk.tasten[aktion] || [];
        return t[0] === "Win" ? t.slice(1).join(" ") : "";
    }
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
                Layout.margins: 12
                spacing: 8
                Text {
                    textFormat: Text.PlainText
                    text: "Fenster in die Ecke"
                    color: hilfe.schrift
                    font.family: Thema.schriftart
                    font.pixelSize: 16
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
                            model: ["obenlinks", "obenrechts", "untenlinks", "untenrechts"]
                            Rectangle {
                                required property string modelData
                                width: 121; height: 73
                                radius: 4
                                color: Qt.alpha(hilfe.akzent, .22)
                                border.color: Qt.alpha(hilfe.akzent, .8)
                                Taste {
                                    anchors.centerIn: parent
                                    text: hilfe.kurz(parent.modelData)
                                    visible: text !== ""
                                    schrift: hilfe.schrift
                                    groesse: 20
                                }
                            }
                        }
                    }
                }
            }

            GridLayout {
                Layout.margins: 12
                columns: 2
                columnSpacing: 12
                rowSpacing: 8
                Repeater {
                    // Immer abwechselnd Taste und Wirkung. Die Liste bleibt fest und Unbelegtes nur unsichtbar: Tauscht ein Repeater
                    // Zeilen im verschachtelten Layout eines versteckten Fensters aus, greift Qt 6.4 später auf gelöschte zu und stürzt ab.
                    model: [["links", "Fenster auf die halbe Seite", "← →"], ["zwei-vier", "1, 2 oder 4 Fenster zeigen"], ["programm-1", "Programm in der Leiste öffnen", "1 – 9"],
                            ["ablage", "Alles, was du kopiert hast"], ["ueberblick", "Alle Fenster auf einmal"], ["schublade", "Schublade von oben"], ["stapeln", "Fenster stapeln"], ["diktat:halten", "Halten und diktieren"], ["diktat:tippen", "Diktieren: los und fertig"],
                            ["schreibtisch", "Schreibtisch zeigen"], ["befehle", "Befehl eintippen"], ["karte", "Alle Tasten auf einer Karte"], ["skins", "Skin wechseln"]]
                        .reduce((l, z) => l.concat([z, z]), [])
                    Loader {
                        id: zelle
                        required property var modelData
                        required property int index
                        readonly property string kurz: hilfe.kurz(modelData[0])
                        visible: kurz !== ""
                        Layout.alignment: index % 2 ? Qt.AlignLeft : Qt.AlignRight
                        sourceComponent: index % 2 ? wirkung : taste
                        Component {
                            id: taste
                            Taste { text: ({ "←": zelle.modelData[2], "1": zelle.modelData[2] })[zelle.kurz] || zelle.kurz; schrift: hilfe.schrift; groesse: 15 }
                        }
                        Component {
                            id: wirkung
                            Text {
                                textFormat: Text.PlainText
                                text: zelle.modelData[1]
                                color: hilfe.schrift
                                font.family: Thema.schriftart
                                font.pixelSize: 16
                            }
                        }
                    }
                }
            }
        }
    }
}
