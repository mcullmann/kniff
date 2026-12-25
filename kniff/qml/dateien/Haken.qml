import QtQuick

// Kästchen zum Ankreuzen
Row {
    id: h
    property string text: ""
    property bool an: false
    signal geklickt()
    spacing: 9
    Accessible.role: Accessible.CheckBox
    Accessible.name: text
    Rectangle {
        width: 20; height: 20; radius: 5
        color: h.an ? F.akzent : "transparent"; border.color: h.an ? F.akzent : F.neben
        Z { visible: h.an; anchors.centerIn: parent; width: 14; height: 14; zeichen: "haken"; farbe: F.akzenttext; strich: 2.6 }
        MouseArea { anchors.fill: parent; onClicked: h.geklickt() }
    }
    T { anchors.verticalCenter: parent.verticalCenter; text: h.text; MouseArea { anchors.fill: parent; onClicked: h.geklickt() } }
}
