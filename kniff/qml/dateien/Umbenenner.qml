import QtQuick
import QtQuick.Controls.Basic

// Viele Dateien nach einem Muster umbenennen, mit Vorschau vor dem Anwenden
Tafel {
    id: p
    property var blick
    property var uris: []
    property var o: ({})
    readonly property var plan: opened && uris.length ? D.namensplan(uris, o) : []
    readonly property string musterfehler: typeof plan === "string" ? plan : ""
    readonly property var zeilen: typeof plan === "string" ? [] : plan
    readonly property int schlecht: zeilen.filter(z => z.fehler).length
    property string fehler: ""
    function setze(k, v) { const n = Object.assign({}, o); n[k] = v; o = n; fehler = ""; }
    function zeige(b, u) { blick = b; uris = u; o = { form: "{name}", ab: 1, stellen: 0, gross: "" }; form.text = "{name}"; suchen.text = ""; ersetzen.text = ""; open(); form.forceActiveFocus(); form.selectAll(); }
    function los() {
        if (musterfehler || schlecht) return;
        fehler = D.benenneNach(blick, zeilen.map(z => z.uri), zeilen.map(z => z.neu));
        if (!fehler) close();
    }
    titel: uris.length + (uris.length === 1 ? " Element umbenennen" : " Elemente umbenennen")
    width: Math.min(820, parent ? parent.width - 40 : 820); height: Math.min(590, parent ? parent.height - 40 : 590)
    Column {
        id: oben
        y: 44; width: parent.width; spacing: 9
        Feld { id: form; width: parent.width; placeholderText: "Neuer Name"; font.family: "monospace"; onTextEdited: p.setze("form", text); onAccepted: p.los(); Accessible.name: "Neuer Name" }
        Flow {
            width: parent.width; spacing: 5
            Repeater {
                model: [["{name}", "Alter Name"], ["{nr}", "Nummer"], ["{datum}", "Datum"], ["{zeit}", "Uhrzeit"], ["{ordner}", "Ordner"]]
                Marke { required property var modelData; text: "+ " + modelData[1]; onGeklickt: { form.insert(form.cursorPosition, modelData[0]); p.setze("form", form.text); form.forceActiveFocus(); } }
            }
        }
        Row {
            spacing: 8; width: parent.width
            Feld { id: suchen; width: (parent.width - 8) / 2; placeholderText: "Suchen im alten Namen"; onTextEdited: p.setze("suchen", text) }
            Feld { id: ersetzen; width: (parent.width - 8) / 2; placeholderText: p.o.regex ? "Ersetzen durch, \\1 ist die erste Klammer" : "Ersetzen durch"; onTextEdited: p.setze("ersetzen", text) }
        }
        Flow {
            width: parent.width; spacing: 6
            Marke { text: "Regulärer Ausdruck"; an: !!p.o.regex; onGeklickt: p.setze("regex", !an) }
            Marke { text: "Groß und klein beachten"; an: !!p.o.genau; onGeklickt: p.setze("genau", !an) }
            Item { width: 8; height: 28 }
            Repeater { model: [["", "Wie bisher"], ["klein", "alles klein"], ["gross", "ALLES GROSS"], ["satz", "Erster groß"]]; Marke { required property var modelData; text: modelData[1]; an: (p.o.gross || "") === modelData[0]; onGeklickt: p.setze("gross", modelData[0]) } }
            Marke { text: ".Endung klein"; an: !!p.o.endungklein; onGeklickt: p.setze("endungklein", !an) }
            Item { width: 8; height: 28 }
            Marke { text: "Nummer ab " + (p.o.ab === undefined ? 1 : p.o.ab); onGeklickt: p.setze("ab", p.o.ab === 1 ? 0 : p.o.ab === 0 ? 10 : p.o.ab === 10 ? 100 : 1) }
            Marke { text: p.o.stellen ? p.o.stellen + " Stellen" : "Stellen: passend"; onGeklickt: p.setze("stellen", ((p.o.stellen || 0) + 1) % 6) }
        }
    }
    ListView {
        id: tafel
        anchors { top: oben.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: unten.top; bottomMargin: 12 }
        clip: true; model: p.zeilen; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Rollbalken {}
        delegate: Item {
            required property var modelData
            width: tafel.width - 10; height: 28
            T { width: parent.width / 2 - 24; anchors.verticalCenter: parent.verticalCenter; text: modelData.alt; color: F.neben; font.pixelSize: 12 }
            Z { x: parent.width / 2 - 16; width: 14; height: 14; anchors.verticalCenter: parent.verticalCenter; zeichen: "rechts"; farbe: F.neben }
            T { x: parent.width / 2 + 8; width: parent.width / 2 - 8; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; text: modelData.neu + (modelData.fehler ? "   " + modelData.fehler : ""); color: modelData.fehler ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : modelData.neu === modelData.alt ? F.neben : F.text; font.weight: modelData.neu !== modelData.alt ? Font.DemiBold : Font.Normal }
        }
    }
    Row {
        id: unten
        anchors { right: parent.right; bottom: parent.bottom } spacing: 8
        T { height: 34; verticalAlignment: Text.AlignVCenter; text: p.fehler || p.musterfehler || (p.schlecht ? p.schlecht + " Namen gehen so nicht" : ""); color: F.dunkel ? "#ff8a8a" : "#c42b1c" }
        Knopf { text: "Abbrechen"; onClicked: p.close() }
        Knopf { text: "Umbenennen"; betont: true; enabled: !p.musterfehler && !p.schlecht && p.zeilen.some(z => z.neu !== z.alt); onClicked: p.los() }
    }
}
