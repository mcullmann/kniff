import QtQuick
import QtQuick.Window

// Die Reiter über einem Fensterstapel.
Window {
    id: leiste
    required property int nummer
    required property var lage
    required property var reiter
    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Rastona-Reiter"
    color: Thema.grund
    x: lage.x; y: lage.y; width: lage.width; height: lage.height
    Component.onCompleted: Ideen.reiterDa(nummer, leiste)
    Component.onDestruction: Ideen.reiterWeg(nummer)
    Row {
        id: reihe
        anchors { fill: parent; rightMargin: 40 }
        Repeater {
            model: leiste.reiter
            Rectangle {
                id: einer
                required property var modelData
                width: Math.min(240, reihe.width / Math.max(leiste.reiter.length, 1))
                height: reihe.height
                color: modelData.vorn ? Qt.alpha(Thema.akzent, .28) : Qt.alpha(Thema.text, maus.containsMouse ? .12 : .03)
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData.titel
                Accessible.onPressAction: Ideen.reiterKlick(modelData.nr)
                Rectangle { visible: einer.modelData.vorn; width: parent.width; height: 3; color: Thema.akzent }
                Bild { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; symbol: einer.modelData.bild }
                Schrift {
                    x: 36; width: parent.width - 66
                    anchors.verticalCenter: parent.verticalCenter
                    text: einer.modelData.titel
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    font.weight: einer.modelData.vorn ? Font.DemiBold : Font.Normal
                }
                MouseArea {
                    id: maus
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    onClicked: e => e.button === Qt.MiddleButton ? Ideen.schliesse(einer.modelData.nr) : Ideen.reiterKlick(einer.modelData.nr)
                }
                Bild {
                    visible: maus.containsMouse || zu.containsMouse || einer.modelData.vorn
                    anchors { right: parent.right; rightMargin: 9; verticalCenter: parent.verticalCenter }
                    width: 14; height: 14
                    zeichen: "zu"
                    MouseArea { id: zu; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; onClicked: Ideen.schliesse(einer.modelData.nr) }
                }
            }
        }
    }
    Bild {
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        width: 16; height: 16
        zeichen: "plus"
        MouseArea {
            anchors.fill: parent; anchors.margins: -8
            onClicked: K.tue("stapeln")
            Accessible.role: Accessible.Button
            Accessible.name: "Weiteres Fenster auf den Stapel"
        }
    }
}
