import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.private.clipboard as Ablage

// Win+V, dann eine Ziffer: Der Inhalt liegt zum Einfügen bereit.
FocusScope {
    id: feld
    readonly property int breite: 460
    readonly property int hoehe: spalte.implicitHeight + 24
    signal fertig()

    function nimm(nummer) {
        const zeile = reihe.itemAt(nummer);
        if (zeile) {
            verlauf.moveToTop(zeile.uuid);
            fertig();
        }
    }

    focus: true
    Keys.onPressed: ereignis => {
        const nummer = ereignis.key - Qt.Key_1;
        if (nummer >= 0 && nummer < 9 && !(ereignis.modifiers & Qt.MetaModifier)) {
            nimm(nummer);
            ereignis.accepted = true;
        } else if (ereignis.key === Qt.Key_Down || ereignis.key === Qt.Key_Up) {
            const n = Math.min(9, reihe.count);
            wahl = n ? (wahl + (ereignis.key === Qt.Key_Down ? 1 : n - 1)) % n : 0;
            ereignis.accepted = true;
        } else if (ereignis.key === Qt.Key_Return || ereignis.key === Qt.Key_Enter) {
            nimm(wahl);
            ereignis.accepted = true;
        }
    }
    property int wahl: 0

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 6
        Kirigami.Heading {
            level: 2
            text: "Alles Kopierte"
        }
        PC.Label {
            visible: verlauf.count === 0
            text: "Hier ist noch nichts. Kopiere etwas mit Strg+C."
        }
        Repeater {
            id: reihe
            model: Ablage.HistoryModel { id: verlauf }
            delegate: Rectangle {
                id: zeile
                required property var model
                required property int index
                required property var decoration
                required property string uuid
                readonly property bool bild: String(decoration || "").startsWith("image://")
                visible: index < 9
                Layout.fillWidth: true
                implicitHeight: bild ? 74 : 42
                radius: 7
                color: feld.wahl === index || zeiger.containsMouse ? Qt.alpha(Kirigami.Theme.highlightColor, .28) : Qt.alpha(Kirigami.Theme.textColor, .05)
                Accessible.role: Accessible.Button
                Accessible.name: (index + 1) + ": " + (bild ? "Bild" : model.display)
                Accessible.onPressAction: feld.nimm(index)
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 12
                    Taste {
                        text: zeile.index + 1
                        schrift: Kirigami.Theme.textColor
                    }
                    PC.Label {
                        visible: !zeile.bild
                        Layout.fillWidth: true
                        text: String(zeile.model.display || "").trim().replace(/\s+/g, " ")
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                    Image {
                        visible: zeile.bild
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        source: zeile.bild ? zeile.decoration : ""
                        fillMode: Image.PreserveAspectFit
                        horizontalAlignment: Image.AlignLeft
                        cache: false
                    }
                }
                MouseArea {
                    id: zeiger
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: feld.nimm(zeile.index)
                }
            }
        }
        RowLayout {
            spacing: 6
            Layout.topMargin: 4
            PC.Label { text: "Ziffer drücken, dann mit"; opacity: .8 }
            Taste { text: "Strg"; schrift: Kirigami.Theme.textColor; groesse: 11 }
            Taste { text: "V"; schrift: Kirigami.Theme.textColor; groesse: 11 }
            PC.Label { text: "einfügen."; opacity: .8 }
        }
    }
}
