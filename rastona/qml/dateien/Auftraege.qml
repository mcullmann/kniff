import QtQuick

// Was gerade kopiert, verschoben oder gelöscht wird, samt Rückfragen
Column {
    id: a
    spacing: 10
    z: 21
    // Nur die Nummern sind das Modell, sonst entstünden die Karten bei jedem Fortschritt neu.
    readonly property var stand: D.auftraege
    property string nummern: stand.map(x => x.nr).join()
    readonly property var fragen: ({
        doppelt: ["Das gibt es dort schon", [["beide", "Beide behalten"], ["ersetzen", "Ersetzen"]].concat(D.werte.bastler ? [["neuere", "Neuere nehmen"]] : []).concat([["ueberspringen", "Auslassen"]])],
        verschieden: ["Dort gibt es schon etwas mit diesem Namen", [["beide", "Beide behalten"], ["ueberspringen", "Auslassen"]]],
        ordner: ["Diesen Ordner gibt es dort schon", [["ersetzen", "Zusammenlegen"], ["beide", "Beide behalten"], ["ueberspringen", "Auslassen"]]],
        fehler: ["Das hat nicht geklappt", [["nochmal", "Noch einmal"], ["ueberspringen", "Auslassen"]]],
        endgueltig: ["Hier gibt es keinen Papierkorb", [["ueberspringen", "Behalten"], ["loeschen", "Endgültig löschen"]]]
    })
    Repeater {
        model: a.nummern ? a.nummern.split(",") : []
        Rectangle {
            id: k
            required property string modelData
            property bool alle: false
            readonly property var x_: a.stand.find(x => x.nr == modelData) || { titel: "", name: "", text: "", anteil: 0, frage: null }
            readonly property var frage: x_.frage
            readonly property var plan: frage ? a.fragen[frage.art] : null
            width: 396; height: sp.implicitHeight + 28
            radius: F.ecke; color: F.karte; border.color: frage ? F.akzent : F.linie
            Schatten { ecke: k.radius; lagen: 9; tief: 5; staerke: 1.6 }
            MouseArea { anchors.fill: parent; hoverEnabled: true }
            Column {
                id: sp
                x: 16; y: 14; width: parent.width - 32; spacing: 8
                Item {
                    width: parent.width; height: 26
                    T { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 34; text: k.plan ? k.plan[0] : k.x_.titel; font.weight: Font.DemiBold; font.pixelSize: 14 }
                    Taster { anchors.right: parent.right; hoehe: 26; zeichen: "zu"; hilfe: "Abbrechen"; onClicked: D.brichAb(+k.modelData) }
                }
                T { width: parent.width; text: k.frage ? "„" + k.frage.name + "“" : k.x_.name || "Wird vorbereitet …"; color: k.frage ? F.text : F.neben; elide: Text.ElideMiddle }
                T { visible: !!k.frage && !!k.frage.text; width: parent.width; text: k.frage && k.frage.text || ""; color: F.neben; wrapMode: Text.Wrap; maximumLineCount: 3 }
                T { visible: !!k.frage && !!k.frage.genau; width: parent.width; text: k.frage && k.frage.genau || ""; color: F.neben; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2 }
                Row {
                    visible: !!k.frage && !!k.frage.neu; spacing: 24
                    Repeater {
                        model: k.frage && k.frage.neu ? [["Neu", k.frage.neu], ["Schon dort", k.frage.alt]] : []
                        Column { required property var modelData; T { text: modelData[0]; font.pixelSize: 12; color: F.neben } T { text: modelData[1]; font.pixelSize: 13 } }
                    }
                }
                Rectangle {
                    visible: !k.frage; width: parent.width; height: 8; radius: 4; color: Qt.alpha(F.text, .12)
                    Rectangle {
                        height: 8; radius: 4; width: Math.max(8, parent.width * k.x_.anteil)
                        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.InOutQuad } }
                        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.lighter(F.akzent, 1.25) } GradientStop { position: 1; color: F.akzent } }
                    }
                }
                T { visible: !k.frage; text: k.x_.text; color: F.neben; font.pixelSize: 13 }
                Haken { visible: !!k.frage; text: "Für alle weiteren auch"; an: k.alle; onGeklickt: k.alle = !k.alle }
                Row {
                    visible: !!k.frage; spacing: 6
                    Repeater {
                        model: k.plan ? k.plan[1] : []
                        Knopf { required property var modelData; required property int index; text: modelData[1]; betont: index === 0; focusPolicy: Qt.NoFocus; onClicked: { const alle = k.alle; k.alle = false; D.antworte(+k.modelData, modelData[0], alle); } }
                    }
                }
            }
        }
    }
}
