import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import "einstellungen"
import "rundgang"

// Der Rundgang beim ersten Start. Jede Seite lässt sich auslassen, das Schließen beendet ihn für immer.
Window {
    id: fenster
    title: "Rundgang"
    flags: Qt.Window
    color: Thema.grund
    minimumWidth: 420
    minimumHeight: 360
    readonly property var karten: JSON.parse(Gang.karten)
    readonly property bool ohneNetz: K.system.wlan && K.system.netzart === "keins"
    property var seiten: []
    property int nr: 0
    property bool fertig: false
    readonly property string seite: seiten[nr] || ""
    readonly property bool letzte: nr === seiten.length - 1
    readonly property string du: K.nutzer.split(" ")[0]
    readonly property var kopf: ({
        vorwissen: ["Hallo " + du + "! Hast du schon einmal an einem Computer gearbeitet?", ""],
        skin: ["Was gefällt dir?", "Klick dich durch, alles ändert sich sofort. Wechseln kannst du später jederzeit."],
        netz: [ohneNetz ? "Geh ins Internet" : "Du bist im Internet", ohneNetz ? "Klick auf dein WLAN und tippe das Passwort ein." : "Weiter geht es mit den Tasten."],
        tasten: ["Probier deine ersten Tasten aus", "Die Win-Taste ist unten links auf der Tastatur. Meist ist ein kleines Fenster darauf."],
        dateien: ["Pass auf deine Dateien auf", "Das geht auch später noch."],
        fertig: ["Fertig, viel Spaß!", "Mehr musst du dir nicht merken:"]
    })[seite] || ["", ""]

    // Die Seite fürs WLAN fehlt, wenn schon Internet da ist. Ab der dritten Seite ändert sich an der Reihe nichts mehr.
    function plane() {
        seiten = ["vorwissen", "skin"].concat(ohneNetz ? ["netz"] : [], ["tasten"], karten.length ? ["dateien"] : [], ["fertig"]);
    }
    onOhneNetzChanged: {
        if (visible && nr <= 1) plane();
        if (seite === "netz" && !ohneNetz) vor.forceActiveFocus();
    }
    function gehe(neu) {
        if (seite === "tasten") Gang.rueckeZurecht();
        if (neu >= seiten.length) {
            fertig = true;
            close();
            return;
        }
        nr = Math.max(0, neu);
        fokus();
    }
    // Auf der ersten Seite antwortet man auf einem der beiden Felder, „Weiter“ gibt es dort nicht.
    function fokus() { if (seite === "vorwissen" && inhalt.item) inhalt.item.waehle(); else vor.forceActiveFocus(); }
    Connections {
        target: Gang
        function onBegonnen() {
            fenster.fertig = false;
            fenster.nr = 0;
            fenster.plane();
            fenster.fokus();
        }
        function onUebersprungen() { if (fenster.nr === 0) fenster.gehe(1); }
    }
    onVisibleChanged: if (!visible) { Gang.beendet(fertig); seiten = []; }

    Column {
        id: oben
        x: 32; y: 26
        width: parent.width - 64
        spacing: 6
        Ueberschrift { width: parent.width; text: fenster.kopf[0]; font.pixelSize: 27; wrapMode: Text.WordWrap }
        Schrift { width: parent.width; visible: text !== ""; text: fenster.kopf[1]; font.pixelSize: 16; color: Thema.neben; wrapMode: Text.WordWrap }
    }
    Loader {
        id: inhalt
        anchors { left: parent.left; right: parent.right; top: oben.bottom; bottom: unten.top; leftMargin: 32; rightMargin: 32; topMargin: 20; bottomMargin: 8 }
        sourceComponent: ({ vorwissen: vorwissen, skin: skin, netz: netz, tasten: tasten, dateien: dateien, fertig: ende })[fenster.seite] || null
        opacity: 0
        onLoaded: { opacity = 0; erscheine.restart(); }
        NumberAnimation { id: erscheine; target: inhalt; property: "opacity"; to: 1; duration: Thema.dauer }
    }
    Component { id: vorwissen; Vorwissen { onNeu: Gang.ersteSchritte(); onKenner: fenster.gehe(1) } }
    Component { id: skin; Skinwahl { onWeiter: fenster.gehe(fenster.nr + 1) } }
    Component { id: netz; Rollfeld { id: rolle; Wlan { width: rolle.width - 10; titel: "" } } }
    Component { id: tasten; Uebungen {} }
    Component { id: dateien; Dateikarten { karten: fenster.karten } }
    Component { id: ende; Ende {} }

    RowLayout {
        id: unten
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 32; rightMargin: 32; bottomMargin: 22 }
        height: 40
        spacing: 10
        Knopf { visible: !fenster.letzte && fenster.nr > 0; text: "Überspringen"; onClicked: fenster.close() }
        Knopf { visible: fenster.nr <= 1; bild: "auge"; text: "Leichter bedienen"; onClicked: K.oeffne_einstellungen("hilfe") }
        Item { Layout.fillWidth: true }
        Row {
            spacing: 8
            Accessible.role: Accessible.StaticText
            Accessible.name: "Seite " + (fenster.nr + 1) + " von " + fenster.seiten.length
            Repeater {
                model: fenster.seiten.length
                Rectangle {
                    required property int index
                    width: index === fenster.nr ? 22 : 8; height: 8; radius: 4
                    color: index <= fenster.nr ? Thema.akzent : Qt.alpha(Thema.text, .25)
                    Behavior on width { NumberAnimation { duration: Thema.dauer } }
                }
            }
        }
        Item { Layout.fillWidth: true }
        Knopf { visible: fenster.nr > 0; text: "Zurück"; onClicked: fenster.gehe(fenster.nr - 1) }
        Knopf { id: vor; visible: fenster.nr > 0; text: fenster.letzte ? "Los geht’s" : "Weiter"; betont: true; leftPadding: 22; rightPadding: 22; onClicked: fenster.gehe(fenster.nr + 1) }
    }
}
