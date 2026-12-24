import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.kicker as Kicker

PlasmoidItem {
    id: wurzel
    readonly property var skin: {
        try {
            return JSON.parse(Plasmoid.configuration.skinDaten);
        } catch (e) {
            return null;
        }
    }
    readonly property alias programme: modell
    readonly property alias ausschalten: system

    preferredRepresentation: compactRepresentation
    compactRepresentation: MouseArea {
        Layout.minimumWidth: Plasmoid.formFactor === PlasmaCore.Types.Vertical ? 0 : Math.min(height, 76)
        Layout.minimumHeight: Plasmoid.formFactor === PlasmaCore.Types.Vertical ? Math.min(width, 76) : 0
        hoverEnabled: true
        Accessible.role: Accessible.Button
        Accessible.name: "Start"
        Accessible.onPressAction: clicked(null)
        property bool warOffen: false
        onPressed: warOffen = wurzel.expanded
        onClicked: wurzel.expanded = !warOffen
        Rectangle {
            anchors.fill: parent
            color: Qt.alpha(Kirigami.Theme.textColor, parent.containsMouse ? .1 : 0)
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height, 54)
            height: width
            source: Plasmoid.configuration.bild || "start-here"
        }
    }
    fullRepresentation: Startmenue { wurzel: wurzel_ }
    readonly property var wurzel_: wurzel
    toolTipMainText: "Start"
    toolTipSubText: ""

    Kicker.RootModel {
        id: modell
        autoPopulate: false
        appletInterface: wurzel
        flat: true
        sorted: true
        showSeparators: false
        appNameFormat: 0
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        Component.onCompleted: {
            favoritesModel.initForClient("io.github.mcullmann.kniff.start.instance-" + Plasmoid.id);
            if (favoritesModel.count === 0) {
                favoritesModel.portOldFavorites(Plasmoid.configuration.favoriten);
            }
            refresh();
        }
    }
    Kicker.SystemModel { id: system }
}
