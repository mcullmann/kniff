import QtQuick

// Kästchen zum Abhaken
Rectangle {
    id: kasten
    property bool an: false
    property string name: ""
    signal getippt()
    implicitWidth: 20; implicitHeight: 20
    radius: Math.min(Thema.ecke, 6)
    color: an ? Thema.akzent : "transparent"
    border.width: an && !activeFocus ? 0 : activeFocus ? 2 : 1
    border.color: activeFocus ? (an ? Thema.text : Thema.akzent) : Qt.alpha(Thema.text, .5)
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: name
    Accessible.checked: an
    Accessible.onPressAction: getippt()
    Keys.onSpacePressed: getippt()
    Bild { visible: kasten.an; anchors.centerIn: parent; width: parent.width * .75; height: width; zeichen: "haken"; strich: 2.6; farbe: Thema.akzenttext }
    TapHandler { onTapped: kasten.getippt() }
}
