"""Path: src/gen_desk/util/phonetics.py

Pure stateless historical phonetic encoding algorithms for genealogical indexing.

Operational Role:
    Implements deterministic American Soundex and canonical Taft (1970) NYSIIS
    surname encoders used for fuzzy genealogical name matching and phonetic
    secondary indexing, consuming canonical alpha-filtering patterns from
    gda.core.types.

Functions:
    phonetic_soundex: Encode a name token into a 4-character American Soundex code.
    phonetic_nysiis: Encode a name token using the Refined NYSIIS algorithm.
"""

from __future__ import annotations

from gen_desk.core.types import ALPHA_FILTER_REGEX
from gen_desk.util.text import normalize_ascii

__version__ = "1.0.1+build.1"

__all__ = [
    "phonetic_nysiis",
    "phonetic_soundex",
]

# American Soundex consonant classification table
_SOUNDEX_DIGITS: dict[str, str] = {
    "B": "1",
    "F": "1",
    "P": "1",
    "V": "1",
    "C": "2",
    "G": "2",
    "J": "2",
    "K": "2",
    "Q": "2",
    "S": "2",
    "X": "2",
    "Z": "2",
    "D": "3",
    "T": "3",
    "L": "4",
    "M": "5",
    "N": "5",
    "R": "6",
}
_SOUNDEX_VOWELS: frozenset[str] = frozenset({"A", "E", "I", "O", "U", "Y"})
_VOWELS: frozenset[str] = frozenset({"A", "E", "I", "O", "U"})

# Declarative Taft (1970) NYSIIS prefix, suffix, and character replacement tables
_NYSIIS_PREFIX_RULES: tuple[tuple[str, str], ...] = (
    ("MAC", "MCC"),
    ("SCH", "SSS"),
    ("KN", "NN"),
    ("PH", "FF"),
    ("PF", "FF"),
    ("K", "C"),
)

_NYSIIS_SUFFIX_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("EE", "IE"), "Y"),
    (("DT", "RT", "RD", "NT", "ND"), "D"),
)

_NYSIIS_MULTI_CHAR_RULES: tuple[tuple[str, str, int], ...] = (
    ("EV", "AF", 2),
    ("MPB", "N", 2),
    ("KN", "N", 2),
    ("SCH", "S", 3),
    ("PH", "FF", 2),
)

_NYSIIS_SINGLE_CHAR_MAP: dict[str, str] = {
    "A": "A",
    "E": "A",
    "I": "A",
    "O": "A",
    "U": "A",
    "Q": "G",
    "Z": "S",
    "M": "N",
    "K": "C",
}


def phonetic_soundex(name: str) -> str:
    """Encode an English surname or name token using the standard American Soundex algorithm.

    Returns a four-character code (e.g., 'S530'), or '0000' when no alphabetic characters exist.

    Raises:
        TypeError: If name is not an instance of str.
    """
    if not isinstance(name, str):
        raise TypeError(f"Expected str, got {type(name).__name__}.")

    ascii_name = normalize_ascii(name).upper()
    letters = ALPHA_FILTER_REGEX.sub("", ascii_name)
    if not letters:
        return "0000"

    first_char = letters[0]
    encoded_digits: list[str] = []
    prev_code = _SOUNDEX_DIGITS.get(first_char, "")

    # Scan remaining letters, collapsing adjacent identical Soundex digits
    for char in letters[1:]:
        if char in _SOUNDEX_DIGITS:
            code = _SOUNDEX_DIGITS[char]
            if code != prev_code:
                encoded_digits.append(code)
                if len(encoded_digits) == 3:
                    break
            prev_code = code
        elif char in _SOUNDEX_VOWELS:
            prev_code = "0"

    return f"{first_char}{''.join(encoded_digits):0<3}"


def _apply_nysiis_prefix_and_suffix(token: str) -> str:
    """Apply canonical NYSIIS initial prefix and terminal suffix substitutions."""
    for prefix, replacement in _NYSIIS_PREFIX_RULES:
        if token.startswith(prefix):
            token = replacement + token[len(prefix) :]
            break

    for suffixes, replacement in _NYSIIS_SUFFIX_RULES:
        if token.endswith(suffixes):
            token = token[:-2] + replacement
            break

    return token


def _translate_nysiis_position(token: str, index: int) -> tuple[str, int]:
    """Translate the character or digraph at token[index] into its NYSIIS phonetic code.

    Returns a tuple of (replacement characters, index step advance).
    """
    window = token[index : index + 3]

    # Check multi-character digraph/trigraph rules (EV, MPB, KN, SCH, PH)
    for pattern, replacement, step in _NYSIIS_MULTI_CHAR_RULES:
        if window.startswith(pattern):
            return replacement, step

    ch = token[index]
    if ch in _NYSIIS_SINGLE_CHAR_MAP:
        return _NYSIIS_SINGLE_CHAR_MAP[ch], 1

    prev_ch = token[index - 1]
    next_ch = token[index + 1] if index + 1 < len(token) else ""

    # Drop H when neither the preceding nor following character is a vowel
    if ch == "H" and (prev_ch not in _VOWELS or next_ch not in _VOWELS):
        return "", 1

    # Drop W when immediately preceded by a vowel
    if ch == "W" and prev_ch in _VOWELS:
        return "", 1

    return ch, 1


def _finalize_nysiis_suffix(result: str, original_token: str) -> str:
    """Apply terminal NYSIIS cleanup rules for trailing 'AY', 'S', and 'A'."""
    if result.endswith("AY"):
        result = result[:-2] + "Y"
    elif result.endswith("S") and len(result) > 1 and not original_token.endswith("SCH"):
        result = result[:-1]

    if result.endswith("A") and len(result) > 1:
        result = result[:-1]

    return result


def phonetic_nysiis(name: str) -> str:
    """Encode a surname or name token using the canonical Refined NYSIIS algorithm (Taft, 1970).

    Returns an uppercase NYSIIS phonetic code, or an empty string if no alphabetic characters exist.

    Raises:
        TypeError: If name is not an instance of str.
    """
    if not isinstance(name, str):
        raise TypeError(f"Expected str, got {type(name).__name__}.")

    ascii_name = normalize_ascii(name).upper()
    token = ALPHA_FILTER_REGEX.sub("", ascii_name)
    if not token:
        return ""

    # --- Step 1: Initial Prefix & Terminal Suffix Transliteration ---
    token = _apply_nysiis_prefix_and_suffix(token)

    # --- Step 2: Seed Key & Skip Duplicate Initial Character Runs ---
    first_char = token[0]
    key: list[str] = [first_char]
    length = len(token)
    index = 1
    while index < length and token[index] == first_char:
        index += 1

    # --- Step 3: Iterative Digraph & Consonant Scan ---
    while index < length:
        replacement, step = _translate_nysiis_position(token, index)
        for rep in replacement:
            if rep != key[-1]:
                key.append(rep)
        index += step

    # --- Step 4: Terminal Suffix Cleanup ---
    return _finalize_nysiis_suffix("".join(key), token)
