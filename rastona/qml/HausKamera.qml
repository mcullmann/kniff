import QtQuick
import QtQuick.Window
import "Haus.js" as H

// Das Bild einer Kamera: bewegt, wenn Home Assistant es liefert, sonst das letzte Standbild.
Rectangle {
    id: kamera
    property QtObject ding: null
    property bool klein: false          // mit Namen, zum Anklicken
    readonly property var d: ding !== null && ding.json !== "" ? JSON.parse(ding.json) : null
    readonly property bool live: ding !== null && ding.live !== ""
    readonly property string quelle: live ? H.datei(ding.live) : d !== null ? H.datei(d.bild || "") : ""
    readonly property bool bereit: a.status === Image.Ready || b.status === Image.Ready
    readonly property real form: { const i = vorn ? b : a; return i.implicitHeight > 0 ? i.implicitWidth / i.implicitHeight : 16 / 9; }
    property int breit: klein ? 640 : 1280      // so genau wird das Bild gelesen
    property bool vollbild: true        // mit Knopf und Klick für den ganzen Bildschirm
    signal geklickt()
    function gross() { Haus.zeigeGross(ding.id, Screen.name); }
    // Zwei Bilder im Wechsel: Das neue lädt verdeckt und kommt erst nach vorn, wenn es da ist. So flackert nichts.
    property bool vorn: false           // b liegt oben
    function lade() {
        const hinten = vorn ? a : b;
        if (quelle !== "" && hinten.status !== Image.Loading) hinten.source = quelle;
    }
    onQuelleChanged: lade()
    Component.onCompleted: lade()
    radius: Math.min(Thema.ecke + 3, 12)
    color: "#1b1f24"
    clip: true
    component Bildseite: Image { anchors.fill: parent; asynchronous: true; cache: false; fillMode: kamera.klein ? Image.PreserveAspectCrop : Image.PreserveAspectFit; sourceSize.width: kamera.breit }
    Bildseite { id: a; z: kamera.vorn ? 0 : 1; onStatusChanged: if (status === Image.Ready && kamera.vorn) kamera.vorn = false }
    Bildseite { id: b; z: kamera.vorn ? 1 : 0; onStatusChanged: if (status === Image.Ready && !kamera.vorn) kamera.vorn = true }
    Accessible.role: klein ? Accessible.Button : Accessible.Graphic
    Accessible.name: d ? d.name : ""
    Accessible.onPressAction: geklickt()
    activeFocusOnTab: klein
    Keys.onReturnPressed: geklickt()
    Keys.onSpacePressed: geklickt()
    Schrift { z: 2; visible: !kamera.bereit; anchors.centerIn: parent; width: parent.width - 20; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: "white"; text: kamera.d && !kamera.d.da ? "Die Kamera ist gerade nicht erreichbar." : "Hole das Bild …" }
    Rectangle {
        z: 2
        visible: kamera.klein
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 44
        gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: "#d9000000" } }
        Schrift { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 9 } text: kamera.d ? kamera.d.name : ""; color: "white"; font.weight: Font.DemiBold; font.pixelSize: 13; elide: Text.ElideRight }
    }
    Rectangle {
        z: 2
        visible: kamera.live && kamera.bereit
        anchors { left: parent.left; top: parent.top; margins: 8 }
        width: wort.implicitWidth + 24; height: 20; radius: 10
        color: "#99000000"
        Rectangle { x: 7; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: "#ff5a4d" }
        Schrift { id: wort; x: 18; anchors.verticalCenter: parent.verticalCenter; text: "Live"; font.pixelSize: 11; color: "white" }
    }
    Rectangle { z: 3; anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: kamera.activeFocus ? 2 : 0; border.color: Thema.akzent }
    MouseArea { enabled: kamera.klein || kamera.vollbild; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: kamera.klein ? kamera.geklickt() : kamera.gross() }
    Bildknopf {
        z: 4
        visible: kamera.vollbild && kamera.bereit
        anchors { right: parent.right; top: parent.top; margins: 6 }
        bild: "vollbild"; groesse: 18; padding: 7; farbe: "white"; text: "Ganzer Bildschirm"
        Rectangle { z: -1; anchors.fill: parent; radius: Thema.ecke; color: "#80000000" }
        onClicked: kamera.gross()
    }
}
