import QtQuick
import QtQuick.Controls.Basic

// Knopf mit Zeichen, wahlweise mit Wort
AbstractButton {
    id: k
    property string zeichen: ""
    property string wort: ""
    property string hilfe: ""
    property bool an: false
    property bool betont: false
    property bool klappt: false
    property color schrift: betont ? F.akzenttext : F.text
    property int hoehe: 34
    property bool still: false       // nach dem Klick keine Erklärung mehr, bis die Maus wiederkommt
    onPressed: still = true
    onHoveredChanged: if (!hovered) still = false
    implicitHeight: hoehe
    implicitWidth: wort || klappt ? reihe.implicitWidth + 20 : hoehe
    focusPolicy: Qt.NoFocus
    hoverEnabled: true
    opacity: enabled ? 1 : .35
    Accessible.name: wort || hilfe
    background: Rectangle {
        radius: F.klein
        color: k.betont ? Qt.lighter(F.akzent, k.down ? .92 : k.hovered ? 1.1 : 1) : Qt.alpha(F.wahl, k.an ? 1 : 0)
        Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
        Rectangle {     // Maus: eigene Lage, denn Schrift- und Flächenfarbe ineinander überzublenden blitzt dunkel auf
            anchors.fill: parent; radius: parent.radius
            color: Qt.alpha(F.text, k.betont || k.an ? 0 : k.down ? .15 : k.hovered ? .09 : 0)
            Behavior on color { ColorAnimation { duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
        }
        Rectangle {     // Licht auf der Oberkante
            visible: k.betont
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1; leftMargin: parent.radius; rightMargin: parent.radius }
            height: 1
            color: Qt.rgba(1, 1, 1, .45)
        }
    }
    contentItem: Item {
        Row {
            id: reihe
            anchors.centerIn: parent
            spacing: 8
            Z { visible: k.zeichen; zeichen: k.zeichen; farbe: k.schrift; anchors.verticalCenter: parent.verticalCenter; scale: k.down ? .9 : 1 }
            T { visible: k.wort; text: k.wort; color: k.schrift; font.weight: k.betont ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
            Z { visible: k.klappt; zeichen: "runter"; width: 11; height: 11; farbe: k.schrift; strich: 2.4; opacity: .7; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    Erklaerung { visible: k.hovered && k.hilfe !== "" && !k.down && !k.still; text: k.hilfe }
}
