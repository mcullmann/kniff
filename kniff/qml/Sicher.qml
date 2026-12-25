import QtQuick

// Löschen mit Rückfrage: Der erste Klick fragt, erst der zweite tut es.
Item {
    id: sicher
    property string text: ""
    property color farbe: Thema.text
    property bool fragt: false
    signal ja()
    implicitWidth: fragt ? frage.implicitWidth : knopf.implicitWidth
    implicitHeight: 28
    Bildknopf {
        id: knopf
        visible: !sicher.fragt
        anchors.centerIn: parent
        bild: "zu"; groesse: 14; padding: 6
        farbe: sicher.farbe
        text: sicher.text
        onClicked: { sicher.fragt = true; uhr.restart(); }
    }
    Knopf {
        id: frage
        visible: sicher.fragt
        anchors.centerIn: parent
        padding: 4
        betont: true
        text: "Wirklich?"
        onClicked: { sicher.fragt = false; sicher.ja(); }
    }
    Timer { id: uhr; interval: 4000; onTriggered: sicher.fragt = false }
}
