import QtQuick

// Rechte, Prüfsummen und Etiketten in den Eigenschaften
Column {
    id: r
    property string uri: ""
    property var d: null
    property var summen: null
    property bool rechnet: false
    signal geaendert()
    spacing: 10
    onUriChanged: { summen = null; rechnet = false; }
    Connections { target: D; function onPruefsummeDa(u, s) { if (u === r.uri) { r.summen = s; r.rechnet = false; } } }
    component Kopf: T { font.weight: Font.DemiBold; topPadding: 4 }
    Kopf { text: "Etiketten" }
    Feld { width: parent.width; placeholderText: "Mit Komma getrennt, zum Beispiel: Schule, wichtig"; text: r.d ? r.d.etiketten : ""; onAccepted: { D.etikettiere([r.uri], text); r.geaendert(); } }
    Row {
        visible: rg.visible; spacing: 12
        Kopf { text: "Rechte"; anchors.verticalCenter: parent.verticalCenter }
        Feld {
            width: 66; height: 28; enabled: rg.enabled; font.family: "monospace"; maximumLength: 4
            text: r.d ? r.d.modus.toString(8).padStart(3, "0") : ""
            validator: RegularExpressionValidator { regularExpression: /[0-7]{3,4}/ }
            Accessible.name: "Rechte als Zahl"
            onAccepted: D.setzeRechte(r.uri, parseInt(text, 8), false)
        }
    }
    Grid {
        id: rg
        visible: !!r.d && r.d.pfad[0] === "/"; columns: 4; columnSpacing: 22; rowSpacing: 7
        opacity: r.d && r.d.darf ? 1 : .5; enabled: !!r.d && r.d.darf
        Repeater {
            model: [["Besitzer", 6], ["Gruppe", 3], ["Andere", 0]].reduce((a, z) => a.concat([{ t: z[0] }, { b: 4 << z[1], t: "Lesen" }, { b: 2 << z[1], t: "Ändern" }, { b: 1 << z[1], t: r.d && r.d.ordner ? "Betreten" : "Starten" }]), [])
            Loader {
                required property var modelData
                sourceComponent: modelData.b ? hk : wt
                Component { id: wt; T { width: 84; text: modelData.t; color: F.neben } }
                Component { id: hk; Haken { text: modelData.t; an: !!r.d && (r.d.modus & modelData.b) !== 0; onGeklickt: if (rg.enabled) D.setzeRechte(r.uri, r.d.modus ^ modelData.b, false) } }
            }
        }
    }
    Knopf { visible: rg.visible && rg.enabled && r.d.ordner; text: "Rechte auf alles darin übertragen"; onClicked: D.setzeRechte(r.uri, r.d.modus, true) }
    Kopf { visible: !!r.d && !r.d.ordner; text: "Prüfsummen" }
    Knopf { visible: !!r.d && !r.d.ordner && !r.summen; enabled: !r.rechnet; text: r.rechnet ? "Rechnet …" : "Ausrechnen"; onClicked: { r.rechnet = true; D.pruefsumme(r.uri); } }
    Column {
        visible: !!r.summen; width: parent.width; spacing: 5
        Repeater {
            model: r.summen ? (r.summen.fehler ? [["Fehler", r.summen.fehler]] : [["MD5", r.summen.md5], ["SHA-1", r.summen.sha1], ["SHA-256", r.summen.sha256], ["SHA-512", r.summen.sha512]]) : []
            Row {
                required property var modelData
                readonly property bool gleich: vg.text.trim() !== "" && vg.text.trim().toLowerCase() === modelData[1]
                T { width: 70; text: modelData[0]; color: gleich ? F.akzentwort : F.neben; font.pixelSize: 12; font.weight: gleich ? Font.Bold : Font.Normal }
                TextInput { width: r.width - 70; readOnly: true; selectByMouse: true; clip: true; text: modelData[1]; color: F.text; selectionColor: F.akzent; selectedTextColor: F.akzenttext; font.family: "monospace"; font.pixelSize: 11 }
            }
        }
        Feld { id: vg; width: parent.width; placeholderText: "Zum Vergleichen eine Prüfsumme einfügen"; font.pixelSize: 12 }
        T {
            readonly property bool passt: !!r.summen && Object.values(r.summen).includes(vg.text.trim().toLowerCase())
            visible: vg.text.trim() !== ""; text: passt ? "Stimmt überein." : "Stimmt nicht überein."; color: passt ? F.akzentwort : F.dunkel ? "#ff8a8a" : "#c42b1c"; font.weight: Font.DemiBold
        }
    }
}
