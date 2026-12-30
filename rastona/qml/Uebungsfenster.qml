import QtQuick
import QtQuick.Window
import "anfang"

// Ein echtes Fenster zum Üben. Es sagt selbst, was als Nächstes dran ist, denn groß gemacht verdeckt es alles andere.
Window {
    id: fenster
    title: "Mein Übungsfenster"
    flags: Qt.Window
    color: Thema.grund
    minimumWidth: 380
    minimumHeight: 240
    onVisibleChanged: if (!visible) Anfang.fensterEreignis("zu")
    Column {
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 620)
        spacing: 16
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6
            Repeater { model: 6; Bild { required property int index; width: 28; height: 28; zeichen: index < Anfang.fensterstand ? "sternvoll" : "stern"; farbe: index < Anfang.fensterstand ? "#f2b134" : Thema.neben } }
        }
        Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 23; font.weight: Font.Bold; text: Anfang.fensterschritte[Anfang.fensterstand] || "Alles geschafft!" }
        Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 17; color: Thema.neben; text: Anfang.fensterhilfe }
    }
}
