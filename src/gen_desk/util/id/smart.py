"""Path: src/gen_desk/util/id/smart.py

Pure string-level SmartID mechanics: format, verify, parse, and high-water max scanning.

Operational Role:
    Formats, validates, parses, and scans canonical 6+ digit SmartID strings
    using SMART_ID_REGEX and is_strict_int from gen_desk.core.types together with
    the registered SmartIDPrefix vocabulary from gen_desk.core.enums.
"""

from __future__ import annotations

from collections.abc import Iterable

from gen_desk.core.enums import SmartIDPrefix
from gen_desk.core.types import SMART_ID_REGEX, is_strict_int

__version__ = "1.0.1+build.1"

__all__ = [
    "format",
    "max",
    "parse",
    "verify",
]

_MIN_DIGITS: int = 6
_VALID_PREFIXES: frozenset[str] = frozenset(member.value for member in SmartIDPrefix)


def _require_prefix_enum(prefix: SmartIDPrefix, *, param_name: str = "prefix") -> None:
    """Ensure prefix is an actual SmartIDPrefix enum member rather than a raw string."""
    if not isinstance(prefix, SmartIDPrefix):
        raise TypeError(
            f"{param_name} must be a SmartIDPrefix enum member, got {type(prefix).__name__}"
        )


def _require_strict_int(value: int, *, param_name: str) -> None:
    """Ensure value is an int and explicitly reject bool subclasses."""
    if not is_strict_int(value):
        raise TypeError(f"{param_name} must be an int (not bool), got {type(value).__name__}")


def format(prefix: SmartIDPrefix, sequence: int, *, padding: int = _MIN_DIGITS) -> str:
    """Format a canonical zero-padded SmartID string for a registered prefix and sequence."""
    _require_prefix_enum(prefix)
    _require_strict_int(sequence, param_name="sequence")
    _require_strict_int(padding, param_name="padding")

    if sequence < 1:
        raise ValueError(f"sequence must be >= 1, got {sequence}")
    if padding < _MIN_DIGITS:
        raise ValueError(f"padding must be >= {_MIN_DIGITS}, got {padding}")

    return f"{prefix.value}-{sequence:0{padding}d}"


def verify(value: str, *, prefix: SmartIDPrefix | None = None) -> bool:
    """Return True if value is a canonical SmartID matching the optional prefix filter."""
    if not isinstance(value, str):
        raise TypeError(f"value must be a str, got {type(value).__name__}")
    if prefix is not None:
        _require_prefix_enum(prefix)

    match = SMART_ID_REGEX.fullmatch(value)
    if match is None:
        return False

    matched_prefix = match.group("prefix")
    if matched_prefix not in _VALID_PREFIXES:
        return False

    if prefix is not None and matched_prefix != prefix.value:
        return False

    # Enforce 1-based sequence floor (rejects all-zero payloads such as IND-000000).
    return int(match.group("seq")) >= 1


def parse(value: str) -> tuple[SmartIDPrefix, int]:
    """Validate and decompose a canonical SmartID into (SmartIDPrefix, sequence_int)."""
    if not isinstance(value, str):
        raise TypeError(f"value must be a str, got {type(value).__name__}")

    match = SMART_ID_REGEX.fullmatch(value)
    if match is None:
        raise ValueError(f"Invalid SmartID format: {value!r}")

    matched_prefix = match.group("prefix")
    if matched_prefix not in _VALID_PREFIXES:
        raise ValueError(f"Invalid SmartID format: {value!r}")

    sequence = int(match.group("seq"))
    if sequence < 1:
        raise ValueError(f"SmartID sequence must be >= 1: {value!r}")

    return SmartIDPrefix(matched_prefix), sequence


def max(items: Iterable[str]) -> int:
    """Return the highest numeric sequence tail from an iterable of SmartID strings."""
    highest = 0
    for item in items:
        if not isinstance(item, str):
            raise TypeError(f"SmartID item must be a str, got {type(item).__name__}")
        head, sep, tail = item.partition("-")
        if (
            not sep
            or not head
            or len(tail) < _MIN_DIGITS
            or not tail.isascii()
            or not tail.isdigit()
        ):
            raise ValueError(f"Invalid SmartID: {item!r}")
        seq = int(tail)
        if seq > highest:
            highest = seq
    return highest
