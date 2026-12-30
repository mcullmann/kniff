import QtQuick
import ".."

// Eine Maus von oben. „teil“ leuchtet: links, rechts oder rad.
Item {
    id: maus
    property string teil: ""
    implicitWidth: 104
    implicitHeight: 160
    function bild(inhalt) { return "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 104 160">' + inhalt + '</svg>'); }
    readonly property var stellen: ({
        links: '<path d="M50 5C24 5 6 24 6 52v18h44z" fill="FARBE"/>',
        rechts: '<path d="M54 5c26 0 44 19 44 47v18H54z" fill="FARBE"/>',
        rad: '<rect x="43" y="24" width="18" height="34" rx="9" fill="FARBE"/>' })
    Image {
        anchors.fill: parent
        sourceSize: Qt.size(width, height)
        source: maus.bild('<rect x="5" y="4" width="94" height="152" rx="47" fill="#f4f6f8" stroke="#7d8b96" stroke-width="2.5"/><path d="M6 70h92M52 5v65" stroke="#7d8b96" stroke-width="2" fill="none"/>')
    }
    Image {
        anchors.fill: parent
        visible: maus.teil !== "" && maus.teil !== "rad"
        sourceSize: Qt.size(width, height)
        source: maus.teil in maus.stellen ? maus.bild(maus.stellen[maus.teil].replace("FARBE", "#ff8a4c")) : ""
        SequentialAnimation on opacity {
            running: maus.visible && maus.teil !== "" && Thema.dauer > 0
            loops: 12
            NumberAnimation { to: .35; duration: 600; easing.type: Easing.InOutSine }
            NumberAnimation { to: 1; duration: 600; easing.type: Easing.InOutSine }
        }
    }
    Image {
        anchors.fill: parent
        sourceSize: Qt.size(width, height)
        source: maus.bild(maus.stellen.rad.replace("FARBE", maus.teil === "rad" ? "#ff8a4c" : "#a9b5be"))
    }
}
