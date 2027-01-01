"""Diktieren: Sprache aufnehmen und auf diesem Rechner in Text verwandeln. Nichts davon verlässt den Rechner.

Es gibt zwei Spracherkennungen, Parakeet und Whisper. Beschreibung, Umfang und Empfehlung stehen in daten/diktatmodelle.txt.
Rastona lädt eine davon erst, wenn jemand diktieren will und zustimmt. Jede Datei hat eine feste Prüfsumme; stimmt sie nicht,
wird die Datei verworfen. MODELL ist parakeet oder whisper; fehlt es, gilt das vorgeschlagene (siehe wahl()).

  python3 -m rastona.diktat modelle            zeigt, was es gibt, was hier läuft und was Rastona empfiehlt
  python3 -m rastona.diktat empfehlung         nennt nur die Kennung der Empfehlung
  python3 -m rastona.diktat laden [MODELL]     lädt die Bausteine und meldet den Fortschritt in Prozent
  python3 -m rastona.diktat hoere SPRACHE [MODELL]
                                             liest 16-kHz-Ton (s16le, mono) von der Eingabe und gibt den Text aus
  python3 -m rastona.diktat bleibe SPRACHE MODELL
                                             dasselbe für mehrere Diktate, siehe bleibe()
"""
import functools
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path

LISTE = Path(__file__).resolve().parent / "daten/diktatmodelle.txt"
VORSCHLAG = Path("/etc/rastona/diktatmodell")       # Wahl beim Einrichten des Rechners, gilt für alle Konten

FASSUNG = "1.5.1"
# Fertig übersetztes whisper.cpp (pywhispercpp, MIT) von PyPI: (Python, Prozessor) -> (Ordner, SHA-256)
RAEDER = {
    ("cp310", "aarch64"): ("1a/8b/553ff688b60daac2ad5ae9cef128b30e75e08d96b39b53b5476e4a49385e", "951089b6710bf38cba2e5a6ba2d1a7f9fd27819c981a028f1a66583759aa11be"),
    ("cp310", "x86_64"): ("fb/08/6efb2c8e1aadf23d5b49f35dbc41ee05ff0e223454c0b42eaa4d88ca4083", "9b2f6187ad8d3d49565fe5e0acc60060126cc8c2ac6feedbad75d1bc46c16f74"),
    ("cp311", "aarch64"): ("5a/4e/56ac240c213086272e688b24ca7dc757965c56481c4604528b68f4c90082", "3fd5ce38397f27e1173423f82f14089da2f61a45b2f1fb307a943765f5c56b3e"),
    ("cp311", "x86_64"): ("72/dc/fb7a441ea45bcc3449f06ad3d6f7f8c6c0705e4a3d62a70f0635c83481b7", "a70839d9a1f569e1e5424f27ed01a32133d658beae4cd1459eb39de1e0483bba"),
    ("cp312", "aarch64"): ("de/90/c3d8f6f76c9ce6b71aa4aca6d6baf063c1f75189b5788546707fa4e5dee5", "2f28d7543173082c9d953314ce752588d87a1a2f59a7da440422530480cb4b6a"),
    ("cp312", "x86_64"): ("fe/e2/0509ccac8e2c89489a1b800aa0e45a79ff3a3c86cb7c0a335c81bbebc89b", "973eafb3c27f4bc67f5e13f92491f91cee4ae0dd2d50c1b19c610f34c9ded9d8"),
    ("cp313", "aarch64"): ("24/27/a3aa9b10e920f136e34ba554e5acbde9883631998286f84b8e347f79a7ad", "28e0499f88354abbc2c5e60e4e645fe417c43349435f23166b4c115f6f295de1"),
    ("cp313", "x86_64"): ("39/d6/157f5c0b4b35a8671570a93228bb63eb9cc3fa3bd1c35f2e66375f35889c", "3078c551ae2ee638292333eaa982481c1118306971e4bbe376a24fedf759acf1"),
    ("cp314", "aarch64"): ("79/1c/a4a3b2a19610c0b66d495b786105e1876968f3e6b7183375b7f910aee353", "39813f1cd3b310c32bc98930f0547c8b2d63d17c8dabd21ec19c4ab23d2c7059"),
    ("cp314", "x86_64"): ("c8/7f/bee4244647d2cb4ac9cd5a0ff678e5f835b46e3282602421043a869ee828", "fb9d0ba10ddb7414ec0ce6f8c56d8cb3c0b156e6e68e771418a363af6891b321"),
    ("cp315", "aarch64"): ("63/8c/993c27be3afb83797ee823944505bc1a59003900aaed8b8919bb4dfbed99", "75ec2888b5bc2a2adde1d452085e136ee0f77ca7e8f5020fd9bd1455f236c07f"),
    ("cp315", "x86_64"): ("b4/d0/6c291bb5c670efae3c3a626aeecdbae1320087a63e985d6f36ec8eae89b1", "3ea09913a894f7aef62674de7ec0083f50f6977f92817867e969a12ae546f28a"),
    ("cp39", "aarch64"): ("65/e9/d65bd34ba5cc21788c6005ce32c500ae0cf7ebcf60f838a99e5fc5aa2b9f", "c8aa0de63dffb5de307041fcd0a0acf4d28504a41c120535bd82cc3894a18b7b"),
    ("cp39", "x86_64"): ("60/10/9a486c08a6f662f6ac1fc65a5f2e0f0bf9b592700611be27a3e9c29c766b", "0c55b62a5edfd3d1b1e21c4492d80201c340a70fc23754503506f97010092f6e"),
}
MODELL = ("https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-small-q5_1.bin",
          "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb", 190085487)
