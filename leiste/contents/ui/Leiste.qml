import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.clipboard as Ablage
import "Tipps.js" as Tipps

Item {
    id: leiste

    property var skin: null
    property bool hochkant: false
    signal zeige(string bereich)
    readonly property var l: skin ? skin.leiste : null
    readonly property var a: skin ? skin.ablage : null
    readonly property var w: skin ? skin.werte : null
    readonly property int dicke: hochkant ? width : height
    readonly property alias programme: aufgaben  // eigener Name, sonst meint „aufgaben: aufgaben“ im Symbol sich selbst
    readonly property var tipps: Plasmoid.configuration.tippsAn ? Tipps.passende(Plasmoid.configuration.gelernt, reihe.count) : []

    Layout.fillWidth: !hochkant
    Layout.fillHeight: hochkant
    Layout.minimumWidth: hochkant ? 0 : 300
    Layout.minimumHeight: hochkant ? 300 : 0

    // ------------------------------------------------ Lichtschein unter der Maus
    HoverHandler { id: maus }
    Shape {
        id: schein
        readonly property real r: leiste.w ? leiste.w.mausgroesse : 190
        visible: opacity > 0
        opacity: maus.hovered && leiste.w && leiste.w.mausglanz > 0 ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: leiste.w ? Math.round(1.6 * leiste.w.tempo) : 160 } }
        // Reicht bis unter den Startknopf und die Uhr, damit der Schein keine harte Kante bekommt.
        property point anfang: Qt.point(0, 0)
        property point ende: Qt.point(0, 0)
        Connections {
            target: maus
            function onHoveredChanged() {
                const fenster = leiste.Window.window;
                if (maus.hovered && fenster) {
                    const p = leiste.mapToItem(null, 0, 0);
                    const rand = 12;
                    schein.anfang = leiste.hochkant ? Qt.point(0, Math.max(0, p.y - rand)) : Qt.point(Math.max(0, p.x - rand), 0);
                    schein.ende = leiste.hochkant ? Qt.point(0, Math.max(0, fenster.height - p.y - leiste.height - rand))
                                                  : Qt.point(Math.max(0, fenster.width - p.x - leiste.width - rand), 0);
                }
            }
        }
        x: -anfang.x
        y: -anfang.y
        z: -1
        width: leiste.width + anfang.x + ende.x
        height: leiste.height + anfang.y + ende.y
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: leiste.hochkant ? leiste.width / 2 : maus.point.position.x + schein.anfang.x
                centerY: leiste.hochkant ? maus.point.position.y + schein.anfang.y : leiste.height * .2
                focalX: centerX; focalY: centerY
                centerRadius: schein.r
                GradientStop { position: 0; color: leiste.w ? Qt.alpha(leiste.w.mausfarbe, leiste.w.mausglanz / 100) : "transparent" }
                GradientStop { position: 1; color: "transparent" }
            }
            startX: 0; startY: 2
            PathLine { x: schein.width; y: 2 }
            PathLine { x: schein.width; y: schein.height - 2 }
            PathLine { x: 0; y: schein.height - 2 }
        }
    }

    // ------------------------------------------------ Hilfe, solange Win gehalten wird
    // Eigener Loader: Fehlt der Baustein von Plasma, läuft die Leiste trotzdem.
    Loader {
        id: hilfe
        active: leiste.w !== null && leiste.w.tastenhilfe
        source: "Tastenhilfe.qml"
        Binding { target: hilfe.item; property: "skin"; value: leiste.skin; when: hilfe.item !== null }
        Binding { target: hilfe.item; property: "verzug"; value: leiste.w ? leiste.w.hilfeverzug : 700; when: hilfe.item !== null }
    }

    // Win+1 bis Win+9
    function oeffne(nummer) {
        const symbol = reihe.itemAt(nummer);
        if (symbol) {
            symbol.druecken();
        }
    }

    // ------------------------------------------------ Fenster und Programme
    TaskManager.VirtualDesktopInfo { id: flaechen }
    TaskManager.ActivityInfo { id: aktivitaeten }
    TaskManager.TasksModel {
        id: aufgaben
        virtualDesktop: flaechen.currentDesktop
        activity: aktivitaeten.currentActivity
        filterByVirtualDesktop: true
        filterByActivity: true
        groupMode: TaskManager.TasksModel.GroupApplications
        groupInline: false
        sortMode: TaskManager.TasksModel.SortManual
        launchInPlace: true
        separateLaunchers: false
        launcherList: Plasmoid.configuration.programme
        onLauncherListChanged: Plasmoid.configuration.programme = launcherList
    }

    GridLayout {
        anchors.fill: parent
        flow: leiste.hochkant ? GridLayout.TopToBottom : GridLayout.LeftToRight
        rows: leiste.hochkant ? -1 : 1
        columns: leiste.hochkant ? 1 : -1
        rowSpacing: leiste.hochkant ? 4 : 0
        columnSpacing: 4

        Suche {
            visible: leiste.l !== null && leiste.l.suche !== "keine" && !leiste.hochkant
            skin: leiste.skin
            Layout.fillHeight: true
        }

        Repeater {
            id: reihe
            model: aufgaben
            delegate: Symbol {
                skin: leiste.skin
                hochkant: leiste.hochkant
                dicke: leiste.dicke
                aufgaben: leiste.programme
                nummeriert: hilfe.item !== null && hilfe.item.sichtbar
            }
        }

        Item {
            id: mitte
            Layout.fillWidth: true
            Layout.fillHeight: true
            readonly property bool passt: !leiste.hochkant && tipp.implicitWidth + (funki.visible ? 2 * funki.width + 12 : 0) <= width
            Image {
                id: funki
                visible: leiste.w !== null && leiste.w.figur === true
                width: Math.min(52, leiste.dicke - 14)
                height: width
                source: "../bilder/funki.svg"
                sourceSize: Qt.size(104, 104)
                fillMode: Image.PreserveAspectFit
                x: tipp.visible ? tipp.x - width - 6 : (parent.width - width) / 2
                readonly property real ruhe: leiste.hochkant ? parent.height - height - 48 : (parent.height - height) / 2
                y: ruhe
                Accessible.role: Accessible.Button
                Accessible.name: "Funki: Trick-Sammlung zeigen"
                Accessible.onPressAction: leiste.zeige("tricks")
                MouseArea {
                    anchors.fill: parent
                    onClicked: leiste.zeige("tricks")
                }
                PlasmaCore.ToolTipArea {
                    anchors.fill: parent
                    mainText: "Funki"
                    subText: "Zeigt dir deine Tricks"
                }
                // Ein kleiner Hüpfer, wenn ein neuer Tipp kommt
                SequentialAnimation {
                    id: huepfer
                    NumberAnimation { target: funki; property: "y"; to: funki.ruhe - 8; duration: leiste.w ? Math.round(1.6 * leiste.w.tempo) : 160; easing.type: Easing.OutQuad }
                    NumberAnimation { target: funki; property: "y"; to: funki.ruhe; duration: leiste.w ? Math.round(1.6 * leiste.w.tempo) : 160; easing.type: Easing.InQuad }
                    onStopped: funki.y = Qt.binding(() => funki.ruhe)
                }
                Connections {
                    target: tipp
                    function onJetztChanged() { huepfer.restart(); }
                }
            }
            Tipp {
                id: tipp
                anchors.centerIn: parent
                skin: leiste.skin
                passend: leiste.tipps
                visible: skin !== null && passend.length > 0 && mitte.passt
                hoehe: Math.min(leiste.dicke - 10, 44)
            }
            // Kein Platz für den ganzen Satz (senkrechte oder volle Leiste): ein Knopf, der ihn aufklappt.
            Rectangle {
                id: knopf
                visible: leiste.skin !== null && leiste.tipps.length > 0 && !mitte.passt
                anchors.horizontalCenter: parent.horizontalCenter
                y: leiste.hochkant ? parent.height - height - 6 : (parent.height - height) / 2
                width: 32; height: 32
                radius: tipp.radius > 0 ? 16 : 0
                color: tipp.color
                border.width: tipp.border.width
                border.color: tipp.border.color
                Accessible.role: Accessible.Button
                Accessible.name: "Tipp zeigen"
                Accessible.onPressAction: zettel.visible = !zettel.visible
                Kirigami.Icon {
                    anchors.centerIn: parent
                    width: 18; height: 18
                    source: "help-hint"
                    isMask: true
                    color: tipp.t ? tipp.t.text : "black"
                }
                MouseArea {
                    anchors.fill: parent
                    onClicked: zettel.visible = !zettel.visible
                }
            }
            // So breit wie die Leiste, damit der Zettel neben ihr aufgeht und nicht darunter liegt.
            Item {
                id: anker
                x: leiste.hochkant ? 0 : knopf.x
                y: leiste.hochkant ? knopf.y : 0
                width: leiste.hochkant ? mitte.width : knopf.width
                height: leiste.hochkant ? knopf.height : mitte.height
            }
            PlasmaCore.Dialog {
                id: zettel
                visualParent: anker
                location: Plasmoid.location
                hideOnWindowDeactivate: true
                backgroundHints: PlasmaCore.Dialog.NoBackground
                mainItem: Tipp {
                    skin: leiste.skin
                    passend: leiste.tipps
                    hoehe: 44
                    onPassendChanged: if (passend.length === 0) zettel.visible = false
                }
            }
        }

        Repeater {
            model: Ablage.HistoryModel { id: verlauf }
            delegate: AblageFeld {
                skin: leiste.skin
                hochkant: leiste.hochkant
                dicke: leiste.dicke
                eng: leiste.width < 1500
                visible: leiste.a !== null && index < leiste.a.anzahl
                onEinsetzen: kennung => verlauf.moveToTop(kennung)
            }
        }
    }
}
