import QtQuick
import QtQuick.Layouts
import "../dateien"

// Ein neues Passwort ausdenken oder vorschlagen lassen
ColumnLayout {
    id: p
    property alias wort: eins.text
    readonly property var guete: D.guete(eins.text)
    readonly property bool fertig: guete[0] > 0 && (zeigen || eins.text === zwei.text)
    function leere() { eins.text = ""; zwei.text = ""; zeigen = false; }
    property bool zeigen: false
    spacing: 8
    RowLayout {
        spacing: 8
        Feld { id: eins; Layout.fillWidth: true; placeholderText: "Passwort für das Backup"; echoMode: p.zeigen ? TextInput.Normal : TextInput.Password; inputMethodHints: Qt.ImhNoPredictiveText }
        Taster { zeichen: "auge"; an: p.zeigen; hilfe: "Passwort zeigen"; onClicked: p.zeigen = !p.zeigen }
        Knopf { text: "Vorschlag"; onClicked: { const v = D.passwortvorschlag(); p.zeigen = true; eins.text = v; zwei.text = ""; } }
    }
    T { visible: text; text: p.guete[1]; color: p.guete[0] === 0 ? (F.dunkel ? "#ff8a8a" : "#c42b1c") : F.neben; font.pixelSize: 12 }
    T { visible: p.zeigen && p.fertig; text: "Merke es dir oder schreibe es auf."; color: F.neben; font.pixelSize: 12 }
    Feld { id: zwei; visible: !p.zeigen; Layout.fillWidth: true; placeholderText: "Noch einmal eintippen"; echoMode: p.zeigen ? TextInput.Normal : TextInput.Password; inputMethodHints: Qt.ImhNoPredictiveText }
    T { visible: !p.zeigen && zwei.text !== "" && zwei.text !== eins.text && !eins.text.startsWith(zwei.text); text: "Die beiden sind noch nicht gleich."; color: F.neben; font.pixelSize: 12 }
}
