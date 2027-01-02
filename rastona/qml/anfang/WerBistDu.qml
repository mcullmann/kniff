import QtQuick
import QtQuick.Layouts
import ".."

// Mehrere lernen an einem Rechner: Jeder sucht sein Tier und seinen Namen. Ein Passwort braucht es nicht, hier steht nur der Lernstand.
Rollfeld {
    id: feld
    signal lehrkraft()
    property bool neu: false
    property string tier: ""
    readonly property var liste: JSON.parse(Schule.liste)
    function beginne() { neu = false; name.text = ""; tier = Schule.tiere[Math.floor(Math.random() * Schule.tiere.length)]; }
    function waehle() { if (liste.length && felder.itemAt(0)) felder.itemAt(0).forceActiveFocus(); else neuer.forceActiveFocus(); }
    onListeChanged: Qt.callLater(nachgelesen)      // die Klasse liest ein eigener Faden, sie kommt erst nach dem Öffnen
    function nachgelesen() { if (visible && !neu) waehle(); }
    function los() { if (name.text.trim()) Schule.neu(name.text, tier); }
    Column {
        width: feld.width - 12
        spacing: 16
        Satz { width: parent.width; px: 28; font.weight: Font.Bold; text: feld.neu ? "Schön, dass du da bist!" : "Wer lernt heute?" }
        Satz { width: parent.width; px: 18; color: Thema.neben; text: feld.neu ? "Such dir ein Tier aus und schreib deinen Vornamen." : feld.liste.length ? "Klick auf dein Bild. Bist du zum ersten Mal hier, klick auf „Ich bin neu“." : "Klick auf „Ich bin neu“ und such dir ein Tier aus." }
        Satz { visible: Schule.fehler !== ""; width: parent.width; px: 17; font.weight: Font.Bold; color: "#d8452b"; text: Schule.fehler }

        Grid {
            id: gitter
            visible: !feld.neu
            width: parent.width
            columns: Math.max(2, Math.floor(width / (Anfang.gross ? 190 : 156)))
            spacing: 12
            Repeater {
                id: felder
                model: feld.neu ? [] : feld.liste
                Tierfeld {
                    required property var modelData
                    width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                    tier: modelData.tier
                    name: modelData.name
                    onNimm: Schule.waehle(modelData.id)
                }
            }
            Tierfeld {
                id: neuer
                width: (gitter.width - (gitter.columns - 1) * 12) / gitter.columns
                name: "Ich bin neu"
                betont: true
                onNimm: { feld.beginne(); feld.neu = true; name.forceActiveFocus(); }
            }
        }

        Column {
            visible: feld.neu
            width: parent.width
            spacing: 16
            Flow {
                width: parent.width
                spacing: 10
                Repeater {
                    model: Schule.tiere
                    Rectangle {
                        id: t
                        required property string modelData
                        readonly property bool an: feld.tier === modelData
                        width: 92; height: 92; radius: 46
                        color: an ? Thema.akzent : "transparent"
                        border.width: activeFocus ? 3 : 0; border.color: Thema.text
                        scale: m.containsMouse ? 1.08 : 1
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.checked: an
                        Accessible.name: ({ fuchs: "Fuchs", hase: "Hase", baer: "Bär", katze: "Katze", hund: "Hund", eule: "Eule", frosch: "Frosch", panda: "Panda", maus: "Maus", loewe: "Löwe", pinguin: "Pinguin", schwein: "Schwein" })[modelData]
                        Keys.onSpacePressed: feld.tier = modelData
                        Keys.onReturnPressed: feld.tier = modelData
                        Tierbild { anchors.centerIn: parent; width: 80; tier: t.modelData }
                        Rectangle {     // Haken am gewählten Tier
                            visible: t.an
                            anchors { right: parent.right; bottom: parent.bottom }
                            width: 30; height: 30; radius: 15
                            color: Thema.akzent; border.width: 2; border.color: Thema.grund
                            Bild { anchors.centerIn: parent; width: 18; height: 18; zeichen: "haken"; farbe: Thema.akzenttext; strich: 2 }
                        }
                        MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: feld.tier = t.modelData }
                    }
                }
            }
            Row {
                spacing: 12
                Eingabe {
                    id: name
                    width: 320; height: 54
                    font.pixelSize: 20
                    maximumLength: 24
                    placeholderText: "Dein Vorname"
                    Accessible.name: "Dein Vorname"
                    onAccepted: feld.los()
                }
                Taster { betont: true; enabled: name.text.trim() !== ""; opacity: enabled ? 1 : .5; bild: "vor"; text: "Los geht es"; onClicked: feld.los() }
                Taster { text: "Zurück"; onClicked: { feld.neu = false; feld.waehle(); } }
            }
            Satz { width: parent.width; px: 15; color: Thema.neben; text: "Nur der Vorname, sonst nichts. Er bleibt in eurer Klasse und geht nicht ins Internet." }
        }
        Taster { visible: !feld.neu; bild: "person"; px: 15; padding: 8; text: "Für Lehrkräfte"; onClicked: feld.lehrkraft() }
    }
}
