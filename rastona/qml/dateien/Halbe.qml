import QtQuick

// Ein Feld des Fensters: Startseite, die Dateien eines Ordners oder der Platz für ein Terminal oder einen Browser
Rectangle {
    id: h
    property var inhalt
    property var feld
    readonly property var fenster: inhalt.fenster
    readonly property var blick: feld && !feld.gast ? feld : null
    readonly property var gast: feld && feld.gast ? feld : null
    property alias flaeche: fl
    readonly property bool start: !!blick && blick.start && !blick.suche
    readonly property bool geteilt: !!fenster && fenster.geteilt
    readonly property bool vorn: geteilt && fenster.jetzt === feld
    radius: gast ? (geteilt ? 3 : 0) : F.ecke
    color: gast ? F.karte : Qt.alpha(F.karte, .93)
    border.width: gast && !geteilt ? 0 : vorn ? 2 : 1
    border.color: vorn ? F.akzent : Qt.alpha(F.linie, .9)
    Schatten { visible: !h.gast; ecke: F.ecke; lagen: 7; tief: 3; staerke: .8 }
    Item {     // Bei mehreren Feldern trägt jedes seinen Namen, sonst steht er auf dem Reiter.
        id: ort
        visible: h.geteilt
        x: 2; y: 2; width: parent.width - 4; height: visible ? h.inhalt.kopfhoehe - 2 : 0
        Rectangle { anchors.fill: parent; radius: Math.max(0, h.radius - 2); color: h.vorn ? F.akzent : Qt.alpha(F.text, .06) }
        readonly property color schrift: h.vorn ? F.akzenttext : F.neben
        Z { id: oz; x: 9; anchors.verticalCenter: parent.verticalCenter; width: 15; height: 15; zeichen: h.fenster ? h.fenster.zeichenVon(h.feld) : ""; farbe: ort.schrift }
        T {
            anchors { left: oz.right; leftMargin: 8; right: ok.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
            text: h.blick ? h.blick.pfad || h.blick.titel : h.gast ? h.gast.titel : ""; elide: h.blick ? Text.ElideLeft : Text.ElideRight
            font.weight: h.vorn ? Font.DemiBold : Font.Normal; color: ort.schrift; font.pixelSize: 13
        }
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton; onClicked: m => { if (m.button === Qt.RightButton) { const p = mapToGlobal(m.x, m.y); h.fenster.feldmenue(h.feld, p.x, p.y); } } }
        Row {
            id: ok
            anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
            Taster { hoehe: 24; zeichen: "runter"; schrift: ort.schrift; Accessible.name: "Etwas anderes hier zeigen"; onClicked: { const p = mapToGlobal(0, height + 3); h.fenster.feldmenue(h.feld, p.x, p.y); } }
            Taster { hoehe: 24; zeichen: "zu"; schrift: ort.schrift; Accessible.name: "Schließen"; onClicked: h.fenster.schliesseFeld(h.feld) }
        }
    }
    Startseite {
        anchors { fill: parent; margins: 1; topMargin: ort.height + 1 }
        visible: h.start
        blick: h.blick
        fenster: h.fenster
    }
    Flaeche {
        id: fl
        anchors { fill: parent; margins: 1; topMargin: ort.height + 1 }
        visible: !!h.blick && !h.start
        inhalt: h.inhalt
        blick: h.blick
    }
    // Ein Gast liegt als fremdes Fenster über dieser Fläche; zu sehen ist sie nur, bis er da ist.
    Column {
        visible: !!h.gast && !h.gast.da
        anchors.centerIn: parent
        spacing: 12
        Z { anchors.horizontalCenter: parent.horizontalCenter; width: 52; height: 52; strich: 1.2; farbe: F.akzent; zeichen: h.gast && h.gast.art === "browser" ? "welt" : "terminal" }
        T { anchors.horizontalCenter: parent.horizontalCenter; text: h.gast ? h.gast.name + " kommt gleich …" : ""; color: F.neben }
    }
    DropArea { anchors.fill: parent; enabled: !!h.gast && h.gast.art === "terminal"; onDropped: d => { G.dateien(h.gast, d.urls); d.accept(Qt.CopyAction); } }
}
