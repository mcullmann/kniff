import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Templates as V

// Rechtsklick- und Aufklappmenü. Ein Eintrag: {name, zeichen, taste, tu, aus, haken, unter, farben, trenner, rot}
Popup {
    id: m
    property var eintraege: []
    property var weg: []            // geöffnete Untermenüs
    property int wahl: -1
    property real mx: 0
    property real my: 0
    readonly property var jetzt: weg.length ? [{name: weg[weg.length - 1].name, zurueck: true, zeichen: "zurueck"}, {trenner: true}].concat(weg[weg.length - 1].unter) : eintraege
    function zeige(liste, x, y) {
        eintraege = liste.filter(e => e);
        weg = []; wahl = -1; mx = x; my = y;
        open();
        spalte.forceActiveFocus();
    }
    property var danach: null       // läuft, wenn das Menü ganz zu ist und die Tasten zurückgegeben hat
    onClosed: { const t = danach; danach = null; if (t) Qt.callLater(t); }
    function nimm(e) {
        if (!e || e.trenner || e.aus || e.farben)
            return;
        if (e.zurueck) { weg = weg.slice(0, -1); wahl = -1; return; }
        if (e.unter) { weg = weg.concat([e]); wahl = -1; return; }
        danach = e.tu;
        close();
    }
    function weiter(um) {
        const n = jetzt.length;
        for (let i = 1; i <= n; i++) {
            const j = ((wahl < 0 && um < 0 ? 0 : wahl) + um * i + n * 2) % n;
            if (!jetzt[j].trenner && !jetzt[j].aus && !jetzt[j].farben) { wahl = j; return; }
        }
    }
    parent: V.Overlay.overlay
    x: Math.max(8, Math.min(mx, parent.width - width - 8))
    y: my + height > parent.height - 8 ? Math.max(8, parent.height - height - 8) : my
    width: jetzt.some(e => (e.name || "").length * 7 + (e.taste || "").length * 7 > 200) ? 344 : 268
    height: Math.min(spalte.implicitHeight + 12, parent ? parent.height - 16 : 600)
    padding: 6
    modal: true
    dim: false
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: F.dauer / 2; easing.type: Easing.InOutQuad }
        NumberAnimation { property: "scale"; from: .96; to: 1; duration: F.dauer / 2; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } }
    }
    transformOrigin: Popup.TopLeft
    background: Rectangle {
        radius: F.ecke; color: F.karte; border.color: F.linie
        Schatten { ecke: F.ecke; lagen: 9; tief: 5; staerke: 1.7 }
    }
    contentItem: Flickable {
        contentHeight: spalte.implicitHeight
        clip: true
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: spalte
            width: parent.width
            Keys.onDownPressed: m.weiter(1)
            Keys.onUpPressed: m.weiter(-1)
            Keys.onReturnPressed: m.nimm(m.jetzt[m.wahl])
            Keys.onEnterPressed: m.nimm(m.jetzt[m.wahl])
            Keys.onRightPressed: if (m.wahl >= 0 && m.jetzt[m.wahl].unter) m.nimm(m.jetzt[m.wahl])
            Keys.onLeftPressed: if (m.weg.length) m.nimm(m.jetzt[0])
            Repeater {
                model: m.jetzt
                Item {
                    id: zl
                    required property var modelData
                    required property int index
                    width: spalte.width
                    height: modelData.trenner ? 9 : modelData.farben ? 40 : 34
                    Rectangle { visible: !!zl.modelData.trenner; anchors.verticalCenter: parent.verticalCenter; x: 8; width: parent.width - 16; height: 1; color: F.linie }
                    Row {
                        visible: !!zl.modelData.farben
                        anchors.centerIn: parent
                        spacing: 6
                        Repeater {
                            model: zl.modelData.farben ? [""].concat(Object.keys(D.ordnerfarben)) : []
                            Rectangle {
                                required property string modelData
                                width: 20; height: 20; radius: 10
                                color: D.ordnerfarben[modelData] || F.ordner
                                border.width: fm.containsMouse ? 2 : 0; border.color: F.text
                                Z { visible: !parent.modelData; anchors.centerIn: parent; width: 13; height: 13; zeichen: "widerruf"; farbe: "white"; strich: 2.2 }
                                MouseArea { id: fm; anchors.fill: parent; hoverEnabled: true; onClicked: { m.close(); zl.modelData.farben(parent.modelData); } }
                            }
                        }
                    }
                    Rectangle {
                        visible: !zl.modelData.trenner && !zl.modelData.farben
                        anchors.fill: parent
                        radius: F.klein
                        color: m.wahl === zl.index && !zl.modelData.aus ? F.wahl : "transparent"
                        opacity: zl.modelData.aus ? .4 : 1
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: zl.modelData.name || ""
                        Z {
                            x: 9; anchors.verticalCenter: parent.verticalCenter
                            zeichen: zl.modelData.haken ? "haken" : zl.modelData.bild ? "" : zl.modelData.zeichen || ""
                            farbe: zl.modelData.rot ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : zl.modelData.haken ? F.akzent : F.text
                        }
                        Image { visible: !!zl.modelData.bild; x: 8; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; source: zl.modelData.bild || ""; sourceSize: Qt.size(20, 20) }
                        T {
                            anchors { left: parent.left; leftMargin: 38; right: taste.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                            text: zl.modelData.name || ""
                            color: zl.modelData.rot ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : F.text
                            font.weight: zl.modelData.zurueck || zl.modelData.fett ? Font.DemiBold : Font.Normal
                        }
                        T { id: taste; anchors { right: parent.right; rightMargin: zl.modelData.unter ? 28 : 11; verticalCenter: parent.verticalCenter } text: zl.modelData.taste || ""; color: F.neben; font.pixelSize: 12 }
                        Z { visible: !!zl.modelData.unter; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } width: 12; height: 12; zeichen: "vor"; strich: 2.2 }
                    }
                    MouseArea {
                        enabled: !zl.modelData.farben
                        visible: enabled
                        anchors.fill: parent
                        hoverEnabled: true
                        onEntered: m.wahl = zl.index
                        onClicked: m.nimm(zl.modelData)
                    }
                }
            }
        }
    }
}
