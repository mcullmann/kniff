import QtQuick
import QtQuick.Layouts
import "Tipps.js" as Tipps

// Win+Leertaste: Aufschreiben, was passieren soll. Eigene Befehle zuerst, danach Programme und alles, was Plasma findet.
FocusScope {
    id: feld
    readonly property int breite: 620
    readonly property int hoehe: 470
    readonly property var skins: K.alleSkins

    readonly property var befehle: Tipps.belegt(Werk.tasten).filter(t => t.aktion).map(t => ({ name: t.name, tasten: t.tasten, aktion: t.aktion }))
        .concat(Werk.aktionen.filter(a => a[0] && !Tipps.alle.some(t => t.aktion === a[0])).map(a => ({ name: a[1], tasten: Werk.tasten[a[0]] || [], aktion: a[0] })))
        .filter(b => !Ki.stand.weg || !["ki", "ki-start", "ki-frage", "ki-einfach", "ki-bild", "ki-aus"].includes(b.aktion))
        .concat(skins.map(s => ({ name: "Skin " + s.name, tasten: [], kennung: s.id })))
    readonly property var worte: eingabe.text.toLowerCase().split(/\s+/).filter(w => w)
    readonly property var treffer: {
        const eigene = befehle.filter(b => worte.every(w => b.name.toLowerCase().includes(w)))
            .map(b => ({ name: b.name, tasten: b.tasten, zusatz: "", bild: b.kennung ? "pinsel" : "tastatur", befehl: b }));
        const andere = K.suche(eingabe.text).map(p => ({ name: p.name, tasten: [], zusatz: p.text, symbol: p.bild, programm: p.id }));
        return eigene.concat(andere);
    }

    function starte(i) {
        const t = treffer[i];
        if (!t) {
            return;
        }
        if (t.programm) {
            K.starte(t.programm);
        } else if (t.befehl.kennung) {
            K.klappe_zu();
            K.skinSetzen(t.befehl.kennung);
        } else {
            K.klappe_zu();
            K.tue(t.befehl.aktion);
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        Eingabe {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            font.pixelSize: 20
            placeholderText: "Was möchtest du tun? Zum Beispiel: links, 4 Fenster, Skin"
            Accessible.name: "Befehl"
            onTextChanged: liste.currentIndex = 0
            Keys.onDownPressed: liste.incrementCurrentIndex()
            Keys.onUpPressed: liste.decrementCurrentIndex()
            onAccepted: feld.starte(liste.currentIndex)
        }
        Rollfeld {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ListView {
                id: liste
                model: feld.treffer
                Ansage { an: feld.visible; text: feld.treffer[liste.currentIndex] ? feld.treffer[liste.currentIndex].name : "" }
                clip: true
                delegate: Zeile {
                    id: zeile
                    required property var modelData
                    required property int index
                    width: liste.width - 12
                    highlighted: liste.currentIndex === index
                    Accessible.name: modelData.name
                    onClicked: feld.starte(index)
                    contentItem: RowLayout {
                        spacing: 10
                        Bild {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            zeichen: zeile.modelData.bild || ""
                            symbol: zeile.modelData.symbol || ""
                        }
                        Schrift {
                            text: zeile.modelData.name
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            Layout.maximumWidth: 330
                        }
                        Schrift {
                            Layout.fillWidth: true
                            text: zeile.modelData.zusatz
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            opacity: .7
                        }
                        Repeater {
                            model: zeile.modelData.tasten
                            Taste { required property string modelData; text: modelData; schrift: Thema.text; groesse: 11 }
                        }
                    }
                }
            }
        }
        Schrift {
            visible: liste.count === 0
            text: "Dazu finde ich nichts. Versuch ein anderes Wort."
        }
    }
}
