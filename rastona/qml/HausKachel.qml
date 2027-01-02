import QtQuick
import "Haus.js" as H

// Eine Kachel: Klick tut das Naheliegende, Ziehen stellt Helligkeit oder Öffnung, der Pfeil zeigt alles.
Rectangle {
    id: kachel
    required property string kennung
    required property var feld              // das Widget
    readonly property QtObject ding: Haus.ding(kennung)
    readonly property var d: ding.json !== "" ? JSON.parse(ding.json) : null
    readonly property bool da: d !== null && d.da
    readonly property bool an: d !== null && d.an
    readonly property color farbe: an && d.farbe !== "" ? d.farbe : feld.karte.text
    readonly property string zustand: d === null ? "" : H.zustand(d, feld.karte.zeit.jetzt)
    property bool wartet: false             // gedrückt, Home Assistant hat noch nicht geantwortet
    property int gezogen: -1
    readonly property int fuellung: gezogen >= 0 ? gezogen : d !== null ? d.fuellung : -1
    signal mehr()
    implicitHeight: 58
    radius: Math.min(Thema.ecke + 3, 12)
    color: Qt.alpha(an ? farbe : feld.karte.text, an ? .16 : maus.containsMouse ? .11 : .07)
    border.width: activeFocus ? 2 : d !== null && !da && farbe !== feld.karte.text ? 1 : 0
    border.color: Thema.akzent
    opacity: d === null ? .35 : da ? 1 : .55
    scale: maus.pressed && gezogen < 0 ? .97 : 1
    Behavior on scale { NumberAnimation { duration: Thema.dauer / 2; easing.type: Easing.InOutQuad } }
    Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: d === null ? kennung : zustand !== "" ? d.name + ", " + zustand : d.name
    Accessible.description: d !== null && d.haupt ? "" : "Öffnet die Regler"
    Accessible.onPressAction: druecke()
    Keys.onSpacePressed: druecke()
    Keys.onReturnPressed: druecke()
    Keys.onMenuPressed: mehr()
    Keys.onPressed: e => {
        if (!d || !d.schieb || e.key !== Qt.Key_Plus && e.key !== Qt.Key_Minus) return;
        schiebe(Math.max(0, Math.min(100, Math.max(fuellung, 0) + (e.key === Qt.Key_Plus ? 10 : -10))));
        e.accepted = true;
    }
    function druecke() {
        if (d === null) return;
        if (!d.haupt) { mehr(); return; }
        wartet = true;
        warteuhr.restart();
        feld.ruf(kennung, d.haupt, null);
    }
    function schiebe(prozent) {
        const s = d.schieb;
        if (d.art === "light" && prozent === 0) { feld.ruf(kennung, ["light", "turn_off", "", {}], null); return; }
        const w = Math.round(s.von + (s.bis - s.von) * prozent / 100);
        feld.ruf(kennung, s.ruf, s.teiler ? w / s.teiler : w);
    }
    onDChanged: wartet = false
    Timer { id: warteuhr; interval: 4000; onTriggered: kachel.wartet = false }

    Rectangle {
        visible: kachel.fuellung > 0
        width: Math.max(parent.radius * 2, parent.width * kachel.fuellung / 100)
        height: parent.height
        radius: parent.radius
        color: Qt.alpha(kachel.farbe, kachel.gezogen >= 0 ? .4 : .24)
        Behavior on width { enabled: kachel.gezogen < 0; NumberAnimation { duration: Thema.dauer; easing { type: Easing.BezierSpline; bezierCurve: Thema.kurve } } }
    }
    Rectangle {
        id: scheibe
        x: 7
        anchors.verticalCenter: parent.verticalCenter
        width: 34; height: 34; radius: 17
        color: kachel.an ? kachel.farbe : Qt.alpha(feld.karte.text, .12)
        clip: true
        Behavior on color { ColorAnimation { duration: Thema.dauer; easing.type: Easing.InOutQuad } }
        HausZeichen { visible: gesicht.status !== Image.Ready; anchors.centerIn: parent; width: 22; height: 22; name: kachel.d ? kachel.d.zeichen : ""; farbe: kachel.an ? H.kontrast(kachel.farbe) : kachel.feld.karte.text }
        Image {
            id: gesicht
            visible: status === Image.Ready
            anchors.fill: parent
            source: kachel.d !== null && ["camera", "media_player"].includes(kachel.d.art) ? H.datei(kachel.d.bild) : ""
            sourceSize: Qt.size(72, 72)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        SequentialAnimation on opacity {
            running: kachel.wartet && Thema.dauer > 0
            loops: Animation.Infinite
            onStopped: scheibe.opacity = 1
            NumberAnimation { to: .4; duration: 350 }
            NumberAnimation { to: 1; duration: 350 }
        }
        // Was sich wirklich dreht, dreht sich auch hier.
        RotationAnimation on rotation { running: kachel.an && kachel.d.art === "fan" && Thema.dauer > 0; from: 0; to: 360; duration: 2600; loops: 8; onStopped: scheibe.rotation = 0 }
    }
    Column {
        id: worte
        anchors { left: scheibe.right; leftMargin: 8; right: pfeil.left; rightMargin: 0; verticalCenter: parent.verticalCenter }
        Schrift {
            width: parent.width
            text: kachel.d ? kachel.d.name : kachel.kennung
            // Passt das längste Wort nicht in die Zeile, wird die Schrift etwas kleiner, statt es zu zerreißen.
            font.pixelSize: Math.max(10, Math.min(13, Math.floor(13 * worte.width / Math.max(1, mass.width))))
            font.weight: Font.DemiBold
            wrapMode: Text.Wrap
            maximumLineCount: zeile.text === "" ? 3 : 2
            elide: Text.ElideRight
            lineHeight: .95
            color: kachel.feld.karte.text
            TextMetrics { id: mass; font.family: zeile.font.family; font.pixelSize: 13; font.weight: Font.DemiBold; text: (kachel.d ? kachel.d.name : kachel.kennung).split(" ").reduce((a, b) => b.length > a.length ? b : a, "") + "." }
        }
        Schrift { id: zeile; visible: text !== ""; width: parent.width; text: kachel.gezogen >= 0 ? kachel.gezogen + "\u202f%" : kachel.zustand; font.pixelSize: 13; elide: Text.ElideRight; color: kachel.feld.karte.neben }
    }
    MouseArea {
        id: maus
        property real start: 0
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        preventStealing: true
        onPressed: e => start = e.x
        onPositionChanged: e => {
            if (!(pressedButtons & Qt.LeftButton) || !kachel.d || !kachel.d.schieb || !kachel.feld.karte.o.ziehen || kachel.gezogen < 0 && Math.abs(e.x - start) < 10) return;
            kachel.gezogen = Math.max(0, Math.min(100, Math.round(100 * e.x / width)));
        }
        onReleased: e => { if (kachel.gezogen >= 0) { kachel.schiebe(kachel.gezogen); halt.restart(); } }
        onCanceled: kachel.gezogen = -1
        onClicked: e => { if (kachel.gezogen >= 0) return; if (e.button === Qt.RightButton) kachel.mehr(); else kachel.druecke(); }
        onPressAndHold: if (kachel.gezogen < 0) kachel.mehr()
    }
    Timer { id: halt; interval: 1200; onTriggered: kachel.gezogen = -1 }     // bis Home Assistant den neuen Wert meldet
    Bildknopf {
        id: pfeil
        anchors { right: parent.right; rightMargin: 1; verticalCenter: parent.verticalCenter }
        farbe: feld.karte.text
        bild: "vor"; groesse: 11; padding: 4
        opacity: maus.containsMouse || hovered || activeFocus ? 1 : .45
        text: "Alles einstellen"
        Accessible.name: kachel.d ? "Alles einstellen: " + kachel.d.name : text
        onClicked: kachel.mehr()
    }
}
