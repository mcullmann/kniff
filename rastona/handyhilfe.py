"""Fehlersuche für das Handy: Welche Gründe kann es haben, dass etwas nicht klappt, und woran erkennt man sie?

Vier Wege, vier Prüfungen: teilen (QR-Code), iphone (Meldungen über Bluetooth), android (KDE Connect), kabel.
Die Regeln sind Funktionen ohne Seitenwirkung. Was sie wissen müssen, sammelt `pruefe` ein. Braucht keinen Bildschirm.
"""
import ipaddress
import os
import re
import shutil
import socket
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import einstellungen, handy, handyweb, iphone, netzlage, verbindung  # noqa: E402

GUT, ACHTUNG, SCHLECHT, INFO = "gut", "achtung", "schlecht", "info"
APPLE = "05ac"
VON, BIS = handyweb.PORTS[0], handyweb.PORTS[-1]
GAST = re.compile(r"\bg(ae|ä|a)ste?|guest|gast", re.I)
VARIANTEN = (("teilen", "Fotos und Dateien mit dem QR-Code"), ("iphone", "Meldungen vom iPhone"), ("android", "Android mit der App KDE Connect"), ("rechner", "Zwischenablage mit einem anderen Rechner"), ("kabel", "Handy am Kabel"))


def p(stand, name, text="", schritte=(), tun=None, befehl=""):
    """Ein Ergebnis. tun: (Beschriftung, Aufruf von rastona als Liste)"""
    return {"stand": stand, "name": name, "text": text, "schritte": list(schritte), "tun": {"name": tun[0], "was": list(tun[1])} if tun else None, "befehl": befehl}


# ------------------------------------------------------------ Netz
def regeln_netz(netze, vpn, wlan, firewall):
    """Was jede Verbindung über das Heimnetz braucht."""
    echte = [n for n in netze if not n["vpn"]]
    if not any(ipaddress.ip_address(n["ip"]).is_private for n in echte):
        return [p(SCHLECHT, "Der Rechner ist in keinem Heimnetz", "Ohne WLAN oder Netzwerkkabel kann das Handy ihn nicht finden.", ["Verbinde den Rechner mit demselben WLAN wie das Handy."], ("WLAN öffnen", ["tue", "einstellungen-netz"]))]
    if all(n["ip"].startswith("169.254.") for n in echte):
        return [p(SCHLECHT, "Der Rechner hat keine Adresse bekommen", "Er ist verbunden, aber der Router hat ihm keine Adresse gegeben.", ["Schalte das WLAN aus und wieder ein oder ziehe das Netzwerkkabel kurz ab.", "Hilft das nicht, starte den Router neu."], ("WLAN öffnen", ["tue", "einstellungen-netz"]))]
    aus = [p(GUT, "Der Rechner ist im Heimnetz")]
    if vpn:
        aus.append(p(ACHTUNG, "Am Rechner ist ein VPN an", f"Es leitet alles um ({vpn}) und sperrt dabei oft das Handy aus.", ["Schalte das VPN am Rechner kurz aus und versuche es noch einmal."]))
    if wlan and GAST.search(wlan):
        aus.append(p(ACHTUNG, "Der Rechner ist in einem Gäste-WLAN", f"„{wlan}“ klingt nach einem Netz für Gäste. Dort dürfen Geräte meist nicht miteinander reden.", ["Nimm für Rechner und Handy das normale WLAN."], ("WLAN öffnen", ["tue", "einstellungen-netz"])))
    if d := netzlage.doppelt(echte):
        aus.append(p(ACHTUNG if firewall else INFO, "Der Rechner ist doppelt im selben Netz", "Kabel und WLAN sind gleichzeitig verbunden. Meistens stört das nicht. Gibt es im Netz Regeln für einzelne Geräte, kann es daran scheitern.",
                     ["Klappt es nicht, schalte das WLAN am Rechner aus, solange das Kabel steckt."]) | {"doppelt": [d[0]["name"], d[1]["name"]]})
    aus.append(p(SCHLECHT, "Die Firewall am Rechner lässt das Handy nicht herein", "Sie schützt den Rechner und kennt dein Handy noch nicht.", ["Öffne „Handy“ und klicke dort auf „Für Handys öffnen“."], ("Handy öffnen", ["handy", "--teilen"]))
               if firewall else p(GUT, "Keine Firewall am Rechner steht im Weg"))
    return aus


