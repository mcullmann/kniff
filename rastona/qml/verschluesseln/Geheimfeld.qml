import QtQuick
import "../dateien"

// Eingabe für ein Passwort; das Auge zeigt, was man tippt.
Feld {
    id: f
    property bool sichtbar: false
    implicitHeight: 40
    font.pixelSize: 15
    rightPadding: 44
    echoMode: sichtbar ? TextInput.Normal : TextInput.Password
    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
    Taster { anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } hoehe: 32; zeichen: "auge"; an: f.sichtbar; hilfe: f.sichtbar ? "Verstecken" : "Zeigen"; onClicked: f.sichtbar = !f.sichtbar }
}
