import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: s
    property var blick
    property var fenster
    property var menue
    property var inhalt
    contentHeight: spalte.height + 12
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: Rollbalken {}
    Column {
        id: spalte
        x: 10; width: s.width - 18
        Repeater {
            model: D.seitenleiste
            Column {
                id: teil
                required property var modelData
                required property int index
                width: spalte.width
                T { visible: teil.modelData.kopf !== ""; height: 34; verticalAlignment: Text.AlignBottom; bottomPadding: 6; leftPadding: 8; text: teil.modelData.kopf; color: F.neben; font.pixelSize: 12; font.weight: Font.DemiBold }
                Item { visible: teil.modelData.kopf === "" && teil.index > 0; width: 1; height: 10 }
                Repeater {
                    model: teil.modelData.eintraege
                    Rectangle {
                        id: e
                        required property var modelData
                        readonly property bool an: !!s.blick && s.blick.uri === modelData.uri
                        readonly property bool balken: modelData.voll !== undefined
                        width: spalte.width; height: balken ? 50 : 36
                        radius: F.klein
                        color: ziel.containsDrag ? F.wahl : an ? Qt.alpha(F.karte, .95) : Qt.alpha(F.text, em.containsMouse ? .07 : 0)
                        border.width: ziel.containsDrag || an ? 1 : 0
                        border.color: ziel.containsDrag ? F.akzent : Qt.alpha(F.linie, .8)
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.name
                        Schatten { visible: e.an; ecke: e.radius; staerke: .5; tief: 1; lagen: 3 }
                        Rectangle { visible: e.an; x: 0; anchors.verticalCenter: parent.verticalCenter; width: 3; height: 18; radius: 1.5; color: F.akzent }
                        Rectangle {
                            id: kachel
                            readonly property color ton: e.modelData.farbe || F.ordner
                            x: 9; anchors.verticalCenter: parent.verticalCenter
                            width: 25; height: 25; radius: Math.min(F.klein, 8)
                            opacity: e.modelData.zu ? .6 : 1
                            gradient: Gradient {
                                GradientStop { position: 0; color: Qt.lighter(kachel.ton, 1.18) }
                                GradientStop { position: 1; color: Qt.darker(kachel.ton, 1.1) }
                            }
                            scale: em.containsMouse ? 1.08 : 1
                            Behavior on scale { NumberAnimation { duration: F.dauer; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
                            Z { anchors.centerIn: parent; width: 15; height: 15; zeichen: e.modelData.zeichen; farbe: kachel.ton.hslLightness > .68 ? "#10262a" : "white"; strich: 2 }
                        }
                        T {
                            anchors { left: kachel.right; leftMargin: 12; right: parent.right; rightMargin: raus.visible ? 34 : 8 }
                            y: e.balken ? 7 : (parent.height - height) / 2
                            text: e.modelData.name; font.weight: e.an ? Font.DemiBold : Font.Normal
                        }
                        Rectangle {
                            visible: e.balken
                            x: 45; y: 31; width: parent.width - 45 - (raus.visible ? 36 : 12); height: 6; radius: 3
                            color: Qt.alpha(F.text, .14)
                            Rectangle {
                                width: Math.max(6, parent.width * (e.modelData.voll || 0)); height: 6; radius: 3
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0; color: e.modelData.voll > .9 ? "#f0872c" : Qt.lighter(F.akzent, 1.15) }
                                    GradientStop { position: 1; color: e.modelData.voll > .9 ? "#e5484d" : F.akzent }
                                }
                            }
                        }
                        MouseArea {
                            id: em
                            anchors.fill: parent; hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                            onClicked: m => {
                                const d = e.modelData;
                                if (m.button === Qt.RightButton) {
                                    if (d.zu) return;
                                    const p = mapToItem(null, m.x, m.y);
                                    s.menue.zeige([{ name: "Öffnen", zeichen: "ordner", fett: true, tu: () => s.fenster.oeffneEintrag(d, false) }, { name: "In neuem Reiter öffnen", zeichen: "neureiter", tu: () => s.fenster.oeffneEintrag(d, true) },
                                                   { name: "In neuem Fenster öffnen", zeichen: "fenster", tu: () => D.fensterFuer(d.uri) },
                                                   d.favorit ? { name: "Link umbenennen", zeichen: "umbenennen", tu: () => s.inhalt.nenneLink(d) } : null,
                                                   d.favorit ? { name: d.netz ? "Link entfernen" : "Kein Lieblingsordner mehr", zeichen: "stern", tu: () => D.favorit(d.uri, false) } : null,
                                                   d.netzdazu ? { name: "Netzlaufwerk hinzufügen …", zeichen: "plus", tu: () => s.inhalt.netzlaufwerk() } : null,
                                                   d.voll !== undefined ? { name: "Was füllt das Laufwerk?", zeichen: "kacheln", tu: () => D.fresser(d.uri) } : null,
                                                   d.windows ? { name: "Von Windows umziehen", zeichen: "runterladen", tu: () => D.umzug(d.uri) } : null,
                                                   d.raus ? { name: d.geheim ? "Schließen" : d.netz ? "Verbindung trennen" : "Auswerfen", zeichen: d.geheim ? "schloss" : "auswerfen", tu: () => D.wirfAus(d.uri) } : null], p.x, p.y);
                                } else {
                                    s.fenster.oeffneEintrag(d, m.button === Qt.MiddleButton);
                                }
                            }
                        }
                        Erklaerung { visible: em.containsMouse && !!e.modelData.netz; text: e.modelData.adresse || "" }
                        Erklaerung { visible: em.containsMouse && e.balken; text: e.modelData.frei || "" }
                        Taster { id: raus; visible: !!e.modelData.raus; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } hoehe: 26; zeichen: e.modelData.geheim ? "schloss" : "auswerfen"; hilfe: e.modelData.geheim ? "Geheimfach schließen" : e.modelData.netz ? "Verbindung trennen" : "Auswerfen"; onClicked: D.wirfAus(e.modelData.uri) }
                        DropArea {
                            id: ziel
                            anchors.fill: parent
                            onEntered: d => { if (!D.zugart(d.urls, e.modelData.uri, Qt.ControlModifier)) d.accepted = false; }
                            onDropped: d => { D.abgelegt(d.urls, e.modelData.uri, Qt.NoModifier); d.accept(Qt.CopyAction); }
                        }
                    }
                }
            }
        }
    }
}
