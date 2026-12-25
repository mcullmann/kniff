import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Notiz"
    TextArea {
        Layout.fillWidth: true
        Layout.minimumHeight: 84
        padding: 0
        background: null
        wrapMode: TextEdit.Wrap
        color: Thema.text
        placeholderText: "Hier kannst du etwas aufschreiben."
        placeholderTextColor: Thema.neben
        selectionColor: Thema.akzent
        selectedTextColor: Thema.akzenttext
        font.family: Thema.schriftart
        font.pixelSize: 15
        textFormat: TextEdit.PlainText
        // Nur beim Öffnen übernehmen, sonst spränge beim Tippen der Schreibstrich.
        Component.onCompleted: text = feld.karte.o.text
        onTextChanged: if (activeFocus) feld.karte.setze("text", text)
    }
}
