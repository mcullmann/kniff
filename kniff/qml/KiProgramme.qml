import QtQuick
import QtQuick.Layouts

// Die Programme, die der KI-Helfer bedienen darf, mit Suche zum Hinzufügen.
ColumnLayout {
    id: feld
    readonly property var s: Ki.stand
    property bool waehlt: false
    readonly property string gesucht: suche.text.trim().toLowerCase()
    readonly property var passende: waehlt ? K.alleProgramme.filter(p => (p.name + " " + p.text).toLowerCase().includes(gesucht)) : []
    spacing: 4
    onVisibleChanged: if (!visible) waehlt = false
    Repeater {
        model: feld.s.programme
        RowLayout {
            id: zeile
            required property var modelData
            Layout.fillWidth: true
            spacing: 8
            Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; symbol: zeile.modelData.bild }
            Schrift { Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText; text: zeile.modelData.name }
            Bildknopf { bild: "zu"; groesse: 15; padding: 7; text: zeile.modelData.name + " nicht mehr erlauben"; onClicked: Ki.programm(zeile.modelData.id, false) }
        }
    }
    Schrift { visible: feld.s.programme.length === 0; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Thema.neben; text: "Noch kein Programm dabei." }
    RowLayout {
        Layout.topMargin: 4
        spacing: 6
        Knopf {
            text: feld.waehlt ? "Fertig" : "Programm hinzufügen"
            bild: feld.waehlt ? "" : "plus"
            betont: feld.s.programme.length === 0 && !feld.waehlt
            onClicked: { feld.waehlt = !feld.waehlt; suche.text = ""; if (feld.waehlt) suche.forceActiveFocus(); }
        }
        Eingabe {
            id: suche
            visible: feld.waehlt
            Layout.fillWidth: true
            placeholderText: "Programm suchen"
            Accessible.name: placeholderText
            Keys.onDownPressed: liste.forceActiveFocus()
            onAccepted: if (feld.passende.length > 0) { const p = feld.passende[Math.max(0, liste.currentIndex)]; Ki.programm(p.id, !feld.s.programme.some(q => q.id === p.id)); }
        }
    }
    ListView {
        id: liste
        visible: feld.waehlt
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(220, Math.max(40, contentHeight))
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: feld.passende
        delegate: Zeile {
            id: programm
            required property var modelData
            readonly property bool drin: feld.s.programme.some(p => p.id === modelData.id)
            width: ListView.view.width
            text: modelData.name
            Accessible.name: modelData.name + (drin ? ", erlaubt" : "")
            highlighted: drin
            onClicked: Ki.programm(modelData.id, !drin)
            Keys.onReturnPressed: clicked()
            contentItem: RowLayout {
                spacing: 8
                Bild { Layout.preferredWidth: 20; Layout.preferredHeight: 20; symbol: programm.modelData.bild }
                Schrift { Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText; text: programm.modelData.name }
                Bild { Layout.preferredWidth: 16; Layout.preferredHeight: 16; zeichen: programm.drin ? "haken" : "plus" }
            }
        }
    }
    Schrift { visible: feld.waehlt && feld.passende.length === 0; Layout.fillWidth: true; color: Thema.neben; text: "Kein Programm heißt so." }
}
