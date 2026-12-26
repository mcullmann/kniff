import QtQuick

// Eine Hälfte des Fensters: Startseite oder die Dateien eines Ordners
Rectangle {
    id: h
    property var inhalt
    property var blick
    property int nummer: 0
    property alias flaeche: fl
    readonly property bool start: !!blick && blick.start && !blick.suche
    readonly property bool vorn: inhalt.fenster && inhalt.fenster.geteilt && inhalt.fenster.seite === nummer
    radius: F.ecke
    color: Qt.alpha(F.karte, .93)
    border.width: vorn ? 2 : 1
    border.color: vorn ? F.akzent : Qt.alpha(F.linie, .9)
    Schatten { ecke: F.ecke; lagen: 7; tief: 3; staerke: .8 }
    Rectangle {     // Bei zwei Hälften steht der Ort über beiden, sonst nur in der Pfadzeile.
        id: ort
        visible: h.inhalt.fenster && h.inhalt.fenster.geteilt
        x: 1; y: 1; width: parent.width - 2; height: visible ? 32 : 0; radius: F.ecke
        color: Qt.alpha(F.akzent, h.vorn ? .16 : .04)
        T { x: 14; width: parent.width - 28; anchors.verticalCenter: parent.verticalCenter; text: h.blick ? h.blick.pfad || h.blick.titel : ""; elide: Text.ElideLeft; font.weight: h.vorn ? Font.DemiBold : Font.Normal; color: h.vorn ? F.text : F.neben; font.pixelSize: 12 }
        MouseArea { anchors.fill: parent; onClicked: h.inhalt.nimmHalbe(h.nummer) }
    }
    Startseite {
        anchors { fill: parent; margins: 1; topMargin: ort.height + 1 }
        visible: h.start
        blick: h.blick
        fenster: h.inhalt.fenster
        nummer: h.nummer
    }
    Flaeche {
        id: fl
        anchors { fill: parent; margins: 1; topMargin: ort.height + 1 }
        visible: !h.start
        inhalt: h.inhalt
        blick: h.blick
        nummer: h.nummer
    }
}
