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
        anchors.fill: parent
        focus: true
        active: fenster.visible
        sourceComponent: Rahmen {}
        onLoaded: { item.gehe(fenster.seite, fenster.option); item.forceActiveFocus(); }
    }
    onVisibleChanged: if (!visible) Auskunft.zeige([])
}
