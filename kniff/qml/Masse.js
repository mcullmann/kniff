.pragma library

// Einheiten zum Umrechnen: je Art [Kürzel, Name, Faktor zur ersten Einheit]. Temperaturen und Geld rechnen anders, siehe rechne().
const ARTEN = {
    laenge: ["Länge", [["m", "Meter", 1], ["km", "Kilometer", 1000], ["cm", "Zentimeter", .01], ["mm", "Millimeter", .001], ["mi", "Meilen", 1609.344], ["yd", "Yard", .9144], ["ft", "Fuß", .3048], ["in", "Zoll", .0254], ["sm", "Seemeilen", 1852]]],
    gewicht: ["Gewicht", [["kg", "Kilogramm", 1], ["g", "Gramm", .001], ["t", "Tonnen", 1000], ["lb", "Pfund (USA)", .45359237], ["oz", "Unzen", .028349523125], ["pf", "Pfund (500 g)", .5]]],
    kochen: ["Kochen", [["ml", "Milliliter", 1], ["l", "Liter", 1000], ["el", "Esslöffel", 15], ["tl", "Teelöffel", 5], ["cup", "Tassen (USA)", 236.5882365], ["floz", "fl. oz (USA)", 29.5735295625]]],
    grad: ["Temperatur", [["c", "Celsius"], ["f", "Fahrenheit"], ["k", "Kelvin"]]],
    geld: ["Geld", []],
    tempo: ["Tempo", [["ms", "m/s", 1], ["kmh", "km/h", 1 / 3.6], ["mph", "mph", .44704], ["kn", "Knoten", 1852 / 3600]]],
    flaeche: ["Fläche", [["m2", "Quadratmeter", 1], ["km2", "Quadratkilometer", 1e6], ["ha", "Hektar", 1e4], ["ar", "Ar", 100], ["ft2", "Quadratfuß", .09290304], ["ac", "Acre", 4046.8564224]]],
    zeit: ["Zeit", [["s", "Sekunden", 1], ["min", "Minuten", 60], ["h", "Stunden", 3600], ["d", "Tage", 86400], ["w", "Wochen", 604800]]],
    daten: ["Daten", [["mb", "Megabyte", 1e6], ["kb", "Kilobyte", 1e3], ["gb", "Gigabyte", 1e9], ["tb", "Terabyte", 1e12], ["mbit", "Megabit", 125000], ["mib", "MiB", 1048576], ["gib", "GiB", 1073741824]]],
    druck: ["Druck", [["bar", "Bar", 1], ["psi", "psi", .0689475729], ["hpa", "Hektopascal", .001], ["atm", "Atmosphären", 1.01325]]]
};
const GELD = { EUR: "Euro", USD: "US-Dollar", GBP: "Britische Pfund", CHF: "Schweizer Franken", PLN: "Złoty", CZK: "Tschechische Kronen", DKK: "Dänische Kronen", SEK: "Schwedische Kronen", NOK: "Norwegische Kronen", TRY: "Türkische Lira",
               HUF: "Forint", RON: "Rumänische Lei", ISK: "Isländische Kronen", JPY: "Yen", CNY: "Yuan", KRW: "Won", INR: "Indische Rupien", THB: "Baht", AUD: "Australische Dollar", NZD: "Neuseeland-Dollar", CAD: "Kanadische Dollar", BRL: "Real",
               MXN: "Mexikanische Pesos", ZAR: "Rand", ILS: "Schekel", SGD: "Singapur-Dollar", HKD: "Hongkong-Dollar", IDR: "Rupiah", MYR: "Ringgit", PHP: "Philippinische Pesos" };

function einheiten(art, kurse) {
    if (art !== "geld") return ARTEN[art][1].map(e => ({ kennung: e[0], text: e[1] }));
    const da = Object.keys(kurse || {});
    return Object.keys(GELD).filter(k => da.includes(k)).concat(da.filter(k => !GELD[k]).sort()).map(k => ({ kennung: k, text: GELD[k] ? GELD[k] + " (" + k + ")" : k }));
}

function rechne(art, wert, von, nach, kurse) {
    if (art === "grad") {
        const c = von === "c" ? wert : von === "f" ? (wert - 32) / 1.8 : wert - 273.15;
        return nach === "c" ? c : nach === "f" ? c * 1.8 + 32 : c + 273.15;
    }
    if (art === "geld") return kurse && kurse[von] && kurse[nach] ? wert / kurse[von] * kurse[nach] : NaN;
    const f = k => (ARTEN[art][1].find(e => e[0] === k) || [0, 0, NaN])[2];
    return wert * f(von) / f(nach);
}

// "1.234,5" und "1234.5" -> 1234.5
function lies(t) {
    t = t.replace(/[\s']/g, "");
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    else if (/^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return /^-?\d*\.?\d+$|^-?\d+\.$/.test(t) ? Number(t) : NaN;
}
function schreibe(w, stellen) {
    if (!isFinite(w)) return "";
    // Sehr kleine Werte zeigen ihre ersten drei Ziffern statt lauter Nullen.
    if (w !== 0 && Math.abs(w) < Math.pow(10, -stellen)) stellen = Math.min(12, Math.ceil(-Math.log(Math.abs(w)) / Math.LN10) + 2);
    const teile = Math.abs(w).toFixed(stellen).split(".");
    let ganz = teile[0];
    for (let i = ganz.length - 3; i > 0; i -= 3) ganz = ganz.slice(0, i) + "." + ganz.slice(i);
    return (w < 0 && Number(teile.join(".")) ? "−" : "") + ganz + (teile[1] && Number(teile[1]) ? "," + teile[1].replace(/0+$/, "") : "");
}
