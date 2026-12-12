"""Path: src/gen_desk/model/source/vital/birth.py

Civil and hospital birth certificate and birth register domain models.

Operational Role:
    Defines BirthRecord extending SourceRecord to capture primary documentary
    evidence from civil birth certificates, delayed birth certificates, hospital
    birth certificates, stillborn records, and town/civil birth register entries.

Classes:
    BirthRecord: Civil or hospital birth documentary source record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import BirthPlurality, VitalModifier
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_enum, coerce_optional_id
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
    "BirthRecord",
]

_BIRTH_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.BIRTH_CERTIFICATE,
        SourceRecordType.DELAYED_BIRTH,
        SourceRecordType.REGISTER_ENTRY,
        SourceRecordType.STILLBORN_RECORD,
        SourceRecordType.HOSPITAL_CERTIFICATE,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_sex(sex: Sex | str) -> Sex:
    """Coerce a Sex member or string token into Sex."""
    return sex if isinstance(sex, Sex) else Sex.from_input(str(sex))


def _validate_birth_fields(record: BirthRecord) -> None:
    """Enforce category, record_type, and non-empty string boundaries."""
    cls_name = record.__class__.__name__
    if record.record_category is not SourceRecordCategory.VITAL:
        raise ModelFormatError(
            f"{cls_name} requires record_category VITAL, got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, "
            f"got '{record.record_type.value}'."
        )
    for field_name in ("child_name_raw", "place_of_birth_raw"):
        raw_val = getattr(record, field_name)
        clean_val = raw_val.strip()
        if not clean_val:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if clean_val != raw_val:
            object.__setattr__(record, field_name, clean_val)


def _validate_birth_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, category, and audit structure on raw BirthRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "child_name_raw",
        "date_of_birth",
        "place_of_birth_raw",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "BirthRecord requires source_id, source_urn, description, repository_id, "
            "audit, child_name_raw, date_of_birth, and place_of_birth_raw."
        )
    raw_cat = data.get("record_category", SourceRecordCategory.VITAL.value)
    if str(raw_cat).strip().upper() != SourceRecordCategory.VITAL.value:
        raise ModelFormatError(f"BirthRecord requires record_category VITAL, got '{raw_cat}'.")
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("BirthRecord audit must be an AuditStamp or dictionary.")


_BIRTH_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_of_birth": lambda v: coerce_event_date(v, "date_of_birth"),
    "child_id": lambda v: coerce_optional_id(v, IndividualID),
    "sex": _resolve_sex,
    "plurality": lambda v: coerce_model_enum(BirthPlurality, v, field_name="plurality"),
    "vital_modifier": lambda v: coerce_optional_enum(VitalModifier, v, field_name="vital_modifier"),
    "place_of_birth_id": lambda v: coerce_optional_id(v, LocationID),
    "date_filed": lambda v: coerce_optional_event_date(v, "date_filed"),
}


# ==============================================================================
# 2. BIRTH RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class BirthRecord(SourceRecord):
    """Primary archival record documenting a birth, delayed birth, or stillbirth."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.VITAL,
        description="High-level archival domain category (restricted to VITAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.BIRTH_CERTIFICATE,
        description="Specific birth documentary record classification.",
    )
    child_name_raw: str = Field(
        ...,
        description="Verbatim full name of the child as inscribed on the birth record.",
    )
    date_of_birth: EventDate = Field(
        ...,
        description="Recorded date of birth assertion.",
    )
    place_of_birth_raw: str = Field(
        ...,
        description="Verbatim place of birth (town, county, state, or hospital).",
    )
    child_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the child if linked.",
    )
    sex: Sex = Field(
        default=Sex.UNKNOWN,
        description="Recorded biological sex of the child.",
    )
    plurality: BirthPlurality = Field(
        default=BirthPlurality.SINGLE,
        description="Birth plurality (Single, Twin, Triplet, Quadruplet).",
    )
    birth_order: str | None = Field(
        default=None,
        description="Verbatim birth order or number of children born to mother.",
    )
    is_stillborn: bool = Field(
        default=False,
        description="True if the record documents a stillbirth.",
    )
    vital_modifier: VitalModifier | None = Field(
        default=None,
        description="Optional vital condition modifier (STILLBORN, ILLEGITIMATE, POSTHUMOUS, etc.).",
    )
    time_of_birth: str | None = Field(
        default=None,
        description="Verbatim hour/minute of birth if recorded.",
    )
    place_of_birth_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the birthplace jurisdiction.",
    )
    legitimacy: bool | None = Field(
        default=None,
        description="Recorded legitimacy indicator if stated on the certificate.",
    )
    certificate_number: str | None = Field(
        default=None,
        description="Official state, county, or local certificate/file number.",
    )
    registration_district: str | None = Field(
        default=None,
        description="Registration district, town, or ward designation.",
    )
    date_filed: EventDate | None = Field(
        default=None,
        description="Date the birth return or delayed affidavit was filed.",
    )
    father_name_raw: str | None = Field(
        default=None,
        description="Verbatim father's name recorded on the birth entry.",
    )
    mother_maiden_name_raw: str | None = Field(
        default=None,
        description="Verbatim mother's maiden or full name recorded on the birth entry.",
    )

    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _BIRTH_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and non-empty string boundaries."""
        super().__post_init__()
        _validate_birth_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce BirthRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _BIRTH_EVOLVE_COERCERS.get(key)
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
        child_name_raw: str,
        date_of_birth: EventDate | dict[str, Any] | str,
        place_of_birth_raw: str,
        record_type: SourceRecordType | str = SourceRecordType.BIRTH_CERTIFICATE,
        child_id: IndividualID | str | None = None,
        sex: Sex | str = Sex.UNKNOWN,
        plurality: BirthPlurality | str = BirthPlurality.SINGLE,
        birth_order: str | None = None,
        is_stillborn: bool = False,
        vital_modifier: VitalModifier | str | None = None,
        time_of_birth: str | None = None,
        place_of_birth_id: LocationID | str | None = None,
        legitimacy: bool | None = None,
        certificate_number: str | None = None,
        registration_district: str | None = None,
        date_filed: EventDate | dict[str, Any] | str | None = None,
        father_name_raw: str | None = None,
        mother_maiden_name_raw: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> BirthRecord:
        """Factory constructor instantiating a validated BirthRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=source_urn,
            record_category=SourceRecordCategory.VITAL,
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
            child_name_raw=child_name_raw,
            date_of_birth=coerce_event_date(date_of_birth, "date_of_birth"),
            place_of_birth_raw=place_of_birth_raw,
            child_id=coerce_optional_id(child_id, IndividualID),
            sex=_resolve_sex(sex),
            plurality=coerce_model_enum(BirthPlurality, plurality, field_name="plurality"),
            birth_order=birth_order,
            is_stillborn=is_stillborn,
            vital_modifier=coerce_optional_enum(
                VitalModifier, vital_modifier, field_name="vital_modifier"
            ),
            time_of_birth=time_of_birth,
            place_of_birth_id=coerce_optional_id(place_of_birth_id, LocationID),
            legitimacy=legitimacy,
            certificate_number=certificate_number,
            registration_district=registration_district,
            date_filed=coerce_optional_event_date(date_filed, "date_filed"),
            father_name_raw=father_name_raw,
            mother_maiden_name_raw=mother_maiden_name_raw,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize BirthRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BirthRecord:
        """Deserialize a dictionary payload into a BirthRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("BirthRecord payload must be a dictionary.")
        _validate_birth_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            child_name_raw=str(data["child_name_raw"]),
            date_of_birth=data["date_of_birth"],
            place_of_birth_raw=str(data["place_of_birth_raw"]),
            record_type=data.get("record_type", SourceRecordType.BIRTH_CERTIFICATE),
            child_id=data.get("child_id"),
            sex=data.get("sex", Sex.UNKNOWN),
            plurality=data.get("plurality", BirthPlurality.SINGLE),
            birth_order=data.get("birth_order"),
            is_stillborn=bool(data.get("is_stillborn", False)),
            vital_modifier=data.get("vital_modifier"),
            time_of_birth=data.get("time_of_birth"),
            place_of_birth_id=data.get("place_of_birth_id"),
            legitimacy=data.get("legitimacy"),
            certificate_number=data.get("certificate_number"),
            registration_district=data.get("registration_district"),
            date_filed=data.get("date_filed"),
            father_name_raw=data.get("father_name_raw"),
            mother_maiden_name_raw=data.get("mother_maiden_name_raw"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"BirthRecord [{self.child_name_raw}] ({self.date_of_birth})"
