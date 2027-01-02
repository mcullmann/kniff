import QtQuick
import ".."

// „Wie heißt das?“: alle Wörter aus den Kapiteln zum Nachschlagen. Gefunden wird auch, wie andere dazu sagen.
Item {
    id: buch
    property var begriffe: []
    property var gruppen: []
    readonly property string sucht: eingabe.text.trim().toLowerCase()
    readonly property var liste: sucht ? begriffe.filter(b => (b.name + " " + (b.auch || "") + " " + b.ist).toLowerCase().includes(sucht)).sort((a, b) => rang(a) - rang(b)) : begriffe.filter(b => b.gruppe === gruppe)
    property string gruppe: gruppen.length ? gruppen[0].id : ""
    // Zuerst, was so heißt; dann, was andere so nennen; zuletzt, wo es nur im Text steht
    function rang(b) { const n = b.name.toLowerCase(); return n.startsWith(sucht) ? 0 : n.includes(sucht) ? 1 : (b.auch || "").toLowerCase().includes(sucht) ? 2 : 3; }
    Satz { id: titel; width: parent.width; px: 27; font.weight: Font.Bold; text: "Wie heißt das?" }
    Eingabe {
        id: eingabe
        anchors { top: titel.bottom; topMargin: 10 }
        width: parent.width
        font.pixelSize: Math.round(19 * (Anfang.gross ? 1.25 : 1))
        placeholderText: "Ein Wort eintippen, zum Beispiel: Desktop"
        Accessible.name: "Wort suchen"
        Component.onCompleted: forceActiveFocus()
    }
    Flow {
        id: wahl
        visible: buch.sucht === ""
        anchors { top: eingabe.bottom; topMargin: 12 }
        width: parent.width
        height: visible ? implicitHeight : 0
        spacing: 8
        Repeater { model: buch.gruppen; Taster { required property var modelData; px: 16; padding: 8; leftPadding: 12; rightPadding: 12; text: modelData.name; betont: buch.gruppe === modelData.id; onClicked: buch.gruppe = modelData.id } }
    }
    Dinge { anchors { top: wahl.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: parent.bottom } dinge: buch.liste }
    Satz { visible: buch.liste.length === 0; anchors { top: wahl.bottom; topMargin: 24 } width: parent.width; text: "Dieses Wort steht hier nicht. Versuch es mit einem kürzeren Wort."; color: Thema.neben }
}