RADGROESSE = 4_700_000
PARAKEET = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx/resolve/14bad591109f9512ad41f964d38c55b3c5d4a67e/"
# parakeet-tdt-0.6b-v3 von NVIDIA (CC-BY-4.0), nach ONNX übertragen von istupakov: Name -> (SHA-256, Größe)
TEILE = {
    "encoder-model.int8.onnx": ("9aae7296cc0207f48dab8f983a8a359ec21cf7bdc224d0e70af1a817681cc441", 636386400),
    "decoder_joint-model.int8.onnx": ("4a4a463225c6fb65618ce2d26b4a38e825a372a170b7dcbc1cd23a3e6d6dc5b0", 23543873),
    "nemo128.onnx": ("52a876971ab68a567d3654ae5790234601146ca2808381204e00fdc5b99a3c07", 138778),
    "vocab.txt": ("d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d", 93939),
}
# Der Motor dazu, onnxruntime (MIT) von PyPI. Ältere Python-Fassungen bekommen Whisper.
# Nicht ohne Prüfung anheben: Spätestens ab 1.30 melden die fertigen Pakete ihre Nutzung an Microsoft (mobile.events.data.microsoft.com).
# 1.28.0 enthält diesen Teil nicht.
MOTOR = "1.28.0"
MOTOREN = {
    ("cp311", "aarch64"): ("ea/97/b7ce1bc8bb6048b5fe9129f55d6506dc19499068ef2e0a0af1ae3c8aa4e7", "8d66f9ceb29909c70839e4e4fb3435c7b490050d8f162bd5f3aba4ca01ee517f"),
    ("cp311", "x86_64"): ("f3/17/4e5ecd8764f87573c495d834ce79e61ecca47f7a01d1e444a606e570edcb", "a166b78ee04f3a37fa1ef82034b6a3ce96d9684e582d4d30b296de83e9998bb5"),
    ("cp312", "aarch64"): ("28/5b/1d77e62097fdbe07e2dc827f389b1c4c0c275f6fab0369a8f46d2461af27", "4e81a23df16e7acb9d51b06d30cc098e49315ef9180f97bc2221d167b4b04d9c"),
    ("cp312", "x86_64"): ("95/df/5486ab03e9be288d5268867054c8b04bebcf95bfd12e801c05cc67703dab", "0a83bdb70d143cede762b677789bf2a7acca54b3fb82565601d5c30695aa933c"),
    ("cp313", "aarch64"): ("c0/23/b46045c3bf67a9cf54c12f5df0f018a422c65fbb9d6072b10071bebfaae2", "f649dd6f6452d12a8059888aa489fe519e062e18793dac72b9efa0f9fdb64135"),
    ("cp313", "x86_64"): ("78/b6/8c5396e7894e77c5a7d1e026f3acb9dd39c4b5644e412e37a0055eaa3bc5", "54fa221d669282bd8f582708ce4c96010a7e9fb0661f9006b37fe2fedafb73fe"),
    ("cp314", "aarch64"): ("3f/e9/139180b4dd810329aaa42c238b4e6383c906202d98609ae29d66eb7c32b1", "bc2565e487b4896fb988d6383577d875d958e071fc5f6c3550bd5d02ae98264b"),
    ("cp314", "x86_64"): ("03/88/9432428273356ad3c8aa01f52c1b3e7f53c4c0192748f41ad983872b436b", "6afdc83f1317c136e92fc29f5ee9f058de59d87c0b22cee3fdbfbaa0ccc2098a"),
}
MOTORGROESSE = 19_200_000
STUECK = 30         # so viele Sekunden Ton rechnet Parakeet höchstens auf einmal; der Speicherbedarf wächst sonst mit
AUFNAHME = ["parec", "--raw", "--format=s16le", "--rate=16000", "--channels=1", "--latency-msec=50"]


def ordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/diktat"


def rad(modell="whisper"):
    """Das passende Paket für dieses Python und diesen Prozessor oder None."""
    return (MOTOREN if modell == "parakeet" else RAEDER).get((f"cp{sys.version_info[0]}{sys.version_info[1]}", platform.machine()))


@functools.lru_cache
def geht(modell):
    """Die fertigen Pakete brauchen glibc ab 2.28; auf Alpine gibt es deshalb keine Spracherkennung."""
    art, fassung = platform.libc_ver()
    return rad(modell) is not None and art == "glibc" and tuple(map(int, re.findall(r"\d+", fassung)[:2])) >= (2, 28)


def arbeitsspeicher():
    """So viel hat der Rechner, in MB. Ein Rechner mit 8 GB meldet meist 7600 bis 7900."""
    try:
        return int(re.search(r"^MemTotal:\s*(\d+)", Path("/proc/meminfo").read_text(), re.M)[1]) // 1024
    except (OSError, TypeError):
        return 0


def modelle():
    """Was auf diesem Rechner läuft, das Anspruchsvollste zuerst."""
    aus = []
    for zeile in LISTE.read_text("utf-8").splitlines():
        t = [x.strip() for x in zeile.split("|")]
        if len(t) == 6 and not zeile.startswith("#") and geht(t[0]):
            aus.append({"id": t[0], "name": t[1], "text": t[2], "mb": int(t[3]), "ram": int(t[4]), "ab": int(t[5])})
    return aus


def empfehlung(ram=None):
    ram = arbeitsspeicher() if ram is None else ram
    return next((m["id"] for m in modelle() if ram >= m["ab"]), "whisper")


def wahl(eigene=""):
    """Welche Spracherkennung gilt: die eigene Einstellung, die Wahl beim Einrichten, eine schon geladene, die Empfehlung."""
    da = [m["id"] for m in modelle()]
    try:
        vorschlag = VORSCHLAG.read_text("utf-8").strip()
    except (OSError, ValueError):
        vorschlag = ""
    for k in (eigene, vorschlag):
        if k in da:
            return k
    gut = empfehlung()
    return next((k for k in (gut, *da) if bereit(k)), gut)


def orte(modell):
    """Ordner des Motors und des Modells."""
    o, py = ordner(), sys.version_info[1]
    return (o / f"onnxruntime-{MOTOR}-{py}", o / "parakeet") if modell == "parakeet" else (o / f"whisper-{FASSUNG}-{py}", o / "modell.bin")


def bereit(modell):
    motor, m = orte(modell)
    return motor.is_dir() and (all((m / n).is_file() for n in TEILE) if modell == "parakeet" else m.is_file())


def hole(adresse, ziel, summe, melde):
    """Lädt eine Datei neben ihr Ziel und benennt sie erst nach geprüfter Prüfsumme um."""
    teil = ziel.with_suffix(".teil")
    h = hashlib.sha256()
    with urllib.request.urlopen(adresse, timeout=30) as quelle, open(teil, "wb") as f:
        while stueck := quelle.read(1 << 18):
            f.write(stueck)
            h.update(stueck)
            melde(len(stueck))
    if h.hexdigest() != summe:
        teil.unlink()
        raise ValueError("Die geladene Datei ist nicht die erwartete.")
    teil.replace(ziel)


