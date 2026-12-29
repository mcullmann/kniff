import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property var liste: karte.o.liste
    readonly property int offen: liste.filter(a => !a.fertig).length
    readonly property string titel: "Aufgaben" + (offen ? " (" + offen + ")" : "")
    function aendere(i, neu) { karte.setze("liste", neu ? liste.map((a, j) => j === i ? Object.assign({}, a, neu) : a) : liste.filter((a, j) => j !== i)); }
    spacing: 4
    Repeater {
        // nr bleibt der Platz in der ganzen Liste, auch wenn die Anzeige anders sortiert.
        model: { const a = feld.liste.map((a, i) => ({ text: a.text, fertig: a.fertig, nr: i })), f = feld.karte.o.fertige;
                 return f === "weg" ? a.filter(a => !a.fertig) : f === "unten" ? a.filter(a => !a.fertig).concat(a.filter(a => a.fertig)) : a; }
        RowLayout {
            id: zeile
            required property var modelData
            spacing: 8
            HoverHandler { id: maus }
            Rectangle {
                implicitWidth: 20; implicitHeight: 20
                radius: Math.min(Thema.ecke, 6)
                color: zeile.modelData.fertig ? Thema.akzent : "transparent"
                border.width: zeile.modelData.fertig ? 0 : activeFocus ? 2 : 1
                border.color: activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .5)
                activeFocusOnTab: true
                Accessible.role: Accessible.CheckBox
                Accessible.name: zeile.modelData.text
                Accessible.checked: zeile.modelData.fertig
                Accessible.onPressAction: feld.aendere(zeile.modelData.nr, { fertig: !zeile.modelData.fertig })
                Keys.onSpacePressed: feld.aendere(zeile.modelData.nr, { fertig: !zeile.modelData.fertig })
                Bild { visible: zeile.modelData.fertig; anchors.centerIn: parent; width: 15; height: 15; zeichen: "haken"; strich: 2.6; farbe: Thema.akzenttext }
            }
            Schrift {
                Layout.fillWidth: true
                text: zeile.modelData.text
                wrapMode: Text.Wrap
                font.strikeout: zeile.modelData.fertig
                opacity: zeile.modelData.fertig ? .6 : 1
            }
            Bildknopf { opacity: maus.hovered || activeFocus ? 1 : 0; bild: "zu"; groesse: 12; padding: 5; text: "Entfernen"; onClicked: feld.aendere(zeile.modelData.nr, null) }
            TapHandler { onTapped: feld.aendere(zeile.modelData.nr, { fertig: !zeile.modelData.fertig }) }
        }
    }
    Eingabe {
        Layout.fillWidth: true
        placeholderText: "Neue Aufgabe"
        onAccepted: if (text.trim()) { feld.karte.setze("liste", feld.liste.concat([{ text: text.trim(), fertig: false }])); text = ""; }
    }
    Knopf { visible: feld.liste.length > feld.offen; text: "Erledigte wegräumen"; padding: 5; onClicked: feld.karte.setze("liste", feld.liste.filter(a => !a.fertig)) }
}
