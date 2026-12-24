import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5

// Öffnet das Startmenü, in dem man sofort lostippen kann. Ein Druck auf Win geht genauso.
Item {
    id: suche
    property var skin: null
    readonly property bool feld: skin !== null && skin.leiste.suche === "feld"
    readonly property color schrift: skin ? skin.leiste.text : "black"

    Layout.preferredWidth: feld ? 240 : 44
    Accessible.role: Accessible.Button
    Accessible.name: "Suchen"
    Accessible.onPressAction: suche.oeffnen()

    function oeffnen() {
        starter.connectSource("dbus-send --session --type=method_call --dest=org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu");
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: suche.feld ? 4 : 2
        radius: suche.skin && suche.skin.leiste.radius ? 12 : 0
        color: Qt.alpha(suche.schrift, zeiger.containsMouse ? .16 : suche.feld ? .09 : 0)
        Row {
            anchors.verticalCenter: parent.verticalCenter
            x: suche.feld ? 12 : (parent.width - width) / 2
            spacing: 10
            Kirigami.Icon {
                width: 18; height: 18
                anchors.verticalCenter: parent.verticalCenter
                source: "search-symbolic"
                color: suche.schrift
                isMask: true
            }
            Text {
                visible: suche.feld
                anchors.verticalCenter: parent.verticalCenter
                text: "Suchen"
                color: suche.schrift
                font: Kirigami.Theme.defaultFont
            }
        }
    }
    MouseArea {
        id: zeiger
        anchors.fill: parent
        hoverEnabled: true
        onClicked: suche.oeffnen()
    }
    P5.DataSource {
        id: starter
        engine: "executable"
        onNewData: quelle => disconnectSource(quelle)
    }
}
