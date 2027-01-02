import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var m: Widgets.musik
    readonly property bool da: m.titel !== undefined
    readonly property string titel: da ? "" : "Musik"
    spacing: 8
    Schrift { visible: !feld.da; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Gerade spielt nichts. Starte Musik oder ein Video, dann erscheint es hier."; color: Thema.neben }
    RowLayout {
        visible: feld.da
        spacing: 12
        Rectangle {
            implicitWidth: 72; implicitHeight: 72
            radius: Thema.ecke
            color: Qt.alpha(Thema.akzent, .3)
            Bild { visible: huelle.status !== Image.Ready; anchors.centerIn: parent; width: 32; height: 32; zeichen: "musik" }
            Image { id: huelle; anchors.fill: parent; source: feld.da && feld.m.bild !== "" ? "image://fremd/" + encodeURIComponent(feld.m.bild) : ""; sourceSize: Qt.size(144, 144); fillMode: Image.PreserveAspectCrop; asynchronous: true }
        }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; text: feld.da ? feld.m.titel : ""; font.weight: Font.DemiBold; elide: Text.ElideRight }
            Schrift { Layout.fillWidth: true; text: feld.da ? feld.m.wer : ""; color: Thema.neben; elide: Text.ElideRight }
            RowLayout {
                spacing: 2
                Bildknopf { enabled: feld.da && feld.m.zurueck; opacity: enabled ? 1 : .4; bild: "davor"; groesse: 18; padding: 6; text: "Voriges Stück"; onClicked: Widgets.musikTun("Previous") }
                Bildknopf {
                    bild: feld.da && feld.m.spielt ? "pause" : "spiel"
                    groesse: 22; padding: 6; text: feld.da && feld.m.spielt ? "Pause" : "Abspielen"; onClicked: Widgets.musikTun("PlayPause")
                }
                Bildknopf { enabled: feld.da && feld.m.vor; opacity: enabled ? 1 : .4; bild: "weiter"; groesse: 18; padding: 6; text: "Nächstes Stück"; onClicked: Widgets.musikTun("Next") }
            }
        }
    }
    // Die Stelle im Stück kommt nur ab und zu vom Programm; dazwischen zählt die Uhr weiter.
    readonly property real stelle: da ? Math.min(m.laenge, m.pos + (m.spielt ? karte.zeit.jetzt.getTime() / 1000 - m.stand : 0)) : 0
    RowLayout {
        visible: feld.da && feld.karte.o.balken && feld.m.laenge > 0
        spacing: 8
        component Zeitpunkt: Schrift { property real s; text: Math.floor(Math.max(s, 0) / 60) + ":" + Worte.zwei(Math.floor(Math.max(s, 0) % 60)); font.pixelSize: 13; color: Thema.neben }
        Zeitpunkt { s: feld.stelle }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 4; radius: 2
            color: Qt.alpha(Thema.text, .18)
            Rectangle { height: 4; radius: 2; color: Thema.akzent; width: feld.da && feld.m.laenge > 0 ? parent.width * Math.max(feld.stelle, 0) / feld.m.laenge : 0 }
        }
        Zeitpunkt { s: feld.da ? feld.m.laenge : 0 }
    }
}
