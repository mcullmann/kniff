import QtQuick
import QtQuick.Layouts

// Die Arbeitsflächen als kleine Felder. Ein Klick wechselt dorthin, das Mausrad blättert.
Item {
    id: flaechen
    required property var leiste
    readonly property int feld: Math.max(16, Math.min(24, leiste.dicke - 12))
    Layout.preferredWidth: leiste.hochkant ? leiste.dicke : reihe.implicitWidth + 16
    Layout.preferredHeight: leiste.hochkant ? reihe.implicitHeight + 16 : leiste.dicke
    Rad { id: rad }
    MouseArea {
        anchors.fill: parent
        onWheel: e => { const n = rad.rasten(e); if (n) K.rad("flaeche", n); }
    }
    Grid {
        id: reihe
        anchors.centerIn: parent
        rows: flaechen.leiste.hochkant ? -1 : 1
        columns: flaechen.leiste.hochkant ? 1 : -1
        spacing: 4
        Repeater {
            model: K.flaechenzahl
            Rectangle {
                id: eine
                required property int index
                readonly property bool hier: K.flaeche === index
                width: flaechen.feld; height: width
                radius: flaechen.leiste.skin.symbole.radius > 0 ? 6 : 0
                color: hier ? flaechen.leiste.l.akzent : Qt.alpha(flaechen.leiste.l.text, maus.containsMouse ? .3 : .13)
                Behavior on color { ColorAnimation { duration: flaechen.leiste.dauer } }
                Accessible.role: Accessible.Button
                Accessible.name: "Arbeitsfläche " + (index + 1)
                Accessible.onPressAction: K.geheFlaeche(index)
                Schrift { anchors.centerIn: parent; text: eine.index + 1; font.pixelSize: 12; font.weight: Font.DemiBold; color: eine.hier ? flaechen.leiste.akzenttext : flaechen.leiste.l.text }
                MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; onClicked: K.geheFlaeche(eine.index) }
                Hinweis { wo: eine; zeigen: maus.containsMouse; text: "Arbeitsfläche " + (eine.index + 1) }
            }
        }
    }
}
