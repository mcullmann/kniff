import QtQuick
import QtQuick.Layouts

// Ein Knopf, der jemandem den Zugriff auf diesen Rechner erlaubt oder nimmt. Was gerade gilt, liest fernhilfe.py an den laufenden Vorgängen ab.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: karte.einstellen ? "Fernhilfe" : ""
    readonly property var f: JSON.parse(Widgets.fernhilfe)
    readonly property string wer: karte.o.helfer
    readonly property bool an: f.stand !== "aus"
    readonly property bool beschaeftigt: f.tut !== ""
    property bool formular: false
    readonly property bool richtet: f.tut === "einrichten" || f.tut === "neu"
    readonly property color farbe: !f.eingerichtet && !an ? Qt.alpha(Thema.text, .3) : f.verbunden ? "#d0442f" : an ? "#b86f00" : "#1f8a56"
    readonly property var fristen: [[1, "nach 1 Stunde"], [4, "nach 4 Stunden"], [12, "nach 12 Stunden"], [0, "nie, nur mit dem Knopf"]]
    spacing: 10

    component Satz: Schrift { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; color: Thema.neben }

    // ---- Der Stand und der eine Knopf
    RowLayout {
        visible: !feld.karte.einstellen
        Layout.rightMargin: feld.karte.knopfplatz
        spacing: 12
        Rectangle {
            implicitWidth: 42; implicitHeight: 42; radius: 21
            color: feld.farbe
            Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
            Bild { anchors.centerIn: parent; width: 24; height: 24; zeichen: feld.f.verbunden ? "auge" : feld.an ? "schlossauf" : "schloss"; farbe: "#ffffff" }
        }
        Schrift {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.weight: Font.DemiBold
            font.pixelSize: 16
            text: !feld.f.eingerichtet && !feld.an ? "Hilfe aus der Ferne" : feld.f.verbunden ? "Jemand ist verbunden" : feld.an ? "Zugriff ist erlaubt" : "Zugriff ist aus"
            Accessible.role: Accessible.AlertMessage
            Accessible.name: text
        }
    }
    ColumnLayout {
        visible: !feld.karte.einstellen && (feld.f.eingerichtet || feld.an)
        spacing: 10
        Satz { visible: !feld.an; text: feld.wer ? "Niemand sieht deinen Bildschirm. Brauchst du Hilfe von " + feld.wer + "? Dann klick hier." : "Niemand sieht deinen Bildschirm. Brauchst du Hilfe? Dann klick hier." }
        Satz { visible: feld.f.stand === "startet" && !feld.beschaeftigt; text: "RustDesk startet noch …" }
        Satz { visible: feld.f.stand === "an" && !feld.f.verbunden; text: feld.wer ? feld.wer + " kann jetzt deinen Bildschirm sehen und deine Maus bewegen." : "Wer das Passwort kennt, kann jetzt deinen Bildschirm sehen und deine Maus bewegen." }
        Satz { visible: feld.f.verbunden; text: feld.wer ? "Ist das nicht " + feld.wer + "? Dann beende den Zugriff sofort." : "Kennst du die Person nicht? Dann beende den Zugriff sofort." }
        Knopf {
            id: schalter
            Layout.fillWidth: true
            padding: 12
            mittig: true
            betont: true
            enabled: !feld.beschaeftigt && feld.f.geht
            bild: feld.an ? "schloss" : "schlossauf"
            text: feld.f.tut === "an" ? "Wird erlaubt …" : feld.f.tut === "aus" ? "Wird beendet …" : feld.an ? "Zugriff beenden" : "Zugriff erlauben"
            onClicked: Widgets.fernhilfeSchalte(!feld.an, feld.karte.o.stunden)
        }
        Satz { visible: feld.an && text !== ""; text: feld.f.um ? "Endet um " + feld.f.um + " Uhr von selbst." : feld.f.frist ? "Endet von selbst, sobald niemand mehr verbunden ist." : "" }
        Satz { visible: !feld.an; font.pixelSize: 13; text: "Ruft dich jemand Fremdes an und will, dass du hier klickst? Leg auf." }
    }

    // ---- Noch nicht eingerichtet
    Satz { visible: !feld.f.geht && !feld.f.eingerichtet; text: "Das geht auf diesem Rechner nicht. Die Fernhilfe braucht ein Linux mit systemd, zum Beispiel Linux Mint." }
    ColumnLayout {
        visible: feld.f.geht && !feld.f.eingerichtet && !feld.karte.einstellen && !feld.an
        spacing: 10
        Satz { text: "Jemand, dem du vertraust, sieht deinen Bildschirm und hilft dir. Du entscheidest mit einem Klick, wann das geht." }
        Satz { visible: !feld.formular; text: "Das Einrichten macht am besten die Person, die dir helfen soll." }
        Knopf { visible: !feld.formular; betont: true; text: "Einrichten"; onClicked: { feld.formular = true; name.forceActiveFocus(); } }
    }

    // ---- Einrichten und später ändern
    ColumnLayout {
        id: form
        visible: feld.f.geht && (feld.karte.einstellen || feld.formular && !feld.f.eingerichtet)
        spacing: 8
        readonly property bool neu: !feld.f.eingerichtet
        readonly property bool taugt: wort.text.trim().length >= 8 || wort.text === "" && feld.f.vorhanden && neu
        function los() { if (!taugt || feld.beschaeftigt) return; feld.karte.setze("helfer", name.text.trim()); Widgets.fernhilfeEinrichten(wort.text); }
        Schrift { text: "Wer hilft?"; font.pixelSize: 13 }
        Eingabe { id: name; Layout.fillWidth: true; maximumLength: 30; placeholderText: "Name, zum Beispiel Lena"; Accessible.name: "Wer hilft?"; Component.onCompleted: text = feld.karte.o.helfer; onEditingFinished: feld.karte.setze("helfer", text.trim()); onAccepted: if (form.neu) wort.forceActiveFocus() }
        Schrift { text: "Zugriff endet von selbst"; font.pixelSize: 13 }
        Auswahl {
            Layout.fillWidth: true
            Accessible.name: "Zugriff endet von selbst"
            model: feld.fristen.map(x => x[1])
            currentIndex: feld.fristen.findIndex(x => x[0] === feld.karte.o.stunden)
            onActivated: i => feld.karte.setze("stunden", feld.fristen[i][0])
        }
        Schrift { text: form.neu ? "Passwort für den Helfer" : "Neues Passwort für den Helfer"; font.pixelSize: 13 }
        RowLayout {
            spacing: 6
            Eingabe {
                id: wort
                Layout.fillWidth: true
                maximumLength: 64
                enabled: !feld.beschaeftigt
                echoMode: zeigen.checked ? TextInput.Normal : TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                placeholderText: "Mindestens 8 Zeichen"
                Accessible.name: "Passwort für den Helfer"
                onAccepted: form.los()
            }
            Knopf { padding: 8; text: "Vorschlag"; enabled: !feld.beschaeftigt; onClicked: { wort.text = Widgets.fernhilfeWort(); zeigen.checked = true; } }
        }
        Umschalter { id: zeigen; text: "Passwort zeigen" }
        Satz { visible: wort.text !== "" || form.neu && !feld.f.vorhanden; text: "Damit meldet sich der Helfer an. Schreib es auf, denn hier steht es später nicht mehr." }
        Satz { visible: form.neu && feld.f.vorhanden && wort.text === ""; text: "RustDesk ist schon da. Bleibt das Feld leer, gilt das bisherige Passwort weiter." }
        Knopf {
            visible: form.neu || wort.text !== ""
            betont: true
            enabled: form.taugt && !feld.beschaeftigt
            text: feld.richtet ? "Wird eingerichtet …" : form.neu ? "Einrichten" : "Passwort ändern"
            onClicked: form.los()
        }
        Satz { visible: form.neu; font.pixelSize: 13; text: "Rastona lädt dafür RustDesk, ein freies Programm, etwa 25 MB. Das System fragt einmal nach dem Passwort des Rechners." }
    }
    Connections { target: Widgets; function onFernhilfeGeaendert() { if (!feld.beschaeftigt && feld.f.eingerichtet && feld.f.fehler === "" && feld.wartet) { feld.wartet = false; feld.formular = false; wort.text = ""; zeigen.checked = false; feld.karte.einstellen = true; } if (feld.f.tut === "einrichten") feld.wartet = true; } }
    property bool wartet: false

    // ---- Was der Helfer braucht
    ColumnLayout {
        visible: feld.karte.einstellen && feld.f.eingerichtet
        spacing: 4
        Schrift { text: "So verbindet sich der Helfer"; font.pixelSize: 13 }
        Satz { text: "Auf dem eigenen Rechner oder Handy RustDesk öffnen. Dort diese Nummer und das Passwort eintippen:" }
        Schrift { text: feld.f.nummer.replace(/(\d)(?=(\d{3})+$)/g, "$1 "); font.pixelSize: 24; Accessible.name: "Nummer dieses Rechners: " + text }
        Knopf { visible: feld.f.alt; Layout.topMargin: 6; bild: "runterladen"; enabled: !feld.beschaeftigt; text: feld.f.tut === "neu" ? "Wird geladen …" : "RustDesk aktualisieren"; onClicked: Widgets.fernhilfeErneuern() }
    }
    Schrift { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; font.weight: Font.DemiBold; text: feld.f.fehler; Accessible.role: Accessible.AlertMessage }
}
