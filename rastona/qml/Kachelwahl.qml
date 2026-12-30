import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Wenige große Möglichkeiten nebeneinander: Pfeiltasten und Eingabe, die Ziffer oder ein Klick.
FocusScope {
    id: wahl
    property string titel: ""
    property var kacheln: []        // { name, bild, tun }
    property int jetzt: 0
    readonly property int breite: Math.max(kacheln.length * 138 + 32, 420)
    readonly property int hoehe: 206
    Keys.onPressed: e => {
        const n = Worte.ziffer(e) - 1;
        if (n >= 0 && n < kacheln.length) {
            kacheln[n].tun();
            e.accepted = true;
        }
    }
    Keys.onRightPressed: jetzt = (jetzt + 1) % kacheln.length
    Keys.onLeftPressed: jetzt = (jetzt + kacheln.length - 1) % kacheln.length
    Keys.onReturnPressed: kacheln[jetzt].tun()
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12
        Ueberschrift { text: wahl.titel }
        RowLayout {
            spacing: 8
            Repeater {
                model: wahl.kacheln
                Rectangle {
                    id: kachel
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: Thema.ecke
                    color: wahl.jetzt === index ? Qt.alpha(Thema.akzent, .3) : Qt.alpha(Thema.text, .06)
                    border.width: wahl.jetzt === index ? 2 : 0
                    border.color: Thema.akzent
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name
                    Accessible.onPressAction: modelData.tun()
                    Column {
                        anchors.centerIn: parent
                        spacing: 9
                        Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 34; height: 34; zeichen: kachel.modelData.bild; strich: 1.4 }
                        Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: (kachel.index + 1) + "  " + kachel.modelData.name }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        onPositionChanged: wahl.jetzt = kachel.index
                        onClicked: kachel.modelData.tun()
                    }
                }
            }
        }
    }
}
