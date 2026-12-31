import QtQuick
import QtQuick.Layouts
import "Haus.js" as H

// Ein Teil eines Geräts in Kurzform: sein Regler, oder nur Name und Wert.
ColumnLayout {
    id: t
    required property string kennung
    required property var feld
    readonly property QtObject ding: Haus.ding(kennung)
    readonly property var d: ding.json !== "" ? JSON.parse(ding.json) : null
    visible: d !== null
    spacing: 4
    HausFeld { visible: t.d !== null && !t.d.felder.length; Layout.fillWidth: true; f: ({ art: "info", text: t.d ? H.zustand(t.d, t.feld.karte.zeit.jetzt) : "" }); name: t.d ? t.d.kurz : ""; kennung: t.kennung; feld: t.feld }
    Repeater {
        model: t.d ? t.d.felder.length : 0
        HausFeld { required property int index; Layout.fillWidth: true; teil: true; f: t.d && t.d.felder[index] ? t.d.felder[index] : ({ art: "" }); name: index === 0 ? t.d.kurz : f.name || ""; kennung: t.kennung; feld: t.feld }
    }
}
