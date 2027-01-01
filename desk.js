/* Bedienbarer Nachbau von Rastona im Browser. Alles spielt sich nur in dieser Seite ab: keine Verbindung nach außen, nichts wird gespeichert. */
(() => {
const SK = window.OFA_SKINS, Z = window.OFA_ZEICHEN, ARTEN = window.OFA_ARTEN;
const ic = n => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${(Z[n] || '').replaceAll('FARBE', 'currentColor')}</svg>`;
const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const mix = (a, b) => `color-mix(in srgb,${a} ${100 - b}%,`;
let nr = 0;

/* Bilder für Ordner und Dateien, gezeichnet wie in dateibilder.py */
function ordnerbild(f, z) {
  const i = 'o' + ++nr;
  return `<svg viewBox="0 0 96 96" aria-hidden="true"><defs><linearGradient id="${i}h" x2="0" y2="1"><stop stop-color="${mix(f, 16)}#000)"/><stop offset="1" stop-color="${mix(f, 30)}#000)"/></linearGradient><linearGradient id="${i}v" x2="0" y2="1"><stop stop-color="${mix(f, 22)}#fff)"/><stop offset=".55" stop-color="${f}"/><stop offset="1" stop-color="${mix(f, 12)}#000)"/></linearGradient></defs><path d="M7 24a7 7 0 017-7h20c2.300 0 4.300 1 5.800 2.700L44 25h38a7 7 0 017 7v42a7 7 0 01-7 7H14a7 7 0 01-7-7z" fill="url(#${i}h)"/><rect x="14" y="28" width="68" height="30" rx="3" fill="#fff" fill-opacity=".85"/><rect x="5" y="35" width="86" height="47" rx="8" fill="url(#${i}v)"/>${z ? `<g transform="translate(35.500 46) scale(1.050)" fill="none" stroke="#fff" stroke-width="1.900" stroke-linecap="round" stroke-linejoin="round">${Z[z] || ''}</g>` : ''}</svg>`;
}
const ENDUNG = { txt: 'text', md: 'text', odt: 'dokument', pdf: 'pdf', ods: 'tabelle', odp: 'folien', jpg: 'bild', png: 'bild', svg: 'bild', ogg: 'musik', mp3: 'musik', flac: 'musik', mp4: 'film', mkv: 'film', zip: 'archiv', py: 'code', sh: 'code', yml: 'code', conf: 'code', html: 'code', exe: 'programm' };
const endung = n => n.includes('.') ? n.split('.').pop().toLowerCase() : '';
const art = n => ENDUNG[endung(n)] || 'sonst';
function blattbild(n) {
  const [f, z] = ARTEN[art(n)], e = endung(n).toUpperCase(), i = 'b' + ++nr, b = Math.max(30, 11 + 7.6 * e.length);
  return `<svg viewBox="0 0 96 96" aria-hidden="true"><defs><linearGradient id="${i}" x2="0" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="${mix('#eef2f6', 10)}${f})"/></linearGradient></defs><path d="M19 11a7 7 0 017-7h30l22 22v56a7 7 0 01-7 7H26a7 7 0 01-7-7z" fill="url(#${i})" stroke="#000" stroke-opacity=".16" stroke-width=".8"/><path d="M56 4l22 22H63a7 7 0 01-7-7z" fill="${mix(f, 45)}#fff)"/><g transform="translate(31 27) scale(1.450)" fill="none" stroke="${f}" stroke-width="1.600" stroke-linecap="round" stroke-linejoin="round">${Z[z] || ''}</g>${e ? `<rect x="12" y="66" width="${b}" height="17" rx="5" fill="${f}"/><text x="${12 + b / 2}" y="78.700" font-size="11.500" font-weight="bold" fill="#fff" text-anchor="middle">${esc(e)}</text>` : ''}</svg>`;
}
const korbbild = () => `<svg class="bild" viewBox="0 0 64 64" aria-hidden="true">${window.OFA_KORB}</svg>`;

/* Programme: Name, Bild, Farbe des Leuchtens; die mit 1 gehen im Nachbau wirklich auf */
const APPS = {
  dateien: ['Dateien', 'dateien', '#3b8cff', 1], terminal: ['Terminal', 'terminal', '#7f8dff', 1], editor: ['Texteditor', 'editor', '#e0a81e', 1], rechner: ['Rechner', 'rechner', '#e6743c', 1], skins: ['Skins', 'bemalen', '#d8568e', 1],
  kurs: ['Erste Schritte', 'anfang', '#e0582f', 1], hilfe: ['Leichter bedienen', 'hilfe', '#2f6fdc', 1], einstellungen: ['Einstellungen', 'einstellungen', '#23a094', 1], ki: ['KI-Helfer', 'ki', '#8a5cf0', 1], firefox: ['Firefox', 'firefox', '#ff8a2a', 0], thunderbird: ['Thunderbird', 'thunderbird', '#2f8fe8', 0], writer: ['LibreOffice Writer', 'libreoffice-writer', '#1f83c9', 1], calc: ['LibreOffice Calc', 'libreoffice-calc', '#2fa24c', 1], kalender: ['Kalender', 'kalender', '#d9534a', 1],
  steam: ['Steam', 'steam', '#3f6fae', 0], discord: ['Discord', 'discord', '#5865f2', 0], heroic: ['Heroic', 'heroic', '#4a8fd8', 0], kart: ['SuperTuxKart', 'supertuxkart', '#d84b3a', 0], vlc: ['VLC', 'vlc', '#f28a1c', 0], gimp: ['GIMP', 'gimp', '#8a7a5c', 0], code: ['VS Code', 'code', '#2a8ad4', 0],
  tuxpaint: ['Tux Paint', 'tuxpaint', '#e05a8a', 0], gcompris: ['GCompris', 'gcompris', '#4aa84a', 0], fotos: ['Fotos', 'shotwell', '#3a9ad0', 0], musik: ['Musik', 'rhythmbox', '#d8a01e', 1],
  fresser: ['Fresser', 'fresser', '#e07a2a', 0], handy: ['Handy', 'handy', '#2f8fe0', 1], umzug: ['Umzug von Windows', 'umzug', '#3b8cff', 0], backup: ['Backup', 'backup', '#2f9e62', 0], verschluesseln: ['Verschlüsseln', 'verschluesseln', '#8a5cf0', 0]
};
const TUT = { fresser: 'Zeigt als Bild, was Speicherplatz, Arbeitsspeicher und Prozessor belegt.', umzug: 'Holt Dateien und Lesezeichen von der Windows-Platte.', backup: 'Sichert deine Dateien und merkt sich vor Updates den alten Stand.', verschluesseln: 'Legt Geheimfächer und verschlüsselte USB-Sticks an.' };
const GRUND = ['kurs', 'hilfe', 'dateien', 'terminal', 'editor', 'rechner', 'skins', 'einstellungen', 'ki', 'fresser', 'handy', 'umzug', 'backup', 'verschluesseln'];

/* Zwölf vollständige Profile. Text = Inhalt einer Datei, Objekt = Ordner, 'bg/…' = Bild */
const B = (...n) => Object.fromEntries(n.map(x => [x[0].replace('.svg', '.jpg'), 'bg/' + x[1] + (x[1].includes('.') ? '' : '.svg')]));
const PROFILE = {
  umsteiger: { name: 'Thomas', skin: 'vertraut', leiste: ['firefox', 'dateien', 'writer', 'thunderbird', 'editor'], start: ['firefox', 'dateien', 'thunderbird', 'writer', 'calc', 'umzug', 'editor', 'handy'], auf: [['dateien', 'Dokumente']],
    tipp: [['Win', '←'], 'schiebt das Fenster nach links'],
    fs: { Schreibtisch: { 'Von Windows': { 'Lesezeichen.html': 'Lesezeichen aus dem alten Browser', 'Eigene Notizen.txt': 'WLAN-Drucker steht im Flur.\nAuto: TÜV im März.' }, 'Erste Schritte.txt': 'Willkommen, Thomas!\n\nDer Startknopf ist unten links, wie du es kennst.\nWin + E öffnet deine Dateien.\nWin + V zeigt alles, was du kopiert hast.' }, Dokumente: { Briefe: { 'Kündigung Fitnessstudio.odt': 'Sehr geehrte Damen und Herren,\n\nhiermit kündige ich fristgerecht.' }, Rechnungen: { 'Strom 2026.pdf': '', 'Handy Dezember.pdf': '' }, 'Haushalt 2026.ods': '', 'Lebenslauf.odt': 'Lebenslauf Thomas', 'Einkaufszettel.txt': 'Milch\nBrot\nÄpfel\nKaffee' }, Downloads: { 'Formular.pdf': '', 'Fotos.zip': '' }, Bilder: B(['Berge.svg', 'vertraut'], ['Küste.svg', 'feinschliff'], ['Abendrot.svg', 'glas']), Musik: { 'Autofahrt.ogg': '' }, Videos: {} } },
  mac: { name: 'Lena', skin: 'ampel', leiste: ['dateien', 'firefox', 'thunderbird', 'fotos', 'musik', 'terminal'], start: ['firefox', 'dateien', 'fotos', 'musik', 'thunderbird', 'writer', 'gimp', 'terminal', 'skins'], auf: [['dateien', 'Bilder']],
    tipp: [['Win', '↑'], 'macht das Fenster ganz groß'],
    fs: { Schreibtisch: { Moodboard: B(['Violett.svg', 'ampel'], ['Milchig.svg', 'milchglas']), 'Ideen.txt': 'Logo in zwei Farben\nMehr Weißraum\nSchrift: nur eine' }, Dokumente: { 'Angebot Café.odt': 'Angebot für das Café am Markt', 'Präsentation.odp': '', 'Rechnung 014.pdf': '' }, Downloads: { 'Schriften.zip': '' }, Bilder: B(['Abendhimmel.svg', 'ampel'], ['Milchlicht.svg', 'milchglas'], ['Nordlicht.svg', 'nordlicht'], ['Koralle.svg', 'glas'], ['Strand.svg', 'feinschliff'], ['Meergrün.svg', 'weitblick']), Musik: { 'Arbeitsmusik.flac': '', 'Sonntag.flac': '' }, Videos: { 'Showreel.mp4': '' } } },
  kinder: { name: 'Mia', skin: 'abenteuer', kurs: 'computer', leiste: ['kurs', 'tuxpaint', 'gcompris', 'kart', 'dateien'], start: ['kurs', 'tuxpaint', 'gcompris', 'kart', 'dateien', 'rechner', 'skins', 'musik'], auf: [['kurs']],
    tipp: [['Win'], 'drücken und lostippen: So findest du alles'],
    fs: { Schreibtisch: { 'Mein Geheimplan.txt': 'Baumhaus!\n\n1. Bretter\n2. Seil\n3. Papa fragen\n4. Kekse' }, Dokumente: { Schule: { 'Referat Vulkane.odt': 'Vulkane\n\nEin Vulkan ist ein Berg, der Feuer spuckt.', 'Vokabeln.txt': 'tree = Baum\nhouse = Haus\nsun = Sonne' }, 'Wunschzettel.txt': 'Ein Teleskop\nRollschuhe\nEin Hund (bitte!)' }, Downloads: { 'Ausmalbild.png': '' }, Bilder: B(['Sonne und Wellen.svg', 'abenteuer'], ['Weltall.svg', 'kommando'], ['Berge.svg', 'tastenkarte']), Musik: { 'Tanzlied.ogg': '' }, Videos: { 'Schwimmbad.mp4': '' } } },
  teens: { name: 'Emil', skin: 'nordlicht', leiste: ['handy', 'musik', 'discord', 'dateien', 'kart'], start: ['handy', 'musik', 'dateien', 'fotos', 'discord', 'kart', 'gimp', 'skins', 'terminal'], auf: [['handy']],
    post: [[1800, 'Lina', 'Nachrichten', 'Skatepark um vier? Bring die Kamera mit!'], [5200, 'Papa', 'Telefon', 'Eingehender Anruf', 1]], tipp: [['Win', 'V'], 'zeigt alles, was du kopiert hast'],
    fs: { Schreibtisch: { 'Songtext.txt': 'Strophe 1\n\nHalb vier, der Asphalt noch warm,\ndas Brett klemmt unterm linken Arm …' }, Dokumente: { 'Bio Referat.odt': 'Fotosynthese\n\nPflanzen machen aus Licht Zucker.', 'Stundenplan.txt': 'Mo  Mathe, Bio, Sport\nDi  Deutsch, Englisch, Kunst\nMi  Physik, Musik' }, Downloads: { 'Vom Handy': B(['Skatepark.svg', 'abenteuer'], ['Konzert.svg', 'samt'], ['Am See.svg', 'weitblick']) }, Bilder: B(['Nordlicht.svg', 'nordlicht'], ['Abend.svg', 'ampel'], ['Neon.svg', 'kommando']), Musik: { 'Beat 3.ogg': '' }, Videos: { 'Kickflip.mp4': '' } } },
  studis: { name: 'Sofie', skin: 'milchglas', leiste: ['writer', 'dateien', 'handy', 'firefox', 'kalender'], start: ['writer', 'calc', 'dateien', 'handy', 'kalender', 'firefox', 'musik', 'editor', 'rechner'], auf: [['dateien', 'Dokumente']],
    post: [[2200, 'Lerngruppe', 'Nachrichten', 'Raum geändert: heute B 204. Bringt die Übung 7 mit!']], tipp: [['Win', 'H'], 'halten und sprechen: Rastona schreibt mit'],
    fs: { Schreibtisch: { 'Fristen.txt': 'Hausarbeit   15. Januar\nRückmeldung  31. Januar\nBibliothek   Buch verlängern!' }, Dokumente: { 'Semester 3': { 'Statistik Übung 7.pdf': '', 'Folien Woche 9.pdf': '' }, Hausarbeit: { 'Gliederung.txt': '1 Einleitung\n2 Stand der Forschung\n3 Methode\n4 Ergebnisse\n5 Fazit' }, 'Mitschrift Psychologie.odt': 'Mitschrift, Woche 9\n\nGedächtnis: Kurzzeit, Langzeit, Vergessenskurve', 'Lernplan.ods': '', 'Praktikum Bewerbung.odt': 'Sehr geehrte Damen und Herren,' }, Downloads: { 'Vom Handy': B(['Tafel 1.svg', 'graphit'], ['Buchseite.svg', 'papier']) }, Bilder: B(['Milchlicht.svg', 'milchglas'], ['Balkon.svg', 'glas']), Musik: { 'Lernmusik.ogg': '' }, Videos: {} } },
  spieler: { name: 'Jonas', skin: 'arena', leiste: ['steam', 'heroic', 'discord', 'firefox', 'dateien'], start: ['steam', 'heroic', 'kart', 'discord', 'firefox', 'dateien', 'fresser', 'terminal', 'skins'], auf: [['dateien', 'Bilder/Screenshots']], spiel: 1,
    tipp: [['Win', 'F'], 'gibt volle Kraft zum Spielen, und nichts stört'],
    fs: { Schreibtisch: { 'Serverregeln.txt': 'Kein Friendly Fire\nVoice ab 20 Uhr\nWer zuletzt kommt, heilt.' }, Dokumente: { Spielstände: { 'Karriere.zip': '', 'Insel.zip': '' }, 'Tastenbelegung.txt': 'W A S D  laufen\nLeertaste springen\nE        benutzen' }, Downloads: { 'Mod-Paket.zip': '', 'Launcher.exe': '' }, Bilder: { Screenshots: B(['Arena.svg', 'spiel.webp'], ['Blaue Halle.svg', 'spiel2.webp'], ['Dach.svg', 'spiel3.webp'], ['Lavaturm.svg', 'spiel4.webp']), 'Wappen.png': '' }, Musik: { 'Bossfight.ogg': '' }, Videos: { 'Letzte Runde.mp4': '', 'Clutch.mkv': '' } } },
  nerds: { name: 'Alex', skin: 'zeichenregen', nerd: 1, leiste: ['terminal', 'dateien', 'code', 'firefox', 'fresser'], start: ['terminal', 'dateien', 'code', 'firefox', 'thunderbird', 'fresser', 'backup', 'verschluesseln', 'editor'],
    auf: [['dateien', 'Projekte/webseite', 'A'], ['editor', 'Projekte/werkzeuge/regen.py', 'S'], ['terminal', 'Dokumente', 'W', ['cmatrix']], ['terminal', 'Projekte', 'Q', ['ls', 'cat server.conf']]],
    server: ['werkstatt', 'musik', 'foto'], tipp: [['Win', 'Strg', '1'], 'öffnet den ersten Server im Terminal'],
    fs: { Schreibtisch: { 'Offen.txt': '- Zertifikate prüfen\n- Backup testen\n- Doku nachziehen' }, Dokumente: { 'Architektur.md': '# Architektur\n\nEin Reverse Proxy, drei Dienste, ein Backup.', 'Vertrag.pdf': '' }, Downloads: { 'debian-13.zip': '' }, Projekte: { webseite: { 'index.html': '<!doctype html>\n<title>Hallo</title>\n<h1>Hallo Welt</h1>', 'compose.yml': 'services:\n  web:\n    image: caddy\n    ports: ["8080:80"]', 'README.md': '# Webseite\n\nStarten mit: docker compose up' }, werkzeuge: { 'sichern.sh': '#!/bin/sh\nrsync -a ~/Projekte /mnt/sicherung/', 'regen.py': 'import random, time\n\nZEICHEN = "01<>+*=#"\n\nwhile True:\n    print("".join(random.choice(ZEICHEN + " " * 9)\n                  for _ in range(100)))\n    time.sleep(.04)' }, 'server.conf': 'Host werkstatt\n  HostName werkstatt.example\n  User alex' }, Bilder: B(['Regen.svg', 'matrix.webp'], ['Höhenlinien.svg', 'graphit']), Musik: {}, Videos: {} } },
  buero: { name: 'Karim', skin: 'feinschliff', leiste: ['dateien', 'calc', 'writer', 'kalender', 'thunderbird'], start: ['writer', 'calc', 'dateien', 'kalender', 'thunderbird', 'firefox', 'musik', 'editor', 'handy'], auf: [],
    setups: { Arbeit: [['kalender', null, 'S'], ['writer', null, 'A', 'tief'], ['calc', null, 'W', 'hoch'], ['dateien', 'Dokumente/Angebote', 'Q']], Freizeit: [['dateien', 'Bilder', 'S'], ['musik', null, 'W', 'tief'], ['fotos', null, 'links', 'hoch']] }, tipp: [['Win', 'Z'], 'teilt den Bildschirm für zwei oder vier Fenster'],
    fs: { Schreibtisch: { 'Heute.txt': '9:30   Angebot abschicken\n11:00  Lieferung klären\n15:00  Rechnungen\n\nFeierabend: 17 Uhr' }, Dokumente: { Angebote: { 'Café am Markt.odt': 'Angebot für das Café am Markt', 'Kalkulation.ods': '', 'Lieferplan.pdf': '', 'Notizen.txt': 'Farbe der Stühle klären' }, Rechnungen: { 'Dezember.pdf': '' } }, Downloads: { 'Grundriss.pdf': '' }, Bilder: B(['Strand.svg', 'feinschliff'], ['Segeln.svg', 'weitblick'], ['Berge.svg', 'vertraut'], ['Abendrot.svg', 'glas']), Musik: { 'Feierabend.ogg': '' }, Videos: {} } },
  jedermann: { name: 'Lena', skin: 'weitblick', kurs: 'netz', leiste: ['kurs', 'firefox', 'thunderbird', 'dateien', 'fotos'], start: ['kurs', 'firefox', 'thunderbird', 'fotos', 'dateien', 'writer', 'handy', 'backup'], auf: [['kurs']],
    tipp: [['Win', 'V'], 'zeigt alles, was du kopiert hast'],
    fs: { Schreibtisch: { 'Morgen.txt': 'Paket abholen\nZahnarzt 10:30 Uhr\nBlumen für Mama' }, Dokumente: { 'Mietvertrag.pdf': '', 'Rezept Lasagne.txt': '500 g Hackfleisch\n1 Dose Tomaten\n12 Lasagneplatten\n\n180 Grad, 40 Minuten', 'Packliste Urlaub.txt': 'Sonnencreme\nLadekabel\nReisepass!' }, Downloads: { 'Fahrplan.pdf': '' }, Bilder: B(['Am See.svg', 'weitblick'], ['Urlaub.svg', 'feinschliff'], ['Herbst.svg', 'werkbank']), Musik: { 'Lieblingslieder.ogg': '' }, Videos: { 'Katze am Fenster.mp4': '' } } },
  senioren: { name: 'Inge', skin: 'klarsicht', kurs: 'computer', leiste: ['firefox', 'thunderbird', 'fotos', 'dateien'], start: ['kurs', 'firefox', 'thunderbird', 'fotos', 'dateien', 'writer', 'rechner', 'backup'], auf: [['dateien', 'Bilder']],
    tipp: [['Win'], 'zeigt alle Programme'],
    fs: { Schreibtisch: { 'Telefonliste.txt': 'Arztpraxis   auf dem Kühlschrank\nEnkel        im Handy\nNachbarin    klingeln' }, Dokumente: { 'Rezept Apfelkuchen.txt': '1 kg Äpfel\n250 g Mehl\n125 g Butter\n100 g Zucker\n\n180 Grad, 50 Minuten', 'Brief an die Kasse.odt': 'Sehr geehrte Damen und Herren,', 'Garantie Waschmaschine.pdf': '' }, Downloads: { 'Busfahrplan.pdf': '' }, Bilder: B(['Morgen am See.svg', 'klarsicht'], ['Strand.svg', 'feinschliff'], ['Herbst.svg', 'werkbank'], ['Abendrot.svg', 'glas']), Musik: { 'Walzer.ogg': '' }, Videos: { 'Enkel läuft.mp4': '' } } },
  barrierefrei: { name: 'Samira', skin: 'graphit', leiste: ['hilfe', 'firefox', 'thunderbird', 'editor', 'dateien'], start: ['hilfe', 'kurs', 'firefox', 'thunderbird', 'dateien', 'editor', 'musik', 'handy'], auf: [['hilfe']],
    tipp: [['Win', 'H'], 'halten und sprechen: Rastona schreibt mit'],
    fs: { Schreibtisch: { 'Einladung.txt': 'Liebe Amira,\n\nich komme am Samstag um drei. Soll ich Kuchen mitbringen?' }, Dokumente: { 'Chorprobe.txt': 'Dienstag, 18 Uhr\nEingang mit Rampe im Hof', 'Brief ans Amt.odt': 'Sehr geehrte Damen und Herren,', 'Hörbücher.txt': 'Gehört:\nDie Schatzinsel\n\nAls Nächstes:\nReise um die Erde in achtzig Tagen' }, Downloads: { 'Fahrplan Sonntag.pdf': '' }, Bilder: B(['Meer.svg', 'feinschliff'], ['Berge.svg', 'vertraut'], ['Abend.svg', 'glas']), Musik: { 'Chorprobe Sopran.ogg': '' }, Videos: { 'Konzert.mp4': '' } } },
  durchblicker: { name: 'Nora', skin: 'klavierlack', kurs: 'ki', leiste: ['kurs', 'ki', 'firefox', 'thunderbird', 'dateien'], start: ['kurs', 'ki', 'firefox', 'thunderbird', 'dateien', 'handy', 'verschluesseln', 'backup'], auf: [['kurs']],
    tipp: [['Win', 'Esc'], 'beendet alle KI-Helfer sofort'],
    fs: { Schreibtisch: { 'Merkzettel.txt': 'Wechsle den Weg!\n\nAnruf bekommen? Selbst zurückrufen.\nE-Mail bekommen? Seite selbst öffnen.\nNie dort nachprüfen, wo die Bitte herkam.' }, Dokumente: { 'Seltsame E-Mail.txt': 'Diese Mail hat keinen einzigen Fehler.\nGenau das macht mich stutzig.', 'Kaufvertrag Fahrrad.pdf': '', 'Notfallplan.odt': 'Erste Stunde nach einem Betrug:\n\n1. Bank anrufen und Karte sperren\n2. Passwort ändern\n3. Anzeige erstatten' }, Downloads: { 'Rechnung.pdf': '' }, Bilder: B(['Lack.svg', 'klavierlack'], ['Echt oder KI.svg', 'samt'], ['Strand.svg', 'feinschliff']), Musik: {}, Videos: { 'Echt oder nachgemacht.mp4': '' } } }
};
/* Was gerade kopiert ist, je Person; das letzte ist ein Bild */
const KOPIERT = {
  umsteiger: ['Musterweg 7, 12345 Musterstadt', 'Kundennummer 0815', 'https://de.wikipedia.org/wiki/Linux'], mac: ['#7a5cff', 'Angebot für das Café am Markt', 'Schrift: Onest, 17 Punkt'],
  kinder: ['Ein Vulkan ist ein Berg, der Feuer spuckt.', 'tree = Baum', 'Mia war hier!'], teens: ['Skatepark, 16 Uhr', 'https://de.wikipedia.org/wiki/Skateboard', 'Halb vier, der Asphalt noch warm,'],
  studis: ['Raum B 204, 14:15 Uhr', 'https://de.wikipedia.org/wiki/Vergessenskurve', 'Vielen Dank für die schnelle Antwort! Viele Grüße, Sofie'], spieler: ['GG, gut gespielt!', 'arena.example:28801', 'Wer zuletzt kommt, heilt.'],
  nerds: ['docker compose up -d', 'rsync -a ~/Projekte /mnt/sicherung/', 'git log --oneline --graph'], buero: ['Angebot Nr. 2027-014', 'Mit freundlichen Grüßen\nKarim', '3.048 €'], barrierefrei: ['Eingang mit Rampe im Hof', 'Dienstag, 18 Uhr', 'Viele Grüße, Samira'], durchblicker: ['Wechsle den Weg!', 'https://de.wikipedia.org/wiki/Deepfake', 'Ich rufe dich gleich selbst zurück.'], senioren: ['180 Grad, 50 Minuten', '1 kg Äpfel, 250 g Mehl', 'Liebe Grüße, deine Inge'], jedermann: ['180 Grad, 40 Minuten', 'https://de.wikipedia.org/wiki/Lasagne', 'Bis morgen, Lena']
};
const ORTE = [['Schreibtisch', 'monitor', '#17a2a8'], ['Dokumente', 'blatt', '#3b7ff0'], ['Downloads', 'runterladen', '#2f9e62'], ['Bilder', 'bild', '#e0559a'], ['Musik', 'note', '#f0872c'], ['Videos', 'film', '#8a5cf0']];
const istBild = v => typeof v === 'string' && v.startsWith('bg/');
const istOrdner = v => v && typeof v === 'object';
const sortiert = o => Object.keys(o).sort((a, b) => istOrdner(o[b]) - istOrdner(o[a]) || a.localeCompare(b, 'de', { numeric: true }));
const zahl = n => n === 1 ? '1 Element' : `${n} Elemente`;

/* Zeichenregen: läuft nur, solange er zu sehen ist, und steht still, wenn jemand weniger Bewegung wünscht */
const blatt_ = new Image(); blatt_.src = 'bg/zeichen.webp';
const getoent = f => { const c = document.createElement('canvas'); c.width = blatt_.width; c.height = 20; const x = c.getContext('2d'); x.drawImage(blatt_, 0, 0); x.globalCompositeOperation = 'source-in'; x.fillStyle = f; x.fillRect(0, 0, c.width, 20); return c; };
window.OFARegen = function (c, g = 16) {
  let w = 0, h = 0, y = [], v = [], bild = 0, zuletzt = 0, aus = false, da = true, gruen, hell; const x = c.getContext('2d'), ruhe = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const io = new IntersectionObserver(e => da = e.at(-1).isIntersecting); io.observe(c);
  const mass = () => { const a = c.clientWidth, b = c.clientHeight; if (a === w && b === h || !a) return; w = c.width = a; h = c.height = b; const n = Math.ceil(w / g); y = Array.from({ length: n }, () => Math.random() * -h / g); v = y.map(() => .45 + Math.random() * .55); };
  const zeichen = (q, i, z) => x.drawImage(q, (Math.random() * 40 | 0) * 20, 0, 20, 20, i * g, z * g, g, g);
  const schritt = () => { mass(); if (!w) return; x.globalCompositeOperation = 'destination-out'; x.fillStyle = 'rgba(0,0,0,.075)'; x.fillRect(0, 0, w, h); x.globalCompositeOperation = 'source-over';
    y.forEach((z, i) => { const a = Math.floor(z), n = Math.floor(z + v[i]); if (n > a) { x.clearRect(i * g, a * g, g, g); zeichen(gruen, i, a); zeichen(hell, i, n); } y[i] = z + v[i]; if (n * g > h && Math.random() > .96) y[i] = -4; }); };
  const lauf = t => { if (aus) return; bild = requestAnimationFrame(lauf); if (!da || t - zuletzt < 55) return; zuletzt = t; schritt(); };
  const los = () => { if (aus) return; gruen = getoent('#2ee56b'); hell = getoent('#e2ffeb'); for (let i = 0; i < (ruhe ? 90 : 40); i++) schritt(); if (!ruhe) bild = requestAnimationFrame(lauf); };
  blatt_.complete && blatt_.width ? requestAnimationFrame(los) : blatt_.addEventListener('load', los, { once: true });
  return () => { aus = true; cancelAnimationFrame(bild); io.disconnect(); };
};

window.OFADesk = function (wurzel, beiSkin) {
  const dk = document.createElement('div'); dk.className = 'dk'; wurzel.append(dk);
  let W = 1280, H = 760, mass = 1, eng = false, skin, s, profil, P, fs, fenster = [], startAuf = false, gekonnt = false, spiel = false, zMax = 10, eigen = false, setup = '', wink = false, flaeche = 1, post = [], wartet = [], uhren = [], plan = null, kl = null, ablage = [], letztes = null, anp = {}, gestellt = {}, aufgaben = [], timer = { ganz: 300, rest: 300, an: 0 }, ki = null, spielVor = null, spielWin = null;
  const $ = q => dk.querySelector(q);
  const el = (h, k) => { const d = document.createElement('div'); d.className = k || ''; d.innerHTML = h; return d; };

  /* ---- Dateisystem, von „Dateien“ und Terminal gemeinsam benutzt */
  const hol = p => p.reduce((o, n) => istOrdner(o) && Object.hasOwn(o, n) ? o[n] : undefined, fs);
  const frisch = () => { fenster.forEach(f => f.neu && f.neu()); symbole(); };
  const freierName = (o, n) => { const [a, b] = n.includes('.') ? [n.slice(0, n.lastIndexOf('.')), n.slice(n.lastIndexOf('.'))] : [n, '']; let i = 1, x = n; while (Object.hasOwn(o, x)) x = `${a} ${++i}${b}`; return x; };
  const oeffne = (p) => { const v = hol(p), n = p.at(-1); if (istOrdner(v)) return starte('dateien', p); if (istBild(v)) return fensterBild(n, v); const a = art(n);
    if (['text', 'code', 'dokument'].includes(a)) return fensterText(p); hinweis(n, a === 'tabelle' ? 'calc' : a === 'pdf' ? 'firefox' : a === 'film' || a === 'musik' ? 'vlc' : 'dateien', 'Diese Datei ist hier nur ein Platzhalter. In Rastona öffnet sie das passende Programm.'); };

  /* ---- Maße */
  const volleFlaeche = () => { const a = s.abstand, h = s.hoehe, l = s.oben ? 28 : 0; const g = s.schwebend && !s.inhalt ? a : 0;
    return s.seite === 'links' ? { x: a + h + g, y: g, w: W - a - h - 2 * g, h: H - 2 * g } : { x: g, y: l + g + (s.seite === 'oben' ? h + (s.schwebend ? a + 6 : 0) : 0), w: W - 2 * g, h: H - l - h - a * (s.schwebend ? 1 : 0) - (s.schwebend ? 6 : 0) - 2 * g }; };
  const bereich = () => { const b = volleFlaeche(), l = streif('links'), r = streif('rechts'); return { ...b, x: b.x + l, w: b.w - l - r }; };
  function messe() {
    const r = wurzel.getBoundingClientRect(), w = wurzel.clientWidth, h = wurzel.clientHeight; if (!w) return;
    const warEng = eng; W = w >= 900 ? Math.max(w, 1240) : w >= 620 ? 960 : 460; mass = w / W; H = h / mass; eng = W < 700;
    dk.style.width = W + 'px'; dk.style.height = H + 'px'; dk.style.transform = `scale(${mass})`; dk.classList.toggle('eng', eng);
    if (skin) { if (warEng !== eng) { if (setup) setzeSetup(setup, true); else fenster.forEach(f => { if (eng) f.platz = 'oben'; }); } leiste(); const b = bereich(); wiT.forEach(legeWi); fenster.forEach(f => { f.y = Math.max(b.y, Math.min(f.y, b.y + b.h - f.h)); lege(f); if (!f.platz) { f.y = Math.max(b.y, Math.min(f.y, b.y + b.h - f.h)); lege(f); } }); if (startAuf) startmenue(); }
  }

  /* ---- Fenster */
  function neuesFenster(app, w, h, opt = {}) {
    const f = { app, el: el('', 'fe'), w, h, id: ++nr, platz: opt.platz || (eng && w > 420 ? 'oben' : ''), klein: false, fl: flaeche };
    const b = bereich(), n = fenster.length; f.w = Math.min(w, b.w - 16); f.h = Math.min(h, b.h - 16);
    if (opt.ecke) { opt.x = b.x + b.w - f.w - 26 - (n % 4) * 14; opt.y = b.y + b.h - f.h - 22 - (n % 4) * 14; }
    f.x = opt.x ?? b.x + Math.max(8, Math.min((b.w - f.w) * (app === 'dateien' ? .36 : .5) + (n % 4) * 34 - 20, b.w - f.w - 8)); f.y = opt.y ?? b.y + Math.max(8, Math.min((b.h - f.h) / 2.4 + (n % 4) * 30 - 30, b.h - f.h - 8));
    f.el.setAttribute('role', 'dialog'); f.el.setAttribute('aria-label', APPS[app][0]);
    f.el.addEventListener('pointerdown', () => vorn(f), true);
    f.griff = el('', 'griff'); f.el.append(f.griff); dk.append(f.el); fenster.push(f); ziehen(f); vorn(f); lege(f); return f;
  }
  const plaetze = { Q: [0, 0, .5, .5], W: [.5, 0, .5, .5], A: [0, .5, .5, .5], S: [.5, .5, .5, .5], links: [0, 0, .5, 1], rechts: [.5, 0, .5, 1], oben: [0, 0, 1, 1], hoch: [0, 0, 1, .5], tief: [0, .5, 1, .5] };
  const rechteck = p => { const b = bereich(), q = plaetze[p]; return { x: b.x + b.w * q[0], y: b.y + b.h * q[1], w: b.w * q[2], h: b.h * q[3] }; };
  function lege(f) {
    const r = f.platz ? rechteck(f.platz) : f; if (!f.platz) { const b = bereich(); f.w = Math.min(f.w, Math.max(300, b.w - 8)); f.h = Math.min(f.h, Math.max(200, b.h - 8)); f.x = Math.min(Math.max(f.x, b.x - f.w + 90), b.x + b.w - 90); f.y = Math.min(Math.max(f.y, b.y), b.y + b.h - 50); }
    Object.assign(f.el.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px', display: f.klein || f.fl !== flaeche ? 'none' : '' }); f.el.classList.toggle('max', f.platz === 'oben');
  }
  const aktiv = () => fenster.filter(f => !f.klein && f.fl === flaeche).sort((a, b) => b.z - a.z)[0];
  function vorn(f) { if (startAuf) startZu(); f.klein = false; f.fl = flaeche; f.z = ++zMax; f.el.style.zIndex = f.z; f.el.style.display = ''; malVorn(); }
  function malVorn() { const a = aktiv(); fenster.forEach(f => f.el.classList.toggle('vorn', f === a)); leisteStand(); }
  function schliesse(f) { f.ende && f.ende(); f.el.remove(); fenster = fenster.filter(x => x !== f); malVorn(); }
  function schieb(p, f = aktiv()) { if (!f) return melde('Öffne zuerst ein Fenster.'); if (p === 'unten') { if (f.platz) f.platz = ''; else f.klein = true; } else f.platz = p; if (!f.klein) vorn(f); lege(f); malVorn(); }
  function ziehen(f) {
    const los = (e, tu, ende) => { const x0 = e.clientX, y0 = e.clientY; const m = ev => tu((ev.clientX - x0) / mass, (ev.clientY - y0) / mass, ev), u = () => { removeEventListener('pointermove', m); removeEventListener('pointerup', u); removeEventListener('pointercancel', u); f.el.classList.remove('zieht'); ende && ende(); }; addEventListener('pointermove', m); addEventListener('pointerup', u); addEventListener('pointercancel', u); };
    f.griff.addEventListener('pointerdown', e => { e.preventDefault(); if (f.platz) { Object.assign(f, rechteck(f.platz)); f.platz = ''; } const w = f.w, h = f.h; f.el.classList.add('zieht'); los(e, (dx, dy) => { f.w = Math.max(320, w + dx); f.h = Math.max(220, h + dy); lege(f); }); });
    f.el.addEventListener('pointerdown', e => {
      if (e.button || !e.target.closest('.kopf') || e.target.closest('button,input')) return;
      let x = f.x, y = f.y, ziel = '', bewegt = false; const v = el('', 'vors');
      const r0 = dk.getBoundingClientRect(), px = (e.clientX - r0.left) / mass, py = (e.clientY - r0.top) / mass;
      los(e, (dx, dy, ev) => {
        if (!bewegt && Math.hypot(dx, dy) < 5) return;
        if (!bewegt) { bewegt = true; f.el.classList.add('zieht'); if (f.platz) { const r = rechteck(f.platz); x = px - f.w * (px - r.x) / r.w; y = py - 20; f.platz = ''; } }
        f.x = x + dx; f.y = y + dy; lege(f);
        const r = dk.getBoundingClientRect(), mx = (ev.clientX - r.left) / mass, my = (ev.clientY - r.top) / mass, b = bereich(), li = mx < b.x + 18, re = mx > b.x + b.w - 18, ob = my < b.y + 14, un = my > b.y + b.h - 60;
        ziel = li ? (ob || my < b.y + b.h * .2 ? 'Q' : un ? 'A' : 'links') : re ? (ob || my < b.y + b.h * .2 ? 'W' : un ? 'S' : 'rechts') : ob ? 'oben' : '';
        if (ziel) { const q = rechteck(ziel); Object.assign(v.style, { left: q.x + 'px', top: q.y + 'px', width: q.w + 'px', height: q.h + 'px' }); dk.append(v); } else v.remove();
      }, () => { v.remove(); if (ziel) { f.platz = ziel; lege(f); } });
    });
    f.el.addEventListener('dblclick', e => { if (e.target.closest('.kopf') && !e.target.closest('button')) { f.platz = f.platz === 'oben' ? '' : 'oben'; lege(f); } });
  }
  const knoepfe = () => s.ampel ? '' : `<button class="kb" data-f="klein" aria-label="Verkleinern">${ic('klein')}</button><button class="kb" data-f="gross" aria-label="Ganz groß">${ic('gross')}</button><button class="kb x" data-f="zu" aria-label="Schließen">${ic('zu')}</button>`;
  const ampel = () => s.ampel ? `<div class="amp"><button data-f="zu" aria-label="Schließen">${ic('zu')}</button><button data-f="klein" aria-label="Verkleinern">${ic('minus')}</button><button data-f="gross" aria-label="Ganz groß">${ic('plus')}</button></div>` : '';
  dk.addEventListener('click', e => { const b = e.target.closest('[data-f]'); if (!b) return; const f = fenster.find(f => f.el.contains(b)); if (!f) return; const t = b.dataset.f; if (t === 'zu') schliesse(f); else if (t === 'klein') { f.klein = true; lege(f); malVorn(); } else { f.platz = f.platz === 'oben' ? '' : 'oben'; lege(f); } });
  const inhalt = (f, h) => { f.el.innerHTML = h; f.el.append(f.griff); };
  const teiler = n => `<button class="kb tl${n === 2 ? ' an' : ''}" data-t="2" aria-label="Halbieren" title="Halbieren">${ic('geteilt')}</button><button class="kb tl${n === 4 ? ' an' : ''}" data-t="4" aria-label="Vierteln" title="Vierteln">${ic('gitter4')}</button>`;
  Z.wolke = '<path d="M7 18.500a4 4 0 01-.500-8 5.500 5.500 0 0110.700-1.200A4.600 4.600 0 0117 18.500z"/>'; Z.sonne = '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600l1.400 1.400M17 17l1.400 1.400M5.600 18.400L7 17M17 7l1.400-1.400"/>'; Z.haken = '<path d="M5 12.500l4.500 4.500L19 7.500"/>'; Z.ki = '<path d="M10.500 4l1.700 4.800 4.800 1.700-4.800 1.700-1.700 4.800-1.700-4.800L4 10.500l4.800-1.700zM17.500 14.500l.9 2.100 2.100.9-2.100.9-.9 2.100-.9-2.100-2.100-.9 2.100-.9z"/>'; Z.glocke = '<path d="M6 17h12c-1.500-1.500-2-3.500-2-6a4 4 0 00-8 0c0 2.500-.5 4.500-2 6zM10.500 20h3M12 5V4"/>'; Z.gitter4 = '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M12 5v14M3 12h18"/>';

  /* ---- Dateien */
  function dateien(pfad, platz) {
    const f = neuesFenster('dateien', 900, 590, { platz }); const feld = p => ({ p, vor: [], nach: [], such: '', wahl: '' });
    let reiter = [{ felder: [feld(pfad)], an: 0 }], r = 0, tipp = false, liste = false, blick = true, ab = false;
    const F = () => reiter[r].felder[reiter[r].an];
    const name = p => p === null ? 'Start' : p.length ? p.at(-1) : 'Persönlicher Ordner';
    const zeichen = p => p === null ? 'heim' : (ORTE.find(o => p.length === 1 && o[0] === p[0]) || [, p.length ? 'ordner' : 'person'])[1];
    const farbe = p => (ORTE.find(o => p.length === 1 && o[0] === p[0]) || [, , s.v.fo])[2];
    const geh = (p, x = F()) => { x.nach = []; x.vor.push(x.p); x.p = p; x.such = ''; x.wahl = ''; mal(); };
    const ordne = (o, x) => { const l = sortiert(o).filter(n => n.toLowerCase().includes(x.such.toLowerCase())); return ab ? l.reverse() : l; };
    const bildchen = (o, p, n) => istOrdner(o[n]) ? ordnerbild(p.length ? s.v.fo : farbe([n]), p.length ? '' : (ORTE.find(q => q[0] === n) || [, ''])[1]) : istBild(o[n]) ? `<img src="${o[n]}" alt="">` : blattbild(n);
    const artnamen = (o, n) => istOrdner(o[n]) ? zahl(Object.keys(o[n]).length) : istBild(o[n]) ? 'Bild' : ARTEN[art(n)][2];
    function vorschau(x) {
      const o = hol(x.p), n = x.wahl && Object.hasOwn(o, x.wahl) ? x.wahl : '', v = n ? o[n] : o, wort = typeof v === 'string' && !istBild(v) && v;
      return `<div class="vb"><div class="vg">${n ? bildchen(o, x.p, n) : ordnerbild(farbe(x.p), '')}</div><b>${esc(n || name(x.p))}</b>${wort ? `<pre>${esc(wort.slice(0, 260))}</pre>` : `<dl><dt>Art</dt><dd>${istOrdner(v) ? 'Ordner' : artnamen(o, n)}</dd>${istOrdner(v) ? `<dt>Inhalt</dt><dd>${zahl(Object.keys(v).length)}</dd>` : ''}<dt>Ort</dt><dd>${esc(n ? name(x.p) : x.p.length > 1 ? x.p.at(-2) : 'Persönlicher Ordner')}</dd></dl>`}</div>`;
    }
    function koerper(x, i) {
      const viele = reiter[r].felder.length > 1, an = i === reiter[r].an;
      if (x.p === null) return `<div class="ka${an ? ' an' : ''}" data-i="${i}"><div class="ro"><h4>${gruss()}, ${P.name}!</h4><p class="sub">Womit möchtest du weitermachen?</p><div class="krt">${ORTE.map(o => { const n = Object.keys(fs[o[0]] || {}).length; return `<button data-geh="${o[0]}" style="--c:${o[2]}">${ordnerbild(o[2], o[1])}${o[0]}<small>${n ? zahl(n) : 'Leer'}</small></button>`; }).join('')}</div>${viele ? '' : `<h5>Laufwerke</h5><div class="lw"><i>${ic('platte')}</i><div>Dieser Rechner<span class="bal"></span><small>63,2 GB von 271 GB frei</small></div></div>`}</div></div>`;
      const o = hol(x.p); if (!istOrdner(o)) { x.p = []; return koerper(x, i); }
      const alle = ordne(o, x);
      const bild = n => bildchen(o, x.p, n), artname = n => artnamen(o, n);
      return `<div class="ka${an ? ' an' : ''}" data-i="${i}">${viele ? `<div class="wzo"><b>${esc(name(x.p))}</b></div>` : ''}<div class="ro"><div class="${liste ? 'li' : 'ga'}">${alle.map(n => `<button data-n="${esc(n)}" class="${n === x.wahl ? 'an' : ''}">${bild(n)}<span>${esc(n).replace(/\.(?=[^.]*$)/, '<wbr>.')}</span>${liste ? `<small>${artname(n)}</small>` : ''}</button>`).join('')}</div>${alle.length ? '' : `<p class="leer">${x.such ? 'Nichts gefunden' : 'Dieser Ordner ist leer'}</p>`}</div></div>`;
    }
    const pfadtext = p => p === null ? '~' : '~' + p.map(x => '/' + x).join('');
    function mal() {
      F().p !== null && !istOrdner(hol(F().p)) && (F().p = []); if (F().p !== null && F().wahl && !Object.hasOwn(hol(F().p), F().wahl)) F().wahl = '';
      const x = F(), n = reiter[r].felder.length, scroll = f.el.querySelector('.sl')?.scrollTop;
      inhalt(f, `<div class="kopf">${ampel()}<div class="rei">${reiter.map((t, i) => `<div class="rt${i === r ? ' an' : ''}" data-r="${i}">${ic(zeichen(t.felder[t.an].p))}<span>${esc(name(t.felder[t.an].p))}</span><button data-rz="${i}" aria-label="Reiter schließen">${ic('zu')}</button></div>`).join('')}</div><button class="kb" data-rn aria-label="Neuer Reiter">${ic('plus')}</button><div class="luft"></div>${teiler(n)}${knoepfe()}</div>
<div class="wz"><button class="kb" data-w="z" aria-label="Zurück" ${x.vor.length ? '' : 'disabled'}>${ic('links')}</button><button class="kb" data-w="v" aria-label="Vor" ${x.nach.length ? '' : 'disabled'}>${ic('rechts')}</button><button class="kb" data-w="h" aria-label="Eine Ebene höher" ${x.p === null ? 'disabled' : ''}>${ic('aufwaerts')}</button>
<div class="adr">${ic(zeichen(x.p))}${tipp ? `<input value="${esc(pfadtext(x.p))}" aria-label="Pfad eingeben" spellcheck="false">` : x.p === null ? '<span>Start</span>' : `<button data-kr="0">Persönlicher Ordner</button>${x.p.map((k, i) => `›<button data-kr="${i + 1}">${esc(k)}</button>`).join('')}`}</div>
<div class="um" role="group" aria-label="Adresse"><button data-um="0" class="${tipp ? '' : 'an'}">Ordner</button><button data-um="1" class="${tipp ? 'an' : ''}">Pfad</button></div><label class="suf">${ic('lupe')}<input placeholder="Suchen" value="${esc(x.such)}" aria-label="In diesem Ordner suchen"></label></div>
${x.p === null || !istOrdner(hol(x.p)) ? '' : `<div class="zw"><button class="neu" data-neu>${ic('plus')}Neu</button><span class="luft"></span><button class="so" data-so>${ic('sortieren')}<span>${ab ? 'Z bis A' : 'A bis Z'}</span></button><button class="kb${liste ? '' : ' an'}" data-an="0" aria-label="Kacheln">${ic('kacheln')}</button><button class="kb${liste ? ' an' : ''}" data-an="1" aria-label="Liste">${ic('liste')}</button><button class="kb bl${blick ? ' an' : ''}" data-bl aria-label="Vorschau">${ic('seitenblick')}</button></div>`}
<div class="leib"><div class="sl">${[['Start', 'heim', s.v.fa, null], ['Persönlicher Ordner', 'person', '#64748b', []], ...ORTE.map(o => [...o, [o[0]]]), ...(fs.Projekte ? [['Projekte', 'stern', '#e9b320', ['Projekte']]] : [])].map(o => `<button data-sl='${esc(JSON.stringify(o[3]))}' class="${JSON.stringify(o[3]) === JSON.stringify(x.p) ? 'an' : ''}" style="--c:${o[2]}" title="${o[0]}"><i>${ic(o[1])}</i><span>${o[0]}</span></button>`).join('')}<p>Laufwerke</p><button data-sl="[]" style="--c:#64748b" title="Dieser Rechner"><i>${ic('platte')}</i><span style="flex:1;padding-right:10px">Dieser Rechner<b class="bal" style="margin-top:4px"></b></span></button></div><div class="fel ${n === 1 ? 'e' : n === 2 ? 'z' : 'v'}">${reiter[r].felder.map(koerper).join('')}</div>${blick && n === 1 && x.p !== null ? vorschau(x) : ''}</div>${x.p === null ? '' : `<div class="fu">${x.wahl ? esc(x.wahl) + ', ' + artnamen(hol(x.p), x.wahl) : zahl(ordne(hol(x.p), x).length)}</div>`}`);
      if (scroll) f.el.querySelector('.sl').scrollTop = scroll;
    }
    const grenze = matchMedia('(pointer:coarse)');
    f.el.addEventListener('click', e => {
      const t = q => e.target.closest(q), k = t('.ka'); let b;
      if (k && +k.dataset.i !== reiter[r].an) { reiter[r].an = +k.dataset.i; if (!t('button')) return mal(); }
      const x = F();
      if (b = t('[data-rz]')) { reiter.splice(+b.dataset.rz, 1); if (!reiter.length) return schliesse(f); r = Math.min(r, reiter.length - 1); mal(); }
      else if (b = t('[data-r]')) { r = +b.dataset.r; mal(); }
      else if (t('[data-rn]')) { reiter.push({ felder: [feld(null)], an: 0 }); r = reiter.length - 1; mal(); }
      else if (b = t('[data-t]')) { const n = +b.dataset.t, q = reiter[r]; if (q.felder.length === n) { q.felder = [q.felder[q.an]]; q.an = 0; } else { const extra = [['Dokumente'], ['Downloads'], ['Bilder'], null]; while (q.felder.length < n) q.felder.push(feld(extra[q.felder.length - 1])); q.felder.length = n; q.an = Math.min(q.an, n - 1); } mal(); }
      else if (b = t('[data-geh]')) geh([b.dataset.geh]);
      else if (b = t('[data-sl]')) geh(JSON.parse(b.dataset.sl));
      else if (b = t('[data-kr]')) geh(x.p.slice(0, +b.dataset.kr));
      else if (b = t('[data-um]')) { tipp = b.dataset.um === '1'; mal(); if (tipp) f.el.querySelector('.adr input').select(); }
      else if (b = t('[data-an]')) { liste = b.dataset.an === '1'; mal(); }
      else if (b = t('[data-w]')) { const w = b.dataset.w; if (w === 'h') geh(x.p.length ? x.p.slice(0, -1) : null); else { const [a, c] = w === 'z' ? [x.vor, x.nach] : [x.nach, x.vor]; c.push(x.p); x.p = a.pop(); x.wahl = ''; mal(); } }
      else if (t('[data-bl]')) { blick = !blick; mal(); }
      else if (t('[data-so]')) { ab = !ab; mal(); }
      else if (t('[data-neu]')) { const o = hol(x.p), n = freierName(o, 'Neuer Ordner'); o[n] = {}; x.wahl = n; frisch(); }
      else if (b = t('[data-n]')) { const n = b.dataset.n, p = [...x.p, n]; if (x.wahl === n && Date.now() - (x.wann || 0) < 600 || grenze.matches || e.detail === 0) { x.wahl = ''; istOrdner(hol(p)) ? geh(p) : oeffne(p); } else { x.wahl = n; x.wann = Date.now(); mal(); } }
    });
    f.el.addEventListener('input', e => { if (!e.target.closest('.suf')) return; const x = F(); if (x.p === null) x.p = []; x.such = e.target.value; mal(); const i = f.el.querySelector('.suf input'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); });
    f.el.addEventListener('keydown', e => { if (e.key !== 'Enter' || !e.target.closest('.adr')) return; const p = pfade(e.target.value, []); if (istOrdner(hol(p))) geh(p); else if (hol(p) !== undefined) oeffne(p); else melde('Diesen Ordner gibt es hier nicht.'); });
    f.neu = () => { const a = dk.ownerDocument.activeElement; if (!f.el.contains(a) || a.tagName !== 'INPUT') mal(); }; f.geh = p => geh(p); mal(); return f;
  }
  const pfade = (t, von) => { const heim = /^(~|\/home\/[^/]+)(?=\/|$)/; let p = heim.test(t) || t.startsWith('/') ? [] : [...von]; for (const x of t.replace(heim, '').split('/')) { if (!x || x === '.') continue; x === '..' ? p.pop() : p.push(x); } return p; };

  /* ---- Terminal */
  function terminal(pfad, platz, tippe) {
    const f = neuesFenster('terminal', 640, 380, { platz, ecke: 1 }), nutzer = P.name.toLowerCase(); let reiter = [], r = 0;
    const HILFE = 'Zum Ausprobieren:\n  ls            zeigt, was im Ordner liegt\n  cd Dokumente  wechselt in den Ordner, cd .. zurück\n  cat DATEI     zeigt eine Datei\n  mkdir NAME    legt einen Ordner an (schau in „Dateien“!)\n  touch NAME    legt eine Datei an\n  rm NAME       entfernt eine Datei\n  tree, pwd, date, whoami, echo, history, clear\n  open NAME     öffnet Datei oder Ordner\n  cmatrix       lässt es regnen, ein Klick hört auf\nTab ergänzt Namen, ↑ holt frühere Befehle zurück.';
    const blatt = p => {
      const b = { p: p || [], el: el('', 'sh'), alt: [], i: 0, host: 'rastona' }; b.titel = 'Terminal';
      const ort = () => '~' + b.p.map(x => '/' + x).join(''), pr = () => `${nutzer}@${b.host}:${ort()}$ `;
      const aus = h => { const d = el(h); b.zeile.before(d); }; const sag = (t, k) => aus(k ? `<span class="${k}">${esc(t)}</span>` : esc(t));
      const teile = t => (t.match(/"[^"]*"|'[^']*'|\S+/g) || []).map(x => x.replace(/^(["'])(.*)\1$/, '$2'));
      const lauf = zeile => {
        const [c, ...a] = teile(zeile); const ziel = a.filter(x => !x.startsWith('-')), n = ziel.join(' '), p = pfade(n, b.p), v = hol(p); const fehl = t => { sag(t, 'fe1'); return false; };
        const fehlt = () => fehl(`${c}: ${n}: Datei oder Verzeichnis nicht gefunden`);
        const zeigname = x => /\s/.test(x) ? `'${x}'` : x;
        switch (c) {
          case undefined: return true;
          case 'help': case 'hilfe': sag(HILFE); return true;
          case 'ls': case 'll': case 'dir': { const o = n ? v : hol(b.p); if (o === undefined) return fehlt(); if (!istOrdner(o)) { sag(n); return true; } aus(sortiert(o).map(x => istOrdner(o[x]) ? `<span class="or">${esc(zeigname(x))}</span>` : esc(zeigname(x))).join(c === 'll' || a.includes('-l') || a.includes('-la') ? '\n' : '   ')); return true; }
          case 'cd': { if (!n) { b.p = []; return true; } if (v === undefined) return fehl(`bash: cd: ${n}: Datei oder Verzeichnis nicht gefunden`); if (!istOrdner(v)) return fehl(`bash: cd: ${n}: Ist kein Verzeichnis`); b.p = p; return true; }
          case 'cat': case 'less': case 'more': if (!n) return fehl(`${c}: Welche Datei?`); if (v === undefined) return fehlt(); if (istOrdner(v)) return fehl(`${c}: ${n}: Ist ein Verzeichnis`); sag(istBild(v) ? '(Ein Bild. Mit „open“ siehst du es.)' : v || '(Platzhalter ohne Text)'); return true;
          case 'pwd': sag('/home/' + nutzer + b.p.map(x => '/' + x).join('')); return true;
          case 'whoami': sag(nutzer); return true;
          case 'hostname': sag(b.host); return true;
          case 'uname': sag('Linux'); return true;
          case 'date': sag(new Date().toLocaleString('de-DE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) + ' Uhr'); return true;
          case 'echo': sag(a.join(' ')); return true;
          case 'history': sag(b.alt.map((x, i) => `${String(i + 1).padStart(4)}  ${x}`).join('\n')); return true;
          case 'clear': b.el.replaceChildren(b.zeile); return true;
          case 'mkdir': case 'touch': { if (!n) return fehl(`${c}: Welcher Name?`); const o = hol(p.slice(0, -1)); if (!istOrdner(o) || !p.length) return fehlt(); if (v !== undefined) return c === 'touch' || fehl(`mkdir: ${n}: Existiert bereits`); o[p.at(-1)] = c === 'mkdir' ? {} : ''; frisch(); return true; }
          case 'rm': case 'rmdir': { if (!n) return fehl(`${c}: Was soll weg?`); if (v === undefined) return fehlt(); if (istOrdner(v) && Object.keys(v).length && !a.some(x => /^-\w*r/.test(x))) return fehl(`${c}: ${n}: Ordner ist nicht leer`); if (!p.length) return fehl('Nein, das machen wir lieber nicht.'); delete hol(p.slice(0, -1))[p.at(-1)]; while (hol(b.p) === undefined) b.p.pop(); frisch(); return true; }
          case 'tree': { const o = []; const t = (x, v) => sortiert(x).forEach((k, i, l) => { const e = i === l.length - 1; o.push(v + (e ? '└── ' : '├── ') + k); istOrdner(x[k]) && t(x[k], v + (e ? '    ' : '│   ')); }); sag('.'); t(hol(p), ''); sag(o.join('\n')); return true; }
          case 'open': case 'xdg-open': case 'mousepad': if (v === undefined) return fehlt(); oeffne(p); return true;
          case 'ssh': sag('In Rastona wärst du jetzt auf deinem Server. Dieser Nachbau baut keine Verbindungen auf.'); return true;
          case 'cmatrix': case 'matrix': { const c = document.createElement('canvas'), d = el('', 'mx'), kante = b.el.parentElement; d.append(c); b.el.append(d); b.el.classList.add('voll'); const halt = window.OFARegen(c), zu = () => { halt(); d.remove(); b.el.classList.remove('voll'); b.mx = null; b.in.focus({ preventScroll: true }); }; b.mx = zu; d.addEventListener('click', e => { e.stopPropagation(); zu(); }); return true; }
          case 'exit': schluss(b); return true;
          case 'sudo': sag('Hier gibt es nichts zu verwalten. Schön, dass du fragst.'); return true;
          default: return fehl(`${c}: Befehl nicht gefunden. „help“ zeigt, was hier geht.`);
        }
      };
      b.tu = z => { aus(`<span class="pr">${esc(pr())}</span>${esc(z)}`); if (z.trim()) b.alt.push(z); b.i = b.alt.length; z.split(';').forEach(y => y.split('&&').every(x => lauf(x.trim()))); prmal(); };
      b.zeile = el('<span class="pr"></span><input autocapitalize="off" autocomplete="off" spellcheck="false" aria-label="Befehl eingeben">', 'ein'); b.el.append(b.zeile); b.in = b.zeile.lastChild;
      const prmal = () => { b.zeile.firstChild.textContent = pr(); requestAnimationFrame(() => b.el.scrollTop = 1e6); }; prmal();
      b.in.addEventListener('keydown', e => { e.stopPropagation(); if (b.mx) { e.preventDefault(); return b.mx(); }
        if (e.key === 'Enter') { const z = b.in.value; b.in.value = ''; b.tu(z); }
        else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); b.i = Math.max(0, Math.min(b.alt.length, b.i + (e.key === 'ArrowUp' ? -1 : 1))); b.in.value = b.alt[b.i] || ''; }
        else if (e.key === 'Tab' && !e.shiftKey && b.in.value.trim()) { e.preventDefault(); const m = b.in.value.match(/^(.*?)(\S*)$/), i = m[2].lastIndexOf('/') + 1, o = hol(pfade(m[2].slice(0, i), b.p)), x = istOrdner(o) ? sortiert(o).filter(k => k.toLowerCase().startsWith(m[2].slice(i).toLowerCase())) : [];
          if (x.length === 1) b.in.value = m[1] + (/\s/.test(x[0]) ? `"${m[2].slice(0, i)}${x[0]}"` : m[2].slice(0, i) + x[0]) + (istOrdner(o[x[0]]) && !/\s/.test(x[0]) ? '/' : ''); else if (x.length > 1) sag(x.join('   ')); }
        else if (e.key === 'c' && e.ctrlKey && !getSelection().toString()) { aus(`<span class="pr">${esc(pr())}</span>${esc(b.in.value)}^C`); b.in.value = ''; }
        else if (e.key === 'l' && e.ctrlKey) { e.preventDefault(); b.el.replaceChildren(b.zeile); }
        else if (e.key === 'Escape') b.in.blur(); });
      b.el.addEventListener('click', () => { const t = reiter[r]; t.an = t.felder.indexOf(b); rahmen(); if (!getSelection().toString()) b.in.focus({ preventScroll: true }); });
      if (!tippe) sag('Tippe „help“ und drück die Eingabetaste.', 'gu'); return b;
    };
    const schluss = b => { const t = reiter[r]; t.felder = t.felder.filter(x => x !== b); t.an = 0; if (t.felder.length) return mal(); reiter.splice(r, 1); r = 0; reiter.length ? mal() : schliesse(f); };
    const rahmen = () => reiter[r].felder.forEach((b, i) => b.el.classList.toggle('an', i === reiter[r].an));
    const mal = fokus => {
      const n = reiter[r].felder.length;
      inhalt(f, `<div class="kopf">${ampel()}<div class="rei">${reiter.map((t, i) => `<div class="rt${i === r ? ' an' : ''}" data-r="${i}">${ic('terminal')}<span>${t.felder[0]?.titel || 'Terminal'}</span><button data-rz="${i}" aria-label="Reiter schließen">${ic('zu')}</button></div>`).join('')}</div><button class="kb" data-rn aria-label="Neuer Reiter">${ic('plus')}</button><div class="luft"></div>${teiler(n)}${knoepfe()}</div><div class="srv">${(P.server || []).map(x => `<button data-srv="${x}">${x}</button> `).join('')}<button data-srv="">+ Server eintragen</button></div>`);
      const t = el('', 'fel te ' + (n === 1 ? 'e' : n === 2 ? 'z' : 'v')); t.append(...reiter[r].felder.map(b => b.el)); f.griff.before(t); rahmen(); reiter[r].felder.forEach(b => b.el.scrollTop = 1e6);
      if (fokus) reiter[r].felder[reiter[r].an].in.focus({ preventScroll: true });
    };
    f.el.addEventListener('click', e => { const t = q => e.target.closest(q); let b;
      if (b = t('[data-rz]')) { reiter.splice(+b.dataset.rz, 1); r = 0; reiter.length ? mal() : schliesse(f); }
      else if (b = t('[data-r]')) { r = +b.dataset.r; mal(1); }
      else if (t('[data-rn]')) { tippe = 0; reiter.push({ felder: [blatt()], an: 0 }); r = reiter.length - 1; mal(1); }
      else if (b = t('[data-t]')) { const n = +b.dataset.t, q = reiter[r]; tippe = 0; if (q.felder.length === n) { q.felder = [q.felder[q.an]]; q.an = 0; } else { while (q.felder.length < n) q.felder.push(blatt()); q.felder.length = n; q.an = Math.min(q.an, n - 1); } mal(1); }
      else if (b = t('[data-srv]')) melde(b.dataset.srv ? `In Rastona öffnet dieser Knopf eine Verbindung zum Server „${b.dataset.srv}“. Hier ist er nur ein Beispiel.` : 'In Rastona trägst du hier einen Server ein und öffnest ihn danach mit einem Klick.'); });
    reiter = [{ felder: [blatt(pfad)], an: 0 }]; mal(); (tippe || []).forEach(z => reiter[0].felder[0].tu(z)); f.fokus = () => reiter[r].felder[reiter[r].an].in.focus({ preventScroll: true }); f.neu2 = () => mal(); return f;
  }

  /* ---- Kleine Fenster */
  const titel = (n, t) => `<div class="kopf">${ampel()}<span class="ti">${esc(n)}</span><div class="luft"></div>${t || ''}${knoepfe()}</div>`;
  function fensterText(p, platz) {
    const f = neuesFenster('editor', 520, 400, { platz }), n = p ? p.at(-1) : 'Ohne Titel.txt'; f.neu2 = () => { const t = f.el.querySelector('textarea').value; mal(t); };
    const mal = t => { inhalt(f, titel(n) + '<textarea class="tx" spellcheck="false" aria-label="Text"></textarea>'); const a = f.el.querySelector('textarea'); a.value = t; a.addEventListener('input', () => { if (p) { const o = hol(p.slice(0, -1)); if (o && Object.hasOwn(o, n)) o[n] = a.value; } }); };
    mal(p ? hol(p) : 'Schreib los …'); return f;
  }
  function fensterBild(n, v, platz) { const f = neuesFenster('fotos', 640, 440, { platz }); (f.neu2 = () => inhalt(f, titel(n) + `<div class="bi" role="img" aria-label="${esc(n)}" style="background-image:url(${v})"></div>`))(); return f; }
  function hinweis(n, app, t) { const f = neuesFenster(app, 400, 300); (f.neu2 = () => inhalt(f, titel(n) + `<div class="no"><img src="sym/${APPS[app][1]}.svg" alt=""><b>${esc(n)}</b><p>${t}</p></div>`))(); return f; }
  function fensterRechner() {
    const f = neuesFenster('rechner', 300, 420); let a = '0', links = null, op = '', neu = true; const T = '7 8 9 ÷ 4 5 6 × 1 2 3 − 0 , = +'.split(' ');
    const rechne = (x, y) => ({ '+': x + y, '−': x - y, '×': x * y, '÷': x / y }[op]);
    const druck = t => { const w = () => parseFloat(a.replace(',', '.'));
      if (/\d/.test(t)) { a = neu ? t : (a + t).slice(0, 12); neu = false; } else if (t === ',') { if (neu) a = '0'; if (!a.includes(',')) a += ','; neu = false; } else if (t === 'C') { a = '0'; links = null; op = ''; neu = true; }
      else { if (op && !neu) { const e = rechne(links, w()); a = Number.isFinite(e) ? String(+e.toPrecision(10)).replace('.', ',') : 'geht nicht'; } links = w() || 0; op = t === '=' ? '' : t; neu = true; } f.el.querySelector('output').textContent = a; };
    (f.neu2 = () => inhalt(f, titel('Rechner', `<button class="kb" data-k="C" aria-label="Löschen">C</button>`) + `<div class="re"><output>${a}</output><div>${T.map(t => `<button data-k="${t}"${t === '=' ? ' class="gl"' : ''}>${t}</button>`).join('')}</div></div>`))();
    f.el.addEventListener('click', e => { const b = e.target.closest('[data-k]'); b && druck(b.dataset.k); }); return f;
  }
  function fensterSkins() {
    const f = neuesFenster('skins', 640, 480);
    (f.neu2 = () => { const y = f.el.querySelector('.sk')?.scrollTop || 0; inhalt(f, titel('Skins') + `<div class="sk">${Object.keys(SK).map(k => `<button data-skin="${k}" class="${k === skin ? 'an' : ''}"><i style="--b:url(bg/${k}.svg)"></i>${k[0].toUpperCase() + k.slice(1)}</button>`).join('')}</div>`); f.el.querySelector('.sk').scrollTop = y; })();
    f.el.addEventListener('click', e => { const b = e.target.closest('[data-skin]'); b && setzeSkin(b.dataset.skin, true); }); return f;
  }
  /* Leichter bedienen: wirkt auf den ganzen Nachbau, bis das Fenster zugeht */
  function fensterHilfe() {
    const alt = fenster.find(f => f.app === 'hilfe'); if (alt) { vorn(alt); lege(alt); return alt; } const f = neuesFenster('hilfe', 760, 620), k = el('', '');
    f.ende = window.RastonaHilfen(k, { dk, melde, name: P.name, starte, schieb: p => schieb(p), zurueck: () => { vorn(f); lege(f); } }); (f.neu2 = () => { inhalt(f, titel('Leichter bedienen')); f.griff.before(k); })(); return f;
  }
  /* Lernweg: dieselben Kostproben wie auf der Seite */
  function fensterKurs(id, platz) {
    id = id || P.kurs || 'computer'; const f = neuesFenster('kurs', 680, 590, { platz }), k = el('', ''); window.RastonaKurs(k, id, { name: () => P.name });
    k.addEventListener('pointerdown', e => { if (e.target.closest('button,input,.kfeld')) vorn(f); });
    (f.neu2 = () => { inhalt(f, titel('Erste Schritte')); f.griff.before(k); })(); return f;
  }
  /* Handy: dieselben drei Wege wie im echten Fenster */
  function fensterHandy(seite = '') {
    const f = neuesFenster('handy', 620, 590, eng ? {} : { x: bereich().x + 130, y: bereich().y + 18 });
    const karte = (z, n, x, k) => `<section><i>${ic(z)}</i><div><b>${n}</b><p>${x}</p>${k}</div></section>`;
    const mal = () => inhalt(f, titel('Handy') + (seite === 'code' ? `<div class="ha"><h4>Lies den Code mit der Kamera deines Handys</h4><div class="qr"><img src="bg/qr.svg" alt="QR-Code, der auf rastona.de führt"><ol><li>Handy ins selbe WLAN wie der Rechner bringen.</li><li>Kamera auf den Code halten und den Link antippen.</li><li>Auf dem Handy Fotos oder Dateien aussuchen.</li></ol></div><p>In Rastona öffnet der Code eine Seite, die nur läuft, solange dieses Fenster offen ist. Hier im Nachbau führt er zu dieser Website.</p><button data-ha="">Zurück</button></div>`
      : `<div class="ha"><h4>Was möchtest du mit deinem Handy machen?</h4>${karte('bild', 'Fotos und Dateien schicken', 'Geht mit jedem Handy und ohne App, in beide Richtungen.', '<button class="gl" data-ha="code">Code zeigen</button>')}${karte('glocke', 'Meldungen vom Handy hier lesen', 'Nachrichten und Anrufe erscheinen auf dem Bildschirm des Rechners.', '<button data-ha="iphone">Ich habe ein iPhone</button><button data-ha="android">Ich habe Android</button>')}${karte('monitor', 'Mit dem Kabel', 'Für viele Fotos auf einmal. Handy anstecken und entsperren.', '')}</div>`));
    f.neu2 = mal; mal();
    f.el.addEventListener('click', e => { const b = e.target.closest('[data-ha]'); if (!b) return; const w = b.dataset.ha;
      if (w === 'iphone') { melde('In Rastona koppelst du dein iPhone hier einmal über Bluetooth. So sieht es danach aus:'); spaeter(1500, () => melden('Mama', 'Nachrichten', 'Bist du schon zu Hause?')); spaeter(4200, () => melden('Jana', 'Telefon', 'Eingehender Anruf', 1)); }
      else if (w === 'android') { melde('Mit der App „KDE Connect“ kommen Meldungen über das WLAN an den Rechner.'); spaeter(1500, () => melden('Tim', 'Nachrichten', 'Hast du kurz Zeit?')); }
      else { seite = w; mal(); } }); return f;
  }
  const spaeter = (ms, tu) => uhren.push(setTimeout(tu, ms));
  function melden(wer, was, text, anruf) {
    if (spiel) return (wartet.push([wer, was, text, anruf]), spielFeld()); let k = $('.post'); if (!k) { k = el('', 'post'); k.setAttribute('role', 'log'); dk.append(k); } const b = bereich(); k.style.bottom = H - b.y - b.h + 14 + 'px';
    const m = el(`<img src="sym/${was === 'Widgets' ? 'kalender' : 'handy'}.svg" alt=""><div><b>${esc(wer)} · ${was}</b><time>${zeit()}</time><button data-po="x" aria-label="Meldung schließen">${ic('zu')}</button><p>${esc(text)}</p>${anruf ? '<button data-po="ja">Annehmen</button><button data-po="nein">Ablehnen</button>' : '<button data-po="x">Löschen</button>'}</div>`, 'mel'); k.prepend(m); while (k.children.length > 3) k.lastChild.remove();
    const weg = setTimeout(() => m.remove(), anruf ? 20000 : 14000);
    m.addEventListener('click', e => { const w = e.target.closest('[data-po]')?.dataset.po; if (!w) return; e.stopPropagation(); if (w === 'x') { clearTimeout(weg); m.remove(); } else { m.querySelector('p').textContent = w === 'ja' ? 'Angenommen. Sprich einfach am Handy weiter.' : 'Abgelehnt.'; m.querySelectorAll('[data-po=ja],[data-po=nein]').forEach(x => x.remove()); setTimeout(() => m.remove(), 3500); } });
  }
  function fensterTabelle(platz) {
    const f = neuesFenster('calc', 620, 400, { platz }), z = [['Regal', 12, 49], ['Lampe', 30, 19], ['Tisch', 6, 120], ['Stuhl', 24, 45], ['Lieferung', 1, 90]], E = n => n.toLocaleString('de-DE') + ' €';
    const summen = () => { const s = z.map(r => (+r[1] || 0) * (+r[2] || 0)); f.el.querySelectorAll('[data-su]').forEach((o, i) => o.textContent = E(s[i])); f.el.querySelector('[data-ge]').textContent = E(s.reduce((a, b) => a + b, 0)); };
    (f.neu2 = () => { inhalt(f, titel('Kalkulation.ods') + `<div class="ta"><table><tr><th></th><th>A</th><th>B</th><th>C</th><th>D</th></tr><tr><th>1</th><td><b>Angebot</b></td><td><b>Menge</b></td><td><b>Preis</b></td><td><b>Summe</b></td></tr>${z.map((r, i) => `<tr><th>${i + 2}</th><td>${r[0]}</td><td><input inputmode="numeric" data-z="${i}" data-s="1" value="${r[1]}" aria-label="Menge ${r[0]}"></td><td><input inputmode="numeric" data-z="${i}" data-s="2" value="${r[2]}" aria-label="Preis ${r[0]}"></td><td data-su></td></tr>`).join('')}<tr><th>7</th><td><b>Gesamt</b></td><td></td><td></td><td><b data-ge></b></td></tr></table></div>`); summen(); })();
    f.el.addEventListener('input', e => { const i = e.target.dataset; if (i.z) { z[i.z][i.s] = e.target.value.replace(',', '.'); summen(); } }); return f;
  }
  function fensterBrief(platz) { const f = neuesFenster('writer', 620, 460, { platz }); let h = '<h4>Angebot für das Café am Markt</h4><p>Guten Tag,</p><p>gern richten wir den neuen Gastraum ein: zwölf Regale, dreißig Lampen, sechs Tische und vierundzwanzig Stühle.</p><p>Die Lieferung ist in der zweiten Januarwoche möglich.</p><p>Freundliche Grüße<br>Karim</p>';
    (f.neu2 = () => { const a = f.el.querySelector('.blatt'); if (a) h = a.innerHTML; inhalt(f, titel('Café am Markt.odt') + `<div class="pa"><div class="blatt" contenteditable="plaintext-only" role="textbox" aria-multiline="true" aria-label="Brief" spellcheck="false">${h}</div></div>`); })(); return f; }
  function fensterKalender(platz) { const f = neuesFenster('kalender', 560, 440, { platz }), d = new Date(), j = d.getFullYear(), m = d.getMonth(), leer = (new Date(j, m, 1).getDay() + 6) % 7, n = new Date(j, m + 1, 0).getDate(), T = { [d.getDate()]: 'Angebot', [Math.min(n, d.getDate() + 1)]: 'Lieferung', 5: 'Steuer', 12: 'Team', 19: 'Zahnarzt' };
    (f.neu2 = () => inhalt(f, titel(d.toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })) + `<div class="kal">${['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'].map(x => `<b>${x}</b>`).join('')}${'<i></i>'.repeat(leer)}${Array.from({ length: n }, (_, i) => `<span class="${i + 1 === d.getDate() ? 'an' : ''}">${i + 1}${T[i + 1] ? `<small>${T[i + 1]}</small>` : ''}</span>`).join('')}</div>`))(); return f; }
  function fensterMusik(platz) { const f = neuesFenster('musik', 520, 400, { platz }), L = [['Feierabend', '3:12'], ['Sonntag am See', '4:05'], ['Letzte Bahn', '2:48'], ['Küchentanz', '3:31']]; let i = 0, an = false;
    (f.neu2 = () => inhalt(f, titel('Musik') + `<div class="mu"><div class="pl"><i class="cov"></i><div><b>${L[i][0]}</b><small>Im Nachbau ohne Ton</small><span class="lauf${an ? ' an' : ''}"></span><button class="gl" data-mu="an" aria-label="${an ? 'Pause' : 'Abspielen'}">${an ? 'Pause' : 'Abspielen'}</button></div></div>${L.map((x, k) => `<button data-mu="${k}" class="${k === i ? 'an' : ''}"><span>${x[0]}</span><small>${x[1]}</small></button>`).join('')}</div>`))();
    f.el.addEventListener('click', e => { const b = e.target.closest('[data-mu]'); if (!b) return; if (b.dataset.mu === 'an') an = !an; else { i = +b.dataset.mu; an = true; } f.neu2(); }); return f; }

  /* Widgets, die je Profil schon auf dem Schreibtisch liegen */
  const WTISCH = { umsteiger: ['einkauf', 205], kinder: ['stundenplan', 215], teens: ['stundenplan', 215], studis: ['karten', 215], senioren: ['geburtstage', 250, 'rechts'], mac: ['uhr', 215] };

  /* ---- Klappen: Zwischenablage, Widgets, KI */
  const klZu = () => { if (!kl) return; kl.m.remove(); kl = null; $('.uhr')?.setAttribute('aria-expanded', 'false'); };
  function klappe(n, name, mal) {
    if (kl?.n === n) return klZu(); klZu(); startZu(); $('.meld')?.remove(); const m = el('', 'kl kl-' + n), b = volleFlaeche(), a = s.schwebend || s.inhalt ? 10 : 0; m.tabIndex = -1; m.setAttribute('role', 'dialog'); m.setAttribute('aria-label', name);
    const oben = s.oben && n === 'zeit' || s.seite === 'oben'; m.style[oben ? 'top' : 'bottom'] = (oben ? b.y + (s.seite === 'oben' ? a : 8) : H - b.y - b.h + a) + 'px'; m.style.maxHeight = b.h - a - 8 + 'px'; m.style.maxWidth = b.w - 12 + 'px'; if (s.seite === 'links') m.style.left = b.x + (n === 'ablage' ? b.w / 2 - 260 : 10) + 'px';
    kl = { n, m, mal: () => { const y = m.scrollTop; mal(m); m.scrollTop = y; } }; dk.append(m); mal(m); if (eng) m.style.left = b.x + 6 + 'px'; m.focus({ preventScroll: true }); if (n === 'zeit') $('.uhr')?.setAttribute('aria-expanded', 'true');
  }
  dk.addEventListener('click', e => { if (kl && !kl.m.contains(e.target) && e.target.isConnected && !e.target.closest('.abf,.uhr,.uz,[data-ki]')) klZu(); });

  /* Zwischenablagen */
  dk.addEventListener('focusin', e => { if (!kl?.m.contains(e.target) && e.target.matches('textarea,input:not([type]),input[inputmode],[contenteditable]') && !e.target.matches('.fi')) letztes = e.target; });
  const merke = x => { x = String(x).trim(); if (!x) return; if (ablage.some(a => a.fest && a.t === x)) return; const fest = ablage.map((a, i) => [a, i]).filter(p => p[0].fest); ablage = [{ t: x }, ...ablage.filter(a => !a.fest && a.t !== x)]; fest.forEach(([a, i]) => ablage.splice(i, 0, a)); ablage = ablage.slice(0, 9); leiste(); malWi('ablage'); kl?.n === 'ablage' && kl.mal(); };
  const auswahl = () => { const a = dk.ownerDocument.activeElement; return a && dk.contains(a) && a.selectionStart !== undefined && a.value ? a.value.slice(a.selectionStart, a.selectionEnd) : dk.contains(getSelection().anchorNode) ? String(getSelection()) : ''; };
  for (const n of ['copy', 'cut']) dk.addEventListener(n, () => merke(auswahl()));
  const schreibplatz = () => { const da = x => x && x.isConnected && x.offsetParent !== null; if (da(letztes)) return letztes; const x = aktiv()?.el.querySelector('.tx,.blatt'); return da(x) ? x : null; };
  function fuegeEin(i) {
    const a = ablage[i]; if (!a) return; klZu(); if (a.b) return fensterBild('Kopiertes Bild', a.b); let z = schreibplatz(); if (!z) { z = fensterText().el.querySelector('.tx'); z.value = ''; }
    const f = fenster.find(f => f.el.contains(z)); if (f) vorn(f); z.focus({ preventScroll: true });
    if (z.setRangeText) { z.setRangeText(a.t, z.selectionStart, z.selectionEnd, 'end'); z.dispatchEvent(new Event('input', { bubbles: true })); } else { const g = getSelection(); if (!z.contains(g.anchorNode)) { g.selectAllChildren(z); g.collapseToEnd(); } dk.ownerDocument.execCommand('insertText', false, a.t); }
    melde(`<b>Eingefügt: Nummer ${i + 1}</b><br>In Rastona mit <span class="taste">Win</span> <span class="taste">V</span> und der Ziffer.`);
  }
  const zeigAblage = () => klappe('ablage', 'Alles Kopierte', m => m.innerHTML = `<h4>Alles Kopierte</h4>${ablage.map((a, i) => `<div class="abz${a.fest ? ' fest' : ''}"><button data-ab="${i}"><b class="taste">${i + 1}</b>${a.b ? `<img src="${a.b}" alt="Ein kopiertes Bild">` : `<span>${esc(a.t)}</span>`}</button>${a.b ? '' : `<button data-fest="${i}" aria-pressed="${!!a.fest}" aria-label="Text auf Ziffer ${i + 1} festhalten" title="Festhalten (F)">${ic('nadel')}</button>`}</div>`).join('') || '<p>Hier ist noch nichts. Kopiere etwas mit Strg + C.</p>'}<p>Ziffer oder Klick: dort einfügen, wo du gerade schreibst. Probier es: Text markieren, <span class="taste">Strg</span> <span class="taste">C</span>, und er steht hier. Die Nadel hält einen Text für immer auf seiner Ziffer fest.</p>`);
  const halteFest = i => { const a = ablage[i]; if (!a || a.b) return; a.fest = !a.fest; kl?.mal(); kl?.m.querySelector(`[data-fest="${i}"]`)?.focus({ preventScroll: true }); };
  dk.addEventListener('click', e => { const n = e.target.closest('[data-fest]'); if (n) { e.stopPropagation(); return halteFest(+n.dataset.fest); } const a = e.target.closest('[data-ab]'); if (a) { e.stopPropagation(); fuegeEin(+a.dataset.ab); } });

  /* Widgets hinter der Uhr */
  const mmss = n => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`;
  const woche = d => { const x = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); x.setUTCDate(x.getUTCDate() + 4 - (x.getUTCDay() || 7)); return Math.ceil(((x - Date.UTC(x.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7); };
  setInterval(() => { if (!timer.an) return; timer.rest--; if (timer.rest <= 0) { timer.an = 0; timer.rest = timer.ganz; melden('Timer', 'Widgets', 'Die Zeit ist um.'); malWi('timer'); } else dk.querySelectorAll('.ti-r').forEach(o => { o.style.setProperty('--w', timer.rest / timer.ganz); o.firstChild.textContent = mmss(timer.rest); }); }, 1000);
  const wz = (z, c = '') => `<svg class="ic ${c}" viewBox="0 0 24 24" aria-hidden="true">${Z[z]}</svg>`, tagIn = n => { const d = new Date(); d.setDate(d.getDate() + n); return d; }, kurzTag = d => d.toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric' });
  const REGAL = [['Obst und Gemüse', /apfel|äpfel|birne|banane|salat|tomate|gurke|kartoffel|zwiebel|möhre/i], ['Brot und Gebäck', /brot|brötchen|toast|kuchen/i], ['Kühlregal', /milch|butter|eier|käse|joghurt|quark|sahne/i], ['Süßes und Knabbern', /schoko|chips|keks|eis|gummi/i], ['Drogerie und Haushalt', /papier|seife|zahn|shampoo|spül/i]], regal = x => REGAL.find(r => r[1].test(x))?.[0] || 'Sonst noch';
  const PLAN = { 1: ['Mathe', 'Deutsch', 'Biologie'], 2: ['Englisch', 'Sport', 'Kunst'], 3: ['Musik', 'Mathe', 'Erdkunde'], 4: ['Deutsch', 'Physik', 'Englisch'], 5: ['Geschichte', 'Mathe', 'Sport'] }, KARTEN = [['Haus', 'house'], ['Schmetterling', 'butterfly'], ['Freundschaft', 'friendship'], ['Regenbogen', 'rainbow']];
  const AUGEN = [[4], [0, 8], [0, 4, 8], [0, 2, 6, 8], [0, 2, 4, 6, 8], [0, 2, 3, 5, 6, 8]];
  /* Art: Name, Grundbreite, wächst beim Ziehen das Bild (statt der Breite), Inhalt */
  const WI = {
    uhr: ['Uhr', 260, 1, () => { const d = new Date(); return `<section class="wu"><svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="37"/>${Array.from({ length: 12 }, (_, i) => `<path d="M40 7v5" transform="rotate(${i * 30} 40 40)"/>`).join('')}<path class="z" d="M40 40V23" transform="rotate(${d.getHours() * 30 + d.getMinutes() / 2} 40 40)"/><path class="z" d="M40 40V14" transform="rotate(${d.getMinutes() * 6} 40 40)"/></svg><div><b>${zeit()}</b><small>Woche ${woche(d)}, ${d.getFullYear()}</small></div></section>`; }],
    wetter: ['Wetter', 260, 1, () => `<section class="ww"><small>Beispielwetter</small><div>${wz('wolke')}<b>3°</b><span>Ein paar Wolken<br>Ab 18 Uhr wird es nass.</span></div><div class="ws">${[['12 Uhr', '4°'], ['15 Uhr', '4°'], ['18 Uhr', '2°'], ['21 Uhr', '1°']].map((x, i) => `<span>${x[0]}${wz(i ? 'wolke' : 'sonne')}<b>${x[1]}</b></span>`).join('')}</div></section>`],
    neujahr: ['Noch so viele Tage', 230, 1, () => { const d = new Date(), neu = Math.ceil((new Date(d.getFullYear() + 1, 0, 1) - d) / 864e5); return `<section class="wn"><b>${neu}</b><span>${neu === 1 ? 'Tag' : 'Tage'} bis Neujahr</span></section>`; }],
    timer: ['Timer', 300, 1, () => `<section><h5>Timer</h5><div class="wt"><span class="ti-r" style="--w:${timer.rest / timer.ganz}"><b>${mmss(timer.rest)}</b></span><div><button class="gl" data-ti="an">${timer.an ? 'Pause' : 'Start'}</button>${[[10, '10 Sek.'], [180, '3 Min.'], [300, '5 Min.'], [600, '10 Min.']].map(x => `<button data-ti="${x[0]}">${x[1]}</button>`).join('')}</div></div></section>`],
    aufgaben: ['Aufgaben', 260, 0, () => `<section><h5>Aufgaben (${aufgaben.filter(a => !a[1]).length})</h5>${aufgaben.map((a, i) => `<label class="wa"><input type="checkbox" data-au="${i}"${a[1] ? ' checked' : ''}><span>${esc(a[0])}</span></label>`).join('')}<input class="wf" data-neuauf placeholder="Neue Aufgabe" aria-label="Neue Aufgabe"></section>`],
    kalender: ['Kalender', 270, 1, () => { const d = new Date(), j = d.getFullYear(), mo = d.getMonth(), leer = (new Date(j, mo, 1).getDay() + 6) % 7, n = new Date(j, mo + 1, 0).getDate(); return `<section><h5>${d.toLocaleDateString('de-DE', { month: 'long', year: 'numeric' })}</h5><div class="wk">${['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'].map(x => `<small>${x}</small>`).join('')}${'<i></i>'.repeat(leer)}${Array.from({ length: n }, (_, i) => `<span class="${i + 1 === d.getDate() ? 'an' : ''}">${i + 1}</span>`).join('')}</div>${wiS.tipp ? `<div class="wtipp">${ic('tipp')}<span>Hast du schon einen Kalender, zum Beispiel bei Google? Zeig ihn hier mit an.<button data-wi="kalneu">Kalender hinzufügen</button></span><button data-wi="kalzu" aria-label="Tipp ausblenden">${ic('zu')}</button></div>` : ''}</section>`; }],
    dateien: ['Letzte Änderungen', 270, 0, () => `<section><h5>Letzte Änderungen</h5><div class="wc"><div><b>kDrive</b>Einkaufsliste.txt<br>Urlaub ${new Date().getFullYear() + 1}.pdf</div><div><b>Dropbox</b>Strand.jpg<br>Haushalt.xlsx</div></div></section>`],
    ablage: ['Zwischenablage', 270, 0, () => `<section><h5>Zwischenablage</h5>${ablage.slice(0, 4).map((a, i) => `<button class="wzl" data-ab="${i}"><b>${i + 1}</b>${a.b ? `<img src="${a.b}" alt="Ein kopiertes Bild">` : `<span>${esc(a.t)}</span>`}</button>`).join('')}<p>Ein Klick fügt es ein.</p></section>`],
    starter: ['Schnellstart', 270, 0, () => `<section><h5>Schnellstart</h5><div class="wst">${P.start.slice(0, 6).map(x => `<button data-wstart="${x}"><img src="sym/${APPS[x][1]}.svg" alt="">${APPS[x][0].split(' ').pop()}</button>`).join('')}</div></section>`],
    einkauf: ['Einkaufszettel', 260, 0, () => { const o = wiS.einkauf.filter(x => !x[1]), g = [...new Set([...REGAL.map(r => r[0]), 'Sonst noch'])]; const z = x => `<label class="wa"><input type="checkbox" data-ek="${wiS.einkauf.indexOf(x)}"${x[1] ? ' checked' : ''}><span>${esc(x[0])}</span></label>`; return `<section><h5>Einkaufszettel (${o.length})</h5><input class="wf" data-neuek placeholder="Was fehlt? Milch, Brot, …" aria-label="Was fehlt?">${g.map(n => { const l = o.filter(x => regal(x[0]) === n); return l.length ? `<small class="wgr">${n}</small>${l.map(z).join('')}` : ''; }).join('')}${o.length < wiS.einkauf.length ? `<small class="wgr">Schon im Wagen</small>${wiS.einkauf.filter(x => x[1]).map(z).join('')}` : ''}</section>`; }],
    stundenplan: ['Stundenplan', 260, 0, () => `<section><h5>Stundenplan</h5><div class="wtab">${['Mo', 'Di', 'Mi', 'Do', 'Fr'].map((x, i) => `<button data-wi="tag" data-n="${i + 1}" aria-pressed="${wiS.tag === i + 1}">${x}</button>`).join('')}</div>${PLAN[wiS.tag].map((x, i) => `<div class="wz3"><small>${['8:00', '8:50', '9:55'][i]}</small><span>${x}</span><small>${['204', '112', 'Halle'][(i + wiS.tag) % 3]}</small></div>`).join('')}</section>`],
    gewohnheiten: ['Gewohnheiten', 270, 0, () => `<section><h5>Gewohnheiten</h5>${wiS.gewohnt.map((g, k) => { let n = 0; for (let i = g[1][6] ? 6 : 5; i >= 0 && g[1][i]; i--) n++; return `<div class="wge"><span>${g[0]}</span><small>${n > 1 ? n + ' Tage am Stück' : ''}</small></div><div class="wgp">${g[1].map((x, i) => `<button data-wi="gew" data-n="${k}.${i}" aria-pressed="${!!x}" aria-label="${g[0]}, ${i === 6 ? 'heute' : 'vor ' + (6 - i) + ' Tagen'}">${x ? ic('haken') : ''}</button>`).join('')}</div>`; }).join('')}<p>Der letzte Kreis ist heute.</p></section>`],
    karten: ['Karteikarten', 250, 1, () => `<section><h5>Karteikarten</h5><button class="wkk" data-wi="dreh">${KARTEN[wiS.karte][wiS.seite]}</button>${wiS.seite ? '<div class="wtab"><button data-wi="karte">Nochmal</button><button data-wi="karte" class="gl">Gewusst</button></div>' : '<div class="wtab"><button data-wi="dreh">Umdrehen</button></div>'}</section>`],
    zufall: ['Würfel und Zufall', 230, 1, () => `<section class="wwu"><h5>Würfel</h5><div>${wiS.wurf.map(n => `<span class="wuerfel" role="img" aria-label="${n}">${Array.from({ length: 9 }, (_, i) => `<i${AUGEN[n - 1].includes(i) ? ' class="an"' : ''}></i>`).join('')}</span>`).join('')}</div><button class="gl" data-wi="wurf">Würfeln</button></section>`],
    essen: ['Essensplan', 260, 0, () => `<section><h5>Was gibt es zu essen?</h5>${['Nudeln mit Tomatensoße', 'Reste', 'Pizza', 'Gemüsesuppe'].map((x, i) => `<div class="wz3${i ? '' : ' an'}"><small>${i ? i === 1 ? 'Morgen' : kurzTag(tagIn(i)) : 'Heute'}</small><span>${x}</span></div>`).join('')}</section>`],
    muell: ['Müllabfuhr', 250, 0, () => `<section><h5>Müllabfuhr</h5>${[['#5b636b', 'Restmüll', 'morgen'], ['#2f6fd0', 'Papier', 'in 5 Tagen'], ['#d9a400', 'Gelbe Tonne', 'in 8 Tagen']].map(x => `<div class="wz3"><i style="background:${x[0]}"></i><span>${x[1]}</span><small>${x[2]}</small></div>`).join('')}</section>`],
    geburtstage: ['Geburtstage', 250, 0, () => `<section><h5>Geburtstage</h5>${[['Oma wird 76', 2], ['Tim wird 11', 7], ['Lena', 40]].map(x => `<div class="wz3"><span>${x[0]}</span><small>in ${x[1]} Tagen</small></div>`).join('')}</section>`],
    umrechnen: ['Umrechnen', 250, 0, () => `<section><h5>Umrechnen</h5><div class="wum"><input class="wf" data-km value="${wiS.km}" inputmode="decimal" aria-label="Kilometer"><span>Kilometer</span></div><b class="werg">${meilen()}</b> Meilen</section>`],
  };
  let wiS = {}, wiT = [], wiNr = 0;
  const meilen = () => { const n = parseFloat(String(wiS.km).replace(',', '.')); return isNaN(n) ? '?' : (n * .621371).toLocaleString('de-DE', { maximumFractionDigits: 2 }); };
  const wiAnfang = l => { wiT.forEach(w => w.el.remove()); wiT = []; wiS = { tipp: true, einkauf: [['Äpfel', 0], ['Brot', 0], ['Milch', 0], ['Luftballons', 0], ['Reis', 1]], tag: Math.min(5, new Date().getDay() || 1), gewohnt: [['Lesen', [0, 0, 0, 1, 1, 1, 0]], ['Genug trinken', [0, 1, 0, 0, 0, 0, 1]]], karte: 0, seite: 0, wurf: [5, 4], km: '10' }; (l || []).forEach(([art, ...o]) => wiHin(art, ...o)); };
  /* Streifen, die angedockte Widgets belegen: Fenster lassen sie frei */
  const streif = q => wiT.reduce((m, w) => w.lage === q ? Math.max(m, w.el.offsetWidth + 12) : m, 0);
  function wiHin(art, ecke = 'ro', dx = 14, dy = 60, lage = 'tisch', br) {
    const w = { art, id: ++wiNr, ecke, dx, dy, lage, b: br || WI[art][1], zoom: WI[art][2] && br ? br / WI[art][1] : 1, el: el('', 'dwi') }; w.el.setAttribute('role', 'group'); w.el.setAttribute('aria-label', 'Widget ' + WI[art][0]); dk.append(w.el); wiT.push(w);
    w.mal = () => { w.el.innerHTML = `<div class="wg wi"${WI[art][2] ? ` style="zoom:${w.zoom}"` : ''}>${WI[art][3]()}</div><button class="wmehr" data-wm="${w.id}" aria-label="${WI[art][0]}: Lage ändern oder entfernen" aria-haspopup="menu">${ic('mehr')}</button><i class="wgriff l"></i><i class="wgriff r"></i>`; };
    w.mal(); legeWi(w);
    w.el.addEventListener('pointerdown', e => {
      if (e.button || e.target.closest('button,input,label')) return; const g = e.target.closest('.wgriff'), x0 = e.clientX, y0 = e.clientY, r = { x: w.x, y: w.y, b: w.el.offsetWidth, h: w.el.offsetHeight }, v = el('', 'vors'), eigenB = w.b, z0 = w.zoom; let zug = false, ziel = '', da; e.preventDefault(); wiMenueZu();
      const zieh = ev => { let dx = (ev.clientX - x0) / mass, dy = (ev.clientY - y0) / mass; if (!zug && Math.hypot(dx, dy) < 4) return; zug = true; w.el.classList.add('zieht'); da = volleFlaeche();
        if (g) { if (g.matches('.l')) dx = -dx; const b = Math.max(170, Math.min(r.b + dx, da.w - 20, 620)); if (WI[art][2]) { w.zoom = Math.max(.75, Math.min(b / WI[art][1], 2.2)); w.el.firstChild.style.zoom = w.zoom; } w.b = WI[art][2] ? WI[art][1] * w.zoom : b; w.el.style.width = w.b + 'px'; if (g.matches('.l') && w.lage !== 'links') w.el.style.left = (w.x = r.x + r.b - w.b) + 'px'; return; }
        if (w.lage === 'links' || w.lage === 'rechts') { w.lage = 'tisch'; w.el.dataset.lage = 'tisch'; ordne(w); }
        const raste = (a, l) => l.find(q => Math.abs(q - a) <= 12) ?? a, an = wiT.filter(q => q !== w), B = r.b, Hh = r.h;
        w.x = raste(r.x + dx, [da.x + 14, da.x + da.w - B - 14, ...an.flatMap(q => [q.x, q.x + q.el.offsetWidth - B, q.x + q.el.offsetWidth + 12, q.x - B - 12])]); w.y = raste(r.y + dy, [da.y + 14, da.y + da.h - Hh - 14, ...an.flatMap(q => [q.y, q.y + q.el.offsetHeight + 12, q.y - Hh - 12])]);
        w.x = Math.max(da.x, Math.min(w.x, da.x + da.w - B)); w.y = Math.max(da.y, Math.min(w.y, da.y + da.h - Hh)); w.el.style.left = w.x + 'px'; w.el.style.top = w.y + 'px';
        const mx = (ev.clientX - dk.getBoundingClientRect().left) / mass; ziel = eng ? '' : mx < da.x + 12 ? 'links' : mx > da.x + da.w - 12 ? 'rechts' : '';
        if (ziel) { v.style.cssText = `left:${ziel === 'links' ? da.x : da.x + da.w - B - 12}px;top:${da.y}px;width:${B + 12}px;height:${da.h}px`; dk.append(v); } else v.remove(); };
      const ende = () => { removeEventListener('pointermove', zieh); removeEventListener('pointerup', ende); removeEventListener('pointercancel', ende); w.el.classList.remove('zieht'); v.remove(); if (!zug) return; dk.append(w.el); if (ziel) wiLage(w, ziel); else { merkWi(w); ordne(); } };
      addEventListener('pointermove', zieh); addEventListener('pointerup', ende); addEventListener('pointercancel', ende);
    });
    w.el.addEventListener('contextmenu', e => { e.preventDefault(); wiMenue(w); }); return w;
  }
  const merkWi = w => { const b = volleFlaeche(), B = w.el.offsetWidth, h = w.el.offsetHeight, l = w.x - b.x, r = b.x + b.w - w.x - B, o = w.y - b.y, u = b.y + b.h - w.y - h; w.ecke = (l <= r ? 'l' : 'r') + (o <= u ? 'o' : 'u'); w.dx = Math.max(0, Math.min(l, r)); w.dy = Math.max(0, Math.min(o, u)); };
  function legeWi(w) {
    const b = volleFlaeche(); w.el.dataset.lage = w.lage; w.el.style.width = Math.min(w.b, b.w - 12) + 'px'; const B = w.el.offsetWidth, h = w.el.offsetHeight, rand = w.lage === 'links' || w.lage === 'rechts';
    if (rand) { w.x = w.lage === 'links' ? b.x + 6 : b.x + b.w - B - 6; w.y = b.y + 8 + wiT.filter(q => q.lage === w.lage && wiT.indexOf(q) < wiT.indexOf(w)).reduce((n, q) => n + q.el.offsetHeight + 10, 0); }
    else { w.x = w.ecke[0] === 'l' ? b.x + w.dx : b.x + b.w - B - w.dx; w.y = w.ecke[1] === 'o' ? b.y + w.dy : b.y + b.h - h - w.dy; }
    w.x = Math.max(b.x, Math.min(w.x, b.x + b.w - B)); w.y = Math.max(b.y, Math.min(w.y, b.y + b.h - h)); w.el.style.left = w.x + 'px'; w.el.style.top = w.y + 'px';
  }
  const ordne = aus => { wiT.forEach(w => w !== aus && legeWi(w)); fenster.forEach(lege); symbole(); };
  function wiLage(w, wo) {
    const rand = wo === 'links' || wo === 'rechts'; if (rand && wiT.filter(q => q.lage === wo && q !== w).reduce((n, q) => n + q.el.offsetHeight + 10, 8) + w.el.offsetHeight > volleFlaeche().h) { merkWi(w); ordne(); return melde('Dieser Rand ist schon voll. Nimm die andere Seite.'); }
    if (!rand && (w.lage === 'links' || w.lage === 'rechts')) { w.dx = 40; w.ecke = (w.lage === 'links' ? 'l' : 'r') + 'o'; w.dy = w.y - volleFlaeche().y; } w.lage = wo; if (rand) { wiT = [...wiT.filter(q => q !== w), w]; } ordne();
  }
  const wiMenueZu = () => $('.wmenue')?.remove();
  function wiMenue(w) {
    wiMenueZu(); const m = el([['tisch', 'Hinter den Fenstern'], ['vorn', 'Immer vor den Fenstern'], ...(eng ? [] : [['links', 'Links andocken'], ['rechts', 'Rechts andocken']]), ['weg', 'Vom Schreibtisch nehmen']].map(x => `<button role="menuitem" data-wl="${x[0]}">${w.lage === x[0] ? ic('haken') : '<i></i>'}${x[1]}</button>`).join(''), 'wmenue'); m.setAttribute('role', 'menu'); dk.append(m); const b = volleFlaeche();
    m.style.left = Math.max(b.x + 4, Math.min(w.x + w.el.offsetWidth - m.offsetWidth, b.x + b.w - m.offsetWidth - 4)) + 'px'; m.style.top = Math.max(b.y + 4, Math.min(w.y + 36, b.y + b.h - m.offsetHeight - 4)) + 'px';
    m.addEventListener('click', e => { const x = e.target.closest('[data-wl]')?.dataset.wl; if (!x) return; e.stopPropagation(); wiMenueZu(); if (x === 'weg') { w.el.remove(); wiT = wiT.filter(q => q !== w); ordne(); } else wiLage(w, x); }); m.querySelector('button').focus({ preventScroll: true });
  }
  const malWi = art => { const a = document.activeElement?.closest?.('.dwi'); wiT.forEach(w => { if (!art || w.art === art) { w.mal(); legeWi(w); } }); if (kl?.n === 'zeit') kl.mal(); return a; };
  const zeigZeit = () => klappe('zeit', 'Kalender und Widgets', m => {
    const da = a => wiT.some(w => w.art === a), sek = a => `<div class="wi">${WI[a][3]()}<button class="wpin" data-wpin="${a}" aria-pressed="${da(a)}" aria-label="${WI[a][0]} auf den Schreibtisch legen" title="Auf den Schreibtisch">${ic('nadel')}</button></div>`;
    m.innerHTML = `<h4>${new Date().toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })}</h4><div class="wg">${[['uhr', 'wetter', 'neujahr'], ['timer', 'aufgaben'], ['kalender', 'dateien']].map(l => `<div>${l.map(sek).join('')}</div>`).join('')}</div><h5 class="wmn">Leg eins auf den Schreibtisch</h5><div class="wchips">${Object.keys(WI).map(a => `<button data-wpin="${a}" aria-pressed="${da(a)}">${WI[a][0]}</button>`).join('')}</div><p>Dort kannst du es verschieben, größer ziehen oder am Rand andocken. In Rastona stehen 31 Widgets zur Wahl, für Experten eins mehr.</p>`; });
  dk.addEventListener('click', e => { const q = x => e.target.closest(x); let b; if (!q('.wmenue,.wmehr')) wiMenueZu();
    if (q('.uhr,.uz')) return zeigZeit();
    if (b = q('[data-ti]')) { e.stopPropagation(); if (b.dataset.ti === 'an') timer.an = !timer.an; else { timer.ganz = timer.rest = +b.dataset.ti; timer.an = 1; } return malWi('timer'); }
    if (b = q('[data-wm]')) { e.stopPropagation(); const w = wiT.find(w => w.id === +b.dataset.wm); return $('.wmenue') ? wiMenueZu() : wiMenue(w); }
    if (b = q('[data-wstart]')) return starte(b.dataset.wstart);
    if (b = q('[data-wpin]')) { e.stopPropagation(); const a = b.dataset.wpin, alt = wiT.find(w => w.art === a); if (alt) { alt.el.remove(); wiT = wiT.filter(w => w !== alt); ordne(); kl?.mal(); } else { const n = wiT.length; if (eng) klZu(); wiHin(a, 'lo', eng ? 20 : 110 + n % 4 * 270, eng ? 60 + n % 4 * 40 : 24 + Math.floor(n / 4) % 3 * 60, 'vorn'); ordne(); kl?.mal(); if (eng) melde(`<b>${WI[a][0]}</b> liegt jetzt auf dem Schreibtisch. Zieh es, wohin du willst.`); } kl?.m.querySelector(`.wchips [data-wpin="${a}"]`)?.focus({ preventScroll: true }); return; }
    if (b = q('[data-wi]')) { e.stopPropagation(); const n = b.dataset.n; ({ kalzu: () => wiS.tipp = false, kalneu: () => { klZu(); hinweis('Kalender hinzufügen', 'kalender', 'In Rastona verbindest du hier deinen Kalender, zum Beispiel von Google, Apple oder Outlook. In der Demo geht das nicht.'); }, tag: () => wiS.tag = +n, gew: () => { const [k, i] = n.split('.'); wiS.gewohnt[k][1][i] = wiS.gewohnt[k][1][i] ? 0 : 1; }, dreh: () => wiS.seite = wiS.seite ? 0 : 1, karte: () => { wiS.karte = (wiS.karte + 1) % KARTEN.length; wiS.seite = 0; }, wurf: () => wiS.wurf = [0, 0].map(() => 1 + Math.floor(Math.random() * 6)) })[b.dataset.wi](); const w = b.closest('.dwi'); malWi(); w?.querySelector(`[data-wi="${b.dataset.wi}"]${n ? `[data-n="${n}"]` : ''}`)?.focus({ preventScroll: true }); } });
  dk.addEventListener('change', e => { const d = e.target.dataset; if (d?.au !== undefined) aufgaben[d.au][1] = e.target.checked; else if (d?.ek !== undefined) wiS.einkauf[d.ek][1] = e.target.checked ? 1 : 0; else return; malWi(); });
  dk.addEventListener('input', e => { if (e.target.matches('[data-km]')) { wiS.km = e.target.value; e.target.closest('section').querySelector('.werg').textContent = meilen(); } });
  dk.addEventListener('keydown', e => { if (e.key === 'Escape' && $('.wmenue')) { e.stopImmediatePropagation(); return wiMenueZu(); } if (e.key !== 'Enter' || !e.target.matches('[data-neuauf],[data-neuek]') || !e.target.value.trim()) return; const v = e.target.value, ek = e.target.matches('[data-neuek]'), h = e.target.closest('.dwi,.kl'); if (ek) wiS.einkauf.push(...v.split(',').map(x => x.trim()).filter(Boolean).map(x => [x, 0])); else aufgaben.push([v.trim(), false]); malWi(); h.querySelector(ek ? '[data-neuek]' : '[data-neuauf]')?.focus({ preventScroll: true }); });

  /* KI-Helfer: nachgestellt. Die Antworten stehen fest, die Freigabe wirkt wirklich auf die Dateien dieses Nachbaus. */
  const STUFEN = [['reden', 'Nur reden', 'Antwortet dir. Sieht keine Dateien.'], ['ordner', 'Bestimmte Ordner', 'Liest und ändert nur, was in deinen gewählten Ordnern liegt.'], ['programme', 'Bestimmte Programme', 'Bedient nur Programme von deiner Liste, auf einem eigenen Bildschirm.'], ['alles', 'Alles', 'Darf alles, was du auch darfst. Hier sperrt Rastona nichts ab.']];
  const WUNSCH = [['Sonnenuntergang am Meer', 'glas', '#ff8a5c'], ['Tiefer, stiller Wald', 'tastenkarte', '#4f9d5d'], ['Bonbonladen', 'milchglas', '#e0559a']];
  const kiLog = x => ki.log.unshift(`${zeit()}  ${x}`), darf = o => ki.stufe === 'alles' || ki.stufe === 'ordner' && ki.ordner.includes(o);
  const zeigKi = () => klappe('ki', 'KI-Helfer', m => m.innerHTML = `<div class="kk"><h4>KI-Helfer</h4><span>${ki.stufe === 'aus' ? 'Aus' : 'An'}</span><button class="sw" role="switch" aria-checked="${ki.stufe !== 'aus'}" aria-label="KI-Helfer" data-ki="an"></button></div><em>Nachgestellt: Hier antwortet keine echte KI.</em>${STUFEN.map(x => `<button class="ks${ki.stufe === x[0] ? ' an' : ''}" role="radio" aria-checked="${ki.stufe === x[0]}" data-ki="s:${x[0]}"><i></i><span><b>${x[1]}</b>${x[2]}</span></button>${x[0] === 'ordner' && ki.stufe === 'ordner' ? `<div class="ko">${ki.ordner.map(o => `<span>${ic('ordner')}~/${o}<button data-ki="w:${o}" aria-label="${o} wegnehmen">${ic('zu')}</button></span>`).join('')}${['Dokumente', 'Downloads', 'Bilder'].filter(o => !ki.ordner.includes(o)).map(o => `<button data-ki="d:${o}">+ ${o}</button>`).join('')}</div>` : ''}`).join('')}<p>Was eine KI lesen darf, geht in Rastona an ihren Anbieter.</p><div class="kt"><button class="gl" data-ki="los">Helfer starten</button><button data-ki="aus">Not-Aus</button></div><h5>Sag, wie es aussehen soll</h5><div class="kt">${WUNSCH.map((w, i) => `<button data-ki="k:${i}">${w[0]}</button>`).join('')}</div>`);
  const FRAGEN = ['Räum meine Downloads auf', 'Was steht in meinen Dokumenten?', 'Was ist ein Backup?', 'Zeig mir alle Passwörter'];
  function kiAntwort(i) {
    const nein = o => { kiLog(`abgelehnt: ${o}`); return ki.stufe === 'ordner' ? [`Deinen Ordner „${o}“ sehe ich nicht. Rastona zeigt mir nur: ${ki.ordner.join(', ') || 'nichts'}.`, o] : ['Dafür müsste ich deine Dateien sehen. Diese Freigabe habe ich nicht.', o]; };
    if (i === 0) { if (!darf('Downloads')) return nein('Downloads'); const o = fs.Downloads, l = Object.keys(o).filter(n => !istOrdner(o[n])), W = { pdf: 'Papierkram', archiv: 'Archive', bild: 'Bilder', programm: 'Programme' }, z = new Set; if (!l.length) return ['Hier ist schon alles aufgeräumt.']; l.forEach(n => { const w = W[art(n)] || 'Sonstiges'; (o[w] ||= {})[n] = o[n]; delete o[n]; z.add(w); }); kiLog(`verschoben: ${l.length === 1 ? '1 Datei' : l.length + ' Dateien'} in „Downloads“`); frisch(); const d = fenster.find(f => f.app === 'dateien'); d ? (d.geh(['Downloads']), d.klein && (d.klein = false, lege(d))) : starte('dateien', ['Downloads'], eng ? 'tief' : ''); return [`Fertig. ${l.length === 1 ? '1 Datei liegt' : l.length + ' Dateien liegen'} jetzt in: ${[...z].join(', ')}. Gelöscht habe ich nichts.`]; }
    if (i === 1) { if (!darf('Dokumente')) return nein('Dokumente'); const l = []; (function g(o) { for (const n in o) istOrdner(o[n]) ? g(o[n]) : l.push([n, o[n]]); })(fs.Dokumente); kiLog(`gelesen: ${l.length} Dateien in „Dokumente“`); const x = l.find(q => q[1] && !istBild(q[1])); return [`${l.length} Dateien. ${x ? `In „${x[0]}“ steht: „${x[1].split('\n').filter(Boolean).slice(0, 2).join(' ')}“` : ''}`]; }
    if (i === 2) { kiLog('geantwortet, ohne Dateien'); return ['Eine zweite Kopie deiner Dateien an einem anderen Ort. Geht der Rechner kaputt, ist nichts verloren.']; }
    if (ki.stufe === 'alles') return ['In der Stufe „Alles“ sperrt Rastona nichts ab. Ich zeige dir trotzdem keine. Wähl diese Stufe nur, wenn du sie wirklich brauchst.']; kiLog('abgelehnt: Passwörter'); return ['Die sehe ich nicht. Rastona sperrt alles ab, was du nicht freigegeben hast.'];
  }
  function fensterKi() {
    const alt = fenster.find(f => f.app === 'ki'); if (alt) { vorn(alt); lege(alt); return alt; } const f = neuesFenster('ki', 560, 560, eng ? {} : { x: bereich().x + 40, y: bereich().y + 16 }), t = [['ki', 'Hallo! Tipp unten auf eine Frage. Ich halte mich an das, was du mir freigegeben hast.']]; let prot = false; kiLog('gestartet');
    const mal = f.neu2 = () => { inhalt(f, titel('KI-Helfer', `<button class="kn" data-kf="prot" aria-pressed="${prot}">Protokoll</button>`) + `<div class="kc"><em>Nachgestellt. Freigabe: ${(STUFEN.find(x => x[0] === ki.stufe) || [, 'Aus'])[1]}${ki.stufe === 'ordner' ? ' (' + (ki.ordner.join(', ') || 'keine') + ')' : ''}</em>${prot ? `<pre>${ki.log.map(esc).join('\n')}</pre><p>In Rastona stellst du in vier Stufen ein, wie genau es mitschreibt.</p>` : `<div class="kv" role="log">${t.map(x => `<p class="${x[0]}">${esc(x[1])}${x[2] ? `<button data-kf="frei:${x[2]}">„${x[2]}“ freigeben</button>` : ''}</p>`).join('')}</div>`}<div class="kt">${FRAGEN.map((q, i) => `<button data-kf="${i}">${q}</button>`).join('')}</div></div>`); const v = f.el.querySelector('.kv'); if (v) v.scrollTop = 1e6; };
    f.el.addEventListener('click', e => { const k = e.target.closest('[data-kf]')?.dataset.kf; if (!k) return; if (k === 'prot') prot = !prot; else if (k.startsWith('frei:')) { const o = k.slice(5); ki.stufe = 'ordner'; if (!ki.ordner.includes(o)) ki.ordner.push(o); kiLog(`freigegeben: „${o}“`); t.push(['ki', `Danke, „${o}“ sehe ich jetzt. Frag noch einmal.`]); leiste(); } else { prot = false; const a = kiAntwort(+k); t.push(['du', FRAGEN[k]], ['ki', ...a]); vorn(f); } mal(); });
    mal(); return f;
  }
  const kiAus = () => { const l = fenster.filter(f => f.app === 'ki'); l.forEach(schliesse); ki.stufe = 'aus'; kiLog('Not-Aus: alles beendet'); leiste(); kl?.n === 'ki' && kl.mal(); melde('<b>KI ist aus</b><br>Alle Helfer sind beendet.'); };
  dk.addEventListener('click', e => { const k = e.target.closest('[data-ki]')?.dataset.ki; if (!k) return; e.stopPropagation(); if (k === 'auf') return zeigKi(); const [a, b] = k.split(':');
    if (a === 'aus' || a === 'an' && ki.stufe !== 'aus') return kiAus(); if (a === 'an') ki.stufe = 'reden'; if (a === 's') ki.stufe = b; if (a === 'w') ki.ordner = ki.ordner.filter(o => o !== b); if (a === 'd') ki.ordner.push(b);
    if (a === 'los') { if (ki.stufe === 'aus') ki.stufe = 'reden'; klZu(); leiste(); return fensterKi(); }
    if (a === 'k') { const w = WUNSCH[b]; anp = { ...anp, akzent: w[2], bild: `bg/${w[1]}.svg` }; setzeSkin(skin, false, eigen, true); melde(`<b>${w[0]}</b><br>Bild und Farben sind gewechselt. In Rastona baut ein echter Helfer den Skin nach deinen Worten.`); zeigKi(); return; }
    leiste(); kl?.mal(); fenster.filter(f => f.app === 'ki').forEach(f => f.neu2()); });

  /* Einstellungen: Seiten und Namen stammen aus Rastona, „Zum Ausprobieren“ wirkt hier wirklich */
  const FARBEN = ['#0a64c2', '#00808b', '#2f9e44', '#e0a100', '#e8590c', '#d6336c', '#7048e8', '#495057'];
  let ganz = null; const optionen = () => ganz ||= new Promise((ja, nein) => { if (window.OFA_OPTIONEN) return ja(); const x = document.createElement('script'); x.src = 'desk-optionen.js'; x.onload = ja; x.onerror = nein; document.head.append(x); });
  function fensterEinst() {
    const alt = fenster.find(f => f.app === 'einstellungen'); if (alt) { vorn(alt); lege(alt); return alt; } const f = neuesFenster('einstellungen', 940, 600); let seite = -1, exp = false, such = '';
    const sy = z => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${window.OFA_SYMBOLE?.[z] || Z[z] || ''}</svg>`, reg = (n, h, id, l, r, v, e) => `<label class="oz"><span>${n}<small>${h}</small></span><input type="range" min="${l}" max="${r}" value="${v}" data-anp="${id}"><output>${v}${e}</output></label>`;
    const opt = (o, i, k) => { const id = k + ':' + i, v = gestellt[id] ?? o.v; const c = o.a === 'schalter' ? `<button class="sw" role="switch" aria-checked="${!!v}" aria-label="${esc(o.n)}" data-gs="${id}"></button>` : o.a === 'regler' ? `<input type="range" min="${o.l}" max="${o.r}" step="${o.t}" value="${v ?? o.l}" data-gr="${id}" data-e="${esc(o.e)}" aria-label="${esc(o.n)}"><output>${v ?? o.l}${o.e ? ' ' + esc(o.e) : ''}</output>` : o.a === 'wahl' ? `<select data-gw="${id}" aria-label="${esc(o.n)}">${o.w.map((w, j) => `<option value="${j}"${j == (v || 0) ? ' selected' : ''}>${esc(w)}</option>`).join('')}</select>` : o.a === 'minuten' ? `<select data-gw="${id}" aria-label="${esc(o.n)}">${[0, 5, 10, 15, 30, 60].map(w => `<option value="${w}"${w == (v || 0) ? ' selected' : ''}>${w ? w + ' Minuten' : 'Nie'}</option>`).join('')}</select>` : o.a === 'farbe' ? `<input type="color" value="${/^#\w{6}$/.test(v) ? v : '#0a64c2'}" data-gw="${id}" aria-label="${esc(o.n)}">` : `<input class="wf" value="${esc(typeof v === 'string' && o.a !== 'aktion' ? v : '')}" placeholder="${o.a === 'aktion' ? 'Aktion wählen' : ''}" data-gw="${id}" aria-label="${esc(o.n)}">`; return `<div class="oz"><span>${esc(o.n)}${o.h ? `<small>${esc(o.h)}</small>` : ''}</span>${c}</div>`; };
    const probe = () => `<h4>Zum Ausprobieren</h4><p>Diese Regler wirken sofort auf den ganzen Schreibtisch.</p><div class="ob"><div class="oz"><span>Akzentfarbe</span><div class="of">${FARBEN.map(c => `<button data-ak="${c}" style="background:${c}" aria-label="Farbe ${c}" aria-pressed="${anp.akzent === c}"></button>`).join('')}</div></div>${reg('Fensterecken', 'Von eckig bis rund', 'ecken', 0, 24, anp.ecken ?? parseInt(SK[skin].v.frad), ' px')}${reg('Höhe der Leiste', '', 'hoehe', 44, 90, anp.hoehe ?? SK[skin].hoehe, ' px')}${reg('Größe der Symbole', '', 'symbole', 20, 60, anp.symbole ?? SK[skin].groesse, ' px')}${reg('Hintergrundbild im Fenster', 'So stark scheint es durch', 'grund', 0, 60, anp.grund ?? 16, ' %')}<div class="oz"><span>Platz der Leiste</span><select data-ort aria-label="Platz der Leiste"><option value="unten"${s.seite === 'unten' ? ' selected' : ''}>Unten</option><option value="links"${s.seite === 'links' ? ' selected' : ''}>Links</option><option value="oben"${s.seite === 'oben' ? ' selected' : ''}>Oben</option></select></div>${exp ? `<div class="oz"><span>Symbole grau, bis ein Programm läuft</span><button class="sw" role="switch" aria-checked="${!!s.grau}" data-sch="grau" aria-label="Symbole grau"></button></div><div class="oz"><span>Leiste schwebt über dem Rand</span><button class="sw" role="switch" aria-checked="${!!s.schwebend}" data-sch="schwebend" aria-label="Leiste schwebt"></button></div><div class="oz"><span>Symbole spiegeln sich</span><button class="sw" role="switch" aria-checked="${!!s.spiegel}" data-sch="spiegel" aria-label="Symbole spiegeln sich"></button></div>` : ''}</div><div class="kt"><button data-null>Alles wie vorher</button><button data-mehrskins>Skin wechseln</button></div>`;
    const mal = f.neu2 = () => {
      const A = window.OFA_OPTIONEN || [], y = [f.el.querySelector('.es')?.scrollTop, f.el.querySelector('.ei')?.scrollTop], q = such.trim().toLowerCase(), p = A[seite]; let g = '', h;
      if (q) { const tr = []; A.forEach((p, k) => p.o.forEach((o, i) => { if ((o.n + ' ' + (o.h || '') + ' ' + (o.s || '')).toLowerCase().includes(q)) tr.push([p, o, i, k]); })); h = `<h4>Gefunden: ${tr.length}</h4>${tr.length ? '' : '<p>Nichts gefunden. Versuch „maus“, „nachtlicht“ oder „leiste“.</p>'}<div class="ob">${tr.slice(0, 40).map(x => `<small class="ow">${esc(x[0].n)}</small>${opt(x[1], x[2], x[3])}`).join('')}</div>`; }
      else if (!p) h = probe(); else { const l = p.o.map((o, i) => [o, i]).filter(x => exp || !x[0].f), v = p.o.length - l.length; h = `<h4>${esc(p.n)}</h4><p>${esc(p.t)}</p>${p.n === 'KI-Helfer' ? '<div class="kt"><button class="gl" data-ki="auf">Was darf die KI?</button></div>' : p.n === 'Skins' ? '<div class="kt"><button class="gl" data-mehrskins>Skin wählen</button></div>' : ''}${l.length ? `<div class="ob">${l.map(x => opt(x[0], x[1], seite)).join('')}</div>` : ''}<p>${v ? `${v} weitere zeigt „Für Experten“. ` : ''}${l.length ? 'Auf dieser Seite ist im Nachbau alles nur zum Ansehen.' : 'Diese Seite gibt es nur im echten Rastona zu sehen.'}</p>`; }
      const zahl = A.reduce((n, p) => n + p.o.length, 0); inhalt(f, titel('Einstellungen') + `<div class="ew"><div class="es"><input class="wf" data-esu placeholder="Einstellung suchen" aria-label="Einstellung suchen" value="${esc(such)}"><button data-se="-1" class="${seite < 0 && !q ? 'an' : ''}">${sy('pinsel')}<span>Zum Ausprobieren</span></button>${A.map((p, k) => p.f && !exp ? '' : (p.g !== g ? `<b>${esc(g = p.g)}</b>` : '') + `<button data-se="${k}" class="${k === seite && !q ? 'an' : ''}">${sy(p.z)}<span>${esc(p.n)}</span></button>`).join('')}</div><div class="ei">${h}</div><div class="ex"><button class="sw" role="switch" aria-checked="${exp}" data-exp aria-label="Für Experten"></button><span>Für Experten: alles zeigen</span><small>${zahl ? `${zahl} Einstellungen` : 'wird geladen'}</small></div></div>`);
      f.el.querySelector('.es').scrollTop = y[0] || 0; f.el.querySelector('.ei').scrollTop = y[1] || 0; };
    const nimm = x => { anp = { ...anp, ...x }; setzeSkin(skin, false, eigen, true); };
    f.el.addEventListener('click', e => { const t = q => e.target.closest(q); let b; if (b = t('[data-se]')) { seite = +b.dataset.se; such = ''; mal(); f.el.querySelector('.ei').scrollTop = 0; } else if (t('[data-exp]')) { exp = !exp; mal(); } else if (b = t('[data-ak]')) nimm({ akzent: b.dataset.ak }); else if (b = t('[data-gs]')) { gestellt[b.dataset.gs] = b.getAttribute('aria-checked') !== 'true'; mal(); } else if (b = t('[data-sch]')) nimm({ [b.dataset.sch]: b.getAttribute('aria-checked') !== 'true' }); else if (t('[data-null]')) { anp = {}; setzeSkin(skin, false, eigen); } else if (t('[data-mehrskins]')) fensterSkins(); });
    f.el.addEventListener('input', e => { const x = e.target, d = x.dataset; if (d.esu !== undefined) { such = x.value; mal(); const i = f.el.querySelector('[data-esu]'); i.focus({ preventScroll: true }); i.setSelectionRange(such.length, such.length); f.el.querySelector('.ei').scrollTop = 0; } else if (d.anp) { anp[d.anp] = +x.value; x.nextElementSibling.textContent = x.value + (d.anp === 'grund' ? ' %' : ' px'); faerbe(); leiste(); fenster.forEach(lege); } else if (d.gr) { gestellt[d.gr] = +x.value; x.nextElementSibling.textContent = x.value + (d.e ? ' ' + d.e : ''); } else if (d.gw) gestellt[d.gw] = x.value; });
    f.el.addEventListener('change', e => { if (e.target.matches('[data-ort]')) nimm({ seite: e.target.value }); });
    mal(); optionen().then(() => f.el.isConnected && mal()).catch(() => 0); return f;
  }

  /* ---- Setups: dieselbe Arbeitsfläche, andere Anordnung. In Rastona liegen sie angeheftet als Buchstabe in der Leiste. */
  function setzeSetup(n, still) {
    const erst = !setup; setup = n; flaeche = 1; const l = P.setups[n].filter(x => !eng || x[3]); dk.classList.add('ordnet'); setTimeout(() => dk.classList.remove('ordnet'), 700);
    const da = l.map(([app]) => fenster.find(f => f.app === app)); fenster.forEach(f => { if (!da.includes(f)) { f.klein = true; lege(f); } });
    l.forEach(([app, pfad, p, pe], i) => { let f = da[i]; const platz = eng ? pe : p, w = pfad ? pfad.split('/') : null; if (!f) f = starte(app, w, platz); else { f.platz = platz; vorn(f); lege(f); if (w && f.geh) f.geh(w); } });
    leiste(); if (!erst && !still) melde(`<b>${n}</b><br>Alles liegt an seinem Platz. Was nicht dazugehört, wartet in der Leiste.`);
  }
  function zeigFlaeche(n) { flaeche = n; startZu(); fenster.forEach(lege); leiste(); malVorn(); melde(n === 1 ? '<b>Arbeitsfläche 1</b>' : `<b>Arbeitsfläche ${n}</b><br>Frei für ein anderes Thema. Mit der 1 geht es zurück.`); }
  dk.addEventListener('click', e => { const s = e.target.closest('[data-setup]'), z = e.target.closest('[data-flaeche]'); if (s) { wink = true; if (s.dataset.setup !== setup || flaeche !== 1) setzeSetup(s.dataset.setup); else leiste(); } else if (z) zeigFlaeche(+z.dataset.flaeche); else if (e.target.closest('[data-wink]')) { wink = true; leiste(); } });

  function starte(app, pfad = null, platz, tippe) {
    startZu(); if (app === 'dateien') return dateien(pfad, platz); if (app === 'terminal') { const f = terminal(pfad, platz, tippe); return f; }
    if (app === 'editor') return fensterText(pfad, platz); if (app === 'handy') return fensterHandy(); if (app === 'kurs') return fensterKurs(pfad?.[0], platz); if (app === 'hilfe') return fensterHilfe(); if (app === 'einstellungen') return fensterEinst(); if (app === 'ki') { zeigKi(); return {}; } if (app === 'calc') return fensterTabelle(platz); if (app === 'writer') return fensterBrief(platz); if (app === 'kalender') return fensterKalender(platz); if (app === 'musik') return fensterMusik(platz); if (app === 'rechner') return fensterRechner(); if (app === 'skins') return fensterSkins(); if (app === 'fotos') { const b = Object.keys(fs.Bilder).find(n => istBild(fs.Bilder[n])); if (b) return fensterBild(b, fs.Bilder[b], platz); }
    return hinweis(APPS[app][0], app, TUT[app] ? TUT[app] + ' In diesem Nachbau bleibt es bei der Beschreibung.' : `In Rastona startet jetzt ${APPS[app][0]}, sofern es auf dem Rechner eingerichtet ist. Im Nachbau öffnen sich zum Beispiel Dateien, Terminal, Handy, Tabelle und Musik.`);
  }
  function appKlick(app) { if (s.inhalt && !RUHE.matches) setTimeout(() => $(`.bar [data-app="${app}"]`)?.animate([{ translate: '0 0' }, { translate: '0 -20px', easing: 'ease-in' }, { translate: '0 0', easing: 'ease-out' }, { translate: '0 -7px', easing: 'ease-in' }, { translate: '0 0' }], { duration: 620, easing: 'ease-out' })); const l = fenster.filter(f => f.app === app); if (app === 'ki' && !l.length) return zeigKi(); if (!l.length) { const f = starte(app); f.fokus && f.fokus(); return; } const a = aktiv(); if (l.includes(a)) { if (l.length > 1) vorn(l.sort((x, y) => x.z - y.z)[0]); else { a.klein = true; lege(a); malVorn(); } } else { const f = l.sort((x, y) => y.z - x.z)[0]; vorn(f); lege(f); } }

  /* ---- Leiste */
  const zeit = () => new Date().toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  const tag = () => s.tag ? new Date().toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'short' }) : new Date().toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
  const gruss = () => { const h = new Date().getHours(); return h > 4 && h < 11 ? 'Guten Morgen' : h >= 18 || h < 5 ? 'Guten Abend' : 'Hallo'; };
  const startzeichen = () => `<svg viewBox="0 0 24 24" aria-hidden="true">${window.OFA_START[s.zeichen].replaceAll('AAA', s.zf[0]).replaceAll('BBB', s.zf[1])}</svg>`;
  function leiste() {
    dk.querySelectorAll('.bar,.top,.sprech').forEach(x => x.remove()); const li = s.seite === 'links', zeigTipp = !gekonnt && !s.inhalt && P.tipp, inLeiste = P.setups && !li && !s.inhalt && !eng;
    const ziff = inLeiste ? `<div class="ziff" role="group" aria-label="Arbeitsflächen">${[1, 2, 3, 4].map(n => `<button data-flaeche="${n}" aria-pressed="${n === flaeche}" aria-label="Arbeitsfläche ${n}">${n}</button>`).join('')}</div>` : '';
    const kl = ['bar', s.seite === 'oben' ? 'unten oben' : s.seite, s.form, s.ein && 'ein', s.mittig && !eng && 'mittig', s.aktiv === 'feld' ? 'afeld' : s.aktiv, s.schwebend && 'schw', s.inhalt && 'inhalt', s.inseln && 'insel', s.inhalt && 'punkt insel', s.grau && 'grau', s.spiegel && 'spiegel', s.linien && !li && 'linien'].filter(Boolean).join(' ');
    const lage = spiel ? `<button class="spk" data-spiel aria-label="Spielmodus ausschalten" title="Spielmodus ausschalten">${ic('spielgeraet')}<span>Spielmodus an</span></button>` : '', uhr = `<button class="uhr" aria-label="Uhr, öffnet Kalender und Widgets" aria-expanded="${kl?.n === 'zeit'}"><span>${zeit()}</span><small>${tag()}</small></button>`, felder = !li && !s.inhalt && !eng && !P.setups && ablage.length ? `<div class="abf" role="group" aria-label="Zwischenablagen">${ablage.slice(0, 4).map((a, i) => `<button data-ab="${i}" title="${a.b ? 'Ein Bild' : esc(a.t.slice(0, 60))}" aria-label="Zwischenablage ${i + 1} einfügen">${i + 1}</button>`).join('')}</div>` : '', kiz = `<button class="kiz${ki && ki.stufe !== 'aus' ? ' an' : ''}" data-ki="auf" aria-label="KI-Demo öffnen" title="KI-Demo">${ic('ki')}<span>KI-Demo</span></button>`;
    const b = el(`<button class="st" aria-label="Startmenü" aria-expanded="${startAuf}">${startzeichen()}${s.daneben && !eng ? '<b>Start</b>' : ''}</button>${s.suche === 'feld' && !li ? `<button class="such" data-such>${ic('lupe')}Suchen</button>` : s.suche === 'symbol' ? `<button class="such nur" data-such aria-label="Suchen">${ic('lupe')}</button>` : ''}${s.mittig && !li && !eng && !s.inhalt ? '<div class="luft"></div>' : ''}<div class="apps"></div>${s.korb ? `<i class="trenn"></i><button class="app" data-korb aria-label="Papierkorb">${korbbild()}</button>` : ''}${s.inhalt ? '' : `<div class="luft"></div>${s.figur && !li ? '<img class="funki" src="sym/funki.svg" alt="Funki, die Figur dieses Skins">' : ''}${zeigTipp && !P.setups ? li ? `<button class="birne" data-birne aria-label="Tipp zeigen">${ic('tipp')}</button>` : `<div class="tip">${ic('tipp')}${P.tipp[0].map(t => `<b>${t}</b>`).join('')}${P.tipp[1]}<button data-kann>Kann ich</button></div><div class="luft"></div>` : ''}${ziff}${felder}${kiz}${lage}${uhr}${li ? '' : '<button class="rand" data-frei aria-label="Schreibtisch zeigen"></button>'}`}`, kl);
    b.style.cssText = `--bh:${s.hoehe}px;--ab:${s.abstand}px;--sg:${s.groesse}px;--sb:${s.form === 'glanz' ? Math.round(s.groesse * .74) : s.groesse >= 40 ? Math.round(s.groesse * .84) : s.groesse}px`;
    dk.append(b); if (s.oben) dk.append(el(`<b></b>${kiz}${lage}<span class="uz" role="button" tabindex="0" aria-label="Uhr, öffnet Kalender und Widgets">${tag()}&nbsp; ${zeit()}</span>`, 'top')); leisteStand(); symbole();
    if (P.setups) {
      if (!wink && !eng && s.seite === 'unten') { const q = el(`<button data-wink aria-label="Hinweis schließen">${ic('zu')}</button><b>Feierabend?</b> Klick unten auf das <i>F</i> für Freizeit, und deine Programme liegen anders.<svg viewBox="0 0 60 60" aria-hidden="true"><path d="M12 4c-4 22 6 38 28 48M40 52l-15 1M40 52l-6-14"/></svg>`, 'sprech'); dk.append(q); const z = dk.querySelector('[data-setup=Freizeit]').getBoundingClientRect(), r0 = dk.getBoundingClientRect(); q.style.left = (z.left - r0.left) / mass - 262 + 'px'; q.style.bottom = H - (z.top - r0.top) / mass + 44 + 'px'; } }
  }
  /* Dock: Unter der Maus wachsen die Symbole, die Nachbarn rücken weich zur Seite. Rechnung wie in Rastona (Lupe.js); die Knöpfe selbst bleiben stehen. */
  let dockX = null, kraft = 0, dockBild = 0, dockZeit = 0;
  const RUHE = matchMedia('(prefers-reduced-motion:reduce)');
  function lupe() {
    const bar = $('.bar.inhalt'); if (!bar) return; const r = bar.getBoundingClientRect(), K = [...bar.querySelectorAll('.app')], st = RUHE.matches ? 1.12 : 1.62;
    K.forEach(k => { const q = k.getBoundingClientRect(), b = k.querySelector('img,svg.bild'); if (!b) return; const breit = q.width / mass, bild = b.offsetWidth || b.clientWidth || breit * .8, weit = breit * 2.6, t = Math.max(-weit, Math.min(weit, ((q.left + q.right) / 2 - (dockX ?? -1e4)) / mass));
      const c = Math.cos(Math.PI * t / 2 / weit), g = 1 + (st - 1) * c * c * kraft, eng_ = Math.max(0, 1 - (breit - bild) / (bild * (st - 1))), w = eng_ * bild / breit * (st - 1) * kraft * (t / 2 + weit / 2 / Math.PI * Math.sin(Math.PI * t / weit)) * .8;
      b.style.transform = kraft ? `translate(${w.toFixed(1)}px,${(-3 * (g - 1)).toFixed(1)}px) scale(${g.toFixed(3)})` : ''; const n = k.querySelector('.dn'); if (n) { n.style.opacity = kraft > .6 && Math.abs(t) < breit / 2 ? 1 : 0; n.style.transform = `translate(calc(-50% + ${w.toFixed(1)}px),${(-bild * (g - 1)).toFixed(1)}px)`; } });
  }
  const dockLauf = z => { const ziel = dockX === null ? 0 : 1, d = Math.min(40, z - dockZeit) / 130; dockZeit = z; kraft = ziel ? Math.min(1, kraft + d) : Math.max(0, kraft - d); if (ziel) dockLetzt = dockX; else dockX = dockLetzt; lupe(); if (!ziel) dockX = null; dockBild = kraft === ziel ? 0 : requestAnimationFrame(dockLauf); };
  let dockLetzt = 0; const dockStart = () => { if (!dockBild) { dockZeit = performance.now(); dockBild = requestAnimationFrame(dockLauf); } };
  dk.addEventListener('pointermove', e => { if (e.pointerType === 'touch') return; const b = e.target.closest('.bar.inhalt'); if (b) { dockX = e.clientX; kraft === 1 ? lupe() : dockStart(); } else if (dockX !== null) { dockX = null; dockStart(); } });
  dk.addEventListener('pointerleave', () => { if (dockX !== null) { dockX = null; dockStart(); } });
  function leisteStand() {
    const box = $('.bar .apps'); if (!box) return; const a = aktiv(); let l = [...P.leiste]; if (!l.includes('terminal')) l.push('terminal'); fenster.forEach(f => l.includes(f.app) || l.push(f.app));
    if (eng) { const auf = l.filter(x => fenster.some(f => f.app === x)), fest = ['dateien', 'terminal']; const passt = Math.floor((s.seite === 'links' ? H - 380 : W - 216 - (spiel ? 46 : 0)) / Math.max(52, s.seite === 'links' ? 60 : s.groesse * .84 + 14)) - (P.setups ? 2 : 0); l = [...new Set([...fest, ...auf, ...l])].slice(0, Math.max(3, passt)); }
    box.innerHTML = l.map(x => { const o = fenster.some(f => f.app === x); return `<button class="app${o ? ' offen' : ''}${a && a.app === x ? ' akt' : ''}" data-app="${x}" aria-label="${APPS[x][0]}" ${s.inhalt ? '' : `title="${APPS[x][0]}"`}${s.v.bara && skin !== 'nordlicht' ? ` style="--glut:${APPS[x][2]}"` : ''}><img src="sym/${APPS[x][1]}.svg" alt="" draggable="false">${s.inhalt ? `<em class="dn" aria-hidden="true">${APPS[x][0]}</em>` : ''}${s.namen ? `<span>${APPS[x][0].split(' ').pop().slice(0, 12)}</span>` : s.daneben && !eng ? `<span>${APPS[x][0]}</span>` : ''}</button>`; }).join('') + (P.setups ? Object.keys(P.setups).map((n, i) => `<button class="app buch${n === setup ? ' offen' : ''}" data-setup="${n}" aria-pressed="${n === setup}" aria-label="Setup ${n}" title="Setup ${n}"><i style="background:${['#7a7d2a', '#b8433f'][i % 2]}">${n[0]}</i></button>`).join('') : '');
    lupe();
    const tip = $('.bar .tip'); if (tip) { tip.style.display = ''; const x = tip.getBoundingClientRect(), nach = tip.nextElementSibling?.getBoundingClientRect(); if (box.lastChild.getBoundingClientRect().right > x.left + 1 || nach && x.right > nach.left + 1 || tip.scrollWidth > tip.clientWidth + 1) tip.outerHTML = `<button class="birne" data-birne aria-label="Tipp zeigen">${ic('tipp')}</button>`; }
    const t = $('.top b'); if (t) t.textContent = a ? APPS[a.app][0] : 'Schreibtisch';
  }
  dk.addEventListener('click', e => { const t = q => e.target.closest(q); let b;
    if (t('.bar .st') || t('[data-such]')) startAuf ? startZu() : (klZu(), startmenue(true)); else if (b = t('.bar [data-app]')) appKlick(b.dataset.app);
    else if (t('[data-korb]')) melde('Der Papierkorb ist leer.'); else if (t('[data-kann]')) { gekonnt = true; leiste(); melde('Gemerkt. Dieser Tipp kommt nicht wieder.'); }
    else if (t('[data-birne]')) melde(P.tipp[0].map(x => `<span class="taste">${x}</span>`).join(' ') + ' ' + P.tipp[1]); else if (t('[data-frei]')) { const h = fenster.filter(f => f.fl === flaeche), o = h.some(f => !f.klein); h.forEach(f => { f.klein = o; lege(f); }); malVorn(); }
    else if (startAuf && !t('.sm')) startZu(); });
  function symbole() { $('.auf')?.remove(); $('.demo')?.remove(); const dm = el('<b>Nur eine Demo</b>Das Original kann natürlich viel mehr', 'demo'); dm.style.top = bereich().y + 14 + 'px'; dk.append(dm); const b = bereich(), o = fs.Schreibtisch, d = el(sortiert(o).slice(0, 5).map(n => `<button data-auf="${esc(n)}">${istOrdner(o[n]) ? ordnerbild('#4a8fe7') : blattbild(n)}<span>${esc(n).replace(/\.(?=[^.]*$)/, '<wbr>.')}</span></button>`).join(''), 'auf'); d.style.cssText = `left:${b.x + 12}px;top:${b.y + 12}px`; dk.prepend(d); }
  dk.addEventListener('dblclick', e => { const b = e.target.closest('[data-auf]'); b && oeffne(['Schreibtisch', b.dataset.auf]); });
  dk.addEventListener('click', e => { const b = e.target.closest('[data-auf]'); if (b && (matchMedia('(pointer:coarse)').matches || e.detail === 0)) oeffne(['Schreibtisch', b.dataset.auf]); });

  /* ---- Startmenü */
  const startZu = () => { if (!startAuf) return; startAuf = false; $('.sm')?.remove(); $('.bar .st')?.setAttribute('aria-expanded', 'false'); };
  function startmenue(fokus) {
    klZu();
    $('.sm')?.remove(); startAuf = true; $('.bar .st').setAttribute('aria-expanded', 'true'); const b = volleFlaeche(), a = s.schwebend ? 8 : 0;
    const alle = [...new Set([...P.leiste, ...P.start, ...GRUND])].sort((x, y) => APPS[x][0].localeCompare(APPS[y][0], 'de'));
    const m = el(`<div class="rail">${[['person', 'Konto'], ['ordner', 'Dateien'], ['zahnrad', 'Einstellungen'], ['schloss', 'Sperren'], ['aus', 'Ausschalten']].map(x => `<button data-rail="${x[1]}">${ic(x[0])}${x[1]}</button>`).join('')}</div><input class="fi" placeholder="Lostippen und finden" aria-label="Programme und Dateien suchen" spellcheck="false" autocomplete="off"><div class="az"></div><div class="ks"><h4>${gruss() === 'Hallo' ? 'Guten Tag' : gruss()}</h4><p>${P.name}, heute ist ${new Date().toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })}</p><div class="kg">${P.start.map(x => `<button data-app="${x}" style="--c:${APPS[x][2]}"><img src="sym/${APPS[x][1]}.svg" alt=""><span>${APPS[x][0]}</span></button>`).join('')}</div></div>`, `sm${s.bunt ? ' bu' : ''}${s.gross ? ' gr' : ''}`);
    const br = eng ? b.w - 2 * a : Math.min(s.gross ? 1080 : 804, b.w - 2 * a), ho = Math.min(s.gross ? 720 : 600, b.h - 2 * a);
    const eb = s.inhalt || s.seite === 'links' ? b.y + b.h : H - s.hoehe - s.abstand; Object.assign(m.style, { width: br + 'px', height: ho + 'px', left: (s.seite === 'links' ? b.x + (s.schwebend ? 8 - s.abstand : 0) : b.x + (s.inhalt ? 8 : 0)) + 'px', top: (s.seite === 'oben' ? b.y + a : eb - ho - a) + 'px', borderRadius: s.schwebend ? 'var(--krad)' : s.seite === 'oben' ? '0 0 var(--krad) 0' : `0 ${s.seite === 'links' ? '0' : 'var(--krad)'} 0 0` });
    dk.append(m); const az = m.querySelector('.az'), fi = m.querySelector('.fi'); let wahl = 0, treffer = [];
    const suche = () => { const q = fi.value.trim().toLowerCase(); let h = '', bu = ''; const ks = m.querySelector('.ks'); treffer = [];
      if (!q) for (const x of alle) { const c = APPS[x][0][0].toUpperCase(); if (c !== bu) h += `<p>${bu = c}</p>`; h += `<button data-app="${x}">${`<img src="sym/${APPS[x][1]}.svg" alt="">`}${APPS[x][0]}</button>`; }
      else { const l = alle.filter(x => APPS[x][0].toLowerCase().includes(q)), d = []; const s2 = (o, p) => { for (const k in o) { if (k.toLowerCase().includes(q)) d.push([...p, k]); istOrdner(o[k]) && s2(o[k], [...p, k]); } }; s2(fs, []);
        treffer = [...l.map(x => ({ app: x })), ...d.slice(0, 8).map(p => ({ p }))]; wahl = Math.min(wahl, Math.max(0, treffer.length - 1)); h = treffer.length ? treffer.map((t, i) => (i === 0 && t.app ? '<p>Programme</p>' : t.p && !treffer[i - 1]?.p ? '<p>Dateien</p>' : '') + `<button data-tr="${i}" class="${i === wahl ? 'an' : ''}">${t.app ? `<img src="sym/${APPS[t.app][1]}.svg" alt="">${APPS[t.app][0]}` : `<span style="width:25px;flex:none">${istOrdner(hol(t.p)) ? ordnerbild(s.v.fo) : blattbild(t.p.at(-1))}</span>${esc(t.p.at(-1))}`}</button>`).join('') : '<p>Nichts gefunden</p>'; }
      az.innerHTML = h; };
    const auf = t => { startZu(); if (t.app) { const f = starte(t.app); f.fokus && f.fokus(); } else oeffne(t.p); };
    fi.addEventListener('input', () => { wahl = 0; suche(); }); fi.addEventListener('keydown', e => { e.stopPropagation(); if (e.key === 'Escape') { startZu(); $('.bar .st').focus({ preventScroll: true }); } else if (e.key === 'Enter' && treffer.length) auf(treffer[wahl]); else if (/^Arrow(Up|Down)$/.test(e.key) && treffer.length) { e.preventDefault(); wahl = (wahl + (e.key === 'ArrowDown' ? 1 : -1) + treffer.length) % treffer.length; suche(); } });
    m.addEventListener('click', e => { e.stopPropagation(); let x; if (x = e.target.closest('[data-tr]')) auf(treffer[+x.dataset.tr]); else if (x = e.target.closest('[data-app]')) auf({ app: x.dataset.app });
      else if (x = e.target.closest('[data-rail]')) { const r = x.dataset.rail; startZu(); r === 'Dateien' ? starte('dateien') : r === 'Einstellungen' ? starte('einstellungen') : r === 'Konto' ? melde(`Du bist als ${P.name} angemeldet. Oben auf der Seite wechselst du die Person.`) : sperre(r); } });
    suche(); if (fokus && !matchMedia('(pointer:coarse)').matches) fi.focus({ preventScroll: true });
  }
  let mu; function melde(h) { $('.meld')?.remove(); const m = el(h, 'meld'); m.setAttribute('role', 'status'); const b = bereich(); m.style.bottom = H - b.y - b.h + 16 + 'px'; dk.append(m); clearTimeout(mu); mu = setTimeout(() => m.remove(), 4200); }
  function sperre(r) { const m = el(`<b>${zeit()}</b><span>${r === 'Ausschalten' ? 'So leicht wirst du uns nicht los.' : P.name + ' ist gesperrt.'}</span><button>${r === 'Ausschalten' ? 'Wieder einschalten' : 'Weitermachen'}</button>`, 'sperr'); dk.append(m); const b = m.querySelector('button'); b.onclick = () => m.remove(); b.focus({ preventScroll: true }); }
  /* Spielmodus: Skin, Hintergrund, Ecken und Schatten wechseln sichtbar, Meldungen warten wirklich */
  function spielFeld() {
    if (!spielWin) return; const b = bereich(), n = wartet.length, z = (i, a, c) => `<li>${ic(i)}<span><b>${a}</b>${c}</span></li>`;
    spielWin.innerHTML = `<h4>${ic('spielgeraet')}Spielmodus an<button data-spzu aria-label="Übersicht schließen">${ic('zu')}</button></h4><ul>${z('haken', 'Volle Leistung', 'Der Rechner gibt alles')}${z('haken', 'Effekte aus', 'Keine Schatten, keine runden Ecken')}${z('haken', 'Meldungen warten', n ? `<i>${n === 1 ? '1 wartet' : n + ' warten'} bis nach dem Spiel</i>` : 'Nichts springt ins Bild')}${z('haken', 'Bildschirm bleibt an', 'Auch wenn du nur zuschaust')}${z('haken', 'Eigener Skin', 'Auf Wunsch. Danach kommt deiner zurück.')}</ul><button class="gl" data-spiel>Ausschalten</button><small>Nachgestellt: Dein Rechner bleibt, wie er ist.</small>`;
    spielWin.style.cssText = `bottom:${H - b.y - b.h + 14}px;max-height:${b.h - 24}px`;
  }
  function spielmodus() {
    spiel = !spiel; dk.classList.toggle('ruhig', spiel); $('.spl')?.remove(); $('.meld')?.remove(); $('.post')?.remove();
    if (spiel) {
      spielVor = { skin, eigen, anp }; const neu = skin === 'arena' ? 'kommando' : 'arena'; spielVor.neu = neu; anp = neu === 'arena' ? {} : { bild: 'bg/spiel3.webp' }; setzeSkin(neu, false, false, true);
      spielWin = el('', 'spw'); spielWin.setAttribute('role', 'status'); dk.append(spielWin); spielFeld(); const x = el(`${ic('spielgeraet')}<b>Spielmodus</b>`, 'spl'); dk.append(x); setTimeout(() => x.remove(), 1500);
      spaeter(4000, () => spiel && melden('Lina', 'Nachrichten', 'Skatepark um vier?'));
    } else {
      spielWin?.remove(); spielWin = null; const v = spielVor; spielVor = null; if (v && skin === v.neu) { anp = v.anp; setzeSkin(v.skin, false, v.eigen, true); } else leiste();
      const n = wartet.length; melde(`<b>Spielmodus aus</b><br>Alles wieder wie vorher.${n ? ' Was gewartet hat, kommt jetzt.' : ''}`); wartet.splice(0).forEach(m => melden(...m)); const k = $('.post'), m = $('.meld'); if (k && m) k.style.bottom = parseFloat(m.style.bottom) + m.offsetHeight + 12 + 'px';
    }
  }
  dk.addEventListener('click', e => { if (e.target.closest('[data-spiel]')) spielmodus(); else if (e.target.closest('[data-spzu]')) { spielWin?.remove(); spielWin = null; } });

  /* ---- Skin und Profil */
  const hellauf = c => { const n = parseInt(c.slice(1), 16); return ((n >> 16) * 299 + (n >> 8 & 255) * 587 + (n & 255) * 114) / 1000 > 150 ? '#14171a' : '#ffffff'; };
  function faerbe() {
    const id = skin, g = SK[id], a = anp; s = { ...g }; for (const k of ['hoehe', 'seite', 'grau', 'spiegel']) if (a[k] !== undefined) s[k] = a[k]; if (a.symbole) s.groesse = a.symbole; if (a.schwebend !== undefined) { s.schwebend = a.schwebend; s.abstand = a.schwebend ? 10 : 0; } if (s.seite !== g.seite) { s.suche = 'keine'; s.inhalt = false; }
    const f = {}; if (a.akzent) { const t = hellauf(a.akzent); Object.assign(f, { fa: a.akzent, fat: t, ka: a.akzent, kat: t, bara: a.akzent, fo: a.akzent, sfl: `linear-gradient(color-mix(in srgb,${a.akzent} 82%,#fff),${a.akzent})`, tk: a.akzent, tkt: t }); } if (a.ecken !== undefined) f.frad = f.ecke = a.ecken + 'px'; if (a.grund !== undefined) f.gd = 100 - a.grund + '%'; if (a.schwebend !== undefined) f.barrad = a.schwebend ? '18px' : '0px';
    const v = { ...g.v, ...f }, hell = !s.dunkel, auft = !a.bild && ['milchglas', 'papier', 'weitblick', 'abenteuer', 'feinschliff', 'kacheln', 'tastenkarte', 'werkbank', 'pixelwelt', 'kirschbluete'].includes(id); dk.classList.toggle('lob', s.seite === 'oben'); dk.classList.toggle('klar', !!s.daneben);
    dk.style.cssText = `width:${W}px;height:${H}px;transform:scale(${mass});` + Object.entries(v).map(([k, x]) => `--${k}:${x}`).join(';') + `;--dbg:url(${a.bild || `bg/${id}.svg`});--auft:${auft ? '#16202a' : '#fff'};--aufs:${auft ? '0 0 6px #fffb' : '0 1px 3px #000c'};--k1:${hell ? '20%' : '34%'};--k2:${hell ? '7%' : '15%'};--m1:${s.dunkel || id === 'kacheln' ? '55%' : '48%'};--m2:${s.dunkel || id === 'kacheln' ? '34%' : '36%'};--tb:${hell ? '#1f5fc4' : eigen && P.nerd ? '#5dff95' : '#61a8ff'};--tr:${hell ? '#c4232f' : '#ff8b94'};--tg:${hell ? '#1d7a3a' : '#7bd88f'};color-scheme:${hell ? 'light' : 'dark'}`;
  }
  function setzeSkin(id, sag, mitProfil, behalte) {
    eigen = !!mitProfil; skin = id; if (!behalte) anp = {}; faerbe(); dk.classList.toggle('nerd', !!(eigen && P.nerd)); startZu(); klZu(); leiste(); if (wiT.length) malWi(); symbole(); fenster.forEach(f => { (f.neu2 || f.neu)(); lege(f); }); malVorn(); spielFeld(); if (sag && beiSkin) beiSkin(id);
  }
  function setzeProfil(id) {
    profil = id; P = PROFILE[id]; fs = structuredClone(P.fs); fenster.forEach(f => { f.ende && f.ende(); f.el.remove(); }); fenster = []; startZu(); gekonnt = spiel = wink = false; setup = ''; flaeche = 1; wartet = []; klZu(); letztes = null; anp = {}; gestellt = {}; ablage = [...KOPIERT[id].map(t => ({ t })), { b: 'bg/glas.svg' }]; aufgaben = [['Kresse gießen', true], ['Rucksack packen', false], ['Oma anrufen', false]]; timer = { ganz: 300, rest: 300, an: 0 }; ki = { stufe: 'aus', ordner: ['Dokumente'], log: [] }; uhren.forEach(clearTimeout); uhren = []; dk.classList.remove('ruhig'); spielWin?.remove(); spielWin = spielVor = null; $('.spl')?.remove(); $('.meld')?.remove(); $('.post')?.remove();
    skin = P.skin; wiAnfang(); setzeSkin(skin, false, true); if (!eng) { const x = WTISCH[id]; if (x) { wiHin(x[0], 'ru', 12, 12, x[2], x[1]); ordne(); } } P.auf.slice(eng ? -1 : 0).forEach(([a, p, pl, tippe]) => starte(a, p ? p.split('/') : null, eng ? 'oben' : pl, tippe)); if (P.setups) setzeSetup('Arbeit'); plan = P.post || null; if (sichtbar) post_();
  }
  /* Meldungen erst schicken, wenn jemand hinsieht */
  let sichtbar = false; const post_ = () => { plan?.forEach(([ms, ...m]) => spaeter(ms, () => melden(...m))); plan = null; };
  new IntersectionObserver(e => { sichtbar = e.at(-1).isIntersecting; if (sichtbar) post_(); }, { threshold: .45 }).observe(wurzel);
  const taste = k => { const t = { Q: 'Q', W: 'W', A: 'A', S: 'S', ARROWLEFT: 'links', ARROWRIGHT: 'rechts', ARROWUP: 'oben', ARROWDOWN: 'unten' }[k.toUpperCase()]; if (t) { schieb(t); return true; } if (k.toUpperCase() === 'F') { spielmodus(); return true; } if (k.toUpperCase() === 'E') { starte('dateien'); return true; } if (k.toUpperCase() === 'T') { starte('terminal').fokus(); return true; } if (k.toUpperCase() === 'Y') { starte('skins'); return true; } const z = { V: zeigAblage, C: zeigZeit, I: fensterEinst, J: zeigKi }[k.toUpperCase()]; if (z) { z(); return true; } };
  dk.addEventListener('keydown', e => { if (kl?.n === 'ablage' && /^[1-9]$/.test(e.key) && !e.target.matches('input,textarea')) { e.preventDefault(); e.stopImmediatePropagation(); fuegeEin(e.key - 1); } else if (kl?.n === 'ablage' && e.key.toLowerCase() === 'f' && !e.ctrlKey && !e.metaKey && !e.target.matches('input,textarea')) { e.preventDefault(); e.stopImmediatePropagation(); const z = document.activeElement?.closest?.('.abz'); halteFest(z ? [...z.parentNode.querySelectorAll('.abz')].indexOf(z) : 0); } else if (e.key === 'Enter' && e.target.matches('.uz')) zeigZeit(); });
  dk.addEventListener('keydown', e => { if (e.key === 'Escape') { if (startAuf || kl) { startZu(); klZu(); e.stopPropagation(); } return; } if (e.target.closest('input,textarea,select,[contenteditable]') || e.ctrlKey || e.altKey || e.metaKey) return; if (taste(e.key)) { e.preventDefault(); e.stopPropagation(); } });
  dk.tabIndex = -1; dk.addEventListener('pointerdown', e => { if (!e.target.closest('button,input,textarea,select,label,[contenteditable],.sh,.kl')) dk.focus({ preventScroll: true }); });
  new ResizeObserver(messe).observe(wurzel); messe(); setInterval(() => { const u = $('.bar .uhr span'), t = $('.uz'); if (u) u.textContent = zeit(); if (t) t.innerHTML = tag() + '&nbsp; ' + zeit(); const w = wiT.find(w => w.art === 'uhr'); if (w && !w.el.innerHTML.includes(`<b>${zeit()}`)) malWi('uhr'); }, 5000);
  return { skin: setzeSkin, profil: setzeProfil, starte, startmenue: () => startAuf ? startZu() : startmenue(true), taste, spielmodus, messe, zahl: () => fenster.length, melden, zeig: n => { if (n === 'ablage' && !schreibplatz()) starte('editor', null, eng ? 'hoch' : ''); if (n === 'einstellungen') return fensterEinst(); if (kl?.n !== n) ({ ablage: zeigAblage, zeit: zeigZeit, ki: zeigKi })[n](); }, setup: n => P.setups && setzeSetup(n), get aktuell() { return skin; } };
};
window.OFADesk.PROFILE = PROFILE;
})();
