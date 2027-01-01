"""Macht aus den Angaben von Home Assistant das, was das Widget zeigt: je Gerät Name, Zustand in Worten, Zeichen, Farbe und passende Regler.

Reine Rechnung ohne Netz und ohne Oberfläche. Zustände und Betriebsarten kommen in den Worten von Home Assistant, das übersetzt sie selbst.

Ein Regler („Feld“) ist ein dict. „ruf“ sagt, was er in Home Assistant auslöst: [Bereich, Aktion, Name der Angabe, feste Angaben].
"""
import math
import re
from datetime import datetime, timezone

WEG = ("unavailable", "unknown")
AUS = {"off", "closed", "docked", "idle", "standby", "locked", "disarmed", "not_home", "paused", "below_horizon", "none", "", *WEG}
# Womit man etwas tun kann, in der Reihenfolge, in der es im Raum steht
REIHE = ("light", "switch", "vacuum", "climate", "cover", "media_player", "fan", "lock", "alarm_control_panel", "scene", "script", "input_boolean", "lawn_mower", "humidifier",
         "water_heater", "valve", "camera", "siren", "button", "input_button", "select", "input_select", "number", "input_number", "timer", "counter", "text", "input_text", "remote",
         "weather", "person", "sensor", "binary_sensor", "automation", "update", "image", "device_tracker", "todo", "calendar")
RANG = {d: i for i, d in enumerate(REIHE)}
# Reine Messwerte stehen nur im Raum, wenn sie für Menschen gemacht sind; der Rest ist über die Suche zu finden.
MESSWERTE = {"temperature", "humidity", "carbon_dioxide", "power", "energy", "illuminance", "pm25", "aqi", "door", "window", "garage_door", "opening", "motion", "occupancy", "presence", "moisture", "smoke", "gas"}
SELTEN = {"automation", "update", "image", "device_tracker", "todo", "calendar", "text", "input_text", "number", "input_number", "select", "input_select", "counter", "remote", "siren"}
DRUECKBAR = {"scene": "turn_on", "script": "turn_on", "button": "press", "input_button": "press"}
# Woran man die Lampe einer Kamera erkennt, und was nur so heißt: Licht für die Nachtsicht, Lämpchen am Gehäuse, Zeitpläne
LAMPE = re.compile(r"flood|spot_?light|white_?(light|led)|flutlicht|scheinwerfer|strahler|weisslicht|projecteur|faretto|proyector", re.I)
KEINE_LAMPE = re.compile(r"status|infra|(^|[_ ])ir([_ ]|$)|night_?vision|nachtsicht|indicator|privacy|event|schedule", re.I)
HEIKEL = {"garage", "gate", "door"}      # Öffnet sich ein Tor aus Versehen, steht das Haus offen.
# Falls Home Assistant keine Zeichen nennt (sehr alte Fassungen)
ZEICHEN = {"light": "lightbulb", "switch": "toggle-switch-variant", "vacuum": "robot-vacuum", "climate": "thermostat", "cover": "window-shutter", "media_player": "cast", "fan": "fan", "lock": "lock",
           "alarm_control_panel": "shield", "scene": "palette", "script": "script-text", "lawn_mower": "robot-mower", "camera": "video", "sensor": "eye", "binary_sensor": "radiobox-blank",
           "person": "account", "weather": "weather-partly-cloudy", "button": "button-pointer", "timer": "timer-outline", "automation": "robot"}
# Saugstufen und Gebläse übersetzt Home Assistant oft nicht, weil jeder Hersteller sie anders nennt.
STUFEN = {"off": "Aus", "quiet": "Leise", "silent": "Leise", "gentle": "Sanft", "low": "Niedrig", "balanced": "Mittel", "standard": "Normal", "normal": "Normal", "medium": "Mittel", "high": "Hoch",
          "strong": "Stark", "turbo": "Turbo", "max": "Voll", "min": "Wenig", "auto": "Automatisch", "eco": "Sparsam", "custom": "Eigene"}
WETTER = {"clear-night": "night", "partlycloudy": "partly-cloudy", "exceptional": "sunny-alert"}


def bereich(kennung):
    return kennung.partition(".")[0]


def zahl(x, sonst=None):
    """Eine echte Zahl, sonst die Vorgabe"""
    try:
        z = float(x)
    except (TypeError, ValueError):
        return sonst
    return z if math.isfinite(z) and not isinstance(x, bool) else sonst


