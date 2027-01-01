import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."

// Auswahl aus einer Liste [[Wert, Text], …]. Lange Listen haben eine Suche.
Button {
    id: wahl
    property string name: ""
    property var werte: []
    property var wert
    readonly property int stelle: werte.findIndex(w => w[0] === wert)
    readonly property bool lang: werte.length > 12
    signal gewaehlt(var neu)
    Accessible.role: Accessible.ComboBox
    Accessible.name: name + ": " + anzeige.text
    implicitHeight: 34
    leftPadding: 12; rightPadding: 10
    contentItem: RowLayout {
        spacing: 6
        Schrift { id: anzeige; Layout.fillWidth: true; elide: Text.ElideRight; text: wahl.stelle >= 0 ? wahl.werte[wahl.stelle][1] : String(wahl.wert || "Auswählen …") }
        Bild { Layout.preferredWidth: 13; Layout.preferredHeight: 13; zeichen: "runter" }
    }
    background: Rectangle {
        radius: Thema.ecke
        color: Qt.alpha(Thema.text, wahl.hovered ? .15 : .09)
        border.width: wahl.activeFocus ? 2 : 1
        border.color: wahl.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .18)
    }
    onClicked: liste.opened ? liste.close() : liste.open()
    Keys.onReturnPressed: clicked()
    Keys.onDownPressed: liste.open()

    Popup {
        id: liste
        // Eine Liste erbt die Vergrößerung ihres Fensters nicht, deshalb wächst sie selbst mit.
        readonly property real mal: { visible; return (wahl.mapToItem(null, 100, 0).x - wahl.mapToItem(null, 0, 0).x) / 100 || 1; }
        scale: mal
        transformOrigin: Popup.TopLeft
        focus: true     // sonst gehen die Pfeiltasten an das, was darunter liegt
        // Unten kein Platz? Dann klappt die Liste nach oben auf.
        readonly property real oben: { visible; return wahl.mapToItem(null, 0, 0).y / mal; }
        readonly property real platz: wahl.Window.height / mal - oben - wahl.height - 12
        readonly property bool hoch: platz < Math.min(height, 260) && oben > platz
        y: hoch ? -height - 4 : wahl.height + 4
        x: wahl.width - width
        width: Math.max(wahl.width, Math.min(360, wahl.Window.width / mal - 40))
        height: Math.min(auswahl.contentHeight + (wahl.lang ? 46 : 0) + 10, 360, Math.max(140, hoch ? oben - 12 : platz))
        padding: 5
        onOpened: {
            suche.text = "";
            auswahl.currentIndex = auswahl.model.findIndex(w => w[0] === wahl.wert);
            auswahl.positionViewAtIndex(auswahl.currentIndex, ListView.Center);
            (wahl.lang ? suche : auswahl).forceActiveFocus();
        }
        onClosed: wahl.forceActiveFocus()
        function nimm(i) {
            const w = auswahl.model[i];
            liste.close();
            if (w && w[0] !== wahl.wert) wahl.gewaehlt(w[0]);
        }
        background: Rectangle { radius: Math.max(6, Thema.ecke); color: Qt.tint(Thema.grund, Qt.alpha(Thema.text, .09)); border.color: Qt.alpha(Thema.text, .3) }
        contentItem: ColumnLayout {
            spacing: 6
            Eingabe {
                id: suche
                visible: wahl.lang
                Layout.fillWidth: true
                font.pixelSize: 14
                placeholderText: "Suchen"
                Keys.onDownPressed: auswahl.incrementCurrentIndex()
                Keys.onUpPressed: auswahl.decrementCurrentIndex()
                onTextChanged: if (liste.opened) auswahl.currentIndex = 0
                onAccepted: liste.nimm(auswahl.currentIndex)
            }
            Rollfeld {
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    id: auswahl
                    clip: true
                    model: { const s = suche.text.toLowerCase(); return s ? wahl.werte.filter(w => w[1].toLowerCase().includes(s)) : wahl.werte; }
                    Keys.onReturnPressed: liste.nimm(currentIndex)
                    Keys.onSpacePressed: liste.nimm(currentIndex)
                    delegate: Zeile {
                        id: moeglich
                        required property var modelData
                        required property int index
                        width: auswahl.width
                        text: modelData[1]
                        highlighted: auswahl.currentIndex === index
                        onHoveredChanged: if (hovered) auswahl.currentIndex = index
                        onClicked: liste.nimm(index)
                        contentItem: RowLayout {
                            Schrift { Layout.fillWidth: true; text: moeglich.modelData[1]; elide: Text.ElideRight }
                            Bild { visible: moeglich.modelData[0] === wahl.wert; Layout.preferredWidth: 15; Layout.preferredHeight: 15; zeichen: "haken" }
                        }
                    }
                }
            }
        }
    }
}
