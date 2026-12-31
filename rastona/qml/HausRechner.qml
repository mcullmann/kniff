import QtQuick
import QtQuick.Layouts

// Dieser Rechner als Gerät in Home Assistant: was er meldet und ob er Nachrichten von dort zeigt. Ab Werk aus.
ColumnLayout {
    id: r
    readonly property var d: JSON.parse(Haus.rechner)
    property bool alle: false
    spacing: 6
    Schrift { text: "Dieser Rechner in Home Assistant"; font.weight: Font.DemiBold; font.pixelSize: 13 }
    Schrift { visible: !r.d.an; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Dein Zuhause kann merken, was am Rechner los ist. Zum Beispiel wird das Licht dunkler, wenn ein Film läuft, oder vor der Tür leuchtet eine Lampe rot, wenn die Kamera an ist." }
    Umschalter { Layout.fillWidth: true; text: "Daten an Home Assistant geben"; checked: r.d.an; onToggled: Haus.rechnerSetzen("rechner", checked) }
    Umschalter { Layout.fillWidth: true; text: "Nachrichten von Home Assistant zeigen"; checked: r.d.meldungen; onToggled: Haus.rechnerSetzen("meldungen", checked) }
    Schrift { visible: r.d.an && text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: r.d.lage === "fehler" ? "#e0533d" : Thema.neben; text: r.d.lage === "an" ? "Home Assistant kennt diesen Rechner jetzt als „" + r.d.name + "“." : r.d.lage === "wartet" ? "Melde den Rechner an …" : r.d.text }
    Schrift { visible: !r.d.an && r.d.lage === "weg"; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; text: r.d.text }
    Knopf { visible: r.d.an; padding: 5; bild: r.alle ? "hoch" : "runter"; text: "Was darf es wissen?"; onClicked: r.alle = !r.alle }
    Repeater {
        model: r.d.an && r.alle ? r.d.fuehler.filter(f => !f.fein || Widgets.allgemein.bastler).map(f => f.id) : []
        ColumnLayout {
            id: zeile
            required property string modelData
            readonly property var f: r.d.fuehler.find(f => f.id === modelData) || ({ name: "", hilfe: "", wert: "", an: false })
            Layout.fillWidth: true
            spacing: 0
            RowLayout {
                Umschalter { Layout.fillWidth: true; text: zeile.f.name; checked: zeile.f.an; onToggled: Haus.rechnerSetzen(zeile.modelData, checked) }
                Schrift { visible: zeile.f.an && text !== ""; text: zeile.f.wert; font.pixelSize: 12; color: Thema.neben; Layout.maximumWidth: 110; elide: Text.ElideRight }
            }
            Schrift { visible: text !== ""; Layout.fillWidth: true; Layout.leftMargin: 54; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: zeile.f.hilfe }
        }
    }
    Knopf { visible: r.d.an && r.d.lage === "an"; padding: 5; text: "Automation in Home Assistant anlegen"; onClicked: Haus.oeffne("/config/automation/dashboard") }
}