def zeitpunkt(text):
    """„2026-12-31T07:16:34+00:00“ -> Sekunden seit 1970, 0: unlesbar"""
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        return int((t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp())
    except (ValueError, OverflowError):
        return 0


def hexfarbe(rgb):
    return "#%02x%02x%02x" % tuple(min(255, max(0, int(x))) for x in rgb[:3])


def als_text(x):
    return x if isinstance(x, str) else ""


class Haus:
    """Alles, was Home Assistant über sich verraten hat. hausdienst.py füllt es, ding() und liste() lesen daraus."""

    def __init__(self, sprache="de"):
        self.sprache = sprache
        self.zustand = {}           # Kennung -> {"s": Zustand, "a": Merkmale, "lc": seit}
        self.eintrag, self.geraete, self.raeume = {}, {}, []
        self.worte, self.zeichen = {}, {"entity": {}, "entity_component": {}}
        self.zuordnung = {}         # Sauger -> Räume, die Home Assistant ihm zuordnet
        self.bilder = {}            # Kennung -> Datei
        self.sprechend = set()      # Kameras, durch die man sprechen kann

    # ------------------------------------------------------------ Einlesen
    def nimm(self, e):
        """Ein Ereignis von subscribe_entities. Gibt die Kennungen zurück, bei denen sich etwas tat, und die weggefallenen."""
        neu, weg = set(), set()
        for k, z in (e.get("a") or {}).items():
            self.zustand[k] = {"s": str(z.get("s", "")), "a": dict(z.get("a") or {}), "lc": z.get("lc") or z.get("lu") or 0}
            neu.add(k)
        for k, z in (e.get("c") or {}).items():
            alt = self.zustand.get(k)
            if not alt:
                continue
            dazu = z.get("+") or {}
            if "s" in dazu:
                alt["s"] = str(dazu["s"])
            alt["lc"] = dazu.get("lc", alt["lc"])
            alt["a"].update(dazu.get("a") or {})
            for m in (z.get("-") or {}).get("a") or []:
                alt["a"].pop(m, None)
            neu.add(k)
        for k in e.get("r") or []:
            if self.zustand.pop(k, None):
                weg.add(k)
        return neu, weg

    # ------------------------------------------------------------ Namen, Orte, Worte
    def a(self, k):
        return self.zustand[k]["a"]

    def s(self, k):
        return self.zustand[k]["s"] if k in self.zustand else "unavailable"

    def kann(self, k):
        f = self.a(k).get("supported_features")
        return f if isinstance(f, int) else 0

    def name(self, k):
        return als_text(self.a(k).get("friendly_name")).strip() or k.partition(".")[2].replace("_", " ")

    def kurzname(self, k):
        """Name ohne den des Geräts, zu dem es gehört: „Robbi Wassermenge“ -> „Wassermenge“"""
        n, g = self.name(k), self.geraete.get(self.geraet(k), {}).get("name") or ""
        return n[len(g):].strip() if g and n.lower().startswith(g.lower() + " ") else n

    def geraet(self, k):
        return self.eintrag.get(k, {}).get("di") or ""

    def raum(self, k):
        e = self.eintrag.get(k, {})
        return e.get("ai") or self.geraete.get(e.get("di"), {}).get("area_id") or ""

    def raumname(self, r):
        return next((x["name"] for x in self.raeume if x["id"] == r), "")

    def nebensache(self, k):
        """Versteckte Einträge sowie solche, die Home Assistant als Einstellung oder Diagnose führt."""
        e = self.eintrag.get(k, {})
        return bool(e.get("hb")) or "ec" in e

    def wort(self, k, wert, merkmal=""):
        """Ein Zustand oder der Wert eines Merkmals in Worten"""
        if wert is None:
            return ""
        wert, b, e = str(wert), bereich(k), self.eintrag.get(k, {})
        mitte = f"state_attributes.{merkmal}.state" if merkmal else "state"
        wege = [f"component.{e.get('pl')}.entity.{b}.{e['tk']}.{mitte}.{wert}"] if e.get("tk") else []
        klasse = self.a(k).get("device_class") if k in self.zustand else None
        wege += [f"component.{b}.entity_component.{x}.{mitte}.{wert}" for x in (klasse, "_") if x]
        if fund := next((self.worte[w] for w in wege if w in self.worte), None):
            return fund
        if not merkmal and wert in WEG:
            return "nicht erreichbar" if wert == "unavailable" else "unbekannt"
        if merkmal and wert.lower() in STUFEN:
            return STUFEN[wert.lower()]
        klar = wert.replace("_", " ")
        return klar[:1].upper() + klar[1:]

    def ziffern(self, z, stellen=None):
        """Eine Zahl, wie man sie in dieser Sprache schreibt"""
        t = f"{z:.{stellen}f}" if stellen is not None else f"{z:.2f}".rstrip("0").rstrip(".") if abs(z) < 1e15 else str(z)
        ganz, _, bruch = t.partition(".")
        t = ganz if not bruch.strip("0") else t         # „112“ statt „112,00“
        t = "0" if t == "-0" else t
        return t if self.sprache == "en" else t.replace(".", ",")

    def mit_einheit(self, z, einheit, stellen=None):
        return f"{self.ziffern(z, stellen)}\u202f{einheit}" if einheit else self.ziffern(z, stellen)

    def zeichenname(self, k):
        """Name des Zeichens (mdi) wie in Home Assistant: eigenes, dann das der Integration, dann das der Geräteart"""
        a, e, b, s = self.a(k), self.eintrag.get(k, {}), bereich(k), self.s(k)
        eigen = a.get("icon") or e.get("ic")
        if als_text(eigen).startswith("mdi:"):
            return eigen[4:]
        if b == "weather" and s not in WEG:
            return "weather-" + WETTER.get(s, s)
        orte = []
        if e.get("tk"):
            orte.append(self.zeichen["entity"].get(e.get("pl"), {}).get(b, {}).get(e["tk"]))
        art = self.zeichen["entity_component"].get(b, {})
        orte += [art.get(a.get("device_class")), art.get("_")]
        for o in orte:
            if not isinstance(o, dict):
                continue
            wahl = (o.get("state") or {}).get(s)
            if not wahl and isinstance(o.get("range"), dict) and (z := zahl(s)) is not None:
                stufen = sorted(((zahl(x), y) for x, y in o["range"].items() if zahl(x) is not None), key=lambda x: x[0])
                wahl = next((y for x, y in reversed(stufen) if z >= x), None)
            wahl = wahl or o.get("default")
            if als_text(wahl).startswith("mdi:"):
                return wahl[4:]
        return ZEICHEN.get(b, "help-circle-outline")

    # ------------------------------------------------------------ Zustand
    def an(self, k):
        s, b = self.s(k), bereich(k)
        if b in ("scene", "button", "input_button", "sensor", "number", "input_number", "select", "input_select", "text", "input_text", "weather", "image", "event", "counter", "camera", "todo", "calendar"):
            return False
        if b == "lock":
            return s not in ("locked", *WEG)
        if b == "media_player":
            return s in ("on", "playing", "buffering", "paused")
        if b == "timer":
            return s == "active"
        return s not in AUS

    def farbe(self, k):
        """Farbe, in der ein eingeschaltetes Gerät leuchtet; leer: keine besondere"""
        a, s, b = self.a(k), self.s(k), bereich(k)
        if not self.an(k):
            return "#e0533d" if s in ("jammed", "problem") else ""
        if b == "light":
            rgb = a.get("rgb_color")
            return hexfarbe(rgb) if isinstance(rgb, (list, tuple)) and len(rgb) >= 3 and all(zahl(x) is not None for x in rgb[:3]) else "#ffb300"
        if b in ("climate", "water_heater"):
            tut = a.get("hvac_action") or s
            return {"heating": "#ff7a33", "heat": "#ff7a33", "preheating": "#ff7a33", "cooling": "#2f9bff", "cool": "#2f9bff", "drying": "#e39a13", "dry": "#e39a13", "fan": "#17a2b8", "fan_only": "#17a2b8",
                    "idle": "#7a8794", "heat_cool": "#2ba56b", "auto": "#2ba56b"}.get(tut, "#ff7a33")
        if b in ("vacuum", "lawn_mower"):
            return {"error": "#e0533d", "returning": "#e39a13"}.get(s, "#17a2b8" if b == "vacuum" else "#2ba56b")
        if b == "binary_sensor":
            return "#e0533d" if a.get("device_class") in ("smoke", "gas", "carbon_monoxide", "moisture", "problem", "safety", "tamper", "battery") else "#e39a13"
        return {"cover": "#8f6fe0", "valve": "#2f9bff", "fan": "#17a2b8", "media_player": "#2f9bff", "lock": "#e0533d", "alarm_control_panel": "#e0533d" if s == "triggered" else "#2ba56b", "siren": "#e0533d",
                "humidifier": "#2f9bff", "person": "#2ba56b", "device_tracker": "#2ba56b", "update": "#e39a13"}.get(b, "#ffb300")

    def fuellung(self, k):
        """Wie weit die Kachel gefüllt ist, 0 bis 100; -1: gar nicht. Bei Licht die Helligkeit, beim Rollo die Öffnung."""
        a, b = self.a(k), bereich(k)
        if not self.an(k):
            return -1
        if b == "light" and zahl(a.get("brightness")) is not None:
            return max(1, round(zahl(a["brightness"]) / 2.55))
        merk = {"cover": "current_position", "valve": "current_position", "fan": "percentage", "update": "update_percentage"}.get(b)
        return round(zahl(a[merk])) if merk and zahl(a.get(merk)) is not None else -1

    def text(self, k):
        """Der Zustand in wenigen Worten"""
        a, s, b = self.a(k), self.s(k), bereich(k)
        if s == "unavailable":
            return self.wort(k, s)
        if b in ("scene", "button", "input_button", "image", "event", "conversation", "notify", "tts", "stt"):
            return ""
        if s == "unknown" or s.lower() == "none":
            return self.wort(k, "unknown") if s == "unknown" else ""
        grad = a.get("temperature_unit") or "°"
        if b == "light" and self.fuellung(k) >= 0:
            return f"{self.fuellung(k)}\u202f%"
        if b in ("cover", "valve") and s == "open" and 0 < self.fuellung(k) < 100:
            return f"{self.wort(k, s)} · {self.fuellung(k)}\u202f%"
        if b == "fan" and self.fuellung(k) > 0:
            return f"{self.fuellung(k)}\u202f%"
        if b in ("climate", "water_heater"):
            ist = zahl(a.get("current_temperature"))
            wort = self.wort(k, a["hvac_action"], "hvac_action") if a.get("hvac_action") and s != "off" else self.wort(k, s)
            return f"{self.mit_einheit(ist, grad)} · {wort}" if ist is not None else wort
        if b == "humidifier" and zahl(a.get("current_humidity")) is not None:
            return f"{self.mit_einheit(zahl(a['current_humidity']), '%')} · {self.wort(k, s)}"
        if b == "media_player" and s in ("playing", "paused") and a.get("media_title"):
            return str(a["media_title"])
        if b == "weather" and zahl(a.get("temperature")) is not None:
            return f"{self.mit_einheit(zahl(a['temperature']), grad)} · {self.wort(k, s)}"
        if b == "update" and s == "on" and a.get("latest_version"):
            return f"Neu: {a['latest_version']}"
        if a.get("device_class") == "timestamp" and zeitpunkt(s):
            return ""               # die Oberfläche schreibt den Zeitpunkt aus
        z = zahl(s) if b in ("sensor", "number", "input_number", "counter", "todo", "geo_location", "air_quality") else None
        if z is not None:
            stellen = self.eintrag.get(k, {}).get("dp")
            return self.mit_einheit(z, als_text(a.get("unit_of_measurement")), stellen if isinstance(stellen, int) and 0 <= stellen < 9 else None)
        if b in ("select", "input_select", "input_text", "text"):
            return "••••" if a.get("mode") == "password" else self.wort(k, s) if "select" in b else s
        return self.wort(k, s)

    def haupt(self, k):
        """Was ein Klick auf die Kachel tut; None: Er öffnet die Regler."""
        s, b, f = self.s(k), bereich(k), self.kann(k)
        if s == "unavailable":
            return None
        if b in DRUECKBAR:
            return ["script", "turn_off", "", {}] if b == "script" and s == "on" else [b, DRUECKBAR[b], "", {}]
        if b in ("light", "switch", "input_boolean", "fan", "humidifier", "remote"):
            return [b, "turn_off" if s == "on" else "turn_on", "", {}]
        if b == "media_player":
            if s in ("playing", "paused") and f & 16385:
                return [b, "media_play_pause", "", {}]
            return [b, "turn_on" if s in ("off", "standby") else "turn_off", "", {}] if f & (128 if s in ("off", "standby") else 256) else None
        if b in ("cover", "valve") and self.a(k).get("device_class") not in HEIKEL and f & 3 == 3:
            nach = {"cover": "_cover", "valve": "_valve"}[b]
            if s in ("opening", "closing") and f & 8:
                return [b, "stop" + nach, "", {}]
            return [b, ("open" if s in ("closed", "closing") else "close") + nach, "", {}]
        if b == "timer":
            return [b, "pause" if s == "active" else "start", "", {}]
        if b == "counter":
            return [b, "increment", "", {}]
        return None

    # ------------------------------------------------------------ Regler
    def felder(self, k):
        if self.s(k) == "unavailable":
            return []
        bau = getattr(self, "felder_" + bereich(k).replace("input_", ""), None)
        return [f for f in bau(k) if f] if bau else []

    def auswahl(self, k, name, merkmal, liste, dienst, angabe=None, wert=None, roh=False):
        """Eine Auswahlliste, oder None, wenn es nichts zu wählen gibt"""
        a = self.a(k)
        werte = [str(x) for x in a.get(liste) or [] if x is not None] if isinstance(a.get(liste), (list, tuple)) else []
        if not werte:
            return None
        wert = a.get(merkmal) if wert is None else wert
        return {"art": "wahl", "name": name, "wert": "" if wert is None else str(wert), "werte": [[x, x if roh else self.wort(k, x, merkmal)] for x in werte], "ruf": [bereich(k), dienst, angabe or merkmal, {}]}

    @staticmethod
    def regler(name, wert, von, bis, schritt, einheit, ruf, **mehr):
        return {"art": "regler", "name": name, "wert": wert, "von": von, "bis": bis, "schritt": schritt or 1, "einheit": einheit, "ruf": ruf, **mehr}

    @staticmethod
    def knopf(text, bild, dienst, an=False, frage=False, **angaben):
        return {"text": text, "bild": bild, "ruf": [*dienst.split("."), "", angaben], "an": an, "frage": frage}

    def schalter(self, k, name="Eingeschaltet"):
        b = bereich(k)
        return {"art": "schalter", "name": name, "an": self.an(k), "ein": [b, "turn_on", "", {}], "aus": [b, "turn_off", "", {}]}

    def felder_light(self, k):
        a, an = self.a(k), self.s(k) == "on"
        modi = set(a.get("supported_color_modes") or [])
        aus = [self.schalter(k)]
        if modi - {"onoff"}:
            aus.append(self.regler("Helligkeit", self.fuellung(k) if an else 0, 1, 100, 1, "%", ["light", "turn_on", "brightness_pct", {}], bild="hell", leer=not an))
        if "color_temp" in modi:
            von, bis = zahl(a.get("min_color_temp_kelvin")) or 2000, zahl(a.get("max_color_temp_kelvin")) or 6500
            aus.append(self.regler("Warm oder kalt", zahl(a.get("color_temp_kelvin")) or (von + bis) / 2, von, bis, 50, "K", ["light", "turn_on", "color_temp_kelvin", {}], bild="weiss", leer=zahl(a.get("color_temp_kelvin")) is None))
        if modi & {"hs", "rgb", "xy", "rgbw", "rgbww"}:
            hs = a.get("hs_color")
            gut = isinstance(hs, (list, tuple)) and len(hs) == 2 and a.get("color_mode") != "color_temp"
            aus.append({"art": "farbe", "name": "Farbe", "wert": [round(float(x), 1) for x in hs] if gut else [], "ruf": ["light", "turn_on", "hs_color", {}]})
        aus.append(self.auswahl(k, "Effekt", "effect", "effect_list", "turn_on") if self.kann(k) & 4 and self.s(k) == "on" else None)
        return aus

    def felder_switch(self, k):
        return [self.schalter(k)]

    felder_boolean = felder_remote = felder_switch

    def felder_automation(self, k):
        return [self.schalter(k, "Läuft von allein"), {"art": "knoepfe", "knoepfe": [self.knopf("Jetzt ausführen", "spiel", "automation.trigger")]}]

    def felder_scene(self, k):
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Aktivieren", "spiel", "scene.turn_on")]}]

    def felder_script(self, k):
        an = self.s(k) == "on"
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Anhalten", "stopp", "script.turn_off") if an else self.knopf("Starten", "spiel", "script.turn_on")]}]

    def felder_button(self, k):
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Drücken", "spiel", bereich(k) + ".press")]}]

    def felder_climate(self, k):
        a, f, grad = self.a(k), self.kann(k), self.a(k).get("temperature_unit") or "°C"
        von, bis = zahl(a.get("min_temp"), 7), zahl(a.get("max_temp"), 35)
        schritt = zahl(a.get("target_temp_step")) or (.5 if grad == "°C" else 1)
        aus = []
        if f & 1 and zahl(a.get("temperature")) is not None:
            aus.append({"art": "thermostat", "name": "Wunschtemperatur", "wert": zahl(a["temperature"]), "ist": zahl(a.get("current_temperature")), "von": von, "bis": bis, "schritt": schritt, "einheit": grad, "ruf": ["climate", "set_temperature", "temperature", {}]})
        elif f & 2 and zahl(a.get("target_temp_low")) is not None and zahl(a.get("target_temp_high")) is not None:
            tief, hoch = zahl(a["target_temp_low"]), zahl(a["target_temp_high"])
            aus += [self.regler("Mindestens", tief, von, hoch, schritt, grad, ["climate", "set_temperature", "target_temp_low", {"target_temp_high": hoch}]),
                    self.regler("Höchstens", hoch, tief, bis, schritt, grad, ["climate", "set_temperature", "target_temp_high", {"target_temp_low": tief}])]
        modi = [str(m) for m in a.get("hvac_modes") or []]
        if modi:
            aus.append({"art": "arten", "name": "Betriebsart", "wert": self.s(k), "werte": [[m, self.wort(k, m)] for m in modi], "ruf": ["climate", "set_hvac_mode", "hvac_mode", {}]})
        if f & 4 and zahl(a.get("humidity")) is not None:
            aus.append(self.regler("Luftfeuchte", zahl(a["humidity"]), zahl(a.get("min_humidity"), 30), zahl(a.get("max_humidity"), 99), zahl(a.get("target_humidity_step")), "%", ["climate", "set_humidity", "humidity", {}]))
        return aus + [self.auswahl(k, "Voreinstellung", "preset_mode", "preset_modes", "set_preset_mode") if f & 16 else None,
                      self.auswahl(k, "Gebläse", "fan_mode", "fan_modes", "set_fan_mode") if f & 8 else None,
                      self.auswahl(k, "Lamellen", "swing_mode", "swing_modes", "set_swing_mode") if f & 32 else None,
                      self.auswahl(k, "Lamellen seitlich", "swing_horizontal_mode", "swing_horizontal_modes", "set_swing_horizontal_mode") if f & 512 else None]

    def felder_water_heater(self, k):
        a, f, grad = self.a(k), self.kann(k), self.a(k).get("temperature_unit") or "°C"
        aus = []
        if f & 1 and zahl(a.get("temperature")) is not None:
            aus.append({"art": "thermostat", "name": "Wunschtemperatur", "wert": zahl(a["temperature"]), "ist": zahl(a.get("current_temperature")), "von": zahl(a.get("min_temp"), 30), "bis": zahl(a.get("max_temp"), 65),
                        "schritt": zahl(a.get("target_temp_step")) or 1, "einheit": grad, "ruf": ["water_heater", "set_temperature", "temperature", {}]})
        modi = [str(m) for m in a.get("operation_list") or []]
        if f & 2 and modi:
            aus.append({"art": "wahl", "name": "Betriebsart", "wert": self.s(k), "werte": [[m, self.wort(k, m)] for m in modi], "ruf": ["water_heater", "set_operation_mode", "operation_mode", {}]})
        if f & 4:
            aus.append({"art": "schalter", "name": "Abwesend", "an": a.get("away_mode") == "on", "ein": ["water_heater", "set_away_mode", "", {"away_mode": True}], "aus": ["water_heater", "set_away_mode", "", {"away_mode": False}]})
        return aus

    def felder_humidifier(self, k):
        a = self.a(k)
        ziel = zahl(a.get("humidity"))
        return [self.schalter(k), self.regler("Luftfeuchte", ziel, zahl(a.get("min_humidity"), 0), zahl(a.get("max_humidity"), 100), zahl(a.get("target_humidity_step")), "%", ["humidifier", "set_humidity", "humidity", {}]) if ziel is not None else None,
                self.auswahl(k, "Betriebsart", "mode", "available_modes", "set_mode") if self.kann(k) & 1 else None]

    def felder_cover(self, k):
        a, f, s = self.a(k), self.kann(k), self.s(k)
        heikel = a.get("device_class") in HEIKEL
        aus = [{"art": "knoepfe", "knoepfe": [x for x in (
            self.knopf("Auf", "hoch", "cover.open_cover", s == "opening", heikel) if f & 1 else None,
            self.knopf("Stopp", "stopp", "cover.stop_cover") if f & 8 else None,
            self.knopf("Zu", "runter", "cover.close_cover", s == "closing") if f & 2 else None) if x]}]
        if f & 4 and zahl(a.get("current_position")) is not None:
            aus.append(self.regler("Offen", zahl(a["current_position"]), 0, 100, 1, "%", ["cover", "set_cover_position", "position", {}]))
        if f & 128 and zahl(a.get("current_tilt_position")) is not None:
            aus.append(self.regler("Neigung", zahl(a["current_tilt_position"]), 0, 100, 1, "%", ["cover", "set_cover_tilt_position", "tilt_position", {}]))
        elif f & 48:
            aus.append({"art": "knoepfe", "knoepfe": [self.knopf("Lamellen auf", "hoch", "cover.open_cover_tilt"), self.knopf("Lamellen zu", "runter", "cover.close_cover_tilt")]})
        return [x for x in aus if x.get("knoepfe") != []]

    def felder_valve(self, k):
        a, f = self.a(k), self.kann(k)
        knoepfe = [x for x in (self.knopf("Auf", "hoch", "valve.open_valve", frage=True) if f & 1 else None, self.knopf("Stopp", "stopp", "valve.stop_valve") if f & 8 else None,
                               self.knopf("Zu", "runter", "valve.close_valve") if f & 2 else None) if x]
        return [{"art": "knoepfe", "knoepfe": knoepfe} if knoepfe else None, self.regler("Offen", zahl(a["current_position"]), 0, 100, 1, "%", ["valve", "set_valve_position", "position", {}]) if f & 4 and zahl(a.get("current_position")) is not None else None]

    def felder_fan(self, k):
        a, f, an = self.a(k), self.kann(k), self.s(k) == "on"
        aus = [self.schalter(k)]
        if f & 1:
            aus.append(self.regler("Stärke", zahl(a.get("percentage")) or 0, 0, 100, zahl(a.get("percentage_step")), "%", ["fan", "set_percentage", "percentage", {}], leer=not an))
        if f & 2:
            aus.append({"art": "schalter", "name": "Schwenken", "an": bool(a.get("oscillating")), "ein": ["fan", "oscillate", "", {"oscillating": True}], "aus": ["fan", "oscillate", "", {"oscillating": False}]})
        if f & 4 and a.get("direction"):
            aus.append({"art": "wahl", "name": "Richtung", "wert": str(a["direction"]), "werte": [[x, self.wort(k, x, "direction")] for x in ("forward", "reverse")], "ruf": ["fan", "set_direction", "direction", {}]})
        return aus + [self.auswahl(k, "Programm", "preset_mode", "preset_modes", "set_preset_mode") if f & 8 else None]

    def felder_media_player(self, k):
        a, f, s = self.a(k), self.kann(k), self.s(k)
        knoepfe = [x for x in (
            self.knopf("Zurück", "liedzurueck", "media_player.media_previous_track") if f & 16 else None,
            self.knopf("Pause" if s == "playing" else "Abspielen", "pause" if s == "playing" else "spiel", "media_player.media_play_pause", True) if f & 16385 and s not in ("off", "standby") else None,
            self.knopf("Weiter", "liedvor", "media_player.media_next_track") if f & 32 else None,
            self.knopf("Ausschalten", "aus", "media_player.turn_off") if f & 256 and s != "off" else None,
            self.knopf("Einschalten", "aus", "media_player.turn_on") if f & 128 and s in ("off", "standby") else None) if x]
        aus = [{"art": "knoepfe", "knoepfe": knoepfe, "mitte": True} if knoepfe else None]
        if s in ("off", "standby"):
            return aus
        if f & 4 and zahl(a.get("volume_level")) is not None:
            aus.append(self.regler("Lautstärke", round(zahl(a["volume_level"]) * 100), 0, 100, 1, "%", ["media_player", "volume_set", "volume_level", {}], teiler=100))
        elif f & 1024:
            aus.append({"art": "knoepfe", "knoepfe": [self.knopf("Leiser", "minus", "media_player.volume_down"), self.knopf("Lauter", "plus", "media_player.volume_up")]})
        if f & 8:
            aus.append({"art": "schalter", "name": "Stumm", "an": bool(a.get("is_volume_muted")), "ein": ["media_player", "volume_mute", "", {"is_volume_muted": True}], "aus": ["media_player", "volume_mute", "", {"is_volume_muted": False}]})
        aus.append(self.auswahl(k, "Quelle", "source", "source_list", "select_source", roh=True) if f & 2048 else None)
        aus.append(self.auswahl(k, "Klang", "sound_mode", "sound_mode_list", "select_sound_mode", roh=True) if f & 65536 else None)
        if f & 32768:
            aus.append({"art": "schalter", "name": "Zufällige Reihenfolge", "an": bool(a.get("shuffle")), "ein": ["media_player", "shuffle_set", "", {"shuffle": True}], "aus": ["media_player", "shuffle_set", "", {"shuffle": False}]})
        return aus

    def felder_lock(self, k):
        a, s = self.a(k), self.s(k)
        knoepfe = [self.knopf("Abschließen", "schloss", "lock.lock", s == "locked"), self.knopf("Aufschließen", "schlossauf", "lock.unlock", s == "unlocked", True)]
        if self.kann(k) & 1:
            knoepfe.append(self.knopf("Tür öffnen", "tuer", "lock.open", frage=True))
        return [{"art": "knoepfe", "knoepfe": knoepfe, "code": bool(a.get("code_format"))}]

    def felder_alarm_control_panel(self, k):
        a, f, s = self.a(k), self.kann(k), self.s(k)
        if s != "disarmed":
            return [{"art": "knoepfe", "knoepfe": [self.knopf("Ausschalten", "schlossauf", "alarm_control_panel.alarm_disarm", frage=not a.get("code_format"))], "code": bool(a.get("code_format"))}]
        arten = [(1, "Zuhause", "haus", "home"), (2, "Abwesend", "schild", "away"), (4, "Nacht", "mond", "night"), (32, "Urlaub", "sonne", "vacation")]
        return [{"art": "knoepfe", "knoepfe": [self.knopf(n, z, "alarm_control_panel.alarm_arm_" + d) for bit, n, z, d in arten if f & bit], "code": bool(a.get("code_format") and a.get("code_arm_required", True))}]

    def felder_vacuum(self, k):
        f, s = self.kann(k), self.s(k)
        faehrt = s in ("cleaning", "returning", "on")
        haupt = [x for x in (
            self.knopf("Pause", "pause", "vacuum.pause", True) if s == "cleaning" and f & 4 else self.knopf("Weitersaugen" if s == "paused" else "Saugen", "spiel", "vacuum.start", True) if f & 8192 and s != "cleaning" else None,
            self.knopf("Anhalten", "stopp", "vacuum.stop") if f & 8 and faehrt else None,
            self.knopf("Zur Station", "haus", "vacuum.return_to_base", s == "returning") if f & 16 and s != "docked" else None,
            self.knopf("Wo bist du?", "ton", "vacuum.locate") if f & 512 else None,
            self.knopf("Nur diese Stelle", "ziel", "vacuum.clean_spot") if f & 1024 and s not in ("docked", "cleaning") else None) if x]
        return [{"art": "knoepfe", "knoepfe": haupt} if haupt else None, self.stufen(k)]

    def stufen(self, k):
        """Saugstufen als Reihe von Knöpfen, sehr viele als Liste"""
        w = self.auswahl(k, "Saugkraft", "fan_speed", "fan_speed_list", "set_fan_speed") if self.kann(k) & 32 else None
        return {**w, "art": "arten"} if w and len(w["werte"]) <= 6 else w

    def felder_lawn_mower(self, k):
        f, s = self.kann(k), self.s(k)
        return [{"art": "knoepfe", "knoepfe": [x for x in (
            self.knopf("Mähen", "spiel", "lawn_mower.start_mowing", True) if f & 1 and s != "mowing" else None, self.knopf("Pause", "pause", "lawn_mower.pause", True) if f & 2 and s == "mowing" else None,
            self.knopf("Zur Station", "haus", "lawn_mower.dock") if f & 4 and s != "docked" else None) if x]}]

    def felder_siren(self, k):
        an = self.s(k) == "on"
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Ausschalten", "stumm", "siren.turn_off") if an else self.knopf("Einschalten", "ton", "siren.turn_on", frage=True)]}]

    def felder_select(self, k):
        a = self.a(k)
        return [{"art": "wahl", "name": self.name(k), "wert": self.s(k), "werte": [[str(o), self.wort(k, o)] for o in a.get("options") or []], "ruf": [bereich(k), "select_option", "option", {}]}]

    def felder_number(self, k):
        a, z = self.a(k), zahl(self.s(k))
        von, bis = zahl(a.get("min"), 0), zahl(a.get("max"))
        return [self.regler(self.name(k), z if z is not None else von, von, 100 if bis is None else bis, zahl(a.get("step")), als_text(a.get("unit_of_measurement")), [bereich(k), "set_value", "value", {}], leer=z is None)]

    def felder_text(self, k):
        a = self.a(k)
        geheim = a.get("mode") == "password"
        return [{"art": "text", "name": self.name(k), "wert": "" if geheim else self.s(k), "geheim": geheim, "laenge": int(zahl(a.get("max")) or 255), "ruf": [bereich(k), "set_value", "value", {}]}]

    def felder_timer(self, k):
        s = self.s(k)
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Pause", "pause", "timer.pause", True) if s == "active" else self.knopf("Weiterlaufen" if s == "paused" else "Starten", "spiel", "timer.start", True), *([self.knopf("Abbrechen", "stopp", "timer.cancel")] if s != "idle" else [])]}]

    def felder_counter(self, k):
        return [{"art": "knoepfe", "knoepfe": [self.knopf("Weniger", "minus", "counter.decrement"), self.knopf("Mehr", "plus", "counter.increment"), self.knopf("Auf Anfang", "widerruf", "counter.reset", frage=True)]}]

    def felder_update(self, k):
        a = self.a(k)
        if self.s(k) != "on":
            return []
        if a.get("in_progress"):
            return [{"art": "info", "name": "Wird eingerichtet", "text": f"{self.ziffern(zahl(a['update_percentage']), 0)}\u202f%" if zahl(a.get("update_percentage")) is not None else ""}]
        return [{"art": "info", "name": "Eingerichtet", "text": als_text(a.get("installed_version"))}, {"art": "info", "name": "Neu", "text": als_text(a.get("latest_version"))},
                {"art": "knoepfe", "knoepfe": [self.knopf("Einrichten", "runterladen", "update.install", frage=True)]} if self.kann(k) & 1 else None]

    def felder_weather(self, k):
        a = self.a(k)
        angaben = (("Luftfeuchte", "humidity", "%"), ("Wind", "wind_speed", a.get("wind_speed_unit")), ("Luftdruck", "pressure", a.get("pressure_unit")))
        return [{"art": "info", "name": n, "text": self.mit_einheit(zahl(a[m]), als_text(e))} for n, m, e in angaben if zahl(a.get(m)) is not None]

    def felder_camera(self, k):
        return [{**self.schalter(k), "an": self.s(k) not in ("off", *WEG)}] if self.kann(k) & 1 else []

    # ------------------------------------------------------------ Was zusammengehört
    def geschwister(self, k):
        """Alles andere am selben Gerät. Erst, was man täglich braucht, dann Einstellungen und Diagnose: (Kennung, Nebensache)"""
        g = self.geraet(k)
        if not g:
            return []
        folge = {b: i for i, b in enumerate(("select", "button", "switch", "number", "text", "binary_sensor", "sensor"))}
        da = [x for x, e in self.eintrag.items() if e.get("di") == g and x != k and x in self.zustand and not e.get("hb")]
        return [(x, "ec" in self.eintrag[x]) for x in sorted(da, key=lambda x: ("ec" in self.eintrag[x], folge.get(bereich(x), 9), self.name(x).lower()))][:40]

    def akku(self, k):
        """Ladestand des Geräts: eigener Fühler, sonst das alte Merkmal; -1: unbekannt"""
        for x, _ in self.geschwister(k):
            if bereich(x) == "sensor" and self.a(x).get("device_class") == "battery" and zahl(self.s(x)) is not None:
                return round(zahl(self.s(x)))
        z = zahl(self.a(k).get("battery_level"))
        return -1 if z is None else round(z)

    def licht(self, k):
        """Die Lampe an einer Kamera, sonst "". Ein Status- oder Infrarotlicht ist keine: Es macht draußen nichts hell."""
        da = []
        for x, fein in self.geschwister(k):
            b, worte = bereich(x), x.partition(".")[2] + " " + str(self.eintrag[x].get("tk") or "")
            if b not in ("light", "switch") or self.s(x) in WEG or KEINE_LAMPE.search(worte):
                continue
            strahler = bool(LAMPE.search(worte))
            if strahler or b == "light" and not fein:
                da.append((not strahler, b != "light", x))
        return min(da)[2] if da else ""

    def karte(self, k):
        """Das Bild mit der Karte eines Saugers. Integrationen legen sie als „image“ oder „camera“ am selben Gerät ab."""
        da = [x for x, _ in self.geschwister(k) if bereich(x) in ("image", "camera") and self.a(x).get("entity_picture")]
        if not da:      # Manche Kartenprogramme sind ein eigenes Gerät und tragen nur den Namen: camera.robbi_map
            stamm = k.partition(".")[2]
            da = [x for x in self.zustand if bereich(x) in ("image", "camera") and x.partition(".")[2].startswith(stamm + "_") and self.a(x).get("entity_picture")]
        return next((x for x in da if any(w in x for w in ("map", "karte", "carte", "mapa", "mappa", "harita"))), da[0] if da else "")

    def sauger(self, k):
        f, s = self.kann(k), self.s(k)
        ids = self.zuordnung.get(k)
        fehler = als_text(self.a(k).get("error")) if s == "error" else ""
        for x, _ in self.geschwister(k) if s == "error" and not fehler else []:
            if bereich(x) == "sensor" and ("error" in x or "fehler" in x) and self.s(x).lower() not in ("none", "ok", "no_error", "0", *WEG):
                fehler = self.text(x)
        return {"lage": s if s in ("cleaning", "docked", "returning", "paused", "error", "idle") else "cleaning" if s == "on" else "idle", "akku": self.akku(k), "karte": self.karte(k), "fehler": fehler,
                "raeume": [{"id": r["id"], "name": r["name"]} for r in self.raeume if f & 16384 and r["id"] in (ids or ())], "zuordnen": bool(f & 16384) and not ids}

    # ------------------------------------------------------------ Für die Oberfläche
    def ding(self, k):
        """Alles, was Kachel und Regler eines Geräts brauchen. Fehlt es, steht das auch da."""
        if k not in self.zustand:
            return {"id": k, "name": k.partition(".")[2].replace("_", " "), "kurz": k.partition(".")[2].replace("_", " "), "art": bereich(k), "schieb": None, "da": False, "an": False, "text": "gibt es nicht mehr", "zeichen": "help-circle-outline", "farbe": "", "fuellung": -1, "haupt": None, "felder": [], "teile": [], "fein": [], "raum": "", "raumname": "", "geraet": "", "licht": None, "sprechen": False}
        a, s, b = self.a(k), self.s(k), bereich(k)
        r = self.raum(k)
        g = self.geschwister(k)
        felder = self.felder(k)
        schieb = next(({x: f[x] for x in ("wert", "von", "bis", "ruf", "teiler") if x in f} for f in felder if f["art"] == "regler" and f["name"] != "Neigung"), None) if b in ("light", "cover", "fan", "media_player", "valve") else None
        d = {"id": k, "name": self.name(k), "kurz": self.kurzname(k), "art": b, "schieb": schieb, "da": s != "unavailable", "an": self.an(k), "text": self.text(k), "zeichen": self.zeichenname(k), "farbe": self.farbe(k), "fuellung": self.fuellung(k),
             "haupt": self.haupt(k), "felder": felder, "teile": [x for x, fein in g if not fein], "fein": [x for x, fein in g if fein], "raum": r, "raumname": self.raumname(r), "geraet": self.geraet(k),
             "seit": int(zahl(self.zustand[k]["lc"]) or 0), "verlauf": b in ("sensor", "binary_sensor", "climate", "number", "input_number")}
        if a.get("device_class") == "timestamp":
            d["zeitpunkt"] = zeitpunkt(s)
        if b == "timer" and s == "active":
            d["ende"] = zeitpunkt(a.get("finishes_at"))
        if b == "vacuum":
            d["sauger"] = self.sauger(k)
        if b == "camera":
            l = self.licht(k)
            d["licht"] = {"id": l, "an": self.s(l) == "on", "ruf": self.haupt(l)} if l else None
            d["sprechen"] = k in self.sprechend and s not in WEG
        if b == "media_player" and s in ("playing", "paused", "buffering"):
            wer = a.get("media_artist") or a.get("media_series_title") or a.get("app_name") or ""
            d["kopf"] = self.wort(k, s)             # der Titel steht darunter
            d["musik"] = {"titel": str(a.get("media_title") or ""), "wer": str(wer), "spielt": s == "playing", "laenge": zahl(a.get("media_duration")) or 0, "pos": zahl(a.get("media_position")) or 0, "stand": zeitpunkt(a.get("media_position_updated_at"))}
        if a.get("entity_picture") and b in ("camera", "image", "media_player", "person"):
            d["bild"] = self.bilder.get(k, "")
            d["hatbild"] = True
        return d

    def liste(self):
        """Alle Geräte in Kurzform, für Räume, Suche und Auswahl. „gut“: Steht von allein im Raum."""
        aus = []
        for k in self.zustand:
            b = bereich(k)
            if b not in RANG:
                continue
            neben = self.nebensache(k)
            klasse = self.a(k).get("device_class")
            gut = not neben and (b not in SELTEN and (b not in ("sensor", "binary_sensor") or klasse in MESSWERTE))
            aus.append({"id": k, "name": self.name(k), "raum": self.raum(k), "art": b, "zeichen": self.zeichenname(k), "gut": gut, "neben": neben, "rang": RANG[b], "geraet": self.geraet(k)})
        return sorted(aus, key=lambda x: (x["rang"], x["name"].lower()))

    def ueberblick(self):
        """Je Raum, was man auf einen Blick wissen will, und dazu eine erste Auswahl für alle, die noch keine Favoriten haben."""
        raum = {}
        for k in self.zustand:
            b, r = bereich(k), self.raum(k)
            if self.nebensache(k) or b not in RANG:
                continue
            x = raum.setdefault(r, {"lichter": 0, "an": 0, "offen": 0, "grad": "", "zahl": 0})
            x["zahl"] += 1
            klasse = self.a(k).get("device_class")
            if b == "light":
                x["lichter"] += 1
                x["an"] += self.s(k) == "on"
            elif b == "binary_sensor" and klasse in ("window", "door", "opening", "garage_door"):
                x["offen"] += self.s(k) == "on"
            elif not x["grad"] and b == "sensor" and klasse == "temperature" and zahl(self.s(k)) is not None:
                x["grad"] = self.text(k)
        leer = {"lichter": 0, "an": 0, "offen": 0, "grad": "", "zahl": 0}
        return {"raeume": [{**r, **raum.get(r["id"], leer)} for r in self.raeume if r["id"] in raum], "ohne": raum.get("", leer)["zahl"], "vorschlag": self.vorschlag(), "kameras": self.kameras()}

    def kameras(self):
        """Alles, was ein Kamerabild zeigt. Die Karte eines Saugers ist keins, auch wenn sie als Kamera geführt wird."""
        karten = {self.karte(k) for k in self.zustand if bereich(k) == "vacuum"}
        return [x["id"] for x in self.liste() if x["art"] == "camera" and x["gut"] and x["id"] not in karten and self.a(x["id"]).get("entity_picture")]

    def vorschlag(self, hoechstens=8):
        """Das Wichtigste aus jeder Geräteklasse, Sauger zuerst"""
        je, kameras = {}, self.kameras()
        for x in self.liste():
            if x["gut"] and self.s(x["id"]) != "unavailable" and x["art"] in ("vacuum", "light", "climate", "media_player", "cover", "lock", "switch", "fan", "scene", "lawn_mower", "alarm_control_panel", "weather") or x["id"] in kameras:
                je.setdefault(x["art"], []).append(x["id"])
        for ids in je.values():                     # was in einem Raum steht, ist eingerichtet und wird benutzt
            ids.sort(key=lambda e: not self.raum(e))
        folge = [a for a in ("vacuum", "light", "climate", "camera", "media_player", "cover", "lock", "lawn_mower", "switch", "fan", "scene", "alarm_control_panel", "weather") if a in je]
        aus = []
        for runde in range(hoechstens):
            aus += [je[a][runde] for a in folge if len(je[a]) > runde and (runde == 0 or a in ("light", "climate", "cover", "switch"))]
        return aus[:hoechstens]


def verlauf(roh, zahlen=True, hoechstens=120):
    """Antwort von history_during_period für ein Gerät -> höchstens so viele Punkte [Sekunden, Wert]. Je Abschnitt bleiben kleinster und größter Wert erhalten."""
    punkte = []
    for z in roh or []:
        t, s = zahl(z.get("lc") or z.get("lu")), z.get("s")
        wert = zahl(s) if zahlen else (1 if s not in AUS else 0) if s not in WEG else None
        if t and wert is not None:
            punkte.append([round(t), wert])
    if len(punkte) <= hoechstens:
        return punkte
    n = math.ceil(len(punkte) / (hoechstens / 2))
    aus = []
    for i in range(0, len(punkte), n):
        teil = punkte[i:i + n]
        aus += sorted({tuple(min(teil, key=lambda p: p[1])), tuple(max(teil, key=lambda p: p[1]))})
    return [list(p) for p in aus]
