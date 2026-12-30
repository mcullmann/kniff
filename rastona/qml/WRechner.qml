import QtQuick
import QtQuick.Layouts

// Der eigene Rechner in Zahlen. Welche Zeilen es gibt, steht in daten/widgets.json (zeilen); welche da sind und in welcher Folge, bestimmt karte.o.zeilen.
ColumnLayout {
    id: feld
    required property var karte
    readonly property string titel: "Mein Rechner"
    readonly property var r: Widgets.rechner
    readonly property var f: r.f || ({})
    readonly property var o: karte.o
    readonly property var arten: karte.info.zeilen
    readonly property color warnung: "#ff6a3d"
    function menge(b) { return b >= 1e6 ? (b / 1e6).toFixed(1).replace(".", ",") + " MB/s" : Math.round(b / 1e3) + " kB/s"; }
    function dauer(s) { return s >= 86400 ? Math.floor(s / 86400) + " T. " + Math.floor(s % 86400 / 3600) + " Std." : s < 3600 ? Math.floor(s / 60) + " Min." : Math.floor(s / 3600) + " Std. " + Math.floor(s % 3600 / 60) + " Min."; }
    function grad(g) { return o.einheit === "f" ? Math.round(g * 9 / 5 + 32) + " °F" : g + " °C"; }
    function komma(x, n) { return x.toFixed(n).replace(".", ","); }
    function gb(b) { return komma(b / 1073741824, 1); }
    // text null: Das lässt sich auf diesem Rechner nicht messen. text undefined: noch nicht gemessen. wert: Balken in Prozent.
    function lies(art, was) {
        const da = (k, fertig) => !(k in f) ? {} : f[k] === undefined || f[k] === null ? { text: null } : fertig(f[k]);     // aus None wird unterwegs undefined
        const warm = g => ({ text: grad(g), wert: Math.min(100, g), rot: g >= o.heiss });
        const voll = (w, t) => ({ text: t, wert: w, rot: w >= 90 });
        switch (art) {
        case "cpu": return voll(r.last, r.last + " %");
        case "ram": return voll(r.speicher, r.ram ? r.ram : r.speicher + " %");
        case "platte": return voll(r.platte, r.frei);
        case "laufwerk": return f.orte && f.orte[was] ? voll(f.orte[was].voll, f.orte[was].frei) : {};
        case "auslagerung": return r.auslagerung === undefined ? {} : voll(r.auslagerung, r.auslagerung + " %");
        case "grad": return da("grad", warm);
        case "gradgrafik": return da("gradgrafik", warm);
        case "gradssd": return da("gradssd", warm);
        case "grafik": return da("grafik", w => voll(w, w + " %"));
        case "grafikspeicher": return da("grafikspeicher", s => voll(s.voll, gb(s.belegt) + " von " + gb(s.ganz) + " GB"));
        case "takt": return da("takt", t => ({ text: komma(t / 1000, 2) + " GHz" }));
        case "luefter": return da("luefter", l => ({ text: Math.max(...l) ? l.join(" / ") + " U/min" : "steht still" }));
        case "akku": return da("akku", a => ({ text: a.voll + " %" + (a.laedt ? ", lädt" : a.netz ? "" : a.minuten ? ", noch " + dauer(a.minuten * 60) : ""), wert: a.voll, rot: a.voll <= 15 && !a.laedt }));
        case "strom": return da("akku", a => a.watt ? { text: komma(a.watt, 1) + " Watt" + (a.laedt ? " beim Laden" : "") } : { text: "am Netz, nicht messbar" });
        case "netz": return r.netz ? { text: "↓ " + menge(r.netz.rein) + "   ↑ " + menge(r.netz.raus) } : {};
        case "datentraeger": return da("datentraeger", d => ({ text: menge(d.rein) + " / " + menge(d.raus) }));
        case "adresse": return da("adresse", a => ({ text: a }));
        case "vorgaenge": return da("vorgaenge", n => ({ text: String(n) }));
        case "laufzeit": return r.laeuft ? { text: dauer(r.laeuft) } : {};
        case "last": return r.mittel ? { text: r.mittel.map(x => komma(x, 2)).join("  ") } : {};
        case "verlauf": return { text: r.last + " %", saeulen: r.verlauf };
        case "verlaufram": return { text: r.speicher + " %", saeulen: r.verlaufram };
        case "verlaufgrad": return da("grad", g => ({ text: grad(g), saeulen: r.verlaufgrad, ab: o.heiss }));
        case "kerne": return { saeulen: r.kerne || [], genau: true };
        case "prozesse": return { liste: (r.prozesse || []).slice(0, o.prozesse) };
        }
        return {};
    }
    function nennt(z) { return z.art !== "laufwerk" ? arten.find(a => a.art === z.art).name : z.was === "/" ? "System-Laufwerk" : "Laufwerk „" + z.was.split("/").pop() + "“"; }
    function dazu(art, was) { karte.setze("zeilen", o.zeilen.concat([{ art: art, was: was }])); }

    // Säulen für den Verlauf und die einzelnen Kerne
    component Saeulen: Row {
        id: saeulen
        property var werte: []
        property int ab: 90
        readonly property int plaetze: werte.length
        height: 36
        spacing: plaetze > 40 ? 1 : 3
        Repeater {
            model: saeulen.plaetze
            Item {
                required property int index
                readonly property real wert: saeulen.werte[index] || 0
                width: (saeulen.width - (saeulen.plaetze - 1) * saeulen.spacing) / Math.max(saeulen.plaetze, 1); height: 36
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: Math.max(2, 36 * Math.min(parent.wert, 100) / 100); radius: Math.min(width / 2, 2); color: parent.wert >= saeulen.ab ? feld.warnung : Thema.akzent }
            }
        }
    }
    spacing: 8

    // ---- Zeigen
    Repeater {
        model: feld.karte.einstellen ? [] : feld.o.zeilen
        ColumnLayout {
            id: zeile
            required property var modelData
            readonly property var d: feld.lies(modelData.art, modelData.was)
            // Was es hier nicht gibt, bleibt weg; beim Einstellen steht dort der Grund.
            visible: d.text !== null
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                Schrift { Layout.fillWidth: true; text: feld.nennt(zeile.modelData); font.pixelSize: 13; elide: Text.ElideRight; textFormat: Text.PlainText }
                Schrift { text: zeile.d.text || (zeile.d.saeulen || zeile.d.liste ? "" : "…"); font.pixelSize: 13; color: zeile.d.rot ? feld.warnung : Thema.neben }
            }
            Rectangle {
                visible: feld.o.balken && zeile.d.wert !== undefined
                Layout.fillWidth: true
                implicitHeight: 6; radius: 3
                color: Qt.alpha(Thema.text, .15)
                Rectangle { height: 6; radius: 3; width: parent.width * Math.max(0, Math.min(100, zeile.d.wert || 0)) / 100; color: zeile.d.rot ? feld.warnung : Thema.akzent }
            }
            Loader {
                visible: active
                active: !!zeile.d.saeulen
                Layout.fillWidth: true
                sourceComponent: Saeulen { ab: zeile.d.ab || 90; werte: zeile.d.genau ? zeile.d.saeulen : zeile.d.saeulen ? Array(Math.max(0, 60 - zeile.d.saeulen.length)).fill(0).concat(zeile.d.saeulen) : [] }
            }
            Repeater {
                model: zeile.d.liste || []
                RowLayout {
                    required property var modelData
                    Schrift { Layout.fillWidth: true; Layout.leftMargin: 8; text: modelData.name; font.pixelSize: 13; elide: Text.ElideRight; textFormat: Text.PlainText }
                    Schrift { text: modelData.last + " %"; font.pixelSize: 13; color: Thema.neben }
                    Schrift { text: modelData.mb + " MB"; font.pixelSize: 13; color: Thema.neben; Layout.preferredWidth: 66; horizontalAlignment: Text.AlignRight }
                }
            }
        }
    }
    Schrift { visible: !feld.karte.einstellen && feld.o.zeilen.length === 0; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Thema.neben; text: "Hier ist nichts ausgewählt. Das Zahnrad oben zeigt dir alles, was es gibt." }
    // Nur solange noch die Vorgabe dasteht: Wer es einmal gemacht hat, kennt den Weg über das Zahnrad.
    Knopf { visible: !feld.karte.einstellen && JSON.stringify(feld.o.zeilen) === JSON.stringify(feld.karte.info.vorgabe.zeilen); padding: 5; bild: "liste"; text: "Auswählen und ordnen"; onClicked: feld.karte.einstellen = true }

    // ---- Aussuchen und ordnen
    Connections { target: feld.karte; function onEinstellenChanged() { if (feld.karte.einstellen) Widgets.fuehleAlles(); } }
    Schrift { visible: feld.karte.einstellen && feld.o.zeilen.length > 1; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Zieh eine Zeile an den Strichen links nach oben oder unten." }
    Sortierliste {
        visible: feld.karte.einstellen
        werte: feld.karte.einstellen ? feld.o.zeilen : []
        onGeordnet: neu => feld.karte.setze("zeilen", neu)
        zeile: RowLayout {
            id: z
            readonly property var ding: parent ? parent.daten : null
            readonly property int nr: parent ? parent.nr : -1
            readonly property bool fehlt: !!ding && feld.lies(ding.art, ding.was).text === null
            Schrift { Layout.fillWidth: true; text: z.ding ? feld.nennt(z.ding) + (z.fehlt ? " (hier nicht messbar)" : "") : ""; font.pixelSize: 13; elide: Text.ElideRight; opacity: z.fehlt ? .6 : 1; textFormat: Text.PlainText }
            Bildknopf { bild: "zu"; groesse: 12; padding: 5; text: "Herausnehmen"; onClicked: feld.karte.setze("zeilen", feld.o.zeilen.filter((a, i) => i !== z.nr)) }
        }
    }
    ColumnLayout {
        id: mehr
        visible: feld.karte.einstellen
        spacing: 6
        property bool alles: false
        readonly property var frei: !visible ? [] : feld.arten.filter(a => a.art !== "laufwerk" && !feld.o.zeilen.some(z => z.art === a.art)).map(a => ({ art: a.art, was: "", fein: !!a.fein }))
            .concat((feld.f.laufwerke || []).filter(l => !feld.o.zeilen.some(z => z.art === "laufwerk" && z.was === l.pfad)).map(l => ({ art: "laufwerk", was: l.pfad, fein: true })))
        readonly property string geht: JSON.stringify(frei.filter(z => (alles || !z.fein) && feld.lies(z.art, z.was).text !== null))
        readonly property var fehlt: frei.filter(z => feld.lies(z.art, z.was).text === null).map(z => feld.nennt(z))
        Schrift { text: "Dazu nehmen"; font.weight: Font.DemiBold; font.pixelSize: 13 }
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: JSON.parse(mehr.geht)
                Knopf { required property var modelData; padding: 4; leftPadding: 8; rightPadding: 8; text: "+ " + feld.nennt(modelData); onClicked: feld.dazu(modelData.art, modelData.was) }
            }
            Knopf { visible: !mehr.alles; padding: 4; leftPadding: 8; rightPadding: 8; bild: "runter"; text: "Noch mehr"; onClicked: mehr.alles = true }
            Knopf { visible: mehr.alles; padding: 4; leftPadding: 8; rightPadding: 8; bild: "ordner"; text: "Anderes Laufwerk …"; onClicked: Widgets.rechnerOrdner(feld.karte.kennung) }
        }
        Schrift { visible: mehr.fehlt.length > 0; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Thema.neben; text: "Dafür hat dieser Rechner keinen Fühler: " + mehr.fehlt.join(", ") + "." }
    }
}
