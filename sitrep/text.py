"""Clean up feed text and compare headlines."""

import html
import re
from functools import lru_cache

SNIPPET_LENGTH = 180

_TAG = re.compile(r"<[^>]+>")
_INVISIBLE = re.compile("[­​‌‍⁠﻿]")
_BOILERPLATE = re.compile(
    r"\s*(?:The post .{0,300}? appeared first on .*"
    r"|(?:Continue reading|Read more|Read full story|Click here)\b.*)$",
    re.IGNORECASE | re.DOTALL,
)

STOPWORDS = frozenset(
    "a about after against ahead amid an and are as at be been before between but by "
    "during exclusive explained for from had has have he her his how in into is it its "
    "live more new no not of off on or our out over rs said say says she than that the "
    "their them they this to under up updates video was watch we were what when where "
    "which who why will with you your".split()
)
SAME_WORD = {
    "strike": "attack", "strikes": "attack", "struck": "attack", "hit": "attack", "hits": "attack",
    "dead": "killed", "deaths": "killed", "central": "centre",
    "american": "us", "british": "uk", "center": "centre", "chinese": "china", "defense": "defence", "defenses": "defence",
    "cr": "crore", "french": "france", "indian": "india", "iranian": "iran", "israeli": "israel",
    "japanese": "japan", "pakistani": "pakistan", "pak": "pakistan", "russian": "russia",
    "saudis": "saudi", "syrian": "syria", "turkish": "turkey", "ukrainian": "ukraine",
}

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?"
    r"|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DAY = re.compile(
    rf"\b(?:(?:day|week|part|episode|issue)\s+#?(\d+)"
    rf"|{_MONTH}\.?\s+(\d{{1,2}})\b|(\d{{1,2}})\s+{_MONTH}\b)"
)
_MONEY = re.compile(r"(\d+(?:\.\d+)?)[\s-]*(crore|cr|lakh|million|mn|billion|bn|trillion)\b")
_UNIT = {"cr": "crore", "mn": "million", "bn": "billion"}

# Words kept in capitals when a shouting headline is calmed down.
_ACRONYMS = frozenset(
    "AI AMCA BDL BEL BEML BRO BSF CDS CRPF DAC DRDO EU GRSE HAL IAF IAS INS IOR ISRO ITBP LAC "
    "LCA LOC MDL MOD MOU NATO NCC NDA NIA NSA NSG PLA PM QRSAM R&D UAE UAV UK UN US".split()
)
_SMALL = frozenset("a an and as at by for from in of on or the to with".split())


def plain(text):
    """Feed HTML as one line of plain text."""
    text = text or ""
    for _ in range(2):  # some feeds escape their HTML twice
        text = _TAG.sub(" ", html.unescape(text))
    return " ".join(_INVISIBLE.sub("", text).split())


def snippet(text, title):
    """The feed's own summary, trimmed short. Never the full article."""
    text = _BOILERPLATE.sub("", plain(text))
    text = re.sub(r"\s*\[(?:…|\.\.\.)\]", "…", text).strip()
    if text.lower().rstrip(".… ") in title.lower():
        return ""
    if len(text) > SNIPPET_LENGTH:
        text = text[:SNIPPET_LENGTH].rsplit(" ", 1)[0].rstrip(" ,;:-–—") + "…"
    return text


def _stem(word):
    if word.isdigit() or word.endswith("ss"):
        return word
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[: -len(ending)]
            break
    return word.rstrip("e") if len(word) > 3 else word


def _normal(title):
    title = re.sub(r"(?<=\d),(?=\d)", "", title.lower().replace("’", "'"))
    title = re.sub(r"\b(?:[a-z]\.){2,}", lambda m: m.group().replace(".", ""), title)
    title = re.sub(r"\bn\. ?korea", "north korea", re.sub(r"\bs\. ?korea", "south korea", title))
    return re.sub(r"\b(?:ministry of defen[cs]e|defen[cs]e ministry)\b", "mod", title)


@lru_cache(maxsize=None)
def tokens(title):
    """The words of a headline that matter when comparing it with another."""
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", _normal(title))
    words = (re.sub(r"'s?$|'", "", w) for w in words)
    words = (SAME_WORD.get(w, w) for w in words)
    return frozenset(_stem(w) for w in words if w and w not in STOPWORDS)


@lru_cache(maxsize=None)
def markers(title):
    """Dates, day numbers and sums of money: they tell apart headlines that read alike."""
    title = _normal(title)
    return (
        frozenset(n for match in _DAY.findall(title) for n in match if n),
        frozenset((amount.rstrip("0").rstrip(".") if "." in amount else amount, _UNIT.get(unit, unit))
                  for amount, unit in _MONEY.findall(title)),
    )


def calm(title):
    """PIB often writes headlines entirely in capitals."""
    letters = [c for c in title if c.isalpha()]
    if len(title.split()) < 4 or sum(c.isupper() for c in letters) < 0.7 * len(letters):
        return title
    words = []
    for word in title.split():
        bare = word.strip(".,:;'\"()‘’“”")
        if bare.upper() in _ACRONYMS:
            words.append(word)
        elif words and bare.lower() in _SMALL:
            words.append(word.lower())
        else:
            words.append("-".join(part[:1].upper() + part[1:].lower() for part in word.split("-")))
    return " ".join(words)
