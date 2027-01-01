import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Gewohnheiten"
    function vor(n) { const d = Worte.ausSchluessel(karte.zeit.heute); d.setDate(d.getDate() - n); return Worte.schluessel(d); }
    readonly property var tage: Array.from({ length: karte.o.tage }, (x, i) => vor(karte.o.tage - 1 - i))
    // Tage am Stück; heute darf noch offen sein.
    function serie(g) { let n = 0; for (let i = g.tage.includes(karte.zeit.heute) ? 0 : 1; g.tage.includes(vor(i)); i++) n++; return n; }
    function hake(nr, tag) { karte.setze("liste", karte.o.liste.map((g, i) => i !== nr ? g : { text: g.text, tage: g.tage.includes(tag) ? g.tage.filter(t => t !== tag) : g.tage.concat([tag]).sort() })); }
    spacing: 8
    Schrift { visible: feld.karte.o.liste.length === 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Was möchtest du jeden Tag tun?" }
    Flow {
        visible: feld.karte.o.liste.length === 0
        Layout.fillWidth: true
        spacing: 5
        Repeater { model: ["Genug trinken", "Lesen", "Bewegen", "Üben", "Aufräumen"]; Knopf { required property string modelData; text: modelData; padding: 5; onClicked: feld.karte.setze("liste", feld.karte.o.liste.concat([{ text: modelData, tage: [] }])) } }
    }
    Repeater {
        model: feld.karte.o.liste.length
        ColumnLayout {
            id: g
            required property int index
            readonly property var modelData: feld.karte.o.liste[index] || ({ text: "", tage: [] })
            readonly property int serie: feld.serie(modelData)
            spacing: 3
            HoverHandler { id: maus }
            RowLayout {
                Schrift { Layout.fillWidth: true; text: g.modelData.text; elide: Text.ElideRight }
                Schrift { visible: !maus.hovered && g.serie > 1; text: g.serie + " Tage am Stück"; font.pixelSize: 12; color: Thema.neben }
                Sicher { visible: maus.hovered; text: "Entfernen"; onJa: feld.karte.setze("liste", feld.karte.o.liste.filter((a, i) => i !== g.index)) }
            }
            RowLayout {
                spacing: 6
                Repeater {
                    model: feld.tage
                    ColumnLayout {
                        id: t
                        required property string modelData
                        readonly property bool heute: modelData === feld.karte.zeit.heute
                        spacing: 1
                        Kaestchen { implicitWidth: t.heute ? 26 : 22; implicitHeight: implicitWidth; radius: width / 2; Layout.alignment: Qt.AlignHCenter; an: g.modelData.tage.includes(t.modelData); name: g.modelData.text + ", " + Worte.tagname(t.modelData, feld.karte.zeit.jetzt); onGetippt: feld.hake(g.index, t.modelData) }
                        Schrift { Layout.alignment: Qt.AlignHCenter; text: t.heute ? "heute" : Worte.tage[Worte.ausSchluessel(t.modelData).getDay()].slice(0, 2); font.pixelSize: 10; color: Thema.neben }
                    }
                }
            }
        }
    }
    Eingabe { Layout.fillWidth: true; placeholderText: "Neue Gewohnheit"; onAccepted: if (text.trim()) { feld.karte.setze("liste", feld.karte.o.liste.concat([{ text: text.trim(), tage: [] }])); text = ""; } }
}
