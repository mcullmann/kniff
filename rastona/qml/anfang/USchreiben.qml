import QtQuick
import QtQuick.Controls.Basic
import ".."

// Etwas abtippen. Die nächste Taste leuchtet auf der gezeichneten Tastatur.
Uebung {
    id: feld
    readonly property string ziel: mit.wort || ""
    readonly property var brauche: mit.tasten || []
    readonly property string text: eingabe.text
    // So weit stimmt es schon
    readonly property int gut: { let n = 0; while (n < text.length && n < ziel.length && text[n] === ziel[n]) n++; return n; }
    readonly property string naechste: ziel[gut] || ""
    readonly property bool zuviel: text.length > gut
    readonly property bool gross: naechste !== naechste.toLowerCase()
    readonly property var leuchten: zuviel ? ["Rück"] : fertig || naechste === "" ? [] : naechste === " " ? ["Leertaste"] : naechste === "\n" ? ["Eingabe"]
        : naechste === "@" ? "AltGr Q".split(" ") : (gross ? ["Umschalt"] : []).concat([brett.aufschrift(naechste)])
    onTextChanged: if (text === ziel) fertig = true
    hinweis: fertig ? "" : !eingabe.activeFocus ? "Klick in das helle Feld, dann kannst du schreiben." : zuviel && !mit.vorher ? "Da ist ein falscher Buchstabe. Lösch ihn mit der Rücktaste, sie leuchtet auf dem Bild." : "Auf dem Bild leuchtet die Taste, die als Nächstes dran ist."
    Component.onCompleted: { eingabe.text = mit.vorher || ""; eingabe.cursorPosition = eingabe.text.length; eingabe.forceActiveFocus(); }
    readonly property bool flach: height < 330
    Row {
        id: oben
        width: parent.width
        height: feld.ziel.includes("\n") ? 92 : 66
        spacing: 16
        Flaeche {
            width: (parent.width - 16) / 2; height: parent.height
            Satz { x: 18; anchors.verticalCenter: parent.verticalCenter; text: "Schreib:"; px: 16; color: Thema.neben }
            Satz { x: 110; anchors.verticalCenter: parent.verticalCenter; text: feld.ziel; px: 27; font.weight: Font.Bold; font.letterSpacing: 1 }
        }
        TextArea {
            id: eingabe
            width: (parent.width - 16) / 2; height: parent.height
            Accessible.name: "Hier schreiben"
            color: feld.zuviel && !feld.mit.vorher ? "#d8452b" : Thema.text
            font.family: Thema.schriftart
            font.pixelSize: Math.round(27 * (Anfang.gross ? 1.25 : 1))
            verticalAlignment: Text.AlignVCenter
            leftPadding: 16
            readOnly: feld.fertig
            wrapMode: TextArea.NoWrap
            textFormat: TextEdit.PlainText
            inputMethodHints: Qt.ImhNoPredictiveText
            Keys.onTabPressed: e => e.accepted = false
            background: Rectangle { radius: Math.max(8, Thema.ecke); color: Thema.feld; border.width: eingabe.activeFocus ? 3 : 1; border.color: feld.fertig ? "#4aa96c" : eingabe.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .4) }
        }
    }
    Tastenbild {
        id: brett
        anchors { top: oben.bottom; topMargin: 16 }
        width: parent.width
        height: Math.min(implicitHeight, feld.height - oben.height - 16)
        einheit: Math.max(16, Math.min((width - 24) / 15.2, (feld.height - oben.height - 44) / 5, 44))
        an: feld.leuchten
    }
}
