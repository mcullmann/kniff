import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.keyboardindicator as Tastatur

// Zeigt alle Win-Tasten, solange Win gehalten wird. Wird nur geladen, wenn die Option an ist.
Item {
    id: hilfe
    property var skin: null
    property int verzug: 700
    readonly property bool gehalten: win.pressed
    readonly property bool sichtbar: gehalten && !warten.running && reif
    property bool reif: false
    readonly property color schrift: skin ? skin.leiste.text : "black"
    readonly property color akzent: skin ? skin.leiste.akzent : "gray"

    Tastatur.KeyState {
        id: win
        key: Qt.Key_Meta
    }
    onGehaltenChanged: {
        reif = false;
        if (gehalten) {
            warten.restart();
        } else {
            warten.stop();
        }
    }
    Timer {
        id: warten
        interval: hilfe.verzug
        onTriggered: hilfe.reif = true
    }

    PlasmaCore.Dialog {
        visible: hilfe.sichtbar
        type: PlasmaCore.Dialog.OnScreenDisplay
        location: PlasmaCore.Types.Floating
        flags: Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput | Qt.FramelessWindowHint
        outputOnly: true
        x: Screen.virtualX + (Screen.width - width) / 2
        y: Screen.virtualY + (Screen.height - height) / 2

        mainItem: RowLayout {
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
                    font.family: Kirigami.Theme.defaultFont.family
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
                            "V", "Alles, was du kopiert hast", "Tab", "Zum nächsten Fenster", "D", "Schreibtisch zeigen", "Leer", "Befehl eintippen", "K", "Alle Tasten auf einer Karte", "Y", "Skin wechseln"]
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
                                font.family: Kirigami.Theme.defaultFont.family
                                font.pixelSize: 15
                            }
                        }
                    }
                }
            }
        }
    }
}
