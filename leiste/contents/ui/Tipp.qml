import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

// Ein dezenter Hinweis. Er wechselt alle paar Minuten und kommt nach "Kann ich" nie wieder.
Rectangle {
    id: tipp
    property var skin: null
    property var passend: []
    property int hoehe: 34
    property int runde: 0
    readonly property var t: skin ? skin.tipp : null
    readonly property var jetzt: passend.length > 0 ? passend[runde % passend.length] : null

    implicitWidth: inhalt.implicitWidth + 20
    implicitHeight: hoehe
    width: implicitWidth
    height: implicitHeight
    radius: skin && (skin.leiste.radius > 0 || skin.symbole.radius > 0) ? height / 2 : 0
    color: t ? t.flaeche : "white"
    border.width: t && t.rand ? 1 : 0
    border.color: t && t.rand ? t.rand : "transparent"

    Timer {
        interval: (tipp.skin && tipp.skin.werte ? tipp.skin.werte.tippminuten : 10) * 60 * 1000
        running: tipp.visible
        repeat: true
        onTriggered: tipp.runde++
    }

    Row {
        id: inhalt
        anchors.centerIn: parent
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
            font: Kirigami.Theme.defaultFont
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: knopf.implicitWidth + 22
            height: Math.min(tipp.height - 6, 28)
            radius: tipp.radius > 0 ? height / 2 : 0
            color: tipp.t ? (zeiger.containsMouse ? Qt.lighter(tipp.t.knopf, 1.15) : tipp.t.knopf) : "black"
            Accessible.role: Accessible.Button
            Accessible.name: "Kann ich"
            Accessible.onPressAction: tipp.gekonnt()
            Text {
                id: knopf
                anchors.centerIn: parent
                text: "Kann ich"
                color: tipp.t ? tipp.t.knopftext : "white"
                font.family: Kirigami.Theme.defaultFont.family
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: zeiger
                anchors.fill: parent
                hoverEnabled: true
                onClicked: tipp.gekonnt()
            }
        }
    }

    function gekonnt() {
        if (jetzt) {
            Plasmoid.configuration.gelernt = Plasmoid.configuration.gelernt.concat([jetzt.id]);
        }
    }
}