def neutral(ergebnisse):
    """Dieselben Netzregeln, wenn es um einen zweiten Rechner statt um ein Handy geht"""
    def um(t):
        for a, b in (("Für Rechner und Handy", "Für beide"), ("für Rechner und Handy", "für beide"), ("das Handy", "das andere Gerät"), ("dein Handy", "das andere Gerät"), ("Für Handys öffnen", "Firewall öffnen")):
            t = t.replace(a, b)
        return t
    return [{**e, "name": um(e["name"]), "text": um(e["text"]), "schritte": [um(s) for s in e["schritte"]],
             "tun": {**e["tun"], "was": ["handy", "--rechner"]} if e["tun"] and e["tun"]["was"][0] == "handy" else e["tun"]} for e in ergebnisse]


def regeln_teilen(ports_frei, ordner_gut, platz):
    aus = [p(GUT, "Rastona kann die Seite für das Handy zeigen") if ports_frei else p(SCHLECHT, "Rastona kann die Seite für das Handy nicht zeigen", "Alle Anschlüsse, die Rastona dafür nimmt, sind belegt.", ["Schließe andere Fenster von „Handy“.", "Hilft das nicht, starte den Rechner neu."])]
    if not ordner_gut:
        aus.append(p(SCHLECHT, "In den Ordner für Handysachen darf Rastona nichts legen", "", ["Öffne „Handy“ und wähle mit „Für Experten“ einen anderen Ordner."], ("Handy öffnen", ["handy", "--teilen"])))
    if platz < handyweb.RESERVE * 2:
        aus.append(p(SCHLECHT if platz <= handyweb.RESERVE else ACHTUNG, "Auf dem Rechner ist kaum noch Platz", "Neue Fotos vom Handy passen nicht mehr darauf.", ["Räume etwas auf."], ("Zeigen, was Platz braucht", ["fresser"])))
    return aus


def diagnose(e, neue):
    """Nach dem Versuch mit dem QR-Code. e: was die Seite gemerkt hat (Menge aus da, tls, falsch, klopf); neue: Geräte, die seitdem nach dem Rechner gefragt haben.

    Reihenfolge: das sicherste Zeichen zuerst."""
    if "da" in e:
        return p(GUT, "Dein Handy erreicht den Rechner", "Am Netz liegt es nicht. Du kannst jetzt Fotos und Dateien schicken.")
    if "tls" in e:
        return p(SCHLECHT, "Der Browser am Handy verlangt eine verschlüsselte Seite", "Das Handy hat den Rechner gefunden. Die Seite von Rastona beginnt aber mit http, und dein Browser lässt nur https zu.",
                 ["Tippe auf „Weiter“ oder „Trotzdem öffnen“, wenn der Browser das anbietet.", "Sonst schalte im Browser des Handys „Nur https“ oder „Immer sichere Verbindungen“ kurz aus, oder nimm einen anderen Browser."])
    if "falsch" in e:
        return p(SCHLECHT, "Das Handy hat eine alte Seite geöffnet", "Es erreicht den Rechner, aber mit einem alten Code. Jeder Code gilt nur, solange sein Fenster offen ist.", ["Schließe die Seite am Handy.", "Lies den Code hier noch einmal mit der Kamera."])
    if "klopf" in e:
        return p(SCHLECHT, "Das Handy kommt an, bekommt aber keine Seite", "Die Verbindung steht, bricht dann aber ab.", ["Schalte am Handy VPN, Werbeblocker und „iCloud Privat-Relay“ kurz aus.", "Lies den Code noch einmal."])
    if neue:
        return p(SCHLECHT, "Das Handy findet vermutlich den Rechner, kommt aber nicht durch", "Seit der Code zu sehen ist, hat ein Gerät nach dem Rechner gefragt. Die Seite selbst hat es nicht erreicht. Meist hält dann eine Regel im Router oder WLAN die Verbindung auf.",
                 ["Nimm für beide Geräte dasselbe WLAN, nicht das für Gäste.", "Schalte am Handy ein VPN kurz aus.", "Hast du im Netz eigene Regeln, stehen unten die Angaben dafür."])
    return p(SCHLECHT, "Beim Rechner kam nichts vom Handy an", "Entweder ist das Handy in einem anderen Netz, oder das WLAN trennt die Geräte voneinander.",
             ["Ist am Handy WLAN an? Mit mobilen Daten geht es nicht.", "Steht dort derselbe WLAN-Name wie am Rechner?", "Schalte am Handy ein VPN kurz aus.", "Frage unten nach der Adresse des Handys. Dann kann Rastona genauer nachsehen."])


