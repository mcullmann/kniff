import QtQuick
import QtQuick.Layouts

// Ein nummerierter Platz der Zwischenablage. Klick legt den Inhalt zum Einfügen bereit.
Item {
    id: feld
    required property var model
    required property int index
    property var skin: null
    property bool hochkant: false
    property int dicke: 44
    property bool eng: false
    property string fest: ""
    property bool guss: false
    signal einsetzen()

    readonly property var a: skin ? skin.ablage : null
    readonly property bool bild: model.bild !== ""
    readonly property string ziffer: model.platz || "·"
    readonly property bool breit: a !== null && (a.form === "karte" || a.form === "chip" || a.form === "tasche") && !hochkant
    readonly property int textbreite: a === null || !breit ? 0 : a.form === "karte" && !eng ? 130 : 56

    Layout.preferredWidth: hochkant ? dicke : (breit ? textbreite + 44 : 34)
    Layout.preferredHeight: hochkant ? 34 : dicke
    Layout.alignment: Qt.AlignCenter

    Accessible.role: Accessible.Button
    Accessible.name: "Zwischenablage " + ziffer + (model.name ? ": " + model.name : "")
    Accessible.onPressAction: feld.einsetzen()

    Lasche {
        id: kasten
        fest: feld.fest
        width: feld.guss ? parent.width : feld.hochkant ? parent.width - (feld.fest ? 12 : 24) : parent.width - 4
        height: feld.guss ? parent.height : feld.hochkant ? 30 : feld.fest ? feld.dicke - 8 : Math.min(feld.dicke - 10, 50)
        x: feld.fest === "l" ? 0 : feld.fest === "r" ? parent.width - width : (parent.width - width) / 2
        y: feld.fest === "u" ? parent.height - height : feld.fest === "o" ? 0 : (parent.height - height) / 2
        ecke: feld.guss ? 0 : feld.a && feld.a.form === "tasche" ? 14 : feld.skin ? Math.min(feld.skin.symbole.radius, 9) : 0
        farbe: feld.a ? (feld.a.farben ? feld.a.farben[Math.max(0, feld.index) % feld.a.farben.length] : feld.a.flaeche) : "white"
        randbreite: feld.guss ? 0 : feld.a && feld.a.form === "tasche" ? 2 : 1
        rand: feld.a && feld.skin ? (feld.index === 0 && !feld.a.farben ? feld.skin.leiste.akzent : feld.a.rand) : "gray"
        opacity: zeiger.pressed ? .8 : 1

        Row {
            anchors.centerIn: parent
            spacing: 7
            Text {
                textFormat: Text.PlainText
                anchors.verticalCenter: parent.verticalCenter
                text: feld.ziffer
                color: feld.a ? feld.a.text : "black"
                font.family: Thema.schriftart
                font.pixelSize: feld.a && feld.a.form === "tasche" ? 18 : 14
                font.weight: Font.Bold
            }
            Text {
                visible: feld.breit && !feld.bild
                anchors.verticalCenter: parent.verticalCenter
                width: feld.textbreite
                text: visible ? (feld.model.name || feld.model.text).slice(0, 80).trim().replace(/\s+/g, " ") : ""
                textFormat: Text.PlainText
                elide: Text.ElideRight
                maximumLineCount: 1
                color: feld.a ? feld.a.text : "black"
                font.family: Thema.schriftart
                font.pixelSize: 12
            }
            Image {
                visible: feld.breit && feld.bild
                anchors.verticalCenter: parent.verticalCenter
                width: feld.textbreite
                height: kasten.height - 10
                source: visible ? K.ganz(feld.model.bild) : ""
                fillMode: Image.PreserveAspectCrop
                cache: false
            }
        }
    }
    Rectangle { visible: feld.model.fest; anchors { right: kasten.right; top: kasten.top; margins: 4 } width: 5; height: 5; radius: 3; color: feld.a ? feld.a.text : "black" }     // festgesteckt
    Fuge { visible: feld.guss; liegend: feld.hochkant; farbe: feld.a ? feld.a.text : "white"; staerke: .3 }
    Rectangle { visible: feld.guss && feld.index === 0; width: parent.width; height: 3; y: parent.height - 3; color: feld.skin ? feld.skin.leiste.akzent : "white" }
    Rectangle { visible: feld.guss; anchors.fill: parent; color: Qt.alpha(feld.a ? feld.a.text : "white", zeiger.containsMouse ? .12 : 0) }
    MouseArea {
        id: zeiger
        anchors.fill: parent
        hoverEnabled: true
        onClicked: feld.einsetzen()
    }
    Hinweis {
        wo: feld
        zeigen: zeiger.containsMouse
        text: (feld.model.name || (feld.model.fest ? "Fester Text " : "Zwischenablage ") + feld.ziffer) + "\n" + (feld.bild ? "Bild" : feld.model.text.trim().slice(0, 200))
    }
}
