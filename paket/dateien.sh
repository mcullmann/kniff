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
install -m 644 "$q/paket/kniff-dateien.desktop" "$z/usr/share/applications/kniff-dateien.desktop"
install -m 644 "$q/paket/kniff-terminal.desktop" "$z/usr/share/applications/kniff-terminal.desktop"
install -m 644 "$q/paket/kniff-terminal.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-terminal.svg"
install -m 644 "$q/paket/kniff-mimeapps.list" "$z/usr/share/applications/kniff-mimeapps.list"
install -m 644 "$q/paket/kniff-dateien.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-dateien.svg"
install -m 644 "$q/paket/kniff-windows.desktop" "$z/usr/share/applications/kniff-windows.desktop"
install -m 644 "$q/paket/kniff-windows.svg" "$z/usr/share/icons/hicolor/scalable/apps/kniff-windows.svg"
install -m 755 "$q/paket/windows-holen" "$z/usr/share/kniff/windows-holen"
install -m 644 "$q/paket/io.github.mcullmann.kniff.policy" "$z/usr/share/polkit-1/actions/io.github.mcullmann.kniff.policy"
install -m 644 "$q/paket/fassung" "$z/usr/share/kniff/kniff/fassung"
install -m 644 "$q/paket/kniff-portals.conf" "$z/usr/share/xdg-desktop-portal/kniff-portals.conf"
install -m 644 "$q/LICENSE" "$z/usr/share/doc/kniff/copyright"
install -m 644 "$q/nemo/kniff_dateien.py" "$z/usr/share/nemo-python/extensions/kniff_dateien.py"
install -m 755 "$q/paket/picom-nur-hier" "$z/usr/share/kniff/picom-nur-hier"
