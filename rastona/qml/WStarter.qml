import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Schnellstart"
    readonly property var liste: karte.o.liste
    property var treffer: []
    function dazu(neu) { karte.setze("liste", liste.concat([neu])); eingabe.text = ""; treffer = []; }
    function adresse(t) { t = t.trim(); return /^https?:\/\/\S+$/i.test(t) ? t : /^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(t) ? "https://" + t : ""; }
    readonly property string seite: adresse(eingabe.text)
    spacing: 8
    Schrift { visible: feld.liste.length === 0 && !feld.karte.einstellen; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Lege hier ab, was du oft brauchst: Programme, Webseiten, Ordner." }
    Knopf { visible: feld.liste.length === 0 && !feld.karte.einstellen; bild: "plus"; betont: true; text: "Etwas hinzufügen"; onClicked: feld.karte.einstellen = true }
    Flow {
        visible: !feld.karte.einstellen && feld.liste.length > 0
        Layout.fillWidth: true
        spacing: 4
        Repeater {
            model: feld.karte.einstellen ? [] : feld.liste
            Rectangle {
                id: knopf
                required property var modelData
                width: Math.max(feld.karte.o.groesse + 20, feld.karte.o.namen ? 76 : 0); height: feld.karte.o.groesse + (feld.karte.o.namen ? 34 : 16)
                radius: Thema.ecke
                color: Qt.alpha(Thema.text, zeiger.pressed ? .2 : zeiger.containsMouse ? .12 : 0)
                border.width: activeFocus ? 2 : 0; border.color: Thema.akzent
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: modelData.text
                Accessible.onPressAction: Widgets.starte(modelData.art, modelData.ziel)
                Keys.onReturnPressed: Widgets.starte(modelData.art, modelData.ziel)
                Bild { anchors.horizontalCenter: parent.horizontalCenter; y: 7; width: feld.karte.o.groesse; height: width; zeichen: knopf.modelData.art === "web" ? "welt" : ""; symbol: knopf.modelData.art === "web" ? "" : knopf.modelData.bild }
                Schrift { visible: feld.karte.o.namen; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 4 } text: knopf.modelData.text; font.pixelSize: 13; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight }
                MouseArea { id: zeiger; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Widgets.starte(knopf.modelData.art, knopf.modelData.ziel) }
                Hinweis { wo: knopf; zeigen: zeiger.containsMouse && !feld.karte.o.namen; text: knopf.modelData.text }
            }
        }
    }
    ColumnLayout {
        visible: feld.karte.einstellen
        spacing: 4
        Eingabe {
            id: eingabe
            Layout.fillWidth: true
            placeholderText: "Name eines Programms oder www.adresse.de"
            onTextChanged: feld.treffer = feld.seite ? [] : Widgets.sucheProgramme(text)
            onAccepted: { if (feld.seite) web.clicked(); else if (feld.treffer.length) feld.dazu({ ziel: feld.treffer[0].id, art: "prog", text: feld.treffer[0].name, bild: feld.treffer[0].bild }); }
        }
        Wahlzeile { id: web; visible: feld.seite !== ""; bild: "welt"; text: "Diese Webseite hinzufügen"; dazu: feld.seite; onClicked: feld.dazu({ ziel: feld.seite, art: "web", text: feld.seite.replace(/^https?:\/\/(www\.)?/, "").replace(/\/.*$/, ""), bild: "" }) }
        Repeater {
            model: feld.treffer
            Zeile {
                id: t
                required property var modelData
                Layout.fillWidth: true
                text: modelData.name
                onClicked: feld.dazu({ ziel: modelData.id, art: "prog", text: modelData.name, bild: modelData.bild })
                contentItem: RowLayout { spacing: 8; Bild { Layout.preferredWidth: 22; Layout.preferredHeight: 22; symbol: t.modelData.bild } Schrift { Layout.fillWidth: true; text: t.modelData.name; elide: Text.ElideRight } Bild { Layout.preferredWidth: 14; Layout.preferredHeight: 14; zeichen: "plus" } }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Knopf { padding: 6; bild: "ordner"; text: "Ordner …"; onClicked: Widgets.starterDatei(feld.karte.kennung, true) }
            Knopf { padding: 6; bild: "blatt"; text: "Datei …"; onClicked: Widgets.starterDatei(feld.karte.kennung, false) }
        }
        Repeater {
            model: feld.liste
            RowLayout {
                id: z
                required property var modelData
                required property int index
                spacing: 4
                Eingabe { Layout.fillWidth: true; font.pixelSize: 13; topPadding: 4; bottomPadding: 4; Accessible.name: "Name"; Component.onCompleted: text = z.modelData.text; onEditingFinished: if (text.trim() && text !== z.modelData.text) feld.karte.setze("liste", feld.liste.map((a, i) => i === z.index ? Object.assign({}, a, { text: text.trim() }) : a)) }
                Bildknopf { enabled: z.index > 0; opacity: enabled ? 1 : .3; bild: "hoch"; groesse: 14; padding: 6; text: "Weiter nach vorn"; onClicked: { const l = feld.liste.slice(); l.splice(z.index - 1, 0, l.splice(z.index, 1)[0]); feld.karte.setze("liste", l); } }
                Bildknopf { bild: "zu"; groesse: 12; padding: 6; text: "Entfernen"; onClicked: feld.karte.setze("liste", feld.liste.filter((a, i) => i !== z.index)) }
            }
        }
    }
}
