import QtQuick
import QtQuick.Layouts

// Ein schlichter Knopf der Leiste mit einem Zeichen. Er tut, was auch eine Taste auslösen kann.
Item {
    id: knopf
    required property var leiste        // die Leiste, in der er steht
    property string zeichen: ""
    property string name: ""
    property string tun: ""
    property int breite: 38
    property bool gedrueckt: false      // bleibt hell, solange etwas dazu offen ist
    property alias hell: maus.containsMouse
    signal geklickt()
    signal rechtsgeklickt()
    onGeklickt: if (tun) K.tue(tun)

    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : Math.round(breite * Thema.mass)
    Layout.preferredHeight: leiste.hochkant ? Math.round(breite * Thema.mass) : leiste.dicke
    Accessible.role: Accessible.Button
    Accessible.name: name
    Accessible.onPressAction: geklickt()
    Lasche {
        anchors.fill: parent
        fest: knopf.leiste.fest
        ecke: knopf.leiste.ecke
        anchors.margins: knopf.leiste.fest ? 0 : Math.min(5, knopf.leiste.dicke / 10)
        farbe: Qt.alpha(knopf.leiste.l.text, maus.pressed ? .2 : maus.containsMouse || knopf.gedrueckt ? .13 : 0)
    }
    Bild {
        visible: knopf.zeichen !== ""
        anchors.centerIn: parent
        width: Math.min(Math.round(20 * Thema.mass), knopf.leiste.dicke - 6); height: width
        farbe: knopf.leiste.l.text
        zeichen: knopf.zeichen
    }
    MouseArea {
        id: maus
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: e => e.button === Qt.RightButton ? knopf.rechtsgeklickt() : knopf.geklickt()
    }
    Hinweis { wo: knopf; zeigen: maus.containsMouse && K.modus === ""; text: knopf.name }
}
