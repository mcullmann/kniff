import QtQuick
import QtQuick.Layouts
import "../dateien"

// Eine von mehreren Möglichkeiten: Zeichen, Name, Erklärung
Rectangle {
    id: k
    property string zeichen: ""
    property string name: ""
    property string hilfe: ""
    property bool an: false
    property bool mehrere: false     // Kästchen statt Punkt
    signal geklickt()
    Layout.fillWidth: true
    implicitHeight: Math.max(54, texte.implicitHeight + 22)
    radius: F.klein + 2
    color: an ? F.wahl : m.containsMouse ? F.kartenhauch : "transparent"
    border.width: an || activeFocus ? 2 : 1
    border.color: activeFocus && !an ? F.text : an ? F.akzent : F.linie
    opacity: enabled ? 1 : .45
    activeFocusOnTab: true
    Accessible.role: mehrere ? Accessible.CheckBox : Accessible.RadioButton
    Accessible.name: name
    Accessible.checked: an
    Accessible.onPressAction: geklickt()
    Keys.onSpacePressed: geklickt()
    Z { id: z; visible: k.zeichen; x: 16; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; zeichen: k.zeichen; farbe: k.an ? F.akzentwort : F.neben }
    ColumnLayout {
        id: texte
        anchors { left: parent.left; leftMargin: k.zeichen ? 56 : 16; right: haken.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
        spacing: 2
        T { Layout.fillWidth: true; text: k.name; font.pixelSize: 14; font.weight: Font.DemiBold }
        Absatz { visible: k.hilfe; text: k.hilfe; color: F.neben; font.pixelSize: 13 }
    }
    Rectangle {
        id: haken
        anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
        width: 20; height: 20; radius: k.mehrere ? 5 : 10
        color: k.an ? F.akzent : "transparent"; border.color: k.an ? F.akzent : F.neben
        Z { visible: k.an; anchors.centerIn: parent; width: 14; height: 14; zeichen: "haken"; farbe: F.akzenttext; strich: 2.6 }
    }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: { k.forceActiveFocus(); k.geklickt(); } }
}
