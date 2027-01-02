import QtQuick

// Eine Reihe von Bausteinen: mit der Maus oder den Pfeilen ordnen, herausnehmen, wieder hineinholen.
Column {
    id: reihe
    property var werte: ({})            // Kennung -> Name
    property string wert: ""
    property string name: ""
    readonly property var mehrfach: ["luft", "trenner"]
    readonly property var drin: wert ? wert.split(",") : []
    readonly property var draussen: Object.keys(werte).filter(k => mehrfach.includes(k) || !drin.includes(k)).sort((a, b) => werte[a].localeCompare(werte[b]))
    signal gewaehlt(string neu)
    spacing: 4

    function setze(von, nach) {
        if (nach < 0 || nach >= drin.length || von === nach) return;
        const l = drin.slice();
        l.splice(nach, 0, l.splice(von, 1)[0]);
        gewaehlt(l.join(","));
    }
    Accessible.role: Accessible.List
    Accessible.name: name

    Item {
        id: feld
        readonly property int hoch: 36
        property int zieht: -1
        property real ort: 0
        readonly property int ziel: zieht < 0 ? -1 : Math.max(0, Math.min(reihe.drin.length - 1, Math.round(ort / hoch)))
        width: reihe.width
        height: reihe.drin.length * hoch
        Repeater {
            model: reihe.drin
            Rectangle {
                id: eins
                required property string modelData
                required property int index
                readonly property bool faehrt: feld.zieht === index
                // Während des Ziehens rücken die anderen zur Seite.
                readonly property int platz: feld.zieht < 0 || faehrt ? index : index > feld.zieht && index <= feld.ziel ? index - 1 : index < feld.zieht && index >= feld.ziel ? index + 1 : index
                width: feld.width
                height: feld.hoch - 4
                y: faehrt ? feld.ort : platz * feld.hoch
                z: faehrt ? 2 : 0
                radius: Thema.ecke
                color: Qt.tint(Thema.feld, Qt.alpha(faehrt ? Thema.akzent : Thema.text, faehrt ? .35 : maus.containsMouse ? .12 : .05))
                Behavior on y { enabled: feld.zieht >= 0 && !eins.faehrt; NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
                Bild { x: 9; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: "liste"; opacity: .6 }
                Schrift {
                    anchors { left: parent.left; leftMargin: 34; right: griffe.left; verticalCenter: parent.verticalCenter }
                    text: reihe.werte[eins.modelData] || eins.modelData
                    elide: Text.ElideRight
                }
                MouseArea {
                    id: maus
                    property real griff: 0
                    anchors.fill: parent
                    anchors.rightMargin: griffe.width
                    hoverEnabled: true
                    preventStealing: true
                    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    onPressed: e => { griff = e.y; feld.ort = eins.y; feld.zieht = eins.index; }
                    onPositionChanged: e => { if (pressed) feld.ort = Math.max(0, Math.min(feld.height - feld.hoch, mapToItem(feld, 0, e.y).y - griff)); }
                    onReleased: { const v = feld.zieht, n = feld.ziel; feld.zieht = -1; reihe.setze(v, n); }
                    onCanceled: feld.zieht = -1
                }
                Row {
                    id: griffe
                    anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    Bildknopf { bild: "hoch"; groesse: 14; enabled: eins.index > 0; opacity: enabled ? 1 : .3; text: "Weiter nach vorn"; onClicked: reihe.setze(eins.index, eins.index - 1) }
                    Bildknopf { bild: "runter"; groesse: 14; enabled: eins.index < reihe.drin.length - 1; opacity: enabled ? 1 : .3; text: "Weiter nach hinten"; onClicked: reihe.setze(eins.index, eins.index + 1) }
                    Bildknopf { bild: "zu"; groesse: 14; text: "Herausnehmen"; onClicked: reihe.gewaehlt(reihe.drin.filter((_, i) => i !== eins.index).join(",")) }
                }
            }
        }
    }
    Schrift { topPadding: 6; text: "Hineinholen"; color: Thema.neben; font.pixelSize: 13 }
    Flow {
        width: reihe.width
        spacing: 6
        Repeater {
            model: reihe.draussen
            Knopf {
                required property string modelData
                bild: "plus"
                text: reihe.werte[modelData]
                onClicked: reihe.gewaehlt(reihe.drin.concat([modelData]).join(","))
            }
        }
    }
}
