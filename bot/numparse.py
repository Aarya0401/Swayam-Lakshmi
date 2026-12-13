"""Turn a spoken or typed reply into one number (Marathi / Hindi / English)."""
import re
from typing import Optional

from .config import MAX_VALUE

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")

_WORDS = {
    "शून्य": 0, "zero": 0,
    "एक": 1, "ek": 1, "one": 1,
    "दोन": 2, "दो": 2, "don": 2, "do": 2, "two": 2,
    "तीन": 3, "teen": 3, "three": 3,
    "चार": 4, "char": 4, "four": 4,
    "पाच": 5, "पांच": 5, "pach": 5, "panch": 5, "five": 5,
    "सहा": 6, "छह": 6, "छः": 6, "saha": 6, "chhah": 6, "six": 6,
    "सात": 7, "saat": 7, "seven": 7,
    "आठ": 8, "aath": 8, "eight": 8,
    "नऊ": 9, "नौ": 9, "nau": 9, "nine": 9,
    "दहा": 10, "दस": 10, "daha": 10, "das": 10, "ten": 10,
    "वीस": 20, "बीस": 20, "pannas": 50, "पन्नास": 50, "पचास": 50, "pachas": 50,
    "शंभर": 100, "सौ": 100, "sau": 100, "hundred": 100,
}
_THOUSAND = r"(?:हजार|हज़ार|हजारो|hazar|hajar|thousand|k)"
_HUNDRED = r"(?:शे|सौ|sau|hundred)"


def parse_number(text: str) -> Optional[float]:
    if not text:
        return None
    t = text.translate(_DEV).lower().replace(",", "").strip()

    m = re.search(rf"(\d+(?:\.\d+)?)\s*{_THOUSAND}\b", t)
    if m:
        return _ok(float(m.group(1)) * 1000)
    m = re.search(rf"(\d+(?:\.\d+)?)\s*{_HUNDRED}", t)
    if m:
        return _ok(float(m.group(1)) * 100)
    m = re.search(r"\d+(?:\.\d+)?", t)
    if m:
        return _ok(float(m.group(0)))

    # spoken words, e.g. "दोनशे" (200), "पन्नास" (50), "दोन हजार" (2000)
    for tok in re.findall(r"[^\s\d]+", t):
        mm = re.fullmatch(r"(.+?)शे", tok)
        if mm and mm.group(1) in _WORDS:
            return _ok(_WORDS[mm.group(1)] * 100)
    toks = re.findall(r"[^\s\d]+", t)
    for i, tok in enumerate(toks):
        if tok in _WORDS and i + 1 < len(toks) and re.fullmatch(_THOUSAND, toks[i + 1]):
            return _ok(_WORDS[tok] * 1000)
    for tok in toks:
        if tok in _WORDS:
            return _ok(float(_WORDS[tok]))
    return None


def _ok(v: float) -> Optional[float]:
    return v if 0 <= v <= MAX_VALUE else None