def wo_ist(s, firewall=""):
    """Ergebnis von netzlage.suche in einfachen Worten"""
    ip = s["ip"]
    if s["art"] == "unsinn":
        return p(INFO, "Das ist keine Adresse", "Eine Adresse sieht so aus: vier Zahlen mit Punkten dazwischen, zum Beispiel 192.0.2.17.", ["iPhone: „Einstellungen“, „WLAN“, auf ⓘ neben deinem WLAN tippen, dort steht „IP-Adresse“.", "Android: „Einstellungen“, „WLAN“ oder „Internet“, auf dein WLAN tippen."])
    if s["art"] == "selbst":
        return p(INFO, "Das ist die Adresse dieses Rechners", "Gesucht ist die Adresse des Handys.")
    if s["art"] == "mobil":
        return p(SCHLECHT, "Das ist keine Adresse aus einem Heimnetz", "Das Handy ist wahrscheinlich über mobile Daten oder ein VPN im Internet.", ["Schalte am Handy WLAN ein.", "Schalte VPN aus."])
    if s["art"] == "ohne":
        return p(SCHLECHT, "Das Handy hat vom Router keine Adresse bekommen", "", ["Schalte am Handy WLAN aus und wieder ein.", "Hilft das nicht, starte den Router neu."])
    if s["art"] == "getrennt":
        if s["ping"]:
            return p(SCHLECHT, "Handy und Rechner sind in getrennten Netzen", "Der Router verbindet die beiden Netze. Es fehlt aber eine Regel, die das Handy zur Seite von Rastona durchlässt.", ["Am einfachsten: Nimm für beide dasselbe WLAN.", "Sonst braucht der Router eine Regel. Die Angaben stehen unten."])
        return p(SCHLECHT, "Handy und Rechner sind in getrennten Netzen", f"{ip} gehört nicht zum Netz des Rechners, und von dort kommt keine Antwort.", ["Nimm für beide dasselbe WLAN, nicht das für Gäste.", "Sollen sie getrennt bleiben, braucht der Router eine Regel. Die Angaben stehen unten."])
    if s["mac"]:
        return p(SCHLECHT if firewall else ACHTUNG, "Der Rechner sieht das Handy", "Beide sind im selben Netz und hören einander. Klappt es trotzdem nicht, hält etwas nur die Seite von Rastona auf.",
                 (["Öffne zuerst die Firewall am Rechner."] if firewall else []) + ["Schalte am Handy VPN, Werbeblocker und „iCloud Privat-Relay“ kurz aus.", "Hast du im Netz Regeln für einzelne Anschlüsse, stehen unten die Angaben."])
    return p(SCHLECHT, "Der Rechner sieht das Handy nicht", "Die Adresse passt zu seinem Netz, aber es kommt keine Antwort. Meist trennt dann das WLAN die Geräte voneinander. Das heißt oft „Geräteisolation“, „Client-Isolation“ oder „Gastmodus“.",
             ["Entsperre das Handy und prüfe es noch einmal, denn schlafende Handys antworten nicht.", "Nimm für beide dasselbe WLAN, nicht das für Gäste.", "Schalte die Isolation im Router für dieses WLAN aus oder erlaube dort genau diese beiden Geräte."])


