"""Path: src/gen_desk/model/source/immigration/manifest.py

Historical ship passenger arrival manifests, customs lists, border crossings, and crew lists.

Operational Role:
    Defines ManifestPassenger (single passenger or crew member row on an arrival
    schedule) and ImmigrationManifestRecord (extending SourceRecord) to capture
    primary documentary evidence from maritime passenger arrival manifests, customs
    lists, oath-of-allegiance lists, border inspection cards, and crew lists with
    flatten_passengers() tabular projection and guarded evolve() coercion.

Classes:
    ManifestPassenger: Single passenger or crew member row on an arrival manifest.
    ImmigrationManifestRecord: Primary archival record for arrival manifests.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.immigration import ArrivalPassageClass
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import MaritalStatus
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "ImmigrationManifestRecord",
    "ManifestPassenger",
]

_MANIFEST_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.IMMIGRATION,
        SourceRecordCategory.TRAVEL,
        SourceRecordCategory.CUSTOMS,
    }
)

_MANIFEST_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.PASSENGER_MANIFEST,
        SourceRecordType.CUSTOMS_LIST,
        SourceRecordType.OATH_OF_ALLEGIANCE_LIST,
        SourceRecordType.BORDER_CROSSING_CARD,
        SourceRecordType.CREW_LIST,
    }
)

_IMMIGRATION_URN_PATTERN: re.Pattern[str] = URN_REGEXES["IMMIGRATION"]

_PASSENGER_SCALAR_KEYS: tuple[str, ...] = (
    "line_number",
    "age_raw",
    "occupation",
    "nationality_or_race_raw",
    "last_permanent_residence_raw",
    "final_destination_raw",
    "relative_joined_name",
    "relative_joined_relationship",
    "relative_joined_address",
)

_PASSENGER_ID_KEYS: tuple[str, ...] = (
    "individual_id",
    "last_permanent_residence_id",
    "final_destination_id",
)

_PASSENGER_ENUM_KEYS: tuple[str, ...] = (
    "sex",
    "marital_status",
    "passage_class",
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_immigration_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:IMMIGRATION:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:IMMIGRATION:"):
        if not _IMMIGRATION_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Immigration URN syntax: '{token}'. "
                "Must match 'URN:IMMIGRATION:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _coerce_passengers_tuple(
    passengers: Iterable[ManifestPassenger | dict[str, Any]],
) -> tuple[ManifestPassenger, ...]:
    """Coerce an iterable of ManifestPassenger objects or dicts into an immutable tuple."""
    return tuple(
        p if isinstance(p, ManifestPassenger) else ManifestPassenger.from_dict(p)
        for p in passengers
    )


def _validate_manifest_fields(record: ImmigrationManifestRecord) -> None:
    """Enforce category, record_type, required strings, and non-empty passengers."""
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
    for field_name in ("port_of_arrival_raw", "manifest_locator"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)
    if not record.passengers:
        raise ModelFormatError(f"{cls_name} requires at least one ManifestPassenger.")


def _validate_manifest_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, passengers container, and audit structure."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "port_of_arrival_raw",
        "arrival_date",
        "manifest_locator",
        "passengers",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "ImmigrationManifestRecord requires source_id, source_urn, description, "
            "repository_id, audit, port_of_arrival_raw, arrival_date, manifest_locator, "
            "and passengers."
        )
    if not isinstance(data["passengers"], (list, tuple)):
        raise ModelFormatError("ImmigrationManifestRecord 'passengers' must be a list or tuple.")
    if not isinstance(data["audit"], (AuditStamp, dict)):
        raise ModelFormatError(
            "ImmigrationManifestRecord audit must be an AuditStamp or dictionary."
        )


_MANIFEST_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_immigration_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "arrival_date": lambda v: coerce_event_date(v, "arrival_date"),
    "passengers": _coerce_passengers_tuple,
    "port_of_arrival_id": lambda v: coerce_optional_id(v, LocationID),
    "port_of_departure_id": lambda v: coerce_optional_id(v, LocationID),
}


# ==============================================================================
# 2. MANIFEST PASSENGER VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class ManifestPassenger(IntrospectableMixin):
    """Single passenger or crew member entry on a ship or border arrival manifest."""

    full_name: str = Field(
        ...,
        description="Verbatim or canonical full name of the passenger or crew member.",
    )
    line_number: int | None = Field(
        default=None,
        ge=1,
        description="1-based line number on the manifest page or inspection card.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    age_raw: str | None = Field(
        default=None,
        description="Verbatim age stated on the manifest (e.g., '28', '11 mos').",
    )
    sex: Sex | None = Field(
        default=None,
        description="Standardized sex classification (Sex.MALE, Sex.FEMALE, Sex.UNKNOWN).",
    )
    marital_status: MaritalStatus | None = Field(
        default=None,
        description="Standardized marital status recorded on the manifest.",
    )
    occupation: str | None = Field(
        default=None,
        description="Verbatim trade, calling, or occupation stated on the manifest.",
    )
    passage_class: ArrivalPassageClass | None = Field(
        default=None,
        description="Accommodation or manifest class (STEERAGE, CABIN, SECOND_CABIN, CREW, OVERLAND, OTHER).",
    )
    nationality_or_race_raw: str | None = Field(
        default=None,
        description="Verbatim nationality, country of allegiance, or race/people entry.",
    )
    last_permanent_residence_raw: str | None = Field(
        default=None,
        description="Verbatim town, parish, or country of last permanent residence.",
    )
    last_permanent_residence_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the last permanent residence.",
    )
    final_destination_raw: str | None = Field(
        default=None,
        description="Verbatim intended city, town, or state of destination.",
    )
    final_destination_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the intended final destination.",
    )
    relative_joined_name: str | None = Field(
        default=None,
        description="Verbatim name of relative or friend the passenger is joining.",
    )
    relative_joined_relationship: str | None = Field(
        default=None,
        description="Verbatim relationship to the person being joined (e.g., 'brother', 'husband').",
    )
    relative_joined_address: str | None = Field(
        default=None,
        description="Verbatim street or town address of the relative or friend being joined.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty full_name hygiene."""
        clean_name = self.full_name.strip()
        if not clean_name:
            raise ModelFormatError("ManifestPassenger 'full_name' cannot be empty or whitespace.")
        if clean_name != self.full_name:
            object.__setattr__(self, "full_name", clean_name)

    @classmethod
    def create(
        cls,
        full_name: str,
        line_number: int | None = None,
        individual_id: IndividualID | str | None = None,
        age_raw: str | None = None,
        sex: Sex | str | None = None,
        marital_status: MaritalStatus | str | None = None,
        occupation: str | None = None,
        passage_class: ArrivalPassageClass | str | None = None,
        nationality_or_race_raw: str | None = None,
        last_permanent_residence_raw: str | None = None,
        last_permanent_residence_id: LocationID | str | None = None,
        final_destination_raw: str | None = None,
        final_destination_id: LocationID | str | None = None,
        relative_joined_name: str | None = None,
        relative_joined_relationship: str | None = None,
        relative_joined_address: str | None = None,
    ) -> ManifestPassenger:
        """Factory constructor instantiating a validated ManifestPassenger."""
        return cls(
            full_name=full_name,
            line_number=line_number,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            age_raw=age_raw,
            sex=coerce_optional_enum(Sex, sex, field_name="Sex"),
            marital_status=coerce_optional_enum(
                MaritalStatus, marital_status, field_name="MaritalStatus"
            ),
            occupation=occupation,
            passage_class=coerce_optional_enum(
                ArrivalPassageClass, passage_class, field_name="ArrivalPassageClass"
            ),
            nationality_or_race_raw=nationality_or_race_raw,
            last_permanent_residence_raw=last_permanent_residence_raw,
            last_permanent_residence_id=coerce_optional_id(last_permanent_residence_id, LocationID),
            final_destination_raw=final_destination_raw,
            final_destination_id=coerce_optional_id(final_destination_id, LocationID),
            relative_joined_name=relative_joined_name,
            relative_joined_relationship=relative_joined_relationship,
            relative_joined_address=relative_joined_address,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize ManifestPassenger to a dictionary."""
        data: dict[str, Any] = {"full_name": self.full_name}
        for key in _PASSENGER_SCALAR_KEYS:
            val = getattr(self, key)
            if val is not None:
                data[key] = val
        for key in _PASSENGER_ID_KEYS:
            val = getattr(self, key)
            if val is not None:
                data[key] = str(val)
        for key in _PASSENGER_ENUM_KEYS:
            val = getattr(self, key)
            if val is not None:
                data[key] = val.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ManifestPassenger:
        """Deserialize a dictionary payload into a ManifestPassenger."""
        if not isinstance(data, dict):
            raise ModelFormatError("ManifestPassenger payload must be a dictionary.")
        name = data.get("full_name")
        if name is None:
            raise ModelFormatError("ManifestPassenger requires 'full_name'.")
        raw_line = data.get("line_number")
        return cls.create(
            full_name=str(name),
            line_number=int(raw_line) if raw_line is not None else None,
            individual_id=data.get("individual_id"),
            age_raw=data.get("age_raw"),
            sex=data.get("sex"),
            marital_status=data.get("marital_status"),
            occupation=data.get("occupation"),
            passage_class=data.get("passage_class"),
            nationality_or_race_raw=data.get("nationality_or_race_raw"),
            last_permanent_residence_raw=data.get("last_permanent_residence_raw"),
            last_permanent_residence_id=data.get("last_permanent_residence_id"),
            final_destination_raw=data.get("final_destination_raw"),
            final_destination_id=data.get("final_destination_id"),
            relative_joined_name=data.get("relative_joined_name"),
            relative_joined_relationship=data.get("relative_joined_relationship"),
            relative_joined_address=data.get("relative_joined_address"),
        )

    def to_json(self) -> str:
        """Serialize ManifestPassenger to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> ManifestPassenger:
        """Deserialize a JSON string directly into a ManifestPassenger."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        if self.line_number is not None:
            return f"Line {self.line_number}: {self.full_name}"
        return self.full_name


# ==============================================================================
# 3. IMMIGRATION MANIFEST SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class ImmigrationManifestRecord(SourceRecord):
    """Primary archival record documenting a passenger arrival manifest or border crossing."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.IMMIGRATION,
        description="High-level archival domain category (IMMIGRATION, TRAVEL, CUSTOMS).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.PASSENGER_MANIFEST,
        description="Specific manifest or arrival document classification.",
    )
    port_of_arrival_raw: str = Field(
        ...,
        description="Verbatim port of entry or border crossing station.",
    )
    arrival_date: EventDate = Field(
        ...,
        description="Recorded date of vessel arrival or border inspection.",
    )
    manifest_locator: str = Field(
        ...,
        description="Primary archival manifest call number, microfilm roll, or sheet locator.",
    )
    passengers: tuple[ManifestPassenger, ...] = Field(
        ...,
        description="Non-empty ordered tuple of enumerated passengers or crew members.",
    )
    port_of_arrival_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the port of arrival.",
    )
    ship_name: str | None = Field(
        default=None,
        description="Verbatim name of the steamship, sailing vessel, or carrier.",
    )
    master_or_captain: str | None = Field(
        default=None,
        description="Verbatim name of the ship's master or commanding officer.",
    )
    shipping_line: str | None = Field(
        default=None,
        description="Name of the steamship company or line (e.g., 'Red Star Line').",
    )
    port_of_departure_raw: str | None = Field(
        default=None,
        description="Verbatim foreign port of embarkation.",
    )
    port_of_departure_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the port of departure.",
    )
    list_number: str | None = Field(
        default=None,
        description="Manifest list or sheet number within the voyage packet.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _MANIFEST_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _MANIFEST_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, required strings, and non-empty passengers."""
        super().__post_init__()
        _validate_manifest_fields(self)

    @property
    def passenger_count(self) -> int:
        """Return count of passengers recorded on this manifest extract."""
        return len(self.passengers)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce ImmigrationManifestRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _MANIFEST_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def flatten_passengers(self) -> tuple[dict[str, Any], ...]:
        """Flatten voyage and manifest header context with each passenger row."""
        header: dict[str, Any] = {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "port_of_arrival_raw": self.port_of_arrival_raw,
            "arrival_date": str(self.arrival_date),
            "ship_name": self.ship_name,
            "port_of_departure_raw": self.port_of_departure_raw,
            "manifest_locator": self.manifest_locator,
            "list_number": self.list_number,
        }
        return tuple({**header, **passenger.to_dict()} for passenger in self.passengers)

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        port_of_arrival_raw: str,
        arrival_date: EventDate | dict[str, Any] | str,
        manifest_locator: str,
        passengers: Iterable[ManifestPassenger | dict[str, Any]],
        record_category: SourceRecordCategory | str = SourceRecordCategory.IMMIGRATION,
        record_type: SourceRecordType | str = SourceRecordType.PASSENGER_MANIFEST,
        port_of_arrival_id: LocationID | str | None = None,
        ship_name: str | None = None,
        master_or_captain: str | None = None,
        shipping_line: str | None = None,
        port_of_departure_raw: str | None = None,
        port_of_departure_id: LocationID | str | None = None,
        list_number: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> ImmigrationManifestRecord:
        """Factory constructor instantiating a validated ImmigrationManifestRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_immigration_urn(source_urn),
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
            port_of_arrival_raw=port_of_arrival_raw,
            arrival_date=coerce_event_date(arrival_date, "arrival_date"),
            manifest_locator=manifest_locator,
            passengers=_coerce_passengers_tuple(passengers),
            port_of_arrival_id=coerce_optional_id(port_of_arrival_id, LocationID),
            ship_name=ship_name,
            master_or_captain=master_or_captain,
            shipping_line=shipping_line,
            port_of_departure_raw=port_of_departure_raw,
            port_of_departure_id=coerce_optional_id(port_of_departure_id, LocationID),
            list_number=list_number,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize ImmigrationManifestRecord to a dictionary."""
        data = super().to_dict()
        data["passengers"] = [p.to_dict() for p in self.passengers]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ImmigrationManifestRecord:
        """Deserialize a dictionary payload into an ImmigrationManifestRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("ImmigrationManifestRecord payload must be a dictionary.")
        _validate_manifest_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            port_of_arrival_raw=str(data["port_of_arrival_raw"]),
            arrival_date=data["arrival_date"],
            manifest_locator=str(data["manifest_locator"]),
            passengers=list(data["passengers"]),
            record_category=data.get("record_category", SourceRecordCategory.IMMIGRATION),
            record_type=data.get("record_type", SourceRecordType.PASSENGER_MANIFEST),
            port_of_arrival_id=data.get("port_of_arrival_id"),
            ship_name=data.get("ship_name"),
            master_or_captain=data.get("master_or_captain"),
            shipping_line=data.get("shipping_line"),
            port_of_departure_raw=data.get("port_of_departure_raw"),
            port_of_departure_id=data.get("port_of_departure_id"),
            list_number=data.get("list_number"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        ship_part = f" on {self.ship_name}" if self.ship_name else ""
        return (
            f"ImmigrationManifestRecord [{self.record_type.value}] "
            f"{self.port_of_arrival_raw}{ship_part} ({self.manifest_locator})"
        )
