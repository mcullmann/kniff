"""Widgets verwalten: Zusammenstellungen zum Umschalten und der Papierkorb. Gehört zu Widgets (widgets.py), dort stehen Aufbau und Daten.

Eine Zusammenstellung merkt sich nur, welche Widgets da sind und wo sie liegen. Was darin steht, etwa Notizen und Listen, gibt es
genau einmal. Widgets, die die gewählte Zusammenstellung nicht zeigt, warten im „Lager“; ihre Erinnerungen gelten weiter.
"""
import json
import time
import uuid

from PyQt6.QtCore import pyqtSignal, pyqtSlot

PLATZ = ("immer", "ebene", "schirm", "ecke", "dx", "dy", "oben", "kbreite", "khoehe")      # was je Zusammenstellung anders sein darf
VIELE_SAETZE, NAMENLAENGE = 12, 24
KORB, KORBTAGE = 20, 30                 # so viele gelöschte Widgets bleiben so viele Tage


def plan(spalten):
    return [[{"id": w["id"], **{k: w["o"][k] for k in PLATZ}} for w in s] for s in spalten]


def plaene_mit(saetze, kennung, ausser=""):
    """Zusammenstellungen, in denen ein Widget vorkommt"""
    return [s for s in saetze if s["id"] != ausser and any(w["id"] == kennung for sp in s["plan"] for w in sp)]


def frischer_korb(korb, jetzt):
    return [w for w in korb if 0 <= jetzt - w["am"] < KORBTAGE * 86400][-KORB:]


class Lager:
    """Teil von Widgets."""
    gezeigtesNeu = pyqtSignal(str)      # dieses Widget soll die Fläche zeigen und kurz hervorheben

    def alle_da(self):
        """Auch die, die in der gewählten Zusammenstellung fehlen; deren Erinnerungen gelten trotzdem."""
        return self.alle() + self.d["lager"]

    # ------------------------------------------------------------ Zusammenstellungen
    def merke_satz(self):
        for s in self.d["saetze"]:
            if s["id"] == self.d["satz"]:
                s["plan"] = plan(self.d["spalten"])

    def lege_aus(self, satz):
        """Verteilt alle Widgets neu: was im Plan steht, in die Spalten, der Rest ins Lager."""
        da = {w["id"]: w for w in self.alle_da()}
        spalten = []
        for sp in satz["plan"]:
            spalten.append([])
            for p in sp:
                if w := da.pop(p["id"], None):
                    w["o"].update({k: p[k] for k in PLATZ if k in p})
                    spalten[-1].append(w)
        self.d["spalten"] = spalten + [[] for _ in range(5 - len(spalten))]
        self.d["lager"] = list(da.values())
        self.d["satz"] = satz["id"]

    def nach_wechsel(self):
        self.entfernt = None
        self.geaendert()
        self.lies_quellen()
        for w in self.sichtbare():
            self.frische_auf(w)
        self.stelle_uhr()

    @pyqtSlot(str)
    def waehleSatz(self, kennung):
        satz = next((s for s in self.d["saetze"] if s["id"] == kennung), None)
        if satz and kennung != self.d["satz"]:
            self.merke_satz()
            self.lege_aus(satz)
            self.nach_wechsel()

    @pyqtSlot(str, str, str)
    def neuerSatz(self, name, bild, wie):
        """wie: „kopie“, leer oder Arten mit Komma. Die jetzige Zusammenstellung bleibt, wie sie ist."""
        if len(self.d["saetze"]) >= VIELE_SAETZE:
            return
        if not self.d["saetze"]:        # Was bisher da war, wird die erste.
            erster = {"id": uuid.uuid4().hex[:8], "name": "Zuhause", "bild": "haus", "plan": []}
            self.d["saetze"], self.d["satz"] = [erster], erster["id"]
        self.merke_satz()
        satz = {"id": uuid.uuid4().hex[:8], "name": name.strip()[:NAMENLAENGE] or "Neu", "bild": bild, "plan": plan(self.d["spalten"]) if wie == "kopie" else [[] for _ in range(5)]}
        self.d["saetze"].append(satz)
        self.lege_aus(satz)
        for i, art in enumerate(a for a in wie.split(",") if wie != "kopie" and a):
            # Was es schon gibt, wird mitbenutzt: Eine zweite, leere Liste für Hausaufgaben hülfe niemandem.
            schon = next((w for w in self.d["lager"] if w["art"] == art), None)
            if schon:
                self.d["lager"].remove(schon)
            if w := schon or self.erzeuge(art):
                self.d["spalten"][i % min(3, self.d["allgemein"]["spalten"])].append(w)
        self.nach_wechsel()

    @pyqtSlot(str, str)
    def nenneSatz(self, kennung, name):
        for s in self.d["saetze"]:
            if s["id"] == kennung and name.strip():
                s["name"] = name.strip()[:NAMENLAENGE]
                self.geaendert()

    @pyqtSlot(str)
    def satzWeg(self, kennung):
        """Löscht eine Zusammenstellung. Widgets, die nur sie hatte, kommen in den Papierkorb."""
        satz = next((s for s in self.d["saetze"] if s["id"] == kennung), None)
        if not satz or len(self.d["saetze"]) < 2:
            return
        self.merke_satz()
        self.d["saetze"].remove(satz)
        if self.d["satz"] == kennung:
            self.lege_aus(self.d["saetze"][0])
        allein = [w for w in self.d["lager"] if not plaene_mit(self.d["saetze"], w["id"])]
        for w in allein:
            self.in_den_korb(w, 0, 0)
        self.d["lager"] = [w for w in self.d["lager"] if w not in allein]
        if len(self.d["saetze"]) == 1:
            self.d["saetze"], self.d["satz"] = [], ""
        self.nach_wechsel()

    # ------------------------------------------------------------ Papierkorb
    def in_den_korb(self, w, i, j):
        self.d["korb"] = frischer_korb([*(k for k in self.d["korb"] if k["id"] != w["id"]), {**w, "i": i, "j": j, "am": int(time.time())}], time.time())

    @pyqtSlot(str)
    def ausDemKorb(self, kennung):
        """Holt ein gelöschtes Widget zurück oder eins, das nur in einer anderen Zusammenstellung liegt."""
        k = next((k for k in self.d["korb"] if k["id"] == kennung), None)
        if k:
            self.setze_ein(k["i"], k["j"], {x: k[x] for x in ("id", "art", "o")})
        elif w := next((w for w in self.d["lager"] if w["id"] == kennung), None):
            self.setze_ein(0, 0, w)
        self.gezeigtesNeu.emit(kennung)

    @pyqtSlot()
    def leereKorb(self):
        self.d["korb"] = []
        self.entfernt = None
        self.geaendert()

    # ------------------------------------------------------------ Für QML
    def lage_als_text(self):
        """Zusammenstellungen, Papierkorb und Lager als JSON (siehe CLAUDE.md zu Listen)."""
        kurz = lambda w: {"id": w["id"], "art": w["art"], "name": w["o"]["name"]}      # noqa: E731
        return json.dumps({"saetze": [{k: s[k] for k in ("id", "name", "bild")} for s in self.d["saetze"]], "satz": self.d["satz"],
                           "korb": [{**kurz(w), "am": w["am"]} for w in reversed(frischer_korb(self.d["korb"], time.time()))], "lager": [kurz(w) for w in self.d["lager"]],
                           "da": [{**kurz(w), "spalte": i, "immer": w["o"]["immer"], "ebene": w["o"]["ebene"], "oben": w["o"]["oben"], "ecke": w["o"]["ecke"]} for i, s in enumerate(self.d["spalten"]) for w in s]}, ensure_ascii=False)


