import QtQuick
import "../dateien"

// Das Kachelbild. Wo jede Kachel liegt, rechnet messen.py aus; hier wird nur gezeichnet, gewählt und gewandert.
FocusScope {
    id: k
    property var fenster
    property var menue
    readonly property var ids: D.vorgemerkt.ids
    onWidthChanged: groesse.restart()
    onHeightChanged: groesse.restart()
    Component.onCompleted: { D.lege(width, height); forceActiveFocus(); }
    Timer { id: groesse; interval: 30; onTriggered: D.lege(k.width, k.height) }

    function eintrag(id) { for (let i = 0; i < D.kacheln.count; i++) { const z = D.kacheln.get(i); if (z.id === id) return z; } return null; }
    // Die nächste Kachel in einer Richtung: erst die, die gegenüber liegt, dann die nähere
    function gehe(dx, dy) {
        const alle = [];
        for (let i = 0; i < D.kacheln.count; i++) alle.push(D.kacheln.get(i));
        const jetzt = alle.find(z => z.id === D.wahl);
        if (!jetzt) { if (alle.length) D.waehle((alle.find(z => z.kann) || alle[0]).id); return; }
        const mx = z => z.x + z.b / 2, my = z => z.y + z.h / 2;
        let beste = null, wert = 1e9;
        for (const z of alle) {
            if (z === jetzt || z.ebene !== jetzt.ebene || !z.kann && z.id !== "system") continue;
            const vorn = dx ? (dx > 0 ? z.x - (jetzt.x + jetzt.b) : jetzt.x - (z.x + z.b)) : (dy > 0 ? z.y - (jetzt.y + jetzt.h) : jetzt.y - (z.y + z.h));
            if (vorn < -2) continue;
            const quer = dx ? Math.max(0, Math.max(z.y - my(jetzt), my(jetzt) - z.y - z.h)) : Math.max(0, Math.max(z.x - mx(jetzt), mx(jetzt) - z.x - z.b));
            if (vorn + quer * 3 < wert) { wert = vorn + quer * 3; beste = z; }
        }
        if (beste) D.waehle(beste.id);
    }
    Keys.onPressed: e => {
        e.accepted = true;
        switch (e.key) {
        case Qt.Key_Left: gehe(-1, 0); return;
        case Qt.Key_Right: gehe(1, 0); return;
        case Qt.Key_Up: gehe(0, -1); return;
        case Qt.Key_Down: gehe(0, 1); return;
        case Qt.Key_Return: case Qt.Key_Enter: if (D.wahl) D.hinein(D.wahl); return;
        case Qt.Key_Backspace: D.hoch(); return;
        case Qt.Key_Space: if (fenster.platte && D.wahl) D.merke(D.wahl); return;
        case Qt.Key_Delete: if (fenster.platte) fenster.wirfWeg(); return;
        }
        e.accepted = false;
    }
    MouseArea { anchors.fill: parent; onClicked: { k.forceActiveFocus(); D.waehle(""); } }

    Repeater {
        model: D.kacheln
        Rectangle {
            id: q
            required property var model
            readonly property bool gewaehlt: D.wahl === model.id
            readonly property bool weg: k.ids.includes(model.id)
            readonly property color ton: weg ? "#e5484d" : model.farbe
            readonly property real deckung: (model.still ? .07 : model.ebene ? .3 : model.kopf ? .13 : .27) + (weg ? .22 : 0) + (qm.containsMouse && !model.still ? .1 : 0)
            readonly property bool breitgenug: width > 46 && height > 20
            x: model.x; y: model.y; width: model.b; height: model.h; z: model.ebene
            radius: Math.min(F.klein, height / 4, width / 4)
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.tint(F.karte, Qt.alpha(q.ton, Math.min(.8, q.deckung + .09))) }
                GradientStop { position: 1; color: Qt.tint(F.karte, Qt.alpha(q.ton, q.deckung)) }
            }
            border.width: gewaehlt ? 3 : 1
            border.color: gewaehlt ? F.text : Qt.alpha(ton, model.still ? .3 : .62)
            opacity: 0
            Component.onCompleted: opacity = 1
            Behavior on opacity { NumberAnimation { duration: F.dauer; easing.type: Easing.InOutQuad } }
            Behavior on x { NumberAnimation { duration: F.dauer * 1.6; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            Behavior on y { NumberAnimation { duration: F.dauer * 1.6; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            Behavior on width { NumberAnimation { duration: F.dauer * 1.6; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            Behavior on height { NumberAnimation { duration: F.dauer * 1.6; easing { type: Easing.BezierSpline; bezierCurve: F.kurve } } }
            Accessible.role: Accessible.Button
            Accessible.name: model.name + ", " + model.text
            Accessible.onPressAction: D.waehle(model.id)

            Image {     // gestreift: meist entbehrlich
                visible: q.model.grund !== "" || q.model.id === "frei"
                anchors { fill: parent; margins: 2 }
                fillMode: Image.Tile
                opacity: q.model.id === "frei" ? .12 : .2
                source: visible ? "image://datei/schraffur/" + F.hex(F.text) : ""
            }
            Rectangle {     // Licht auf der Oberkante
                visible: !q.model.still && q.width > 20
                x: q.radius; y: 1; width: parent.width - 2 * x; height: 1
                color: Qt.rgba(1, 1, 1, F.dunkel ? .18 : .6)
            }
            Image {
                id: symbol
                readonly property int mass: Math.min(48, q.height - 58, q.width - 24)
                visible: q.model.bild !== "" && mass >= 20
                x: 11; y: 10; width: mass; height: mass
                source: q.model.bild; sourceSize: Qt.size(48, 48); smooth: true; mipmap: true
            }
            T {
                id: name
                visible: q.breitgenug
                readonly property int mass: q.model.kopf ? 13 : q.width > 230 && q.height > 120 && !q.model.ebene ? 17 : q.width > 120 && q.height > 60 ? 13 : 12
                x: q.width > 90 ? 11 : 6
                y: q.model.kopf ? 5 : symbol.visible ? symbol.y + symbol.height + 8 : q.height > 52 ? 9 : Math.max(2, (q.height - implicitHeight) / 2)
                width: q.width - 2 * x - (q.model.kopf ? wert.implicitWidth + 8 : 0)
                text: q.model.name
                font.pixelSize: mass
                font.weight: q.model.ebene || q.model.still ? Font.Normal : Font.DemiBold
                elide: q.model.ordner ? Text.ElideRight : Text.ElideMiddle
            }
            T {
                id: wert
                visible: q.model.kopf ? q.width > 110 : q.breitgenug && q.height > name.y + name.implicitHeight + 18
                x: q.model.kopf ? q.width - width - 10 : name.x
                y: q.model.kopf ? 6 : name.y + name.implicitHeight + 1
                width: q.model.kopf ? implicitWidth : q.width - 2 * x
                text: q.model.text
                color: q.model.kopf || q.model.still ? F.neben : F.text
                font.pixelSize: name.mass > 13 ? 15 : 12
            }
            MouseArea {
                id: qm
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onClicked: m => {
                    k.forceActiveFocus();
                    if (m.button === Qt.LeftButton && m.modifiers & Qt.ControlModifier && k.fenster.platte && q.model.kann) { D.merke(q.model.id); return; }
                    D.waehle(q.model.id);
                    const a = D.angaben;
                    if (m.button !== Qt.RightButton || !a || !k.fenster.platte) return;
                    const p = mapToItem(null, m.x, m.y), id = q.model.id;
                    k.menue.zeige([a.hinein ? { name: "Hineinsehen", zeichen: "lupe", tu: () => D.hinein(id) } : null,
                                   { name: "In „Dateien“ zeigen", zeichen: "ordner", tu: () => D.zeigeInDateien(id) }, { trenner: true },
                                   { name: q.weg ? "Doch behalten" : "Zum Wegwerfen vormerken", zeichen: q.weg ? "widerruf" : "haken", taste: "Leertaste", aus: a.schutz !== "", tu: () => D.merke(id) }], p.x, p.y);
                }
                onDoubleClicked: m => { if (m.button === Qt.LeftButton && !(m.modifiers & Qt.ControlModifier)) D.hinein(q.model.id); }
                Erklaerung { visible: qm.containsMouse && !(name.visible && !name.truncated && wert.visible); text: q.model.name + "  ·  " + q.model.text }
            }
        }
    }
}
