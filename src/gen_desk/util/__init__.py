"""Path: src/gen_desk/util/__init__.py

Public utility facade for the GDA domain framework.

Operational Role:
    Re-exports text normalization helpers from gen_desk.util.text, historical
    phonetic encoders from gen_desk.util.phonetics, and the strictly validated
    ID submodules (smart, source) from gen_desk.util.id.
"""

from __future__ import annotations

from gen_desk.util.id import smart, source
from gen_desk.util.phonetics import phonetic_nysiis, phonetic_soundex
from gen_desk.util.text import (
    clean_string,
    clean_unique_strings,
    normalize_ascii,
    slugify,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "clean_string",
    "clean_unique_strings",
    "normalize_ascii",
    "phonetic_nysiis",
    "phonetic_soundex",
    "slugify",
    "smart",
    "source",
]
