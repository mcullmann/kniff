import QtQuick
import QtQuick.Layouts
import ".."

// Eine Einstellung: links Zeichen, Name und Erklärung, rechts das passende Bedienelement.
Item {
    id: zeile
    required property var z_            // { name, hilfe, art, werte, von, bis, … }, siehe system.json und auskunft.py
    property var wert
    property var gezeigt: wert          // folgt der Hand sofort, auch wenn das System erst später antwortet
    property bool strich: false
    property bool ruecksetzbar: false
    property bool gesucht: false
    property string fragt: ""           // Knopf, der noch eine Bestätigung braucht
    readonly property var knoepfe: z_.knoepfe || []
    readonly property bool breit: ["regler", "wahl", "text", "farbe", "zahl", "aktion"].includes(z_.art)
    readonly property bool untereinander: breit && (width < 540 || z_.art === "farbe")
    signal geaendert(var neu)
    signal knopf(string kennung)
    signal zurueck()
    onWertChanged: gezeigt = wert
    function nimm(neu) { gezeigt = neu; geaendert(neu); }
    implicitHeight: visible ? 22 + kopf + (untereinander ? rechts.implicitHeight + 6 : 0) + (nachfrage.visible ? nachfrage.height + 10 : 0) : 0
    height: implicitHeight
    opacity: z_.aktiv === false ? .5 : 1
    enabled: z_.aktiv !== false

    Rectangle {
        id: licht
        anchors.fill: parent
        radius: Thema.kaertchen
        color: Thema.akzent
        opacity: 0
        SequentialAnimation on opacity {
            running: zeile.gesucht
            NumberAnimation { to: .38; duration: 250 }
            PauseAnimation { duration: 700 }
            NumberAnimation { to: 0; duration: 900 }
        }
    }
    Rectangle {     // Der Rahmen bleibt länger stehen: Wer erst das neue Fenster überblickt, findet die Zeile danach immer noch.
        anchors { fill: parent; margins: 2 }
        radius: Thema.kaertchen
        color: "transparent"
        border.width: 3
        border.color: "#ff8a4c"
        opacity: 0
        SequentialAnimation on opacity {
            running: zeile.gesucht
            NumberAnimation { to: 1; duration: 250 }
            PauseAnimation { duration: 8000 }
            NumberAnimation { to: 0; duration: 900 }
        }
    }
    Rectangle { visible: zeile.strich; x: 14; width: parent.width - 28; height: 1; color: Qt.alpha(Thema.text, .08) }

    // Von Hand gesetzt: Umbrechender Text in verschachtelten Layouts behält sonst seine erste, falsche Höhe.
    readonly property int kopf: Math.max(worte.height, untereinander ? 0 : rechts.implicitHeight, 32)
    readonly property int raum: zeichen.visible ? 52 : 16
    Bild {
        id: zeichen
        visible: symbol !== "" || !!zeile.z_.bild
        width: symbol !== "" ? 26 : 20; height: width
        x: 26 - width / 2
        y: 11 + (zeile.kopf - height) / 2
        symbol: zeile.z_.symbol || ""
        zeichen: symbol === "" ? zeile.z_.bild || "" : ""
    }
    Column {
        id: worte
        x: zeile.raum
        y: 11 + (zeile.kopf - height) / 2
        width: zeile.width - x - 16 - (zeile.untereinander ? 0 : rechts.width + 14)
        Schrift { width: parent.width; text: zeile.z_.name; wrapMode: Text.WordWrap }
        Schrift { visible: text !== ""; topPadding: 2; width: parent.width; text: zeile.z_.hilfe || ""; color: Thema.neben; font.pixelSize: 13; wrapMode: Text.WordWrap }
    }
    RowLayout {
        id: rechts
        width: zeile.untereinander ? zeile.width - zeile.raum - 14 : implicitWidth
        x: zeile.width - width - 14
        y: zeile.untereinander ? 11 + zeile.kopf + 6 : 11 + (zeile.kopf - height) / 2
        spacing: 6
        Bildknopf { visible: zeile.ruecksetzbar; bild: "widerruf"; groesse: 15; padding: 8; text: "Zurück zur Vorgabe"; onClicked: zeile.zurueck() }
        Loader {
            Layout.preferredWidth: zeile.breit ? Math.min(300, zeile.width * .46) : implicitWidth
            Layout.fillWidth: zeile.untereinander
            sourceComponent: ({ schalter: schalter, regler: regler, wahl: wahl, text: textfeld, zahl: zahl, aktion: aktion, farbe: farbe, balken: balken, knopf: einfach })[zeile.z_.art] || info
        }
        Repeater {
            model: zeile.fragt === "" ? zeile.knoepfe : []
            Bildknopf {
                required property var modelData
                bild: modelData.bild; groesse: 17; text: modelData.name
                onClicked: modelData.frage ? zeile.fragt = modelData.id : zeile.knopf(modelData.id)
            }
        }
    }
    Row {
        id: nachfrage
        visible: zeile.fragt !== ""
        x: zeile.raum
        y: zeile.height - height - 11
        spacing: 8
        Schrift { width: zeile.width - zeile.raum - ja.width - nein.width - 32; wrapMode: Text.WordWrap; text: (zeile.knoepfe.find(k => k.id === zeile.fragt) || {}).frage || "" }
        Knopf { id: nein; text: "Nein"; onClicked: zeile.fragt = "" }
        Knopf { id: ja; text: "Ja"; betont: true; onClicked: { zeile.knopf(zeile.fragt); zeile.fragt = ""; } }
    }

    Component { id: info; Schrift { Accessible.role: Accessible.StaticText; Accessible.name: zeile.z_.name + ": " + text; text: String(zeile.gezeigt === undefined || zeile.gezeigt === null ? "" : zeile.gezeigt); color: zeile.z_.rot ? "#e5534b" : Thema.neben; elide: Text.ElideRight; width: Math.min(implicitWidth, zeile.width * .5) ; wrapMode: Text.Wrap; maximumLineCount: 2; horizontalAlignment: Text.AlignRight } }
    Component { id: schalter; Umschalter { Accessible.name: zeile.z_.name; Accessible.description: zeile.z_.hilfe || ""; checked: zeile.gezeigt === true; onToggled: zeile.nimm(checked) } }
    Component { id: einfach; Knopf { Accessible.name: zeile.z_.name; Accessible.description: text; text: zeile.wert || "Öffnen"; onClicked: zeile.geaendert(true) } }
    Component {
        id: regler
        RowLayout {
            spacing: 10
            Schieber {
                id: schieber
                Layout.fillWidth: true
                from: zeile.z_.von; to: zeile.z_.bis; stepSize: zeile.z_.schritt
                Accessible.name: zeile.z_.name
                Accessible.description: zeile.z_.hilfe || ""
                onMoved: { stand.text = stand.schreibe(value); if (!takt.running && !(pressed && zeile.z_.loslassen)) takt.start(); }
                onPressedChanged: if (!pressed && (takt.running || zeile.z_.loslassen)) { takt.stop(); zeile.nimm(Math.round(value)); }
                Binding on value { when: !schieber.pressed && !takt.running; value: Number(zeile.gezeigt); restoreMode: Binding.RestoreNone }
                Timer { id: takt; interval: 60; onTriggered: zeile.nimm(Math.round(schieber.value)) }
            }
            Schrift {
                id: stand
                function schreibe(v) { return Math.round(v) + (zeile.z_.einheit ? " " + zeile.z_.einheit : ""); }
                Layout.preferredWidth: 58
                horizontalAlignment: Text.AlignRight
                text: schreibe(schieber.value)
            }
        }
    }
    Component { id: wahl; Waehler { name: zeile.z_.name; werte: zeile.z_.werte; wert: zeile.gezeigt; onGewaehlt: neu => zeile.nimm(neu) } }
    Component { id: aktion; Aktionswahl { name: zeile.z_.name; wert: String(zeile.gezeigt || ""); onGewaehlt: neu => zeile.nimm(neu) } }
    Component { id: farbe; Farbwahl { name: zeile.z_.name; wert: String(zeile.gezeigt); grundwert: String(zeile.z_.vor); onGewaehlt: neu => zeile.nimm(neu) } }
    Component {
        id: textfeld       // nicht „text“: Eine id verdeckt sonst die Eigenschaft gleichen Namens
        RowLayout {
            spacing: 6
            Eingabe {
                id: feld
                Layout.fillWidth: true
                font.pixelSize: 14
                text: String(zeile.gezeigt || "")
                Accessible.name: zeile.z_.name
                onAccepted: zeile.nimm(text)
            }
            Knopf { visible: feld.text !== String(zeile.gezeigt || ""); bild: "haken"; betont: true; Accessible.name: "Übernehmen"; onClicked: zeile.nimm(feld.text) }
        }
    }
    Component {
        id: zahl
        RowLayout {
            spacing: 6
            function nimm(v) { if (!isNaN(v)) zeile.nimm(Math.max(zeile.z_.von, Math.min(zeile.z_.bis, Math.round(v)))); ziffern.text = String(zeile.gezeigt); }
            Item { Layout.fillWidth: true }
            Knopf { bild: "minus"; Accessible.name: zeile.z_.name + ": weniger"; autoRepeat: true; enabled: zeile.gezeigt > zeile.z_.von; onClicked: parent.nimm(zeile.gezeigt - zeile.z_.schritt) }
            Eingabe {
                id: ziffern
                Layout.preferredWidth: 84
                horizontalAlignment: Text.AlignHCenter
                Accessible.name: zeile.z_.name
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                validator: IntValidator {}
                text: String(zeile.gezeigt)
                onEditingFinished: if (Number(text) !== zeile.gezeigt) parent.nimm(parseInt(text))
                onTextEdited: tippt.restart()
                Timer { id: tippt; interval: 700; onTriggered: if (ziffern.acceptableInput) ziffern.editingFinished() }
                Keys.onUpPressed: parent.nimm(zeile.gezeigt + 1)
                Keys.onDownPressed: parent.nimm(zeile.gezeigt - 1)
                Connections { target: zeile; function onGezeigtChanged() { ziffern.text = String(zeile.gezeigt); } }
            }
            Knopf { bild: "plus"; Accessible.name: zeile.z_.name + ": mehr"; autoRepeat: true; enabled: zeile.gezeigt < zeile.z_.bis; onClicked: parent.nimm(zeile.gezeigt + zeile.z_.schritt) }
            Schrift { visible: text !== ""; text: zeile.z_.einheit || ""; color: Thema.neben }
        }
    }
    Component {
        id: balken
        ColumnLayout {
            spacing: 6
            width: Math.min(260, zeile.width * .42)
            Schrift { Layout.alignment: Qt.AlignRight; text: zeile.z_.text; font.pixelSize: 13; color: Thema.neben }
            Rectangle {
                Layout.preferredWidth: Math.min(260, zeile.width * .42)
                Layout.preferredHeight: 7
                radius: 4
                color: Qt.alpha(Thema.text, .15)
                Rectangle { height: parent.height; radius: 4; width: Math.max(7, parent.width * Math.min(100, zeile.gezeigt) / 100); color: zeile.z_.rot ? "#e5534b" : Thema.akzent }
            }
        }
    }
}
