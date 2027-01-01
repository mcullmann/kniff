import QtQuick
import QtQuick.Controls.Basic

ComboBox {
    id: wahl
    font.family: Thema.schriftart
    font.pixelSize: 14
    contentItem: Schrift { leftPadding: 12; text: wahl.displayText; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
    indicator: Bild { x: wahl.width - 26; y: (wahl.height - 14) / 2; width: 14; height: 14; zeichen: "runter" }
    background: Rectangle {
        implicitHeight: 34
        radius: Thema.ecke
        color: Qt.alpha(Thema.text, wahl.hovered ? .14 : .08)
        border.width: wahl.activeFocus ? 2 : 1
        border.color: wahl.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3)
    }
    delegate: Zeile {
        required property var modelData
        required property int index
        width: wahl.width - 8
        text: modelData.text
        highlighted: wahl.highlightedIndex === index
    }
    popup: Popup {
        // Eine Liste erbt die Vergrößerung ihres Fensters nicht, deshalb wächst sie selbst mit.
        readonly property real mal: { visible; return (wahl.mapToItem(null, 100, 0).x - wahl.mapToItem(null, 0, 0).x) / 100 || 1; }
        scale: mal
        transformOrigin: Popup.TopLeft
        y: wahl.height + 4
        width: wahl.width
        height: Math.min(contentItem.implicitHeight + 8, 260)
        padding: 4
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: wahl.popup.visible ? wahl.delegateModel : null
            currentIndex: wahl.highlightedIndex
        }
        background: Rectangle { radius: Thema.ecke; color: Thema.feld; border.color: Qt.alpha(Thema.text, .35) }
    }
}
