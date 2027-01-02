import QtQuick
import ".."

// Dinge und ihre Namen: So heißt es, das ist es, das machst du damit.
Blatt {
    id: feld
    property var dinge: []
    readonly property bool allein: dinge.length === 1
    Column {
        width: feld.width - 12
        spacing: 12
        Repeater {
            model: feld.dinge
            Flaeche {
                id: karte
                required property var modelData
                width: parent.width
                height: worte.height + 36
                Accessible.role: Accessible.StaticText
                Accessible.name: modelData.name + ". " + ist.text + " " + tut.text
                Rectangle {
                    x: 20; anchors.verticalCenter: parent.verticalCenter
                    width: feld.allein ? 112 : 72; height: width; radius: width / 2
                    color: Qt.alpha(Thema.akzent, .2)
                    Taste { visible: !!karte.modelData.taste; anchors.centerIn: parent; text: karte.modelData.taste || ""; schrift: Thema.text; groesse: feld.allein ? 34 : 22 }
                    Bild { visible: !karte.modelData.taste; anchors.centerIn: parent; width: parent.width * .54; height: width; zeichen: karte.modelData.bild; strich: 1.4 }
                }
                Column {
                    id: worte
                    x: feld.allein ? 156 : 116
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x - 22
                    spacing: 6
                    Satz { width: parent.width; text: karte.modelData.name; px: feld.allein ? 26 : 21; font.weight: Font.Bold }
                    Satz { id: ist; width: parent.width; text: Anfang.satz(karte.modelData.ist); px: feld.allein ? 19 : 17 }
                    Row {
                        width: parent.width
                        spacing: 8
                        Bild { width: 20; height: 20; y: 2; zeichen: "zeiger"; farbe: Thema.akzent }
                        Satz { id: tut; width: parent.width - 28; text: Anfang.satz(karte.modelData.tut); px: feld.allein ? 19 : 17; color: Thema.akzent }
                    }
                    Satz { visible: !!karte.modelData.auch; width: parent.width; text: "Andere sagen auch: " + (karte.modelData.auch || ""); px: 15; color: Thema.neben }
                }
            }
        }
    }
}
