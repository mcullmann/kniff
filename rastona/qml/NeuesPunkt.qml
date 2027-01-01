import QtQuick
import QtQuick.Layouts

// Eine Neuerung: Zeichen, Name, ein Satz und ein Knopf, der mehr dazu zeigt (NeuesMehr.qml).
RowLayout {
    id: punkt
    required property var neu
    signal dran()       // Der Knopf hat den Fokus bekommen.
    spacing: 12
    Bild {
        Layout.alignment: Qt.AlignTop
        Layout.topMargin: 2
        Layout.preferredWidth: 24; Layout.preferredHeight: 24
        zeichen: punkt.neu.bild
        farbe: Thema.akzent
    }
    ColumnLayout {
        spacing: 2
        Schrift { Layout.fillWidth: true; text: punkt.neu.name; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        Schrift { Layout.fillWidth: true; text: punkt.neu.kurz; font.pixelSize: 13; color: Thema.neben; wrapMode: Text.WordWrap }
    }
    Knopf {
        visible: !!punkt.neu.lang
        text: "Zeig mal"
        Accessible.description: punkt.neu.name
        onActiveFocusChanged: if (activeFocus) punkt.dran()
        onClicked: Neues.erklaere(punkt.neu.name)
    }
}
