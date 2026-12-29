import QtQuick
import QtQuick.Controls.Basic

// Kurze Erklärung zu einem Knopf
ToolTip {
    id: e
    delay: 600
    padding: 8
    leftPadding: 11; rightPadding: 11
    contentItem: T { text: e.text; font.pixelSize: 12 }
    background: Rectangle {
        radius: F.klein
        color: F.karte
        border.color: F.linie
        Schatten { ecke: F.klein }
    }
}
