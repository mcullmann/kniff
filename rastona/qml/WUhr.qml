import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: ""
    readonly property date jetzt: karte.zeit.jetzt
    readonly property var staedte: karte.o.staedte
    readonly property int stunde: jetzt.getHours()      // jede Stunde neu fragen: Anderswo kann die Sommerzeit beginnen
    readonly property string eigenes: karte.o.format ? jetzt.toLocaleString(Qt.locale("de_DE"), karte.o.format) : ""
    readonly property string format: (karte.o.zwoelf ? "h:mm" : "HH:mm") + (karte.o.sekunden ? ":ss" : "") + (karte.o.zwoelf ? " AP" : "")
    // Wer den Namen einer Zeitzone kennt, trägt ihn ein; falsche fallen weg.
    readonly property var alle: staedte.concat(karte.o.zonen.split(",").map(z => z.trim()).filter(z => z && Widgets.zoneGibtEs(z)).map(z => ({ name: z.replace(/^.*\//, "").replace(/_/g, " "), zone: z })))
    spacing: 10

    RowLayout {
        visible: !feld.karte.einstellen
        spacing: 16
        Item {
            id: blatt
            visible: feld.karte.o.zeiger
            implicitWidth: 96; implicitHeight: 96
            Rectangle { anchors.fill: parent; radius: width / 2; color: Qt.alpha(Thema.text, .05); border.width: 2; border.color: Qt.alpha(Thema.text, .3) }
            Repeater {
                model: 12
                Item {
                    required property int index
                    anchors.fill: parent
                    rotation: index * 30
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 6; width: 2; height: parent.index % 3 ? 4 : 8; radius: 1; color: Qt.alpha(Thema.text, .6) }
                }
            }
            component Zeiger: Item {
                property real winkel
                property int laenge
                property real dicke
                property color farbe: Thema.text
                anchors.fill: parent
                rotation: winkel
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: parent.height / 2 - parent.laenge; width: parent.dicke; height: parent.laenge + 5; radius: width / 2; color: parent.farbe; antialiasing: true }
            }
            Zeiger { winkel: (feld.jetzt.getHours() % 12) * 30 + feld.jetzt.getMinutes() / 2; laenge: 25; dicke: 4 }
            Zeiger { winkel: feld.jetzt.getMinutes() * 6 + feld.jetzt.getSeconds() / 10; laenge: 36; dicke: 3 }
            Zeiger { winkel: feld.jetzt.getSeconds() * 6; laenge: 38; dicke: 1.5; farbe: Thema.akzent }
            Rectangle { anchors.centerIn: parent; width: 7; height: 7; radius: 4; color: Thema.akzent }
        }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: feld.eigenes || Qt.formatTime(feld.jetzt, feld.format); font.pixelSize: feld.eigenes.length > 10 ? 22 : (feld.eigenes || feld.format).length > 7 ? 32 : 44; font.weight: Font.Light }
            Schrift { Layout.fillWidth: true; elide: Text.ElideRight; text: "Woche " + Worte.woche(feld.jetzt) + ", " + feld.jetzt.getFullYear(); color: Thema.neben }
        }
    }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.alle
        RowLayout {
            id: stadt
            required property var modelData
            readonly property int um: { feld.stunde; return Widgets.versatz(modelData.zone); }
            readonly property date dort: new Date(feld.jetzt.getTime() + um * 60000)
            readonly property int tage: Worte.tageBis(feld.jetzt, dort)
            Schrift { Layout.fillWidth: true; text: stadt.modelData.name; elide: Text.ElideRight }
            Schrift {
                color: Thema.neben
                font.pixelSize: 12
                text: (stadt.tage > 0 ? "morgen, " : stadt.tage < 0 ? "gestern, " : "")
                    + (stadt.um === 0 ? "gleiche Zeit" : (stadt.um > 0 ? "+" : "−") + String(Math.abs(stadt.um) / 60).replace(".", ",") + " Std.")
            }
            Schrift { text: Qt.formatTime(stadt.dort, feld.format); font.weight: Font.DemiBold; Layout.minimumWidth: 44; horizontalAlignment: Text.AlignRight }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 8
        Umschalter { text: "Uhr mit Zeigern"; checked: feld.karte.o.zeiger; onToggled: feld.karte.setze("zeiger", checked) }
        Schrift { text: "Uhrzeit auch in"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: Widgets.staedte
                Knopf {
                    required property var modelData
                    readonly property bool an: feld.staedte.some(s => s.zone === modelData.zone)
                    text: modelData.name
                    betont: an
                    padding: 5
                    onClicked: feld.karte.setze("staedte", an ? feld.staedte.filter(s => s.zone !== modelData.zone) : feld.staedte.concat([modelData]))
                }
            }
        }
    }
}
