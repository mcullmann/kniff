import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Lernzeit"
    readonly property var o: karte.o
    readonly property bool arbeit: o.phase === "arbeit"
    readonly property bool laeuft: o.ende > 0
    readonly property bool an: laeuft || o.rest > 0
    readonly property int ganz: o[o.phase] * 60
    readonly property int rest: laeuft ? Math.max(0, o.ende - Math.floor(karte.zeit.jetzt.getTime() / 1000)) : o.rest || ganz
    readonly property int geschafft: o.tag === karte.zeit.heute ? o.geschafft : 0
    readonly property color ton: arbeit ? Thema.akzent : "#2ba56b"
    function tu(was) { Widgets.lernzeit(karte.kennung, was); }
    spacing: 8
    RowLayout {
        spacing: 16
        Item {
            implicitWidth: 104; implicitHeight: 104
            Shape {
                anchors.fill: parent
                layer.enabled: true
                layer.samples: 4
                ShapePath { fillColor: "transparent"; strokeColor: Qt.alpha(Thema.text, .15); strokeWidth: 8; PathAngleArc { centerX: 52; centerY: 52; radiusX: 46; radiusY: 46; startAngle: 0; sweepAngle: 360 } }
                ShapePath { fillColor: "transparent"; strokeColor: feld.ton; strokeWidth: 8; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 52; centerY: 52; radiusX: 46; radiusY: 46; startAngle: -90; sweepAngle: 360 * feld.rest / Math.max(feld.ganz, 1) } }
            }
            Schrift { anchors.centerIn: parent; text: Math.floor(feld.rest / 60) + ":" + Worte.zwei(feld.rest % 60); font.pixelSize: 24; font.weight: Font.DemiBold }
        }
        ColumnLayout {
            spacing: 6
            Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold; text: feld.arbeit ? "Konzentrieren" : "Pause: aufstehen, trinken, aus dem Fenster schauen" }
            RowLayout {
                spacing: 2
                Knopf { betont: true; bild: feld.laeuft ? "pause" : "spiel"; text: feld.laeuft ? "Anhalten" : feld.an ? "Weiter" : "Los"; onClicked: feld.tu(feld.laeuft ? "pause" : "los") }
                Bildknopf { visible: feld.an || !feld.arbeit; bild: "weiter"; groesse: 16; text: feld.arbeit ? "Gleich Pause machen" : "Pause überspringen"; onClicked: feld.tu("weiter") }
                Bildknopf { visible: feld.an || !feld.arbeit; bild: "widerruf"; groesse: 16; text: "Von vorn"; onClicked: feld.tu("stopp") }
            }
        }
    }
    RowLayout {
        spacing: 6
        Repeater { model: feld.o.runden; Rectangle { required property int index; implicitWidth: 12; implicitHeight: 12; radius: 6; color: index < (feld.geschafft % feld.o.runden || (feld.geschafft && !feld.arbeit ? feld.o.runden : 0)) ? feld.ton : Qt.alpha(Thema.text, .18) } }
        Schrift { Layout.fillWidth: true; Layout.leftMargin: 6; font.pixelSize: 13; color: Thema.neben; elide: Text.ElideRight; text: feld.geschafft ? "Heute " + feld.geschafft + (feld.geschafft === 1 ? " Runde" : " Runden") + " geschafft" : feld.o.arbeit + " Minuten arbeiten, " + feld.o.pause + " Minuten Pause" }
    }
}
