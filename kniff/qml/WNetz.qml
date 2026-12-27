import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Internet"
    readonly property var n: Widgets.netz[karte.kennung] || null
    readonly property var r: Widgets.rechner.netz || null
    readonly property bool gut: n !== null && n.da
    readonly property color ampel: !n ? Qt.alpha(Thema.text, .3) : !n.da ? "#e0533d" : n.ms > 150 ? "#e39a13" : "#2ba56b"
    function menge(b) { return b >= 1e6 ? (b / 1e6).toFixed(1).replace(".", ",") + " MB/s" : Math.round(b / 1e3) + " kB/s"; }
    spacing: 8
    RowLayout {
        spacing: 12
        Rectangle { implicitWidth: 16; implicitHeight: 16; radius: 8; color: feld.ampel }
        ColumnLayout {
            spacing: 0
            Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold; font.pixelSize: 16; text: !feld.n ? "Sehe nach …" : feld.gut ? (feld.n.ms > 400 ? "Internet da, aber sehr langsam" : feld.n.ms > 150 ? "Internet da, etwas langsam" : "Internet läuft") : "Kein Internet" }
            Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben
                text: !feld.n ? "" : feld.gut ? (K.system.netz ? K.system.netz : "") : feld.n.router ? "Dein Router antwortet. Die Störung liegt dahinter: Router kurz ausstecken oder beim Anbieter nachfragen." : K.system.netz ? "Verbunden mit " + K.system.netz + ", aber der Router antwortet nicht. Näher herangehen oder WLAN neu verbinden." : "Dieser Rechner ist mit keinem Netz verbunden." }
        }
        Schrift { visible: feld.gut; text: feld.gut ? feld.n.ms + " ms" : ""; font.pixelSize: 20; font.weight: Font.Light }
    }
    // Antwortzeiten der letzten Messungen; rot: keine Antwort
    Row {
        id: verlauf
        readonly property var werte: feld.n ? feld.n.verlauf : []
        readonly property int hoechste: Math.max(60, ...werte)
        Layout.fillWidth: true
        height: 34
        spacing: 2
        Repeater {
            model: verlauf.werte
            Item {
                required property int modelData
                width: (verlauf.width - 39 * 2) / 40; height: 34
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; radius: 1; height: parent.modelData < 0 ? 34 : Math.max(2, 34 * parent.modelData / verlauf.hoechste); color: parent.modelData < 0 ? "#e0533d" : Thema.akzent }
            }
        }
    }
    RowLayout {
        visible: feld.karte.o.verkehr && feld.r !== null
        Schrift { Layout.fillWidth: true; font.pixelSize: 13; text: feld.r ? "↓ " + feld.menge(feld.r.rein) : "" }
        Schrift { font.pixelSize: 13; text: feld.r ? "↑ " + feld.menge(feld.r.raus) : "" }
    }
    Knopf { visible: feld.n !== null && !feld.gut; padding: 5; bild: "wlan"; text: "Netz auswählen"; onClicked: K.tue("schnell") }
}
