import QtQuick
import QtQuick.Layouts

// Win+V, dann eine Ziffer: Der Inhalt liegt zum Einfügen bereit.
FocusScope {
    id: feld
    readonly property int breite: 520
    readonly property int hoehe: spalte.implicitHeight + 28

    function nimm(nummer) {
        K.fuegeEin(nummer);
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
        } else if (ereignis.key === Qt.Key_Q && !(ereignis.modifiers & Qt.MetaModifier) && reihe.count > 0) {
            K.zeigeCode(wahl);
            ereignis.accepted = true;
        }
    }
    property int wahl: 0

    ColumnLayout {
        id: spalte
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
        spacing: 6
        Ueberschrift {
            text: "Alles Kopierte"
        }
        Schrift {
            visible: K.ablage.count === 0
            text: "Hier ist noch nichts. Kopiere etwas mit Strg+C."
        }
        Repeater {
            id: reihe
            model: K.ablage
            delegate: Rectangle {
                id: zeile
                required property var model
                required property int index
                readonly property bool bild: model.bild !== ""
                visible: index < 9
                Layout.fillWidth: true
                implicitHeight: bild ? 74 : 42
                radius: 7
                color: feld.wahl === index || zeiger.containsMouse ? Qt.alpha(Thema.akzent, .28) : Qt.alpha(Thema.text, .05)
                Accessible.role: Accessible.Button
                Accessible.name: (index + 1) + ": " + (bild ? "Bild" : model.text)
                Accessible.onPressAction: feld.nimm(index)
                MouseArea {
                    id: zeiger
                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: feld.nimm(zeile.index)
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 12
                    Taste {
                        text: zeile.index + 1
                        schrift: Thema.text
                    }
                    Schrift {
                        visible: !zeile.bild
                        Layout.fillWidth: true
                        text: zeile.model.text.slice(0, 300).trim().replace(/\s+/g, " ")
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                    Bildknopf {
                        z: 1
                        visible: !zeile.bild
                        opacity: zeiger.containsMouse || hovered || feld.wahl === zeile.index ? 1 : 0
                        bild: "handy"; groesse: 16; padding: 5
                        text: "Als QR-Code fürs Handy (Q)"
                        onClicked: K.zeigeCode(zeile.index)
                    }
                    Image {
                        visible: zeile.bild
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        source: zeile.bild ? K.ganz(zeile.model.bild) : ""
                        fillMode: Image.PreserveAspectFit
                        horizontalAlignment: Image.AlignLeft
                        cache: false
                    }
                }
            }
        }
        RowLayout {
            spacing: 6
            Layout.topMargin: 4
            Schrift { Layout.fillWidth: true; text: "Ziffer: dort einfügen, wo du gerade schreibst. Q: als Code fürs Handy."; wrapMode: Text.Wrap; opacity: .8 }
            Bildknopf { visible: K.ablage.count > 0; bild: "zu"; groesse: 14; text: "Alles vergessen"; onClicked: K.leereAblage() }
        }
    }
}
