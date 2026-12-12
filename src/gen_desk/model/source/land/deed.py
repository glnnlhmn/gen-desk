"""Path: src/gen_desk/model/source/land/deed.py

Historical land deeds, indentures, quitclaims, mortgages, sheriff's deeds, and dower releases.

Operational Role:
    Defines DeedParty (grantor or grantee entry), LandParcel (tract, acreage,
    metes-and-bounds, neighboring landowners, and chain-of-title back-reference),
    and LandDeedRecord (extending SourceRecord) to capture primary documentary
    evidence from real-property conveyances and recorder books with guarded
    evolve() coercion.

Classes:
    DeedParty: Single grantor or grantee named in a real-property conveyance.
    LandParcel: Tract of real property, acreage, and abutting neighbors.
    LandDeedRecord: Primary archival record for land deeds and mortgages.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.land import DeedPartyRole
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_event_date,
    coerce_optional_event_date,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "DeedParty",
    "LandDeedRecord",
    "LandParcel",
]

_DEED_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.LAND,
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.PROPERTY,
    }
)

_DEED_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.DEED_INDENTURE,
        SourceRecordType.QUITCLAIM_DEED,
        SourceRecordType.MORTGAGE,
        SourceRecordType.SHERIFF_DEED,
        SourceRecordType.RELEASE_DOWER,
        SourceRecordType.WARRANT,
        SourceRecordType.PATENT,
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


def _coerce_party_tuple(
    parties: Iterable[DeedParty | dict[str, Any]],
    default_role: DeedPartyRole,
) -> tuple[DeedParty, ...]:
    """Hydrate a sequence of DeedParty instances or dicts with a default party_role."""
    return tuple(
        p
        if isinstance(p, DeedParty)
        else DeedParty.from_dict({**p, "party_role": p.get("party_role", default_role)})
        for p in parties
    )


def _coerce_parcel(parcel: LandParcel | dict[str, Any]) -> LandParcel:
    """Hydrate a LandParcel instance or dictionary."""
    return parcel if isinstance(parcel, LandParcel) else LandParcel.from_dict(parcel)


def _coerce_parcel_tuple(
    parcels: Iterable[LandParcel | dict[str, Any]] | None,
) -> tuple[LandParcel, ...]:
    """Hydrate an optional sequence of LandParcel instances or dicts into a tuple."""
    if not parcels:
        return ()
    return tuple(_coerce_parcel(p) for p in parcels)


def _validate_deed_record_fields(record: LandDeedRecord) -> None:
    """Enforce category, record_type, required strings, and non-empty grantors/grantees."""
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
    for field_name in ("office_title", "recording_locator"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)
    if not record.grantors:
        raise ModelFormatError(f"{cls_name} requires at least one grantor DeedParty.")
    if not record.grantees:
        raise ModelFormatError(f"{cls_name} requires at least one grantee DeedParty.")


def _validate_deed_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit structure, and list containers on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "office_title",
        "recording_locator",
        "date_written",
        "grantors",
        "grantees",
        "parcel",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "LandDeedRecord requires source_id, source_urn, description, repository_id, "
            "audit, office_title, recording_locator, date_written, grantors, grantees, and parcel."
        )
    if not isinstance(data["grantors"], (list, tuple)):
        raise ModelFormatError("LandDeedRecord 'grantors' must be a list or tuple.")
    if not isinstance(data["grantees"], (list, tuple)):
        raise ModelFormatError("LandDeedRecord 'grantees' must be a list or tuple.")
    if not isinstance(data.get("additional_parcels", []), (list, tuple)):
        raise ModelFormatError("LandDeedRecord 'additional_parcels' must be a list or tuple.")
    if not isinstance(data["audit"], (AuditStamp, dict)):
        raise ModelFormatError("LandDeedRecord audit must be an AuditStamp or dictionary.")


_DEED_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_land_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_written": lambda v: coerce_event_date(v, "date_written"),
    "grantors": lambda v: _coerce_party_tuple(v, DeedPartyRole.GRANTOR),
    "grantees": lambda v: _coerce_party_tuple(v, DeedPartyRole.GRANTEE),
    "parcel": _coerce_parcel,
    "office_location_id": lambda v: coerce_optional_id(v, LocationID),
    "date_acknowledged": lambda v: coerce_optional_event_date(v, "date_acknowledged"),
    "date_recorded": lambda v: coerce_optional_event_date(v, "date_recorded"),
    "additional_parcels": _coerce_parcel_tuple,
}


# ==============================================================================
# 2. DEED PARTY & LAND PARCEL VALUE OBJECTS
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class DeedParty(IntrospectableMixin):
    """Single grantor or grantee named in a real-property conveyance."""

    full_name: str = Field(
        ...,
        description="Verbatim or standardized full name of the grantor or grantee.",
    )
    party_role: DeedPartyRole = Field(
        default=DeedPartyRole.GRANTOR,
        description="Conveyance capacity (DeedPartyRole.GRANTOR or DeedPartyRole.GRANTEE).",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    residence_raw: str | None = Field(
        default=None,
        description="Verbatim town, township, or county of residence stated in the deed.",
    )
    residence_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the party's residence.",
    )
    relationship_to_grantee: str | None = Field(
        default=None,
        description="Verbatim kinship or fiduciary role stated in the instrument (e.g., 'wife', 'heirs').",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty full_name hygiene."""
        clean_name = self.full_name.strip()
        if not clean_name:
            raise ModelFormatError("DeedParty 'full_name' cannot be empty or whitespace.")
        if clean_name != self.full_name:
            object.__setattr__(self, "full_name", clean_name)

    @classmethod
    def create(
        cls,
        full_name: str,
        party_role: DeedPartyRole | str = DeedPartyRole.GRANTOR,
        individual_id: IndividualID | str | None = None,
        residence_raw: str | None = None,
        residence_location_id: LocationID | str | None = None,
        relationship_to_grantee: str | None = None,
    ) -> DeedParty:
        """Factory constructor instantiating a validated DeedParty."""
        return cls(
            full_name=full_name,
            party_role=coerce_model_enum(DeedPartyRole, party_role, field_name="party_role"),
            individual_id=coerce_optional_id(individual_id, IndividualID),
            residence_raw=residence_raw,
            residence_location_id=coerce_optional_id(residence_location_id, LocationID),
            relationship_to_grantee=relationship_to_grantee,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize DeedParty to a dictionary."""
        data: dict[str, Any] = {
            "full_name": self.full_name,
            "party_role": self.party_role.value,
        }
        if self.individual_id is not None:
            data["individual_id"] = str(self.individual_id)
        if self.residence_raw is not None:
            data["residence_raw"] = self.residence_raw
        if self.residence_location_id is not None:
            data["residence_location_id"] = str(self.residence_location_id)
        if self.relationship_to_grantee is not None:
            data["relationship_to_grantee"] = self.relationship_to_grantee
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeedParty:
        """Deserialize a dictionary payload into a DeedParty."""
        if not isinstance(data, dict):
            raise ModelFormatError("DeedParty payload must be a dictionary.")
        name = data.get("full_name")
        if name is None:
            raise ModelFormatError("DeedParty requires 'full_name'.")
        return cls.create(
            full_name=str(name),
            party_role=data.get("party_role", DeedPartyRole.GRANTOR),
            individual_id=data.get("individual_id"),
            residence_raw=data.get("residence_raw"),
            residence_location_id=data.get("residence_location_id"),
            relationship_to_grantee=data.get("relationship_to_grantee"),
        )

    def to_json(self) -> str:
        """Serialize DeedParty to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> DeedParty:
        """Deserialize a JSON string directly into a DeedParty."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return f"{self.full_name} ({self.party_role.value})"


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class LandParcel(IntrospectableMixin):
    """Tract of real property, acreage, metes-and-bounds, and abutting neighbors."""

    location_raw: str = Field(
        ...,
        description="Verbatim township, lot, range, watercourse, or jurisdictional description.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the parcel's civil jurisdiction.",
    )
    tract_name: str | None = Field(
        default=None,
        description="Historical tract, patent, or farm name if stated.",
    )
    acreage_raw: str | None = Field(
        default=None,
        description="Verbatim area measurement (e.g., '80 acres, 40 rods').",
    )
    acreage_numeric: float | None = Field(
        default=None,
        ge=0.0,
        description="Normalized decimal acreage for aggregation.",
    )
    metes_and_bounds_summary: str | None = Field(
        default=None,
        description="Abstract of courses, distances, monuments, and survey boundaries.",
    )
    neighboring_landowners: tuple[str, ...] = Field(
        default=(),
        description="Ordered tuple of abutting landowner names cited in boundary calls.",
    )
    prior_deed_recital: str | None = Field(
        default=None,
        description="Chain-of-title back-reference recital (grantor, date, or book/page).",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty location_raw hygiene."""
        clean_loc = self.location_raw.strip()
        if not clean_loc:
            raise ModelFormatError("LandParcel 'location_raw' cannot be empty or whitespace.")
        if clean_loc != self.location_raw:
            object.__setattr__(self, "location_raw", clean_loc)

    @classmethod
    def create(
        cls,
        location_raw: str,
        location_id: LocationID | str | None = None,
        tract_name: str | None = None,
        acreage_raw: str | None = None,
        acreage_numeric: float | int | None = None,
        metes_and_bounds_summary: str | None = None,
        neighboring_landowners: Iterable[str] | None = None,
        prior_deed_recital: str | None = None,
    ) -> LandParcel:
        """Factory constructor instantiating a validated LandParcel."""
        res_acres = float(acreage_numeric) if acreage_numeric is not None else None
        return cls(
            location_raw=location_raw,
            location_id=coerce_optional_id(location_id, LocationID),
            tract_name=tract_name,
            acreage_raw=acreage_raw,
            acreage_numeric=res_acres,
            metes_and_bounds_summary=metes_and_bounds_summary,
            neighboring_landowners=tuple(neighboring_landowners or ()),
            prior_deed_recital=prior_deed_recital,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize LandParcel to a dictionary."""
        data: dict[str, Any] = {
            "location_raw": self.location_raw,
            "neighboring_landowners": list(self.neighboring_landowners),
        }
        if self.location_id is not None:
            data["location_id"] = str(self.location_id)
        if self.tract_name is not None:
            data["tract_name"] = self.tract_name
        if self.acreage_raw is not None:
            data["acreage_raw"] = self.acreage_raw
        if self.acreage_numeric is not None:
            data["acreage_numeric"] = self.acreage_numeric
        if self.metes_and_bounds_summary is not None:
            data["metes_and_bounds_summary"] = self.metes_and_bounds_summary
        if self.prior_deed_recital is not None:
            data["prior_deed_recital"] = self.prior_deed_recital
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LandParcel:
        """Deserialize a dictionary payload into a LandParcel."""
        if not isinstance(data, dict):
            raise ModelFormatError("LandParcel payload must be a dictionary.")
        loc = data.get("location_raw")
        if loc is None:
            raise ModelFormatError("LandParcel requires 'location_raw'.")
        raw_neighbors = data.get("neighboring_landowners", [])
        if not isinstance(raw_neighbors, (list, tuple)):
            raise ModelFormatError("LandParcel 'neighboring_landowners' must be a list or tuple.")
        return cls.create(
            location_raw=str(loc),
            location_id=data.get("location_id"),
            tract_name=data.get("tract_name"),
            acreage_raw=data.get("acreage_raw"),
            acreage_numeric=data.get("acreage_numeric"),
            metes_and_bounds_summary=data.get("metes_and_bounds_summary"),
            neighboring_landowners=list(raw_neighbors),
            prior_deed_recital=data.get("prior_deed_recital"),
        )

    def to_json(self) -> str:
        """Serialize LandParcel to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> LandParcel:
        """Deserialize a JSON string directly into a LandParcel."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        if self.tract_name:
            return f"{self.tract_name} ({self.location_raw})"
        return self.location_raw


# ==============================================================================
# 3. LAND DEED SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class LandDeedRecord(SourceRecord):
    """Primary archival record documenting a land deed, indenture, mortgage, or release."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.LAND,
        description="High-level archival domain category (LAND, LEGAL, PROPERTY).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.DEED_INDENTURE,
        description="Specific conveyance instrument classification.",
    )
    office_title: str = Field(
        ...,
        description="Verbatim title of the Registry of Deeds or Recorder of Deeds office.",
    )
    recording_locator: str = Field(
        ...,
        description="Primary archival call number, deed book/page, or instrument locator.",
    )
    date_written: EventDate = Field(
        ...,
        description="Date the deed or conveyance instrument was signed and sealed.",
    )
    grantors: tuple[DeedParty, ...] = Field(
        ...,
        description="Ordered tuple of one or more grantors conveying title or interest.",
    )
    grantees: tuple[DeedParty, ...] = Field(
        ...,
        description="Ordered tuple of one or more grantees receiving title or interest.",
    )
    parcel: LandParcel = Field(
        ...,
        description="Primary tract of real property conveyed by this instrument.",
    )
    office_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the recording office.",
    )
    recorder_or_deputy: str | None = Field(
        default=None,
        description="Name of the Register of Deeds, Recorder, or Deputy Clerk.",
    )
    deed_book: str | None = Field(
        default=None,
        description="Recorded deed book or liber designation.",
    )
    page_number: str | None = Field(
        default=None,
        description="Recorded folio or page number within the deed book.",
    )
    instrument_number: str | None = Field(
        default=None,
        description="Official sequential instrument or reception number.",
    )
    date_acknowledged: EventDate | None = Field(
        default=None,
        description="Date the grantors acknowledged execution before a Justice or Notary.",
    )
    date_recorded: EventDate | None = Field(
        default=None,
        description="Date the instrument was received and entered in the public registry.",
    )
    consideration_amount: str | None = Field(
        default=None,
        description="Verbatim monetary or nominal consideration stated in the deed.",
    )
    dower_relinquished: bool | None = Field(
        default=None,
        description="True if a spouse's separate dower release examination was recorded.",
    )
    additional_parcels: tuple[LandParcel, ...] = Field(
        default=(),
        description="Optional tuple of secondary tracts conveyed in the same deed.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _DEED_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _DEED_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, required strings, and non-empty grantors/grantees."""
        super().__post_init__()
        _validate_deed_record_fields(self)

    @property
    def grantor_count(self) -> int:
        """Return count of grantors in this conveyance."""
        return len(self.grantors)

    @property
    def grantee_count(self) -> int:
        """Return count of grantees in this conveyance."""
        return len(self.grantees)

    @property
    def all_parcels(self) -> tuple[LandParcel, ...]:
        """Return tuple combining primary parcel and any additional parcels."""
        return (self.parcel, *self.additional_parcels)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce LandDeedRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _DEED_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def flatten_parties(self) -> tuple[dict[str, Any], ...]:
        """Flatten deed and primary parcel context with every grantor and grantee."""
        header: dict[str, Any] = {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "office_title": self.office_title,
            "recording_locator": self.recording_locator,
            "date_written": str(self.date_written),
            "parcel_location_raw": self.parcel.location_raw,
            "consideration_amount": self.consideration_amount,
        }
        return tuple({**header, **party.to_dict()} for party in (*self.grantors, *self.grantees))

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        office_title: str,
        recording_locator: str,
        date_written: EventDate | dict[str, Any] | str,
        grantors: Iterable[DeedParty | dict[str, Any]],
        grantees: Iterable[DeedParty | dict[str, Any]],
        parcel: LandParcel | dict[str, Any],
        record_category: SourceRecordCategory | str = SourceRecordCategory.LAND,
        record_type: SourceRecordType | str = SourceRecordType.DEED_INDENTURE,
        office_location_id: LocationID | str | None = None,
        recorder_or_deputy: str | None = None,
        deed_book: str | None = None,
        page_number: str | None = None,
        instrument_number: str | None = None,
        date_acknowledged: EventDate | dict[str, Any] | str | None = None,
        date_recorded: EventDate | dict[str, Any] | str | None = None,
        consideration_amount: str | None = None,
        dower_relinquished: bool | None = None,
        additional_parcels: Iterable[LandParcel | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> LandDeedRecord:
        """Factory constructor instantiating a validated LandDeedRecord."""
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
            office_title=office_title,
            recording_locator=recording_locator,
            date_written=coerce_event_date(date_written, "date_written"),
            grantors=_coerce_party_tuple(grantors, DeedPartyRole.GRANTOR),
            grantees=_coerce_party_tuple(grantees, DeedPartyRole.GRANTEE),
            parcel=_coerce_parcel(parcel),
            office_location_id=coerce_optional_id(office_location_id, LocationID),
            recorder_or_deputy=recorder_or_deputy,
            deed_book=deed_book,
            page_number=page_number,
            instrument_number=instrument_number,
            date_acknowledged=coerce_optional_event_date(date_acknowledged, "date_acknowledged"),
            date_recorded=coerce_optional_event_date(date_recorded, "date_recorded"),
            consideration_amount=consideration_amount,
            dower_relinquished=dower_relinquished,
            additional_parcels=_coerce_parcel_tuple(additional_parcels),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize LandDeedRecord to a dictionary."""
        data = super().to_dict()
        data["additional_parcels"] = [p.to_dict() for p in self.additional_parcels]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LandDeedRecord:
        """Deserialize a dictionary payload into a LandDeedRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("LandDeedRecord payload must be a dictionary.")
        _validate_deed_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            office_title=str(data["office_title"]),
            recording_locator=str(data["recording_locator"]),
            date_written=data["date_written"],
            grantors=list(data["grantors"]),
            grantees=list(data["grantees"]),
            parcel=data["parcel"],
            record_category=data.get("record_category", SourceRecordCategory.LAND),
            record_type=data.get("record_type", SourceRecordType.DEED_INDENTURE),
            office_location_id=data.get("office_location_id"),
            recorder_or_deputy=data.get("recorder_or_deputy"),
            deed_book=data.get("deed_book"),
            page_number=data.get("page_number"),
            instrument_number=data.get("instrument_number"),
            date_acknowledged=data.get("date_acknowledged"),
            date_recorded=data.get("date_recorded"),
            consideration_amount=data.get("consideration_amount"),
            dower_relinquished=data.get("dower_relinquished"),
            additional_parcels=list(data.get("additional_parcels", [])),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        first_grantor = self.grantors[0].full_name
        first_grantee = self.grantees[0].full_name
        return (
            f"LandDeedRecord [{self.record_type.value}] "
            f"{first_grantor} -> {first_grantee} ({self.recording_locator})"
        )
