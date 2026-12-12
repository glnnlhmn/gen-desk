"""Path: src/gen_desk/model/source/publications/newspaper.py

Newspaper article, obituary, vital notice, and clipping domain models.

Operational Role:
    Defines NewspaperClipRecord extending SourceRecord to capture single-row
    evidentiary newspaper items (obituaries, marriage/birth/death notices, local
    news columns, society items, and legal notices), optionally linked to a
    parent Publication source container via parent_source_id and pub_code.

Classes:
    NewspaperClipRecord: Single-row archival newspaper clipping record.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import NEWS_CATEGORY_REGEX, PUB_CODE_REGEX
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_id
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "NewspaperClipRecord",
]

_NEWSPAPER_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.NEWS,
        SourceRecordCategory.VITAL,
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.OTHER,
    }
)

_NEWSPAPER_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.MISCELLANEOUS,
        SourceRecordType.AFFIDAVIT,
        SourceRecordType.DOCKET_ENTRY,
        SourceRecordType.DEATH_CERTIFICATE,
        SourceRecordType.MARRIAGE_LICENSE,
        SourceRecordType.BIRTH_CERTIFICATE,
    }
)


# ==============================================================================
# 1. VALIDATION & EVOLUTION COERCION HELPERS
# ==============================================================================


def _validate_newspaper_classification(record: NewspaperClipRecord) -> None:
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


def _normalize_newspaper_tokens(record: NewspaperClipRecord) -> None:
    """Validate and normalize masthead title, news_category, and optional pub_code."""
    cls_name = record.__class__.__name__
    clean_paper = record.newspaper_name_raw.strip()
    if not clean_paper:
        raise ModelFormatError(f"{cls_name} 'newspaper_name_raw' cannot be empty or whitespace.")
    if clean_paper != record.newspaper_name_raw:
        object.__setattr__(record, "newspaper_name_raw", clean_paper)

    clean_news_cat = record.news_category.strip().upper()
    if not NEWS_CATEGORY_REGEX.match(clean_news_cat):
        raise ModelFormatError(
            f"Invalid news_category format: '{record.news_category}'. Must match '^[A-Z]{3, 15}$'."
        )
    if clean_news_cat != record.news_category:
        object.__setattr__(record, "news_category", clean_news_cat)

    if record.pub_code is not None:
        clean_code = record.pub_code.strip().upper()
        if not PUB_CODE_REGEX.match(clean_code):
            raise ModelFormatError(
                f"Invalid pub_code format: '{record.pub_code}'. Must match '^[A-Z0-9_-]{2, 20}$'."
            )
        if clean_code != record.pub_code:
            object.__setattr__(record, "pub_code", clean_code)


def _validate_newspaper_fields(record: NewspaperClipRecord) -> None:
    """Run classification and token normalization checks on NewspaperClipRecord."""
    _validate_newspaper_classification(record)
    _normalize_newspaper_tokens(record)


def _validate_newspaper_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw NewspaperClipRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "newspaper_name_raw",
        "issue_date",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "NewspaperClipRecord requires source_id, source_urn, description, repository_id, "
            "audit, newspaper_name_raw, and issue_date."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("NewspaperClipRecord audit must be an AuditStamp or dictionary.")


_NEWSPAPER_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "issue_date": lambda v: coerce_event_date(v, "issue_date"),
    "parent_source_id": lambda v: coerce_optional_id(v, SourceID),
    "publication_location_id": lambda v: coerce_optional_id(v, LocationID),
}


# ==============================================================================
# 2. NEWSPAPER CLIPPING SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class NewspaperClipRecord(SourceRecord):
    """Single-row archival record representing a newspaper article, obituary, or notice."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.NEWS,
        description="High-level archival domain category (NEWS, VITAL, LEGAL, OTHER).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.MISCELLANEOUS,
        description="Specific documentary classification for the newspaper clipping.",
    )
    newspaper_name_raw: str = Field(
        ...,
        description="Verbatim newspaper masthead title printed on the issue.",
    )
    issue_date: EventDate = Field(
        ...,
        description="Publication date of the newspaper issue.",
    )
    news_category: str = Field(
        default="GENERAL",
        description="Uppercase editorial classification matching NEWS_CATEGORY_PATTERN.",
    )
    parent_source_id: SourceID | None = Field(
        default=None,
        description="Optional foreign key linking to a master Publication.source_id container.",
    )
    pub_code: str | None = Field(
        default=None,
        description="Optional uppercase publication code matching PUB_CODE_PATTERN.",
    )
    publication_location_raw: str | None = Field(
        default=None,
        description="Verbatim city and state of publication printed on the masthead.",
    )
    publication_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the place of publication.",
    )
    headline_raw: str | None = Field(
        default=None,
        description="Verbatim headline or column heading of the clipping.",
    )
    byline_raw: str | None = Field(
        default=None,
        description="Verbatim correspondent, reporter, or contributor byline.",
    )
    volume_issue: str | None = Field(
        default=None,
        description="Verbatim volume and issue numbering (e.g., 'Vol. XLII, No. 14').",
    )
    page_column: str | None = Field(
        default=None,
        description="Verbatim page and column locator (e.g., 'p. 4, col. 2').",
    )
    edition: str | None = Field(
        default=None,
        description="Edition designation if printed (e.g., 'Morning Edition', 'Weekly').",
    )
    article_summary: str | None = Field(
        default=None,
        description="Concise genealogical abstract of the clipping's assertions.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _NEWSPAPER_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _NEWSPAPER_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, masthead, news_category, and pub_code bounds."""
        super().__post_init__()
        _validate_newspaper_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce NewspaperClipRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _NEWSPAPER_EVOLVE_COERCERS.get(key)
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
        newspaper_name_raw: str,
        issue_date: EventDate | dict[str, Any] | str,
        news_category: str = "GENERAL",
        record_category: SourceRecordCategory | str = SourceRecordCategory.NEWS,
        record_type: SourceRecordType | str = SourceRecordType.MISCELLANEOUS,
        parent_source_id: SourceID | str | None = None,
        pub_code: str | None = None,
        publication_location_raw: str | None = None,
        publication_location_id: LocationID | str | None = None,
        headline_raw: str | None = None,
        byline_raw: str | None = None,
        volume_issue: str | None = None,
        page_column: str | None = None,
        edition: str | None = None,
        article_summary: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> NewspaperClipRecord:
        """Factory constructor instantiating a validated NewspaperClipRecord."""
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
            newspaper_name_raw=newspaper_name_raw,
            issue_date=coerce_event_date(issue_date, "issue_date"),
            news_category=news_category,
            parent_source_id=coerce_optional_id(parent_source_id, SourceID),
            pub_code=pub_code,
            publication_location_raw=publication_location_raw,
            publication_location_id=coerce_optional_id(publication_location_id, LocationID),
            headline_raw=headline_raw,
            byline_raw=byline_raw,
            volume_issue=volume_issue,
            page_column=page_column,
            edition=edition,
            article_summary=article_summary,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize NewspaperClipRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NewspaperClipRecord:
        """Deserialize a dictionary payload into a NewspaperClipRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("NewspaperClipRecord payload must be a dictionary.")
        _validate_newspaper_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            newspaper_name_raw=str(data["newspaper_name_raw"]),
            issue_date=data["issue_date"],
            news_category=str(data.get("news_category", "GENERAL")),
            record_category=data.get("record_category", SourceRecordCategory.NEWS),
            record_type=data.get("record_type", SourceRecordType.MISCELLANEOUS),
            parent_source_id=data.get("parent_source_id"),
            pub_code=data.get("pub_code"),
            publication_location_raw=data.get("publication_location_raw"),
            publication_location_id=data.get("publication_location_id"),
            headline_raw=data.get("headline_raw"),
            byline_raw=data.get("byline_raw"),
            volume_issue=data.get("volume_issue"),
            page_column=data.get("page_column"),
            edition=data.get("edition"),
            article_summary=data.get("article_summary"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=[
                AssociatedIndividual.from_dict(p) for p in data.get("associated_people", [])
            ],
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"NewspaperClipRecord [{self.newspaper_name_raw} - {self.news_category}] "
            f"({self.issue_date})"
        )
