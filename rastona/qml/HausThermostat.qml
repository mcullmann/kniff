import QtQuick
import "Haus.js" as H

// Wunschtemperatur als Bogen zum Drehen, in der Mitte groß die Zahl, darunter Minus und Plus.
Item {
    id: t
    required property var f
    property real eigen: NaN
    readonly property real wert: isNaN(eigen) ? f.wert : eigen
    readonly property bool warm: f.ist === null || wert >= f.ist
    readonly property color farbe: warm ? "#ff7a33" : "#2f9bff"
    signal gestellt(real wert)
    implicitWidth: 210; implicitHeight: 176
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: f.name + ": " + H.rund(wert) + " " + f.einheit
    Accessible.onIncreaseAction: um(1)
    Accessible.onDecreaseAction: um(-1)
    Keys.onUpPressed: um(1)
    Keys.onRightPressed: um(1)
    Keys.onDownPressed: um(-1)
    Keys.onLeftPressed: um(-1)
    function runde(w) { return Math.max(f.von, Math.min(f.bis, Math.round(w / f.schritt) * f.schritt)); }
    function um(n) { eigen = runde(wert + n * f.schritt); sende.restart(); }
    onWertChanged: bogen.requestPaint()
    onFChanged: bogen.requestPaint()
    Timer { id: sende; interval: 500; onTriggered: { t.gestellt(t.eigen); halt.restart(); } }
    Timer { id: halt; interval: 2000; onTriggered: t.eigen = NaN }
    Canvas {
        id: bogen
        anchors.fill: parent
        readonly property real mx: width / 2
        readonly property real my: 100
        readonly property real r: 86
        function winkel(w) { return (135 + 270 * (w - t.f.von) / Math.max(t.f.bis - t.f.von, .1)) * Math.PI / 180; }
        onPaint: {
            const c = getContext("2d");
            c.reset();
            c.lineCap = "round";
            c.lineWidth = 12;
            c.strokeStyle = Qt.alpha(Thema.text, .13);
            c.beginPath(); c.arc(mx, my, r, winkel(t.f.von), winkel(t.f.bis)); c.stroke();
            const a = t.f.ist === null ? t.f.von : Math.max(t.f.von, Math.min(t.f.bis, t.f.ist));
            c.strokeStyle = Qt.alpha(t.farbe, .35);
            c.beginPath(); c.arc(mx, my, r, winkel(t.f.von), winkel(t.wert)); c.stroke();
            c.strokeStyle = t.farbe;
            c.beginPath(); c.arc(mx, my, r, winkel(Math.min(a, t.wert)), winkel(Math.max(a, t.wert))); c.stroke();
            c.fillStyle = "white";
            c.beginPath(); c.arc(mx + Math.cos(winkel(t.wert)) * r, my + Math.sin(winkel(t.wert)) * r, 8, 0, 2 * Math.PI); c.fill();
        }
    }
    Column {
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 58 }
        Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: H.rund(t.wert) + "°"; font.pixelSize: 38; font.weight: Font.Light; color: t.activeFocus ? Thema.akzent : Thema.text }
        Schrift { visible: t.f.ist !== null; anchors.horizontalCenter: parent.horizontalCenter; text: t.f.ist === null ? "" : "Jetzt " + H.rund(t.f.ist) + "°"; font.pixelSize: 13; color: Thema.neben }
    }
    MouseArea {
        anchors.fill: parent
        preventStealing: true
        function nimm(e) {
            const w = (Math.atan2(e.y - bogen.my, e.x - bogen.mx) * 180 / Math.PI + 360 - 135 + 360) % 360;
            if (w <= 315) t.eigen = t.runde(t.f.von + (t.f.bis - t.f.von) * Math.min(w, 270) / 270);
        }
        function amBogen(e) { return Math.abs(Math.hypot(e.x - bogen.mx, e.y - bogen.my) - bogen.r) < 20; }
        onPressed: e => { if (amBogen(e)) { halt.stop(); nimm(e); } else e.accepted = false; }
        onPositionChanged: e => nimm(e)
        onReleased: sende.restart()
        onCanceled: t.eigen = NaN
    }
    Row {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom }
        spacing: 18
        Bildknopf { bild: "minus"; groesse: 20; text: "Kälter"; onClicked: t.um(-1) }
        Bildknopf { bild: "plus"; groesse: 20; text: "Wärmer"; onClicked: t.um(1) }
    }
}
