import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string titel: "Spielstand"
    readonly property var werte: o.liste.map(p => p.punkte)
    readonly property int vorn: werte.length && !werte.every(w => w === werte[0]) ? (o.wenig ? Math.min(...werte) : Math.max(...werte)) : NaN
    readonly property bool gespielt: werte.some(w => w !== 0)
    readonly property bool geschafft: o.ziel > 0 && werte.some(w => w >= o.ziel)
    readonly property bool fuehrt: gespielt && !werte.every(w => w === werte[0])
    function istVorn(p) { return fuehrt && p.punkte === vorn; }
    function gib(nr, um) { karte.setze("liste", o.liste.map((p, i) => i === nr ? { text: p.text, punkte: p.punkte + um, siege: p.siege } : p)); }
    function neueRunde(zaehlt) { karte.setze("liste", o.liste.map(p => ({ text: p.text, punkte: 0, siege: p.siege + (zaehlt && istVorn(p) ? 1 : 0) }))); }
    spacing: 6
    Schrift { visible: feld.o.liste.length === 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Wer spielt mit?" }
    Schrift { visible: feld.geschafft; Layout.fillWidth: true; wrapMode: Text.Wrap; font.weight: Font.DemiBold; text: feld.o.liste.filter(p => feld.istVorn(p)).map(p => p.text).join(", ") + ": gewonnen!" }
    Repeater {
        model: feld.o.liste.length
        RowLayout {
            id: z
            required property int index
            readonly property var d: feld.o.liste[index] || ({ text: "", punkte: 0, siege: 0 })
            spacing: 6
            HoverHandler { id: maus }
            Bild { Layout.preferredWidth: 15; Layout.preferredHeight: 15; zeichen: "sternvoll"; farbe: Thema.akzent; opacity: feld.istVorn(z.d) ? 1 : 0; Behavior on opacity { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } } }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: z.d.text; elide: Text.ElideRight; font.weight: feld.istVorn(z.d) ? Font.DemiBold : Font.Normal }
                Schrift { visible: z.d.siege > 0; text: z.d.siege === 1 ? "1 Runde gewonnen" : z.d.siege + " Runden gewonnen"; font.pixelSize: 12; color: Thema.neben }
            }
            Sicher { opacity: maus.hovered || fragt ? 1 : 0; text: z.d.text + " entfernen"; onJa: feld.karte.setze("liste", feld.o.liste.filter((p, i) => i !== z.index)) }
            Bildknopf { bild: "minus"; groesse: 15; padding: 6; text: "Weniger für " + z.d.text; onClicked: feld.gib(z.index, -feld.o.schritt) }
            Schrift { Layout.minimumWidth: 44; horizontalAlignment: Text.AlignHCenter; text: z.d.punkte; font.pixelSize: 20; font.weight: Font.DemiBold }
            Bildknopf { bild: "plus"; groesse: 15; padding: 6; text: "Mehr für " + z.d.text; onClicked: feld.gib(z.index, feld.o.schritt) }
        }
    }
    Eingabe { Layout.fillWidth: true; placeholderText: "Name"; Accessible.name: "Wer spielt noch mit?"; onAccepted: if (text.trim()) { feld.karte.setze("liste", feld.o.liste.concat([{ text: text.trim(), punkte: 0, siege: 0 }])); text = ""; } }
    Flow {
        visible: feld.gespielt
        Layout.fillWidth: true
        spacing: 6
        Knopf { padding: 6; bild: "neustart"; text: "Neue Runde"; onClicked: feld.neueRunde(true) }
        Knopf { visible: feld.o.liste.some(p => p.siege > 0); id: nullen; property bool fragt: false; padding: 6; betont: fragt; text: fragt ? "Wirklich?" : "Alles auf null"; onClicked: { if (fragt) feld.karte.setze("liste", feld.o.liste.map(p => ({ text: p.text, punkte: 0, siege: 0 }))); fragt = !fragt; } Timer { running: nullen.fragt; interval: 4000; onTriggered: nullen.fragt = false } }
    }
}