def laden(modell):
    if not geht(modell):
        raise ValueError("Für diesen Rechner gibt es noch keine Spracherkennung.")
    if not importlib.util.find_spec("numpy"):
        raise ValueError("Es fehlt der Baustein numpy. „rastona pruefen“ im Terminal nennt den Befehl dafür.")
    o = ordner()
    o.mkdir(parents=True, exist_ok=True)
    motor, m = orte(modell)
    py, prozessor = f"cp{sys.version_info[0]}{sys.version_info[1]}", platform.machine()
    pfad, summe = rad(modell)
    if modell == "parakeet":
        paket, gross = f"onnxruntime-{MOTOR}-{py}-{py}-manylinux_2_27_{prozessor}.manylinux_2_28_{prozessor}.whl", MOTORGROESSE
        m.mkdir(exist_ok=True)
        dateien = [(PARAKEET + n, m / n, *t) for n, t in TEILE.items()]
    else:
        paket, gross = f"pywhispercpp-{FASSUNG}-{py}-{py}-manylinux_2_27_{prozessor}.manylinux_2_28_{prozessor}.whl", RADGROESSE
        dateien = [(MODELL[0], m, MODELL[1], MODELL[2])]
    dateien = [d for d in dateien if not d[1].is_file()]        # beim zweiten Versuch fehlt nur noch der Rest
    alles = sum(d[3] for d in dateien) + (0 if motor.is_dir() else gross)
    if shutil.disk_usage(o).free < alles + (0 if motor.is_dir() else 4 * gross) + 200_000_000:
        raise ValueError(f"Auf der Platte ist zu wenig Platz. Rastona braucht dafür etwa {alles // 1_000_000 + 300} MB.")
    fertig, letzter = 0, -1

    def melde(n):
        nonlocal fertig, letzter
        fertig += n
        p = min(100 * fertig // alles, 99)
        if p != letzter:
            letzter = p
            print(p, flush=True)
    if not motor.is_dir():
        datei = o / f"{modell}.whl"
        hole(f"https://files.pythonhosted.org/packages/{pfad}/{paket}", datei, summe, melde)
        neu = motor.with_name(motor.name + ".neu")
        shutil.rmtree(neu, ignore_errors=True)
        with zipfile.ZipFile(datei) as z:
            z.extractall(neu)
        neu.rename(motor)
        datei.unlink()
    for adresse, ziel, pruef, _ in dateien:
        hole(adresse, ziel, pruef, melde)
    print(100, flush=True)


def loesche(modell):
    """Nimmt eine geladene Spracherkennung wieder weg; sie lässt sich jederzeit neu laden."""
    motor, m = orte(modell)
    shutil.rmtree(motor, ignore_errors=True)
    if m.is_dir():
        shutil.rmtree(m)
    for rest in (m, m.with_suffix(".teil"), ordner() / f"{modell}.whl", ordner() / f"{modell}.teil"):       # auch halb Geladenes
        rest.unlink(missing_ok=True)
    shutil.rmtree(motor.with_name(motor.name + ".neu"), ignore_errors=True)


def stuecke(ton):
    """Teilt langen Ton an der leisesten Stelle zwischen der 20. und der 30. Sekunde."""
    import numpy as np
    while len(ton) > STUECK * 16000:
        ab, fenster = (STUECK - 10) * 16000, 3200
        laut = np.square(ton[ab:STUECK * 16000]).reshape(-1, fenster // 2).sum(1)
        schnitt = ab + (int((laut[:-1] + laut[1:]).argmin()) + 1) * fenster // 2
        yield ton[:schnitt]
        ton = ton[schnitt:]
    yield ton


def parakeet():
    """Lädt das Modell und gibt die Funktion zurück, die Ton in Text verwandelt."""
    motor, m = orte("parakeet")
    sys.path.insert(0, str(motor))
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"       # wirkt erst bei neueren Fassungen, schadet hier nicht
    import numpy as np
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.enable_cpu_mem_arena = False      # gibt den Speicher nach jedem Diktat zurück
    o.log_severity_level = 3
    klang, hoerer, schreiber = (ort.InferenceSession(str(m / n), o, providers=["CPUExecutionProvider"])
                                for n in ("nemo128.onnx", "encoder-model.int8.onnx", "decoder_joint-model.int8.onnx"))
    silben = [z.rsplit(" ", 1)[0] for z in (m / "vocab.txt").read_text("utf-8").splitlines()]
    leer = silben.index("<blk>")
    form = {i.name: i.shape for i in schreiber.get_inputs()}

    def lies(ton):
        ton = np.concatenate([ton, np.zeros(8000, np.float32)])     # ohne eine halbe Sekunde Stille am Ende leidet das letzte Wort
        merkmale, laenge = klang.run(["features", "features_lens"], {"waveforms": ton[None], "waveforms_lens": np.array([len(ton)])})
        bild, laenge = hoerer.run(["outputs", "encoded_lengths"], {"audio_signal": merkmale, "length": laenge})
        stand = [np.zeros((form[k][0], 1, form[k][2]), np.float32) for k in ("input_states_1", "input_states_2")]
        aus, i, mal = [], 0, 0
        # Der Schreiber nennt je Schritt eine Silbe (oder keine) und wie weit es danach weitergeht.
        while i < min(int(laenge[0]), bild.shape[2]):
            wert, *neu = schreiber.run(["outputs", "output_states_1", "output_states_2"], {
                "encoder_outputs": bild[:, :, i:i + 1], "targets": np.array([[aus[-1] if aus else leer]], np.int32),
                "target_length": np.array([1], np.int32), "input_states_1": stand[0], "input_states_2": stand[1]})
            wert = wert.ravel()
            silbe, weiter = int(wert[:len(silben)].argmax()), int(wert[len(silben):].argmax())
            if silbe != leer:
                aus.append(silbe)
                stand, mal = neu, mal + 1
            if weiter or silbe == leer or mal == 10:
                i, mal = i + (weiter or 1), 0
        return "".join(silben[s] for s in aus).replace("▁", " ").strip()
    return lambda ton: " ".join(t for t in map(lies, stuecke(ton)) if t)


def whisper(sprache, schnell=False):
    motor, m = orte("whisper")
    sys.path.insert(0, str(motor))
    import _pywhispercpp as w
    import numpy as np
    c = w.whisper_init_from_file_with_params(str(m), w.whisper_context_default_params())

    def lies(ton):
        ton = np.concatenate([ton, np.zeros(max(16000 * 5 // 4 - len(ton), 3200), np.float32)])
        p = w.whisper_full_default_params(w.whisper_sampling_strategy.WHISPER_SAMPLING_GREEDY)
        p.language = sprache
        p.n_threads = min(os.cpu_count() or 2, 8)
        p.no_timestamps = True
        if schnell:             # sonst rechnet Whisper immer für 30 Sekunden; 50 Schritte sind eine Sekunde, mit weniger Luft leidet der Text
            p.audio_ctx = min(1500, max(384, len(ton) * 75 // 16000 + 64))
        p.print_progress = p.print_realtime = p.print_timestamps = False
        if w.whisper_full(c, p, ton, len(ton)):
            raise RuntimeError("Die Spracherkennung ist gescheitert.")
        teile = [w.whisper_full_get_segment_text(c, i) for i in range(w.whisper_full_n_segments(c))]
        text = "".join(t.decode("utf-8", "replace") if isinstance(t, bytes) else t for t in teile).strip()
        # Geräusche beschreibt Whisper in Klammern, etwa [Musik].
        return "" if text[:1] in "[(*" and text[-1:] in "])*" else text
    return lies


def erkenner(modell, sprache, schnell=False):
    lies = parakeet() if modell == "parakeet" else whisper(sprache, schnell)
    import numpy as np

    def hoere(daten):
        ton = np.frombuffer(daten[:len(daten) // 2 * 2], np.int16).astype(np.float32) / 32768
        if len(ton) < 4800 or np.abs(ton).max() < .004:     # zu kurz oder Stille: Whisper erfindet sonst Text
            return ""
        return lies(ton)
    return hoere


def bleibe(sprache, modell, ein, aus, schnell=False):
    """Lädt einmal und beantwortet dann jedes Diktat. Hinein: vier Bytes Länge (little endian) und der Ton. Heraus: je eine Zeile JSON mit „text“ oder „fehler“.

    Rastona startet das beim Drücken der Tasten, damit das Laden schon während des Sprechens läuft. Es endet mit der Eingabe.
    schnell: für kurze Stücke laufender Sprache (Live-Untertitel), etwas ungenauer.
    """
    hoere = erkenner(modell, sprache, schnell)
    while len(kopf := ein.read(4)) == 4:
        daten = ein.read(struct.unpack("<I", kopf)[0])
        try:
            antwort = {"text": hoere(daten)}
        except Exception as e:      # auch Fehler aus onnxruntime; das nächste Diktat kann wieder gelingen
            antwort = {"fehler": str(e)[-400:] or type(e).__name__}
        print(json.dumps(antwort, ensure_ascii=False), file=aus, flush=True)


def main(a):
    if a[:1] == ["modelle"]:
        gut = empfehlung()
        for m in modelle():
            print(f"{'*' if m['id'] == gut else ' '} {m['id']:9} {m['mb']:4} MB  {'geladen' if bereit(m['id']) else 'nicht geladen'}  {m['text']}")
        print(f"* empfohlen für diesen Rechner mit {round(arbeitsspeicher() / 1000)} GB Arbeitsspeicher")
    elif a[:1] == ["empfehlung"]:
        print(empfehlung())
    elif a[:1] == ["laden"]:
        laden(a[1] if len(a) > 1 else wahl())
    elif a[:1] == ["hoere"] and len(a) > 1:
        print(erkenner(a[2] if len(a) > 2 else wahl(), a[1])(sys.stdin.buffer.read()))
    elif a[:1] == ["bleibe"] and (len(a) == 3 or len(a) == 4 and a[3] == "schnell"):
        bleibe(a[1], a[2], sys.stdin.buffer, sys.stdout, len(a) == 4)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:      # onnxruntime hat eigene Fehlerklassen
        print(str(e) or type(e).__name__, file=sys.stderr)
        sys.exit(1)
