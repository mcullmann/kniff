import QtQuick
import QtQuick.Layouts
import "Haus.js" as H

// Ein Regler aus hausdinge.py. „ruf“ sagt, was er auslöst; name überschreibt den Namen, wenn das Feld zu einem Teil eines Geräts gehört.
ColumnLayout {
    id: r
    required property var f
    required property string kennung
    required property var feld
    property string name: f.name || ""
    property bool teil: false
    function ruf(was, wert) { feld.ruf(kennung, was, wert); }
    spacing: 4

    Loader {
        Layout.fillWidth: true
        sourceComponent: ({ schalter: schalter, regler: regler, farbe: farbe, wahl: wahl, arten: arten, knoepfe: knoepfe, thermostat: thermostat, text: textfeld, info: info })[r.f.art] || null
    }

    Component {
        id: schalter
        Umschalter { text: r.name; checked: r.f.an; onToggled: { r.ruf(checked ? r.f.ein : r.f.aus, null); checked = Qt.binding(() => r.f.an); } Accessible.name: r.name }
    }
    Component {
        id: info
        RowLayout {
            Schrift { Layout.fillWidth: true; text: r.name; font.pixelSize: 13; elide: Text.ElideRight; color: Thema.neben }
            Schrift { text: r.f.text; font.pixelSize: 13; Layout.maximumWidth: 190; elide: Text.ElideRight }
        }
    }
    Component {
        id: regler
        ColumnLayout {
            spacing: 2
            RowLayout {
                Schrift { Layout.fillWidth: true; text: r.name; font.pixelSize: 13; elide: Text.ElideRight }
                Schrift { visible: !r.f.leer || s.pressed; text: H.rund(s.value) + (r.f.einheit ? "\u202f" + r.f.einheit : ""); font.pixelSize: 13; color: Thema.neben }
            }
            Schieber {
                id: s
                Layout.fillWidth: true
                from: r.f.von; to: r.f.bis; stepSize: r.f.schritt
                Accessible.name: r.name
                Binding on value { when: !s.pressed && !nach.running; value: r.f.wert; restoreMode: Binding.RestoreNone }
                onMoved: if (!takt.running) takt.start()
                onPressedChanged: if (!pressed) { takt.stop(); sende(); }
                Keys.onReleased: e => { if (!e.isAutoRepeat && [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down].includes(e.key)) sende(); }
                function sende() { nach.restart(); r.ruf(r.f.ruf, r.f.teiler ? value / r.f.teiler : value); }
                Timer { id: takt; interval: 250; onTriggered: s.sende() }
                Timer { id: nach; interval: 1500 }
                // Von warm nach kalt sieht man, was man einstellt.
                Rectangle {
                    visible: r.f.bild === "weiss"
                    z: -1
                    x: s.leftPadding; y: s.height / 2 - 5
                    width: s.availableWidth; height: 10; radius: 5
                    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#ffa757" } GradientStop { position: .5; color: "#fff1e0" } GradientStop { position: 1; color: "#cfe0ff" } }
                }
            }
        }
    }
    Component {
        id: farbe
        RowLayout {
            spacing: 12
            HausFarbrad { wert: r.f.wert; onGewaehlt: hs => r.ruf(r.f.ruf, hs); Accessible.name: r.name }
            Flow {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: 8
                Repeater {
                    model: [["Kerzenlicht", 28, 72], ["Rot", 0, 100], ["Orange", 24, 100], ["Gelb", 48, 95], ["Grün", 120, 90], ["Türkis", 175, 85], ["Blau", 225, 95], ["Lila", 275, 85], ["Rosa", 325, 75]]
                    Rectangle {
                        required property var modelData
                        readonly property bool gewaehlt: r.f.wert.length === 2 && Math.abs(r.f.wert[0] - modelData[1]) < 4 && Math.abs(r.f.wert[1] - modelData[2]) < 4
                        width: 28; height: 28; radius: 14
                        color: Qt.hsva(modelData[1] / 360, modelData[2] / 100, 1, 1)
                        border.width: gewaehlt || activeFocus ? 3 : 1
                        border.color: activeFocus ? Thema.akzent : gewaehlt ? Thema.text : Qt.alpha(Thema.text, .35)
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData[0]
                        Accessible.onPressAction: nimm()
                        Keys.onSpacePressed: nimm()
                        Keys.onReturnPressed: nimm()
                        function nimm() { r.ruf(r.f.ruf, [modelData[1], modelData[2]]); }
                        MouseArea { anchors.fill: parent; onClicked: parent.nimm() }
                    }
                }
            }
        }
    }
    Component {
        id: wahl
        ColumnLayout {
            spacing: 2
            Schrift { visible: text !== ""; Layout.fillWidth: true; text: r.name; font.pixelSize: 13; elide: Text.ElideRight }
            Auswahl {
                Layout.fillWidth: true
                Accessible.name: r.name
                model: r.f.werte.map(w => w[1])
                currentIndex: r.f.werte.findIndex(w => w[0] === r.f.wert)
                onActivated: i => { r.ruf(r.f.ruf, r.f.werte[i][0]); currentIndex = Qt.binding(() => r.f.werte.findIndex(w => w[0] === r.f.wert)); }
            }
        }
    }
    Component {
        id: arten
        ColumnLayout {
            spacing: 4
            Schrift { Layout.fillWidth: true; text: r.name; font.pixelSize: 13; elide: Text.ElideRight }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: r.f.werte
                    Knopf {
                        required property var modelData
                        text: modelData[1]
                        padding: 6
                        betont: modelData[0] === r.f.wert
                        Accessible.role: Accessible.RadioButton
                        Accessible.checked: betont
                        onClicked: r.ruf(r.f.ruf, modelData[0])
                    }
                }
            }
        }
    }
    Component {
        id: knoepfe
        ColumnLayout {
            id: block
            property int fragt: -1
            spacing: 6
            Eingabe { id: code; visible: r.f.code === true; Layout.fillWidth: true; placeholderText: "Code"; echoMode: TextInput.Password; inputMethodHints: Qt.ImhDigitsOnly }
            Schrift { visible: r.teil && text !== "" && r.f.knoepfe.length > 1; Layout.fillWidth: true; text: r.name; font.pixelSize: 13 }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: r.f.knoepfe
                    Knopf {
                        required property var modelData
                        required property int index
                        readonly property bool frage: block.fragt === index
                        padding: 8
                        bild: frage ? "" : modelData.bild
                        text: frage ? "Wirklich?" : r.teil && r.f.knoepfe.length === 1 ? r.name : modelData.text
                        betont: modelData.an || frage
                        onClicked: {
                            if (modelData.frage && !frage) { block.fragt = index; uhr.restart(); return; }
                            block.fragt = -1;
                            r.ruf(code.text !== "" ? [modelData.ruf[0], modelData.ruf[1], "code", modelData.ruf[3]] : modelData.ruf, code.text !== "" ? code.text : null);
                            code.text = "";
                        }
                    }
                }
            }
            Timer { id: uhr; interval: 5000; onTriggered: block.fragt = -1 }
        }
    }
    Component { id: thermostat; Item { implicitHeight: 176; HausThermostat { anchors.horizontalCenter: parent.horizontalCenter; f: r.f; onGestellt: w => r.ruf(r.f.ruf, w) } } }
    Component {
        id: textfeld
        RowLayout {
            Eingabe { id: ein; Layout.fillWidth: true; placeholderText: r.name; text: r.f.wert; maximumLength: r.f.laenge; echoMode: r.f.geheim ? TextInput.Password : TextInput.Normal; onAccepted: r.ruf(r.f.ruf, text) }
            Knopf { visible: ein.text !== r.f.wert; text: "Speichern"; padding: 6; onClicked: r.ruf(r.f.ruf, ein.text) }
        }
    }
}
