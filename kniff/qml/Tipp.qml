import QtQuick

// Ein dezenter Hinweis. Er wechselt alle paar Minuten und kommt nach "Kann ich" nie wieder.
Item {
    id: tipp
    property string fest: ""
    readonly property bool rund: skin !== null && (skin.leiste.radius > 0 || skin.symbole.radius > 0)
    readonly property int ecke: !rund ? 0 : fest ? 14 : height / 2
    property var skin: null
    property var passend: []
    property int hoehe: 34
    property int runde: 0
    readonly property var t: skin ? skin.tipp : null
    readonly property var jetzt: passend.length > 0 ? passend[runde % passend.length] : null

    implicitWidth: inhalt.implicitWidth + 16 + knopf.width + 18
    implicitHeight: hoehe
    width: implicitWidth
    height: implicitHeight
    Lasche {
        anchors.fill: parent
        fest: tipp.fest
        ecke: tipp.ecke
        farbe: tipp.t ? tipp.t.flaeche : "white"
        randbreite: tipp.t && tipp.t.rand ? 1 : 0
        rand: tipp.t && tipp.t.rand ? tipp.t.rand : "transparent"
    }

    Timer {
        interval: (tipp.skin && tipp.skin.werte ? tipp.skin.werte.tippminuten : 10) * 60 * 1000
        running: tipp.visible
        repeat: true
        onTriggered: tipp.runde++
    }

    Row {
        id: inhalt
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 9
        Repeater {
            model: tipp.jetzt ? tipp.jetzt.tasten : []
            Taste {
                required property string modelData
                anchors.verticalCenter: parent.verticalCenter
                text: modelData
                schrift: tipp.t ? tipp.t.text : "black"
            }
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: tipp.jetzt ? tipp.jetzt.text : ""
            color: tipp.t ? tipp.t.text : "black"
            font.family: Thema.schriftart; font.pixelSize: 14
        }
    }
    // Der Knopf schließt die Lasche ab und reicht wie sie bis zum Rand.
    Lasche {
        id: knopf
        width: wort.implicitWidth + 32
        height: parent.height - (tipp.fest ? 4 : 8)
        x: parent.width - width - 4
        y: tipp.fest === "o" ? 0 : 4
        fest: tipp.fest
        ecke: Math.max(0, Math.min(tipp.ecke, parent.height / 2) - 4)
        farbe: tipp.t ? (zeiger.containsMouse ? Qt.lighter(tipp.t.knopf, 1.15) : tipp.t.knopf) : "black"
        Accessible.role: Accessible.Button
        Accessible.name: "Kann ich"
        Accessible.onPressAction: tipp.gekonnt()
        Text {
            id: wort
            anchors.centerIn: parent
            text: "Kann ich"
            color: tipp.t ? tipp.t.knopftext : "white"
            font.family: Thema.schriftart
            font.pixelSize: 14
            font.weight: Font.DemiBold
        }
        MouseArea {
            id: zeiger
            anchors.fill: parent
            hoverEnabled: true
            onClicked: tipp.gekonnt()
        }
    }

    function gekonnt() {
        if (jetzt) {
            K.gelernt = K.gelernt.concat([jetzt.id]);
        }
    }
}
