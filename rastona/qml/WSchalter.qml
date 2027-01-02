import QtQuick
import QtQuick.Layouts

// Große Knöpfe für das, was man ständig umstellt. Welche es hier gibt und wie sie stehen, weiß widgetquellen.py.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Schalter"
    readonly property var stand: JSON.parse(Widgets.schalter)
    readonly property var arten: [["ton", "Ton", "ton"], ["wlan", "WLAN", "wlan"], ["bluetooth", "Bluetooth", "bluetooth"], ["still", "Nicht stören", "glocke"], ["nacht", "Nachtlicht", "mond"], ["spiel", "Spielmodus", "spielgeraet"],
                                 ["ruhe", "Weniger Bewegung", "laub"], ["foto", "Bildschirmfoto", "kamera"], ["schreibtisch", "Schreibtisch zeigen", "monitor"], ["sperren", "Sperren", "schloss"], ["ausschalten", "Ausschalten …", "aus"]].filter(a => a[0] in stand)
    // Die üblichen sechs; gibt es davon hier kaum welche, die ersten, die es gibt.
    readonly property var ueblich: ["ton", "wlan", "still", "nacht", "foto", "sperren"]
    readonly property var gewaehlt: karte.o.liste.length ? karte.o.liste.map(x => x.id) : ueblich.filter(i => i in stand).length > 2 ? ueblich : arten.slice(0, 6).map(a => a[0])
    readonly property var gezeigt: gewaehlt.map(i => arten.find(a => a[0] === i)).filter(a => a)
    function nimm(id, an) { karte.setze("liste", (an ? gewaehlt.concat([id]) : gewaehlt.filter(x => x !== id)).map(x => ({ id: x }))); }
    spacing: 6
    Item {
        id: gitter
        readonly property int n: feld.karte.o.nebeneinander
        readonly property real b: Math.floor((width - (n - 1) * 8) / n)
        readonly property int h: feld.karte.o.namen ? 78 : 54
        visible: !feld.karte.einstellen
        Layout.fillWidth: true
        implicitHeight: Math.ceil(feld.gezeigt.length / n) * (h + 8) - 8
        Repeater {
            model: feld.karte.einstellen ? 0 : feld.gezeigt.length
            Rectangle {
                id: s
                required property int index
                readonly property var d: feld.gezeigt[index] || ["", "", ""]
                readonly property var zustand: feld.stand[d[0]]
                readonly property bool an: zustand === true
                x: index % gitter.n * (gitter.b + 8); y: Math.floor(index / gitter.n) * (gitter.h + 8)
                width: gitter.b; height: gitter.h
                radius: Math.min(Thema.ecke + 3, 12)
                color: an ? Thema.akzent : Qt.alpha(Thema.text, maus.containsMouse ? .16 : .09)
                scale: maus.pressed ? .96 : 1
                border.width: activeFocus ? 2 : 0; border.color: an ? Thema.text : Thema.akzent
                Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
                Behavior on scale { NumberAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
                activeFocusOnTab: true
                Accessible.role: zustand === null ? Accessible.Button : Accessible.CheckBox
                Accessible.name: d[1]
                Accessible.checked: an
                Accessible.onPressAction: Widgets.schalte(d[0])
                Keys.onSpacePressed: Widgets.schalte(d[0])
                Keys.onReturnPressed: Widgets.schalte(d[0])
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 8
                    spacing: 6
                    Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 24; height: 24; zeichen: s.d[0] === "ton" && !s.an ? "stumm" : s.d[2]; farbe: s.an ? Thema.akzenttext : Thema.text }
                    Schrift { visible: feld.karte.o.namen; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: s.d[1]; font.pixelSize: 13; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; color: s.an ? Thema.akzenttext : Thema.text }
                }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Widgets.schalte(s.d[0]) }
                Hinweis { wo: s; zeigen: maus.containsMouse && !feld.karte.o.namen; text: s.d[1] }
            }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 2
        Schrift { text: "Welche Knöpfe möchtest du?"; color: Thema.neben }
        Repeater { model: feld.arten; Umschalter { required property var modelData; text: modelData[1]; checked: feld.gewaehlt.includes(modelData[0]); onToggled: feld.nimm(modelData[0], checked) } }
        Schrift { Layout.topMargin: 6; text: "Reihenfolge"; color: Thema.neben }
        Sortierliste { werte: feld.gezeigt; onGeordnet: neu => feld.karte.setze("liste", neu.map(a => ({ id: a[0] }))); zeile: Schrift { text: parent && parent.daten ? parent.daten[1] : "" } }
    }
}
