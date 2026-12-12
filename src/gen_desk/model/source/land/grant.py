"""Path: src/gen_desk/model/source/land/grant.py

Sovereign land grants, patents, land warrants, bounty land claims, and metes-and-bounds surveys.

Operational Role:
    Defines LandGrantRecord (extending SourceRecord) to capture primary documentary
    evidence from federal General Land Office patents, colonial and state proprietary
    grants, military bounty land warrants, homestead certificates, and official
    cadastral surveys with guarded evolve() coercion.

Classes:
    LandGrantRecord: Primary archival record for sovereign land grants and patents.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.land import LandGrantBasis
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_optional_event_date
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.land.deed import LandParcel

__version__ = "1.0.1+build.1"

__all__ = [
    "LandGrantRecord",
]

_GRANT_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.LAND,
        SourceRecordCategory.PROPERTY,
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.MILITARY,
    }
)

_GRANT_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.PATENT,
        SourceRecordType.WARRANT,
        SourceRecordType.SURVEY,
    }
)

_LAND_URN_PATTERN: re.Pattern[str] = URN_REGEXES["LAND"]


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_land_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:LAND:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:LAND:"):
        if not _LAND_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Land URN syntax: '{token}'. "
                "Must match 'URN:LAND:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _coerce_parcel(parcel: LandParcel | dict[str, Any]) -> LandParcel:
    """Hydrate a LandParcel instance or dictionary."""
    return parcel if isinstance(parcel, LandParcel) else LandParcel.from_dict(parcel)


def _validate_grant_fields(record: LandGrantRecord) -> None:
    """Enforce category, record_type, and required string hygiene."""
    cls_name = record.__class__.__name__
    if record.record_category not in record.ALLOWED_CATEGORIES:
        raise ModelFormatError(
            f"{cls_name} requires record_category in "
            f"{sorted(c.value for c in record.ALLOWED_CATEGORIES)}, "
            f"got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, "
            f"got '{record.record_type.value}'."
        )
    for field_name in ("issuing_authority", "instrument_locator", "patentee_name_raw"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


def _validate_grant_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit structure, and surveyor container on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "issuing_authority",
        "instrument_locator",
        "patentee_name_raw",
        "parcel",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "LandGrantRecord requires source_id, source_urn, description, repository_id, "
            "audit, issuing_authority, instrument_locator, patentee_name_raw, and parcel."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("LandGrantRecord audit must be an AuditStamp or dictionary.")
    if not isinstance(data.get("surveyor_or_chain_carriers", []), (list, tuple)):
        raise ModelFormatError(
            "LandGrantRecord 'surveyor_or_chain_carriers' must be a list or tuple."
        )


_GRANT_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_land_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "parcel": _coerce_parcel,
    "office_location_id": lambda v: coerce_optional_id(v, LocationID),
    "grant_basis": lambda v: coerce_optional_enum(LandGrantBasis, v, field_name="grant_basis"),
    "patentee_id": lambda v: coerce_optional_id(v, IndividualID),
    "assignee_id": lambda v: coerce_optional_id(v, IndividualID),
    "date_warrant_or_entry": lambda v: coerce_optional_event_date(v, "date_warrant_or_entry"),
    "date_surveyed": lambda v: coerce_optional_event_date(v, "date_surveyed"),
    "date_patented": lambda v: coerce_optional_event_date(v, "date_patented"),
}


# ==============================================================================
# 2. LAND GRANT SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class LandGrantRecord(SourceRecord):
    """Primary archival record documenting a sovereign land patent, warrant, or survey."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.LAND,
        description="High-level archival domain category (LAND, PROPERTY, LEGAL, MILITARY).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.PATENT,
        description="Specific public-domain grant classification (PATENT, WARRANT, SURVEY).",
    )
    issuing_authority: str = Field(
        ...,
        description="Verbatim sovereign, colonial, state, or federal granting authority.",
    )
    instrument_locator: str = Field(
        ...,
        description="Primary archival call number, patent volume/page, or warrant locator.",
    )
    patentee_name_raw: str = Field(
        ...,
        description="Verbatim name of the patentee, warrantee, or primary claimant.",
    )
    parcel: LandParcel = Field(
        ...,
        description="Granted or surveyed parcel with acreage, boundaries, and neighbors.",
    )
    land_office_raw: str | None = Field(
        default=None,
        description="Verbatim local land office or secretary's office name.",
    )
    office_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the issuing land office.",
    )
    patent_or_warrant_number: str | None = Field(
        default=None,
        description="Official patent, warrant, or survey serial number.",
    )
    certificate_or_entry_number: str | None = Field(
        default=None,
        description="Final certificate, cash entry, or homestead application number.",
    )
    grant_basis: LandGrantBasis | None = Field(
        default=None,
        description="Statutory or customary basis (CASH_ENTRY, HOMESTEAD, BOUNTY_LAND, PREEMPTION, PROPRIETARY_GRANT, OTHER).",
    )
    military_service_reference: str | None = Field(
        default=None,
        description="Verbatim military unit, war, or bounty act citation if bounty land.",
    )
    patentee_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the patentee or warrantee.",
    )
    assignee_name_raw: str | None = Field(
        default=None,
        description="Verbatim name of assignee if warrant was transferred before patenting.",
    )
    assignee_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the assignee if linked.",
    )
    surveyor_or_chain_carriers: tuple[str, ...] = Field(
        default=(),
        description="Ordered tuple of county/deputy surveyor and sworn chain-carrier names.",
    )
    date_warrant_or_entry: EventDate | None = Field(
        default=None,
        description="Date the warrant was issued or the land office entry was filed.",
    )
    date_surveyed: EventDate | None = Field(
        default=None,
        description="Date the tract was surveyed on the ground.",
    )
    date_patented: EventDate | None = Field(
        default=None,
        description="Date the final patent or royal/proprietary grant was sealed.",
    )
    aliquot_description: str | None = Field(
        default=None,
        description="Public Land Survey System (PLSS) aliquot part, section, township, and range.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _GRANT_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _GRANT_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and required string hygiene."""
        super().__post_init__()
        _validate_grant_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce LandGrantRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _GRANT_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        issuing_authority: str,
        instrument_locator: str,
        patentee_name_raw: str,
        parcel: LandParcel | dict[str, Any],
        record_category: SourceRecordCategory | str = SourceRecordCategory.LAND,
        record_type: SourceRecordType | str = SourceRecordType.PATENT,
        land_office_raw: str | None = None,
        office_location_id: LocationID | str | None = None,
        patent_or_warrant_number: str | None = None,
        certificate_or_entry_number: str | None = None,
        grant_basis: LandGrantBasis | str | None = None,
        military_service_reference: str | None = None,
        patentee_id: IndividualID | str | None = None,
        assignee_name_raw: str | None = None,
        assignee_id: IndividualID | str | None = None,
        surveyor_or_chain_carriers: Iterable[str] | None = None,
        date_warrant_or_entry: EventDate | dict[str, Any] | str | None = None,
        date_surveyed: EventDate | dict[str, Any] | str | None = None,
        date_patented: EventDate | dict[str, Any] | str | None = None,
        aliquot_description: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> LandGrantRecord:
        """Factory constructor instantiating a validated LandGrantRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_land_urn(source_urn),
            record_category=record_category,
            description=description,
            repository_id=repository_id,
            audit=audit,
            media_ids=media_ids,
            associated_people=associated_people,
            tombstone=tombstone,
        )
        return cls(
            **base_kwargs,
            record_type=coerce_model_enum(SourceRecordType, record_type, field_name="record_type"),
            issuing_authority=issuing_authority,
            instrument_locator=instrument_locator,
            patentee_name_raw=patentee_name_raw,
            parcel=_coerce_parcel(parcel),
            land_office_raw=land_office_raw,
            office_location_id=coerce_optional_id(office_location_id, LocationID),
            patent_or_warrant_number=patent_or_warrant_number,
            certificate_or_entry_number=certificate_or_entry_number,
            grant_basis=coerce_optional_enum(LandGrantBasis, grant_basis, field_name="grant_basis"),
            military_service_reference=military_service_reference,
            patentee_id=coerce_optional_id(patentee_id, IndividualID),
            assignee_name_raw=assignee_name_raw,
            assignee_id=coerce_optional_id(assignee_id, IndividualID),
            surveyor_or_chain_carriers=tuple(surveyor_or_chain_carriers or ()),
            date_warrant_or_entry=coerce_optional_event_date(
                date_warrant_or_entry, "date_warrant_or_entry"
            ),
            date_surveyed=coerce_optional_event_date(date_surveyed, "date_surveyed"),
            date_patented=coerce_optional_event_date(date_patented, "date_patented"),
            aliquot_description=aliquot_description,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize LandGrantRecord to a dictionary."""
        data = super().to_dict()
        data["surveyor_or_chain_carriers"] = list(self.surveyor_or_chain_carriers)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LandGrantRecord:
        """Deserialize a dictionary payload into a LandGrantRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("LandGrantRecord payload must be a dictionary.")
        _validate_grant_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            issuing_authority=str(data["issuing_authority"]),
            instrument_locator=str(data["instrument_locator"]),
            patentee_name_raw=str(data["patentee_name_raw"]),
            parcel=data["parcel"],
            record_category=data.get("record_category", SourceRecordCategory.LAND),
            record_type=data.get("record_type", SourceRecordType.PATENT),
            land_office_raw=data.get("land_office_raw"),
            office_location_id=data.get("office_location_id"),
            patent_or_warrant_number=data.get("patent_or_warrant_number"),
            certificate_or_entry_number=data.get("certificate_or_entry_number"),
            grant_basis=data.get("grant_basis"),
            military_service_reference=data.get("military_service_reference"),
            patentee_id=data.get("patentee_id"),
            assignee_name_raw=data.get("assignee_name_raw"),
            assignee_id=data.get("assignee_id"),
            surveyor_or_chain_carriers=list(data.get("surveyor_or_chain_carriers", [])),
            date_warrant_or_entry=data.get("date_warrant_or_entry"),
            date_surveyed=data.get("date_surveyed"),
            date_patented=data.get("date_patented"),
            aliquot_description=data.get("aliquot_description"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"LandGrantRecord [{self.record_type.value}] "
            f"{self.patentee_name_raw} ({self.instrument_locator})"
        )
