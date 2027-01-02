import QtQuick

// Kurze Meldung unten im Fenster, bei Bedarf mit „Rückgängig“
Rectangle {
    id: h
    property bool zurueck: false
    function zeige(t, z) { wort.text = t; zurueck = z; da = true; uhr.restart(); }
    property bool da: false
    width: reihe.width + 28; height: Math.max(44, wort.implicitHeight + 24); radius: F.ecke
    color: F.dunkel ? Qt.lighter(F.karte, 1.35) : "#1f2937"
    opacity: da ? 1 : 0
    visible: opacity > 0
    scale: da ? 1 : .95
    z: 20
    Behavior on opacity { NumberAnimation { duration: F.dauer; easing.type: Easing.InOutQuad } }
    Behavior on scale { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
    Schatten { ecke: h.radius; lagen: 8; tief: 4; staerke: 1.6 }
    Timer { id: uhr; interval: h.zurueck ? 7000 : 4500; onTriggered: h.da = false }
    Row {
        id: reihe
        x: 16; height: parent.height; spacing: 12
        T { id: wort; anchors.verticalCenter: parent.verticalCenter; color: "white"; width: Math.min(implicitWidth, 460); wrapMode: Text.Wrap; elide: Text.ElideNone }
        Rectangle {
            visible: h.zurueck; anchors.verticalCenter: parent.verticalCenter
            width: rw.implicitWidth + 22; height: 28; radius: F.klein; color: Qt.rgba(1, 1, 1, rm.containsMouse ? .26 : .15)
            T { id: rw; anchors.centerIn: parent; text: "Rückgängig"; color: "white"; font.weight: Font.DemiBold }
            MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; onClicked: { h.da = false; D.nimmZurueck(); } }
        }
    }
}
