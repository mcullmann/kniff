import QtQuick
import ".."

// Eine nachgemachte Seite zum Herunterladen: erst ein aufspringendes Fenster, dann zwei Werbeknöpfe und der echte, unscheinbare Knopf.
// Geladen wird nichts, die Seite gibt es nicht.
Uebung {
    id: feld
    property int fehler: 0
    readonly property int aufgaben: 2
    property int stand: 0                   // 0 Fenster liegt über der Seite, 1 Seite frei, 2 echten Knopf gefunden
    property string sagt: ""
    property bool gut: false
    property var verbrannt: []              // Werbeknöpfe, die schon angeklickt wurden
    fertig: stand === 2
    hinweis: fertig ? (fehler === 0 ? "Du bist auf keine Falle hereingefallen!" : "Im echten Internet lädst du nur zusammen mit einem Erwachsenen.") : ""
    readonly property var auftrag: ["Zuerst muss das Fenster weg. Such das kleine Kreuz.", "Jetzt such den echten Knopf für „Pinselfix“. Lies genau, was auf den Knöpfen steht.", "Das war der echte Knopf. Geladen wurde nichts, das hier ist nur eine Übung."]

    function melde(text, ok) { sagt = text; gut = ok; if (!ok) fehler++; }
    function falle(wer, text) { if (!verbrannt.includes(wer)) verbrannt = [...verbrannt, wer]; melde(text, false); }
    Timer { interval: 120; running: true; onTriggered: kreuz.forceActiveFocus() }

    Satz { id: oben; width: parent.width; px: 18; font.weight: Font.Bold; color: Thema.akzent; text: feld.auftrag[feld.stand] }

    Rectangle {
        id: browser
        anchors { top: oben.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: urteil.top; bottomMargin: 10 }
        radius: 10
        color: "#ffffff"
        clip: true
        Rectangle {
            id: kopf
            width: parent.width; height: 44; radius: 10
            color: "#dfe5ea"
            Rectangle {
                x: 12; y: 6; width: parent.width - schild.width - 34; height: 32; radius: 16
                color: "#ffffff"
                Bild { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: "schloss"; farbe: "#48555f" }
                Satz { x: 36; width: parent.width - 48; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; wrapMode: Text.NoWrap; color: "#48555f"; px: 15; font.family: "monospace"; text: "pinselfix.beispiel/laden" }
            }
            Rectangle {
                id: schild
                anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                width: schildwort.implicitWidth + 22; height: schildwort.implicitHeight + 8; radius: height / 2
                color: "#fff1c9"
                border.width: 1
                border.color: "#d9a514"
                Satz { id: schildwort; anchors.centerIn: parent; px: 13; font.weight: Font.Bold; color: "#6b4c00"; wrapMode: Text.NoWrap; text: "Übung, nicht echt" }
            }
        }

        Rollfeld {
            id: rolle
            anchors { top: kopf.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; margins: 14 }
            enabled: feld.stand > 0
            Column {
                width: rolle.width - 12
                spacing: 12
                Row {
                    spacing: 12
                    Rectangle { width: 52; height: 52; radius: 12; color: "#e8f0fb"; Bild { anchors.centerIn: parent; width: 32; height: 32; zeichen: "pinsel"; farbe: "#2a5fb0" } }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Satz { px: 24; font.weight: Font.Bold; color: "#1c252c"; text: "Pinselfix" }
                        Satz { px: 15; color: "#4a5760"; text: "Das Malprogramm für Kinder" }
                    }
                }

                // Werbung, die wie der Knopf zum Laden aussieht
                Flow {
                    width: parent.width
                    spacing: 14
                    Werbeknopf { kennung: "gruen"; farbe: "#2e9e4f"; text: "DOWNLOAD STARTEN"; unten: "schnell-lader.beispiel"
                                 warum: "Das war Werbung. Darüber steht klein „Anzeige“, und die Adresse gehört nicht zu Pinselfix." }
                    Werbeknopf { kennung: "blau"; farbe: "#2a6fd6"; text: "Jetzt gratis spielen ▶"; unten: "spiele-gratis.beispiel"
                                 warum: "Auch das war Werbung. Sie hat mit dem Malprogramm nichts zu tun." }
                }

                // Der echte Knopf: ruhig, mit Namen, Fassung und Größe der Datei
                Rectangle {
                    id: echt
                    width: Math.min(parent.width, echtwort.implicitWidth + 80)
                    height: echtwort.height + 22
                    radius: 8
                    color: feld.stand === 2 ? "#e6f3ea" : echtmaus.containsMouse ? "#eef3f7" : "#f6f8fa"
                    border.width: activeFocus ? 3 : 1
                    border.color: activeFocus ? "#2a5fb0" : feld.stand === 2 ? "#4aa96c" : "#b7c2cb"
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Pinselfix 3.2 herunterladen, 12 MB, von pinselfix.beispiel"
                    function nimm() { if (feld.stand !== 1) return; feld.stand = 2; feld.melde("Richtig! Hier stehen der Name des Programms, die Fassung und die Größe. Und die Adresse passt zur Seite.", true); }
                    Accessible.onPressAction: nimm()
                    Keys.onReturnPressed: nimm()
                    Keys.onEnterPressed: nimm()
                    Keys.onSpacePressed: nimm()
                    Bild { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; zeichen: feld.stand === 2 ? "haken" : "runterladen"; farbe: feld.stand === 2 ? "#2e7d4f" : "#2a5fb0" }
                    Column {
                        id: echtwort
                        x: 50; anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, echt.parent.width - 80)
                        Satz { px: 17; color: "#1a4fb4"; font.underline: true; text: "Pinselfix 3.2 herunterladen (12 MB)" }
                        Satz { px: 13; color: "#4a5760"; font.family: "monospace"; text: "pinselfix.beispiel/pinselfix-3.2" }
                    }
                    MouseArea { id: echtmaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { echt.forceActiveFocus(); echt.nimm(); } }
                }
            }
        }
        Mehrunten { ziel: rolle; visible: feld.stand > 0 && ziel.contentItem.contentY < unten - 12 }
    }
    Timer { id: werbung; interval: 80; onTriggered: echt.forceActiveFocus() }

    component Werbeknopf: Column {
        id: w
        property string kennung: ""
        property color farbe: "#2e9e4f"
        property string text: ""
        property string unten: ""
        property string warum: ""
        readonly property bool aus: feld.verbrannt.includes(kennung)
        spacing: 2
        Satz { px: 11; color: "#7a8792"; text: "Anzeige:" }
        Rectangle {
            id: wk
            width: wwort.implicitWidth + 56; height: wwort.implicitHeight + 22; radius: 10
            color: w.aus ? "#c5ccd2" : wmaus.containsMouse ? Qt.lighter(w.farbe, 1.15) : w.farbe
            border.width: activeFocus ? 3 : 0
            border.color: "#1c252c"
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: "Anzeige: " + w.text + ", führt zu " + w.unten
            function nimm() { if (feld.stand === 1) feld.falle(w.kennung, w.warum); }
            Accessible.onPressAction: nimm()
            Keys.onReturnPressed: nimm()
            Keys.onEnterPressed: nimm()
            Keys.onSpacePressed: nimm()
            SequentialAnimation on scale {
                running: feld.stand === 1 && !w.aus && Thema.dauer > 0
                loops: Animation.Infinite
                NumberAnimation { to: 1.04; duration: 600 }
                NumberAnimation { to: 1; duration: 600 }
            }
            Satz { id: wwort; anchors.centerIn: parent; px: 20; font.weight: Font.Bold; color: "#ffffff"; wrapMode: Text.NoWrap; text: w.text }
            MouseArea { id: wmaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { wk.forceActiveFocus(); wk.nimm(); } }
        }
        Satz { px: 12; color: "#7a8792"; font.family: "monospace"; text: w.unten }
    }

    Flaeche {
        id: urteil
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: Math.max(grund.height + 24, 60)
        color: feld.sagt === "" ? Qt.alpha(Thema.text, .055) : Qt.alpha(feld.gut ? "#4aa96c" : "#f2a134", .22)
        Accessible.role: Accessible.StaticText
        Accessible.name: grund.text
        Satz { id: grund; x: 18; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 36; px: 17; text: feld.sagt === "" ? "Hier steht gleich, was du gefunden hast." : feld.sagt }
    }

    // Das aufspringende Fenster
    Rectangle {
        anchors { left: browser.left; right: browser.right; top: browser.top; topMargin: kopf.height; bottom: parent.bottom }
        radius: 10
        visible: feld.stand === 0
        color: Qt.rgba(0, 0, 0, .45)
        MouseArea { anchors.fill: parent; hoverEnabled: true }      // nichts dahinter anklickbar
        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width - 40, 440)
            height: gewinn.height + 32
            radius: 12
            color: "#fff7d6"
            border.width: 3
            border.color: "#e0a400"
            Rectangle {
                id: kreuz
                z: 2
                anchors { right: parent.right; top: parent.top; margins: 8 }
                width: 30; height: 30; radius: 6
                color: kreuzmaus.containsMouse ? "#ecd9a0" : "transparent"
                border.width: activeFocus ? 3 : 0
                border.color: "#2a5fb0"
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Fenster schließen"
                function nimm() { if (feld.stand !== 0) return; feld.stand = 1; feld.melde("Gut! Das kleine Kreuz schließt solche Fenster. Auch die Esc-Taste hilft oft.", true); werbung.restart(); }
                Accessible.onPressAction: nimm()
                Keys.onReturnPressed: nimm()
                Keys.onEnterPressed: nimm()
                Keys.onSpacePressed: nimm()
                Keys.onEscapePressed: nimm()
                Bild { anchors.centerIn: parent; width: 16; height: 16; zeichen: "zu"; farbe: "#8a6a1a"; strich: 2 }
                MouseArea { id: kreuzmaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: kreuz.nimm() }
            }
            Column {
                id: gewinn
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 6
                Bild { anchors.horizontalCenter: parent.horizontalCenter; width: 34; height: 34; zeichen: "sternvoll"; farbe: "#e0a400" }
                Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 22; font.weight: Font.Bold; color: "#5a3d00"; text: "GLÜCKWUNSCH!!!" }
                Satz { width: parent.width; horizontalAlignment: Text.AlignHCenter; px: 16; color: "#5a3d00"; text: "Du hast ein Handy gewonnen! Nur noch 60 Sekunden!" }
                Rectangle {
                    id: preis
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: preiswort.implicitWidth + 44; height: preiswort.implicitHeight + 22; radius: 10
                    color: preismaus.containsMouse ? "#e8563f" : "#d8452f"
                    border.width: activeFocus ? 3 : 0
                    border.color: "#1c252c"
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Preis abholen"
                    readonly property string warum: "Das war die Falle. Wo du nicht mitgespielt hast, gewinnst du nichts. Such das kleine Kreuz."
                    Accessible.onPressAction: feld.falle("preis", preis.warum)
                    Keys.onReturnPressed: feld.falle("preis", preis.warum)
                    Keys.onEnterPressed: feld.falle("preis", preis.warum)
                    Keys.onSpacePressed: feld.falle("preis", preis.warum)
                    Keys.onEscapePressed: kreuz.nimm()
                    Satz { id: preiswort; anchors.centerIn: parent; px: 20; font.weight: Font.Bold; color: "#ffffff"; wrapMode: Text.NoWrap; text: "PREIS ABHOLEN" }
                    MouseArea { id: preismaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: feld.falle("preis", preis.warum) }
                }
            }
        }
    }
}
