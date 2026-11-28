"""Path: src/gda/util/__init__.py

Public utility facade for the GDA domain framework.

Operational Role:
    Re-exports text normalization helpers from gda.util.text, historical
    phonetic encoders from gda.util.phonetics, and the strictly validated
    ID submodules (smart, source) from gda.util.id.
"""

from __future__ import annotations

from gda.util.id import smart, source
from gda.util.phonetics import phonetic_nysiis, phonetic_soundex
from gda.util.text import (
    clean_string,
    clean_unique_strings,
    normalize_ascii,
    slugify,
)

__version__ = "1.0.0+build.3"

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
