"""Path: src/gen_desk/model/base/name/person.py

Personal onomastic composite models (NameBase and NamePerson).

Operational Role:
    Defines NameBase and NamePerson with structured name components (prefix,
    given, middle, surname, suffix, married surnames), aliases and alternate
    spellings, copy-on-write mutators, and deterministic dict/JSON round-trips.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.base._coerce import parse_json_payload
from gen_desk.model.base.name._helpers import (
    NameLifecycleMixin,
    _assemble_person_parts,
    _clean_optional_part,
    _validate_non_empty_unique_list,
)
from gen_desk.util.text import clean_unique_strings

__version__ = "1.0.1+build.1"

__all__ = [
    "NameBase",
    "NamePerson",
]


class _UnsetType:
    """Sentinel type distinguishing omitted keyword arguments from None."""


_UNSET = _UnsetType()


def _extract_list_or_none(data: dict[str, Any], *keys: str) -> list[str] | None:
    """Return a copied string list from the first matching key, or None."""
    for key in keys:
        val = data.get(key)
        if isinstance(val, list):
            return list(val)
    return None


def _extract_comment_str(data: dict[str, Any]) -> str | None:
    """Extract optional comment from 'comment' or legacy 'notes' field."""
    val = data.get("comment") if "comment" in data else data.get("notes")
    return val if isinstance(val, str) else None


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class NameBase(NameLifecycleMixin):
    """Foundational immutable value object for personal and institutional names."""

    raw: str = Field(..., description="Verbatim name as recorded in the source.")
    canonical: str = Field(..., description="Standardized display/index name.")
    aliases: list[str] = Field(default_factory=list, description="Known aliases or nicknames.")
    alt_spellings: list[str] = Field(
        default_factory=list,
        description="Orthographic or phonetic spelling variants.",
    )
    comment: str | None = Field(default=None, description="Optional onomastic note.")

    def __post_init__(self) -> None:
        """Validate non-empty raw/canonical strings and unique non-empty list items."""
        if not self.raw or not self.raw.strip():
            raise ModelFormatError("NameBase 'raw' cannot be empty or whitespace.")
        if not self.canonical or not self.canonical.strip():
            raise ModelFormatError("NameBase 'canonical' cannot be empty or whitespace.")

        _validate_non_empty_unique_list(self.aliases, "aliases")
        _validate_non_empty_unique_list(self.alt_spellings, "alt_spellings")

        if self.comment is not None and not self.comment.strip():
            raise ModelFormatError("NameBase 'comment' cannot be blank if provided.")

    def __str__(self) -> str:
        return self.canonical

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(raw={self.raw!r}, canonical={self.canonical!r}, "
            f"aliases={self.aliases!r}, alt_spellings={self.alt_spellings!r}, "
            f"comment={self.comment!r})"
        )


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class NamePerson(NameBase):
    """Structured personal name model with discrete onomastic components."""

    prefix: str | None = Field(default=None, description="Honorific or title prefix.")
    given: str | None = Field(default=None, description="First or given name.")
    middle: str | None = Field(default=None, description="Middle name(s) or initial(s).")
    surname: str | None = Field(default=None, description="Family surname.")
    suffix: str | None = Field(default=None, description="Generational or professional suffix.")
    married: list[str] = Field(
        default_factory=list,
        description="Assumed married surnames.",
    )

    def __post_init__(self) -> None:
        """Validate base invariants and married surname list uniqueness."""
        super().__post_init__()
        _validate_non_empty_unique_list(self.married, "married")

    @property
    def full_name(self) -> str:
        """Assemble full display name from discrete parts or fall back to canonical."""
        return _assemble_person_parts(
            self.prefix,
            self.given,
            self.middle,
            self.surname,
            self.suffix,
            self.canonical,
        )

    @classmethod
    def create(
        cls,
        raw: str,
        canonical: str | None = None,
        *,
        prefix: str | None = None,
        given: str | None = None,
        middle: str | None = None,
        surname: str | None = None,
        suffix: str | None = None,
        married: list[str] | None = None,
        aliases: list[str] | None = None,
        alt_spellings: list[str] | None = None,
        comment: str | None = None,
    ) -> NamePerson:
        """Factory constructor normalizing parts, computing canonical fallback, and deduplicating lists."""
        clean_raw = raw.strip() if isinstance(raw, str) else ""
        if not clean_raw:
            raise ModelFormatError("NamePerson 'raw' cannot be empty or whitespace.")

        c_prefix = _clean_optional_part(prefix)
        c_given = _clean_optional_part(given)
        c_middle = _clean_optional_part(middle)
        c_surname = _clean_optional_part(surname)
        c_suffix = _clean_optional_part(suffix)

        clean_can = _clean_optional_part(canonical) or _assemble_person_parts(
            c_prefix, c_given, c_middle, c_surname, c_suffix, clean_raw
        )

        return cls(
            raw=clean_raw,
            canonical=clean_can,
            prefix=c_prefix,
            given=c_given,
            middle=c_middle,
            surname=c_surname,
            suffix=c_suffix,
            married=clean_unique_strings(married),
            aliases=clean_unique_strings(aliases),
            alt_spellings=clean_unique_strings(alt_spellings),
            comment=_clean_optional_part(comment),
        )

    def update_parts(
        self,
        *,
        prefix: str | None | _UnsetType = _UNSET,
        given: str | None | _UnsetType = _UNSET,
        middle: str | None | _UnsetType = _UNSET,
        surname: str | None | _UnsetType = _UNSET,
        suffix: str | None | _UnsetType = _UNSET,
    ) -> NamePerson:
        """Update discrete name components, preserving omitted arguments."""
        new_prefix = self.prefix if isinstance(prefix, _UnsetType) else _clean_optional_part(prefix)
        new_given = self.given if isinstance(given, _UnsetType) else _clean_optional_part(given)
        new_middle = self.middle if isinstance(middle, _UnsetType) else _clean_optional_part(middle)
        new_surname = (
            self.surname if isinstance(surname, _UnsetType) else _clean_optional_part(surname)
        )
        new_suffix = self.suffix if isinstance(suffix, _UnsetType) else _clean_optional_part(suffix)

        return replace(
            self,
            prefix=new_prefix,
            given=new_given,
            middle=new_middle,
            surname=new_surname,
            suffix=new_suffix,
        )

    def add_married(self, surname: str) -> NamePerson:
        """Append a unique married surname."""
        clean = surname.strip()
        if not clean:
            raise ModelFormatError("Married name cannot be empty or whitespace.")
        if clean in self.married:
            return self
        return replace(self, married=[*self.married, clean])

    def remove_married(self, surname: str) -> NamePerson:
        """Remove a married surname if present."""
        clean = surname.strip()
        if not clean or clean not in self.married:
            return self
        return replace(self, married=[m for m in self.married if m != clean])

    def to_dict(self) -> dict[str, Any]:
        """Serialize NamePerson to a dictionary, omitting unset optional scalars."""
        data: dict[str, Any] = {
            "raw": self.raw,
            "canonical": self.canonical,
            "married": list(self.married),
            "aliases": list(self.aliases),
            "alt_spellings": list(self.alt_spellings),
        }
        if self.prefix is not None:
            data["prefix"] = self.prefix
        if self.given is not None:
            data["given"] = self.given
        if self.middle is not None:
            data["middle"] = self.middle
        if self.surname is not None:
            data["surname"] = self.surname
        if self.suffix is not None:
            data["suffix"] = self.suffix
        if self.comment is not None:
            data["comment"] = self.comment
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NamePerson:
        """Rehydrate NamePerson from a dictionary, supporting current and legacy keys."""
        if not isinstance(data, dict):
            raise ModelFormatError("NamePerson payload must be a dictionary.")

        raw_val = data.get("raw") or data.get("raw_name")
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ModelFormatError("Missing required field 'raw' in NamePerson payload.")

        can_val = data.get("canonical") or data.get("canonical_name")
        return cls.create(
            raw=raw_val,
            canonical=can_val if isinstance(can_val, str) else None,
            prefix=data.get("prefix"),
            given=data.get("given"),
            middle=data.get("middle"),
            surname=data.get("surname"),
            suffix=data.get("suffix"),
            married=_extract_list_or_none(data, "married", "married_names"),
            aliases=_extract_list_or_none(data, "aliases"),
            alt_spellings=_extract_list_or_none(data, "alt_spellings", "alternate_spellings"),
            comment=_extract_comment_str(data),
        )

    def to_json(self) -> str:
        """Serialize NamePerson to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> NamePerson:
        """Deserialize NamePerson from a JSON string."""
        return cls.from_dict(parse_json_payload(json_str, "NamePerson"))

    def __str__(self) -> str:
        return self.full_name

    def __repr__(self) -> str:
        return (
            f"NamePerson(raw={self.raw!r}, canonical={self.canonical!r}, "
            f"given={self.given!r}, surname={self.surname!r})"
        )
