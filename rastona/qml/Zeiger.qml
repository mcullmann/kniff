import QtQuick
import QtQuick.Window

// Der riesige Mauszeiger beim Schütteln. Die Spitze bleibt dort, wo der echte Zeiger ist.
Window {
    id: fenster
    readonly property var s: Zappel.stand
    readonly property int luft: 14
    title: "Rastona-Zeiger"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    color: "transparent"
    width: s.groesse + 2 * luft; height: s.groesse + 2 * luft
    x: Zappel.ort.x - luft; y: Zappel.ort.y - luft
    visible: s.da
    Image {
        x: fenster.luft; y: fenster.luft
        width: fenster.s.groesse; height: width
        transformOrigin: Item.TopLeft
        scale: fenster.s.an ? 1 : .12
        Behavior on scale { NumberAnimation { duration: fenster.s.an ? 180 : 210; easing.type: fenster.s.an ? Easing.OutBack : Easing.InCubic } }
        source: "image://rastona/mauszeiger/" + String(Thema.akzent).slice(-6)
        sourceSize: Qt.size(width, height)
        smooth: true
    }
}
