import QtQuick
import ".."

// Eine nachgemachte E-Mail, Kurznachricht oder Trefferliste: Welche Stellen sind verdächtig? Nichts davon führt irgendwohin.
// Angaben in „mit.post“: art (mail, chat, seite), adresse, kopf, teile [{ form (absender, betreff, zeile, knopf, treffer), text, titel, marke, ort, faul, weil }].
Uebung {
    id: feld
    property int fehler: 0                      // Griffe an Stellen, die in Ordnung sind
    property var gefunden: []                   // Plätze der entdeckten Warnzeichen
    property var geprueft: []                   // Plätze der harmlosen Stellen, die schon angeklickt wurden
    property int zuletzt: -1
    readonly property var post: mit.post || ({ art: "mail", teile: [] })
    readonly property var teile: post.teile || []
    readonly property int aufgaben: teile.filter(t => t.faul).length
    readonly property bool seite: post.art === "seite"
    fertig: aufgaben > 0 && gefunden.length === aufgaben
    hinweis: fertig ? (fehler === 0 ? "Du hast alles gefunden, ohne danebenzugreifen!" : "Du hast alles gefunden.") : ""

    function nimm(i) {
        zuletzt = i;
        if (teile[i].faul) { if (!gefunden.includes(i)) gefunden = [...gefunden, i]; }
        else if (!geprueft.includes(i)) { geprueft = [...geprueft, i]; fehler++; }
    }

    Rollfeld {
        id: rolle
        anchors { top: parent.top; left: parent.left; right: parent.right; bottom: urteil.top; bottomMargin: 10 }
        contentHeight: papier.height
        Rectangle {
            id: papier
            width: rolle.width - 12
            height: innen.height + 28
            radius: 10
            color: "#ffffff"
            border.width: 1
            border.color: "#c9d1d8"

            // Damit niemand die Übung für echt hält
            Rectangle {
                id: schild
                anchors { right: parent.right; top: parent.top; margins: 10 }
                width: schildwort.implicitWidth + 22; height: schildwort.implicitHeight + 8; radius: height / 2
                color: "#fff1c9"
                border.width: 1
                border.color: "#d9a514"
                Satz { id: schildwort; anchors.centerIn: parent; px: 13; font.weight: Font.Bold; color: "#6b4c00"; wrapMode: Text.NoWrap; text: "Übung, nicht echt" }
            }

            Column {
                id: innen
                x: 16; y: 14
                width: parent.width - 32
                spacing: feld.seite ? 12 : 6

                // Kopfzeile: Adresse der nachgemachten Seite oder Art der Nachricht
                Row {
                    width: parent.width - schild.width - 12
                    height: Math.max(schild.height, kopfwort.implicitHeight)
                    spacing: 8
                    Bild { anchors.verticalCenter: parent.verticalCenter; width: 22; height: 22; zeichen: feld.seite ? "lupe" : feld.post.art === "chat" ? "blase" : "brief"; farbe: "#48555f" }
                    Satz { id: kopfwort; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 30; px: 16; color: "#48555f"; elide: Text.ElideRight; wrapMode: Text.NoWrap
                           text: feld.post.kopf ? feld.post.kopf : feld.seite ? (feld.post.adresse || "") : feld.post.art === "chat" ? "Neue Nachricht" : "Neue E-Mail" }
                }
                Rectangle { width: parent.width; height: 1; color: "#d8dee3" }

                Repeater {
                    id: stellen
                    model: feld.teile
                    Rectangle {
                        id: stelle
                        required property var modelData
                        required property int index
                        readonly property bool entdeckt: feld.gefunden.includes(index)
                        readonly property bool harmlos: feld.geprueft.includes(index)
                        readonly property bool knopf: modelData.form === "knopf"
                        readonly property bool treffer: modelData.form === "treffer"
                        width: parent.width
                        height: worte.height + (knopf ? 16 : 12)
                        radius: 8
                        color: entdeckt ? "#ffe2bf" : harmlos ? "#e6f3ea" : maus.containsMouse ? "#eef3f7" : "transparent"
                        border.width: activeFocus ? 3 : entdeckt ? 2 : 0
                        border.color: activeFocus ? "#2a5fb0" : "#e0801a"
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: (modelData.marke ? modelData.marke + " " : "") + (modelData.titel ? modelData.titel + ". " : "") + (modelData.text || "") + (modelData.ort ? ". Adresse: " + modelData.ort : "") + (entdeckt ? ". Warnzeichen gefunden" : harmlos ? ". In Ordnung" : "")
                        Accessible.onPressAction: feld.nimm(index)
                        Keys.onReturnPressed: feld.nimm(index)
                        Keys.onEnterPressed: feld.nimm(index)
                        Keys.onSpacePressed: feld.nimm(index)
                        Keys.onDownPressed: nextItemInFocusChain(true).forceActiveFocus()
                        Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus()
                        Column {
                            id: worte
                            x: 10; anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 52
                            spacing: 2
                            Satz { visible: !!stelle.modelData.marke; px: 13; font.weight: Font.Bold; color: "#8a5a00"; text: stelle.modelData.marke || "" }
                            Satz { visible: stelle.treffer; width: parent.width; px: 19; color: "#1a4fb4"; font.underline: true; text: stelle.modelData.titel || "" }
                            Satz { visible: stelle.treffer; width: parent.width; px: 14; color: "#2e7d4f"; font.family: "monospace"; wrapMode: Text.WrapAnywhere; text: stelle.modelData.ort || "" }
                            // Ein Knopf, wie er in Nachrichten steht; darunter die Adresse, zu der er führen würde
                            Rectangle {
                                visible: stelle.knopf
                                width: knopfwort.implicitWidth + 36; height: knopfwort.implicitHeight + 18; radius: 8
                                color: "#d8452f"
                                Satz { id: knopfwort; anchors.centerIn: parent; px: 17; font.weight: Font.Bold; color: "#ffffff"; wrapMode: Text.NoWrap; text: stelle.knopf ? stelle.modelData.text : "" }
                            }
                            Satz { visible: stelle.knopf; width: parent.width; px: 14; color: "#48555f"; font.family: "monospace"; wrapMode: Text.WrapAnywhere; text: stelle.knopf ? "Führt zu: " + (stelle.modelData.ort || "") : "" }
                            Satz {
                                visible: !stelle.knopf && !!stelle.modelData.text
                                width: parent.width
                                px: stelle.treffer ? 16 : 18
                                color: stelle.treffer ? "#4a5760" : "#1c252c"
                                font.weight: stelle.modelData.form === "betreff" ? Font.Bold : Font.Normal
                                font.family: stelle.modelData.form === "absender" && feld.post.art === "mail" ? "monospace" : Thema.schriftart
                                wrapMode: stelle.modelData.form === "absender" ? Text.WrapAnywhere : Text.WordWrap
                                text: stelle.knopf ? "" : (stelle.modelData.text || "")
                            }
                        }
                        Rectangle {
                            visible: stelle.entdeckt || stelle.harmlos
                            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                            width: 28; height: 28; radius: 14
                            color: stelle.entdeckt ? "#e0801a" : "#4aa96c"
                            Bild { anchors.centerIn: parent; width: 17; height: 17; zeichen: stelle.entdeckt ? "auge" : "haken"; farbe: "#ffffff"; strich: 2.2 }
                        }
                        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { stelle.forceActiveFocus(); feld.nimm(stelle.index); } }
                    }
                }
            }
        }
    }

    Timer { interval: 80; running: true; onTriggered: if (stellen.count && stellen.itemAt(0)) stellen.itemAt(0).forceActiveFocus() }
    Mehrunten { ziel: rolle }

    // Was zur zuletzt angeklickten Stelle zu sagen ist, und wie viele noch fehlen
    Flaeche {
        id: urteil
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: Math.max(zeilen.height + 24, 76)
        readonly property var t: feld.zuletzt >= 0 ? feld.teile[feld.zuletzt] : null
        color: !t ? Qt.alpha(Thema.text, .055) : Qt.alpha(t.faul ? "#f2a134" : "#4aa96c", .22)
        Accessible.role: Accessible.StaticText
        Accessible.name: zahl.text + ". " + grund.text
        Column {
            id: zeilen
            x: 18; anchors.verticalCenter: parent.verticalCenter
            width: parent.width - 36
            spacing: 3
            Satz { id: zahl; px: 16; font.weight: Font.Bold; text: feld.gefunden.length + " von " + feld.aufgaben + " gefunden" }
            Satz { id: grund; width: parent.width; px: 17; text: urteil.t ? urteil.t.weil : "Klick auf eine Stelle. Dann steht hier, ob sie verdächtig ist und warum." }
        }
    }
}
