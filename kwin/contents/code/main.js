// Q W / A S liegen auf der Tastatur so wie die Viertel auf dem Bildschirm.
const VIERTEL = [
    ["Q", "oben links", () => workspace.slotWindowQuickTileTopLeft()],
    ["W", "oben rechts", () => workspace.slotWindowQuickTileTopRight()],
    ["A", "unten links", () => workspace.slotWindowQuickTileBottomLeft()],
    ["S", "unten rechts", () => workspace.slotWindowQuickTileBottomRight()],
];
const HAELFTEN = [
    () => workspace.slotWindowQuickTileLeft(),
    () => workspace.slotWindowQuickTileRight(),
];

for (const [taste, platz, legen] of VIERTEL) {
    registerShortcut("kniff-" + taste, "Fenster nach " + platz, "Meta+" + taste, legen);
}

// Die Leiste kann selbst keine Tasten anmelden. Deshalb ruft KWin sie über eine Zeile in ihren Einstellungen.
for (const [taste, bereich, name] of [["V", "ablage", "Nummerierte Zwischenablage"], ["K", "karte", "Tastaturkarte"],
                                      ["Space", "befehle", "Befehlsfeld"]]) {
    registerShortcut("kniff-" + bereich, name, "Meta+" + taste, () => {
        callDBus("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript",
            'for (const p of panels()) for (const w of p.widgets("io.github.mcullmann.kniff.leiste")) {' +
            'w.currentConfigGroup = ["General"]; w.writeConfig("ruf", "' + bereich + ':" + Date.now()); }');
    });
}

// Sichtbare Fenster auf dieser Arbeitsfläche und diesem Bildschirm, zuletzt benutzte zuerst.
function fenster() {
    const schirm = workspace.activeScreen;
    const flaeche = workspace.currentDesktop;
    return workspace.stackingOrder.filter(w =>
        w.normalWindow && !w.minimized && w.output === schirm &&
        (w.onAllDesktops || w.desktops.indexOf(flaeche) >= 0)
    ).reverse();
}

function istViertel(w) {
    const platz = workspace.clientArea(KWin.MaximizeArea, w);
    return w.frameGeometry.height < platz.height * 0.75 && w.frameGeometry.width < platz.width * 0.75;
}

registerShortcut("kniff-zwei-vier", "Zwischen 2 und 4 Fenstern wechseln", "Meta+Z", () => {
    const alle = fenster();
    if (alle.length === 0) {
        return;
    }
    const zuletzt = workspace.activeWindow;
    // Liegen schon vier (oder alle vorhandenen) Fenster in Vierteln, geht es zurück auf zwei.
    const vier = alle.slice(0, 4).every(istViertel);
    const plaetze = vier ? HAELFTEN : VIERTEL.map(v => v[2]);
    const auswahl = alle.slice(0, plaetze.length);
    for (let i = auswahl.length - 1; i >= 0; --i) {
        // Ohne diesen Schritt rechnet KWin vom alten Platz aus (oben rechts + links = ganze obere Hälfte).
        auswahl[i].tile = null;
        workspace.activeWindow = auswahl[i];
        plaetze[i]();
    }
    workspace.activeWindow = zuletzt && auswahl.indexOf(zuletzt) >= 0 ? zuletzt : auswahl[0];
});
