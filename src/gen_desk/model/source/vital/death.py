"""Path: src/gen_desk/model/source/vital/death.py

Civil death certificate, coroner inquest, transit permit, and death register models.

Operational Role:
    Defines DeathRecord extending SourceRecord to capture primary documentary
    evidence from civil death certificates, fetal death certificates, coroner
    inquests, burial/transit permits, delayed death records, and town/civil
    death register entries.

Classes:
    DeathRecord: Civil or institutional death documentary source record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import DispositionType, MannerOfDeath, MaritalStatus
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_enum, coerce_optional_id
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_event_date,
    coerce_optional_age,
    coerce_optional_event_date,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "DeathRecord",
]

_DEATH_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.DEATH_CERTIFICATE,
        SourceRecordType.FETAL_DEATH,
        SourceRecordType.CORONER_INQUEST,
        SourceRecordType.TRANSIT_PERMIT,
        SourceRecordType.REGISTER_ENTRY,
        SourceRecordType.DELAYED_DEATH,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_sex(sex: Sex | str) -> Sex:
    """Coerce a Sex member or string token into Sex."""
    return sex if isinstance(sex, Sex) else Sex.from_input(str(sex))


def _validate_death_fields(record: DeathRecord) -> None:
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
    for field_name in ("decedent_name_raw", "place_of_death_raw"):
        raw_val = getattr(record, field_name)
        clean_val = raw_val.strip()
        if not clean_val:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if clean_val != raw_val:
            object.__setattr__(record, field_name, clean_val)


def _validate_death_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, category, and audit structure on raw DeathRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "decedent_name_raw",
        "date_of_death",
        "place_of_death_raw",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "DeathRecord requires source_id, source_urn, description, repository_id, "
            "audit, decedent_name_raw, date_of_death, and place_of_death_raw."
        )
    raw_cat = data.get("record_category", SourceRecordCategory.VITAL.value)
    if str(raw_cat).strip().upper() != SourceRecordCategory.VITAL.value:
        raise ModelFormatError(f"DeathRecord requires record_category VITAL, got '{raw_cat}'.")
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("DeathRecord audit must be an AuditStamp or dictionary.")


_DEATH_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_of_death": lambda v: coerce_event_date(v, "date_of_death"),
    "decedent_id": lambda v: coerce_optional_id(v, IndividualID),
    "sex": _resolve_sex,
    "marital_status": lambda v: coerce_optional_enum(MaritalStatus, v, field_name="marital_status"),
    "date_of_birth": lambda v: coerce_optional_event_date(v, "date_of_birth"),
    "age_at_death": lambda v: coerce_optional_age(v, "age_at_death"),
    "place_of_death_id": lambda v: coerce_optional_id(v, LocationID),
    "manner_of_death": lambda v: coerce_optional_enum(
        MannerOfDeath, v, field_name="manner_of_death"
    ),
    "disposition_type": lambda v: coerce_optional_enum(
        DispositionType, v, field_name="disposition_type"
    ),
    "disposition_date": lambda v: coerce_optional_event_date(v, "disposition_date"),
    "disposition_site_id": lambda v: coerce_optional_id(v, SiteID),
    "date_filed": lambda v: coerce_optional_event_date(v, "date_filed"),
}


# ==============================================================================
# 2. DEATH RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class DeathRecord(SourceRecord):
    """Primary archival record documenting a death, coroner inquest, or transit permit."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.VITAL,
        description="High-level archival domain category (restricted to VITAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.DEATH_CERTIFICATE,
        description="Specific death documentary record classification.",
    )
    decedent_name_raw: str = Field(
        ...,
        description="Verbatim full name of the decedent as inscribed on the death record.",
    )
    date_of_death: EventDate = Field(
        ...,
        description="Recorded date of death assertion.",
    )
    place_of_death_raw: str = Field(
        ...,
        description="Verbatim place of death (town, county, state, or hospital).",
    )
    decedent_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the decedent if linked.",
    )
    sex: Sex = Field(
        default=Sex.UNKNOWN,
        description="Recorded biological sex of the decedent.",
    )
    is_stillborn: bool = Field(
        default=False,
        description="True if the record documents a fetal death or stillbirth.",
    )
    marital_status: MaritalStatus | None = Field(
        default=None,
        description="Marital status of the decedent at death.",
    )
    spouse_name_raw: str | None = Field(
        default=None,
        description="Verbatim surviving or deceased spouse name recorded on the certificate.",
    )
    date_of_birth: EventDate | None = Field(
        default=None,
        description="Date of birth stated on the death certificate.",
    )
    age_at_death: Age | None = Field(
        default=None,
        description="Structured age at death (years, months, days, or raw text).",
    )
    time_of_death: str | None = Field(
        default=None,
        description="Verbatim hour/minute of death if recorded.",
    )
    place_of_death_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the place of death.",
    )
    residence_raw: str | None = Field(
        default=None,
        description="Verbatim usual residence of the decedent.",
    )
    occupation_raw: str | None = Field(
        default=None,
        description="Verbatim usual occupation or trade of the decedent.",
    )
    father_name_raw: str | None = Field(
        default=None,
        description="Verbatim father's name recorded on the death certificate.",
    )
    mother_maiden_name_raw: str | None = Field(
        default=None,
        description="Verbatim mother's maiden name recorded on the death certificate.",
    )
    manner_of_death: MannerOfDeath | None = Field(
        default=None,
        description="Categorical manner of death (Natural, Accident, Suicide, Homicide, etc.).",
    )
    cause_of_death_raw: str | None = Field(
        default=None,
        description="Verbatim primary and contributory medical cause of death.",
    )
    attending_physician_raw: str | None = Field(
        default=None,
        description="Verbatim attending physician, coroner, or medical examiner name.",
    )
    informant_name_raw: str | None = Field(
        default=None,
        description="Verbatim informant name recorded on the death return.",
    )
    disposition_type: DispositionType | None = Field(
        default=None,
        description="Manner of mortal disposition (Burial, Cremation, Removal, Entombment, etc.).",
    )
    disposition_date: EventDate | None = Field(
        default=None,
        description="Date of burial, cremation, or removal.",
    )
    disposition_place_raw: str | None = Field(
        default=None,
        description="Verbatim cemetery, crematory, or destination name.",
    )
    disposition_site_id: SiteID | None = Field(
        default=None,
        description="Resolved canonical SiteID of the cemetery or disposition venue.",
    )
    undertaker_raw: str | None = Field(
        default=None,
        description="Verbatim funeral director or undertaker name.",
    )
    certificate_number: str | None = Field(
        default=None,
        description="Official state, county, or local death file number.",
    )
    date_filed: EventDate | None = Field(
        default=None,
        description="Date the death certificate or transit permit was filed.",
    )

    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _DEATH_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and non-empty string boundaries."""
        super().__post_init__()
        _validate_death_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce DeathRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _DEATH_EVOLVE_COERCERS.get(key)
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
        decedent_name_raw: str,
        date_of_death: EventDate | dict[str, Any] | str,
        place_of_death_raw: str,
        record_type: SourceRecordType | str = SourceRecordType.DEATH_CERTIFICATE,
        decedent_id: IndividualID | str | None = None,
        sex: Sex | str = Sex.UNKNOWN,
        is_stillborn: bool = False,
        marital_status: MaritalStatus | str | None = None,
        spouse_name_raw: str | None = None,
        date_of_birth: EventDate | dict[str, Any] | str | None = None,
        age_at_death: Age | dict[str, Any] | int | str | None = None,
        time_of_death: str | None = None,
        place_of_death_id: LocationID | str | None = None,
        residence_raw: str | None = None,
        occupation_raw: str | None = None,
        father_name_raw: str | None = None,
        mother_maiden_name_raw: str | None = None,
        manner_of_death: MannerOfDeath | str | None = None,
        cause_of_death_raw: str | None = None,
        attending_physician_raw: str | None = None,
        informant_name_raw: str | None = None,
        disposition_type: DispositionType | str | None = None,
        disposition_date: EventDate | dict[str, Any] | str | None = None,
        disposition_place_raw: str | None = None,
        disposition_site_id: SiteID | str | None = None,
        undertaker_raw: str | None = None,
        certificate_number: str | None = None,
        date_filed: EventDate | dict[str, Any] | str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> DeathRecord:
        """Factory constructor instantiating a validated DeathRecord."""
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
            decedent_name_raw=decedent_name_raw,
            date_of_death=coerce_event_date(date_of_death, "date_of_death"),
            place_of_death_raw=place_of_death_raw,
            decedent_id=coerce_optional_id(decedent_id, IndividualID),
            sex=_resolve_sex(sex),
            is_stillborn=is_stillborn,
            marital_status=coerce_optional_enum(
                MaritalStatus, marital_status, field_name="marital_status"
            ),
            spouse_name_raw=spouse_name_raw,
            date_of_birth=coerce_optional_event_date(date_of_birth, "date_of_birth"),
            age_at_death=coerce_optional_age(age_at_death, "age_at_death"),
            time_of_death=time_of_death,
            place_of_death_id=coerce_optional_id(place_of_death_id, LocationID),
            residence_raw=residence_raw,
            occupation_raw=occupation_raw,
            father_name_raw=father_name_raw,
            mother_maiden_name_raw=mother_maiden_name_raw,
            manner_of_death=coerce_optional_enum(
                MannerOfDeath, manner_of_death, field_name="manner_of_death"
            ),
            cause_of_death_raw=cause_of_death_raw,
            attending_physician_raw=attending_physician_raw,
            informant_name_raw=informant_name_raw,
            disposition_type=coerce_optional_enum(
                DispositionType, disposition_type, field_name="disposition_type"
            ),
            disposition_date=coerce_optional_event_date(disposition_date, "disposition_date"),
            disposition_place_raw=disposition_place_raw,
            disposition_site_id=coerce_optional_id(disposition_site_id, SiteID),
            undertaker_raw=undertaker_raw,
            certificate_number=certificate_number,
            date_filed=coerce_optional_event_date(date_filed, "date_filed"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize DeathRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeathRecord:
        """Deserialize a dictionary payload into a DeathRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("DeathRecord payload must be a dictionary.")
        _validate_death_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            decedent_name_raw=str(data["decedent_name_raw"]),
            date_of_death=data["date_of_death"],
            place_of_death_raw=str(data["place_of_death_raw"]),
            record_type=data.get("record_type", SourceRecordType.DEATH_CERTIFICATE),
            decedent_id=data.get("decedent_id"),
            sex=data.get("sex", Sex.UNKNOWN),
            is_stillborn=bool(data.get("is_stillborn", False)),
            marital_status=data.get("marital_status"),
            spouse_name_raw=data.get("spouse_name_raw"),
            date_of_birth=data.get("date_of_birth"),
            age_at_death=data.get("age_at_death"),
            time_of_death=data.get("time_of_death"),
            place_of_death_id=data.get("place_of_death_id"),
            residence_raw=data.get("residence_raw"),
            occupation_raw=data.get("occupation_raw"),
            father_name_raw=data.get("father_name_raw"),
            mother_maiden_name_raw=data.get("mother_maiden_name_raw"),
            manner_of_death=data.get("manner_of_death"),
            cause_of_death_raw=data.get("cause_of_death_raw"),
            attending_physician_raw=data.get("attending_physician_raw"),
            informant_name_raw=data.get("informant_name_raw"),
            disposition_type=data.get("disposition_type"),
            disposition_date=data.get("disposition_date"),
            disposition_place_raw=data.get("disposition_place_raw"),
            disposition_site_id=data.get("disposition_site_id"),
            undertaker_raw=data.get("undertaker_raw"),
            certificate_number=data.get("certificate_number"),
            date_filed=data.get("date_filed"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"DeathRecord [{self.decedent_name_raw}] ({self.date_of_death})"
