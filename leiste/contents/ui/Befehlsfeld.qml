import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.private.kicker as Kicker
import org.kde.plasma.plasma5support as P5
import "Tipps.js" as Tipps

// Win+Leertaste: Aufschreiben, was passieren soll. Eigene Befehle zuerst, danach Programme und alles, was Plasma findet.
FocusScope {
    id: feld
    readonly property int breite: 620
    readonly property int hoehe: 470
    property string ordner: ""
    property var skins: []
    signal ausfuehren(var aktion)
    signal skin(string kennung)
    signal fertig()

    readonly property var befehle: Tipps.alle.filter(t => t.aktion).map(t => ({ name: t.name, tasten: t.tasten, aktion: t.aktion }))
        .concat(skins.map(s => ({ name: "Skin " + s.name, tasten: [], kennung: s.id })))
    readonly property var worte: eingabe.text.toLowerCase().split(/\s+/).filter(w => w)
    readonly property var treffer: {
        const eigene = befehle.filter(b => worte.every(w => b.name.toLowerCase().includes(w)))
            .map(b => ({ name: b.name, tasten: b.tasten, zusatz: "", bild: b.kennung ? "preferences-desktop-theme" : "input-keyboard", befehl: b }));
        const andere = [];
        for (let i = 0; i < fund.count; ++i) {
            const o = fund.objectAt(i);
            if (o && worte.length > 0) {
                andere.push({ name: o.model.display || "", tasten: [], zusatz: o.model.description || "", bild: o.model.decoration, zeile: i });
            }
        }
        return eigene.concat(andere);
    }

    function starte(i) {
        const t = treffer[i];
        if (!t) {
            return;
        }
        if (t.befehl && t.befehl.kennung) {
            skin(t.befehl.kennung);
        } else if (t.befehl) {
            ausfuehren(t.befehl.aktion);
        } else {
            sucher.modelForRow(0).trigger(t.zeile, "", null);
            fertig();
        }
    }

    P5.DataSource {
        engine: "executable"
        connectedSources: feld.ordner ? ["cat '" + feld.ordner.replace(/'/g, "'\\''") + "/skins.json'"] : []
        onNewData: (quelle, daten) => {
            try {
                feld.skins = JSON.parse(daten.stdout);
            } catch (e) {
                console.warn("skins.json:", e);
            }
            disconnectSource(quelle);
        }
    }
    Kicker.RunnerModel {
        id: sucher
        mergeResults: true
        query: eingabe.text
    }
    Instantiator {
        id: fund
        model: sucher.count > 0 ? sucher.modelForRow(0) : null
        delegate: QtObject { required property var model }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        PC.TextField {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            font.pixelSize: 18
            placeholderText: "Was möchtest du tun? Zum Beispiel: links, 4 Fenster, Skin"
            Accessible.name: "Befehl"
            onTextChanged: liste.currentIndex = 0
            Keys.onDownPressed: liste.incrementCurrentIndex()
            Keys.onUpPressed: liste.decrementCurrentIndex()
            onAccepted: feld.starte(liste.currentIndex)
        }
        PC.ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ListView {
                id: liste
                model: feld.treffer
                clip: true
                delegate: PC.ItemDelegate {
                    id: zeile
                    required property var modelData
                    required property int index
                    width: liste.width
                    highlighted: liste.currentIndex === index
                    Accessible.name: modelData.name
                    onClicked: feld.starte(index)
                    contentItem: RowLayout {
                        spacing: 10
                        Kirigami.Icon {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22
                            source: zeile.modelData.bild
                        }
                        PC.Label {
                            text: zeile.modelData.name
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            Layout.maximumWidth: 330
                        }
                        PC.Label {
                            Layout.fillWidth: true
                            text: zeile.modelData.zusatz
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            opacity: .7
                        }
                        Repeater {
                            model: zeile.modelData.tasten
                            Taste { required property string modelData; text: modelData; schrift: Kirigami.Theme.textColor; groesse: 11 }
                        }
                    }
                }
            }
        }
        PC.Label {
            visible: liste.count === 0
            text: "Dazu finde ich nichts. Versuch ein anderes Wort."
        }
    }
}