def angaben_netz(netze, handy_ip="", android=False):
    """Für Experten: was eine Freigabe braucht. [(Bezeichnung, Wert)]"""
    eigene = [n for n in netze if not n["vpn"]]
    wohin = " oder ".join(n["ip"] for n in eigene) or "Rechner"
    aus = [("Rechner", f"{n['ip']}, Netz {n['netz']}, MAC {n['mac'] or 'unbekannt'}, {'WLAN' if n['funk'] else 'Kabel'} ({n['name']})") for n in eigene]
    von = handy_ip or "Handy"
    if android:
        aus += [("KDE Connect, beide Richtungen", f"{von} ↔ {wohin}: UDP 1716, TCP 1716–1764"), ("In getrennten Netzen", "Adresse des Rechners in der App von Hand eintragen, der Rundruf verlässt das Netz nicht")]
    else:
        aus += [("Zwischen zwei Netzen (Router)", f"{von} → {wohin}: TCP {VON}–{BIS}, Antworten zulassen (established)"),
                ("Im selben Netz mit Geräteisolation", f"Zusätzlich ARP (EtherType 0x0806) in beide Richtungen. Filter ohne Gedächtnis (Switch, Access Point) brauchen auch den Rückweg: {wohin} → {von}, TCP Quellport {VON}–{BIS}"),
                ("Wenn Port-Regeln dort nicht reichen", "Zwei Regeln nach MAC-Adresse, Handy → Rechner und zurück. Sie gelten für alle Anschlüsse; danach prüfen, ob sie so weit reichen sollen")]
    if handy_ip != "anderer Rechner":
        aus.append(("Am Handy", "Feste MAC für dieses WLAN einstellen („Private WLAN-Adresse“: Fest oder Aus), sonst passt die Regel später nicht mehr"))
    if d := netzlage.doppelt(eigene):
        aus.append(("Achtung", f"{d[0]['name']} und {d[1]['name']} sind im selben Netz. Regeln nach MAC müssen beide nennen, oder einer von beiden bleibt aus"))
    return aus + [("Aus dem Internet", "keine Freigabe, keine Portweiterleitung")]


# ------------------------------------------------------------ iPhone über Bluetooth
def gesperrter_funk(ort="/sys/class/rfkill"):
    """"" | „taste“ (Schalter oder Taste am Gerät) | „weich“ (Flugmodus)"""
    for d in Path(ort).glob("*"):
        try:
            if (d / "type").read_text().strip() == "bluetooth":
                if (d / "hard").read_text().strip() == "1":
                    return "taste"
                if (d / "soft").read_text().strip() == "1":
                    return "weich"
        except OSError:
            pass
    return ""


def regeln_funk(objekte, sperre):
    """objekte: Auskunft von BlueZ, None wenn der Dienst nicht antwortet"""
    knopf = ("Bluetooth öffnen", ["tue", "einstellungen-bluetooth"])
    if sperre == "taste":
        return [p(SCHLECHT, "Bluetooth ist am Gerät gesperrt", "Ein Schalter oder eine Taste am Rechner hat den Funk abgeschaltet.", ["Suche einen kleinen Schalter am Gehäuse oder eine Taste mit Funk- oder Flugzeugzeichen und drücke sie."])]
    if objekte is None:
        return [p(SCHLECHT, "Der Dienst für Bluetooth läuft nicht", "", ["Starte den Rechner neu.", "Hilft das nicht, startet ihn dieser Befehl im Terminal:"], befehl="sudo systemctl enable --now bluetooth")]
    lage = iphone.lage(objekte)
    if lage["bluetooth"] == "fehlt":
        return [p(SCHLECHT, "Dieser Rechner hat kein Bluetooth", "Ein kleiner USB-Stecker für Bluetooth rüstet es nach.")]
    if lage["bluetooth"] == "aus":
        return [p(SCHLECHT, "Bluetooth ist aus", "Der Flugmodus ist an." if sperre else "", ["Schalte Bluetooth am Rechner ein."], knopf)]
    return [p(GUT, "Bluetooth ist an")]


