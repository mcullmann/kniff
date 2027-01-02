import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string heute: karte.zeit.heute
    readonly property string titel: "Mein Tag"
    readonly property string jetzt: Qt.formatTime(karte.zeit.jetzt, "HH:mm")
    function gilt(p, tag) { return p.tage === "" || p.tage.includes(String((Worte.ausSchluessel(tag).getDay() + 6) % 7 + 1)); }
    readonly property var liste: o.liste.map((p, i) => Object.assign({ nr: i }, p)).filter(p => gilt(p, heute)).sort((a, b) => (a.uhr || "99").localeCompare(b.uhr || "99") || a.nr - b.nr)
    readonly property int fertig: liste.filter(p => p.erledigt.includes(heute)).length
    function aendere(nr, neu) { karte.setze("liste", o.liste.map((p, i) => i === nr ? Object.assign({}, p, neu) : p)); }
    function hake(p) { aendere(p.nr, { erledigt: p.erledigt.includes(heute) ? p.erledigt.filter(t => t !== heute) : p.erledigt.concat([heute]).slice(-60) }); }
    function dazu(text, uhr) { if (text.trim()) karte.setze("liste", o.liste.concat([{ text: text.trim(), uhr: uhr, tage: "", erledigt: [], gesagt: "" }])); }
    spacing: 6
    Schrift { visible: feld.o.liste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Was machst du jeden Tag? Jeden Morgen sind alle Häkchen wieder leer." }
    Knopf { visible: feld.o.liste.length === 0 && !feld.karte.einstellen; betont: true; bild: "plus"; text: "Etwas eintragen"; onClicked: feld.karte.einstellen = true }
    Rectangle {
        visible: feld.liste.length > 0 && !feld.karte.einstellen
        Layout.fillWidth: true
        implicitHeight: 6; radius: 3; color: Qt.alpha(Thema.text, .14)
        Rectangle { height: 6; radius: 3; width: parent.width * feld.fertig / Math.max(1, feld.liste.length); color: Thema.akzent; Behavior on width { NumberAnimation { duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } } }
    }
    Repeater {
        model: feld.karte.einstellen ? 0 : feld.liste.length
        RowLayout {
            id: eins
            required property int index
            readonly property var d: feld.liste[index] || ({ text: "", uhr: "", erledigt: [], nr: -1, tage: "" })
            readonly property bool an: d.erledigt.includes(feld.heute)
            readonly property bool offen: !an && d.uhr !== "" && d.uhr <= feld.jetzt
            spacing: 10
            Kaestchen { implicitWidth: 26; implicitHeight: 26; an: eins.an; name: (eins.d.uhr ? eins.d.uhr + " " : "") + eins.d.text; onGetippt: feld.hake(eins.d) }
            ColumnLayout {
                spacing: 2
                Schrift { Layout.fillWidth: true; text: eins.d.text; wrapMode: Text.Wrap; font.weight: eins.offen ? Font.DemiBold : Font.Normal; opacity: eins.an ? .55 : 1; TapHandler { onTapped: feld.hake(eins.d) } }
                Row {
                    visible: feld.o.woche
                    spacing: 4
                    Repeater {
                        model: 7
                        Rectangle { required property int index; readonly property string tag: Worte.plus(feld.heute, index - 6); width: 9; height: 9; radius: 5; color: eins.d.erledigt.includes(tag) ? Thema.akzent : "transparent"; border.width: 1; border.color: Qt.alpha(Thema.text, feld.gilt(eins.d, tag) ? .5 : .12); Accessible.name: Worte.tagname(tag, feld.karte.zeit.jetzt) + (eins.d.erledigt.includes(tag) ? ": gemacht" : "") }
                    }
                }
            }
            Schrift { visible: eins.d.uhr !== ""; text: eins.d.uhr; font.pixelSize: 13; font.weight: eins.offen ? Font.DemiBold : Font.Normal; color: eins.offen ? Thema.text : Thema.neben }
        }
    }
    Schrift { visible: feld.liste.length > 0 && feld.fertig === feld.liste.length && !feld.karte.einstellen; text: "Alles geschafft für heute!"; color: Thema.neben }

    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 6
        Repeater {
            model: feld.o.liste.length
            ColumnLayout {
                id: e
                required property int index
                readonly property var d: feld.o.liste[index] || ({ text: "", uhr: "", tage: "" })
                spacing: 4
                RowLayout {
                    spacing: 4
                    Schrift { Layout.fillWidth: true; text: e.d.text; elide: Text.ElideRight }
                    Eingabe { Layout.preferredWidth: 76; topPadding: 4; bottomPadding: 4; placeholderText: "Uhrzeit"; Accessible.name: "Uhrzeit für " + e.d.text; Component.onCompleted: text = e.d.uhr; onEditingFinished: { const u = Worte.uhrzeit(text); if (u === null) text = e.d.uhr; else if (u !== e.d.uhr) feld.aendere(e.index, { uhr: u, gesagt: "" }); text = u === null ? e.d.uhr : u; } }
                    Sicher { text: "Entfernen"; onJa: feld.karte.setze("liste", feld.o.liste.filter((p, i) => i !== e.index)) }
                }
                Row {
                    spacing: 4
                    Repeater {
                        model: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
                        Knopf {
                            required property string modelData
                            required property int index
                            readonly property string nr: String(index + 1)
                            readonly property bool an: e.d.tage === "" || e.d.tage.includes(nr)
                            padding: 4; leftPadding: 8; rightPadding: 8
                            text: modelData
                            betont: an
                            Accessible.role: Accessible.CheckBox
                            Accessible.checked: an
                            onClicked: { const alle = e.d.tage || "1234567", neu = an ? alle.replace(nr, "") : (alle + nr).split("").sort().join(""); if (neu) feld.aendere(e.index, { tage: neu.length === 7 ? "" : neu }); }
                        }
                    }
                }
            }
        }
        Schrift { Layout.topMargin: 4; text: "Dazu kommt"; color: Thema.neben }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Repeater { model: [["Tabletten nehmen", "08:00"], ["Zähne putzen", "07:30"], ["Schulranzen packen", "19:00"], ["Lüften", ""]].filter(v => !feld.o.liste.some(p => p.text === v[0])); Knopf { required property var modelData; text: "+ " + modelData[0]; padding: 4; leftPadding: 8; rightPadding: 8; onClicked: feld.dazu(modelData[0], modelData[1]) } }
        }
        RowLayout {
            Eingabe { id: was; Layout.fillWidth: true; placeholderText: "Etwas anderes"; onAccepted: rein.clicked() }
            Eingabe { id: wann; Layout.preferredWidth: 80; placeholderText: "Uhrzeit"; onAccepted: rein.clicked() }
            Bildknopf { id: rein; bild: "plus"; groesse: 16; text: "Eintragen"; enabled: was.text.trim() !== "" && Worte.uhrzeit(wann.text) !== null; opacity: enabled ? 1 : .4; onClicked: if (enabled) { feld.dazu(was.text, Worte.uhrzeit(wann.text)); was.text = wann.text = ""; } }
        }
        Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Erinnert wird nur, solange der Rechner an ist. Verlass dich bei wichtigen Medikamenten nicht allein darauf." }
    }
}
