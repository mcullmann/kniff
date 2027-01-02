import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Templates as V

// Leertaste: die Datei groß ansehen, ohne ein Programm zu öffnen. Pfeiltasten blättern weiter.
Popup {
    id: s
    property var inhalt
    property var blick
    readonly property var e: inhalt.gewaehlt.length ? inhalt.gewaehlt[0] : null
    function oeffne() { open(); feld.forceActiveFocus(); }
    parent: V.Overlay.overlay
    x: 0; y: 0; width: parent ? parent.width : 0; height: parent ? parent.height : 0
    padding: 0; modal: true; dim: false
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: F.dauer; easing.type: Easing.InOutQuad } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
    onClosed: inhalt.fokus()
    background: Rectangle { color: Qt.rgba(.03, .04, .07, .84) }
    Auskunft { id: aus; uri: s.visible && s.e ? s.e.uri : ""; warten: 20 }
    contentItem: Item {
        id: feld
        function weiter(um) {
            const n = s.blick.anzahl; if (!n) return;
            const i = (s.blick.fokus + um + n) % n;
            s.blick.waehle(i, "allein"); s.blick.zeige(i);
        }
        Keys.onPressed: e => {
            e.accepted = true;
            if (e.key === Qt.Key_Space || e.key === Qt.Key_Escape) s.close();
            else if (e.key === Qt.Key_Right || e.key === Qt.Key_Down) weiter(1);
            else if (e.key === Qt.Key_Left || e.key === Qt.Key_Up) weiter(-1);
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { s.close(); s.inhalt.oeffne(false); }
            else e.accepted = false;
        }
        MouseArea { anchors.fill: parent; onClicked: s.close(); onWheel: w => feld.weiter(w.angleDelta.y < 0 ? 1 : -1) }
        Item {
            id: buehne
            anchors { fill: parent; margins: 70; topMargin: 64; bottomMargin: 84 }
            readonly property bool text: !!aus.d && !!aus.d.text && !aus.d.vorschau
            Image {
                id: gross
                anchors.fill: parent
                property bool kaputt: false
                onStatusChanged: if (status === Image.Error) kaputt = true
                Connections { target: aus; function onUriChanged() { gross.kaputt = false; } }
                source: !aus.d ? "" : kaputt ? aus.d.vorschau : s.e && s.e.gruppe === "bild" && s.e.uri.startsWith("file:") ? "image://fremd/" + encodeURIComponent(s.e.uri) : aus.d.vorschau
                asynchronous: true; autoTransform: true; mipmap: true
                fillMode: implicitWidth > width || implicitHeight > height || implicitWidth < 200 ? Image.PreserveAspectFit : Image.Pad
                sourceSize: Qt.size(2400, 0)
            }
            Rectangle {
                visible: buehne.text; anchors.centerIn: parent; width: Math.min(parent.width, 760); height: parent.height; radius: F.ecke; color: F.karte
                Flickable { anchors { fill: parent; margins: 24 } contentHeight: tx.height; clip: true; T { id: tx; width: parent.width; text: buehne.text ? aus.d.text : ""; wrapMode: Text.Wrap; elide: Text.ElideNone; font.family: aus.d && aus.d.gruppe === "code" ? "monospace" : F.d.schrift } }
                MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton }
            }
            Symbol { visible: !!aus.d && !aus.d.vorschau && !buehne.text && gross.status !== Image.Ready; anchors.centerIn: parent; width: 230; height: 230; ordner: !!aus.d && aus.d.ordner; farbe: aus.d ? aus.d.farbe : ""; zeichen: aus.d ? aus.d.zeichen : ""; gruppe: aus.d ? aus.d.gruppe : "sonst"; endung: aus.d ? aus.d.endung : ""; inhalt: aus.d ? aus.d.inhalt : [] }
        }
        Column {
            anchors { bottom: parent.bottom; bottomMargin: 24; horizontalCenter: parent.horizontalCenter } spacing: 4
            T { anchors.horizontalCenter: parent.horizontalCenter; text: s.e ? s.e.name : ""; color: "white"; font.pixelSize: 16; font.weight: Font.DemiBold }
            T { anchors.horizontalCenter: parent.horizontalCenter; color: "#c5cad6"; font.pixelSize: 13; text: (aus.d ? [aus.d.typ, aus.d.umfang, aus.d.masse, aus.d.zeit].filter(x => x).join("  ·  ") : "") }
        }
        Repeater {
            model: [["links", -1], ["rechts", 1]]
            Rectangle {
                required property var modelData
                x: modelData[1] < 0 ? 16 : feld.width - 56; anchors.verticalCenter: parent.verticalCenter
                width: 40; height: 40; radius: 20; color: Qt.rgba(1, 1, 1, pm.containsMouse ? .28 : .13)
                Z { anchors.centerIn: parent; zeichen: modelData[0]; farbe: "white"; strich: 2 }
                MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; onClicked: feld.weiter(modelData[1]) }
            }
        }
    }
}
