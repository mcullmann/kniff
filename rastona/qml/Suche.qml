import QtQuick
import QtQuick.Layouts

// Öffnet das Startmenü, in dem man sofort lostippen kann. Ein Druck auf Win geht genauso.
Item {
    id: suche
    property var skin: null
    property string fest: ""
    readonly property bool feld: skin !== null && skin.leiste.suche === "feld"
    readonly property color schrift: skin ? skin.leiste.text : "black"

    Layout.preferredWidth: feld ? 240 : 44
    Accessible.role: Accessible.Button
    Accessible.name: "Suchen"
    Accessible.onPressAction: suche.oeffnen()

    function oeffnen() {
        K.zeige("start");
    }

    Lasche {
        anchors.fill: parent
        anchors.margins: suche.fest ? 0 : 5
        fest: suche.fest
        ecke: Thema.guss ? 0 : suche.skin ? Math.min(suche.skin.symbole.radius, 12) : 0
        farbe: Qt.alpha(suche.schrift, zeiger.containsMouse ? .16 : suche.feld ? .09 : 0)
        Row {
            anchors.verticalCenter: parent.verticalCenter
            x: suche.feld ? 16 : (parent.width - width) / 2
            spacing: 10
            Bild {
                width: 18; height: 18
                anchors.verticalCenter: parent.verticalCenter
                zeichen: "lupe"
                farbe: suche.schrift
            }
            Text {
                textFormat: Text.PlainText
                visible: suche.feld
                anchors.verticalCenter: parent.verticalCenter
                text: "Suchen"
                color: suche.schrift
                font.family: Thema.schriftart; font.pixelSize: 14
            }
        }
    }
    MouseArea {
        id: zeiger
        anchors.fill: parent
        hoverEnabled: true
        onClicked: suche.oeffnen()
    }
}
