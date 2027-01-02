import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Eine Ampel für alles, was ein Rechner von Zeit zu Zeit braucht. Nachgesehen wird in widgetquellen.py.
ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.daten.pruefungen || []
    readonly property int schlimm: liste.reduce((s, p) => Math.max(s, p.gut), 0)
    readonly property string titel: ""
    readonly property var farben: ["#2ba56b", "#e39a13", "#e0533d"]
    readonly property var bilder: ({ backup: "schild", platz: "platte", updates: "runterladen", akku: "akku" })
    spacing: 8
    RowLayout {
        Layout.rightMargin: feld.karte.knopfplatz
        spacing: 12
        Rectangle {
            implicitWidth: 42; implicitHeight: 42; radius: 21
            color: feld.liste.length ? feld.farben[feld.schlimm] : Qt.alpha(Thema.text, .2)
            Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Bild { anchors.centerIn: parent; width: 24; height: 24; zeichen: !feld.liste.length ? "lupe" : feld.schlimm ? "info" : "haken"; farbe: "#ffffff" }
        }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold; font.pixelSize: 16; text: !feld.liste.length ? "Sehe nach …" : feld.schlimm === 0 ? "Alles in Ordnung" : feld.schlimm === 1 ? "Fast alles in Ordnung" : "Bitte darum kümmern" }
    }
    Repeater {
        model: feld.liste.length
        RowLayout {
            id: z
            required property int index
            readonly property var d: feld.liste[index] || ({ id: "", gut: 0, text: "", tun: "", knopf: "" })
            spacing: 8
            Rectangle { implicitWidth: 10; implicitHeight: 10; radius: 5; color: feld.farben[z.d.gut] }
            Bild { Layout.preferredWidth: 17; Layout.preferredHeight: 17; zeichen: feld.bilder[z.d.id] || "info"; farbe: Thema.neben }
            Schrift { Layout.fillWidth: true; text: z.d.text; wrapMode: Text.Wrap; font.weight: z.d.gut ? Font.DemiBold : Font.Normal }
            Knopf { visible: z.d.knopf !== ""; padding: 4; leftPadding: 8; rightPadding: 8; text: z.d.knopf; onClicked: Widgets.ordnungTun(z.d.tun) }
        }
    }
}
