"""Path: src/gda/model/entity/site.py

Physical venue and archival site entity model implementations.

Operational Role:
    Defines Site representing physical venues, structures, cemeteries, churches,
    and repositories situated within civil jurisdictions. Inherits lifecycle
    management, dirty tracking, guarded copy-on-write evolution (evolve()),
    audit timestamps, soft-deprecation tombstones, and embedded Note collections
    from BaseEntity[SiteID], while temporarily mixing in SiteLegacyMutatorsMixin
    for backward-compatible scalar update_* methods through Batch 5.

Classes:
    Site: Primary physical venue, facility, or landmark entity model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gda.core.enums.site import SiteType
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.id import LocationID, SiteID
from gda.model.base._coerce import coerce_id, coerce_model_enum
from gda.model.base.address import Address
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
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
from gda.model.entity._compat.site import SiteLegacyMutatorsMixin

__version__ = "1.0.0+build.7"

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


_SITE_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "name": _resolve_site_name,
    "category": lambda v: coerce_model_enum(SiteType, v, field_name="category"),
    "location_id": lambda v: coerce_id(v, LocationID),
}


# ==============================================================================
# SITE DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Site(BaseEntity[SiteID], SiteLegacyMutatorsMixin):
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

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _SITE_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _SITE_URN_PATTERN
    _URN_FORMAT_HINT: ClassVar[str] = "urn:gda:site:<namespace>"

    def __post_init__(self) -> None:
        """Enforce domain invariants and structural boundary guards."""
        super().__post_init__()
        validate_entity_identity_and_urn(
            self,
            expected_id_cls=SiteID,
            id_pattern=self._ID_PATTERN,
            urn_pattern=self._URN_PATTERN,
            entity_name="Site",
            id_format_hint="SID-######",
            urn_format_hint=self._URN_FORMAT_HINT,
        )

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
        return cls(
            id=coerce_id(site_id, SiteID),
            name=_resolve_site_name(name),
            category=coerce_model_enum(SiteType, category, field_name="category"),
            canonical_urn=canonical_urn.strip() if canonical_urn else "",
            location_id=coerce_id(location_id, LocationID),
            audit=audit if audit is not None else AuditStamp.now(),
            tombstone=tombstone if tombstone is not None else Tombstone[SiteID](),
            notes=list(notes) if notes is not None else [],
            address=address,
            coordinates=coordinates,
            period=period,
            is_active=is_active,
        )

    # ==========================================================================
    # EVOLUTION COERCION & DOMAIN VERBS
    # ==========================================================================

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce Site-specific fields prior to BaseEntity.evolve() replacement."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _SITE_EVOLVE_COERCERS.get(key)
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
        return f"{self.canonical_name} [{self.category.value}] ({self.id.value})"

    def __repr__(self) -> str:
        return (
            f"Site(id={self.id!r}, canonical_name={self.canonical_name!r}, "
            f"category={self.category!r}, location_id={self.location_id!r})"
        )


SiteEntityModel = Site
