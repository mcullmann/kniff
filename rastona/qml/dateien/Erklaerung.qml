import QtQuick
import QtQuick.Controls.Basic

// Kurze Erklärung zu einem Knopf
ToolTip {
    id: e
    delay: F.gezeigt ? 600 : 1e8
    padding: 8
    leftPadding: 12; rightPadding: 12
    contentItem: T { text: e.text; font.pixelSize: 13 }
    background: Rectangle {
        radius: F.klein
        color: F.karte
        border.color: F.linie
        Schatten { ecke: F.klein }
    }
}
