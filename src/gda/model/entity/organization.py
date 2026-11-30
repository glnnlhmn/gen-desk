"""Path: src/gda/model/entity/organization.py

Voluntary association, fraternal society, religious body, and civic organization entity model.

Operational Role:
    Defines Organization representing human associations and institutions that
    individuals join or affiliate with. Inherits lifecycle management, dirty
    tracking, guarded evolve(), audit timestamps, soft-deprecation tombstones,
    and embedded Note collections from BaseEntity[OrganizationID], while
    temporarily mixing in OrganizationLegacyMutatorsMixin for backward-compatible
    scalar update_* methods through Batch 5.

Classes:
    Organization: Primary voluntary association or institutional entity model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gda.core.enums import coerce_enum
from gda.core.enums.orgs import OrganizationCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.id import LocationID, OrganizationID, SiteID
from gda.model.base._coerce import coerce_id, coerce_optional_id
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
from gda.model.base.entity import (
    BaseEntity,
    deserialize_entity_envelope,
    parse_json_object,
    validate_entity_identity_and_urn,
)
from gda.model.base.name import HistoricVariant, NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity._compat.organization import OrganizationLegacyMutatorsMixin

__version__ = "1.0.0+build.6"

__all__ = [
    "Organization",
    "OrganizationEntityModel",
]

_ORG_ID_PATTERN: re.Pattern[str] = ENTITY_ID_REGEXES["ORG"]
_ORG_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["ORG"]


# ==============================================================================
# 1. MODULE-LEVEL COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_org_name(name: NameThing | str) -> NameThing:
    """Resolve NameThing instance or non-blank string into NameThing."""
    if isinstance(name, NameThing):
        return name
    if isinstance(name, str):
        clean_str = name.strip()
        if not clean_str:
            raise ModelFormatError("Organization 'name' cannot be empty or whitespace.")
        return NameThing.create(raw=clean_str, canonical=clean_str)
    raise TypeError(
        f"Organization 'name' must be an instance of NameThing or str, got {type(name).__name__}."
    )


def _resolve_org_category(category: OrganizationCategory | str) -> OrganizationCategory:
    """Resolve OrganizationCategory enum or string token."""
    if isinstance(category, OrganizationCategory):
        return category
    if isinstance(category, str):
        try:
            return coerce_enum(OrganizationCategory, category, field_name="category")
        except ModelFormatError as exc:
            raise ModelFormatError(f"Invalid OrganizationCategory value: '{category}'.") from exc
    raise TypeError(
        f"Organization 'category' must be OrganizationCategory or str, "
        f"got {type(category).__name__}."
    )


def _resolve_org_id_list(
    items: Sequence[OrganizationID | str] | None,
) -> list[OrganizationID]:
    """Coerce an optional sequence of OrganizationID or string tokens into OrganizationIDs."""
    if items is None:
        return []
    return [coerce_id(item, OrganizationID) for item in items]


def _coerce_optional_period(raw: Any) -> TimePeriod | None:
    """Coerce a TimePeriod instance or populated dict into TimePeriod | None."""
    if isinstance(raw, TimePeriod):
        return raw
    if isinstance(raw, dict) and (
        raw.get("start_date") is not None or raw.get("end_date") is not None
    ):
        return TimePeriod.from_dict(raw)
    return None


def _validate_org_relations(org: Organization) -> None:
    """Enforce non-self-referential hierarchy/lineage links and list uniqueness."""
    raw_id = org.id.value
    if org.parent_org_id is not None and org.parent_org_id.value == raw_id:
        raise ModelFormatError("Organization cannot be its own parent_org_id.")
    if org.id in org.predecessor_ids:
        raise ModelFormatError("Organization cannot reference itself in predecessor_ids.")
    if org.id in org.successor_ids:
        raise ModelFormatError("Organization cannot reference itself in successor_ids.")
    if len(org.predecessor_ids) != len(set(org.predecessor_ids)):
        raise ModelFormatError("Duplicate entries found in predecessor_ids.")
    if len(org.successor_ids) != len(set(org.successor_ids)):
        raise ModelFormatError("Duplicate entries found in successor_ids.")


_ORG_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "name": _resolve_org_name,
    "category": _resolve_org_category,
    "parent_org_id": lambda v: coerce_optional_id(v, OrganizationID),
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "meeting_site_id": lambda v: coerce_optional_id(v, SiteID),
    "predecessor_ids": _resolve_org_id_list,
    "successor_ids": _resolve_org_id_list,
}


# ==============================================================================
# 2. ORGANIZATION DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Organization(BaseEntity[OrganizationID], OrganizationLegacyMutatorsMixin):
    """Primary voluntary association, society, congregation, or institutional entity model."""

    name: NameThing = Field(
        ...,
        description="Standardized naming value object containing canonical and historic forms.",
    )
    category: OrganizationCategory = Field(
        ...,
        description="Controlled functional classification of the organization.",
    )
    canonical_urn: str = Field(
        ...,
        description="Semantic deterministic lookup URN (e.g., 'urn:gda:org:us:nh:concord:vfw_post_411').",
    )
    parent_org_id: OrganizationID | None = Field(
        default=None,
        description="Optional parent organization reference (e.g., Grand Lodge or national body).",
    )
    predecessor_ids: list[OrganizationID] = Field(
        default_factory=list,
        description="Prior organizations merged, split, or re-chartered into this entity.",
    )
    successor_ids: list[OrganizationID] = Field(
        default_factory=list,
        description="Subsequent organizations created or consolidated from this entity.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Optional civil jurisdiction where the organization or chapter operates.",
    )
    meeting_site_id: SiteID | None = Field(
        default=None,
        description="Optional physical Site reference where the organization meets or worships.",
    )
    period: TimePeriod | None = Field(
        default=None,
        description="Structured temporal bounds spanning charter/founding to dissolution.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the organization is currently active or extant.",
    )

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _ORG_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _ORG_URN_PATTERN
    _URN_FORMAT_HINT: ClassVar[str] = "urn:gda:org:<namespace>"

    def __post_init__(self) -> None:
        """Enforce domain invariants, institutional hierarchy integrity, and boundary guards."""
        super().__post_init__()
        validate_entity_identity_and_urn(
            self,
            expected_id_cls=OrganizationID,
            id_pattern=self._ID_PATTERN,
            urn_pattern=self._URN_PATTERN,
            entity_name="Organization",
            id_format_hint="ORG-######",
            urn_format_hint=self._URN_FORMAT_HINT,
        )
        _validate_org_relations(self)

    # ==========================================================================
    # PROPERTIES
    # ==========================================================================

    @property
    def canonical_name(self) -> str:
        """Forward standardized canonical modern string."""
        return self.name.canonical

    @property
    def parent_id(self) -> OrganizationID | None:
        """Return parent_org_id for structural parity with Location.parent_id."""
        return self.parent_org_id

    @property
    def aliases(self) -> list[str]:
        """Forward colloquial naming aliases from naming value object."""
        return self.name.aliases

    @property
    def alternate_names(self) -> list[str]:
        """Forward aliases list for parity with Location and Site."""
        return self.name.aliases

    @property
    def historical_names(self) -> list[HistoricVariant]:
        """Forward date-bounded evolutionary naming phases from naming value object."""
        return self.name.historic

    @property
    def date_founded(self) -> EventDate | None:
        """Convenience accessor for organization founding/charter date from period."""
        return self.period.start_date if self.period is not None else None

    @property
    def date_dissolved(self) -> EventDate | None:
        """Convenience accessor for organization dissolution date from period."""
        return self.period.end_date if self.period is not None else None

    # ==========================================================================
    # FACTORY
    # ==========================================================================

    @classmethod
    def create(
        cls,
        org_id: OrganizationID | str,
        name: NameThing | str,
        category: OrganizationCategory | str,
        canonical_urn: str,
        parent_org_id: OrganizationID | str | None = None,
        predecessor_ids: Sequence[OrganizationID | str] | None = None,
        successor_ids: Sequence[OrganizationID | str] | None = None,
        location_id: LocationID | str | None = None,
        meeting_site_id: SiteID | str | None = None,
        audit: AuditStamp | None = None,
        tombstone: Tombstone[OrganizationID] | None = None,
        notes: Sequence[Note] | None = None,
        period: TimePeriod | None = None,
        is_active: bool = True,
    ) -> Organization:
        """Factory constructor instantiating a validated Organization entity."""
        return cls(
            id=coerce_id(org_id, OrganizationID),
            name=_resolve_org_name(name),
            category=_resolve_org_category(category),
            canonical_urn=canonical_urn.strip() if canonical_urn else "",
            parent_org_id=coerce_optional_id(parent_org_id, OrganizationID),
            predecessor_ids=_resolve_org_id_list(predecessor_ids),
            successor_ids=_resolve_org_id_list(successor_ids),
            location_id=coerce_optional_id(location_id, LocationID),
            meeting_site_id=coerce_optional_id(meeting_site_id, SiteID),
            audit=audit if audit is not None else AuditStamp.now(),
            tombstone=tombstone if tombstone is not None else Tombstone[OrganizationID](),
            notes=list(notes) if notes is not None else [],
            period=period,
            is_active=is_active,
        )

    # ==========================================================================
    # EVOLUTION COERCION & DOMAIN VERBS
    # ==========================================================================

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce Organization-specific fields prior to BaseEntity.evolve() replacement."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _ORG_EVOLVE_COERCERS.get(key)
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

    def add_predecessor(self, predecessor_id: OrganizationID | str) -> Self:
        """Return a new immutable copy with unique predecessor organization appended."""
        res_id = coerce_id(predecessor_id, OrganizationID)
        if res_id in self.predecessor_ids:
            return self
        return self.evolve(predecessor_ids=[*self.predecessor_ids, res_id])

    def remove_predecessor(self, predecessor_id: OrganizationID | str) -> Self:
        """Return a new immutable copy with predecessor organization removed."""
        res_id = coerce_id(predecessor_id, OrganizationID)
        filtered = [pid for pid in self.predecessor_ids if pid != res_id]
        return self.evolve(predecessor_ids=filtered)

    def add_successor(self, successor_id: OrganizationID | str) -> Self:
        """Return a new immutable copy with unique successor organization appended."""
        res_id = coerce_id(successor_id, OrganizationID)
        if res_id in self.successor_ids:
            return self
        return self.evolve(successor_ids=[*self.successor_ids, res_id])

    def remove_successor(self, successor_id: OrganizationID | str) -> Self:
        """Return a new immutable copy with successor organization removed."""
        res_id = coerce_id(successor_id, OrganizationID)
        filtered = [sid for sid in self.successor_ids if sid != res_id]
        return self.evolve(successor_ids=filtered)

    # ==========================================================================
    # SERIALIZATION & DESERIALIZATION
    # ==========================================================================

    def to_dict(self) -> dict[str, Any]:
        """Serialize Organization entity to a dictionary payload."""
        data: dict[str, Any] = {
            "id": self.id.value,
            "name": self.name.to_dict(),
            "category": self.category.value,
            "canonical_urn": self.canonical_urn,
            "predecessor_ids": [pid.value for pid in self.predecessor_ids],
            "successor_ids": [sid.value for sid in self.successor_ids],
            "is_active": self.is_active,
            "audit": self.audit.to_dict(),
            "tombstone": self.tombstone.to_dict(),
            "notes": [n.to_dict() for n in self.notes],
        }
        if self.parent_org_id is not None:
            data["parent_org_id"] = self.parent_org_id.value
        if self.location_id is not None:
            data["location_id"] = self.location_id.value
        if self.meeting_site_id is not None:
            data["meeting_site_id"] = self.meeting_site_id.value
        if self.period is not None:
            data["period"] = self.period.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Organization:
        """Deserialize a dictionary payload into an immutable Organization entity."""
        if not isinstance(data, dict):
            raise ModelFormatError("Organization payload must be a dictionary.")

        raw_id = data.get("id")
        raw_name = data.get("name")
        raw_category = data.get("category")
        if not raw_id:
            raise ModelFormatError("Missing required field 'id' for Organization.")
        if not raw_name:
            raise ModelFormatError("Missing required field 'name' for Organization.")
        if not raw_category:
            raise ModelFormatError("Missing required field 'category' for Organization.")

        resolved_name: NameThing | str = (
            NameThing.from_dict(raw_name) if isinstance(raw_name, dict) else raw_name
        )
        audit_obj, tombstone_obj, notes_list = deserialize_entity_envelope(
            data, id_cls=OrganizationID
        )

        raw_parent = data.get("parent_org_id")
        raw_loc = data.get("location_id")
        raw_site = data.get("meeting_site_id")

        return cls.create(
            org_id=str(raw_id),
            name=resolved_name,
            category=str(raw_category),
            canonical_urn=str(data.get("canonical_urn", "")),
            parent_org_id=str(raw_parent) if raw_parent else None,
            predecessor_ids=data.get("predecessor_ids"),
            successor_ids=data.get("successor_ids"),
            location_id=str(raw_loc) if raw_loc else None,
            meeting_site_id=str(raw_site) if raw_site else None,
            audit=audit_obj,
            tombstone=tombstone_obj,
            notes=notes_list,
            period=_coerce_optional_period(data.get("period")),
            is_active=bool(data.get("is_active", True)),
        )

    def to_json(self) -> str:
        """Serialize Organization entity to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Organization:
        """Deserialize a JSON string directly into an Organization instance."""
        return cls.from_dict(parse_json_object(payload, entity_name="Organization"))

    def __str__(self) -> str:
        return f"{self.canonical_name} [{self.category.value}] ({self.id.value})"

    def __repr__(self) -> str:
        return (
            f"Organization(id={self.id!r}, canonical_name={self.canonical_name!r}, "
            f"category={self.category!r}, parent_org_id={self.parent_org_id!r})"
        )


OrganizationEntityModel = Organization
