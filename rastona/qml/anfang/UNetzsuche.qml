import QtQuick
import ".."

// Ein gezeichneter Browser mit drei Seiten. Er lädt nichts aus dem Netz.
Uebung {
    id: feld
    property string seite: "start"      // start, treffer, rezept
    property int stand: 0
    property string gesucht: ""
    fertig: stand === 4
    readonly property var satz_: ["Klick in das Suchfeld und schreib, was du suchst, zum Beispiel: Apfelkuchen", "Drück die Eingabetaste oder klick auf „Suchen“.", "Klick auf einen Link. Links sind hier blau und unterstrichen.", "Der Pfeil oben links bringt dich zurück. Klick ihn an.", "So geht es im echten Internet auch."]
    Satz { id: auftrag; width: parent.width; text: feld.satz_[feld.stand]; px: 18; font.weight: Font.Bold; color: Thema.akzent }
    Rectangle {
        anchors { top: auftrag.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: parent.bottom }
        radius: 10
        color: "#ffffff"
        clip: true
        Rectangle {
            id: kopf
            width: parent.width; height: 48; radius: 10
            color: "#dfe5ea"
            Rectangle {
                id: zurueck
                x: 8; y: 6; width: 44; height: 36; radius: 8
                readonly property bool geht: feld.seite !== "start"
                color: geht && rueck.containsMouse ? "#b9c6d1" : feld.stand === 3 ? "#ffd2b5" : "transparent"
                Bild { anchors.centerIn: parent; width: 24; height: 24; zeichen: "zurueck"; farbe: zurueck.geht ? "#22303a" : "#a6b0b8"; strich: 2.2 }
                MouseArea { id: rueck; anchors.fill: parent; hoverEnabled: true; enabled: zurueck.geht; Accessible.role: Accessible.Button; Accessible.name: "Zurück"
                            onClicked: { if (feld.seite === "rezept") { feld.seite = "treffer"; if (feld.stand === 3) feld.stand = 4; } else feld.seite = "start"; } }
            }
            Rectangle {
                x: 62; y: 7; width: parent.width - 74; height: 34; radius: 17
                color: "#ffffff"
                Satz { x: 16; width: parent.width - 32; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; wrapMode: Text.NoWrap; color: "#48555f"; px: 15; text: ({ start: "suche.beispiel", treffer: "suche.beispiel/" + feld.gesucht, rezept: "kochbuch.beispiel" })[feld.seite] }
            }
        }
        Item {
            id: innen
            anchors { top: kopf.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; margins: 18 }
            Column {
                visible: feld.seite === "start"
                anchors.centerIn: parent
                width: Math.min(parent.width, 560)
                spacing: 14
                Satz { anchors.horizontalCenter: parent.horizontalCenter; text: "Suche"; px: 32; font.weight: Font.Bold; color: "#2a5fb0" }
                Row {
                    width: parent.width
                    spacing: 10
                    Rectangle {
                        width: parent.width - suchen.width - 10; height: 48; radius: 8
                        color: "#ffffff"
                        border.width: wort.activeFocus ? 3 : 1
                        border.color: wort.activeFocus ? "#2a5fb0" : "#8b98a3"
                        TextInput {
                            id: wort
                            anchors { fill: parent; leftMargin: 14; rightMargin: 14 }
                            verticalAlignment: TextInput.AlignVCenter
                            clip: true
                            maximumLength: 40
                            color: "#1c252c"
                            selectByMouse: true
                            font.family: Thema.schriftart
                            font.pixelSize: 20
                            Accessible.name: "Suchfeld"
                            onTextChanged: if (feld.stand < 2) feld.stand = text.trim() ? 1 : 0
                            onAccepted: innen.suche()
                        }
                    }
                    Rectangle {
                        id: suchen
                        width: suchwort.implicitWidth + 32; height: 48; radius: 8
                        color: suchmaus.containsMouse ? "#3c74c8" : "#2a5fb0"
                        Satz { id: suchwort; anchors.centerIn: parent; text: "Suchen"; color: "#ffffff"; wrapMode: Text.NoWrap }
                        MouseArea { id: suchmaus; anchors.fill: parent; hoverEnabled: true; Accessible.role: Accessible.Button; Accessible.name: "Suchen"; onClicked: innen.suche() }
                    }
                }
            }
            function suche() {
                if (!wort.text.trim()) { wort.forceActiveFocus(); return; }
                feld.gesucht = wort.text.trim();
                feld.seite = "treffer";
                feld.stand = Math.max(feld.stand, 2);
            }
            Column {
                visible: feld.seite === "treffer"
                width: parent.width
                spacing: 10
                Repeater {
                    model: [{ name: "Alles über „" + feld.gesucht + "“", text: "Gut erklärt, mit Bildern", werbung: false }, { name: "„" + feld.gesucht + "“ günstig kaufen", text: "Das ist Werbung. Sie steht oft mit dabei.", werbung: true }]
                    Column {
                        id: treffer
                        required property var modelData
                        width: parent.width
                        spacing: 1
                        Satz { visible: treffer.modelData.werbung; text: "Anzeige:"; px: 13; color: "#8a5a00"; font.weight: Font.Bold }
                        Satz {
                            width: Math.min(implicitWidth, parent.width)
                            text: treffer.modelData.name; px: 20; color: "#1a4fb4"; font.underline: true; wrapMode: Text.NoWrap; elide: Text.ElideRight
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; Accessible.role: Accessible.Link; Accessible.name: treffer.modelData.name; onClicked: { feld.seite = "rezept"; feld.stand = Math.max(feld.stand, 3); } }
                        }
                        Satz { text: treffer.modelData.text; px: 15; color: "#4a5760" }
                    }
                }
            }
            Column {
                visible: feld.seite === "rezept"
                width: parent.width
                spacing: 8
                Satz { width: parent.width; text: feld.gesucht; px: 26; font.weight: Font.Bold; color: "#1c252c"; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                Satz { width: parent.width; px: 17; color: "#35424b"; text: "Du hast auf einen Link geklickt und bist jetzt auf einer anderen Webseite. Oben steht ihre Adresse." }
            }
        }
    }
}