def regeln_iphone(objekte, sperre, an, rastona, stoert, stumme=0):
    aus = regeln_funk(objekte, sperre)
    if aus[-1]["stand"] != GUT:
        return aus
    if not any(iphone.WERBUNG in o for o in objekte.values()):
        aus.append(p(ACHTUNG, "Dieses Bluetooth ist sehr alt", "Es kann sich dem iPhone nicht selbst bemerkbar machen. Meldungen brauchen Bluetooth 4 oder neuer.", ["Ein neuer USB-Stecker für Bluetooth kostet wenig und hilft."]))
    if not rastona:
        aus.append(p(SCHLECHT, "Rastona läuft gerade nicht", "Die Meldungen vom iPhone zeigt die Oberfläche von Rastona.", ["Melde dich ab und wähle beim Anmelden „Rastona“."]))
    knopf = ("Handy öffnen", ["handy", "--iphone"])
    aus.append(p(GUT, "Meldungen vom iPhone sind eingeschaltet") if an else p(SCHLECHT, "Meldungen vom iPhone sind ausgeschaltet", "", ["Schalte sie in „Handy“ ein."], knopf))
    lage = iphone.lage(objekte)
    if not lage["name"]:
        aus.append(p(SCHLECHT, "Es ist noch kein iPhone gekoppelt", "", ["Öffne „Handy“ und klicke auf „iPhone koppeln“.", "Steht der Rechner nicht in der Liste am iPhone, tippe dort in den Bluetooth-Einstellungen bei einem alten Eintrag des Rechners auf ⓘ und „Dieses Gerät ignorieren“."], knopf))
        return aus
    aus.append(p(GUT, f"„{lage['name']}“ ist gekoppelt"))
    if not lage["verbunden"]:
        aus.append(p(SCHLECHT, "Das iPhone ist gerade nicht verbunden", "Es verbindet sich von selbst, wenn es in der Nähe und Bluetooth an ist.",
                     ["Schalte am iPhone Bluetooth aus und wieder ein. Nimm dafür „Einstellungen“, nicht das Kontrollzentrum.", "Kommt es nicht zurück, trenne beide und kopple neu: am iPhone ⓘ und „Dieses Gerät ignorieren“, am Rechner in „Bluetooth“ das iPhone entfernen."], ("Bluetooth öffnen", ["tue", "einstellungen-bluetooth"])))
    elif not lage["meldet"]:
        aus.append(p(SCHLECHT, "Das iPhone teilt seine Mitteilungen noch nicht", "Verbunden ist es. Es fehlt nur deine Erlaubnis am iPhone.", ["Öffne am iPhone „Einstellungen“ und „Bluetooth“.", "Tippe auf ⓘ neben dem Rechner.", "Schalte „Systemmitteilungen teilen“ ein."]))
    else:
        aus.append(p(GUT, "Das iPhone schickt seine Mitteilungen"))
    if not stoert:
        aus.append(p(ACHTUNG, "Am Rechner ist gerade Ruhe eingestellt", "Meldungen landen nur in der Liste und springen nicht auf.", ["Schalte „Nicht stören“ aus, wenn du sie sofort sehen willst."], ("Meldungen öffnen", ["tue", "einstellungen-meldungen"])))
    if stumme:
        aus.append(p(INFO, f"{stumme} App ist stumm geschaltet" if stumme == 1 else f"{stumme} Apps sind stumm geschaltet", "Das hast du in „Handy“ so gewählt. Von ihnen erscheint nichts am Rechner.", (), knopf))
    return aus


# ------------------------------------------------------------ Android mit KDE Connect
def regeln_android(dienst, geraete, port_fremd, rechte):
    """geraete: Liste aus handy.geraete oder None, wenn der Dienst nicht antwortet; rechte: {id: an} des ersten verbundenen Handys"""
    knopf = ("Handy öffnen", ["handy", "--kde"])
    if not dienst:
        return [p(SCHLECHT, "KDE Connect ist am Rechner noch nicht eingerichtet", "", ["Öffne „Handy“, wähle Android und klicke auf „Einrichten“."], knopf)]
    aus = [p(GUT, "KDE Connect ist am Rechner eingerichtet")]
    if port_fremd:
        aus.append(p(SCHLECHT, "Ein anderes Programm belegt den Anschluss von KDE Connect", "Das kann zum Beispiel „GSConnect“ sein.", ["Beende das andere Programm oder melde dich einmal ab und wieder an."]))
    if geraete is None:
        aus.append(p(SCHLECHT, "Der Dienst von KDE Connect antwortet nicht", "", ["Melde dich ab und wieder an."]))
        return aus
    eigene = [g for g in geraete if g["gekoppelt"]]
    if not geraete:
        aus.append(p(SCHLECHT, "Der Rechner sieht kein Handy", "", ["Öffne am Handy die App „KDE Connect“.", "Prüfe, ob beide im selben WLAN sind.", "Trage in der App über das Menü die Adresse des Rechners von Hand ein. Sie steht unten."], knopf))
    elif not eigene:
        aus.append(p(SCHLECHT, f"„{geraete[0]['name']}“ ist da, aber noch nicht verbunden", "", ["Klicke in „Handy“ auf „Verbinden“ und nimm die Anfrage am Handy an."], knopf))
    elif not any(g["nah"] for g in eigene):
        aus.append(p(SCHLECHT, f"„{eigene[0]['name']}“ ist gerade nicht erreichbar", "", ["Entsperre das Handy und öffne die App „KDE Connect“.", "Erlaube der App, im Hintergrund zu laufen: „Einstellungen“, „Apps“, „KDE Connect“, „Akku“, „Nicht eingeschränkt“."], knopf))
    else:
        aus.append(p(GUT, f"„{next(g for g in eigene if g['nah'])['name']}“ ist verbunden"))
        if rechte.get("kdeconnect_notifications") is False:
            aus.append(p(SCHLECHT, "Meldungen sind am Rechner abgeschaltet", "", ["Schalte in „Handy“ beim Handy „Meldungen von dort hier zeigen“ ein."], knopf))
        else:
            aus.append(p(INFO, "Kommen keine Meldungen an?", "Das kann nur am Handy nachgesehen werden.", ["Öffne in der App dein Rechner-Symbol und erlaube den Zugriff auf Benachrichtigungen.", "Erlaube der App, im Hintergrund zu laufen."]))
    return aus


