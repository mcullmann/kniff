"""Der Taschenrechner: rechnet aus, was jemand eintippt, ohne Python-Code auszuführen."""
import ast
import math
import operator
import re

ZWEI = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod, ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor}
EINS = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Invert: operator.invert}
WERTE = {"pi": math.pi, "e": math.e}
RUFE = {"wurzel": math.sqrt, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin, "acos": math.acos, "atan": math.atan,
        "ln": math.log, "log": math.log10, "log2": math.log2, "exp": math.exp, "abs": abs, "runde": round, "grad": math.degrees, "bogen": math.radians,
        "min": min, "max": max, "prozent": lambda z: z / 100}
HOECHSTENS = 10 ** 60


DEZIMAL = ","       # trennt die Nachkommastellen; das jeweils andere Zeichen gliedert Tausender
VON = "von"         # 10 % von 50
WURZEL = "wurzel"
RUFE[WURZEL] = math.sqrt


class Fehler(Exception):
    pass


def hoch(a, b):
    if abs(b) > 1000 or a and abs(b * math.log10(abs(a))) > 60:
        raise Fehler("Die Zahl wird zu groß.")
    return a ** b


def wert(k):
    if isinstance(k, ast.Expression):
        return wert(k.body)
    if isinstance(k, ast.Constant) and type(k.value) in (int, float):
        z = k.value
    elif isinstance(k, ast.Name) and k.id in WERTE:
        z = WERTE[k.id]
    elif isinstance(k, ast.UnaryOp) and type(k.op) in EINS:
        z = EINS[type(k.op)](wert(k.operand))
    elif isinstance(k, ast.BinOp) and isinstance(k.op, ast.Pow):
        z = hoch(wert(k.left), wert(k.right))
    elif isinstance(k, ast.BinOp) and type(k.op) in (ast.Add, ast.Sub) and isinstance(k.right, ast.Call) and getattr(k.right.func, "id", "") == "prozent":
        links = wert(k.left)        # 200 + 10 % sind 220, wie auf jedem Taschenrechner
        z = ZWEI[type(k.op)](links, links * wert(k.right))
    elif isinstance(k, ast.BinOp) and type(k.op) in ZWEI:
        z = ZWEI[type(k.op)](wert(k.left), wert(k.right))
    elif isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id in RUFE and not k.keywords:
        z = RUFE[k.func.id](*map(wert, k.args))
    else:
        raise Fehler("Das verstehe ich nicht.")
    if isinstance(z, complex):
        raise Fehler("Das geht nicht mit einer Minuszahl.")
    if abs(z) > HOECHSTENS:
        raise Fehler("Die Zahl wird zu groß.")
    return z


def rechne(text):
    """"3,5 · (2 + 1)" -> 10.5. Komma trennt die Nachkommastellen, Semikolon die Angaben einer Funktion."""
    if len(text) > 300:
        raise Fehler("Die Aufgabe ist zu lang.")
    t = text.lower().strip().rstrip("=")
    if DEZIMAL == ".":
        t = re.sub(r"(?<![\w,.])\d{1,3}(,\d{3})+(?![\d,])", lambda m: m[0].replace(",", ""), t).replace(DEZIMAL, ",")
    t = re.sub(r"(?<![\w,.])\d{1,3}(\.\d{3})+(?![\d.])", lambda m: m[0].replace(".", ""), t)       # 1.000 ist hier tausend
    t = re.sub(r"(?<=\d),(?=\d)", ".", t).replace(";", ",")
    t = re.sub(r"(?<=[\d)])\s*x\s*(?=[\d(])", "*", t) if not t.startswith("0x") and " 0x" not in t else t
    if WURZEL != "wurzel":
        t = t.replace(WURZEL, "wurzel")
    for a, b in (("×", "*"), ("·", "*"), ("÷", "/"), (":", "/"), ("−", "-"), ("√", "wurzel"), ("^", "**"), ("²", "**2"), ("³", "**3"), ("π", "pi")):
        t = t.replace(a, b)
    t = re.sub(r"wurzel\s*(\d+(\.\d+)?)", r"wurzel(\1)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*(?:von|" + VON + r")\b", r"\1/100*", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*[\d(a-z])", r"prozent(\1)", t)
    t = re.sub(r"(?<![a-z\d.])(\d+(?:\.\d+)?)\s*(?=\(|pi\b|wurzel)", r"\1*", t)        # 2(3+4), 2π
    t = re.sub(r"\)\s*(?=[\d(]|pi\b|wurzel)", ")*", t)
    t = re.sub(r"(?<![\w.])0+(?=\d)", "", t)         # 007 ist 7
    try:
        return wert(ast.parse(t.strip(), mode="eval"))
    except ZeroDivisionError:
        raise Fehler("Durch null kann man nicht teilen.") from None
    except (SyntaxError, TypeError, RecursionError, MemoryError):
        raise Fehler("Das verstehe ich nicht.") from None
    except (ValueError, OverflowError):
        raise Fehler("Das kann man nicht ausrechnen.") from None


def schreibe(z, stellen=8):
    """Eine Zahl, wie man sie hier schreibt: 1.234,5"""
    if isinstance(z, float) and z and (abs(z) >= 1e15 or round(z, stellen) == 0):
        return f"{z:.{min(stellen, 14)}g}".replace(".", DEZIMAL).replace("e", " · 10^").replace("^+", "^").replace("^-0", "^-").replace("^0", "^")
    ganz, _, rest = f"{round(z, stellen):.{stellen}f}".partition(".") if isinstance(z, float) else (str(z), "", "")
    minus, ganz, rest = "−" if ganz.startswith("-") else "", ganz.lstrip("-"), rest.rstrip("0")
    minus = minus if ganz.strip("0") or rest else ""
    return minus + re.sub(r"(?<=\d)(?=(\d{3})+$)", "," if DEZIMAL == "." else ".", ganz) + (DEZIMAL + rest if rest else "")


def antwort(text, stellen=8, basis=False):
    """{"wert": …} oder {"fehler": …}, bei ganzen Zahlen auf Wunsch auch in anderen Zahlensystemen."""
    if not text.strip():
        return {"wert": "", "fehler": "", "basis": ""}
    try:
        z = rechne(text)
    except Fehler as e:
        return {"wert": "", "fehler": str(e), "basis": ""}
    ganz = int(z) if z == int(z) else None
    return {"wert": schreibe(z, stellen), "fehler": "", "basis": f"{ganz:#x}   {ganz:#b}" if basis and ganz is not None and abs(ganz) < 2 ** 32 else ""}
