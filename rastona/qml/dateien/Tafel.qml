import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Templates as V

// Grundform der größeren Kästen in der Mitte des Fensters
Popup {
    id: p
    property string titel: ""
    signal zu()
    onClosed: zu()
    parent: V.Overlay.overlay
    x: Math.round((parent.width - width) / 2); y: Math.round((parent.height - height) / 2)
    padding: 24; modal: true; focus: true
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: F.dauer; easing.type: Easing.InOutQuad } NumberAnimation { property: "scale"; from: .96; to: 1; duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: F.dauer / 2; easing.type: Easing.InOutQuad } }
    V.Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, .38) }
    background: Rectangle { radius: F.ecke + 3; color: F.karte; border.color: F.linie; Schatten { ecke: F.ecke + 3; lagen: 10; tief: 8; staerke: 2 } }
    T { visible: p.titel !== ""; text: p.titel; font.pixelSize: 20; font.weight: Font.DemiBold }
    Taster { visible: p.titel !== ""; x: p.availableWidth - width + 6; y: -6; hoehe: 32; zeichen: "zu"; hilfe: "Schließen (Esc)"; onClicked: p.close() }
}
