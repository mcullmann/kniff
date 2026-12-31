import QtQuick
import ".."

// Funki, die Katze aus der Trick-Sammlung, auf hellem Grund: Sie ist schwarz und verschwände sonst auf dunklen Skins.
Rectangle {
    width: 100; height: width; radius: width / 2
    color: "#fff3d6"
    border.width: 3; border.color: "#f2b134"
    Accessible.role: Accessible.Graphic
    Accessible.name: "Funki, die Katze"
    Image { anchors.centerIn: parent; height: parent.height * .74; width: height * 170 / 190; source: Qt.resolvedUrl("../../daten/funki.svg"); sourceSize: Qt.size(Math.round(width * 2), Math.round(height * 2)); smooth: true }
}