def regeln_rechner(dienst, geraete, port_fremd, rechte, gesperrt=()):
    """Wie regeln_android, für einen zweiten Rechner. gesperrt: Namen oder Adressen, die sich melden, aber niemanden hereinlassen"""
    knopf = ("Rechner verbinden", ["handy", "--rechner"])
    if not dienst:
        return [p(SCHLECHT, "KDE Connect ist hier noch nicht eingerichtet", "", ["Klicke auf „Rechner verbinden“ und dann auf „Einrichten“."], knopf)]
    aus = [p(GUT, "KDE Connect ist hier eingerichtet")]
    if port_fremd:
        aus.append(p(SCHLECHT, "Ein anderes Programm belegt den Anschluss von KDE Connect", "Das kann zum Beispiel „GSConnect“ sein.", ["Beende das andere Programm oder melde dich einmal ab und wieder an."]))
    if geraete is None:
        return aus + [p(SCHLECHT, "Der Dienst von KDE Connect antwortet nicht", "", ["Melde dich ab und wieder an."])]
    eigene = [g for g in geraete if g["gekoppelt"]]
    if any(g["nah"] for g in eigene):
        aus.append(p(GUT, f"„{next(g for g in eigene if g['nah'])['name']}“ ist verbunden"))
        if rechte.get("kdeconnect_clipboard") is False:
            aus.append(p(SCHLECHT, "Die Zwischenablage wird nicht geteilt", "", ["Öffne „Handy“, klicke beim anderen Rechner auf „Mehr“ und schalte „Zwischenablage teilen“ ein."], knopf))
        else:
            aus.append(p(INFO, "Kommt Kopiertes nicht an?", "Geteilt wird Text, keine Bilder und keine Passwörter.", ["Sieh am anderen Rechner nach, ob dort „Zwischenablage“ eingeschaltet ist."]))
        return aus
    if gesperrt:
        aus.append(p(SCHLECHT, f"„{gesperrt[0]}“ ist da, lässt diesen Rechner aber nicht herein", "Meistens ist das die Firewall am anderen Rechner.",
                     ["Windows: Stelle dein Netz unter „Netzwerk und Internet“ auf „Privates Netzwerk“.", "Suche im Startmenü nach „Firewall“, wähle „App durch die Firewall zulassen“ und setze bei „KDE Connect“ das Häkchen unter „Privat“.",
                      "Linux mit Rastona: Öffne dort „Handy“ und klicke auf den Knopf, der die Firewall öffnet."], knopf))
    elif eigene:
        aus.append(p(SCHLECHT, f"„{eigene[0]['name']}“ ist gerade nicht erreichbar", "", ["Ist der andere Rechner an und im selben Netz?", "Öffne dort „KDE Connect“, bei Rastona „Handy“.", "Bei Windows sperrt oft die Firewall. Stelle dort dein Netz auf „Privates Netzwerk“."], knopf))
    elif geraete:
        aus.append(p(SCHLECHT, f"„{geraete[0]['name']}“ ist da, aber noch nicht verbunden", "", ["Klicke auf „Verbinden“ und nimm die Anfrage am anderen Rechner an."], knopf))
    else:
        aus.append(p(SCHLECHT, "Kein anderer Rechner ist zu sehen", "", ["Öffne am anderen Rechner „KDE Connect“, bei Rastona „Handy“ und dann „Rechner verbinden“.", "Prüfe, ob beide im selben Netz sind.", "Bei Windows sperrt oft die Firewall. Stelle dort dein Netz auf „Privates Netzwerk“."], knopf))
    return aus


