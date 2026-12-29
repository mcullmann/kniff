import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Rastona.Bemalen
import "../dateien"

// Durchsichtige Fläche über dem ganzen Bildschirm, oben die Werkzeuge. Die Leiste lässt sich am Griff verschieben.
Window {
    id: w
    readonly property var v: D.werte
    readonly property var l: D.lage
    readonly property bool malt: !l.bedient
    readonly property string farbe: v.werkzeug === "marker" ? v.markerfarbe : v.farbe
    title: "Rastona-Malen"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint
    color: "transparent"
    x: D.flaeche.x; y: D.flaeche.y; width: D.flaeche.width; height: D.flaeche.height
    visible: true
    onClosing: D.ende()

    readonly property bool frei: malt && !feld.schreibt
    Shortcut { enabled: w.frei; sequence: "Esc"; onActivated: if (!D.brichAb()) D.ende() }
    Shortcut { enabled: w.frei; sequence: "Ctrl+Z"; onActivated: D.nimmZurueck() }
    Shortcut { enabled: w.frei; sequences: ["Ctrl+Y", "Ctrl+Shift+Z"]; onActivated: D.wiederhole() }
    Shortcut { enabled: w.frei; sequences: ["Del", "Backspace"]; onActivated: D.leere() }
    Shortcut { enabled: w.frei; sequence: "B"; onActivated: D.bediene(true) }
    Repeater {
        model: D.werkzeuge
        Item {
            required property var modelData
            Shortcut { enabled: w.frei; sequence: modelData.taste; onActivated: D.nimmWerkzeug(modelData.id) }
        }
    }
    Connections {
        target: D
        function onMeldung(text, zurueck) { hinweis.zeige(text, false); }
        function onTipptGeaendert() {
            const t = D.tippt;
            if (t && !feld.schreibt) { feld.text = t.text; feld.schreibt = true; feld.forceActiveFocus(); feld.cursorPosition = feld.length; }
            else if (!t && feld.schreibt) { feld.schreibt = false; flaeche.forceActiveFocus(); }
        }
    }

    Blatt { anchors.fill: parent }
    MouseArea {
        id: flaeche
        anchors.fill: parent
        focus: true
        enabled: w.malt
        cursorShape: w.v.werkzeug === "text" ? Qt.IBeamCursor : Qt.CrossCursor
        onPressed: e => { forceActiveFocus(); D.druecke(e.x, e.y); }
        onPositionChanged: e => D.ziehe(e.x, e.y, (e.modifiers & Qt.ShiftModifier) !== 0)
        onReleased: D.lasse()
        onCanceled: D.lasse()
    }
    Rectangle {
        visible: feld.visible
        x: feld.x - 7; y: feld.y - 4; width: feld.width + 14; height: feld.height + 8
        radius: 4
        color: feld.o.hell ? Qt.rgba(0, 0, 0, .55) : Qt.rgba(1, 1, 1, .72)
        border.width: 2; border.color: F.akzent
    }
    TextEdit {
        id: feld
        property bool schreibt: false
        readonly property var o: D.tippt || ({ x: 0, y: 0, groesse: 20, farbe: "#000000", hell: false, text: "" })
        visible: !!D.tippt
        x: o.x + 1; y: o.y + 1
        width: Math.max(implicitWidth, 24)
        color: o.farbe
        textFormat: TextEdit.PlainText
        font.family: F.d.schrift; font.weight: Font.Bold; font.pixelSize: Math.max(1, Math.round(o.groesse))
        onTextChanged: if (schreibt) D.tippe(text)
        Keys.onEscapePressed: D.schreibeFertig(false)
        Keys.onPressed: e => {
            if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !(e.modifiers & Qt.ShiftModifier)) { D.schreibeFertig(true); e.accepted = true; }
        }
    }

    // ---- Werkzeuge
    Rectangle {
        id: leiste
        visible: !w.l.versteckt
        x: Math.round((w.width - width) / 2); y: 14
        width: reihe.width + 16; height: 54
        radius: F.ecke + 3
        color: F.karte
        border.color: F.linie
        function melde() { D.leisteLiegt(x, y, width, height); }
        onXChanged: melde()
        onYChanged: melde()
        onWidthChanged: melde()
        Component.onCompleted: melde()
        Schatten { ecke: leiste.radius; lagen: 10; tief: 5; staerke: 1.8 }
        MouseArea { anchors.fill: parent }      // Klicks zwischen die Knöpfe malen nichts

        component Strich: Rectangle { width: 1; height: 26; color: F.linie; anchors.verticalCenter: parent.verticalCenter }
        Row {
            id: reihe
            x: 8; height: parent.height
            spacing: 3
            Item {
                width: 20; height: parent.height
                Z { anchors.centerIn: parent; zeichen: "mehr"; rotation: 90; farbe: F.neben }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.SizeAllCursor
                    drag.target: leiste
                    drag.minimumX: 0; drag.maximumX: w.width - leiste.width
                    drag.minimumY: 0; drag.maximumY: w.height - leiste.height
                }
            }
            Taster { visible: w.l.klar; anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "zeiger"; wort: "Bedienen"; an: !w.malt; hilfe: "Programme anklicken, das Gemalte bleibt stehen (B)"; onClicked: D.bediene(w.malt) }
            Strich { visible: w.l.klar }
            Repeater {
                model: D.werkzeuge
                Taster { required property var modelData; anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: modelData.zeichen; betont: w.malt && w.v.werkzeug === modelData.id; hilfe: modelData.name + " (" + modelData.taste + ")"; onClicked: D.nimmWerkzeug(modelData.id) }
            }
            Strich {}
            Repeater {
                model: D.toene
                AbstractButton {
                    id: fk
                    required property string modelData
                    width: 26; height: reihe.height
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    Accessible.name: "Farbe " + modelData
                    onClicked: D.setze("farbe", modelData)
                    background: Item {
                        Rectangle { anchors.centerIn: parent; width: 26; height: 26; radius: 13; color: "transparent"; border.width: 2; border.color: F.akzent; visible: w.farbe === fk.modelData }
                        Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: fk.modelData; border.color: Qt.alpha(F.text, .3) }
                    }
                }
            }
            Strich {}
            Repeater {
                model: D.staerken
                AbstractButton {
                    id: dk
                    required property var modelData
                    width: 32; height: reihe.height
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    Accessible.name: modelData.name
                    onClicked: D.setze("staerke", modelData.wert)
                    background: Item {
                        Rectangle { anchors.centerIn: parent; width: 32; height: 36; radius: F.klein; color: w.v.staerke === dk.modelData.wert ? F.wahl : Qt.alpha(F.text, dk.hovered ? .09 : 0) }
                        Rectangle { anchors.centerIn: parent; width: 4 + dk.modelData.wert * 1.3; height: width; radius: width / 2; color: F.text }
                    }
                }
            }
            Strich {}
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "widerruf"; enabled: D.stand.zurueck; hilfe: "Rückgängig (Strg+Z)"; onClicked: D.nimmZurueck() }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "muell"; hilfe: "Alles wegwischen (Entf)"; onClicked: D.leere() }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "tafel"; an: w.l.tafel > 0; hilfe: "Weiße Tafel, dunkle Tafel, Bildschirm"; onClicked: D.wechsleTafel() }
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "kamera"; hilfe: "Foto mit allem Gemalten"; onClicked: D.fotografiere() }
            Strich {}
            Taster { anchors.verticalCenter: parent.verticalCenter; hoehe: 40; zeichen: "zu"; wort: "Ende"; hilfe: "Aufhören, das Gemalte verschwindet (Esc)"; onClicked: D.ende() }
        }
    }
    Hinweis { id: hinweis; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 90 } visible: opacity > 0 && !w.l.versteckt }
}
