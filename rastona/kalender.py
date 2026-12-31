"""Liest Kalender im iCalendar-Format (RFC 5545) und rechnet aus, wann Termine stattfinden, auch wiederkehrende."""
import calendar
import re
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

HOECHSTENS = 4000       # so viele Termine je Kalender genügen für jede Anzeige
LANG = 200_000          # längere Zeilen sind Anhänge, keine Termine
ZAEHLE = 20_000         # so viele Tage, Wochen, Monate oder Jahre einer Reihe mit fester Anzahl werden höchstens durchgegangen (Tage: 54 Jahre)
WOCHENTAGE = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
# Outlook und Exchange nennen Zeitzonen anders als der Rest der Welt.
WINDOWS = {
    "W. Europe Standard Time": "Europe/Berlin", "Central Europe Standard Time": "Europe/Budapest", "Romance Standard Time": "Europe/Paris",
    "Central European Standard Time": "Europe/Warsaw", "GMT Standard Time": "Europe/London", "Greenwich Standard Time": "Atlantic/Reykjavik",
    "E. Europe Standard Time": "Europe/Chisinau", "FLE Standard Time": "Europe/Kiev", "GTB Standard Time": "Europe/Bucharest",
    "Turkey Standard Time": "Europe/Istanbul", "Russian Standard Time": "Europe/Moscow", "Eastern Standard Time": "America/New_York",
    "Central Standard Time": "America/Chicago", "Mountain Standard Time": "America/Denver", "Pacific Standard Time": "America/Los_Angeles",
    "India Standard Time": "Asia/Kolkata", "China Standard Time": "Asia/Shanghai", "Tokyo Standard Time": "Asia/Tokyo",
    "AUS Eastern Standard Time": "Australia/Sydney", "UTC": "UTC",
}


def zeilen(text):
    """Lange Zeilen sind in der Datei umbrochen; die Fortsetzung beginnt mit einem Leerzeichen."""
    return re.sub(r"\r?\n[ \t]", "", text).splitlines()


def zerlege(zeile):
    """NAME;PARAMETER=WERT:INHALT -> (NAME, {PARAMETER: WERT}, INHALT)

    Jedes Zeichen passt im Ausdruck auf genau eine Stelle (das Komma nur zwischen Werten); sonst dauerte eine unpassende Zeile ewig."""
    if len(zeile) > LANG:
        return None
    m = re.match(r'([A-Za-z0-9-]+)((?:;[A-Za-z0-9-]+=(?:"[^"]*"|[^";:,]*)(?:,(?:"[^"]*"|[^";:,]*))*)*):(.*)', zeile, re.S)
    if not m:
        return None
    werte = {k.upper(): v.strip('"') for k, v in re.findall(r';([A-Za-z0-9-]+)=("[^"]*"|[^;]*)', m[2])}
    return m[1].upper(), werte, m[3]


def klartext(t):
    return re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], t).strip()


def zone(name):
    if not name:
        return None
    name = WINDOWS.get(name, name)
    for n in (name, "/".join(name.split("/")[-2:])):
        try:
            return ZoneInfo(n)
        except (KeyError, ValueError, OSError):
            pass
    return None         # unbekannt: gilt als Zeit dieses Rechners


def zeitpunkt(parameter, wert):
    """Ergibt (Zeit ohne Zone, Zone, ganztägig). Zone None heißt: Zeit dieses Rechners."""
    wert = wert.strip()
    if parameter.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", wert):
        return datetime.strptime(wert[:8], "%Y%m%d"), None, True
    z = timezone.utc if wert.endswith("Z") else zone(parameter.get("TZID"))
    return datetime.strptime(wert.rstrip("Z")[:15], "%Y%m%dT%H%M%S"), z, False


