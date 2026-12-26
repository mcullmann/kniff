import QtQuick
import QtQuick.Layouts

// Rahmen um jedes Widget: Überschrift, Einstellungen, Fehlertext und beim Ändern die Knöpfe zum Verschieben.
Item {
    id: karte
    required property var model
    required property int index
    required property var zeit
    required property int spalte
    property bool schreibtisch: false
    readonly property string kennung: model.id
    readonly property string art: model.art
    readonly property var o: model.o
    readonly property string name: o.name || info.name
    readonly property var daten: Widgets.daten[kennung] || ({})
    readonly property var info: Widgets.arten.find(a => a.art === art)
    property bool einstellen: false
    readonly property var selbst: karte
    property bool gezogen: false
    readonly property var inhalt: lader.item
    readonly property color text: inhalt && inhalt.eigeneFarbe ? "#ffffff" : Thema.text
    readonly property color neben: inhalt && inhalt.eigeneFarbe ? "#e4eaf2" : Thema.neben
    function setze(was, wert) { Widgets.setze(kennung, was, wert); }

    height: flaeche.height
    z: gezogen ? 10 : 0

    // Auf dem Schreibtisch liegt die Karte direkt auf dem Bild und braucht einen dichten Grund.
    Rectangle { visible: karte.schreibtisch; anchors.fill: flaeche; radius: flaeche.radius; color: Qt.alpha(Thema.grund, .86) }
    Rectangle {
        id: flaeche
        width: parent.width
        height: innen.implicitHeight + 24
        radius: Math.min(Thema.radius, 14)
        color: karte.gezogen ? Qt.tint(Thema.grund, Qt.alpha(Thema.akzent, .3)) : o.farbe ? Qt.alpha(o.farbe, .38) : Qt.alpha(Thema.text, .06)
        gradient: karte.inhalt && karte.inhalt.verlauf && !karte.gezogen ? karte.inhalt.verlauf : null
        border.width: karte.zeit.aendern ? 1 : 0
        border.color: Qt.alpha(karte.gezogen ? Thema.akzent : Thema.text, karte.gezogen ? 1 : .25)
        HoverHandler { id: maus }

        ColumnLayout {
            id: innen
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
            spacing: 8
            RowLayout {
                visible: karte.zeit.aendern
                spacing: 0
                Item {
                    Layout.fillWidth: true
                    implicitHeight: 28
                    RowLayout {
                        anchors.fill: parent
                        spacing: 8
                        Bild { Layout.preferredWidth: 16; Layout.preferredHeight: 16; zeichen: karte.info.bild; farbe: karte.text }
                        Schrift { Layout.fillWidth: true; text: karte.name; font.weight: Font.DemiBold; elide: Text.ElideRight; color: karte.text }
                    }
                    MouseArea {
                        id: griff
                        property point start
                        anchors.fill: parent
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        preventStealing: true
                        function mitte() { return flaeche.mapToItem(null, flaeche.width / 2, 20); }
                        onPressed: e => start = Qt.point(e.x, e.y)
                        onPositionChanged: e => {
                            if (!karte.gezogen && Math.abs(e.x - start.x) + Math.abs(e.y - start.y) < 6) return;
                            karte.gezogen = true;
                            flaeche.x += e.x - start.x;
                            flaeche.y += e.y - start.y;
                            const m = mitte(), z = karte.zeit.ort(karte.kennung, m.x, m.y);
                            karte.zeit.ueber = z ? z.spalte : -1;
                        }
                        onCanceled: ende(null)
                        onReleased: {
                            const m = mitte();
                            ende(karte.gezogen ? karte.zeit.ort(karte.kennung, m.x, m.y) : null);
                        }
                        function ende(ziel) {
                            karte.gezogen = false;
                            karte.zeit.ueber = -1;
                            flaeche.x = 0;
                            flaeche.y = 0;
                            if (ziel) Widgets.verschiebe(karte.kennung, ziel.spalte, ziel.platz);
                        }
                    }
                }
                // Pfeile für alle, die nicht ziehen möchten; sie erscheinen, wenn Maus oder Tastatur da sind.
                RowLayout {
                    id: pfeile
                    spacing: 0
                    opacity: maus.hovered || children.length && Array.from(children).some(k => k.activeFocus) ? 1 : 0
                    Bildknopf { visible: karte.spalte > 0; farbe: karte.text; bild: "zurueck"; groesse: 14; padding: 6; text: "Nach links"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte - 1, karte.index) }
                    Bildknopf { visible: karte.index > 0; farbe: karte.text; bild: "hoch"; groesse: 14; padding: 6; text: "Nach oben"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte, karte.index - 1) }
                    Bildknopf { visible: karte.index < karte.zeit.anzahl[karte.spalte] - 1; farbe: karte.text; bild: "runter"; groesse: 14; padding: 6; text: "Nach unten"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte, karte.index + 1) }
                    Bildknopf { visible: karte.spalte < Widgets.allgemein.spalten - 1; farbe: karte.text; bild: "vor"; groesse: 14; padding: 6; text: "Nach rechts"; onClicked: Widgets.verschiebe(karte.kennung, karte.spalte + 1, karte.index) }
                }
                Bildknopf { farbe: karte.text; bild: "zu"; groesse: 14; padding: 6; text: "Widget wegnehmen"; onClicked: Widgets.weg(karte.kennung) }
            }
            RowLayout {
                visible: !karte.zeit.aendern && titel.text !== ""
                spacing: 6
                Layout.preferredHeight: 24
                Schrift {
                    id: titel
                    Layout.fillWidth: true
                    text: karte.einstellen ? karte.name + " einstellen" : karte.o.name || (karte.inhalt ? karte.inhalt.titel : "")
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    color: karte.text
                }
                Item { visible: zahnrad.visible; implicitWidth: 26; implicitHeight: 1 }
            }
            Loader {
                id: lader
                Layout.fillWidth: true
                visible: !karte.einstellen || karte.info.einstellbar
                Component.onCompleted: setSource("W" + karte.art[0].toUpperCase() + karte.art.slice(1) + ".qml", { karte: karte })
            }
            Schrift {
                visible: text !== "" && !karte.einstellen && !(karte.inhalt && karte.inhalt.eigeneFehler)
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: karte.neben
                text: karte.daten.fehler || karte.daten.warnung || ""
            }
            Loader { Layout.fillWidth: true; visible: active; active: karte.einstellen; sourceComponent: WidgetMehr { karte: selbst } }
        }
        Bildknopf {
            id: zahnrad
            visible: !karte.zeit.aendern
            opacity: maus.hovered || activeFocus || karte.einstellen ? 1 : karte.info.einstellbar && !karte.schreibtisch ? .65 : 0
            anchors { right: parent.right; top: parent.top; margins: 8 }
            farbe: karte.text
            bild: karte.einstellen ? "haken" : "zahnrad"
            groesse: 16
            padding: 7
            text: karte.einstellen ? "Fertig" : "Einstellen"
            onClicked: karte.einstellen = !karte.einstellen
        }
    }
}
