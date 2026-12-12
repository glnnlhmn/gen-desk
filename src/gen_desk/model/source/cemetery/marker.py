"""Path: src/gen_desk/model/source/cemetery/marker.py

Cemetery marker, headstone, monument, mausoleum crypt, and memorial inscription models.

Operational Role:
    Defines MarkerInterment (an inscribed person entry on a physical stone or
    plaque) and CemeteryMarkerRecord (extending SourceRecord) to capture primary
    documentary and epigraphic evidence from headstones, footstones, family
    monuments, obelisks, memorial plaques, and mausoleum crypts.

Classes:
    MarkerInterment: Single person inscription carved on a cemetery marker.
    CemeteryMarkerRecord: Primary epigraphic documentary source record.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.site import MarkerCondition, MarkerMaterial, MarkerType
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_optional_age,
    coerce_optional_event_date,
    serialize_age,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "CemeteryMarkerRecord",
    "MarkerInterment",
]

_MARKER_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.CEMETERY_MARKER,
        SourceRecordType.HEADSTONE,
        SourceRecordType.FOOTSTONE,
        SourceRecordType.FAMILY_MONUMENT,
        SourceRecordType.MEMORIAL_PLAQUE,
        SourceRecordType.MAUSOLEUM_CRYPT,
    }
)

_OPTIONAL_MARKER_SCALAR_KEYS: tuple[str, ...] = (
    "plot_location",
    "findagrave_id",
    "billiongraves_id",
    "cemetery_grave_id",
    "carver",
    "inscription_verbatim",
)


# ==============================================================================
# 1. COERCION, VALIDATION & SERIALIZATION HELPERS
# ==============================================================================


def _coerce_interments_tuple(
    interments: Iterable[MarkerInterment | dict[str, Any]],
) -> tuple[MarkerInterment, ...]:
    """Coerce an iterable of MarkerInterment instances or dicts into an immutable tuple."""
    return tuple(
        item if isinstance(item, MarkerInterment) else MarkerInterment.from_dict(item)
        for item in interments
    )


def _validate_marker_record_fields(record: CemeteryMarkerRecord) -> None:
    """Enforce category, record_type, cemetery name, and non-empty interments."""
    cls_name = record.__class__.__name__
    if record.record_category is not SourceRecordCategory.CEMETERY:
        raise ModelFormatError(
            f"{cls_name} requires record_category CEMETERY, got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, "
            f"got '{record.record_type.value}'."
        )
    clean_cem = record.cemetery_name_raw.strip()
    if not clean_cem:
        raise ModelFormatError(f"{cls_name} 'cemetery_name_raw' cannot be empty or whitespace.")
    if clean_cem != record.cemetery_name_raw:
        object.__setattr__(record, "cemetery_name_raw", clean_cem)
    if not record.interments:
        raise ModelFormatError(f"{cls_name} requires at least one MarkerInterment.")


def _validate_marker_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, category, audit, and interments container on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "cemetery_name_raw",
        "interments",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "CemeteryMarkerRecord requires source_id, source_urn, description, repository_id, "
            "audit, cemetery_name_raw, and interments."
        )
    raw_cat = data.get("record_category", SourceRecordCategory.CEMETERY.value)
    if str(raw_cat).strip().upper() != SourceRecordCategory.CEMETERY.value:
        raise ModelFormatError(
            f"CemeteryMarkerRecord requires record_category CEMETERY, got '{raw_cat}'."
        )
    if not isinstance(data.get("interments"), (list, tuple)):
        raise ModelFormatError("CemeteryMarkerRecord 'interments' must be a list or tuple.")
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("CemeteryMarkerRecord audit must be an AuditStamp or dictionary.")


def _populate_marker_optional_fields(
    data: dict[str, Any],
    record: CemeteryMarkerRecord,
) -> None:
    """Populate optional CemeteryMarkerRecord fields onto a serialized dictionary."""
    if record.cemetery_site_id is not None:
        data["cemetery_site_id"] = str(record.cemetery_site_id)
    if record.location_id is not None:
        data["location_id"] = str(record.location_id)
    for key in _OPTIONAL_MARKER_SCALAR_KEYS:
        val = getattr(record, key)
        if val is not None:
            data[key] = val
    for enum_key in ("marker_type", "material", "physical_condition"):
        enum_val = getattr(record, enum_key)
        if enum_val is not None:
            data[enum_key] = enum_val.value
    if record.survey_date is not None:
        data["survey_date"] = record.survey_date.to_dict()


_MARKER_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "interments": _coerce_interments_tuple,
    "cemetery_site_id": lambda v: coerce_optional_id(v, SiteID),
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "marker_type": lambda v: coerce_optional_enum(MarkerType, v, field_name="marker_type"),
    "material": lambda v: coerce_optional_enum(MarkerMaterial, v, field_name="material"),
    "physical_condition": lambda v: coerce_optional_enum(
        MarkerCondition, v, field_name="physical_condition"
    ),
    "survey_date": lambda v: coerce_optional_event_date(v, "survey_date"),
}


# ==============================================================================
# 2. MARKER INTERMENT VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class MarkerInterment(IntrospectableMixin):
    """Single person inscription engraved on a cemetery headstone, monument, or crypt."""

    inscribed_name: str = Field(
        ...,
        description="Verbatim or standardized full name carved on the marker.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    birth_date: EventDate | None = Field(
        default=None,
        description="Birth date inscribed or calculated on the marker.",
    )
    death_date: EventDate | None = Field(
        default=None,
        description="Death date inscribed on the marker.",
    )
    age_at_death: Age | None = Field(
        default=None,
        description="Structured age at death inscribed on the marker.",
    )
    relationship_inscribed: str | None = Field(
        default=None,
        description="Verbatim kinship phrase carved on the stone (e.g., 'Wife of John H. Abbott').",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty inscribed_name hygiene."""
        cleaned = self.inscribed_name.strip()
        if not cleaned:
            raise ModelFormatError(
                "MarkerInterment 'inscribed_name' cannot be empty or whitespace."
            )
        if cleaned != self.inscribed_name:
            object.__setattr__(self, "inscribed_name", cleaned)

    @classmethod
    def create(
        cls,
        inscribed_name: str,
        individual_id: IndividualID | str | None = None,
        birth_date: EventDate | dict[str, Any] | str | None = None,
        death_date: EventDate | dict[str, Any] | str | None = None,
        age_at_death: Age | dict[str, Any] | int | str | None = None,
        relationship_inscribed: str | None = None,
    ) -> MarkerInterment:
        """Factory constructor instantiating a validated MarkerInterment."""
        return cls(
            inscribed_name=inscribed_name,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            birth_date=coerce_optional_event_date(birth_date, "birth_date"),
            death_date=coerce_optional_event_date(death_date, "death_date"),
            age_at_death=coerce_optional_age(age_at_death, "age_at_death"),
            relationship_inscribed=relationship_inscribed,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize MarkerInterment to a dictionary."""
        data: dict[str, Any] = {"inscribed_name": self.inscribed_name}
        if self.individual_id is not None:
            data["individual_id"] = str(self.individual_id)
        if self.birth_date is not None:
            data["birth_date"] = self.birth_date.to_dict()
        if self.death_date is not None:
            data["death_date"] = self.death_date.to_dict()
        if self.age_at_death is not None:
            data["age_at_death"] = serialize_age(self.age_at_death)
        if self.relationship_inscribed is not None:
            data["relationship_inscribed"] = self.relationship_inscribed
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MarkerInterment:
        """Deserialize a dictionary payload into a MarkerInterment."""
        if not isinstance(data, dict):
            raise ModelFormatError("MarkerInterment payload must be a dictionary.")
        name = data.get("inscribed_name")
        if name is None:
            raise ModelFormatError("MarkerInterment requires 'inscribed_name'.")
        return cls.create(
            inscribed_name=str(name),
            individual_id=data.get("individual_id"),
            birth_date=data.get("birth_date"),
            death_date=data.get("death_date"),
            age_at_death=data.get("age_at_death"),
            relationship_inscribed=data.get("relationship_inscribed"),
        )

    def to_json(self) -> str:
        """Serialize MarkerInterment to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> MarkerInterment:
        """Deserialize a JSON string directly into a MarkerInterment."""
        return cls.from_dict(parse_json_payload(payload, "MarkerInterment"))

    def __str__(self) -> str:
        return self.inscribed_name


# ==============================================================================
# 3. CEMETERY MARKER SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class CemeteryMarkerRecord(SourceRecord):
    """Primary epigraphic record documenting a cemetery marker, monument, or crypt."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.CEMETERY,
        description="High-level archival domain category (restricted to CEMETERY).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.CEMETERY_MARKER,
        description="Specific cemetery marker classification.",
    )
    cemetery_name_raw: str = Field(
        ...,
        description="Verbatim name of the cemetery, churchyard, or burial ground.",
    )
    interments: tuple[MarkerInterment, ...] = Field(
        ...,
        description="Ordered tuple of one or more inscribed persons commemorated on the marker.",
    )
    cemetery_site_id: SiteID | None = Field(
        default=None,
        description="Resolved canonical SiteID of the physical cemetery venue.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the cemetery's civil jurisdiction.",
    )
    plot_location: str | None = Field(
        default=None,
        description="Section, lot, range, or grave coordinate within the cemetery.",
    )
    findagrave_id: str | None = Field(
        default=None,
        description="External Find A Grave memorial identifier if cross-referenced.",
    )
    billiongraves_id: str | None = Field(
        default=None,
        description="External BillionGraves headstone identifier if cross-referenced.",
    )
    cemetery_grave_id: str | None = Field(
        default=None,
        description="Official sexton or cemetery office grave/lot number.",
    )
    marker_type: MarkerType | None = Field(
        default=None,
        description="Physical typology of the monument (Upright Headstone, Obelisk, Ledger, etc.).",
    )
    material: MarkerMaterial | None = Field(
        default=None,
        description="Stone or metal material composition (Granite, Marble, Slate, etc.).",
    )
    carver: str | None = Field(
        default=None,
        description="Monument maker or stonecarver signature if present.",
    )
    physical_condition: MarkerCondition | None = Field(
        default=None,
        description="Current preservation state of the stone (Sound, Weathered, Sunken, etc.).",
    )
    inscription_verbatim: str | None = Field(
        default=None,
        description="Full verbatim transcription of epitaph, verses, and front/back faces.",
    )
    survey_date: EventDate | None = Field(
        default=None,
        description="Date the marker was photographed or transcribed in the field.",
    )

    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _MARKER_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, cemetery name, and non-empty interments."""
        super().__post_init__()
        _validate_marker_record_fields(self)

    @property
    def interment_count(self) -> int:
        """Return the number of persons inscribed on this marker."""
        return len(self.interments)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce CemeteryMarkerRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _MARKER_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def flatten_interments(self) -> tuple[dict[str, Any], ...]:
        """Flatten marker context with each inscribed interment for collection-wide indexing."""
        header: dict[str, Any] = {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "cemetery_name_raw": self.cemetery_name_raw,
            "cemetery_site_id": str(self.cemetery_site_id) if self.cemetery_site_id else None,
            "location_id": str(self.location_id) if self.location_id else None,
            "plot_location": self.plot_location,
            "marker_type": self.marker_type.value if self.marker_type else None,
        }
        return tuple({**header, **item.to_dict()} for item in self.interments)

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        cemetery_name_raw: str,
        interments: Sequence[MarkerInterment | dict[str, Any]],
        record_type: SourceRecordType | str = SourceRecordType.CEMETERY_MARKER,
        cemetery_site_id: SiteID | str | None = None,
        location_id: LocationID | str | None = None,
        plot_location: str | None = None,
        findagrave_id: str | None = None,
        billiongraves_id: str | None = None,
        cemetery_grave_id: str | None = None,
        marker_type: MarkerType | str | None = None,
        material: MarkerMaterial | str | None = None,
        carver: str | None = None,
        physical_condition: MarkerCondition | str | None = None,
        inscription_verbatim: str | None = None,
        survey_date: EventDate | dict[str, Any] | str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> CemeteryMarkerRecord:
        """Factory constructor instantiating a validated CemeteryMarkerRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=source_urn,
            record_category=SourceRecordCategory.CEMETERY,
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
            cemetery_name_raw=cemetery_name_raw,
            interments=_coerce_interments_tuple(interments),
            cemetery_site_id=coerce_optional_id(cemetery_site_id, SiteID),
            location_id=coerce_optional_id(location_id, LocationID),
            plot_location=plot_location,
            findagrave_id=findagrave_id,
            billiongraves_id=billiongraves_id,
            cemetery_grave_id=cemetery_grave_id,
            marker_type=coerce_optional_enum(MarkerType, marker_type, field_name="marker_type"),
            material=coerce_optional_enum(MarkerMaterial, material, field_name="material"),
            carver=carver,
            physical_condition=coerce_optional_enum(
                MarkerCondition, physical_condition, field_name="physical_condition"
            ),
            inscription_verbatim=inscription_verbatim,
            survey_date=coerce_optional_event_date(survey_date, "survey_date"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize CemeteryMarkerRecord to a dictionary."""
        data = super().to_dict()
        data.update(
            {
                "record_type": self.record_type.value,
                "cemetery_name_raw": self.cemetery_name_raw,
                "interments": [i.to_dict() for i in self.interments],
            }
        )
        _populate_marker_optional_fields(data, self)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CemeteryMarkerRecord:
        """Deserialize a dictionary payload into a CemeteryMarkerRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("CemeteryMarkerRecord payload must be a dictionary.")
        _validate_marker_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            cemetery_name_raw=str(data["cemetery_name_raw"]),
            interments=list(data["interments"]),
            record_type=data.get("record_type", SourceRecordType.CEMETERY_MARKER),
            cemetery_site_id=data.get("cemetery_site_id"),
            location_id=data.get("location_id"),
            plot_location=data.get("plot_location"),
            findagrave_id=data.get("findagrave_id"),
            billiongraves_id=data.get("billiongraves_id"),
            cemetery_grave_id=data.get("cemetery_grave_id"),
            marker_type=data.get("marker_type"),
            material=data.get("material"),
            carver=data.get("carver"),
            physical_condition=data.get("physical_condition"),
            inscription_verbatim=data.get("inscription_verbatim"),
            survey_date=data.get("survey_date"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        primary = self.interments[0].inscribed_name
        extra = f" (+{len(self.interments) - 1})" if len(self.interments) > 1 else ""
        return f"CemeteryMarkerRecord [{primary}{extra}] @ {self.cemetery_name_raw}"
