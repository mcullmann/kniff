import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Notiz"
    TextArea {
        Layout.fillWidth: true
        Layout.minimumHeight: Math.max(84, feld.karte.raum)
        padding: 0
        background: null
        wrapMode: TextEdit.Wrap
        color: Thema.text
        placeholderText: "Hier kannst du etwas aufschreiben."
        placeholderTextColor: Thema.neben
        selectionColor: Thema.akzent
        selectedTextColor: Thema.akzenttext
        font.family: feld.karte.o.fest ? "monospace" : Thema.schriftart
        font.pixelSize: feld.karte.o.groesse
        textFormat: TextEdit.PlainText
        // Beim Tippen nichts von außen übernehmen, sonst spränge der Schreibstrich. Dieselbe Notiz kann zugleich auf dem Schreibtisch liegen.
        readonly property string soll: feld.karte.o.text
        onSollChanged: if (!activeFocus && text !== soll) text = soll
        onTextChanged: if (activeFocus) feld.karte.setze("text", text)
        onReleased: e => { if (e.button === Qt.RightButton) feld.karte.menue(); }      // Das Feld nähme den Rechtsklick sonst für sich.
    }
}
