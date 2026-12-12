"""Path: src/gen_desk/util/text.py

Pure stateless text normalization, deduplication, and slugging utilities.

Operational Role:
    Provides deterministic string sanitization for archival and genealogical
    intake pipelines, including display/token output-style cleaning, ordered
    NFC-normalized deduplication, diacritic transliteration, and filesystem/URI
    slug generation using canonical regex patterns from gen_desk.core.types.

Functions:
    clean_string: Clean a single string in 'display' or 'token' output style.
    clean_unique_strings: Clean, filter, and deduplicate an iterable of strings.
    normalize_ascii: Decompose Unicode diacritics into pure ASCII text.
    slugify: Produce a deterministic lowercase filesystem- or URI-safe slug.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Any, Literal

from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import (
    ANY_WHITESPACE_REGEX,
    ENCLOSING_PUNCTUATION_REGEX,
    REPLACE_CHARACTERS_REGEX,
    SLUG_COLON_DELIM_REGEX,
    SLUG_NON_ALPHANUM_REGEX,
    URN_CLEAN_TOKEN_REGEX,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "clean_string",
    "clean_unique_strings",
    "normalize_ascii",
    "slugify",
]


def clean_string(
    val: Any,
    *,
    output_style: Literal["display", "token"] = "display",
) -> str | None:
    """Clean a single string according to the requested output style.

    Args:
        val: Candidate value to clean; non-strings return None.
        output_style: 'display' strips enclosing delimiters, replaces internal
            separators with spaces, and collapses whitespace for human-readable
            text; 'token' trims outer whitespace while preserving internal
            underscores and symbols for tags, keywords, and codes.

    Raises:
        ValueError: If output_style is not 'display' or 'token'.
    """
    if output_style not in ("display", "token"):
        raise ValueError(
            f"Unsupported output_style: {output_style!r}. Expected 'display' or 'token'."
        )

    if not isinstance(val, str):
        return None

    cleaned = val.strip()
    if output_style == "token":
        return cleaned if cleaned else None

    cleaned = ENCLOSING_PUNCTUATION_REGEX.sub("", cleaned).strip()
    cleaned = REPLACE_CHARACTERS_REGEX.sub(" ", cleaned)
    cleaned = ANY_WHITESPACE_REGEX.sub(" ", cleaned).strip()

    return cleaned if cleaned else None


def clean_unique_strings(
    items: Iterable[Any] | None,
    *,
    output_style: Literal["display", "token"] = "token",
) -> list[str]:
    """Clean an iterable of strings via clean_string, dropping blanks and deduplicating in order.

    Normalizes cleaned strings to Unicode NFC prior to deduplication so visually
    identical precomposed (NFC) and decomposed (NFD) strings collapse into one entry.

    Args:
        items: Optional iterable of candidate strings. None elements are skipped.
        output_style: Output style forwarded to clean_string ('token' by default to
            preserve underscores in tags/keywords, or 'display' for names/aliases).

    Raises:
        ValueError: If output_style is not 'display' or 'token'.
        ModelFormatError: If any non-None element in items is not a string.
    """
    if output_style not in ("display", "token"):
        raise ValueError(
            f"Unsupported output_style: {output_style!r}. Expected 'display' or 'token'."
        )

    if items is None:
        return []

    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        if raw is None:
            continue
        if not isinstance(raw, str):
            raise ModelFormatError(
                f"Expected str in string collection, got {type(raw).__name__}.",
                error_code="ERR_MODEL_FORMAT",
                details={"value": repr(raw)},
            )
        cleaned = clean_string(raw, output_style=output_style)
        if cleaned:
            normalized = unicodedata.normalize("NFC", cleaned)
            if normalized not in seen:
                seen.add(normalized)
                result.append(normalized)
    return result


def normalize_ascii(text: str) -> str:
    """Strip diacritics and convert non-ASCII characters to standard ASCII equivalents.

    Raises:
        TypeError: If text is not an instance of str.
    """
    if not isinstance(text, str):
        raise TypeError(f"Expected str, got {type(text).__name__}.")

    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("ascii", "ignore").decode("ascii")


def slugify(text: str, delimiter: str = "-", allow_colons: bool = False) -> str:
    """Generate a deterministic, lowercase, filesystem- and URI-safe slug.

    Args:
        text: Raw source string to convert.
        delimiter: Separator between alphanumeric words. Defaults to '-'.
        allow_colons: Preserve colons for URN segment paths when True.

    Raises:
        TypeError: If text is not an instance of str.
    """
    if not isinstance(text, str):
        raise TypeError(f"Expected str, got {type(text).__name__}.")

    ascii_text = normalize_ascii(text).lower()

    if allow_colons:
        cleaned = SLUG_COLON_DELIM_REGEX.sub(delimiter, ascii_text.strip())
        cleaned = URN_CLEAN_TOKEN_REGEX.sub("", cleaned)
        cleaned = re.sub(rf"{re.escape(delimiter)}+", delimiter, cleaned)
        return cleaned.strip(f":-_ {delimiter}")

    cleaned = SLUG_NON_ALPHANUM_REGEX.sub(" ", ascii_text).strip()
    return ANY_WHITESPACE_REGEX.sub(delimiter, cleaned)
