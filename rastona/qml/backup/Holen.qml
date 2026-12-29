import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../dateien"

// Links die Zeitpunkte, rechts die Dateien von damals
Item {
    id: h
    property var gewaehlt: ({})      // Pfad -> Stand
    readonly property var b: D.blick
    readonly property var dateien: JSON.parse(D.dateien)
    readonly property int zahl: Object.keys(gewaehlt).length
    readonly property bool einzeln: b.suche !== "" || b.datei !== ""     // jede Zeile hat ihren eigenen Stand
    readonly property var stand: b.staende.find(s => s.id === b.stand)
    onDateienChanged: gewaehlt = {}
    function nimm(z) {
        const g = einzeln ? {} : Object.assign({}, gewaehlt);
        if (gewaehlt[z.pfad] === (z.stand || b.stand)) delete g[z.pfad]; else g[z.pfad] = z.stand || b.stand;
        gewaehlt = g;
    }
    function pfade() { return Object.keys(gewaehlt); }
    function alles() { return h.stand ? h.stand.pfade : []; }
    signal holen(var pfade)

    RowLayout {
        anchors.fill: parent
        spacing: 14
        Rectangle {
            visible: !h.b.datei
            Layout.preferredWidth: 214; Layout.fillHeight: true
            radius: F.ecke; color: F.karte; border.color: F.linie
            T { x: 14; y: 13; text: "Von wann?"; font.weight: Font.DemiBold; font.pixelSize: 14 }
            ListView {
                anchors { fill: parent; topMargin: 40; margins: 6 }
                clip: true; boundsBehavior: Flickable.StopAtBounds
                model: h.b.staende
                ScrollBar.vertical: Rollbalken {}
                delegate: Rectangle {
                    id: sd
                    required property var modelData
                    required property int index
                    width: ListView.view.width; height: modelData.wer ? 48 : 36; radius: F.klein
                    color: h.b.stand === modelData.id && !h.einzeln ? F.wahl : sm.containsMouse || activeFocus ? F.kartenhauch : "transparent"
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button; Accessible.name: modelData.wann; Accessible.onPressAction: D.zeigeStand(modelData.id, "")
                    Keys.onReturnPressed: D.zeigeStand(modelData.id, "")
                    T { x: 10; y: 9; width: parent.width - 20; text: sd.modelData.wann + (sd.index === 0 ? " (neueste)" : "") }
                    T { visible: text; x: 10; y: 27; width: parent.width - 20; text: sd.modelData.wer; color: F.neben; font.pixelSize: 11 }
                    MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; onClicked: D.zeigeStand(sd.modelData.id, "") }
                }
            }
        }
        ColumnLayout {
            spacing: 9
            RowLayout {
                spacing: 8
                Taster { visible: !h.einzeln; zeichen: "aufwaerts"; hilfe: "Eine Ebene höher"; enabled: h.b.pfad !== "" && h.b.pfad !== "/"; onClicked: D.zeigeStand(h.b.stand, h.b.pfad.replace(/\/[^/]*$/, "") || "/") }
                T { Layout.fillWidth: true; font.weight: Font.DemiBold; elide: Text.ElideMiddle
                    text: h.b.datei ? "Frühere Fassungen von „" + h.b.datei.split("/").pop() + "“" : h.b.suche ? "Gefunden in allen Ständen" : h.stand && h.b.pfad === h.stand.heim ? "Dein Ordner" : h.stand && h.b.pfad.startsWith(h.stand.heim + "/") ? h.b.pfad.slice(h.stand.heim.length + 1) : h.b.pfad }
                Feld { id: suche; visible: !h.b.datei; Layout.preferredWidth: 190; placeholderText: "Name suchen"; onAccepted: D.suche(text); onTextChanged: if (text === "" && h.b.suche) D.suche("") }
                Taster { visible: !h.b.datei; zeichen: "lupe"; hilfe: "In allen Ständen suchen"; onClicked: D.suche(suche.text) }
            }
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true
                radius: F.ecke; color: F.karte; border.color: F.linie
                ListView {
                    id: liste
                    anchors { fill: parent; margins: 6 }
                    clip: true; boundsBehavior: Flickable.StopAtBounds
                    model: h.dateien
                    opacity: h.b.laedt ? .4 : 1
                    ScrollBar.vertical: Rollbalken {}
                    delegate: Rectangle {
                        id: dz
                        opacity: modelData.name.startsWith(".") ? .6 : 1
                        required property var modelData
                        readonly property bool an: h.gewaehlt[modelData.pfad] === (modelData.stand || h.b.stand)
                        width: ListView.view.width; height: h.einzeln ? 48 : 36; radius: F.klein
                        color: an ? F.wahl : dm.containsMouse || activeFocus ? F.kartenhauch : "transparent"
                        activeFocusOnTab: true
                        Accessible.role: Accessible.CheckBox; Accessible.name: modelData.name; Accessible.checked: an; Accessible.onPressAction: h.nimm(modelData)
                        Keys.onSpacePressed: h.nimm(modelData)
                        Keys.onReturnPressed: if (modelData.ordner && !h.einzeln) D.zeigeStand(h.b.stand, modelData.pfad); else h.nimm(modelData)
                        Rectangle { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; radius: 5; color: dz.an ? F.akzent : "transparent"; border.color: dz.an ? F.akzent : F.neben; Z { visible: dz.an; anchors.centerIn: parent; width: 13; height: 13; zeichen: "haken"; farbe: F.akzenttext; strich: 2.6 } }
                        Z { x: 39; anchors.verticalCenter: parent.verticalCenter; zeichen: dz.modelData.ordner ? "ordner" : "blatt"; farbe: dz.modelData.ordner ? F.akzentwort : F.neben }
                        T { x: 66; y: h.einzeln ? 7 : 10; width: rechts.x - x - 10; text: h.b.datei ? "Fassung vom " + dz.modelData.geaendert : dz.modelData.name; elide: Text.ElideMiddle }
                        T { visible: h.einzeln; x: 66; y: 26; width: rechts.x - x - 10; elide: Text.ElideMiddle; color: F.neben; font.pixelSize: 11; text: "Gesichert " + dz.modelData.vom + (h.b.suche ? ", " + dz.modelData.pfad.replace(/\/[^/]*$/, "") : "") }
                        T { id: rechts; anchors { right: parent.right; rightMargin: 36; verticalCenter: parent.verticalCenter } text: dz.modelData.groesse + (h.einzeln || dz.modelData.ordner ? "" : "   " + dz.modelData.geaendert); color: F.neben; font.pixelSize: 12 }
                        Z { visible: dz.modelData.ordner && !h.einzeln; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } width: 13; height: 13; zeichen: "vor"; farbe: F.neben }
                        MouseArea {
                            id: dm
                            anchors.fill: parent; hoverEnabled: true
                            onClicked: e => { if (dz.modelData.ordner && !h.einzeln && e.x > 32) D.zeigeStand(h.b.stand, dz.modelData.pfad); else h.nimm(dz.modelData); }
                        }
                    }
                }
                Absatz {
                    visible: liste.count === 0
                    anchors.centerIn: parent; width: parent.width - 60; horizontalAlignment: Text.AlignHCenter; color: F.neben
                    text: h.b.laedt ? "Rastona schlägt im Backup nach …" : h.b.datei ? "Von dieser Datei gibt es im Backup keine Fassung." : h.b.suche ? "Nichts gefunden." : h.b.staende.length ? "Dieser Ordner ist leer." : "Hier ist noch nichts gesichert."
                }
            }
            RowLayout {
                spacing: 10
                Knopf { betont: true; enabled: h.zahl > 0 && !D.w.lauf; text: h.zahl > 1 ? h.zahl + " Dinge zurückholen" : "Zurückholen"; onClicked: { if (h.einzeln) D.nimmStand(h.gewaehlt[h.pfade()[0]]); h.holen(h.pfade()); } }
                Knopf { visible: !h.einzeln; enabled: h.alles().length > 0 && !D.w.lauf; text: "Alles zurückholen"; onClicked: h.holen(h.alles()) }
                Absatz { color: F.neben; font.pixelSize: 12; text: h.zahl ? "" : "Kreuze an, was du wiederhaben möchtest." }
            }
        }
    }
}
