import QtQuick
import QtQuick.Controls.Basic

// Der Einstieg: eigene Ordner als Karten, Laufwerke und die letzten Dateien
Flickable {
    id: s
    property var blick
    property var fenster
    function nimm() { fenster.nimmFeld(blick); }
    property var zuletzt: []
    contentHeight: sp.height + 48
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    ScrollBar.vertical: Rollbalken {}
    onVisibleChanged: if (visible) zuletzt = D.zuletzt()
    Component.onCompleted: if (visible) zuletzt = D.zuletzt()
    component Kopf: T { font.pixelSize: 16; font.weight: Font.DemiBold; topPadding: 26; bottomPadding: 12 }
    Column {
        id: sp
        x: 26; y: 22; width: s.width - 56
        T { visible: !s.fenster.geteilt; text: D.gruss; font.pixelSize: 24; font.weight: Font.Bold }
        T { topPadding: s.fenster.geteilt ? 0 : 4; text: s.fenster.geteilt ? "Was soll hier hin?" : "Womit möchtest du weitermachen?"; color: F.neben; font.pixelSize: 14 }
        Item { width: 1; height: s.fenster.geteilt ? 12 : 20 }
        Row {       // In einem Teil des Fensters darf auch etwas anderes stehen als ein Ordner.
            visible: s.fenster.geteilt
            spacing: 10; bottomPadding: 16
            Taster { hoehe: 40; zeichen: "terminal"; wort: "Terminal"; an: true; onClicked: s.fenster.tausche(s.blick, "terminal") }
            Taster { hoehe: 40; zeichen: "welt"; wort: "Browser"; an: true; onClicked: s.fenster.tausche(s.blick, "browser") }
        }
        Grid {
            id: karten
            readonly property int n: sp.width > 1180 ? 6 : sp.width > 540 ? 3 : 2
            columns: n; spacing: 12
            Repeater {
                model: D.startkarten
                Rectangle {
                    id: k
                    required property var modelData
                    required property int index
                    readonly property color ton: modelData.farbe
                    width: (sp.width - 14 * (karten.n - 1)) / karten.n; height: 116; radius: F.ecke + 2
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.tint(F.karte, Qt.alpha(k.ton, F.dunkel ? .34 : .20)) }
                        GradientStop { position: 1; color: Qt.tint(F.karte, Qt.alpha(k.ton, F.dunkel ? .15 : .07)) }
                    }
                    border.width: dz.containsDrag ? 2 : 1; border.color: Qt.alpha(k.ton, dz.containsDrag ? 1 : km.containsMouse ? .7 : .3)
                    transform: Translate { y: km.containsMouse ? -3 : 0; Behavior on y { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } } }
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name
                    Schatten { ecke: k.radius; lagen: km.containsMouse ? 8 : 4; tief: km.containsMouse ? 5 : 2; staerke: km.containsMouse ? 1.3 : .7 }
                    Symbol { x: parent.width - width - 10; y: km.containsMouse ? 1 : 4; width: 68; height: 68; ordner: true; farbe: k.modelData.farbe; zeichen: k.modelData.zeichen; Behavior on y { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } } }
                    T { x: 16; y: parent.height - 50; width: parent.width - 32; text: k.modelData.name; font.pixelSize: 16; font.weight: Font.DemiBold }
                    T { x: 16; y: parent.height - 28; text: k.modelData.text; color: F.neben; font.pixelSize: 13 }
                    MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.MiddleButton; onClicked: m => { s.nimm(); s.fenster.oeffneEintrag(k.modelData, m.button === Qt.MiddleButton); } }
                    DropArea { id: dz; anchors.fill: parent; onDropped: d => { D.abgelegt(d.urls, k.modelData.uri, 0); d.accept(Qt.CopyAction); } }
                }
            }
        }
        Kopf { text: "Laufwerke" }
        Grid {
            id: lw
            readonly property int n: Math.max(1, Math.floor((sp.width + 14) / 300))
            columns: n; spacing: 12
            Repeater {
                model: D.laufwerksliste
                Rectangle {
                    id: l
                    required property var modelData
                    width: (sp.width - 14 * (lw.n - 1)) / lw.n; height: 78; radius: F.ecke
                    color: Qt.tint(F.karte, Qt.alpha(F.text, lm.containsMouse ? .07 : .03)); border.color: F.linie
                    Rectangle {
                        x: 14; anchors.verticalCenter: parent.verticalCenter; width: 46; height: 46; radius: Math.min(F.ecke, 13)
                        gradient: Gradient { GradientStop { position: 0; color: Qt.lighter(l.modelData.farbe, 1.2) } GradientStop { position: 1; color: l.modelData.farbe } }
                        Z { anchors.centerIn: parent; width: 26; height: 26; zeichen: l.modelData.zeichen; farbe: "white" }
                    }
                    T { x: 74; y: l.modelData.voll === undefined ? 20 : 12; width: parent.width - 88; text: l.modelData.name; font.weight: Font.DemiBold }
                    Rectangle {
                        visible: l.modelData.voll !== undefined; x: 74; y: 36; width: parent.width - 90; height: 7; radius: 3.5; color: Qt.alpha(F.text, .13)
                        Rectangle { height: 7; radius: 3.5; width: Math.max(7, parent.width * (l.modelData.voll || 0)); color: l.modelData.voll > .9 ? "#e5484d" : F.akzent }
                    }
                    T { x: 74; y: l.modelData.voll === undefined ? 40 : 50; width: parent.width - 88; text: l.modelData.frei || (l.modelData.zu ? "Zum Öffnen anklicken" : "Verbunden"); color: F.neben; font.pixelSize: 13 }
                    MouseArea { id: lm; anchors.fill: parent; hoverEnabled: true; onClicked: { s.nimm(); s.fenster.oeffneEintrag(l.modelData, false); } }
                }
            }
        }
        Kopf { visible: s.zuletzt.length > 0; text: "Zuletzt benutzt" }
        Grid {
            id: zl
            readonly property int n: Math.max(1, Math.floor((sp.width + 14) / 300))
            columns: n; columnSpacing: 12; rowSpacing: 4
            Repeater {
                model: s.zuletzt
                Rectangle {
                    id: z
                    required property var modelData
                    width: (sp.width - 14 * (zl.n - 1)) / zl.n; height: 58; radius: F.klein + 2
                    color: zm.containsMouse ? F.kartenhauch : "transparent"
                    Symbol { x: 9; anchors.verticalCenter: parent.verticalCenter; width: 42; height: 42; gruppe: z.modelData.gruppe; endung: z.modelData.endung; vorschau: z.modelData.vorschau }
                    T { x: 62; y: 11; width: parent.width - 70; text: z.modelData.name }
                    T { x: 62; y: 31; width: parent.width - 70; text: z.modelData.ort + "  ·  " + z.modelData.zeit; color: F.neben; font.pixelSize: 13 }
                    MouseArea { id: zm; anchors.fill: parent; hoverEnabled: true; onClicked: D.oeffne([z.modelData.uri]) }
                }
            }
        }
    }
}
