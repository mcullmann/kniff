import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

// Farbfelder zum Anklicken; "Eigene" klappt Regler und ein Feld für den Farbcode auf.
ColumnLayout {
    id: feld
    property string name: ""
    property string wert: "#000000"
    property string grundwert: "#000000"
    property bool offen: false
    readonly property color farbe: wert
    signal gewaehlt(string neu)
    spacing: 6

    function melde(h, s, v) {
        const c = Qt.hsva(h, s, v, 1);
        gewaehlt("#" + [c.r, c.g, c.b].map(k => Math.round(k * 255).toString(16).padStart(2, "0")).join(""));
    }

    RowLayout {
        spacing: 6
        Repeater {
            model: [feld.grundwert, "#0a64c2", "#0aa5a0", "#2e9e4f", "#e8a800", "#f07020", "#d1263c", "#c2378f", "#7a4fd0", "#5a6672"].filter((c, i, alle) => alle.indexOf(c) === i)
            Rectangle {
                required property string modelData
                required property int index
                width: 24; height: 24
                radius: 12
                color: modelData
                border.width: activeFocus || modelData === feld.wert ? 3 : 1
                border.color: activeFocus ? Kirigami.Theme.focusColor : modelData === feld.wert ? Kirigami.Theme.textColor : Qt.alpha(Kirigami.Theme.textColor, .35)
                activeFocusOnTab: true
                Keys.onSpacePressed: feld.gewaehlt(modelData)
                Keys.onReturnPressed: feld.gewaehlt(modelData)
                Accessible.role: Accessible.RadioButton
                Accessible.name: feld.name + ": " + (index === 0 ? "wie im Skin" : modelData)
                Accessible.onPressAction: feld.gewaehlt(modelData)
                TapHandler { onTapped: feld.gewaehlt(parent.modelData) }
            }
        }
        PC.ToolButton {
            text: "Eigene"
            icon.name: feld.offen ? "arrow-up" : "arrow-down"
            onClicked: feld.offen = !feld.offen
        }
    }
    GridLayout {
        visible: feld.offen
        columns: 2
        columnSpacing: 10
        PC.Label { text: "Farbton" }
        PC.Slider {
            id: ton
            Layout.fillWidth: true
            Accessible.name: feld.name + " Farbton"
            onMoved: feld.melde(value, satt.value, licht.value)
            Binding on value { when: !ton.pressed && feld.farbe.hsvHue >= 0; value: feld.farbe.hsvHue; restoreMode: Binding.RestoreNone }
        }
        PC.Label { text: "Sättigung" }
        PC.Slider {
            id: satt
            Layout.fillWidth: true
            Accessible.name: feld.name + " Sättigung"
            onMoved: feld.melde(ton.value, value, licht.value)
            Binding on value { when: !satt.pressed; value: feld.farbe.hsvSaturation; restoreMode: Binding.RestoreNone }
        }
        PC.Label { text: "Helligkeit" }
        PC.Slider {
            id: licht
            Layout.fillWidth: true
            Accessible.name: feld.name + " Helligkeit"
            onMoved: feld.melde(ton.value, satt.value, value)
            Binding on value { when: !licht.pressed; value: feld.farbe.hsvValue; restoreMode: Binding.RestoreNone }
        }
        PC.Label { text: "Farbcode" }
        PC.TextField {
            Layout.preferredWidth: 110
            text: feld.wert
            maximumLength: 7
            validator: RegularExpressionValidator { regularExpression: /#[0-9a-fA-F]{6}/ }
            onAccepted: feld.gewaehlt(text.toLowerCase())
        }
    }
}
