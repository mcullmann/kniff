"""Zeigt fremden Text so, wie er wirklich ist, bevor jemand ihn erlaubt: ohne unsichtbare Zeichen und ohne vertauschte Schreibrichtung."""
import re


def sichtbar(text):
    """Umbrüche und Steuerzeichen werden zu sichtbaren Zeichen, lange Lücken zu einer Angabe ihrer Länge."""
    aus = "".join(z if z == " " or z.isprintable() else {"\n": "⏎", "\t": "⇥"}.get(z, f"⟨U+{ord(z):04X}⟩") for z in text)
    return re.sub(" {9,}", lambda m: f" ⟨{len(m[0])} Leerzeichen⟩ ", aus)