def dauer(text):
    m = re.fullmatch(r"([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text.strip())
    if not m:
        return timedelta(0)
    w, d, h, n, s = (int(x or 0) for x in m.groups()[1:])
    return timedelta(weeks=w, days=d, hours=h, minutes=n, seconds=s) * (-1 if m[1] == "-" else 1)


# ---------------------------------------------------------------- Wiederholungen
def tage_im_monat(jahr, monat, nach_tag, nach_wochentag):
    """Alle Tage eines Monats, die zu BYMONTHDAY und BYDAY passen."""
    n = calendar.monthrange(jahr, monat)[1]
    tage = set(range(1, n + 1))
    if nach_tag:
        tage &= {t if t > 0 else n + 1 + t for t in nach_tag}
    if nach_wochentag:
        gut = set()
        for nr, wt in nach_wochentag:
            alle = [t for t in range(1, n + 1) if date(jahr, monat, t).weekday() == wt]
            if not nr:
                gut |= set(alle)
            elif abs(nr) <= len(alle):
                gut.add(alle[nr - 1 if nr > 0 else nr])
        tage &= gut
    return [date(jahr, monat, t) for t in sorted(tage)]


def wiederhole(start, regel, ab, ende):
    """Alle Zeitpunkte einer Wiederholung bis "ende". Vor "ab" wird übersprungen, wo das ohne Zählen geht."""
    r = dict(t.split("=", 1) for t in regel.upper().split(";") if "=" in t)
    art, schritt = r.get("FREQ"), max(int(r.get("INTERVAL", 1)), 1)
    zahl = int(r["COUNT"]) if r.get("COUNT") else None
    zahlen = lambda k: [int(x) for x in r[k].split(",")] if r.get(k) else []    # noqa: E731
    monate, monatstage, platz, jahrestage = zahlen("BYMONTH"), zahlen("BYMONTHDAY"), zahlen("BYSETPOS"), zahlen("BYYEARDAY")
    wochentage = [(int(m[1] or 0), WOCHENTAGE.index(m[2])) for m in re.finditer(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", r.get("BYDAY", ""))]
    if art not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or r.get("BYWEEKNO"):
        yield start         # solche Regeln schreibt kein verbreitetes Programm; der erste Termin bleibt sichtbar
        return
    wkst = WOCHENTAGE.index(r["WKST"]) if r.get("WKST") in WOCHENTAGE else 0
    woche = start.date() - timedelta(days=(start.weekday() - wkst) % 7)
    voraus = max((ab - start).days, 0) if zahl is None else 0
    i = max(voraus // {"DAILY": 1, "WEEKLY": 7, "MONTHLY": 31, "YEARLY": 366}[art] // schritt - 1, 0)
    gezaehlt = 0
    while zahl is None or i < ZAEHLE:
        if art == "DAILY":
            t = start.date() + timedelta(days=i * schritt)
            beginn = t
            wt = [w for _, w in wochentage]
            passt = (not monate or t.month in monate) and (not wt or t.weekday() in wt)
            tage = [t] if passt and (not monatstage or t in tage_im_monat(t.year, t.month, monatstage, [])) else []
        elif art == "WEEKLY":
            beginn = woche + timedelta(weeks=i * schritt)
            wt = [w for _, w in wochentage] or [start.weekday()]
            tage = sorted(beginn + timedelta(days=(w - wkst) % 7) for w in set(wt))
            tage = [t for t in tage if not monate or t.month in monate]
        elif art == "MONTHLY":
            m = start.month - 1 + i * schritt
            jahr, monat = start.year + m // 12, m % 12 + 1
            if jahr > 9998:
                return
            beginn = date(jahr, monat, 1)
            tage = [] if monate and monat not in monate else tage_im_monat(jahr, monat, monatstage or ([] if wochentage else [start.day]), wochentage)
        else:
            jahr = start.year + i * schritt
            if jahr > 9998:
                return
            beginn = date(jahr, 1, 1)
            if jahrestage:
                n = 366 if calendar.isleap(jahr) else 365
                tage = sorted(beginn + timedelta(days=(t if t > 0 else n + 1 + t) - 1) for t in jahrestage if abs(t) <= n)
            elif wochentage and not monate and not monatstage:
                alle = [beginn + timedelta(days=t) for t in range(366 if calendar.isleap(jahr) else 365)]
                gut = set()
                for nr, w in wochentage:
                    l = [t for t in alle if t.weekday() == w]
                    gut |= set(l) if not nr else {l[nr - 1 if nr > 0 else nr]} if abs(nr) <= len(l) else set()
                tage = sorted(gut)
            else:
                wann = sorted(monate) or (list(range(1, 13)) if monatstage else [start.month])
                tage = [t for m in wann for t in tage_im_monat(jahr, m, monatstage or ([] if wochentage else [start.day]), wochentage)]
        if platz:
            tage = sorted({tage[p - 1 if p > 0 else p] for p in platz if p and abs(p) <= len(tage)})
        if datetime.combine(beginn, time.min) > ende:
            return
        for t in tage:
            wann = datetime.combine(t, start.time())
            if wann < start:
                continue
            gezaehlt += 1
            if wann > ende or zahl is not None and gezaehlt > zahl:
                return
            yield wann
        i += 1


# ---------------------------------------------------------------- Kalender
class Kalender:
    def __init__(self, text):
        self.name = ""
        self.termine = []
        stapel = []
        for z in zeilen(text):
            t = zerlege(z)
            if not t:
                continue
            name, par, wert = t
            if name == "BEGIN":
                stapel.append(wert.strip().upper())
                if stapel[-1] == "VEVENT":
                    self.termine.append({"RDATE": [], "EXDATE": []})
            elif name == "END":
                if stapel:
                    stapel.pop()
            elif stapel[-1:] == ["VEVENT"]:
                if name in ("RDATE", "EXDATE"):
                    self.termine[-1][name] += [(par, w) for w in wert.split(",") if w]
                else:
                    self.termine[-1].setdefault(name, (par, wert))
            elif stapel == ["VCALENDAR"] and name in ("X-WR-CALNAME", "NAME") and not self.name:
                self.name = klartext(wert)

    def zwischen(self, von, bis, hier=None):
        """Alle Termine, die "von" bis "bis" (Zeiten ohne Zone, hiesige Zeit) berühren, der Reihe nach."""
        def lokal(wann, z):
            if z is None:
                return wann
            return wann.replace(tzinfo=z).astimezone(hier).replace(tzinfo=None)

        geaendert = {}      # einzelne Termine einer Reihe, die verlegt oder abgesagt wurden
        for t in self.termine:
            if "RECURRENCE-ID" in t and "UID" in t:
                try:
                    w, z, _ = zeitpunkt(*t["RECURRENCE-ID"])
                    geaendert.setdefault(t["UID"][1], set()).add(lokal(w, z))
                except ValueError:
                    pass
        aus = []
        for t in self.termine:
            try:
                aus += self.einer(t, von, bis, lokal, geaendert)
            except (ValueError, KeyError, OverflowError):
                continue        # ein kaputter Eintrag soll die anderen nicht verstecken
        aus.sort(key=lambda t: (t["von"], t["titel"]))
        return aus[:HOECHSTENS]

    @staticmethod
    def einer(t, von, bis, lokal, geaendert):
        if t.get("STATUS", ({}, ""))[1].upper() == "CANCELLED":
            return []
        start, z, ganz = zeitpunkt(*t["DTSTART"])
        if "DTEND" in t:
            e, ez, _ = zeitpunkt(*t["DTEND"])
            lang = e - start if ganz else lokal(e, ez) - lokal(start, z)
        elif "DURATION" in t:
            lang = dauer(t["DURATION"][1])
        else:
            lang = timedelta(days=1 if ganz else 0)
        lang = max(lang, timedelta(days=1) if ganz else timedelta(0))
        rand = timedelta(days=1)        # Spielraum für Zeitzonen; genau geprüft wird unten
        if "RRULE" in t:
            regel = t["RRULE"][1]
            ende = bis + rand
            m = re.search(r"UNTIL=(\d{8}(?:T\d{6}Z?)?)", regel, re.I)
            if m:
                w, uz, tag = zeitpunkt({}, m[1])
                if tag:
                    w += timedelta(hours=23, minutes=59, seconds=59)
                elif uz and z:
                    w = w.replace(tzinfo=uz).astimezone(z).replace(tzinfo=None)
                elif uz:
                    w = lokal(w, uz)
                ende = min(ende, w)
            wann = list(wiederhole(start, regel, von - lang - rand, ende))
        else:
            wann = [start]
        termine = {lokal(w, z) for w in wann}
        for par, w in t["RDATE"]:
            x, xz, _ = zeitpunkt(par, w.split("/")[0])
            termine.add(lokal(x, xz))
        for par, w in t["EXDATE"]:
            x, xz, _ = zeitpunkt(par, w)
            termine.discard(lokal(x, xz))
        if "RECURRENCE-ID" not in t and "UID" in t:
            termine -= geaendert.get(t["UID"][1], set())
        aus = []
        for w in termine:
            e = w + lang
            if w >= bis or e < von or e == von and lang:
                continue
            letzter = e - timedelta(seconds=1) if lang else e
            aus.append({"titel": klartext(t.get("SUMMARY", ({}, ""))[1]) or "Termin", "ort": klartext(t.get("LOCATION", ({}, ""))[1]),
                        "von": w.isoformat(timespec="minutes"), "tag": w.date().isoformat(), "letzter": letzter.date().isoformat(),
                        "uhr": "" if ganz else w.strftime("%H:%M"), "ende": "" if ganz or not lang else e.strftime("%H:%M")})
        return aus


def ostern(jahr):
    """Ostersonntag nach dem gregorianischen Kalender (Verfahren von Meeus/Jones/Butcher)."""
    a, b, c = jahr % 19, jahr // 100, jahr % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    m = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    n = h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114
    return date(jahr, n // 31, n % 31 + 1)


LAENDER = {"": "keine", "DE": "in ganz Deutschland", "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg", "HB": "Bremen",
           "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern", "NI": "Niedersachsen", "NW": "Nordrhein-Westfalen",
           "RP": "Rheinland-Pfalz", "SL": "Saarland", "SN": "Sachsen", "ST": "Sachsen-Anhalt", "SH": "Schleswig-Holstein", "TH": "Thüringen",
           "AT": "Österreich", "FR": "Frankreich", "ES": "in ganz Spanien", "IT": "Italien", "PL": "Polen", "TR": "Türkei", "GB": "England und Wales", "US": "USA"}
# Ramadanfest und Opferfest richten sich nach dem Mond. Hier stehen nur Jahre, die in der Türkei amtlich bekannt sind: (Monat, erster Tag) je Fest
MONDFESTE = {2026: ((3, 20), (5, 27)), 2027: ((3, 9), (5, 16))}


def heimat(sprache, ort):
    """Vorgabe für die Feiertage, bis jemand selbst wählt: das Land der Anmeldung (de_AT.UTF-8), sonst das übliche Land der Sprache."""
    land = ort.split(".")[0].split("@")[0].partition("_")[2].upper()
    if land in ("DE", "AT", "FR", "ES", "IT", "PL", "TR", "GB", "US"):
        return land
    return "" if land else {"de": "DE", "en": "US"}.get(sprache, sprache.upper() if sprache.upper() in LAENDER else "")


def feiertage(land, jahr):
    """Gesetzliche Feiertage als (Tag, Name). Regeln einzelner Gemeinden bleiben außen vor, bis auf den genannten Hinweis für Bayern."""
    if land not in LAENDER or not land:
        return []
    if land in ("FR", "ES", "IT", "PL", "TR", "GB", "US"):
        return sorted(_anderswo(land, jahr))
    o = ostern(jahr)
    um = lambda n: o + timedelta(days=n)       # noqa: E731
    at = land == "AT"
    busstag = date(jahr, 11, 22) - timedelta(days=(date(jahr, 11, 22).weekday() - 2) % 7)     # Mittwoch vor dem 23. November
    alle = [
        (date(jahr, 1, 1), "Neujahr", "*"), (date(jahr, 1, 6), "Heilige Drei Könige", "BW BY ST AT"), (date(jahr, 3, 8), "Frauentag", "BE MV"),
        (um(-2), "Karfreitag", "DE"), (o, "Ostersonntag", "BB"), (um(1), "Ostermontag", "*"),
        (date(jahr, 5, 1), "Staatsfeiertag" if at else "Tag der Arbeit", "*"), (um(39), "Christi Himmelfahrt", "*"),
        (um(49), "Pfingstsonntag", "BB"), (um(50), "Pfingstmontag", "*"), (um(60), "Fronleichnam", "BW BY HE NW RP SL AT"),
        (date(jahr, 8, 15), "Mariä Himmelfahrt" + (" (in vielen Orten)" if land == "BY" else ""), "BY SL AT"),
        (date(jahr, 9, 20), "Weltkindertag", "TH"), (date(jahr, 10, 3), "Tag der Deutschen Einheit", "DE"),
        (date(jahr, 10, 26), "Nationalfeiertag", "AT"), (date(jahr, 10, 31), "Reformationstag", "BB HB HH MV NI SN ST SH TH"),
        (date(jahr, 11, 1), "Allerheiligen", "BW BY NW RP SL AT"), (busstag, "Buß- und Bettag", "SN"), (date(jahr, 12, 8), "Mariä Empfängnis", "AT"),
        (date(jahr, 12, 25), "Christtag" if at else "1. Weihnachtstag", "*"), (date(jahr, 12, 26), "Stefanitag" if at else "2. Weihnachtstag", "*")]
    return [(t, n) for t, n, wo in alle if wo == "*" or land in wo.split() or wo == "DE" and not at]


def _anderswo(land, jahr):
    """Landesweite Feiertage außerhalb von Deutschland und Österreich"""
    o = ostern(jahr)
    um = lambda n: o + timedelta(days=n)       # noqa: E731

    def ter(monat, n, tag=0):
        """Der n-te Wochentag im Monat (0 = Montag), -1: der letzte"""
        if n < 0:
            e = date(jahr, monat + 1, 1) - timedelta(days=1)
            return e - timedelta(days=(e.weekday() - tag) % 7)
        a = date(jahr, monat, 1)
        return a + timedelta(days=(tag - a.weekday()) % 7 + 7 * (n - 1))

    neujahr, weihnachten, zweiter = (date(jahr, 1, 1), "Neujahr"), (date(jahr, 12, 25), "1. Weihnachtstag"), (date(jahr, 12, 26), "2. Weihnachtstag")
    koenige, ostermontag = (date(jahr, 1, 6), "Heilige Drei Könige"), (um(1), "Ostermontag")
    arbeit, himmel, heilige = (date(jahr, 5, 1), "Tag der Arbeit"), (date(jahr, 8, 15), "Mariä Himmelfahrt"), (date(jahr, 11, 1), "Allerheiligen")
    if land == "FR":
        return [neujahr, ostermontag, arbeit, (date(jahr, 5, 8), "Tag des Sieges 1945"), (um(39), "Christi Himmelfahrt"), (um(50), "Pfingstmontag"),
                (date(jahr, 7, 14), "Französischer Nationalfeiertag"), himmel, heilige, (date(jahr, 11, 11), "Waffenstillstand 1918"), weihnachten]
    if land == "ES":
        return [neujahr, koenige, (um(-2), "Karfreitag"), arbeit, himmel, (date(jahr, 10, 12), "Spanischer Nationalfeiertag"), heilige,
                (date(jahr, 12, 6), "Tag der Verfassung"), (date(jahr, 12, 8), "Mariä Empfängnis"), weihnachten]
    if land == "IT":
        return [neujahr, koenige, (o, "Ostersonntag"), ostermontag, (date(jahr, 4, 25), "Tag der Befreiung"), arbeit, (date(jahr, 6, 2), "Tag der Republik"), himmel,
                *([(date(jahr, 10, 4), "Heiliger Franziskus")] if jahr >= 2026 else []), heilige, (date(jahr, 12, 8), "Mariä Empfängnis"), weihnachten, zweiter]
    if land == "PL":
        return [neujahr, koenige, (o, "Ostersonntag"), ostermontag, arbeit, (date(jahr, 5, 3), "Tag der Verfassung"), (um(49), "Pfingstsonntag"), (um(60), "Fronleichnam"),
                himmel, heilige, (date(jahr, 11, 11), "Unabhängigkeitstag"), *([(date(jahr, 12, 24), "Heiligabend")] if jahr >= 2025 else []), weihnachten, zweiter]
    if land == "TR":
        feste = [(date(jahr, *f) + timedelta(days=i), n) for f, n, dauer in zip(MONDFESTE.get(jahr, ()), ("Ramadanfest", "Opferfest"), (3, 4)) for i in range(dauer)]
        return [neujahr, (date(jahr, 4, 23), "Tag der Kinder und der nationalen Souveränität"), arbeit, (date(jahr, 5, 19), "Tag der Jugend und des Sports"),
                (date(jahr, 7, 15), "Tag der Demokratie und der nationalen Einheit"), (date(jahr, 8, 30), "Tag des Sieges"), (date(jahr, 10, 29), "Tag der Republik"), *feste]
    if land == "US":
        return [neujahr, (ter(1, 3), "Martin-Luther-King-Tag"), (ter(2, 3), "Tag der Präsidenten"), (ter(5, -1), "Gedenktag für Gefallene"), (date(jahr, 6, 19), "Ende der Sklaverei"),
                (date(jahr, 7, 4), "Unabhängigkeitstag"), (ter(9, 1), "Tag der Arbeit"), (ter(10, 2), "Kolumbus-Tag"), (date(jahr, 11, 11), "Tag der Veteranen"),
                (ter(11, 4, 3), "Erntedank"), weihnachten]
    # England und Wales: Fällt ein fester Feiertag aufs Wochenende, ist der nächste freie Werktag frei
    fest = [neujahr, weihnachten, zweiter]
    aus = [*fest, (um(-2), "Karfreitag"), ostermontag, (ter(5, 1), "Maifeiertag"), (ter(5, -1), "Frühlingsfeiertag"), (ter(8, -1), "Sommerfeiertag")]
    belegt = {t for t, _ in aus}
    for t, _ in fest:
        if t.weekday() > 4:
            while t.weekday() > 4 or t in belegt:
                t += timedelta(days=1)
            belegt.add(t)
            aus.append((t, "Ersatz für den Feiertag"))
    return aus
