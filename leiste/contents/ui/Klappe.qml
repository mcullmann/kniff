import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

// Das Aufklappfenster der Leiste. Es zeigt immer genau einen Bereich.
FocusScope {
    id: klappe
    required property var wurzel
    readonly property var inhalt: lader.item

    Layout.preferredWidth: inhalt ? inhalt.breite : 840
    Layout.preferredHeight: inhalt ? inhalt.hoehe : 540
    Layout.minimumWidth: Layout.preferredWidth
    Layout.minimumHeight: Layout.preferredHeight
    Layout.maximumWidth: Layout.preferredWidth
    Layout.maximumHeight: Layout.preferredHeight

    function fokus() {
        if (wurzel.expanded && inhalt) {
            inhalt.forceActiveFocus();
        }
    }
    Connections {
        target: klappe.wurzel
        function onExpandedChanged() { Qt.callLater(klappe.fokus); }
    }

    Loader {
        id: lader
        anchors.fill: parent
        focus: true
        sourceComponent: ({ ablage: ablage, karte: karte, befehle: befehle, tricks: tricks })[klappe.wurzel.modus] || skins
        onLoaded: Qt.callLater(klappe.fokus)
    }

    Component {
        id: skins
        SkinWahl {
            aktuell: klappe.wurzel.skin ? klappe.wurzel.skin.id : ""
            geaendert: klappe.wurzel.skin && klappe.wurzel.skin.geaendert ? klappe.wurzel.skin.geaendert : ({})
            ordner: Plasmoid.configuration.ordner
            onGewaehlt: kennung => {
                klappe.wurzel.expanded = false;
                klappe.wurzel.skinSetzen(kennung);
            }
            onAnpassen: (option, wert) => klappe.wurzel.anpassen(option, wert)
            onZuruecksetzen: option => klappe.wurzel.zuruecksetzen(option)
        }
    }
    Component {
        id: ablage
        AblageListe { onFertig: klappe.wurzel.expanded = false }
    }
    Component {
        id: karte
        Tastaturkarte { onFertig: klappe.wurzel.expanded = false }
    }
    Component {
        id: befehle
        Befehlsfeld {
            ordner: Plasmoid.configuration.ordner
            onAusfuehren: aktion => klappe.wurzel.ausfuehren(aktion)
            onSkin: kennung => {
                klappe.wurzel.expanded = false;
                klappe.wurzel.skinSetzen(kennung);
            }
            onFertig: klappe.wurzel.expanded = false
        }
    }
    Component {
        id: tricks
        Tricks {
            figur: klappe.wurzel.skin && klappe.wurzel.skin.werte ? klappe.wurzel.skin.werte.figur : false
            onFertig: klappe.wurzel.expanded = false
        }
    }
}
