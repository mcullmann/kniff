import QtQuick
import QtQuick.Controls.Basic

// Zeigt den Weg als anklickbare Ordner oder als Text zum Bearbeiten. Was gilt, merkt sich der Schalter daneben.
Rectangle {
    id: p
    property var blick
    property bool kurz: false           // nur für diesmal tippen (Strg+L)
    readonly property bool text: kurz || D.werte.pfadzeile
    readonly property bool tippt: feld.activeFocus
    signal fertig()
    signal meldung(string t)
    // Ein Klick auf den Stern merkt sich den geöffneten Ort als Link in der Seitenleiste, auch eine Freigabe im Netz.
    readonly property bool merkbar: !!blick && !/^(rastona|trash|network):/.test(blick.uri)
    readonly property bool gemerkt: merkbar && D.werte.favoriten !== undefined && D.gemerkt(blick.uri)
    function tippe() { kurz = !D.werte.pfadzeile; feld.forceActiveFocus(); feld.selectAll(); }
    function ende() { kurz = false; vorschlaege.close(); feld.text = blick ? blick.pfad : ""; fertig(); }

    height: 36
    radius: F.klein + 2
    color: F.karte
    border.width: feld.activeFocus ? 2 : 1
    border.color: feld.activeFocus ? F.akzent : F.linie
    onBlickChanged: feld.text = blick ? blick.pfad : ""
    Connections { target: p.blick; function onOrtGeaendert() { feld.text = p.blick.pfad; p.kurz = false; } }

    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: p.tippe() }
    Flickable {
        id: rolle
        visible: !p.text
        anchors { fill: parent; margins: 4; rightMargin: stern.visible ? 36 : 3 }
        clip: true
        interactive: false
        contentWidth: krumen.width
        contentX: Math.max(0, krumen.width - width)
        Row {
            id: krumen
            height: parent.height
            Repeater {
                model: p.blick ? p.blick.krumen : []
                Row {
                    id: k
                    required property var modelData
                    required property int index
                    readonly property bool letzte: index === p.blick.krumen.length - 1
                    height: 30
                    Z { visible: k.index > 0; anchors.verticalCenter: parent.verticalCenter; width: 13; height: 13; zeichen: "vor"; strich: 2.2; farbe: F.neben }
                    Rectangle {
                        height: 30; radius: F.klein
                        width: inn.width + 18
                        color: ziel.containsDrag ? F.wahl : km.containsMouse ? F.kartenhauch : "transparent"
                        border.width: ziel.containsDrag ? 1 : 0; border.color: F.akzent
                        Row {
                            id: inn
                            anchors.centerIn: parent; spacing: 8
                            Z { visible: k.modelData.zeichen !== ""; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; zeichen: k.modelData.zeichen; farbe: F.akzent }
                            T { anchors.verticalCenter: parent.verticalCenter; text: k.modelData.name; color: k.letzte ? F.text : F.neben; font.weight: k.letzte ? Font.DemiBold : Font.Normal }
                        }
                        MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; onClicked: k.letzte ? p.blick.neuLaden() : p.blick.gehe(k.modelData.uri) }
                        DropArea { id: ziel; anchors.fill: parent; onDropped: d => { D.abgelegt(d.urls, k.modelData.uri, Qt.NoModifier); d.accept(Qt.CopyAction); } }
                    }
                }
            }
        }
    }
    TextField {
        id: feld
        visible: p.text
        anchors.fill: parent
        leftPadding: 12; rightPadding: stern.visible ? 38 : 13; topPadding: 0; bottomPadding: 0
        verticalAlignment: TextInput.AlignVCenter
        color: F.text; selectionColor: F.akzent; selectedTextColor: F.akzenttext
        placeholderText: "Ort eintippen, zum Beispiel /home"; placeholderTextColor: F.neben
        font.family: F.d.schrift; font.pixelSize: 13
        selectByMouse: true
        background: null
        Accessible.name: "Pfad"
        onTextEdited: { const v = D.ergaenze(text, p.blick.uri); vorschlaege.liste = v; vorschlaege.wahl = -1; v.length ? vorschlaege.open() : vorschlaege.close(); }
        onActiveFocusChanged: if (!activeFocus) { p.kurz = false; vorschlaege.close(); text = p.blick ? p.blick.pfad : ""; }
        Keys.onEscapePressed: p.ende()
        Keys.onDownPressed: vorschlaege.wahl = Math.min(vorschlaege.wahl + 1, vorschlaege.liste.length - 1)
        Keys.onUpPressed: vorschlaege.wahl = Math.max(vorschlaege.wahl - 1, -1)
        Keys.onTabPressed: {
            const v = vorschlaege.liste[Math.max(vorschlaege.wahl, 0)];
            if (v) { text = v; textEdited(); }
        }
        onAccepted: {
            const fehler = p.blick.geheZuText(vorschlaege.opened && vorschlaege.wahl >= 0 ? vorschlaege.liste[vorschlaege.wahl] : text);
            if (fehler) p.meldung(fehler); else p.ende();
        }
    }
    Taster {
        id: stern
        visible: p.merkbar && p.width > 150
        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
        hoehe: 28; zeichen: p.gemerkt ? "sternvoll" : "stern"; schrift: p.gemerkt ? "#e9b320" : F.neben
        hilfe: p.gemerkt ? "Nicht mehr links in der Leiste zeigen" : "Links in der Leiste merken"
        onClicked: { const an = !p.gemerkt; D.favorit(p.blick.uri, an); p.meldung(an ? "Der Ordner steht jetzt links in der Leiste." : "Der Ordner steht nicht mehr links in der Leiste."); }
    }
    Popup {
        id: vorschlaege
        property var liste: []
        property int wahl: -1
        y: p.height + 5; width: p.width; padding: 6
        height: Math.min(liste.length, 8) * 32 + 12
        focus: false
        closePolicy: Popup.CloseOnPressOutsideParent
        background: Rectangle { radius: F.ecke; color: F.karte; border.color: F.linie; Schatten { ecke: F.ecke; lagen: 8; tief: 4; staerke: 1.5 } }
        contentItem: Column {
            Repeater {
                model: vorschlaege.liste
                Rectangle {
                    required property string modelData
                    required property int index
                    width: parent.width; height: 32; radius: F.klein
                    color: vorschlaege.wahl === index || vm.containsMouse ? F.wahl : "transparent"
                    Z { x: 9; anchors.verticalCenter: parent.verticalCenter; zeichen: "ordner"; farbe: F.akzent }
                    T { anchors { left: parent.left; leftMargin: 36; right: parent.right; verticalCenter: parent.verticalCenter } text: modelData; elide: Text.ElideLeft }
                    MouseArea { id: vm; anchors.fill: parent; hoverEnabled: true; onClicked: { p.blick.geheZuText(modelData); p.ende(); } }
                }
            }
        }
    }
}
