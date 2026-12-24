import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore

// Ein nummerierter Platz der Zwischenablage. Klick legt den Inhalt zum Einfügen bereit.
Item {
    id: feld
    required property var model
    required property int index
    required property var decoration
    required property var uuid
    required property int type
    property var skin: null
    property bool hochkant: false
    property int dicke: 44
    property bool eng: false
    signal einsetzen(string kennung)

    readonly property var a: skin ? skin.ablage : null
    readonly property bool bild: decoration !== undefined && decoration !== null && String(decoration).startsWith("image://")
    readonly property bool breit: a !== null && (a.form === "karte" || a.form === "chip" || a.form === "tasche") && !hochkant
    readonly property int textbreite: a === null || !breit ? 0 : a.form === "karte" && !eng ? 130 : 56

    Layout.preferredWidth: hochkant ? dicke : (breit ? textbreite + 44 : 34)
    Layout.preferredHeight: hochkant ? 34 : dicke
    Layout.alignment: Qt.AlignCenter

    Accessible.role: Accessible.Button
    Accessible.name: "Zwischenablage " + (index + 1)
    Accessible.onPressAction: feld.einsetzen(feld.uuid)

    Rectangle {
        id: kasten
        anchors.centerIn: parent
        width: parent.width - (feld.hochkant ? 24 : 4)
        height: feld.hochkant ? 30 : Math.min(feld.dicke - 10, feld.a && feld.a.form === "tasche" ? 50 : 38)
        readonly property int rund: feld.skin ? Math.min(feld.skin.symbole.radius, 9) : 0
        topLeftRadius: rund
        topRightRadius: rund
        bottomLeftRadius: feld.a && feld.a.form === "tasche" ? 18 : rund
        bottomRightRadius: bottomLeftRadius
        color: feld.a ? (feld.a.farben ? feld.a.farben[Math.max(0, feld.index) % feld.a.farben.length] : feld.a.flaeche) : "white"
        border.width: feld.a && feld.a.form === "tasche" ? 2 : 1
        border.color: feld.a && feld.skin ? (feld.index === 0 && !feld.a.farben ? feld.skin.leiste.akzent : feld.a.rand) : "gray"
        opacity: zeiger.pressed ? .8 : 1

        Row {
            anchors.centerIn: parent
            spacing: 7
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: feld.index + 1
                color: feld.a ? feld.a.text : "black"
                font.family: Kirigami.Theme.defaultFont.family
                font.pixelSize: feld.a && feld.a.form === "tasche" ? 18 : 14
                font.weight: Font.Bold
            }
            Text {
                visible: feld.breit && !feld.bild
                anchors.verticalCenter: parent.verticalCenter
                width: feld.textbreite
                text: visible ? String(feld.model.display || "").trim().replace(/\s+/g, " ") : ""
                textFormat: Text.PlainText
                elide: Text.ElideRight
                maximumLineCount: 1
                color: feld.a ? feld.a.text : "black"
                font.family: Kirigami.Theme.defaultFont.family
                font.pixelSize: 12
            }
            Image {
                visible: feld.breit && feld.bild
                anchors.verticalCenter: parent.verticalCenter
                width: feld.textbreite
                height: kasten.height - 10
                source: visible ? feld.decoration : ""
                fillMode: Image.PreserveAspectCrop
                cache: false
            }
        }
    }
    MouseArea {
        id: zeiger
        anchors.fill: parent
        onClicked: feld.einsetzen(feld.uuid)
    }
    PlasmaCore.ToolTipArea {
        anchors.fill: parent
        mainText: "Zwischenablage " + (feld.index + 1)
        subText: feld.bild ? "Bild" : String(feld.model.display || "").slice(0, 200)
        textFormat: Text.PlainText
    }
}
