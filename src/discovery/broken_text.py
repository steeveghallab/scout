"""
src/discovery/broken_text.py — text a site sends with broken accents ("TÃ‰CNICO", "decisi&Atilde;&sup3;n"): UTF-8
read as cp1252, some letters with their second character lost ("asesorÃa", "mecÃ nica", "BÃ\ufffdSICA").
"""

import html
import re

# The characters a UTF-8 byte 0x80 to 0xBF is read as: cp1252's, or the byte's own number where cp1252 has none
_BYTE = {chr(b): b for b in range(0x80, 0xC0)} | {
    bytes([b]).decode("cp1252"): b for b in range(0x80, 0xC0) if b not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)}
_NEXT = "[" + re.escape("".join(_BYTE)) + "]"
# A whole broken letter or sign: "Ã³", "Â¿", "â€“", "ðŸ™‚"
_WHOLE = re.compile(f"[ÂÃ]{_NEXT}|[âï]{_NEXT}{{2}}|ð{_NEXT}{{3}}")

# A letter whose second character is lost
_LOST_CAPITAL = re.compile("(\\w*)Ã\ufffd(\\w*)")           # Á, Í or Ï
_LOST_SPACE = re.compile(r"(\w*)Ã(?:(\s)([\w·]*)|$)")       # à, its second character now a space, or í before a space
_LOST_I = re.compile(r"Ã(?![A-ZÀ-Þ])")                      # í


def repair_texts(*texts: str) -> list[str]:
    """The texts of one job, repaired when one of them holds a whole broken letter; else as they are."""
    plain = [html.unescape(t) for t in texts]
    if not any(_WHOLE.search(t) or "Ã\ufffd" in t for t in plain):
        return list(texts)
    return [_repair(t) for t in plain]


def _repair(text: str) -> str:
    text = _WHOLE.sub(_whole, text).replace("â€\ufffd", "”")
    text = _LOST_CAPITAL.sub(
        lambda m: max((m[1] + letter + m[2] for letter in "ÍÁÏ"), key=_frequency), text)
    return _LOST_I.sub("í", _LOST_SPACE.sub(_lost_space, text))


def _whole(m: re.Match) -> str:
    first, *rest = m[0]
    try:
        return bytes([ord(first), *(_BYTE[c] for c in rest)]).decode("utf-8")
    except UnicodeDecodeError:
        return m[0]


def _lost_space(m: re.Match) -> str:
    """"mecÃ nica" → "mecànica" when that is a word; else the word before the space: "catalÃ i" → "català i",
    "asÃ como" → "así como"."""
    before, space, after = m[1], m[2] or "", m[3] or ""
    if after and space == " " and _frequency(before + "à" + after):
        return before + "à" + after
    word = max(before + "à", before + "í", key=_frequency)
    if space == " " and word.endswith("à") and re.match(r"[),.;:]", m.string[m.end():]) and not after:
        space = ""   # "MitjÃ )": the space is the letter's own
    return word + space + after


def _frequency(word: str) -> float:
    """How common `word` is in Spanish or Catalan, 0 when it is in neither word list."""
    from wordfreq import zipf_frequency

    return max(zipf_frequency(word, lang) for lang in ("es", "ca"))
