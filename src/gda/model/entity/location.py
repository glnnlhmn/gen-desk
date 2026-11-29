"""Path: src/gda/model/entity/location.py

Jurisdictional boundary and administrative entity model.

Operational Role:
    Defines the Location domain entity representing administrative jurisdictions
    (countries, statoids, counties, civil townships, municipalities, unincorporated
    places). Inherits lifecycle management, audit timestamps, soft-deprecation
    tombstones, and copy-on-write embedded Note collections from
    BaseEntity[LocationID]. Incorporates NameThing for canonical and historical
    naming, Coordinates from gda.model.base.geo, explicit dirty state tracking
    (_dirty), and full dictionary/JSON serialization parity.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gda.core.dates import utc_now_iso
from gda.core.enums.archival import NoteType
from gda.core.enums.location import JurisdictionCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import LocationID, NoteID
from gda.model.base._coerce import coerce_model_enum
from gda.model.base.audit import AuditStamp
from gda.model.base.date import TimePeriod
from gda.model.base.entity import (
    BaseEntity,
    deserialize_entity_envelope,
    parse_json_object,
)
from gda.model.base.geo import Coordinates
from gda.model.base.name import HistoricVariant, NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone

__version__ = "1.0.0+build.5"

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
    return [item if isinstance(item, LocationID) else LocationID(item) for item in items]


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


# ==============================================================================
# LOCATION DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Location(BaseEntity[LocationID]):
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
    _dirty: bool = Field(
        default=False,
        description="True if entity has unpersisted state changes in working memory.",
    )

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _LOCATION_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _LOCATION_URN_PATTERN

    def __post_init__(self) -> None:
        """Enforce domain invariants, relational integrity, and boundary checks."""
        super().__post_init__()

        if not isinstance(self.id, LocationID):
            raise TypeError(
                f"Location 'id' must be an instance of LocationID, got {type(self.id).__name__}."
            )

        raw_id = self.id.value
        if not self._ID_PATTERN.match(raw_id):
            raise ModelFormatError(
                f"Invalid LocationID format: '{raw_id}'. Must match 'LOC-######'."
            )

        clean_urn = self.canonical_urn.strip() if self.canonical_urn else ""
        if not clean_urn or not self._URN_PATTERN.match(clean_urn):
            raise ModelFormatError(
                f"Invalid canonical_urn format: '{self.canonical_urn}'. "
                "Must match 'urn:gda:loc:<namespace>'."
            )
        if clean_urn != self.canonical_urn:
            object.__setattr__(self, "canonical_urn", clean_urn)

        if (
            self.tombstone.is_deprecated
            and self.tombstone.superseded_by is not None
            and self.tombstone.superseded_by.value == raw_id
        ):
            raise ModelFormatError("Location cannot be superseded by itself.")

        _validate_location_relations(self)

    # ==========================================================================
    # PROPERTIES
    # ==========================================================================

    @property
    def canonical_name(self) -> str:
        """Forward standardized canonical modern string."""
        return self.name.canonical

    @property
    def is_dirty(self) -> bool:
        """Return True if entity has unpersisted in-memory modifications."""
        return self._dirty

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
        resolved_id = (
            location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        )
        resolved_name = _resolve_location_name(name)
        resolved_cat = coerce_model_enum(JurisdictionCategory, category, field_name="category")
        resolved_parent = (
            parent_id
            if parent_id is None or isinstance(parent_id, LocationID)
            else LocationID(parent_id)
        )

        return cls(
            id=resolved_id,
            name=resolved_name,
            category=resolved_cat,
            canonical_urn=canonical_urn.strip() if canonical_urn else "",
            audit=audit if audit is not None else AuditStamp.now(),
            tombstone=tombstone if tombstone is not None else Tombstone[LocationID](),
            notes=list(notes) if notes is not None else [],
            parent_id=resolved_parent,
            predecessor_ids=_resolve_location_id_list(predecessor_ids),
            successor_ids=_resolve_location_id_list(successor_ids),
            is_primary_local_authority=is_primary_local_authority,
            is_unincorporated=is_unincorporated,
            period=period,
            coordinates=coordinates,
            _dirty=False,
        )

    # ==========================================================================
    # COPY-ON-WRITE MUTATORS
    # ==========================================================================

    def mark_clean(self) -> Self:
        """Return a new immutable copy marking entity as clean (persisted to storage)."""
        if not self._dirty:
            return self
        return replace(self, _dirty=False)

    def mark_dirty(self) -> Self:
        """Return a new immutable copy marking entity as modified in memory."""
        if self._dirty:
            return self
        return replace(self, _dirty=True)

    def add_alias(self, alias: str) -> Self:
        """Return a new immutable copy with unique alias appended to naming value object."""
        updated_name = self.name.add_alias(alias)
        if updated_name is self.name:
            return self
        return replace(
            self,
            name=updated_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def remove_alias(self, alias: str) -> Self:
        """Return a new immutable copy with alias removed from naming value object."""
        updated_name = self.name.remove_alias(alias)
        if updated_name is self.name:
            return self
        return replace(
            self,
            name=updated_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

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
        return replace(
            self,
            name=updated_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def remove_historic_variant(self, raw: str) -> Self:
        """Return a new immutable copy removing matching historic naming phase by raw text."""
        updated_name = self.name.remove_historic_variant(raw)
        if updated_name is self.name:
            return self
        return replace(
            self,
            name=updated_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_name(self, name: NameThing | str) -> Self:
        """Return a new immutable copy with updated naming value object."""
        new_name = _resolve_location_name(name)
        if new_name == self.name:
            return self
        return replace(
            self,
            name=new_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_category(self, category: JurisdictionCategory | str) -> Self:
        """Return a new immutable copy with updated jurisdictional category."""
        res_cat = coerce_model_enum(JurisdictionCategory, category, field_name="category")
        if res_cat == self.category:
            return self
        return replace(
            self,
            category=res_cat,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_parent(self, parent_id: LocationID | str | None) -> Self:
        """Return a new immutable copy with updated parent jurisdiction."""
        res_parent = (
            parent_id
            if parent_id is None or isinstance(parent_id, LocationID)
            else LocationID(parent_id)
        )
        if res_parent == self.id:
            raise ModelFormatError("Location cannot be its own parent.")
        if res_parent == self.parent_id:
            return self
        return replace(
            self,
            parent_id=res_parent,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_urn(self, canonical_urn: str) -> Self:
        """Return a new immutable copy with updated canonical URN."""
        clean_urn = canonical_urn.strip() if canonical_urn else ""
        if not clean_urn or not self._URN_PATTERN.match(clean_urn):
            raise ModelFormatError(
                f"Invalid canonical_urn format: '{clean_urn}'. Must match 'urn:gda:loc:<namespace>'."
            )
        if clean_urn == self.canonical_urn:
            return self
        return replace(
            self,
            canonical_urn=clean_urn,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_authority(self, is_primary_local_authority: bool) -> Self:
        """Return a new immutable copy with updated primary local record-keeping authority flag."""
        if is_primary_local_authority == self.is_primary_local_authority:
            return self
        return replace(
            self,
            is_primary_local_authority=is_primary_local_authority,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_unincorporated(self, is_unincorporated: bool) -> Self:
        """Return a new immutable copy with updated municipal incorporation flag."""
        if is_unincorporated == self.is_unincorporated:
            return self
        return replace(
            self,
            is_unincorporated=is_unincorporated,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def add_predecessor(self, predecessor_id: LocationID | str) -> Self:
        """Return a new immutable copy with unique predecessor jurisdiction appended."""
        res_id = (
            predecessor_id if isinstance(predecessor_id, LocationID) else LocationID(predecessor_id)
        )
        if res_id == self.id:
            raise ModelFormatError("Location cannot reference itself in predecessor_ids.")
        if res_id in self.predecessor_ids:
            return self
        return replace(
            self,
            predecessor_ids=[*self.predecessor_ids, res_id],
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def remove_predecessor(self, predecessor_id: LocationID | str) -> Self:
        """Return a new immutable copy with predecessor jurisdiction removed."""
        res_id = (
            predecessor_id if isinstance(predecessor_id, LocationID) else LocationID(predecessor_id)
        )
        filtered = [pid for pid in self.predecessor_ids if pid != res_id]
        if len(filtered) == len(self.predecessor_ids):
            return self
        return replace(
            self,
            predecessor_ids=filtered,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def add_successor(self, successor_id: LocationID | str) -> Self:
        """Return a new immutable copy with unique successor jurisdiction appended."""
        res_id = successor_id if isinstance(successor_id, LocationID) else LocationID(successor_id)
        if res_id == self.id:
            raise ModelFormatError("Location cannot reference itself in successor_ids.")
        if res_id in self.successor_ids:
            return self
        return replace(
            self,
            successor_ids=[*self.successor_ids, res_id],
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def remove_successor(self, successor_id: LocationID | str) -> Self:
        """Return a new immutable copy with successor jurisdiction removed."""
        res_id = successor_id if isinstance(successor_id, LocationID) else LocationID(successor_id)
        filtered = [sid for sid in self.successor_ids if sid != res_id]
        if len(filtered) == len(self.successor_ids):
            return self
        return replace(
            self,
            successor_ids=filtered,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_coordinates(self, coordinates: Coordinates | None) -> Self:
        """Return a new immutable copy with updated spatial coordinates."""
        if coordinates == self.coordinates:
            return self
        return replace(
            self,
            coordinates=coordinates,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated temporal bounds."""
        if period == self.period:
            return self
        return replace(
            self,
            period=period,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_note(
        self,
        note_id: NoteID | str,
        text: str | None = None,
        title: str | None = None,
        note_type: NoteType | str | None = None,
        tags: list[str] | None = None,
    ) -> Self:
        """Return a new immutable copy with the targeted embedded note updated."""
        updated = super().update_note(
            note_id=note_id,
            text=text,
            title=title,
            note_type=note_type,
            tags=tags,
        )
        if updated is self:
            return self
        return replace(updated, _dirty=True)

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
        """Render concise human-readable jurisdictional representation."""
        return f"{self.canonical_name} [{self.category.value}] ({self.id.value})"

    def __repr__(self) -> str:
        return (
            f"Location(id={self.id!r}, canonical_name={self.canonical_name!r}, "
            f"category={self.category!r}, canonical_urn={self.canonical_urn!r})"
        )
