import QtQuick
import QtQuick.Controls.Basic

// Hinweis an einem Knopf. Er kann Namen fremder Fenster, Dateien und Geräte enthalten und zeigt sie deshalb nur als reinen Text.
ToolTip {
    id: hinweis
    delay: 500
    contentItem: Text {
        text: hinweis.text
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        font: hinweis.font
        color: hinweis.palette.toolTipText
    }
}
