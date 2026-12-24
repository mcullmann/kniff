import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5

PlasmoidItem {
    id: wurzel

    readonly property var skin: {
        try {
            return JSON.parse(Plasmoid.configuration.skinDaten);
        } catch (e) {
            return null;
        }
    }
    readonly property bool hochkant: Plasmoid.formFactor === PlasmaCore.Types.Vertical

    // Es läuft immer nur ein Befehl. Was währenddessen dazukommt, folgt gesammelt danach.
    property var wartend: ({})
    property string weiter: ""
    readonly property bool beschaeftigt: ausfuehrer.connectedSources.length > 0

    function befehl(rest) {
        if (!Plasmoid.configuration.befehl) {
            return;
        }
        if (beschaeftigt) {
            weiter = rest;
            return;
        }
        ausfuehrer.connectSource("'" + Plasmoid.configuration.befehl.replace(/'/g, "'\\''") + "' " + rest);
    }

    // Nur harmlose Zeichen gelangen in den Befehl.
    function skinSetzen(kennung) {
        if (/^[a-z0-9-]+$/.test(kennung)) {
            wartend = {};
            befehl("setze " + kennung);
        }
    }

    function anpassen(option, wert) {
        if (/^[a-z]+$/.test(option) && /^[#a-z0-9-]+$/.test(String(wert))) {
            wartend[option] = String(wert);
            sammeln.restart();
        }
    }

    function zuruecksetzen(option) {
        if (/^[a-z]*$/.test(option)) {
            delete wartend[option];
            if (option === "") {
                wartend = {};
            }
            befehl("zuruecksetzen " + option);
        }
    }

    Timer {
        id: sammeln
        interval: 300
        onTriggered: {
            const teile = Object.keys(wurzel.wartend).map(k => "'" + k + "=" + wurzel.wartend[k] + "'");
            if (wurzel.beschaeftigt) {
                restart();
            } else if (teile.length > 0) {
                wurzel.wartend = {};
                wurzel.befehl("anpassen " + teile.join(" "));
            }
        }
    }

    // Plasma ruft das bei Win+1 bis Win+9 auf (siehe X-Plasma-Provides in metadata.json).
    function activateTaskAtIndex(nummer) {
        if (typeof nummer === "number" && wurzel.compactRepresentationItem) {
            wurzel.compactRepresentationItem.oeffne(nummer);
        }
    }

    // Welcher Bereich im Aufklappfenster steckt. Win+Y öffnet immer die Skins.
    property string modus: "skins"
    readonly property string ruf: Plasmoid.configuration.ruf
    onRufChanged: {
        const [bereich, zeit] = ruf.split(":");
        if (Date.now() - Number(zeit) < 3000) {  // beim Anmelden steht hier noch der letzte Ruf
            zeige(bereich);
        }
    }
    function zeige(bereich) {
        if (expanded && modus === bereich) {
            expanded = false;
        } else {
            modus = bereich;
            expanded = true;
        }
    }
    onExpandedChanged: () => { if (!wurzel.expanded) zuruecksetzer.restart(); }
    Timer {
        id: zuruecksetzer
        interval: 250
        onTriggered: if (!wurzel.expanded) wurzel.modus = "skins"
    }

    // Führt die Aktion eines Tricks aus (Tipps.js).
    function ausfuehren(aktion) {
        if (aktion.length === 1) {
            zeige(aktion[0]);
            return;
        }
        expanded = false;
        nachher.aktion = aktion;
        nachher.restart();
    }
    Timer {
        id: nachher
        property var aktion: []
        interval: 250  // Erst muss das vorige Fenster wieder vorn sein.
        onTriggered: ausfuehrer.connectSource("dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/" + aktion[0]
            + " org.kde.kglobalaccel.Component.invokeShortcut 'string:" + aktion[1] + "'")
    }

    preferredRepresentation: compactRepresentation
    compactRepresentation: Leiste {
        skin: wurzel.skin
        hochkant: wurzel.hochkant
        onZeige: bereich => wurzel.zeige(bereich)
    }
    fullRepresentation: Klappe { wurzel: wurzel_ }
    readonly property var wurzel_: wurzel

    toolTipMainText: ""
    toolTipSubText: ""

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: "Skin wählen …"
            icon.name: "preferences-desktop-theme"
            onTriggered: wurzel.zeige("skins")
        },
        PlasmaCore.Action {
            text: "Tastaturkarte"
            icon.name: "input-keyboard"
            onTriggered: wurzel.zeige("karte")
        },
        PlasmaCore.Action {
            text: "Trick-Sammlung"
            icon.name: "starred"
            onTriggered: wurzel.zeige("tricks")
        },
        PlasmaCore.Action {
            text: Plasmoid.configuration.tippsAn ? "Lerntipps ausschalten" : "Lerntipps einschalten"
            icon.name: "help-hint"
            onTriggered: Plasmoid.configuration.tippsAn = !Plasmoid.configuration.tippsAn
        },
        PlasmaCore.Action {
            text: "Alle Lerntipps noch einmal zeigen"
            icon.name: "view-refresh"
            onTriggered: {
                Plasmoid.configuration.gelernt = [];
                Plasmoid.configuration.tippsAn = true;
            }
        }
    ]

    P5.DataSource {
        id: ausfuehrer
        engine: "executable"
        onNewData: (quelle, daten) => {
            if (daten["exit code"] !== 0) {
                console.warn("Skin-Wechsel:", daten.stderr);
            }
            disconnectSource(quelle);
            if (wurzel.weiter !== "") {
                const rest = wurzel.weiter;
                wurzel.weiter = "";
                wurzel.befehl(rest);
            }
        }
    }
}
