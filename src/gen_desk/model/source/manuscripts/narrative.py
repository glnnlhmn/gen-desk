"""Path: src/gen_desk/model/source/manuscripts/narrative.py

Manuscript collections, personal correspondence, diaries, memoirs, depositions, and oral histories.

Operational Role:
    Defines NarrativeManuscriptRecord (extending SourceRecord) to capture primary
    and secondary documentary evidence from personal letters, correspondence,
    diaries, memoirs, affidavits, depositions, oral histories, and interview
    transcripts.

Classes:
    NarrativeManuscriptRecord: Documentary source record for manuscripts and narratives.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_id
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_optional_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "NarrativeManuscriptRecord",
]

_MANUSCRIPT_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.MANUSCRIPT,
        SourceRecordCategory.NARRATIVE,
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.OTHER,
    }
)

_MANUSCRIPT_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.AFFIDAVIT,
        SourceRecordType.DEPOSITION,
        SourceRecordType.MEMOIR,
        SourceRecordType.ORAL_HISTORY,
        SourceRecordType.INTERVIEW_TRANSCRIPT,
        SourceRecordType.PERSONAL_LETTER,
        SourceRecordType.DIARY,
        SourceRecordType.CORRESPONDENCE,
    }
)

_MS_URN_PATTERN: re.Pattern[str] = URN_REGEXES["MS"]
_NARRATIVE_URN_PATTERN: re.Pattern[str] = URN_REGEXES["NARRATIVE"]

_OPTIONAL_NARRATIVE_SCALAR_KEYS: tuple[str, ...] = (
    "author_or_sender_raw",
    "recipient_raw",
    "collection_name",
    "box_folder_or_page",
    "origin_place_raw",
    "destination_place_raw",
    "transcript_excerpt",
)


# ==============================================================================
# 1. COERCION, VALIDATION & SERIALIZATION HELPERS
# ==============================================================================


def _resolve_narrative_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:MS:... / URN:NARRATIVE:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith(("URN:MS:", "URN:NARRATIVE:")):
        if not (_MS_URN_PATTERN.match(token) or _NARRATIVE_URN_PATTERN.match(token)):
            raise ModelFormatError(
                f"Invalid Manuscript/Narrative URN syntax: '{token}'. "
                "Must match 'URN:<MS|NARRATIVE>:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _validate_narrative_fields(record: NarrativeManuscriptRecord) -> None:
    """Enforce category, record_type, and non-empty title_or_subject hygiene."""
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
    clean_title = record.title_or_subject.strip()
    if not clean_title:
        raise ModelFormatError(f"{cls_name} 'title_or_subject' cannot be empty or whitespace.")
    if clean_title != record.title_or_subject:
        object.__setattr__(record, "title_or_subject", clean_title)


def _validate_narrative_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw NarrativeManuscriptRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "title_or_subject",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "NarrativeManuscriptRecord requires source_id, source_urn, description, "
            "repository_id, audit, and title_or_subject."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError(
            "NarrativeManuscriptRecord audit must be an AuditStamp or dictionary."
        )


def _populate_narrative_optional_fields(
    data: dict[str, Any],
    record: NarrativeManuscriptRecord,
) -> None:
    """Populate optional NarrativeManuscriptRecord fields onto a serialized dict."""
    for key in _OPTIONAL_NARRATIVE_SCALAR_KEYS:
        val = getattr(record, key)
        if val is not None:
            data[key] = val
    for id_key in (
        "author_or_sender_id",
        "recipient_id",
        "origin_place_id",
        "destination_place_id",
    ):
        id_val = getattr(record, id_key)
        if id_val is not None:
            data[id_key] = str(id_val)
    if record.date_written_or_published is not None:
        data["date_written_or_published"] = record.date_written_or_published.to_dict()


_NARRATIVE_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_narrative_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "author_or_sender_id": lambda v: coerce_optional_id(v, IndividualID),
    "recipient_id": lambda v: coerce_optional_id(v, IndividualID),
    "origin_place_id": lambda v: coerce_optional_id(v, LocationID),
    "destination_place_id": lambda v: coerce_optional_id(v, LocationID),
    "date_written_or_published": lambda v: coerce_optional_event_date(
        v, "date_written_or_published"
    ),
}


# ==============================================================================
# 2. NARRATIVE MANUSCRIPT SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class NarrativeManuscriptRecord(SourceRecord):
    """Primary or secondary record documenting correspondence, diaries, memoirs, or depositions."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.MANUSCRIPT,
        description="High-level archival domain category (MANUSCRIPT, NARRATIVE, LEGAL, OTHER).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.PERSONAL_LETTER,
        description="Specific manuscript or narrative instrument classification.",
    )
    title_or_subject: str = Field(
        ...,
        description="Title of the manuscript, memoir, diary, or subject line of correspondence.",
    )
    author_or_sender_raw: str | None = Field(
        default=None,
        description="Verbatim name of the author, diarist, letter writer, deponent, or interviewee.",
    )
    author_or_sender_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the author or sender.",
    )
    recipient_raw: str | None = Field(
        default=None,
        description="Verbatim name of the letter recipient or interviewer.",
    )
    recipient_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the recipient.",
    )
    collection_name: str | None = Field(
        default=None,
        description="Archival manuscript collection or series name.",
    )
    box_folder_or_page: str | None = Field(
        default=None,
        description="Box, folder, volume, or page locator within the manuscript or book.",
    )
    origin_place_raw: str | None = Field(
        default=None,
        description="Verbatim dateline place of writing or publication.",
    )
    origin_place_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the place of writing.",
    )
    destination_place_raw: str | None = Field(
        default=None,
        description="Verbatim postal destination or addressee location.",
    )
    destination_place_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the postal destination.",
    )
    date_written_or_published: EventDate | None = Field(
        default=None,
        description="Date the letter, diary entry, or narrative was written or published.",
    )
    transcript_excerpt: str | None = Field(
        default=None,
        description="Diplomatic transcription or key genealogical excerpt from the text.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _MANUSCRIPT_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _MANUSCRIPT_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and non-empty title_or_subject hygiene."""
        super().__post_init__()
        _validate_narrative_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce NarrativeManuscriptRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _NARRATIVE_EVOLVE_COERCERS.get(key)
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
        title_or_subject: str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.MANUSCRIPT,
        record_type: SourceRecordType | str = SourceRecordType.PERSONAL_LETTER,
        author_or_sender_raw: str | None = None,
        author_or_sender_id: IndividualID | str | None = None,
        recipient_raw: str | None = None,
        recipient_id: IndividualID | str | None = None,
        collection_name: str | None = None,
        box_folder_or_page: str | None = None,
        origin_place_raw: str | None = None,
        origin_place_id: LocationID | str | None = None,
        destination_place_raw: str | None = None,
        destination_place_id: LocationID | str | None = None,
        date_written_or_published: EventDate | dict[str, Any] | str | None = None,
        transcript_excerpt: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> NarrativeManuscriptRecord:
        """Factory constructor instantiating a validated NarrativeManuscriptRecord."""
        resolved_urn = _resolve_narrative_urn(source_urn)
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=resolved_urn,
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
            title_or_subject=title_or_subject,
            author_or_sender_raw=author_or_sender_raw,
            author_or_sender_id=coerce_optional_id(author_or_sender_id, IndividualID),
            recipient_raw=recipient_raw,
            recipient_id=coerce_optional_id(recipient_id, IndividualID),
            collection_name=collection_name,
            box_folder_or_page=box_folder_or_page,
            origin_place_raw=origin_place_raw,
            origin_place_id=coerce_optional_id(origin_place_id, LocationID),
            destination_place_raw=destination_place_raw,
            destination_place_id=coerce_optional_id(destination_place_id, LocationID),
            date_written_or_published=coerce_optional_event_date(
                date_written_or_published, "date_written_or_published"
            ),
            transcript_excerpt=transcript_excerpt,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize NarrativeManuscriptRecord to a dictionary."""
        data = super().to_dict()
        data.update(
            {
                "record_type": self.record_type.value,
                "title_or_subject": self.title_or_subject,
            }
        )
        _populate_narrative_optional_fields(data, self)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NarrativeManuscriptRecord:
        """Deserialize a dictionary payload into a NarrativeManuscriptRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("NarrativeManuscriptRecord payload must be a dictionary.")
        _validate_narrative_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            title_or_subject=str(data["title_or_subject"]),
            record_category=data.get("record_category", SourceRecordCategory.MANUSCRIPT),
            record_type=data.get("record_type", SourceRecordType.PERSONAL_LETTER),
            author_or_sender_raw=data.get("author_or_sender_raw"),
            author_or_sender_id=data.get("author_or_sender_id"),
            recipient_raw=data.get("recipient_raw"),
            recipient_id=data.get("recipient_id"),
            collection_name=data.get("collection_name"),
            box_folder_or_page=data.get("box_folder_or_page"),
            origin_place_raw=data.get("origin_place_raw"),
            origin_place_id=data.get("origin_place_id"),
            destination_place_raw=data.get("destination_place_raw"),
            destination_place_id=data.get("destination_place_id"),
            date_written_or_published=data.get("date_written_or_published"),
            transcript_excerpt=data.get("transcript_excerpt"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"NarrativeManuscriptRecord [{self.record_type.value}] {self.title_or_subject}"
