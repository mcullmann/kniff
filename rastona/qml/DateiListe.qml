import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

// Die letzten Änderungen aus einem Speicher oder aus allen zusammen. Im geteilten Widget gibt es zwei davon.
ColumnLayout {
    id: feld
    required property var karte
    property string teil: ""            // "/2": die zweite Hälfte
    property bool kopf: false           // eigener Name darüber
    property bool schmal: false
    readonly property string kennung: teil ? karte.o.quelle2 : karte.o.quelle
    readonly property var quelle: Widgets.quellen.find(q => q.id === kennung) || null
    readonly property var daten: Widgets.daten[karte.kennung + teil] || ({})
    readonly property var liste: daten.liste || []
    // „Dieser Rechner“ ist immer dabei; fehlt er, ist die Liste der Speicher noch unterwegs.
    readonly property bool fremd: !quelle && kennung !== "" && kennung !== "alle" && Widgets.quellen.some(q => q.id === "hier")
    property int mehr: 0
    spacing: 4

    RowLayout {
        visible: feld.kopf
        spacing: 8
        Bild { Layout.preferredWidth: 16; Layout.preferredHeight: 16; zeichen: feld.quelle && feld.quelle.art === "hier" ? "laptop" : feld.quelle && feld.quelle.art === "ordner" ? "ordner" : "wolke"; farbe: feld.karte.text }
        Schrift { Layout.fillWidth: true; text: feld.quelle ? feld.quelle.name : feld.kennung === "alle" ? "Alle Speicher" : feld.fremd ? "Nicht gefunden" : feld.kennung === "" ? "Noch leer" : ""; font.weight: Font.DemiBold; elide: Text.ElideRight }
    }
    Schrift {
        visible: feld.fremd || feld.liste.length === 0 && !feld.daten.fehler
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        text: feld.fremd ? "Diesen Speicher gibt es hier nicht." : feld.kennung === "" ? "Hier ist Platz für einen zweiten Speicher." : feld.daten.laedt || !feld.daten.stand ? "Schaue nach …" : feld.karte.o.nur || feld.karte.o.ohne ? "Keine passenden Dateien gefunden." : "Noch nichts da. Sobald du etwas speicherst, steht es hier."
        color: Thema.neben
    }
    Knopf { visible: feld.fremd || feld.liste.length === 0 && (feld.kennung === "" || !!feld.daten.stand && !feld.daten.laedt && !feld.teil && (feld.kennung === "alle" || feld.kennung === "hier")); text: feld.fremd || feld.kennung === "" ? "Speicher aussuchen" : "Speicher verbinden"; padding: 6; onClicked: feld.karte.einstellen = true }
    Repeater {
        model: feld.fremd ? [] : feld.liste.slice(0, (feld.karte.viel ? 40 : feld.karte.o.anzahl) + feld.mehr)
        Zeile {
            id: datei
            required property var modelData
            readonly property string pfad: feld.karte.o.pfade && modelData.pfad ? modelData.pfad.replace(/^\/home\/[^\/]+/, "~").replace(/\/[^\/]*$/, "") : ""
            Layout.fillWidth: true
            Layout.leftMargin: -6
            Layout.rightMargin: feld.schmal ? 0 : -6
            padding: 6
            leftPadding: 6
            rightPadding: feld.schmal ? 2 : 6
            text: modelData.name
            onClicked: Widgets.oeffne(modelData.pfad, modelData.link)
            contentItem: RowLayout {
                spacing: feld.schmal ? 8 : 10
                Bild { Layout.preferredWidth: feld.schmal ? 22 : 26; Layout.preferredHeight: Layout.preferredWidth; symbol: Widgets.dateibild(datei.modelData.name) }
                ColumnLayout {
                    spacing: 0
                    Schrift { Layout.fillWidth: true; text: datei.modelData.name; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                    Schrift {
                        Layout.fillWidth: true
                        elide: datei.pfad ? Text.ElideMiddle : Text.ElideRight
                        font.pixelSize: 13
                        color: Thema.neben
                        textFormat: Text.PlainText
                        text: [Worte.vor(datei.modelData.zeit, feld.karte.zeit.jetzt), datei.modelData.wer ? "von " + datei.modelData.wer : "",
                               datei.pfad || (feld.quelle || datei.modelData.quelle === "Dieser Rechner" ? datei.modelData.wo : datei.modelData.quelle)].filter(x => x).join("  ·  ")
                    }
                }
                Bildknopf { visible: datei.hovered && datei.modelData.pfad !== ""; bild: "ordner"; groesse: 15; padding: 6; text: "Ordner öffnen"; onClicked: Widgets.oeffne(datei.modelData.pfad.replace(/\/[^\/]*$/, ""), "") }
            }
        }
    }
    Knopf { visible: !feld.fremd && !feld.karte.viel && feld.liste.length > feld.karte.o.anzahl + feld.mehr; text: "Mehr zeigen"; padding: 6; onClicked: feld.mehr += 10 }
    Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: feld.daten.fehler || feld.daten.warnung || "" }
}
