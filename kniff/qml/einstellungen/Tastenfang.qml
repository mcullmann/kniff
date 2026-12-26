import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Controls as C       // Overlay gibt es nur dort
import QtQuick.Layouts
import ".."

// „Drück jetzt die Tasten“: wartet auf eine Kombination und fragt nach, wenn sie schon etwas tut.
Popup {
    id: fang
    readonly property var f: Werk.fang
    parent: C.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(440, parent ? parent.width - 40 : 440)
    modal: true
    focus: true
    padding: 24
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    visible: !!f.aktion
    onClosed: if (Werk.fang.aktion) Werk.fangeNicht()
    background: Rectangle { radius: 12; color: Qt.tint(Thema.grund, Qt.alpha(Thema.text, .07)); border.color: Qt.alpha(Thema.text, .25) }
    C.Overlay.modal: Rectangle { color: "#80000000" }
    contentItem: ColumnLayout {
        spacing: 16
        Schrift { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; font.pixelSize: 18; font.weight: Font.DemiBold; textFormat: Text.PlainText; text: fang.f.aktion ? Werk.aktionsname(fang.f.aktion) : "" }
        Row {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredHeight: 34
            spacing: 6
            Repeater { model: fang.f.zeigt || []; Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 18 } }
        }
        Schrift { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; textFormat: Text.PlainText; color: Thema.neben; text: fang.f.hinweis || "Drück jetzt die Tasten zusammen. Abbrechen mit Esc." }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 8
            Knopf { text: "Abbrechen"; onClicked: Werk.fangeNicht() }
            Knopf { visible: !!fang.f.hinweis; text: "Andere Tasten"; onClicked: Werk.fange(fang.f.aktion, fang.f.alt) }
            Knopf { visible: !!fang.f.frage; text: "Ersetzen"; betont: true; onClicked: Werk.belege() }
        }
    }
}
