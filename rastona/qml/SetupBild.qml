import QtQuick

// Ein Setup im Kleinen: der Bildschirm einer Arbeitsfläche mit den Fenstern darauf.
Rectangle {
    id: bild
    required property var setup
    property int flaeche: setup.vorn
    readonly property var da: setup.fenster.filter(f => (f.wo === flaeche || f.wo < 0) && !f.klein)
    readonly property int schirme: Math.max(1, ...da.map(f => f.schirm + 1))
    radius: 5
    color: Qt.tint(Thema.feld, Qt.alpha(Thema.akzent, .3))
    clip: true
    Repeater {
        model: bild.da
        Rectangle {
            required property var modelData
            readonly property real b: bild.width / bild.schirme
            readonly property real links: Math.max(0, modelData.ort[0])
            readonly property real oben: Math.max(0, modelData.ort[1])
            x: modelData.schirm * b + links * b + 2
            y: oben * bild.height + 2
            width: Math.max(12, (Math.min(1, modelData.ort[0] + modelData.ort[2]) - links) * b - 4)
            height: Math.max(12, (Math.min(1, modelData.ort[1] + modelData.ort[3]) - oben) * bild.height - 4)
            radius: 3
            color: Thema.grund
            border.width: 1
            border.color: Qt.alpha(Thema.text, .35)
            Bild { anchors.centerIn: parent; width: Math.min(26, parent.width - 4, parent.height - 4); height: width; symbol: modelData.bild }
        }
    }
    Repeater {
        model: bild.schirme - 1
        Rectangle { required property int index; x: (index + 1) * bild.width / bild.schirme - 1; width: 2; height: bild.height; color: Qt.alpha(Thema.text, .5) }
    }
}
