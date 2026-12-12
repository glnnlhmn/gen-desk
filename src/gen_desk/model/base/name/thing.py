"""Path: src/gen_desk/model/base/name/thing.py

Historical variant and non-person entity appellation models (HistoricVariant, NameThing).

Operational Role:
    Defines HistoricVariant (temporal or regional name variants bounded by a
    TimePeriod) and NameThing (appellations for locations, sites, and
    organizations with copy-on-write variant management and serialization).
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.base._coerce import coerce_model_enum, parse_json_payload
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.base.name._helpers import _clean_optional_part
from gen_desk.model.base.name.person import NameBase, _extract_comment_str, _extract_list_or_none
from gen_desk.util.text import clean_unique_strings

__version__ = "1.0.1+build.1"

__all__ = [
    "HistoricNameType",
    "HistoricVariant",
    "NameThing",
]


def _coerce_historic_variants(raw_hist: Any) -> list[HistoricVariant]:
    """Coerce a list of HistoricVariant instances or dicts into HistoricVariant objects."""
    if not isinstance(raw_hist, list):
        return []
    resolved: list[HistoricVariant] = []
    for item in raw_hist:
        if isinstance(item, HistoricVariant):
            resolved.append(item)
        elif isinstance(item, dict):
            resolved.append(HistoricVariant.from_dict(item))
    return resolved


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class HistoricVariant(IntrospectableMixin):
    """Historical or regional name variant with optional temporal bounding."""

    raw: str = Field(..., description="Verbatim historical name string.")
    name: str = Field(..., description="Normalized historical variant name.")
    historic_name_type: HistoricNameType = Field(
        default=HistoricNameType.HISTORICAL,
        description="Classification of the historical name variant.",
    )
    valid_period: TimePeriod | None = Field(
        default=None,
        description="Optional temporal span during which the name was active.",
    )
    comment: str | None = Field(default=None, description="Contextual historical note.")

    def __post_init__(self) -> None:
        """Validate non-empty raw and normalized name fields."""
        if not self.raw or not self.raw.strip():
            raise ModelFormatError("HistoricVariant 'raw' cannot be empty or whitespace.")
        if not self.name or not self.name.strip():
            raise ModelFormatError("HistoricVariant 'name' cannot be empty or whitespace.")
        if self.comment is not None and not self.comment.strip():
            raise ModelFormatError("HistoricVariant 'comment' cannot be blank if provided.")

    @classmethod
    def create(
        cls,
        raw: str,
        name: str | None = None,
        historic_name_type: HistoricNameType | str = HistoricNameType.HISTORICAL,
        valid_period: TimePeriod | None = None,
        comment: str | None = None,
    ) -> HistoricVariant:
        """Factory constructor normalizing strings and coercing HistoricNameType."""
        clean_raw = raw.strip() if isinstance(raw, str) else ""
        if not clean_raw:
            raise ModelFormatError("HistoricVariant 'raw' cannot be empty or whitespace.")

        clean_name = _clean_optional_part(name) or clean_raw
        resolved_type = coerce_model_enum(
            HistoricNameType, historic_name_type, field_name="historic_name_type"
        )
        return cls(
            raw=clean_raw,
            name=clean_name,
            historic_name_type=resolved_type,
            valid_period=valid_period,
            comment=_clean_optional_part(comment),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize HistoricVariant to a dictionary."""
        data: dict[str, Any] = {
            "raw": self.raw,
            "name": self.name,
            "historic_name_type": self.historic_name_type.value,
        }
        if self.valid_period is not None:
            data["valid_period"] = self.valid_period.to_dict()
        if self.comment is not None:
            data["comment"] = self.comment
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HistoricVariant:
        """Rehydrate HistoricVariant from a dictionary."""
        if not isinstance(data, dict):
            raise ModelFormatError("HistoricVariant payload must be a dictionary.")

        raw_val = data.get("raw")
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ModelFormatError("Missing required field 'raw' in HistoricVariant payload.")

        raw_period = data.get("valid_period")
        resolved_period: TimePeriod | None = None
        if isinstance(raw_period, TimePeriod):
            resolved_period = raw_period
        elif isinstance(raw_period, dict):
            resolved_period = TimePeriod.from_dict(raw_period)

        return cls.create(
            raw=raw_val,
            name=data.get("name"),
            historic_name_type=data.get("historic_name_type", HistoricNameType.HISTORICAL),
            valid_period=resolved_period,
            comment=data.get("comment"),
        )

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return (
            f"HistoricVariant(raw={self.raw!r}, name={self.name!r}, "
            f"historic_name_type={self.historic_name_type!r})"
        )


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class NameThing(NameBase):
    """Structured appellation model for locations, sites, and organizations."""

    historic: list[HistoricVariant] = Field(
        default_factory=list,
        description="Chronological or regional historical name variants.",
    )

    @classmethod
    def create(
        cls,
        raw: str,
        canonical: str | None = None,
        *,
        aliases: list[str] | None = None,
        alt_spellings: list[str] | None = None,
        historic: list[HistoricVariant] | None = None,
        comment: str | None = None,
    ) -> NameThing:
        """Factory constructor normalizing strings and deduplicating alias/spelling lists."""
        clean_raw = raw.strip() if isinstance(raw, str) else ""
        if not clean_raw:
            raise ModelFormatError("NameThing 'raw' cannot be empty or whitespace.")

        clean_can = _clean_optional_part(canonical) or clean_raw
        return cls(
            raw=clean_raw,
            canonical=clean_can,
            aliases=clean_unique_strings(aliases),
            alt_spellings=clean_unique_strings(alt_spellings),
            historic=list(historic) if historic else [],
            comment=_clean_optional_part(comment),
        )

    def add_historic_variant(
        self,
        raw: str,
        name: str | None = None,
        historic_name_type: HistoricNameType | str = HistoricNameType.HISTORICAL,
        valid_period: TimePeriod | None = None,
        comment: str | None = None,
    ) -> NameThing:
        """Mint and append a HistoricVariant if not already present."""
        variant = HistoricVariant.create(
            raw=raw,
            name=name,
            historic_name_type=historic_name_type,
            valid_period=valid_period,
            comment=comment,
        )
        if variant in self.historic:
            return self
        return replace(self, historic=[*self.historic, variant])

    def remove_historic_variant(self, name_or_raw: str) -> NameThing:
        """Remove any HistoricVariant matching name or raw."""
        clean = name_or_raw.strip()
        if not clean:
            return self
        filtered = [v for v in self.historic if v.name != clean and v.raw != clean]
        if len(filtered) == len(self.historic):
            return self
        return replace(self, historic=filtered)

    def to_dict(self) -> dict[str, Any]:
        """Serialize NameThing to a dictionary."""
        data: dict[str, Any] = {
            "raw": self.raw,
            "canonical": self.canonical,
            "aliases": list(self.aliases),
            "alt_spellings": list(self.alt_spellings),
            "historic": [v.to_dict() for v in self.historic],
        }
        if self.comment is not None:
            data["comment"] = self.comment
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NameThing:
        """Rehydrate NameThing from a dictionary."""
        if not isinstance(data, dict):
            raise ModelFormatError("NameThing payload must be a dictionary.")

        raw_val = data.get("raw") or data.get("raw_name")
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ModelFormatError("Missing required field 'raw' in NameThing payload.")

        can_val = data.get("canonical") or data.get("canonical_name")
        return cls.create(
            raw=raw_val,
            canonical=can_val if isinstance(can_val, str) else None,
            aliases=_extract_list_or_none(data, "aliases"),
            alt_spellings=_extract_list_or_none(data, "alt_spellings", "alternate_spellings"),
            historic=_coerce_historic_variants(data.get("historic", [])),
            comment=_extract_comment_str(data),
        )

    def to_json(self) -> str:
        """Serialize NameThing to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> NameThing:
        """Deserialize NameThing from a JSON string."""
        return cls.from_dict(parse_json_payload(json_str, "NameThing"))
