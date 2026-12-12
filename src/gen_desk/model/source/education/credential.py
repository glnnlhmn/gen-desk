"""Path: src/gen_desk/model/source/education/credential.py

Historical academic diplomas, graduation certificates, yearbooks, and school transcripts.

Operational Role:
    Defines AcademicCredentialRecord (extending SourceRecord) to capture primary
    documentary evidence from school diplomas, graduation certificates, commencement
    programs, yearbook pages, class rosters, and transcript reports with guarded
    evolve() coercion.

Classes:
    AcademicCredentialRecord: Primary archival record for academic credentials.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import EducationLevel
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
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "AcademicCredentialRecord",
]

_EDUCATION_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.EDUCATION,
    }
)

_EDUCATION_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.DIPLOMA,
        SourceRecordType.GRADUATION_CERTIFICATE,
        SourceRecordType.YEARBOOK_PAGE,
        SourceRecordType.COMMENCEMENT_PROGRAM,
        SourceRecordType.CLASS_ROSTER,
        SourceRecordType.TRANSCRIPT_REPORT,
    }
)

_DIPLOMA_URN_PATTERN: re.Pattern[str] = URN_REGEXES["DIPLOMA"]


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_diploma_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:DIPLOMA:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:DIPLOMA:"):
        if not _DIPLOMA_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Diploma URN syntax: '{token}'. "
                "Must match 'URN:DIPLOMA:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _validate_credential_fields(record: AcademicCredentialRecord) -> None:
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
    for field_name in ("institution_name_raw", "subject_name_raw"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


def _validate_credential_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw AcademicCredentialRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "institution_name_raw",
        "subject_name_raw",
        "date_issued_or_published",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "AcademicCredentialRecord requires source_id, source_urn, description, "
            "repository_id, audit, institution_name_raw, subject_name_raw, and "
            "date_issued_or_published."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError(
            "AcademicCredentialRecord audit must be an AuditStamp or dictionary."
        )


_CREDENTIAL_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_diploma_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_issued_or_published": lambda v: coerce_event_date(v, "date_issued_or_published"),
    "education_level": lambda v: coerce_optional_enum(
        EducationLevel, v, field_name="education_level"
    ),
    "institution_location_id": lambda v: coerce_optional_id(v, LocationID),
    "subject_id": lambda v: coerce_optional_id(v, IndividualID),
}


# ==============================================================================
# 2. ACADEMIC CREDENTIAL SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class AcademicCredentialRecord(SourceRecord):
    """Primary archival record documenting a diploma, graduation certificate, or school record."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.EDUCATION,
        description="High-level archival domain category (EDUCATION).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.DIPLOMA,
        description="Specific educational document classification.",
    )
    institution_name_raw: str = Field(
        ...,
        description="Verbatim name of the school, academy, college, or university.",
    )
    subject_name_raw: str = Field(
        ...,
        description="Verbatim full name of the graduate, student, or credential recipient.",
    )
    date_issued_or_published: EventDate = Field(
        ...,
        description="Date the diploma, certificate, roster, or yearbook was issued.",
    )
    education_level: EducationLevel | None = Field(
        default=None,
        description="Educational tier (ELEM, HS, COLL, GRAD, VOC, OTHER).",
    )
    institution_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the school or campus.",
    )
    subject_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the credential subject.",
    )
    degree_or_credential: str | None = Field(
        default=None,
        description="Verbatim degree, diploma title, or course of study conferred.",
    )
    graduation_year: int | None = Field(
        default=None,
        ge=1600,
        le=2100,
        description="Four-digit graduation or class year.",
    )
    publication_title: str | None = Field(
        default=None,
        description="Title of yearbook, catalog, or commencement program if published.",
    )
    page_or_plate: str | None = Field(
        default=None,
        description="Page, folio, or plate locator within the publication or ledger.",
    )
    credential_note: str | None = Field(
        default=None,
        description="Additional archival note on honors, signatories, or provenance.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _EDUCATION_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _EDUCATION_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and required string hygiene."""
        super().__post_init__()
        _validate_credential_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce AcademicCredentialRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _CREDENTIAL_EVOLVE_COERCERS.get(key)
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
        institution_name_raw: str,
        subject_name_raw: str,
        date_issued_or_published: EventDate | dict[str, Any] | str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.EDUCATION,
        record_type: SourceRecordType | str = SourceRecordType.DIPLOMA,
        education_level: EducationLevel | str | None = None,
        institution_location_id: LocationID | str | None = None,
        subject_id: IndividualID | str | None = None,
        degree_or_credential: str | None = None,
        graduation_year: int | None = None,
        publication_title: str | None = None,
        page_or_plate: str | None = None,
        credential_note: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> AcademicCredentialRecord:
        """Factory constructor instantiating a validated AcademicCredentialRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_diploma_urn(source_urn),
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
            institution_name_raw=institution_name_raw,
            subject_name_raw=subject_name_raw,
            date_issued_or_published=coerce_event_date(
                date_issued_or_published, "date_issued_or_published"
            ),
            education_level=coerce_optional_enum(
                EducationLevel, education_level, field_name="education_level"
            ),
            institution_location_id=coerce_optional_id(institution_location_id, LocationID),
            subject_id=coerce_optional_id(subject_id, IndividualID),
            degree_or_credential=degree_or_credential,
            graduation_year=graduation_year,
            publication_title=publication_title,
            page_or_plate=page_or_plate,
            credential_note=credential_note,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize AcademicCredentialRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AcademicCredentialRecord:
        """Deserialize a dictionary payload into an AcademicCredentialRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("AcademicCredentialRecord payload must be a dictionary.")
        _validate_credential_dict_payload(data)

        raw_grad_year = data.get("graduation_year")
        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            institution_name_raw=str(data["institution_name_raw"]),
            subject_name_raw=str(data["subject_name_raw"]),
            date_issued_or_published=data["date_issued_or_published"],
            record_category=data.get("record_category", SourceRecordCategory.EDUCATION),
            record_type=data.get("record_type", SourceRecordType.DIPLOMA),
            education_level=data.get("education_level"),
            institution_location_id=data.get("institution_location_id"),
            subject_id=data.get("subject_id"),
            degree_or_credential=data.get("degree_or_credential"),
            graduation_year=int(raw_grad_year) if raw_grad_year is not None else None,
            publication_title=data.get("publication_title"),
            page_or_plate=data.get("page_or_plate"),
            credential_note=data.get("credential_note"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"AcademicCredentialRecord [{self.record_type.value}] "
            f"{self.subject_name_raw} - {self.institution_name_raw}"
        )
