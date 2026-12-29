import QtQuick
import QtQuick.Layouts

// Inhalt einer Benachrichtigung; kommt als Einblendung und in der Liste bei der Uhr vor.
RowLayout {
    id: meldung
    required property var m
    spacing: 12
    Bild {
        Layout.alignment: Qt.AlignTop
        Layout.preferredWidth: 32; Layout.preferredHeight: 32
        symbol: meldung.m.bild
        zeichen: symbol === "" ? "glocke" : ""
    }
    ColumnLayout {
        spacing: 3
        RowLayout {
            Schrift { Layout.fillWidth: true; text: meldung.m.titel; font.weight: Font.DemiBold; elide: Text.ElideRight }
            Schrift { text: meldung.m.zeit; font.pixelSize: 12; color: Thema.neben }
            Bildknopf { bild: "zu"; groesse: 12; padding: 5; text: "Schließen"; onClicked: K.meldungSchliessen(meldung.m.id) }
        }
        Schrift {
            visible: text !== ""
            Layout.fillWidth: true
            text: meldung.m.text
            wrapMode: Text.Wrap
            maximumLineCount: 5
            elide: Text.ElideRight
            color: Thema.neben
        }
        Flow {
            visible: children.length > 1
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 6
            Repeater {
                model: meldung.m.tun.filter(t => t.id !== "default")
                Knopf { required property var modelData; text: modelData.name; onClicked: K.meldungTun(meldung.m.id, modelData.id) }
            }
        }
    }
}
