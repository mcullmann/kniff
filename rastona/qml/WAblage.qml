import QtQuick
import QtQuick.Layouts

// Die Zwischenablage zum Hinlegen: feste Texte und zuletzt Kopiertes. Ein Klick fügt dort ein, wo man zuletzt geschrieben hat.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Zwischenablage"
    property int stand: 0
    property bool sucht: false
    property bool fragt: false          // vor dem Leeren einmal nachfragen
    Timer { running: feld.fragt; interval: 4000; onTriggered: feld.fragt = false }
    readonly property var alle: { stand; return JSON.parse(K.sucheAblage(sucht ? suche.text : "")); }
    readonly property var liste: alle.filter(z => karte.o.nur === "alles" || z.fest === (karte.o.nur === "fest"))
    readonly property int anzahl: karte.viel ? 40 : karte.o.anzahl
    Connections { target: K; function onAblageGeaendert() { feld.stand++; } }
    spacing: 4
    Eingabe { id: suche; visible: feld.sucht; Layout.fillWidth: true; placeholderText: "Suchen"; Keys.onEscapePressed: { text = ""; feld.sucht = false; } }
    Schrift {
        visible: feld.liste.length === 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Thema.neben
        text: feld.sucht && suche.text ? "Dazu finde ich nichts." : feld.karte.o.nur === "fest" ? "Noch kein fester Text. Lege hier ab, was du oft schreibst, zum Beispiel deine Adresse."
            : R.werte["ablage.merken"] ? "Markiere etwas und drücke Strg + C. Dann steht es hier, und ein Klick fügt es wieder ein." : "Rastona merkt sich gerade nichts Kopiertes. Das lässt sich in den Einstellungen ändern."
    }
    Repeater {
        model: feld.karte.einstellen ? [] : feld.liste.slice(0, feld.anzahl)
        Rectangle {
            id: zeile
            required property var modelData
            readonly property bool bild: modelData.bild !== ""
            Layout.fillWidth: true
            implicitHeight: Math.max(34, bild ? 56 : text.implicitHeight + 14)
            radius: Math.min(Thema.ecke, 8)
            color: Qt.alpha(Thema.text, maus.hovered ? .13 : .05)
            border.width: activeFocus ? 2 : modelData.fest ? 1 : 0
            border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.akzent, .7)
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: "Einfügen: " + (modelData.name || (bild ? "Bild" : modelData.text))
            Accessible.onPressAction: K.fuegeEin(modelData.id)
            Keys.onReturnPressed: K.fuegeEin(modelData.id)
            Keys.onDeletePressed: if (!modelData.fest) K.vergissAblage(modelData.id)
            HoverHandler { id: maus; cursorShape: Qt.PointingHandCursor }
            MouseArea { anchors.fill: parent; onClicked: K.fuegeEin(zeile.modelData.id) }
            RowLayout {
                anchors { fill: parent; leftMargin: 8; rightMargin: 4 }
                spacing: 8
                Schrift { text: zeile.modelData.platz || "·"; font.weight: Font.DemiBold; color: Thema.neben; Layout.preferredWidth: 10 }
                Schrift {
                    id: text
                    visible: !zeile.bild
                    Layout.fillWidth: true
                    text: zeile.modelData.name || (feld.karte.o.zeilen > 1 ? zeile.modelData.text : zeile.modelData.text.slice(0, 200).replace(/\s+/g, " "))
                    font.pixelSize: 13
                    font.weight: zeile.modelData.name ? Font.DemiBold : Font.Normal
                    wrapMode: feld.karte.o.zeilen > 1 ? Text.Wrap : Text.NoWrap
                    maximumLineCount: feld.karte.o.zeilen
                    elide: Text.ElideRight
                }
                Image { visible: zeile.bild; Layout.fillWidth: true; Layout.preferredHeight: 48; source: zeile.bild ? K.ganz(zeile.modelData.bild) : ""; sourceSize.height: 96; fillMode: Image.PreserveAspectFit; horizontalAlignment: Image.AlignLeft; cache: false }
                Bildknopf { visible: !zeile.bild && (maus.hovered || activeFocus); bild: "handy"; groesse: 14; padding: 5; text: "Als QR-Code fürs Handy"; onClicked: K.zeigeCode(zeile.modelData.id) }
                Bildknopf { visible: !zeile.bild && (maus.hovered || activeFocus || zeile.modelData.fest); bild: "nadel"; groesse: 14; padding: 5; text: zeile.modelData.fest ? "Nicht mehr festhalten" : "Festhalten: bleibt immer hier"; onClicked: K.hefteAblage(zeile.modelData.id) }
                Bildknopf { visible: !zeile.modelData.fest && (maus.hovered || activeFocus); bild: "zu"; groesse: 12; padding: 5; text: "Vergessen"; onClicked: K.vergissAblage(zeile.modelData.id) }
            }
        }
    }
    Flow {
        visible: !feld.karte.einstellen
        Layout.fillWidth: true
        spacing: 6
        // Vor den Fenstern nimmt dieses Widget keine Tastatur an, damit das Einfügen das richtige Fenster trifft.
        Knopf { visible: !(feld.karte.schreibtisch && feld.karte.o.ebene !== "tisch") && !feld.sucht && feld.alle.length > feld.anzahl; padding: 5; bild: "lupe"; text: "Suchen"; onClicked: { feld.sucht = true; suche.forceActiveFocus(); } }
        Knopf { visible: !K.allein; padding: 5; bild: "nadel"; text: "Feste Texte …"; onClicked: { K.klappe_zu(); K.tue("einstellungen-ablage"); } }
        Knopf { visible: feld.liste.some(z => !z.fest); padding: 5; bild: "muell"; betont: feld.fragt; text: feld.fragt ? "Wirklich leeren?" : "Leeren"; onClicked: { if (feld.fragt) K.leereAblage(); feld.fragt = !feld.fragt; } }
    }
}
