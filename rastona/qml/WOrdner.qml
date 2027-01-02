import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string name: o.ordner.split("/").filter(t => t).pop() || "/"
    readonly property string titel: o.ordner === "" ? "Ordner im Blick" : name
    readonly property var alle: karte.daten.liste || []
    readonly property var liste: alle.slice(0, karte.viel ? 60 : o.anzahl)
    readonly property int rest: (karte.daten.zahl || 0) - liste.length
    function bild(d) { return /\.(png|jpe?g|webp|gif)$/i.test(d.name) && d.groesse < 2e7 ? "file://" + d.pfad.split("/").map(encodeURIComponent).join("/") : ""; }
    spacing: 2
    Schrift { visible: feld.o.ordner === ""; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Welchen Ordner möchtest du im Blick behalten?" }
    Flow {
        visible: feld.o.ordner === "" || feld.karte.einstellen
        Layout.fillWidth: true
        Layout.bottomMargin: 4
        spacing: 6
        Repeater { model: Widgets.ueblicheOrdner; Knopf { required property var modelData; padding: 6; bild: "ordner"; text: modelData.name; betont: feld.o.ordner === modelData.pfad; onClicked: feld.karte.setze("ordner", modelData.pfad) } }
        Knopf { padding: 6; text: "Anderer …"; onClicked: Widgets.ordnerWaehlen(feld.karte.kennung, "ordner") }
    }
    Schrift { visible: feld.o.ordner !== "" && feld.alle.length === 0 && !feld.karte.daten.fehler && !feld.karte.einstellen; text: "stand" in feld.karte.daten ? "Hier liegt nichts." : "Sehe nach …"; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen || feld.o.ansicht !== "liste" ? 0 : feld.liste.length
        Zeile {
            id: z
            required property int index
            readonly property var d: feld.liste[index] || ({ name: "", pfad: "", bild: "", zeit: 0, groesse: 0, ordner: false })
            Layout.fillWidth: true
            Layout.leftMargin: -6; Layout.rightMargin: -6
            text: d.name
            onClicked: Widgets.oeffne(d.pfad, "")
            contentItem: RowLayout {
                spacing: 8
                Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; symbol: z.d.bild }
                Schrift { Layout.fillWidth: true; text: z.d.name; elide: Text.ElideMiddle; font.pixelSize: 14 }
                Schrift { text: Worte.vor(z.d.zeit, feld.karte.zeit.jetzt); font.pixelSize: 13; color: Thema.neben }
            }
        }
    }
    Flow {
        visible: !feld.karte.einstellen && feld.o.ansicht !== "liste"
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: feld.karte.einstellen || feld.o.ansicht === "liste" ? 0 : feld.liste.length
            Rectangle {
                id: k
                required property int index
                readonly property var d: feld.liste[index] || ({ name: "", pfad: "", bild: "", groesse: 0 })
                width: 92; height: 92
                radius: Thema.ecke
                color: Qt.alpha(Thema.text, maus.containsMouse ? .14 : .05)
                border.width: activeFocus ? 2 : 0; border.color: Thema.akzent
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: d.name
                Accessible.onPressAction: Widgets.oeffne(d.pfad, "")
                Keys.onReturnPressed: Widgets.oeffne(d.pfad, "")
                Bild { visible: vorschau.status !== Image.Ready; x: 26; y: 12; width: 40; height: 40; symbol: k.d.bild }
                Image { id: vorschau; x: 8; y: 6; width: parent.width - 16; height: 58; source: feld.bild(k.d); sourceSize: Qt.size(160, 160); fillMode: Image.PreserveAspectFit; asynchronous: true; autoTransform: true }
                Schrift { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 6 } text: k.d.name; font.pixelSize: 12; elide: Text.ElideMiddle; horizontalAlignment: Text.AlignHCenter }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Widgets.oeffne(k.d.pfad, "") }
            }
        }
    }
    Knopf { visible: feld.o.ordner !== "" && !feld.karte.einstellen; Layout.topMargin: 4; padding: 6; bild: "ordner"; text: feld.rest > 0 ? "Öffnen, noch " + feld.rest + " mehr" : "Öffnen"; onClicked: Widgets.oeffne(feld.o.ordner, "") }
}
