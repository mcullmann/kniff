import QtQuick
import QtQuick.Layouts

// Ein Tipp in einem Widget: sagt, was hier noch geht, führt mit einem Klick dorthin und kommt nach dem x nicht wieder.
// Er gehört zu den Lerntipps: Wer diese abschaltet, sieht auch hier keine; „Alle Lerntipps noch einmal“ holt ihn zurück.
Rectangle {
    id: tipp
    required property string kennung    // beginnt mit "widget-"
    property bool passt: true
    property string text: ""
    property string knopf: ""
    property color farbe: Thema.text
    signal gedrueckt()
    visible: passt && K.tippsAn && !K.gelernt.includes(kennung)
    Layout.fillWidth: true
    implicitHeight: zeile.implicitHeight + 16
    radius: Math.min(Thema.ecke, 10)
    color: Qt.alpha(Thema.akzent, .14)
    border.width: 1
    border.color: Qt.alpha(Thema.akzent, .4)
    RowLayout {
        id: zeile
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 10; rightMargin: 4 }
        spacing: 8
        Bild { Layout.alignment: Qt.AlignTop; Layout.topMargin: 5; Layout.preferredWidth: 18; Layout.preferredHeight: 18; zeichen: "tipp"; farbe: tipp.farbe }
        ColumnLayout {
            spacing: 6
            Schrift { Layout.fillWidth: true; Layout.topMargin: 4; text: tipp.text; wrapMode: Text.Wrap; font.pixelSize: 13; color: tipp.farbe }
            Knopf { visible: tipp.knopf !== ""; text: tipp.knopf; padding: 5; onClicked: tipp.gedrueckt() }
        }
        Bildknopf { Layout.alignment: Qt.AlignTop; bild: "zu"; groesse: 12; padding: 7; farbe: tipp.farbe; text: "Nicht mehr zeigen"; onClicked: K.gelernt = K.gelernt.concat([tipp.kennung]) }
    }
}
