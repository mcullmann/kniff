import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string titel: "Wer ist dran?"
    readonly property string heute: karte.zeit.heute
    readonly property var liste: o.liste.map((a, i) => ({ nr: i, text: a.text, wer: a.wer, tage: a.tage, zuletzt: a.zuletzt, wann: a.zuletzt ? Worte.plus(a.zuletzt, a.tage) : heute })).sort((a, b) => a.wann < b.wann ? -1 : a.wann > b.wann ? 1 : a.nr - b.nr)
    readonly property var gezeigt: liste.filter(a => o.spaeter || a.wann <= heute)
    readonly property var personen: o.personen.map(p => p.text)
    // Nach dem Abhaken ist die nächste Person an der Reihe.
    function naechste(wer) { return personen.length ? personen[(personen.indexOf(wer) + 1) % personen.length] : ""; }
    function aendere(nr, neu) { karte.setze("liste", o.liste.map((a, i) => i === nr ? Object.assign({}, a, neu) : a)); }
    function dazu(text, tage) { text = text.trim(); if (text) karte.setze("liste", o.liste.concat([{ text: text, tage: tage, zuletzt: "", wer: personen.length ? personen[o.liste.length % personen.length] : "" }])); }
    property var zuletzt: null          // zum Zurücknehmen: [Nummer, alter Eintrag]
    readonly property var takte: [[1, "Jeden Tag"], [2, "Alle 2 Tage"], [3, "Alle 3 Tage"], [7, "Jede Woche"], [14, "Alle 2 Wochen"], [30, "Jeden Monat"], [90, "Alle 3 Monate"], [180, "Jedes halbe Jahr"], [365, "Jedes Jahr"]]
    spacing: 6
    Schrift { visible: feld.o.liste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Was muss immer wieder gemacht werden? Rastona sagt, wann es so weit ist und wer an der Reihe ist." }
    Knopf { visible: feld.o.liste.length === 0 && !feld.karte.einstellen; betont: true; bild: "plus"; text: "Etwas eintragen"; onClicked: feld.karte.einstellen = true }
    Schrift { visible: feld.o.liste.length > 0 && feld.gezeigt.length === 0 && !feld.karte.einstellen; text: "Alles erledigt!"; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen ? 0 : feld.gezeigt.length
        RowLayout {
            id: z
            required property int index
            readonly property var d: feld.gezeigt[index] || ({ text: "", wer: "", wann: feld.heute, nr: -1 })
            readonly property bool jetzt: d.wann <= feld.heute
            spacing: 8
            Kaestchen {
                name: z.d.text
                onGetippt: {
                    feld.zuletzt = [z.d.nr, feld.o.liste[z.d.nr]];
                    weg.restart();
                    feld.aendere(z.d.nr, { zuletzt: feld.heute, wer: feld.naechste(z.d.wer) });
                }
            }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: z.d.text; wrapMode: Text.Wrap; font.weight: z.jetzt ? Font.DemiBold : Font.Normal; opacity: z.jetzt ? 1 : .7 }
                Schrift { Layout.fillWidth: true; text: Worte.bis(z.d.wann, feld.heute); font.pixelSize: 13; color: Thema.neben; elide: Text.ElideRight }
            }
            Rectangle {
                visible: z.d.wer !== ""
                implicitWidth: wer.implicitWidth + 18; implicitHeight: 24; radius: Thema.karte
                color: z.jetzt ? Thema.akzent : Qt.alpha(Thema.text, .1)
                border.width: activeFocus ? 2 : 0; border.color: Thema.text
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: z.d.wer + ". Klick gibt es weiter."
                Accessible.onPressAction: feld.aendere(z.d.nr, { wer: feld.naechste(z.d.wer) })
                Keys.onSpacePressed: feld.aendere(z.d.nr, { wer: feld.naechste(z.d.wer) })
                Schrift { id: wer; anchors.centerIn: parent; text: z.d.wer; font.pixelSize: 13; color: z.jetzt ? Thema.akzenttext : Thema.text }
                MouseArea { id: weiter; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: feld.aendere(z.d.nr, { wer: feld.naechste(z.d.wer) }) }
                Kurzhinweis { visible: weiter.containsMouse; text: "An die nächste Person weitergeben" }
            }
        }
    }
    Timer { id: weg; interval: 8000; onTriggered: feld.zuletzt = null }
    Knopf { visible: feld.zuletzt !== null && !feld.karte.einstellen; padding: 6; bild: "widerruf"; text: "Doch noch nicht gemacht"; onClicked: { feld.aendere(feld.zuletzt[0], feld.zuletzt[1]); feld.zuletzt = null; } }

    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Schrift { text: "Wer macht mit?"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: feld.personen; Knopf { required property string modelData; required property int index; text: modelData; bild: "zu"; padding: 4; Accessible.name: modelData + " entfernen"; onClicked: feld.karte.setze("personen", feld.o.personen.filter((p, i) => i !== index)) } }
        }
        Eingabe { Layout.fillWidth: true; topPadding: 6; bottomPadding: 6; placeholderText: "Name"; Accessible.name: "Neue Person"; onAccepted: { const t = text.trim(); if (t && !feld.personen.includes(t)) { feld.karte.setze("personen", feld.o.personen.concat([{ text: t }])); feld.karte.setze("liste", feld.o.liste.map(a => a.wer ? a : Object.assign({}, a, { wer: t }))); } text = ""; } }
        Schrift { Layout.topMargin: 4; text: "Was ist zu tun?"; color: Thema.neben }
        Repeater {
            model: feld.o.liste.length
            RowLayout {
                id: e
                required property int index
                readonly property var d: feld.o.liste[index] || ({ text: "", tage: 7 })
                spacing: 4
                Schrift { Layout.fillWidth: true; text: e.d.text; elide: Text.ElideRight }
                Auswahl { Layout.preferredWidth: 130; Accessible.name: "Wie oft: " + e.d.text; model: feld.takte.map(t => t[1]); currentIndex: feld.takte.findIndex(t => t[0] === e.d.tage); displayText: currentIndex < 0 ? "Alle " + e.d.tage + " Tage" : currentText; onActivated: i => feld.aendere(e.index, { tage: feld.takte[i][0] }) }
                Sicher { text: "Entfernen"; onJa: feld.karte.setze("liste", feld.o.liste.filter((a, i) => i !== e.index)) }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: [["Blumen gießen", 3], ["Bad putzen", 7], ["Staubsaugen", 7], ["Bett beziehen", 14], ["Tisch decken", 1]].filter(v => !feld.o.liste.some(a => a.text === v[0])); Knopf { required property var modelData; text: "+ " + modelData[0]; padding: 4; leftPadding: 8; rightPadding: 8; onClicked: feld.dazu(modelData[0], modelData[1]) } }
        }
        Eingabe { Layout.fillWidth: true; topPadding: 6; bottomPadding: 6; placeholderText: "Etwas anderes"; onAccepted: { feld.dazu(text, 7); text = ""; } }
    }
}
