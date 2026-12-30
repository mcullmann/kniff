#!/usr/bin/env python3
"""Nachgebaute Dienste UPower und BlueZ mit Maus, Tastatur, Kopfhörern … für Testsitzungen ohne echte Geräte.

Nur an einem eigenen Systembus starten, nie an dem des Rechners:
    dbus-daemon --session --address=unix:path=/tmp/systembus --fork
    DBUS_SYSTEM_BUS_ADDRESS=unix:path=/tmp/systembus python3 test/akkus_nachgebaut.py STAND.json
STAND.json: {"upower": {"maus": {"Type": 5, "Model": "Funkmaus", "Percentage": 55}}, "bluez": {"AA_BB_CC_DD_EE_01": {"Alias": "Kopfhörer", "Icon": "audio-headset", "Percentage": 60}}}
Ändert sich die Datei, melden die Dienste das wie echte.
"""
import json
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

UP, WEG = "org.freedesktop.UPower", "/org/freedesktop/UPower"
ARTEN = {"Type": "u", "State": "u", "BatteryLevel": "u", "Percentage": "d", "IsPresent": "b", "PowerSupply": "b", "Model": "s", "Serial": "s", "NativePath": "s", "Alias": "s", "Name": "s",
         "Address": "s", "Icon": "s", "Adapter": "o", "Connected": "b", "Paired": "b", "Trusted": "b", "Powered": "b"}
HAUPT = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{UP}"><method name="EnumerateDevices"><arg type="ao" direction="out"/></method><signal name="DeviceAdded"><arg type="o"/></signal>'
                                     '<signal name="DeviceRemoved"><arg type="o"/></signal><property name="OnBattery" type="b" access="read"/></interface></node>').interfaces[0]
EINZEL = Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.freedesktop.DBus.Properties"><method name="GetAll"><arg type="s" direction="in"/><arg type="a{sv}" direction="out"/></method></interface></node>').interfaces[0]
BLUEZ = Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.freedesktop.DBus.ObjectManager"><method name="GetManagedObjects"><arg type="a{oa{sa{sv}}}" direction="out"/></method></interface></node>').interfaces[0]
if "DBUS_SYSTEM_BUS_ADDRESS" not in os.environ:
    sys.exit("Nur mit eigenem Systembus starten, siehe oben in der Datei.")
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
datei, stand, da = Path(sys.argv[1]), {}, {}


def var(d):
    return {k: GLib.Variant(ARTEN[k], v) for k, v in d.items()}


def geraet(name):
    return {"Type": 5, "State": 2, "BatteryLevel": 1, "IsPresent": True, "PowerSupply": False, "Percentage": 50.0, "Model": "", "Serial": "", "NativePath": name} | stand["upower"][name]


def objekte():
    aus = {"/org/bluez/hci0": {"org.bluez.Adapter1": var({"Powered": True, "Alias": "Rechner", "Address": "00:00:00:00:00:01"})}}
    for a, g in stand.get("bluez", {}).items():
        g = dict(g)
        prozent = g.pop("Percentage", None)
        teile = {"org.bluez.Device1": var({"Address": a.replace("_", ":"), "Name": g.get("Alias", ""), "Adapter": "/org/bluez/hci0", "Connected": True, "Paired": True, "Trusted": True} | g)}
        if prozent is not None:
            teile["org.bluez.Battery1"] = {"Percentage": GLib.Variant("y", prozent)}
        aus["/org/bluez/hci0/dev_" + a] = teile
    return aus


def ruf(_b, _s, pfad, _i, was, _w, antwort):
    if was == "EnumerateDevices":
        antwort.return_value(GLib.Variant("(ao)", ([f"{WEG}/devices/{n}" for n in stand["upower"]],)))
    elif was == "GetManagedObjects":
        antwort.return_value(GLib.Variant("(a{oa{sa{sv}}})", (objekte(),)))
    else:
        antwort.return_value(GLib.Variant("(a{sv})", (var(geraet(pfad.rsplit("/", 1)[1])),)))


def lies():
    global stand
    try:
        neu = json.loads(datei.read_text("utf-8"))
    except ValueError:      # wird gerade geschrieben
        return True
    if neu == stand:
        return True
    alt, stand = stand, {"upower": {}, "bluez": {}} | neu
    for n in stand["upower"]:
        pfad = f"{WEG}/devices/{n}"
        if n not in da:
            da[n] = bus.register_object(pfad, EINZEL, ruf, None, None)
            bus.emit_signal(None, WEG, UP, "DeviceAdded", GLib.Variant("(o)", (pfad,)))
        else:
            bus.emit_signal(None, pfad, "org.freedesktop.DBus.Properties", "PropertiesChanged", GLib.Variant("(sa{sv}as)", (UP + ".Device", {}, [])))
    for n in set(da) - set(stand["upower"]):
        bus.unregister_object(da.pop(n))
        bus.emit_signal(None, WEG, UP, "DeviceRemoved", GLib.Variant("(o)", (f"{WEG}/devices/{n}",)))
    if alt.get("bluez") != stand["bluez"]:
        bus.emit_signal(None, "/org/bluez/hci0", "org.freedesktop.DBus.Properties", "PropertiesChanged", GLib.Variant("(sa{sv}as)", ("org.bluez.Battery1", {}, [])))
    return True


lies()
bus.register_object(WEG, HAUPT, ruf, lambda *_: GLib.Variant("b", False), None)
bus.register_object("/", BLUEZ, ruf, None, None)
for name in (UP, "org.bluez"):
    Gio.bus_own_name_on_connection(bus, name, Gio.BusNameOwnerFlags.NONE, None, None)
GLib.timeout_add(150, lies)
GLib.MainLoop().run()
