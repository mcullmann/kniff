import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Stundenplan"
    readonly property var tagnamen: ["Mo", "Di", "Mi", "Do", "Fr", "Sa"].slice(0, karte.o.samstag ? 6 : 5)
    // "8:00-8:45, …" -> [{von: 480, bis: 525}, …] in Minuten seit Mitternacht
    readonly property var zeiten: karte.o.zeiten.split(",").map(z => { const m = /^\s*(\d{1,2})[:.](\d{2})\s*[-–]\s*(\d{1,2})[:.](\d{2})\s*$/.exec(z); return m ? { von: m[1] * 60 + Number(m[2]), bis: m[3] * 60 + Number(m[4]) } : null; }).filter(z => z && z.bis > z.von)
    readonly property int minute: karte.zeit.jetzt.getHours() * 60 + karte.zeit.jetzt.getMinutes()
    readonly property int heute: (karte.zeit.jetzt.getDay() + 6) % 7 + 1
    // Nach der letzten Stunde zeigt der Plan gleich den nächsten Schultag.
    readonly property int naechster: {
        for (let i = 0; i < 8; i++) {
            const t = (heute - 1 + i) % 7 + 1, st = stunden(t);
            if (t <= tagnamen.length && st.length && (i > 0 || minute < (zeiten[st[st.length - 1].stunde - 1] || { bis: 1440 }).bis)) return t;
        }
        return Math.min(heute, tagnamen.length);
    }
    property int gewaehlt: 0
    onHeuteChanged: gewaehlt = 0
    onGewaehltChanged: if (gewaehlt) zurueck.restart()
    Timer { id: zurueck; interval: 300000; onTriggered: if (feld.karte.einstellen) restart(); else feld.gewaehlt = 0 }      // danach wieder der Tag, um den es gerade geht
    readonly property int tag: gewaehlt || naechster
    function stunden(t) { return karte.o.plan.filter(p => p.tag === t).sort((a, b) => a.stunde - b.stunde); }
    function text(m) { return Math.floor(m / 60) + ":" + Worte.zwei(m % 60); }
    function setze(stunde, fach, raum) {
        fach = fach.trim();
        karte.setze("plan", karte.o.plan.filter(p => p.tag !== tag || p.stunde !== stunde).concat(fach ? [{ text: fach, tag: tag, stunde: stunde, raum: raum.trim() }] : []));
    }
    readonly property var zeilen: {
        const st = stunden(tag);
        return st.map(p => ({ stunde: p.stunde, p: p }));
    }
    spacing: 4
    RowLayout {
        visible: feld.karte.o.plan.length > 0 || feld.karte.einstellen
        spacing: 4
        Repeater {
            model: feld.tagnamen
            Knopf { required property string modelData; required property int index; Layout.fillWidth: true; mittig: true; Layout.preferredWidth: 1; leftPadding: 4; rightPadding: 4; padding: 6; text: modelData; betont: feld.tag === index + 1; onClicked: feld.gewaehlt = index + 1 }
        }
    }
    Schrift { visible: feld.karte.o.plan.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Trage deine Fächer ein. Dann siehst du immer, welche Stunde gerade ist und was danach kommt." }
    Knopf { visible: feld.karte.o.plan.length === 0 && !feld.karte.einstellen; betont: true; bild: "stift"; text: "Stundenplan eintragen"; onClicked: feld.karte.einstellen = true }
    Schrift { visible: feld.zeilen.length === 0 && feld.karte.o.plan.length > 0; text: "Frei!"; color: Thema.neben }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.zeilen
        Rectangle {
            id: z
            required property var modelData
            readonly property var zeit: feld.zeiten[modelData.stunde - 1] || null
            readonly property bool jetzt: zeit !== null && feld.tag === feld.heute && feld.minute >= zeit.von && feld.minute < zeit.bis
            Layout.fillWidth: true
            Layout.leftMargin: -6; Layout.rightMargin: -6
            implicitHeight: 32
            radius: Math.min(Thema.ecke, 8)
            color: jetzt ? Qt.alpha(Thema.akzent, .28) : "transparent"
            opacity: zeit !== null && feld.tag === feld.heute && !feld.gewaehlt && feld.minute >= zeit.bis ? .5 : 1
            RowLayout {
                anchors { fill: parent; leftMargin: 6; rightMargin: 6 }
                spacing: 8
                Schrift { Layout.preferredWidth: 44; text: z.zeit ? feld.text(z.zeit.von) : z.modelData.stunde + "."; font.pixelSize: 13; color: Thema.neben }
                Schrift { Layout.fillWidth: true; text: z.modelData.p.text; font.weight: z.jetzt ? Font.DemiBold : Font.Normal; elide: Text.ElideRight }
                Schrift { text: z.jetzt ? "noch " + (z.zeit.bis - feld.minute) + " Min." : z.modelData.p.raum; font.pixelSize: 13; color: z.jetzt ? Thema.text : Thema.neben }
            }
        }
    }
    Repeater {
        model: feld.karte.einstellen ? feld.zeiten.length : 0       // nur die Zahl: Neue Zeilen nähmen einem beim Tippen die Eingabe weg
        RowLayout {
            id: e
            required property int index
            readonly property var p: feld.stunden(feld.tag).find(p => p.stunde === index + 1) || null
            readonly property string fachname: p ? p.text : ""
            readonly property string raumname: p ? p.raum : ""
            onFachnameChanged: fach.text = fachname
            onRaumnameChanged: if (!raum.activeFocus) raum.text = raumname
            spacing: 6
            Schrift { Layout.preferredWidth: 44; text: feld.text((feld.zeiten[e.index] || { von: 0 }).von); font.pixelSize: 13; color: Thema.neben }
            Eingabe { id: fach; Layout.fillWidth: true; topPadding: 6; bottomPadding: 6; placeholderText: "Fach"; Component.onCompleted: text = e.fachname; onEditingFinished: if (text !== e.fachname) feld.setze(e.index + 1, text, raum.text) }
            Eingabe { id: raum; Layout.preferredWidth: 76; topPadding: 6; bottomPadding: 6; placeholderText: "Raum"; Component.onCompleted: text = e.raumname; onEditingFinished: if (fach.text.trim() && text !== e.raumname) feld.setze(e.index + 1, fach.text, text) }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        Schrift { text: "Wann die Stunden sind"; color: Thema.neben; Layout.topMargin: 4 }
        Eingabe { Layout.fillWidth: true; font.pixelSize: 13; Component.onCompleted: { text = feld.karte.o.zeiten; cursorPosition = 0; } onEditingFinished: feld.karte.setze("zeiten", text.trim()) }
        Schrift { visible: feld.zeiten.length < feld.karte.o.zeiten.split(",").length; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Bitte so schreiben: 8:00-8:45, 8:50-9:35" }
    }
}
