import QtQuick
import QtQuick.Layouts
import org.kde.coreaddons as KCoreAddons
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.private.kicker as Kicker

// Aufgeteilt wie in Windows 10: links alle Programme von A bis Z, rechts Kacheln. Wer lostippt, sucht.
FocusScope {
    id: menue
    required property var wurzel
    readonly property string art: wurzel.skin && wurzel.skin.werte ? wurzel.skin.werte.startkacheln : "ruhig"
    readonly property bool sucht: eingabe.text !== ""
    readonly property var favoriten: wurzel.programme.favoritesModel
    readonly property int ecken: wurzel.skin ? Math.min(wurzel.skin.symbole.radius, 12) : 4

    Layout.preferredWidth: art === "keine" ? 340 : 760
    Layout.preferredHeight: 560
    Layout.minimumWidth: Layout.preferredWidth
    Layout.minimumHeight: Layout.preferredHeight
    Layout.maximumWidth: Layout.preferredWidth
    Layout.maximumHeight: Layout.preferredHeight

    function zu() { wurzel.expanded = false; }

    Connections {
        target: menue.wurzel
        function onExpandedChanged() {
            eingabe.text = "";
            liste.currentIndex = 0;
            liste.positionViewAtBeginning();
            eingabe.forceActiveFocus();
        }
    }

    KCoreAddons.KUser { id: ich }
    // Alle Programme stecken im ersten Untermodell.
    readonly property var alleProgramme: {
        wurzel.programme.count;
        for (let i = 0; i < wurzel.programme.count; ++i) {
            const m = wurzel.programme.modelForRow(i);
            if (m && m.count > 0) {
                return m;
            }
        }
        return null;
    }
    Kicker.RunnerModel {
        id: sucher
        appletInterface: menue.wurzel
        favoritesModel: menue.favoriten
        mergeResults: true
        query: eingabe.text
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        PC.TextField {
            id: eingabe
            Layout.fillWidth: true
            focus: true
            font.pixelSize: 16
            placeholderText: "Lostippen und finden"
            Accessible.name: "Suchen"
            Keys.onDownPressed: liste.incrementCurrentIndex()
            Keys.onUpPressed: liste.decrementCurrentIndex()
            onTextChanged: liste.currentIndex = 0
            onAccepted: liste.starte(liste.currentIndex)
        }

        RowLayout {
            spacing: 14
            Layout.fillWidth: true
            Layout.fillHeight: true

            PC.ScrollView {
                Layout.preferredWidth: 316
                Layout.fillWidth: menue.sucht || menue.art === "keine"
                Layout.fillHeight: true
                ListView {
                    id: liste
                    clip: true
                    model: menue.sucht ? (sucher.count > 0 ? sucher.modelForRow(0) : null) : menue.alleProgramme
                    function starte(i) {
                        if (model && i >= 0 && i < count) {
                            model.trigger(i, "", null);
                            menue.zu();
                        }
                    }
                    delegate: ColumnLayout {
                        id: zeile
                        required property var model
                        required property int index
                        readonly property string anfang: buchstabe(model.display)
                        readonly property bool neu: !menue.sucht && (index === 0 || buchstabe(liste.model.data(liste.model.index(index - 1, 0), Qt.DisplayRole)) !== anfang)
                        function buchstabe(wort) {
                            const b = String(wort || "").charAt(0).toUpperCase().normalize("NFD").charAt(0);
                            return /[A-Z]/.test(b) ? b : "#";
                        }
                        width: liste.width - 12
                        spacing: 0
                        PC.Label {
                            visible: zeile.neu
                            Layout.leftMargin: 10
                            Layout.topMargin: 6
                            text: zeile.anfang
                            opacity: .7
                            font.weight: Font.Bold
                        }
                        PC.ItemDelegate {
                            id: knopf
                            Layout.fillWidth: true
                            highlighted: liste.currentIndex === zeile.index
                            text: zeile.model.display || ""
                            onClicked: liste.starte(zeile.index)
                            contentItem: RowLayout {
                                spacing: 10
                                Kirigami.Icon {
                                    Layout.preferredWidth: 26
                                    Layout.preferredHeight: 26
                                    source: zeile.model.decoration
                                }
                                PC.Label {
                                    text: knopf.text
                                    textFormat: Text.PlainText
                                    elide: Text.ElideRight
                                    Layout.fillWidth: !menue.sucht
                                }
                                PC.Label {
                                    visible: menue.sucht
                                    Layout.fillWidth: true
                                    text: zeile.model.description || ""
                                    textFormat: Text.PlainText
                                    elide: Text.ElideRight
                                    opacity: .7
                                }
                            }
                            TapHandler {
                                acceptedButtons: Qt.RightButton
                                onTapped: kontext.zeige(knopf, zeile.model.favoriteId || "")
                            }
                        }
                    }
                }
            }

            PC.ScrollView {
                visible: menue.art !== "keine" && !menue.sucht
                Layout.fillWidth: true
                Layout.fillHeight: true
                GridView {
                    id: kacheln
                    clip: true
                    cellWidth: 100
                    cellHeight: 100
                    model: menue.favoriten
                    delegate: Item {
                        id: platz
                        required property var model
                        required property int index
                        width: kacheln.cellWidth
                        height: kacheln.cellHeight
                        Kirigami.ImageColors {
                            id: farben
                            source: menue.art === "bunt" ? platz.model.decoration : null
                        }
                        readonly property color ton: {
                            const c = farben.dominant;
                            const a = Kirigami.Theme.highlightColor;
                            return menue.art !== "bunt" || c.hsvSaturation < .18 ? a : c;
                        }
                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 3
                            radius: menue.ecken
                            // Dunkel genug, dass weiße Schrift auf jeder Farbe lesbar bleibt
                            color: menue.art === "bunt" ? Qt.hsva(platz.ton.hsvHue, Math.max(.55, platz.ton.hsvSaturation), zeiger.containsMouse ? .5 : .42, 1)
                                                        : Qt.alpha(Kirigami.Theme.textColor, zeiger.containsMouse ? .18 : .09)
                            border.width: activeFocus ? 2 : 1
                            border.color: activeFocus ? Kirigami.Theme.focusColor : Qt.alpha(Kirigami.Theme.textColor, .22)
                            activeFocusOnTab: true
                            Keys.onReturnPressed: platz.starte()
                            Keys.onSpacePressed: platz.starte()
                            Accessible.role: Accessible.Button
                            Accessible.name: platz.model.display || ""
                            Accessible.onPressAction: platz.starte()
                            Kirigami.Icon {
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: 14
                                width: 40; height: 40
                                source: platz.model.decoration
                            }
                            Text {
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 7 }
                                text: platz.model.display || ""
                                textFormat: Text.PlainText
                                color: menue.art === "bunt" ? "#ffffff" : Kirigami.Theme.textColor
                                font.family: Kirigami.Theme.defaultFont.family
                                font.pixelSize: 12
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                            }
                        }
                        function starte() {
                            menue.favoriten.trigger(index, "", null);
                            menue.zu();
                        }
                        MouseArea {
                            id: zeiger
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onClicked: e => e.button === Qt.RightButton ? kontext.zeige(platz, platz.model.favoriteId || "") : platz.starte()
                        }
                    }
                }
            }
        }

        RowLayout {
            spacing: 6
            Kirigami.Icon {
                Layout.preferredWidth: 26
                Layout.preferredHeight: 26
                source: ich.faceIconUrl.toString() !== "" ? ich.faceIconUrl : "user-identity"
            }
            PC.Label {
                Layout.fillWidth: true
                text: ich.fullName || ich.loginName
                textFormat: Text.PlainText
                elide: Text.ElideRight
            }
            Repeater {
                model: menue.wurzel.ausschalten
                PC.ToolButton {
                    required property var model
                    required property int index
                    icon.name: model.decoration
                    text: model.display
                    display: PC.ToolButton.IconOnly
                    onClicked: {
                        menue.zu();
                        menue.wurzel.ausschalten.trigger(index, "", null);
                    }
                    PC.ToolTip.visible: hovered
                    PC.ToolTip.text: text
                }
            }
        }
    }

    PlasmaExtras.Menu {
        id: kontext
        property string kennung: ""
        readonly property bool drin: kennung !== "" && menue.favoriten.isFavorite(kennung)
        function zeige(wo, k) {
            if (k !== "") {
                kennung = k;
                visualParent = wo;
                openRelative();
            }
        }
        PlasmaExtras.MenuItem {
            text: kontext.drin ? "Kachel entfernen" : "Als Kachel anheften"
            icon: kontext.drin ? "window-unpin" : "window-pin"
            onClicked: kontext.drin ? menue.favoriten.removeFavorite(kontext.kennung) : menue.favoriten.addFavorite(kontext.kennung)
        }
    }
}
