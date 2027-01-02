import QtQuick

// Ein dezenter Hinweis. Er wechselt alle paar Minuten und kommt nach "Kann ich" nie wieder.
Item {
    id: tipp
    property string fest: ""
    property bool guss: false
    readonly property bool rund: skin !== null && (skin.leiste.radius > 0 || skin.symbole.radius > 0)
    readonly property int ecke: guss || !rund ? 0 : fest ? 14 : height / 2
    property var skin: null
    property var passend: []
    property int hoehe: 34
    property int runde: 0
    readonly property int px: Math.round(14 * Math.max(1, Math.min(Thema.mass, hoehe / 30)))
    // In der Leiste aus einem Guss trägt der Tipp ihre Farben und bleibt dadurch dezent.
    readonly property var t: !skin ? null : guss ? { flaeche: Qt.alpha(skin.leiste.text, .05), text: skin.leiste.text, knopf: Qt.alpha(skin.leiste.text, .10), knopftext: skin.leiste.text, rand: null } : skin.tipp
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
        randbreite: !tipp.guss && tipp.t && tipp.t.rand ? 1 : 0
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
        spacing: 8
        Bild { visible: tipp.guss; width: 20; height: 20; anchors.verticalCenter: parent.verticalCenter; zeichen: "tipp"; farbe: tipp.skin ? tipp.skin.leiste.akzent : "white" }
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
            textFormat: Text.PlainText
            anchors.verticalCenter: parent.verticalCenter
            text: tipp.jetzt ? tipp.jetzt.text : ""
            color: tipp.t ? tipp.t.text : "black"
            font.family: Thema.schriftart; font.pixelSize: tipp.px
        }
    }
    Fuge { visible: tipp.guss; farbe: tipp.t ? tipp.t.text : "white"; staerke: .25 }
    Fuge { visible: tipp.guss; x: parent.width - 1; z: 1; farbe: tipp.t ? tipp.t.text : "white"; staerke: .25 }
    // Der Knopf schließt die Lasche ab und reicht wie sie bis zum Rand.
    Lasche {
        id: knopf
        width: wort.implicitWidth + 32
        height: parent.height - (tipp.guss ? 0 : tipp.fest ? 4 : 8)
        x: parent.width - width - (tipp.guss ? 0 : 4)
        y: tipp.guss || tipp.fest === "o" ? 0 : 4
        fest: tipp.fest
        ecke: Math.max(0, Math.min(tipp.ecke, parent.height / 2) - 4)
        farbe: !tipp.t ? "black" : zeiger.containsMouse ? (tipp.guss ? Qt.alpha(tipp.t.text, .22) : Qt.lighter(tipp.t.knopf, 1.15)) : tipp.t.knopf
        Accessible.role: Accessible.Button
        Accessible.name: "Kann ich"
        Accessible.onPressAction: tipp.gekonnt()
        Text {
            textFormat: Text.PlainText
            id: wort
            anchors.centerIn: parent
            text: "Kann ich"
            color: tipp.t ? tipp.t.knopftext : "white"
            font.family: Thema.schriftart
            font.pixelSize: tipp.px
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
