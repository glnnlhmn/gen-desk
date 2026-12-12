"""Path: src/gen_desk/model/source/publications/publication.py

Master serial, newspaper, periodical, and monograph publication source container models.

Operational Role:
    Defines Publication extending SourceRecord to represent a newspaper run,
    periodical title, journal, yearbook series, or published county/family
    history as a canonical top-level source container (keyed by SourceID and
    PUB_CODE_REGEX), supporting multi-phase historical masthead/title changes
    via NameThing and temporal publication bounds via TimePeriod.

Classes:
    Publication: Canonical top-level serial or monograph source container.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar, cast

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.archival import PublicationFrequency
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import PUB_CODE_REGEX
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.name import HistoricVariant, NameThing
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "Publication",
]

_PUBLICATION_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.NEWS,
        SourceRecordCategory.EDUCATION,
        SourceRecordCategory.DIRECTORY,
        SourceRecordCategory.NARRATIVE,
        SourceRecordCategory.OTHER,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_publication_title(title: NameThing | str) -> NameThing:
    """Resolve a NameThing instance or non-blank string into a validated NameThing."""
    if isinstance(title, NameThing):
        return title
    if isinstance(title, str):
        clean_title = title.strip()
        if not clean_title:
            raise ModelFormatError("Publication 'title' cannot be empty or whitespace.")
        return NameThing.create(raw=clean_title, canonical=clean_title)
    raise TypeError(f"Publication 'title' must be NameThing or str, got {type(title).__name__}.")


def _coerce_optional_period(raw: Any) -> TimePeriod | None:
    """Coerce a TimePeriod instance or populated dict into TimePeriod | None."""
    if isinstance(raw, TimePeriod):
        return raw
    if isinstance(raw, dict) and (
        raw.get("start_date") is not None or raw.get("end_date") is not None
    ):
        return TimePeriod.from_dict(raw)
    return None


def _validate_publication_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw Publication dictionaries."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "title",
        "pub_code",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "Publication requires source_id, source_urn, description, repository_id, "
            "audit, title, and pub_code."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("Publication audit must be an AuditStamp or dictionary.")


_PUBLICATION_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "title": _resolve_publication_title,
    "frequency": lambda v: coerce_optional_enum(PublicationFrequency, v, field_name="frequency"),
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "publication_period": _coerce_optional_period,
}


# ==============================================================================
# 2. PUBLICATION SOURCE CONTAINER
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Publication(SourceRecord):
    """Canonical top-level source container representing a serial or monograph publication."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.NEWS,
        description="High-level archival domain category (NEWS, EDUCATION, DIRECTORY, NARRATIVE, OTHER).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.MISCELLANEOUS,
        description="Specific documentary record classification for the publication run.",
    )
    title: NameThing = Field(
        ...,
        description="Standardized naming value object capturing canonical and historic mastheads.",
    )
    pub_code: str = Field(
        ...,
        description="Short uppercase publication identifier matching PUB_CODE_PATTERN.",
    )
    frequency: PublicationFrequency | None = Field(
        default=None,
        description="Serial publication schedule classification (Daily, Weekly, Semi-Weekly, Monthly).",
    )
    publisher_raw: str | None = Field(
        default=None,
        description="Verbatim publisher, printer, or issuing institution name.",
    )
    place_of_publication_raw: str | None = Field(
        default=None,
        description="Verbatim city/state of publication.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the place of publication.",
    )
    publication_period: TimePeriod | None = Field(
        default=None,
        description="Temporal bounds spanning inaugural issue/edition to cessation.",
    )
    issn_or_lccn: str | None = Field(
        default=None,
        description="Standardized ISSN, LCCN, or OCLC control number if cataloged.",
    )
    is_active: bool = Field(
        default=True,
        description="True if the serial publication is currently active or extant.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _PUBLICATION_CATEGORIES

    def __post_init__(self) -> None:
        """Enforce category bounds and canonical PUB_CODE_REGEX syntax."""
        super().__post_init__()

        if self.record_category not in self.ALLOWED_CATEGORIES:
            raise ModelFormatError(
                f"{self.__class__.__name__} requires record_category in "
                f"{sorted(c.value for c in self.ALLOWED_CATEGORIES)}, "
                f"got '{self.record_category.value}'."
            )

        clean_code = self.pub_code.strip().upper()
        if not PUB_CODE_REGEX.match(clean_code):
            raise ModelFormatError(
                f"Invalid pub_code format: '{self.pub_code}'. Must match '^[A-Z0-9_-]{{2,20}}$'."
            )
        if clean_code != self.pub_code:
            object.__setattr__(self, "pub_code", clean_code)

    @property
    def canonical_title(self) -> str:
        """Forward standardized canonical masthead or book title."""
        return self.title.canonical

    @property
    def aliases(self) -> list[str]:
        """Forward colloquial or abbreviated masthead aliases."""
        return self.title.aliases

    @property
    def historical_titles(self) -> list[HistoricVariant]:
        """Forward date-bounded masthead or title evolution phases."""
        return self.title.historic

    @property
    def first_issue_date(self) -> EventDate | None:
        """Convenience accessor for inaugural issue/edition date."""
        return self.publication_period.start_date if self.publication_period is not None else None

    @property
    def last_issue_date(self) -> EventDate | None:
        """Convenience accessor for final issue/edition date."""
        return self.publication_period.end_date if self.publication_period is not None else None

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce Publication-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _PUBLICATION_EVOLVE_COERCERS.get(key)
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
        title: NameThing | str,
        pub_code: str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.NEWS,
        record_type: SourceRecordType | str = SourceRecordType.MISCELLANEOUS,
        frequency: PublicationFrequency | str | None = None,
        publisher_raw: str | None = None,
        place_of_publication_raw: str | None = None,
        location_id: LocationID | str | None = None,
        publication_period: TimePeriod | None = None,
        issn_or_lccn: str | None = None,
        is_active: bool = True,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> Publication:
        """Factory constructor instantiating a validated Publication source container."""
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
            title=_resolve_publication_title(title),
            pub_code=pub_code,
            frequency=coerce_optional_enum(PublicationFrequency, frequency, field_name="frequency"),
            publisher_raw=publisher_raw,
            place_of_publication_raw=place_of_publication_raw,
            location_id=coerce_optional_id(location_id, LocationID),
            publication_period=publication_period,
            issn_or_lccn=issn_or_lccn,
            is_active=is_active,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize Publication to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Publication:
        """Deserialize a dictionary payload into a Publication."""
        if not isinstance(data, dict):
            raise ModelFormatError("Publication payload must be a dictionary.")
        _validate_publication_dict_payload(data)

        raw_title = data["title"]
        resolved_title: NameThing | str = (
            NameThing.from_dict(raw_title)
            if isinstance(raw_title, dict)
            else cast(NameThing | str, raw_title)
        )

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            title=resolved_title,
            pub_code=str(data["pub_code"]),
            record_category=data.get("record_category", SourceRecordCategory.NEWS),
            record_type=data.get("record_type", SourceRecordType.MISCELLANEOUS),
            frequency=data.get("frequency"),
            publisher_raw=data.get("publisher_raw"),
            place_of_publication_raw=data.get("place_of_publication_raw"),
            location_id=data.get("location_id"),
            publication_period=_coerce_optional_period(data.get("publication_period")),
            issn_or_lccn=data.get("issn_or_lccn"),
            is_active=bool(data.get("is_active", True)),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"Publication [{self.canonical_title}] ({self.pub_code})"
