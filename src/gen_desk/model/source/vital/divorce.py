"""Path: src/gen_desk/model/source/vital/divorce.py

Civil divorce decree, divorce report, docket entry, and annulment models.

Operational Role:
    Defines DivorceRecord extending SourceRecord to capture primary documentary
    evidence from civil divorce decrees, state vital divorce reports, court
    docket entries, and annulment judgments.

Classes:
    DivorceRecord: Civil divorce decree, report, docket, or annulment source record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import DivorceDecreeType, LegalPlaintiff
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
    "DivorceRecord",
]

_DIVORCE_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.VITAL,
    }
)

_DIVORCE_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.DIVORCE_REPORT,
        SourceRecordType.DIVORCE_DECREE,
        SourceRecordType.DOCKET_ENTRY,
        SourceRecordType.ANNULMENT,
    }
)


# ==============================================================================
# 1. VALIDATION & EVOLUTION COERCION HELPERS
# ==============================================================================


def _validate_divorce_fields(record: DivorceRecord) -> None:
    """Enforce category, record_type, court name, and spouse name boundaries."""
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
    for field_name in ("court_name", "husband_name_raw", "wife_name_raw"):
        raw_val = getattr(record, field_name)
        clean_val = raw_val.strip()
        if not clean_val:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if clean_val != raw_val:
            object.__setattr__(record, field_name, clean_val)


def _validate_divorce_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw DivorceRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "court_name",
        "husband_name_raw",
        "wife_name_raw",
        "date_decree_granted",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "DivorceRecord requires source_id, source_urn, description, repository_id, "
            "audit, court_name, husband_name_raw, wife_name_raw, and date_decree_granted."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("DivorceRecord audit must be an AuditStamp or dictionary.")


_DIVORCE_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_decree_granted": lambda v: coerce_event_date(v, "date_decree_granted"),
    "jurisdiction_id": lambda v: coerce_optional_id(v, LocationID),
    "husband_id": lambda v: coerce_optional_id(v, IndividualID),
    "wife_id": lambda v: coerce_optional_id(v, IndividualID),
    "date_of_marriage": lambda v: coerce_optional_event_date(v, "date_of_marriage"),
    "date_of_separation": lambda v: coerce_optional_event_date(v, "date_of_separation"),
    "plaintiff": lambda v: coerce_optional_enum(LegalPlaintiff, v, field_name="plaintiff"),
    "decree_type": lambda v: coerce_model_enum(DivorceDecreeType, v, field_name="decree_type"),
}


# ==============================================================================
# 2. DIVORCE RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class DivorceRecord(SourceRecord):
    """Primary archival record documenting a civil divorce decree, report, or annulment."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.LEGAL,
        description="High-level archival domain category (LEGAL or VITAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.DIVORCE_REPORT,
        description="Specific divorce documentary record classification.",
    )
    court_name: str = Field(
        ...,
        description="Verbatim name of the court granting or recording the decree.",
    )
    husband_name_raw: str = Field(
        ...,
        description="Verbatim full name of the husband or first party.",
    )
    wife_name_raw: str = Field(
        ...,
        description="Verbatim full name of the wife or second party.",
    )
    date_decree_granted: EventDate = Field(
        ...,
        description="Date the divorce decree or annulment was granted.",
    )
    docket_number: str | None = Field(
        default=None,
        description="Court docket or case file number.",
    )
    state_file_number: str | None = Field(
        default=None,
        description="State vital statistics divorce report file number.",
    )
    jurisdiction_raw: str | None = Field(
        default=None,
        description="Verbatim county and state jurisdiction of the court.",
    )
    jurisdiction_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID of the court jurisdiction.",
    )
    husband_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the husband if linked.",
    )
    wife_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the wife if linked.",
    )
    wife_maiden_name_raw: str | None = Field(
        default=None,
        description="Verbatim maiden surname of the wife if stated or restored.",
    )
    date_of_marriage: EventDate | None = Field(
        default=None,
        description="Date of the dissolved marriage if stated in the decree.",
    )
    place_of_marriage_raw: str | None = Field(
        default=None,
        description="Verbatim place where the dissolved marriage occurred.",
    )
    date_of_separation: EventDate | None = Field(
        default=None,
        description="Recorded date of marital separation.",
    )
    plaintiff: LegalPlaintiff | None = Field(
        default=None,
        description="Party who initiated the proceeding (Husband, Wife, Other).",
    )
    decree_type: DivorceDecreeType = Field(
        default=DivorceDecreeType.ABSOLUTE,
        description="Legal classification of the decree (Absolute, Bed and Board, Annulment, etc.).",
    )
    legal_grounds: str | None = Field(
        default=None,
        description="Verbatim statutory grounds alleged or granted (e.g., 'Desertion', 'Cruelty').",
    )
    minor_children_count: int | None = Field(
        default=None,
        ge=0,
        description="Number of minor children affected by the decree.",
    )
    alimony_awarded: bool | None = Field(
        default=None,
        description="True if alimony or maintenance was awarded.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _DIVORCE_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _DIVORCE_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, court name, and spouse name boundaries."""
        super().__post_init__()
        _validate_divorce_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce DivorceRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _DIVORCE_EVOLVE_COERCERS.get(key)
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
        court_name: str,
        husband_name_raw: str,
        wife_name_raw: str,
        date_decree_granted: EventDate | dict[str, Any] | str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.LEGAL,
        record_type: SourceRecordType | str = SourceRecordType.DIVORCE_REPORT,
        docket_number: str | None = None,
        state_file_number: str | None = None,
        jurisdiction_raw: str | None = None,
        jurisdiction_id: LocationID | str | None = None,
        husband_id: IndividualID | str | None = None,
        wife_id: IndividualID | str | None = None,
        wife_maiden_name_raw: str | None = None,
        date_of_marriage: EventDate | dict[str, Any] | str | None = None,
        place_of_marriage_raw: str | None = None,
        date_of_separation: EventDate | dict[str, Any] | str | None = None,
        plaintiff: LegalPlaintiff | str | None = None,
        decree_type: DivorceDecreeType | str = DivorceDecreeType.ABSOLUTE,
        legal_grounds: str | None = None,
        minor_children_count: int | None = None,
        alimony_awarded: bool | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> DivorceRecord:
        """Factory constructor instantiating a validated DivorceRecord."""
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
            court_name=court_name,
            husband_name_raw=husband_name_raw,
            wife_name_raw=wife_name_raw,
            date_decree_granted=coerce_event_date(date_decree_granted, "date_decree_granted"),
            docket_number=docket_number,
            state_file_number=state_file_number,
            jurisdiction_raw=jurisdiction_raw,
            jurisdiction_id=coerce_optional_id(jurisdiction_id, LocationID),
            husband_id=coerce_optional_id(husband_id, IndividualID),
            wife_id=coerce_optional_id(wife_id, IndividualID),
            wife_maiden_name_raw=wife_maiden_name_raw,
            date_of_marriage=coerce_optional_event_date(date_of_marriage, "date_of_marriage"),
            place_of_marriage_raw=place_of_marriage_raw,
            date_of_separation=coerce_optional_event_date(date_of_separation, "date_of_separation"),
            plaintiff=coerce_optional_enum(LegalPlaintiff, plaintiff, field_name="plaintiff"),
            decree_type=coerce_model_enum(DivorceDecreeType, decree_type, field_name="decree_type"),
            legal_grounds=legal_grounds,
            minor_children_count=minor_children_count,
            alimony_awarded=alimony_awarded,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize DivorceRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DivorceRecord:
        """Deserialize a dictionary payload into a DivorceRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("DivorceRecord payload must be a dictionary.")
        _validate_divorce_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            court_name=str(data["court_name"]),
            husband_name_raw=str(data["husband_name_raw"]),
            wife_name_raw=str(data["wife_name_raw"]),
            date_decree_granted=data["date_decree_granted"],
            record_category=data.get("record_category", SourceRecordCategory.LEGAL),
            record_type=data.get("record_type", SourceRecordType.DIVORCE_REPORT),
            docket_number=data.get("docket_number"),
            state_file_number=data.get("state_file_number"),
            jurisdiction_raw=data.get("jurisdiction_raw"),
            jurisdiction_id=data.get("jurisdiction_id"),
            husband_id=data.get("husband_id"),
            wife_id=data.get("wife_id"),
            wife_maiden_name_raw=data.get("wife_maiden_name_raw"),
            date_of_marriage=data.get("date_of_marriage"),
            place_of_marriage_raw=data.get("place_of_marriage_raw"),
            date_of_separation=data.get("date_of_separation"),
            plaintiff=data.get("plaintiff"),
            decree_type=data.get("decree_type", DivorceDecreeType.ABSOLUTE),
            legal_grounds=data.get("legal_grounds"),
            minor_children_count=data.get("minor_children_count"),
            alimony_awarded=data.get("alimony_awarded"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"DivorceRecord [{self.husband_name_raw} v. {self.wife_name_raw}] "
            f"({self.date_decree_granted})"
        )
