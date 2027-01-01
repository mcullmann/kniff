import QtQuick
import QtQuick.Layouts

// Alle Neuerungen, nach Fassungen geordnet, die neuesten zuerst.
FocusScope {
    id: liste
    readonly property int breite: 560
    readonly property int hoehe: 620
    readonly property var alle: JSON.parse(Neues.alle)
    readonly property int stelle: alle.findIndex(n => n.name === Neues.gewaehlt)
    readonly property bool genau: stelle >= 0
    property int zuletzt: 0
    onStelleChanged: if (stelle >= 0) zuletzt = stelle;
    // Wer von der Karte aus nur eine Neuerung ansieht, findet die übrigen danach noch auf der Karte.
    onGenauChanged: if (!genau) { Neues.gesehen(); rolle.forceActiveFocus(); }
    Component.onCompleted: if (!genau) Neues.gesehen()

    Loader {
        anchors.fill: parent
        focus: liste.genau
        active: liste.genau
        sourceComponent: NeuesMehr { alle: liste.alle; stelle: liste.zuletzt }
        onLoaded: item.forceActiveFocus()
    }

    RowLayout {
        id: kopf
        visible: !liste.genau
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        spacing: 8
        Ueberschrift { Layout.fillWidth: true; text: "Neu in Rastona" }
        Schrift { text: "Du hast Fassung " + Neues.fassung; font.pixelSize: 13; color: Thema.neben }
        Bildknopf { bild: "zahnrad"; groesse: 16; text: "Einstellungen dazu"; onClicked: K.tue("einstellungen-updates") }
    }
    Rollfeld {
        id: rolle
        visible: !liste.genau
        focus: !liste.genau
        anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: parent.bottom; leftMargin: 20; rightMargin: 6; topMargin: 12; bottomMargin: 14 }
        contentWidth: width - 16
        contentHeight: spalte.implicitHeight
        function rolle_(um) { contentItem.contentY = Math.max(0, Math.min(contentItem.contentY + um, contentHeight - height)); }
        Keys.onDownPressed: rolle_(70)
        Keys.onUpPressed: rolle_(-70)
        Keys.onPressed: e => {
            if (e.key !== Qt.Key_PageDown && e.key !== Qt.Key_PageUp) return;
            rolle_((e.key === Qt.Key_PageDown ? .9 : -.9) * height);
            e.accepted = true;
        }
        Column {
            id: spalte
            width: rolle.width - 16
            spacing: 16
            Repeater {
                model: liste.alle
                Column {
                    id: eintrag
                    required property var modelData
                    required property int index
                    width: spalte.width
                    spacing: 10
                    Schrift {
                        visible: eintrag.index === 0 || liste.alle[eintrag.index - 1].fassung !== eintrag.modelData.fassung
                        text: "Fassung " + eintrag.modelData.fassung
                        font.pixelSize: 13
                        color: Thema.neben
                        Accessible.role: Accessible.Heading
                        Accessible.name: text
                    }
                    NeuesPunkt {
                        id: punkt
                        width: eintrag.width
                        neu: eintrag.modelData
                        // Wer mit Tab weitergeht, sieht immer, wo er ist.
                        onDran: {
                            const y = punkt.mapToItem(spalte, 0, 0).y, f = rolle.contentItem;
                            if (y < f.contentY) f.contentY = y; else if (y + height > f.contentY + rolle.height) f.contentY = y + height - rolle.height;
                        }
                    }
                }
            }
        }
    }
}
