import QtQuick
import ".."

// Ein kleines Textprogramm zum Üben: markieren, dann fett, größer, in die Mitte. Gestaltet wird nur die erste Zeile.
Uebung {
    id: feld
    property int stand: 0
    property var wie: ({})
    readonly property var zeilen: mit.blatt || []
    readonly property var auftraege: mit.auftraege || []
    readonly property var auftrag: auftraege[stand] || ({ was: "", text: "" })
    readonly property string kopf: zeilen[0] || ""
    readonly property bool gestalten: auftraege.some(a => a.was === "fett")
    readonly property bool markiert: blatt.selectedText.trim() === (auftrag.was === "markieren" ? auftrag.ziel : kopf)
    fertig: auftraege.length > 0 && stand === auftraege.length
    property bool daneben: false            // etwas anderes markiert als verlangt
    hinweis: daneben ? (auftrag.was === "markieren" ? "Das ist etwas anderes. Klick doppelt auf das Wort „" + auftrag.ziel + "“." : "Das ist noch nicht alles. Klick dreimal schnell hintereinander.") : fertig || markiert || ["markieren", "zeile"].includes(auftrag.was) ? "" : "Markiere zuerst wieder die Überschrift: Klick dreimal schnell darauf."
    onMarkiertChanged: if (markiert && (auftrag.was === "markieren" || auftrag.was === "zeile")) ruhe.restart()
    Timer { id: pruefe; interval: 700; onTriggered: feld.daneben = blatt.selectedText.trim() !== "" && !feld.markiert && ["markieren", "zeile"].includes(feld.auftrag.was) }
    Timer { id: ruhe; interval: 350; onTriggered: if (feld.markiert) feld.stand++ }
    function druecke(was) {
        if (!markiert || !gestalten) return;
        wie = Object.assign({}, wie, { [was]: true });
        while (!fertig && wie[auftrag.was]) stand++;
    }
    Component.onCompleted: blatt.forceActiveFocus()

    Row {
        id: knoepfe
        visible: feld.gestalten
        spacing: 10
        Repeater {
            model: [["fett", "Fett"], ["gross", "Größer"], ["mitte", "Mitte"]]
            Taster {
                required property var modelData
                text: modelData[1]
                font.weight: Font.Bold
                focusPolicy: Qt.TabFocus
                betont: feld.wie[modelData[0]] === true
                Accessible.name: text + (feld.wie[modelData[0]] ? ", an" : "")
                onClicked: feld.druecke(modelData[0])
            }
        }
    }
    Rectangle {
        id: papier
        anchors { top: feld.gestalten ? knoepfe.bottom : parent.top; topMargin: feld.gestalten ? 12 : 0; left: parent.left; right: parent.right }
        height: innen.height + 48
        radius: 6
        color: "#fffefa"
        border.width: blatt.activeFocus ? 2 : 1; border.color: blatt.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3)
        // Die Überschrift ist ein eigenes Feld mit eigener Schrift. Ein Feld mit HTML, das sich beim Markieren selbst ändert, bringt Qt 6.4 zum Absturz.
        Column {
            id: innen
            x: 26; y: 24
            width: parent.width - 52
            spacing: 8
            Item {
              width: parent.width; height: blatt.height
              TextEdit {
                id: blatt
                width: Math.min(implicitWidth + 4, parent.width)
                x: feld.wie.mitte ? (parent.width - width) / 2 : 0
                readOnly: true
                selectByMouse: true
                selectByKeyboard: true
                persistentSelection: true
                onSelectedTextChanged: { feld.daneben = false; pruefe.restart(); }
                activeFocusOnTab: true
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                text: feld.kopf
                color: "#20242c"
                selectionColor: "#2f6fd0"
                selectedTextColor: "#ffffff"
                font.family: Thema.schriftart
                font.bold: feld.wie.fett === true
                font.pixelSize: Math.round((feld.wie.gross ? 40 : 26) * (Anfang.gross ? 1.25 : 1))
                Accessible.name: feld.kopf
              }
            }
            Repeater {
                model: feld.zeilen.slice(1)
                Satz { required property string modelData; width: innen.width; px: 26; color: "#20242c"; text: modelData }
            }
        }
    }
    Schrittliste {
        anchors { top: papier.bottom; topMargin: 10; left: parent.left; right: parent.right }
        spacing: 4
        stand: feld.stand
        schritte: feld.auftraege.map(a => a.text)
    }
}
