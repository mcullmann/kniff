import QtQuick
import QtQuick.Layouts

// Licht und Sprechen an einer Kamera. Jeder Knopf erscheint nur, wenn diese Kamera es kann; Home Assistant weiß das.
GridLayout {
    id: k
    columns: 1
    property string kennung: ""
    property var d: null
    property bool dunkel: false             // über dem Bild im Vollbild
    readonly property color farbe: dunkel ? "white" : Thema.text
    readonly property var alles: JSON.parse(Haus.rede)
    readonly property bool meins: alles.id === kennung && alles.lage !== ""
    readonly property string lage: meins ? alles.lage : ""
    readonly property bool redet: meins && alles.redet
    rowSpacing: dunkel ? 14 : 6

    component Taste: Knopf {
        id: taste
        property bool an: false
        readonly property color hell: k.dunkel ? "white" : Thema.text
        padding: k.dunkel ? 13 : 8
        schrift: an ? "#1b1f24" : hell
        background: Rectangle {
            radius: k.dunkel ? height / 2 : Thema.ecke
            color: taste.an ? "#ffc83d" : k.dunkel ? Qt.rgba(0, 0, 0, taste.hovered ? .8 : .6) : Qt.alpha(taste.hell, taste.down ? .24 : taste.hovered ? .16 : .09)
            border.width: taste.activeFocus ? 2 : k.dunkel ? 1 : 0
            border.color: taste.activeFocus ? Thema.akzent : "#59ffffff"
        }
    }
    Flow {
        // Im Vollbild steht der Text über den Knöpfen, und „Auflegen“ kommt rechts dazu: Kein Knopf rutscht unter der Maus weg.
        Layout.row: k.dunkel ? 1 : 0
        Layout.fillWidth: !k.dunkel
        Layout.preferredWidth: !k.dunkel ? -1 : [licht, sprechknopf, schluss, holen].filter(t => t.visible).reduce((b, t) => b + t.width + 8, -8)
        Layout.leftMargin: k.dunkel && schluss.visible ? schluss.width + 8 : 0
        Layout.alignment: Qt.AlignHCenter
        spacing: 8
        Taste {
            id: licht
            visible: k.d !== null && !!k.d.licht
            an: visible && k.d.licht.an
            bild: "lampe"
            text: an ? "Licht ausmachen" : "Licht anmachen"
            onClicked: Haus.ruf(k.d.licht.id, k.d.licht.ruf[0], k.d.licht.ruf[1], "{}")
        }
        // Kurz antippen schaltet um. Gedrückt halten geht auch: Loslassen beendet dann das Sprechen, wie bei einem Funkgerät.
        Taste {
            id: sprechknopf
            property real seit: 0
            property bool war: false
            property real breit: 0          // „Sprechen“ und „Zuhören“ sollen gleich breit sein
            onImplicitWidthChanged: breit = Math.max(breit, implicitWidth)
            width: breit
            visible: k.d !== null && k.d.sprechen && k.lage !== "richtet"
            an: k.redet
            bild: "mikrofon"
            text: k.redet ? "Zuhören" : "Sprechen"
            onPressed: { seit = Date.now(); war = k.redet; if (!war) Haus.sprich(k.kennung, true); }
            onReleased: if (war || Date.now() - seit > 600) Haus.sprich(k.kennung, false)
            onClicked: { if (seit === 0) Haus.sprich(k.kennung, !k.redet); seit = 0; }
        }
        Taste { id: schluss; visible: k.lage === "an" || k.lage === "verbindet"; bild: "auflegen"; text: "Auflegen"; onClicked: Haus.auflegen() }
        Taste { id: holen; visible: k.lage === "fehlt"; bild: "runterladen"; text: "Einrichten"; onClicked: Haus.richteSprechenEin() }
    }
    RowLayout {
        visible: k.meins
        Layout.row: k.dunkel ? 0 : 1
        Layout.fillWidth: !k.dunkel
        Layout.alignment: Qt.AlignHCenter
        Layout.maximumWidth: k.dunkel ? 620 : -1
        spacing: 10
        // Wie laut du gerade ankommst
        Rectangle {
            visible: k.redet && k.lage === "an"
            implicitWidth: 70; implicitHeight: 8; radius: 4
            color: Qt.alpha(k.farbe, .25)
            Rectangle { height: 8; radius: 4; width: Math.max(8, 70 * k.alles.pegel / 100); color: "#3ecf6a"; Behavior on width { NumberAnimation { duration: 150; easing.type: Easing.InOutQuad } } }
        }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: k.dunkel ? 16 : 13
            color: k.farbe
            Accessible.role: Accessible.AlertMessage
            text: k.lage === "verbindet" ? "Verbinde mit der Kamera …"
                : k.lage === "fehlt" ? "Zum Sprechen fehlt noch ein Baustein. Rastona holt ihn für dich. Dein Rechner fragt dabei nach deinem Passwort."
                : k.lage === "richtet" ? "Der Baustein wird eingerichtet. Das dauert einen Moment."
                : k.lage === "fehler" ? k.alles.text
                : k.redet ? "Du sprichst. Klick auf „Zuhören“, wenn du fertig bist."
                : k.lage === "an" ? "Du hörst zu. Dein Mikrofon ist aus." : ""
        }
    }
}
