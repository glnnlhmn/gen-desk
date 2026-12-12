"""Path: src/gen_desk/model/source/vital/baptism.py

Ecclesiastical baptismal, christening, and cradle roll record models.

Operational Role:
    Defines BaptismRecord extending SourceRecord to capture primary documentary
    evidence from church baptismal registers, baptismal certificates, christening
    entries, and cradle rolls.

Classes:
    BaptismRecord: Ecclesiastical baptismal or christening source record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    MediaID,
    OrganizationID,
    RepositoryID,
    SiteID,
    SourceID,
)
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_id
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
    "BaptismRecord",
]

_BAPTISM_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.CHURCH,
        SourceRecordCategory.VITAL,
    }
)

_BAPTISM_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.BAPTISM_REGISTER,
        SourceRecordType.BAPTISM_CERTIFICATE,
        SourceRecordType.CHRISTENING_ENTRY,
        SourceRecordType.CRADLE_ROLL,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _opt_sex(sex: Sex | str | None) -> Sex | None:
    """Resolve optional Sex enum or raw token."""
    if sex is None or isinstance(sex, Sex):
        return sex
    return Sex.from_input(str(sex))


def _validate_baptism_fields(record: BaptismRecord) -> None:
    """Enforce category, record_type, church name, and baptized name boundaries."""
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
    for field_name in ("church_name_raw", "baptized_name_raw"):
        raw_val = getattr(record, field_name)
        clean_val = raw_val.strip()
        if not clean_val:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if clean_val != raw_val:
            object.__setattr__(record, field_name, clean_val)


def _validate_baptism_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw BaptismRecord dictionaries."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "church_name_raw",
        "baptized_name_raw",
        "date_of_baptism",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "BaptismRecord requires source_id, source_urn, description, repository_id, "
            "audit, church_name_raw, baptized_name_raw, and date_of_baptism."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("BaptismRecord audit must be an AuditStamp or dictionary.")


_BAPTISM_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_of_baptism": lambda v: coerce_event_date(v, "date_of_baptism"),
    "church_org_id": lambda v: coerce_optional_id(v, OrganizationID),
    "church_site_id": lambda v: coerce_optional_id(v, SiteID),
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "individual_id": lambda v: coerce_optional_id(v, IndividualID),
    "sex": _opt_sex,
    "date_of_birth": lambda v: coerce_optional_event_date(v, "date_of_birth"),
}


# ==============================================================================
# 2. BAPTISM RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class BaptismRecord(SourceRecord):
    """Primary archival record documenting an ecclesiastical baptism, christening, or dedication."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.CHURCH,
        description="High-level archival domain category (CHURCH or VITAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.BAPTISM_REGISTER,
        description="Specific baptismal documentary record classification.",
    )
    church_name_raw: str = Field(
        ...,
        description="Verbatim name of the church, parish, or congregation.",
    )
    baptized_name_raw: str = Field(
        ...,
        description="Verbatim full name of the baptized or christened individual.",
    )
    date_of_baptism: EventDate = Field(
        ...,
        description="Recorded date of baptism or christening ceremony.",
    )
    church_org_id: OrganizationID | None = Field(
        default=None,
        description="Resolved canonical OrganizationID of the congregation if linked.",
    )
    church_site_id: SiteID | None = Field(
        default=None,
        description="Resolved canonical SiteID of the church building if linked.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID of the parish jurisdiction.",
    )
    denomination: str | None = Field(
        default=None,
        description="Religious denomination or tradition (e.g., 'Congregational', 'Roman Catholic').",
    )
    volume_title: str | None = Field(
        default=None,
        description="Title or designation of the parish register book.",
    )
    register_locator: str | None = Field(
        default=None,
        description="Page, folio, or entry number inside the parish register.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the baptized person if linked.",
    )
    sex: Sex | None = Field(
        default=None,
        description="Recorded biological sex if noted in the baptismal register.",
    )
    date_of_birth: EventDate | None = Field(
        default=None,
        description="Date of birth stated in the baptismal entry.",
    )
    place_of_birth_raw: str | None = Field(
        default=None,
        description="Verbatim birthplace or parental residence recorded in the register.",
    )
    officiant_name_raw: str | None = Field(
        default=None,
        description="Verbatim name and title of the officiating clergy member.",
    )
    father_name_raw: str | None = Field(
        default=None,
        description="Verbatim father's name recorded in the register.",
    )
    mother_name_raw: str | None = Field(
        default=None,
        description="Verbatim mother's name (maiden or married) recorded in the register.",
    )
    sponsors_or_godparents: list[str] = Field(
        default_factory=list,
        description="Verbatim names of godparents, sponsors, or witnesses.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _BAPTISM_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _BAPTISM_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, church name, and baptized name boundaries."""
        super().__post_init__()
        _validate_baptism_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce BaptismRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _BAPTISM_EVOLVE_COERCERS.get(key)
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
        church_name_raw: str,
        baptized_name_raw: str,
        date_of_baptism: EventDate | dict[str, Any] | str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.CHURCH,
        record_type: SourceRecordType | str = SourceRecordType.BAPTISM_REGISTER,
        church_org_id: OrganizationID | str | None = None,
        church_site_id: SiteID | str | None = None,
        location_id: LocationID | str | None = None,
        denomination: str | None = None,
        volume_title: str | None = None,
        register_locator: str | None = None,
        individual_id: IndividualID | str | None = None,
        sex: Sex | str | None = None,
        date_of_birth: EventDate | dict[str, Any] | str | None = None,
        place_of_birth_raw: str | None = None,
        officiant_name_raw: str | None = None,
        father_name_raw: str | None = None,
        mother_name_raw: str | None = None,
        sponsors_or_godparents: list[str] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> BaptismRecord:
        """Factory constructor instantiating a validated BaptismRecord."""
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
            church_name_raw=church_name_raw,
            baptized_name_raw=baptized_name_raw,
            date_of_baptism=coerce_event_date(date_of_baptism, "date_of_baptism"),
            church_org_id=coerce_optional_id(church_org_id, OrganizationID),
            church_site_id=coerce_optional_id(church_site_id, SiteID),
            location_id=coerce_optional_id(location_id, LocationID),
            denomination=denomination,
            volume_title=volume_title,
            register_locator=register_locator,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            sex=_opt_sex(sex),
            date_of_birth=coerce_optional_event_date(date_of_birth, "date_of_birth"),
            place_of_birth_raw=place_of_birth_raw,
            officiant_name_raw=officiant_name_raw,
            father_name_raw=father_name_raw,
            mother_name_raw=mother_name_raw,
            sponsors_or_godparents=list(sponsors_or_godparents) if sponsors_or_godparents else [],
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize BaptismRecord to a dictionary."""
        data = super().to_dict()
        data["sponsors_or_godparents"] = list(self.sponsors_or_godparents)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BaptismRecord:
        """Deserialize a dictionary payload into a BaptismRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("BaptismRecord payload must be a dictionary.")
        _validate_baptism_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            church_name_raw=str(data["church_name_raw"]),
            baptized_name_raw=str(data["baptized_name_raw"]),
            date_of_baptism=data["date_of_baptism"],
            record_category=data.get("record_category", SourceRecordCategory.CHURCH),
            record_type=data.get("record_type", SourceRecordType.BAPTISM_REGISTER),
            church_org_id=data.get("church_org_id"),
            church_site_id=data.get("church_site_id"),
            location_id=data.get("location_id"),
            denomination=data.get("denomination"),
            volume_title=data.get("volume_title"),
            register_locator=data.get("register_locator"),
            individual_id=data.get("individual_id"),
            sex=data.get("sex"),
            date_of_birth=data.get("date_of_birth"),
            place_of_birth_raw=data.get("place_of_birth_raw"),
            officiant_name_raw=data.get("officiant_name_raw"),
            father_name_raw=data.get("father_name_raw"),
            mother_name_raw=data.get("mother_name_raw"),
            sponsors_or_godparents=data.get("sponsors_or_godparents"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"BaptismRecord [{self.baptized_name_raw} @ {self.church_name_raw}] ({self.date_of_baptism})"
