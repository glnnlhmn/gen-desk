"""Path: src/gda/model/entity/location.py

Jurisdictional boundary and administrative entity model.

Operational Role:
    Defines the Location domain entity representing administrative jurisdictions
    (countries, statoids, counties, civil townships, municipalities, unincorporated
    places). Inherits lifecycle management, dirty tracking, guarded evolve(),
    audit timestamps, soft-deprecation tombstones, and embedded Note collections
    from BaseEntity[LocationID], while temporarily mixing in
    LocationLegacyMutatorsMixin for backward-compatible scalar update_* methods.

Classes:
    Location: Administrative jurisdiction entity model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gda.core.enums.location import JurisdictionCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.id import LocationID
from gda.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_id
from gda.model.base.audit import AuditStamp
from gda.model.base.date import TimePeriod
from gda.model.base.entity import (
    BaseEntity,
    deserialize_entity_envelope,
    parse_json_object,
    validate_entity_identity_and_urn,
)
from gda.model.base.geo import Coordinates
from gda.model.base.name import HistoricVariant, NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity._compat.location import LocationLegacyMutatorsMixin

__version__ = "1.0.0+build.7"

__all__ = ["Location"]

_LOCATION_ID_PATTERN: re.Pattern[str] = ENTITY_ID_REGEXES["LOC"]
_LOCATION_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["LOC"]


# ==============================================================================
# MODULE-LEVEL COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_location_name(name: NameThing | str) -> NameThing:
    """Resolve NameThing instance or non-blank string into NameThing."""
    if isinstance(name, NameThing):
        return name
    if isinstance(name, str):
        clean_str = name.strip()
        if not clean_str:
            raise ModelFormatError("Location 'name' cannot be empty or whitespace.")
        return NameThing.create(raw=clean_str, canonical=clean_str)
    raise TypeError(
        f"Location 'name' must be an instance of NameThing or str, got {type(name).__name__}."
    )


def _resolve_location_id_list(
    items: Sequence[LocationID | str] | None,
) -> list[LocationID]:
    """Coerce an optional sequence of LocationID or string tokens into LocationIDs."""
    if items is None:
        return []
    return [coerce_id(item, LocationID) for item in items]


def _coerce_optional_period(raw: Any) -> TimePeriod | None:
    """Coerce a TimePeriod instance or populated dict into TimePeriod | None."""
    if isinstance(raw, TimePeriod):
        return raw
    if isinstance(raw, dict) and (
        raw.get("start_date") is not None or raw.get("end_date") is not None
    ):
        return TimePeriod.from_dict(raw)
    return None


def _coerce_optional_coordinates(raw: Any) -> Coordinates | None:
    """Coerce a Coordinates instance or dict into Coordinates | None."""
    if isinstance(raw, Coordinates):
        return raw
    if isinstance(raw, dict):
        return Coordinates.from_dict(raw)
    return None


def _validate_location_relations(loc: Location) -> None:
    """Enforce non-self-referential parent/lineage links and list uniqueness."""
    if loc.parent_id is not None and loc.parent_id == loc.id:
        raise ModelFormatError("Location cannot be its own parent.")
    if loc.id in loc.predecessor_ids:
        raise ModelFormatError("Location cannot reference itself in predecessor_ids.")
    if loc.id in loc.successor_ids:
        raise ModelFormatError("Location cannot reference itself in successor_ids.")
    if len(loc.predecessor_ids) != len(set(loc.predecessor_ids)):
        raise ModelFormatError("Duplicate entries found in predecessor_ids.")
    if len(loc.successor_ids) != len(set(loc.successor_ids)):
        raise ModelFormatError("Duplicate entries found in successor_ids.")


_LOCATION_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "name": _resolve_location_name,
    "category": lambda v: coerce_model_enum(JurisdictionCategory, v, field_name="category"),
    "parent_id": lambda v: coerce_optional_id(v, LocationID),
    "predecessor_ids": _resolve_location_id_list,
    "successor_ids": _resolve_location_id_list,
}


# ==============================================================================
# LOCATION DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Location(BaseEntity[LocationID], LocationLegacyMutatorsMixin):
    """Administrative jurisdiction entity representing a civil territory or government body."""

    name: NameThing = Field(
        ...,
        description="Standardized naming value object containing canonical and historic forms.",
    )
    category: JurisdictionCategory = Field(
        ..., description="Standardized administrative classification tier."
    )
    canonical_urn: str = Field(
        ...,
        description="Deterministic unique URN (e.g., 'urn:gda:loc:us:nh:merrimack:bow').",
    )
    parent_id: LocationID | None = Field(
        default=None, description="Direct parent governing jurisdiction."
    )
    predecessor_ids: list[LocationID] = Field(
        default_factory=list,
        description="Prior jurisdictions partitioned or merged into this.",
    )
    successor_ids: list[LocationID] = Field(
        default_factory=list,
        description="Subsequent jurisdictions created from this entity.",
    )
    is_primary_local_authority: bool = Field(
        default=False,
        description="True if this civil level holds primary record-keeping precedence.",
    )
    is_unincorporated: bool = Field(
        default=False,
        description="True if territory lacks formal municipal incorporation.",
    )
    period: TimePeriod | None = Field(
        default=None,
        description="Temporal bounds spanning establishment to dissolution.",
    )
    coordinates: Coordinates | None = Field(
        default=None, description="Centroid or benchmark spatial coordinates."
    )

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _LOCATION_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _LOCATION_URN_PATTERN
    _URN_FORMAT_HINT: ClassVar[str] = "urn:gda:loc:<namespace>"

    def __post_init__(self) -> None:
        """Enforce domain invariants, relational integrity, and boundary checks."""
        super().__post_init__()
        validate_entity_identity_and_urn(
            self,
            expected_id_cls=LocationID,
            id_pattern=self._ID_PATTERN,
            urn_pattern=self._URN_PATTERN,
            entity_name="Location",
            id_format_hint="LOC-######",
            urn_format_hint=self._URN_FORMAT_HINT,
        )
        _validate_location_relations(self)

    # ==========================================================================
    # PROPERTIES
    # ==========================================================================

    @property
    def canonical_name(self) -> str:
        """Forward standardized canonical modern string."""
        return self.name.canonical

    @property
    def aliases(self) -> list[str]:
        """Forward colloquial naming aliases from naming value object."""
        return self.name.aliases

    @property
    def alternate_names(self) -> list[str]:
        """Backward-compatibility accessor returning aliases list."""
        return self.name.aliases

    @property
    def historical_names(self) -> list[HistoricVariant]:
        """Forward date-bounded evolutionary naming phases from naming value object."""
        return self.name.historic

    @property
    def category_rank(self) -> int:
        """Expose administrative tier sorting priority."""
        return self.category.administrative_rank

    @property
    def sort_key(self) -> tuple[int, str]:
        """Deterministic ordering key sorting by hierarchy tier then canonical name."""
        return (self.category_rank, self.name.canonical.lower())

    # ==========================================================================
    # FACTORY
    # ==========================================================================

    @classmethod
    def create(
        cls,
        location_id: LocationID | str,
        name: NameThing | str,
        category: JurisdictionCategory | str,
        canonical_urn: str,
        audit: AuditStamp | None = None,
        tombstone: Tombstone[LocationID] | None = None,
        notes: Sequence[Note] | None = None,
        parent_id: LocationID | str | None = None,
        predecessor_ids: Sequence[LocationID | str] | None = None,
        successor_ids: Sequence[LocationID | str] | None = None,
        is_primary_local_authority: bool = False,
        is_unincorporated: bool = False,
        period: TimePeriod | None = None,
        coordinates: Coordinates | None = None,
    ) -> Location:
        """Factory constructor instantiating a validated Location entity."""
        return cls(
            id=coerce_id(location_id, LocationID),
            name=_resolve_location_name(name),
            category=coerce_model_enum(JurisdictionCategory, category, field_name="category"),
            canonical_urn=canonical_urn.strip() if canonical_urn else "",
            audit=audit if audit is not None else AuditStamp.now(),
            tombstone=tombstone if tombstone is not None else Tombstone[LocationID](),
            notes=list(notes) if notes is not None else [],
            parent_id=coerce_optional_id(parent_id, LocationID),
            predecessor_ids=_resolve_location_id_list(predecessor_ids),
            successor_ids=_resolve_location_id_list(successor_ids),
            is_primary_local_authority=is_primary_local_authority,
            is_unincorporated=is_unincorporated,
            period=period,
            coordinates=coordinates,
        )

    # ==========================================================================
    # EVOLUTION COERCION & DOMAIN VERBS
    # ==========================================================================

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce Location-specific fields prior to BaseEntity.evolve() replacement."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _LOCATION_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def add_alias(self, alias: str) -> Self:
        """Return a new immutable copy with unique alias appended to naming value object."""
        return self.evolve(name=self.name.add_alias(alias))

    def remove_alias(self, alias: str) -> Self:
        """Return a new immutable copy with alias removed from naming value object."""
        return self.evolve(name=self.name.remove_alias(alias))

    def add_historic_variant(
        self,
        raw: str,
        name: str | None = None,
        historic_name_type: HistoricNameType | str = HistoricNameType.HISTORICAL,
        valid_period: TimePeriod | None = None,
        comment: str | None = None,
    ) -> Self:
        """Return a new immutable copy appending a historic naming phase."""
        updated_name = self.name.add_historic_variant(
            raw=raw,
            name=name,
            historic_name_type=historic_name_type,
            valid_period=valid_period,
            comment=comment,
        )
        return self.evolve(name=updated_name)

    def remove_historic_variant(self, raw: str) -> Self:
        """Return a new immutable copy removing matching historic naming phase by raw text."""
        return self.evolve(name=self.name.remove_historic_variant(raw))

    def add_predecessor(self, predecessor_id: LocationID | str) -> Self:
        """Return a new immutable copy with unique predecessor jurisdiction appended."""
        res_id = coerce_id(predecessor_id, LocationID)
        if res_id in self.predecessor_ids:
            return self
        return self.evolve(predecessor_ids=[*self.predecessor_ids, res_id])

    def remove_predecessor(self, predecessor_id: LocationID | str) -> Self:
        """Return a new immutable copy with predecessor jurisdiction removed."""
        res_id = coerce_id(predecessor_id, LocationID)
        filtered = [pid for pid in self.predecessor_ids if pid != res_id]
        return self.evolve(predecessor_ids=filtered)

    def add_successor(self, successor_id: LocationID | str) -> Self:
        """Return a new immutable copy with unique successor jurisdiction appended."""
        res_id = coerce_id(successor_id, LocationID)
        if res_id in self.successor_ids:
            return self
        return self.evolve(successor_ids=[*self.successor_ids, res_id])

    def remove_successor(self, successor_id: LocationID | str) -> Self:
        """Return a new immutable copy with successor jurisdiction removed."""
        res_id = coerce_id(successor_id, LocationID)
        filtered = [sid for sid in self.successor_ids if sid != res_id]
        return self.evolve(successor_ids=filtered)

    # ==========================================================================
    # SERIALIZATION
    # ==========================================================================

    def to_dict(self) -> dict[str, Any]:
        """Serialize Location entity to a dictionary payload."""
        data: dict[str, Any] = {
            "id": self.id.value,
            "name": self.name.to_dict(),
            "category": self.category.value,
            "canonical_urn": self.canonical_urn,
            "predecessor_ids": [pid.value for pid in self.predecessor_ids],
            "successor_ids": [sid.value for sid in self.successor_ids],
            "is_primary_local_authority": self.is_primary_local_authority,
            "is_unincorporated": self.is_unincorporated,
            "audit": self.audit.to_dict(),
            "tombstone": self.tombstone.to_dict(),
            "notes": [n.to_dict() for n in self.notes],
        }
        if self.parent_id is not None:
            data["parent_id"] = self.parent_id.value
        if self.period is not None:
            data["period"] = self.period.to_dict()
        if self.coordinates is not None:
            data["coordinates"] = self.coordinates.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Location:
        """Deserialize a dictionary payload into an immutable Location entity."""
        if not isinstance(data, dict):
            raise ModelFormatError("Location payload must be a dictionary.")

        raw_id = data.get("id")
        raw_name = data.get("name")
        raw_category = data.get("category")
        if not raw_id:
            raise ModelFormatError("Missing required field 'id' for Location.")
        if not raw_name:
            raise ModelFormatError("Missing required field 'name' for Location.")
        if not raw_category:
            raise ModelFormatError("Missing required field 'category' for Location.")

        resolved_name: NameThing | str = (
            NameThing.from_dict(raw_name) if isinstance(raw_name, dict) else raw_name
        )
        audit_obj, tombstone_obj, notes_list = deserialize_entity_envelope(data, id_cls=LocationID)

        return cls.create(
            location_id=str(raw_id),
            name=resolved_name,
            category=str(raw_category),
            canonical_urn=str(data.get("canonical_urn", "")),
            audit=audit_obj,
            tombstone=tombstone_obj,
            notes=notes_list,
            parent_id=data.get("parent_id"),
            predecessor_ids=data.get("predecessor_ids"),
            successor_ids=data.get("successor_ids"),
            is_primary_local_authority=bool(data.get("is_primary_local_authority", False)),
            is_unincorporated=bool(data.get("is_unincorporated", False)),
            period=_coerce_optional_period(data.get("period")),
            coordinates=_coerce_optional_coordinates(data.get("coordinates")),
        )

    def to_json(self) -> str:
        """Serialize Location entity to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Location:
        """Deserialize a JSON string directly into a Location instance."""
        return cls.from_dict(parse_json_object(payload, entity_name="Location"))

    def __str__(self) -> str:
        return f"{self.canonical_name} [{self.category.value}] ({self.id.value})"

    def __repr__(self) -> str:
        return (
            f"Location(id={self.id!r}, canonical_name={self.canonical_name!r}, "
            f"category={self.category!r}, canonical_urn={self.canonical_urn!r})"
        )
