import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Geburtstage"
    property bool neu: false
    readonly property var liste: karte.o.liste.map((g, nr) => {
        const jetzt = Worte.ausSchluessel(karte.zeit.heute), t = g.tag.split("-").map(Number);
        let d = new Date(jetzt.getFullYear(), t[0] - 1, t[1]);
        if (Worte.tageBis(jetzt, d) < 0) d = new Date(jetzt.getFullYear() + 1, t[0] - 1, t[1]);
        return { text: g.text, nr: nr, tag: Worte.schluessel(d), in_: Worte.tageBis(jetzt, d), alt: g.jahr ? d.getFullYear() - g.jahr : 0 };
    }).sort((a, b) => a.in_ - b.in_)
    // "3.5.2015" oder "3.5." -> [Tag, Jahr oder 0]
    function lies(s) {
        const t = Worte.tagUndMonat(s);
        if (!t || t[2].length === 2) return null;
        const m = [0, t[0], t[1], t[2]];
        const d = new Date(m[3] ? Number(m[3]) : 2000, m[2] - 1, m[1]);
        return d.getDate() === Number(m[1]) && d.getMonth() === m[2] - 1 && (!m[3] || Number(m[3]) > 1900 && Number(m[3]) <= karte.zeit.jetzt.getFullYear()) ? [Worte.zwei(d.getMonth() + 1) + "-" + Worte.zwei(d.getDate()), Number(m[3] || 0)] : null;
    }
    function trageEin() {
        const t = lies(wann.text);
        if (!t || !wer.text.trim()) return;
        karte.setze("liste", karte.o.liste.concat([{ text: wer.text.trim(), tag: t[0], jahr: t[1] }]));
        wer.text = wann.text = "";
        wer.forceActiveFocus();
    }
    spacing: 6
    Schrift { visible: feld.liste.length === 0 && !feld.neu; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Trage ein, wessen Geburtstag du nicht vergessen willst. Rastona erinnert dich." }
    Repeater {
        model: feld.liste.slice(0, feld.karte.viel ? 60 : feld.karte.o.anzahl)
        RowLayout {
            id: z
            required property var modelData
            readonly property bool heute: modelData.in_ === 0
            spacing: 8
            HoverHandler { id: maus }
            Schrift { visible: z.heute; text: "🎂"; font.family: "Noto Color Emoji"; font.pixelSize: 20 }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: z.modelData.text + (z.modelData.alt ? (z.heute ? " ist " : " wird ") + z.modelData.alt : ""); font.weight: z.modelData.in_ < 8 ? Font.DemiBold : Font.Normal; elide: Text.ElideRight }
                Schrift { Layout.fillWidth: true; font.pixelSize: 12; color: Thema.neben; text: z.heute ? "Heute!" : Worte.ausSchluessel(z.modelData.tag).toLocaleDateString(Qt.locale("de_DE"), "dddd, d. MMMM") }
            }
            Schrift { visible: !z.heute && !maus.hovered; text: z.modelData.in_ === 1 ? "morgen" : "in " + z.modelData.in_ + " Tagen"; font.pixelSize: 12; color: Thema.neben }
            Sicher { visible: maus.hovered; text: "Entfernen"; onJa: feld.karte.setze("liste", feld.karte.o.liste.filter((a, i) => i !== z.modelData.nr)) }
        }
    }
    RowLayout {
        visible: feld.neu
        Eingabe { id: wer; Layout.fillWidth: true; placeholderText: "Wer?"; onAccepted: wann.forceActiveFocus() }
        Eingabe { id: wann; Layout.preferredWidth: 118; placeholderText: "3.5.2015"; Accessible.name: "Geburtstag, das Jahr darf fehlen"; onAccepted: feld.trageEin() }
    }
    Schrift { visible: feld.neu && wann.text.length > 4 && !feld.lies(wann.text); text: "Bitte so schreiben: 3.5.2015 oder 3.5."; font.pixelSize: 12; color: Thema.neben }
    RowLayout {
        Knopf { padding: 5; bild: feld.neu ? "haken" : "plus"; text: feld.neu ? "Eintragen" : "Geburtstag eintragen"; enabled: !feld.neu || wer.text.trim() !== "" && feld.lies(wann.text) !== null; onClicked: if (feld.neu) feld.trageEin(); else { feld.neu = true; wer.forceActiveFocus(); } }
        Knopf { visible: feld.neu; padding: 5; text: "Fertig"; onClicked: feld.neu = false }
    }
}
