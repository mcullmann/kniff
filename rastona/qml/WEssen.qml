import QtQuick
import QtQuick.Layouts
import "Worte.js" as Worte

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Was gibt es zu essen?"
    readonly property var tage: Array.from({ length: karte.viel ? 14 : karte.o.tage }, (x, i) => { const d = Worte.ausSchluessel(karte.zeit.heute); d.setDate(d.getDate() + i); return Worte.schluessel(d); })
    property string aendert: ""
    property string kocht: ""           // Tag, für den gerade Zutaten aufgeschrieben werden
    function gericht(tag) { const p = karte.o.plan.find(p => p.tag === tag); return p ? p.text : ""; }
    function setze(tag, text) {
        text = text.trim();
        // Was länger als einen Monat her ist, steht nur noch unter den Ideen.
        const d = Worte.ausSchluessel(karte.zeit.heute); d.setDate(d.getDate() - 31);
        const alt = Worte.schluessel(d);
        karte.setze("plan", karte.o.plan.filter(p => p.tag !== tag && p.tag >= alt).concat(text ? [{ tag: tag, text: text }] : []));
        if (text && !karte.o.ideen.some(i => i.text.toLowerCase() === text.toLowerCase())) karte.setze("ideen", karte.o.ideen.concat([{ text: text }]).slice(-200));
    }
    // Etwas, das in den nächsten Tagen noch nicht dran ist
    function idee(tag) {
        const da = tage.map(gericht), frei = karte.o.ideen.map(i => i.text).filter(t => !da.includes(t));
        if (frei.length) setze(tag, frei[Math.floor(Math.random() * frei.length)]);
    }
    spacing: 2
    Repeater {
        model: feld.tage
        Item {
            id: zeile
            required property string modelData
            required property int index
            readonly property string essen: feld.gericht(modelData)
            readonly property bool offen: feld.aendert === modelData
            onOffenChanged: if (!offen && eingabe.text !== essen) feld.setze(modelData, eingabe.text)
            Layout.fillWidth: true
            implicitHeight: Math.max(30, offen ? eingabe.implicitHeight : reihe.implicitHeight + 8)
            Rectangle { anchors { fill: parent; leftMargin: -6; rightMargin: -6 } radius: Math.min(Thema.ecke, 8); color: zeile.index === 0 ? Qt.alpha(Thema.akzent, .16) : Qt.alpha(Thema.text, maus.hovered ? .07 : 0) }
            HoverHandler { id: maus }
            MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: { eingabe.text = zeile.essen; feld.aendert = zeile.modelData; eingabe.forceActiveFocus(); eingabe.selectAll(); } }
            RowLayout {
                id: reihe
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
                spacing: 8
                Schrift { Layout.preferredWidth: 58; text: zeile.index === 0 ? "Heute" : zeile.index === 1 ? "Morgen" : Worte.tage[Worte.ausSchluessel(zeile.modelData).getDay()].slice(0, 2) + ", " + Worte.ausSchluessel(zeile.modelData).getDate() + "."; font.pixelSize: 13; color: Thema.neben }
                Schrift { visible: !zeile.offen; Layout.fillWidth: true; text: zeile.essen || "noch offen"; opacity: zeile.essen ? 1 : .5; wrapMode: Text.Wrap; font.weight: zeile.index === 0 && zeile.essen ? Font.DemiBold : Font.Normal }
                Eingabe {
                    id: eingabe
                    visible: zeile.offen
                    Layout.fillWidth: true
                    topPadding: 4; bottomPadding: 4
                    placeholderText: "Was kochen wir?"
                    onAccepted: feld.aendert = ""
                    onActiveFocusChanged: if (!activeFocus && zeile.offen) feld.aendert = ""
                    Keys.onEscapePressed: { text = zeile.essen; feld.aendert = ""; }
                }
                Bildknopf { visible: !zeile.offen && zeile.essen !== ""; opacity: maus.hovered || activeFocus ? 1 : 0; bild: "liste"; groesse: 14; padding: 4; text: "Zutaten auf den Einkaufszettel"; onClicked: { feld.kocht = zeile.modelData; zutaten.forceActiveFocus(); } }
                Bildknopf { visible: !zeile.offen && feld.karte.o.ideen.length > 1; opacity: maus.hovered || activeFocus ? 1 : 0; bild: "tipp"; groesse: 14; padding: 4; text: "Schlag mir etwas vor"; onClicked: feld.idee(zeile.modelData) }
            }
        }
    }
    RowLayout {
        visible: feld.kocht !== ""
        Layout.topMargin: 6
        Eingabe { id: zutaten; Layout.fillWidth: true; placeholderText: "Zutaten: Nudeln, Tomaten"; Accessible.name: "Zutaten für den Einkaufszettel"; onAccepted: { if (text.trim()) Widgets.aufDenZettel(text); text = feld.kocht = ""; } Keys.onEscapePressed: { text = feld.kocht = ""; } }
        Knopf { betont: true; padding: 6; text: "Auf den Zettel"; enabled: zutaten.text.trim() !== ""; onClicked: zutaten.accepted() }
    }
    Schrift { visible: feld.karte.o.plan.length === 0; Layout.fillWidth: true; Layout.topMargin: 6; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Klicke auf einen Tag und schreibe hinein. Rastona merkt sich eure Gerichte und schlägt sie später wieder vor." }
}
