import QtQuick

// Vorschau rechts: großes Bild oder Text, dazu die wichtigsten Angaben
Rectangle {
    id: b
    property var blick
    property var inhalt
    readonly property var gew: inhalt.gewaehlt
    readonly property string uri: !visible || !blick ? "" : gew.length === 1 ? gew[0].uri : gew.length ? "" : blick.papierkorb ? "" : blick.uri
    radius: F.ecke
    color: Qt.alpha(F.karte, .93); border.color: Qt.alpha(F.linie, .9)
    Schatten { visible: b.visible; ecke: F.ecke; lagen: 7; tief: 3; staerke: .8 }
    Auskunft { id: aus; uri: b.uri; an: b.visible }
    readonly property var d: aus.d
    Column {
        visible: b.uri === "" && b.gew.length === 0
        anchors.centerIn: parent; width: parent.width - 48; spacing: 12
        Z { anchors.horizontalCenter: parent.horizontalCenter; width: 40; height: 40; zeichen: "auge"; farbe: F.neben; strich: 1.3 }
        T { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: F.neben; text: "Klick etwas an, dann siehst du es hier." }
    }
    Column {
        visible: b.gew.length > 1
        anchors.centerIn: parent; spacing: 10
        Item {
            width: 130; height: 110; anchors.horizontalCenter: parent.horizontalCenter
            Repeater { model: Math.min(3, b.gew.length); Symbol { required property int index; readonly property var e: b.gew[Math.min(2, b.gew.length - 1) - index]; x: 15 + index * 8 - 8; y: index * 5; rotation: (index - 1) * 7; width: 96; height: 96; ordner: e.ordner; gruppe: e.gruppe; endung: e.endung } }
        }
        T { anchors.horizontalCenter: parent.horizontalCenter; text: b.blick ? b.blick.auswahlzahl + " ausgewählt" : ""; font.pixelSize: 16; font.weight: Font.DemiBold }
    }
    Item {
        visible: b.gew.length < 2 && !!b.d
        anchors { fill: parent; margins: 16 }
        Item {
            id: bild
            width: parent.width; height: Math.min(230, parent.height * .42)
            readonly property bool text: !!b.d && !!b.d.text && !b.d.vorschau
            Rectangle {
                visible: bild.text; anchors.fill: parent; radius: F.klein; color: F.dunkel ? Qt.darker(F.karte, 1.25) : "#fbfbfd"; border.color: F.linie; clip: true
                T { x: 11; y: 9; width: parent.width - 20; height: parent.height - 16; text: bild.text ? b.d.text : ""; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 10; clip: true; font.family: b.d && b.d.gruppe === "code" ? "monospace" : F.d.schrift }
            }
            Rectangle { visible: foto.status === Image.Ready; anchors.centerIn: foto; width: foto.paintedWidth + 6; height: foto.paintedHeight + 6; radius: 3; color: "white"; Schatten { ecke: 3; lagen: 5; tief: 3; staerke: 1.1 } }
            Image { id: foto; anchors { fill: parent; margins: 6 } source: b.d ? b.d.vorschau : ""; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
            Symbol { visible: !!b.d && !b.d.vorschau && !bild.text; anchors.centerIn: parent; width: Math.min(144, parent.height); height: width; ordner: !!b.d && b.d.ordner; farbe: b.d ? b.d.farbe : ""; zeichen: b.d ? b.d.zeichen : ""; gruppe: b.d ? b.d.gruppe : "sonst"; endung: b.d ? b.d.endung : ""; inhalt: b.d ? b.d.inhalt : [] }
        }
        T { id: nm; anchors { top: bild.bottom; topMargin: 14 } width: parent.width; text: b.d ? b.d.name : ""; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 3; horizontalAlignment: Text.AlignHCenter }
        Rectangle { id: st; anchors { top: nm.bottom; topMargin: 14 } width: parent.width; height: 1; color: F.linie }
        Angaben { id: an; anchors { top: st.bottom; topMargin: 14 } width: parent.width; d: b.d }
        Row {
            visible: b.gew.length === 1 && !b.blick.papierkorb
            anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
            spacing: 6
            Knopf { text: "Öffnen"; betont: true; focusPolicy: Qt.NoFocus; onClicked: b.inhalt.oeffne(false) }
            Knopf { text: "Eigenschaften"; focusPolicy: Qt.NoFocus; onClicked: b.inhalt.eigenschaften() }
        }
    }
}
