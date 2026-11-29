"""Path: src/gda/model/entity/site.py

Physical venue and archival site entity model implementations.

Operational Role:
    Defines Site representing physical venues, structures, cemeteries, churches,
    and repositories situated within civil jurisdictions. Inherits lifecycle
    management, audit timestamps, soft-deprecation tombstones, and embedded Note
    collections from BaseEntity[SiteID]. Incorporates NameThing for structured
    temporal naming evolution, SiteType for controlled classification, Address
    for physical location, Coordinates from gda.model.base.geo, explicit in-memory
    dirty tracking (_dirty), and full dictionary/JSON serialization parity.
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
from gda.core.enums.site import SiteType
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import LocationID, NoteID, SiteID
from gda.model.base._coerce import coerce_model_enum
from gda.model.base.address import Address
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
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

__all__ = [
    "Site",
    "SiteEntityModel",
]

_SITE_ID_PATTERN: re.Pattern[str] = ENTITY_ID_REGEXES["SID"]
_SITE_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["SID"]


# ==============================================================================
# MODULE-LEVEL COERCION HELPERS
# ==============================================================================


def _resolve_site_name(name: NameThing | str) -> NameThing:
    """Resolve NameThing instance or non-blank string into NameThing."""
    if isinstance(name, NameThing):
        return name
    if isinstance(name, str):
        clean_str = name.strip()
        if not clean_str:
            raise ModelFormatError("Site 'name' cannot be empty or whitespace.")
        return NameThing.create(raw=clean_str, canonical=clean_str)
    raise TypeError(
        f"Site 'name' must be an instance of NameThing or str, got {type(name).__name__}."
    )


def _coerce_optional_address(raw: Any) -> Address | None:
    """Coerce an Address instance or dict into Address | None."""
    if isinstance(raw, Address):
        return raw
    if isinstance(raw, dict):
        return Address.from_dict(raw)
    return None


def _coerce_optional_coordinates(raw: Any) -> Coordinates | None:
    """Coerce a Coordinates instance or dict into Coordinates | None."""
    if isinstance(raw, Coordinates):
        return raw
    if isinstance(raw, dict):
        return Coordinates.from_dict(raw)
    return None


def _coerce_optional_period(raw: Any) -> TimePeriod | None:
    """Coerce a TimePeriod instance or populated dict into TimePeriod | None."""
    if isinstance(raw, TimePeriod):
        return raw
    if isinstance(raw, dict) and (
        raw.get("start_date") is not None or raw.get("end_date") is not None
    ):
        return TimePeriod.from_dict(raw)
    return None


# ==============================================================================
# SITE DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Site(BaseEntity[SiteID]):
    """Primary physical venue, facility, or landmark entity model."""

    name: NameThing = Field(
        ...,
        description="Standardized naming value object containing canonical and historic forms.",
    )
    category: SiteType = Field(
        ..., description="Controlled functional classification of the physical venue."
    )
    canonical_urn: str = Field(
        ...,
        description="Semantic deterministic lookup URN (e.g., 'urn:gda:site:us:nh:bow:cemetery').",
    )
    location_id: LocationID = Field(
        ..., description="Foreign key reference to governing civil jurisdiction."
    )
    address: Address | None = Field(
        default=None, description="Optional physical or street-level postal address."
    )
    coordinates: Coordinates | None = Field(
        default=None,
        description="Geographic coordinates marking site entrance or centroid.",
    )
    period: TimePeriod | None = Field(
        default=None,
        description="Structured temporal bounds spanning establishment to closure.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the facility is currently extant or operational.",
    )
    _dirty: bool = Field(
        default=False,
        description="True if entity has unpersisted state changes in working memory.",
    )

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _SITE_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _SITE_URN_PATTERN

    def __post_init__(self) -> None:
        """Enforce domain invariants and structural boundary guards."""
        super().__post_init__()

        if not isinstance(self.id, SiteID):
            raise TypeError(
                f"Site 'id' must be an instance of SiteID, got {type(self.id).__name__}."
            )

        raw_id = self.id.value
        if not self._ID_PATTERN.match(raw_id):
            raise ModelFormatError(f"Invalid SiteID format: '{raw_id}'. Must match 'SID-######'.")

        clean_urn = self.canonical_urn.strip() if self.canonical_urn else ""
        if not clean_urn or not self._URN_PATTERN.match(clean_urn):
            raise ModelFormatError(
                f"Invalid canonical_urn format: '{self.canonical_urn}'. "
                "Must match 'urn:gda:site:<namespace>'."
            )
        if clean_urn != self.canonical_urn:
            object.__setattr__(self, "canonical_urn", clean_urn)

        if (
            self.tombstone.is_deprecated
            and self.tombstone.superseded_by is not None
            and self.tombstone.superseded_by.value == raw_id
        ):
            raise ModelFormatError("Site cannot be superseded by itself.")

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
    def date_established(self) -> EventDate | None:
        """Convenience accessor for site establishment date from period."""
        return self.period.start_date if self.period is not None else None

    @property
    def date_closed(self) -> EventDate | None:
        """Convenience accessor for site closure date from period."""
        return self.period.end_date if self.period is not None else None

    # ==========================================================================
    # FACTORY
    # ==========================================================================

    @classmethod
    def create(
        cls,
        site_id: SiteID | str,
        name: NameThing | str,
        category: SiteType | str,
        canonical_urn: str,
        location_id: LocationID | str,
        audit: AuditStamp | None = None,
        tombstone: Tombstone[SiteID] | None = None,
        notes: Sequence[Note] | None = None,
        address: Address | None = None,
        coordinates: Coordinates | None = None,
        period: TimePeriod | None = None,
        is_active: bool = True,
    ) -> Site:
        """Factory constructor instantiating a validated Site entity."""
        resolved_id = site_id if isinstance(site_id, SiteID) else SiteID(site_id)
        resolved_name = _resolve_site_name(name)
        resolved_cat = coerce_model_enum(SiteType, category, field_name="category")
        resolved_loc = (
            location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        )

        return cls(
            id=resolved_id,
            name=resolved_name,
            category=resolved_cat,
            canonical_urn=canonical_urn.strip() if canonical_urn else "",
            location_id=resolved_loc,
            audit=audit if audit is not None else AuditStamp.now(),
            tombstone=tombstone if tombstone is not None else Tombstone[SiteID](),
            notes=list(notes) if notes is not None else [],
            address=address,
            coordinates=coordinates,
            period=period,
            is_active=is_active,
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
        new_name = _resolve_site_name(name)
        if new_name == self.name:
            return self
        return replace(
            self,
            name=new_name,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_category(self, category: SiteType | str) -> Self:
        """Return a new immutable copy with updated site classification."""
        res_cat = coerce_model_enum(SiteType, category, field_name="category")
        if res_cat == self.category:
            return self
        return replace(
            self,
            category=res_cat,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_location(self, location_id: LocationID | str) -> Self:
        """Return a new immutable copy with updated governing jurisdiction."""
        res_loc = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        if res_loc == self.location_id:
            return self
        return replace(
            self,
            location_id=res_loc,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_address(self, address: Address | None) -> Self:
        """Return a new immutable copy with updated physical street address."""
        if address == self.address:
            return self
        return replace(
            self,
            address=address,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_coordinates(self, coordinates: Coordinates | None) -> Self:
        """Return a new immutable copy with updated geospatial coordinates."""
        if coordinates == self.coordinates:
            return self
        return replace(
            self,
            coordinates=coordinates,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated temporal lifespan bounds."""
        if period == self.period:
            return self
        return replace(
            self,
            period=period,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_active(self, is_active: bool) -> Self:
        """Return a new immutable copy with updated operational status."""
        if is_active == self.is_active:
            return self
        return replace(
            self,
            is_active=is_active,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
            _dirty=True,
        )

    def update_urn(self, canonical_urn: str) -> Self:
        """Return a new immutable copy with updated canonical URN."""
        clean_urn = canonical_urn.strip() if canonical_urn else ""
        if not clean_urn or not self._URN_PATTERN.match(clean_urn):
            raise ModelFormatError(
                f"Invalid canonical_urn format: '{clean_urn}'. "
                "Must match 'urn:gda:site:<namespace>'."
            )
        if clean_urn == self.canonical_urn:
            return self
        return replace(
            self,
            canonical_urn=clean_urn,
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
        """Serialize Site entity to a dictionary payload."""
        data: dict[str, Any] = {
            "id": self.id.value,
            "name": self.name.to_dict(),
            "category": self.category.value,
            "canonical_urn": self.canonical_urn,
            "location_id": self.location_id.value,
            "is_active": self.is_active,
            "audit": self.audit.to_dict(),
            "tombstone": self.tombstone.to_dict(),
            "notes": [n.to_dict() for n in self.notes],
        }
        if self.address is not None:
            data["address"] = self.address.to_dict()
        if self.coordinates is not None:
            data["coordinates"] = self.coordinates.to_dict()
        if self.period is not None:
            data["period"] = self.period.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Site:
        """Deserialize a dictionary payload into an immutable Site entity."""
        if not isinstance(data, dict):
            raise ModelFormatError("Site payload must be a dictionary.")

        raw_id = data.get("id")
        raw_name = data.get("name")
        raw_category = data.get("category")
        raw_location_id = data.get("location_id")
        if not raw_id:
            raise ModelFormatError("Missing required field 'id' for Site.")
        if not raw_name:
            raise ModelFormatError("Missing required field 'name' for Site.")
        if not raw_category:
            raise ModelFormatError("Missing required field 'category' for Site.")
        if not raw_location_id:
            raise ModelFormatError("Missing required field 'location_id' for Site.")

        resolved_name: NameThing | str = (
            NameThing.from_dict(raw_name) if isinstance(raw_name, dict) else raw_name
        )
        audit_obj, tombstone_obj, notes_list = deserialize_entity_envelope(data, id_cls=SiteID)

        return cls.create(
            site_id=str(raw_id),
            name=resolved_name,
            category=str(raw_category),
            canonical_urn=str(data.get("canonical_urn", "")),
            location_id=str(raw_location_id),
            audit=audit_obj,
            tombstone=tombstone_obj,
            notes=notes_list,
            address=_coerce_optional_address(data.get("address")),
            coordinates=_coerce_optional_coordinates(data.get("coordinates")),
            period=_coerce_optional_period(data.get("period")),
            is_active=bool(data.get("is_active", True)),
        )

    def to_json(self) -> str:
        """Serialize Site entity to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Site:
        """Deserialize a JSON string directly into a Site instance."""
        return cls.from_dict(parse_json_object(payload, entity_name="Site"))

    def __str__(self) -> str:
        """Return concise human-readable string representation of the site entity."""
        return f"{self.canonical_name} [{self.category.value}] ({self.id.value})"

    def __repr__(self) -> str:
        return (
            f"Site(id={self.id!r}, canonical_name={self.canonical_name!r}, "
            f"category={self.category!r}, location_id={self.location_id!r})"
        )


SiteEntityModel = Site
