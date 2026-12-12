"""Path: src/gen_desk/model/base/name/_helpers.py

Shared validation, assembly, and copy-on-write lifecycle helpers for gen_desk.model.base.name.

Operational Role:
    Provides NameLifecycleMixin (copy-on-write mutators for raw, canonical,
    aliases, alt_spellings, and comment), non-empty unique list validation,
    optional part trimming, and canonical Western personal name assembly.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Self, cast

from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.base._coerce import coerce_optional_str

__version__ = "1.1.1+build.1"

__all__ = [
    "NameLifecycleMixin",
    "_assemble_person_parts",
    "_clean_optional_part",
    "_validate_non_empty_unique_list",
]


def _validate_non_empty_unique_list(items: list[str], field_label: str) -> None:
    """Enforce that a string list contains no blank entries or duplicates."""
    seen: set[str] = set()
    for entry in items:
        if not entry or not entry.strip():
            raise ModelFormatError(
                f"{field_label} cannot contain empty or whitespace strings.",
                error_code="ERR_MODEL_FORMAT",
            )
        if entry in seen:
            raise ModelFormatError(
                f"Duplicate entries found in {field_label}: '{entry}'.",
                error_code="ERR_MODEL_FORMAT",
            )
        seen.add(entry)


def _clean_optional_part(val: str | None) -> str | None:
    """Return trimmed non-empty string or None when None/blank."""
    return coerce_optional_str(val)


def _assemble_person_parts(
    prefix: str | None,
    given: str | None,
    middle: str | None,
    surname: str | None,
    suffix: str | None,
    fallback: str,
) -> str:
    """Join non-empty personal name parts in canonical Western order or return fallback."""
    parts = [p for p in (prefix, given, middle, surname, suffix) if p]
    return " ".join(parts) if parts else fallback


class NameLifecycleMixin(IntrospectableMixin):
    """Copy-on-write mutator mixin for NameBase subclasses."""

    raw: str
    canonical: str
    aliases: list[str]
    alt_spellings: list[str]
    comment: str | None

    def update_raw(self, raw: str) -> Self:
        """Return a copy with updated raw name string."""
        clean = raw.strip()
        if not clean:
            raise ModelFormatError("Raw name cannot be empty or whitespace.")
        if clean == self.raw:
            return self
        return cast(Self, replace(cast(Any, self), raw=clean))

    def update_canonical(self, canonical: str) -> Self:
        """Return a copy with updated canonical name string."""
        clean = canonical.strip()
        if not clean:
            raise ModelFormatError("Canonical name cannot be empty or whitespace.")
        if clean == self.canonical:
            return self
        return cast(Self, replace(cast(Any, self), canonical=clean))

    def add_alias(self, alias: str) -> Self:
        """Append a unique alias to aliases."""
        clean = alias.strip()
        if not clean:
            raise ModelFormatError("Alias cannot be empty or whitespace.")
        if clean in self.aliases:
            return self
        return cast(Self, replace(cast(Any, self), aliases=[*self.aliases, clean]))

    def remove_alias(self, alias: str) -> Self:
        """Remove an alias from aliases if present."""
        clean = alias.strip()
        if not clean or clean not in self.aliases:
            return self
        return cast(
            Self,
            replace(cast(Any, self), aliases=[a for a in self.aliases if a != clean]),
        )

    def add_spelling(self, spelling: str) -> Self:
        """Append a unique alternate spelling to alt_spellings."""
        clean = spelling.strip()
        if not clean:
            raise ModelFormatError("Alternate spelling cannot be empty or whitespace.")
        if clean in self.alt_spellings:
            return self
        return cast(
            Self,
            replace(cast(Any, self), alt_spellings=[*self.alt_spellings, clean]),
        )

    def remove_spelling(self, spelling: str) -> Self:
        """Remove an alternate spelling from alt_spellings if present."""
        clean = spelling.strip()
        if not clean or clean not in self.alt_spellings:
            return self
        return cast(
            Self,
            replace(
                cast(Any, self),
                alt_spellings=[s for s in self.alt_spellings if s != clean],
            ),
        )

    def update_comment(self, comment: str | None) -> Self:
        """Update or clear the optional research comment."""
        clean = _clean_optional_part(comment)
        if clean == self.comment:
            return self
        return cast(Self, replace(cast(Any, self), comment=clean))
