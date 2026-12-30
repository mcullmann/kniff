import QtQuick
import ".."

// Was Rastona besonders macht: nach Gruppen geordnet oder mit einem Wort gesucht. Ein Klick öffnet die Anleitung.
Item {
    id: buch
    property var liste: []
    property var gruppen: []
    property string gruppe: ""
    signal gruppeGewaehlt(string id)
    signal wahl(string id)
    readonly property string sucht: eingabe.text.trim().toLowerCase()
    readonly property var gefunden: sucht ? liste.filter(a => alles(a).includes(sucht)).sort((a, b) => b.name.toLowerCase().includes(sucht) - a.name.toLowerCase().includes(sucht)) : liste.filter(a => a.gruppe === gruppe)
    function alles(a) { return (a.name + " " + a.kurz + " " + a.schritte.join(" ") + " " + (a.tipp || "")).toLowerCase(); }
    Satz { id: titel; width: parent.width; px: 27; font.weight: Font.Bold; text: "Das kann Rastona" }
    Eingabe {
        id: eingabe
        anchors { top: titel.bottom; topMargin: 10 }
        width: parent.width
        font.pixelSize: Math.round(18 * (Anfang.gross ? 1.25 : 1))
        placeholderText: "Was möchtest du tun? Zum Beispiel: Handy, kopieren, Video"
        Accessible.name: "Anleitung suchen"
        Component.onCompleted: forceActiveFocus()
        onAccepted: if (buch.sucht && buch.gefunden.length) buch.wahl(buch.gefunden[0].id)
    }
    Flow {
        id: wahl
        visible: buch.sucht === ""
        anchors { top: eingabe.bottom; topMargin: 12 }
        width: parent.width
        height: visible ? implicitHeight : 0
        spacing: 8
        Repeater { model: buch.gruppen; Taster { required property var modelData; px: 15; padding: 8; leftPadding: 12; rightPadding: 12; bild: modelData.bild; text: modelData.name; betont: buch.gruppe === modelData.id; onClicked: buch.gruppeGewaehlt(modelData.id) } }
    }
    Rollfeld {
        id: rolle
        anchors { top: wahl.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: parent.bottom }
        Grid {
            id: gitter
            width: rolle.width - 12
            columns: width < 720 * (Anfang.gross ? 1.25 : 1) ? 1 : 2
            spacing: 10
            Repeater {
                model: buch.gefunden
                Wahlfeld {
                    required property var modelData
                    width: (gitter.width - (gitter.columns - 1) * 10) / gitter.columns
                    height: Anfang.gross ? 120 : 94
                    bild: modelData.bild; name: modelData.name; text: modelData.kurz
                    fertig: Anfang.gelesen.includes(modelData.id) ? "haken" : ""
                    onNimm: buch.wahl(modelData.id)
                    onActiveFocusChanged: if (activeFocus) rolle.contentItem.contentY = Math.max(0, Math.min(y - 20, gitter.height - rolle.height))
                }
            }
        }
    }
    Satz { visible: buch.gefunden.length === 0; anchors { top: wahl.bottom; topMargin: 24 } width: parent.width; text: "Dazu gibt es keine Anleitung. Versuch es mit einem anderen Wort."; color: Thema.neben }
}
