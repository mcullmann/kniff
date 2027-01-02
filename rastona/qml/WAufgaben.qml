import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.o.liste
    readonly property string heute: karte.zeit.heute
    readonly property int offen: liste.filter(a => !a.fertig).length
    readonly property string titel: "Aufgaben" + (offen ? " (" + offen + ")" : "")
    readonly property color rot: Thema.text.hslLightness > .5 ? "#ff8f80" : "#b3261e"
    // nr bleibt der Platz in der ganzen Liste, auch wenn die Anzeige anders sortiert.
    readonly property var gezeigt: {
        const a = liste.map((a, i) => ({ text: a.text, fertig: a.fertig, bis: a.bis || "", nr: i })), f = karte.o.fertige;
        return f === "weg" ? a.filter(a => !a.fertig) : f === "unten" ? a.filter(a => !a.fertig).concat(a.filter(a => a.fertig)) : a;
    }
    function aendere(i, neu) { karte.setze("liste", neu ? liste.map((a, j) => j === i ? Object.assign({}, a, neu) : a) : liste.filter((a, j) => j !== i)); }
    // „Steuer 31.7.“ wird zu einer Aufgabe mit Datum.
    function dazu(text) {
        const m = /^(.*\S)\s+(?:bis\s+)?(\d{1,2}[.\/]\d{1,2}[.\/]?(?:\d{4}|\d{2})?)$/.exec(text.trim()), tag = m ? Worte.lies(m[2], karte.zeit.jetzt) : "";
        if (text.trim()) karte.setze("liste", liste.concat([{ text: tag ? m[1] : text.trim(), fertig: false, bis: tag }]));
    }
    spacing: 4
    Repeater {
        model: feld.karte.einstellen ? 0 : feld.gezeigt.length      // nur die Zahl, damit beim Abhaken der Fokus bleibt
        RowLayout {
            id: zeile
            required property int index
            readonly property var d: feld.gezeigt[index] || ({ text: "", fertig: false, bis: "", nr: -1 })
            spacing: 8
            HoverHandler { id: maus }
            Kaestchen { an: zeile.d.fertig; name: zeile.d.text; onGetippt: feld.aendere(zeile.d.nr, { fertig: !zeile.d.fertig }) }
            ColumnLayout {
                spacing: 0
                Schrift { Layout.fillWidth: true; text: zeile.d.text; wrapMode: Text.Wrap; font.strikeout: zeile.d.fertig; opacity: zeile.d.fertig ? .6 : 1; TapHandler { onTapped: feld.aendere(zeile.d.nr, { fertig: !zeile.d.fertig }) } }
                Schrift { visible: zeile.d.bis !== "" && !zeile.d.fertig; text: zeile.d.bis === "" ? "" : zeile.d.bis < feld.heute ? Worte.bis(zeile.d.bis, feld.heute) + " fällig" : Worte.tagname(zeile.d.bis, feld.karte.zeit.jetzt); font.pixelSize: 13; color: zeile.d.bis <= feld.heute ? feld.rot : Thema.neben }
            }
            Bildknopf { opacity: maus.hovered || activeFocus ? 1 : 0; bild: "zu"; groesse: 12; padding: 6; text: "Entfernen"; onClicked: feld.aendere(zeile.d.nr, null) }
        }
    }
    Eingabe { visible: !feld.karte.einstellen; Layout.fillWidth: true; placeholderText: "Neue Aufgabe"; onAccepted: { feld.dazu(text); text = ""; } }
    Knopf { visible: !feld.karte.einstellen && feld.liste.length > feld.offen; text: "Erledigte wegräumen"; padding: 6; onClicked: feld.karte.setze("liste", feld.liste.filter(a => !a.fertig)) }

    Schrift { visible: feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben; text: "Umbenennen, ordnen und ein Datum geben. An dem Tag erinnert dich Rastona." }
    Sortierliste {
        visible: feld.karte.einstellen
        hoch: 40
        werte: feld.karte.einstellen ? feld.liste : []
        onGeordnet: neu => feld.karte.setze("liste", neu)
        zeile: RowLayout {
            id: z
            spacing: 4
            readonly property var d: parent ? parent.daten : null
            readonly property int nr: parent ? parent.nr : -1
            Eingabe { Layout.fillWidth: true; topPadding: 4; bottomPadding: 4; font.pixelSize: 13; Accessible.name: "Aufgabe"; Component.onCompleted: text = z.d ? z.d.text : ""; onEditingFinished: if (text.trim() && text.trim() !== z.d.text) feld.aendere(z.nr, { text: text.trim() }) }
            Eingabe { Layout.preferredWidth: 72; topPadding: 4; bottomPadding: 4; font.pixelSize: 13; placeholderText: "bis"; Component.onCompleted: text = z.d && z.d.bis ? Worte.kurzdatum(Worte.ausSchluessel(z.d.bis), false) : ""; onEditingFinished: { const t = text.trim() ? Worte.lies(text, feld.karte.zeit.jetzt) : ""; if (text.trim() && !t) text = ""; if (t !== (z.d.bis || "")) feld.aendere(z.nr, { bis: t }); } }
        }
    }
}
