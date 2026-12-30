import QtQuick
import QtQuick.Window

// Fenster verkleinert nebeneinander: Ziffer, Pfeiltasten oder Klick wählt eines aus.
Window {
    id: wahl
    property var d: ({ zweck: "", titel: "", rechteck: { x: 0, y: 0, width: 100, height: 100 }, fenster: [] })
    property int jetzt: 0
    property bool warAktiv: false
    readonly property int anzahl: d.fenster.length
    readonly property int spalten: {
        // So viele Spalten, dass die Karten möglichst groß werden.
        let beste = 1, groesste = 0;
        for (let s = 1; s <= Math.max(anzahl, 1); s++) {
            const b = feld.width / s, h = feld.height / Math.ceil(anzahl / s), g = Math.min(b, (h - 44) * 1.6);
            if (g > groesste + 1) { groesste = g; beste = s; }
        }
        return beste;
    }
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    title: "Rastona-Fensterwahl"
    color: "transparent"
    function waehle(i) {
        if (i >= 0 && i < anzahl) Ideen.gewaehlt(d.fenster[i].nr);
    }
    Connections {
        target: Ideen
        function onWahlGezeigt(neu) {
            wahl.d = neu; wahl.jetzt = neu.jetzt; wahl.warAktiv = false;
            wahl.x = neu.rechteck.x; wahl.y = neu.rechteck.y; wahl.width = neu.rechteck.width; wahl.height = neu.rechteck.height;
            wahl.visible = true;
            feld.forceActiveFocus();
        }
        function onWahlWeg() { wahl.visible = false; }
    }
    onActiveChanged: {
        if (active) warAktiv = true;
        else if (warAktiv && visible) Ideen.wahl_zu();
    }
    Rectangle {
        anchors.fill: parent
        color: Qt.alpha(Thema.grund, K.lage.stand && wahl.d.zweck === "partner" ? .97 : .95)
        MouseArea { anchors.fill: parent; onClicked: Ideen.wahl_zu() }
    }
    Ansage { an: wahl.visible; text: wahl.d.fenster[wahl.jetzt] ? wahl.d.fenster[wahl.jetzt].titel : "" }
    Ueberschrift { id: titel; x: 28; y: 20; text: wahl.d.titel; font.pixelSize: 22 }
    Schrift {
        anchors { right: parent.right; rightMargin: 28; baseline: titel.baseline }
        visible: parent.width > 760
        text: "Ziffer drücken oder anklicken. Esc schließt."
        opacity: .75
    }
    Item {
        id: feld
        anchors { fill: parent; margins: 24; topMargin: 64 }
        focus: true
        Keys.onPressed: e => {
            const n = wahl.anzahl;
            const zahl = e.key >= Qt.Key_1 && e.key <= Qt.Key_9 ? e.key - Qt.Key_1 : -1;
            const schritt = ({ [Qt.Key_Right]: 1, [Qt.Key_Tab]: 1, [Qt.Key_Left]: -1, [Qt.Key_Backtab]: -1, [Qt.Key_Down]: wahl.spalten, [Qt.Key_Up]: -wahl.spalten })[e.key];
            e.accepted = true;
            if (zahl >= 0) wahl.waehle(zahl);
            else if (schritt && n) wahl.jetzt = (wahl.jetzt + schritt + n * wahl.spalten) % n;
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter || e.key === Qt.Key_Space) wahl.waehle(wahl.jetzt);
            else if (e.key === Qt.Key_Delete && wahl.d.zweck === "ueberblick" && n) {
                Ideen.schliesse(wahl.d.fenster[wahl.jetzt].nr);
                Ideen.wahl_zu();
            } else if (![Qt.Key_Super_L, Qt.Key_Super_R, Qt.Key_Meta, Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt].includes(e.key)) Ideen.wahl_zu();
        }
        Grid {
            anchors.centerIn: parent
            columns: wahl.spalten
            Repeater {
                model: wahl.d.fenster
                Item {
                    id: karte
                    required property var modelData
                    required property int index
                    readonly property bool da: wahl.jetzt === index
                    readonly property real platzB: width - 28
                    readonly property real platzH: height - 58
                    readonly property real mass: Math.min(platzB / modelData.breite, platzH / modelData.hoehe, 1)
                    width: feld.width / wahl.spalten
                    height: Math.min(feld.height / Math.ceil(wahl.anzahl / wahl.spalten), width * .8)
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.titel
                    Accessible.onPressAction: wahl.waehle(index)
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 4
                        radius: Thema.ecke
                        color: Qt.alpha(Thema.akzent, karte.da ? .26 : 0)
                        border.width: karte.da ? 2 : 0
                        border.color: Thema.akzent
                    }
                    Item {
                        id: rahmen
                        width: karte.modelData.vorschau ? karte.modelData.breite * karte.mass : Math.min(karte.platzB, karte.platzH * 1.5)
                        height: karte.modelData.vorschau ? karte.modelData.hoehe * karte.mass : karte.platzH
                        x: (parent.width - width) / 2
                        y: 14 + (karte.platzH - height) / 2
                        Rectangle { visible: !karte.modelData.vorschau; anchors.fill: parent; radius: Thema.ecke; color: Qt.alpha(Thema.text, .08) }
                        Image {
                            visible: karte.modelData.vorschau !== ""
                            anchors.fill: parent
                            source: karte.modelData.vorschau ? K.ganz(karte.modelData.vorschau) : ""
                            cache: false
                            smooth: true
                            mipmap: true
                        }
                        Bild {
                            visible: !karte.modelData.vorschau
                            anchors.centerIn: parent
                            width: Math.min(64, parent.height * .5); height: width
                            symbol: karte.modelData.symbol
                        }
                    }
                    Rectangle {
                        visible: karte.index < 9
                        x: rahmen.x - 8; y: rahmen.y - 8
                        width: 30; height: 30; radius: Math.min(15, Thema.ecke + 4)
                        color: Thema.akzent
                        Schrift { anchors.centerIn: parent; text: karte.index + 1; color: Thema.akzenttext; font.weight: Font.Bold; font.pixelSize: 17 }
                    }
                    Row {
                        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 12 }
                        spacing: 7
                        Bild { width: 18; height: 18; anchors.verticalCenter: parent.verticalCenter; symbol: karte.modelData.symbol }
                        Schrift {
                            text: karte.modelData.titel + (karte.modelData.wo ? "  (" + karte.modelData.wo + ")" : "")
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            width: Math.min(implicitWidth, karte.width - 60)
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        onPositionChanged: wahl.jetzt = karte.index
                        onClicked: wahl.waehle(karte.index)
                    }
                }
            }
        }
    }
}
