import QtQuick
import QtQuick.Layouts

// Zeilen, die sich mit der Maus am Griff oder mit den Pfeilen ordnen lassen. Was in einer Zeile steht, bestimmt zeile; dort gibt es daten und nr.
Item {
    id: liste
    property var werte: []
    property Component zeile: null
    property bool ordnen: true          // Griff und Pfeile zeigen
    property int hoch: 34
    signal geordnet(var neu)
    property int zieht: -1
    property real ort: 0
    readonly property int ziel: zieht < 0 ? -1 : Math.max(0, Math.min(werte.length - 1, Math.round(ort / hoch)))
    function setze(von, nach) {
        if (von < 0 || nach < 0 || nach >= werte.length || von === nach) return;
        const l = Array.from(werte);
        l.splice(nach, 0, l.splice(von, 1)[0]);
        geordnet(l);
    }
    Layout.fillWidth: true
    implicitHeight: werte.length * hoch
    Accessible.role: Accessible.List
    Repeater {
        model: liste.werte
        Rectangle {
            id: eins
            required property var modelData
            required property int index
            readonly property bool faehrt: liste.zieht === index
            // Während des Ziehens rücken die anderen zur Seite.
            readonly property int platz: liste.zieht < 0 || faehrt ? index : index > liste.zieht && index <= liste.ziel ? index - 1 : index < liste.zieht && index >= liste.ziel ? index + 1 : index
            width: liste.width
            height: liste.hoch - 2
            y: faehrt ? liste.ort : platz * liste.hoch
            z: faehrt ? 2 : 0
            radius: Math.min(Thema.ecke, 8)
            color: faehrt ? Qt.tint(Thema.feld, Qt.alpha(Thema.akzent, .35)) : Qt.alpha(Thema.text, liste.ordnen && maus.hovered ? .08 : 0)
            Behavior on y { enabled: liste.zieht >= 0 && !eins.faehrt; NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            HoverHandler { id: maus }
            RowLayout {
                anchors { fill: parent; leftMargin: liste.ordnen ? 2 : 0 }
                spacing: 6
                Item {
                    visible: liste.ordnen && liste.werte.length > 1
                    implicitWidth: 22
                    Layout.fillHeight: true
                    Bild { anchors.centerIn: parent; width: 16; height: 16; zeichen: "liste"; opacity: griff.containsMouse || eins.faehrt ? 1 : .5 }
                    MouseArea {
                        id: griff
                        property real ab: 0
                        anchors.fill: parent
                        hoverEnabled: true
                        preventStealing: true
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        onPressed: e => { ab = mapToItem(eins, 0, e.y).y; liste.ort = eins.y; liste.zieht = eins.index; }
                        onPositionChanged: e => { if (pressed) liste.ort = Math.max(0, Math.min(liste.height - liste.hoch, mapToItem(liste, 0, e.y).y - ab)); }
                        onReleased: { const v = liste.zieht, n = liste.ziel; liste.zieht = -1; liste.setze(v, n); }
                        onCanceled: liste.zieht = -1
                    }
                }
                Loader {
                    Layout.fillWidth: true
                    property var daten: eins.modelData
                    property int nr: eins.index
                    sourceComponent: liste.zeile
                }
                Bildknopf { visible: liste.ordnen && liste.werte.length > 1; enabled: eins.index > 0; opacity: enabled ? 1 : .3; bild: "hoch"; groesse: 13; padding: 6; text: "Nach oben"; onClicked: liste.setze(eins.index, eins.index - 1) }
                Bildknopf { visible: liste.ordnen && liste.werte.length > 1; enabled: eins.index < liste.werte.length - 1; opacity: enabled ? 1 : .3; bild: "runter"; groesse: 13; padding: 6; text: "Nach unten"; onClicked: liste.setze(eins.index, eins.index + 1) }
            }
        }
    }
}
