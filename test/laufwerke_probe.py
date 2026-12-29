"""Verschlüsseln, öffnen, Passwort vergessen, Schutz des Systems: an nachgebildeten Sticks. Gestartet von test/laufwerke_in_maschine."""
import base64
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rastona import laufwerke, rettung  # noqa: E402

assert Path("/sys/class/dmi/id/sys_vendor").read_text().startswith("QEMU") and os.getuid() == 1234, "Nur in der Testmaschine starten."
schlecht, NUR = 0, sys.argv[1:]


def stick(n):
    return next(k for k in laufwerke.liste() if k["seriennummer"] == f"RASTONA{n}")


def tu(was, n, geraet=None, **w):
    k, w = stick(n), {"zeit": 200, "speicher": 32, **w}     # ohne KVM rechnet die Maschine sehr langsam
    if was == "formatiere":
        w = {"groesse": k["groesse"], "seriennummer": k["seriennummer"], "kennung": k["kennung"], "name": "Opas Bilder", **w}
    schritte = []
    a = laufwerke.Auftrag(was, geraet or (k["geraet"] if was == "formatiere" else k["schloesser"][0]["teil"]), schritte.append, **w)
    a.schritte = schritte
    return a.lauf(), a


def scheitert(f, wort="", art=laufwerke.Fehler):
    try:
        f()
    except art as e:
        assert wort in str(e), f"andere Meldung: {e}"
        return
    raise AssertionError("hätte scheitern müssen")


def als_root(*a):
    subprocess.run(["pkexec", *a], check=True, capture_output=True)


def probe(f):
    global schlecht
    if NUR and f.__name__ not in NUR:
        return
    t = time.monotonic()
    try:
        f()
        print(f"ok      {f.__name__} ({time.monotonic() - t:.0f} s)", flush=True)
    except Exception:
        schlecht += 1
        print("FEHLER ", f.__name__, traceback.format_exc(), flush=True)


Z = rettung.neuer_schluessel()


@probe
def erkennt_sticks():
    k = stick(1)
    assert k["usb"] and k["wechsel"] and k["waehlbar"] and not k["schloesser"], k


@probe
def schuetzt_das_system():
    g = stick(2)["geraet"]
    als_root("mkfs.ext4", "-q", "-F", "-L", "wichtig", g)
    als_root("mkdir", "-p", "/srv/teil")
    als_root("mount", g, "/srv/teil")
    assert not stick(2)["waehlbar"]
    scheitert(lambda: tu("formatiere", 2, passwort="ein langes passwort"), "deines Systems")
    als_root("umount", "/srv/teil")
    k = stick(2)
    assert k["inhalt"][0]["name"] == "wichtig", k
    for falsch in ({"seriennummer": "ANDERS"}, {"groesse": 5}):
        scheitert(lambda: tu("formatiere", 2, passwort="ein langes passwort", **falsch), "nicht mehr dasselbe")
    als_root("mkswap", g)
    als_root("swapon", g)
    scheitert(lambda: tu("formatiere", 2, passwort="ein langes passwort"), "Rastona fasst es nicht an")
    als_root("swapoff", g)
    scheitert(lambda: tu("formatiere", 2, passwort="ein langes passwort", dateisystem="fat"), "kennt Rastona nicht")
    scheitert(lambda: tu("formatiere", 2, geraet="/dev/null", passwort="x"), "kein Laufwerk")
    assert stick(2)["inhalt"][0]["art"] == "swap", "etwas wurde gelöscht"


@probe
def verschluesselt_und_oeffnet():
    _, a = tu("formatiere", 1, passwort="tiger lampe -x ä", rettung=Z)
    assert a.geloescht and a.schritte[-1]["anteil"] == .95
    s = stick(1)["schloesser"][0]
    assert s["art"] == "LUKS" and not s["offen"] and s["name"] == "Opas Bilder", s
    scheitert(lambda: laufwerke.oeffne(s["teil"], "falsch"), art=laufwerke.Falsch)
    ort = Path(laufwerke.oeffne(s["teil"], "tiger lampe -x ä"))
    assert ort.name == "Opas Bilder", ort
    (ort / "a.txt").write_text("streng geheim")
    s = stick(1)["schloesser"][0]
    assert s["offen"] and s["ort"] == str(ort), s
    assert stick(1)["waehlbar"]
    laufwerke.schliesse(s["teil"], abziehen=False)
    assert not stick(1)["schloesser"][0]["offen"]


@probe
def zettel_oeffnet_und_passwort_neu():
    t = stick(1)["schloesser"][0]["teil"]
    ort = Path(laufwerke.oeffne(t, Z))
    assert (ort / "a.txt").read_text() == "streng geheim"
    laufwerke.schliesse(t, abziehen=False)
    d, _ = tu("lies", 1)
    assert [s["rolle"] for s in d["slots"]] == ["kniff-passwort", "kniff-rettung"] and d["version"] == 2 and d["bits"] == 512, d
    scheitert(lambda: tu("passwort", 1, passwort="falsch", neu="neues wort"), "passt nicht", laufwerke.Falsch)
    d, _ = tu("passwort", 1, passwort=Z, neu="neues wort")          # vergessen: mit dem Zettel
    assert sorted(s["rolle"] for s in d["slots"]) == ["kniff-passwort", "kniff-rettung"], d
    scheitert(lambda: laufwerke.oeffne(t, "tiger lampe -x ä"), art=laufwerke.Falsch)
    d, _ = tu("passwort", 1, passwort="neues wort", neu="drittes wort")
    assert len(d["slots"]) == 2, d
    for p in ("drittes wort", Z):
        assert (Path(laufwerke.oeffne(t, p)) / "a.txt").exists()
        laufwerke.schliesse(t, abziehen=False)


