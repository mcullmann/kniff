import QtQuick
import QtQuick.Layouts

// Win+Punkt: Smileys und besondere Zeichen. Ein Klick fügt sie dort ein, wo man gerade schreibt.
FocusScope {
    id: feld
    readonly property int breite: 476
    readonly property int hoehe: 470
    property int gruppe: 0
    readonly property string wort: eingabe.text.trim().toLowerCase()
    readonly property var gruppen: JSON.parse(K.zeichen)
    readonly property var liste: wort === "" ? gruppen[gruppe].zeichen
        : gruppen.reduce((a, g) => a.concat(g.zeichen.filter(z => wort.split(/\s+/).every(w => z.worte.includes(w)))), [])
    // Sonst nimmt Qt für manche Smileys einfarbige Zeichen aus einer Textschrift.
    function schrift(z) { return z.codePointAt(0) >= 0x1f000 || z.includes("\ufe0f") || "⭐⚽✅❌❗❓✨☕⏰".includes(z) ? "Noto Color Emoji" : Thema.schriftart; }
    function nimm(i) { if (liste[i]) K.schreibe(liste[i].z); }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 8
        Eingabe {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            placeholderText: "Suchen, zum Beispiel: herz, hund, danke"
            Accessible.name: "Zeichen suchen"
            onTextChanged: gitter.currentIndex = 0
            Keys.onRightPressed: gitter.moveCurrentIndexRight()
            Keys.onLeftPressed: gitter.moveCurrentIndexLeft()
            Keys.onDownPressed: gitter.moveCurrentIndexDown()
            Keys.onUpPressed: gitter.moveCurrentIndexUp()
            Keys.onTabPressed: { feld.gruppe = (feld.gruppe + 1) % feld.gruppen.length; gitter.currentIndex = 0; }
            onAccepted: feld.nimm(gitter.currentIndex)
        }
        RowLayout {
            visible: feld.wort === ""
            spacing: 4
            Repeater {
                model: feld.gruppen
                Zeile {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    highlighted: feld.gruppe === index
                    text: modelData.gruppe
                    onClicked: { feld.gruppe = index; gitter.currentIndex = 0; eingabe.forceActiveFocus(); }
                    contentItem: Text { textFormat: Text.PlainText; text: parent.modelData.zeichen[0].z; font.family: feld.schrift(text); font.pixelSize: 19; color: Thema.text; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }
        }
        GridView {
            id: gitter
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: Math.floor(width / 8)
            cellHeight: cellWidth - 4
            clip: true
            model: feld.liste
            delegate: Item {
                id: karte
                required property var modelData
                required property int index
                width: gitter.cellWidth
                height: gitter.cellHeight
                Accessible.role: Accessible.Button
                Accessible.name: modelData.worte
                Accessible.onPressAction: feld.nimm(index)
                Rectangle { anchors.fill: parent; anchors.margins: 2; radius: Thema.ecke; color: Qt.alpha(Thema.akzent, gitter.currentIndex === karte.index ? .3 : maus.containsMouse ? .16 : 0) }
                Text { textFormat: Text.PlainText; anchors.centerIn: parent; text: karte.modelData.z; font.family: feld.schrift(text); font.pixelSize: 27; color: Thema.text }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onPositionChanged: gitter.currentIndex = karte.index; onClicked: feld.nimm(karte.index) }
            }
        }
        Schrift {
            Layout.fillWidth: true
            color: Thema.neben
            elide: Text.ElideRight
            text: feld.liste.length === 0 ? "Dazu finde ich kein Zeichen." : feld.liste[Math.max(0, gitter.currentIndex)] ? feld.liste[Math.max(0, gitter.currentIndex)].worte : ""
        }
    }
}
