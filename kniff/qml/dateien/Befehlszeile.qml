import QtQuick
import QtQuick.Controls.Basic

// Befehle im gezeigten Ordner ausführen. %f und %F stehen für die Auswahl.
Rectangle {
    id: k
    property var blick
    property var verlauf: []
    property int stelle: -1
    signal fertig()
    readonly property bool an_: feld.activeFocus
    function an() { feld.forceActiveFocus(); }
    height: 168; radius: F.ecke
    color: F.dunkel ? Qt.darker(F.karte, 1.35) : Qt.darker(F.karte, 1.03); border.color: feld.activeFocus ? F.akzent : F.linie
    Connections {
        target: D
        function onAusgabe(t) { aus.text = (aus.text + t).slice(-60000); Qt.callLater(() => rolle.contentY = Math.max(0, rolle.contentHeight - rolle.height)); }
    }
    Flickable {
        id: rolle
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: zeile.top; margins: 12; bottomMargin: 4 }
        contentHeight: aus.height; clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Rollbalken {}
        TextEdit {
            id: aus
            width: rolle.width - 12; readOnly: true; selectByMouse: true; wrapMode: TextEdit.WrapAnywhere; textFormat: TextEdit.PlainText
            color: F.text; selectionColor: F.akzent; selectedTextColor: F.akzenttext; font.family: "monospace"; font.pixelSize: 12
        }
    }
    T { visible: !aus.text; x: 14; y: 12; width: parent.width - 28; wrapMode: Text.Wrap; color: F.neben; font.pixelSize: 12; text: "Befehle laufen in dem Ordner, der oben zu sehen ist. „cd“ wechselt ihn, %F steht für die Auswahl. Für Programme mit Rückfragen nimm das Terminal." }
    Row {
        id: zeile
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
        height: 32; spacing: 6
        T { id: wo; anchors.verticalCenter: parent.verticalCenter; leftPadding: 6; width: Math.min(implicitWidth, 180); elide: Text.ElideLeft; text: (k.blick ? k.blick.titel : "") + " $"; color: F.akzentwort; font.weight: Font.DemiBold; font.pixelSize: 12 }
        TextField {
            id: feld
            width: parent.width - wo.width - stop.width - 12; height: 32; verticalAlignment: TextInput.AlignVCenter
            color: F.text; selectionColor: F.akzent; selectedTextColor: F.akzenttext; placeholderTextColor: F.neben; font.family: "monospace"; font.pixelSize: 13
            placeholderText: "Befehl"; background: null
            Accessible.name: "Befehlszeile"
            onAccepted: { if (!text.trim() || D.befehlLaeuft) return; k.verlauf = k.verlauf.filter(x => x !== text).concat([text]).slice(-100); k.stelle = -1; const t = text; text = ""; D.befehl(k.blick, t); }
            Keys.onUpPressed: { if (!k.verlauf.length) return; k.stelle = k.stelle < 0 ? k.verlauf.length - 1 : Math.max(0, k.stelle - 1); text = k.verlauf[k.stelle]; }
            Keys.onDownPressed: { if (k.stelle < 0) return; k.stelle++; if (k.stelle >= k.verlauf.length) { k.stelle = -1; text = ""; } else text = k.verlauf[k.stelle]; }
            Keys.onEscapePressed: k.fertig()
            Keys.onPressed: e => { if (e.key === Qt.Key_C && e.modifiers === Qt.ControlModifier && !selectedText && D.befehlLaeuft) { D.stoppeBefehl(); e.accepted = true; } }
        }
        Taster { id: stop; hoehe: 30; zeichen: D.befehlLaeuft ? "pause" : "zu"; hilfe: D.befehlLaeuft ? "Befehl abbrechen (Strg+C)" : "Befehlszeile schließen"; onClicked: { if (D.befehlLaeuft) D.stoppeBefehl(); else { D.setze("befehlszeile", false); k.fertig(); } } }
    }
}
