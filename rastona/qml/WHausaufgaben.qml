import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var o: karte.o
    readonly property string heute: karte.zeit.heute
    readonly property var liste: o.liste.map((a, i) => Object.assign({ nr: i }, a)).filter(a => o.fertige || !a.fertig).sort((a, b) => a.fertig - b.fertig || (a.bis || "9") .localeCompare(b.bis || "9") || a.nr - b.nr)
    readonly property int offen: o.liste.filter(a => !a.fertig).length
    readonly property string titel: "Hausaufgaben" + (offen ? " (" + offen + ")" : "")
    readonly property color rot: Thema.text.hslLightness > .5 ? "#ff8f80" : "#b3261e"
    // Fächer aus dem Stundenplan, sonst ein paar übliche
    readonly property var faecher: {
        const s = new Set(o.liste.map(a => a.fach).filter(f => f));
        for (const w of Widgets.plaene) s.add(w);
        return s.size ? Array.from(s).slice(0, 14) : ["Deutsch", "Mathe", "Englisch", "Sachkunde"];
    }
    property string fach: ""
    property string tag: ""
    property bool test: false
    property bool neu: false
    function dazu() {
        const t = was.text.trim(), d = feld.tag || Worte.lies(wann.text, karte.zeit.jetzt);
        if (!t && !fach) return;
        karte.setze("liste", o.liste.filter(a => !a.fertig || !a.bis || a.bis >= Worte.plus(heute, -30)).concat([{ text: t || (test ? "Test" : "Aufgaben"), fach: fach, bis: d, test: test, fertig: false }]));
        was.text = wann.text = fach = tag = "";
        test = neu = false;
    }
    function hake(nr) { karte.setze("liste", o.liste.map((a, i) => i === nr ? Object.assign({}, a, { fertig: !a.fertig }) : a)); }
    spacing: 6
    Schrift { visible: feld.liste.length === 0 && !feld.neu; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: feld.o.liste.length ? "Alles fertig. Du hast frei!" : "Schreib auf, was du aufhast. Rastona erinnert dich am Tag vorher." }
    Repeater {
        model: feld.liste.length
        RowLayout {
            id: z
            required property int index
            readonly property var d: feld.liste[index] || ({ text: "", fach: "", bis: "", test: false, fertig: false, nr: -1 })
            readonly property bool eilt: !d.fertig && d.bis !== "" && d.bis <= Worte.plus(feld.heute, 1)
            spacing: 9
            HoverHandler { id: maus }
            Kaestchen { an: z.d.fertig; name: (z.d.fach ? z.d.fach + ": " : "") + z.d.text; onGetippt: feld.hake(z.d.nr) }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: z.d.fach ? z.d.fach + ": " + z.d.text : z.d.text; wrapMode: Text.Wrap; font.strikeout: z.d.fertig; opacity: z.d.fertig ? .55 : 1 }
                RowLayout {
                    visible: z.d.bis !== "" || z.d.test
                    spacing: 6
                    Rectangle { visible: z.d.test; implicitWidth: tt.implicitWidth + 12; implicitHeight: 18; radius: 9; color: Thema.akzent; Schrift { id: tt; anchors.centerIn: parent; text: "Test"; font.pixelSize: 11; color: Thema.akzenttext } }
                    Schrift { visible: z.d.bis !== ""; text: z.d.bis === "" ? "" : z.d.bis < feld.heute ? Worte.bis(z.d.bis, feld.heute) + " fällig" : Worte.tagname(z.d.bis, feld.karte.zeit.jetzt); font.pixelSize: 12; font.weight: z.eilt ? Font.DemiBold : Font.Normal; color: z.eilt ? feld.rot : Thema.neben }
                }
            }
            Bildknopf { opacity: maus.hovered || activeFocus ? 1 : 0; bild: "zu"; groesse: 12; padding: 5; text: "Entfernen"; onClicked: feld.karte.setze("liste", feld.o.liste.filter((a, i) => i !== z.d.nr)) }
        }
    }
    Knopf { visible: !feld.neu; padding: 6; bild: "plus"; text: "Neue Hausaufgabe"; onClicked: { feld.neu = true; was.forceActiveFocus(); } }
    ColumnLayout {
        visible: feld.neu
        spacing: 6
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater { model: feld.faecher; Knopf { required property string modelData; text: modelData; padding: 4; leftPadding: 9; rightPadding: 9; betont: feld.fach === modelData; onClicked: feld.fach = feld.fach === modelData ? "" : modelData } }
        }
        Eingabe { id: was; Layout.fillWidth: true; placeholderText: "Was ist auf? Seite 12, Nummer 3"; onAccepted: feld.dazu() }
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: 5
                Knopf { required property int index; readonly property string s: Worte.plus(feld.heute, index + 1); text: index === 0 ? "Morgen" : Worte.tage[Worte.ausSchluessel(s).getDay()].slice(0, 2); Accessible.name: "Bis " + Worte.tagname(s, feld.karte.zeit.jetzt); padding: 4; leftPadding: 9; rightPadding: 9; betont: feld.tag === s; onClicked: { feld.tag = feld.tag === s ? "" : s; wann.text = ""; } }
            }
        }
        Eingabe { id: wann; Layout.fillWidth: true; topPadding: 5; bottomPadding: 5; placeholderText: "oder ein Datum: 14.1."; onTextChanged: if (text) feld.tag = ""; onAccepted: feld.dazu() }
        Umschalter { text: "Das ist ein Test"; checked: feld.test; onToggled: feld.test = checked }
        RowLayout {
            Knopf { betont: true; text: "Eintragen"; enabled: was.text.trim() !== "" || feld.fach !== ""; onClicked: feld.dazu() }
            Knopf { text: "Abbrechen"; onClicked: feld.neu = false }
        }
    }
}