def gueltige_saetze(d, widgets, sauber):
    """Zusammenstellungen, gewählte, Lager und Papierkorb aus einer Datei, soweit sie zueinander passen. sauber(w) prüft ein einzelnes Widget."""
    lager = [w for w in map(sauber, d["lager"]) if w] if isinstance(d.get("lager"), list) else []
    bekannt = {w["id"] for s in widgets for w in s} | {w["id"] for w in lager}
    saetze = []
    for s in d["saetze"][:VIELE_SAETZE] if isinstance(d.get("saetze"), list) else []:
        if not isinstance(s, dict) or not all(isinstance(s.get(k), str) and s[k] for k in ("id", "name")) or s["id"] in {x["id"] for x in saetze}:
            continue
        spalten, da = [], set()
        for sp in (s["plan"] if isinstance(s.get("plan"), list) else [])[:5]:
            spalten.append([])
            for p in sp if isinstance(sp, list) else []:
                if isinstance(p, dict) and isinstance(p.get("id"), str) and p["id"] in bekannt and p["id"] not in da:
                    da.add(p["id"])
                    spalten[-1].append({"id": p["id"], **{k: p[k] for k in PLATZ if k in p and type(p[k]) is type(ARTPROBE[k]) and GUT[k](p[k])}})
        saetze.append({"id": s["id"], "name": s["name"][:NAMENLAENGE], "bild": s["bild"] if isinstance(s.get("bild"), str) else "stern", "plan": spalten})
    satz = d["satz"] if isinstance(d.get("satz"), str) and d["satz"] in {s["id"] for s in saetze} else ""
    if not satz:
        saetze = []
    # Was keiner Zusammenstellung mehr gehört, sähe niemand je wieder: in den Papierkorb damit.
    jetzt = int(time.time())
    verwaist = [w for w in lager if not plaene_mit(saetze, w["id"], satz)]
    korb = []
    for k in d["korb"] if isinstance(d.get("korb"), list) else []:
        zahlen = isinstance(k, dict) and all(type(k.get(x)) is int and 0 <= k[x] < 2 ** 40 for x in ("i", "j", "am"))
        if zahlen and (w := sauber(k)):
            korb.append({**w, "i": min(k["i"], 4), "j": k["j"], "am": k["am"]})
    return {"saetze": saetze, "satz": satz, "lager": [w for w in lager if w not in verwaist], "korb": frischer_korb(korb + [{**w, "i": 0, "j": 0, "am": jetzt} for w in verwaist], jetzt + 1)}


ARTPROBE = {"immer": False, "ebene": "", "schirm": "", "ecke": "", "dx": 0, "dy": 0, "oben": False, "kbreite": 0, "khoehe": 0}
GUT = {**dict.fromkeys(PLATZ, lambda _w: True), "ebene": lambda w: w in ("tisch", "vorn", "platz"), "ecke": lambda w: w in ("", "lo", "lu", "ro", "ru"),
       **dict.fromkeys(("dx", "dy"), lambda w: 0 <= w <= 20000), "kbreite": lambda w: w == 0 or 140 <= w <= 4000, "khoehe": lambda w: w == 0 or 60 <= w <= 4000}
