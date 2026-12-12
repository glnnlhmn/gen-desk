"""Path: src/gen_desk/model/source/vital/marriage.py

Civil and ecclesiastical marriage license, certificate, bond, and register models.

Operational Role:
    Defines MarriageRecord extending SourceRecord to capture primary documentary
    evidence from marriage applications, licenses, certificates, minister/justice
    returns, marriage bonds, and civil or parish marriage registers.

Classes:
    MarriageRecord: Civil or ecclesiastical marriage documentary source record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import MaritalStatus, UnionDissolutionType, UnionType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_enum, coerce_optional_id
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_optional_age,
    coerce_optional_event_date,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "MarriageRecord",
]

_MARRIAGE_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.VITAL,
        SourceRecordCategory.CHURCH,
    }
)

_MARRIAGE_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.MARRIAGE_LICENSE,
        SourceRecordType.MARRIAGE_CERTIFICATE,
        SourceRecordType.MARRIAGE_REGISTER,
        SourceRecordType.MINISTERS_RETURN,
        SourceRecordType.MARRIAGE_BOND,
    }
)


# ==============================================================================
# 1. VALIDATION & EVOLUTION COERCION HELPERS
# ==============================================================================


def _validate_marriage_fields(record: MarriageRecord) -> None:
    """Enforce category, record_type, and spouse name boundaries."""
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
    for field_name in ("groom_name_raw", "bride_name_raw"):
        raw_val = getattr(record, field_name)
        clean = raw_val.strip()
        if not clean:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if clean != raw_val:
            object.__setattr__(record, field_name, clean)


def _validate_marriage_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw MarriageRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "groom_name_raw",
        "bride_name_raw",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "MarriageRecord requires source_id, source_urn, description, repository_id, "
            "audit, groom_name_raw, and bride_name_raw."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("MarriageRecord audit must be an AuditStamp or dictionary.")


_MARRIAGE_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "union_type": lambda v: coerce_model_enum(UnionType, v, field_name="union_type"),
    "date_issued": lambda v: coerce_optional_event_date(v, "date_issued"),
    "groom_id": lambda v: coerce_optional_id(v, IndividualID),
    "groom_age": lambda v: coerce_optional_age(v, "groom_age"),
    "groom_marital_status": lambda v: coerce_optional_enum(
        MaritalStatus, v, field_name="groom_marital_status"
    ),
    "groom_prior_dissolution": lambda v: coerce_optional_enum(
        UnionDissolutionType, v, field_name="groom_prior_dissolution"
    ),
    "bride_id": lambda v: coerce_optional_id(v, IndividualID),
    "bride_age": lambda v: coerce_optional_age(v, "bride_age"),
    "bride_marital_status": lambda v: coerce_optional_enum(
        MaritalStatus, v, field_name="bride_marital_status"
    ),
    "bride_prior_dissolution": lambda v: coerce_optional_enum(
        UnionDissolutionType, v, field_name="bride_prior_dissolution"
    ),
    "date_of_marriage": lambda v: coerce_optional_event_date(v, "date_of_marriage"),
    "place_of_marriage_id": lambda v: coerce_optional_id(v, LocationID),
}


# ==============================================================================
# 2. MARRIAGE RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class MarriageRecord(SourceRecord):
    """Primary archival record documenting a marriage license, ceremony, bond, or register entry."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.VITAL,
        description="High-level archival domain category (VITAL or CHURCH).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.MARRIAGE_LICENSE,
        description="Specific marriage documentary record classification.",
    )
    groom_name_raw: str = Field(
        ...,
        description="Verbatim full name of the groom or first party.",
    )
    bride_name_raw: str = Field(
        ...,
        description="Verbatim full name of the bride or second party.",
    )
    union_type: UnionType = Field(
        default=UnionType.MARRIED,
        description="Classification of domestic union inception.",
    )
    license_number: str | None = Field(
        default=None,
        description="Official state, county, or local marriage license number.",
    )
    date_issued: EventDate | None = Field(
        default=None,
        description="Date the marriage license or bond was issued.",
    )
    issuing_jurisdiction_raw: str | None = Field(
        default=None,
        description="Court, county, or town clerk office issuing the license.",
    )
    groom_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the groom if linked.",
    )
    groom_age: Age | None = Field(
        default=None,
        description="Age of the groom recorded on the license or register.",
    )
    groom_marital_status: MaritalStatus | None = Field(
        default=None,
        description="Prior marital status of the groom.",
    )
    groom_prior_dissolution: UnionDissolutionType | None = Field(
        default=None,
        description="How groom's prior marriage ended.",
    )
    groom_residence_raw: str | None = Field(
        default=None,
        description="Verbatim residence of the groom at time of marriage.",
    )
    bride_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the bride if linked.",
    )
    bride_maiden_name_raw: str | None = Field(
        default=None,
        description="Verbatim maiden surname of the bride if married previously.",
    )
    bride_age: Age | None = Field(
        default=None,
        description="Age of the bride recorded on the license or register.",
    )
    bride_marital_status: MaritalStatus | None = Field(
        default=None,
        description="Prior marital status of the bride.",
    )
    bride_prior_dissolution: UnionDissolutionType | None = Field(
        default=None,
        description="How bride's prior marriage ended.",
    )
    bride_residence_raw: str | None = Field(
        default=None,
        description="Verbatim residence of the bride at time of marriage.",
    )
    date_of_marriage: EventDate | None = Field(
        default=None,
        description="Recorded date of the marriage ceremony or solemnization.",
    )
    place_of_marriage_raw: str | None = Field(
        default=None,
        description="Verbatim church, town, county, or state where solemnized.",
    )
    place_of_marriage_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the marriage jurisdiction.",
    )
    officiant_name_raw: str | None = Field(
        default=None,
        description="Verbatim name of minister, priest, rabbi, or justice of the peace.",
    )
    officiant_title_raw: str | None = Field(
        default=None,
        description="Verbatim title of officiant (e.g., 'Rev.', 'Justice of the Peace').",
    )
    religious_denomination: str | None = Field(
        default=None,
        description="Religious denomination of church or officiant if recorded.",
    )
    witnesses: list[str] = Field(
        default_factory=list,
        description="Verbatim names of subscribing witnesses on the return or register.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _MARRIAGE_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _MARRIAGE_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and spouse name boundaries."""
        super().__post_init__()
        _validate_marriage_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce MarriageRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _MARRIAGE_EVOLVE_COERCERS.get(key)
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
        groom_name_raw: str,
        bride_name_raw: str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.VITAL,
        record_type: SourceRecordType | str = SourceRecordType.MARRIAGE_LICENSE,
        union_type: UnionType | str = UnionType.MARRIED,
        license_number: str | None = None,
        date_issued: EventDate | dict[str, Any] | str | None = None,
        issuing_jurisdiction_raw: str | None = None,
        groom_id: IndividualID | str | None = None,
        groom_age: Age | dict[str, Any] | int | str | None = None,
        groom_marital_status: MaritalStatus | str | None = None,
        groom_prior_dissolution: UnionDissolutionType | str | None = None,
        groom_residence_raw: str | None = None,
        bride_id: IndividualID | str | None = None,
        bride_maiden_name_raw: str | None = None,
        bride_age: Age | dict[str, Any] | int | str | None = None,
        bride_marital_status: MaritalStatus | str | None = None,
        bride_prior_dissolution: UnionDissolutionType | str | None = None,
        bride_residence_raw: str | None = None,
        date_of_marriage: EventDate | dict[str, Any] | str | None = None,
        place_of_marriage_raw: str | None = None,
        place_of_marriage_id: LocationID | str | None = None,
        officiant_name_raw: str | None = None,
        officiant_title_raw: str | None = None,
        religious_denomination: str | None = None,
        witnesses: list[str] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> MarriageRecord:
        """Factory constructor instantiating a validated MarriageRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=source_urn,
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
            groom_name_raw=groom_name_raw,
            bride_name_raw=bride_name_raw,
            union_type=coerce_model_enum(UnionType, union_type, field_name="union_type"),
            license_number=license_number,
            date_issued=coerce_optional_event_date(date_issued, "date_issued"),
            issuing_jurisdiction_raw=issuing_jurisdiction_raw,
            groom_id=coerce_optional_id(groom_id, IndividualID),
            groom_age=coerce_optional_age(groom_age, "groom_age"),
            groom_marital_status=coerce_optional_enum(
                MaritalStatus, groom_marital_status, field_name="groom_marital_status"
            ),
            groom_prior_dissolution=coerce_optional_enum(
                UnionDissolutionType,
                groom_prior_dissolution,
                field_name="groom_prior_dissolution",
            ),
            groom_residence_raw=groom_residence_raw,
            bride_id=coerce_optional_id(bride_id, IndividualID),
            bride_maiden_name_raw=bride_maiden_name_raw,
            bride_age=coerce_optional_age(bride_age, "bride_age"),
            bride_marital_status=coerce_optional_enum(
                MaritalStatus, bride_marital_status, field_name="bride_marital_status"
            ),
            bride_prior_dissolution=coerce_optional_enum(
                UnionDissolutionType,
                bride_prior_dissolution,
                field_name="bride_prior_dissolution",
            ),
            bride_residence_raw=bride_residence_raw,
            date_of_marriage=coerce_optional_event_date(date_of_marriage, "date_of_marriage"),
            place_of_marriage_raw=place_of_marriage_raw,
            place_of_marriage_id=coerce_optional_id(place_of_marriage_id, LocationID),
            officiant_name_raw=officiant_name_raw,
            officiant_title_raw=officiant_title_raw,
            religious_denomination=religious_denomination,
            witnesses=list(witnesses) if witnesses else [],
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize MarriageRecord to a dictionary."""
        data = super().to_dict()
        data["witnesses"] = list(self.witnesses)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MarriageRecord:
        """Deserialize a dictionary payload into a MarriageRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("MarriageRecord payload must be a dictionary.")
        _validate_marriage_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            groom_name_raw=str(data["groom_name_raw"]),
            bride_name_raw=str(data["bride_name_raw"]),
            record_category=data.get("record_category", SourceRecordCategory.VITAL),
            record_type=data.get("record_type", SourceRecordType.MARRIAGE_LICENSE),
            union_type=data.get("union_type", UnionType.MARRIED),
            license_number=data.get("license_number"),
            date_issued=data.get("date_issued"),
            issuing_jurisdiction_raw=data.get("issuing_jurisdiction_raw"),
            groom_id=data.get("groom_id"),
            groom_age=data.get("groom_age"),
            groom_marital_status=data.get("groom_marital_status"),
            groom_prior_dissolution=data.get("groom_prior_dissolution"),
            groom_residence_raw=data.get("groom_residence_raw"),
            bride_id=data.get("bride_id"),
            bride_maiden_name_raw=data.get("bride_maiden_name_raw"),
            bride_age=data.get("bride_age"),
            bride_marital_status=data.get("bride_marital_status"),
            bride_prior_dissolution=data.get("bride_prior_dissolution"),
            bride_residence_raw=data.get("bride_residence_raw"),
            date_of_marriage=data.get("date_of_marriage"),
            place_of_marriage_raw=data.get("place_of_marriage_raw"),
            place_of_marriage_id=data.get("place_of_marriage_id"),
            officiant_name_raw=data.get("officiant_name_raw"),
            officiant_title_raw=data.get("officiant_title_raw"),
            religious_denomination=data.get("religious_denomination"),
            witnesses=data.get("witnesses"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"MarriageRecord [{self.groom_name_raw} & {self.bride_name_raw}]"
