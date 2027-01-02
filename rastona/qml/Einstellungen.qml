import QtQuick
import QtQuick.Window
import "einstellungen"

// Das Einstellungsfenster. Sein Inhalt entsteht erst, wenn es jemand öffnet.
Window {
    id: fenster
    title: "Einstellungen"
    flags: Qt.Window
    color: Thema.grund
    minimumWidth: 420
    minimumHeight: 360
    property string seite: ""
    property string option: ""
    Connections {
        target: R
        function onGehezu(seite, option) {
            fenster.seite = seite;
            fenster.option = option;
            if (inhalt.item) {
                inhalt.item.gehe(seite, option);
            }
        }
    }
    Loader {
        id: inhalt
        width: parent.width / Thema.mass
        height: parent.height / Thema.mass
        scale: Thema.mass
        transformOrigin: Item.TopLeft
        focus: true
        active: fenster.visible
        sourceComponent: Rahmen {}
        onLoaded: { item.gehe(fenster.seite, fenster.option); item.forceActiveFocus(); }
    }
    onClosing: Widgets.verklinge(fenster, true)
    onVisibleChanged: if (!visible) Auskunft.zeige([])
}
