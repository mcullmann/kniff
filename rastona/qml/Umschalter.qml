import QtQuick
import QtQuick.Controls.Basic

Switch {
    id: s
    indicator: Rectangle {
        x: s.leftPadding
        y: (s.height - height) / 2
        implicitWidth: 44; implicitHeight: 24; radius: 12
        color: s.checked ? Thema.akzent : Qt.alpha(Thema.text, .2)
        Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
        border.width: s.activeFocus ? 2 : 1
        border.color: s.activeFocus ? Thema.text : Qt.alpha(Thema.text, .4)
        Rectangle {
            x: s.checked ? 23 : 3
            y: 3
            width: 18; height: 18; radius: 9
            color: s.checked ? Thema.akzenttext : Thema.text
            Behavior on x { NumberAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
        }
    }
    contentItem: Schrift { text: s.text; leftPadding: s.text ? 54 : 44; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap }
}
