import QtQuick
import QtQuick.Layouts

// Platz und Form der Leiste zum Anklicken: ein kleiner Bildschirm und darunter fertige Formen.
ColumnLayout {
    id: feld
    readonly property var werte: Object.assign({}, K.skin.standard, K.skin.geaendert)
    readonly property bool kurz: werte.leistenlaenge !== "voll"
    spacing: 8

    function stelle(seite, ort) {
        const w = { seite: seite };
        if (kurz && ort) { w.leistenort = ort; w.leistenversatz = 0; }
        K.anpassenAlle(w);
    }

    Miniatur {
        id: schirm
        Layout.preferredWidth: 288
        Layout.preferredHeight: 162
        dick: 20
        werte: feld.werte
        skin: K.skin
        activeFocusOnTab: true
        Accessible.role: Accessible.Grouping
        Accessible.name: "Platz der Leiste"
        Keys.onLeftPressed: feld.stelle("links", "")
        Keys.onRightPressed: feld.stelle("rechts", "")
        Keys.onUpPressed: feld.stelle("oben", "")
        Keys.onDownPressed: feld.stelle("unten", "")
        Rectangle { anchors.fill: parent; color: "transparent"; border.width: schirm.activeFocus ? 2 : 1; border.color: schirm.activeFocus ? Thema.akzent : Qt.alpha(Thema.text, .3) }
        // An jeder Kante eine Fläche; ist die Leiste kürzer als die Kante, drei: Anfang, Mitte und Ende.
        Repeater {
            model: ["unten", "oben", "links", "rechts"].reduce((liste, s) => liste.concat((feld.kurz ? ["anfang", "mitte", "ende"] : [""]).map((o, i, alle) => ({ seite: s, ort: o, nr: i, von: alle.length }))), [])
            Item {
                id: stelle
                required property var modelData
                readonly property bool hoch: modelData.seite === "links" || modelData.seite === "rechts"
                readonly property int tief: 34
                readonly property real lang: ((hoch ? schirm.height : schirm.width) - 2 * tief) / modelData.von
                readonly property string name: ({ unten: "Unten", oben: "Oben", links: "Links", rechts: "Rechts" })[modelData.seite]
                    + ({ "": "", anfang: hoch ? ", ganz oben" : ", ganz links", mitte: ", in der Mitte", ende: hoch ? ", ganz unten" : ", ganz rechts" })[modelData.ort]
                width: hoch ? tief : lang
                height: hoch ? lang : tief
                x: modelData.seite === "rechts" ? schirm.width - tief : hoch ? 0 : tief + modelData.nr * lang
                y: modelData.seite === "unten" ? schirm.height - tief : hoch ? tief + modelData.nr * lang : 0
                Accessible.role: Accessible.Button
                Accessible.name: name
                Accessible.onPressAction: feld.stelle(modelData.seite, modelData.ort)
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 2
                    radius: 4
                    visible: zeiger.containsMouse
                    color: Qt.alpha(Thema.akzent, .45)
                    border.width: 2
                    border.color: Thema.akzent
                }
                MouseArea {
                    id: zeiger
                    anchors.fill: parent
                    hoverEnabled: true
                    onContainsMouseChanged: if (containsMouse) wort.stelle = stelle.name; else if (wort.stelle === stelle.name) wort.stelle = ""
                    onClicked: feld.stelle(stelle.modelData.seite, stelle.modelData.ort)
                }
            }
        }
        Rectangle {
            visible: wort.stelle !== ""
            anchors.centerIn: parent
            width: wort.implicitWidth + 20
            height: wort.implicitHeight + 10
            radius: Thema.ecke
            color: Thema.grund
            Schrift { id: wort; property string stelle: ""; anchors.centerIn: parent; text: stelle; font.pixelSize: 13 }
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 4
        Repeater {
            model: [
                { name: "Ganze Kante", w: { leistenlaenge: "voll", schwebend: false, zweitleiste: "aus" } },
                { name: "Schwebend", w: { leistenlaenge: "voll", schwebend: true, zweitleiste: "aus" } },
                { name: "Lasche", w: { leistenlaenge: "inhalt", leistenort: "mitte", leistenversatz: 0, schwebend: false, zweitleiste: "aus" } },
                { name: "Dock", w: { leistenlaenge: "inhalt", leistenort: "mitte", leistenversatz: 0, schwebend: true, zweitleiste: "aus" } },
                { name: "Zwei Leisten", w: { leistenlaenge: "inhalt", leistenort: "mitte", leistenversatz: 0, schwebend: true, zweitleiste: feld.werte.seite === "oben" ? "unten" : "oben" } }
            ]
            Item {
                id: form
                required property var modelData
                readonly property bool an: Object.entries(modelData.w).every(([k, v]) => k === "zweitleiste" ? (v === "aus") === (feld.werte[k] === "aus") : k === "leistenversatz" || k === "leistenort" || feld.werte[k] === v)
                width: 81
                height: 70
                activeFocusOnTab: true
                Keys.onReturnPressed: K.anpassenAlle(modelData.w)
                Keys.onSpacePressed: K.anpassenAlle(modelData.w)
                Accessible.role: Accessible.Button
                Accessible.name: "Form: " + modelData.name
                Accessible.onPressAction: K.anpassenAlle(modelData.w)
                Rectangle {
                    anchors.fill: parent
                    radius: Thema.ecke
                    color: form.an || formmaus.containsMouse ? Qt.alpha(Thema.akzent, .28) : "transparent"
                    border.width: form.an || form.activeFocus ? 2 : 0
                    border.color: Thema.akzent
                }
                Miniatur {
                    x: 5; y: 5
                    width: 71; height: 40
                    dick: 9
                    still: true
                    skin: K.skin
                    werte: Object.assign({}, feld.werte, form.modelData.w)
                }
                Schrift { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 5 } text: form.modelData.name; font.pixelSize: 12 }
                MouseArea { id: formmaus; anchors.fill: parent; hoverEnabled: true; onClicked: K.anpassenAlle(form.modelData.w) }
            }
        }
    }
}
