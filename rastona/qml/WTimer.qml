import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Timer"
    readonly property var o: karte.o
    readonly property bool laeuft: o.ende > 0
    readonly property bool an: laeuft || o.rest > 0
    readonly property int rest: laeuft ? Math.max(0, o.ende - Math.floor(karte.zeit.jetzt.getTime() / 1000)) : o.rest || o.dauer
    function tu(was, s) { Widgets.timer(karte.kennung, was, s || 0); }
    function text(s) { return (s >= 3600 ? Math.floor(s / 3600) + ":" + Worte.zwei(Math.floor(s % 3600 / 60)) : Math.floor(s / 60)) + ":" + Worte.zwei(s % 60); }
    // "3, 0:45" -> [180, 45]
    readonly property var zeiten: karte.o.zeiten.split(",").map(z => { const m = /^\s*(\d{1,4})(?::(\d{1,2}))?\s*$/.exec(z); return m ? Number(m[1]) * 60 + Number(m[2] || 0) : 0; }).filter(s => s > 0 && s <= 86400)
    spacing: 10
    RowLayout {
        spacing: 16
        Item {
            implicitWidth: 100; implicitHeight: 100
            Shape {
                anchors.fill: parent
                layer.enabled: true
                layer.samples: 4
                ShapePath { fillColor: "transparent"; strokeColor: Qt.alpha(Thema.text, .15); strokeWidth: 7; PathAngleArc { centerX: 50; centerY: 50; radiusX: 45; radiusY: 45; startAngle: 0; sweepAngle: 360 } }
                ShapePath { fillColor: "transparent"; strokeColor: Thema.akzent; strokeWidth: 7; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 50; centerY: 50; radiusX: 45; radiusY: 45; startAngle: -90; sweepAngle: 360 * feld.rest / Math.max(feld.o.dauer, 1) } }
            }
            Schrift { anchors.centerIn: parent; text: feld.text(feld.rest); font.pixelSize: feld.rest >= 3600 ? 18 : 23; font.weight: Font.DemiBold }
        }
        ColumnLayout {
            RowLayout {
                visible: !feld.an
                spacing: 4
                Bildknopf { bild: "runter"; groesse: 16; text: "Eine Minute weniger"; enabled: feld.o.dauer > 60; onClicked: feld.karte.setze("dauer", feld.o.dauer - 60) }
                Schrift { text: feld.o.dauer % 60 ? feld.text(feld.o.dauer) : feld.o.dauer / 60 + " Min."; horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 58 }
                Bildknopf { bild: "hoch"; groesse: 16; text: "Eine Minute mehr"; enabled: feld.o.dauer < 86400; onClicked: feld.karte.setze("dauer", feld.o.dauer + 60) }
            }
            RowLayout {
                Knopf { betont: true; bild: feld.laeuft ? "pause" : "spiel"; text: feld.laeuft ? "Pause" : feld.an ? "Weiter" : "Start"; onClicked: feld.tu(feld.laeuft ? "pause" : "los") }
                Bildknopf { visible: feld.an; bild: "widerruf"; groesse: 18; text: "Zurücksetzen"; onClicked: feld.tu("stopp") }
                Knopf { visible: feld.an; padding: 6; text: "+1 Min."; Accessible.name: "Eine Minute mehr"; onClicked: feld.tu("mehr", 60) }
            }
        }
    }
    Flow {
        Layout.fillWidth: true
        visible: !feld.an
        spacing: 6
        Repeater {
            model: feld.zeiten
            Knopf { required property int modelData; text: modelData % 60 ? feld.text(modelData) : modelData / 60 + " Min."; padding: 6; leftPadding: 8; rightPadding: 8; onClicked: feld.tu("los", modelData) }
        }
    }
}
