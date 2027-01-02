import QtQuick

// Ordner, Blatt oder Foto. Bilder in einem Ordner schauen oben heraus.
Item {
    id: s
    property bool ordner: false
    property string farbe: ""
    property string zeichen: ""
    property string gruppe: "sonst"
    property string endung: ""
    property string vorschau: ""
    property var inhalt: []
    property bool gehoben: false
    property bool verweis: false
    readonly property int px: Math.round(width)
    readonly property string ton: F.hex(farbe || F.ordner)
    readonly property string kennung: ordner ? "ordner/ganz/" + ton + "/" + zeichen : "blatt/" + gruppe + "/" + (s.width >= 40 ? encodeURIComponent(endung) : "")

    Loader {
        anchors.fill: parent
        active: s.ordner
        sourceComponent: Item {
            readonly property bool voll: (s.inhalt || []).length > 0 && s.width >= 40
            Image { visible: !parent.voll; anchors.fill: parent; source: visible ? "image://datei/" + s.kennung : ""; sourceSize: Qt.size(s.px, s.px) }
            Image { visible: parent.voll; anchors.fill: parent; source: visible ? "image://datei/ordner/hinten/" + s.ton : ""; sourceSize: Qt.size(s.px, s.px) }
            Repeater {
                model: parent.voll ? s.inhalt : []
                Rectangle {
                    required property int index
                    required property var modelData
                    readonly property bool zwei: s.inhalt.length > 1
                    width: s.width * .56; height: s.width * .42
                    x: s.width * (zwei ? (index ? .33 : .12) : .22)
                    y: s.width * (index ? .15 : .19) - (s.gehoben ? s.width * .07 : 0)
                    rotation: zwei ? (index ? 5 : -6) : -2
                    color: "white"
                    antialiasing: true
                    Behavior on y { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                    Image {
                        anchors.fill: parent; anchors.margins: Math.max(1, s.width * .018)
                        source: modelData; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 256; smooth: true; mipmap: true; antialiasing: true
                    }
                }
            }
            Image { visible: parent.voll; anchors.fill: parent; source: visible ? "image://datei/ordner/vorn/" + s.ton + "/" + s.zeichen : ""; sourceSize: Qt.size(s.px, s.px) }
        }
    }
    Image {
        visible: !s.ordner && !foto.fertig
        anchors.fill: parent
        source: !s.ordner ? "image://datei/" + s.kennung : ""
        sourceSize: Qt.size(s.px, s.px)
    }
    Item {
        id: foto
        readonly property bool fertig: bild.status === Image.Ready
        visible: fertig
        anchors.centerIn: parent
        readonly property real rand: s.width >= 60 ? Math.max(2, s.width * .025) : 1
        width: Math.round(bild.paintedWidth + 2 * rand); height: Math.round(bild.paintedHeight + 2 * rand)
        Schatten { ecke: 3; lagen: s.width >= 60 ? 4 : 2; tief: 2; staerke: 1.1 }
        Rectangle { anchors.fill: parent; radius: 3; color: "white" }
        Rectangle {     // Durchsichtige Bilder brauchen einen ruhigen Grund.
            anchors.fill: parent; anchors.margins: foto.rand; color: "#f3f4f6"
        }
    }
    Image {
        id: bild
        anchors.fill: parent
        anchors.margins: foto.rand + (s.width >= 60 ? 2 : 0)
        source: s.ordner ? "" : s.vorschau
        asynchronous: true
        fillMode: Image.PreserveAspectFit
        sourceSize: s.width > 256 ? undefined : Qt.size(384, 384)
        mipmap: true
        Rectangle {
            visible: s.gruppe === "film" && bild.status === Image.Ready && s.width > 40
            anchors.centerIn: parent
            width: Math.min(40, s.width * .36); height: width; radius: width / 2
            color: Qt.rgba(0, 0, 0, .55)
            Z { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; width: parent.width * .55; height: width; zeichen: "spiel"; farbe: "white"; strich: 2 }
        }
    }
    Rectangle {
        visible: s.verweis
        x: s.width * .06; y: s.height * .7
        width: Math.max(12, s.width * .2); height: width; radius: width / 2
        color: F.karte; border.color: F.linie
        Z { anchors.centerIn: parent; width: parent.width * .7; height: width; zeichen: "rechts"; rotation: -45; farbe: F.text; strich: 2.2 }
    }
}
