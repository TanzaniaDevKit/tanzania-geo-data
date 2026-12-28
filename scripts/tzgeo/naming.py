"""Name handling: display names, identifier slugs, and search keys.

Three different things are derived from a source name, and they must not be
confused:

* ``display_name`` - the ``name`` published in the dataset (rules T-APOSTROPHE,
  T-WHITESPACE and T-CASE in docs/transformations.md).
* ``slug`` - the ASCII fragment used when an identifier is first minted.
* ``search_key`` - the reference normalisation SDKs use for matching. It is
  never stored in place of a name.
"""

from __future__ import annotations

import re
import unicodedata

# Typographic single quotes that stand in for the apostrophe in names like NG'ANZO.
_TYPOGRAPHIC_APOSTROPHES = "\u2018\u2019"

# Swahili connectives, lower-cased when they sit between two other words
# ("Mto wa Mbu", "Maji ya Chai"). "es" covers "Dar es Salaam".
CONNECTIVES = frozenset({"ya", "wa", "la", "cha", "kwa", "za", "na", "es"})

# Tokens kept fully upper-case.
UPPERCASE_TOKENS = frozenset({"CBD", "II", "III", "IV"})

# A word is a run of letters that may contain apostrophes (NG'APA, HANANG').
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)*'?")


def normalize_apostrophes(value: str) -> str:
    """Rule T-APOSTROPHE: typographic single quotes become ASCII apostrophes."""
    for char in _TYPOGRAPHIC_APOSTROPHES:
        value = value.replace(char, "'")
    return value


def normalize_whitespace(value: str) -> str:
    """Rule T-WHITESPACE: trim the ends and collapse internal runs to one space."""
    return re.sub(r"\s+", " ", value).strip()


def _case_word(word: str, position: int, last: int) -> str:
    if word.upper() in UPPERCASE_TOKENS:
        return word.upper()
    lowered = word.lower()
    if 0 < position < last and lowered in CONNECTIVES:
        return lowered
    return lowered[:1].upper() + lowered[1:]


def apply_case(value: str) -> str:
    """Rule T-CASE: deterministic display casing.

    Each word gets an initial capital; letters after an apostrophe inside a
    word stay lower-case ("Ng'apa", not "Ng'Apa").
    """
    words = list(_WORD.finditer(value))
    last = len(words) - 1
    out: list[str] = []
    cursor = 0
    for position, match in enumerate(words):
        out.append(value[cursor : match.start()])
        out.append(_case_word(match.group(), position, last))
        cursor = match.end()
    out.append(value[cursor:])
    return "".join(out)


def display_name(source_name: str) -> str:
    """The published ``name`` for a verbatim source value."""
    value = unicodedata.normalize("NFC", source_name)
    value = normalize_apostrophes(value)
    value = normalize_whitespace(value)
    return apply_case(value)


def slug(source_name: str) -> str:
    """ASCII identifier fragment: A-Z, 0-9 and single hyphens."""
    value = unicodedata.normalize("NFKD", source_name)
    value = "".join(c for c in value if not unicodedata.combining(c)).upper()
    value = re.sub(r"['\"\u2018\u2019]", "", value)
    return re.sub(r"[^A-Z0-9]+", "-", value).strip("-")


# --- search key ---------------------------------------------------------------
# Defined without NFKD or locale-aware case mapping, so that every SDK language
# can implement it identically and without dependencies. See docs/api-contract.md.

_COMBINING_MARKS = re.compile("[\u0300-\u036f]")
_QUOTES = re.compile("['\"\u2018\u2019\u02bc`\u00b4]")
_FOLD_RANGE = range(0x00C0, 0x0180)
_FOLD_EXTRAS = {
    "\u00df": "ss", "\u00c6": "AE", "\u00e6": "ae", "\u00d8": "O", "\u00f8": "o",
    "\u0110": "D", "\u0111": "d", "\u0141": "L", "\u0142": "l", "\u0152": "OE",
    "\u0153": "oe", "\u0131": "i",
}
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def build_fold_map() -> dict[str, str]:
    """Accented Latin letters (U+00C0-U+017F) mapped to their ASCII base letters.

    Published as fixtures/search-fold.json; SDKs embed that table rather than
    relying on their platform's Unicode normalisation.
    """
    table: dict[str, str] = {}
    for code_point in _FOLD_RANGE:
        char = chr(code_point)
        base = _COMBINING_MARKS.sub("", unicodedata.normalize("NFKD", char))
        if base != char and base.isascii() and base.isalpha():
            table[char] = base
    table.update(_FOLD_EXTRAS)
    return dict(sorted(table.items()))


FOLD_MAP = build_fold_map()


def search_key(value: str) -> str:
    """Reference search normalisation shared by every SDK.

    1. Delete combining marks U+0300-U+036F.
    2. Replace accented Latin letters using the fold table.
    3. Lower-case A-Z (ASCII only).
    4. Delete apostrophes and quotation marks.
    5. Replace every run of characters other than a-z and 0-9 with one space; trim.
    """
    value = _COMBINING_MARKS.sub("", value)
    value = "".join(FOLD_MAP.get(char, char) for char in value)
    value = value.translate(_ASCII_LOWER)
    value = _QUOTES.sub("", value)
    return re.sub(r"[^a-z0-9]+", " ", value).strip()
