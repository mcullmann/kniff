"""Diktieren: Sprache aufnehmen und auf diesem Rechner in Text verwandeln. Nichts davon verlässt den Rechner.

Das Sprachmodell (Whisper, etwa 195 MB) lädt Kniff erst, wenn jemand diktieren will und zustimmt. Jede Datei hat eine
feste Prüfsumme; stimmt sie nicht, wird die Datei verworfen.

  python3 -m kniff.diktat laden            lädt die Bausteine und meldet den Fortschritt in Prozent
  python3 -m kniff.diktat hoere SPRACHE    liest 16-kHz-Ton (s16le, mono) von der Eingabe und gibt den Text aus
"""
import hashlib
import importlib.util
import os
import platform
import sys
import urllib.request
import zipfile
from pathlib import Path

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
AUFNAHME = ["parec", "--raw", "--format=s16le", "--rate=16000", "--channels=1", "--latency-msec=50"]


def ordner():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "kniff/diktat"


def rad():
    return RAEDER.get((f"cp{sys.version_info[0]}{sys.version_info[1]}", platform.machine()))


def bereit():
    return (ordner() / "modell.bin").is_file() and (ordner() / f"whisper-{FASSUNG}-{sys.version_info[1]}").is_dir()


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


def laden():
    if not rad():
        raise ValueError("Für diesen Rechner gibt es noch keine Spracherkennung.")
    if not importlib.util.find_spec("numpy"):
        from kniff import system
        raise ValueError("Es fehlt der Baustein numpy. " + (system.befehl_fuer([b for b in system.bausteine() if b["probe"] == "py:numpy"]) and "„kniff pruefen“ im Terminal nennt den Befehl dafür."))
    o = ordner()
    o.mkdir(parents=True, exist_ok=True)
    fertig, letzter = 0, -1

    def melde(n):
        nonlocal fertig, letzter
        fertig += n
        p = min(100 * fertig // (MODELL[2] + RADGROESSE), 99)
        if p != letzter:
            letzter = p
            print(p, flush=True)
    pfad, summe = rad()
    py = f"cp{sys.version_info[0]}{sys.version_info[1]}"
    prozessor = platform.machine()
    datei = o / "whisper.whl"
    hole(f"https://files.pythonhosted.org/packages/{pfad}/pywhispercpp-{FASSUNG}-{py}-{py}-manylinux_2_27_{prozessor}.manylinux_2_28_{prozessor}.whl",
         datei, summe, melde)
    ziel = o / f"whisper-{FASSUNG}-{sys.version_info[1]}"
    with zipfile.ZipFile(datei) as z:
        z.extractall(ziel.with_suffix(".neu"))
    ziel.with_suffix(".neu").rename(ziel)
    datei.unlink()
    hole(MODELL[0], o / "modell.bin", MODELL[1], melde)
    print(100, flush=True)


def hoere(sprache, daten):
    sys.path.insert(0, str(ordner() / f"whisper-{FASSUNG}-{sys.version_info[1]}"))
    import _pywhispercpp as w
    import numpy as np
    ton = np.frombuffer(daten[:len(daten) // 2 * 2], np.int16).astype(np.float32) / 32768
    if len(ton) < 4800 or np.abs(ton).max() < .004:     # zu kurz oder Stille: Whisper erfindet sonst Text
        return ""
    ton = np.concatenate([ton, np.zeros(max(16000 * 5 // 4 - len(ton), 3200), np.float32)])
    c = w.whisper_init_from_file_with_params(str(ordner() / "modell.bin"), w.whisper_context_default_params())
    p = w.whisper_full_default_params(w.whisper_sampling_strategy.WHISPER_SAMPLING_GREEDY)
    p.language = sprache
    p.n_threads = min(os.cpu_count() or 2, 8)
    p.no_timestamps = True
    p.print_progress = p.print_realtime = p.print_timestamps = False
    if w.whisper_full(c, p, ton, len(ton)):
        raise RuntimeError("Die Spracherkennung ist gescheitert.")
    teile = [w.whisper_full_get_segment_text(c, i) for i in range(w.whisper_full_n_segments(c))]
    text = "".join(t.decode("utf-8", "replace") if isinstance(t, bytes) else t for t in teile).strip()
    # Geräusche beschreibt Whisper in Klammern, etwa [Musik].
    return "" if text[:1] in "[(*" and text[-1:] in "])*" else text


if __name__ == "__main__":
    try:
        if sys.argv[1] == "laden":
            laden()
        else:
            print(hoere(sys.argv[2], sys.stdin.buffer.read()))
    except (OSError, ValueError, RuntimeError, ImportError) as e:
        print(e, file=sys.stderr)
        sys.exit(1)
