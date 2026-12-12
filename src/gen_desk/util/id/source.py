"""Path: src/gen_desk/util/id/source.py

Pure string-level UUIDv4 (SourceID) mechanics: mint and strict canonical verify.

Operational Role:
    Mints lowercase RFC 4122 UUIDv4 strings and validates candidate SourceIDs
    against the canonical UUID_V4_REGEX defined in gda.core.types.
"""

from __future__ import annotations

import uuid

from gen_desk.core.types import UUID_V4_REGEX

__version__ = "1.0.1+build.1"

__all__ = [
    "mint",
    "verify",
]


def mint() -> str:
    """Mint a new canonical lowercase RFC 4122 UUIDv4 string."""
    return str(uuid.uuid4())


def verify(value: str) -> bool:
    """Return True if value is a canonical lowercase RFC 4122 UUIDv4 string."""
    if not isinstance(value, str):
        raise TypeError(f"value must be a str, got {type(value).__name__}")

    return UUID_V4_REGEX.fullmatch(value) is not None
