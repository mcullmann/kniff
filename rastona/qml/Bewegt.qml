import QtQuick
import QtQuick.Window

// Bewegung über dem Hintergrundbild eines Bildschirms. Alles hängt an einer Uhr: Steht sie, bleibt das letzte Bild einfach stehen.
Item {
    id: feld
    property bool laeuft: false
    property string motiv: "aus"
    property var szene: null            // Ebenen eines Skin-Bilds, siehe daten/bewegung.json; oder { art: "fahrt" | "film" }
    property real zeit: 0
    readonly property bool hell: K.hellerGrund
    readonly property string akzent: String(Thema.akzent).slice(-6)
    readonly property string schmuck: szene && szene.motiv || (motiv === "bild" ? "" : motiv)
    readonly property real menge: R.werte["grund.menge"] / 100 * (szene && szene.menge || 1) * Math.min(2, Math.max(.3, width * height / 2073600))
    clip: true

    // Zufallszahlen, die für jedes Teilchen immer gleich ausfallen
    function wurf(i, k) { const s = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return s - Math.floor(s); }
    function rund(v, n) { return ((v % n) + n) % n; }

    Timer {
        id: uhr
        interval: 1000 / Math.min(R.werte["grund.bilder"], Grund.hoechstens)
        repeat: true
        running: feld.laeuft && feld.visible
        onTriggered: feld.zeit += interval / 1000 * R.werte["grund.tempo"] / 100
    }

    // ---- Das Bild des Skins, in Ebenen zerlegt
    Item {
        id: buehne
        readonly property var ebenen: feld.szene && feld.szene.ebenen || []
        readonly property real m: Math.max(feld.width / 1440, feld.height / 900)
        property int fertig: 0
        width: 1440 * m
        height: 900 * m
        x: (feld.width - width) / 2
        y: (feld.height - height) / 2
        visible: ebenen.length > 0 && opacity > 0
        opacity: fertig > ebenen.length ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
        onEbenenChanged: fertig = 0
        function quelle(nr) { return "image://rastona/bewegt/ebene/" + feld.szene.skin + "/" + nr + "/" + Math.round(width * Screen.devicePixelRatio); }
        Image {
            anchors.fill: parent
            asynchronous: true
            source: buehne.ebenen.length ? buehne.quelle(-1) : ""
            onStatusChanged: if (status === Image.Ready) buehne.fertig++
        }
        Repeater {
            model: buehne.ebenen
            Item {
                id: ebene
                required property var modelData
                required property int index
                readonly property var kasten: modelData.kasten
                readonly property var weg: modelData.weg || [0, 0]
                readonly property bool breit: kasten[0] === 0 && kasten[2] === 1440     // reicht von Rand zu Rand und braucht zum Schwingen etwas Überstand
                readonly property real rand: breit ? Math.abs(weg[0]) : 0
                readonly property real lauf: modelData.dauer ? 2 * Math.PI * feld.zeit / modelData.dauer : 0
                x: (kasten[0] - rand + weg[0] * Math.sin(lauf)) * buehne.m
                y: (kasten[1] + weg[1] * (1 - Math.cos(lauf)) / 2) * buehne.m
                width: (kasten[2] + 2 * rand) * buehne.m
                height: kasten[3] * buehne.m
                opacity: modelData.puls ? 1 - modelData.puls * (1 - Math.cos(lauf * 2.3)) / 2 : 1
                transform: Rotation {
                    origin.x: ebene.modelData.um ? (ebene.modelData.um[0] - ebene.kasten[0]) * buehne.m : 0
                    origin.y: ebene.modelData.um ? (ebene.modelData.um[1] - ebene.kasten[1]) * buehne.m : 0
                    angle: ebene.modelData.runde ? 360 * feld.zeit / ebene.modelData.runde : (ebene.modelData.wippen || 0) * Math.sin(ebene.lauf)
                }
                // Läuft ein Teil ohne Ende durchs Bild („zug“ nach rechts, „fall“ nach unten), folgt ihm ein zweites Mal dasselbe.
                readonly property real zug: ebene.modelData.zug ? feld.rund(feld.zeit * ebene.modelData.zug, 1440) * buehne.m : 0
                readonly property real fall: ebene.modelData.fall ? feld.rund(feld.zeit * ebene.modelData.fall, 900) * buehne.m : 0
                Image {
                    id: teil
                    x: ebene.zug; y: ebene.fall
                    width: parent.width; height: parent.height
                    asynchronous: true
                    source: buehne.quelle(ebene.index)
                    onStatusChanged: if (status === Image.Ready) buehne.fertig++
                }
                Image { visible: ebene.zug > 0 || ebene.fall > 0; x: ebene.zug > 0 ? ebene.zug - parent.width : 0; y: ebene.fall > 0 ? ebene.fall - parent.height : 0; width: parent.width; height: parent.height; source: visible ? teil.source : ""; asynchronous: true }
            }
        }
    }

    // ---- Motive, die über jedem Bild laufen
    Item {
        anchors.fill: parent
        opacity: R.werte["grund.deckung"] / 100
        Loader { anchors.fill: parent; sourceComponent: ({ schnee: schnee, blaetter: blaetter, blasen: blasen, funken: funken, sterne: sterne, wellen: wellen, polarlicht: polarlicht })[feld.schmuck] || null }
    }
    Component {
        id: schnee
        Item {
            Repeater {
                model: Math.round(90 * feld.menge)
                Image {
                    required property int index
                    readonly property real nah: feld.wurf(index, 1)      // Nahe Flocken sind größer und fallen schneller.
                    width: 4 + 9 * nah * nah; height: width
                    x: feld.rund(feld.wurf(index, 2) * feld.width + feld.zeit * 9 * (nah + .3) + 22 * Math.sin(feld.zeit * (.3 + .4 * feld.wurf(index, 3)) + index), feld.width + 20) - 10
                    y: feld.rund(feld.wurf(index, 4) * feld.height + feld.zeit * (16 + 42 * nah), feld.height + 20) - 14
                    opacity: .45 + .5 * nah
                    source: "image://rastona/bewegt/flocke/" + (feld.hell ? "6f93ad" : "ffffff")
                }
            }
        }
    }
    Component {
        id: blaetter
        Item {
            readonly property var farben: ["d9822b", "c2491d", "e0b03a", "8a9a3b", "a8562a"]
            Repeater {
                model: Math.round(22 * feld.menge)
                Image {
                    required property int index
                    readonly property real nah: feld.wurf(index, 1)
                    width: 14 + 20 * nah; height: width
                    x: feld.rund(feld.wurf(index, 2) * feld.width + feld.zeit * 14 + 60 * Math.sin(feld.zeit * .5 + index * 2), feld.width + 80) - 40
                    y: feld.rund(feld.wurf(index, 3) * feld.height + feld.zeit * (18 + 26 * nah) + 14 * Math.sin(feld.zeit + index), feld.height + 80) - 40
                    rotation: feld.wurf(index, 4) * 360 + 70 * Math.sin(feld.zeit * .7 + index) + feld.zeit * 8
                    opacity: .65 + .3 * nah
                    source: "image://rastona/bewegt/blatt/" + parent.farben[index % 5]
                    smooth: true
                }
            }
        }
    }
    Component {
        id: blasen
        Item {
            Repeater {
                model: Math.round(20 * feld.menge)
                Image {
                    required property int index
                    readonly property real nah: feld.wurf(index, 1)
                    width: 22 + 74 * nah * nah; height: width
                    x: feld.wurf(index, 2) * (feld.width + 60) - 60 + 26 * Math.sin(feld.zeit * (.25 + .2 * feld.wurf(index, 5)) + index)
                    y: feld.height + 100 - feld.rund(feld.wurf(index, 3) * feld.height + feld.zeit * (14 + 20 * (1 - nah)), feld.height + 200)
                    source: "image://rastona/bewegt/blase/" + ["7fd3ff", "ffb3d9", "c7b3ff", feld.akzent][index % 4]
                }
            }
        }
    }
    Component {
        id: funken
        Item {
            Repeater {
                model: Math.round(28 * feld.menge)
                Image {
                    required property int index
                    readonly property real eile: .06 + .1 * feld.wurf(index, 5)
                    width: 12 + 26 * feld.wurf(index, 1); height: width
                    x: feld.wurf(index, 2) * feld.width + 90 * Math.sin(feld.zeit * eile * 2 + index * 3) + 40 * Math.sin(feld.zeit * eile * 5 + index)
                    y: (.25 + .75 * feld.wurf(index, 3)) * feld.height + 70 * Math.cos(feld.zeit * eile * 3 + index * 2)
                    opacity: Math.pow(Math.max(0, Math.sin(feld.zeit * (.5 + .7 * feld.wurf(index, 4)) + index * 5)), 1.4)
                    source: "image://rastona/bewegt/licht/" + (index % 3 ? "ffd45e" : "b9f26a")
                }
            }
        }
    }
    Component {
        id: sterne
        Item {
            Repeater {
                model: Math.round(80 * feld.menge)
                Image {
                    required property int index
                    readonly property real glanz: feld.wurf(index, 1)
                    width: 4 + 12 * Math.pow(glanz, 4); height: width
                    x: feld.wurf(index, 2) * feld.width
                    y: Math.pow(feld.wurf(index, 3), 1.4) * feld.height * .72
                    opacity: .25 + .75 * Math.pow(.5 + .5 * Math.sin(feld.zeit * (.5 + 1.4 * feld.wurf(index, 4)) + index * 7), 2)
                    source: "image://rastona/bewegt/licht/" + (feld.hell ? feld.akzent : ["ffffff", "bcd4ff", "ffe2b8"][index % 3])
                }
            }
            Image {     // ab und zu eine Sternschnuppe
                readonly property real takt: 17
                readonly property int nr: Math.floor(feld.zeit / takt)
                readonly property real t: (feld.zeit / takt - nr) * takt / .9
                visible: nr > 0 && t < 1
                width: 190; height: 5
                x: (.1 + .6 * feld.wurf(nr, 11)) * feld.width + 420 * t
                y: (.05 + .25 * feld.wurf(nr, 12)) * feld.height + 190 * t
                rotation: 24
                opacity: Math.sin(Math.PI * Math.max(0, Math.min(1, t)))
                source: "image://rastona/bewegt/schweif/" + (feld.hell ? feld.akzent : "cfe0ff")
            }
        }
    }
    Component {
        id: wellen
        Item {
            Repeater {
                model: 3
                Item {
                    id: zeile
                    required property int index
                    readonly property real lauf: feld.rund(feld.zeit * [16, -24, 34][index], bild.width)
                    width: feld.width
                    height: feld.height * .36
                    y: feld.height * (.44 + .17 * index) + 10 * Math.sin(feld.zeit * .4 + index * 2)
                    opacity: .55 + .15 * index
                    Image { id: bild; x: zeile.lauf; width: Math.max(1440, feld.width); height: parent.height; source: "image://rastona/bewegt/welle/" + feld.akzent + "/" + zeile.index }
                    Image { x: zeile.lauf - width; width: bild.width; height: parent.height; source: bild.source }
                }
            }
        }
    }
    Component {
        id: polarlicht
        Item {
            Repeater {
                model: 3
                Item {
                    id: vorhang
                    required property int index
                    readonly property real lauf: feld.rund(feld.zeit * [9, -13, 19][index], licht.width)
                    width: feld.width
                    height: feld.height * (.62 - .08 * index)
                    y: feld.height * (.02 * index - .03)
                    opacity: .5 + .4 * Math.sin(feld.zeit * (.17 + .06 * index) + index * 2)
                    Image { id: licht; x: vorhang.lauf; width: feld.width * (1.3 + .3 * vorhang.index); height: parent.height; source: "image://rastona/bewegt/schleier/" + ["3df5a0", "35d6e8", "7a8cff"][vorhang.index] + "/" + vorhang.index }
                    Image { x: vorhang.lauf - width; width: licht.width; height: parent.height; source: licht.source }
                }
            }
        }
    }
}
