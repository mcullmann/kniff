import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import "../dateien"

// Handy und Rechner verbinden. Die Startseite fragt, was man möchte, nicht, welche Technik dahintersteckt.
Window {
    id: fenster
    readonly property var w: D.w
    readonly property string seite: w.seite
    readonly property var geraete: JSON.parse(D.geraete)
    readonly property var gekoppelt: geraete.filter(g => g.gekoppelt)
    readonly property var geraet: geraete.find(g => g.id === w.ziel) || null
    readonly property bool apfel: w.welches === "iphone"
    readonly property bool rechner: w.welches === "rechner"
    // Auf der Seite zum Verbinden zählt nur, worum es dort geht: Handys oder andere Rechner
    readonly property var passende: geraete.filter(g => g.rechner === rechner)
    readonly property bool steht: passende.some(g => g.gekoppelt && g.nah)
    readonly property string fuerWindows: ["TCP", "UDP"].map(p => "New-NetFirewallRule -DisplayName 'KDE Connect " + p + "' -Direction Inbound -Protocol " + p + " -LocalPort 1714-1764 -Profile Private -RemoteAddress LocalSubnet -Action Allow").join("; ")
    property bool trennen: false
    readonly property var lauf: w.bildlauf
    readonly property bool webcam: seite === "webcam"
    // Bild und Kamera von Android: Handy steckt am Kabel und hat den Rechner erlaubt
    readonly property bool bereit: w.bild.lage === "da"
    readonly property bool bildseite: seite === "schirm" || seite === "webcam"
    readonly property bool android: bildseite && !apfel
    readonly property bool bildlaeuft: lauf.stand === "laeuft" || lauf.stand === "startet"
    title: "Handy"
    width: 660
    minimumWidth: 560
    height: 600
    minimumHeight: 420
    color: F.rahmen
    visible: true
    onClosing: Qt.quit()
    onSeiteChanged: { roller.contentY = 0; trennen = false; }

    Shortcut { sequence: "Esc"; onActivated: fenster.seite === "start" ? fenster.close() : D.oeffne("start") }
    Shortcut { sequence: "Alt+Left"; enabled: fenster.seite !== "start"; onActivated: D.oeffne("start") }

    component Absatz: T { Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone; font.pixelSize: 14; lineHeight: 1.15 }
    component Neben: Absatz { color: F.neben; font.pixelSize: 13 }
    component Titel: Absatz { font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1 }
    component Fett: Absatz { font.pixelSize: 16; font.weight: Font.DemiBold; lineHeight: 1 }
    component Karte: Rectangle {
        default property alias kinder: innen.data
        property bool wichtig: false
        Layout.fillWidth: true
        implicitHeight: innen.implicitHeight + 28
        radius: F.ecke; color: F.karte
        border { color: wichtig ? F.akzent : F.linie; width: wichtig ? 2 : 1 }
        ColumnLayout { id: innen; x: 16; y: 14; width: parent.width - 32; spacing: 10 }
    }
    // Große Fläche der Startseite: Zeichen, Frage, ein Satz, Knöpfe
    component Weg: Karte {
        id: weg
        property string zeichen
        property string name
        property string text
        property list<Item> knoepfe
        property bool ohne: false
        RowLayout {
            spacing: 16
            Rectangle {
                Layout.alignment: Qt.AlignTop
                implicitWidth: 52; implicitHeight: 52; radius: 26; color: Qt.alpha(F.akzent, .16)
                Z { anchors.centerIn: parent; width: 28; height: 28; zeichen: weg.zeichen; farbe: F.akzentwort }
            }
            ColumnLayout {
                spacing: 6
                Fett { text: weg.name }
                Neben { text: weg.text }
                Row { visible: weg.knoepfe.length > 0 && !weg.ohne; Layout.topMargin: 6; spacing: 10; children: weg.knoepfe }
            }
        }
    }
    component Schritt: RowLayout {
        id: schritt
        property int nr
        property string text
        property bool getan: false
        default property alias kinder: rest.data
        spacing: 12
        Rectangle {
            Layout.alignment: Qt.AlignTop
            implicitWidth: 28; implicitHeight: 28; radius: 14; color: schritt.getan ? F.akzent : Qt.alpha(F.akzent, .18)
            T { visible: !schritt.getan; anchors.centerIn: parent; text: schritt.nr; font.pixelSize: 14; font.weight: Font.Bold; color: F.akzentwort }
            Z { visible: schritt.getan; anchors.centerIn: parent; zeichen: "haken"; farbe: F.akzenttext; strich: 2.4 }
        }
        ColumnLayout {
            id: rest
            Layout.topMargin: 4
            spacing: 10
            Absatz { text: schritt.text }
        }
    }
    component Code: Rectangle {
        property alias source: muster.source
        implicitWidth: 236; implicitHeight: width; radius: 10; color: "white"
        border.color: F.linie
        Accessible.role: Accessible.Graphic
        Accessible.name: "QR-Code für die Kamera des Handys"
        Image { id: muster; anchors.fill: parent; anchors.margins: 4; sourceSize: Qt.size(width * 2, height * 2); smooth: false; fillMode: Image.PreserveAspectFit }
    }
    component Lampe: RowLayout {
        id: lampe
        property bool an
        property string text
        spacing: 8
        Rectangle { implicitWidth: 10; implicitHeight: 10; radius: 5; color: lampe.an ? "#22b573" : Qt.alpha(F.text, .28) }
        Absatz { text: lampe.text }
    }
    component Firewallkarte: Karte {
        visible: w.firewall !== ""
        wichtig: true
        Fett { text: "Die Firewall lässt " + (fenster.seite === "kde" && fenster.rechner ? "den anderen Rechner" : "dein Handy") + " noch nicht herein" }
        Absatz { text: "Soll Rastona sie dafür öffnen? Das gilt nur für die Verbindung mit Handys und anderen Rechnern und nur in dem Netz, in dem du gerade bist. Mach das zuhause, nicht im Café oder Hotel. Hier kannst du sie jederzeit wieder schließen." }
        Row { spacing: 10; Knopf { text: fenster.seite === "kde" && fenster.rechner ? "Firewall öffnen" : "Für Handys öffnen"; betont: true; onClicked: D.firewallAuf(true) } }
    }

    component Hilfekarte: Karte {
        id: hilfe
        property string variante
        RowLayout {
            spacing: 12
            ColumnLayout {
                spacing: 1
                Fett { text: "Es klappt nicht?" }
                Neben { text: "Rastona sieht nach, woran es liegt, und sagt dir, was hilft." }
            }
            Knopf { text: "Fehler suchen"; onClicked: D.suche(hilfe.variante) }
        }
    }

    component Freigabekarte: Karte {
        id: freigabe
        property bool offen: false
        property string wohin
        T { text: "Muss ich am Router etwas freigeben?"; font.pixelSize: 14; color: F.akzentwort
            Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: freigabe.offen = !freigabe.offen
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: freigabe.offen = !freigabe.offen } }
        Absatz { visible: freigabe.offen; text: "Zu Hause meistens nicht. Und zum Internet hin nie: Handy und Rechner reden nur in eurem eigenen Netz miteinander." }
        Absatz { visible: freigabe.offen; text: "Nur wenn sie in getrennten Netzen sind, muss der Router sie zueinander lassen. Das ist oft so, wenn das Handy im Gäste-WLAN ist. Am einfachsten: Nimm für beide dasselbe WLAN." }
        Absatz { visible: freigabe.offen; text: "Manche WLANs trennen alle Geräte voneinander, auch im selben Netz. Das heißt „Geräteisolation“. Dann muss der Router genau diese beiden Geräte zueinander lassen." }
        Absatz { visible: freigabe.offen && !D.erweitert; text: "Die genauen Angaben für den Router stehen hier, wenn in den Einstellungen „Für Experten“ an ist." }
        Neben { visible: freigabe.offen && D.erweitert; text: freigabe.wohin }
        Row { visible: freigabe.offen && D.erweitert; Knopf { text: "Angaben kopieren"; onClicked: D.kopiere(freigabe.wohin) } }
    }

    Flickable {
        id: roller
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: fuss.top }
        contentHeight: inhalt.implicitHeight + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ColumnLayout {
            id: inhalt
            x: 24; y: 22
            width: parent.width - 48
            spacing: 14

            Karte {
                visible: w.zeile !== ""
                Absatz { text: w.zeile; font.weight: Font.DemiBold; color: F.akzentwort }
                RowLayout {
                    visible: w.befehl !== ""
                    Absatz { text: w.befehl; font.family: "monospace" }
                    Knopf { text: "Kopieren"; onClicked: D.kopiere(w.befehl) }
                }
            }

            // ==================================================== Start
            Titel { visible: fenster.seite === "start"; text: "Was möchtest du mit deinem Handy machen?" }
            Repeater {
                model: fenster.seite === "start" ? fenster.gekoppelt : []
                Karte {
                    id: eigen
                    required property var modelData
                    RowLayout {
                        spacing: 12
                        Z { width: 26; height: 26; zeichen: eigen.modelData.rechner ? "monitor" : "handy"; farbe: F.akzentwort; Layout.preferredWidth: 26; Layout.preferredHeight: 26 }
                        ColumnLayout {
                            spacing: 1
                            Fett { text: eigen.modelData.name }
                            Neben { text: !eigen.modelData.nah ? "Gerade nicht erreichbar" : "Verbunden" + (eigen.modelData.akku >= 0 ? " · Akku " + eigen.modelData.akku + " %" + (eigen.modelData.laedt ? ", lädt" : "") : "") }
                        }
                        Knopf { visible: eigen.modelData.nah; text: "Datei schicken"; betont: true; onClicked: D.schicke(eigen.modelData.id) }
                        Knopf { text: "Mehr"; Accessible.name: "Mehr zu " + eigen.modelData.name; onClicked: D.zeigeGeraet(eigen.modelData.id) }
                    }
                }
            }
            Repeater {
                model: fenster.geraete.filter(g => g.fragt)
                Karte {
                    id: anfrage
                    required property var modelData
                    wichtig: true
                    Fett { text: "„" + anfrage.modelData.name + "“ möchte sich verbinden" }
                    Absatz { text: anfrage.modelData.code ? (anfrage.modelData.rechner ? "Steht auf dem anderen Rechner derselbe Code?" : "Steht auf dem Handy derselbe Code?") : anfrage.modelData.rechner ? "Gehört der Rechner dir?" : "Ist das dein Handy?" }
                    T { visible: text !== ""; text: anfrage.modelData.code; font.pixelSize: 26; font.weight: Font.Bold; font.letterSpacing: 3 }
                    Row {
                        spacing: 10
                        Knopf { text: "Ja, verbinden"; betont: true; onClicked: D.antworte(anfrage.modelData.id, true) }
                        Knopf { text: "Nein"; onClicked: D.antworte(anfrage.modelData.id, false) }
                    }
                }
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "bild"; name: "Fotos und Dateien schicken"
                text: "Geht mit jedem Handy und ohne App, in beide Richtungen. Du liest nur einen Code mit der Kamera."
                knoepfe: [Knopf { text: "Code zeigen"; betont: true; focus: true; onClicked: D.oeffne("teilen") }]
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "glocke"; name: "Meldungen vom Handy hier lesen"
                text: "Nachrichten und Anrufe erscheinen auf dem Bildschirm des Rechners."
                knoepfe: [Knopf { text: "Ich habe ein iPhone"; onClicked: D.oeffne("iphone") }, Knopf { text: "Ich habe Android"; onClicked: D.waehle("android") }]
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "monitor"; name: "Mit einem anderen Rechner teilen"
                text: "Auf dem einen kopieren, auf dem anderen einfügen. Dateien gehen auch. Der andere kann auch Windows haben."
                knoepfe: [Knopf { text: "Rechner verbinden"; onClicked: D.waehle("rechner") }]
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "handy"; name: "Den Handy-Bildschirm hier zeigen"
                text: "Fotos und Videos groß ansehen oder das Handy mit der Maus bedienen. Android mit Kabel, iPhone über das WLAN."
                knoepfe: [Knopf { text: "Bildschirm zeigen"; onClicked: D.oeffne("schirm") }]
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "kamera"; name: "Das Handy als Webcam und Mikrofon"
                text: "Für Videoanrufe am Rechner, wenn dort keine gute Kamera ist. Geht mit Android und Kabel."
                knoepfe: [Knopf { text: "Als Webcam und Mikrofon nutzen"; onClicked: D.oeffne("webcam") }]
            }
            Weg {
                visible: fenster.seite === "start"
                zeichen: "runterladen"; name: "Mit dem Kabel"
                text: w.kabel.length ? "Angeschlossen: " + w.kabel.join(", ") : "Für viele Fotos auf einmal. Stecke das Handy an und entsperre es. Tippe dann auf „Vertrauen“ (iPhone) oder auf „Dateien übertragen“ (Android)."
                ohne: w.kabel.length === 0
                knoepfe: [Knopf { text: "Handy öffnen"; betont: true; onClicked: D.oeffneKabel(0) }]
            }

            Hilfekarte { visible: fenster.seite === "start"; variante: "" }

            // ==================================================== Ohne App
            Titel { visible: fenster.seite === "teilen"; text: w.da ? "Dein Handy ist da" : "Lies den Code mit der Kamera deines Handys" }
            Karte {
                visible: fenster.seite === "teilen" && !w.netz
                wichtig: true
                Fett { text: "Der Rechner ist in keinem Heimnetz" }
                Absatz { text: "Verbinde ihn mit demselben WLAN wie dein Handy und versuche es noch einmal." }
                Row { Knopf { text: "Noch einmal"; betont: true; onClicked: D.oeffne("teilen") } }
            }
            Firewallkarte { visible: fenster.seite === "teilen" && w.firewall !== "" }
            RowLayout {
                visible: fenster.seite === "teilen" && w.netz
                spacing: 22
                Code { Layout.alignment: Qt.AlignTop; source: w.code }
                ColumnLayout {
                    Layout.alignment: Qt.AlignTop
                    spacing: 12
                    Schritt { nr: 1; text: "Handy ins selbe WLAN wie der Rechner bringen."; getan: w.da }
                    Schritt { nr: 2; text: "Kamera öffnen, auf den Code halten und den Link antippen."; getan: w.da }
                    Schritt { nr: 3; text: "Auf dem Handy Fotos oder Dateien aussuchen."; getan: w.angekommen.length > 0 }
                    Neben { text: "Das geht nur, solange diese Seite offen ist. Zeige den Code niemandem, dem du nichts schicken willst." }
                }
            }
            Karte {
                visible: fenster.seite === "teilen" && (w.laeuft !== "" || w.angekommen.length > 0)
                Fett { text: w.laeuft !== "" ? "Kommt gerade an" : w.angekommen.length === 1 ? "1 Datei ist angekommen" : w.angekommen.length + " Dateien sind angekommen" }
                Neben { text: w.laeuft || w.angekommen[w.angekommen.length - 1] || ""; wrapMode: Text.NoWrap; elide: Text.ElideMiddle }
                Rectangle {
                    visible: w.laeuft !== ""
                    Layout.fillWidth: true
                    implicitHeight: 8; radius: 4; color: Qt.alpha(F.text, .12)
                    Rectangle { width: parent.width * w.anteil; height: 8; radius: 4; color: F.akzent }
                }
                Row { visible: w.angekommen.length > 0; Knopf { text: "Ordner öffnen"; betont: true; onClicked: D.oeffneOrdner() } }
            }
            Karte {
                visible: fenster.seite === "teilen" && w.text !== ""
                Fett { text: "Text vom Handy" }
                Absatz { text: w.text; maximumLineCount: 8; elide: Text.ElideRight }
                Row {
                    spacing: 10
                    Knopf { visible: w.link; text: "Link öffnen"; betont: true; onClicked: D.oeffneLink() }
                    Knopf { text: "Kopieren"; betont: !w.link; onClicked: D.kopiere(w.text) }
                }
            }
            Karte {
                visible: fenster.seite === "teilen" && w.netz
                Fett { text: "Vom Rechner aufs Handy" }
                Neben { text: w.gaben.length || w.gabetext ? "Das liegt auf der Seite im Handy bereit:" : "Ziehe Dateien hierher oder suche sie aus. Sie erscheinen dann auf der Seite im Handy." }
                Repeater {
                    model: w.gaben
                    RowLayout {
                        required property var modelData
                        Absatz { text: modelData.name; wrapMode: Text.NoWrap; elide: Text.ElideMiddle }
                        Knopf { text: "Entfernen"; Accessible.name: modelData.name + " entfernen"; onClicked: D.nimmWeg(modelData.nr) }
                    }
                }
                Absatz { visible: w.gabetext !== ""; text: "„" + w.gabetext + "“"; maximumLineCount: 2; elide: Text.ElideRight }
                Row {
                    spacing: 10
                    Knopf { text: "Dateien aussuchen"; onClicked: D.gibDateien() }
                    Knopf { text: w.gabetext ? "Text wegnehmen" : "Kopierten Text dazulegen"; onClicked: D.gibText() }
                }
            }
            Hilfekarte { visible: fenster.seite === "teilen" && w.netz && !w.da; variante: "teilen" }
            Freigabekarte {
                visible: fenster.seite === "teilen" && w.netz && !w.da
                wohin: D.freigabe("teilen")
            }
            Karte {
                visible: fenster.seite === "teilen" && D.erweitert
                T { text: "Für Experten"; color: F.neben }
                RowLayout {
                    Absatz { text: "Sachen vom Handy landen in\n" + w.ordner }
                    Knopf { text: "Anderer Ordner"; onClicked: D.andererOrdner() }
                }
                RowLayout {
                    visible: w.adresse !== ""
                    Absatz { text: "Übertragen wird im Heimnetz unverschlüsselt (http), geschützt durch den Schlüssel in der Adresse." }
                    Knopf { text: "Adresse kopieren"; onClicked: D.kopiere(w.adresse) }
                }
                Flow {
                    visible: w.orte.length > 1
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: w.orte
                        Knopf { required property var modelData; text: modelData.name + " · " + modelData.ip; betont: modelData.ip === w.ip; onClicked: D.anderesNetz(modelData.ip) }
                    }
                }
            }
            Karte {
                visible: w.geoeffnet !== "" && (fenster.seite === "teilen" || fenster.seite === "kde")
                Neben { text: w.geoeffnet === "alle" ? "Die Firewall ist für Handys offen, auch in fremden WLANs. Sicherer ist es, sie nur für dein Netz zuhause zu öffnen." : "Die Firewall ist für Handys offen, aber nur in den Netzen, in denen du das erlaubt hast." }
                Row {
                    spacing: 10
                    Knopf { visible: w.geoeffnet === "alle"; text: "Nur für dieses Netz"; onClicked: D.firewallAuf(true) }
                    Knopf { text: "Firewall wieder schließen"; onClicked: D.firewallAuf(false) }
                }
            }

            // ==================================================== Text als Code
            Titel { visible: fenster.seite === "code"; text: w.codebild ? "Lies den Code mit der Kamera deines Handys" : w.codetext ? "Für einen Code ist der Text zu lang" : "Kopiere zuerst einen Text oder Link" }
            Code { visible: fenster.seite === "code" && w.codebild !== ""; Layout.alignment: Qt.AlignHCenter; implicitWidth: 330; source: w.codebild }
            Karte {
                visible: fenster.seite === "code"
                Absatz { visible: w.codetext !== ""; text: w.codetext; maximumLineCount: 4; elide: Text.ElideRight }
                Neben { text: w.codebild ? "Das Handy zeigt den Text oder öffnet den Link. Dafür braucht es kein gemeinsames WLAN." : w.codetext ? "Rastona kann ihn auf die Seite legen, die dein Handy öffnet." : "Zum Beispiel mit Strg + C. Klicke danach auf „Kopiertes zeigen“." }
                Row {
                    visible: w.codebild === ""
                    spacing: 10
                    Knopf { visible: w.codetext !== "" && !w.codebild; text: "So schicken"; betont: true; onClicked: D.codeStattdessen() }
                    Knopf { visible: w.codetext === ""; text: "Kopiertes zeigen"; betont: true; onClicked: D.zeigeCode(D.kopiertesJetzt()) }
                }
            }

            // ==================================================== App KDE Connect
            Titel { visible: fenster.seite === "kde"; text: fenster.rechner ? "Zwei Rechner verbinden" : fenster.apfel ? "iPhone mit der App „KDE Connect“" : "Android mit dem Rechner verbinden" }
            Neben { visible: fenster.seite === "kde" && fenster.apfel; text: "Die App teilt Dateien und Zwischenablage, aber nur, solange sie auf dem iPhone offen ist. Meldungen kann sie nicht weitergeben, das erlaubt Apple Apps nicht." }
            Neben { visible: fenster.seite === "kde" && fenster.rechner; text: "Danach teilen sie sich die Zwischenablage: Was du hier kopierst, kannst du dort einfügen, und umgekehrt. Kopierte Passwörter schickt dieser Rechner nicht mit." }
            Neben { visible: fenster.seite === "kde" && !fenster.apfel && !fenster.rechner; text: "Danach siehst du Meldungen am Rechner, schickst Dateien hin und her und teilst die Zwischenablage. Die App ist kostenlos und ohne Werbung." }
            Schritt {
                visible: fenster.seite === "kde"
                nr: 1; text: "Hilfsprogramm am Rechner einrichten"; getan: w.dienst
                Neben { visible: !w.dienst; text: w.holt ? "Wird eingerichtet. Das dauert ein paar Minuten …" : "Rastona holt „KDE Connect“ und fragt dich nach deinem Passwort." }
                Row { visible: !w.dienst; Knopf { text: "Einrichten"; betont: true; enabled: !w.holt; onClicked: D.richteEin() } }
            }
            Schritt {
                visible: fenster.seite === "kde"
                nr: 2; getan: fenster.rechner && fenster.steht
                text: fenster.rechner ? "Am anderen Rechner dasselbe machen" : "App „KDE Connect“ auf dem Handy holen. Der Code führt dich hin."
                Neben { visible: fenster.rechner; text: "Mit diesem Programm: Öffne dort „Handy“ und klicke auch auf „Rechner verbinden“." }
                Neben { visible: fenster.rechner; text: "Mit Windows: Hole im Microsoft Store das Programm „KDE Connect“ und öffne es. Fragt Windows nach der Firewall, erlaube private Netzwerke." }
                RowLayout {
                    visible: !fenster.rechner
                    spacing: 14
                    Code { implicitWidth: 150; source: D.laeden[fenster.apfel ? "iphone" : "android"].bild }
                    Neben { text: fenster.apfel ? "App Store" : "Google Play. Ohne Google gibt es sie auch bei F-Droid." }
                }
            }
            Firewallkarte { visible: fenster.seite === "kde" && w.dienst && w.firewall !== "" }
            Schritt {
                visible: fenster.seite === "kde" && w.dienst
                nr: 3; text: fenster.rechner ? "Lass diese Seite offen. Der andere Rechner erscheint hier, sobald er im selben Netz ist." : "App öffnen. Dein Handy erscheint hier, sobald es im selben WLAN ist."; getan: fenster.steht
                Repeater {
                    model: fenster.passende.filter(g => !g.fragt)
                    Karte {
                        id: nachbar
                        required property var modelData
                        wichtig: modelData.wartet
                        RowLayout {
                            Fett { text: nachbar.modelData.name }
                            T { visible: nachbar.modelData.gekoppelt; text: nachbar.modelData.nah ? "Verbunden" : "Nicht erreichbar"; color: F.neben }
                            Knopf { visible: !nachbar.modelData.gekoppelt && !nachbar.modelData.wartet; text: "Verbinden"; betont: true; Accessible.name: "Mit " + nachbar.modelData.name + " verbinden"; onClicked: D.kopple(nachbar.modelData.id) }
                            Knopf { visible: nachbar.modelData.wartet; text: "Abbrechen"; onClicked: D.antworte(nachbar.modelData.id, false) }
                        }
                        Absatz { visible: nachbar.modelData.wartet; text: (nachbar.modelData.rechner ? "Nimm die Anfrage jetzt am anderen Rechner an." : "Nimm die Anfrage jetzt auf dem Handy an.") + (nachbar.modelData.code ? " Dort muss derselbe Code stehen:" : "") }
                        T { visible: nachbar.modelData.wartet && text !== ""; text: nachbar.modelData.code; font.pixelSize: 26; font.weight: Font.Bold; font.letterSpacing: 3 }
                    }
                }
            }
            Karte {
                visible: fenster.seite === "kde" && w.dienst && !fenster.steht && w.gesperrt.length > 0
                wichtig: true
                Fett { text: "„" + (w.gesperrt[0] || "") + "“ ist da, lässt diesen Rechner aber nicht herein" }
                Absatz { text: "Meistens ist das die Firewall am anderen Gerät." }
                Absatz { text: "Windows: Öffne „Einstellungen“ und „Netzwerk und Internet“. Stelle dein Netz auf „Privates Netzwerk“. Suche danach im Startmenü nach „Firewall“, wähle „App durch die Firewall zulassen“ und setze bei „KDE Connect“ das Häkchen unter „Privat“." }
                Absatz { text: "Linux mit diesem Programm: Öffne dort „Handy“ und klicke auf den Knopf, der die Firewall öffnet." }
                RowLayout {
                    visible: D.erweitert
                    Neben { text: "Für Windows in der PowerShell als Administrator, nur für private Netze:\n" + fenster.fuerWindows }
                    Knopf { text: "Kopieren"; onClicked: D.kopiere(fenster.fuerWindows) }
                }
            }
            Karte {
                visible: fenster.seite === "kde" && fenster.rechner && fenster.steht
                Fett { text: "Fertig" }
                Absatz { text: "Kopiere hier etwas mit Strg + C und füge es am anderen Rechner mit Strg + V ein. Das geht mit Text, nicht mit Bildern." }
            }
            Karte {
                visible: fenster.seite === "kde" && w.dienst && !fenster.steht && D.erweitert
                T { text: "Für Experten"; color: F.neben }
                Neben { text: "Findet ihr euch nicht, zum Beispiel über ein VPN oder zwischen zwei Netzen, rufe das andere Gerät direkt an." + (w.ip ? " Dieser Rechner hat die Adresse " + w.ip + "." : "") }
                RowLayout {
                    spacing: 10
                    Feld { id: ziel; Layout.fillWidth: true; placeholderText: "Adresse, zum Beispiel 192.168.1.20"; Accessible.name: "Adresse des anderen Geräts"; onAccepted: D.rufeAn(text) }
                    Knopf { text: "Anrufen"; onClicked: D.rufeAn(ziel.text) }
                }
            }
            Schritt {
                visible: fenster.seite === "kde" && w.dienst && !fenster.apfel && !fenster.rechner && fenster.passende.some(g => g.gekoppelt)
                nr: 4; text: "Damit Meldungen ankommen: Öffne in der App dein Rechner-Symbol und erlaube dort den Zugriff auf Benachrichtigungen."
            }

            Freigabekarte {
                visible: fenster.seite === "kde" && w.dienst && !fenster.steht
                wohin: D.freigabe("android")
            }

            Hilfekarte { visible: fenster.seite === "kde" && w.dienst && !fenster.steht; variante: fenster.rechner ? "rechner" : "android" }

            // ==================================================== iPhone
            Titel { visible: fenster.seite === "iphone"; text: "Meldungen vom iPhone" }
            Absatz { visible: fenster.seite === "iphone"; text: "Das iPhone schickt sie über Bluetooth, wie an eine Uhr. Du brauchst keine App. Lesen kannst du alles, antworten nicht: Das lässt Apple nicht zu." }
            Karte {
                visible: fenster.seite === "iphone" && w.bluetooth.bluetooth === "fehlt"
                wichtig: true
                Fett { text: "Dieser Rechner hat kein Bluetooth" }
                Absatz { text: "Ein kleiner Bluetooth-Stecker für USB rüstet es nach. Fotos und Dateien gehen auch ohne." }
            }
            Schritt {
                visible: fenster.seite === "iphone" && w.bluetooth.bluetooth !== "fehlt"
                nr: 1; getan: w.bluetooth.name !== ""
                text: w.koppelt ? "Öffne am iPhone „Einstellungen“ und dann „Bluetooth“. Tippe auf „" + (w.bluetooth.rechner || w.rechner) + "“ und vergleiche die Zahl auf beiden Bildschirmen." : w.bluetooth.name !== "" ? "Gekoppelt mit „" + w.bluetooth.name + "“" : "Klicke auf „iPhone koppeln“. Der Rechner ist dann drei Minuten lang für dein iPhone zu sehen."
                Row { visible: w.bluetooth.name === ""; Knopf { text: w.koppelt ? "Der Rechner ist sichtbar …" : "iPhone koppeln"; betont: true; enabled: !w.koppelt; onClicked: D.kopplePhone() } }
            }
            Schritt {
                visible: fenster.seite === "iphone" && w.bluetooth.bluetooth !== "fehlt"
                nr: 2; getan: w.bluetooth.meldet
                text: "Fragt das iPhone, ob es Mitteilungen teilen darf, tippe auf „Erlauben“. Später findest du das unter „Bluetooth“ beim ⓘ neben dem Rechner: „Systemmitteilungen teilen“."
            }
            Karte {
                visible: fenster.seite === "iphone" && w.bluetooth.name !== ""
                RowLayout {
                    Absatz { text: "Meldungen vom iPhone zeigen" }
                    Schalter { an: w.iphonean; Accessible.name: "Meldungen vom iPhone zeigen"; onGeklickt: D.iphoneAn(!an) }
                }
                RowLayout {
                    visible: w.iphonean
                    ColumnLayout {
                        spacing: 1
                        Absatz { text: "Musik auf dem iPhone steuern" }
                        Neben { text: "Mit den Medientasten und dem Musik-Widget. Der Ton bleibt am iPhone." }
                    }
                    Schalter { an: w.musikan; Accessible.name: "Musik auf dem iPhone steuern"; onGeklickt: D.musikAn(!an) }
                }
                Lampe { visible: w.iphonean; an: w.bluetooth.meldet; text: w.bluetooth.meldet ? "Läuft. Neue Meldungen erscheinen hier am Rechner." : w.bluetooth.verbunden ? "Verbunden, aber das iPhone teilt noch keine Mitteilungen." : "Wartet, bis das iPhone in der Nähe ist." }
                Neben { visible: w.bluetooth.akku >= 0; text: "Akku vom iPhone: " + w.bluetooth.akku + " %" }
            }
            Karte {
                visible: fenster.seite === "iphone" && w.iphonean && w.apps.length > 0
                Fett { text: "Welche Apps dürfen sich hier melden?" }
                Neben { text: "In der Liste steht jede App, die sich schon einmal gemeldet hat." }
                Repeater {
                    model: w.apps
                    RowLayout {
                        id: app
                        required property var modelData
                        Absatz { text: app.modelData.name }
                        Schalter { an: app.modelData.an; Accessible.name: app.modelData.name; onGeklickt: D.appAn(app.modelData.id, !an) }
                    }
                }
            }
            Hilfekarte { visible: fenster.seite === "iphone" && (w.iphonean || w.bluetooth.bluetooth !== "an") && !w.bluetooth.meldet && !w.koppelt; variante: "iphone" }
            Karte {
                visible: fenster.seite === "iphone"
                Fett { text: "Was mit dem iPhone geht" }
                Repeater {
                    model: [[true, "Fotos, Videos und Dateien schicken, in beide Richtungen, ohne App"], [true, "Meldungen am Rechner lesen, über Bluetooth"], [true, "Musik steuern und Codes aus Nachrichten kopieren"],
                            [true, "Fotos mit dem Kabel holen"], [false, "Auf Nachrichten am Rechner antworten"], [false, "AirDrop"]]
                    RowLayout {
                        required property var modelData
                        spacing: 10
                        Z { zeichen: modelData[0] ? "haken" : "zu"; farbe: modelData[0] ? "#22b573" : F.neben; strich: 2.2; Layout.preferredWidth: 18; Layout.preferredHeight: 18 }
                        Absatz { text: modelData[1]; color: modelData[0] ? F.text : F.neben }
                    }
                }
                Row {
                    spacing: 10
                    Knopf { text: "Fotos schicken"; onClicked: D.oeffne("teilen") }
                    Knopf { visible: D.erweitert; text: "App „KDE Connect“"; onClicked: D.waehle("iphone") }
                }
            }

            // ==================================================== Bildschirm, Webcam und Mikrofon
            Titel { visible: fenster.bildseite; text: fenster.webcam ? "Dein Handy als Webcam und Mikrofon" : "Den Handy-Bildschirm hier zeigen" }
            Row {
                visible: fenster.seite === "schirm"
                spacing: 10
                Knopf { text: "Android"; betont: !fenster.apfel; onClicked: D.bildVon("android") }
                Knopf { text: "iPhone"; betont: fenster.apfel; onClicked: D.bildVon("iphone") }
            }
            Karte {
                visible: fenster.bildseite && fenster.lauf.stand === "fehler"
                wichtig: true
                Absatz { text: fenster.lauf.text || "" }
            }
            Karte {
                visible: fenster.bildseite && fenster.bildlaeuft
                wichtig: true
                Lampe { an: fenster.lauf.stand === "laeuft"; text: fenster.lauf.stand === "startet" ? "Startet …" : fenster.lauf.art === "webcam" ? "Die Webcam läuft" : fenster.lauf.art === "iphone" ? "Wartet auf dein iPhone oder zeigt es schon" : "Der Bildschirm ist zu sehen" }
                Absatz { visible: fenster.lauf.stand === "laeuft" && fenster.lauf.art === "webcam"
                    text: "Wähle jetzt im Programm für den Videoanruf als Kamera „Handy-Kamera“" + (w.mikro ? " und als Mikrofon „Handy-Mikrofon“" : "") + ". Steht sie dort nicht, schließe das Programm und öffne es noch einmal." }
                Absatz { visible: (fenster.lauf.text || "") !== ""; text: fenster.lauf.text || "" }
                Absatz { visible: fenster.lauf.art === "iphone"; text: "Am iPhone: Kontrollzentrum öffnen (von oben rechts wischen), auf „Bildschirmsynchronisierung“ (zwei Rechtecke) tippen und „" + w.rechner + "“ wählen. Das iPhone fragt nach diesem Code:" }
                T { visible: fenster.lauf.art === "iphone" && w.pin !== ""; text: w.pin; font.pixelSize: 30; font.weight: Font.Bold; font.letterSpacing: 6 }
                Neben { visible: fenster.lauf.art === "iphone"; text: "Lass dieses Fenster offen. Du kannst es klein machen." }
                Neben { visible: fenster.lauf.art === "schirm"; text: "Mit der Maus tippst und wischst du. Was du hier schreibst, landet im Handy. Ein Rechtsklick geht zurück." }
                Row {
                    spacing: 10
                    Knopf { text: "Beenden"; betont: true; onClicked: D.beendeBild() }
                    Knopf { visible: fenster.lauf.art === "webcam"; text: "Bild drehen"; onClicked: D.drehe() }
                }
            }
            Karte {
                visible: fenster.android && !w.bild.programm
                wichtig: true
                Fett { text: "Einmal ein kleines Programm holen" }
                Absatz { text: w.bild.holbar ? "Rastona lädt dafür „scrcpy“ aus dem Internet, 18 MB. Es ist kostenlos und offen. Ein Passwort braucht es nicht." : "Für diesen Prozessor gibt es „scrcpy“ nicht fertig. Hole es in der Softwareverwaltung, mindestens Fassung 2.2." }
                Row { visible: w.bild.holbar; Knopf { text: w.laedt >= 0 ? "Lädt … " + w.laedt + " %" : "Holen"; betont: true; enabled: w.laedt < 0; onClicked: D.holeBild() } }
            }
            Karte {
                visible: fenster.webcam && w.bild.programm && !w.bild.kamera
                wichtig: true
                Fett { text: "Einmal den Rechner vorbereiten" }
                Absatz { text: "Der Rechner bekommt eine zusätzliche Kamera mit dem Namen „Handy-Kamera“. Danach findet sie jedes Programm für Videoanrufe. Dafür braucht Rastona dein Passwort." }
                Row { Knopf { text: w.holt ? "Richtet ein …" : "Vorbereiten"; betont: true; enabled: !w.holt; onClicked: D.richteBildEin("webcam") } }
            }
            Karte {
                visible: fenster.webcam && w.secureboot
                wichtig: true
                Fett { text: "Dein Rechner lässt die Kamera noch nicht zu" }
                Absatz { text: "Er startet nur Teile, die er kennt. Das heißt „Secure Boot“ und schützt dich. Im Handbuch steht unter „Handy“, wie du ihm die Kamera einmal bekannt machst. Lass dir dabei am besten helfen." }
            }
            ColumnLayout {
                visible: fenster.android && w.bild.programm && !fenster.bildlaeuft
                spacing: 14
                Schritt {
                    nr: 1; getan: ["da", "frage", "warte", "rechte", "aus"].includes(w.bild.lage)
                    text: "Stecke dein Android-Handy mit dem Kabel an und entsperre es."
                    Neben { visible: w.bild.lage === "apfel"; text: fenster.webcam ? "Angesteckt ist ein iPhone. Als Webcam geht nur Android." : "Angesteckt ist ein iPhone. Wähle oben „iPhone“, das geht ohne Kabel." }
                    Neben { visible: w.bild.lage === "kein"; text: "Noch ist keins zu sehen. Manche Kabel können nur laden, dann nimm ein anderes." }
                }
                Schritt {
                    id: frei
                    nr: 2; getan: ["da", "frage"].includes(w.bild.lage)
                    text: "Schalte am Handy „USB-Debugging“ ein. Das machst du nur einmal."
                    Neben { visible: !frei.getan; text: "a) Öffne die Einstellungen und tippe auf „Über das Telefon“ (bei Samsung „Telefoninfo“, dann „Softwareinformationen“).\nb) Tippe siebenmal schnell auf „Build-Nummer“. Bei Xiaomi ist es die „OS-Version“. Das Handy sagt dann, dass du Entwickler bist.\nc) Geh zurück und suche oben in den Einstellungen nach „USB-Debugging“. Schalte es ein." }
                    Neben { visible: !frei.getan; text: "Geht es bei Samsung nicht? Dann schalte unter „Sicherheit und Datenschutz“ zuerst „Automatische Sperre“ aus." }
                }
                Schritt {
                    nr: 3; getan: w.bild.lage === "da"
                    text: "Das Handy fragt: „USB-Debugging zulassen?“ Hake „Von diesem Computer immer zulassen“ an und tippe auf „Zulassen“."
                    Neben { visible: w.bild.lage === "frage"; text: "Die Frage ist jetzt auf dem Handy. Siehst du sie nicht, zieh das Kabel ab und stecke es wieder an."; color: F.akzentwort }
                    Neben { visible: w.bild.lage === "rechte"; text: "Der Rechner darf noch nicht mit dem Handy sprechen. Zieh das Kabel ab und stecke es wieder an. Hilft das nicht, starte den Rechner neu."; color: F.akzentwort }
                }
            }
            Karte {
                visible: fenster.webcam && w.bild.programm && w.bild.kamera
                RowLayout {
                    Absatz { text: "Kamera" }
                    Knopf { text: "Vorne"; betont: w.kameraseite === "front"; onClicked: D.nimmKamera("front") }
                    Knopf { text: "Hinten"; betont: w.kameraseite === "back"; onClicked: D.nimmKamera("back") }
                }
                RowLayout {
                    ColumnLayout {
                        spacing: 1
                        Absatz { text: "Auch das Mikrofon vom Handy nehmen" }
                        Neben { text: "Benutze dabei Kopfhörer, sonst hören die anderen sich selbst." }
                    }
                    Schalter { an: w.mikro; Accessible.name: "Auch das Mikrofon vom Handy nehmen"; onGeklickt: D.mikroAn(!an) }
                }
            }
            Row {
                visible: fenster.android && w.bild.programm && !fenster.bildlaeuft && (!fenster.webcam || w.bild.kamera)
                Knopf { text: fenster.webcam ? "Webcam starten" : "Bildschirm zeigen"; betont: true; enabled: fenster.bereit; onClicked: D.zeigeBild(fenster.webcam ? "webcam" : "schirm") }
            }
            Karte {
                visible: fenster.android && w.bild.programm && !fenster.bildlaeuft
                Fett { text: "Ist das sicher?" }
                Absatz { text: "Mit „USB-Debugging“ darf ein Rechner am Kabel das Handy bedienen. Erlaube es deshalb nur deinem eigenen Rechner. Brauchst du es nicht mehr, schalte es am Handy wieder aus." }
            }
            Karte {
                visible: fenster.seite === "schirm" && fenster.apfel && !w.bild.uxplay
                wichtig: true
                Fett { text: "Einmal ein kleines Programm holen" }
                Absatz { text: "Rastona richtet dafür „UxPlay“ ein. Dafür braucht es dein Passwort." }
                Row { Knopf { text: w.holt ? "Richtet ein …" : "Einrichten"; betont: true; enabled: !w.holt; onClicked: D.richteBildEin("iphone") } }
            }
            Firewallkarte { visible: fenster.seite === "schirm" && fenster.apfel && w.bild.uxplay && w.firewall !== "" }
            Karte {
                visible: fenster.seite === "schirm" && fenster.apfel && w.bild.uxplay && !fenster.bildlaeuft
                Absatz { text: "iPhone und Rechner müssen im selben WLAN sein. Du siehst den Bildschirm hier und hörst den Ton. Bedienen kannst du das iPhone nur am iPhone selbst, das gibt Apple so vor." }
                Row { Knopf { text: "Bildschirm zeigen"; betont: true; onClicked: D.zeigeBild("iphone") } }
            }
            Karte {
                visible: fenster.webcam && D.erweitert && w.bild.kamera && !fenster.bildlaeuft
                Absatz { text: "Die Kamera „Handy-Kamera“ ist auch da, wenn kein Handy angesteckt ist. Du kannst sie wieder entfernen." }
                Row { Knopf { text: "Kamera entfernen"; enabled: !w.holt; onClicked: D.richteBildEin("weg") } }
            }

            // ==================================================== Ein verbundenes Handy
            Titel { visible: fenster.seite === "geraet"; text: fenster.geraet ? fenster.geraet.name : "Handy" }
            Flow {
                visible: fenster.seite === "geraet" && fenster.geraet !== null && fenster.geraet.nah
                Layout.fillWidth: true
                spacing: 10
                Knopf { text: "Datei schicken"; betont: true; onClicked: D.schicke(w.ziel) }
                Knopf { visible: !(fenster.geraet?.rechner ?? false); text: "Dateien auf dem Handy ansehen"; onClicked: D.durchsuche(w.ziel) }
                Knopf { text: "Kopiertes schicken"; onClicked: D.gibKopiertes(w.ziel) }
                Knopf { visible: fenster.geraet?.foto ?? false; text: w.fotografiert ? "Wartet auf das Foto …" : "Foto mit dem Handy machen"; enabled: !w.fotografiert; onClicked: D.macheFoto(w.ziel) }
                Knopf { visible: w.smsda && (fenster.geraet?.sms ?? false); text: "SMS lesen und schreiben"; onClicked: D.leseSms(w.ziel) }
                Knopf { visible: !(fenster.geraet?.rechner ?? false); text: "Handy klingeln lassen"; onClicked: D.klingle(w.ziel) }
            }
            Neben { visible: fenster.seite === "geraet" && fenster.geraet !== null && !fenster.geraet.nah; text: fenster.geraet?.rechner ? "Gerade nicht erreichbar. Ist der andere Rechner an und im selben Netz? Sobald er sich meldet, verbindet Rastona euch wieder." : "Gerade nicht erreichbar. Ist das Handy im selben WLAN? Sobald es sich meldet, verbindet Rastona euch wieder." }
            Karte {
                visible: fenster.seite === "geraet" && fenster.geraet !== null && !fenster.geraet.rechner && fenster.geraet.art !== "" && !fenster.apfel
                Fett { text: "Am Handy kopieren, hier einfügen" }
                Absatz { text: "Android erlaubt das nur mit einem Tipp: Kopiere am Handy. Ziehe dann die Leiste von oben herunter und tippe bei „KDE Connect“ auf „Zwischenablage senden“. Von hier zum Handy geht es von selbst." }
                Neben { visible: D.erweitert; text: "Ganz ohne Tipp geht es nach einer Freischaltung mit dem Kabel. Die Anleitung steht im Handbuch unter „Handy“." }
            }
            Karte {
                visible: fenster.seite === "geraet" && w.rechte.length > 0
                Fett { text: "Was es darf" }
                Repeater {
                    model: w.rechte.filter((r, i) => i < 6 || D.erweitert || r.id === "kdeconnect_mousepad")
                    RowLayout {
                        id: recht
                        required property var modelData
                        spacing: 12
                        ColumnLayout {
                            spacing: 1
                            Absatz { text: recht.modelData.name }
                            Neben { visible: text !== ""; text: recht.modelData.hilfe }
                        }
                        Schalter { an: recht.modelData.an; Accessible.name: recht.modelData.name; onGeklickt: D.erlaube(w.ziel, recht.modelData.id, !an) }
                    }
                }
            }
            Karte {
                visible: fenster.seite === "geraet"
                Absatz { text: fenster.trennen ? "Wirklich trennen? Danach müsst ihr euch neu verbinden." : fenster.geraet?.rechner ? "Dieser Rechner soll nicht mehr verbunden sein." : "Dieses Handy soll nicht mehr verbunden sein." }
                Row {
                    spacing: 10
                    Knopf { text: "Trennen"; rot: true; betont: fenster.trennen; onClicked: { if (fenster.trennen) D.trenne(w.ziel); else fenster.trennen = true; } }
                    Knopf { visible: fenster.trennen; text: "Doch nicht"; onClicked: fenster.trennen = false }
                }
            }
        }
    }
    DropArea {
        anchors.fill: roller
        enabled: fenster.seite === "teilen"
        onDropped: e => { if (e.hasUrls) D.gezogen(e.urls); }
        Rectangle { anchors.fill: parent; anchors.margins: 6; visible: parent.containsDrag; radius: F.ecke; color: Qt.alpha(F.akzent, .12); border { color: F.akzent; width: 3 } }
    }

    // Unten rechts immer derselbe Platz
    Rectangle {
        id: fuss
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 62; color: F.karte
        Rectangle { width: parent.width; height: 1; color: F.linie }
        RowLayout {
            anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
            Item { Layout.fillWidth: true }
            Knopf { visible: fenster.seite !== "start"; text: "Zurück"; onClicked: D.oeffne("start") }
            Knopf { text: "Schließen"; onClicked: fenster.close() }
        }
    }
}