# ------------------------------------------------------------ Kabel
def am_usb(ort="/sys/bus/usb/devices"):
    """Angesteckte Handys: [{name, apfel, dateien}]. dateien: Das Handy bietet gerade Dateien oder Fotos an (MTP oder PTP)."""
    aus = []

    def lies(d, was):
        try:
            return (d / was).read_text(errors="replace").strip()
        except OSError:
            return ""
    for d in sorted(Path(ort).glob("*")):
        if ":" in d.name or not (hersteller := lies(d, "idVendor")):
            continue
        teile = [(lies(t, "bInterfaceClass"), lies(t, "bInterfaceSubClass"), lies(t, "interface").upper()) for t in d.glob(d.name + ":*")]
        name = lies(d, "product")
        apfel = hersteller == APPLE and bool(re.search(r"iPhone|iPad|iPod", name))
        mtp = any(k == "06" or "MTP" in n for k, _, n in teile)
        adb = any((k, u) == ("ff", "42") for k, u, _ in teile)       # Android mit Fehlersuche über USB
        bekannt = hersteller in ("18d1", "04e8", "2717", "12d1", "22b8", "2a70", "0fce", "1004", "0bb4", "22d9", "29a9", "2d95", "2ae5", "339b")
        # Drucker und Kameras melden auch die Klasse 06; die Hersteller oben bauen auch Tastaturen und Platten.
        if apfel or adb or bekannt and (mtp or not any(k in ("03", "08", "09", "07") for k, _, _ in teile)):
            aus.append({"name": name or "Handy", "apfel": apfel, "dateien": mtp})
    return aus


def regeln_kabel(usb, sichtbar, kann, usbmuxd):
    """sichtbar: Namen der Handys, die „Dateien“ schon zeigt; kann: Teile von gvfs, die da sind"""
    if sichtbar:
        return [p(GUT, f"„{sichtbar[0]}“ ist angeschlossen", "Es steht links in „Dateien“ und auf der Startseite von „Handy“.", ["Bleibt der Ordner leer, entsperre das Handy, ziehe das Kabel ab und stecke es wieder an."], ("Handy öffnen", ["handy"]))]
    if not usb:
        return [p(SCHLECHT, "Der Rechner bemerkt kein Handy am Kabel", "Viele Kabel können nur laden.", ["Nimm ein anderes Kabel, am besten das vom Handy.", "Stecke es direkt in den Rechner, nicht in einen Verteiler.", "Entsperre das Handy."])]
    h = usb[0]
    aus = [p(GUT, f"„{h['name']}“ steckt am Rechner")]
    if h["apfel"]:
        if "afc" not in kann or not usbmuxd:
            aus.append(p(SCHLECHT, "Für iPhones am Kabel fehlt ein Baustein", "", ["Hole in der Softwareverwaltung die Pakete „usbmuxd“ und, falls es das gibt, „gvfs-afc“.", "Fotos gehen auch ohne Kabel mit dem QR-Code."], ("Mit QR-Code schicken", ["handy", "--teilen"])))
        else:
            aus.append(p(SCHLECHT, "Das iPhone vertraut dem Rechner noch nicht", "", ["Entsperre das iPhone.", "Tippe auf „Vertrauen“ und gib deinen Code ein.", "Kommt keine Frage, ziehe das Kabel ab und stecke es wieder an."]))
    elif "mtp" not in kann:
        aus.append(p(SCHLECHT, "Für Handys am Kabel fehlt ein Baustein", "", ["„rastona pruefen“ im Terminal nennt den Befehl, der ihn holt."], befehl="rastona pruefen"))
    elif not h["dateien"]:
        aus.append(p(SCHLECHT, "Das Handy lädt nur", "Es zeigt dem Rechner seine Dateien noch nicht.", ["Entsperre das Handy und ziehe die Leiste von oben herunter.", "Tippe auf „Wird über USB geladen“.", "Wähle „Dateien übertragen“."]))
    else:
        aus.append(p(SCHLECHT, "Das Handy ist gesperrt oder noch nicht bereit", "", ["Entsperre das Handy.", "Ziehe das Kabel ab und stecke es wieder an."]))
    return aus


