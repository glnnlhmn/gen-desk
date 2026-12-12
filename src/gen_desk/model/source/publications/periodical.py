"""Path: src/gen_desk/model/source/publications/periodical.py

Periodical article, school yearbook, commencement program, and published history models.

Operational Role:
    Defines PublicationEntry (single enumerated subject entry on a yearbook page,
    alumni roster, or biographical compilation) and PeriodicalArticleRecord
    (extending SourceRecord) supporting both standalone periodical articles /
    biographical sketches and collection-wide multi-subject pages with tabular
    flatten_entries() projection.

Classes:
    PublicationEntry: Single enumerated subject row on a yearbook or directory page.
    PeriodicalArticleRecord: Documentary source record for periodicals and yearbooks.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import EducationLevel
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import PUB_CODE_REGEX
from gen_desk.model.atom.id import IndividualID, MediaID, OrganizationID, RepositoryID, SourceID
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
    "PeriodicalArticleRecord",
    "PublicationEntry",
]

_PERIODICAL_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.EDUCATION,
        SourceRecordCategory.NARRATIVE,
        SourceRecordCategory.NEWS,
        SourceRecordCategory.FRATERNAL,
        SourceRecordCategory.CHURCH,
        SourceRecordCategory.OTHER,
    }
)

_PERIODICAL_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.YEARBOOK_PAGE,
        SourceRecordType.COMMENCEMENT_PROGRAM,
        SourceRecordType.CLASS_ROSTER,
        SourceRecordType.MEMOIR,
        SourceRecordType.MISCELLANEOUS,
        SourceRecordType.PHOTO,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _coerce_publication_entries(
    entries: Iterable[PublicationEntry | dict[str, Any]] | None,
) -> tuple[PublicationEntry, ...]:
    """Coerce an optional iterable of PublicationEntry items or dicts into a tuple."""
    if entries is None:
        return ()
    return tuple(
        item if isinstance(item, PublicationEntry) else PublicationEntry.from_dict(item)
        for item in entries
    )


def _normalize_required_upper_token(raw: str, field_name: str, cls_name: str) -> str:
    """Strip and uppercase a required non-blank token or raise ModelFormatError."""
    clean = raw.strip().upper()
    if not clean:
        raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
    return clean


def _validate_periodical_classification(record: PeriodicalArticleRecord) -> None:
    """Enforce allowed record_category and record_type bounds."""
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


def _normalize_periodical_strings(record: PeriodicalArticleRecord) -> None:
    """Validate and normalize title, publication_kind, and optional pub_code."""
    cls_name = record.__class__.__name__
    clean_title = record.publication_title_raw.strip()
    if not clean_title:
        raise ModelFormatError(f"{cls_name} 'publication_title_raw' cannot be empty or whitespace.")
    if clean_title != record.publication_title_raw:
        object.__setattr__(record, "publication_title_raw", clean_title)

    clean_kind = _normalize_required_upper_token(
        record.publication_kind, "publication_kind", cls_name
    )
    if clean_kind != record.publication_kind:
        object.__setattr__(record, "publication_kind", clean_kind)

    if record.pub_code is not None:
        clean_code = record.pub_code.strip().upper()
        if not PUB_CODE_REGEX.match(clean_code):
            raise ModelFormatError(
                f"Invalid pub_code format: '{record.pub_code}'. Must match '^[A-Z0-9_-]{2, 20}$'."
            )
        if clean_code != record.pub_code:
            object.__setattr__(record, "pub_code", clean_code)


def _validate_unique_periodical_lines(entries: tuple[PublicationEntry, ...]) -> None:
    """Reject duplicate line numbers across enumerated publication entries."""
    seen_lines: set[int] = set()
    for entry in entries:
        if entry.line_number in seen_lines:
            raise ModelFormatError(
                f"Duplicate PublicationEntry line_number {entry.line_number} within record."
            )
        seen_lines.add(entry.line_number)


def _validate_periodical_fields(record: PeriodicalArticleRecord) -> None:
    """Run classification, string hygiene, and entry uniqueness checks."""
    _validate_periodical_classification(record)
    _normalize_periodical_strings(record)
    _validate_unique_periodical_lines(record.entries)


def _validate_periodical_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit, and entries container on raw periodical dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "publication_title_raw",
        "date_published",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "PeriodicalArticleRecord requires source_id, source_urn, description, "
            "repository_id, audit, publication_title_raw, and date_published."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("PeriodicalArticleRecord audit must be an AuditStamp or dictionary.")
    if not isinstance(data.get("entries", []), (list, tuple)):
        raise ModelFormatError("PeriodicalArticleRecord 'entries' must be a list or tuple.")


_PERIODICAL_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "date_published": lambda v: coerce_event_date(v, "date_published"),
    "parent_source_id": lambda v: coerce_optional_id(v, SourceID),
    "institution_org_id": lambda v: coerce_optional_id(v, OrganizationID),
    "education_level": lambda v: coerce_optional_enum(
        EducationLevel, v, field_name="education_level"
    ),
    "entries": _coerce_publication_entries,
}


# ==============================================================================
# 2. PUBLICATION ENTRY VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class PublicationEntry(IntrospectableMixin):
    """Single enumerated subject row on a yearbook page, alumni directory, or history."""

    line_number: int = Field(
        ...,
        ge=1,
        description="1-based sequence or entry number on the printed page.",
    )
    subject_name_verbatim: str = Field(
        ...,
        description="Verbatim transcribed name of the student, alumnus, or biographical subject.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    role_or_class_raw: str | None = Field(
        default=None,
        description="Verbatim class year, degree, office, or biographical role.",
    )
    page_or_plate: str | None = Field(
        default=None,
        description="Specific page, portrait plate, or column locator for this subject.",
    )
    remarks_raw: str | None = Field(
        default=None,
        description="Verbatim residence, hometown, honors, or biographical snippet.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty verbatim subject name hygiene."""
        cleaned = self.subject_name_verbatim.strip()
        if not cleaned:
            raise ModelFormatError(
                "PublicationEntry 'subject_name_verbatim' cannot be empty or whitespace.",
                details={"line_number": self.line_number},
            )
        if cleaned != self.subject_name_verbatim:
            object.__setattr__(self, "subject_name_verbatim", cleaned)

    @classmethod
    def create(
        cls,
        line_number: int,
        subject_name_verbatim: str,
        individual_id: IndividualID | str | None = None,
        role_or_class_raw: str | None = None,
        page_or_plate: str | None = None,
        remarks_raw: str | None = None,
    ) -> PublicationEntry:
        """Factory constructor instantiating a validated PublicationEntry."""
        return cls(
            line_number=line_number,
            subject_name_verbatim=subject_name_verbatim,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            role_or_class_raw=role_or_class_raw,
            page_or_plate=page_or_plate,
            remarks_raw=remarks_raw,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize PublicationEntry to a dictionary."""
        data: dict[str, Any] = {
            "line_number": self.line_number,
            "subject_name_verbatim": self.subject_name_verbatim,
        }
        if self.individual_id is not None:
            data["individual_id"] = str(self.individual_id)
        if self.role_or_class_raw is not None:
            data["role_or_class_raw"] = self.role_or_class_raw
        if self.page_or_plate is not None:
            data["page_or_plate"] = self.page_or_plate
        if self.remarks_raw is not None:
            data["remarks_raw"] = self.remarks_raw
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PublicationEntry:
        """Deserialize a dictionary payload into a PublicationEntry."""
        if not isinstance(data, dict):
            raise ModelFormatError("PublicationEntry payload must be a dictionary.")
        line_num = data.get("line_number")
        subj = data.get("subject_name_verbatim")
        if line_num is None or subj is None:
            raise ModelFormatError(
                "PublicationEntry requires 'line_number' and 'subject_name_verbatim'."
            )
        return cls.create(
            line_number=int(line_num),
            subject_name_verbatim=str(subj),
            individual_id=data.get("individual_id"),
            role_or_class_raw=data.get("role_or_class_raw"),
            page_or_plate=data.get("page_or_plate"),
            remarks_raw=data.get("remarks_raw"),
        )

    def to_json(self) -> str:
        """Serialize PublicationEntry to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> PublicationEntry:
        """Deserialize a JSON string directly into a PublicationEntry."""
        return cls.from_dict(parse_json_payload(payload, "PublicationEntry"))

    def __str__(self) -> str:
        return f"Line {self.line_number}: {self.subject_name_verbatim}"


# ==============================================================================
# 3. PERIODICAL ARTICLE SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class PeriodicalArticleRecord(SourceRecord):
    """Archival record for a periodical article, yearbook page, or published county/family history."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.EDUCATION,
        description="High-level archival domain category.",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.YEARBOOK_PAGE,
        description="Specific documentary classification.",
    )
    publication_title_raw: str = Field(
        ...,
        description="Verbatim title of the periodical, yearbook, journal, or county/family history.",
    )
    date_published: EventDate = Field(
        ...,
        description="Publication year or exact date of the issue or edition.",
    )
    publication_kind: str = Field(
        default="PERIODICAL",
        description="Functional publication genre (e.g., PERIODICAL, YEARBOOK, COUNTY_HISTORY).",
    )
    parent_source_id: SourceID | None = Field(
        default=None,
        description="Optional foreign key linking to a master Publication.source_id container.",
    )
    pub_code: str | None = Field(
        default=None,
        description="Optional uppercase publication code matching PUB_CODE_PATTERN.",
    )
    institution_or_publisher_raw: str | None = Field(
        default=None,
        description="Verbatim school, university, society, or publishing house name.",
    )
    institution_org_id: OrganizationID | None = Field(
        default=None,
        description="Resolved canonical OrganizationID of the issuing school or society.",
    )
    author_or_editor_raw: str | None = Field(
        default=None,
        description="Verbatim author, compiler, or editor name.",
    )
    article_or_chapter_title: str | None = Field(
        default=None,
        description="Verbatim article heading, chapter title, or yearbook section.",
    )
    volume_issue: str | None = Field(
        default=None,
        description="Verbatim volume, issue, or edition designation.",
    )
    page_or_plate: str | None = Field(
        default=None,
        description="Verbatim page number, range, or portrait plate designation.",
    )
    education_level: EducationLevel | None = Field(
        default=None,
        description="Standardized educational attainment level for academic publications.",
    )
    entries: tuple[PublicationEntry, ...] = Field(
        default=(),
        description="Optional ordered tuple of enumerated subjects on a yearbook or directory page.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _PERIODICAL_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _PERIODICAL_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, title, pub_code, and unique line numbers."""
        super().__post_init__()
        _validate_periodical_fields(self)

    @property
    def entry_count(self) -> int:
        """Return the count of enumerated subject entries on this page."""
        return len(self.entries)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce PeriodicalArticleRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _PERIODICAL_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def flatten_entries(self) -> tuple[dict[str, Any], ...]:
        """Flatten publication header context with each enumerated entry for tabular indexing."""
        header: dict[str, Any] = {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "publication_title_raw": self.publication_title_raw,
            "date_published": str(self.date_published),
            "publication_kind": self.publication_kind,
            "parent_source_id": str(self.parent_source_id) if self.parent_source_id else None,
            "pub_code": self.pub_code,
            "institution_or_publisher_raw": self.institution_or_publisher_raw,
            "institution_org_id": (
                str(self.institution_org_id) if self.institution_org_id else None
            ),
            "article_or_chapter_title": self.article_or_chapter_title,
            "volume_issue": self.volume_issue,
        }
        return tuple({**header, **entry.to_dict()} for entry in self.entries)

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        publication_title_raw: str,
        date_published: EventDate | dict[str, Any] | str,
        publication_kind: str = "PERIODICAL",
        record_category: SourceRecordCategory | str = SourceRecordCategory.EDUCATION,
        record_type: SourceRecordType | str = SourceRecordType.YEARBOOK_PAGE,
        parent_source_id: SourceID | str | None = None,
        pub_code: str | None = None,
        institution_or_publisher_raw: str | None = None,
        institution_org_id: OrganizationID | str | None = None,
        author_or_editor_raw: str | None = None,
        article_or_chapter_title: str | None = None,
        volume_issue: str | None = None,
        page_or_plate: str | None = None,
        education_level: EducationLevel | str | None = None,
        entries: Sequence[PublicationEntry | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> PeriodicalArticleRecord:
        """Factory constructor instantiating a validated PeriodicalArticleRecord."""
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
            publication_title_raw=publication_title_raw,
            date_published=coerce_event_date(date_published, "date_published"),
            publication_kind=publication_kind,
            parent_source_id=coerce_optional_id(parent_source_id, SourceID),
            pub_code=pub_code,
            institution_or_publisher_raw=institution_or_publisher_raw,
            institution_org_id=coerce_optional_id(institution_org_id, OrganizationID),
            author_or_editor_raw=author_or_editor_raw,
            article_or_chapter_title=article_or_chapter_title,
            volume_issue=volume_issue,
            page_or_plate=page_or_plate,
            education_level=coerce_optional_enum(
                EducationLevel, education_level, field_name="education_level"
            ),
            entries=_coerce_publication_entries(entries),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize PeriodicalArticleRecord to a dictionary."""
        data = super().to_dict()
        data["entries"] = [e.to_dict() for e in self.entries]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PeriodicalArticleRecord:
        """Deserialize a dictionary payload into a PeriodicalArticleRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("PeriodicalArticleRecord payload must be a dictionary.")
        _validate_periodical_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            publication_title_raw=str(data["publication_title_raw"]),
            date_published=data["date_published"],
            publication_kind=str(data.get("publication_kind", "PERIODICAL")),
            record_category=data.get("record_category", SourceRecordCategory.EDUCATION),
            record_type=data.get("record_type", SourceRecordType.YEARBOOK_PAGE),
            parent_source_id=data.get("parent_source_id"),
            pub_code=data.get("pub_code"),
            institution_or_publisher_raw=data.get("institution_or_publisher_raw"),
            institution_org_id=data.get("institution_org_id"),
            author_or_editor_raw=data.get("author_or_editor_raw"),
            article_or_chapter_title=data.get("article_or_chapter_title"),
            volume_issue=data.get("volume_issue"),
            page_or_plate=data.get("page_or_plate"),
            education_level=data.get("education_level"),
            entries=list(data.get("entries", [])),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"PeriodicalArticleRecord [{self.publication_title_raw}] ({self.date_published})"