@probe
def schluessel_verwalten():
    neu = rettung.neuer_schluessel()
    d, _ = tu("zettel", 1, passwort="drittes wort", neu=neu)
    assert sorted(s["rolle"] for s in d["slots"]) == ["kniff-passwort", "kniff-rettung"], d
    t = stick(1)["schloesser"][0]["teil"]
    scheitert(lambda: laufwerke.oeffne(t, Z), art=laufwerke.Falsch)
    d, _ = tu("schluessel", 1, passwort=neu, neu="viertes wort")
    assert len(d["slots"]) == 3
    frei = next(s["nr"] for s in d["slots"] if not s["rolle"])
    scheitert(lambda: tu("weg", 1, slot=frei, passwort="viertes wort"), "anderes Passwort")
    scheitert(lambda: tu("weg", 1, slot=frei, passwort="falsch"), "anderes Passwort")
    d, _ = tu("weg", 1, slot=frei, passwort="drittes wort")
    assert len(d["slots"]) == 2
    k, _ = tu("kopf", 1)
    assert base64.b64decode(k["kopf"])[:4] == b"LUKS"


@probe
def offenes_wird_nicht_geloescht():
    t = stick(1)["schloesser"][0]["teil"]
    ort = laufwerke.oeffne(t, "drittes wort")
    p = subprocess.Popen(["sleep", "300"], cwd=ort)
    scheitert(lambda: tu("formatiere", 1, passwort="ein langes passwort"), "noch etwas offen")
    scheitert(lambda: laufwerke.schliesse(t), "offen")
    assert (Path(ort) / "a.txt").exists()
    p.kill()
    p.wait()
    # Jetzt offen, aber unbenutzt: Der Helfer schließt es selbst und verschlüsselt neu.
    tu("formatiere", 1, passwort="ein langes passwort", chiffre="adiantum", dateisystem="exfat")
    ort = laufwerke.oeffne(t, "ein langes passwort")
    assert os.listdir(ort) == []
    (Path(ort) / "b").write_text("1")
    laufwerke.schliesse(t, abziehen=False)


@probe
def bastler_und_ueberschreiben():
    _, a = tu("formatiere", 2, passwort="ein langes passwort", rettung=Z, ueberschreiben=True, dateisystem="btrfs", chiffre="aes128", sektor=512)
    assert [s for s in a.schritte if s["schritt"] == "Alte Daten überschreiben"][-1]["anteil"] > .94
    d, _ = tu("lies", 2)
    assert d["bits"] == 256 and d["sektor"] == 512, d
    t = stick(2)["schloesser"][0]["teil"]
    ort = laufwerke.oeffne(t, "ein langes passwort")
    (Path(ort) / "b").write_text("1")
    laufwerke.schliesse(t, abziehen=False)
    scheitert(lambda: tu("formatiere", 2, passwort="ein langes passwort", rettung=Z, typ="luks1", dateisystem="ext4"), "LUKS1")
    tu("formatiere", 2, passwort="ein langes passwort", typ="luks1", dateisystem="ext4")
    d, _ = tu("lies", 2)
    assert d["version"] == 1 and len(d["slots"]) == 1 and stick(2)["schloesser"][0]["version"] == "1", d
    scheitert(lambda: tu("zettel", 2, passwort="ein langes passwort", neu=Z), "LUKS1")
    scheitert(lambda: tu("passwort", 2, passwort="ein langes passwort", neu="ein anderes", mit_zettel=True), "LUKS1")
    d, _ = tu("passwort", 2, passwort="ein langes passwort", neu="ein anderes")
    assert len(d["slots"]) == 1, d
    scheitert(lambda: laufwerke.oeffne(t, "ein langes passwort"), art=laufwerke.Falsch)
    ort = laufwerke.oeffne(t, "ein anderes")
    (Path(ort) / "b").write_text("1")


@probe
def vertauschter_datentraeger():
    """Karten ohne eigene Nummer: Gleich groß und am selben Platz genügt nicht."""
    alt = stick(3)["kennung"]
    scheitert(lambda: tu("formatiere", 3, passwort="ein langes passwort", kennung=stick(2)["kennung"]), "nicht mehr dasselbe")
    tu("formatiere", 3, passwort="ein langes passwort")
    scheitert(lambda: tu("formatiere", 3, passwort="ein langes passwort", kennung=alt), "nicht mehr dasselbe")


@probe
def abbruch_beim_ueberschreiben():
    a = laufwerke.Auftrag("formatiere", stick(3)["geraet"], lambda z: z["schritt"].startswith("Alte") and a.halt(), groesse=stick(3)["groesse"], seriennummer="RASTONA3", kennung=stick(3)["kennung"], name="x",
                          passwort="ein langes passwort", ueberschreiben=True, zeit=200, speicher=32)
    scheitert(a.lauf, "Abgebrochen")
    tu("formatiere", 3, passwort="ein langes passwort")      # danach geht es wieder


@probe
def abziehen():
    t = stick(3)["schloesser"][0]["teil"]
    laufwerke.oeffne(t, "ein langes passwort")
    print("        ausgeschaltet:", laufwerke.schliesse(t))


sys.exit(bool(schlecht))
