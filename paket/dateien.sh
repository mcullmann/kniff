#!/bin/sh
# Legt alle Dateien von Kniff in einen Zielordner: dateien.sh QUELLE ZIEL
set -e
q=$1 z=$2
mkdir -p "$z/usr/share/kniff" "$z/usr/bin" "$z/usr/share/xsessions" "$z/usr/share/applications" "$z/usr/share/xdg-desktop-portal" "$z/usr/share/doc/kniff" "$z/usr/share/icons/hicolor/scalable/apps" "$z/usr/share/nemo-python/extensions" "$z/usr/share/polkit-1/actions"
cp -r "$q/kniff" "$z/usr/share/kniff/"
rm -rf "$z/usr/share/kniff/kniff/__pycache__"
install -m 755 "$q/paket/kniff.sh" "$z/usr/bin/kniff"
install -m 644 "$q/paket/kniff.desktop" "$z/usr/share/xsessions/kniff.desktop"
install -m 644 "$q/paket/kniff-einstellungen.desktop" "$z/usr/share/applications/kniff-einstellungen.desktop"
install -m 644 "$q/paket/kniff-rundgang.desktop" "$z/usr/share/applications/kniff-rundgang.desktop"
install -m 644 "$q/paket/kniff-rundgang.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-rundgang.svg"
install -m 644 "$q/paket/kniff-dateien.desktop" "$z/usr/share/applications/kniff-dateien.desktop"
install -m 644 "$q/paket/kniff-terminal.desktop" "$z/usr/share/applications/kniff-terminal.desktop"
install -m 644 "$q/paket/kniff-terminal.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-terminal.svg"
install -m 644 "$q/paket/kniff-mimeapps.list" "$z/usr/share/applications/kniff-mimeapps.list"
install -m 644 "$q/paket/kniff-dateien.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-dateien.svg"
install -m 644 "$q/paket/kniff-windows.desktop" "$z/usr/share/applications/kniff-windows.desktop"
install -m 644 "$q/paket/kniff-windows.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-windows.svg"
install -m 644 "$q/paket/kniff-umzug.desktop" "$z/usr/share/applications/kniff-umzug.desktop"
install -m 644 "$q/paket/kniff-umzug.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-umzug.svg"
install -m 644 "$q/paket/kniff-webseiten.desktop" "$z/usr/share/applications/kniff-webseiten.desktop"
install -m 644 "$q/paket/kniff-webseiten.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-webseiten.svg"
install -m 644 "$q/paket/kniff-fresser.desktop" "$z/usr/share/applications/kniff-fresser.desktop"
install -m 644 "$q/paket/kniff-fresser.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-fresser.svg"
install -m 644 "$q/paket/kniff-verschluesseln.desktop" "$z/usr/share/applications/kniff-verschluesseln.desktop"
install -m 644 "$q/paket/kniff-verschluesseln.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-verschluesseln.svg"
install -m 644 "$q/paket/kniff-handy.desktop" "$z/usr/share/applications/kniff-handy.desktop"
install -m 644 "$q/paket/kniff-handy.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-handy.svg"
install -m 644 "$q/paket/kniff-fehlersuche.desktop" "$z/usr/share/applications/kniff-fehlersuche.desktop"
install -m 644 "$q/paket/kniff-fehlersuche.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-fehlersuche.svg"
install -m 644 "$q/paket/kniff-backup.desktop" "$z/usr/share/applications/kniff-backup.desktop"
install -m 644 "$q/paket/kniff-backup.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-backup.svg"
install -m 755 "$q/paket/backup-holen" "$z/usr/share/kniff/backup-holen"
install -m 755 "$q/paket/rueckweg" "$z/usr/share/kniff/rueckweg"
install -m 755 "$q/paket/handy-holen" "$z/usr/share/kniff/handy-holen"
install -m 755 "$q/paket/handy-firewall" "$z/usr/share/kniff/handy-firewall"
install -m 644 "$q/paket/kniff-bemalen.desktop" "$z/usr/share/applications/kniff-bemalen.desktop"
install -m 644 "$q/paket/kniff-bemalen.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-bemalen.svg"
install -m 755 "$q/paket/windows-holen" "$z/usr/share/kniff/windows-holen"
install -m 755 "$q/paket/laufwerk-schloss" "$z/usr/share/kniff/laufwerk-schloss"
install -m 755 "$q/paket/kinderzeit" "$z/usr/share/kniff/kinderzeit"
install -m 755 "$q/paket/kinderzeit-mehr" "$z/usr/share/kniff/kinderzeit-mehr"
# Der Dienst läuft erst, wenn jemand eine Bildschirmzeit einrichtet. Ohne systemd (Void, Alpine) liegt die Datei ungenutzt da.
mkdir -p "$z/usr/lib/systemd/system"
install -m 644 "$q/paket/kniff-kinderzeit.service" "$z/usr/lib/systemd/system/kniff-kinderzeit.service"
install -m 644 "$q/paket/io.github.mcullmann.kniff.policy" "$z/usr/share/polkit-1/actions/io.github.mcullmann.kniff.policy"
install -m 644 "$q/paket/fassung" "$z/usr/share/kniff/kniff/fassung"
install -m 644 "$q/paket/kniff-portals.conf" "$z/usr/share/xdg-desktop-portal/kniff-portals.conf"
install -m 644 "$q/LICENSE" "$z/usr/share/doc/kniff/copyright"
install -m 644 "$q/nemo/kniff_dateien.py" "$z/usr/share/nemo-python/extensions/kniff_dateien.py"
install -m 755 "$q/paket/picom-nur-hier" "$z/usr/share/kniff/picom-nur-hier"
# Beim Einrichten Abgewähltes: Kniff merkt es sich und zeigt die Programme dazu nicht im Startmenü.
if [ -n "$KNIFF_OHNE" ]; then
    for k in $KNIFF_OHNE; do
        echo "$k"
        for d in $(sed -n "s/^$k |.*| *//p" "$q/kniff/daten/funktionen.txt"); do rm -f "$z/usr/share/applications/$d.desktop"; done
    done > "$z/usr/share/kniff/abgewaehlt"
fi
if [ -n "$KNIFF_DIKTAT" ]; then echo "$KNIFF_DIKTAT" > "$z/usr/share/kniff/diktatmodell"; fi
# Ersatz für „Aptos“, die Standardschrift von Word seit 2023. Die Lizenz (OFL) liegt daneben.
mkdir -p "$z/usr/share/fonts/kniff" "$z/etc/fonts/conf.d"
install -m 644 "$q"/paket/schriften/* "$z/usr/share/fonts/kniff/"
install -m 644 "$q/paket/30-kniff-schriften.conf" "$z/etc/fonts/conf.d/30-kniff-schriften.conf"
