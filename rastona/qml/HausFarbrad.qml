import QtQuick

// Farbkreis: außen kräftig, in der Mitte weiß.
Item {
    id: rad
    property var wert: []               // [Farbton 0 bis 360, Sättigung 0 bis 100]
    property var eigen: null            // während des Ziehens und kurz danach
    readonly property var hs: eigen || (wert.length === 2 ? wert : null)
    signal gewaehlt(var hs)
    implicitWidth: 132; implicitHeight: 132
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Keys.onLeftPressed: dreh(-10)
    Keys.onRightPressed: dreh(10)
    function dreh(grad) { const a = hs || [30, 80]; eigen = [(a[0] + grad + 360) % 360, Math.max(a[1], 20)]; gewaehlt(eigen); halt.restart(); }
    Canvas {
        anchors.fill: parent
        onPaint: {
            const c = getContext("2d"), m = width / 2;
            c.reset();
            for (let i = 0; i < 360; i += 2) {
                c.beginPath();
                c.moveTo(m, m);
                c.arc(m, m, m - 1, (i - 91.5) * Math.PI / 180, (i - 88) * Math.PI / 180);
                c.closePath();
                c.fillStyle = Qt.hsva(i / 360, 1, 1, 1);
                c.fill();
            }
            const g = c.createRadialGradient(m, m, 0, m, m, m - 1);
            g.addColorStop(0, "rgba(255,255,255,1)");
            g.addColorStop(1, "rgba(255,255,255,0)");
            c.fillStyle = g;
            c.beginPath();
            c.arc(m, m, m - 1, 0, 2 * Math.PI);
            c.fill();
        }
    }
    Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: rad.activeFocus ? 2 : 1; border.color: rad.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3) }
    Rectangle {
        visible: rad.hs !== null
        readonly property real w: rad.hs ? (rad.hs[0] - 90) * Math.PI / 180 : 0
        readonly property real weit: rad.hs ? rad.hs[1] / 100 * (rad.width / 2 - 10) : 0
        x: rad.width / 2 + Math.cos(w) * weit - 10
        y: rad.height / 2 + Math.sin(w) * weit - 10
        width: 20; height: 20; radius: 10
        color: rad.hs ? Qt.hsva(rad.hs[0] / 360, rad.hs[1] / 100, 1, 1) : "white"
        border { width: 3; color: "white" }
        Rectangle { anchors { fill: parent; margins: -1 } radius: 11; color: "transparent"; border.color: "#66000000" }
    }
    MouseArea {
        anchors.fill: parent
        preventStealing: true
        function nimm(e) {
            const dx = e.x - width / 2, dy = e.y - height / 2;
            rad.eigen = [Math.round((Math.atan2(dy, dx) * 180 / Math.PI + 450) % 360), Math.round(Math.min(1, Math.hypot(dx, dy) / (width / 2 - 10)) * 100)];
        }
        onPressed: e => { halt.stop(); nimm(e); }
        onPositionChanged: e => { nimm(e); if (!takt.running) takt.start(); }
        onReleased: { takt.stop(); rad.gewaehlt(rad.eigen); halt.restart(); }
        onCanceled: rad.eigen = null
    }
    Timer { id: takt; interval: 250; onTriggered: if (rad.eigen) rad.gewaehlt(rad.eigen) }
    Timer { id: halt; interval: 1500; onTriggered: rad.eigen = null }
}
