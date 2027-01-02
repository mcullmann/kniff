import QtQuick
import ".."

// Zeigt am unteren Rand eines Rollfelds, dass es weiter unten noch etwas gibt. Ein Klick rollt dorthin: Wer noch nicht rollen kann, übersieht so nichts.
Rectangle {
    id: knopf
    property var ziel: null
    readonly property real unten: ziel ? Math.max(0, ziel.contentHeight - ziel.height) : 0
    visible: ziel !== null && ziel.contentItem.contentY < unten - 12
    // Rechts unten: Dort steht am seltensten etwas, das man gerade lesen oder anklicken will.
    anchors { right: ziel ? ziel.right : undefined; rightMargin: 16; bottom: ziel ? ziel.bottom : undefined; bottomMargin: 6 }
    width: wort.implicitWidth + 58; height: wort.implicitHeight + 14; radius: height / 2
    color: maus.containsMouse ? Qt.lighter(Thema.akzent, 1.12) : Thema.akzent
    border.width: activeFocus ? 3 : 0
    border.color: Thema.text
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: wort.text
    function nimm() { ziel.contentItem.contentY = Math.min(unten, ziel.contentItem.contentY + ziel.height * .7); }
    Accessible.onPressAction: nimm()
    Keys.onReturnPressed: nimm()
    Keys.onEnterPressed: nimm()
    Keys.onSpacePressed: nimm()
    Bild { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; zeichen: "runter"; farbe: Thema.akzenttext; strich: 2.2 }
    Satz { id: wort; x: 42; anchors.verticalCenter: parent.verticalCenter; px: 15; font.weight: Font.DemiBold; color: Thema.akzenttext; wrapMode: Text.NoWrap; text: "Unten steht noch mehr" }
    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: knopf.nimm() }
}
