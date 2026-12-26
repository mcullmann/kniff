import QtQuick

// Kleiner Umschaltknopf in einer Reihe von Möglichkeiten
Rectangle {
    id: m
    property string text: ""
    property bool an: false
    signal geklickt()
    width: wort.implicitWidth + 22; height: 28; radius: F.klein
    color: an ? F.akzent : Qt.alpha(F.text, mm.containsMouse ? .12 : .06)
    Accessible.role: Accessible.RadioButton
    Accessible.name: text
    Accessible.checked: an
    T { id: wort; anchors.centerIn: parent; text: m.text; font.pixelSize: 12; color: m.an ? F.akzenttext : F.text; font.weight: m.an ? Font.DemiBold : Font.Normal }
    MouseArea { id: mm; anchors.fill: parent; hoverEnabled: true; onClicked: m.geklickt() }
}
