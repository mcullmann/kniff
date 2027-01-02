import QtQuick
import QtQuick.Controls.Basic
import ".."

// Einmal schreiben, dreimal einfügen.
Uebung {
    id: feld
    readonly property string wort: mit.wort || ""
    readonly property int voll: (a.text === wort) + (b.text === wort) + (c.text === wort)
    property bool kopiert: false
    fertig: voll === 3
    hinweis: fertig ? "" : !quelle.selectedText && !kopiert ? "Klick doppelt auf den Gruß oder zieh mit der Maus darüber, bis alles eine Farbe hat." : !kopiert ? "Jetzt „Strg“ festhalten und C drücken." : "Klick in ein leeres Feld, halte „Strg“ fest und drück V."
    Component.onCompleted: quelle.forceActiveFocus()
    Flaeche {
        id: links
        width: parent.width; height: 100
        Satz { x: 22; anchors.verticalCenter: parent.verticalCenter; width: 200; px: 18; color: Thema.neben; text: "Diesen Gruß brauchst du dreimal:" }
        TextField {
            id: quelle
            x: 240; anchors.verticalCenter: parent.verticalCenter
            width: Math.min(parent.width - x - 20, 420); height: 60
            readOnly: true
            selectByMouse: true
            persistentSelection: true
            text: feld.wort
            color: "#20242c"
            selectionColor: "#2f6fd0"; selectedTextColor: "#ffffff"
            font.family: Thema.schriftart
            font.pixelSize: Math.round(26 * (Anfang.gross ? 1.25 : 1))
            leftPadding: 16
            Accessible.name: "Gruß zum Kopieren"
            background: Rectangle { radius: 8; color: "#fffefa"; border.width: quelle.activeFocus ? 3 : 1; border.color: quelle.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3) }
            // Doppelklick nimmt sonst nur ein Wort. Hier ist der ganze Gruß gemeint.
            onSelectedTextChanged: if (activeFocus && selectedText !== "" && selectedText !== text) alles.restart()
            Timer { id: alles; interval: 400; onTriggered: if (ziehen.active) restart(); else if (quelle.selectedText !== "") quelle.selectAll() }
            PointHandler { id: ziehen }
            Keys.onPressed: e => { if (e.matches(StandardKey.Copy) && selectedText.trim() !== "") { selectAll(); copy(); feld.kopiert = true; e.accepted = true; } }
        }
    }
    component Karte: Flaeche {
        id: k
        property alias text: rein.text
        property string an: ""
        width: (feld.width - 28) / 3
        height: Math.min(190, feld.height - 116)
        color: text === feld.wort ? Qt.alpha("#4aa96c", .22) : Qt.alpha(Thema.text, .055)
        Bild { x: 18; y: 16; width: 34; height: 34; zeichen: k.text === feld.wort ? "haken" : "brief"; farbe: k.text === feld.wort ? "#4aa96c" : Thema.akzent }
        Satz { x: 64; y: 20; width: parent.width - 76; px: 19; font.weight: Font.Bold; elide: Text.ElideRight; wrapMode: Text.NoWrap; text: k.an }
        Eingabe { id: rein; x: 16; y: 70; width: parent.width - 32; height: 56; font.pixelSize: 20; readOnly: text === feld.wort; Accessible.name: k.an }
    }
    Row {
        anchors { top: links.bottom; topMargin: 16 }
        spacing: 12
        Karte { id: a; an: "Karte für Oma" }
        Karte { id: b; an: "Karte für Papa" }
        Karte { id: c; an: "Karte für Mia" }
    }
}
