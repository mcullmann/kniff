"""KI-Helfer einrichten: Welche gibt es, welche sind da, was fehlt noch? Ohne Qt; läuft als „rastona ki einrichten NAME“ in einem Terminal.

Installiert wird mit dem Programm des Herstellers, ohne Verwaltungsrechte und erst nach einem Ja. Anmeldungen führt der Helfer selbst:
Rastona sieht weder Passwörter noch Schlüssel und speichert sie nicht.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from . import ki


def heimname(z):
    return z["name"].lower().replace(" ", "-")


def stand(kennung, stufe="reden"):
    """Was von einem Helfer schon da ist: {installiert, angemeldet: "ja" | "nein" | "unklar"}. In „Alles“ gilt die Anmeldung außerhalb von Rastona."""
    z = ki.HELFER[kennung]
    da = shutil.which(z["befehl"], path=ki.suchpfad()) is not None
    wo = Path.home() if stufe == "alles" else Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "rastona/ki" / heimname(z)
    if any(os.environ.get(k) for k in z["schluessel"]) or z["ausweis"] and (wo / z["ausweis"]).is_file():
        an = "ja"
    else:
        an = "nein" if z["ausweis"] else "unklar"
    return {"installiert": da, "angemeldet": an}


def frage(text):
    """Ja nur, wenn jemand es wirklich tippt."""
    try:
        return input(f"{text} [j/n] ").strip().lower() in ("j", "ja", "y", "yes")
    except EOFError:
        return False


def fett(text):
    print(f"\n\033[1m{text}\033[0m")


def sag(text):
    """Bricht Zeilen zwischen den Wörtern um."""
    breite = max(30, min(90, shutil.get_terminal_size().columns - 1))
    print("\n".join(textwrap.fill(z, breite, break_long_words=False, break_on_hyphens=False) if not z.startswith(" ") else z for z in text.split("\n")))


def lade(adresse, ziel):
    """Holt das Installationsprogramm als Ganzes. Erst danach startet es: Bricht die Verbindung ab, läuft kein halbes."""
    r = subprocess.run(["curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", "60", "--max-filesize", "5M", "-o", str(ziel), adresse],
                       capture_output=True, text=True)
    if r.returncode:
        raise ki.Nein(f"Das Installationsprogramm ließ sich nicht laden. Bist du mit dem Internet verbunden?\n({r.stderr.strip()[:200]})")
    if not ziel.read_bytes().startswith(b"#!"):
        raise ki.Nein("Unter der Adresse liegt gerade kein Installationsprogramm. Versuche es später noch einmal oder sieh auf der Webseite nach.")


def installiere(z):
    if not shutil.which("curl"):        # damit laden die Programme der Hersteller den Rest
        from . import system
        holen = system.HOLEN.get(system.familie())
        raise ki.Nein("Dafür fehlt das kleine Programm „curl“." + (f" Hol es in einem Terminal auf diesem Rechner, dann versuche es noch einmal:\n\n  {holen} curl" if holen else ""))
    with tempfile.TemporaryDirectory(prefix="rastona-ki-") as o:
        d = Path(o) / "installieren.sh"
        lade(z["skript"], d)
        code = subprocess.call(["bash", str(d)], cwd=Path.home(), env={**os.environ, "PATH": ki.suchpfad(), "CODEX_NON_INTERACTIVE": "1"})
    if not shutil.which(z["befehl"], path=ki.suchpfad()):
        raise ki.Nein(f"Das hat nicht geklappt: {z['name']} ist nicht da" + (f" (Fehler {code})" if code else "") + f". Oben steht vielleicht, warum. Mehr dazu: {z['seite']}")


def rastona(*a):
    return [sys.executable, "-m", "rastona", "ki", *a]


def einrichten(kennung):
    from .__main__ import rufe
    z = ki.HELFER[kennung]
    print(f"\033]0;{z['name']} einrichten\a", end="")
    fett(f"{z['name']} einrichten")
    sag(f"{z['text']} Kommt von {z['von']}.\n{z['konto']}")
    e = ki.einstellung()
    s = stand(kennung, e["stufe"])

    fett("Schritt 1 von 2: Installieren")
    if s["installiert"]:
        sag(f"{z['name']} ist schon da.")
    else:
        sag(f"Das Installationsprogramm kommt von {z['von']}:\n\n  {z['skript']}\n\n"
              "Es darf in deinem Ordner dasselbe wie du, aber nichts am System ändern. Rastona kann nicht prüfen, was darin steht.\n"
              f"Mach also nur weiter, wenn du {z['von']} vertraust.\n")
        if not frage("Jetzt installieren?"):
            sag("Gut, es bleibt alles, wie es war.")
            return 0
        print()
        installiere(z)
        ki.schreibe_protokoll(f"{z['name']} installiert mit {z['skript']}")
        rufe("NeuLesen")
        sag(f"\n{z['name']} ist installiert.")
    if e["helfer"] != kennung:
        ki.setze("ki.helfer", kennung, "claude")

    fett("Schritt 2 von 2: Anmelden")
    grund = "" if e["stufe"] == "alles" else ki.kasten_geht()
    if grund:
        raise ki.Nein(grund + " Ohne sie startet der Helfer nur in der Stufe „Alles“.")
    if s["angemeldet"] == "ja":
        sag("Du bist schon angemeldet.")
    else:
        sag("In Rastona lebt der Helfer in einem eigenen, abgesperrten Ordner. Darum meldest du dich hier einmal an, auch wenn du ihn schon anderswo benutzt.\n"
              + (f"Gleich startet er zum ersten Mal. {z['tipp']}\n" if z.get("tipp") else "Er zeigt dir gleich eine Adresse oder einen Code.\n") +
              "Eine Adresse öffnest du mit Strg und Klick in deinem Browser.\n"
              "Dein Passwort gibst du nur im Browser ein. Einen Schlüssel oder Code von der Webseite fügst du hier mit Strg + Umschalt + V ein.\n")
    if e["stufe"] == "aus":
        sag("Dafür schaltet Rastona die KI ein. Sie darf dann nur reden und sieht keine Dateien.")
        if not frage("Einverstanden?"):
            sag(f"Gut. Wenn du so weit bist: Mit Win + Umschalt + J schaltest du die KI ein, mit Win + J startet {z['name']}.")
            return 0
        ki.setze("ki.stufe", "reden", "aus")
    if s["angemeldet"] != "ja" and z["anmelden"]:
        code = subprocess.call(rastona("anmelden"))
        rufe("NeuLesen")
        if code or stand(kennung, ki.einstellung()["stufe"])["angemeldet"] == "nein":
            raise ki.Nein("Die Anmeldung ist noch nicht fertig. Versuche es einfach noch einmal, installiert ist schon alles.")
        print()
    fett("Fertig!" if s["angemeldet"] == "ja" or z["anmelden"] else "Fast fertig!")
    sag(f"Ab jetzt startest du {z['name']} mit Win + J. Den Rechner musst du nicht neu starten.\n")
    if not frage(f"{z['name']} jetzt starten{'' if s['angemeldet'] == 'ja' or z['anmelden'] else ' und anmelden'}?"):
        return 0
    if s["angemeldet"] != "ja":
        os.environ["RASTONA_KI_ANMELDUNG"] = "1"      # manche fragen erst jetzt danach
    os.execv(sys.executable, rastona())


def zeige():
    e = ki.einstellung()
    for k, z in ki.HELFER.items():
        s = stand(k, e["stufe"])
        wie = "noch nicht installiert" if not s["installiert"] else {"ja": "bereit", "nein": "installiert, noch nicht angemeldet", "unklar": "installiert"}[s["angemeldet"]]
        print(f"{'*' if k == e['helfer'] else ' '} {k:<10}{z['name']:<16}{wie}")
    return 0


def main(a):
    if a == ["helfer"]:
        return zeige()
    if a == ["anmelden"]:
        e = ki.einstellung()
        z = ki.HELFER.get(e["helfer"], {})
        return ki.starte(z.get("anmelden") or (), True)
    if len(a) == 2 and a[0] == "einrichten" and a[1] in ki.HELFER:
        if not os.isatty(0):
            raise ki.Nein("Das Einrichten stellt Fragen. Starte es in einem Terminal.")
        try:
            return einrichten(a[1])
        except KeyboardInterrupt:
            print("\nAbgebrochen.")
            return 1
    raise ki.Nein("So geht es: rastona ki einrichten NAME. Mögliche Namen: " + ", ".join(ki.HELFER))
