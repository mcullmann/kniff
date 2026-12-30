.pragma library

// In welchem Regal etwas steht, in der Reihenfolge, in der man durch einen Laden geht. Es zählt der Anfang oder das Ende eines Wortes.
const REGALE = [
    ["Obst und Gemüse", "apfel äpfel banane birne traube orange mandarine zitrone limette erdbeer himbeer beeren kiwi mango ananas melone pfirsich pflaume tomate gurke paprika salat karotte möhre kartoffel zwiebel knoblauch lauch brokkoli blumenkohl kohl spinat zucchini aubergine pilz champignon radieschen sellerie avocado mais kürbis ingwer kräuter petersilie basilikum schnittlauch obst gemüse"],
    ["Brot und Gebäck", "brot brötchen semmel toast baguette croissant brezel kuchen wrap"],
    ["Kühlregal", "milch butter margarine joghurt quark käse mozzarella feta sahne schmand ei eier frischkäse pudding wurst schinken salami aufschnitt tofu hefe"],
    ["Fleisch und Fisch", "fleisch hack hackfleisch hähnchen huhn pute rind schwein schnitzel steak würstchen bratwurst fisch lachs thunfisch garnelen"],
    ["Vorräte", "nudel nudeln spaghetti reis mehl zucker salz pfeffer öl essig ketchup senf mayo mayonnaise soße sauce suppe brühe linsen bohnen erbsen dose müsli haferflocken cornflakes honig marmelade nutella backpulver vanille gewürz nüsse mandeln passierte"],
    ["Tiefkühl", "pizza eis tiefkühl tk pommes fischstäbchen"],
    ["Süßes und Knabbern", "schokolade kekse gummibärchen bonbon chips salzstangen riegel süßigkeiten kaugummi"],
    ["Getränke", "wasser saft cola limo limonade bier wein sekt tee kaffee sprudel schorle kakao getränke"],
    ["Drogerie und Haushalt", "klopapier toilettenpapier küchenrolle taschentücher seife shampoo duschgel zahnpasta zahnbürste deo creme windeln waschmittel spülmittel spültabs putzmittel schwamm müllbeutel alufolie frischhaltefolie backpapier batterien kerzen pflaster tampons binden"],
    ["Für Tiere", "katzenfutter hundefutter katzenstreu futter streu leckerli"]
].map(r => [r[0], r[1].split(" ")]);
const REST = "Sonst noch";

function regal(text) {
    const worte = text.toLowerCase().split(/[^a-z\u00c0-\u024f]+/).filter(w => w);
    for (const passt of [(w, s) => w === s, (w, s) => s.length > 3 && w.startsWith(s), (w, s) => s.length > 3 && w.endsWith(s)])
        for (const r of REGALE) if (worte.some(w => r[1].some(s => passt(w, s)))) return r[0];
    return REST;
}
function ordne(liste) {
    const namen = REGALE.map(r => r[0]).concat([REST]);
    return namen.map(n => ({ regal: n, liste: liste.filter(z => regal(z.text) === n) })).filter(g => g.liste.length);
}
