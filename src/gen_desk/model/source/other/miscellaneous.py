"""Path: src/gen_desk/model/source/other/miscellaneous.py

Flexible catch-all model for miscellaneous historical sources, ephemera, receipts, and untyped items.

Operational Role:
    Defines OtherMiscellaneousRecord (extending SourceRecord) to capture documentary
    evidence from fraternal/lodge records, membership rosters, ephemera, receipts,
    photographs, financial papers, and untyped manuscript items with open key-value
    custom_fields support and guarded evolve() coercion.

Classes:
    OtherMiscellaneousRecord: Flexible archival record for miscellaneous sources.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.types import URN_REGEXES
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
    "OtherMiscellaneousRecord",
]

_OTHER_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.OTHER,
        SourceRecordCategory.FRATERNAL,
        SourceRecordCategory.CIVIC,
        SourceRecordCategory.EPHEMERA,
        SourceRecordCategory.FINANCIAL,
    }
)

_OTHER_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.BIBLE_RECORD,
        SourceRecordType.DIARY,
        SourceRecordType.CORRESPONDENCE,
        SourceRecordType.FINANCIAL_RECORD,
        SourceRecordType.EPHEMERA_ITEM,
        SourceRecordType.PHOTO,
        SourceRecordType.LODGE_RECORD,
        SourceRecordType.MEMBERSHIP_ROSTER,
        SourceRecordType.RECEIPT,
        SourceRecordType.MISCELLANEOUS,
    }
)

_OTHER_URN_PATTERN: re.Pattern[str] = URN_REGEXES["OTHER"]


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_other_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:OTHER:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:OTHER:"):
        if not _OTHER_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Other URN syntax: '{token}'. "
                "Must match 'URN:OTHER:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _validate_other_fields(record: OtherMiscellaneousRecord) -> None:
    """Enforce category and record_type bounds on OtherMiscellaneousRecord."""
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


def _validate_other_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, custom_fields container, and audit structure."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "item_date",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "OtherMiscellaneousRecord requires source_id, source_urn, description, "
            "repository_id, audit, and item_date."
        )
    if not isinstance(data.get("custom_fields", {}), dict):
        raise ModelFormatError("OtherMiscellaneousRecord 'custom_fields' must be a dictionary.")
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError(
            "OtherMiscellaneousRecord audit must be an AuditStamp or dictionary."
        )


_OTHER_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_other_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "item_date": lambda v: coerce_event_date(v, "item_date"),
    "organization_location_id": lambda v: coerce_optional_id(v, LocationID),
    "custom_fields": lambda v: copy.deepcopy(v) if isinstance(v, dict) else v,
}


# ==============================================================================
# 2. OTHER MISCELLANEOUS SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class OtherMiscellaneousRecord(SourceRecord):
    """Flexible archival record for ephemera, receipts, lodge items, and unclassified sources."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.OTHER,
        description="High-level archival domain category (OTHER, FRATERNAL, CIVIC, EPHEMERA, FINANCIAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.MISCELLANEOUS,
        description="Specific miscellaneous item classification.",
    )
    item_date: EventDate = Field(
        ...,
        description="Date or estimated date of the item, receipt, or ephemera.",
    )
    organization_or_entity_name: str | None = Field(
        default=None,
        description="Issuing lodge, society, merchant, or entity name if applicable.",
    )
    organization_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the issuing entity or item origin.",
    )
    custom_fields: dict[str, Any] = Field(
        default_factory=dict,
        description="Open key-value dictionary for domain-specific attributes not yet modeled.",
    )
    item_note: str | None = Field(
        default=None,
        description="Contextual or physical description note for the miscellaneous item.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _OTHER_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _OTHER_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category and record_type bounds."""
        super().__post_init__()
        _validate_other_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce OtherMiscellaneousRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _OTHER_EVOLVE_COERCERS.get(key)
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
        item_date: EventDate | dict[str, Any] | str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.OTHER,
        record_type: SourceRecordType | str = SourceRecordType.MISCELLANEOUS,
        organization_or_entity_name: str | None = None,
        organization_location_id: LocationID | str | None = None,
        custom_fields: dict[str, Any] | None = None,
        item_note: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> OtherMiscellaneousRecord:
        """Factory constructor instantiating a validated OtherMiscellaneousRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_other_urn(source_urn),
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
            item_date=coerce_event_date(item_date, "item_date"),
            organization_or_entity_name=organization_or_entity_name,
            organization_location_id=coerce_optional_id(organization_location_id, LocationID),
            custom_fields=copy.deepcopy(custom_fields) if custom_fields is not None else {},
            item_note=item_note,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize OtherMiscellaneousRecord to a dictionary."""
        data = super().to_dict()
        data["custom_fields"] = copy.deepcopy(self.custom_fields)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OtherMiscellaneousRecord:
        """Deserialize a dictionary payload into an OtherMiscellaneousRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("OtherMiscellaneousRecord payload must be a dictionary.")
        _validate_other_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            item_date=data["item_date"],
            record_category=data.get("record_category", SourceRecordCategory.OTHER),
            record_type=data.get("record_type", SourceRecordType.MISCELLANEOUS),
            organization_or_entity_name=data.get("organization_or_entity_name"),
            organization_location_id=data.get("organization_location_id"),
            custom_fields=data.get("custom_fields", {}),
            item_note=data.get("item_note"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"OtherMiscellaneousRecord [{self.record_type.value}] {self.description}"
