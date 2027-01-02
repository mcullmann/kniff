import QtQuick

// Die letzten 24 Stunden als Linie, bei Türen und Bewegung als Balken.
Item {
    id: v
    property var punkte: []                 // [Sekunden, Wert]
    property real ab: 0
    property real bis: 0
    property bool schalter: false
    property color farbe: Thema.akzent
    readonly property var werte: punkte.map(p => p[1])
    readonly property real tief: Math.min.apply(null, werte)
    readonly property real hoch: Math.max.apply(null, werte)
    implicitHeight: 74
    onPunkteChanged: bild.requestPaint()
    onFarbeChanged: bild.requestPaint()
    Canvas {
        id: bild
        anchors { fill: parent; bottomMargin: 16 }
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d");
            c.reset();
            const p = v.punkte;
            if (!p.length || v.bis <= v.ab) return;
            const x = t => Math.max(0, (t - v.ab) / (v.bis - v.ab)) * width, y = w => height - 4 - (v.hoch > v.tief ? (w - v.tief) / (v.hoch - v.tief) : .5) * (height - 8);
            if (v.schalter) {
                c.fillStyle = Qt.alpha(Thema.text, .1);
                c.fillRect(0, height / 2 - 8, width, 16);
                c.fillStyle = v.farbe;
                p.forEach((a, i) => { if (a[1]) c.fillRect(x(a[0]), height / 2 - 8, Math.max(1.5, x(i + 1 < p.length ? p[i + 1][0] : v.bis) - x(a[0])), 16); });
                return;
            }
            c.beginPath();
            c.moveTo(x(p[0][0]), y(p[0][1]));
            p.forEach(a => c.lineTo(x(a[0]), y(a[1])));
            c.lineTo(width, y(p[p.length - 1][1]));
            c.strokeStyle = v.farbe;
            c.lineWidth = 2;
            c.lineJoin = "round";
            c.stroke();
            c.lineTo(width, height);
            c.lineTo(x(p[0][0]), height);
            c.closePath();
            c.fillStyle = Qt.alpha(v.farbe, .15);
            c.fill();
        }
    }
    Schrift { anchors { left: parent.left; bottom: parent.bottom } text: "vor 24 Stunden"; font.pixelSize: 12; color: Thema.neben }
    Schrift { anchors { right: parent.right; bottom: parent.bottom } text: "jetzt"; font.pixelSize: 12; color: Thema.neben }
}