# ------------------------------------------------------------ Einsammeln
def port_frei(port, art=socket.SOCK_STREAM, ip=""):
    with socket.socket(socket.AF_INET, art) as s:
        try:
            s.bind((ip, port))
            return True
        except OSError:
            return False


def bluez(bus=None):
    try:
        bus = bus or Gio.bus_get_sync(Gio.BusType.SYSTEM)
        return bus.call_sync("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, None, Gio.DBusCallFlags.NONE, 4000).unpack()[0]
    except GLib.Error:
        return None


def name_da(bus, name):
    try:
        return bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (name,)), None, 0, 2000).unpack()[0]
    except GLib.Error:
        return False


def pruefe(variante):
    e = einstellungen.Einstellungen()["system"]
    if variante == "teilen":
        netze, fw = netzlage.netze(), handy.firewall()
        aus = regeln_netz(netze, netzlage.vpn_an(), netzlage.wlanname(), fw)
        o = handy.zielordner()
        da = next((x for x in (o, *o.parents) if x.is_dir()), Path.home())
        ip = next((a for _, a in handyweb.adressen()), "")
        return aus + (regeln_teilen(any(port_frei(x, ip=ip) for x in handyweb.PORTS), os.access(da, os.W_OK), shutil.disk_usage(da).free) if ip else [])
    if variante == "iphone":
        try:
            sitzung = Gio.bus_get_sync(Gio.BusType.SESSION)
            rastona = name_da(sitzung, "io.github.mcullmann.Rastona")
        except GLib.Error:
            rastona = False
        stumme = e.get("handy.stumm")
        return regeln_iphone(bluez(), gesperrter_funk(), e.get("handy.iphone") is True, rastona, e.get("meldung.still") is not True, len(stumme) if isinstance(stumme, list) else 0)
    if variante in ("android", "rechner"):
        dienst, liste, rechte, fremd, gesperrt = handy.dienst_da(), None, {}, False, []
        ohr = verbindung.horcher() if dienst and variante == "rechner" else None
        if dienst:
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION)
                fremd = not name_da(bus, handy.DIENST) and not port_frei(verbindung.HAFEN)
                handy.rufe(bus, "", handy.RUFNAME, "forceOnNetworkChange", None, 15000)
                GLib.usleep(2_500_000)      # bis sich Handys in der Nähe gemeldet haben
                liste = [g for g in handy.geraete(bus) if g["rechner"] == (variante == "rechner")]
                gesperrt = verbindung.wer_sperrt(ohr)
                k = next((g["id"] for g in liste if g["gekoppelt"] and g["nah"]), "")
                rechte = {r["id"]: r["an"] for r in handy.rechte(bus, k)} if k else {}
            except GLib.Error:
                pass
            finally:
                if ohr:
                    ohr.close()
        aus = regeln_rechner(dienst, liste, fremd, rechte, gesperrt) if variante == "rechner" else regeln_android(dienst, liste, fremd, rechte)
        nah = any(g["nah"] and g["gekoppelt"] for g in liste or [])
        netz = [] if nah else regeln_netz(netzlage.netze(), netzlage.vpn_an(), netzlage.wlanname(), handy.firewall())
        return (neutral(netz) if variante == "rechner" else netz) + aus
    mounts = Path("/usr/share/gvfs/mounts")
    muxd = shutil.which("usbmuxd", path=os.environ.get("PATH", "") + ":/usr/sbin:/usr/bin:/sbin")
    return regeln_kabel(am_usb(), [n for n, _ in handy.am_kabel(Gio.VolumeMonitor.get())], {x for x in ("mtp", "gphoto2", "afc") if (mounts / f"{x}.mount").exists()}, bool(muxd))


def angaben(variante, handy_ip=""):
    if variante in ("teilen", "android", "rechner"):
        return angaben_netz(netzlage.netze(), handy_ip or ("anderer Rechner" if variante == "rechner" else ""), variante != "teilen")
    if variante == "iphone":
        return [("Netz", "keine Freigabe nötig, alles läuft über Bluetooth Low Energy"), ("Dienst am iPhone", f"ANCS {iphone.DIENST}"), ("Voraussetzung", "Bluetooth 4.0, BlueZ mit LEAdvertisingManager1, gekoppelt und „Systemmitteilungen teilen“ an")]
    return [("Netz", "keine Freigabe nötig"), ("Bausteine", "gvfs mit mtp, gphoto2 und afc; für iPhones dazu usbmuxd")]
