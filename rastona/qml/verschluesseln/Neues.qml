import QtQuick
import QtQuick.Layouts
import "../dateien"

// Neues Passwort: Vorschlag, zweimal tippen, Güte
ColumnLayout {
    id: n
    property alias p: eins.text
    property alias p2: zwei.text
    property string titel: "Passwort"
    readonly property var guete: D.guete(eins.text)
    readonly property alias erstes: eins
    signal fertig()
    function leere() { eins.text = zwei.text = ""; eins.sichtbar = zwei.sichtbar = false; }
    spacing: 7
    RowLayout {
        T { Layout.fillWidth: true; text: n.titel; color: F.neben }
        Knopf { text: "Vorschlag machen"; implicitHeight: 28; onClicked: { eins.text = zwei.text = D.vorschlag(); eins.sichtbar = true; } }
    }
    Geheimfeld { id: eins; Layout.fillWidth: true; Accessible.name: n.titel; onAccepted: zwei.forceActiveFocus() }
    RowLayout {
        visible: eins.text !== ""
        spacing: 9
        Row {
            spacing: 4
            Repeater { model: 3; Rectangle { required property int index; width: 34; height: 5; radius: 2.5; color: index < n.guete[0] ? ["#e5484d", "#f0872c", "#c9982a", "#2f9e62"][n.guete[0]] : Qt.alpha(F.text, .15) } }
        }
        T { Layout.fillWidth: true; text: n.guete[1]; color: F.neben; font.pixelSize: 12; wrapMode: Text.Wrap }
    }
    T { text: "Noch einmal dasselbe"; color: F.neben }
    Geheimfeld { id: zwei; Layout.fillWidth: true; sichtbar: eins.sichtbar; Accessible.name: "Passwort noch einmal"; onAccepted: n.fertig() }
}
